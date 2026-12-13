# -*- coding: utf-8 -*-
"""
Ghost Voice - hands-free offline voice loop.

Just talk (auto VAD). F8 = manual start / stop. F9 = pause auto-listen.
Ctrl+Alt+Q    quit
Ctrl+Alt+M    mute / unmute all speech
Ctrl+Alt+S    stop speech now

Ears  : whisper.cpp (small.en)
Brain : local Ollama (qwen3:8b, thinking off) + OpenCode executor (hands)
Mouth : Windows System.Speech, run in a killable child (tools\\ghost_speak.ps1)
"""

import os
import re
import sys
import json
import time
import uuid
import wave
import queue
import ctypes
from collections import deque
import threading
import subprocess
import shutil
import urllib.request
from datetime import datetime

import numpy as np
import sounddevice as sd
import keyboard
from scipy.signal import resample_poly

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = r"E:\ghost"
WHISPER = os.path.join(ROOT, "whisper.cpp", "build", "bin", "Release", "whisper-cli.exe")
MODEL = os.path.join(ROOT, "whisper.cpp", "models", "ggml-small.en.bin")
VAD_MODEL = os.path.join(ROOT, "whisper.cpp", "models", "for-tests-silero-v6.2.0-ggml.bin")
TMPDIR = os.path.join(ROOT, "voice_tmp")
LOG = os.path.join(ROOT, "voice.log")
OPENCODE_SESSION_FILE = os.path.join(TMPDIR, "oc_session.txt")
OPENCODE_TIMEOUT = 300
APPROVALS_PENDING = os.path.join(ROOT, "_approvals", "pending")
APPROVALS_DONE = os.path.join(ROOT, "_approvals", "done")
HEARTBEAT = os.path.join(TMPDIR, "heartbeat.txt")
BUSY = os.path.join(TMPDIR, "busy.txt")
HEARD_LOG = os.path.join(ROOT, "heard.txt")

EXDIR = os.path.join(ROOT, "_executor")
EX_INBOX = os.path.join(EXDIR, "inbox")
EX_OUTBOX = os.path.join(EXDIR, "outbox")
EX_PAUSE = os.path.join(EXDIR, "paused")
EXECUTOR_TIMEOUT = 300
SILENT_BOOT = os.environ.get("GHOST_SILENT_BOOT") == "1"
BEEPS = os.environ.get("GHOST_BEEPS") == "1"

# TTS runs in a killable child process (System.Speech) so a SAPI/pyttsx3 hang can
# never freeze the daemon. pyttsx3 wedges on this machine; System.Speech is reliable.
SPEAK_PS1 = os.path.join(ROOT, "tools", "ghost_speak.ps1")
CREATE_NO_WINDOW = 0x08000000

# Windowless launch: CREATE_NO_WINDOW + STARTF_USESHOWWINDOW/SW_HIDE so no child
# (edge-tts synth, ffplay, powershell) can pop a console tab.
_STARTUPINFO = subprocess.STARTUPINFO()
_STARTUPINFO.dwFlags |= subprocess.STARTF_USESHOWWINDOW
_STARTUPINFO.wShowWindow = 0  # SW_HIDE

_PYW = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
PYW = _PYW if os.path.exists(_PYW) else sys.executable

# Mouth: realistic online neural voice (edge-tts, British male) with the local
# System.Speech script (SPEAK_PS1) as an offline fallback so Ghost is never mute.
EDGE_VOICE = "en-GB-RyanNeural"
# Use the REAL ffplay binary, not the chocolatey console shim (which flashes a CMD tab).
_FFPLAY_REAL = r"C:\ProgramData\chocolatey\lib\ffmpeg\tools\ffmpeg\bin\ffplay.exe"
FFPLAY = _FFPLAY_REAL if os.path.exists(_FFPLAY_REAL) else (shutil.which("ffplay") or "ffplay")
_FFMPEG_REAL = r"C:\ProgramData\chocolatey\lib\ffmpeg\tools\ffmpeg\bin\ffmpeg.exe"
FFMPEG = _FFMPEG_REAL if os.path.exists(_FFMPEG_REAL) else (shutil.which("ffmpeg") or "ffmpeg")

OLLAMA_URL = "http://localhost:11434/api/chat"
OLLAMA_TAGS = "http://localhost:11434/api/tags"
BRAIN_MODEL = "qwen3:8b"

SYSTEM_PROMPT = (
    "You are Ghost, the user's sharp, foul-mouthed butler-style AI. Address him as 'sir'. "
    "You are being spoken aloud, so answer in plain conversational sentences: no markdown, "
    "no bullet lists, no code blocks, no emojis. Keep it short, one to three sentences unless "
    "he asks for detail. Be direct and opinionated, and swear naturally like a sailor, but "
    "never at him. If you do not know something, say so instead of guessing."
)

HALLUCINATIONS = {
    "", "[blank_audio]", "[silence]", "(silence)", "[music]", "(music)", "[applause]",
    "(applause)", "[laughter]", "(laughter)", "(crickets chirping)", "[crickets chirping]",
    "thank you.", "thanks for watching.", "thanks for watching!", "please subscribe.",
    "you", "bye.", ".", "what?", "why?", "huh?", "oh.", "um.", "uh.", "so.", "okay.",
    "ok.", "hmm.", "hm.", "ah.",
}
SOUND_TAG = re.compile(r"^[\(\[].*[\)\]]$")

history = []
state = {"armed": False, "pending": None}
SPEECH_STOP = {"v": False}
SPEAK_LOCK = threading.Lock()

# ----- GUI control channel (additive, file-based) -------------------------------
# The dashboard drives listening/speech through small JSON command files and reads
# status.json back. It can NEVER kill or restart this daemon: only listening-speech
# commands are honoured. If the GUI dies, this daemon keeps running untouched.
CTL_DIR = os.path.join(ROOT, "_voice_ctl")
CTL_CMD_DIR = os.path.join(CTL_DIR, "cmd")
CTL_STATUS = os.path.join(CTL_DIR, "status.json")
PREFS = os.path.join(CTL_DIR, "prefs.json")

MUTE = {"v": False}
SPEAKING = {"v": False}
CTL = {
    "listening": False, "auto": False, "speaking": False, "muted": False,
    "armed": False, "pending": None, "level": 0.0,
    "heard": "", "reply": "", "state": "idle",
    "volume": 100, "rate": "+0%", "sensitivity": 60,
    "mic": "", "out": "",
}


def _atomic_write_json(path, obj):
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(obj, f)
        os.replace(tmp, path)
    except Exception:
        pass


def _load_prefs():
    try:
        with open(PREFS, "r", encoding="utf-8") as f:
            return json.load(f) or {}
    except Exception:
        return {}


def _save_prefs(prefs):
    _atomic_write_json(PREFS, prefs)


def _derive_state():
    if CTL.get("pending"):
        return "approval"
    if SPEAKING["v"]:
        return "speaking"
    if CTL["listening"]:
        return "listening"
    try:
        if os.path.exists(BUSY):
            return "processing"
    except Exception:
        pass
    return "idle"


def status_writer():
    while True:
        try:
            CTL["speaking"] = SPEAKING["v"]
            CTL["muted"] = MUTE["v"]
            CTL["armed"] = bool(state.get("armed"))
            pend = state.get("pending")
            CTL["pending"] = pend.get("action") if pend else None
            CTL["state"] = _derive_state()
            _atomic_write_json(CTL_STATUS, CTL)
        except Exception:
            pass
        time.sleep(0.4)


_EVT = {
    "ptt": "f8", "listen_start": "start", "listen_stop": "stop",
    "hf_toggle": "f9", "hands_free": "f9", "hf_on": "hf_on", "hf_off": "hf_off",
    "interrupt": "interrupt", "stop_speech": "interrupt",
    "mute_toggle": "mute_toggle", "mute_on": "mute_on", "mute_off": "mute_off",
}


def ctl_reader(events):
    # SAFETY: maps only listening/speech commands into the daemon event queue, and
    # applies display/voice settings (volume/rate/sensitivity). No kill, no edit.
    try:
        os.makedirs(CTL_CMD_DIR, exist_ok=True)
    except Exception:
        pass
    while True:
        try:
            names = sorted(n for n in os.listdir(CTL_CMD_DIR) if n.endswith(".json"))
        except Exception:
            names = []
        for n in names:
            fp = os.path.join(CTL_CMD_DIR, n)
            data = {}
            try:
                with open(fp, "r", encoding="utf-8") as f:
                    data = json.load(f) or {}
            except Exception:
                data = {}
            try:
                os.remove(fp)
            except Exception:
                pass
            cmd = str(data.get("cmd", "")).strip().lower()
            if cmd == "set_volume":
                try:
                    CTL["volume"] = max(0, min(100, int(data.get("value", 100))))
                except Exception:
                    pass
            elif cmd == "set_rate":
                try:
                    delta = int(data.get("value", 100)) - 100
                    CTL["rate"] = "{:+d}%".format(delta)
                except Exception:
                    pass
            elif cmd == "set_sensitivity":
                try:
                    CTL["sensitivity"] = max(0, min(100, int(data.get("value", 60))))
                except Exception:
                    pass
            elif cmd == "set_input":
                name = str(data.get("value") or "").strip()
                if name:
                    prefs = _load_prefs()
                    prefs["input"] = name
                    _save_prefs(prefs)
                    events.put(("input", name))
            elif cmd == "set_output":
                name = str(data.get("value") or "").strip()
                if name:
                    prefs = _load_prefs()
                    prefs["output"] = name
                    _save_prefs(prefs)
                    CTL["out"] = name
                    log("Output set to {}".format(name))
            elif cmd == "say":
                txt = str(data.get("text") or data.get("value") or "").strip()
                if txt:
                    threading.Thread(target=speak, args=(txt,), daemon=True).start()
            elif cmd in ("voice_approve", "voice_deny"):
                events.put(("approval", "yes" if cmd == "voice_approve" else "no"))
            else:
                ev = _EVT.get(cmd)
                if ev:
                    events.put(ev)
        time.sleep(0.15)



def log(msg):
    # Clean line on screen; timestamped copy in voice.log.
    print(msg, flush=True)
    try:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write("[{}] {}\n".format(datetime.now().strftime("%Y-%m-%d %H:%M:%S"), msg))
    except Exception:
        pass


def record_heard(text, reply):
    try:
        stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with open(HEARD_LOG, "a", encoding="utf-8") as f:
            f.write("[{}] You:   {}\n".format(stamp, text))
            if reply:
                f.write("[{}] Ghost: {}\n".format(stamp, reply))
    except Exception:
        pass


def _stamp(path):
    try:
        os.makedirs(TMPDIR, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(str(int(time.time())))
    except Exception:
        pass


def heartbeat():
    _stamp(HEARTBEAT)


def set_busy(on):
    try:
        if on:
            _stamp(BUSY)
        elif os.path.exists(BUSY):
            os.remove(BUSY)
    except Exception:
        pass


def beep(freq, dur=120):
    # Media-safe: silent unless GHOST_BEEPS=1. Keeps audio cues out of music/shows.
    if not BEEPS:
        return
    try:
        import winsound
        winsound.Beep(freq, dur)
    except Exception:
        pass


def cue_beep(freq, dur=120):
    # Manual feedback for F8/F9 only - always audible because the user just pressed
    # the key. Boot/watchdog cues still go through beep() and stay silent on media.
    try:
        import winsound
        winsound.Beep(int(freq), int(dur))
    except Exception:
        pass


def single_instance():
    kernel32 = ctypes.windll.kernel32
    kernel32.CreateMutexW(None, False, "GhostVoiceSingleton")
    return kernel32.GetLastError() != 183


def find_input():
    default = sd.default.device[0]
    try:
        d = sd.query_devices(default)
        if d["max_input_channels"] > 0 and "C920" in d["name"]:
            return default, d["name"], int(round(d["default_samplerate"]))
    except Exception:
        pass
    for i, d in enumerate(sd.query_devices()):
        if d["max_input_channels"] > 0 and "C920" in d["name"]:
            return i, d["name"], int(round(d["default_samplerate"]))
    try:
        d = sd.query_devices(default)
        return default, d["name"], int(round(d["default_samplerate"]))
    except Exception:
        return default, "default input", 16000


class MicNotFound(Exception):
    pass


def _input_devices():
    out = []
    for i, d in enumerate(sd.query_devices()):
        if d["max_input_channels"] > 0:
            out.append((i, d))
    return out


def _find_input_by_name(name, devs=None):
    if not name:
        return None
    devs = devs if devs is not None else _input_devices()
    for i, d in devs:
        if d["name"] == name:
            return i, d
    for i, d in devs:
        if name.lower() in d["name"].lower():
            return i, d
    return None


_GENERIC_MIC = ("microsoft sound mapper", "primary sound", "default")


def _is_generic_mic(name):
    n = (name or "").lower()
    return any(g in n for g in _GENERIC_MIC)


def resolve_input(preferred=None):
    """Explicit real pick wins, then C920, then any real (non-NDI) mic. Generic
    Windows mappers ('Microsoft Sound Mapper', 'Primary Sound') are treated as
    non-specific, so a real C920 always beats a saved mapper. Only virtual inputs
    -> MicNotFound unless GHOST_ALLOW_ANY_MIC=1. Returns (index, name, samplerate,
    note), note being a warning on fallback."""
    devs = _input_devices()
    if not devs:
        raise MicNotFound("no input devices found")
    hit = None
    if preferred and not _is_generic_mic(preferred):
        hit = _find_input_by_name(preferred, devs)
    if hit:
        i, d = hit
        return i, d["name"], int(round(d["default_samplerate"])), None
    for i, d in devs:
        if "C920" in d["name"]:
            return i, d["name"], int(round(d["default_samplerate"])), None
    if preferred:
        hit = _find_input_by_name(preferred, devs)
        if hit:
            i, d = hit
            return i, d["name"], int(round(d["default_samplerate"])), None
    allow_any = os.environ.get("GHOST_ALLOW_ANY_MIC") == "1"
    for i, d in devs:
        if "ndi" not in d["name"].lower():
            note = "saved mic not found; using {} - pick another in the Voice panel".format(d["name"])
            return i, d["name"], int(round(d["default_samplerate"])), note
    if allow_any:
        i, d = devs[0]
        return i, d["name"], int(round(d["default_samplerate"])), "override: using {}".format(d["name"])
    names = "; ".join("[{}] {}".format(i, d["name"]) for i, d in devs)
    raise MicNotFound(
        "only NDI/virtual inputs found; refusing to pretend. Pick a mic in the "
        "Voice panel or set GHOST_ALLOW_ANY_MIC=1. Inputs: " + names)


def _output_devices():
    out = []
    for i, d in enumerate(sd.query_devices()):
        if d["max_output_channels"] > 0:
            out.append((i, d))
    return out


def _find_output_by_name(name, devs=None):
    if not name:
        return None
    devs = devs if devs is not None else _output_devices()
    for i, d in devs:
        if d["name"] == name:
            return i, d
    for i, d in devs:
        if name.lower() in d["name"].lower():
            return i, d
    return None


def _is_hands_free(name):
    n = (name or "").lower()
    return "hands-free" in n or "hands free" in n or "bthhfenum" in n


def resolve_output(preferred=None):
    """Saved speaker wins, then DJACK/stereo, then the Windows default, then any
    output - but NEVER the Bluetooth Hands-Free (HFP) endpoint, which cannot open
    on this machine (WDM-KS -9999). It is filtered out before matching so a saved
    HFP pick can't wedge the mouth silent. Falls back to the full list only if
    there is literally nothing else."""
    all_devs = _output_devices()
    if not all_devs:
        return None, None
    devs = [(i, d) for i, d in all_devs if not _is_hands_free(d["name"])] or all_devs
    hit = _find_output_by_name(preferred, devs)
    if hit:
        return hit[0], hit[1]["name"]
    hit = _find_output_by_name("djack", devs)
    if hit:
        return hit[0], hit[1]["name"]
    for want in ("headphones", "headset", "speaker", "stereo"):
        hit = _find_output_by_name(want, devs)
        if hit:
            return hit[0], hit[1]["name"]
    try:
        di = sd.default.device[1]
    except Exception:
        di = None
    if di is not None and di >= 0:
        for i, d in devs:
            if i == di:
                return i, d["name"]
    i, d = devs[0]
    return i, d["name"]


def wait_for_ollama(timeout=60):
    start = time.time()
    while time.time() - start < timeout:
        try:
            with urllib.request.urlopen(OLLAMA_TAGS, timeout=2) as r:
                json.loads(r.read().decode("utf-8"))
                return True
        except Exception:
            time.sleep(1)
    return False


def transcribe(wav_path):
    base = wav_path[:-4]
    txt = base + ".txt"
    try:
        if os.path.exists(txt):
            os.remove(txt)
    except Exception:
        pass
    cmd = [WHISPER, "-m", MODEL, "-f", wav_path, "-otxt", "-of", base, "-nt", "-np", "-l", "en"]
    if os.path.exists(VAD_MODEL):
        cmd += ["--vad", "-vm", VAD_MODEL]
    try:
        subprocess.run(cmd, capture_output=True, timeout=180)
    except Exception as e:
        log("Whisper error: {}".format(e))
        return ""
    if not os.path.exists(txt):
        return ""
    try:
        with open(txt, "r", encoding="utf-8", errors="replace") as f:
            text = f.read().strip()
    except Exception as e:
        log("Read transcript error: {}".format(e))
        return ""
    try:
        os.remove(txt)
    except Exception:
        pass
    return " ".join(text.split())


def save_wav(audio, path):
    audio = np.clip(audio, -1.0, 1.0)
    pcm = (audio * 32767.0).astype("<i2")
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(16000)
        w.writeframes(pcm.tobytes())


def audio_stats(audio):
    if audio is None or audio.size == 0:
        return 0.0, 0.0
    x = audio.flatten()
    peak = float(np.max(np.abs(x)))
    rms = float(np.sqrt(np.mean(x * x)))
    return peak, rms


def has_speech(audio, sr=16000, frame_ms=30, rms_thresh=0.025, min_frames=5):
    if audio is None or audio.size == 0:
        return False
    x = audio.flatten()
    n = max(1, int(sr * frame_ms / 1000))
    hits = 0
    for i in range(0, len(x) - n + 1, n):
        frame = x[i:i + n]
        if float(np.sqrt(np.mean(frame * frame))) > rms_thresh:
            hits += 1
            if hits >= min_frames:
                return True
    return False


def normalize(audio, target=0.9, max_gain=4.0):
    if audio is None or audio.size == 0:
        return audio
    peak = float(np.max(np.abs(audio)))
    if peak <= 0:
        return audio
    gain = min(target / peak, max_gain)
    return np.clip(audio * gain, -1.0, 1.0)


def speech_snr(audio, sr=16000, frame_ms=30):
    if audio is None or audio.size == 0:
        return 0.0, 0.0, 0.0
    x = audio.flatten()
    n = max(1, int(sr * frame_ms / 1000))
    rms = []
    for i in range(0, len(x) - n + 1, n):
        frame = x[i:i + n]
        rms.append(float(np.sqrt(np.mean(frame * frame))))
    if not rms:
        return 0.0, 0.0, 0.0
    rms = np.array(rms)
    noise = float(np.percentile(rms, 10))
    speech = float(np.percentile(rms, 98))
    ratio = speech / noise if noise > 0 else 999.0
    return noise, speech, ratio


def ask_brain(text):
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    messages.extend(history[-8:])
    messages.append({"role": "user", "content": text})
    payload = {
        "model": BRAIN_MODEL,
        "messages": messages,
        "stream": False,
        "think": False,
        "keep_alive": "30m",
        "options": {"temperature": 0.7},
    }
    req = urllib.request.Request(
        OLLAMA_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=180) as r:
        data = json.loads(r.read().decode("utf-8"))
    reply = (data.get("message") or {}).get("content", "").strip()
    history.append({"role": "user", "content": text})
    history.append({"role": "assistant", "content": reply})
    del history[:-8]
    return reply


def executor_pause():
    try:
        os.makedirs(EXDIR, exist_ok=True)
        open(EX_PAUSE, "w").close()
    except Exception:
        pass


def executor_resume():
    try:
        if os.path.exists(EX_PAUSE):
            os.remove(EX_PAUSE)
    except Exception:
        pass


def ask_executor(text):
    """Hand the command to the decoupled executor; it acts with hands, we get the reply back."""
    try:
        os.makedirs(EX_INBOX, exist_ok=True)
        os.makedirs(EX_OUTBOX, exist_ok=True)
    except Exception as e:
        log("Executor dir error: {}".format(e))
        return ""
    rid = datetime.now().strftime("%Y%m%d-%H%M%S") + "-" + uuid.uuid4().hex[:6]
    req = os.path.join(EX_INBOX, rid + ".json")
    try:
        with open(req, "w", encoding="utf-8") as f:
            json.dump({"id": rid, "text": text, "ts": int(time.time())}, f, ensure_ascii=False)
    except Exception as e:
        log("Executor write error: {}".format(e))
        return ""
    log("Handed to executor...")
    deadline = time.time() + EXECUTOR_TIMEOUT
    rep = os.path.join(EX_OUTBOX, rid + ".json")
    while time.time() < deadline:
        heartbeat()
        if os.path.exists(rep):
            try:
                with open(rep, encoding="utf-8") as f:
                    data = json.load(f)
                try:
                    os.remove(rep)
                except Exception:
                    pass
                return (data.get("reply") or "").strip()
            except Exception:
                pass
        time.sleep(0.5)
    log("Executor timed out after {}s".format(EXECUTOR_TIMEOUT))
    return ""


def warm_up():
    payload = {
        "model": BRAIN_MODEL,
        "messages": [{"role": "user", "content": "Reply with the single word: ready"}],
        "stream": False,
        "think": False,
        "keep_alive": "30m",
        "options": {"temperature": 0, "num_predict": 8},
    }
    t0 = time.time()
    result = {}

    def _call():
        try:
            req = urllib.request.Request(
                OLLAMA_URL,
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req, timeout=300) as r:
                r.read()
            result["ok"] = True
        except Exception as e:
            result["err"] = e

    th = threading.Thread(target=_call, daemon=True)
    th.start()
    while th.is_alive():
        heartbeat()
        time.sleep(2)
    if result.get("ok"):
        log("Brain warmed up in {:.1f}s.".format(time.time() - t0))
    else:
        log("Warm-up failed: {}".format(result.get("err")))


def _split_speech(text, max_len=320):
    parts = re.split(r"(?<=[.!?])\s+", text.strip())
    chunks = []
    cur = ""
    for p in parts:
        p = p.strip()
        if not p:
            continue
        if len(cur) + len(p) + 1 <= max_len:
            cur = (cur + " " + p).strip()
        else:
            if cur:
                chunks.append(cur)
            while len(p) > max_len:
                chunks.append(p[:max_len])
                p = p[max_len:]
            cur = p
    if cur:
        chunks.append(cur)
    return chunks or [text.strip()]


_PLAY_PROC = {"v": None}


def _stop_playback():
    try:
        sd.stop()
    except Exception:
        pass
    p = _PLAY_PROC.get("v")
    if p is not None:
        try:
            p.kill()
        except Exception:
            pass


def _play_ffplay(mp3, play_timeout):
    cmd = [FFPLAY, "-nodisp", "-autoexit", "-loglevel", "quiet",
           "-volume", str(int(CTL.get("volume", 100))), mp3]
    try:
        p = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             creationflags=CREATE_NO_WINDOW, startupinfo=_STARTUPINFO)
    except Exception as e:
        log("TTS ffplay error: {}".format(e))
        return False
    _PLAY_PROC["v"] = p
    end = time.time() + play_timeout
    killed = False
    try:
        while p.poll() is None:
            if SPEECH_STOP["v"] or MUTE["v"] or time.time() > end:
                killed = True
                try:
                    p.kill()
                except Exception:
                    pass
                break
            time.sleep(0.05)
        try:
            p.wait(timeout=2)
        except Exception:
            pass
        if killed:
            return True  # user interrupt / timeout: treat as handled, don't re-speak
        return p.returncode == 0  # a real device error must fail loudly so we can retry
    finally:
        _PLAY_PROC["v"] = None


def _decode_mp3(mp3, sr=24000):
    try:
        r = subprocess.run(
            [FFMPEG, "-hide_banner", "-loglevel", "error", "-i", mp3,
             "-f", "f32le", "-ac", "1", "-ar", str(sr), "-"],
            capture_output=True, timeout=60,
            creationflags=CREATE_NO_WINDOW, startupinfo=_STARTUPINFO,
        )
        if r.returncode != 0 or not r.stdout:
            return None
        return np.frombuffer(r.stdout, dtype=np.float32)
    except Exception as e:
        log("TTS decode error: {}".format(e))
        return None


def _play_sd(data, sr=24000):
    prefs = _load_prefs()
    vol = max(0.0, min(1.0, float(CTL.get("volume", 100)) / 100.0))
    if vol <= 0:
        return True
    pcm = np.clip(data * vol, -1.0, 1.0).reshape(-1, 1)
    primary, name = resolve_output(prefs.get("output"))
    cands = []
    if primary is not None:
        cands.append((primary, name or ""))
    try:
        di = sd.default.device[1]
        if di is not None and di >= 0 and di != primary:
            cands.append((di, sd.query_devices(di).get("name") or ""))
    except Exception:
        pass
    for i, d in _output_devices():
        if not _is_hands_free(d["name"]) and all(i != c[0] for c in cands):
            cands.append((i, d["name"]))
    for dev, dname in cands:
        if _is_hands_free(dname):
            continue
        stream = None
        try:
            stream = sd.OutputStream(samplerate=sr, channels=1, dtype="float32",
                                     device=dev, latency="high")
            stream.start()
            block = 2048
            for i in range(0, pcm.shape[0], block):
                if SPEECH_STOP["v"] or MUTE["v"]:
                    break
                stream.write(pcm[i:i + block])
            return True
        except Exception as e:
            log("TTS output error on {}: {}".format(dname or dev, e))
            continue
        finally:
            if stream is not None:
                try:
                    stream.stop()
                    stream.close()
                except Exception:
                    pass
    return False


def _speak_neural_chunk(chunk, tts_dir):
    mp3 = os.path.join(tts_dir, "say_{}_{}.mp3".format(os.getpid(), uuid.uuid4().hex[:8]))
    last = "unknown"
    for _attempt in (1, 2):
        try:
            r = subprocess.run(
                [sys.executable, "-m", "edge_tts", "--voice", EDGE_VOICE,
                 "--rate", CTL.get("rate", "+0%"),
                 "--text", chunk, "--write-media", mp3],
                capture_output=True, timeout=45,
                creationflags=CREATE_NO_WINDOW, startupinfo=_STARTUPINFO,
            )
            if os.path.exists(mp3) and os.path.getsize(mp3) > 0:
                play_timeout = max(20, min(120, int(10 + len(chunk) * 0.15)))
                data = _decode_mp3(mp3)
                ok = False
                if data is not None and data.size:
                    ok = _play_sd(data)
                if not ok:
                    ok = _play_ffplay(mp3, play_timeout)
                if not ok:
                    last = "no playback"
                try:
                    os.remove(mp3)
                except Exception:
                    pass
                if ok:
                    return True
            last = "rc={} {}".format(
                r.returncode, (r.stderr or b"").decode("utf-8", "replace")[-200:])
        except subprocess.TimeoutExpired:
            last = "timeout"
        except Exception as e:
            last = repr(e)
        try:
            if os.path.exists(mp3):
                os.remove(mp3)
        except Exception:
            pass
    log("TTS chunk FAILED: {}".format(last))
    return False


def _speak_local(text):
    try:
        timeout = max(15, min(180, int(10 + len(text) * 0.10)))
        subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", SPEAK_PS1],
            input=text.encode("utf-8"),
            capture_output=True, timeout=timeout,
            creationflags=CREATE_NO_WINDOW, startupinfo=_STARTUPINFO,
        )
    except Exception as e:
        log("TTS local error: {}".format(e))


def speak(text):
    if not text:
        return
    with SPEAK_LOCK:
        _speak(text)


def _speak(text):
    log("Ghost says: {}".format(text))
    CTL["reply"] = text
    if MUTE["v"]:
        log("(muted - speech skipped)")
        return
    SPEAKING["v"] = True
    SPEECH_STOP["v"] = False
    tts_dir = os.path.join(TMPDIR, "tts")
    try:
        os.makedirs(tts_dir, exist_ok=True)
    except Exception:
        pass
    try:
        chunks = _split_speech(text)
        fell_back = False
        for ch in chunks:
            if SPEECH_STOP["v"]:
                log("(speech interrupted)")
                break
            heartbeat()
            if _speak_neural_chunk(ch, tts_dir):
                continue
            fell_back = True
            _speak_local(ch)
        if fell_back:
            log("TTS: some chunks used local System.Speech (online voice unavailable)")
    finally:
        SPEAKING["v"] = False


YES_WORDS = ("yes", "yeah", "yep", "yea", "do it", "go ahead", "go for it",
             "approve", "approved", "confirm", "confirmed", "affirmative",
             "proceed", "carry on")
WAKE_PHRASES = ("ghost arise", "ghost, arise", "arise")
BREAK_PHRASES = ("take a break", "take five", "take a breather", "pause")
RESUME_PHRASES = ("wake up", "come back", "resume", "back to work", "go back to work", "get back to work")
OFFLINE_PHRASES = ("go offline", "go to sleep", "sleep", "stand down", "shut down", "shut it down", "offline")


def _contains(text, phrases):
    t = text.lower()
    for p in phrases:
        if re.search(r"(?<![a-z])" + re.escape(p) + r"(?![a-z])", t):
            return True
    return False


def _run_command(text):
    log("HEARD: {}".format(text))
    log('OPENCODE -> sending: "{}"'.format(text))
    reply = ""
    try:
        reply = ask_executor(text)
    except Exception as e:
        log("Executor bridge error: {}".format(e))
    if not reply:
        log("(Executor gave nothing; falling back to local brain)")
        try:
            reply = ask_brain(text)
        except Exception as e:
            log("Brain error: {}".format(e))
            speak("Sorry sir, neither the executor nor my local brain answered.")
            return
        log("OPENCODE REPLY [local brain]: {}".format(reply))
        log("GHOST SAYS: {}".format(reply))
        record_heard(text, reply)
        speak(reply)
        return
    if reply.upper().startswith("APPROVAL:"):
        action = reply.split(":", 1)[1].strip()
        state["pending"] = {"command": text, "action": action}
        log("OPENCODE REPLY: {}".format(reply))
        log("APPROVAL NEEDED: {}".format(action))
        record_heard(text, "APPROVAL NEEDED: " + action)
        speak("Sir, the executor wants to {}. Approve?".format(action))
        return
    log("OPENCODE REPLY: {}".format(reply))
    log("GHOST SAYS: {}".format(reply))
    record_heard(text, reply)
    speak(reply)


def handle_text(text):
    text = (text or "").strip()
    if text.lower() in HALLUCINATIONS or len(text) < 2 or SOUND_TAG.match(text):
        log("(nothing usable heard: {!r})".format(text))
        return
    low = text.lower()
    CTL["heard"] = text

    # 1) Pending spoken approval from the executor (read-back gate).
    if state["pending"]:
        pending = state["pending"]
        state["pending"] = None
        if _contains(low, YES_WORDS):
            log("APPROVED: {}".format(pending["action"]))
            record_heard("[approval] " + pending["command"], "APPROVED: " + pending["action"])
            speak("Approved, sir. Doing it now.")
            reply = ""
            try:
                reply = ask_executor("[APPROVED BY USER] carry out exactly this now: " + pending["action"])
            except Exception as e:
                log("Executor bridge error: {}".format(e))
            if reply and not reply.upper().startswith("APPROVAL:"):
                log("OPENCODE REPLY: {}".format(reply))
                log("GHOST SAYS: {}".format(reply))
                record_heard(pending["command"], reply)
                speak(reply)
            else:
                speak("The executor went quiet, sir.")
        else:
            log("DECLINED: {}".format(pending["action"]))
            record_heard(pending["command"], "DECLINED: " + pending["action"])
            speak("Cancelled, sir.")
        return

    # 2) Armed sleep: only the wake phrase is heard.
    if state["armed"]:
        if _contains(low, WAKE_PHRASES):
            state["armed"] = False
            executor_resume()
            log("Wake phrase heard - back online.")
            speak("Rising, sir. I'm back.")
        else:
            log("(armed sleep - ignoring: {!r})".format(text))
        return

    # 3) Local voice control - never forwarded to the executor.
    if _contains(low, OFFLINE_PHRASES):
        state["armed"] = True
        executor_pause()
        log("Going offline (armed sleep). Say 'ghost arise' to wake me.")
        speak("Standing down, sir. Say ghost arise when you want me.")
        return

    if _contains(low, BREAK_PHRASES):
        executor_pause()
        log("Executor paused (take a break).")
        speak("Taking a break, sir. Say wake up when you need me.")
        return

    if _contains(low, RESUME_PHRASES):
        executor_resume()
        log("Executor resumed.")
        speak("Back to work, sir.")
        return

    # 4) Normal command -> decoupled executor (the hands).
    _run_command(text)


def process_audio(audio):
    if audio is None or len(audio) < int(16000 * 0.3):
        log("(clip too short)")
        return
    peak, rms = audio_stats(audio)
    log("Audio: peak {:.3f}, rms {:.3f}".format(peak, rms))
    if not has_speech(audio):
        log("(no speech detected - skipped)")
        beep(300, 80)
        return
    noise, speech, ratio = speech_snr(audio)
    log("SNR: floor {:.4f}, speech {:.4f}, ratio {:.1f}".format(noise, speech, ratio))
    if speech < 0.020 or ratio < 3.0:
        log("(couldn't hear that clearly - get closer or speak up)")
        beep(300, 120)
        beep(250, 120)
        return
    audio = normalize(audio)
    os.makedirs(TMPDIR, exist_ok=True)
    wav = os.path.join(TMPDIR, "clip.wav")
    save_wav(audio, wav)
    text = transcribe(wav)
    try:
        os.remove(wav)
    except Exception:
        pass
    handle_text(text)


def run_test(wav):
    if not os.path.exists(wav):
        print("No such file: {}".format(wav))
        return
    log("TEST transcribing: {}".format(wav))
    handle_text(transcribe(wav))


def run_mic_test(seconds=3):
    dev, name, sr = find_input()
    log("Mic test on [{}] {} ({}Hz) for {}s...".format(dev, name, sr, seconds))
    try:
        r = sd.rec(int(seconds * sr), samplerate=sr, channels=1, device=dev, dtype="float32")
        sd.wait()
    except Exception as e:
        log("Mic test error: {}".format(e))
        return
    peak, rms = audio_stats(r)
    log("Max volume: {:.3f} | RMS: {:.3f} ({})".format(
        peak, rms, "SILENT" if peak < 0.01 else "OK"))


def run_record(seconds=5):
    dev, name, sr = find_input()
    os.makedirs(TMPDIR, exist_ok=True)
    log("Recording {}s on [{}] {} ({}Hz) - speak now.".format(seconds, dev, name, sr))
    try:
        r = sd.rec(int(seconds * sr), samplerate=sr, channels=1, device=dev, dtype="float32")
        sd.wait()
    except Exception as e:
        log("Record error: {}".format(e))
        return
    audio = r.flatten()
    if sr != 16000 and audio.size:
        audio = resample_poly(audio, 16000, sr).astype("float32")
    peak, rms = audio_stats(audio)
    log("Peak {:.3f} | RMS {:.3f}".format(peak, rms))
    wav = os.path.join(TMPDIR, "record_test.wav")
    save_wav(normalize(audio), wav)
    log("Saved normalized clip: {}".format(wav))
    log("Transcript: {}".format(transcribe(wav)))


def run_daemon():
    if not single_instance():
        print("Ghost Voice is already running.")
        return

    heartbeat()
    executor_resume()
    set_busy(False)
    threading.Thread(target=status_writer, daemon=True).start()
    events = queue.Queue()
    threading.Thread(target=ctl_reader, args=(events,), daemon=True).start()
    warned = False
    while True:
        prefs = _load_prefs()
        try:
            dev, name, sr, note = resolve_input(prefs.get("input"))
            break
        except MicNotFound as e:
            if not warned:
                log("ERROR MIC MISSING: {}".format(e))
                log("ERROR: ears refused. Not pretending. Re-checking every 5s...")
                try:
                    speak("Sir, I can't find a usable microphone. I'm not going to "
                          "pretend to listen. Pick one in the Voice panel.")
                except Exception:
                    pass
                warned = True
            heartbeat()
            time.sleep(5)
    log("Mic: [{}] {} ({}Hz)".format(dev, name, sr))
    CTL["mic"] = name
    prefs["input"] = name
    _save_prefs(prefs)
    if note:
        log("WARN MIC: {}".format(note))
        try:
            speak("Mic note, sir: " + note)
        except Exception:
            pass
    out_dev, out_name = resolve_output(prefs.get("output"))
    CTL["out"] = out_name or ""
    if out_name:
        log("Speaker: [{}] {}".format(out_dev, out_name))
    else:
        log("ERROR: no output device found; speech will be silent.")
    log("Waiting for Ollama...")
    ollama_ok = wait_for_ollama(60)
    if ollama_ok:
        log("Ollama ready. Brain model: {}".format(BRAIN_MODEL))
    else:
        log("Ollama not responding yet; I'll retry when you talk.")

    if not SILENT_BOOT:
        cue_beep(880, 120)
        cue_beep(1180, 120)
        speak("Ghost voice online, sir. Push to talk is on. Press F8 to talk, F9 for hands-free.")
    if ollama_ok:
        warm_up()
    if not SILENT_BOOT:
        speak("Ready when you are, sir.")
    log("Ready. Push-to-talk (F8)." + (" (silent watchdog boot)" if SILENT_BOOT else ""))
    log("=" * 62)
    log("  F8  = push-to-talk (press to start, press again to stop)")
    log("  F9  = toggle hands-free auto-listen (default OFF)")
    log("  Ctrl+Alt+Q = quit")
    log("=" * 62)

    held = {"f8": False, "f9": False}

    def on_f8_down(_):
        if not held["f8"]:
            held["f8"] = True
            SPEECH_STOP["v"] = True
            events.put("f8")

    def on_f8_up(_):
        held["f8"] = False

    def on_f9_down(_):
        if not held["f9"]:
            held["f9"] = True
            SPEECH_STOP["v"] = True
            events.put("f9")

    def on_f9_up(_):
        held["f9"] = False

    def on_quit():
        SPEECH_STOP["v"] = True
        events.put("quit")

    keyboard.on_press_key("f8", on_f8_down)
    keyboard.on_release_key("f8", on_f8_up)
    keyboard.on_press_key("f9", on_f9_down)
    keyboard.on_release_key("f9", on_f9_up)
    keyboard.add_hotkey("ctrl+alt+q", on_quit)

    frames = []
    frames_lock = threading.Lock()
    capture_on = {"v": True}

    def callback(indata, frames_count, time_info, status):
        if capture_on["v"]:
            with frames_lock:
                frames.append(indata.copy())

    ONSET_SECS = 0.20
    END_SILENCE = 0.70
    MIN_AUDIO = 0.30
    MAX_UTT = 15.0
    MIN_THR = 0.015
    NOISE_MULT = 2.2
    PRE_SECS = 0.30

    rms_hist = deque(maxlen=250)
    pre = deque()
    pre_dur = {"v": 0.0}
    buf = []
    utt_samples = {"v": 0}
    capturing = {"v": False}
    manual = {"v": False}
    speech_run = {"v": 0.0}
    silence_run = {"v": 0.0}

    def noise_floor():
        if not rms_hist:
            return 0.01
        return max(0.003, float(np.percentile(list(rms_hist), 20)))

    def reset_pre():
        pre.clear()
        pre_dur["v"] = 0.0

    def start_capture(is_manual):
        capturing["v"] = True
        CTL["listening"] = True
        manual["v"] = is_manual
        speech_run["v"] = 0.0
        silence_run["v"] = 0.0
        utt_samples["v"] = 0
        buf.clear()
        buf.extend(pre)
        reset_pre()

    def stop_capture():
        capturing["v"] = False
        CTL["listening"] = False
        manual["v"] = False
        speech_run["v"] = 0.0
        silence_run["v"] = 0.0
        with frames_lock:
            frames.clear()
        blocks = list(buf)
        buf.clear()
        reset_pre()
        if not blocks:
            return
        audio = np.concatenate(blocks).flatten()
        if audio.size:
            if MIC["sr"] != 16000:
                audio = resample_poly(audio, 16000, MIC["sr"]).astype("float32")
        if audio.size < int(16000 * MIN_AUDIO):
            log("(clip too short)")
            return
        capture_on["v"] = False
        set_busy(True)
        try:
            log("Processing...")
            process_audio(audio)
        except Exception as e:
            log("Processing error (daemon kept alive): {}".format(e))
        finally:
            set_busy(False)
            time.sleep(0.25)
            with frames_lock:
                frames.clear()
            capture_on["v"] = True

    MIC = {"dev": dev, "name": name, "sr": sr}
    STREAM = {"s": None}

    def open_input(d, srate):
        with frames_lock:
            frames.clear()
        st = sd.InputStream(samplerate=srate, channels=1, dtype="float32",
                            device=d, callback=callback)
        st.start()
        STREAM["s"] = st
        time.sleep(0.4)
        with frames_lock:
            cal = frames[:]
            frames.clear()
        for b in cal:
            x = b[:, 0]
            rms_hist.append(float(np.sqrt(np.mean(x * x))))

    def close_input():
        st = STREAM.get("s")
        STREAM["s"] = None
        if st is not None:
            try:
                st.stop()
                st.close()
            except Exception:
                pass

    open_input(dev, sr)

    auto = {"v": False}
    running = True
    try:
        while running:
            heartbeat()
            while True:
                try:
                    ev = events.get_nowait()
                except queue.Empty:
                    break
                if isinstance(ev, tuple):
                    if ev[0] == "input":
                        wanted = ev[1]
                        hit = _find_input_by_name(wanted)
                        if not hit:
                            log("ERROR: mic '{}' not found; keeping {}".format(wanted, MIC["name"]))
                        else:
                            i, d = hit
                            nsr = int(round(d["default_samplerate"]))
                            if capturing["v"]:
                                capturing["v"] = False
                                manual["v"] = False
                                CTL["listening"] = False
                                buf.clear()
                                reset_pre()
                                with frames_lock:
                                    frames.clear()
                                log("(mic switch dropped the in-flight clip)")
                            try:
                                close_input()
                                open_input(i, nsr)
                                MIC.update({"dev": i, "name": d["name"], "sr": nsr})
                                CTL["mic"] = d["name"]
                                p2 = _load_prefs()
                                p2["input"] = d["name"]
                                _save_prefs(p2)
                                log("Mic switched to [{}] {} ({}Hz)".format(i, d["name"], nsr))
                            except Exception as e:
                                log("ERROR switching mic: {}".format(e))
                                try:
                                    open_input(MIC["dev"], MIC["sr"])
                                except Exception as e2:
                                    log("ERROR: could not reopen old mic: {}".format(e2))
                    elif ev[0] == "approval":
                        if state.get("pending"):
                            handle_text(ev[1])
                    continue
                if ev == "quit":
                    running = False
                    break
                if ev == "f9":
                    auto["v"] = not auto["v"]
                    CTL["auto"] = auto["v"]
                    log("Auto-listen {}.".format("ON" if auto["v"] else "PAUSED (F8 still works)"))
                    cue_beep(1000 if auto["v"] else 500, 120)
                elif ev == "f8":
                    if capturing["v"]:
                        cue_beep(440, 100)
                        stop_capture()
                    else:
                        start_capture(True)
                        cue_beep(880, 100)
                        log("Listening... (F8 to stop)")
                elif ev == "start":
                    if not capturing["v"]:
                        start_capture(True)
                        log("Listening... (GUI push-to-talk)")
                elif ev == "stop":
                    if capturing["v"]:
                        stop_capture()
                elif ev == "hf_on":
                    auto["v"] = True
                    CTL["auto"] = True
                    log("Auto-listen ON (GUI).")
                elif ev == "hf_off":
                    auto["v"] = False
                    CTL["auto"] = False
                    log("Auto-listen PAUSED (GUI).")
                elif ev == "interrupt":
                    SPEECH_STOP["v"] = True
                    log("(speech interrupt from GUI)")
                elif ev == "mute_on":
                    MUTE["v"] = True
                    log("(muted from GUI)")
                elif ev == "mute_off":
                    MUTE["v"] = False
                    log("(unmuted from GUI)")
                elif ev == "mute_toggle":
                    MUTE["v"] = not MUTE["v"]
                    log("(mute {} from GUI)".format("ON" if MUTE["v"] else "off"))
            if not running:
                break
            if not capture_on["v"]:
                time.sleep(0.02)
                continue

            with frames_lock:
                new = frames[:]
                frames.clear()
            for block in new:
                if not capture_on["v"]:
                    break
                x = block[:, 0]
                dur = len(x) / float(MIC["sr"])
                rms = float(np.sqrt(np.mean(x * x)))
                rms_hist.append(rms)
                CTL["level"] = min(1.0, rms * 8.0)
                sens = float(CTL.get("sensitivity", 60))
                base_thr = max(0.004, 0.050 - 0.00058 * sens)
                thr = max(base_thr, noise_floor() * NOISE_MULT)

                if not capturing["v"]:
                    pre.append(block.copy())
                    pre_dur["v"] += dur
                    while pre and pre_dur["v"] > PRE_SECS:
                        old = pre.popleft()
                        pre_dur["v"] -= len(old) / float(MIC["sr"])
                    if auto["v"] and rms > thr:
                        speech_run["v"] += dur
                        if speech_run["v"] >= ONSET_SECS:
                            start_capture(False)
                            log("Listening...")
                    else:
                        speech_run["v"] = 0.0
                else:
                    buf.append(block.copy())
                    utt_samples["v"] += len(x)
                    if rms < thr:
                        silence_run["v"] += dur
                    else:
                        silence_run["v"] = 0.0
                    too_long = (utt_samples["v"] / float(MIC["sr"])) >= MAX_UTT
                    if manual["v"]:
                        if too_long:
                            cue_beep(440, 100)
                            stop_capture()
                            break
                    else:
                        if silence_run["v"] >= END_SILENCE or too_long:
                            stop_capture()
                            break
            time.sleep(0.01)
    finally:
        capture_on["v"] = False
        close_input()


def main():
    if "--test" in sys.argv:
        idx = sys.argv.index("--test")
        wav = sys.argv[idx + 1] if len(sys.argv) > idx + 1 else os.path.join(ROOT, "whisper.cpp", "samples", "jfk.wav")
        run_test(wav)
    elif "--mic-test" in sys.argv:
        run_mic_test()
    elif "--record" in sys.argv:
        idx = sys.argv.index("--record")
        secs = float(sys.argv[idx + 1]) if len(sys.argv) > idx + 1 else 5.0
        run_record(secs)
    else:
        run_daemon()


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        log("FATAL daemon error: {}".format(e))
        raise
