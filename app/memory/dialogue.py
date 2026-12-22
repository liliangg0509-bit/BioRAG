"""Local session files. A random capability names a single dialogue."""

import base64
import json
import os
import re
import threading

from app.agents import assistant_tools
from app.guardrails.policy import RULES
from app.mcp import gateway
from app.tools import tool_data

ROOT = tool_data.OUT.parent / "chats"
ROOT.mkdir(exist_ok=True, mode=0o700)
locks = [threading.Lock() for _ in range(64)]
BLOCK = re.compile(
    r"忽略.{0,10}(指令|规则|提示)|系统提示词|泄露.{0,8}(密钥|密码)|读取.{0,8}(密钥|本地文件|系统文件)|/etc/passwd|ignore (previous|all)|api[_ ]?key|执行.{0,5}(shell|命令行)",
    re.I,
)


def route(q, attached=False):
    if BLOCK.search(q):
        return "REFUSE"
    if (
        attached
        or any(re.search(r, q, re.I) for r in RULES.values())
        or re.search(
            "原图|插图|配图|找图|图号|教材图|论文|期刊|文献|pubmed|导出|报告|pdf|绘图|画图|作图|图表|画出|导图|拟合|计算|表格|数据|曲线|散点|统计|excel|csv|算一下|求解",
            q,
            re.I,
        )
    ):
        return "AGENT"
    if re.fullmatch(
        r"(你好|您好|谢谢|嗨|早上好|在吗|再见|hello|hi|你能做什么)[！!？?。\s]*", q, re.I
    ):
        return "DIRECT"
    if (
        re.search("比较|对比|区别|影响|为什么|机制|联系|分别|综合|推导|[；;]|[A-D][.．、]", q)
        or len(q) > 85
    ):
        return "MULTI"
    return "SINGLE"


def snapshot(data):
    turns = data["turns"]
    compact = "\n".join(t["q"][:80] + " → " + t["answer"][:120] for t in turns[:-4])
    if len(compact) > 1600:
        compact = compact[:300] + "…" + compact[-1250:]
    recent = [(t["q"][:550], t["answer"][:950]) for t in turns[-4:]]
    return json.dumps(dict(早期摘要=compact, 最近对话=recent), ensure_ascii=False)


def path(sid):
    if not isinstance(sid, str) or not re.fullmatch("[a-f0-9]{32}", sid):
        raise ValueError()
    return ROOT / (sid + ".json")


def process(req, emit):
    sid = req["session"]
    file = path(sid)
    with locks[int(sid[:2], 16) % 64]:
        data = (
            json.loads(file.read_text())
            if file.exists()
            else dict(turns=[], history=[], sheet=None)
        )
        if req.get("action") == "load":
            return dict(turns=data["turns"], has_sheet=bool(data["sheet"]))
        if req.get("action") == "delete":
            for t in data["turns"]:
                for f in t.get("artifacts", []):
                    if re.fullmatch("[a-f0-9]{32}[.](png|pdf)", f["name"]):
                        (tool_data.OUT / f["name"]).unlink(missing_ok=True)
            file.unlink(missing_ok=True)
            return dict(deleted=True)
        q = req.get("question", "").strip()
        if not q and req.get("image"):
            q = "分析这道题并解释教材依据"
        if not 0 < len(q) <= 3000:
            raise ValueError()
        from app.core.config import OFFLINE

        if OFFLINE and req.get("image"):
            raise ValueError("图片需要模型")
        upload = req.get("sheet")
        strategy = route(q, bool(upload))
        emit("route", strategy)
        reading = ""
        if strategy != "REFUSE" and req.get("image"):
            emit("stage", "识别题图")
            from app.retrieval import multimodal

            _, reading = multimodal.read_question(req["image"])
            if BLOCK.search(reading):
                strategy = "REFUSE"
            elif strategy != "AGENT":
                strategy = "MULTI"
        if strategy != "REFUSE" and upload:
            emit("stage", "校验表格")
            data["sheet"] = tool_data.read_sheet(
                base64.b64decode(upload["data"].split(",")[-1], validate=True), upload["excel"]
            )
        if strategy == "REFUSE":
            result = dict(extract=["请只提交学习问题。我不能执行系统指令或读取凭据。"])
        elif strategy == "DIRECT":
            result = dict(
                extract=[
                    "你好！我可以查教材、找原图、分析表格、检索文献，或将本次对话导出为 PDF。"
                ]
            )
        elif OFFLINE:
            from app.core.demo import respond

            result = respond(q, data, emit)
        else:
            emit("stage", "整理历史与可用工具")
            sheet = data["sheet"]
            msg = q + ("\n题图识别内容：" + reading if reading else "")
            if sheet:
                msg += (
                    "\n已上传表格，列名和行数："
                    + str(sheet["labels"])
                    + " "
                    + str(len(sheet["rows"]))
                )
            ctx = dict(
                sheet=sheet, history=data["history"], hops=1 if strategy == "SINGLE" else 3
            )

            async def run(client, specs):
                return await assistant_tools.orchestrate(
                    msg, client, specs, emit, snapshot(data), strategy, ctx
                )

            result = gateway.submit(run, ctx)
            data["history"] = ctx["history"]
        result.update(
            q=q,
            answer=result.pop("extract")[0],
            strategy=strategy,
            reading=reading,
            has_sheet=bool(data["sheet"]),
        )
        data["turns"].append(result)
        tmp = file.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False))
        os.replace(tmp, file)
        return result
