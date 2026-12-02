# Grok2API fork maintenance

## 生产服务器发布与日志约定

- 本服务器只编辑、审查和推送源码，拉取 GitHub CI 已验证的镜像或发布包并运行。禁止在任意工作树、临时目录、本机容器或 self-hosted runner 下载/安装项目依赖、编译、构建、打包或构造镜像；已有缓存也不构成例外。
- 依赖安装、类型检查、编译型测试和镜像/发布包构建全部交给 GitHub-hosted Actions。禁止在本机运行 npm/pnpm/yarn install、pip install、cargo fetch/build/test/check、go mod download/build/test、docker build/buildx build、compose build/up --build 或等价脚本。无需下载和编译的静态检查与现有工具的运行验收可以执行。
- 发布顺序是审查源码、提交推送、远程 CI 通过、核对完整 Git SHA 与镜像 digest/产物校验和，再由项目既有发布入口更新。保持现有端口、网络、数据挂载、认证和健康门禁。
- 普通运行日志默认保留最近 3 天，并设置合理的文件/行数/容量上限；已有原生有界策略优先复用。清理只淘汰最旧且已结束的记录，保护正在写入的文件、进行中的请求和活跃会话。禁止直接删除运行数据库、WAL/SHM 或 Docker 活动日志文件；容量不足时不得绕过保护删除最新记录。
- 消费、账单、防重、账户凭证、业务状态与恢复数据按各自职责保留，不能以“日志”名义删除。Router、Sub2 和 Metapi 的专门保留合同优先。
- 同一恢复链最多保留一组最新且已验证完整的恢复点；若它引用独立依赖、密钥或数据库组件，这些共同构成一组。活动发布、尚未验收的恢复点和唯一凭证副本继续保护；旧副本须确认替代关系和无引用后退役。
- 临时开发工作树在提交已由主线或持久远端分支保全、未提交改动已妥善保存、测试退出且没有任务/服务引用后，用 git worktree remove 收尾；不得用 --force 丢弃独有改动。

## 个性化提交

上游为 chenyme/grok2api，upstream/main 先同步到最新，再保留三项职责：部署与子路径、账号与模型能力、网关流式质量恢复。每项以独立提交表达；改写已发布分支先保留恢复 ref，再使用绑定旧 SHA 的 --force-with-lease。

凭据和认证导出只存放在仓库外的受限运行/恢复目录，禁止推送到此公开 fork。Grok 注册工具已独立退役，不得重新加入线上链路。

## 分支结构与源码同步

- `main` 是所选上游 `chenyme/grok2api` 的原样镜像；`mine` 是生产定制分支，GitHub 默认分支也使用 `mine`。先核对上游和旧生产完整 SHA，在隔离工作树按部署与子路径、账号模型、网关质量职责重建，不按修复次数拆散提交。
- 上游 `ghcr-image.yml` 会在 `main` 推送时发布镜像。Fork 在仓库层停用该 workflow，定制仅由独立 `mine-image.yml` 发布；更改默认分支不能替代停用上游 workflow。
- 历史重组先保存旧源码恢复引用并核对远端旧 SHA，使用精确 lease；旧提交到新职责映射留在部署文档。清理临时分支前核对独有提交、会话归属和实际运行引用。
- 编辑规范目录或隔离工作树 → 本地提交 → 推送 `mine` → `gci build mine-image.yml --ref mine` 复用自动请求 → 最终 SHA 的 hosted CI 验收 → 已登记锁内发布。所有编译与依赖安装仍在 GitHub-hosted CI。
- 发布远端最终分支后，核对 `/root/grok2api` 未提交内容及其他工作树占用，fetch 并将干净规范目录同步到已确认 `origin/mine` 的完整 SHA。记录本地 HEAD、远端 SHA、纯上游 main 和工作区状态；源码同步与运行镜像部署分别核对，不能只拉 CI 镜像就宣称源码已经同步。
- 生产使用 `grok2api.service`，运行 MINE CI 导出的原生发布包。安装的 `/usr/local/sbin/grok2api-native-release` 持有 `/run/lock/grok2api-deploy.lock`，切换后观察健康 3 分钟。业务数据和凭据按原生恢复链保护。

### 升级回归要求

- 如果新增或修改持久化字段，升级回归必须从上一生产 schema 起步，验证原凭据、关联、配额和诊断状态完整保留，并验证重复初始化幂等。Console 缓存字段按可重建缓存验证空默认值、NOT NULL 和长度约束；禁止把敏感真实凭据放入测试固件。
- SQLite 报告空字符串默认值时，测试应核验默认值语义，兼容等价 SQL literal 表示；同时验证迁移已有行得到空缓存值。
- `main` 推送可能触发仓库侧发布工作流；文档或测试的 main-only 治理更新也须先审阅实际 workflow。最终源码交付以 `origin/mine` 的完整 SHA 为准。
