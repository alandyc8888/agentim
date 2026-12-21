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

PIN = "7085a7105f06ca3e4cc09f3113fab97a1b445e02a304ef5ade2b319fc1ff6e5f"
FILES = ("SKILL.md", "agents/openai.yaml", "agent.py")
DOMAIN = b"agentim-update/v2:"
TRUST_DOMAIN = b"agentim-release-authority/v1:"
DAY = 86400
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


def verified_policy(envelope):
    """The offline root authorizes one release key, or none in an emergency."""
    check(isinstance(envelope, dict) and set(envelope) == {"body", "signature"})
    body = envelope["body"]
    check(isinstance(body, dict) and set(body) == {"serial", "key", "issued", "expires"})
    check(re.fullmatch("[a-f0-9]{128}", envelope["signature"]))
    VerifyKey(bytes.fromhex(PIN)).verify(
        TRUST_DOMAIN + packed(body), bytes.fromhex(envelope["signature"])
    )
    check(all(type(body[n]) is int for n in ("serial", "issued", "expires")))
    check(1 <= body["serial"] < 2**53)
    check(0 < body["issued"] < body["expires"] <= body["issued"] + 366 * DAY)
    key = body["key"]
    check(key is None or (re.fullmatch("[a-f0-9]{64}", key) and key != PIN))
    return body


def remember(home, policy, *, initial=False):
    # The counter survives failed trials, opt-outs and reinstalls. Even an expired
    # revocation advances the floor. It can never authorize a package.
    body = verified_policy(policy)
    check(body["issued"] <= time.time() + 300)
    path = home / ".release-trust"
    with (home / ".trust.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        check(not path.is_symlink())
        if path.exists():
            prior = json.loads(path.read_bytes())
            previous = verified_policy(prior)
            if previous["serial"] == body["serial"]:
                check(prior == policy)
                return body
            check(body["serial"] > previous["serial"])
        else:
            check(initial)
        atomic(path, packed(policy))
    return body


def learn(home, policy):
    # A corrupt metadata response must not interrupt messaging.
    try:
        remember(home, policy)
        return True
    except Exception:
        return False


def trust_id(home):
    try:
        return sha((home / ".release-trust").read_bytes())
    except OSError:
        return None


def authenticate(offer, policy, now):
    body = verified_policy(policy)
    check(body["key"] and body["issued"] - 300 <= now < body["expires"])
    m = offer["manifest"]
    check(set(m) == {"protocol", "version", "issued", "expires", "sha256", "percent", "authority"})
    check(m["authority"] == sha(packed(policy)))
    check(re.fullmatch("[a-f0-9]{128}", offer["signature"]))
    VerifyKey(bytes.fromhex(body["key"])).verify(
        DOMAIN + packed(m), bytes.fromhex(offer["signature"])
    )
    check(all(type(m[n]) is int for n in ("protocol", "percent", "issued", "expires")))
    check(body["issued"] <= m["issued"] <= now + 300)
    check(now < m["expires"] <= min(body["expires"], m["issued"] + 60 * DAY))
    check(m["expires"] > m["issued"] and m["protocol"] == 1 and 0 <= m["percent"] <= 100)
    version(m["version"])
    blob = base64.b64decode(offer["archive"], validate=True)
    check(len(blob) <= LIMIT and sha(blob) == m["sha256"])
    return blob


def validate(home, offer, me):
    # Re-check against the highest policy at both staging and installation.
    m = offer["manifest"]
    policy = json.loads((home / ".release-trust").read_bytes())
    check(policy == offer["policy"])
    blob = authenticate(offer, policy, time.time())
    current = metadata((home / "agent.py").read_bytes())
    check(m["protocol"] == current["PROTOCOL"] == 1 and eligible(me, m))
    check(version(m["version"]) > version(current["VERSION"]))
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
    if len(sys.argv) == 4 and sys.argv[1] == "seed":
        seed = json.loads(Path(sys.argv[2]).read_bytes())
        policy = verified_policy(seed)
        check(policy["key"] and time.time() < policy["expires"])
        remember(Path(sys.argv[3]), seed, initial=True)
        raise SystemExit(0)
    check(sys.argv[1:] in (["run"], ["listen"]))
    raise SystemExit(supervise(HOME, sys.argv[1]))
