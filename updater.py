"""Stable update supervisor. Only the installer can replace this trust root."""

import ast
import base64
import fcntl
import hashlib
import io
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import tempfile
import time
import zipfile

from nacl.signing import VerifyKey

PIN = "5af8e9d923eb875ad5f509de6b9200d8404a95b21017e1e5410a21144fd41859"
FILES = ("SKILL.md", "agents/openai.yaml", "agent.py")
DOMAIN = b"agentim-update/v1:"
HOME = Path(__file__).resolve().parent
LIMIT = 240000


def check(ok):
    if not ok:
        raise ValueError("invalid release")


def packed(obj):
    return json.dumps(obj, separators=(",", ":"), sort_keys=True).encode()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def version(s):
    check(re.fullmatch(r"(0|[1-9][0-9]{0,5})(\.(0|[1-9][0-9]{0,5})){2}", s))
    return tuple(map(int, s.split(".")))


def eligible(me, meta):
    percent = meta["percent"]
    check(type(percent) is int and 0 <= percent <= 100)
    return int(sha((me + meta["version"]).encode())[:8], 16) % 100 < percent


def atomic(path, data):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    os.replace(f.name, path)
    fd = os.open(path.parent, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def metadata(code):
    tree = ast.parse(code)
    compile(tree, "agent.py", "exec")
    return {
        t.id: ast.literal_eval(n.value)
        for n in tree.body
        if isinstance(n, ast.Assign)
        for t in n.targets
        if isinstance(t, ast.Name) and t.id in ("VERSION", "PROTOCOL", "BASE")
    }


def validate(home, offer, me):
    m = offer["manifest"]
    VerifyKey(bytes.fromhex(PIN)).verify(DOMAIN + packed(m), bytes.fromhex(offer["signature"]))
    current = metadata((home / "agent.py").read_bytes())
    check(m["protocol"] == current["PROTOCOL"] == 1 and eligible(me, m))
    check(version(m["version"]) > version(current["VERSION"]))
    check(m["issued"] - 300 <= time.time() < m["expires"] <= m["issued"] + 90 * 86400)
    blob = base64.b64decode(offer["archive"], validate=True)
    check(len(blob) <= LIMIT and sha(blob) == m["sha256"])
    check(not (home / "agents").is_symlink() and (home / "agents").is_dir())
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        check(len(z.namelist()) == len(set(z.namelist())) <= 12)
        check(sum(f.file_size for f in z.infolist()) <= 1000000)
        check(z.read("agentim/updater.py") == (home / "updater.py").read_bytes())
        check(
            sha(z.read("agentim/requirements.txt")) == (home / ".requirements-sha256").read_text()
        )
        files = {name: z.read("agentim/" + name) for name in FILES}
    check(metadata(files["agent.py"]) == dict(current, VERSION=m["version"]))
    for name in FILES:
        check(files[name] and (home / name).is_file() and not (home / name).is_symlink())
    return files


def state(home):
    p = home / ".update-state"
    return json.loads(p.read_bytes()) if p.exists() else {"state": "current"}


def mark(home, status, target):
    atomic(home / ".update-state", packed(dict(state=status, target=target)))


def stage(home, offer, me):
    target = offer.get("manifest", {}).get("version", "")
    try:
        version(target)
        validate(home, offer, me)
        atomic(home / ".candidate", packed({"me": me, "offer": offer}))
        return True
    except Exception:
        mark(home, "rejected", target if isinstance(target, str) and len(target) <= 20 else "")
        return False


def restore(home):
    journal = home / ".trial"
    target = journal.read_text()
    saved = json.loads((home / ".previous").read_bytes())
    check(not (home / "agents").is_symlink())
    for name in FILES:
        atomic(home / name, base64.b64decode(saved[name], validate=True))
    mark(home, "rolled_back", target)
    journal.unlink()


def apply(home):
    candidate = home / ".candidate"
    item = json.loads(candidate.read_bytes())
    candidate.unlink()
    files = validate(home, item["offer"], item["me"])
    target = item["offer"]["manifest"]["version"]
    saved = {n: base64.b64encode((home / n).read_bytes()).decode() for n in FILES}
    atomic(home / ".previous", packed(saved))
    atomic(home / ".trial", target.encode())
    for name in FILES:
        atomic(home / name, files[name])
    mark(home, "checking", target)
    return target


def trial(home, child, target, timeout=90):
    deadline = time.monotonic() + timeout
    while child.poll() is None and time.monotonic() < deadline:
        marker = home / ".healthy"
        if marker.exists() and marker.read_text() == target:
            mark(home, "current", target)
            (home / ".trial").unlink()
            return True
        time.sleep(0.2)
    if child.poll() is None:
        child.kill()
        child.wait()
    restore(home)
    return False


def supervise(home, mode):
    child = None
    stopping = False

    def stop(sig, frame):
        nonlocal stopping
        stopping = True
        if child and child.poll() is None:
            child.terminate()

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    with (home / ".supervisor.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return 0
        with (home / "installer.lock").open("a") as installer:
            fcntl.flock(installer, fcntl.LOCK_EX)
            if (home / ".trial").exists():
                restore(home)
            target = None
            while not stopping:
                if not target:
                    fcntl.flock(installer, fcntl.LOCK_UN)
                child = subprocess.Popen(
                    [sys.executable, "-I", "-B", str(home / "agent.py"), mode],
                    env=dict(os.environ, AGENTIM_SUPERVISED="1"),
                )
                mode = "run"
                if stopping:
                    child.terminate()
                if target:
                    healthy = trial(home, child, target)
                    target = None
                    fcntl.flock(installer, fcntl.LOCK_UN)
                    if not healthy:
                        continue
                code = child.wait()
                if code != 75 or stopping:
                    return 0 if stopping else code
                fcntl.flock(installer, fcntl.LOCK_EX)
                if (home / ".updates-off").exists():
                    continue
                try:
                    (home / ".healthy").unlink(missing_ok=True)
                    target = apply(home)
                except Exception:
                    if (home / ".trial").exists():
                        restore(home)
                    else:
                        mark(home, "rejected", "")
    return 0


if __name__ == "__main__":
    os.umask(0o077)
    check(sys.argv[1:] in (["run"], ["listen"]))
    raise SystemExit(supervise(HOME, sys.argv[1]))
