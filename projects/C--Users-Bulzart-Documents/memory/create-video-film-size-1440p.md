---
name: create-video-film-size-1440p
description: "/create-video, user 2026-12-08 - a film may be made at 2560x1440 (film-size --size, before the first picture); stills native, LTX takes 2048x1152 or 1472x832 then enlarged; measured figures"
metadata:
  node_type: memory
  type: project
  originSessionId: 8297beea-5414-43c3-a0eb-917979d2827b
  modified: 2026-12-09T10:18:20.731Z
---

`/create-video` films are made at 1920x1080 (default) or 2560x1440: `static_core.py film-size --run RUN --size 2560x1440`, before the run's first picture (refused afterwards; a clone keeps its source's size). The stills, the drawings' canvas, captions, the CapCut canvas and the export follow the run's size (`state.json` "format").

**Why:** the user, 2026-12-08: "Enable 2K / 1440p (2560 x 1440) output for both FLUX-generated still images and LTX 2.5-generated videos... Preserve GPU memory safeguards... on my RTX 3060 12GB."

**How to apply (measured on this PC, 2026-12-08/09; figures also in `config.json` "video"):**
- FLUX still at 2560x1440: about 75 s against 46 s at 1920x1088, the same 11.8 GB peak. Native size.
- An LTX take is NOT made at 2560x1440 (the worker's edge limit is 2048 and the RAM does not carry it). In a 2560 film a take whose megapixels x frames fit 200 (up to 81 frames: 5.4 s at 15 fps, 2.7 s at 30) is made at 2048x1152, every other take at 1472x832; both are enlarged to the still's size. 2048x1152 looked clearly crisper than 1472x832 once enlarged. Say plainly to the user what is native and what is enlarged.
- 2048x1152 takes: 172 megapixel-frames ran in 232 s (149 s at 1472x832), lowest free RAM 3.3 GB; 191 ran in 346 s with only 1.5 GB free (the guard stops under 1.0 GB) on a day that began with 7 GB free. When the guard stops one: a shorter take, or the usual size for that shot through `jobs/clip-overrides.json`.
- `video_worker.py` and `image_worker.py` were not changed.
- CapCut 2K export PROVEN 2026-12-09 (on the user's yes): test project `test_2K_export_09_Dec_2026` (canvas 2560x1440, a 1440p still + an enlarged take) exported as 2560x1440, 30 fps, H.264, about 15.6 Mbps, no watermark, no Pro needed. TRAP: the export dialog opens on 1080P whatever the canvas; open the Resolution list and choose 2K (options 480P, 720P, 1080P, 2K, 4K, 8K). Manuals 04 and 09 say so. The test project stays in CapCut's list (the user's to remove).
- Not yet proven: a whole production at 2560x1440. The measurement folder is `C:\Users\Bulzart\Documents\AI\test-outputs\static-1440p\` (not a production; `to-watch\` holds the 1440p still and the takes at 2560x1440, `export\` the 2K export).
- Who chooses the size: the user's word, otherwise the director's call. Not a start question.
- Related: [[create-video-every-composition-open]], [[local-ai-installs]], [[create-video-verify-real-paths]].
