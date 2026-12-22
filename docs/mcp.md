# MCP 工具接入

[返回首页](../README.md)

在仓库根目录激活 Python 环境，运行 `python -m app.mcp.bio_mcp`。这是 stdio 服务，等待客户端发起 MCP 握手，无需开启 HTTP 端口。外部客户端应以仓库根目录为工作目录，使用该环境的 Python 解释器。若客户端不支持设置工作目录，可把仓库根目录加入该进程的 PYTHONPATH。密钥从本机环境读取。

```json
{
  "mcpServers": {
    "biorag": {
      "command": "python",
      "args": ["-m", "app.mcp.bio_mcp"]
    }
  }
}
```

| 工具 | 输入与结果 |
| --- | --- |
| search_textbooks | 中文问题 → 教材段落、页码、检索方式 |
| search_textbook_figures | 主题或图号、可选书名 → 关联插图 |
| scientific_calculator | 公式和参数 → 米氏反应速率、基因频率、种群增长或球体表面积体积比 |
| analyze_data | 两列数值、可选 fit → 描述统计和米氏拟合 |
| plot_chart | 两列数值 → 散点或拟合曲线 PNG |
| generate_mindmap | 主题与分支 → 知识导图 PNG |
| search_pubmed | 英文检索词 → 题名、期刊、PMID、DOI 和链接 |
| export_report | 标题、概述与会话材料 → PDF |

传给 scientific_calculator 的示例参数如下。Km 与底物浓度应先换算成相同单位。

```json
{"formula":"michaelis_menten","parameters":{"km":2,"vmax":100,"substrate":5}}
```

预期速率约为 71.43，单位与 vmax 一致。文件可通过 `biorag://reports/{filename}` 读取。中文图表需要本机中文字体，相关路径见 [tool_data.py](../app/tools/tool_data.py)。

网页把用户输入、工具结果和模型回答串联起来。工作进程串行复用，空闲后退出。独立 MCP 客户端需要自行约束权限，网页中的关键词过滤并非独立服务的安全边界。
