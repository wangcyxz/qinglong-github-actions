# 青龙面板任务迁移至 GitHub Actions

本仓库承载从青龙面板迁移的 **4 条启用工作流**（覆盖 6 条青龙任务，其中 smzdm 3 条已合并），停用任务未搬运。

| 工作流 | 原青龙任务 | 上游仓库 | 北京时间 | UTC cron |
|---|---|---|---|---|
| `smzdm-all.yml` | 115 签到 → 117 每日任务 → 116 全民众测能量值（顺序执行，间隔随机 0–10 秒） | `hex-ci/smzdm_script` | 05:05 | `5 21 * * *` |
| `quark-checkin.yml` | 810 夸克自动签到 | `BNDou/Auto_Check_In` | 06:33 | `33 22 * * *` |
| `weread-bot.yml` | 884 微信读书 | `funnyzak/weread-bot` | 05:38 | `38 21 * * *` |
| `workbuddy-signin.yml` | 1111 WorkBuddy 签到+成长中心 | `88lin/workbuddy-auto-signin` + `scripts/wb_auto` | 09:12（每 4 天） | `12 1 5,9,13,17,21,25,29 * *` |

## 配置说明

- 所有 Cookie / Token 仅存放在 **Settings → Secrets and variables → Actions**，仅列出变量名，不入库明文。详见 `secrets.json`。
- 任务映射与时间转换详见 `task-mapping.json`。
- `weread-bot-auto-reading.patch` 为按 `funnyzak/weread-bot` 官方 Fork 方式部署时使用的定时计划补丁；本仓库默认使用 `weread-bot.yml` 在统一仓库运行并复刻青龙现有配置。
- 支持 `workflow_dispatch` 手动触发，可用于验证。

## 注意

- 定时调度由 Cloudflare Worker `ql-cron-dispatcher` 单源按 UTC 时:分触发 `workflow_dispatch`；4 条工作流已移除 GitHub 原生 `schedule`，以避免原生调度不触发或延迟数小时补发造成双跑。
- 云端出口 IP 与青龙服务器不同，国内签到接口可能存在风控差异。
- `smzdm-all.yml` 会在 checkout 后移除上游 `env.js` 中检测 `GITHUB` 环境变量即 `process.exit(0)` 的守卫；否则 GitHub Actions 注入的 `GITHUB_*` 变量会让三条脚本静默秒退、工作流显示假成功。
- `weread-bot.yml` 将 `WEREAD_CURL_STRING` 写入 `curl_command.txt` 而非以环境变量注入，并设 `notification.triggers.multi_user_summary: false`，使单账号与青龙一致走单用户模式，只保留一条 PushPlus 会话统计推送；`workflow_dispatch` 支持 `dry_run_only` 仅验证配置。
- 云端验证成功前，青龙原任务保持运行；确认无误后再停用青龙对应任务以避免双跑。
