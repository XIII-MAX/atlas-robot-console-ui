# 主控制台接口约定

此文档按本地交接版本的 `console.py`、`cooperation_presentation.py`、`patrol_commands.py` 及前端调用整理，描述现有接口，并非新增后端承诺。所有请求相对当前域名，无 WebSocket 或 SSE；前端约每 500 ms 轮询状态。

## 路由

| 方法与路径 | 输入 | 输出与行为 |
| --- | --- | --- |
| `GET /health` | 无 | `{ok:true,service:"robot-console"}`；Mock 的 service 为 `atlas-ui-mock` |
| `GET /api/state` | 可选 `at=<秒>`、`recorded=1` | 当前状态，或指定时刻/已验收实录的公开状态 |
| `GET /api/timeline` | 可选 `recorded=1` | `{run_id,markers:[{time,lane,label,actor}]}`；无可用实录可为空 |
| `GET /image` | `run`、`name=recording/...` | 真实后端返回已记录 JPEG；使用状态内给出的 URL |
| `POST /api/start` | `{mission,scene}`，后端也接受可选 `seconds` | `{started:true,run_id,warm?}`；随后轮询状态确认启动进程 |
| `POST /api/stop` | `{}` | `{stopping:true}` 或 `{stopped:true}`；随后轮询确认停止 |
| `POST /api/view` | 相机命令，见下文 | `{image,camera,...}`，用于检查视角，不代表推进物理 |
| `POST /api/sensor` | `{actor:"G1",camera_mode:"onboard"}`，或 `follow` | 单机 RGB、LiDAR 与姿态 |
| `POST /api/command` | `{run_id,actor,action,...}` | 单机命令接收回执，不等于物理执行完成 |

POST 使用 `Content-Type: application/json`。真实控制台校验同源 Origin，请求体上限 8192 字节。业务错误通常为 HTTP 400 和 `{error:"可显示给操作员的原因"}`。相机繁忙可返回 `相机正在渲染，请稍候`，前端只对这一明确错误做有限重试。不要对启动或机器人命令自动重复提交。

## 状态主体

| 字段 | 类型/用途 |
| --- | --- |
| `phase` | `idle / preparing / ready / starting / running / stopping / stopped / completed / incomplete / failed` |
| `run_id` | 本次运行标识；启动前可为 null，命令必须携带当前值 |
| `mode`、`replay`、`recorded_view` | 运行/回放上下文；回放不允许下发控制 |
| `viewer_available`、`worker_alive` | 相机交互与后台进程可用性，不能只根据 phase 推断 |
| `mission`、`scenes`、`scene` | 任务文本、可选择场景目录、当前场景元数据 |
| `actors` | 按机器人 ID 索引的 Agent 状态，可能为空 |
| `frame` | 当前物理帧，准备中可能为 null |
| `images` | `overview`、机器人 ID、`lane_evidence` 等对应图片 URL，可能缺省 |
| `communications` | 公开通信窗口，每条含 `source,destination,recipients?,sim_time,text,id?` |
| `duration` | 当前可回放的最大仿真秒数，不是墙钟时间 |
| `providers`、`decision_count`、`verified` | 来源标签、响应计数、后端验证状态；不得前端自行置真 |
| `summary`、`startup`、`accepted_recording` | 运行摘要、启动提示、已验收实录标识（可为 null） |

合成的完整可运行示例见 [`fixtures/state.json`](../fixtures/state.json)。例如：

```json
{
  "phase": "running",
  "run_id": "platform_mock_ui",
  "viewer_available": true,
  "actors": {
    "G1": {
      "received": true,
      "received_at": 0.0,
      "action": {"skill": "search", "status": "running", "sim_time": 118.0},
      "operator_available": true
    }
  },
  "frame": {
    "sim_time": 120.0,
    "agents": {"G1": {"kind": "ground", "position": [0, 0, 0], "velocity": [0, 0, 0]}}
  }
}
```

此片段只用于说明层级；运行 UI 请使用完整 fixture。

## 关键嵌套字段

`actors[id]` 提供 `task`、`received/received_at`、`pending`、`error`、`decision`、`action`、`cooperation`、`operator_available/operator_unavailable_reason`、`operator_command`。`decision.model_receipt` 为可展示回执，`decision.explanation` 为公开动作说明。不要添加模型内部推理展示。

`frame.agents[id]` 含 `position:[x,y,z]`、`velocity:[vx,vy,vz]`、`kind`，可能含 `battery_percent`、`updated_at`。缺失电量/新鲜度显示 `—`；`updated_at` 按仿真时间与 `frame.sim_time` 比较，不能使用浏览器墙钟。

`frame.search_mission` 含分区 `sectors`、访问记录 `visited`、`visited_count/total`、轨迹 `trails`。覆盖率是分区到访比例，不能描述成逐像素感知覆盖。

`frame.cooperation_mission` 中可能出现 `roles`、`metrics`、`target`、`paired_patrol`、`vision`、`maintenance`、`continuous_patrol`。`scene.cooperation.exploration` 提供分区、空地配对 `patrol_pairs`、规划边界等。先判断字段是否存在，再展示对应区域。

`frame.camera` 含 `eye`、`target`、`resolution`、`focal_mm` 等投影元数据。图片是后端渲染，前端叠层是 Canvas；如果比例、裁剪模式或相机发生变化，叠层需要同步。

## 相机和传感器

现有前端相机请求包括 `{reset:true}`、`{actor:"G1"}`、`{zoom:0.75}`、`{orbit:[dx,dy]}`、`{pan:[dx,dy]}`、`{preset:"scene"}`，也会使用 `{focus:[x,y,z],distance:...}`。保留当前渲染队列与过期请求保护；总览和传感器共用后端渲染资源。

传感器响应包含 `actor`、`sim_time`、`state.position/velocity`、`camera.mode/image`，及 `lidar.ranges_m/angles_deg/elevations_deg/max_range_m/valid_hits`。距离数组里的 null 表示没有回波。当前主传感器接口仅接受 G/U 机器人，H1/M1 从任务画面和回执查看。

## 单机命令

```json
{"run_id":"platform_mock_ui","actor":"G2","action":"pause"}
```

动作可为 `pause`、`resume`、`visit`（附 `sector`）、`text`（附 `instruction`）。后端文本解析可产生高度调整等动作，但前端不能自行扩大动作权限。

回执含 `id,actor,action,status,sector,issued_at,source`，可选 `target`。暂停为 `paused`，恢复为 `resumed`，分区/高度请求先为 `queued`；后续读取 `actors[id].operator_command` 确认。Franka 由清障联锁执行，不接受任意巡检命令；H1 也有阶段与动作限制。依据 `operator_available` 与拒绝原因展示按钮。

## Mock 与真实能力差异

Mock 只有固定位置、合成场景和有限命令状态；没有真实渲染、自然语言解析、场景切换、模型、后台进程、已验收录像或 H1/Franka 完整序列。`at` 只改变样例时间，不重建历史动作。真实接口的成功、拒绝、联锁和图像时序必须另行联调。
