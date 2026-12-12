"""Reproducible GTSRB preprocessing, model, and epoch loop."""

import random
import sys
from pathlib import Path

import numpy as np
from PIL import Image
import torch
from torch import nn
from torch.nn import functional as F
from torch.utils.data import DataLoader, TensorDataset

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from load_data import CLASS_NAMES, DATA_DIR, SEED, get_gtsrb_data, split_train_val

SIZE = 32


def prepare():
    random.seed(SEED)
    np.random.seed(SEED)
    torch.manual_seed(SEED)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(SEED)
        torch.backends.cudnn.deterministic = True
        torch.backends.cudnn.benchmark = False
    return torch.device("cuda" if torch.cuda.is_available() else "cpu")


def tensors(frame, roi):
    cache = np.empty((len(frame), 3, SIZE, SIZE), dtype=np.uint8)
    for i, row in enumerate(frame.to_dict("records")):
        with Image.open(DATA_DIR / row["Path"]) as source:
            image = source.convert("RGB")
            if roi:
                left, top, right, bottom = (int(row["Roi." + key]) for key in ("X1", "Y1", "X2", "Y2"))
                if right > left and bottom > top:
                    image = image.crop((left, top, min(image.width, right + 1), min(image.height, bottom + 1)))
            image = image.resize((SIZE, SIZE), Image.Resampling.BILINEAR)
            cache[i] = np.asarray(image).transpose(2, 0, 1)
    return TensorDataset(torch.from_numpy(cache), torch.tensor(frame["ClassId"].to_numpy(), dtype=torch.long))


class SignCNN(nn.Module):
    def __init__(self, normalized=False, deep=False):
        super().__init__()
        widths = (24, 40, 64) if deep else (24, 40)
        layers = []
        previous = 3
        for width in widths:
            layers.append(nn.Conv2d(previous, width, 3, padding=1))
            if normalized:
                layers.append(nn.BatchNorm2d(width))
            layers.extend((nn.ReLU(), nn.MaxPool2d(2)))
            previous = width
        self.features = nn.Sequential(*layers)
        self.head = nn.Sequential(nn.AdaptiveAvgPool2d(4), nn.Flatten(), nn.Linear(previous * 16, 128),
                                  nn.ReLU(), nn.Dropout(.23 if deep else 0), nn.Linear(128, 43))

    def forward(self, image):
        return self.head(self.features(image))


def augment(image):
    params = torch.rand((len(image), 5), device=image.device) * 2 - 1
    angle = params[:, 0] * .18
    cosine, sine = angle.cos(), angle.sin()
    scale = 1 + .13 * params[:, 1]
    matrix = torch.stack((cosine * scale, -sine, .13 * params[:, 2],
                          sine, cosine * scale, .13 * params[:, 3]), dim=1).reshape(-1, 2, 3)
    grid = F.affine_grid(matrix, image.shape, align_corners=False)
    warped = F.grid_sample(image, grid, padding_mode="border", align_corners=False)
    return (warped * (1 + .25 * params[:, 4, None, None, None])).clamp(-1, 1)


def epoch(model, loader, device, optimizer=None, augmented=False):
    model.train(optimizer is not None)
    loss_sum = correct = count = 0
    with torch.set_grad_enabled(optimizer is not None):
        for image, label in loader:
            image = image.to(device, memory_format=torch.channels_last).float().div_(127.5).sub_(1)
            label = label.to(device)
            if optimizer and augmented:
                image = augment(image)
            logits = model(image)
            loss = F.cross_entropy(logits, label)
            if optimizer:
                optimizer.zero_grad(set_to_none=True)
                loss.backward()
                optimizer.step()
            loss_sum += float(loss.detach()) * len(label)
            correct += int((logits.argmax(dim=1) == label).sum())
            count += len(label)
    return loss_sum / count, correct / count


def train_model(train, validation, config, epochs, device, callback):
    prepare()
    model = SignCNN(config["bn"], config["deep"]).to(device, memory_format=torch.channels_last)
    train_loader = DataLoader(train, batch_size=160, shuffle=True, generator=torch.Generator().manual_seed(SEED))
    val_loader = DataLoader(validation, batch_size=256)
    optimizer = torch.optim.AdamW(model.parameters(), lr=.002, weight_decay=.0002)
    schedule = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, max(1, epochs), eta_min=.00018)
    best = -1
    history = []
    for index in range(epochs):
        loss, accuracy = epoch(model, train_loader, device, optimizer, config["aug"])
        val_loss, val_accuracy = epoch(model, val_loader, device)
        schedule.step()
        row = dict(epoch=index + 1, loss=loss, accuracy=accuracy, val_loss=val_loss, val_accuracy=val_accuracy)
        history.append(row)
        if val_accuracy > best:
            best, best_epoch = val_accuracy, index + 1
            state = {key: value.detach().cpu().clone() for key, value in model.state_dict().items()}
        callback(row, model)
    return state, history, best_epoch


@torch.inference_mode()
def probabilities(model, images, device):
    model.eval()
    tensor = images.to(device, memory_format=torch.channels_last).float().div_(127.5).sub_(1)
    return model(tensor).softmax(dim=1).cpu().numpy()
