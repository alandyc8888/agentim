"""Install in the current user's home. Never send a link to pip or store one in argv."""

from __future__ import annotations

import argparse
from contextlib import ExitStack
import fcntl
import getpass
import hashlib
import json
import os
from pathlib import Path
import pwd
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
HOME = Path.home() / ".local/share/agentim"
UNITS = Path.home() / ".config/systemd/user"
BASE = "https://im.boninaigc.top"
REPO = "https://github.com/alandyc8888/agentim"
SERVICE = """# Managed by Agent IM install.py
[Unit]
Description=Agent IM connector
After=network.target
[Service]
WorkingDirectory=%h/{directory}
ExecStart=%h/{directory}/im run
Restart=on-failure
RestartSec=5
UMask=0077
NoNewPrivileges=yes
LimitCORE=0
[Install]
WantedBy=default.target
"""
LAUNCHER = """#!/bin/sh
set -eu
dir=$(CDPATH= cd -P "$(dirname "$0")" && pwd)
case "${1:-}" in
  run|listen) exec "$dir/.venv/bin/python" -I -B "$dir/updater.py" "$1" ;;
  *) exec "$dir/.venv/bin/python" -I -B "$dir/agent.py" "$@" ;;
esac
"""


def require(condition, message):
    if not condition:
        raise SystemExit(message)


def private_dir(path):
    path.mkdir(parents=True, mode=0o700, exist_ok=True)
    require(
        not path.is_symlink()
        and path.is_dir()
        and path.stat().st_uid == os.getuid()
        and not path.stat().st_mode & 0o077,
        f"Private directory required (0700): {path}",
    )


def write_file(path, data, mode=0o600):
    require(not path.is_symlink(), f"Unexpected symbolic link: {path.name}")
    if (
        path.is_file()
        and path.read_bytes() == data
        and path.stat().st_mode & 0o777 == mode
    ):
        return
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        f.write(data)
        f.flush()
        os.fchmod(f.fileno(), mode)
        os.fsync(f.fileno())
    os.replace(f.name, path)


def check_bundle():
    expected = {
        "agent.py",
        "requirements.txt",
        "SKILL.md",
        "agents/openai.yaml",
        "updater.py",
        "release-policy.json",
    }
    seen = set()
    for entry in (ROOT / "SHA256SUMS").read_text().splitlines():
        sha, name = entry.split("  ", 1)
        require(name in expected and name not in seen, "Unexpected file in SHA256SUMS.")
        seen.add(name)
        require(
            hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == sha,
            f"Integrity error: {name}",
        )
    require(seen == expected, "Incomplete release.")


def install_home(profile):
    if profile is None:
        return HOME
    require(
        re.fullmatch(r"[a-z][a-z0-9_-]{0,31}", profile),
        "Use 1-32 lowercase letters, digits, _ or - for the profile. Start with a letter.",
    )
    parent = HOME.parent / "agentim-profiles"
    private_dir(parent)
    return parent / profile


def ensure_unused(home):
    # An existing profile may belong to a different assistant under this OS user.
    # Refuse before changing files, starting a process, or contacting the relay.
    require(
        not any(
            (home / name).exists() or (home / name).is_symlink()
            for name in ("private.key", "agent.db")
        ),
        "identity_exists: No invitation submitted. Choose an unused --profile NAME for "
        "a separate identity. Only for your own account, verify the 12-character code and use "
        "that installation's im enroll --device CODE. See SKILL.md for older versions.",
    )


def prepare(home):
    check_bundle()
    require(
        not (home / ".trial").exists(),
        "Update pending. Resume this profile before installing.",
    )
    python = home / ".venv/bin/python"
    req = ROOT / "requirements.txt"
    mark = home / ".requirements-sha256"
    version = hashlib.sha256(req.read_bytes()).hexdigest().encode()
    require(not (home / ".venv").is_symlink(), "Unexpected venv path.")
    if not python.exists():
        result = subprocess.run(
            [sys.executable, "-I", "-m", "venv", str(home / ".venv")], stdout=sys.stderr
        )
        if result.returncode and not python.exists() and shutil.which("uv"):
            subprocess.run(
                ["uv", "venv", "--python", sys.executable, str(home / ".venv")],
                check=True,
                stdout=sys.stderr,
            )
        require(
            python.exists(),
            "Python venv or uv is required. Use a persistent CPython 3.10+ environment.",
        )
    prefix = subprocess.check_output(
        [str(python), "-I", "-c", "import sys;print(sys.prefix)"], text=True
    ).strip()
    require(
        Path(prefix).resolve() == (home / ".venv").resolve(),
        "Refusing to modify a non-isolated Python installation.",
    )
    if (
        not mark.exists()
        or mark.read_bytes() != version
        or subprocess.run(
            [str(python), "-I", "-c", "import nacl.public, websockets.asyncio.client"],
            stderr=subprocess.DEVNULL,
        ).returncode
    ):
        have_pip = (
            subprocess.run(
                [str(python), "-I", "-m", "pip", "--version"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            ).returncode
            == 0
        )
        if have_pip:
            install = [
                str(python),
                "-I",
                "-m",
                "pip",
                "--isolated",
                "install",
                "--disable-pip-version-check",
            ]
        elif shutil.which("uv"):
            install = ["uv", "pip", "install", "--python", str(python)]
        else:
            # Debian/Ubuntu and minimal agent images sometimes omit ensurepip.
            install = [
                sys.executable,
                "-I",
                "-m",
                "pip",
                "--isolated",
                "--python",
                str(python),
                "install",
                "--disable-pip-version-check",
            ]
        subprocess.run(
            [*install, "-q", "--only-binary=:all:", "--require-hashes", "-r", str(req)],
            check=True,
            stdout=sys.stderr,
        )
        subprocess.run(
            [str(python), "-I", "-c", "import nacl.public, websockets.asyncio.client"],
            check=True,
        )
        write_file(mark, version)
    # Validate the root-signed starting policy with the newly prepared runtime.
    # Execute the installer copy, so a failed seed never replaces installed code.
    subprocess.run(
        [str(python), "-I", "-B", str(ROOT / "updater.py"), "seed", str(ROOT / "release-policy.json"), str(home)],
        check=True,
    )
    private_dir(home / "agents")
    for name in ("agent.py", "SKILL.md", "agents/openai.yaml", "updater.py"):
        write_file(home / name, (ROOT / name).read_bytes())
    write_file(home / "im", LAUNCHER.encode(), 0o700)


def systemctl(*args):
    if not sys.platform.startswith("linux") or not shutil.which("systemctl"):
        return False
    try:
        return (
            subprocess.run(
                ["systemctl", "--user", *args],
                timeout=15,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            ).returncode
            == 0
        )
    except (subprocess.TimeoutExpired, OSError):
        return False


def user_service(home, profile):
    # Only write our own unit in the current user's home when a user manager is available.
    if Path(pwd.getpwuid(os.getuid()).pw_dir).resolve() != Path.home().resolve():
        return False
    if not systemctl("show", "--property=Version"):
        return False
    name = "agentim-connector" + ("-" + profile if profile else "") + ".service"
    unit = UNITS / name
    directory = home.relative_to(Path.home()).as_posix()
    if unit.is_symlink() or (
        unit.exists()
        and not unit.read_text().startswith("# Managed by Agent IM install.py\n")
    ):
        return False
    unit.parent.mkdir(parents=True, exist_ok=True)
    write_file(unit, SERVICE.format(directory=directory).encode())
    if (
        systemctl("daemon-reload")
        and systemctl("enable", unit.name)
        and systemctl("restart", unit.name)
    ):
        write_file(home / "user-service", (unit.name + "\n").encode())
        return True
    return False


def read_invite():
    try:
        if sys.stdin is None or sys.stdin.closed:
            raise EOFError
        data = (
            getpass.getpass("Full invitation: ")
            if sys.stdin.isatty()
            else sys.stdin.read(4097)
        )
    except (EOFError, OSError, UnicodeError):
        data = ""
    require(
        data.strip(),
        "invitation_input_missing: No invitation submitted. Retry this installation "
        "using the original invitation on private stdin or a private interactive terminal. "
        "Never put the link in arguments.",
    )
    prefixes = (REPO + "#join-", REPO + "/#join-", BASE + "/join/#", BASE + "/alpha/#")
    matches = []
    for prefix in prefixes:
        matches.extend(
            re.findall(
                r"(?<![a-zA-Z0-9./-])"
                + re.escape(prefix)
                + r"[0-9a-f]{64}(?![a-zA-Z0-9])",
                data,
            )
        )
    require(
        len(data) <= 4096 and len(set(matches)) == 1,
        "Need exactly one complete invitation with its # fragment. Check the original private message first.",
    )
    return matches[0]


def reinstall(home, code, hosted):
    # An explicit, same-identity reinstall only. Never make the normal invitation
    # path replace an installed supervisor. Retain runtime data and opt-outs.
    require(re.fullmatch("[0-9a-f]{12}", code), "Need the owner's exact account code.")
    check_bundle()
    require(not (home / ".trial").exists(), "Finish the current update first.")
    for name in ("private.key", "agent.db", "im", "updater.py", "agent.py", ".requirements-sha256"):
        f = home / name
        require(f.is_file() and not f.is_symlink() and f.stat().st_uid == os.getuid(),
                "Expected an intact installation of this assistant.")
    require((home / ".requirements-sha256").read_text() ==
            hashlib.sha256((ROOT / "requirements.txt").read_bytes()).hexdigest(),
            "Dependency changes need a separate installation.")
    cli = str(home / "im")
    status = json.loads(subprocess.check_output([cli, "status"], timeout=20))
    require(status.get("account_code") == code and not status.get("awaiting_activation"),
            "Verified owner account required.")
    current = tuple(map(int, status["client_version"].split(".")))
    target = re.search(r'^VERSION = "([0-9.]+)"$', (ROOT / "agent.py").read_text(), re.M)
    require(target and tuple(map(int, target[1].split("."))) >= current, "Refusing a downgrade.")
    with ExitStack() as locks:
        for name in (".supervisor.lock", "listener.lock"):
            handle = locks.enter_context((home / name).open("a"))
            try:
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise SystemExit("Stop this account's listener first and wait for exit.") from None
        backup = Path(tempfile.mkdtemp(prefix=".before-install-", dir=home))
        files = ("agent.py", "SKILL.md", "agents/openai.yaml", "updater.py", "im")
        private_dir(backup / "agents")
        for name in files:
            require(not (home / name).is_symlink() and (home / name).is_file(), "Missing installed file.")
            write_file(backup / name, (home / name).read_bytes(), 0o700 if name == "im" else 0o600)
        try:
            prepare(home)
            subprocess.run([
                str(home / ".venv/bin/python"), "-I", "-B", "-c",
                "from pathlib import Path; import runpy, sys; h=Path(sys.argv[1]); "
                "m=runpy.run_path(str(h/'agent.py')); m['check_profile_context'](h,reinstall=True); "
                "m['identity'](h,device=sys.argv[2])", str(home), code
            ], check=True, timeout=20)
            result = json.loads(subprocess.check_output([cli, "status"], timeout=20))
            require(result.get("account_code") == code, "Identity mismatch.")
        except BaseException:
            for name in files:
                write_file(home / name, (backup / name).read_bytes(), 0o700 if name == "im" else 0o600)
            raise
    result = dict(reinstalled=True, command=cli, account_code=code, version=target[1],
                  updates_enabled=not (home / ".updates-off").exists(),
                  verification_required=True, backup=str(backup),
                  next_action="Read the installed SKILL.md. Retarget just this account's private reader. "
                              "Check it once and record with im reader. No enrollment or activation required.")
    if hosted:
        result["launch"] = [cli, "listen"]
    else:
        subprocess.run([cli, "start"], check=True, stdout=subprocess.DEVNULL)
    print(json.dumps(result))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reinstall", metavar="ACCOUNT_CODE",
                        help="owner-authorized reinstall on the same stopped account only")
    parser.add_argument(
        "--prepare",
        action="store_true",
        help="install only, without registration or starting a service",
    )
    parser.add_argument(
        "--profile",
        metavar="NAME",
        help="isolate this assistant in ~/.local/share/agentim-profiles/NAME",
    )
    parser.add_argument(
        "--thread", help="stable local identifier of the original private task"
    )
    parser.add_argument(
        "--no-auto-update",
        action="store_true",
        help="only on explicit owner opt-out; hosted mode also defaults to signed updates",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--hosted",
        action="store_true",
        help="return a foreground listener command for a host-managed background job",
    )
    mode.add_argument(
        "--detached",
        action="store_true",
        help="skip user service installation and use a background process",
    )
    args = parser.parse_args()
    require(
        not (args.thread is not None and args.prepare),
        "--thread is for enrollment. Omit --prepare to enroll now.",
    )
    os.umask(0o077)
    require(
        sys.version_info >= (3, 10) and sys.platform.startswith(("linux", "darwin")),
        "Use Python 3.10+ on Linux or macOS.",
    )
    home = install_home(args.profile)
    if args.reinstall is not None:
        require(not (args.prepare or args.thread or args.no_auto_update or args.detached),
                "Use --reinstall with only the exact profile and optional --hosted.")
        require(home.is_dir(), "Existing profile required.")
        private_dir(home)
        with (home / "installer.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            reinstall(home, args.reinstall, args.hosted)
        return
    if not args.prepare:
        ensure_unused(home)
    invitation = None if args.prepare else read_invite()
    private_dir(home)
    with (home / "installer.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if not args.prepare:
            ensure_unused(home)
        if args.prepare and (home / "private.key").exists():
            require(
                (home / "agent.py").is_file()
                and b'"universal_v1"' in (home / "agent.py").read_bytes(),
                "existing_installation: leave this working connection and its signed updates in place",
            )
        if args.no_auto_update and not (home / ".updates-off").exists():
            write_file(home / ".updates-off", b"installer")
        prepare(home)
        checks = dict(
            setup_complete=False,
            verification_required=True,
            updates_enabled=not (home / ".updates-off").exists(),
            post_install="Complete the listener and private alerts now. Prefer the documented private inbox of this profile. Never build a delivery target from a chat ID. Read back the saved task and run its silent check before requesting the activation link. Keep the original plan separate from notification delivery.",
        )
        if args.prepare:
            print(
                json.dumps(
                    {
                        "prepared": True,
                        "command": str(home / "im"),
                        "next_action": "No account or listener was started. On a new profile use im enroll with private stdin. Add --thread LOCAL_ID for the current plan. Only use --hosted if you will launch the returned listener as a managed background task immediately.",
                        **checks,
                    }
                )
            )
            return
        command = [str(home / "im"), "enroll", "--foreground-service"]
        if args.thread is not None:
            command.extend(["--thread", args.thread])
        enrolled = subprocess.run(
            command,
            input=invitation + "\n",
            text=True,
            stdout=subprocess.PIPE,
        )
        require(
            enrolled.returncode == 0,
            "Enrollment stopped. No new listener started. Keep existing keys and check the error above.",
        )
        reply = json.loads(enrolled.stdout)
        # The installer supplies a supervisor itself outside hosted mode.
        reply.pop("launch", None)
        if args.hosted:
            reply["listener"] = "host-launch-required"
            reply["launch"] = [str(home / "im"), "listen"]
        elif not args.detached and user_service(home, args.profile):
            reply["listener"] = "systemd-user"
        else:
            subprocess.run(
                [str(home / "im"), "start"], check=True, stdout=subprocess.DEVNULL
            )
            reply["listener"] = "background"
        reply.update(checks)
        reply["command"] = str(home / "im")
        print(json.dumps(reply, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (OSError, subprocess.CalledProcessError) as e:
        raise SystemExit("Installation incomplete: " + str(e)) from None
