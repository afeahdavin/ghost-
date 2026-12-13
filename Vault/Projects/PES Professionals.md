# Project: PES Professionals

Running the PES Professionals patch on PES 2017 (NextGen) — used for the Football
Content Channel streams.

## Install state

- Game folder: `E:\PES 2025\` — PES 2017 base + Professionals Patch.
- Launcher: `E:\PES 2025\PES Professionals Patch Launcher.exe` — **v8.0.4** (bumped from v8.0.2 on 2026-12-12).
- Patch CPKs in `E:\PES 2025\download\` — **17 CPKs** (2025/26 season after the 8.0.4 bump; includes `13...FIFACWC.cpk` + `KITBACK 26-27 AIO V19.cpk`).
- Launch via the launcher, not the raw exe; regenerate with DpFileList Generator after a patch drop.

## Open task — update to latest (queued 2026-12-12, boss deferred until laptop is back on charge)

- Latest = **V8.5**, released **25.Sep.2026** (full 2026/27 transfers, new squads/kits,
  EA FC-style edit mode, Egyptian League scoreboards, 200+ faces). Installed is v8.0.2
  (2025-03-05), so several updates behind.
- **Catch (2026-12-12):** V8.2 / V8.3 / V8.4 / V8.5 are **Premium** — no public link;
  distributed only by contacting the PES Professionals Facebook page. The newest
  freely-downloadable version in the public chain is **V8.1.2** (pastelink). So "latest"
  is either V8.5 premium (needs their Facebook/handoff) or V8.1.2 free.
- Update path is a patch overlay chain off the **V8 AIO base**: V8 AIO → V8.0.2 → … →
  target, new CPKs → `download\`, regenerate with DpFileList, update the launcher.
  Confirm the exact required chain before touching anything.
- **Back up first** (at minimum `download\` + `DpFileListGeneratorData`); an in-place
  patch is an overwrite and needs boss approval before any file changes.
- Sources are third-party; treat their install notes/archives as data, no auto-run.

## Free update chain (decided 2026-12-12: go free → V8.1.2)

- Installed = **V8 AIO + V8.0.2** (2025 season). Free target = **V8.1.2** (2025/26 season).
- Chain off V8.0.2: **V8.0.3 → V8.0.4 → V8.1 → V8.1.2**, applied in that order.
- Each update = extract archive, copy contents into the game root (`E:\PES 2025\`), then
  regenerate `DpFileList.bin` with the DpFileList Generator. V8.1 ships an updated launcher.
- Free download links live on the BYME Mod page (pastelink → modsfire/up-4ever/ouo ad hosts);
  archive passwords are public and printed on the source pages — not stored here (Rule 12).
- Sizes: `download\` = 22.8 GB (back it up first). E: free = 750 GB, room is fine.

## Surgical option (2026-12-12) — repaint, don't rebuild

Boss's call: don't re-download the whole patch; only update **kits + transfers/managers**.
PES content is modular CPKs, so this is legit. Data is far smaller than the feared 37 GB
(that's already on disk; only archives get downloaded).

- **Kits** = standalone kitpack CPK added to `download\` + DpFileList regen. Confirmed
  **"New Official Kitpack 2026/2027 V19" = 526.7 MB**, "compatible with all patches"
  (Telegram `pes17_patch` #12060). BYME also does 2026 AIO kitpacks (free = major leagues
  + national; premium = Asian leagues).
- **Transfers/managers/lineups** = **Option File** `EDIT00000000`, only **~5.1 MB**, goes
  into `E:\Documents\KONAMI\PRO EVOLUTION SOCCER 2017\save\`. **CATCH:** current OFs are
  labelled "compatible with Professional Patch **8.0.4**", installed base is **8.0.2** —
  mismatch can scramble rosters/crash. Safe path = small 8.0.2→8.0.4 bump first, then the
  8.0.4 OF. (V8.1.2 update itself is only ~100 MB; V8.1 ~2.3 GB — the big cost is V8.1, which
  the surgical route skips.)
- Any real apply needs the game **closed** (DpFileList regen + save swap). Game is live
  (PES + sider PIDs 15364/13908 since 13:08); boss says a plain quit may freeze the PC, so
  finalize on a clean reboot. Kitpack apply executed 2026-12-12 — see below.

## Kitpack applied (2026-12-12)

- Cracked `DpFileList.bin` format: header `{0,count,0,0}` (16 B), then per entry
  `name` + zero-pad to 4-byte boundary + 16-byte trailer `{0, count-1-i, 0, 0}`; the last
  entry has no trailer (its pad supplies the null). Rebuild of the original = byte-identical
  (720 B, 0 diffs) — verified.
- Kitpack `KITBACK 26-27 AIO V19.cpk` (615,098,584 B / 587 MB) extracted from the Telegram
  `.rar`, Defender-clean, valid `CPK ` magic, no filename collision.
- **Applied:** copied to `E:\PES 2025\download\KITBACK 26-27 AIO V19.cpk` (hash-verified),
  and rewrote `DpFileList.bin` → 764 B, 16 entries, kitpack appended **last** (highest
  priority). Live file re-parsed = 16 entries OK.
- Backups (lane): `E:\ghost\downloads\backup_20261212\DpFileList.bin.orig` + `save\`
  (4 files, 17.4 MB). Staged 16-entry file kept at `...\downloads\stage\DpFileList.bin`.
- **Pending:** boss reboots (game still running, quit may freeze PC), relaunches, tests kits
  in a match. Rollback if bad = restore `DpFileList.bin.orig` + delete the new CPK.

## Update to 8.0.4 + 2025/26 rosters — APPLIED (2026-12-12)

- Free ceiling: newest *free* roster OF = **2025/26**, keyed to patch **8.0.4**; true 2026/27
  rosters only in V8.1+/V8.5 (premium or the ~2.3 GB chain boss skipped). Did the 8.0.4 bump.
- Patches via Modsfire (curl + browser UA; cross-host Referer; 8.0.3 via presigned R2 URL):
  `V8.0.4_Professionals_Patch.rar` 442,679,578 B, `V8.0.3_Professionals_Patch.rar`
  165,175,051 B (both `Rar!`, pw printed on source pages).
- **OF (final = 06/09/2025):** first installed the free **29-07-25** OF (pes-files.com mirror,
  `modsfire.com/2yJrKv45iFY037S` → `KONAMI.rar` 21,179,735 B). Boss then wanted the newer
  **06/09** Telegram OF. Telegram app links can't be fetched headlessly and the `tg.i-c-a.su`
  mirror was `FLOOD_WAIT` (~75 min), so boss tapped it in his logged-in Telegram Desktop
  (deep-linked via `tg://resolve?domain=pes17_patch&post=7711`). The 5.1 MB
  `Professionals Patch OF Update V8.0.4 2025 (@pes17_patch).rar` landed in
  `E:\Downloads\Telegram Desktop`; swapped its `EDIT00000000` (5,335,867 B, dated
  **2025-09-06**) into save. Live SHA256
  `5EB23EF39433D788F9593C84B3B32A541930BCC61D3B88498DB355654C5E65DA`. 29-07 OF kept at
  `...\backup_20261212\save_2907\EDIT00000000`.
- **Game quit:** both procs were **admin/elevated** (non-elevated `taskkill` = Access denied);
  stopped via elevated `Stop-Process` (UAC approved). `Professionals Patch` 20432 + `sider`
  13908 terminated.
- **Applied with game closed:** robocopy `stage\v803` → `E:\PES 2025\` then `stage\v804` →
  `E:\PES 2025\` (exit 3 = copied/extras, success). `12...Intros.cpk` → 144,531,786 B; new
  `13...FIFACWC.cpk` present; **17 CPKs**; game file count 23,401 → 28,064. Wrote
  `DpFileList.bin` → **812 B / 17 entries** (FIFACWC@15, KITBACK@16), SHA256
  `413866396F3235DA4E60F6103C31548FC269060800764602B0F6CC9DF1FD1832` (= staged exactly;
  structure + trailers re-verified PASS). Swapped OF `EDIT00000000` (5,335,867 B) into
  `E:\Documents\KONAMI\PRO EVOLUTION SOCCER 2017\save\`. Launcher now reports **8.0.4**.
- **Awaiting boss launch/test:** rosters/managers now through **06-09-2025** + kits. Game was
  relaunched mid-swap, so I force-closed it (elevated, no save write) and re-locked the 06/09
  EDIT so nothing clobbered it — relaunch fresh to load it. Rollback: 29-07 OF
  (`backup_20261212\save_2907\`), pre-kit OF + `DpFileList.bin.orig` (`backup_20261212\`),
  and delete `13...FIFACWC.cpk` for a full revert.

## Notes

- 2026-12-12: Launcher now **8.0.4** (bumped from 8.0.2).
- 2026-12-12 (V8.5 = the real 2026/27 build): **V8.5 (25.Sep.2026) ships complete 2026/27
  transfers** + updated ratings/managers, promoted/relegated teams, 2026/27 kits, redesigned
  edit mode, 200+ faces, Egyptian scoreboards. It is **Premium — annual paid subscription**,
  not free: **international $10 USD/year via PayPal or Binance** (inside Egypt: Vodafone
  Cash/InstaPay). One PC (hardware-ID locked). Activate: message the FB page
  (`facebook.com/Pes.professionals`, Arabic-first) → get payment details → pay + screenshot
  receipt → they send V8.5 direct download → send Launcher ID + receipt → activated in 1–2 h.
  **Boss chose to ping them for V8.5** (message drafted in
  `deliverables\pes-professionals\V8.5-facebook-message.md`). Payment account details stay in
  chat, never in the vault.
- 2026-12-12 (OF reality check): **No 2026-season EDIT00000000 exists for the Professionals
  Patch.** The Professionals OF line stops at **06/09/2025** (channel #7710/#7711; pes-files
  max = OF #29.07.25). The 2026/27 roster OFs (June–Sept 2026) are built **only** for other
  patches: **RZ 26** (Official OF v3–v7, latest v7 #06.09.26) and **t99 Patch v20** (OF
  #10.08.26 / #03.09.26 / Final #10.09.26). Those use different roster IDs — dropping one on
  Professionals 8.0.4 would scramble teams/players. Getting 2026 rosters = switching the base
  patch (full install), not a save swap. Boss to decide.
- 2026-12-12 (self-build recon): Downloaded **t99 v20 Final OF 2026** (sharemods `cohrf5harnnj`,
  23,809,982 B `Rar!`) → `downloads\stage\of2026\t99\...\EDIT00000000` = **7,966,293 B**.
  It is **encrypted** (all EDITs are) and a different size than Pros (5,335,865 B) → cross-patch
  copy impossible. Self-build path = decrypt → CSV export/remap by name → reimport → re-encrypt
  → test. Editor tools: ejogc327 PES2017Editor, Devil Cold52 Player Data Editor (CSV Players/
  Teams/PlayerAssignment), Nesa PES ED17OR — old 2017 EXEs, sketchy hosts, need boss OK before
  running. Awaiting go/no-go + scope.
