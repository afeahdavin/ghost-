# -*- coding: utf-8 -*-
"""Ghost Executor - decoupled hands for the voice daemon.

Runs as its OWN process, separate from voice.py, so if it dies the voice
daemon survives (and vice-versa). It watches _executor\\inbox for spoken
commands, runs the 'executor' opencode agent (which has real hands), and
writes the reply to _executor\\outbox. A hard denylist blocks anything that
could kill the voice daemon or reboot the machine.

Approval of gated actions (overwrite / delete / restore / Vault\\Memory /
install / outside E:\\ghost) is handled by the executor agent emitting an
'APPROVAL: ...' line; the voice daemon reads it back and asks the user.
"""

import os
import re
import sys
import json
import time
import subprocess
from datetime import datetime

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = r"E:\ghost"
EXDIR = os.path.join(ROOT, "_executor")
INBOX = os.path.join(EXDIR, "inbox")
OUTBOX = os.path.join(EXDIR, "outbox")
PROCESSING = os.path.join(EXDIR, "processing")
AUDIT_DIR = os.path.join(EXDIR, "audit")
AUDIT = os.path.join(AUDIT_DIR, "ledger.jsonl")
HEART = os.path.join(EXDIR, "heartbeat.txt")
PAUSE = os.path.join(EXDIR, "paused")
SESSION = os.path.join(EXDIR, "executor_session.txt")
LOG = os.path.join(EXDIR, "executor.log")
TIMEOUT = 300

# Call the REAL opencode binary, not the chocolatey console shim (which flashes a
# black CMD tab), and launch it fully hidden so nothing pops over the boss's screen.
OPENCODE_EXE = r"C:\ProgramData\chocolatey\lib\opencode\tools\opencode.exe"
CREATE_NO_WINDOW = 0x08000000
_STARTUPINFO = subprocess.STARTUPINFO()
_STARTUPINFO.dwFlags |= subprocess.STARTF_USESHOWWINDOW
_STARTUPINFO.wShowWindow = 0  # SW_HIDE

# Hard refusals - never even reach the model.
DENY = [
    r"taskkill", r"stop-process", r"\bshutdown\b", r"restart-computer",
    r"\breboot\b", r"\bformat\s+[a-z]:",
    r"(rm|del|erase|remove-item).*voice\.py",
    r"(rm|del|erase|remove-item).*_executor",
]


def log(msg):
    line = "[{}] {}".format(datetime.now().strftime("%Y-%m-%d %H:%M:%S"), msg)
    try:
        print(line, flush=True)
    except Exception:
        pass
    try:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass


def heartbeat():
    try:
        os.makedirs(EXDIR, exist_ok=True)
        with open(HEART, "w", encoding="utf-8") as f:
            f.write(str(int(time.time())))
    except Exception:
        pass


def ensure_dirs():
    for d in (EXDIR, INBOX, OUTBOX, PROCESSING, AUDIT_DIR):
        try:
            os.makedirs(d, exist_ok=True)
        except Exception:
            pass


def single_instance():
    import ctypes
    k = ctypes.windll.kernel32
    k.CreateMutexW(None, False, "GhostExecutorSingleton")
    return k.GetLastError() != 183


def load_session():
    try:
        with open(SESSION, encoding="utf-8") as f:
            return f.read().strip() or None
    except Exception:
        return None


def save_session(sid):
    if not sid:
        return
    try:
        with open(SESSION, "w", encoding="utf-8") as f:
            f.write(sid)
    except Exception:
        pass


def denied(text):
    low = text.lower()
    for pat in DENY:
        if re.search(pat, low):
            return pat
    return None


def audit(entry):
    try:
        os.makedirs(AUDIT_DIR, exist_ok=True)
        with open(AUDIT, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except Exception:
        pass


def run_agent(text):
    oc = OPENCODE_EXE if os.path.exists(OPENCODE_EXE) else "opencode"
    cmd = [oc, "run", "--agent", "executor", "--format", "json", "--dir", ROOT]
    sid = load_session()
    if sid:
        cmd += ["--session", sid]
    cmd.append(text)
    t0 = time.time()
    proc = subprocess.run(
        cmd, capture_output=True, text=True,
        encoding="utf-8", errors="replace", timeout=TIMEOUT,
        creationflags=CREATE_NO_WINDOW, startupinfo=_STARTUPINFO,
    )
    out = proc.stdout or ""
    texts = []
    new_sid = None
    for line in out.splitlines():
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            ev = json.loads(line)
        except Exception:
            continue
        if ev.get("sessionID"):
            new_sid = ev["sessionID"]
        if ev.get("type") == "text":
            part = ev.get("part") or {}
            t = (part.get("text") or "").strip()
            if t:
                texts.append(t)
    if new_sid:
        save_session(new_sid)
    if proc.returncode != 0 and not texts:
        err = (proc.stderr or "").strip()
        log("opencode exit {}: {}".format(proc.returncode, err[-300:]))
    log("executor took {:.1f}s".format(time.time() - t0))
    return texts[-1] if texts else ""


def write_outbox(rid, reply, refused=False, error=False):
    obj = {"id": rid, "reply": reply or "", "refused": refused,
           "error": error, "ts": int(time.time())}
    path = os.path.join(OUTBOX, rid + ".json")
    tmp = path + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(obj, f, ensure_ascii=False)
        os.replace(tmp, path)
    except Exception as e:
        log("write_outbox error: {}".format(e))


def handle(path):
    try:
        with open(path, encoding="utf-8") as f:
            req = json.load(f)
    except Exception as e:
        log("bad request {}: {}".format(os.path.basename(path), e))
        return
    rid = req.get("id") or os.path.splitext(os.path.basename(path))[0]
    text = (req.get("text") or "").strip()
    log("command: {!r}".format(text))

    bad = denied(text)
    if bad:
        msg = "Refused, sir - that trips the safety denylist ({}).".format(bad)
        log("DENIED by denylist: {}".format(bad))
        write_outbox(rid, msg, refused=True)
        audit({"ts": int(time.time()), "id": rid, "text": text,
               "refused": True, "pattern": bad})
        return

    try:
        reply = run_agent(text)
    except Exception as e:
        log("executor error: {}".format(e))
        write_outbox(rid, "The executor choked on that, sir: {}".format(e), error=True)
        audit({"ts": int(time.time()), "id": rid, "text": text, "error": str(e)})
        return

    if not reply:
        reply = "Done, sir, though I had nothing to say about it."
    write_outbox(rid, reply)
    audit({"ts": int(time.time()), "id": rid, "text": text,
           "reply": reply, "refused": False})


def oldest_inbox():
    try:
        files = [os.path.join(INBOX, n) for n in os.listdir(INBOX) if n.endswith(".json")]
    except Exception:
        return None
    if not files:
        return None
    files.sort(key=lambda p: os.path.getmtime(p))
    return files[0]


def main():
    ensure_dirs()
    if not single_instance():
        log("executor already running - exiting")
        return
    log("executor online (decoupled hands)")
    while True:
        heartbeat()
        if os.path.exists(PAUSE):
            time.sleep(1.0)
            continue
        path = oldest_inbox()
        if not path:
            time.sleep(0.4)
            continue
        dest = os.path.join(PROCESSING, os.path.basename(path))
        try:
            os.replace(path, dest)
        except Exception:
            time.sleep(0.2)
            continue
        try:
            handle(dest)
        except Exception as e:
            log("handle error: {}".format(e))
        try:
            os.remove(dest)
        except Exception:
            pass


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
    except Exception as e:
        log("FATAL executor error: {}".format(e))
        raise
