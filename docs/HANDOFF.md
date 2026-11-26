# 前端接手说明

## 目标与工作范围

ATLAS 展示异构机器人各自的 Agent 如何完成空地巡检、信息交接、异常发现、H1 复检、Franka 清障和复验放行。当前主界面已把巡检和增援处置合并到同一工作台。

本次接手负责**桌面端 UI 完善**。主要验收视口为 1920×1080 和 1440×900。手机端不在工作范围，现有响应式代码可保留，无需新增手机端设计或验收。

可以完善布局、视觉层级、设备档案、消息与时间轴、加载和失败反馈、键盘操作及前端代码组织。涉及接口字段、仿真动作、Agent 权限、模型策略、物理逻辑或机器人资产的变更，需要与主项目维护人协同。

## 当前页面

| 区域 | 已有功能 | 主要入口 |
| --- | --- | --- |
| 顶栏 | 场景、覆盖、在线设备、异常数、任务启动/停止、命令搜索 | `index.html`、`renderState`、`renderMetrics` |
| 机队侧栏 | 机型筛选、异常优先、设备选择、任务分配 | `console.js: renderActors`、`atlas.js: showAssignments` |
| 场景区域 | 后端相机图像、Canvas 标注、图层、导航图、跟随和自由镜头 | `console.js: drawNow / camera / drawMap` |
| 协作分屏 | 通信图、配对链路、节点选择 | `atlas.js` 中 `setGraph` 和绘图函数 |
| 设备档案 | 当前任务、动作结果、决策回执、RGB / LiDAR、关联消息 | `showActor / renderSensor / renderActorMetrics / renderDossier` |
| 编组与任务阶段 | 五组空地交接、H1 / Franka 增援状态、视觉取证 | `renderPairStrip / renderCooperation / renderMaintenance` |
| 底部时间轴 | 事件标记、播放、倍速、实时/回放切换 | `atlas.js: renderTimeline / seekAtlas`，`console.js` 回放状态 |
| 单机命令 | 暂停、恢复、指定分区、文本命令和回执 | `atlas.js: showActorCommand / sendActorCommand` |

原始前端共有 8 个文件；其中 `maintenance.html/css/js` 是旧独立页面，已移入 `reference/legacy-maintenance/`。主后端访问 `/maintenance` 会跳回 `/`，不要另起一个维护业务入口。旧页使用的 `/api/maintenance/*` 不属于当前主控制台接口。

## 代码之间的关系

页面按顺序加载 `console.css → atlas.css`，`console.js → atlas.js`，两个脚本都使用 `defer`。当前不是 ES Module，也没有 React / Vue 或组件构建工具。

`console.js` 提供 `$`、`state`、`selected`、`replayAt`、`archiveView`、`post`、`refresh` 等共享变量与方法。`atlas.js` 直接使用它们，并安装 `window.atlasRefresh`、`atlasDrawSceneLayers` 等钩子。页面上的 ID 也是这两个文件之间的隐式契约。HTML、两份 JS 和两份 CSS 应作为一个整体提交，避免单文件覆盖造成断链。

`state.actors` 是各 Agent 的业务状态；`state.frame.agents` 是当前帧的实体位置/运动状态。两者含义不同，不要互相推断。H1、M1 可尚未部署，不能假定一直存在于两个集合中。

## 建议接手顺序

1. 运行 Mock，阅读所有文档，检查设备选择、配对、分屏、传感器和命令抽屉。
2. 用右下角切换各个样例状态，在两个桌面视口做一轮截图评审。
3. 按任务单逐项提交。先修视觉和交互，再决定是否需要模块化；框架迁移需要先说明动机与回迁方式。
4. 接入真实后端，验证 Mock 无法覆盖的图像、相机队列、回放和动作联锁。
5. 用 PR 交付源码、截图、验证记录和接口变更说明；由主项目维护人合回原路径。

## 交接边界

Mock 包含 10 台空地设备、5 组配对、20 个示例分区；它只是 UI 输入样例，不是生产接口的全部可能状态。H1/Franka 的完整动作序列、视觉框证据、真实录像、控制拒绝、模型延迟和后台预热需要在真实环境验收。Mock 不提供真实自然语言指令解析和三维相机运动，文本指令会明确返回错误。

如需展示增援状态，可在 `fixtures/state.json` 中补充合成 `actors.H1 / actors.M1`、`frame.agents`、`frame.cooperation_mission.maintenance / vision`。样例字段须以真实接口为准，不要仅为某个 UI 自行发明生产字段。
