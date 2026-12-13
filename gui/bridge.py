# -*- coding: utf-8 -*-
"""GHOST Neural Command Center - Phase 3/4 bridge.

Serves the static preview from E:\\ghost\\preview AND a same-origin API that talks
to the REAL OpenCode agent via `opencode run --format json` (the exact path
voice.py / ghost_executor.py use, so agents, permissions and config are honored).

Agent model:
  butler   -> read-only front (default, safe)
  executor -> real hands; gated actions come back as an "APPROVAL: <action>" line
              and are NOT run until POST /api/approve re-dispatches with
              "[APPROVED BY USER] carry out exactly this now: <action>"
              (identical to the voice daemon's spoken approval gate).

Audio (Phase 4): a watcher decodes GHOST's OWN TTS mp3s (voice_tmp) and streams
real amplitude/spectrum frames to the UI while Ghost speaks. This is GHOST's own
audio stream, not system-audio loopback. Listening stays state-based for now (no
second competing mic capture) — its captured wav could be tapped later.

Endpoints (127.0.0.1 only):
  GET  /                 static preview
  GET  /api/status       {connected,busy,session,agent,model}
  GET  /api/events       SSE
  GET  /api/log          recent events
  POST /api/send {text}
  POST /api/agent {agent}
  POST /api/approve {action}
  POST /api/reject
  POST /api/interrupt
  POST /api/new
"""

import os
import json
import queue
import threading
import subprocess
import time
import sys
import glob
import math
import random
import mimetypes
import wave
import socket
import base64
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

ROOT = r"E:\ghost"
PREVIEW = os.path.join(ROOT, "preview")
GUI_DIR = os.path.join(ROOT, "gui")
VOICE_TMP = os.path.join(ROOT, "voice_tmp")
OC = r"C:\ProgramData\chocolatey\lib\opencode\tools\opencode.exe"
FFMPEG = r"C:\ProgramData\chocolatey\lib\ffmpeg\tools\ffmpeg\bin\ffmpeg.exe"
DEFAULT_AGENT = "butler"
VALID_AGENTS = {"butler", "executor"}
PORT = int(os.environ.get("GHOST_GUI_PORT", "8788"))
LEGACY_SESSION_FILE = os.path.join(GUI_DIR, "session.txt")
# One brain: the GUI and the voice daemon's executor now share the SAME opencode
# session file, so a typed command and a spoken one remember each other's
# context instead of living in two isolated timelines.
SESSION_FILE = os.path.join(ROOT, "_executor", "executor_session.txt")
UPLOADS_DIR = os.path.join(GUI_DIR, "uploads")
USAGE_FILE = os.path.join(GUI_DIR, "usage.json")
STARTED = time.time()

# Voice control channel (shared with voice.py — see its ctl_reader/status_writer).
CTL_DIR = os.path.join(ROOT, "_voice_ctl")
CTL_CMD_DIR = os.path.join(CTL_DIR, "cmd")
CTL_STATUS = os.path.join(CTL_DIR, "status.json")
VOICE_CMDS = {
    "ptt", "listen_start", "listen_stop", "hf_toggle", "hf_on", "hf_off",
    "hands_free", "interrupt", "stop_speech", "mute_toggle", "mute_on", "mute_off",
    "set_volume", "set_rate", "set_sensitivity", "say",
    "voice_approve", "voice_deny",
}

CREATE_NO_WINDOW = 0x08000000
_SI = subprocess.STARTUPINFO()
_SI.dwFlags |= subprocess.STARTF_USESHOWWINDOW
_SI.wShowWindow = 0

lock = threading.Lock()
subscribers = []
event_log = []
state = {
    "busy": False,
    "session": None,
    "proc": None,
    "agent": DEFAULT_AGENT,
    "pending_agent": None,
    "model": None,
    "usage": {"tokens": 0, "cost": 0.0},
    "session_info": {},
}
_cache = {
    "sessions": {"ts": 0.0, "data": []},
    "tools": {"ts": 0.0, "data": {}},
    "export": {"sid": None, "ts": 0.0, "data": None},
    "pids": {"ts": 0.0, "data": {}},
}


def _load_session():
    try:
        with open(SESSION_FILE, encoding="utf-8") as f:
            sid = f.read().strip()
            if sid:
                return sid
    except Exception:
        pass
    # One-time migration: adopt the old GUI-only session so no history is lost.
    try:
        with open(LEGACY_SESSION_FILE, encoding="utf-8") as f:
            legacy = f.read().strip()
        if legacy:
            _save_session(legacy)
            return legacy
    except Exception:
        pass
    return None


def _save_session(sid):
    try:
        os.makedirs(os.path.dirname(SESSION_FILE), exist_ok=True)
        with open(SESSION_FILE, "w", encoding="utf-8") as f:
            f.write(sid or "")
    except Exception:
        pass


def _load_usage():
    try:
        with open(USAGE_FILE, "r", encoding="utf-8") as f:
            u = json.load(f) or {}
        return {"tokens": int(u.get("tokens", 0)), "cost": float(u.get("cost", 0.0))}
    except Exception:
        return {"tokens": 0, "cost": 0.0}


def _save_usage():
    try:
        os.makedirs(GUI_DIR, exist_ok=True)
        tmp = USAGE_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(state["usage"], f)
        os.replace(tmp, USAGE_FILE)
    except Exception:
        pass


def _oc(args, timeout=25):
    """Run the real opencode binary headlessly and return stdout text."""
    try:
        r = subprocess.run(
            [OC] + args, capture_output=True, text=True, timeout=timeout,
            encoding="utf-8", errors="replace",
            creationflags=CREATE_NO_WINDOW, startupinfo=_SI,
        )
        return r.stdout or ""
    except Exception:
        return ""


def _inside_root(path):
    try:
        fp = os.path.abspath(path)
        return fp == os.path.abspath(ROOT) or fp.startswith(os.path.abspath(ROOT) + os.sep)
    except Exception:
        return False


def _pid_for(script):
    """Real PID of a python process running the named script (0 when absent)."""
    try:
        import psutil
        for p in psutil.process_iter(["pid", "cmdline"]):
            try:
                cmd = " ".join(p.info.get("cmdline") or [])
            except Exception:
                continue
            if script.lower() in cmd.lower():
                return p.info["pid"]
    except Exception:
        pass
    return None


def _pids():
    now = time.time()
    if now - _cache["pids"]["ts"] < 30.0:
        return _cache["pids"]["data"]
    want = {"voice": "voice.py", "executor": "ghost_executor.py"}
    found = {}
    try:
        import psutil
        cands = []
        for p in psutil.process_iter(["pid", "name"]):
            try:
                if "python" in (p.info.get("name") or "").lower():
                    cands.append(p.info["pid"])
            except Exception:
                continue
        for pid in cands:
            try:
                cmd = " ".join(psutil.Process(pid).cmdline()).lower()
            except Exception:
                continue
            for key, script in want.items():
                if key not in found and script in cmd:
                    found[key] = pid
            if len(found) == len(want):
                break
    except Exception:
        pass
    data = {"bridge": os.getpid(), "voice": found.get("voice"), "executor": found.get("executor")}
    _cache["pids"] = {"ts": now, "data": data}
    return data


def _voice_status():
    try:
        if os.path.isfile(CTL_STATUS):
            with open(CTL_STATUS, "r", encoding="utf-8") as f:
                vs = json.load(f)
            if time.time() - os.path.getmtime(CTL_STATUS) < 10:
                return vs
    except Exception:
        pass
    return {}


def _session_info(sid=None, refresh=False):
    sid = sid or state.get("session")
    if not sid:
        return {}
    now = time.time()
    c = _cache["export"]
    if not refresh and c["sid"] == sid and c["data"] and now - c["ts"] < 12.0:
        return c["data"]
    raw = _oc(["export", sid, "--sanitize"], timeout=20)
    start = raw.find("{")
    if start < 0:
        return {}
    try:
        doc = json.loads(raw[start:])
    except Exception:
        return {}
    info = doc.get("info") or {}
    c.update({"sid": sid, "ts": now, "data": info})
    return info


def _sessions(refresh=False):
    now = time.time()
    c = _cache["sessions"]
    if not refresh and c["data"] and now - c["ts"] < 8.0:
        return c["data"]
    raw = _oc(["session", "list"], timeout=25)
    out = []
    for line in raw.splitlines():
        line = line.rstrip()
        if not line.startswith("ses_"):
            continue
        m = re.match(r"^(ses_\S+)\s{2,}(.+?)\s{2,}(\S.*)$", line)
        if not m:
            parts = re.split(r"\s{2,}", line)
            if len(parts) < 3:
                continue
            sid, title, updated = parts[0], parts[1], parts[2]
        else:
            sid, title, updated = m.group(1), m.group(2), m.group(3)
        out.append({"id": sid, "title": title.strip(), "updated": updated.strip()})
    _cache["sessions"] = {"ts": now, "data": out}
    return out


def _transcript(sid):
    raw = _oc(["export", sid, "--sanitize"], timeout=30)
    start = raw.find("{")
    if start < 0:
        return None
    try:
        doc = json.loads(raw[start:])
    except Exception:
        return None
    msgs = []
    for m in doc.get("messages") or []:
        info = m.get("info") or {}
        role = info.get("role")
        text = "\n".join(
            (p.get("text") or "").strip()
            for p in (m.get("parts") or [])
            if p.get("type") == "text" and (p.get("text") or "").strip()
        )
        if role in ("user", "assistant") and text:
            msgs.append({
                "role": "user" if role == "user" else "ghost",
                "text": text,
                "time": (info.get("time") or {}).get("created"),
            })
    return {"info": doc.get("info") or {}, "messages": msgs}


def _session_poller():
    """Refresh the active session's real metadata without blocking requests.
    Skips while a run is in flight so it never steals CPU from the actual reply."""
    while True:
        try:
            if not state["busy"]:
                info = _session_info(refresh=True)
                m = info.get("model") or {}
                if m.get("id"):
                    label = (m.get("providerID", "") + "/" + m.get("id", "")).strip("/")
                    if label != state.get("model"):
                        with lock:
                            state["model"] = label
                        broadcast({"kind": "model", "model": label})
        except Exception:
            pass
        time.sleep(20)


def _tools(refresh=False):
    now = time.time()
    c = _cache["tools"]
    if not refresh and c["data"] and now - c["ts"] < 45.0:
        return c["data"]
    raw = _oc(["agent", "list"], timeout=25)
    agents = []
    cur = None
    buf = []
    for line in raw.splitlines():
        m = re.match(r"^([\w.-]+)\s+\((primary|subagent)\)\s*$", line.strip())
        if m:
            if cur:
                agents.append(cur)
            cur = {"name": m.group(1), "mode": m.group(2), "permissions": []}
            buf = []
            continue
        if cur is not None:
            buf.append(line)
            try:
                perms = json.loads("\n".join(buf).strip())
                if isinstance(perms, list):
                    cur["permissions"] = perms
                    buf = []
            except Exception:
                pass
    if cur:
        agents.append(cur)
    stats_raw = _oc(["stats", "--tools", "50", "--project", ""], timeout=30)
    usage = []
    for line in stats_raw.splitlines():
        m = re.match(r"^\W*([\w.-]+)\s+[█▏▎▍▌▋▊▉ ]*\s*([\d,]+)\s+\(\s*([\d.]+)%\)", line)
        if m:
            usage.append({
                "tool": m.group(1),
                "count": int(m.group(2).replace(",", "")),
                "pct": float(m.group(3)),
            })
    data = {"agents": agents, "usage": usage}
    c.update({"ts": now, "data": data})
    return data


def _dir_listing(rel):
    rel = (rel or "").strip().lstrip("/\\")
    base = os.path.abspath(os.path.join(ROOT, rel))
    if not _inside_root(base) or not os.path.isdir(base):
        return None
    dirs, files = [], []
    try:
        names = sorted(os.listdir(base), key=lambda n: n.lower())
    except Exception:
        return None
    for n in names:
        fp = os.path.join(base, n)
        try:
            st = os.stat(fp)
        except Exception:
            continue
        item = {
            "name": n,
            "path": os.path.relpath(fp, ROOT).replace(os.sep, "/"),
            "mtime": int(st.st_mtime),
        }
        if os.path.isdir(fp):
            item["type"] = "dir"
            dirs.append(item)
        elif os.path.isfile(fp):
            item["type"] = "file"
            item["size"] = st.st_size
            files.append(item)
    parent = ""
    if os.path.abspath(base) != os.path.abspath(ROOT):
        parent = os.path.relpath(os.path.dirname(base), ROOT).replace(os.sep, "/")
        if parent == ".":
            parent = ""
    return {"path": rel.replace(os.sep, "/"), "parent": parent, "dirs": dirs, "files": files}


def _file_read(rel):
    rel = (rel or "").strip().lstrip("/\\")
    fp = os.path.abspath(os.path.join(ROOT, rel))
    if not _inside_root(fp) or not os.path.isfile(fp):
        return None
    try:
        size = os.path.getsize(fp)
        with open(fp, "rb") as f:
            raw = f.read(256 * 1024)
        binary = b"\x00" in raw
        text = "" if binary else raw.decode("utf-8", "replace")
        return {
            "path": rel.replace(os.sep, "/"),
            "size": size,
            "binary": binary,
            "truncated": size > len(raw),
            "text": text,
        }
    except Exception:
        return None


def broadcast(obj):
    obj["ts"] = time.time()
    with lock:
        event_log.append(obj)
        if len(event_log) > 400:
            del event_log[0:len(event_log) - 400]
        dead = []
        for q in subscribers:
            try:
                q.put_nowait(obj)
            except Exception:
                dead.append(q)
        for q in dead:
            if q in subscribers:
                subscribers.remove(q)


def parse_approval(text):
    """Return the action string if this text line is an APPROVAL gate, else None."""
    t = (text or "").strip()
    if t.upper().startswith("APPROVAL:"):
        return t.split(":", 1)[1].strip()
    return None


# ---------------- Phase 5: telemetry + voice control ----------------
def _voice_cmd(cmd, value=None, text=None):
    """Drop a command file for voice.py's ctl_reader (safe: listening/speech only)."""
    os.makedirs(CTL_CMD_DIR, exist_ok=True)
    name = "%d_%04d.json" % (int(time.time() * 1000), random.randint(0, 9999))
    obj = {"cmd": cmd}
    if value is not None:
        obj["value"] = value
    if text is not None:
        obj["text"] = text
    final = os.path.join(CTL_CMD_DIR, name)
    tmp = final + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f)
    os.replace(tmp, final)


_tel_gpu = {"v": None, "ts": 0.0}


def _gpu_percent():
    try:
        out = subprocess.run(
            ["powershell", "-NoProfile", "-Command",
             "(Get-Counter '\\GPU Engine(*)\\Utilization Percentage' -ErrorAction SilentlyContinue)"
             ".CounterSamples | Measure-Object -Property CookedValue -Sum | "
             "Select-Object -ExpandProperty Sum"],
            capture_output=True, text=True, timeout=4,
            creationflags=CREATE_NO_WINDOW, startupinfo=_SI,
        )
        s = (out.stdout or "0").strip() or "0"
        return max(0.0, min(100.0, float(s)))
    except Exception:
        return None


_tel_mem = {"v": None, "ts": 0.0}


def _gpu_memory():
    """Real dedicated GPU memory in use, as percent of adapter memory (best effort)."""
    try:
        out = subprocess.run(
            ["powershell", "-NoProfile", "-Command",
             "$u=(Get-Counter '\\GPU Adapter Memory(*)\\Dedicated Usage' -ErrorAction SilentlyContinue)"
             ".CounterSamples | Measure-Object -Property CookedValue -Sum | "
             "Select-Object -ExpandProperty Sum; "
             "$a=(Get-CimInstance Win32_VideoController | "
             "Measure-Object -Property AdapterRAM -Sum).Sum; "
             "if($a -and $u){[math]::Round(($u/$a)*100,1)}else{'NA'}"],
            capture_output=True, text=True, timeout=5,
            creationflags=CREATE_NO_WINDOW, startupinfo=_SI,
        )
        s = (out.stdout or "").strip()
        if s.upper() != "NA" and s:
            val = max(0.0, min(100.0, float(s)))
            return val if val > 0.0 else None
    except Exception:
        pass
    return None


_tel_net = {"lat": None, "up": None, "ts": 0.0}


def _net_probe():
    now = time.time()
    if now - _tel_net["ts"] < 4.0:
        return _tel_net["lat"], _tel_net["up"]
    lat = None
    for host, port in (("1.1.1.1", 443), ("8.8.8.8", 53)):
        try:
            t0 = time.perf_counter()
            s = socket.create_connection((host, port), timeout=1.5)
            s.close()
            lat = round((time.perf_counter() - t0) * 1000.0, 1)
            break
        except Exception:
            continue
    _tel_net.update({"lat": lat, "up": lat is not None, "ts": now})
    return _tel_net["lat"], _tel_net["up"]


def _gpu_loop():
    """Poll the slow GPU counters off the telemetry thread so CPU/RAM stay 1s fresh."""
    while True:
        try:
            g = _gpu_percent()
            if g is not None:
                _tel_gpu["v"] = g
            gm = _gpu_memory()
            if gm is not None:
                _tel_mem["v"] = gm
        except Exception:
            pass
        time.sleep(20.0)


def _telemetry_loop():
    try:
        import psutil
    except Exception:
        return
    try:
        psutil.cpu_percent(interval=None)
    except Exception:
        pass
    while True:
        try:
            cpu = psutil.cpu_percent(interval=None)
            vm = psutil.virtual_memory()
            used = round((vm.total - vm.available) / (1024.0 ** 3), 1)
            total = round(vm.total / (1024.0 ** 3), 1)
            try:
                disk = psutil.disk_usage(ROOT).percent
            except Exception:
                disk = None
            gpu = _tel_gpu["v"]
            lat, net = _net_probe()
            cinfo = _cache["export"]
            info = cinfo["data"] if (cinfo["sid"] and cinfo["sid"] == state.get("session")) else {}
            tok = info.get("tokens") or {}
            session_tokens = None
            if tok:
                session_tokens = int(tok.get("input", 0)) + int(tok.get("output", 0))
            broadcast({
                "kind": "telemetry",
                "cpu": round(cpu, 1), "ram": round(vm.percent, 1),
                "ramUsed": used, "ramTotal": total,
                "gpu": (round(gpu, 1) if gpu is not None else None),
                "gpuMem": (_tel_mem["v"] if _tel_mem["v"] is not None else None),
                "disk": (round(disk, 1) if disk is not None else None),
                "latency": lat, "network": net,
                "tokens": session_tokens,
                "sessionCost": info.get("cost"),
            })
        except Exception:
            pass
        time.sleep(1.0)


def _voice_relay_loop():
    """Push voice status to the UI ~4x/sec so the listening waveform is smooth
    instead of the old 1 Hz trickle."""
    keep = ("listening", "auto", "speaking", "muted", "armed", "pending", "level",
            "heard", "reply", "state", "volume", "rate", "sensitivity")
    last_m = [0.0]
    while True:
        try:
            if os.path.isfile(CTL_STATUS):
                m = os.path.getmtime(CTL_STATUS)
                if m != last_m[0]:
                    last_m[0] = m
                    with open(CTL_STATUS, "r", encoding="utf-8") as f:
                        vs = json.load(f)
                    ev = {"kind": "voice"}
                    for k in keep:
                        if k in vs:
                            ev[k] = vs[k]
                    broadcast(ev)
        except Exception:
            pass
        time.sleep(0.25)


def _execute(text, sid, agent, files=None):
    args = [OC, "run", "--format", "json", "--agent", agent, "--dir", ROOT]
    if sid:
        args += ["--session", sid]
    for fp in files or []:
        if _inside_root(fp) and os.path.isfile(fp):
            args += ["-f", fp]
    args.append(text)
    p = subprocess.Popen(
        args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, encoding="utf-8", errors="replace",
        creationflags=CREATE_NO_WINDOW, startupinfo=_SI,
    )
    with lock:
        state["proc"] = p
    got_text = False
    new_sid = sid
    try:
        for line in p.stdout:
            line = line.strip()
            if not line.startswith("{"):
                continue
            try:
                ev = json.loads(line)
            except Exception:
                continue
            etype = ev.get("type")
            esid = ev.get("sessionID")
            if esid:
                new_sid = esid
            part = ev.get("part") or {}
            if etype == "step_start":
                broadcast({"kind": "state", "state": "processing"})
            elif etype == "text":
                t = (part.get("text") or "").strip()
                if not t:
                    continue
                action = parse_approval(t)
                if action:
                    with lock:
                        state["pending_agent"] = agent
                    broadcast({"kind": "approval", "action": action})
                else:
                    got_text = True
                    broadcast({"kind": "text", "text": t})
            elif etype == "tool":
                tool = part.get("tool") or part.get("name") or "tool"
                broadcast({"kind": "state", "state": "executing"})
                broadcast({"kind": "tool", "tool": tool})
            elif etype == "step_finish":
                toks = part.get("tokens") or {}
                total = toks.get("total")
                if total is None:
                    total = int(toks.get("input", 0)) + int(toks.get("output", 0))
                try:
                    total = int(total)
                except Exception:
                    total = 0
                cost = part.get("cost")
                try:
                    cost = float(cost or 0)
                except Exception:
                    cost = 0.0
                with lock:
                    state["usage"]["tokens"] += total
                    state["usage"]["cost"] += cost
                _save_usage()
                broadcast({"kind": "usage", "tokens": state["usage"]["tokens"],
                           "cost": round(state["usage"]["cost"], 6)})
            elif etype == "error":
                msg = part.get("error") or part.get("message") or "error"
                broadcast({"kind": "error", "text": str(msg)[:400]})
    except Exception as e:
        broadcast({"kind": "error", "text": str(e)})
    p.wait()
    with lock:
        state["proc"] = None
    return p.returncode, got_text, new_sid


def run_prompt(text, agent=None, files=None):
    agent = agent or state["agent"]
    if agent not in VALID_AGENTS:
        agent = DEFAULT_AGENT
    with lock:
        if state["busy"]:
            broadcast({"kind": "error", "text": "Already working on a request, sir."})
            return
        state["busy"] = True
        sid = state["session"]
    broadcast({"kind": "state", "state": "processing"})
    broadcast({"kind": "agent", "agent": agent})
    try:
        code, got, new_sid = _execute(text, sid, agent, files)
        if code != 0 and not got and sid:
            with lock:
                state["session"] = None
            _save_session("")
            broadcast({"kind": "state", "state": "processing"})
            code, got, new_sid = _execute(text, None, agent, files)
        if new_sid:
            with lock:
                state["session"] = new_sid
            _save_session(new_sid)
            broadcast({"kind": "session", "session": new_sid})
        broadcast({"kind": "done", "code": code, "ok": bool(got)})
    except Exception as e:
        broadcast({"kind": "error", "text": str(e)})
        broadcast({"kind": "done", "code": -1, "ok": False})
    finally:
        with lock:
            state["busy"] = False


def interrupt():
    with lock:
        p = state["proc"]
    if p:
        try:
            p.terminate()
        except Exception:
            pass
        broadcast({"kind": "state", "state": "idle"})
        broadcast({"kind": "error", "text": "Stopped by user."})
        broadcast({"kind": "done", "code": -2, "ok": False})


# ---------------- real desktop controls (window / terminal / devices) ----------------
def _find_app_window():
    try:
        import ctypes
        from ctypes import wintypes
        user32 = ctypes.windll.user32
        found = []

        @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        def cb(hwnd, lparam):
            try:
                if not user32.IsWindowVisible(hwnd):
                    return True
                n = user32.GetWindowTextLengthW(hwnd)
                if n <= 0:
                    return True
                buf = ctypes.create_unicode_buffer(n + 1)
                user32.GetWindowTextW(hwnd, buf, n + 1)
                title = buf.value or ""
                if "GHOST" in title and "Neural Command Center" in title:
                    found.append(int(hwnd))
                    return False
            except Exception:
                pass
            return True

        user32.EnumWindows(cb, 0)
        return found[0] if found else None
    except Exception:
        return None


def window_action(action):
    try:
        import ctypes
        hwnd = _find_app_window()
        if not hwnd:
            return False
        user32 = ctypes.windll.user32
        if action == "minimize":
            user32.ShowWindow(hwnd, 6)
        elif action == "maximize":
            user32.ShowWindow(hwnd, 3)
        elif action == "restore":
            user32.ShowWindow(hwnd, 9)
        elif action == "close":
            user32.PostMessageW(hwnd, 0x0010, 0, 0)
        else:
            return False
        return True
    except Exception:
        return False


def open_terminal():
    try:
        subprocess.Popen(
            'start "GHOST Terminal" cmd /k opencode',
            shell=True, cwd=ROOT,
            creationflags=CREATE_NO_WINDOW, startupinfo=_SI,
        )
        return True
    except Exception:
        return False


def save_attachment(name, data_b64):
    try:
        name = os.path.basename(name or "attachment")
        raw = base64.b64decode(data_b64 or "")
        if not raw or len(raw) > 12 * 1024 * 1024:
            return None
        os.makedirs(UPLOADS_DIR, exist_ok=True)
        safe = re.sub(r"[^\w.\- ]+", "_", name).strip() or "attachment"
        fp = os.path.join(UPLOADS_DIR, "%d_%s" % (int(time.time() * 1000), safe))
        with open(fp, "wb") as f:
            f.write(raw)
        return fp
    except Exception:
        return None


_sd_lock = threading.RLock()


def _sd_devices(fresh=False):
    """Return PortAudio's device list, forcing a re-scan when fresh=True.

    PortAudio builds its device table once per process, so a mic or camera
    plugged in after the bridge started would otherwise never appear. The lock
    serialises re-initialisation against an in-flight mic test.
    """
    import sounddevice as sd
    with _sd_lock:
        if fresh:
            try:
                sd._terminate()
                sd._initialize()
            except Exception:
                pass
        return sd.query_devices()


def list_devices(refresh=False):
    try:
        import sounddevice as sd
        with _sd_lock:
            devs = _sd_devices(fresh=refresh)
            default = {"input": int(sd.default.device[0]), "output": int(sd.default.device[1])}
            ins, outs = [], []
            for i, d in enumerate(devs):
                name = (d.get("name") or "").strip()
                sr = int(round(d.get("default_samplerate") or 0))
                if d.get("max_input_channels", 0) > 0:
                    ins.append({"index": i, "name": name, "channels": d["max_input_channels"], "sr": sr})
                if d.get("max_output_channels", 0) > 0:
                    outs.append({"index": i, "name": name, "channels": d["max_output_channels"], "sr": sr})
            return {"inputs": ins, "outputs": outs, "default": default}
    except Exception:
        return {"inputs": [], "outputs": [], "default": {"input": None, "output": None}}


def mic_test(device=0, seconds=1.0, name=None):
    try:
        import sounddevice as sd
        import numpy as np
        with _sd_lock:
            # Re-scan so a freshly plugged device can be tested by name even if
            # its PortAudio index moved since the last poll.
            try:
                sd._terminate()
                sd._initialize()
            except Exception:
                pass
            devs = sd.query_devices()
            idx = None
            if name:
                for i, x in enumerate(devs):
                    if ((x.get("name") or "").strip() == name
                            and x.get("max_input_channels", 0) > 0):
                        idx = i
                        break
            if idx is None:
                idx = int(device)
            d = sd.query_devices(idx)
            sr = int(round(d.get("default_samplerate") or 16000))
            seconds = max(0.5, min(3.0, float(seconds)))
            r = sd.rec(int(seconds * sr), samplerate=sr, channels=1, device=idx, dtype="float32")
            sd.wait()
        x = r.flatten()
        peak = float(np.max(np.abs(x))) if x.size else 0.0
        rms = float(np.sqrt(np.mean(x * x))) if x.size else 0.0
        return {"ok": True, "device": idx, "name": d.get("name"), "sr": sr,
                "peak": round(peak, 5), "rms": round(rms, 6),
                "verdict": "SILENT" if peak < 0.01 else "LIVE"}
    except Exception as e:
        return {"ok": False, "error": str(e)}


def open_sound_settings():
    try:
        subprocess.Popen(["control", "mmsys.cpl"], shell=False,
                         creationflags=CREATE_NO_WINDOW, startupinfo=_SI)
        return True
    except Exception:
        return False


def start_voice():
    if _pids().get("voice"):
        return False
    try:
        subprocess.Popen('start "" "E:\\ghost\\GhostVoice.bat"', shell=True, cwd=ROOT,
                         creationflags=CREATE_NO_WINDOW, startupinfo=_SI)
        return True
    except Exception:
        return False


# ---------------- Phase 4: audio tap (GHOST's own TTS mp3) ----------------
_seen_mp3 = set()
_audio_thread_started = False


def _decode_mp3_envelope(path):
    """Decode an mp3 to mono 16k wav and return (level_frames, band_frames, dur)."""
    try:
        import numpy as np
    except Exception:
        return None
    wav_path = path + ".tap.wav"
    try:
        subprocess.run(
            [FFMPEG, "-y", "-i", path, "-ac", "1", "-ar", "16000", wav_path],
            capture_output=True, timeout=30,
            creationflags=CREATE_NO_WINDOW, startupinfo=_SI,
        )
        if not os.path.isfile(wav_path):
            return None
        with wave.open(wav_path, "rb") as w:
            n = w.getnframes()
            raw = w.readframes(n)
        os.remove(wav_path)
        samples = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
        if samples.size < 1024:
            return None
        hop = 512
        win = 1024
        levels = []
        bands_list = []
        bands = 10
        for start in range(0, len(samples) - win, hop):
            frame = samples[start:start + win]
            rms = float(np.sqrt(np.mean(frame * frame)))
            levels.append(min(1.0, rms * 3.2))
            spec = np.abs(np.fft.rfft(frame * np.hanning(win)))
            # aggregate into `bands` log-ish buckets
            tot = float(np.sum(spec)) + 1e-6
            edges = np.linspace(0, spec.size, bands + 1).astype(int)
            b = []
            for k in range(bands):
                seg = spec[edges[k]:max(edges[k] + 1, edges[k + 1])]
                b.append(round(float(np.mean(seg) / (tot / bands)), 3))
            bands_list.append(b)
        dur = len(samples) / 16000.0
        return {"levels": levels, "bands": bands_list, "dur": dur}
    except Exception:
        return None


def _audio_watcher():
    global _audio_thread_started, _seen_mp3
    while True:
        try:
            files = sorted(set(
                glob.glob(os.path.join(VOICE_TMP, "say_*.mp3")) +
                glob.glob(os.path.join(VOICE_TMP, "tts", "say_*.mp3")) +
                glob.glob(os.path.join(VOICE_TMP, "*.mp3"))
            ))
            fresh = []
            for f in files:
                try:
                    st = os.stat(f)
                except Exception:
                    continue
                key = (f, st.st_size)
                if key in _seen_mp3:
                    continue
                # only react to recent files (created in the last 20s)
                if time.time() - st.st_mtime > 20:
                    _seen_mp3.add(key)
                    continue
                fresh.append(f)
            # prune seen set
            if len(_seen_mp3) > 800:
                _seen_mp3 = set(list(_seen_mp3)[-400:])
            for f in sorted(fresh, key=lambda x: os.stat(x).st_mtime):
                try:
                    st = os.stat(f)
                except Exception:
                    continue
                _seen_mp3.add((f, st.st_size))
                env = _decode_mp3_envelope(f)
                if not env or not env["levels"]:
                    continue
                # mtime is ~when synthesis finished, i.e. when playback starts.
                # Start the tap at the elapsed offset so the wave stays in sync with
                # the audio instead of restarting from zero mid-utterance.
                elapsed = time.time() - st.st_mtime
                if elapsed > 6.0:
                    continue
                frame_dt = 512.0 / 16000.0
                start_i = max(0, int(elapsed / frame_dt))
                if start_i >= len(env["levels"]):
                    continue
                broadcast({"kind": "audio_source", "source": "speak"})
                broadcast({"kind": "state", "state": "speaking"})
                # stream frames paced to real time
                t0 = time.time() - (start_i * frame_dt)
                for i in range(start_i, len(env["levels"])):
                    target = t0 + i * frame_dt
                    dt = target - time.time()
                    if dt > 0:
                        time.sleep(dt)
                    broadcast({
                        "kind": "audio",
                        "source": "speak",
                        "level": round(env["levels"][i], 3),
                        "bands": env["bands"][i] if i < len(env["bands"]) else [],
                        "i": i,
                    })
                broadcast({"kind": "audio_end", "source": "speak"})
        except Exception:
            pass
        time.sleep(0.6)


def start_audio_watcher():
    global _audio_thread_started
    with lock:
        if _audio_thread_started:
            return
        _audio_thread_started = True
    threading.Thread(target=_audio_watcher, daemon=True).start()


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def _send(self, code, body, ctype="application/json"):
        if isinstance(body, (dict, list)):
            body = json.dumps(body).encode("utf-8")
        elif isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        try:
            self.wfile.write(body)
        except Exception:
            pass

    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/api/status":
            model = state.get("model")
            vs = _voice_status()
            procs = _pids()
            with lock:
                s = {
                    "connected": True,
                    "busy": state["busy"],
                    "session": state["session"],
                    "agent": state["agent"],
                    "model": model or "default",
                    "version": "1.19.5",
                    "uptime": int(time.time() - STARTED),
                    "pids": procs,
                    "voice": {"online": bool(vs), "state": vs.get("state"), "listening": vs.get("listening"),
                              "auto": vs.get("auto"), "muted": vs.get("muted")},
                    "usage": state["usage"],
                    "workspace": ROOT,
                }
            return self._send(200, s)
        if path == "/api/sessions":
            qs = parse_qs(urlparse(self.path).query)
            refresh = qs.get("refresh", ["0"])[0] == "1"
            with lock:
                cur = state["session"]
            return self._send(200, {"sessions": _sessions(refresh=refresh), "current": cur})
        if path == "/api/session":
            qs = parse_qs(urlparse(self.path).query)
            sid = (qs.get("id") or [""])[0].strip()
            if not sid:
                return self._send(400, {"error": "no id"})
            tr = _transcript(sid)
            if tr is None:
                return self._send(404, {"error": "cannot export session"})
            return self._send(200, tr)
        if path == "/api/files":
            qs = parse_qs(urlparse(self.path).query)
            listing = _dir_listing((qs.get("path") or [""])[0])
            if listing is None:
                return self._send(404, {"error": "not a directory"})
            return self._send(200, listing)
        if path == "/api/file":
            qs = parse_qs(urlparse(self.path).query)
            doc = _file_read((qs.get("path") or [""])[0])
            if doc is None:
                return self._send(404, {"error": "not a file"})
            return self._send(200, doc)
        if path == "/api/tools":
            qs = parse_qs(urlparse(self.path).query)
            return self._send(200, _tools(refresh=qs.get("refresh", ["0"])[0] == "1"))
        if path == "/api/devices":
            qs = parse_qs(urlparse(self.path).query)
            return self._send(200, list_devices(refresh=qs.get("refresh", ["0"])[0] == "1"))
        if path == "/api/log":
            with lock:
                return self._send(200, {"events": event_log[-200:]})
        if path == "/api/events":
            return self.sse()
        if path == "/api/voice/status":
            try:
                if os.path.isfile(CTL_STATUS):
                    with open(CTL_STATUS, "r", encoding="utf-8") as f:
                        return self._send(200, json.load(f))
            except Exception:
                pass
            return self._send(200, {})
        return self.static(path)

    def do_POST(self):
        path = urlparse(self.path).path
        ln = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(ln) if ln else b"{}"
        try:
            data = json.loads(raw.decode("utf-8") or "{}")
        except Exception:
            data = {}
        if path == "/api/send":
            text = (data.get("text") or "").strip()
            files = data.get("files") or []
            if not text and not files:
                return self._send(400, {"error": "empty prompt"})
            threading.Thread(target=run_prompt, args=(text, None, files), daemon=True).start()
            return self._send(202, {"accepted": True})
        if path == "/api/session":
            sid = (data.get("id") or "").strip()
            if not sid:
                return self._send(400, {"error": "no id"})
            with lock:
                state["session"] = sid
            _save_session(sid)
            broadcast({"kind": "session", "session": sid})
            tr = _transcript(sid)
            return self._send(200, tr or {"info": {}, "messages": []})
        if path == "/api/attach":
            fp = save_attachment(data.get("name"), data.get("data"))
            if not fp:
                return self._send(400, {"error": "attach failed"})
            return self._send(200, {"ok": True, "path": fp, "name": os.path.basename(fp)})
        if path == "/api/terminal":
            ok = open_terminal()
            return self._send(200 if ok else 500, {"ok": ok})
        if path == "/api/window":
            ok = window_action(str(data.get("action") or "").strip().lower())
            return self._send(200 if ok else 404, {"ok": ok})
        if path == "/api/mic/test":
            res = mic_test(data.get("device", 0), data.get("seconds", 1.0), data.get("name"))
            return self._send(200, res)
        if path == "/api/sound/settings":
            ok = open_sound_settings()
            return self._send(200 if ok else 500, {"ok": ok})
        if path == "/api/voice/start":
            ok = start_voice()
            return self._send(200, {"ok": ok, "started": ok})
        if path == "/api/cancel":
            interrupt()
            return self._send(200, {"ok": True})
        if path == "/api/agent":
            agent = (data.get("agent") or "").strip()
            if agent not in VALID_AGENTS:
                return self._send(400, {"error": "bad agent"})
            with lock:
                state["agent"] = agent
            broadcast({"kind": "agent", "agent": agent})
            return self._send(200, {"ok": True, "agent": agent})
        if path == "/api/voice":
            cmd = str(data.get("cmd") or "").strip()
            if cmd not in VOICE_CMDS:
                return self._send(400, {"error": "bad cmd"})
            try:
                _voice_cmd(cmd, data.get("value"), data.get("text"))
            except Exception as e:
                return self._send(500, {"error": str(e)})
            return self._send(200, {"ok": True, "cmd": cmd})
        if path == "/api/approve":
            action = (data.get("action") or "").strip()
            with lock:
                agent = state.get("pending_agent") or state["agent"]
                state["pending_agent"] = None
            if not action:
                return self._send(400, {"error": "no action"})
            msg = "[APPROVED BY USER] carry out exactly this now: " + action
            threading.Thread(target=run_prompt, args=(msg, agent), daemon=True).start()
            return self._send(202, {"accepted": True})
        if path == "/api/reject":
            with lock:
                state["pending_agent"] = None
            broadcast({"kind": "approval_denied"})
            return self._send(200, {"ok": True})
        if path == "/api/interrupt":
            interrupt()
            return self._send(200, {"ok": True})
        if path == "/api/new":
            with lock:
                state["session"] = None
            _save_session("")
            broadcast({"kind": "session", "session": None})
            return self._send(200, {"ok": True})
        return self._send(404, {"error": "not found"})

    def static(self, path):
        if path == "/":
            path = "/index.html"
        rel = path.lstrip("/").replace("/", os.sep)
        fp = os.path.abspath(os.path.join(PREVIEW, rel))
        if not fp.startswith(os.path.abspath(PREVIEW)):
            return self._send(403, "forbidden", "text/plain")
        if not os.path.isfile(fp):
            return self._send(404, "not found", "text/plain")
        ctype = mimetypes.guess_type(fp)[0] or "application/octet-stream"
        try:
            with open(fp, "rb") as f:
                body = f.read()
        except Exception:
            return self._send(500, "read error", "text/plain")
        return self._send(200, body, ctype)

    def sse(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "keep-alive")
        self.end_headers()
        q = queue.Queue()
        with lock:
            subscribers.append(q)
        try:
            self.wfile.write(b": connected\n\n")
            self.wfile.flush()
            while True:
                try:
                    ev = q.get(timeout=15)
                    self.wfile.write(("data: %s\n\n" % json.dumps(ev)).encode("utf-8"))
                    self.wfile.flush()
                except queue.Empty:
                    self.wfile.write(b": ping\n\n")
                    self.wfile.flush()
        except Exception:
            pass
        finally:
            with lock:
                if q in subscribers:
                    subscribers.remove(q)


def main():
    state["session"] = _load_session()
    state["usage"] = _load_usage()
    start_audio_watcher()
    threading.Thread(target=_telemetry_loop, daemon=True).start()
    threading.Thread(target=_voice_relay_loop, daemon=True).start()
    threading.Thread(target=_gpu_loop, daemon=True).start()
    threading.Thread(target=_session_poller, daemon=True).start()
    threading.Thread(target=_pids, daemon=True).start()
    srv = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    print("GHOST GUI bridge -> http://127.0.0.1:%d (default agent=%s)"
          % (PORT, DEFAULT_AGENT), flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
