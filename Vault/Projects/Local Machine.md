# Local Machine

This box. Disk hygiene, what lives where, and the recurring job of keeping C: breathing.

## Hardware / volumes (verified 2026-11-03)

- **C:** 118.49 GB — OS + everything default. **This is the cramped one.**
- **E:** 931.51 GB (CT1000MX500SSD1, 1 TB) — 812 GB free, the place to put things.
- No D:. A stale `\DosDevices\D:` mapping in `HKLM\SYSTEM\MountedDevices` is a leftover from a dead volume (see `01 - Daily Notes\10 - October 2026\2026-10-31.md`).
- Session runs as `GHOST-PROTOCOL-\USER`, **not elevated** — any `TrustedInstaller`-owned path will refuse to delete without an admin shell.

## Standing job: keep C: above ~10% free

C: hit **0.47 GB free (0.4%)** on 2026-11-03 — genuinely into failed-write territory. Cleanup on 2026-11-03 took it to **13.22 GB (11.2%)**.

**Refilled by 2026-12-07** — down to **2.42 GB free (~2%)** again. Two elevated cleanup passes (caches, Delivery Optimization, Temp, Recycle Bin, browser caches, leftover installers, `DISM /StartComponentCleanup`) only got it to **4.25 GB (3.6%)**. Caches are exhausted; `vssadmin` shows **no shadow copies**. Remaining weight is real: 3 Windows SDK versions + `Windows Kits` (~10 GB dev tooling), Visual Studio ~10.7 GB, WindowsApps 11.6 GB, Ollama 3.37 GB, Package Cache 3.29 GB, Office source cache 2.41 GB.

**Fixed 2026-12-07 by moving to E: (no deletion).** Relocated via directory junctions: `AppData\Local\CapCut`, `app.concat.editor`, `.insightface`, `Discord`, `proton_mail`, and the **Ollama program** → `E:\Apps\Ollama`; plus media `Desktop\YITBE` + `Movies` → `E:\Media`. Freed **9.34 GB**; C: now **13.61 GB free (11.5%)**, back above target. Verified: all junctions resolve, `ollama` 0.40.21 serving all 4 models, memory recall works. Move script + log: `E:\ghost\tools\run_move_to_e.ps1`, `move_result.txt`.

## Ollama models relocated (2026-11-03, permanent)

- Models now live at **`E:\ollama\models`** (11.28 GB, 26 files).
- Persisted as a **user** environment variable: `OLLAMA_MODELS = E:\ollama\models`. Set via `[Environment]::SetEnvironmentVariable(... ,'User')` — survives reboot. It is NOT set system-wide, so services running as other accounts won't see it.
- Verified after the move: `ollama list` shows all four models (`qwen2.5:3b`, `nomic-embed-text:latest`, `qwen2.5-coder:7b`, `qwen3:8b`).
- Old `C:\Users\USER\.ollama\models` deleted only after a byte-for-byte copy comparison (26/26 files, 12,112,708,605 bytes each side, delta 0).
- **If Ollama ever appears to have lost its models, check `OLLAMA_MODELS` first before re-pulling.**
- **Program relocated 2026-12-07:** `AppData\Local\Programs\Ollama` (3.37 GB) moved to `E:\Apps\Ollama` with a junction back at the original path. `ollama` 0.40.21 verified serving all 4 models after restart. Note: an Ollama self-update may try to reinstall to the original C: path — if it does, the junction should still catch it, but re-verify `ollama list` after any update.

## Purged 2026-11-03 (freed 1.46 GB)

| Target | Freed |
| --- | --- |
| `%LOCALAPPDATA%\npm-cache` | 1,117 MB |
| `%LOCALAPPDATA%\pip\Cache` | 187 MB |
| `%LOCALAPPDATA%\Temp` | 145 MB |
| `%LOCALAPPDATA%\CrashDumps` | 132 MB |
| `%LOCALAPPDATA%\Microsoft\Edge\User Data\Default\Cache` | 49 MB |
| `C:\Windows\Temp` | 4 MB |

## Blocked — needs an elevated shell

- `C:\Windows\SoftwareDistribution\Download` — **2,569 MB**, refused deletion as non-elevated. WU services (`wuauserv`, `bits`, `dosvc`) were stopped and restarted around the attempt; nothing was removed.
- `C:\$WINDOWS.~BT` — **207 MB**, refused. Windows upgrade leftovers, `TrustedInstaller`-owned.

## Post-cleanup health check (2026-11-03, after the rescue)

Verified working, not assumed: node v24.21.0 · npm 11.19.0 · Python 3.14.7 · pip 26.3 · Ollama serving all 4 models · `wuauserv` starts on demand · both SSDs `Healthy / OK` · 0 error-level events during the cleanup window.

**Pre-existing issue, worth remembering:** the boot at 11:59 on 2026-11-03 logged `volmgr` — "crash dump initialization failed / could not successfully load the crash dump driver" — plus `VBoxNetLwf` internal driver errors. These fired **before** the cleanup, at boot, when C: had ~0.4% free. Most likely a no-space symptom, not damage. **Still unconfirmed:** check whether those `volmgr` errors recur at the next reboot with 13 GB free. If they do, the dump config itself is broken (pagefile/dump settings), not the disk.

## Audio (checked 2026-11-28) — laptop speakers broken, no driver

- **No working speakers.** Zero render endpoints in state "active" (`MMDevices\Audio\Render` — all entries are 4 = not present, 8 = unplugged, or 0x20000004 = not present).
- Root cause: **`Intel High Definition DSP` has error code 28 — driver not installed.** Device ID `INTELAUDIO\DSP_CTLR_DEV_34C8&VEN_8086&DEV_0222&SUBSYS_384017AA&REV_0030` (Lenovo, Intel SST on Ice Lake-era `DEV_34C8`). The Intel SST controller itself (`PCI\VEN_8086&DEV_34C8`) is present and OK, but with no codec/DSP driver there is no speaker endpoint.
- Stale-but-listed endpoints (all not present): `Speakers (Realtek(R) Audio)`, `Speakers (2- Realtek(R) Audio)`, `Headphones (Realtek(R) Audio)`, `Digital Audio (HDMI)`, `HDTV (Intel Display Audio)`.
- Bluetooth audio devices are paired but **unplugged/not connected**: E50, DJACK, WS_1660, TECNO SPARK 5 Pro, ATOV, Shortterm.
- Only live audio devices right now: NDI Webcam Audio (capture, 4 webcams).
- **Fix path:** install the Lenovo Intel Smart Sound / Realtek audio driver for this model (Lenovo support, by machine type), then reboot. Not yet attempted — needs boss's go-ahead since it's a driver install.- **Lenovo System Update tried 2026-11-28 (01:06):** ran `tvsu.exe /CM -search A -action LIST`; engine executed a pending scheduler task (`-search R -action INSTALL`) and finished with **0 applicable updates** (nothing installed). The live catalog `82C5_Win11.xml` from `download.lenovo.com/catalog/` contains **only 1 package: `mcafeehotfix714_2_.xml`**. **System Update carries no audio driver for this machine — dead end.** Next candidates: direct Lenovo support driver page for 82C5 (pcsupport.lenovo.com returned 403 to plain fetch; needs browser) or Intel SST driver from Intel.
- Also noted 2026-11-28: the 00:35 System Update run failed with DNS "remote name could not be resolved: download.lenovo.com"; at 01:05 DNS and HTTPS to download.lenovo.com worked, so that was transient.

## whisper.cpp build (2026-12-03)

- Built at `E:\ghost\whisper.cpp` (commit `19788774`, v1.9.6-dev) using the **VS2019 Build Tools already on the box** — bundled CMake 3.20 + MSBuild, MSVC 14.29. No new system installs.
- Model `ggml-base.en.bin` (147.37 MB) in `models\`; Release binary at `E:\ghost\whisper.cpp\build\bin\Release\whisper-cli.exe`.
- Test transcription on `samples/jfk.wav` (11.0 s) correct: "And so my fellow Americans, ask not what your country can do for you, ask what you can do for your country."
- CPU-only (no GPU found), AVX512 path, total 3.52 s for the 11 s clip.
- Build gotcha: `cmake --build build -j --config Release` builds **Debug**; use `--config Release -j 8`.
- One-click launcher: `Transcribe.bat` in the repo root — drag an audio file onto it, or double-click for a file picker. Writes `<name>.txt` beside the audio.

## Voice loop v1 (2026-12-03)

- `E:\ghost\voice.py` (offline): F8 push-to-talk, whisper.cpp `base.en` ears, Ollama `qwen3:8b` brain, pyttsx3 TTS. Ctrl+Alt+Q quits. Logs to `E:\ghost\voice.log`.
- Autostarts at logon via `Startup\GhostVoice.bat` → `E:\ghost\GhostVoice.bat`.
- Input is the C920 webcam mic (working); output is the active endpoint (DJACK Bluetooth). Laptop speakers and onboard mic still dead pending the Intel SST/Realtek driver.

## VirtualBox (2026-12-07)

- Upgraded Oracle VirtualBox **7.2.4 → 7.2.22** (latest, Oracle 2026-10-20) via elevated silent install: `VirtualBox-7.2.22-175245-Win.exe --silent --logging`. Exit 0, no reboot needed.
- Installer + log at `E:\ghost\tools\` (installer `VirtualBox-7.2.22-175245-Win.exe`, wrapper `run_vb_update.ps1`, result `vb_result.txt`).
- **Gotcha:** host installer silent flag is `--silent`, NOT `/S` (`/S` is the Guest Additions NSIS flag; the host stub ignores it and installs nothing).
- One VM registered: **Kali Linux** `{49adfe19-3cd0-47b4-ac05-3a9952723692}`, powered off. No Extension Pack installed.
- `VBoxManage` = `C:\Program Files\Oracle\VirtualBox\VBoxManage.exe`. Session is non-elevated; any install/upgrade needs a UAC approval.

## Deliberately NOT touched (needs boss's call)

- `AppData\Local\Packages` — 7.19 GB. Real Store-app data; deleting blind breaks apps.
- Visual Studio 2017/2019/2026 + Build Tools — ~10.7 GB across both Program Files. Uninstall decisions, not cleanup.
- `C:\ProgramData\Package Cache` — 3.35 GB. Safe to delete, but it breaks repair/uninstall of the MSIs that reference it.
- Bloatware candidates (RAV/ReasonLabs, Norton leftovers, IObit, PassFab iPhone Unlock, Xender AI, Telegram Air, FaceLive Camera, SSDlife Pro, Intel CIP, Lenovo Vantage, TeamViewer, Copilot, Teams add-in) — uninstalls, not deletions.

## AudioRelay — phone as speaker + mic (2026-12-13, in progress)

- Workaround for the dead laptop speakers: **AudioRelay 0.27.5** installed via winget
  `AsaphaHalifa.AudioRelay` (hash verified). Installs the AudioConnect driver stack:
  `Virtual Speakers for AudioRelay` (render) + `Virtual Mic for AudioRelay` (capture),
  both OK. Firewall inbound `audiorelay-tcp/udp` allow, all profiles.
- Windows default render + capture are currently the two virtual endpoints. PC app's
  `device_capture_id` (Java prefs `HKCU\Software\JavaSoft\Prefs\com\azefsw\audioconnect`)
  = virtual speakers GUID → capture chain is correct.
- Config/log: `%LOCALAPPDATA%\AudioRelay\Logs\audiorelay.backend.log`.
- **Known gotcha:** while testing, ALL system audio goes into the virtual speakers. Restore
  a physical/Bluetooth endpoint as default when not actively streaming.
- Open issue: phone connects but receives no audio (phone-side playback/volume vs app
  per-device playback state). Not resolved.

## Freeze monitor (2026-12-13)

- `E:\ghost\tools\freeze_monitor.ps1` — 2s loop; logs scheduler stalls (gap > 3× interval),
  Not-Responding windows, hot processes (≥60% one core, logged after 3 sustained ticks),
  and battery (pct/online/charging/rates) every 30s. Logs:
  `E:\ghost\diagnostics\freeze-<timestamp>.log`. Launch hidden:
  `powershell -NoProfile -ExecutionPolicy Bypass -File E:\ghost\tools\freeze_monitor.ps1`.
- First session (17:35): two stalls, 14.5s and 19.4s; top CPU `MsMpEng` ~108%,
  `Taskmgr`, `chrome`; `SystemSettings` Not Responding; disk queue 0 → suspect
  Defender/AV + Settings app, not storage. Still collecting.
