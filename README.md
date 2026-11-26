# ATLAS 前端 UI 交接

供接手人员完善 ATLAS 多机器人 Agent 控制台的**桌面端界面**。仓库包含当前前端源码、合成数据预览、真实后端接入说明和开发任务单。交接日期：2026-11-26。

## 先运行

需要 Python 3.10+ 和较新的桌面 Chrome / Edge；无第三方 Python 依赖，无 npm 安装或构建步骤。

```bash
git clone https://github.com/XIII-MAX/atlas-robot-console-ui.git
cd atlas-robot-console-ui
python dev_server.py
```

打开 <http://127.0.0.1:31900/>。Windows 如未配置 `python`，可使用 `py -3 dev_server.py`。停止服务按 Ctrl+C。

默认是 **Mock 预览**：右下角黄色控件可切换运行、等待、故障、断连等状态；所有图像、消息、回执和坐标均为合成样例。相机操作返回同一张示意图，启动和暂停只改变本地样例状态，不连接机器人或模型。不要将预览截图当作真实实验结果。

![桌面预览（合成数据）](docs/preview-desktop.png)

## 接手阅读顺序

1. [交接说明与范围](docs/HANDOFF.md)：产品背景、页面区域、源码入口、职责边界。
2. [接口约定](docs/API_CONTRACT.md)：状态字段、请求和回执、图片和回放。
3. [桌面设计与实现约束](docs/DESIGN.md)：配色、布局、共享状态和注意事项。
4. [开发任务与验收清单](docs/BACKLOG.md)：可直接安排的工作项。
5. [真实联调和回迁](docs/INTEGRATION.md)：接后端、提交成果、合回主项目。

## 目录

```text
web/                         当前主控制台，原生 HTML / CSS / JS
  index.html                 页面结构与稳定 DOM ID
  console.css                基础样式
  atlas.css                  桌面工作台样式，后加载覆盖基础样式
  console.js                 状态轮询、机器人、相机、传感器、回放
  atlas.js                   工作台、编组、协作图、时间轴、单机命令
dev_server.py                本地 Mock / 同源 API 代理，仅绑定 127.0.0.1
fixtures/state.json          可编辑的合成状态样例
mock-assets/scene.svg        原创合成场景图，不含真实场景资产
docs/                        交接文档与桌面预览
reference/legacy-maintenance/ 旧独立维护页，仅供阅读，主服务不启用
tests/                       开发服务的接口与代理检查
SOURCE_MANIFEST.json         源文件快照与 SHA-256
```

## 检查

```bash
python -m unittest discover -s tests -v
node --check web/console.js
node --check web/atlas.js
```

Node 仅用于可选的语法检查，不是运行依赖。CI 执行开发服务测试和 JS 语法检查；桌面交互与真实仿真验收见任务清单。

## 来源与公开范围

前端来自原项目 `closed_loop_v8/web_console/` 的 **2026-11-26 本地工作副本**。远端基线为 `84b117b34b079816583ac5a2f2f86d10d4e88a11`，本地还包含后续界面修改，故不能将该提交直接视为本仓库源码的精确版本。精确快照由 [SOURCE_MANIFEST.json](SOURCE_MANIFEST.json) 的文件摘要标识。

本仓库为全新历史的独立交接仓库，仅公开前端与交接支持文件。完整 Agent/仿真后端、场景模型、运行录像、真实回执、模型配置、密钥和部署账户均不包含在内。真实联调环境由主项目维护人另行提供。未附加新的开源许可证；公开可见不等于授予额外的开源许可。
