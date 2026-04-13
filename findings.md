# Findings & Decisions

## Requirements
- 需要一个 demo 应用。
- 技术栈固定为 Vue 3。
- 组件库固定为 Element Plus。
- 应用需要支持文档上传。
- 应用需要支持文档预览。
- 应用需要调用大模型解析文档内容。
- 解析结果需要提取为结构化信息。
- 需要把提取结果自动录入到系统中。
- 前端代码统一放在 `ui` 目录下。

## Research Findings
- 这个需求本质上是一个“文档处理工作台”场景，不只是上传组件。
- demo 的关键不在单点功能，而在闭环：文件进入 -> 内容识别 -> 结构化映射 -> 人工确认 -> 保存。
- 如果没有“人工确认”环节，自动录入会成为高风险展示点。
- preview、parse、mapping、save 四段链路都需要独立状态反馈，便于演示。
- 当前项目根目录没有现成前端工程，需要独立创建 `ui` 应用。
- 静态演示阶段适合用本地数据模拟“解析完成”和“已入库”状态。
- `ocr-server/app.py` 当前只是 PaddleOCR 官方风格的同步示例脚本，直接把本地文件转 Base64 后调用远程 `layout-parsing` 接口。
- 示例接口的核心入参是 `file`、`fileType` 以及三项可选开关：版面方向分类、文档去扭曲、图表识别。
- 示例返回结果的关键字段是 `result.layoutParsingResults[].markdown.text`、`markdown.images` 和 `outputImages`，适合在服务层做二次标准化。
- 现有项目没有 Python 服务工程骨架，也没有依赖清单和环境变量管理，需要一起补齐。
- 通过 `FastAPI` 封装后，服务可以天然提供 `/docs` 和 `/openapi.json`，很适合前端联调和后续接口治理。
- 本地 `.env` 支持已经通过配置层补齐，不需要在代码里硬编码 Token。
- 当前环境安装依赖后，应用可成功导入，注册出的路由包括 `/health`、`/api/v1/documents/parse` 和 `/static`。

## Technical Decisions
| Decision | Rationale |
|----------|-----------|
| 页面采用左侧文档区 + 右侧解析录入区的双栏布局 | 上传、预览、结果校对可同时可见，适合 demo 演示 |
| 上传后先做本地/服务端预处理，再触发解析 | 避免每次选择文件立即调用大模型，便于控制流程 |
| 解析结果输出为标准 JSON 结构 | 便于前端渲染、字段映射、二次编辑和最终提交 |
| 表单录入区使用可编辑动态表单 | 既能展示“自动填充”，也能支持人工修正 |
| 首版优先支持 PDF、图片、Word 三类文档 | 覆盖最常见办公场景，适合 demo |
| 前端工程采用 `Vite + Vue 3 + Element Plus` | 与用户指定栈一致，结构轻，适合 demo 起步 |
| 页面使用双栏工作台加顶部摘要区 | 上传预览与解析录入可并行展示，更适合业务演示 |
| OCR 服务采用分层结构：路由层、Schema 层、配置层、上游客户端、业务服务、文件工具 | 避免把所有逻辑塞进一个文件，方便后续接入 LLM、任务队列和存储 |
| 上传接口使用 `multipart/form-data` | 更适合 Web 端直接上传文件，不需要前端自行 Base64 编码 |
| 服务内部负责文件类型识别、Base64 转换和上游接口调用 | 前端调用更简单，也减少重复逻辑 |
| 服务可选把 Markdown 和图片资源落盘到本地 `storage` 目录 | 方便后续做回显、调试、审计和下游大模型处理 |
| 健康检查保持在根路径 `/health`，业务接口使用 `/api/v1` 前缀 | 兼顾运维可探活性和业务接口版本化 |

## Issues Encountered
| Issue | Resolution |
|-------|------------|
| 当前目录不是现成 git 仓库 | 规划阶段先输出产品和技术方案，不依赖现有代码 |
| 首次构建出现 bundle 体积告警 | 构建成功，不影响当前静态 demo；后续可通过路由拆分和按需加载优化 |
| PowerShell 默认沙箱命令启动失败，报错 `CreateProcessAsUserW failed: 1920` | 改用提权方式读取和验证本地项目文件 |
| 当前目录执行 `git status` 失败，因为不是 git 仓库 | 按普通工作目录继续开发，不依赖 git 状态 |
| 运行时导入应用最初失败，缺少 `uvicorn` 依赖 | 安装 `ocr-server/requirements.txt` 后验证通过 |

## Resources
- Project path: `D:\mycode\doc-parser`
- Skill used: `planning-with-files`
- Frontend root: `D:\mycode\doc-parser\ui`
- OCR backend root: `D:\mycode\doc-parser\ocr-server`

## Visual/Browser Findings
- 暂无
