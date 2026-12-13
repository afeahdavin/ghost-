import os
import sys
import platform
import queue
import subprocess
import threading
import urllib.request
from pathlib import Path

import customtkinter as ctk

ROOT = Path(r"E:\ghost")
VAULT_MEMORY = ROOT / "Vault" / "Memory"
MEMORY_SCRIPT = ROOT / "obsidian_memory.py"
VOICE_SCRIPT = ROOT / "voice.py"
VOICE_PYTHON = Path(r"C:\Python314\python.exe")
OLLAMA_URL = "http://localhost:11434"

ACCENT = "#3b82f6"
GREEN = "#22c55e"
RED = "#ef4444"
AMBER = "#f59e0b"
MUTED = "#94a3b8"
CARD = "#1e1e2e"


class Background:
    def __init__(self, app):
        self.app = app
        self.q = queue.Queue()
        self.app.after(100, self._poll)

    def submit(self, fn, on_done):
        def run():
            try:
                result = fn()
            except Exception as exc:
                result = f"ERROR: {exc}"
            self.q.put((on_done, result))

        threading.Thread(target=run, daemon=True).start()

    def _poll(self):
        try:
            while True:
                cb, result = self.q.get_nowait()
                cb(result)
        except queue.Empty:
            pass
        self.app.after(100, self._poll)


def check_ollama():
    try:
        with urllib.request.urlopen(OLLAMA_URL + "/api/tags", timeout=2) as resp:
            return resp.status == 200
    except Exception:
        return False


def check_voice_deps():
    if not VOICE_PYTHON.is_file():
        return False, "Python 3.14 not found"
    code = "import sounddevice, whisper, pyttsx3, pyautogui, pyperclip, keyboard, numpy"
    try:
        proc = subprocess.run([str(VOICE_PYTHON), "-c", code], capture_output=True, timeout=30)
    except Exception as exc:
        return False, str(exc)
    if proc.returncode == 0:
        return True, "all imports ok"
    detail = proc.stderr.decode("utf-8", "replace").strip().splitlines()
    return False, detail[-1] if detail else "import failed"


class GhostDashboard(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("Ghost // Control Panel")
        self.geometry("880x580")
        self.minsize(720, 480)
        self.configure(fg_color="#141420")

        self.voice_proc = None
        self.bg = Background(self)

        self._build_header()
        self.tabs = ctk.CTkTabview(self, fg_color="#141420", segmented_button_selected_color=ACCENT)
        self.tabs.pack(fill="both", expand=True, padx=18, pady=(0, 18))
        self._build_system_tab()
        self._build_memory_tab()
        self._build_voice_tab()

        self.refresh_status()
        self.after(1000, self._voice_tick)

    def _build_header(self):
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=18, pady=(16, 10))

        left = ctk.CTkFrame(header, fg_color="transparent")
        left.pack(side="left")
        ctk.CTkLabel(left, text="GHOST", font=ctk.CTkFont("Segoe UI", 26, "bold"),
                     text_color="#f8fafc").pack(anchor="w")
        ctk.CTkLabel(left, text="Control Panel  ·  E:\\ghost",
                     font=ctk.CTkFont("Segoe UI", 12), text_color=MUTED).pack(anchor="w")

        right = ctk.CTkFrame(header, fg_color="transparent")
        right.pack(side="right")
        self.dot = ctk.CTkLabel(right, text="●", font=ctk.CTkFont("Segoe UI", 20), text_color=AMBER)
        self.dot.pack(side="left", padx=(0, 6))
        self.header_state = ctk.CTkLabel(right, text="checking…", font=ctk.CTkFont("Segoe UI", 12),
                                         text_color=MUTED)
        self.header_state.pack(side="left")

    def _card(self, parent):
        frame = ctk.CTkFrame(parent, fg_color=CARD, corner_radius=14)
        frame.pack(fill="x", pady=6)
        return frame

    def _status_row(self, parent, name):
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x", padx=16, pady=7)
        ctk.CTkLabel(row, text=name, font=ctk.CTkFont("Segoe UI", 13),
                     text_color="#cbd5e1").pack(side="left")
        value = ctk.CTkLabel(row, text="…", font=ctk.CTkFont("Segoe UI", 13, "bold"),
                             text_color=MUTED)
        value.pack(side="right")
        return value

    def _build_system_tab(self):
        tab = self.tabs.add("SYSTEM")
        card = self._card(tab)
        self.lbl_python = self._status_row(card, "Python (venv)")
        self.lbl_os = self._status_row(card, "Operating system")
        self.lbl_vault = self._status_row(card, "Vault memory folder")
        self.lbl_memory = self._status_row(card, "Memory script")
        self.lbl_voicepy = self._status_row(card, "Voice script")
        self.lbl_ollama = self._status_row(card, "Ollama")
        self.lbl_deps = self._status_row(card, "Voice dependencies")

        ctk.CTkButton(tab, text="Refresh status", corner_radius=10, height=38,
                      fg_color=ACCENT, command=self.refresh_status).pack(pady=(10, 0))

    def _build_memory_tab(self):
        tab = self.tabs.add("MEMORY")
        top = ctk.CTkFrame(tab, fg_color="transparent")
        top.pack(fill="x", pady=(4, 8))
        self.memory_entry = ctk.CTkEntry(top, placeholder_text="Ask Ghost's memory…",
                                         height=38, fg_color=CARD, border_color="#2b2b3d")
        self.memory_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.memory_entry.bind("<Return>", lambda _event: self.recall())
        self.memory_btn = ctk.CTkButton(top, text="Recall", width=110, height=38,
                                        corner_radius=10, fg_color=ACCENT, command=self.recall)
        self.memory_btn.pack(side="left")

        self.memory_out = ctk.CTkTextbox(tab, wrap="word", fg_color="#0f0f18",
                                         text_color="#e2e8f0", font=ctk.CTkFont("Consolas", 12))
        self.memory_out.pack(fill="both", expand=True)
        self.memory_out.insert("end", "Memory recall ready, sir. Type a question and hit Enter.\n")

        bottom = ctk.CTkFrame(tab, fg_color="transparent")
        bottom.pack(fill="x", pady=(8, 0))
        ctk.CTkButton(bottom, text="Run doctor", width=130, height=34, corner_radius=10,
                      fg_color="#334155", hover_color="#475569",
                      command=self.run_doctor).pack(side="left")
        ctk.CTkButton(bottom, text="Clear", width=90, height=34, corner_radius=10,
                      fg_color="#334155", hover_color="#475569",
                      command=lambda: self.memory_out.delete("1.0", "end")).pack(side="right")

    def _build_voice_tab(self):
        tab = self.tabs.add("VOICE")
        card = self._card(tab)
        ctk.CTkLabel(card, text="Hands-free layer", font=ctk.CTkFont("Segoe UI", 15, "bold"),
                     text_color="#f8fafc").pack(anchor="w", padx=16, pady=(14, 2))
        ctk.CTkLabel(card, text="Launches voice.py in its own console. Pick a mic there, then press "
                                "F8 to talk and Esc to quit.",
                     font=ctk.CTkFont("Segoe UI", 12), text_color=MUTED,
                     justify="left").pack(anchor="w", padx=16, pady=(0, 12))

        buttons = ctk.CTkFrame(tab, fg_color="transparent")
        buttons.pack(fill="x")
        self.voice_start = ctk.CTkButton(buttons, text="Start voice", height=40, corner_radius=10,
                                         fg_color=GREEN, hover_color="#16a34a",
                                         command=self.start_voice)
        self.voice_start.pack(side="left", padx=(0, 8))
        self.voice_stop = ctk.CTkButton(buttons, text="Stop voice", height=40, corner_radius=10,
                                        fg_color="#7f1d1d", hover_color=RED,
                                        command=self.stop_voice, state="disabled")
        self.voice_stop.pack(side="left")

        self.voice_state = ctk.CTkLabel(tab, text="Voice: idle", font=ctk.CTkFont("Segoe UI", 12),
                                        text_color=MUTED)
        self.voice_state.pack(anchor="w", pady=(8, 0))

        self.voice_out = ctk.CTkTextbox(tab, height=120, wrap="word", fg_color="#0f0f18",
                                        text_color="#e2e8f0", font=ctk.CTkFont("Consolas", 11))
        self.voice_out.pack(fill="both", expand=True, pady=(8, 0))

    def set_row(self, label, text, ok=None):
        color = MUTED if ok is None else (GREEN if ok else RED)
        label.configure(text=text, text_color=color)

    def refresh_status(self):
        self.set_row(self.lbl_python, f"{platform.python_version()} (venv)")
        self.set_row(self.lbl_os, f"{platform.system()} {platform.release()}")
        self.set_row(self.lbl_vault, "found" if VAULT_MEMORY.is_dir() else "MISSING",
                     VAULT_MEMORY.is_dir())
        self.set_row(self.lbl_memory, "found" if MEMORY_SCRIPT.is_file() else "MISSING",
                     MEMORY_SCRIPT.is_file())
        self.set_row(self.lbl_voicepy, "found" if VOICE_SCRIPT.is_file() else "MISSING",
                     VOICE_SCRIPT.is_file())
        self.set_row(self.lbl_ollama, "checking…")
        self.set_row(self.lbl_deps, "checking…")
        self.header_state.configure(text="checking…")
        self.dot.configure(text_color=AMBER)
        self.bg.submit(self._probe, self._apply_probe)

    def _probe(self):
        return {"ollama": check_ollama(), "deps": check_voice_deps()}

    def _apply_probe(self, res):
        if isinstance(res, str):
            self.header_state.configure(text="probe failed")
            self.dot.configure(text_color=RED)
            return
        deps_ok, deps_detail = res["deps"]
        self.set_row(self.lbl_ollama, "online" if res["ollama"] else "offline", res["ollama"])
        self.set_row(self.lbl_deps, "ready" if deps_ok else deps_detail, deps_ok)
        healthy = res["ollama"] and deps_ok
        self.dot.configure(text_color=GREEN if healthy else AMBER)
        self.header_state.configure(text="Ghost online, sir." if healthy else "degraded")

    def recall(self):
        query = self.memory_entry.get().strip()
        if not query:
            self.memory_out.insert("end", "\n[Give me a question first, sir.]\n")
            self.memory_out.see("end")
            return
        self.memory_btn.configure(state="disabled")
        self.memory_out.insert("end", f'\n> recall "{query}"\n\n')
        self.memory_out.see("end")
        self.bg.submit(lambda: self._run_memory(["recall", query]), self._memory_done)

    def run_doctor(self):
        self.memory_btn.configure(state="disabled")
        self.memory_out.insert("end", "\n> doctor\n\n")
        self.memory_out.see("end")
        self.bg.submit(lambda: self._run_memory(["doctor"]), self._memory_done)

    def _run_memory(self, args):
        env = os.environ.copy()
        env["GHOST_VAULT_MEMORY"] = str(VAULT_MEMORY)
        proc = subprocess.run([sys.executable, str(MEMORY_SCRIPT), *args], cwd=str(ROOT),
                              capture_output=True, env=env, timeout=180)
        out = proc.stdout.decode("utf-8", "replace").strip()
        err = proc.stderr.decode("utf-8", "replace").strip()
        text = out if out else "[no output]"
        if err:
            text += "\n[stderr]\n" + err
        return text

    def _memory_done(self, text):
        self.memory_out.insert("end", text + "\n")
        self.memory_out.see("end")
        self.memory_btn.configure(state="normal")

    def _voice_log(self, text):
        self.voice_out.insert("end", text + "\n")
        self.voice_out.see("end")

    def start_voice(self):
        if self.voice_proc and self.voice_proc.poll() is None:
            self._voice_log("Already running, sir.")
            return
        if not VOICE_SCRIPT.is_file() or not VOICE_PYTHON.is_file():
            self._voice_log("Can't start: voice.py or Python 3.14 is missing.")
            return
        self.voice_proc = subprocess.Popen(
            [str(VOICE_PYTHON), str(VOICE_SCRIPT)], cwd=str(ROOT),
            creationflags=subprocess.CREATE_NEW_CONSOLE,
        )
        self.voice_start.configure(state="disabled")
        self.voice_stop.configure(state="normal")
        self.voice_state.configure(text=f"Voice: running (pid {self.voice_proc.pid})",
                                   text_color=GREEN)
        self._voice_log(f"Started voice.py (pid {self.voice_proc.pid}). F8 to talk, Esc to quit.")

    def stop_voice(self):
        if self.voice_proc and self.voice_proc.poll() is None:
            self.voice_proc.terminate()
            self._voice_log("Stopped voice.py.")
        self.voice_proc = None
        self.voice_start.configure(state="normal")
        self.voice_stop.configure(state="disabled")
        self.voice_state.configure(text="Voice: idle", text_color=MUTED)

    def _voice_tick(self):
        running = self.voice_proc is not None and self.voice_proc.poll() is None
        if self.voice_proc is not None and not running:
            code = self.voice_proc.poll()
            self._voice_log(f"voice.py exited (code {code}).")
            self.voice_proc = None
            self.voice_start.configure(state="normal")
            self.voice_stop.configure(state="disabled")
            self.voice_state.configure(text="Voice: idle", text_color=MUTED)
        self.after(1000, self._voice_tick)


def main():
    ctk.set_appearance_mode("dark")
    ctk.set_default_color_theme("blue")
    app = GhostDashboard()
    app.mainloop()


if __name__ == "__main__":
    main()
