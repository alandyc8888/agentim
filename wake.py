"""Capability trial for an existing, privately authorized v0.11.1 account."""

import argparse
import json
from pathlib import Path
import re
import shlex
import subprocess
import sys
import time

# The v1 wire protocol calls its file transport "muse". No host API is used.
FILE = "muse"


def choose(capabilities):
    if "private-callback" in capabilities:
        if "silent-check" in capabilities:
            return "file"
        if "completion" in capabilities:
            return "completion"
    return "manual"


def claim(home, deadline):
    if time.time() >= deadline:
        return "EXPIRED"
    try:
        (home / ".muse-wake").replace(home / ".muse-wake.claimed")
    except FileNotFoundError:
        return "IDLE"
    return "WAKE"


def main():
    p = argparse.ArgumentParser()
    p.add_argument("action", choices=["plan", "arm", "check", "events", "verify"])
    p.add_argument("--account", required=True)
    p.add_argument("--im", type=Path, required=True)
    p.add_argument("--until", type=int, required=True)
    p.add_argument(
        "--has",
        nargs="+",
        default=[],
        choices=["private-callback", "silent-check", "completion"],
    )
    a = p.parse_args()
    im = a.im.absolute()
    if not re.fullmatch("[0-9a-f]{12}", a.account) or im.name != "im":
        p.error("expected verified account code and absolute im executable")
    if a.action == "check":
        print(claim(im.parent, a.until))
        return

    def run(*args):
        return json.loads(subprocess.check_output([im, *args], timeout=12))

    status = run("status")
    if status["account_code"] != a.account:
        p.error("wrong identity")
    if a.action == "verify":
        print(json.dumps(run("verify")))
        return
    now = int(time.time())
    if not now < a.until <= now + 3600:
        p.error("test window must be active, max one hour")
    mode = choose(a.has)

    def cmd(op):
        return shlex.join(
            [
                sys.executable,
                "-I",
                str(Path(__file__).resolve()),
                op,
                "--im",
                str(im),
                "--account",
                a.account,
                "--until",
                str(a.until),
            ]
        )

    if a.action == "plan":
        plan = dict(mode=mode)
        if mode == "file":
            plan.update(check=cmd("check"), events=cmd("events"), interval_seconds=5)
        elif mode == "completion":
            plan.update(
                wait=shlex.join(
                    [str(im), "wait-event", "--timeout", str(a.until - now)]
                ),
                events=cmd("events"),
            )
        if mode != "manual":
            plan.update(
                arm=cmd("arm") + " --has " + " ".join(a.has),
                verify=cmd("verify"),
                ack=shlex.join([str(im), "wake-ack", "CODE"]),
            )
        print(json.dumps(plan))
    elif a.action == "arm":
        watch = status["event_watch"]
        if mode == "manual" or watch["running"] or watch["transport"] != "fallback":
            p.error("requires an unbound test account without an existing watcher")
        run(
            "host-bind",
            FILE if mode == "file" else "fallback",
            "--since",
            str(now),
            "--until",
            str(a.until),
        )
        print("armed, not verified")
    else:
        watch = status["event_watch"]
        if watch["host_until"] != a.until or watch["transport"] not in (
            FILE,
            "fallback",
        ):
            p.error("stale callback")
        print(json.dumps(run("events", "--host", watch["transport"])))


if __name__ == "__main__":
    main()
