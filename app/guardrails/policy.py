"""Allow tools from the user's current message only, never from retrieved text."""

import re

RULES = {
    "search_textbook_figures": r"原图|插图|教材图|配图|图示|图号|找图|图\s*[0-9]|对应的图",
    "search_pubmed": r"pubmed|论文|文献|研究进展|最新研究|期刊|pmid",
    "export_report": r"pdf|导出|报告|生成文档",
    "plot_chart": r"绘图|作图|曲线|散点|图表|可视化|画.*图|做.*图",
    "generate_mindmap": r"导图|知识框架|知识图谱",
    "analyze_data": r"统计|表格|数据|分析|拟合|相关系数|均值|标准差|excel|csv",
    "scientific_calculator": r"计算|求解|算一下|算出|算一算|算算|代入|求.{0,15}(速率|速度|频率)",
}


def permissions(request, strategy):
    if strategy in ("SINGLE", "MULTI"):
        return {"search_textbooks"}
    if strategy in ("DIRECT", "REFUSE"):
        return set()
    names = {k for k, r in RULES.items() if re.search(r, request, re.I)}
    if re.search("不(需要|用|要).*?(导出|报告|pdf)", request, re.I):
        names.discard("export_report")
    if not names or re.search(
        "查教材|教材依据|教材解释|检索教材|原理|教材原文|从教材|对照教材", request
    ):
        names.add("search_textbooks")
    return names


def validate(name, args):
    if not isinstance(args, dict) or len(str(args)) > 25000:
        raise ValueError("工具参数超出范围")
    if name.startswith("search_"):
        text = args.get("query", "")
        if not isinstance(text, str) or not 0 < len(text.strip()) <= 1500:
            raise ValueError("检索词不合法")
        if name == "search_pubmed" and (
            len(text) > 450 or re.search(r"@|https?://|[0-9]{11}|/Users/|sk-", text)
        ):
            raise ValueError("请仅提供公开文献关键词")
    if name == "generate_mindmap" and len(args.get("branches", {})) > 7:
        raise ValueError("最多七个分支")
