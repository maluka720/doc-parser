# Task Plan: Vue3 文档自动录入 Demo + OCR 服务

## Goal
基于 Vue 3 和 Element Plus 设计并落地一个 demo 应用，支持文档上传、预览、通过大模型解析提取结构化内容，并自动录入到系统表单中；同时在 `ocr-server` 目录内实现一个可供 Web 端 HTTP 调用的 Python OCR 解析服务，作为 OCR + LLM 文档自动录入链路的一部分。

## Current Phase
Phase 5

## Phases

### Phase 1: Requirements & Discovery
- [x] 明确用户目标
- [x] 确认技术栈与边界
- [x] 梳理核心业务流程
- [x] 记录需求到 findings.md
- **Status:** complete

### Phase 2: Product Scope & Feature Breakdown
- [x] 列出 MVP 功能清单
- [x] 区分核心功能与增强功能
- [x] 明确 demo 的最小闭环
- **Status:** complete

### Phase 3: Technical Planning
- [x] 设计前端页面与模块结构
- [x] 规划文档解析调用链路
- [x] 规划数据录入和状态流转
- **Status:** complete

### Phase 4: Implementation Plan
- [x] 拆分开发阶段
- [x] 明确每阶段产出
- [x] 标记风险点与依赖项
- **Status:** complete

### Phase 5: Delivery
- [ ] 向用户说明静态前端已完成内容
- [ ] 向用户说明验证情况
- [ ] 等待下一步接入接口或继续细化页面
- **Status:** in_progress

### Phase 6: OCR Backend Service
- [x] 审阅 `ocr-server/app.py` 中的 PaddleOCR 同步调用示例
- [x] 设计 OCR HTTP 服务接口与模块边界
- [x] 在 `ocr-server` 内实现模块化 Python 服务代码
- [x] 补充依赖、环境变量示例与启动入口
- [x] 产出中文代码文档
- [x] 完成静态验证
- **Status:** complete

## Key Questions
1. demo 只做前端演示，还是要包含真实后端解析接口联调？
2. 自动录入的目标系统是当前 demo 自带表单，还是已有业务系统？
3. 首期需要支持哪些文档类型和字段模板？

## Decisions Made
| Decision | Rationale |
|----------|-----------|
| 先按 MVP 闭环规划：上传 -> 预览 -> 解析 -> 校对 -> 入库 | 这是最能体现“自动录入”价值的最小演示路径 |
| 前端以单页工作台形态组织功能 | 更适合 demo 演示，减少页面跳转，流程更清晰 |
| 解析结果必须允许人工校对后再提交 | 大模型提取存在不确定性，直接自动写入风险过高 |
| 首版把“系统录入”抽象为业务表单保存 | 便于先完成演示闭环，再决定是否对接真实系统 |
| `ui` 目录下独立搭建前端工程 | 当前项目无现成前端结构，独立目录更利于后续扩展 |
| 静态页面阶段先使用本地状态模拟流程 | 先完成可演示页面，再接真实接口，节奏更稳 |
| OCR 服务采用 `FastAPI + httpx` 实现 | 适合快速提供 HTTP 接口、自动生成接口文档，并支持异步调用上游 OCR API |
| 保留 `ocr-server/app.py` 作为启动入口，业务逻辑拆到独立包 | 兼顾用户现有入口认知和后续可维护性 |
| 服务默认支持 PDF 与常见图片格式上传 | 与 PaddleOCR 示例能力匹配，满足文档录入的首批场景 |
| 统一返回标准化 JSON 结构，并可选落盘 Markdown/图片资源 | 便于前端直接消费，也方便后续接 LLM 提取和审计留痕 |

## Errors Encountered
| Error | Attempt | Resolution |
|-------|---------|------------|
| PowerShell sandbox 启动失败 | 1 | 改为请求提权执行本地只读命令 |
| Vite 构建产物提示 chunk 过大 | 1 | 当前构建通过，后续接真实功能时再做按需拆包优化 |
| `git status` 失败提示当前目录不是 git 仓库 | 1 | 继续按非 git 工作区处理，不依赖版本控制命令 |

## Notes
- 当前目录看起来不是现成仓库，后续实现大概率需要从零搭 demo 结构。
- 当前已完成 `ui` 目录下的静态前端首版页面。
- `ocr-server` 当前只有一个同步示例脚本，需要补齐真正的服务层、配置层、错误处理和文档。
- 当前 OCR 服务已经落地完成，并完成编译检查、依赖安装、应用导入验证和路由挂载验证。
