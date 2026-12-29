# 大肥鱼 BlenderDA 3D 创作 Skill

本目录是大肥鱼 3D 创作技能包，专门调用用户指定的 sususgh/blenderDA 项目所构建的 BlenderDA。

## 能力范围
- 3D 建模：基础体块、网格、复杂部件组合和非破坏式细化。
- 精细化制作：倒角、细分、法线、拓扑与比例检查。
- UV 与 3D 贴图：UV 展开、材质槽、Principled BSDF、程序化噪声/凹凸/粗糙度，以及用户提供的纹理图。
- 角色制作：部件组织、骨架工作流和变形测试。
- 3D 动画：物体关键帧、时间轴、镜头动画和预览渲染。
- 场景交付：灯光、相机、Cycles/Eevee（以当前 BlenderDA 构建支持为准）、BLEND、GLB/glTF、FBX、OBJ、STL。

## 引擎约束
唯一生产引擎为 BlenderDA。不会自动改用其他软件或在线生成引擎。仓库是 Blender 源码镜像；源码仓库不等于已安装的可执行程序。必须先构建/安装该仓库产出的 BlenderDA，并配置 BLENDERDA_EXE。

## 目录
- SKILL.md：技能说明与工作流程。
- scripts/blenderda_worker.py：在 BlenderDA 内执行 JSON 场景任务。
- schemas/scene-request.schema.json：请求格式。
- tests/test_contract.py：协议静态测试。

## Windows 启动示例
PowerShell:
$env:BLENDERDA_EXE = "D:\BlenderDA\build_windows\bin\Release\blender.exe"
& $env:BLENDERDA_EXE --background --python ".\dafeiyu_skill\scripts\blenderda_worker.py" -- --request ".\scene-request.json"

## 状态说明
这是技能包与 BlenderDA 内部执行脚本的首个集成版本，提供可执行的场景构建基础。它不代表 BlenderDA 已在用户电脑完成编译、安装或 DSH 控制授权；这些仍需在实际 Windows 环境验证。
