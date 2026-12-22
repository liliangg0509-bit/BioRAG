![BioRAG](docs/cover.svg)

# BioRAG · A biology evidence workbench

[中文](README.md) · [Architecture](docs/architecture.md) · [MCP](docs/mcp.md)

Ask a textbook question, inspect the source passages, fit a curve to an uploaded table and collect the results in a report. The interface and prompts are primarily in Chinese.

## Run locally

```bash
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.lock
python -m app
```

Open [the local app](http://127.0.0.1:18741/). Alternatively, run `docker compose up --build` for the offline demo. Try “什么是竞争性抑制？” or upload the [synthetic CSV example](README.md#两分钟体验) and ask “拟合米氏方程”.

**What is included** — Three original demonstration notes, a local retrieval fallback, numerical tools, tests, a chat UI, eight MCP tools and the retrieval workflow.

**What you supply** — Model credentials for tool calling and generation, network access for PubMed, and authorized materials for textbook search. Full hybrid retrieval needs compatible Qdrant metadata, embeddings and reranking services. The private corpus, indexes, user history and credentials are excluded.

Keep the web app on a trusted local machine. Connected mode can send questions, images and retrieved passages to third-party providers. Run `python -m unittest discover -s tests` without credentials.

## Attribution

The ranking fusion adapter and evaluation functions in [upstream](upstream) derive from [Adaptive-RAG](https://github.com/JEen-wang/Adaptive-rag/tree/2a12a62382a8c3ec033fa9a5b19b9b23b8780ab8). Their [MIT license](upstream/LICENSE) is included.
