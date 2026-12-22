"""Validated two-column data and fixed scientific functions. No code execution."""

import csv
import io
import math
import statistics
import uuid
import zipfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from app.core.config import RUN

OUT = RUN / "reports"
OUT.mkdir(exist_ok=True, parents=True)


def new(ext):
    return OUT / (uuid.uuid4().hex + "." + ext)


def read_sheet(raw, excel):
    if len(raw) > 2000000:
        raise ValueError("表格限制 2 MB")
    if excel:
        import openpyxl

        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            if sum(i.file_size for i in z.infolist()) > 15000000:
                raise ValueError("表格解压后过大")
        book = openpyxl.load_workbook(
            io.BytesIO(raw), read_only=True, data_only=True, keep_links=False
        )
        rows = book.worksheets[0].iter_rows(values_only=True, max_col=2, max_row=1002)
    else:
        rows = csv.reader(io.StringIO(raw.decode("utf-8-sig")))
    data = []
    labels = ["X", "Y"]
    for row in rows:
        if not any(x is not None and x != "" for x in row):
            continue
        try:
            pair = [float(row[0]), float(row[1])]
        except (ValueError, TypeError, IndexError):
            if not data and labels == ["X", "Y"] and len(row) >= 2:
                labels = [str(x)[:24] for x in row[:2]]
                continue
            raise ValueError("表格前两列需为数字，最多一行表头")
        if not all(math.isfinite(x) and abs(x) < 1e50 for x in pair):
            raise ValueError("数值超界")
        data.append(pair)
        if len(data) > 1000:
            raise ValueError("最多 1000 行")
    if len(data) < 2:
        raise ValueError("至少需要两行数值")
    return dict(labels=labels, rows=data)


def calculate(kind, p):
    if not all(math.isfinite(t) and abs(t) < 1e30 for t in p.values()):
        raise ValueError("参数超界")
    if kind == "michaelis_menten":
        k, v, s = p["km"], p["vmax"], p["substrate"]
        if k <= 0 or min(v, s) < 0:
            raise ValueError("Km 必须为正，浓度、最大速率不能为负")
        return {"v": v * s / (k + s), "formula": "v = Vmax × S / (Km + S)"}
    if kind == "hardy_weinberg":
        a = p["p"]
        if not 0 <= a <= 1:
            raise ValueError("频率超界")
        return dict(AA=a * a, Aa=2 * a * (1 - a), aa=(1 - a) ** 2)
    if kind == "logistic":
        n, k, r, t = p["initial"], p["capacity"], p["rate"], p["time"]
        if min(n, k) <= 0 or min(r, t) < 0:
            raise ValueError("种群数和容量必须为正，时间和增长率不能为负")
        return dict(population=k / (1 + (k / n - 1) * math.exp(-r * t)))
    if kind == "surface_volume":
        r = p["radius"]
        if r <= 0:
            raise ValueError("半径必须为正")
        return dict(sphere_ratio=3 / r)
    raise ValueError("未知公式")


def analyze(sheet, fit):
    x, y = zip(*sheet["rows"])
    out = dict(
        n=len(x),
        labels=sheet["labels"],
        mean=list(map(statistics.mean, (x, y))),
        sample_sd=list(map(statistics.stdev, (x, y))),
    )
    if len(set(x)) > 1 and len(set(y)) > 1:
        out["pearson"] = statistics.correlation(x, y)
    if fit:
        import numpy as np
        from scipy.optimize import curve_fit

        if min(x) < 0 or min(y) < 0 or max(y) <= 0 or len({v for v in x if v > 0}) < 3:
            raise ValueError("米氏拟合需至少三种正浓度及非负速率")
        (km, vmax), _ = curve_fit(
            lambda s, k, v: v * s / (s + k),
            x,
            y,
            p0=[statistics.median(set(x)), max(y)],
            bounds=(1e-12, np.inf),
            maxfev=10000,
        )
        out.update(km=float(km), vmax=float(vmax))
    return out


def font(n):
    for f in [
        "/System/Library/Fonts/STHeiti Light.ttc",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    ]:
        if Path(f).exists():
            return ImageFont.truetype(f, n)
    return ImageFont.load_default(size=n)


INK = "#123b38"
TEAL = "#007b71"


def plot(sheet, fit):
    stats = analyze(sheet, fit)
    im = Image.new("RGB", (1200, 740), "white")
    d = ImageDraw.Draw(im)
    d.text((68, 35), "米氏方程拟合" if fit else "双变量散点图", font=font(38), fill=INK)
    x, y = zip(*sheet["rows"])
    lo, hi = min(0, min(x)), max(x)
    line = []
    if fit:
        k, v = stats["km"], stats["vmax"]
        d.text(
            (1130, 60), f"Km = {k:.4g}    Vmax = {v:.4g}", anchor="rm", font=font(27), fill=TEAL
        )
        line = [(a, v * a / (k + a)) for a in (hi * i / 200 for i in range(201))]
    bottom, top = min(0, min(y)), max(max(y), max([v for _, v in line] or [max(y)]))
    if lo == hi:
        hi += 1
    if bottom == top:
        top += 1

    def xy(a, b):
        return (165 + 915 * (a - lo) / (hi - lo), 600 - 426 * (b - bottom) / (top - bottom))

    for i in range(6):
        a = lo + (hi - lo) * i / 5
        b = bottom + (top - bottom) * i / 5
        u, w = xy(a, b)
        d.line((165, w, 1080, w), fill="#d8e5e2", width=2)
        d.text((145, w), f"{b:.4g}", anchor="rm", fill=INK, font=font(21))
        d.text((u, 625), f"{a:.4g}", anchor="mm", fill=INK, font=font(21))
    if line:
        d.line([xy(*p) for p in line], fill=TEAL, width=5)
    for a, b in sheet["rows"]:
        u, w = xy(a, b)
        d.ellipse((u - 8, w - 8, u + 8, w + 8), fill="#d96333")
    d.text((165, 113), sheet["labels"][1], font=font(25), fill=INK)
    d.text((620, 686), sheet["labels"][0], font=font(25), anchor="mm", fill=INK)
    path = new("png")
    im.save(path)
    return dict(file=path.name, statistics=stats)


def mindmap(topic, branches):
    items = list(branches.items())[:7]
    if not items:
        raise ValueError("需要分支")
    h = 120 + len(items) * 135
    im = Image.new("RGB", (1540, h), "#f7faf7")
    d = ImageDraw.Draw(im)

    def box(x, y, w, text, color, fg):
        d.rounded_rectangle((x, y - 51, x + w, y + 51), 18, fill=color)
        text = text[: (w // 27) * 2]
        mid = w // 27
        d.multiline_text(
            (x + w / 2, y),
            text[:mid] + ("\n" + text[mid:] if len(text) > mid else ""),
            anchor="mm",
            align="center",
            font=font(25),
            fill=fg,
        )

    for i, (title, desc) in enumerate(items):
        y = 125 + 135 * i
        d.line([(300, h // 2), (370, h // 2), (370, y), (790, y)], fill="#87aca4", width=4)
        box(445, y, 292, title, "#dbeee7", INK)
        box(790, y, 695, desc, "#e9efed", INK)
    box(28, h // 2, 280, topic, INK, "white")
    path = new("png")
    im.save(path)
    return dict(file=path.name, topic=topic, branches=branches)
