"""Train all GTSRB experiments and select a checkpoint on grouped validation."""

import argparse
import json

import torch

from common import HERE, get_gtsrb_data, prepare, split_train_val, tensors, train_model

EXPERIMENTS = (
    dict(name="Bāze", roi=False, bn=False, deep=False, aug=False),
    dict(name="+ ROI", roi=True, bn=False, deep=False, aug=False),
    dict(name="+ BatchNorm", roi=True, bn=True, deep=False, aug=False),
    dict(name="+ augmentācija, dziļāks CNN", roi=True, bn=True, deep=True, aug=True),
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--epochs", type=int, default=5)
    parser.add_argument("--final-epochs", type=int, default=13)
    args = parser.parse_args()
    if min(args.epochs, args.final_epochs) < 1:
        parser.error("epohu skaitam jābūt pozitīvam")
    torch.set_num_threads(4)
    device = prepare()
    all_train, _ = get_gtsrb_data()
    tr, va = split_train_val(all_train)
    report = HERE / "report"
    report.mkdir(exist_ok=True)
    records, best, best_score = [], None, -1
    previous_roi = None
    for config in EXPERIMENTS:
        if previous_roi != config["roi"]:
            train, val = tensors(tr, config["roi"]), tensors(va, config["roi"])
            previous_roi = config["roi"]
        def progress(row, _):
            print(f'{config["name"]} {row["epoch"]}: train {row["accuracy"]:.3f}, valid {row["val_accuracy"]:.3f}', flush=True)
        state, history, epoch = train_model(train, val, config, args.epochs, device, progress)
        score = history[epoch - 1]["val_accuracy"]
        records.append(dict(name=config["name"], history=history, validation=score))
        if score > best_score:
            best_score, best, winner = score, (config, state, history, epoch), config
        (report / "training.json").write_text(json.dumps({"experiments": records}, ensure_ascii=False), encoding="utf-8")
    config = winner
    if config["roi"] != previous_roi:
        train, val = tensors(tr, config["roi"]), tensors(va, config["roi"])
    state, history, epoch = train_model(train, val, config, args.final_epochs, device, progress)
    if history[epoch - 1]["val_accuracy"] >= best_score:
        best = config, state, history, epoch
    config, state, history, epoch = best
    torch.save({"config": config, "state": state}, HERE / "model.pt")
    (report / "training.json").write_text(json.dumps(
        {"experiments": records, "winner": config["name"], "best_epoch": epoch, "final_history": history},
        ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
