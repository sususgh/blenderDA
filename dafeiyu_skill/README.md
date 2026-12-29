# 大肥鱼 BlenderDA 3D 创作 Skill

一个面向 Windows x64 的一体化 3D 创作 Skill。正式安装 ZIP 同时包含 AI 工作流、Worker、BlenderDA 完整运行引擎和自动启动器。

## 使用者需要安装什么？
**不需要另外安装 Blender/BlenderDA，也不需要安装 Python。** 将完整 ZIP 解压后，由 AI 宿主或 DSH 本地执行器调用包内 PowerShell 启动器：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\engine_launcher.ps1 -Request .\scene-request.json
```

PowerShell 是 Windows 自带组件。启动器自动识别 CPU 架构，只从包内 `runtime/<platform>/` 寻找 BlenderDA；不会偷偷回退到系统软件。

## AI 工作站目标\n完整工作站界面、实时视口、鼠标控制、显卡适配、网络参考搜索和图片参考流程的产品规格见 [WORKSTATION_SPEC.md](./WORKSTATION_SPEC.md)。这些是后续开发与验收目标，不代表当前 Skill 已经全部实现。\n\n## 自动构建与下载
工作流：`.github/workflows/dafeiyu-runtime-windows.yml`。

工作流会：
1. 从 `sususgh/blenderDA` 当前源码构建 Windows x64 引擎。
2. 验证引擎能启动并导入 bpy。
3. 实际运行人物灰模、骨架绑定和 wave 动画创建。
4. 检查 `.blend` 工程和制作报告。
5. 将引擎、Worker、Skill、启动器打包为一个 ZIP。
6. 解压 ZIP，再用包内 PowerShell 启动器执行一次测试。
7. 所有步骤成功后，上传 Artifact：`Dafeiyu-BlenderDA-Skill-windows-x64`。

**注意：** Git 源码分支不直接保存大型二进制引擎。只有 Windows 构建工作流成功并生成 Artifact 后，才有可供用户安装的自包含 ZIP。当前优先交付 Windows x64；其他系统需要分别构建对应平台的引擎包。

## 当前能力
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
