# 联调与交付方式

## 连接真实后端

主项目维护人负责提供可用的 Isaac Sim 控制台与访问方式。独立 UI 仓库无需安装仿真依赖，真实后端仍运行在原项目中。

后端在本机 31880 端口时：

```bash
python dev_server.py --backend http://127.0.0.1:31880
```

访问 <http://127.0.0.1:31900/>，静态资源由本仓库提供，API 和 `/image` 代理到真实后端，页面不注入 Mock 切换条。此时界面操作会真实传到原后端，应使用约定的开发/联调任务。

后端在远程 GPU 主机时，使用主项目维护人提供的 SSH 配置建立隧道，例如：

```bash
ssh -N -L 31880:127.0.0.1:31880 <your-development-host>
python dev_server.py --backend http://127.0.0.1:31880
```

占位主机需替换为获授权的开发主机。仓库不提供服务器地址或账户。开发服务仅接收 loopback HTTP 后端，避免引入跨域配置；不要把这个开发服务器作为公网部署入口。

## 成果合回

主控制台仅有以下五个文件需要按对应关系回迁：

| 本仓库 | 原项目 |
| --- | --- |
| `web/index.html` | `closed_loop_v8/web_console/index.html` |
| `web/console.css` | `closed_loop_v8/web_console/console.css` |
| `web/atlas.css` | `closed_loop_v8/web_console/atlas.css` |
| `web/console.js` | `closed_loop_v8/web_console/console.js` |
| `web/atlas.js` | `closed_loop_v8/web_console/atlas.js` |

先比较主项目当前版本与交接快照，再合并双方改动。`SOURCE_MANIFEST.json` 保存的是交接时的摘要，不应在正常 UI 修改中冒充新的来源记录。主项目已有更新时不要整目录覆盖。

Mock、合成素材、开发服务、测试和公开交接文档不需要部署到原控制台。`reference/legacy-maintenance` 也不参与回迁。若引入新文件、构建工具或框架，需要同时修改主项目静态路由/构建部署，并提供可复现步骤。

修改原生静态文件后更新 HTML 中的资源版本参数。在真实主项目的开发分支运行其相关测试并做浏览器验收，再由维护人部署。

## PR 交付

每个 PR 聚焦一组可评审改动，附两个桌面视口的变更前后截图、实际检查结果、是否修改接口和真实联调覆盖情况。可使用仓库的 PR 模板。

公开 PR、截图、issue 和样例中只使用合成或已获准公开的数据。真实密钥放本地环境，运行数据与模型配置由主项目维护人通过既有渠道提供。
