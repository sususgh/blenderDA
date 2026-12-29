# 🐟 大肥鱼 AI 3D Skill 专属开发分支

> **请先看这里：你现在打开的不是 BlenderDA 主线，而是“大肥鱼 AI 3D 建模工作站”独立开发分支。**
>
> 本分支的目标是把 BlenderDA 引擎封装进大肥鱼 Skill/一体化工作站，让使用者通过 AI 对话完成 3D 建模、精细化、贴图、骨骼、动画和导出。它与主线用途不同，不能把本页当作 BlenderDA 主线项目介绍。

<div align="center">

## ⚠️ 主线与本分支不是同一个交付产品

| 对比 | BlenderDA 主线 `main` | 🐟 大肥鱼分支 `feature/dafeiyu-3d-skill` |
|---|---|---|
| **是什么** | BlenderDA 引擎/源码维护线 | 大肥鱼 AI 3D Skill 与工作站产品线 |
| **给谁用** | 引擎开发者、维护者 | 想用自然语言让 AI 制作 3D 内容的使用者 |
| **核心入口** | 引擎源码、构建与开发文档 | Skill、AI 对话输入框、可视化工作站 |
| **重点功能** | 引擎自身的 3D 能力 | AI 自动建模、精细化、3D 贴图、骨骼动画 |
| **交互方式** | 按引擎项目流程开发 | 描述需求、上传参考图、查看实时建模 |
| **运行交付** | 引擎源码/引擎构建 | 目标为包含 Skill、BlenderDA runtime 和工作站的独立安装包 |
| **发布关系** | 主线独立维护 | 独立开发、独立验收；未经审核不合并主线 |

</div>

## 这个分支要做什么？

- **一句话开始建模：** 在大肥鱼工作站的 AI 输入框描述模型，AI 自动规划并执行。
- **实时 3D 视口：** 在同一界面观察几何、材质、骨骼、动画和任务进度变化。
- **高精度制作：** 从基础体块到人物、服装、拓扑细化、UV、PBR 贴图和模型优化。
- **动画制作：** 自动骨骼、权重、动作、时间轴和动画预览。
- **AI 鼠标操作：** 经用户授权后控制工作站鼠标；复杂建模优先调用 BlenderDA 引擎接口。
- **图片参考：** 上传正面、侧面、背面或细节图，辅助还原比例、结构、颜色和材质。
- **网络学习：** 搜索公开建模知识与参考资料，记录来源和许可，不把不明许可资产直接打包。
- **显卡适配：** 检测 Intel 核显、AMD、NVIDIA 和 CPU；核显提供兼容路径但复杂任务较慢，具体加速能力以设备检测为准。
- **一体化安装：** 最终目标是一个安装包包含 Skill、BlenderDA 引擎、工作站 UI、运行组件和启动器，使用者无需另装建模软件。

## 当前状态说明

**这是独立开发中的产品分支，不代表以上目标已经全部实现。** 当前已有 Skill 工作流、BlenderDA Worker、请求 Schema、人物灰模/骨架/基础动作原型、Windows 启动器、打包脚本和部分 CI 合同测试。完整工作站 UI、持续实时视口、鼠标控制闭环、GPU 实机验证、网络/图片参考学习闭环仍需逐项开发和验收。

## 请从这里进入

- **[👉 大肥鱼分支完整介绍](./DAFEIYU_BRANCH_README.md)**
- [大肥鱼 Skill 使用说明](./dafeiyu_skill/README.md)
- [工作站详细规格与验收标准](./dafeiyu_skill/WORKSTATION_SPEC.md)
- [Skill 主指令](./dafeiyu_skill/SKILL.md)
- [本分支全部文件](./)

## 与主线切换

- [查看 BlenderDA 主线 main](../../tree/main)
- [查看大肥鱼独立分支 feature/dafeiyu-3d-skill](../../tree/feature/dafeiyu-3d-skill)

---

## 以下为上游 Blender 项目原始 README

<!--
Keep this document short & concise,
linking to external resources instead of including content in-line.
See 'release/text/readme.html' for the end user read-me.
-->

Blender
=======

Blender is the free and open source 3D creation suite.
It supports the entirety of the 3D pipeline—modeling, rigging, animation, simulation, rendering, compositing,
motion tracking and video editing.

![Blender screenshot](https://code.blender.org/wp-content/uploads/2018/12/springrg.jpg "Blender screenshot")

Project Pages
-------------

- [Main Website](https://www.blender.org)
- [Reference Manual](https://docs.blender.org/manual/en/latest/index.html)
- [User Community](https://www.blender.org/community/)

Development
-----------

- [Build Instructions](https://developer.blender.org/docs/handbook/building_blender/)
- [Code Review & Bug Tracker](https://projects.blender.org)
- [Developer Forum](https://devtalk.blender.org)
- [Developer Documentation](https://developer.blender.org/docs/)


License
-------

Blender as a whole is licensed under the GNU General Public License, Version 3.
Individual files may have a different but compatible license.

See [blender.org/about/license](https://www.blender.org/about/license) for details.
