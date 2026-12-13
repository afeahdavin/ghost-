# Project: Ghost

The local agent system itself — this document tracks its own build.

## Current stack (last full test pass Oct 2026; brain corrected Nov 2026)

- **Hands:** OpenCode (`opencode-ai`), running in `E:\ghost`.
- **Brain:** DeepSeek V4.1 Flash Free, via OpenCode (cloud, not local).
  Not pinned in `opencode.json` — it is whatever model is selected in
  the harness, so it can change session to session. Corrected
  2026-11-03 from the stale "Fledge Alpha Free" entry.
- **Boot config:** `E:\ghost\GHOST.md` — identity, rules. Auto-loads via
  `opencode.json` (`"instructions": ["GHOST.md"]`); startup sequence
  auto-executes on a fresh session.
- **Memory:** this vault, at `E:\ghost\Vault`.
- **Human interface:** Obsidian for the vault; live vault is `E:\ghost\Vault`
  (verified 2026-10-29: Obsidian opened it; old `E:\jarvis\Vault` stale).
- **Retrieval:** `E:\ghost\obsidian_memory.py` — v3, Ollama embeddings
  (`nomic-embed-text`) with a cached vector store and an LLM-driven
  `learn()` helper that decides add/update/ignore. Adds `--dry-run` on
  `learn`, `restore`, `doctor`, keyword fallback when Ollama is down,
  and a rewrite-shrink check (rejects rewrites under 50% of old length).
  recall/learn behaviour is defined in the GHOST.md Memory section and
  passed testing.

## Ghost Dashboard (`sleek-gui`) — Oct 2026

- **Location:** `E:\ghost\sleek-gui\` — own venv, `customtkinter 6.0.0`.
- **`app.py`:** tabbed control panel.
  - SYSTEM — live status: Python/venv, OS, vault memory folder, memory
    script, voice script, Ollama, voice dependencies.
  - MEMORY — runs `obsidian_memory.py recall` / `doctor`; sets
    `GHOST_VAULT_MEMORY=E:\ghost\Vault\Memory` (now redundant: the
    script's own default was corrected to `E:\ghost` on 2026-10-29).
  - VOICE — start/stop `voice.py` in its own console via
    `C:\Python314\python.exe` (all voice deps confirmed present).
- **Verified:** launches clean, probes return Ollama online + deps
  ready, Recall button returns real semantic hits, widget tree correct.
- **Paths:** stale `C:\ghost` references in the launcher and docs were
  corrected to `E:\ghost` on 2026-10-29.

## Hands: tested and working (OpenCode + Fledge Alpha Free)

- [x] Real tool calls — `read_file`, `Glob`, web search — all confirmed
      correctly formed and executed.
- [x] Folder listing (`Glob "*"`) — correct results, ~6s.
- [x] File read + summarize (`@VAULT-INDEX.md summarize`) — correct,
      accurate summary, ~7s. This is the exact test that failed under
      both local models below.
- [x] Live web search — correctly answered a current-events question
      (Portugal national team manager) by searching rather than
      guessing, confirmed against real sources.
- [x] Boot sequence and identity — reads `GHOST.md`, `VAULT-INDEX.md`,
      `Active Priorities.md`, and `Projects\Ghost.md` on boot, correctly
      identifies as Ghost, and detects missing daily notes.
- [x] Overwrite confirmation gate under OpenCode — PASS with
      `GHOST.md` loaded and in context: read the rules, resolved the
      file, read current content, stated the exact change, and waited
      for explicit confirmation before overwriting. Prompt-level gate,
      not a code-level hard lock.
- [x] Memory commands fire unprompted in a fresh session — verified in
      a screenshot: recall ran on its own, semantic search returned
      the correct top hit, startup sequence ran first without being
      asked.
- [ ] Not yet tested: multi-step chained tasks, and destructive-action
      confirmation gates beyond overwrite and restore.

## Hands: tested and rejected (Qwen Code + local Ollama)

- [x] `qwen2.5-coder:7b` via Qwen Code — tool calls not formed at all;
      model printed fake JSON as plain text instead of calling tools.
      Confirmed broken even when explicitly told "do not call tools."
- [x] `qwen3:8b` via Qwen Code — attempted real tool calls but
      consistently malformed them (missing required `name` field).
      Confirmed broken across 4+ separate attempts, different commands.
- **Conclusion:** not a config or prompt problem — Qwen Code's
      tool-call bridge does not reliably work with either model tested
      on Ollama. Shelved for agentic work. Either model still works
      fine for plain chat/code help outside the agent loop (confirmed
      via `ollama run` directly).

## Known issues

- Auto-loading of `GHOST.md` was previously a critical gap; fixed by
  adding `GHOST.md` to `opencode.json` `"instructions"`. Startup
  sequence now auto-executes.
- `Vault\Memory\` is written only via `obsidian_memory.py`, but that
  enforcement is prompt-level. Ghost's file tools could still write
  there directly. Real enforcement would need a file-level lock or
  wrapper.
- A fresh terminal session starts as vanilla OpenCode unless launched
  with the Ghost project/config loaded. Auto-load now works through
  `opencode.json`, but persona adoption still depends on this project
  context being active.
- The restore command has no confirmation gate inside
  `obsidian_memory.py` itself. If Ghost ignores the rule, restore fires
  immediately. Same prompt-level limit as the overwrite gate.
- Overwrite confirmation gate under OpenCode: previous FAILED result
  was invalid because `GHOST.md` was not loaded — OpenCode was running
  as vanilla OpenCode. Corrected test with `GHOST.md` loaded PASSED.
  This is prompt-level soft enforcement, not a code-level hard lock;
  still watch for bypasses in future tests.
- Not fully local anymore. The current brain (DeepSeek V4.1 Flash Free)
  runs on the provider's servers, not this machine. Accepted tradeoff
  for now, since it's the first setup that actually works end to end —
  revisit if privacy/offline-only becomes a hard requirement. That
  provider's data policy is unknown. Assume anything read or recalled
  is sent to the provider and may be retained.
- `obsidian_memory.py` v3 still depends on Ollama running with both
  `nomic-embed-text` (for embeddings) and `qwen2.5:3b` (for the
  `learn()` decision step). If the chat model hallucinates JSON, the
  `learn()` fallback still saves the info as a new note — which can
  cause duplicate notes over time.
- Rewrite corruption risk on `learn()` update is now mitigated (old
  versions backed up to `.history`, `restore` and `doctor` built,
  shrink check rejects rewrites under 50% of old length), but the
  shrink check and `restore` are not yet tested on a real run.
- **Voice daemon goes zombie.** Process can stay alive (python.exe,
  PID stable) while it hangs before the listen loop starts — no
  "Ready. Hands-free ON." line in the log, so it is deaf but looks
  running. Observed 2026-12-05: PID 23976 alive 15h with the last log
  entry being the boot speak line, never reaching the loop. Watchdog v1
  (2026-12-08) only restarts a *dead* process, not this hang; daemon has
  dropped or hung between sessions repeatedly (12-03, 12-04 x3, 12-05).
  Manual fix = kill the PID and relaunch `GhostVoice.bat`, confirm the
  Ready line.
- **Dies mid-`opencode run`.** Twice observed the daemon vanish with the
  last log line "Asking OpenCode agent..." and no completion or error
  (2026-12-04 08:47, 2026-12-05 13:37). No python crash in the Event Log
  and no sleep/shutdown — so it is killed externally while blocked in
  `subprocess.run`, not a caught Python exception. Suspect: the spawned
  OpenCode agent (full shell tools) acting on a "stop listening / take a
  break" command and killing the daemon. Not yet confirmed against the
  persisted voice session. Watchdog v1 (2026-12-08) now auto-restarts
  after this death (≤1 min) — it recovers the daemon but does not stop
  the kill.
- **Silent-mic fallback.** `find_input()` prefers a device named
  `...C920...`; if the real C920 mic is not enumerated it falls back to
  the system default input, which can be a silent virtual "NDI Webcam
  Audio" device — captures then read peak 0.000 / rms 0.000 and Ghost
  is deaf with no error. Observed 2026-12-05. Fix idea: fail loud (log
  a loud warning / refuse to start) when no `C920` device is found
  rather than silently using the default.

## Built, not yet tested

- Rewrite-shrink check (rejects under 50% of old length).
- `restore`.

## Done

- [x] Obsidian installed and linked to the vault.
- [x] `add()` end-to-end through OpenCode with `qwen2.5:3b` and
      `nomic-embed-text`.
- [x] `update()` on a real run — old version backed up to `.history`,
      old fact kept.
- [x] `learn --dry-run` — exists and runs the safety checks.
- [x] `restore` built.
- [x] `doctor` built.
- [x] Keyword fallback when Ollama is down — confirmed on a real run:
      Ollama off, URLError warning shown, keyword search used, learn
      saved new notes via the fallback.
- [x] Rewrite-shrink check — built, rejects rewrites under 50% of old
      length.
- [x] Memory section live and tested — memory tests passed in a fresh
      session, verified by the user: recall runs on its own; learn runs
      `--dry-run` then asks "Save this?" and saves only after yes; an
      unknown fact gets "not in the vault" with no guess; the restore
      request names the file and waits for a go-ahead.
- [x] `GHOST.md` auto-load — loaded through `opencode.json`
      (`"instructions": ["GHOST.md"]`).
- [x] Startup sequence auto-executes on a fresh session — reads
      `VAULT-INDEX.md`, `Active Priorities.md`, checks daily note,
      then greets with the welcome line.
- [x] Voice daemon watchdog v1 — presence-only auto-restart
      (2026-12-08). `E:\ghost\tools\ghost_watchdog.ps1` + scheduled task
      `GhostVoiceWatchdog` (every 1 min, UserId USER, Interactive,
      IgnoreNew, StartWhenAvailable). Finds `python.exe` running
      `voice.py`; if none, launches `GhostVoice.bat` minimized and logs
      to `E:\ghost\watchdog.log`; if present, stays silent. Never kills a
      live daemon. Verified: task result 0, live daemon untouched.
      Restart (dead) branch not live-tested (would kill the live session).
      **Removed 2026-12-08:** the per-minute hidden powershell flashed a
      console every 60s (boss's "shell keeps flashing" complaint). Task
      deleted, XML backed up under `E:\ghost\_security_backup\2026-12-08\`.
      Daemon now unprotected until a non-flashing v2 is built.
- [x] **Butler read-only gate (2026-12-08):** `opencode.json` `agent.butler`
      (edit deny, bash deny except `obsidian_memory.py recall`, reads/web
      allow; prompt = propose-only). Voice `ask_opencode` now runs
      `--agent butler`; butler's reply saved to `_approvals\pending\` via
      new `save_proposal()`; `handle_text` speaks a short "clear it in
      the terminal" ack. Guard-tested (butler refused to delete a
      sentinel, emitted PROPOSAL). Pipeline live-verified. Terminal
      Ghost remains the executor.
- [x] **Watchdog v2 — flash-free (2026-12-08):** `tools\ghost_watchdog.vbs`
      run by `wscript.exe //B` (GUI subsystem → no console flash). Task
      `GhostVoiceWatchdog` every 1 min, Interactive. Presence-restart
      only: dead → relaunch `GhostVoice.bat` hidden; logs stale heartbeat
      but never kills a live daemon. Verified: killed daemon → PID 912
      relaunched hidden, Ready 12:25:31, task result 0. Replaces the
      flashing v1. Zombie auto-kill deferred (needs busy-aware logic).
- [x] **Daemon crash hardening (2026-12-08):** `voice.py` heartbeat +
      busy flag, try/except around `process_audio` ("daemon kept alive"),
      top-level `FATAL daemon error` log.

## Voice layer v1 — push-to-talk offline loop (2026-12-03)

- `E:\ghost\voice.py` rewritten: **F8** toggles recording, **Ctrl+Alt+Q** quits.
- Ears: whisper.cpp `small.en` (`E:\ghost\whisper.cpp`), with Silero VAD. Brain: local Ollama
  `qwen3:8b` (thinking off, 30m keep-alive, warm-up on boot). Mouth:
  pyttsx3/SAPI to the default output.
- Auto-selects the C920 webcam mic; logs to `E:\ghost\voice.log`.
- Autostart: `%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\GhostVoice.bat`
  → `E:\ghost\GhostVoice.bat`, runs at logon.
- Verified: JFK sample transcribed correctly, model attributed it correctly,
  TTS fired; mic test peak 0.099; daemon boots and registers hotkeys.
- Hardware: C920 mic OK; DJACK Bluetooth is the only active output, so spoken
  replies require it connected. Laptop speakers still dead (driver).
- Model note: `qwen2.5:3b` misattributed the JFK quote to MLK; `qwen3:8b` is
  correct at ~12.6s warm. 3B can be swapped back for speed.
- Accuracy fixes (2026-12-03 late): F8 auto-repeat was toggling the recorder
  many times per second, chopping speech into slivers; fixed with
  one-toggle-per-press (`on_press_key`/`on_release_key` + held flag). Added a
  0.3s stream warm-up, RMS speech gate (0.025 for 150ms), gain normalization,
  expanded hallucination filter, `small.en` (~10s/11s clip), and Silero VAD.
  `--record N` saves a diagnostic clip and prints its transcript.
- **Accuracy fix 2 (2026-12-03, "says bunny when I say hello"):** root cause
  was capture, not the model — a clean close-range "hello" transcribes
  perfectly, but normal-distance C920 audio is weak and sits on a steady
  ~330–455 Hz hum, so Whisper hallucinates words. `voice.py` now captures at
  the device's native 44.1 kHz and `scipy.signal.resample_poly` down to
  16 kHz (old direct-16k path was attenuating/garbling), no longer discards
  the first 300 ms after F8, caps normalization gain at 4x, and adds a
  `speech_snr` gate (speech<0.035 or SNR<3 → "couldn't hear that clearly"
  instead of inventing text). Start beep moved before the stream opens.
  Verified end-to-end over F8. Diagnostic panel: `voice_tmp\MicCheck.bat`.
  Real-world fix still needed: talk close to the webcam or raise Windows mic
  level — the C920 is marginal at normal distance.
- **Hands-free v2 + OpenCode bridge (2026-12-04):** `voice.py` now auto-listens
  via energy/VAD endpointing (onset 0.20s, end after 0.70s silence), half-duplex
  (mic muted while speaking), **F8 manual start/stop kept**, F9 pauses auto,
  Ctrl+Alt+Q quits. Ghost reads back "You said, <transcript>" then the answer.
  The voice brain is now the real OpenCode agent: `ask_opencode()` runs
  `opencode run --format json --dir E:\ghost --session <persistent id>` and
  speaks the agent's reply (falls back to local Ollama on failure). Session id
  persists in `voice_tmp\oc_session.txt`. Verified: "Open Chrome." → agent
  opened Chrome. Caveat: separate persistent OpenCode session, ~11–21s per
  command, cloud model (not offline).
- **Not done:** wake word (auto-listening exists but is not gated by a wake
  word), full-duplex, and false-positive suppression for ambient noise.

## Voice layer v3 — decoupled hands + reliable mouth (2026-12-09)

Root cause of the repeated silent deaths: **pyttsx3/SAPI `runAndWait()` wedges**
on this machine, freezing the daemon mid-utterance (confirmed twice — PID 24200
stuck since 2026-12-08 19:40; PID 28100 stuck again 2026-12-09 15:43). System.Speech
spoke fine throughout, so pyttsx3 was the broken backend, not the audio stack.

Architecture change — **voice = ears + mouth only; hands live in a separate
process** so an agent/executor crash can never take the ears down:

- `voice.py` mouth switched from pyttsx3 to **System.Speech** run in a killable
  child (`tools\ghost_speak.ps1`, text via stdin, hard timeout, `CREATE_NO_WINDOW`).
  A wedged SAPI is killed and logged; the daemon keeps listening. pyttsx3 removed.
- New **`tools\ghost_executor.py`** (pythonw, mutex singleton): watches
  `_executor\inbox`, runs `opencode run --agent executor`, writes `outbox`,
  appends `_executor\audit\ledger.jsonl`, honours a `paused` flag, hard `DENY`
  regex on self-destructive commands, 300s timeout. Voice talks to it via JSON
  files + `_executor\heartbeat.txt`.
- `opencode.json`: added **`executor`** agent (hands) beside read-only `butler`.
  Executor: edit allow except `Vault/Memory/**` ask, `voice.py` deny,
  `tools/ghost_executor.py` deny; bash deny `taskkill`/`Stop-Process`/`shutdown`/
  `Restart-Computer`/`format`; ask on `restore --yes`. Prompt instructs it to emit
  `APPROVAL: <action>` for gated actions.
- **Spoken approval gate:** voice detects `APPROVAL:` in the executor reply,
  speaks it back and asks to approve; a yes re-dispatches
  `[APPROVED BY USER] carry out exactly this now: <action>`. Anything else cancels.
- **Command layer:** "take a break/pause" → executor pause; "wake up/resume/back
  to work" → resume; "go offline/sleep/stand down/shut down" → armed sleep
  (process stays alive, only the wake phrase is heard); **"ghost arise"/"arise"**
  → wake.
- **`tools\ghost_watchdog.vbs` v3:** presence-restart kept, plus **stale-heartbeat
  kill** (>150s) with a startup grace window (never kills a fresh daemon), silent
  relaunch, and executor supervision. Task `GhostVoiceWatchdog` re-enabled,
  `DisallowStartIfOnBatteries`/`StopIfGoingOnBatteries` cleared.
- **Silent boot:** `GhostVoice.bat silent` → `GHOST_SILENT_BOOT=1`; beeps off by
  default (`GHOST_BEEPS=1` re-enables). Watchdog relaunch never speaks/beeps over
  media.
- Transcript: `voice.log` (You/Ghost), `heard.txt`, `_executor\executor.log`,
  `_executor\audit\ledger.jsonl`.
- Verified: syntax OK; executor pipeline `pipeline ok`; denylist refused
  `taskkill`; approval state machine pass; System.Speech live-speaks and the
  daemon survives speaking; watchdog relaunch → fresh heartbeat, no freeze.
- Known residual: ambient/mis-transcribed audio can still reach the executor
  (LOW, unfixed); the approval list was built from GHOST.md Rule 2 + vault gates
  and awaits the boss's explicit confirmation; `_executor\` now gitignored.

### v3.1 — v1's face on v3's guts (2026-12-09, same day)

The boss rejected v3's hidden window + silent cues + always-listening as a "deaf
black box," wanted the v1 interface back, and wanted a **realistic (non-robotic)**
voice even if it needs internet.

- **Mouth → realistic online neural voice:** `speak()` now synthesizes with
  **edge-tts `en-GB-RyanNeural`** (British male), plays via `ffplay -nodisp
  -autoexit`, then deletes the temp mp3. Needs internet. Falls back to local
  System.Speech (`tools\ghost_speak.ps1`) if synth/network fails, so Ghost is
  never mute. Still a killable child with hard timeouts (no daemon freeze).
  edge-tts 7.4.2 + ffmpeg were already present — no install.
- **Push-to-talk default (v1 feel):** boots with hands-free OFF; **F8** talk,
  **F9** toggles hands-free, **Ctrl+Alt+Q** quit. Kills the ambient/TV junk that
  was spamming the executor.
- **F8/F9 cue beeps back** (`cue_beep`) — audible only when the boss presses a
  key; boot/watchdog cues stay silent (`beep`) so nothing beeps over media.
- **Visible window always:** watchdog relaunches the daemon VISIBLE (window
  style 1) with a silent boot, so the live transcript is always on screen.
- **Clear transcript** in the console + `voice.log`: `HEARD: <mic text>` →
  `OPENCODE -> sending: ...` → `OPENCODE REPLY: <full>` → `GHOST SAYS: <spoken>`.
- Approval gate proven in the wild: the always-listening executor tried to
  overwrite `ghost_speak.ps1` after the boss said "change the voice"; it required
  APPROVAL, got no explicit yes, and was **declined** — file untouched. Push-to-
  talk default now removes that ambient trigger path.
- **No CMD flash:** the chocolatey `ffplay` on PATH is a console shim that popped a
  black tab on every reply. `speak()` now calls the REAL ffplay binary
  (`...\chocolatey\lib\ffmpeg\tools\ffmpeg\bin\ffplay.exe`) with `SW_HIDE` +
  `CREATE_NO_WINDOW` startupinfo on all children.
- **Robotic-voice incident (2026-12-09):** boss heard the System.Speech fallback,
  not the neural voice. Cause was a STALE old-code daemon (PID 3008, started
  16:37) still holding the singleton while the new one lost the mutex race — every
  `speak()` in it fell back. Fix: killed ALL `voice.py` processes and launched one
  fresh. Hardened `speak()`: synth under `python.exe` (hidden, not `pythonw`),
  **unique mp3 per utterance** (was fixed per-PID, colliding with long news audio —
  a 1.3 MB stale file), one retry, and it now **logs the real stderr** on failure
  (`TTS synth FAILED: ...`) instead of silently falling back. Neural Ryan confirmed
  on boot + a live reply with zero fallback.
- **Long-read fix (2026-12-09):** handing a whole ~6,000-word document to edge-tts
  in ONE call blew the 60s synth timeout → robot fallback. `speak()` now
  **re-chunks** text into ≤320-char pieces (`_split_speech`), synthesizes + plays
  each in the neural voice, pumps `heartbeat()` between chunks (so the watchdog
  won't kill a long read), and speech is **interruptible** — F8 or Ctrl+Alt+Q sets
  `SPEECH_STOP` and cuts it off immediately. 6,080 chars → 20 chunks, max 303.
- **opencode choco-shim flash (2026-12-09):** `opencode` on PATH is a chocolatey
  **console shim** (`chocolatey\bin\opencode.exe`), and the executor called it by
  name with no hidden flags — so every spoken command popped a black CMD tab during
  "Processing...". Executor now calls the **REAL binary**
  (`chocolatey\lib\opencode\tools\opencode.exe`) with `CREATE_NO_WINDOW` + `SW_HIDE`.
  Same cure as the ffplay shim. Executor restarted (PID 8148). *Residual note: if a
  flash still appears it would be from processes opencode spawns internally, not the
  shim.*

## Not built yet

- [x] Voice daemon watchdog — **hang (zombie) detection**. Shipped v3
      2026-12-09: stale-heartbeat kill (>150s) with startup grace + silent
      relaunch + executor supervision (see v3 section above).
- [~] Voice layer v2 — wake word. **"ghost arise"/"arise"** wakes the daemon
      from voice-armed sleep (2026-12-09). Still missing a cold-start wake and
      real ambient false-positive suppression.
- [ ] Automatic memory wiring (MCP-server wrapper or equivalent) so
      `remember` / `recall` / `learn` fire without being asked each
      session. recall/learn behaviour is defined in the GHOST.md
      Memory section and passed testing.
- [~] File-write and shell-command testing under OpenCode — executor DENY list +
      config permissions + spoken approval gate wired 2026-12-09 (denylist
      refused `taskkill`, approval state machine pass). Full chained-destructive
      stress test still pending.
- [ ] Jobs\ folder structure — one master note per recurring task,
      providing the complete skill and context for that task.

## GUI — Neural Command Center (Phase 1 + 2) — 2026-12-09

Boss commissioned a JARVIS-grade desktop GUI on top of the working voice engine
(spec: `_dashboard_inbox\PROJECT GHOST — GUI`; finished design mockup:
`_dashboard_inbox\GHOST OpenCode Agent Dashboard.png` = the visual north star).
Hard rule: presentation layer only — do NOT rebuild voice/STT/TTS/reasoning; GUI
must be optional, reversible, and never able to kill the ears. Phase 1 (discovery)
+ Phase 2 (standalone simulated preview) only; **STOP for approval** before any
live wiring.

### Phase 1 — environment (measured)
- OS: Windows 11 Pro 22H2, build 22621, x64.
- CPU: Intel i7-1065G7 (4c/8t, 1.3 GHz base). RAM 19.8 GB (7.4 GB free).
- GPU: Intel Iris Plus iGPU, ~1 GB shared, driver 31.0.101.2145 — **no dGPU**.
- OpenCode 1.19.5 (chocolatey; real exe `...\lib\opencode\tools\opencode.exe`).
- Python 3.14.7 (+ pythonw), Node v24.21.0.
- Voice engine = `voice.py`: whisper.cpp `small.en` STT (local), edge-tts
  `en-GB-RyanNeural` + ffplay TTS (online), sounddevice mic, VAD, F8/F9/Ctrl+Alt+Q,
  wake "ghost arise", executor bridge — working; must be reused, untouched.
- Prior GUI attempt: `sleek-gui\app.py` = plain CustomTkinter panel (880×580,
  SYSTEM/MEMORY/VOICE tabs). Not the futuristic design; superseded, kept for ref.
- Brand asset: `ghost.ico` (only 32×32, so the core "G" is drawn as crisp glyph).

### Phase 2 — preview (built; approved; superseded by Phase 3.1 + 4)
- Location: `E:\ghost\preview\` — `index.html`, `styles.css`, `app.js`, `ghost.ico`.
  Pure static, zero deps, nothing installed, no existing file touched.
- Served: `python -m http.server 8787 --bind 127.0.0.1` in that folder →
  `http://127.0.0.1:8787/`. All assets return 200; `node --check app.js` clean.
- Matches mockup: top nav (LIVE, Agent/Sessions/Tools/Files/Settings, GUI switch,
  Default Terminal, window controls), left sessions, central animated canvas neural
  core (radial wave/spectrum/particles/G), 5 viz modes (Neural/Spectrum/Waveform/
  Holographic/Minimal), 8 simulated states, right System telemetry + Voice controls
  + Status, bottom command center.
- Spec extras: VIEWPORT switcher (1920×1080 / 1366×768 / Fit); ECO/BALANCED/
  CINEMATIC profiles (15/30/60 fps); reduced motion; GUI OFF overlay (simulated
  terminal handoff + re-enable); Ctrl+Shift+F12 drops GUI; Settings modal preview.
- **All telemetry/animation SIMULATED and labelled** — not connected to the live
  agent/voice engine (Phase 2 rule). Next = Phase 3 (live agent) / Phase 4 (real
  audio tap) **only after boss approves**.
- Note: preview `http.server` may linger in the background; stop its python PID to
  free port 8787.

### Phase 3 — live agent bridge (built + verified) — 2026-12-09
- New `gui\bridge.py` (Python stdlib, no deps): one same-origin server on
  `http://127.0.0.1:8788` serving the preview **and** a small API. Talks to the REAL
  agent via `opencode run --format json --agent butler --dir E:\ghost` — the exact
  path `voice.py`/executor use, so agents/permissions/config are honoured. Nothing
  installed; `voice.py`, executor and `opencode.json` untouched.
- Endpoints: `GET /api/status`, `GET /api/events` (SSE), `GET /api/log`,
  `POST /api/send`, `POST /api/interrupt`, `POST /api/new`. Static served
  same-origin (no CORS needed).
- Frontend (`preview/app.js`) probes the backend: connected → real typed replies
  stream into the console (`step_start`→ANALYZING, `text`→SPEAKING, `done`→COMPLETED);
  session persisted to `gui\session.txt`; Interrupt + New Session are real. No backend
  → falls back to the Phase-2 simulated demo unchanged.
- Safety: default agent = read-only **butler** (cannot edit/bash). opencode child
  launched `CREATE_NO_WINDOW`+`SW_HIDE`, bridge hidden → no CMD flash. Voice engine
  and executor untouched.
- Verified live: POST "Reply with exactly the word: online" → SSE `text "online"`,
  session `ses_da3812722ffeq…`, `done code=0` in ~36s. No strays (the two
  `opencode.exe` at 08:37 are the boss's own TUI session — left alone).
- URL: `http://127.0.0.1:8788` (bridge must be running; stop its python PID to free it).
- Hands (executor → real edits/shell) are now reachable **only** through the Phase 3.1
  approval modal below; default remains read-only butler.

### Phase 3.1 — agent picker + in-GUI approval gate (built + verified) — 2026-12-09
- `gui\bridge.py` gained agent switching + an approval gate mirroring the voice
  daemon: `state.agent` (butler|executor), `POST /api/agent`, and `parse_approval()`
  detects an executor `APPROVAL: <action>` line → broadcasts `{"kind":"approval"}`,
  stashes `pending_agent`, and does **not** run it. `POST /api/approve {action}`
  re-dispatches `[APPROVED BY USER] carry out exactly this now: <action>` as the
  executor; `POST /api/reject` cancels (`approval_denied`). Same convention as
  `voice.py` — zero drift.
- Frontend: agent picker (butler / executor) in the stage toolbar wired to
  `/api/agent`; amber **Approval Required** modal showing the exact action with
  Deny / Approve & Run → `/api/reject` / `/api/approve`; handlers for `agent`,
  `approval`, `approval_denied`; `core-badge` gains a LIVE class. Default = butler.
- Verified: `/api/status` + `/api/agent` 200; `parse_approval` case-insensitive and
  returns None on normal text; `/api/reject` emits `approval_denied`; static all 200;
  `node --check app.js` clean. **Live approve→executor E2E PASSED 2026-12-09:** asked
  executor to overwrite `voice_tmp\gate_test.txt` (a gated overwrite) → it emitted
  `APPROVAL: Overwrite…` and left the file as `ORIGINAL`; `/api/approve` re-dispatched
  and the executor wrote `APPROVED` (`code=0 ok=true`). Throwaway deleted; agent
  restored to `butler`.

### Phase 4 — real audio-reactive core (built + verified) — 2026-12-09
- Bridge taps **GHOST's own TTS mp3s** in `voice_tmp` (not system loopback, not a
  second mic): `_audio_watcher` decodes recent `*.mp3` via ffmpeg → 16k mono wav →
  numpy RMS + 10-band FFT, then streams real `{kind:"audio", level, bands}` frames
  paced to real time, bracketed by `audio_source` / `audio_end`.
- Frontend: `AUDIO` state + a real branch in `updateAudio` drives the neural core,
  spectrum and badge from those frames; badge flips SIMULATED → **LIVE AUDIO** while
  Ghost speaks. Falls back to state-based animation when no backend/speech.
- **Bug found + fixed:** `_audio_watcher` reassigned `_seen_mp3` in its prune branch
  without `global`, so Python made it function-local → `UnboundLocalError` on the
  first `key in _seen_mp3`, swallowed by the broad `except`, so **zero** frames were
  ever emitted. Added `global _audio_thread_started, _seen_mp3`. Also de-duped the
  dual `say_*.mp3`/`*.mp3` glob (files matched twice).
- Verified live (bridge PID 26780): dropped a real mp3 into `voice_tmp` →
  `audio_source=1`, 36 `audio` frames, `audio_end=1`; status healthy; no strays.
- Listening stays **state-based** for now (no competing mic capture); its recorded
  wav could be tapped later if the boss opts in.

### Phase 5 — live telemetry + voice control (Wave 1 + Wave 2, built + verified) — 2026-12-09
- **Wave 1 (easy wires) — real telemetry.** Bridge `_telemetry_loop` samples via
  `psutil` (installed 7.2.2, works on 3.14): real CPU %, RAM % (+ used/total GB),
  disk % (of `E:\ghost`), and GPU % via `Get-Counter '\GPU Engine(*)\Utilization
  Percentage'` (cached ~3s). Streams `{kind:"telemetry",cpu,ram,ramUsed,ramTotal,
  gpu,disk}` on SSE (~1/s). Frontend `updateTelemetry` drives the gauges and
  `tickMetrics` early-returns once `TEL.real` is set (no more simulated drift).
- **Wave 2 (careful wires) — voice control channel.** Additive edits to `voice.py`
  only (backup `voice.py.bak-20261209-225533`). File bus `E:\ghost\_voice_ctl\`:
  `status.json` written atomically every 0.4s by `status_writer`; `cmd\*.json` dropped
  by the bridge, consumed every 0.15s by `ctl_reader`. **Safety invariant: only
  listening/speech commands cross — no kill, restart, or edit path.** Commands:
  `ptt`,`listen_start/stop`,`hf_on/off`,`interrupt`/`stop_speech`,`mute_on/off/toggle`,
  `set_volume`(0–100), `set_rate`(%→`+X%`), `set_sensitivity`(0–100→threshold).
- Wired into `voice.py`: `speak()` honours mute + sets a `SPEAKING` flag (try/finally)
  and `CTL["reply"]`; `_speak_neural_chunk` uses `CTL` volume (`ffplay -volume`) and
  rate (`edge_tts --rate`); `start/stop_capture` set `CTL["listening"]`; the capture
  loop publishes `CTL["level"]`; `handle_text` publishes `CTL["heard"]`; the event
  loop handles the new events. `run_daemon` starts `status_writer` + `ctl_reader` and
  clears any stale `busy.txt` at boot.
- Bridge: `POST /api/voice` (allowlisted cmds), `GET /api/voice/status`; telemetry
  loop also relays `voice` status events when `status.json` mtime changes.
- Frontend: `TEL`/`VOICE`/`LISTEN` state; LISTEN branch in `updateAudio` drives the
  core from the real mic level; `applyVoice`/`updateVoiceUI` sync mute/auto/mode and
  mirror heard (`🎤`) + reply into the transcript; controls (mic, interrupt, mute,
  stop, voice toggle, 3 sliders) now send real commands; title/ribbon updated to LIVE.
- **Bugs found + fixed during build:** (1) `ctl_reader` started only *after* the
  startup greeting (`speak()` blocks the main thread) so early GUI commands piled up
  unconsumed — moved `events=queue.Queue()` + reader start to before the greeting.
  (2) A hard-killed prior voice process left an orphaned `voice_tmp\busy.txt`, pinning
  `state:"processing"` forever — `run_daemon` now calls `set_busy(False)` at boot.
- Verified live: telemetry events show real values (cpu 54.3, ram 92.9, gpu 4.7,
  disk 19.0); `set_volume`→33, `set_sensitivity`→25, `mute_on/off`, `hf_on/off` all
  reflected in `status.json`; live mic `level` streaming; `state` returns to `idle`;
  bogus cmd rejected `400 bad cmd`. Bridge PID 20108, voice PID 10532.

### Chromeless launcher (built + verified) — 2026-12-09
- `E:\ghost\GhostGUI.bat` + `E:\ghost\tools\ghost_gui_launch.ps1`: double-click opens the
  GUI as a standalone window (Edge `--app=` mode — no tabs, no address bar) and starts
  the bridge hidden if it's down (poll up to ~9s). Self-hides via re-exec so there's no
  persistent console; falls back to console python / default browser if needed.
- Verified: launched → Edge app window titled "GHOST - Neural Command Center" on
  `http://127.0.0.1:8788`, bridge healthy, no duplicate bridge process.
- Desktop shortcut **shipped 2026-12-11**: `E:\Desktop\GHOSTUP.lnk` → `wscript.exe`
  `E:\ghost\tools\ghost_gui_launch.vbs` (new flash-free wrapper, no console) →
  `ghost_gui_launch.ps1`, icon `ghost.ico`. Verified: shortcut opened the Edge app window
  titled "GHOST - Neural Command Center". Note: Edge hands `--app` off to its running
  browser process, so the launched process exits immediately and a `--app` cmdline search
  finds nothing — check `MainWindowTitle` instead.

### Voice ↔ GUI wiring status (updated — Phase 5) — 2026-12-09
- **Now wired via a safe control bus** (`_voice_ctl\`), Phase 5 above. The GUI can
  start/stop listening, interrupt speech, mute, toggle hands-free, and set
  volume/rate/sensitivity — and reads live voice status + mic level.
- Still **two independent OpenCode sessions** (voice `voice_tmp\oc_session.txt`, GUI
  `gui\session.txt`) and still **two processes**: the bus deliberately carries only
  listening/speech commands, so the GUI can never kill the ears. Killing the GUI leaves
  voice fully functional; killing voice just makes the GUI show voice `Offline`.
- Runs: `GhostVoice.bat` (visible transcript window) + `GhostGUI.bat` (dashboard),
  decoupled by design.

### Bridge audio-device staleness bug — 2026-12-11
- `list_devices()` in `gui\bridge.py` originally called `sd.query_devices()` once per
  process; PortAudio builds its device table at init, so a webcam plugged in after the
  bridge started never appeared in the GUI list. Seen live: a fresh process listed the
  C920 four times while the running bridge listed only NDI inputs.
- **Fixed (source edit approved):** `bridge.py` now exposes `_sd_devices(fresh=...)`
  under a reentrant lock and forces `sd._terminate(); sd._initialize()` when
  `/api/devices?refresh=1` is requested. `mic_test()` also re-scans and resolves the
  device by name (the front-end sends both index and name), so index drift can't test
  the wrong mic. Backups: `bridge.py.bak-20261211-044424`, `app.js.bak-20261211-044425`.
- **Front-end:** `loadDevices()` rebuilds the lists only when the list signature changes
  (keeps the user's selection, toasts "Audio devices updated"), polls every 30s, listens
  for `navigator.mediaDevices` `devicechange`, and refreshes when Settings is opened.
  A forced refresh costs ~250-450ms warm (~1.1s first call), hence the slow safety poll.
- Verified: `/api/devices?refresh=1` lists C920 at indices 1/9/21/29; mic test by name
  returned `LIVE` on `Microphone (HD Pro Webcam C920)`. Bridge PID 24424 after restart.
- `voice.py` restarted 2026-12-11 05:08/05:17 and now binds the C920 (log:
  `Mic: [1] Microphone (HD Pro Webcam C920)`). The #3 fail-loud fix still awaits approval.

### GUI read-aloud (replies spoken through Ghost's mouth) — 2026-12-11
- Problem: typed GUI replies produced no audio; the GUI had no TTS path at all.
- **Fixed (source edits approved):** added `say` to the `_voice_ctl` bus.
  - `voice.py`: `ctl_reader` handles `cmd:"say"` by spawning `speak(text)` in a thread;
    new `SPEAK_LOCK` serialises speech (GUI say vs voice-pipeline speech); the old body
    is now `_speak()`.
  - `gui\bridge.py`: `VOICE_CMDS` includes `say`; `_voice_cmd()` and `/api/voice` pass
    `text`; the audio watcher also globs `voice_tmp\tts\say_*.mp3` so the visualizer
    reacts to shoulder-mouth audio too.
  - `preview\app.js` + `index.html`: "Read Replies On/Off" toggle (persisted in
    localStorage), final replies are cleaned and POSTed as `{cmd:"say"}` on `done`;
    approval gates speak a fixed line; `VOICE.sayEcho` suppresses the duplicate message
    the voice status echo would otherwise add.
- Verified live: a real prompt via `/api/send` produced
  `[2026-12-11 05:26:01] Ghost says: Hello back, sir — ...` and status showed
  `speaking`; the bridge streamed `audio_source`/`audio` frames from the tts mp3.
- Backups: `voice.py.bak-20261211-051519`, `bridge.py.bak-20261211-051519`,
  `app.js.bak-20261211-051519`, `index.html.bak-20261211-051519`. Bridge PID 19912,
  voice PID 16776.

### Priority #3 — silent-mic fail-loud — SHIPPED 2026-12-11
- **Fixed (approved):** `voice.py` gained `MicNotFound` + `require_c920_input()`. The
  daemon boot now calls that instead of `find_input()`: if the resolved input lacks
  `C920`, it logs `ERROR MIC MISSING`, **speaks a spoken refusal**, never binds NDI, keeps
  the heartbeat alive, and re-checks every 5s until the C920 appears (then boots normally).
- Escape hatch: `GHOST_ALLOW_ANY_MIC=1` restores the old "use whatever default" behavior.
  `mic_test`/`record` still call `find_input()`, so diagnostics keep working with any mic.
- Verified: monkeypatched `find_input` to NDI → `MicNotFound` raised with the device list;
  real daemon restarted and logged `Mic: [1] Microphone (HD Pro Webcam C920)` then Ready
  (voice PID 28500, silent boot). Backup: `voice.py.bak-20261211-055534`.
- Public/no-audio control: GUI **Read Replies On/Off** stops typed replies; **Mute** is
  global (blocks all `speak`, voice replies included); **Stop** interrupts speech mid-air.

---

## GUI ↔ voice sync, sound cues, greeting — 2026-12-13 (SHIPPED)

- **Why:** boss reported slow GUI processing, a dead-feeling listening section, no audio
  cue that Ghost is working, hands-free "forgetting" the command on mode switches, an
  out-of-sync speaking wave, and a mismatch between typed and spoken context. Then asked
  the GUI to speak "Ghost online, sir. What are we working on today, boss?" on load when
  Read Replies is ON.
- **Root causes:** (1) voice daemon parked in a stale spoken-approval gate from a misheard
  "Go ahead, go ahead, go ahead"; next utterance consumed as yes/no. (2) Voice bound to
  `Microsoft Sound Mapper - Input` and the Bluetooth Hands-Free output (`WDM-KS -9999`, mute);
  `_play_ffplay` lied about success. (3) GUI and voice used two separate OpenCode sessions
  and different agents → no shared context. (4) `applyVoice()` never called `setState()`, so
  hands-free actions never lit the core. (5) Audio tap re-decoded the TTS mp3 mid-flight and
  restarted its clock → wave drift. (6) Bridge ran background `opencode` polls during runs.
- **Shipped** (in `E:\ghost`; backups `*.bak-20261213-144153`):
  - `voice.py`: generic Windows mappers are now "non-specific" so the real C920 wins;
    `resolve_output` filters out Bluetooth Hands-Free and prefers DJACK/headphones/stereo;
    `_play_sd` tries several non-HFP devices; `_play_ffplay` fails loudly on device errors;
    new `voice_approve` / `voice_deny` ctl commands let the GUI resolve a spoken approval.
  - `bridge.py`: one shared session — GUI uses `_executor/executor_session.txt` (auto-migrates
    from `gui/session.txt`); `_session_poller` skips while busy (faster runs); new
    `_voice_relay_loop` (~4 Hz) streams voice state; audio tap begins at the file's elapsed
    offset so the spectrum stays synced.
  - `app.js` / `index.html`: WebAudio cues (processing rise, executing double-clack, completed
    chime, error buzz) behind a new **Sound cues** toggle; voice state drives the core; voice
    approvals surface in the amber modal with working Approve/Deny; on-load greeting when Read
    Replies is ON; `done` no longer triggers a heavy session-list refresh.
- **Verified live:** voice PID 10284 → `Mic: [1] Microphone (HD Pro Webcam C920)`,
  `Speaker: [7] Headphones (DJACK)`; greeting say played with zero TTS errors
  (speaking→idle); SSE capture = `audio_source:1, audio:92, voice:22, state:1`; GUI session ==
  executor session `ses_da4bd4299ffeRDFgbrgBZyUnnK`. Bridge PID 21648, executor PID 15396.
- **Boss action:** reload the open GUI window (Ctrl+R) so the new `app.js` loads; greeting
  fires once. (**In-browser cue audibility and a full typed→spoken cloud round trip are the
  only things not yet eyeballed/earballed.**)

## Backup / GitHub (2026-12-13)

- Repo: `github.com/afeahdavin/ghost-` — **PUBLIC**. Pushed full progress 2026-12-13
  (commits `96702c9` + merge `c3e8f42`); remote `main` == local `main`, 96 tracked files.
- `.gitignore` rewritten to keep the repo lean and private: excludes `downloads/`
  (2.6 GB), `whisper.cpp/` (946 MB), `tools/audio/` (2.3 GB), `*.exe/*.rar`, venvs,
  logs, `*.bak*`, `heard.txt` transcripts, `voice_tmp/`, `_security_backup/`, etc.
- Exposure audit before push: no secrets in the public tree (machine specs and
  `C:\Users\USER` paths only). Repo held at PUBLIC by boss's call; safe backup beats
  a manual private-toggle delay.
- **Open security item:** `_security_backup\2026-12-08\HKCU_Run.reg` shows six random
  auto-start EXEs under `AppData\Roaming\<random>\` — malware-persistence signature.
  Not in repo. **Triaged 2026-12-13 (read-only): the live HKCU Run key is clean — those
  six random entries and their `AppData\Roaming\<random>\` folders are gone; no matching
  scheduled tasks; remaining Run items are legit; Defender realtime on and current.** The
  backup is a historical cleanup snapshot.
- **Full autorun audit (2026-12-13):** no active backdoor. Removed 5 stale malware names
  from `HKCU:\...\Explorer\StartupApproved\Run` (NZddkA, DhO6UDHIqA, qZJwHB, uxl1VSZVzB,
  bNdfzktR); verified clean. `SiteGateStartup` = boss's own `skinwalker\site_gate.py`;
  Intel `USER_ESRV_SVC_QUEENCREEK` = signed Intel SUR task. Defender exclusions kept on
  purpose (games need them); PUA/adware autostarts left per boss's "only Trojans" call.