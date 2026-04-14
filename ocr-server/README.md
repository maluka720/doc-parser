# OCR Web Service

这是 `ocr-server` 目录下的模块化 Python OCR 服务实现。它对外提供 HTTP 接口给 Web 端调用，内部复用你给出的 PaddleOCR 同步解析示例能力，并将结果整理成更适合前端和后续 LLM 链路消费的结构。

ocr-server 负责“把文档看清楚”：

- 识别 PDF/图片里的文字
- 识别标题、段落、表格、图片这些版面结构
- 输出原始文本、Markdown、表格 HTML、标准化后的文档结构

它本质上解决的是“文档里写了什么、排版是什么样”。

paddleOCR 文档: https://aistudio.baidu.com/paddleocr

## 功能概览

- 支持 `PDF` 和常见图片格式上传
- 使用 `multipart/form-data` 接收文件，前端不需要自行做 Base64 编码
- 服务内部自动识别文件类型、完成 Base64 转换并调用 PaddleOCR `layout-parsing` 接口
- 统一输出标准化 JSON 结果
- 可选将 Markdown 和图片资源落盘到本地 `storage/` 目录
- 内置健康检查接口
- 自动生成 Swagger 文档：`/docs`

## 目录结构

```text
ocr-server/
├─ app.py
├─ requirements.txt
├─ .env.example
├─ README.md
└─ ocr_service/
   ├─ __init__.py
   ├─ config.py
   ├─ dependencies.py
   ├─ exceptions.py
   ├─ main.py
   ├─ api/
   │  ├─ __init__.py
   │  ├─ router.py
   │  └─ routes/
   │     ├─ __init__.py
   │     ├─ health.py
   │     └─ ocr.py
   ├─ clients/
   │  ├─ __init__.py
   │  └─ paddle_client.py
   ├─ schemas/
   │  ├─ __init__.py
   │  ├─ document.py
   │  ├─ request.py
   │  └─ response.py
   ├─ services/
   │  ├─ __init__.py
   │  └─ document_parser.py
   ├─ transforms/
   │  ├─ __init__.py
   │  ├─ normalize.py
   │  ├─ transform.py
   │  └─ document_transformer.py
   └─ utils/
      ├─ __init__.py
      └─ files.py
```

## 主要模块说明

- `app.py`
  保留为启动入口，便于直接执行 `python app.py`。
- `ocr_service/config.py`
  统一管理环境变量和运行配置。
- `ocr_service/clients/paddle_client.py`
  负责访问 PaddleOCR 上游接口和下载返回的图片资源。
- `ocr_service/services/document_parser.py`
  负责文件读取、类型识别、上游调用、结果整形、normalize / transform 调用和资源落盘。
- `ocr_service/transforms/normalize.py`
  把 PaddleOCR 原始结果清洗为统一的文档中间表示，保留页、block、table、bbox、score、source 等信息。
- `ocr_service/transforms/transform.py`
  在 normalized document 上生成 `docTypeHint` 和 `llmView`，供后续规则抽取或大模型调用。
- `ocr_service/transforms/document_transformer.py`
  兼容门面，顺序执行 `normalize -> transform`。
- `ocr_service/api/routes/ocr.py`
  对外暴露 HTTP 解析接口。
- `ocr_service/schemas/`
  放请求参数对象、normalized document 模型和响应模型，避免接口结构散落在业务代码里。

## 安装与启动

```bash
cd ocr-server
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

环境变量建议分两层使用：

- `.env`
  提交到仓库，放安全默认值
- `.env.local`
  只保留在本地，放真实 token / key

首次使用时可以先复制一份本地私有配置：

```bash
copy .env .env.local
```

然后只在 `.env.local` 里填写真实 `PADDLE_OCR_API_TOKEN`。

服务启动时会按这个优先级读取配置：

1. 系统环境变量
2. `.env.local`
3. `.env`

`.env.example` 只作为字段模板参考，不参与运行时加载。

启动服务：

```bash
python app.py
```

默认地址：

- 服务地址：`http://127.0.0.1:8000`
- 健康检查：`http://127.0.0.1:8000/health`
- Swagger 文档：`http://127.0.0.1:8000/docs`

## 环境变量

| 变量名                               | 说明                       | 默认值      |
| ------------------------------------ | -------------------------- | ----------- |
| `PADDLE_OCR_API_URL`                 | PaddleOCR 版面解析接口地址 | 示例地址    |
| `PADDLE_OCR_API_TOKEN`               | PaddleOCR 访问令牌         | 空          |
| `OCR_APP_HOST`                       | 服务监听地址               | `0.0.0.0`   |
| `OCR_APP_PORT`                       | 服务监听端口               | `8000`      |
| `OCR_APP_RELOAD`                     | 是否开启热更新             | `false`     |
| `OCR_API_PREFIX`                     | 业务接口前缀               | `/api/v1`   |
| `OCR_REQUEST_TIMEOUT_SECONDS`        | OCR 上游请求超时           | `120`       |
| `OCR_ASSET_DOWNLOAD_TIMEOUT_SECONDS` | 图片下载超时               | `60`        |
| `OCR_MAX_UPLOAD_SIZE_MB`             | 上传文件大小限制           | `25`        |
| `OCR_PERSIST_ASSETS`                 | 是否默认落盘资源           | `true`      |
| `OCR_STORAGE_DIR`                    | 本地资源保存目录           | `./storage` |
| `OCR_STATIC_MOUNT_PATH`              | 静态资源访问前缀           | `/static`   |
| `OCR_CORS_ORIGINS`                   | 允许跨域来源，逗号分隔     | `*`         |

## API 设计

### 1. 健康检查

```http
GET /health
```

返回示例：

```json
{
  "status": "ok",
  "service": "ocr-parser-service",
  "provider": "paddleocr",
  "tokenConfigured": true,
  "storageDir": "D:/mycode/doc-parser/ocr-server/storage"
}
```

### 2. 文档解析

```http
POST /api/v1/documents/parse
Content-Type: multipart/form-data
```

表单字段：

| 字段名                      | 类型 | 必填 | 说明                           |
| --------------------------- | ---- | ---- | ------------------------------ |
| `file`                      | file | 是   | PDF 或图片文件                 |
| `fileType`                  | int  | 否   | 0=PDF, 1=图片；不传则自动识别  |
| `useDocOrientationClassify` | bool | 否   | 是否启用版面方向分类           |
| `useDocUnwarping`           | bool | 否   | 是否启用文档去扭曲             |
| `useChartRecognition`       | bool | 否   | 是否启用图表识别               |
| `persistAssets`             | bool | 否   | 是否保存 Markdown 和图片到本地 |
| `includeRawResult`          | bool | 否   | 是否返回上游原始结果           |

`curl` 调用示例：

```bash
curl -X POST "http://127.0.0.1:8000/api/v1/documents/parse" ^
  -F "file=@D:\demo\invoice.pdf" ^
  -F "useDocOrientationClassify=false" ^
  -F "useDocUnwarping=false" ^
  -F "useChartRecognition=false" ^
  -F "persistAssets=true"
```

前端 `fetch` 示例：

```js
const formData = new FormData();
formData.append("file", file);
formData.append("persistAssets", "true");
formData.append("includeRawResult", "false");

const response = await fetch("http://127.0.0.1:8000/api/v1/documents/parse", {
  method: "POST",
  body: formData,
});

const data = await response.json();
```

返回示例：

```json
{
  "requestId": "8b420e7c5b764c7abff64af994ee9c11",
  "filename": "invoice.pdf",
  "fileType": 0,
  "contentType": "application/pdf",
  "pages": [
    {
      "pageIndex": 0,
      "markdownText": "# Sample Markdown",
      "markdownFilePath": "D:/mycode/doc-parser/ocr-server/storage/8b420e7c5b764c7abff64af994ee9c11/page-001/content.md",
      "markdownFileUrl": "/static/8b420e7c5b764c7abff64af994ee9c11/page-001/content.md",
      "markdownImages": [],
      "outputImages": []
    }
  ],
  "meta": {
    "provider": "paddleocr",
    "elapsedMs": 1420,
    "pageCount": 1,
    "persistedAssets": true,
    "storageDir": "D:/mycode/doc-parser/ocr-server/storage/8b420e7c5b764c7abff64af994ee9c11"
  },
  "normalizedDocument": {
    "title": "invoice",
    "docTypeHint": "general_document",
    "pages": [
      {
        "pageNo": 1,
        "width": 2480,
        "height": 3508,
        "title": "invoice",
        "metadata": {
          "blockCount": 3,
          "hasMarkdown": true
        }
      }
    ],
    "blocks": [
      {
        "id": "p1_b1",
        "pageNo": 1,
        "type": "title",
        "text": "invoice",
        "html": null,
        "imageRef": null,
        "bbox": [100, 80, 640, 160],
        "order": 1,
        "score": 0.98,
        "source": {
          "rawBlockId": "1",
          "rawBlockLabel": "doc_title",
          "groupId": 1,
          "polygonPoints": []
        }
      }
    ],
    "tables": []
  },
  "llmView": {
    "docTypeHint": "general_document",
    "title": "invoice",
    "texts": ["invoice"],
    "tables": []
  },
  "rawResult": null
}
```

## 返回结构说明

- `normalizedDocument`
  标准化后的文档中间表示，适合前端高亮、规则抽取和通用消费。
- `normalizedDocument.pages[]`
  页级信息，包含 `pageNo`、`width`、`height`、`title` 和轻量元数据。
- `normalizedDocument.blocks[]`
  统一后的 block 结构，已按阅读顺序整理，保留 `type`、`text/html/imageRef`、`bbox`、`score` 和 `source`。
- `normalizedDocument.tables[]`
  从 blocks 中分离出的表格视图，便于后续单独处理表格抽取。
- `llmView`
  给大模型使用的精简视图，包含 `docTypeHint`、标题、正文文本列表和表格 HTML 列表。
- `requestId`
  本次解析请求唯一标识，可用于日志追踪和资源目录命名。
- `pages[].markdownText`
  PaddleOCR 返回的 Markdown 正文，适合直接给后续 LLM 或结构化提取模块。
- `pages[].markdownImages`
  Markdown 中图片引用的映射结果，包含原始 URL 和可选本地访问 URL。
- `pages[].outputImages`
  PaddleOCR 输出的其他图像资源，如表格、公式或可视化中间结果。
- `meta.storageDir`
  如果开启了资源落盘，表示本次解析结果的本地保存目录。

## Normalize / Transform 层

解析流程已经拆成明确的两层：

1. `normalize`
   输入 PaddleOCR 原始结果，输出统一的 `NormalizedDocument`。
   这一层负责：
   - 提取页级信息
   - 统一 block 结构
   - 拆分 text / html / imageRef
   - 保留 `bbox` / `score` / `source`
   - 过滤 header / footer / 路径 / URL 等噪声
   - 整理页面内阅读顺序

2. `transform`
   输入 `NormalizedDocument`，输出：
   - 带 `docTypeHint` 的标准文档对象
   - 面向 LLM 的 `llmView`

当前 `docTypeHint` 已内置的轻量规则：

- 标题或正文包含“模具规格书”/“模具规格说明书” -> `mold_specification`
- 包含 `BOM` -> `bom`
- 包含“报价单”/`quotation` -> `quotation`
- 其他 -> `general_document`

为了兼容现有调用，`DocumentTransformer` 仍然保留，但它现在只是一个门面：内部先执行 `normalize`，再执行 `transform`。

## 适合后续扩展的方向

- 在 `services/` 里新增 LLM 提取服务，把 OCR Markdown 继续转为结构化字段
- 增加异步任务队列，把长文档解析改成任务式处理
- 增加数据库持久化，记录上传文件、OCR 结果和录入状态
- 增加鉴权和租户隔离，用于正式业务环境

## 当前说明

- 这次实现是基于你提供的 PaddleOCR 同步示例封装成 Web 服务。
- 我没有在代码里写死 Token，生产使用时请通过环境变量注入。
- 如果前端后面要接你的 `ui` 页面，我建议直接调用 `/api/v1/documents/parse`，先拿 Markdown，再进下一步 LLM 字段抽取。
