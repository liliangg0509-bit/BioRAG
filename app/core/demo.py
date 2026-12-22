"""Small original teaching examples. No external calls or private corpus."""


def samples():
    notes = [
        "竞争性抑制剂和底物竞争酶的结合位点。经典竞争性抑制使表观 Km 增大，Vmax 不变。",
        "纯非竞争性抑制使 Vmax 降低，Km 不变。混合型抑制的表观 Km 可能改变。",
        "米氏方程 v = Vmax × S / (Km + S) 描述初速和底物浓度的关系。底物浓度等于 Km 时，速率是 Vmax 的一半。",
    ]
    return {
        f"demo-{i}": dict(
            chunk_id=f"demo-{i}", title="演示卡片", locator=dict(pdf_page=i), text=t
        )
        for i, t in enumerate(notes, 1)
    }


def respond(q, data, emit):
    import re

    from app.api import server
    from app.core.config import DEMO
    from app.tools import tool_data as td

    if data["sheet"] and re.search("拟合|绘图|表格|分析|曲线|画图", q):
        emit("stage", "本地绘图")
        fit = "拟合" in q or "米氏" in q
        result = td.plot(data["sheet"], fit)
        stat = result["statistics"]
        info = f"读取 {stat['n']} 行。"
        if fit:
            info += f"米氏拟合得到 Km ≈ {stat['km']:.3g}，Vmax ≈ {stat['vmax']:.4g}。单位沿用输入表格。"
        return dict(extract=[info], artifacts=[dict(name=result["file"], tool="plot_chart")])
    if re.search("原图|论文|文献|[Pp][Dd][Ff]|导出|报告|导图", q):
        return dict(
            extract=[
                "离线演示支持文字检索、两列数据分析和拟合绘图。请参考 README 配置模型与外部服务后使用此功能。"
            ]
        )
    if re.search("它|上述|刚才", q) and data["turns"]:
        q = data["turns"][-1]["q"] + " " + q
    d = server.query(q)
    if DEMO and "竞争性抑制" in q and not re.search("比较|对比|非竞争", q):
        d["evidence"] = [samples()["demo-1"]]
    source = "离线演示 · 原创知识卡片" if DEMO else "离线检索 · 资料摘录"
    d["extract"] = [
        source + "\n" + "\n".join(row["text"][:380] for row in d["evidence"][:3])
        if d["evidence"]
        else "没有匹配内容。试试「什么是竞争性抑制？」"
    ]
    return d
