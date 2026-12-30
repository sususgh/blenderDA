# 大肥鱼 BlenderDA 3D 创作 Skill

> **独立开发分支：** `feature/dafeiyu-3d-skill`。本项目是基于本仓库 BlenderDA 引擎开发的大肥鱼 AI 3D 产品，不属于 BlenderDA `main` 主线。不会未经审核自动合并到主线。详细边界见仓库根目录 [DAFEIYU_BRANCH_README.md](../DAFEIYU_BRANCH_README.md)。

## 产品目标

一个 Skill/工作站安装包包含 AI 工作流、BlenderDA 引擎、自动启动器和工作站 UI。最终使用者无需另外下载或安装建模软件，即可通过自然语言创建和修改 3D 内容。

## 使用者需要安装什么？

**目标发行包不要求另外安装 Blender/BlenderDA，也不要求另外安装 Python。** Windows 完整包通过系统自带 PowerShell 调用包内引擎：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\engine_launcher.ps1 -Request .\scene-request.json
```

启动器只从包内 `runtime/<platform>/` 寻找 BlenderDA；不会偷偷回退到系统软件。

## 本地工作站首版

Windows 完整包通过 `scripts/engine_launcher.ps1 -Interactive` 或 `-Serve` 启动随包 BlenderDA 的原生桌面 UI，并在真实 3D View 侧栏显示“大肥鱼”控制面板。两种模式都会启动本机命令桥接服务（默认 `127.0.0.1:8765`）；`-Serve` 还保留后台 scene-request 任务接口。本地桥接接口：
- `GET /api/health`：检查桥接服务、随包引擎和原生 UI 心跳。
- `GET /api/viewport/status`：读取真实 BlenderDA UI 的活动对象、模式和场景状态。
- `POST /api/viewport/commands`：向真实 UI 提交白名单命令；支持 PING、CREATE_PRIMITIVE、SET_TRANSFORM、ENTER_SCULPT、EXIT_SCULPT、SAVE_PROJECT、UNDO、REDO。
- `GET /api/viewport/commands/{command_id}`：读取原生 UI 命令执行结果。
- `POST /api/tasks`：提交符合 scene-request schema 的 JSON 任务，返回 task_id。
- `GET /api/tasks/{task_id}`：读取真实任务状态、事件和结果。
- `GET /api/tasks/{task_id}/preview`：读取任务完成后的 PNG 渲染预览。

DSH 的 Skill 执行器可调用上述本地接口。当前已具备真正的 BlenderDA 原生窗口、原生雕刻面板和本地命令队列；鼠标雕刻由 BlenderDA 自身的 Sculpt Mode 处理，不是 HTML 模拟。自然语言到 DSH 对话的自动接线、连续高精度角色雕刻规划、实时任务编排和端到端无人值守验收仍在开发中，不能将当前阶段描述为完整成品。

## AI 工作站目标

完整工作站界面、实时视口、鼠标控制、显卡适配、网络参考搜索和图片参考流程的详细规格见 [WORKSTATION_SPEC.md](./WORKSTATION_SPEC.md)。这些是后续开发与验收目标，不代表当前 Skill 已经全部实现。

## 自动构建与下载

工作流：`.github/workflows/dafeiyu-runtime-windows.yml`。

工作流目标：
1. 从本仓库源码构建 Windows x64 引擎。
2. 验证引擎启动并导入 bpy。
3. 实际运行人物灰模、骨架绑定和 wave 动画创建。
4. 检查 `.blend` 工程和制作报告。
5. 将引擎、Worker、Skill、启动器打包为一个 ZIP。
6. 解压 ZIP，再用包内 PowerShell 启动器执行二次测试。
7. 全部步骤成功后，上传 Artifact：`Dafeiyu-BlenderDA-Skill-windows-x64`。

**注意：** 源码分支不直接保存大型二进制引擎。只有 Windows 构建工作流成功并生成 Artifact 后，才有可供用户安装的自包含 ZIP。当前优先交付 Windows x64；其他系统需要分别构建对应平台的引擎包。

## 当前已有能力

- 3D 基础体块、网格、组合建模与修改器细化。
- UV 展开、材质槽、Principled BSDF、程序化噪声/凹凸/粗糙度。
- 人体灰模、部件组织、基础骨架和顶点组绑定。
- idle、walk、run、wave 程序化动作原型。
- 相机、灯光、渲染设置、时间轴与关键帧。
- 保存可编辑 `.blend`，并按引擎构建支持情况导出 GLB/glTF、FBX、OBJ、STL。

## 人物模块能力边界

当前角色生成器是程序化人体灰模、分部件骨架绑定和基础动作原型；不是照片级人物、连续皮肤拓扑、自动热权重解算、完整手指拓扑或影视级动作系统。真实生产角色仍需增加连续拓扑/雕刻、面部细节、服装层、权重平滑、动作润色与视觉验收。

## 目录

- `SKILL.md`：AI 技能说明与创作流程。
- `scripts/blenderda_worker.py`：在 BlenderDA 内执行 JSON 场景任务。
- `scripts/character_pipeline.py`：人物灰模、骨架与动作原型。
- `scripts/engine_launcher.ps1`：Windows 原生启动器，不需要外部 Python。
- `scripts/build_bundle.py`：开发/CI 打包工具。
- `schemas/scene-request.schema.json`：请求格式。
- `tests/test_contract.py`：协议与打包合同测试。

## 许可

随包保留 BlenderDA 对应版本的许可证和第三方版权声明，并按适用许可要求提供对应源码及必要构建/安装材料。
