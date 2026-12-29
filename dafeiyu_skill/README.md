# 大肥鱼 BlenderDA 3D 创作 Skill

本目录是大肥鱼 3D 创作技能包，专门调用用户指定的 sususgh/blenderDA 项目所构建的 BlenderDA。

## 能力范围
- 3D 建模：基础体块、网格、复杂部件组合和非破坏式细化。
- 精细化制作：倒角、细分、法线、拓扑与比例检查。
- UV 与 3D 贴图：UV 展开、材质槽、Principled BSDF、程序化噪声/凹凸/粗糙度，以及用户提供的纹理图。
- 角色制作：部件组织、骨架工作流和变形测试。
- 3D 动画：物体关键帧、时间轴、镜头动画和预览渲染。
- 场景交付：灯光、相机、Cycles/Eevee（以当前 BlenderDA 构建支持为准）、BLEND、GLB/glTF、FBX、OBJ、STL。

## 自包含引擎包（目标分发形态）
最终面向用户的 ZIP 安装包应同时包含 Skill 脚本和 BlenderDA 运行引擎，用户不需要另外下载或手动填写引擎路径。`scripts/engine_launcher.py` 会按操作系统和 CPU 架构自动定位 `runtime/<platform>/` 并启动 worker。

**开发分支本身不直接存放大型引擎二进制。** 新增的 GitHub Actions 工作流会从本仓库源码构建 Windows x64 BlenderDA，执行引擎启动检查和人物骨架生成测试，再把完整引擎与 Skill 合并为一个 ZIP 工件。工作流成功后，从该次 Actions 运行的 Artifacts 下载 `Dafeiyu-BlenderDA-Skill-windows-x64`。
```bash
python scripts/build_bundle.py --engine-dir "D:/BlenderDA/build_windows/bin/Release" --output ./Dafeiyu-BlenderDA-Skill-windows.zip --platform windows-x64 --source-revision <BlenderDA源码完整commit SHA>
```
每个平台分别打包；不能把 Windows 二进制当作 Android/macOS/Linux 引擎。打包器会将引擎目录完整复制到 ZIP 的 `runtime/<platform>/`，生成引擎文件 SHA-256 清单，并把文件直接放在压缩包根目录，不额外套临时目录。平台标识支持 `windows-x64`、`windows-arm64`、`linux-x64`、`linux-arm64`、`macos-x64`、`macos-arm64`。分发时随包保留对应许可证及第三方版权声明，并按适用许可要求提供对应源码和必要的构建/安装材料。

## 引擎约束
唯一生产引擎为 BlenderDA。不会自动改用其他软件或在线生成引擎。正式自包含包必须携带匹配平台的完整引擎运行目录；启动器只从包内 `runtime/<platform>/` 寻找引擎，缺失时明确报错，不回退到外部软件。

## 人物与动画模块（第一阶段）
- `character` 请求创建可编辑的人体部件灰模、基础面部标记和人体骨架。
- 人体部件通过对应骨骼顶点组与 Armature 修改器绑定，可在 BlenderDA 中进入 Pose Mode 检查。
- `character_animation` 支持 `idle`、`walk`、`run`、`wave` 四种程序化基础动作。
- 示例请求：
```json
{
  "project_name": "humanoid_test",
  "output_dir": "D:/DafeiyuOutput/humanoid_test",
  "character": {"name": "Hero", "height": 1.8},
  "character_animation": {"enabled": true, "action": "walk", "frame_start": 1, "frame_end": 48, "fps": 24},
  "objects": [],
  "render": {"enabled": true}
}
```

**能力边界：** 这是程序化人体灰模、分部件骨架绑定和基础动作原型；不是照片转高精度角色、连续皮肤拓扑、自动热权重或影视级动作系统。后续仍需连续拓扑/雕刻、手指与面部细节、服装层、权重平滑、动作润色及真实 BlenderDA 环境验收。

## 目录
- SKILL.md：技能说明与工作流程。
- scripts/blenderda_worker.py：在 BlenderDA 内执行 JSON 场景任务。
- schemas/scene-request.schema.json：请求格式。
- tests/test_contract.py：协议静态测试。

## Windows 启动示例
完整 Windows 安装包中直接运行（无需额外安装 Python 或建模软件）：
```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\\scripts\\engine_launcher.ps1 -Request .\\scene-request.json
```

PowerShell:
$env:BLENDERDA_EXE = "D:\BlenderDA\build_windows\bin\Release\blender.exe"
& $env:BLENDERDA_EXE --background --python ".\dafeiyu_skill\scripts\blenderda_worker.py" -- --request ".\scene-request.json"

## 自动构建与下载\n工作流定义：`.github/workflows/dafeiyu-runtime-windows.yml`。它会构建 Windows x64 引擎、运行真实的无界面人物/骨架生成测试、组装自包含 ZIP，并再次从解压目录启动包内引擎验证。构建未成功时不会上传可交付工件。\n\n## 状态说明
这是技能包与 BlenderDA 内部执行脚本的集成开发版。GitHub Actions 工件通过后，代表 CI 环境中的引擎构建和无界面测试通过；仍需在目标 Windows 电脑验证显卡/驱动、实际渲染、DSH 控制授权和真实创作质量。
