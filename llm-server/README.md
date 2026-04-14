# LLM Web Service

`llm-server` 负责“把内容变成业务字段”：

- 根据 `rules/*.ts` 里定义的字段规则理解文档语义
- 从 OCR 的文本和表格中提取出目标字段
- 严格按规则返回 `fields`
- 补 `missingFields`，给前端人工审核

它本质上解决的是“系统到底要录哪些字段，以及这些字段对应文档里的哪一段内容”。

## 环境变量约定

推荐把配置分成两层：

- `.env`
  提交到仓库，放安全默认值
- `.env.local`
  只保留在本地，放真实 `DASHSCOPE_API_KEY` 等敏感信息

服务启动时会按这个优先级读取配置：

1. 系统环境变量
2. `.env.local`
3. `.env`

`.env.example` 只作为字段模板参考，不参与运行时加载。

首次使用时：

```bash
cd llm-server
copy .env .env.local
```

然后只在 `.env.local` 里填写真实密钥。
