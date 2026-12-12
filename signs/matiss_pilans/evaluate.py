"""Generate the course's GTSRB report from the selected checkpoint."""

import json
from html import escape

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score
import torch

from common import CLASS_NAMES, HERE, SignCNN, get_gtsrb_data, prepare, probabilities, tensors

FIGURES = []


def figure(name, title, note, fig):
    out = HERE / "report"
    fig.tight_layout()
    target = out / (name + ".png")
    fig.savefig(target, dpi=105, bbox_inches="tight")
    plt.close(fig)
    from PIL import Image
    with Image.open(target) as img:
        quantized = img.convert("RGB").quantize(colors=256)
    quantized.save(target, optimize=True)
    FIGURES.append((target.name, title, note))


def show(ax, image, title, color="#263742"):
    ax.imshow(image.permute(1, 2, 0).numpy())
    ax.set_title(title, fontsize=8, color=color)
    ax.set_xticks([])
    ax.set_yticks([])
    for spine in ax.spines.values():
        spine.set_edgecolor(color)
        spine.set_linewidth(2)


def main():
    FIGURES.clear()
    torch.set_num_threads(4)
    device = prepare()
    out = HERE / "report"
    data = json.loads((out / "training.json").read_text(encoding="utf-8"))
    checkpoint = torch.load(HERE / "model.pt", map_location="cpu", weights_only=True)
    config = checkpoint["config"]
    model = SignCNN(config["bn"], config["deep"]).to(device)
    model.load_state_dict(checkpoint["state"])
    train, test = get_gtsrb_data()
    samples = train.groupby("ClassId", sort=True).sample(2, random_state=42).sort_values("ClassId")
    train_images, sample_labels = tensors(samples, config["roi"]).tensors
    test_images, target = tensors(test, config["roi"]).tensors
    y = target.numpy()
    prob = np.concatenate([probabilities(model, batch, device) for batch in test_images.split(256)])
    pred = prob.argmax(axis=1)
    confidence = prob.max(axis=1)
    matrix = confusion_matrix(y, pred, labels=range(43))
    error_pairs = matrix.copy()
    np.fill_diagonal(error_pairs, 0)
    pairs = [np.unravel_index(i, matrix.shape) for i in np.argsort(error_pairs, axis=None)[-3:][::-1]]
    twins = ", ".join(f"{CLASS_NAMES[a]} → {CLASS_NAMES[b]} ({matrix[a, b]})" for a, b in pairs)

    fig, ax = plt.subplots(figsize=(9, 3.4))
    counts = train["ClassId"].value_counts().sort_index()
    ax.bar(counts.index, counts, color="#3f7f83")
    ax.set(xlabel="Klases numurs", ylabel="Attēlu skaits")
    figure("class_counts", "Treniņa klašu lielumi",
           f"Treniņa klasēs ir {counts.min()}–{counts.max()} attēli. Tāpēc gala vērtējumā iekļauts arī macro F1.", fig)

    fig, axes = plt.subplots(7, 7, figsize=(10, 9.5))
    for ax in axes.flat:
        ax.axis("off")
    for cls in range(43):
        ax = axes.flat[cls]
        pair = train_images[sample_labels == cls]
        joined = torch.cat((pair[0], pair[1]), dim=2)
        ax.imshow(joined.permute(1, 2, 0))
        ax.set_title(str(cls), fontsize=8)
    figure("class_examples", "Divi piemēri no katras klases",
           "Skaitlis virs katra pāra ir GTSRB klases ID. Attēli parāda, cik atšķirīgs var būt vienas zīmes izskats.", fig)

    history = data["final_history"]
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.6))
    for ax, metric in zip(axes, ("loss", "accuracy")):
        ax.plot([row["epoch"] for row in history], [row[metric] for row in history], label="Treniņš", color="#3f7f83")
        ax.plot([row["epoch"] for row in history], [row["val_" + metric] for row in history], label="Validācija", color="#ae592e")
        ax.axvline(data["best_epoch"], color="#56536c", ls=":", label="Saglabātā epoha")
        ax.set(xlabel="Epoha", ylabel=metric)
        ax.legend(fontsize=8)
    onset = next((b["epoch"] for a, b, c in zip(history, history[1:], history[2:])
                  if a["loss"] > b["loss"] > c["loss"] and a["val_loss"] < b["val_loss"] < c["val_loss"]), None)
    curve_note = (f"No {onset}. epohas divos secīgos soļos treniņa zudums kritās, bet validācijas zudums auga."
                  if onset else "Divās secīgās epohās treniņa zuduma kritums un validācijas zuduma kāpums reizē netika novērots.")
    figure("training_curves", "Pilnā treniņa līknes", curve_note + " Kontrolpunktu atlasīja pēc validācijas precizitātes.", fig)

    bright = test_images.float().mean(dim=(1, 2, 3)).numpy()
    hardest = np.argsort(confidence)
    selected = list(dict.fromkeys([int(np.argmin(bright)), int(np.argmax(bright)), *map(int, hardest[:5]),
                                   *map(int, np.argsort(confidence)[-4:])]))[:9]
    fig, axes = plt.subplots(3, 3, figsize=(8.5, 6.4))
    for ax, i in zip(axes.flat, selected):
        best = np.argsort(prob[i])[-2:][::-1]
        show(ax, test_images[i], f"Īstā: {y[i]} · {best[0]} {prob[i, best[0]]:.0%} / {best[1]} {prob[i, best[1]]:.0%}",
             "#24815c" if pred[i] == y[i] else "#b23d45")
    figure("prediction_grid", "Gala prognozes 3 × 3 režģī",
           "Iekļauti gaišuma ekstrēmi un zemas pārliecības piemēri, kuros redzami izplūdumi un perspektīvas deformācijas. Divi minējumi norādīti ar klašu ID.", fig)

    fig, ax = plt.subplots(figsize=(8, 7))
    image = ax.imshow(matrix, cmap="magma", norm=matplotlib.colors.PowerNorm(gamma=.35))
    fig.colorbar(image, ax=ax, shrink=.8)
    ax.set(xticks=range(0, 43, 2), yticks=range(0, 43, 2), xlabel="Prognoze", ylabel="Īstā klase")
    figure("confusion_matrix", "43 × 43 kļūdu matrica", "Biežāk jauktās klases: " + twins + ".", fig)

    sample = test_images[selected[0]:selected[0]+1].to(device).float().div(127.5).sub(1)
    with torch.inference_mode():
        maps = model.features[0](sample)[0].cpu()
    fig, axes = plt.subplots(2, 4, figsize=(8, 4))
    show(axes.flat[0], test_images[selected[0]], "Ievade")
    channel_order = maps.flatten(1).std(dim=1).argsort(descending=True)[:7]
    for ax, i in zip(list(axes.flat)[1:], channel_order):
        ax.imshow(maps[i], cmap="gray")
        ax.set_title(f"Kanāls {int(i) + 1}")
        ax.axis("off")
    figure("feature_maps", "Pirmā Conv2D slāņa 7 aktivizācijas",
           "Dažos kanālos gaišākas ir zīmes malas vai lielas laukuma daļas, citos izceļas tumšo un gaišo pārejas. Gaišs punkts rāda augstāku konkrētā filtra reakciju.", fig)

    failures = np.flatnonzero(pred != y)
    worst = sorted(failures, key=lambda i: confidence[i], reverse=True)[:3]
    errors = []
    fig, axes = plt.subplots(1, 3, figsize=(8, 2.8))
    for ax, i in zip(axes, worst):
        show(ax, test_images[i], f"Īstā: {y[i]} → {pred[i]} · {confidence[i]:.1%}", "#b23d45")
        errors.append(dict(index=int(i), actual=int(y[i]), predicted=int(pred[i]), confidence=float(confidence[i])))
    figure("top_errors", "Trīs pārliecinošākās kļūdas",
           "Attēli atlasīti pēc kļūdainās prognozes pārliecības. Katras kļūdas skaidrojums ir zemāk.", fig)

    result = dict(accuracy=float(accuracy_score(y, pred)), macro_f1=float(f1_score(y, pred, average="macro")),
                  test_count=len(y), errors=errors, confusion_pairs=twins, selected_epoch=data["best_epoch"])
    (out / "metrics.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(result, flush=True)
    render(out, data, result)


def render(out, data, result):
    style = """body{margin:0;background:#f0f3ef;color:#223434;font:16px/1.57 system-ui}main{width:min(980px,calc(100% - 34px));margin:45px auto}
    header,section{border:1px solid #d5e0dc;border-radius:12px;background:white;padding:28px;margin-bottom:16px}
    h1{font-size:clamp(2rem,7vw,4rem);line-height:1;margin:0}img{max-width:100%;height:auto}a{color:#246463}
    .metrics{display:flex;flex-wrap:wrap;gap:25px}.metrics b{display:block;color:#246463;font-size:2rem}"""
    links = "".join(f'<li><a href="#fig{i}">{title}</a></li>' for i, (_, title, _) in enumerate(FIGURES, 1))
    sections = "".join(f'<section id="fig{i}"><h2>{i}. {title}</h2><img src="{name}" alt="{title}"><p>{note}</p></section>'
                       for i, (name, title, note) in enumerate(FIGURES, 1))
    rows = "".join(f'<li>{escape(item["name"])} · {item["validation"]:.2%}</li>' for item in data["experiments"])
    note_file = HERE / "error_notes.json"
    notes = json.loads(note_file.read_text(encoding="utf-8")) if note_file.exists() else {}
    errors = "".join(
        f'<li>{escape(CLASS_NAMES[e["actual"]])} → {escape(CLASS_NAMES[e["predicted"]])} ({e["confidence"]:.1%}). '
        f'{escape(notes.get(str(e["index"]), "Attēla pārbaude jāveic kopā ar prognozēto klasi."))}</li>'
        for e in result["errors"])
    labels = "".join(f"<li>{i}. {escape(name)}</li>" for i, name in enumerate(CLASS_NAMES))
    (out / "report.html").write_text(
        f'<!doctype html><html lang="lv"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
        f'<title>GTSRB · Ceļa zīmju atpazīšana</title><style>{style}</style><main><header><p>GTSRB · 43 klases</p><h1>Ceļa zīmju atpazīšana</h1>'
        f'<p>{escape(data["winner"])} · {result["test_count"]:,} testa attēli</p><div class="metrics">'
        f'<div><b>{result["accuracy"]:.2%}</b>Gala precizitāte</div><div><b>{result["macro_f1"]:.4f}</b>Macro F1</div></div></header>'
        f'<section><h2>Saturs</h2><ol>{links}</ol></section><section><h2>Validācijas eksperimenti</h2><ul>{rows}</ul>'
        f'<p>Atlasītā modeļa treniņš 3. attēlā. Biežāk sajauktās klases 5. attēlā.</p></section>{sections}'
        f'<section><h2>Kļūdu analīze no 7. attēla</h2><ol>{errors}</ol><details><summary>43 klašu nosaukumi</summary><ul>{labels}</ul>'
        f'</details></section></main></html>', encoding="utf-8")


if __name__ == "__main__":
    main()
