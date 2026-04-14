# 文档解析、字段提取与人工审核技术方案说明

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
8. 前端展示 `extractionResult.fields`，支持人工校正后再导入业务系统

该设计把“文档识别”“字段抽取”“人工审核”拆成明确阶段，便于后续扩展更多文档类型和更多业务字段。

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
  |- 人工校正
  |- 调用业务保存接口 updateMoldDetail
```

架构职责边界：

- `ocr-server` 负责“看懂页面结构”
- `llm-server` 负责“理解业务字段含义并按规则输出”
- `rules` 负责“定义到底要抽什么字段”
- 前端负责“人工审核与最终导入”

这样做的好处是：

- OCR 模型替换时，不影响字段规则层
- 大模型替换时，不影响 OCR 标准化层
- 新增文档类型时，只需增加规则文件，并补充文档类型识别即可
- 前后端对接只依赖稳定的 `extractionResult.fields`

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
- 定义字段的中文名、别名和基础类型
- 为后续新增文档类型提供统一入口

规则文件是整条链路里的“业务契约层”。

### 3.4 前端导入与审核层

关键位置：

```text
honeycom-ui/
└─ src/views/mold/product/components/DocumentImportDialog.vue
```

核心职责：

- 上传文档到 `ocr-server`
- 预览 PDF / 图片
- 展示结构化字段结果
- 支持人工校正字段值
- 调用业务接口导入最终字段

---

## 4. 端到端处理流程

### 第一步：前端上传文档

前端以 `multipart/form-data` 调用：

- `POST /api/v1/documents/parse`

当前前端实际透传给 OCR 的核心参数是：

- 文件本体
- 文件类型
- 是否保存 Markdown / 图片资源
- 是否启用版面方向识别
- 是否启用文档去扭曲
- 是否启用图表识别

为了避免业务用户理解成本过高，这些 OCR 增强参数目前已经在前端内部固定，不再直接暴露给用户勾选。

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

### 第九步：前端人工审核与导入

前端当前已经支持：

- 展示字段提取结果
- 根据字段结果生成可编辑表单区
- 用中文字段名 + 字段编码展示字段
- 人工修改字段值
- 恢复为模型原始抽取结果
- 导入业务接口 `updateMoldDetail`

也就是说，当前前端已经不是“只读 JSON”，而是“可人工修正后再导入”的审核模式。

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

### 5.4 当前规则层能力边界

当前规则层已经实现：

- 字段定义
- 字段别名提示
- 字段类型定义
- 文档类型到规则的自动匹配
- 模型输出字段的强约束与裁剪

当前规则层尚未直接承载：

- 主数据映射能力
- 下拉选项数据源配置
- 人员 / 部门 / 枚举的实体匹配策略

这部分能力属于后续的 `mapping` 层设计，见第 7 章。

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

### 6.4 当前人工审核对象

前端人工审核当前以 `fields` 为核心：

- `fields`：可编辑的最终字段值
- `missingFields`：帮助识别当前缺失项
- `reasoningSummary`：可用于辅助人工理解模型依据

当前导入业务系统时，真正使用的是人工修改后的 `fields`。

---

## 7. Mapping 层设计方案（规划中，尚未开发）

### 7.1 为什么需要 Mapping 层

像“制作部门”“项目工程师”“负责人”等字段，文档里通常出现的是可读文本，例如：

- `医疗二部`
- `王立俊`

但业务系统最终落库时通常需要的是：

- 部门 `id`
- 用户 `id`
- 枚举值编码

因此，单纯做 OCR + LLM 文本抽取还不够，需要增加一层“文本到主数据实体”的映射能力。

### 7.2 推荐的分层位置

推荐把 `mapping` 放在最后一步，也就是：

```text
OCR -> normalize -> transform -> LLM extract -> mapping -> review -> save
```

原因：

- Mapping 依赖的是已经抽取出的结构化字段值，而不是整篇文档原文
- 可以避免让 OCR / LLM 直接猜 id
- 这层可以单独重跑，不需要重复 OCR 或大模型调用
- 更利于人工审核和审计追踪

### 7.3 Mapping 层的职责

Mapping 层负责：

- 根据字段配置识别哪些字段需要做主数据映射
- 调用部门、人员、字典等数据源查询接口
- 对抽取出的文本值做标准化与匹配
- 输出 `id + label + matchStatus + confidence + candidates`
- 为前端人工审核提供可选候选数据

### 7.4 推荐的字段配置扩展方式

建议后续把规则文件扩展成“三类信息合一”的配置：

1. 抽取定义
- 字段编码
- 中文名
- 别名
- 基础类型

2. 映射定义
- 是否需要主数据映射
- 数据源类型，如 `department / staff / enum`
- 匹配方式，如 `exact_then_fuzzy`
- 依赖字段，如先匹配部门再缩小人员候选

3. 审核渲染定义
- 前端组件类型，如 `input / select / department-select / user-select`
- 是否允许编辑
- 是否必填

示意结构：

```ts
{
  field: "productionDepartment",
  label: "制作部门",
  alias: ["制作部门"],
  type: "string",
  mapping: {
    kind: "entity",
    dataSource: "department",
    matcher: "exact_then_fuzzy",
    valueMode: "id-label"
  },
  review: {
    component: "department-select",
    editable: true
  }
}
```

### 7.5 为什么不建议在规则里直接写真实接口 URL

不建议在规则文件里直接写：

- `/api/admin/dept/list`
- `/api/admin/user/search`

更推荐写成：

- `dataSource: "department"`
- `dataSource: "staff"`

然后由后端 mapping 层内部维护：

- 数据源标识到实际接口的映射
- 查询参数拼装
- 匹配算法
- 返回候选项格式

这样做的好处是：

- 规则层只关注业务含义，不关心底层 HTTP 细节
- 接口变更时，不需要修改规则文件
- 配置更稳定，也更容易复用

### 7.6 推荐的匹配流程

针对部门、人员这类字段，推荐按以下顺序处理：

1. 文本标准化
- 去除首尾空格
- 全半角统一
- OCR 常见错字替换
- 名称格式清洗

2. 精确匹配
- 名称精确一致
- 编号精确一致
- 别名精确一致

3. 上下文约束匹配
- 按租户过滤
- 按部门过滤人员候选
- 按在职状态过滤

4. 模糊匹配
- 编辑距离
- 拼音近似
- 包含关系
- 常见 OCR 混淆纠正后的匹配

### 7.7 推荐的 Mapping 结果结构

不要只返回一个最终 id，建议返回完整的匹配结果对象：

```json
{
  "productionDepartment": {
    "rawValue": "医疗二部",
    "mapped": {
      "id": "dept_1024",
      "label": "医疗二部"
    },
    "matchStatus": "matched",
    "confidence": 0.99,
    "candidates": []
  }
}
```

模糊匹配时：

```json
{
  "projectEngineer": {
    "rawValue": "王立俊",
    "mapped": null,
    "matchStatus": "ambiguous",
    "confidence": 0.62,
    "candidates": [
      { "id": "u_1", "label": "王立俊", "extra": "医疗二部" },
      { "id": "u_2", "label": "王立俊", "extra": "研发一部" }
    ]
  }
}
```

### 7.8 前端如何消费 Mapping 结果

如果后续引入 Mapping 层，前端人工审核页可以根据字段配置自动渲染：

- 普通文本字段 -> 输入框
- 数字字段 -> 数字输入框
- 枚举字段 -> 下拉框
- 部门字段 -> 部门选择器
- 人员字段 -> 人员搜索选择器

对于 Mapping 状态：

- `matched`：直接显示已命中的结果
- `ambiguous`：展示候选列表让用户选择
- `unmatched`：允许用户手动搜索并补选

### 7.9 当前状态说明

截至当前版本：

- Mapping 层尚未开发
- 当前系统只做“字段文本抽取 + 人工修改 + 导入”
- 所有字段目前仍按普通值进行人工审核

但文档、规则和前端审核思路已经为 Mapping 层预留了清晰扩展方向。

---

## 8. API 说明

### 8.1 OCR 服务

- `GET /health`
- `POST /api/v1/documents/parse`

其中 `parse` 是前端唯一需要调用的主入口。

当前该接口返回：

- OCR 页级结果
- 标准化结果
- LLM 视图
- 字段提取结果
- 字段提取异常信息

### 8.2 LLM 服务

- `GET /health`
- `GET /api/v1/presets`
- `POST /api/v1/documents/extract`

其中 `extract` 通常不直接给前端调用，而是由 `ocr-server` 内部调用。

---

## 9. 前端交互与审核说明

### 9.1 当前弹窗能力

前端导入弹窗当前已经支持：

- 本地文件预览
- OCR / 字段提取加载态与进度反馈
- 结构化字段展示
- 人工校正字段值
- 恢复模型初始识别值
- 复制当前 JSON
- 导入业务系统

### 9.2 当前预览方式

当前前端预览策略是：

- `PDF`：使用浏览器原生 `iframe + blob URL` 预览
- `图片`：使用原生 `img + blob URL` 预览

这意味着：

- 图片预览不依赖额外插件
- PDF 预览依赖浏览器自身的 PDF 查看能力
- 当前没有接入 `pdf.js` 一类前端 PDF 渲染库

因此，当前 PDF 预览方案是“浏览器原生预览”，不是“服务端转图片”，也不是“安装额外插件”。

### 9.3 为什么 OCR 选项不再暴露给用户

前端原本曾经暴露过一些 OCR 调试与增强参数，例如：

- 保存 Markdown 和图片资源
- 返回原始 OCR 结果
- 版面方向识别
- 文档去扭曲
- 图表识别

这些参数本质上属于技术调优项，业务用户通常无法理解，也不适合作为业务操作项。因此当前前端策略是：

- 对用户隐藏这些选项
- 使用系统默认配置自动透传给 `ocr-server`

当前默认策略：

- 开启资源保存
- 开启版面方向识别
- 开启文档去扭曲
- 开启图表识别
- 不返回原始 OCR 大包

这样既保证识别质量，也避免前端交互复杂化。

---

## 10. 文件能力边界

### 10.1 当前支持的文件类型

当前 `ocr-server` 只支持：

- `PDF`
- 常见图片格式：`png / jpg / jpeg / bmp / webp / tif / tiff`

### 10.2 是否支持多页 PDF

支持。

原因是 `ocr-server` 会读取 PaddleOCR 返回的 `layoutParsingResults` 页数组，并逐页处理，最终按页返回 `pages[]` 和 `pageCount`。

因此，只要上游 PaddleOCR 能正确解析该 PDF 的多页内容，当前系统就能完成多页 PDF 的 OCR 与字段抽取。

### 10.3 为什么当前不支持 DOC / DOCX / PPT / PPTX

原因不是前端限制，而是整条 OCR 服务当前按“固定版面文档”设计：

- `PDF / 图片` 天然是固定版面，适合直接 OCR
- `DOC / DOCX / PPT / PPTX` 是可编辑 Office 文档，不是稳定版面
- 它们通常需要先转换成 PDF 或图片，才能复用当前 OCR 链路

所以当前不支持并不是因为技术上绝对做不到，而是因为当前架构还没有加入“Office 文档预处理 / 转换层”。

### 10.4 推荐的后续扩展方式

如果后续要支持：

- `doc / docx`
- `ppt / pptx`

建议新增一个预处理层：

```text
Office 文档 -> 转 PDF -> 进入现有 OCR / LLM 链路
```

也就是说，推荐扩展方式不是直接让 OCR 吃 Office 文件，而是先做格式转换，再走现有方案。

---

## 11. 异常与容错设计

### 11.1 OCR 异常

如果 PaddleOCR 调用失败，`ocr-server` 直接返回错误。

典型情况：

- Token 未配置
- 上游超时
- 上游返回非 JSON
- 上传文件超限或类型不支持

### 11.2 LLM 异常

如果 `llm-server` 调用失败，`ocr-server` 不会让整个 OCR 请求失败，而是：

- `normalizedDocument`、`llmView` 仍然返回
- `extractionResult` 为空
- `extractionError` 返回错误详情

这样可以保证：

- OCR 能力和字段抽取能力相互解耦
- 即使大模型短时异常，也不影响文档解析能力

### 11.3 模型输出异常

`llm-server` 对模型输出做了二次兜底：

- 必须能解析为 JSON
- 必须包含 `fields`
- 只允许保留规则里存在的字段
- 自动补 `missingFields`
- 按字段 schema 做类型清洗

这一步避免了模型自由发挥导致的系统不稳定。

---

## 12. 配置与部署说明

### 12.1 ocr-server 关键配置

- `PADDLE_OCR_API_URL`
- `PADDLE_OCR_API_TOKEN`
- `OCR_APP_PORT`
- `OCR_STORAGE_DIR`
- `LLM_API_URL`
- `OCR_EXTRACT_FIELDS`
- `OCR_LLM_PRESET`

### 12.2 llm-server 关键配置

- `DASHSCOPE_API_KEY`
- `QWEN_MODEL`
- `QWEN_BASE_URL`
- `LLM_APP_PORT`
- `LLM_RULES_DIR`

### 12.3 重启原则

推荐的运行维护原则：

- 只修改 `rules/*.ts` -> 重启 `llm-server`
- 修改 `llm-server` 代码 -> 重启 `llm-server`
- 修改 `ocr-server` 代码 -> 重启 `ocr-server`
- 如果修改了 `docTypeHint` 识别逻辑，也需要重启 `ocr-server`

原因是：

- 规则加载在 `llm-server` 内有缓存
- `ocr-server` 本身不直接解析 `rules/*.ts`
- `ocr-server` 只负责把结构化数据转发给 `llm-server`

### 12.4 运行方式

当前两个服务均采用 FastAPI + Uvicorn：

- `ocr-server` 默认端口 `8000`
- `llm-server` 默认端口 `8100`

推荐部署方式：

- 两个服务独立部署
- 通过内网 HTTP 通讯
- 配置独立日志与健康检查
- 由前端只访问 `ocr-server`

### 12.5 私有化部署总体原则

如果客户环境不允许调用云 API，整体方案仍然成立，但需要把两类外部能力替换为企业内网可控能力：

- OCR 能力：由公网 PaddleOCR API 替换为客户内网 OCR 推理服务
- LLM 能力：由 DashScope / Qwen 云服务替换为客户内网大模型推理服务

推荐的私有化架构如下：

```text
前端
  |
  v
ocr-server
  |- 调用内网 OCR 服务
  |- normalize / transform
  |- 调用 llm-server
  v
llm-server
  |- 调用内网大模型服务
  v
客户内网数据库 / 业务系统
```

私有化部署的核心目标不是改变业务链路，而是把“上游模型服务”从公网 SaaS 替换为客户内网服务，保持 `ocr-server -> llm-server -> 前端` 这条主链路不变。

### 12.6 ocr-server 私有化部署方案

#### 12.6.1 推荐方案

推荐在客户内网部署一个 OCR 推理服务，向 `ocr-server` 暴露 HTTP 接口，并尽量保持与当前 `PADDLE_OCR_API_URL` 所对应接口一致的请求 / 响应契约。

原因是：

- 当前 `ocr-server` 的 `PaddleOCRClient` 已经封装了固定请求格式
- 当前标准化层已经适配了现有 OCR 返回结构
- 如果内网 OCR 服务能保持同样契约，`ocr-server` 只需要改配置，不需要大改代码

也就是说，私有化 OCR 最稳妥的落地方式不是直接改业务链路，而是提供一个“内网 OCR 网关 / 推理服务”，让 `ocr-server` 继续按当前方式调用。

#### 12.6.2 当前代码可直接复用的配置项

`ocr-server` 当前已经支持通过配置切换上游 OCR 地址：

- `PADDLE_OCR_API_URL`
- `PADDLE_OCR_API_TOKEN`
- `OCR_REQUEST_TIMEOUT_SECONDS`
- `OCR_ASSET_DOWNLOAD_TIMEOUT_SECONDS`

因此，如果客户内网 OCR 服务具备：

- HTTP 接口
- Token 鉴权或兼容的访问控制
- 与当前请求体兼容的字段
- 与当前响应体兼容的结果结构

那么只需要修改 `.env` 中的 OCR 地址和鉴权信息即可切换到私有部署。

#### 12.6.3 当前 OCR 上游契约要求

当前 `ocr-server` 发送给上游 OCR 的核心请求体为：

- `file`：Base64 文件内容
- `fileType`：`0=PDF`、`1=图片`
- `useDocOrientationClassify`
- `useDocUnwarping`
- `useChartRecognition`

当前 `ocr-server` 期待上游响应中至少包含：

- `result.layoutParsingResults` 或等价页级解析结果
- 页级 markdown 内容
- `parsing_res_list` / 区块信息
- 图片资源 URL（如果需要下载并持久化资源）

另外，当前 `ocr-server` 会根据上游返回的资源 URL 再次下载 markdown 图片、版面图等文件。因此私有化 OCR 服务还需要满足以下至少一种条件：

- 返回客户内网可访问的资源 URL
- 或者在适配层中把资源下载逻辑改为直接消费内网返回的二进制 / 本地文件

#### 12.6.4 两种落地路径

路径 A：兼容当前接口契约

- 在客户内网部署 PaddleOCR / PP-Structure / PP-OCR-VL 推理服务
- 增加一层轻量网关，把请求 / 响应包装成当前 `ocr-server` 已适配的格式
- `ocr-server` 仅修改 `PADDLE_OCR_API_URL` 与鉴权配置

这是最推荐的方式，因为对现有业务代码影响最小。

路径 B：直接接入客户私有 OCR 引擎

- 直接部署客户选定的 OCR 推理框架
- 修改 `ocr_service/clients/paddle_client.py` 的调用方式
- 视返回结构差异，补充 `normalize.py` 的适配逻辑

这种方式也可行，但实施成本更高，因为要同步调整“上游调用层”和“结果标准化层”。

#### 12.6.5 私有化 OCR 的基础设施建议

如果客户文档量较大，建议：

- OCR 推理服务单独部署
- 使用 GPU 节点承载 OCR 模型
- OCR 模型服务和 `ocr-server` 通过内网通讯
- 存储目录挂载到独立磁盘或对象存储
- 对长文档和大文件增加队列 / 超时 / 并发控制

### 12.7 llm-server 私有化部署方案

#### 12.7.1 当前代码的兼容性结论

`llm-server` 当前使用的是 OpenAI Python SDK，但并不依赖 DashScope 特有协议，而是通过：

- `base_url`
- `api_key`
- `model`

去调用一个 OpenAI 兼容的 `chat.completions` 接口。

因此，从当前代码实现看，`llm-server` 对私有化部署是天然友好的。只要客户内网大模型服务提供 OpenAI 兼容接口，通常不需要改业务逻辑，只需要修改配置。

#### 12.7.2 可直接替换的配置项

当前 `llm-server` 可通过以下配置切换到私有大模型服务：

- `QWEN_BASE_URL`：改为客户内网模型网关地址
- `QWEN_MODEL`：改为内网部署的模型名称
- `DASHSCOPE_API_KEY`：改为内网模型服务访问令牌
- `QWEN_REQUEST_TIMEOUT_SECONDS`

尽管变量名仍叫 `DASHSCOPE_API_KEY`，但从代码行为上看，它本质上只是传给 OpenAI SDK 的 `api_key`。因此在私有化部署时，可以把它理解为“模型服务访问密钥”，不必限定为阿里云百炼 Key。

#### 12.7.3 推荐的私有大模型部署形态

推荐以下任一方式：

- 在客户内网部署支持 OpenAI 兼容协议的推理网关
- 采用 vLLM、SGLang、TGI 等推理服务并暴露兼容接口
- 在客户已有模型平台前增加一层 OpenAI 兼容适配网关

只要接口能兼容：

- `POST /chat/completions`
- `messages` 输入格式
- 标准 choices/message/content 输出格式

则 `llm-server` 可基本无缝切换。

#### 12.7.4 模型选型建议

如果继续使用 Qwen 系列模型做私有化部署，建议按文档复杂度和客户硬件条件选择：

- 中小规模场景：可部署较轻量指令模型，优先验证字段抽取质量
- 高准确率场景：优先部署更强的指令模型，并保留较低温度配置
- 高并发场景：将推理层做成独立服务，`llm-server` 只负责 Prompt、规则和后处理

无论采用哪种模型，只要最终输出稳定 JSON，并能遵守规则约束，`llm-server` 这层的业务逻辑都可以继续复用。

#### 12.7.5 如果客户不使用 OpenAI 兼容接口怎么办

如果客户自有模型平台不提供 OpenAI 兼容接口，建议优先增加一层“内网模型适配网关”，而不是直接侵入修改 `llm-server` 业务逻辑。

推荐顺序是：

1. 优先提供 OpenAI 兼容网关
2. 其次再考虑改 `llm_service/service.py` 的底层调用实现

原因是：

- 规则、Prompt、字段裁剪逻辑可以全部保留
- 后续模型替换成本更低
- 有利于一个 `llm-server` 复用多个底层模型

### 12.8 私有化部署下的完整链路建议

如果客户要求完全离线或内网闭环，推荐部署形态为：

- 前端：部署在客户业务内网
- `ocr-server`：部署在应用服务区
- `llm-server`：部署在应用服务区
- OCR 推理服务：部署在内网 GPU 节点
- 大模型推理服务：部署在内网 GPU 节点
- 存储：本地磁盘或客户对象存储
- 日志与监控：接入客户现有监控平台

推荐链路：

```text
前端 -> ocr-server -> 内网 OCR 服务
                 -> llm-server -> 内网 LLM 服务
                 -> 返回前端人工审核
                 -> 调业务系统保存
```

这种部署方式下，公网依赖可以降到最低，核心数据和文档内容可以留在客户内网，满足数据安全和合规要求。

### 12.9 私有化部署的代码改造边界总结

从当前实现看：

- `llm-server`：基本已具备私有化切换能力，优先通过配置切换
- `ocr-server`：也可私有化，但更依赖上游 OCR 服务是否兼容当前接口契约

因此，私有化实施的优先策略建议是：

1. 先保证 `llm-server` 连接到内网 OpenAI 兼容模型服务
2. 再为 `ocr-server` 准备一个兼容当前返回结构的内网 OCR 网关
3. 尽量不改动现有前端、规则层、人工审核层

这样整体改造范围最小，落地风险也最低。

---

## 13. 当前方案的业务价值

对于客户：

- 可以快速理解“上传文档后，系统如何自动提取业务字段”
- 支持人工审核，不是黑盒直接入库
- 支持逐步扩展到更多文档类型
- 支持在导入前做人工修正，提高结果准确率

对于同事：

- OCR、规则、LLM、人工审核四层职责清晰
- 增加新文档类型时改动范围可控
- 前后端接口稳定，便于联调
- 问题定位路径清晰：上传问题看 OCR，字段问题看 rules/LLM，审核问题看前端交互

---

## 14. 后续扩展建议

### 14.1 新增文档类型

建议新增流程：

1. 在 `rules/` 下新增新的规则文件，例如 `bom.ts`
2. 在 `transform.py` 中补充对应 `docTypeHint` 识别规则
3. 让 `llm-server` 自动匹配到该规则文件
4. 前端继续沿用同一个 OCR 主接口

### 14.2 增强字段质量

可以继续增强：

- 增加字段级置信度
- 增加字段来源定位信息
- 增加规则校验器，如必填字段、正则格式、枚举值
- 增加 OCR 表格纠错与字段后处理逻辑

### 14.3 引入 Mapping 层

建议优先在以下字段上引入：

- 制作部门
- 项目工程师
- 负责人
- 字典 / 枚举字段

目标是把“文档抽取出的文本值”进一步转换为“系统可落库的标准主数据 id / code”。

### 14.4 增强生产可用性

建议后续补充：

- 请求日志与 traceId
- 解析任务持久化
- 重试机制
- 队列化处理长文档
- 模型降级策略
- Office 文档转 PDF 的预处理层

---

## 15. 一句话总结

这套方案本质上是一个“多层解耦”的文档理解系统：

- `ocr-server` 解决“文档看见什么”
- `rules` 解决“业务到底要什么”
- `llm-server` 解决“如何把文档内容映射成目标字段”
- 前端审核层解决“如何让业务人员确认并修正结果”
- 未来 `mapping` 层将解决“如何把文本字段进一步映射成系统主数据 id / code”

最终输出给前端的是可审核、可导入、可扩展的结构化字段结果，而不是只停留在 OCR 文本层。
