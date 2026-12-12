"""Generate the self-contained navigation and local-image IMDB report."""

import json
from html import escape

FIGURES = (
    ("weights.svg", "Ietekmīgākie vārdi un vārdu pāri", "Rādīti 15 pozitīvie un 15 negatīvie svari. Svars ir modelī iemācīta saistība."),
    ("confusion.png", "Kļūdu matrica", "Diagonālē ir pareizie minējumi. Pārējās šūnas rāda, kurā virzienā modelis sajauc klases."),
    ("experiments.svg", "Eksperimenti validācijas kopā", "Grafikā redzamas vienā un tajā pašā sadalījumā mērītās Accuracy un F1 vērtības."),
    ("confidence.svg", "Pārliecības sadalījums", "Abas histogrammas ir normalizētas atsevišķi, lai var salīdzināt to formu."),
    ("curves.svg", "ROC un Precision–Recall", "Līknes parāda modeļa uzvedību pie dažādiem klasifikācijas sliekšņiem."),
)

STYLE = """
*{box-sizing:border-box}body{margin:0;background:#f6f5f0;color:#242733;font:16px/1.6 system-ui,sans-serif}
main{width:min(980px,calc(100% - 34px));margin:46px auto}
header,section{background:#fff;border:1px solid #dedde2;border-radius:14px;padding:clamp(18px,4vw,36px);margin-bottom:16px}
h1,h2{line-height:1.13}h1{font-size:clamp(2rem,7vw,4rem);max-width:16ch;margin:0 0 16px}
a{color:#3b4ba1}img{width:100%;height:auto}.metrics{display:flex;flex-wrap:wrap;gap:26px;margin:20px 0}
.metrics b{display:block;font-size:2rem;color:#374892}.positive{background:rgb(88 175 128 / var(--strength))}
.negative{background:rgb(218 98 115 / var(--strength))}mark{color:inherit;border-radius:2px}details{margin:.65rem 0}
"""


def write(out, data):
    accuracy, f1 = (data["final_test"][key] for key in ("accuracy", "f1"))
    intro = (f'<header><p>IMDB · 50 000 filmu atsauksmju</p><h1>Filmu atsauksmju sentiments</h1>'
             f'<p>Atlasītais modelis: {escape(data["winner"])}. Oficiālajā testa kopā ir 25 000 atsauksmju.</p>'
             f'<div class="metrics"><div><b>{accuracy:.2%}</b>Gala precizitāte</div><div><b>{f1:.4f}</b>F1</div>'
             f'<div><b>{data["baseline_test"]["accuracy"]:.2%}</b>Bāzes precizitāte</div></div></header>')
    nav = "".join(f'<li><a href="#fig-{i}">{escape(title)}</a></li>' for i, (_, title, _) in enumerate(FIGURES, 1))
    body = [intro, '<section><h2>Saturs</h2><ol>' + nav + '</ol></section>']
    body.append('<section><h2>Pieci treniņa datu piemēri</h2>' + "".join(
        f'<details><summary>Piemērs {i} · klase {sample["label"]}</summary>'
        f'<p>Sākotnējais: {escape(sample["raw"])}</p><p>Pēc apstrādes: {escape(sample["clean"])}</p></details>'
        for i, sample in enumerate(data["examples"], 1)) + "</section>")
    for index, (path, title, caption) in enumerate(FIGURES, 1):
        body.append(f'<section id="fig-{index}"><h2>{index}. {title}</h2><img src="{path}" alt="{title}"><p>{caption}</p></section>')
    analysis_path = out.parent / "error_notes.json"
    notes = json.loads(analysis_path.read_text(encoding="utf-8")) if analysis_path.exists() else {}
    for error in data["errors"]:
        terms = ", ".join(f"{escape(word)} ({value:+.2f})" for word, value in error["terms"])
        note = notes.get(error["review_id"], "Iezīmētie vārdi un pāri rāda virzienu, kurā tie pabīdīja prognozi. Kontekstu ārpus vārdu pāriem modelis neņem vērā.")
        body.append(f'<section><h2>Kļūda · testa ieraksts {error["index"]}</h2>'
                    f'<p>Īstā klase {error["actual"]} · prognoze {error["predicted"]} · {error["confidence"]:.1%}</p>'
                    f'<p>{escape(note)}</p><p><strong>Ietekmīgākie signāli</strong> {terms}</p>'
                    f'<details><summary>Atsauksmes rentgens</summary><p>{error["words"]}</p></details></section>')
    (out / "report.html").write_text('<!doctype html><html lang="lv"><meta charset="utf-8">'
                                    '<meta name="viewport" content="width=device-width, initial-scale=1">'
                                    f'<title>IMDB · Sentimenta analīze</title><style>{STYLE}</style><main>'
                                    + "".join(body) + "</main></html>", encoding="utf-8")
