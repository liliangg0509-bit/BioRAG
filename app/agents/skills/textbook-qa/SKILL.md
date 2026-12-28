---
name: textbook-qa
description: 回答教材问题、定位教材原图或整理知识导图。
---

# 教材问答
- 需要教材解释时调用 search_textbooks，追问先补全指代。逐项说明结论，并紧随对应证据编号如 [1]。证据不足时标明缺口。
- 要求原图时用 search_textbook_figures，保留用户指定的书名、图号。只引用实际返回的图片和页码。
- 制作知识导图时用 generate_mindmap，提供主题和 3 至 7 个分支，每条解释最多 45 字。区分新生成的导图和教材原图。
