"""BioRAG stdio MCP server. One client session owns its in-memory results."""

import json
import os
import re
import ssl
import time
from pathlib import Path
from typing import Literal
from urllib.parse import urlencode
from urllib.request import urlopen

import certifi
from mcp.server.fastmcp import FastMCP

from app.tools import tool_data as td

mcp = FastMCP("BioRAG")
history = []
sheet = json.loads(Path(os.environ["BIO_SHEET"]).read_text()) if os.getenv("BIO_SHEET") else None


def context():
    path = os.getenv("BIO_CONTEXT")
    return json.loads(Path(path).read_text()) if path else {}


def record(name, data):
    if not os.getenv("BIO_CONTEXT"):
        history.append((name, data))
    return data


def library():
    from app.api import server as s

    if not s.docs:
        s.load_docs()
    return s


@mcp.tool()
def search_textbooks(query: str) -> dict:
    """检索生物教材并获取原文、教材和页码。需要理论依据或解释时调用。"""
    s = library()
    try:
        if s.DEMO:
            raise ValueError("demo")
        d = s.adaptive.run(
            query, s.plan(query)[1], s.ROOT, s.docs, s.local, max_hops=context().get("hops", 3)
        )
        mode = "adaptive"
    except Exception:
        d = s.query(query)
        mode = "local"
    rows = [
        dict(
            id=r["chunk_id"],
            title=r["title"],
            page=r["locator"]["pdf_page"],
            text=r["text"][:650],
        )
        for r in d["evidence"]
    ]
    return record(
        "教材依据",
        dict(mode=mode, sources=rows, nodes=d.get("nodes", []), rounds=len(d.get("trace", []))),
    )


@mcp.tool()
def search_textbook_figures(query: str, book: str = "") -> dict:
    """按主题、书名或图号找教材原图。query 用简短中文主题。"""
    s = library()
    q = (f"《{book}》" if book else "") + query
    ids = s.mm.lookup(q, s.docs)
    figs = s.mm.attach(q, [s.docs[k] for k in ids])
    return record("教材原图", dict(figures=figs))


@mcp.tool()
def scientific_calculator(
    formula: Literal["michaelis_menten", "hardy_weinberg", "logistic", "surface_volume"],
    parameters: dict[str, float],
) -> dict:
    """米氏方程用 km,vmax,substrate（浓度同单位）；基因频率用 p；种群增长用 initial,capacity,rate,time；球体表面积体积比用 radius。缺值先询问。"""
    return record("科学计算", dict(inputs=parameters, **td.calculate(formula, parameters)))


def table(rows):
    if rows:
        return td.read_sheet(("\n".join(",".join(map(str, r)) for r in rows)).encode(), False)
    active = context().get("sheet") or sheet
    if not active:
        raise ValueError("未上传表格")
    return active


@mcp.tool()
def analyze_data(fit: bool = False, rows: list[list[float]] | None = None) -> dict:
    """计算两列数据均值、样本标准差、相关系数。fit=true 拟合米氏方程。上传表格时不要传 rows，手输数据时传 [[x,y],...]。"""
    return record("数据分析", td.analyze(table(rows), fit))


@mcp.tool()
def plot_chart(fit: bool = False, rows: list[list[float]] | None = None) -> dict:
    """生成散点图。fit=true 同时画米氏方程曲线。上传表格时省略 rows。"""
    return record("数据图", td.plot(table(rows), fit))


@mcp.tool()
def generate_mindmap(topic: str, branches: dict[str, str]) -> dict:
    """创建中文知识导图。branches 是3到7个简短分支名到解释的映射，解释每条限45字。"""
    return record("知识导图", td.mindmap(topic, branches))


def ncbi(op, **kw):
    url = (
        "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/"
        + op
        + ".fcgi?"
        + urlencode(dict(db="pubmed", retmode="json", **kw))
    )
    for attempt in range(2):
        try:
            time.sleep(0.4 + attempt)
            with urlopen(
                url, timeout=15, context=ssl.create_default_context(cafile=certifi.where())
            ) as r:
                return json.load(r)
        except OSError:
            if attempt:
                raise


@mcp.tool()
def search_pubmed(query: str, limit: int = 3) -> dict:
    """用英文检索 PubMed 题录，返回题名、期刊、日期、PMID、DOI。仅发送公开主题词，不传隐私。"""
    ids = ncbi("esearch", term=query[:450], retmax=max(1, min(limit, 6)), sort="relevance")[
        "esearchresult"
    ]["idlist"]
    papers = []
    if ids:
        info = ncbi("esummary", id=",".join(ids))["result"]
        for i in ids:
            item = info[i]
            papers.append(
                dict(
                    title=item["title"],
                    date=item["pubdate"],
                    journal=item["source"],
                    pmid=i,
                    url=f"https://pubmed.ncbi.nlm.nih.gov/{i}/",
                    doi=next(
                        (x["value"] for x in item["articleids"] if x["idtype"] == "doi"), ""
                    ),
                )
            )
    return record("PubMed 文献", dict(papers=papers))


@mcp.tool()
def export_report(title: str, summary: str) -> dict:
    """最后调用。将中文总结和本轮已完成工具的计算、图像、教材出处、文献自动汇入PDF。"""
    from app.tools.report_export import render

    return dict(file=render(title, summary, context().get("history", history)))


@mcp.resource("biorag://reports/{filename}")
def report_file(filename: str) -> bytes:
    """读取本机生成的图表或报告。"""
    if not re.fullmatch(r"[0-9a-f]{32}\.(pdf|png)", filename):
        raise ValueError("未知文件名")
    return (td.OUT / filename).read_bytes()


if __name__ == "__main__":
    mcp.run(transport="stdio")
