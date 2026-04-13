normalize / transform 这一层具体做什么

这一层不是“再 OCR 一遍”，也不是“开始抽业务字段”。
它的核心目标只有一句话：

把 OCR 原始结果，整理成一个统一、干净、可复用的文档中间表示。

具体来说，建议做这 8 件事。

1. 提取有效页面信息

从 Paddle 原始结果里提取：

页码
页面宽高
页面标题
页级元数据

例如：

{
"pageNo": 1,
"width": 3496,
"height": 2420,
"title": "模具规格书"
} 2. 统一 block 结构

把所有 block 统一成标准格式，不要直接保留 Paddle 那套命名。

例如把：

block_label
block_content
block_bbox
block_order

转成：

{
"id": "p1_b2",
"pageNo": 1,
"type": "table",
"text": null,
"html": "<table>...</table>",
"bbox": [2, 217, 1558, 2419],
"order": 2,
"score": 0.954
}

这样后续代码更统一。

3. 把 markdown / html / text 分流

你的 OCR 结果里现在有：

markdownText
block_content
table html

这一层要做的不是全部混一起，而是拆清楚：

文本块走 text
表格块走 html
图片块走 imageRef

例如：

{
"type": "text",
"text": "版本: A"
}
{
"type": "table",
"html": "<table>...</table>"
} 4. 补充 score / bbox / source 信息

这个很重要。

每个 block 最好保留：

来源页码
bbox
score
原始 block id

因为以后：

前端要高亮原文
规则要知道来源位置
LLM 抽完字段后你想反查来源

都需要这些信息。

5. 清洗噪声

这一层要过滤一些无关内容，比如：

header
footer
页码
下载链接
本地路径
临时 URL

比如你现在结果里这些字段：

sourceUrl
localPath
publicUrl
storageDir

对抽取没用，就不该进标准文档对象。

6. 做轻度阅读顺序整理

Paddle 已经给了一些 order，但不一定所有 block 都有。
你这里可以做一些轻处理：

优先按 block_order
没有 order 时按 y1 -> x1 排序
文本块和表格块保持页面内顺序

这样后面喂给 LLM 时，上下文更自然。

7. 识别文档类型 hint

这一层可以做一个轻量 docTypeHint，不是最终分类也没关系。

比如：

标题含“模具规格书” → mold_specification
含 “BOM” → bom
含 “报价单” → quotation

这个 hint 后面会影响：

用哪套规则
用哪套 schema
用哪套 prompt 8. 生成适合后续抽取的视图

这一层最好产出两种视图：

视图 A：结构化视图

给规则和前端用

{
"pages": [...],
"blocks": [...],
"tables": [...]
}
视图 B：LLM 视图

给大模型用，尽量精简

{
"docTypeHint": "mold_specification",
"title": "模具规格书",
"texts": [
"版本: A",
"日期：2024-08-16",
"审批日期：2024-08-16"
],
"tables": [
"<table>...</table>",
"<table>...</table>"
]
}

注意：
给 LLM 的输入，不一定等于你完整的 document 对象。

这一层不该做什么

这是重点。

不要在 transform 层做这些事

1. 不要做太重的业务抽取

比如不要在这层直接写：

moldNo = ...
productName = ...

这是 extraction 层的事。

2. 不要写 prompt

prompt 属于 LLM 抽取层。

3. 不要直接写数据库

transform 层应该纯一些，输入 raw，输出 normalized document。

4. 不要绑死某个文档类型

它应该是通用层，不是 bom_transform.py、quotation_transform.py 这种业务层。
