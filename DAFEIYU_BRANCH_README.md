# 大肥鱼 AI 3D 创作 Skill — 独立开发分支

<badge>独立产品开发线</badge>

> 本分支专注于将 BlenderDA 引擎封装为大肥鱼 AI 3D 创作 Skill 与一体化建模工作站。**本分支不代表 BlenderDA 上游主线，也不会未经审核自动合并到 main。**

## 项目定位

使用者通过自然语言描述，即可让大肥鱼规划并执行 3D 建模任务。最终目标是一个安装包包含 Skill、BlenderDA 运行引擎、工作站 UI、任务服务和启动器；使用者无需另外下载或安装建模软件。

## 与主线的边界

| 项目 | `main` 主线 | `feature/dafeiyu-3d-skill` 本分支 |
|---|---|---|
| 定位 | BlenderDA 引擎源码与上游维护 | 大肥鱼 AI 3D 产品与 Skill |
| 主要内容 | 引擎核心、构建系统、基础维护 | AI 对话建模、桌面 UI、视口、鼠标控制、参考学习 |
| 发布对象 | BlenderDA 引擎开发 | 一体化大肥鱼 Skill/工作站 |
| 合并策略 | 保持稳定、独立 | 先独立开发和验收，人工审查后才考虑挑选必要引擎修复 |

**开发约定：**
- 所有大肥鱼专属代码、界面、工作流、文档和测试优先放在本分支的 `dafeiyu_skill/` 目录。
- 不直接改写主线，不把 Skill 功能混入 BlenderDA 上游引擎核心。
- 需要引擎级改动时，先在本分支验证，再单独评估是否值得向主线提交。
- 不自动合并、不自动发布主线版本；每次发布都要经过构建、功能验收和许可证检查。

## 核心开发目标

1. **自然语言建模**：在工作站输入框描述需求，AI 拆解任务并驱动 BlenderDA。
2. **实时 3D UI**：同一窗口显示交互式视口、对象树、属性、时间轴和真实任务进度。
3. **AI 操控**：优先使用结构化引擎 API 精准建模；经用户授权后可通过 DSH 桌面控制通道操作鼠标。
4. **完整 3D 流程**：建模、精细化、UV、贴图、骨骼、动画、灯光、渲染和导出。
5. **硬件适配**：检测 Intel 核显、AMD、NVIDIA 和 CPU，按实际可用后端选择加速或兼容模式；核显可用但复杂任务可能较慢。
6. **参考学习**：支持联网检索建模知识和上传图片/多视图参考；记录来源、许可和不确定性。
7. **一体化交付**：目标是单个安装包包含 Skill、BlenderDA runtime、工作站 UI 和必要运行组件。

## 当前实现状态（必须如实区分）

- 已有：Skill 工作流、BlenderDA Worker、请求 Schema、人物灰模/骨架/基础动作原型、Windows PowerShell 启动器、打包脚本和 CI 合同测试。
- 开发目标、尚未视为完成：完整桌面工作站 UI、实时视口流、自然语言对话前端、鼠标控制闭环、完整 GPU 后端适配、联网参考检索与图片学习闭环。
- 完整 Windows 自包含包只有在引擎构建、人物 smoke test、ZIP 解压后二次启动和 Artifact 上传全部成功后，才可宣布可下载。

## 开发文档

- [Skill 使用与当前能力](./dafeiyu_skill/README.md)
- [AI 工作站详细规格](./dafeiyu_skill/WORKSTATION_SPEC.md)
- [Skill 主指令](./dafeiyu_skill/SKILL.md)
- [Windows 构建工作流](./.github/workflows/dafeiyu-runtime-windows.yml)

## 分支入口

[打开 feature/dafeiyu-3d-skill 分支](https://github.com/sususgh/blenderDA/tree/feature/dafeiyu-3d-skill)
