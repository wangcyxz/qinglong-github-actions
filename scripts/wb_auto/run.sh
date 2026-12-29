#!/usr/bin/env bash
# WorkBuddy 自动签到 —— 青龙任务入口
# 用法：task wb_auto/run.sh -- auto     （auto = 签到 + 成长中心，一次做完）
#
# 注意：青龙对 .sh 任务是 **source** 执行的（otask.sh 里 `$which_program $file_param`
# 且 .sh 的 which_program 是 "."），所以 $0 是青龙自己的包装脚本，不能用它定位目录；
# 必须用 BASH_SOURCE[0]。同理不能 exec、不能随意 exit —— 会跳过青龙的收尾逻辑。
#
# 失败 / token 失效时通过 pushplus 推送：
#   优先使用青龙环境变量 PUSH_PLUS_TOKEN；未导出时回退到内置 token。
#   只有失败（needs_attention=true / result 非成功集合）才推送，成功不打扰。

ACTION="${1:-auto}"

# 本脚本所在目录（兼容被 source 和直接执行两种方式）
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# 解释器路径动态取，不写死版本号
PYTHON="$(command -v python3 || command -v python)"
if [ -z "${PYTHON}" ]; then
    echo '{"result":"ERROR","report":"容器内未找到 python3 解释器","needs_attention":true}'
    [ "${BASH_SOURCE[0]}" != "$0" ] && return 127 || exit 127
fi

# 单次运行的时间预算（秒）
: "${WORKBUDDY_BUDGET_SECONDS:=300}"
export WORKBUDDY_BUDGET_SECONDS

# run.py 的 stdout 是结果 JSON；stderr 原样透传
OUTPUT="$("${PYTHON}" "${DIR}/run.py" "${ACTION}")"
_CODE=$?
printf '%s\n' "${OUTPUT}"

# pushplus 推送（失败 / token 失效）
printf '%s\n' "${OUTPUT}" | "${PYTHON}" -c '
import sys, json, os, urllib.request

PUSH_TOKEN_FALLBACK = ""  # GitHub Actions 中只使用 Secret PUSH_PLUS_TOKEN

raw = sys.stdin.read().strip()
token = (os.environ.get("PUSH_PLUS_TOKEN") or "").strip() or PUSH_TOKEN_FALLBACK
if not token or not raw:
    sys.exit(0)

report = raw.splitlines()[-1]
try:
    data = json.loads(report)
except Exception:
    data = {"result": "UNKNOWN", "report": report}

result = str(data.get("result", ""))
growth = str(data.get("growth_result", ""))
needs = bool(data.get("needs_attention"))
OK = {"CLAIMED", "ALREADY", "INACTIVE", "GROWTH", "OK"}
growth_ok = (not growth) or growth in ("GROWTH", "OK", "GROWTH_OK")

if not needs and result in OK and growth_ok:
    sys.exit(0)

title = "WorkBuddy签到异常：" + (result or "UNKNOWN")
content = report[:1800]
payload = json.dumps({
    "token": token,
    "title": title,
    "content": content,
    "template": "txt",
}).encode("utf-8")
req = urllib.request.Request(
    "https://www.pushplus.plus/send",
    data=payload,
    headers={"Content-Type": "application/json"},
)
try:
    urllib.request.urlopen(req, timeout=15).read()
except Exception as exc:
    print("pushplus 推送失败:", exc, file=sys.stderr)
'

# 被 source 时用 return（否则会把青龙整个任务 shell 关掉，跳过收尾与状态记录）
if [ "${BASH_SOURCE[0]}" != "$0" ]; then
    return ${_CODE}
fi
exit ${_CODE}
