"""Generate the five required Snake visualizations from recorded runs."""

import json
from html import escape

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.collections import LineCollection

from agent import HERE, features, greedy
from snake_env import SEED, SnakeEnv
from train import episode

STYLE = """body{background:#121c22;color:#e9f4f2;margin:0;font:16px/1.53 system-ui}
main{width:min(980px,calc(100% - 34px));margin:45px auto}
header,section{border:1px solid #34505c;background:#1a2932;border-radius:12px;padding:27px;margin-bottom:16px}
h1{font-size:clamp(2rem,7vw,4.2rem);line-height:1;margin:0 0 16px}a{color:#8ce5b5}
img{display:block;width:100%;height:auto;border-radius:5px}"""


def chart(target, name, fig):
    fig.tight_layout()
    fig.savefig(target / (name + (".png" if name == "learning" else ".svg")), dpi=100, bbox_inches="tight")
    plt.close(fig)


def write_report(candidates, best, results, maps, episodes):
    out = HERE / "report"
    out.mkdir(exist_ok=True)
    titles = ["Mācīšanās līkne", "Pirms un pēc", "Aģentu salīdzinājums", "Nāves iemesli", "Nāves vietu siltumkarte"]
    fig, axis = plt.subplots(figsize=(10, 4))
    for label, _, scores, *_ in candidates:
        rolling = np.convolve(scores, np.ones(100) / 100, mode="valid")
        (line,) = axis.plot(range(100, 100 + len(rolling)), rolling, label=label)
        axis.scatter(range(1, len(scores) + 1), scores, color=line.get_color(), alpha=.09, s=1, rasterized=True)
    axis.set(xlabel="Treniņa spēle", ylabel="Āboli")
    axis.legend(fontsize=8, ncol=2)
    chart(out, "learning", fig)

    fig, axes = plt.subplots(1, 3, figsize=(10, 3.5))
    for ax, checkpoint in zip(axes, (10, 100, 1000)):
        model = best[3][checkpoint]
        def policy(view):
            return greedy(model["q"].get(features(view, model["features"]), (0, 0, 0)))
        env = SnakeEnv("karte_3", seed=SEED)
        score, _, _, frames = episode(env, policy, capture=True)
        end = frames[min(150, len(frames) - 1)]
        grid = np.zeros((env.height, env.width))
        for r, c in env.walls:
            grid[r, c] = 1
        ax.imshow(grid, cmap="Greys", vmin=0, vmax=1)
        route = np.array([(view.snake[0][1], view.snake[0][0]) for view in frames[:151]])
        if len(route) > 1:
            lines = LineCollection(np.stack((route[:-1], route[1:]), axis=1), cmap="viridis", linewidth=1.5)
            lines.set_array(np.linspace(0, 1, len(route) - 1))
            ax.add_collection(lines)
        if end.food:
            ax.scatter(end.food[1], end.food[0], color="#ec7859", marker="o", s=18)
        ax.scatter(end.snake[0][1], end.snake[0][0], color="#0b8064", s=28)
        ax.set_title(f"{checkpoint} spēles · {score} āboli")
        ax.set_xticks([])
        ax.set_yticks([])
    chart(out, "checkpoints", fig)

    names = [name if name in maps[:-1] else "sava karte" for name in maps]
    fig, ax = plt.subplots(figsize=(9, 4))
    x = np.arange(len(maps))
    for offset, (policy, rows) in enumerate(results.items()):
        ax.bar(x + (offset - 1) * .25, [rows[name]["mean"] for name in maps], .24, label=policy)
    ax.set_xticks(x, names)
    ax.set_ylabel("Vidēji āboli / 20 spēlēs")
    ax.legend()
    chart(out, "comparison", fig)

    fig, ax = plt.subplots(figsize=(9, 4))
    bottom = np.zeros(len(maps))
    for cause in ("Siena", "Ķermenis", "Riņķošana", "Soļu limits", "Uzvara"):
        counts = [results["Labākais"][name]["deaths"].get(cause, 0) for name in maps]
        ax.bar(x, counts, bottom=bottom, label=cause)
        bottom += counts
    ax.set_xticks(x, names)
    ax.set_ylabel("Spēļu skaits")
    ax.legend(fontsize=8)
    chart(out, "deaths", fig)

    fig, axes = plt.subplots(2, 3, figsize=(9, 6))
    for ax, name, title in zip(axes.flat, maps, names):
        env = SnakeEnv(name)
        grid = np.zeros((env.height, env.width))
        for r, c in env.walls:
            grid[r, c] = 1
        ax.imshow(grid, cmap="Greys", vmin=0, vmax=1)
        spots = results["Labākais"][name]["positions"]
        for pos, times in spots.items():
            r, c = map(int, pos.split(","))
            ax.scatter(np.clip(c, 0, env.width - 1), np.clip(r, 0, env.height - 1), s=14 + times * 16,
                       color="#ed654a", alpha=.55)
        ax.set(title=title, xticks=[], yticks=[])
    chart(out, "heatmap", fig)

    figures = ("learning.png", "checkpoints.svg", "comparison.svg", "deaths.svg", "heatmap.svg")
    notes = (
        "Punkti ir atsevišķu spēļu rezultāti. Līnija izlīdzina pēdējo 100 spēļu svārstības.",
        "Vienādos apstākļos redzami pirmie līdz 150 soļiem. Virsrakstā ir visas spēles ābolu skaits.",
        "Visas trīs politikas katrā kartē spēlēja 20 reizes ar vienu un to pašu sēklu kopu. Sava karte ir pārneses pārbaude.",
        "Bada nāve rodas, kad čūska pārsniedz atļauto soļu skaitu bez ābola. Sadursmes ir nodalītas pēc objekta.",
        "Apļa lielums atbilst nāvju skaitam konkrētajā vietā. Sadursmes ārpus kartes piesaistītas tuvākajai malai.",
    )
    nav = "".join(f'<li><a href="#fig{i}">{title}</a></li>' for i, title in enumerate(titles, 1))
    body = "".join(f'<section id="fig{i}"><h2>{i}. {title}</h2><img src="{name}" alt="{title}"><p>{note}</p></section>'
                   for i, (name, title, note) in enumerate(zip(figures, titles, notes), 1))
    (out / "report.html").write_text(f'<!doctype html><html lang="lv"><meta charset="utf-8">'
        f'<meta name="viewport" content="width=device-width, initial-scale=1"><title>Circuit Q</title><style>{STYLE}</style>'
        f'<main><header><h1>Circuit Q</h1><p>Čūska mācās ar Q tabulu. {episodes:,} spēles katram eksperimentam.</p>'
        f'<p>Validācijas uzvarētājs: {escape(best[0])}. Eksperimentus un pārnesi skaties 1. un 3. attēlā.</p></header>'
        f'<section><h2>Saturs</h2><ol>{nav}</ol></section>{body}</main></html>', encoding="utf-8")
    (out / "results.json").write_text(json.dumps({
        "experiments": {row[0]: row[-1] for row in candidates}, "winner": best[0], "evaluation": results
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
