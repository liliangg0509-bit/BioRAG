import hashlib
import json
from pathlib import Path

from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

from app.tools.tool_data import OUT, new


def unique(history):
    seen = set()
    for name, item in history:
        data = dict(item)
        if "file" in data:
            src = OUT / data["file"]
            if not src.is_file():
                continue
            key = hashlib.sha256(src.read_bytes()).hexdigest()
        elif "papers" in data or "figures" in data:
            k, idfield = ("papers", "pmid") if "papers" in data else ("figures", "file")
            rows = []
            for row in data[k]:
                pk = (k, row[idfield])
                if pk not in seen:
                    rows.append(row)
                    seen.add(pk)
            if not rows:
                continue
            data[k] = rows
            key = json.dumps(rows, sort_keys=True)
        else:
            key = json.dumps(data, sort_keys=True)
        if key in seen:
            continue
        seen.add(key)
        yield name, data


def render(title, summary, history):
    from app.retrieval.multimodal import FIG

    path = new("pdf")
    font = "/System/Library/Fonts/STHeiti Light.ttc"
    pdfmetrics.registerFont(
        TTFont("BioCN", font) if Path(font).exists() else UnicodeCIDFont("STSong-Light")
    )
    face = "BioCN" if Path(font).exists() else "STSong-Light"
    c = Canvas(str(path), pagesize=(595, 842))
    c.setTitle(title[:120])

    def page():
        nonlocal y
        if y:
            c.showPage()
        c.setFillColorRGB(0.03, 0.32, 0.29)
        c.setFont("Helvetica-Bold", 13)
        c.drawString(42, 797, "BioRAG   /   STUDY NOTES")
        c.setFont("Helvetica", 10)
        c.drawRightString(553, 797, "%02d" % c.getPageNumber())
        c.setStrokeColorRGB(0.7, 0.81, 0.79)
        c.line(42, 782, 553, 782)
        y = 750

    y = 0
    page()

    def text(s, size=11):
        nonlocal y
        for par in str(s).replace("**", "").splitlines():
            line = ""
            width = 0
            for ch in par + "\n":
                w = pdfmetrics.stringWidth(ch, face, size)
                if width + w > 505 or ch == "\n":
                    if y < (92 if size > 11 else 48):
                        page()
                    c.setFont(face, size)
                    c.setFillColorRGB(0.03, 0.32, 0.29) if size > 11 else c.setFillColorRGB(
                        0.12, 0.2, 0.23
                    )
                    c.drawString(43, y, line)
                    y -= size * 1.65
                    line = ""
                    width = 0
                line += ch
                width += w
        y -= 5

    def picture(file, label):
        nonlocal y
        img = ImageReader(str(file))
        w, h = img.getSize()
        s = min(496 / w, 425 / h)
        if y < 120 + h * s:
            page()
        text(label, 13)
        c.drawImage(img, (595 - w * s) / 2, y - h * s, width=w * s, height=h * s)
        y -= h * s + 28

    text(title[:100], 21)
    text(summary[:6000])
    for name, data in unique(history):
        if "file" in data:
            picture(OUT / data["file"], name)
        elif "figures" in data:
            for f in data["figures"]:
                picture(FIG / f["file"], f"{f['label']} · {f['title']} PDF {f['page']}")
        elif "sources" in data:
            text(name, 15)
            for i, s in enumerate(data["sources"], 1):
                text(f"[{i}] {s['title']} · PDF {s['page']} · {s['id']}")
        elif "papers" in data:
            text(name, 15)
            for p in data["papers"]:
                text(p["title"] + " " + p["journal"] + " " + p["date"])
                text(p["url"])
                c.linkURL(p["url"], (42, y + 15, 535, y + 35))
        else:
            text(name, 15)
            if "mean" in data:
                text(f"样本数  {data['n']}")
                for label, m, sd in zip(data["labels"], data["mean"], data["sample_sd"]):
                    text(f"{label}    均值 {m:.5g}    样本标准差 {sd:.5g}")
                if "pearson" in data:
                    text(f"Pearson 相关系数  {data['pearson']:.5g}")
                if "km" in data:
                    text(f"拟合参数    Km = {data['km']:.5g}    Vmax = {data['vmax']:.5g}")
            else:
                text(
                    "输入    " + "    ".join(f"{k} = {v:.5g}" for k, v in data["inputs"].items())
                )
                if "formula" in data:
                    text(data["formula"])
                text(
                    "结果    "
                    + "    ".join(
                        f"{k} = {v:.6g}" for k, v in data.items() if isinstance(v, (float, int))
                    )
                )
    c.save()
    return path.name
