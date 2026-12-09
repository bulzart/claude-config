---
name: local-ai-setup
description: "The user's local AI hardware, where ComfyUI lives, the memory guard every local AI job must run inside, and how LTX 2.5 image-to-video runs inside /create-video (worker, launcher, measured limits)"
metadata:
  node_type: memory
  type: reference
  originSessionId: 9fad6529-7aa6-415d-a9ca-f838322c6f37
  modified: 2026-12-02T10:02:02.468Z
---

Local AI machine (checked 2026-11-29): Windows 11, NVIDIA RTX 3060 12 GB, 16 GB system RAM, page file on the NVMe (24 to 32 GB, commit limit about 40 GB).

ComfyUI portable is at `C:\Users\Bulzart\Documents\AI\ComfyUI_windows_portable` (v0.44.0 at that date, own embedded Python). It is the same install the /create-video image step uses, so do not update or reinstall it, and do not edit its files. A second ComfyUI sits inside a work project at `Desktop\alternusai\ai-services\ComfyUI`; do not use that one for personal experiments unless asked.

Every local AI job must run inside the memory guard `C:\Users\Bulzart\Documents\AI\tools\memguard.py` (the PC froze twice before it existed). Never pass `--disable-dynamic-vram` to ComfyUI. The user's own notes on this are in `C:\Users\Bulzart\.claude\projects\C--Users-Bulzart-Documents\memory\local-ai-installs.md`.

LTX 2.5 (distilled 22B, official INT8 file) is installed there since 2026-11-29. Since 2026-11-30 it is part of /create-video: the worker is `C:\Users\Bulzart\.claude\static-studio\scripts\video_worker.py`, started through the launcher `C:\Users\Bulzart\Documents\AI\tools\ltx_python.cmd` (memory guard, 22 GB cap, floors 1 GB free RAM and 3 GB free commit), one take per run, GPU lease kind `ltx`. The first test worker in `ComfyUI_windows_portable\ltx25\` is only the old test and is not used by the pipeline.

Measured limits on this PC (2026-11-29/30): a take is made at 1472x832 and enlarged to the still's 1920x1088; the budget is 200 megapixel-frames per take (320 was stopped by the guard, 249 fell to 0.9 GB free RAM); a 5 s take runs about 4 to 5 minutes, GPU peak about 11.6 GB. On 2026-11-30 afternoon (about 8 GB RAM free with nothing running) a 5 s take at 30 fps (187 megapixel-frames) was stopped by the guard at 16.7 GB, while 4 s takes (148) ran in about 3.7 minutes each: on a busy day ask 4 s, or 15 fps. Do not run CapCut while a take renders (CapCut holds about 2 GB of RAM), and do not overlap Whisper and LTX on the card. The /create-video test suite (`static-studio\tests`, about 40 minutes by 2026-11-30) takes a real GPU lease in one test, so run the whole suite only when the GPU is idle.

On 2026-11-30 at about 18:25 the PC restarted without shutting down while CapCut was opening an 11-minute project (event log: Kernel-Power 41, bugcheck 0, no blue screen, no low-memory event; cause unknown, nothing else heavy was running). On the retry free RAM was watched: about 7.3 GB before CapCut, 4.9 GB with the project open, 3.6 to 4.5 GB while it exported, and the export finished. Before opening a long project in CapCut, make sure no AI job is running and check free RAM. On 2026-12-02 CapCut refused to export ("almost out of memory") while the /create-video test suite ran in the background (3.2 GB free of 15.9, CapCut holding about 4.8 GB): stopping the suite let the export run. Never run the full test suite during CapCut work; run it with CapCut closed (one test also fails while CapCut is open).

The Hugging Face CLI (`hf`) is installed and already logged in. Build choice for this card: see [[local-model-build-choice]].
