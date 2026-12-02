# 本机 Grok 4.7 部署

生产链路为 Router → Sub2API 账号 2221 → Nginx `/grok2api/` → grok2api → Resin
`AppsGlobal.{account}`。Sub2API 到本机服务使用直连代理；账号出口身份在 grok2api 内部生成。

源码基线为 chenyme/grok2api main `8535932b0783db2033657f36e2e1a84196c4e151`（v3.1.8）。
`main` 保持纯上游，`mine` 保留下述定制并作为默认分支。
保留 `/grok2api` 前端路径，以及 Grok 4.7 的四档推理、500k 上下文、
图片能力及官方价卡。推理菜单优先使用 Build 模型目录，静态能力作回退。模型从 Build `/models` 发现，
不把 4.7 自动伪装成 4.6，也不为旧版本猜测兼容路由。

## 发布与回滚

推送 `mine` 后由独立 `MINE Image`（`mine-image.yml`）工作流执行后端测试、vet、Swagger 校验、前端 test/lint/build，
再发布 `ghcr.io/wesperez/grok2api:sha-<40位提交>`。部署必须核对镜像 revision 并锁定 digest。
同一工作流允许在 `mine` 手动触发完整验证与发布，便于恢复未触发的 fork 工作流；其它分支手动触发只构建验证。
依赖安装、测试、编译与打包由 GitHub-hosted CI 执行，详见 [AGENTS.md](AGENTS.md)。
验收后的镜像导出 `native-runtime` 产物，含已编译的 Linux amd64 后端、前端目录和镜像身份。
本机由 `grok2api.service` 运行 `/opt/grok2api/current/grok2api`，监听 `127.0.0.1:18000`。
systemd 从 `/root/grok2api/config.yaml` 加载配置凭据。SQLite 和媒体位于
`/var/lib/grok2api/data`，质量守护状态位于 `/var/lib/grok2api/quality`。

推送后复用自动 CI 请求，等待原 request ID 发布，然后运行安装的原生更新入口。

```bash
gci build mine-image.yml --ref mine
/usr/local/sbin/grok2api-native-release --sha FULL_SHA --request ORIGINAL_REQUEST_ID
```

更新器持有 `/run/lock/grok2api-deploy.lock`，核对 push 来源、完整 SHA、CI 作业和产物摘要，
先对独立 SQLite 副本演练，再停旧进程、保存一致快照和配置、切换 release 链接并启动。
检查健康、就绪和前端资源三分钟后记录成功。发布回执与快照位于 `/var/lib/grok2api-deploy/native`。
候选进程启动后若验收失败，保留候选写入和启动前快照供恢复核对。
凭据、数据库和完整上游响应禁止入库。旧 Compose 入口退役，`compose.container-example.yml`
仅供其他容器部署环境使用。

## 出口契约

节点 1 的代理模板是
`socks5h://AppsGlobal.{account}:<secret>@172.17.0.1:10834`。不同账号生成不同身份，
同一账号复用稳定 lease；不保证每个账号独占一个公网 IP。

10834 是 Resin 的 NAT 虚拟入口，宿主 `OUTPUT` 规则把本地连接转发至当前 10835/10836 槽位。
验收包括宿主入口连通、管理员出口测试、凭据刷新和不同账号的 Resin lease。

## 质量保护

使用 `qualityGuard.requestRetry`，显式启用、`maxAttempts: 6`、`onExhausted: fail_closed`。
2026-09-22 修正了将快速合包、高推理 Token 比例和密文长度比例当作质量异常的规则。
相同 SSE 无论分包还是合包，推理摘要、密文和工具调用都按实际事件判定；工具调用不要求
额外输出可见思考。只检查已完成的无推理纯文本，30 秒观察期限后放行已有正文；空流和
明确上游错误独立处理，不混成 `missing_thinking`。保留账号绑定状态及有副作用工具的重放限制。
只有协议终止事件才表示响应完成；正文后的意外 EOF 由传输层记录为流不完整，
不会触发缺推理重试或 12 小时账号冷却。
工具结果后的答复允许直接给出正文，不要求再输出一段思考；只豁免紧接工具结果的这一轮，
后续用户新请求仍执行原检查。空流、上游错误、账号绑定和工具重放限制继续生效。

本机 `providerBuild.streamIdleTimeout` 通过管理员运行设置从 `2m` 调整为 `5m`，
支持 xhigh 的长推理间隔，并保持有界的语义空闲检测。设置写入数据库并热加载，
不能只修改启动 YAML 后假定生效。

旧的外置 `grok-quality-retry-proxy`、Sub2 `x-sub2-quality-retry` header override、
Nginx 动态端口映射及本地 protected-retry middleware 均退役。Nginx 直接转发 18000。
原先退出的 sidecar 不再承担请求质量保护，`qualityGuard.enabled: false`；
`requestRetry.enabled: true` 独立生效。上游可选 sidecar 工具保留在源码中。

## 验收

- 确认 `/healthz`、`/readyz`、前端子路径和发布回执的完整 SHA 与产物摘要。
- 刷新账号凭据、额度和模型目录，分别记录有效、停用、失效凭据和额度不足数量。
- 管理端「检测账号」固定检测 `grok-4.7`，模型级拒绝/额度阻断也按 `grok-4.7` 保存。
  Build 余额快照是按需更新的，验证额度前显式调用目标账号 `refresh-billing`；已有快照
  不会因凭据或模型同步自动变新。检测请求默认推理档位与单独的 xhigh 链路验收分开记录。
- Sub2 账号 2221 只映射完整名称 `grok-4.7`；通过管理员 API 更新以刷新调度缓存。
- 逐层验证 Responses 普通/流式、工具往返、图片输入和真实模型归属；HTTP 200 中的 SSE
  `response.failed` 不算成功。Router 验收必须核对实际模型，不能把降级到其它模型当作 Grok 成功。

`tools/smoke-grok-responses.py` 发送两轮无副作用的 Responses 请求，验证 Windows 路径、
Unicode、反斜杠和换行的工具参数保真，以及模型是否消费工具返回值。它不会执行模型工具，
不会自动重发，发现错误终态或实际模型不一致即失败。该工具属于原始 HTTP 协议验收；
Codex 客户端验收需要另用真实客户端，并核对 Router 审计中的实际路由。
工具结果消费、模型是否精确抄写输入字符串、流式参数与最终参数是否一致分别报告；
例如模型把 CRLF 生成成 LF 时仍继续验证第二轮，但总结果 `passed` 保持失败。

官方能力和计价来源：https://docs.x.ai/developers/models/grok-4.7 。

## 个性化提交维护

当前上游基线 `8535932b0783db2033657f36e2e1a84196c4e151`。个性化归并为部署与子路径、账号与模型能力、网关流式质量恢复三项职责。旧主线 `62dc5592` 和测试分支 `e18ce68f` 的有效改动映射见下表；现存 refs 中没有原文所称 `archive/pre-governance-20260922`，因此清理前必须另行建立并核对真实源码恢复引用。

普通日志使用应用原生保留策略，进程输出由 systemd journal 收集。部署配置中的凭据由 root 读取并通过 systemd 凭据机制交给服务。


### 2026-11-22 上游整合与最终验收

| 旧提交 | 当前职责与处理 |
| --- | --- |
| `e7b12aed`, `62dc5592` | 部署、前端子路径和备用 CI 原来源身份；独立 `mine-image.yml` 替代定制旧 workflow |
| `95a9affb`, `b80348fa`, `e89afeb8`, `ea26be15`, `e18ce68f` | 离线空账号启动、管理鉴权、诚实模型目录、前端资源与 ingress 重写验收；绑定本次候选 digest |
| `1e06fccf` | Grok 4.7 模型能力及账号检测 |
| `86310292` | 流式协议完成、纯文本缺推理恢复、工具结果回合豁免、传输分包一致性及工具参数验收 |

上游新增 `requestRetry.autoDisable` 与独立输出吞吐惩罚保持可配置且默认关闭。
开启 `autoDisable` 会同时开启请求质量检测；首次明确缺推理或达到所配置输出吞吐阈值会停用
账号。这个显式开关与纯文本缺推理分类分别处理；后者不按到达速度、Token 或密文比例判缺推理。
上游 Console 未绑定账号自动删除也保持默认关闭，不改变现有运行配置。

远程 CI 完成全套前后端检查及 amd64/arm64 构建后，只生成不可变 `sha-<完整 SHA>` 候选。
合并后的镜像 digest 必须在 GitHub-hosted runner 上通过离线空账号实例验收，才更新 `mine`、
`latest` 别名并上传接受的 image metadata。该验收使用真实候选镜像，验证原生管理鉴权、
无可用模型时 503 readiness、存活健康和带前缀资源；它不替代真实推理或浏览器渲染验收。

分支切换顺序：先保全旧源码 → 推送并索引独立 `mine-image.yml` → 默认分支设为 `mine`
→ 在仓库层停用上游 `ghcr-image.yml` → 精确 lease 同步纯上游 `main`。随后复用
`gci build mine-image.yml --ref mine` 的原自动请求，核对最终 SHA 和完整成功 job 集。

最终远端分支发布后，确认 `/root/grok2api` 干净且无其他写入者，fetch 并同步到同一
`origin/mine` SHA；核对本地 HEAD、远端 SHA、纯上游 main 和状态。运行 revision/digest
另行经正式发布入口验证；从临时工作树推送后拉镜像不会自动更新规范源码目录。

### 锁内旧库升级与发布

发布工具由最终 `mine-image.yml` 的 `release-tools` artifact 提供，安装至
`/opt/grok2api/deployment/<完整 SHA>/release-transaction.py`。入口为已安装
`compose-release.sh grok2api transaction <该固定脚本>`；同一 FD 9 发布锁覆盖镜像拉取、
拓扑核验、一致 SQLite 恢复点、旧列摘要、离线 schema-only 迁移、重复初始化、生产切换和三分钟观察。
`--schema-only` 只初始化数据库，不建立账号 provider 或后台刷新任务。副本只能使用
network-none、独立目录和合成配置；不继承生产 DSN。所有旧列及行数必须原样保留，新增缓存列单独验证。
候选已可能启动后失败，保全新数据库与凭据并明确 recovery_required，不盲目覆盖旧数据库或重放请求。
