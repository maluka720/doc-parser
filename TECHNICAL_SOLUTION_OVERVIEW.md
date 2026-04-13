# 文档解析与字段提取技术方案说明

## 1. 方案目标

本方案用于把客户上传的 PDF / 图片类文档，自动转换为可落库的结构化字段，并返回给前端做人工审核与导入。

当前系统已经形成一条完整链路：

1. 前端上传文档到 `ocr-server`
2. `ocr-server` 调用 PaddleOCR 完成版面解析
3. `ocr-server` 将 OCR 原始结果标准化为统一中间结构
4. `ocr-server` 调用 `llm-server`
5. `llm-server` 根据 `rules/*.ts` 中定义的字段规则，调用 Qwen 大模型提取目标字段
6. `llm-server` 严格按字段规则返回 `fields`
7. `ocr-server` 将 OCR 结果 + 字段提取结果一并返回前端
8. 前端展示 `extractionResult.fields`，人工确认后导入业务系统

这个设计把“文档识别”和“字段理解”拆成两层，便于后续扩展更多文档类型。

---

## 2. 总体架构

```text
前端
  |
  | POST /api/v1/documents/parse (multipart/form-data)
  v
ocr-server (FastAPI)
  |- 文件校验 / 类型识别
  |- PaddleOCR 调用
  |- Markdown / 图片落盘
  |- normalize
  |- transform
  |- 调用 llm-server
  v
llm-server (FastAPI)
  |- 识别文档类型对应规则
  |- 加载 rules/*.ts 字段定义
  |- 组装 Prompt
  |- 调用 Qwen
  |- 按规则裁剪 / 校验 / 补 missingFields
  v
ocr-server
  |- 合并 extractionResult
  v
前端
  |- 展示 extractionResult.fields
  |- 调用业务保存接口 updateMoldDetail
```

架构职责边界：

- `ocr-server` 负责“看懂页面结构”
- `llm-server` 负责“理解业务字段含义”
- `rules` 负责“定义到底要抽什么字段”

这样做的好处是：

- OCR 模型替换时，不影响字段规则层
- 大模型替换时，不影响 OCR 标准化层
- 新增文档类型时，只需增加规则文件，并补充文档类型识别即可

---

## 3. 目录与模块说明

### 3.1 ocr-server

关键目录：

```text
ocr-server/
├─ app.py
├─ ocr_service/
│  ├─ main.py
│  ├─ config.py
│  ├─ api/routes/ocr.py
│  ├─ services/document_parser.py
│  ├─ clients/paddle_client.py
│  ├─ clients/llm_client.py
│  ├─ transforms/normalize.py
│  ├─ transforms/transform.py
│  └─ schemas/
```

核心职责：

- 接收上传文件
- 调用 PaddleOCR
- 把原始 OCR 结果整理成统一结构
- 为大模型提供更稳定、更轻量的输入
- 统一对外返回解析结果

### 3.2 llm-server

关键目录：

```text
llm-server/
├─ app.py
├─ llm_service/
│  ├─ main.py
│  ├─ config.py
│  ├─ service.py
│  ├─ prompts.py
│  ├─ rules.py
│  ├─ presets.py
│  ├─ utils.py
│  └─ schemas.py
```

核心职责：

- 根据文档类型选择字段规则
- 调用大模型做字段抽取
- 对模型返回结果进行二次校验与裁剪
- 确保最终只返回规则中允许的字段

### 3.3 rules

关键目录：

```text
rules/
└─ mold.ts
```

核心职责：

- 定义每类文档最终要抽取和落库的字段
- 为后续新增文档类型提供统一入口

规则文件是整条链路里的“业务契约层”。

---

## 4. 端到端处理流程

### 第一步：前端上传文档

前端以 `multipart/form-data` 调用：

- `POST /api/v1/documents/parse`

表单中包含：

- 文件本体
- 文件类型
- 是否保存 Markdown / 图片资源
- 是否返回 OCR 原始结果
- 是否开启字段抽取

### 第二步：ocr-server 调用 PaddleOCR

`ocr-server` 在 `document_parser.py` 中完成：

- 文件大小校验
- PDF / 图片类型识别
- 文件二进制转 Base64
- 调用 PaddleOCR 上游 `layout-parsing` 接口

PaddleOCR 返回的核心内容包括：

- 页面级 markdown
- 结构化块列表 `parsing_res_list`
- 检测框 `layout_det_res`
- 输出图片资源 `outputImages`

### 第三步：OCR 原始结果标准化

`normalize.py` 的目标是把 PaddleOCR 不稳定、偏模型输出风格的数据，转成项目内部稳定的数据结构 `NormalizedDocument`。

标准化后包含：

- `pages`
  页级基础信息，如页码、宽高、标题、元数据
- `blocks`
  统一的 block 列表，类型包括 `title / text / table / image / other`
- `tables`
  从 block 中抽出的表格视图，便于大模型重点消费

该层做了几件关键事：

- 过滤 header / footer / footnote 等噪声块
- 统一 `bbox`、`score`、`source`
- 统一 `block id`
- 整理阅读顺序
- 保留溯源信息 `rawBlockId / rawBlockLabel / groupId / polygonPoints`

这一步的意义是：

- 屏蔽上游 OCR 返回结构的复杂性
- 为后续规则抽取与模型调用提供稳定输入

### 第四步：生成 LLM 视图

`transform.py` 在标准化结果上继续生成：

- `docTypeHint`
- `llmView`

其中：

- `docTypeHint` 用于做文档类型识别，例如：
  - 包含“模具规格书” -> `mold_specification`
  - 包含 `BOM` -> `bom`
  - 包含“报价单” -> `quotation`
- `llmView` 是给大模型的轻量输入，包含：
  - `title`
  - `texts`
  - `tables`

设计意图：

- 大模型不需要吃完整 OCR 原始包
- 只提供最有价值的文本和表格信息，降低噪声和 token 成本

### 第五步：ocr-server 调用 llm-server

`ocr-server` 通过 `clients/llm_client.py` 调用：

- `POST /api/v1/documents/extract`

传递的主要数据包括：

- `requestId`
- `filename`
- `docTypeHint`
- `normalizedDocument`
- `llmView`
- `preset`（默认 `auto`）

### 第六步：llm-server 解析规则并调用大模型

`llm-server` 内部处理逻辑：

1. 根据 `preset` 或 `docTypeHint` 选择规则
2. 从 `rules/*.ts` 中加载字段定义
3. 生成字段 schema
4. 把字段规则、schema、OCR 数据一起组装进 Prompt
5. 调用 Qwen 模型
6. 解析模型返回 JSON
7. 严格按 schema 进行裁剪、类型清洗、缺失字段补全

### 第七步：只返回规则允许的字段

最终返回结构固定为：

```json
{
  "requestId": "...",
  "filename": "...",
  "docTypeHint": "mold_specification",
  "preset": "mold",
  "fields": {
    "moldName": "...",
    "customerStandardCode": "..."
  },
  "missingFields": ["productWeight"],
  "reasoningSummary": "...",
  "rawModelText": null
}
```

关键约束：

- `fields` 里只能出现规则文件定义的字段
- 不允许返回额外字段
- 缺失字段统一通过 `missingFields` 表达
- 字段值无法确认时返回 `null`

### 第八步：ocr-server 汇总后返回前端

`ocr-server` 最终响应包含：

- `pages`
- `meta`
- `normalizedDocument`
- `llmView`
- `extractionResult`
- `extractionError`
- `rawResult`（可选）

前端实际展示和导入使用的是：

- `extractionResult.fields`

---

## 5. 字段规则机制

### 5.1 规则文件结构

当前 `rules/mold.ts` 的结构本质上是字段定义列表，每个字段包含：

- `field`：字段编码
- `label`：字段中文名
- `alias`：文档中可能出现的别名
- `type`：字段类型

示例：

```ts
{
  field: "moldName",
  label: "模具名称",
  alias: ["模具名称", "产品名称"],
  type: "string"
}
```

### 5.2 llm-server 如何消费规则

`llm_service/rules.py` 会：

- 读取 `rules` 目录下所有 `.ts` 文件
- 解析字段列表
- 自动构造成 JSON Schema
- 生成规则别名匹配逻辑
- 把规则名与 `docTypeHint` 做映射

例如：

- `mold_specification` 会匹配到 `mold.ts`
- 最终 `preset` 返回为 `mold`

### 5.3 为什么要有规则层

如果没有规则层，大模型容易出现以下问题：

- 返回字段名不稳定
- 返回多余字段
- 字段层级不一致
- 同义词太多，难以直接落库

规则层的作用是把“模型理解能力”约束成“系统可落库能力”。

---

## 6. 核心数据结构

### 6.1 OCR 标准化文档 `NormalizedDocument`

用于承接 OCR 原始结果，适合作为内部统一中间层。

核心字段：

- `title`
- `docTypeHint`
- `pages[]`
- `blocks[]`
- `tables[]`

### 6.2 LLM 输入视图 `LLMDocumentView`

用于给大模型做轻量输入。

核心字段：

- `title`
- `texts[]`
- `tables[]`

### 6.3 最终提取结果 `ExtractDocumentResponse`

用于给前端和业务系统消费。

核心字段：

- `fields`
- `missingFields`
- `reasoningSummary`

---

## 7. API 说明

### 7.1 OCR 服务

- `GET /health`
- `POST /api/v1/documents/parse`

其中 `parse` 是前端唯一需要调用的主入口。

### 7.2 LLM 服务

- `GET /health`
- `GET /api/v1/presets`
- `POST /api/v1/documents/extract`

其中 `extract` 通常不直接给前端调用，而是由 `ocr-server` 内部调用。

---

## 8. 异常与容错设计

### 8.1 OCR 异常

如果 PaddleOCR 调用失败，`ocr-server` 直接返回错误。

典型情况：

- Token 未配置
- 上游超时
- 上游返回非 JSON
- 上传文件超限或类型不支持

### 8.2 LLM 异常

如果 `llm-server` 调用失败，`ocr-server` 不会让整个 OCR 请求失败，而是：

- `normalizedDocument`、`llmView` 仍然返回
- `extractionResult` 为空
- `extractionError` 返回错误详情

这样可以保证：

- OCR 能力和字段抽取能力相互解耦
- 即使大模型短时异常，也不影响文档解析能力

### 8.3 模型输出异常

`llm-server` 对模型输出做了二次兜底：

- 必须能解析为 JSON
- 必须包含 `fields`
- 只允许保留规则里存在的字段
- 自动补 `missingFields`

这一步避免了模型自由发挥导致的系统不稳定。

---

## 9. 配置与部署说明

### 9.1 ocr-server 关键配置

- `PADDLE_OCR_API_URL`
- `PADDLE_OCR_API_TOKEN`
- `OCR_APP_PORT`
- `OCR_STORAGE_DIR`
- `LLM_API_URL`
- `OCR_EXTRACT_FIELDS`
- `OCR_LLM_PRESET`

### 9.2 llm-server 关键配置

- `DASHSCOPE_API_KEY`
- `QWEN_MODEL`
- `QWEN_BASE_URL`
- `LLM_APP_PORT`
- `LLM_RULES_DIR`

### 9.3 运行方式

当前两个服务均采用 FastAPI + Uvicorn：

- `ocr-server` 默认端口 `8000`
- `llm-server` 默认端口 `8100`

推荐部署方式：

- 两个服务独立部署
- 通过内网 HTTP 通讯
- 配置独立日志与健康检查
- 由前端只访问 `ocr-server`

---

## 10. 当前方案的业务价值

对于客户：

- 可以快速理解“上传文档后，系统如何自动提取业务字段”
- 支持人工审核，不是黑盒直接入库
- 支持逐步扩展到更多文档类型

对于同事：

- OCR、规则、LLM 三层职责清晰
- 增加新文档类型时改动范围可控
- 前后端接口稳定，便于联调
- 问题定位路径清晰：上传问题看 OCR，字段问题看 rules/LLM

---

## 11. 后续扩展建议

### 11.1 新增文档类型

建议新增流程：

1. 在 `rules/` 下新增新的规则文件，例如 `bom.ts`
2. 在 `transform.py` 中补充对应 `docTypeHint` 识别规则
3. 让 `llm-server` 自动匹配到该规则文件
4. 前端继续沿用同一个 OCR 主接口

### 11.2 增强字段质量

可以继续增强：

- 增加字段级置信度
- 增加字段来源定位信息
- 增加规则校验器，如必填字段、正则格式、枚举值
- 增加 OCR 表格纠错与字段后处理逻辑

### 11.3 增强生产可用性

建议后续补充：

- 请求日志与 traceId
- 解析任务持久化
- 重试机制
- 队列化处理长文档
- 模型降级策略

---

## 12. 一句话总结

这套方案本质上是一个“三层解耦”的文档理解系统：

- `ocr-server` 解决“文档看见什么”
- `rules` 解决“业务到底要什么”
- `llm-server` 解决“如何把文档内容映射成业务字段”

最终输出给前端的是可审核、可导入、可扩展的结构化字段结果，而不是只停留在 OCR 文本层。
