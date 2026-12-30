# BlenderDA 原生界面集成

本目录是大肥鱼对 BlenderDA 原生桌面 UI 的第一阶段深度集成，不是 HTML 仿制界面。

## 安装到随包 BlenderDA

将 `blenderda_addon` 目录安装为 BlenderDA 扩展/插件，启用 **大肥鱼 AI 建模**。在真实 3D 视图右侧侧栏打开 **大肥鱼** 标签。

## 当前实现

- 在 BlenderDA 原生 3D View Sidebar 注册大肥鱼面板。
- 读取当前真实活动网格对象与编辑模式。
- 进入 BlenderDA 原生 Sculpt Mode。
- 直接切换 Draw、Smooth、Grab、Clay、Crease 原生雕刻工具。
- 控制 BlenderDA 原生 X 轴雕刻对称。
- 鼠标笔迹由 BlenderDA 视口工具处理，修改实际网格，不在 HTML 画布上绘制。

## 尚未实现（不得宣称完成）

- DSH 对话到本插件的 AI 任务下发与反馈。
- AI 视觉观察视口、鼠标键盘自动化与接管闭环。
- 实时任务流、自动纠错、人物精细拓扑与完整角色生产链。
- 完整安装包内的自动安装、启用和 Windows 实机验收。

此插件是原生 UI/雕刻能力接入的第一步。后续 AI 控制应优先调用 BlenderDA 结构化 API；鼠标键盘用于真实 UI 操作、验证与用户要求的演示。
