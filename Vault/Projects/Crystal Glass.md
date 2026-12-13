# Project: Crystal Glass

A Windows 11 → "Windows 12 Crystal Glass" visual transformation. Driven by a pasted 16-phase spec. Work lives in `C:\CrystalGlass\` (outside `E:\ghost\`, explicitly authorized by the user).

## Status

**Stage 1 complete 2026-12-06.** ExplorerBlurMica 2.1.0, Nilesoft Shell 1.9.18, Folder Thumbnail Fix 1.0.9, Mica For Everyone 2.0.6.0 installed/verified, each with rollback. Windhawk 1.7.3 core installed. **Stage 2:** UIA dead, but **CDP proven reachable on loopback** (Electron 19.1.8); end-to-end mod install not yet demonstrated (0/7). **Canonical root = E:\CrystalGlass** (C: legacy mirror). Icon previews built, awaiting choice; Phase E Control Center in progress. Restore point seq 321.

## Machine facts (baseline 2026-12-06)

- Windows 11 Pro, 10.0.22621 (22H2 build), AMD64, activated.
- Intel Core i7-1065G7 (4c/8t), 19.8 GB RAM, **Intel Iris Plus integrated GPU** (no dGPU).
- 1920x1080 @ 60 Hz; DWM running; transparency on; dark mode.
- **C: only ~1.4 GB free / 118.5 GB (critical).** E: ~750 GB free.
- No existing Windhawk / ExplorerBlurMica / Mica For Everyone / Nilesoft Shell; only `aero` theme.

## Done

- `C:\CrystalGlass\` folder structure created.
- Registry backups (5 keys) → `Backups\*.reg`.
- Wallpaper + current theme preserved → `Assets\Wallpapers\`, `Assets\Themes\`.
- `Backups\InstalledSoftware.csv` snapshot.
- `Reports\InstallationManifest.json`, `Reports\Phase0-1-BaselineReport.md`.
- **Restore point seq 321** "Before Crystal Glass Transformation" created + verified (2026-12-06 06:34).
- Safe cache cleanup (WU Download, Temps, npm-cache, pip, CrashDumps, .cache): C: free 1.4→2.2 GB. No user files touched.
- **Phase 2 acquisition (2026-12-06):** 7 assets downloaded to `E:\CrystalGlass\Downloads\` — Windhawk 1.7.3, ExplorerBlurMica 2.1.0, Mica For Everyone 2.0.6.0 (+WinAppRuntime x64), Nilesoft Shell 1.9.18, Folder Thumbnail Fix 1.0.9. Defender scan clean; SHA256 in `AcquisitionReport.json`. Caveat: Windhawk + Nilesoft MSI are **unsigned** (official sources, AV-clean).
- **Windhawk 1.7.3 core installed + verified** (2026-12-06): `C:\Program Files\Windhawk`, service Running (Automatic), silent `/S /STANDARD`, exit 0. (Earlier exit-2 was a truncated installer download — re-downloaded to exact byte match.) Windhawk **mods not yet installed**; see Next.
- **Stage 1 (2026-12-06) — scriptable components installed + verified:**
  - **ExplorerBlurMica 2.1.0** — COM shell ext (`regsvr32`, CLSID {887D3A6A-…}); Acrylic `effect=1`, light a30 / dark a20; dark translucent Explorer.
  - **Nilesoft Shell 1.9.18** — MSI; acrylic theme `effect=[3,#0B1B33,80]`, Segoe UI Variable, silver-blue glyphs, rounded border/shadow, padding [14,8]; live context menu verified.
  - **Folder Thumbnail Fix 1.0.9** — patched `imageres.dll.mun` (F931DE94→AC995989, −56,320 B); backup + ACL saved; `/remove` reversible; SFC reverts it.
  - **Mica For Everyone 2.0.6.0** — MSIX (Status Ok); global Acrylic + Rounded + extendFrame(true)/blurBehind(false); explorer excluded (None); telemetry off.
  - Each has a rollback script in `C:\CrystalGlass\Scripts\` and an entry in `Reports\InstallationManifest.json`.
- **Stage 3 (2026-12-06) — missing assets inventoried:** searched Downloads + `Assets\Icons` (empty). **Win12 icon pack** and **Smart Window Controls / Windows 12 Dark** are **not present** and are **skipped** (no unsigned theme/7tsp binaries). Safe icon option noted (`Windhawk Resource Redirect` + niivu theme); hover-controls candidate (Caption Buttons Customizer) rejected — off-design + 25H2-only. Recorded in manifest `missing_assets`.

## Blockers

- **Disk space.** C: ~2.2 GB free (was 1.4). Enough for Windhawk's small footprint, not for large installs. Per user: keep installs on E:.
- System-stage steps still need an elevated shell each time (UAC prompt per elevated action).

## Decisions / constraints

- Recommended performance profile: **A — Lite Glass** (integrated GPU). Ultra is off the table for this hardware.
- Will NOT download unsigned `.msstyles`/theme binaries. Missing Win12 icon pack / "Smart Window Controls / Windows 12 Dark" theme → document as skipped, do not fake.
- User granted a **full green light** for Stages 1–6 (2026-12-06): ordinary reversible installs/config run autonomously; stop only for permissions / missing assets / security-sensitive ops / GUI-automation-unavailable. Do **not** manually rebuild Windhawk's compile/injection/registry pipeline.
- **Install location: keep installs on E: (`E:\CrystalGlass\`)**; protect C: free space. Windhawk is the exception (C:-bound service, small).
- **Theme names are approximate** → actual Windhawk catalog: "Windows Glass" → `WindowGlass`; "Windows Glass Alternative" → `WindowGlass` (no exact); "Minimal Explorer 11" → `Minimal Explorer11`; "Translucent Start Menu" → `TranslucentStartMenu`.
- **Explorer glass conflict:** ExplorerBlurMica and the Windhawk styler mods share Explorer XAML diagnostics. Do not run both styling Explorer; default = keep EBM + skip File Explorer Styler.

## Next

- **Stage 2 — Windhawk mods (blocked → manual).** GUI automation unavailable (Electron/VSCodium UI, no UIA, screen-reader flag can't be set). Wrote `Docs\Windhawk-Manual-Install.md`: 8 mods, exact IDs/URLs/themes/settings. **Conflict:** ExplorerBlurMica vs File Explorer Styler/Taskbar Styler (shared Explorer XAML diagnostics) — recommended keep EBM, skip File Explorer Styler, test Taskbar Styler; alternate path = roll back EBM then use stylers. Mods not installed; user to run manual doc. **Verification ready:** `Scripts\Verify-WindhawkMods.ps1` (baseline 0/8, service Running) → re-run after installs.
- **Stage 3 — missing assets (done, nothing installed).** No local Win12 icon pack / Smart Window Controls. Both skipped per no-unsigned-binaries rule; safe reversible icon path recorded (Resource Redirect). Revisit only if user picks an icon theme or a supported hover-controls tool for 22H2.
- **Stage 4 — visual cohesion pass** (midnight-blue glass, silver/blue highlights, rounded, readable; resolve conflicting effects before raising transparency).
- **Stage 5 — Crystal Glass Control Center** with master CRYSTAL GLASS ON/OFF, per-component toggles, performance profiles, repair, health monitor, and a separate permanent uninstall/rollback.
- **Stage 6 — final before/after verification** (Start, taskbar, Explorer, menus, notifications, quick settings, folder thumbs, backdrops, net speed, volume, auto-hide, CPU/GPU/RAM, stability, master switch, recovery) + update all notes/manifests.

## Automation Recovery (2026-12-06)

- **Phase A:** CDP on 127.0.0.1 loopback proven (Electron 19.1.8 / VSCodium 1.74.2): workbench + webview iframe targets reachable; temp profile, sandbox untouched, processes killed after probe. Driver `Tools\GUIAutomation\cdp_eval.mjs`. End-to-end install NOT demonstrated — mod webview doesn't auto-open on fresh profile. Next: open Windhawk view via command/DOM, then drive install buttons.
- **Phase D:** niivu repo verified (331★; no root LICENSE → per-theme, personal use). Contact sheet `Assets\Icons\Candidate-ContactSheet.png`. Awaiting pick before applying via Resource Redirect. Smart Window Controls pending.
- **Phase F:** canonical root E:; C: mirrored to E: + `PATH-NOTICE.txt`; manifest `project_root`/`component_states`/counts (7 install / 1 skip); verifier fixed. C: not deleted.
- **Phase E:** Control Center v0.1 built + launch-tested (`E:\CrystalGlass\ControlCenter\CrystalGlass-ControlCenter.ps1`): real status + Health Check + Restart Explorer + Open Logs; master/profiles/repair/recovery/uninstall disabled. Screenshot `Assets\Screenshots\controlcenter-v0.1.png`.
- **Phase A (breakthrough):** CDP full control of the Windhawk Angular webview. Launch recipe: `WINDHAWK_UI_PATH` env + positional workspace folder + `--disable-workspace-trust` (all three required). Command palette "Windhawk: Open Windhawk Tab" opens/renders panel; Explore→Details→**Install** validated (screenshot `Assets\Screenshots\windhawk-mod-detail.png`). Eval runs in webview `active-frame` via `Page.createIsolatedWorld`. Driver flags: `--types/--filter/--frame/--expr/--arg/--shot`. **Blocker:** process is Medium integrity (non-elevated); HKLM mod-registry write requires an **elevated** VSCodium relaunch (UAC approval needed). 0/7 still installed.
- **Phase C — DONE 7/7:** approved **elevated** CDP instance (PID 30572, port 9237, `wh-cdp-live-elev`); `Tools\GUIAutomation\Install-WindhawkMod.ps1` drove Explore→Details→Install→"Accept Risk and Install"→registry poll. Order: Start Menu Styler 1.8, Notification Center 1.8, Taskbar Volume 1.3.1, Taskbar Clock 1.8.1, Taskbar auto-hide 1.2.6, Better file sizes 1.6, Taskbar Styler 1.11.2 (**last**). File Explorer Styler skipped. Verifier **7/7**; UI "Installed Mods" lists all 7. Verifier DLL path corrected to `%ProgramData%\Windhawk\Engine\Mods\64`.
- **Theme progress:** Start Menu `TranslucentStartMenu` **applied + saved** via the mod's Settings UI (verified in registry subkey `...\windows-11-start-menu-styler\Settings\theme`; SettingsChangeTime advanced). Tooling: direct hash routes (`#/mods-browser/<id>`) + trusted CDP mouse click for Ant tabs; theme select is the first `.ant-select` in Visual mode; Save writes the registry subkey. **Remaining:** Notification + Taskbar `WindowGlass`, clock `HH:mm` + `%download_speed%`. Phase B still needs vendored vision libs.
