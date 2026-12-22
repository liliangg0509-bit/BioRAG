![BioRAG · Biology Evidence Workbench](docs/cover.svg)

# BioRAG · 生物学知识与数据助手

[English](README_EN.md) · [快速开始](#快速开始) · [架构与数据接口](docs/architecture.md) · [MCP 接入](docs/mcp.md) · [测试](tests)

从「什么是竞争性抑制」追问到「它怎样影响 Km 和 Vmax」，再用一张表拟合米氏方程。BioRAG 把教材依据、计算结果和文献题录放在同一段对话中，方便回到原文核对，也能把选出的材料整理成 PDF。

**公开版只发布代码和文档。** 原项目使用的 17 本教材、图像、切片、索引、对话和模型凭据均未收录。默认启动使用三条原创教学示例和本地计算，无需 GPU、密钥或外部数据库。

## 快速开始

推荐 Python 3.13。在仓库根目录执行以下命令。

```bash
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.lock
python -m app
```

打开 [本地工作台](http://127.0.0.1:18741/)。也可以用 Docker 启动离线版，执行 `docker compose up --build`。两种方式共用同一个端口，任选其一。

### 两分钟体验

1. 输入「什么是竞争性抑制？」再问「它对 Km 有什么影响？」。展开消息下方的依据，查看命中的演示卡片。
2. 把下面的模拟数值保存为 UTF-8 编码的 `sample.csv`，点击「＋ 表格」，输入「拟合米氏方程」。
3. 观察曲线与数据点。这里的数值来自教学示例，单组数据不能区分不同的抑制类型。

```csv
S_mM,v_umol_min
1,20
2,33
4,50
8,67
16,80
```

## 能力与依赖

| 使用场景 | 能做什么 | 所需条件 |
| --- | --- | --- |
| 离线体验 | 关键词命中、简单追问、两列数据分析与绘图 | 安装依赖即可 |
| 工具问答 | 选择工具、调用计算、检索 PubMed、生成导图与报告 | 配置支持工具调用的模型，文献检索需要联网 |
| 自带教材 | 查找正文和图片，保留页码与资料编号 | 自备有权使用的资料，按约定格式组织 |
| 混合检索 | BM25 与向量召回、RRF、重排、章节补选、缺口补检 | 兼容的索引、Qdrant、Embedding 和 Reranker 服务 |

模型设置见 [.env.example](.env.example)。仅填写自己的配置，切勿提交密钥。直接运行离线示例不调用语言模型，无法据此判断完整检索效果。完整版依赖已有的教材处理产物，仓库不包含从任意 PDF 一键构建全量索引的流水线。

## 一轮回答如何产生

```mermaid
flowchart LR
    Q[问题与当前会话] --> R{任务路由}
    R -->|直接回答或拒答| A[显示答复]
    R -->|知识问题| K[教材检索工具]
    R -->|分析与导出| M[MCP 工具]
    K --> H[混合召回与排序]
    H --> E{证据充分吗}
    E -->|有缺口且未到上限| H
    E -->|结束检索| G[模型整合]
    M --> G
    G --> A
```

- **检索** · 根据问题与选项构建查询，融合关键词和向量排名，结合模型排序与章节信息选择证据。补检上限为三轮。
- **会话** · 近四轮保留限长文本，更早内容截取为摘要。计算工具读取当前会话最近一次上传的表格。
- **工具** · 通过标准输入输出连接 MCP。外层采用有界工具循环，内部检索由 LangGraph 编排。计算使用固定函数，模型不执行任意代码。
- **核对** · 检索路径检查引用编号并使用模型复核。网页保留证据、教材图、计算结果和 PMID，方便人工查证。

## 项目导航

| 目录 | 阅读入口 |
| --- | --- |
| [app/api](app/api) · [frontend](frontend) | HTTP 接口、流式对话与单次问答 |
| [app/memory](app/memory) · [app/guardrails](app/guardrails) | 历史隔离、规则路由与工具权限 |
| [app/retrieval](app/retrieval) · [app/core](app/core) | 召回、图文关联、流程、缓存与监控 |
| [app/agents](app/agents) · [app/mcp](app/mcp) | 模型决策、MCP 客户端与服务端 |
| [app/tools](app/tools) · [app/providers](app/providers) | 科学计算、报告导出与模型适配 |
| [tests](tests) · [deploy](deploy) | 离线测试和 Prometheus 配置 |

运行 `python -m unittest discover -s tests` 检查本地功能。测试使用合成输入，不需要私有教材。

## 使用边界与致谢

本工具面向本机单用户，默认将历史与导出文件保存在 `.run/`。联网模式可能把问题、检索片段、图片和工具结果发送给模型提供方。PubMed 返回题录，不代表已阅读全文。请勿将服务直接暴露到公网。

检索设计参考 [JEen-wang/Adaptive-rag](https://github.com/JEen-wang/Adaptive-rag/tree/2a12a62382a8c3ec033fa9a5b19b9b23b8780ab8)。复用的离线指标与适配后的 RRF 代码位于 [upstream](upstream)，保留[原始 MIT 许可](upstream/LICENSE)。该许可仅覆盖对应的上游代码。
