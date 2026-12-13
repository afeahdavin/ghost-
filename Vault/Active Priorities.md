# Active Priorities

REMINDER (set 2026-12-09) — boss deferred the list below to 2026-12-10. Surface it at startup and begin with **#3 Silent-mic fail-loud**. Full ordered list in daily note `2026-12-10`.

GUI PROJECT (2026-12-09) — GHOST Neural Command Center.
- Phase 1 done; Phase 2 simulated preview in `E:\ghost\preview` (static, no deps).
- Phase 3 DONE: `gui\bridge.py` serves preview + API on `http://127.0.0.1:8788`
  (port 8787 static server retired); real replies via `opencode run` (`butler`),
  SSE streaming, real session/interrupt.
- Phase 3.1 DONE: agent picker (butler/executor) + in-GUI amber approval modal
  mirroring `voice.py` (`APPROVAL:` → Deny / Approve & Run → re-dispatch
  `[APPROVED BY USER]...`). Hands reachable ONLY through the gate; default butler.
- Phase 4 DONE: real audio-reactive core from Ghost's OWN TTS mp3s in `voice_tmp`
  (ffmpeg → numpy RMS/10-band → SSE `audio` frames); badge flips to LIVE AUDIO.
  Fixed `_seen_mp3` UnboundLocalError.
- Phase 5 DONE (Wave 1 + Wave 2, 2026-12-09): real telemetry gauges via `psutil`
  (CPU/RAM/disk + GPU via `Get-Counter`) streamed as SSE `telemetry`; voice control
  bus `_voice_ctl\` — GUI can start/stop listen, interrupt, mute, hands-free, set
  volume/rate/sensitivity and reads live voice status + mic level. `voice.py` edits
  additive + backed up (`voice.py.bak-20261209-225533`). Bus carries only
  listening/speech commands — GUI can never kill the ears.
- Bridge must be running (PID 20108 after Phase 5 restart; voice PID 10532) for the
  live GUI. Verified: real telemetry values, all voice cmds land in `status.json`.
- Launcher DONE: `GhostGUI.bat` (+ `tools\ghost_gui_launch.ps1`) opens the GUI as a
  chromeless Edge `--app` window and starts the bridge hidden if down. Verified.
- Voice ↔ GUI: WIRED via the safe `_voice_ctl\` control bus (Phase 5). Still two
  separate processes/sessions; GUI shows voice `Offline` if the daemon is down. Run
  `GhostVoice.bat` for voice separately. Decoupled on purpose (GUI must never kill
  the ears).

## Fix Sequence — ordered by threat

**CRITICAL — Ghost can go deaf and die silently**

1. [~] **Self-destruct guard** — daemon vanished mid-`opencode run` (agent could kill its own ears). **Mitigated 2026-12-08:** voice now calls the **read-only `butler` agent** (bash/edit denied except `obsidian_memory.py recall`), so the voice-spawned agent can no longer run shell/edit → cannot kill the daemon. `voice.py` wired, daemon restarted (PID 3636), pipeline live-tested. Remaining: top-level try/except so a processing error can't drop the daemon. **v3 2026-12-09:** hands restored via a **separate `ghost_executor.py` process** (`executor` agent) — voice can no longer kill its own ears because the hands run in a different process; `voice.py`/executor edits denied in config, self-kill bash commands denied. Top-level try/except present.
2. [x] **Watchdog / auto-restart** — **v3 shipped 2026-12-09:** `tools\ghost_watchdog.vbs` adds **stale-heartbeat kill** (>150s) with a startup grace window so it never kills a fresh daemon mid-warmup, silent relaunch, and executor supervision. Task `GhostVoiceWatchdog` re-enabled; battery start/stop flags cleared. Verified: hung daemon killed → relaunched → fresh heartbeat, no freeze.
3. [ ] **Silent-mic fail-loud** — if no `C920` device enumerated it silently falls back to a mute NDI device → deaf with zero error. Refuse to start / log a loud warning instead.

**HIGH — destructive gates are prompt-level only**

4. [~] **Code-level enforcement** of overwrite / `restore` / `Vault\Memory` writes — **partly done 2026-12-09:** the separate executor enforces a hard `DENY` regex (self-destructive shell) + config permissions (`voice.py`/executor edits denied, `Vault\Memory` ask) + a spoken approval gate before gated actions. Still prompt-level for general overwrites; a file-lock wrapper is not built.

**MEDIUM — memory correctness**

5. [ ] **`learn()` dedupe + real-run test** — hallucinated-JSON fallback can spawn duplicate notes; shrink-check + `restore` are built but never run on a real case. Test both.
6. [ ] **Stress-test file-write & shell destructive gates** under OpenCode — multi-step chained tasks, destructive beyond overwrite/restore.

**MEDIUM — decision**

7. [ ] **Cloud vs local model** — provider data policy unknown; anything read/recalled leaves the box. Decide cloud / local / both.

**LOW — features / hardware / standing**

8. [~] **Voice layer v2 — wake word** + ambient false-positive suppression — **"ghost arise"/"arise"** wake from voice-armed sleep shipped 2026-12-09; cold-start wake still open. **v3.1 2026-12-09:** push-to-talk default kills the ambient/TV junk path; realistic edge-tts neural voice (`en-GB-RyanNeural`, online, System.Speech fallback); visible live transcript (HEARD → OPENCODE → reply).
9. [ ] **Automatic memory wiring** — MCP-server wrapper so `recall`/`learn` fire unprompted. Behaviour is defined in GHOST.md Memory and fires via prompt today; the wrapper is not built.
10. [ ] **Standing jobs** — keep C: above ~10% (11.5% now, creeps back; see `Local Machine.md`); laptop speakers dead (Intel SST driver missing; Bluetooth workaround works).

## Done

- [x] Node.js + npm installed via Chocolatey
- [x] Ollama installed, `qwen2.5-coder:7b` pulled
- [x] `C:\ghost\` folder + vault structure created
- [x] `GHOST.md` boot config written
- [x] `obsidian_memory.py` v3 written
- [x] `Projects\Ghost.md` project tracker written
- [x] Qwen Code + local models tested → rejected for agentic work
- [x] OpenCode + Fledge Alpha Free tested → works
- [x] Auto-load `GHOST.md` on OpenCode startup — loaded via `opencode.json` `"instructions"`, verified 2026-10-08
- [x] Add `--dry-run` flag to `obsidian_memory.py learn` — flag present in `obsidian_memory.py` argparse, verified 2026-10-08