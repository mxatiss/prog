"""IMDB sentiment training, graphical report and interactive prediction."""

import argparse
import html
from hashlib import sha256
import json
import re
import sys
import tarfile
from pathlib import Path

import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS, TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, ConfusionMatrixDisplay, f1_score, RocCurveDisplay, PrecisionRecallDisplay
from sklearn.model_selection import train_test_split
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import make_pipeline

HERE = Path(__file__).resolve().parent
SEED = 42
STOPS = sorted(ENGLISH_STOP_WORDS - {"no", "not", "never", "nor", "nothing", "neither", "none", "cannot"})
CONFIGS = (
    ("Bāze", (1, 1), 20000, 2, None, "lr"),
    ("Vārdu pāri", (1, 2), 50000, 2, None, "lr"),
    ("Plašāka vārdnīca", (1, 2), 120000, 2, None, "lr"),
    ("Stopvārdi", (1, 2), 120000, 2, STOPS, "lr"),
    ("Naive Bayes", (1, 2), 120000, 2, None, "nb"),
)


def clean(text):
    text = re.sub(r"<[^>]*>", " ", html.unescape(text)).lower()
    text = re.sub(r"n['’]t\b", " not", text)
    return " ".join(text.split())


def from_archive(path):
    splits = {name: [] for name in ("train", "test")}
    with tarfile.open(path, "r|gz") as archive:
        for member in archive:
            match = re.fullmatch(r"aclImdb/(train|test)/(pos|neg)/\d+_\d+\.txt", member.name)
            if match and member.isfile():
                with archive.extractfile(member) as source:
                    splits[match[1]].append((member.name, source.read().decode("utf-8"), int(match[2] == "pos")))
    results = []
    for rows in splits.values():
        rows.sort()
        _, texts, labels = zip(*rows)
        if len(texts) != 25000 or sum(labels) != 12500:
            raise ValueError("Arhīvā vajag abas oficiālās līdzsvarotās 25 000 atsauksmju kopas.")
        results.extend((list(texts), list(labels)))
    return tuple(results)


def load(path):
    if path:
        return from_archive(path)
    sys.path.insert(0, str(HERE.parent))
    from load_data import get_imdb_data
    return get_imdb_data()


def pipeline(config):
    _, grams, size, freq, stopwords, model = config
    vectors = TfidfVectorizer(preprocessor=clean, ngram_range=grams, max_features=size,
                              min_df=freq, sublinear_tf=True, stop_words=stopwords)
    classifier = (LogisticRegression(solver="liblinear", C=5, random_state=SEED)
                  if model == "lr" else MultinomialNB(alpha=.25))
    return make_pipeline(vectors, classifier)


def scores(model, texts, labels):
    pred = model.predict(texts)
    return {"accuracy": float(accuracy_score(labels, pred)), "f1": float(f1_score(labels, pred))}


def train(archive, output, model_path):
    train_x, train_y, test_x, test_y = load(archive)
    labels = np.asarray(train_y)
    indices = np.arange(len(train_x))
    fit_idx, val_idx = train_test_split(indices, test_size=.2, stratify=labels, random_state=SEED)
    fit, val = [train_x[i] for i in fit_idx], [train_x[i] for i in val_idx]
    rows = []
    for config in CONFIGS:
        model = pipeline(config).fit(fit, labels[fit_idx])
        result = scores(model, val, labels[val_idx])
        rows.append({"name": config[0], **result})
        print(rows[-1], flush=True)

    winner = max(range(len(rows)), key=lambda index: rows[index]["f1"])
    baseline = pipeline(CONFIGS[0]).fit(train_x, train_y)
    best = pipeline(CONFIGS[winner]).fit(train_x, train_y) if winner else baseline
    output.mkdir(parents=True, exist_ok=True)
    joblib.dump(best, model_path)
    metrics = {"experiments": rows, "winner": rows[winner]["name"],
               "baseline_test": scores(baseline, test_x, test_y),
               "final_test": scores(best, test_x, test_y), "train": len(train_x), "test": len(test_x)}
    diagnostics(best, test_x, np.asarray(test_y), train_x, train_y, metrics, output)
    print({name: metrics[name] for name in ("winner", "baseline_test", "final_test")}, flush=True)


def diagnostics(model, texts, labels, train_x, train_y, metrics, out):
    pred = model.predict(texts)
    prob = model.predict_proba(texts)
    vectorizer, classifier = model.steps[0][1], model.steps[1][1]
    names = vectorizer.get_feature_names_out()
    weights = classifier.coef_[0] if hasattr(classifier, "coef_") else np.diff(classifier.feature_log_prob_, axis=0)[0]
    extreme = np.argsort(weights)
    indices = np.r_[extreme[:15], extreme[-15:]]

    fig, axis = plt.subplots(figsize=(8, 8))
    axis.barh(names[indices], weights[indices], color=["#b23a50" if w < 0 else "#237754" for w in weights[indices]])
    axis.axvline(0, color="#303338", linewidth=1)
    axis.set_xlabel("Modeļa svars")
    figure(fig, out, "weights")

    fig, axis = plt.subplots(figsize=(5.4, 4.2))
    ConfusionMatrixDisplay.from_predictions(labels, pred, display_labels=["Negatīva", "Pozitīva"],
                                            cmap="Purples", colorbar=False, ax=axis)
    figure(fig, out, "confusion", svg=False)

    fig, axis = plt.subplots(figsize=(8, 4))
    indices = np.arange(len(metrics["experiments"]))
    for offset, key, color in ((-.17, "accuracy", "#4355a8"), (.17, "f1", "#a8652e")):
        bars = axis.bar(indices + offset, [r[key] for r in metrics["experiments"]], .32, label=key, color=color)
        axis.bar_label(bars, fmt="%.3f", fontsize=8)
    axis.set_ylim(0, 1)
    axis.set_xticks(indices, [r["name"] for r in metrics["experiments"]], rotation=14)
    axis.legend(loc="lower center", ncol=2)
    figure(fig, out, "experiments")

    fig, axis = plt.subplots(figsize=(7, 3.8))
    confidence = prob.max(axis=1)
    for selected, label, color in ((pred == labels, "Pareizas", "#237754"), (pred != labels, "Kļūdas", "#b23a50")):
        if np.any(selected):
            axis.hist(confidence[selected], bins=np.linspace(.5, 1, 19), label=label, alpha=.68,
                      density=True, color=color)
    axis.set(xlabel="Pārliecība", ylabel="Relatīvais blīvums")
    axis.legend()
    figure(fig, out, "confidence")

    fig, axes = plt.subplots(1, 2, figsize=(8, 3.7))
    RocCurveDisplay.from_predictions(labels, prob[:, 1], ax=axes[0])
    PrecisionRecallDisplay.from_predictions(labels, prob[:, 1], ax=axes[1])
    figure(fig, out, "curves")

    failures = np.flatnonzero(pred != labels)
    failures = sorted(failures, key=lambda i: confidence[i], reverse=True)[:3]
    samples = np.random.default_rng(SEED).choice(len(train_x), 5, replace=False)
    metrics["examples"] = [{"label": int(train_y[i]), "raw": " ".join(train_x[i].split()[:20]), "clean": " ".join(clean(train_x[i]).split()[:20])} for i in samples]
    metrics["errors"] = []
    for i in failures:
        observation = vectorizer.transform([texts[i]]).tocoo()
        contributions = dict(zip(names[observation.col], observation.data * weights[observation.col]))
        leading = sorted(contributions.items(), key=lambda term: abs(term[1]), reverse=True)
        metrics["errors"].append({"index": int(i), "actual": int(labels[i]), "predicted": int(pred[i]),
                                  "confidence": float(confidence[i]), "review_id": sha256(" ".join(texts[i].split()[:25]).encode()).hexdigest(),
                                  "terms": [(str(word), float(value)) for word, value in leading[:8]],
                                  "words": highlight(clean(texts[i]), contributions)})
    (out / "metrics.json").write_text(json.dumps(metrics, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    from report import write
    write(out, metrics)


def highlight(text, scores):
    words = re.findall(r"\b\w+\b", text)[:25]
    spans = []
    for index, word in enumerate(words):
        phrase = " ".join(words[index:index + 2])
        value = scores.get(word, 0) + scores.get(phrase, 0)
        color = "positive" if value > 0 else "negative"
        spans.append(f'<mark class="{color}" style="--strength:{min(.62, abs(value) * 2):.3f}">{html.escape(word)}</mark>')
    return " ".join(spans)


def figure(fig, out, name, svg=True):
    fig.tight_layout()
    fig.savefig(out / (name + (".svg" if svg else ".png")), dpi=135, bbox_inches="tight")
    plt.close(fig)


def interactive(model_path):
    model = joblib.load(model_path)
    print("Ievadi atsauksmi angliski. Tukša rinda beidz darbu.")
    while True:
        try:
            text = input("> ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if not text:
            break
        positive = float(model.predict_proba([text])[0, 1])
        print(f"{'Pozitīva' if positive >= .5 else 'Negatīva'} · {max(positive, 1 - positive):.1%}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, help="Official Stanford aclImdb archive, used instead of the shared loader")
    parser.add_argument("--report", type=Path, default=HERE / "report")
    parser.add_argument("--model", type=Path, default=HERE / "model.joblib")
    parser.add_argument("--interactive", action="store_true")
    args = parser.parse_args()
    if args.interactive:
        interactive(args.model)
    else:
        train(args.archive, args.report, args.model)


if __name__ == "__main__":
    main()
