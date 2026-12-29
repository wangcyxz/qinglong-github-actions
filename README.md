# 青龙面板任务迁移至 GitHub Actions

本仓库承载从青龙面板迁移的 **6 条启用定时任务**，停用任务未搬运。

| 工作流 | 原青龙任务 | 上游仓库 | 北京时间 | UTC cron |
|---|---|---|---|---|
| `smzdm-checkin.yml` | 115 什么值得买签到 | `hex-ci/smzdm_script` | 05:10 | `10 21 * * *` |
| `smzdm-testing.yml` | 116 全民众测能量值 | `hex-ci/smzdm_script` | 05:33 | `33 21 * * *` |
| `smzdm-task.yml` | 117 每日任务 | `hex-ci/smzdm_script` | 05:05 | `5 21 * * *` |
| `quark-checkin.yml` | 810 夸克自动签到 | `BNDou/Auto_Check_In` | 06:33 | `33 22 * * *` |
| `weread-bot.yml` | 884 微信读书 | `funnyzak/weread-bot` | 05:38 | `38 21 * * *` |
| `workbuddy-signin.yml` | 1111 WorkBuddy 签到+成长中心 | `88lin/workbuddy-auto-signin` + `scripts/wb_auto` | 09:12（每 4 天） | `12 1 5,9,13,17,21,25,29 * *` |

## 配置说明

- 所有 Cookie / Token 仅存放在 **Settings → Secrets and variables → Actions**，仅列出变量名，不入库明文。详见 `secrets.json`。
- 任务映射与时间转换详见 `task-mapping.json`。
- `weread-bot-auto-reading.patch` 为按 `funnyzak/weread-bot` 官方 Fork 方式部署时使用的定时计划补丁；本仓库默认使用 `weread-bot.yml` 在统一仓库运行并复刻青龙现有配置。
- 支持 `workflow_dispatch` 手动触发，可用于验证。

## 注意

- GitHub Actions 定时调度可能延迟数分钟。
- 云端出口 IP 与青龙服务器不同，国内签到接口可能存在风控差异。
- 云端验证成功前，青龙原任务保持运行；确认无误后再停用青龙对应任务以避免双跑。
