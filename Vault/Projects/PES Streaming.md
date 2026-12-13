# Project: PES Streaming

Live-streaming PES 2017 (Professionals patch) to YouTube — and later TikTok — from this laptop.

## Current setup (2026-12-12)

- OBS Studio **33.0.3** at `C:\Program Files\obs-studio\` (currently running, single instance).
- Profile + scene collection: **Untitled** (only one), rebuilt clean this session.
  - Scene **"PES Live"** with source **"PES Game Capture"** (`game_capture`, `any_fullscreen`).
  - Global audio: **Desktop Audio** = `Headphones (DJACK)` (game sound); **Mic/Aux** = default —
    currently resolves to `Webcam 1 (NDI Webcam Audio)`. **Verify** this is actually the mic he
    talks into; if silent, set Mic/Aux → "Microphone (HD Pro Webcam C920)" and watch the meter.
- Encoder **QuickSync H.264** (`obs_qsv11_v2`); base 1920×1080 → output **1280×720 @ 30 fps**;
  6000 kbps; AAC 160. Falls back to x264 if QSV fails.
- Hardware: i7-1065G7 (4c/8t), Intel Iris Plus (no dGPU), 20 GB RAM. **720p30 is the safe ceiling.**
- Config backups: `E:\ghost\downloads\backup_obs_20261212\` (scene + profile). Staged new files:
  `E:\ghost\downloads\obs_new\`. Rollback = with OBS closed, copy the backup files back.

## Account gates (boss-side)

- **YouTube**: phone-verify channel (`youtube.com/verify`) + enable live streaming in Studio;
  first-time enable can take **up to 24 h**. No subscriber minimum for OBS/encoder.
  Then Studio → Create → Go Live → Stream tab → copy **stream URL + key**.
- **TikTok** (deferred by boss 2026-12-12): needs **18+, ~1,000 followers, LIVE access** granted.
  OBS needs the RTMP server URL + key from `livecenter.tiktok.com/producer`, which only appears
  once TikTok gives the account LIVE. Dual-platform later = free local `obs-multi-rtmp` plugin
  (NOT installed) or Restream.io.

## How to go live (YouTube)

1. OBS → Settings → Stream → Service **YouTube - RTMP** → paste the stream key (server auto-fills).
2. Launch PES via the Professionals launcher (fullscreen). OBS preview should show the game.
   If preview is black: open the source Properties → capture mode "Capture specific window" → pick PES.
3. Optional first: **Start Recording** to test locally. Then **Start Streaming**.
4. Confirm on YouTube Studio that the stream went live.

## Open

- Confirm the mic device is correct + live (see above).
- If YouTube live isn't enabled yet, wait out the up-to-24h first-time enable.
- Later: facecam, Starting/BRB scenes, mic noise-suppression filter, TikTok (once eligible).
- Game capture has only been confirmed to *load* with no game running; confirm real capture with PES up.
