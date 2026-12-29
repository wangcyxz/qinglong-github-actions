#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""WorkBuddy 自动签到 —— 青龙运行入口。

职责：把青龙里的凭据交给上游脚本 signin.py，然后原样输出它的结果。

凭据传递（关键）：
    上游 signin.py 从 workbuddy-desktop.info 读登录态，那是桌面端写出的文件；
    青龙跑在 NAS 容器里，没有 WorkBuddy 桌面端，也就没有那个文件和它的解密运行时。
    因此这里改为从青龙环境变量取「明文 accessToken + uid」，在**匿名内存文件（memfd）**
    里拼出同样的 {"auth":..., "account":...} 结构，用 WORKBUDDY_AUTH_FILE 指过去。
    memfd 没有文件实体，不进磁盘、不留残留；退出即随进程消失。
    memfd 不可用时退回 /dev/shm（tmpfs，仍不落盘），再不行才用临时文件并立即删除。

    注意：signin.py 只在凭据是**明文**时才不需要客户端运行时；若 env 里放的是
    $wbEncrypted 信封，本入口会直接报错而不是发一个无效 token 出去。

退出码策略：
    签到那部分（run_auto）结果属于 CLAIMED/ALREADY/INACTIVE 即视为成功 → 退出 0，
    成长中心（派猫/领礼物/盲盒…）的失败不改变这个结论，只在 JSON 里如实呈现。
    签到本身失败（NO_AUTH / AUTH_REJECTED / NETWORK / ERROR …）→ 透传上游退出码。
"""

import base64
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SIGNIN = os.path.join(HERE, "signin.py")

TOKEN_ENV = "WB_REWARD_ACCESS_TOKEN"
UID_ENV = "WB_REWARD_UID"

# signin.py 自己的 token 校验规则，这里提前挡一道，避免把信封当 token 发出去
TOKEN_RE = re.compile(r"^[A-Za-z0-9._~+/-]+=*$")

# 签到被视为达成的结果集合
CHECKIN_OK = {"CLAIMED", "ALREADY", "INACTIVE"}


def _fail(report, code=2):
    print(json.dumps({"result": "ERROR", "report": report, "needs_attention": True},
                     ensure_ascii=False))
    return code


def _credential_payload():
    """从环境变量拼出上游脚本要的会话结构；不打印、不返回任何敏感值。"""
    token = (os.environ.get(TOKEN_ENV) or "").strip()
    uid = (os.environ.get(UID_ENV) or "").strip()
    if not token:
        raise _Fail("未读到 %s，请在青龙环境变量中配置明文 accessToken" % TOKEN_ENV)
    if not uid:
        raise _Fail("未读到 %s，请在青龙环境变量中配置 uid" % UID_ENV)
    if not TOKEN_RE.match(token):
        raise _Fail("%s 不是可用的明文 token（含非法字符或为空）" % TOKEN_ENV)
    if token.startswith("eyJ"):
        # base64 的 {"suite":...} 信封开头同样是 eyJ，这里给出明确指引
        try:
            head = json.loads(base64.b64decode(token + "=" * (-len(token) % 4)))
            if isinstance(head, dict) and "suite" in head:
                raise _Fail("%s 是加密信封（$wbEncrypted），不是明文 token；"
                            "青龙里没有解密运行时，请改为注入明文 accessToken" % TOKEN_ENV)
        except (ValueError, UnicodeDecodeError):
            pass
    return json.dumps({"auth": {"accessToken": token}, "account": {"uid": uid}},
                      ensure_ascii=False).encode("utf-8")


class _Fail(Exception):
    pass


def _run_with_memfd(payload, argv):
    """首选：匿名内存文件，无文件实体、零残留。"""
    fd = os.memfd_create("wb_auth", flags=0)
    try:
        os.write(fd, payload)
        os.lseek(fd, 0, os.SEEK_SET)
        env = dict(os.environ, WORKBUDDY_AUTH_FILE="/proc/self/fd/%d" % fd)
        return subprocess.run(argv, env=env, capture_output=True, text=True,
                              pass_fds=(fd,))
    finally:
        os.close(fd)


def _run_with_tmpfs(payload, argv):
    """退路：/dev/shm（tmpfs，仅内存）+ 0600 + 用完立即删除；再不行才用普通临时文件。"""
    import tempfile
    for base in ("/dev/shm", None):
        try:
            fd, path = tempfile.mkstemp(prefix=".wb_auth_", dir=base)
        except OSError:
            continue
        try:
            os.fchmod(fd, 0o600)
            os.write(fd, payload)
            os.close(fd)
            env = dict(os.environ, WORKBUDDY_AUTH_FILE=path)
            return subprocess.run(argv, env=env, capture_output=True, text=True)
        finally:
            try:
                with open(path, "rb+") as f:      # 先覆盖再删，避免残留可读内容
                    f.write(b"\0" * len(payload))
                os.unlink(path)
            except OSError:
                pass
    raise RuntimeError("凭据通道不可用：memfd 与 tmpfs 均失败")


def main():
    action = sys.argv[1] if len(sys.argv) > 1 else "auto"
    if not os.path.exists(SIGNIN):
        return _fail("找不到上游脚本：%s" % SIGNIN)

    try:
        payload = _credential_payload()
    except _Fail as exc:
        return _fail(str(exc))

    argv = [sys.executable, SIGNIN, action]
    try:
        proc = _run_with_memfd(payload, argv)
    except (AttributeError, OSError, NotImplementedError):
        try:
            proc = _run_with_tmpfs(payload, argv)
        except RuntimeError as exc:
            return _fail(str(exc))

    out = (proc.stdout or "").strip()
    err = (proc.stderr or "").strip()
    if out:
        print(out)
    if err:
        print(err, file=sys.stderr)
    if proc.returncode == 0 and not out:
        return 0

    try:
        body = json.loads([l for l in out.splitlines() if l.strip()][-1])
    except (ValueError, IndexError):
        return proc.returncode if out or err else 2

    if body.get("result") in CHECKIN_OK:
        return 0
    return proc.returncode or 1


if __name__ == "__main__":
    sys.exit(main())
