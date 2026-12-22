# 从用户问题到教材证据

[返回首页](../README.md)

## 运行方式

默认端口为 18741。网页调用 `POST /chat` 获取 NDJSON 事件流，每个事件由类型和载荷组成。路由决策、工具启动、模型文本和最终消息分别对应 `route`、`tool`、`token` 和 `done`。每段对话使用独立的随机 ID，刷新后通过浏览器本地列表恢复。

离线模式下，规则直接处理卡片查询和数据绘图。它不运行多跳检索，也不会下载任何模型。要使用工具问答，请复制 `.env.example` 为 `.env`，设置 `BIORAG_API_KEY`、`BIORAG_MODEL` 和 `BIORAG_URL`。需使用支持 chat completions、流式工具调用、JSON 输出与 thinking 参数的端点。图片功能还需要模型支持图像输入。不同厂商可能需要修改 [模型适配器](../app/providers)。

## 自带语料

将 `BIO_KB` 指向自行准备的目录。最小输入为 `chunks/b01.jsonl`，每行对应一条 UTF-8 JSON 记录。下例是格式示意，正文请替换为你有权使用的内容。

```json
{"chunk_id":"b01-p0001_b0001","title":"示例笔记","locator":{"pdf_page":1},"text":"在这里填写正文。"}
```

| 相对路径 | 用途 |
| --- | --- |
| chunks/b*.jsonl | 标题、正文、唯一段落 ID 和 PDF 页码 |
| 关键词/textbooks.sqlite | 可选 SQLite FTS5 库，表结构见 [portable.py](../app/retrieval/portable.py) |
| figures/links.json | 段落 ID 映射到图像列表，每项含 file、label、page、book |
| figures/ | 本地授权图片，file 为文件名 |
| biology_kb/chapter_terms.json | 可选章节词表，每条记录包含书号、起止页和叶节点词列表 |
| 索引验收.json | 完整向量检索使用的 index_fingerprint |

无 FTS5 索引时使用词片段重合排序，仅适合小型语料。混合路径要求与 [adaptive.py](../app/retrieval/adaptive.py) 约定一致的 Qdrant 版本清单，包括每本书的 revision 和向量空间指纹。仅有文本无法启动这一分支。获取证据失败时教材工具可降级为本地检索。

## 完整模式的服务约定

| 端口 | 组件 | 契约 |
| --- | --- | --- |
| 18096 | Embedding | POST /v1/embeddings，Qwen3-Embedding-8B，4096 维 |
| 18097 | Reranker | POST /rerank，输入 query 与 documents，返回同序 scores |
| 16347 | Qdrant | 由 BIO_COLLECTION 指定集合 |
| 16379 | Redis | 可选。向量候选 ID 缓存 30 分钟，失效时回源 |
| 18741 | Web | /health 返回应用状态，/metrics 可供 Prometheus 抓取 |

完整模式使用 RRF 融合词法和向量排名，经重排及章节补选取证。LangGraph 在证据不足时允许改写问题，至多三轮。检索结果准确性仍需结合实际语料验证。章节导图补选与回答阶段生成的知识导图是两项不同功能。

## 隐私与部署

仅适合在可信本机运行。服务没有多用户鉴权。历史、上传表格的数值和报告保存在 .run 中，Docker 使用本地命名卷。网页不会自动删除这些文件。在对话内删除可同时移除该会话记录和关联生成文件。不要上传包含个人信息的材料。使用外部服务前应确认数据再分发权限。
