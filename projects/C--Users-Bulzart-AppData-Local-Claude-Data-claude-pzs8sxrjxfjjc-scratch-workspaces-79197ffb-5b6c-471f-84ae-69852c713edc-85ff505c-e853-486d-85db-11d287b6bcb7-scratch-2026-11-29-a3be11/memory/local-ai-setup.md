---
name: local-ai-setup
description: "The user's local AI hardware, where ComfyUI lives, the memory guard every local AI job must run inside, and how LTX 2.5 image-to-video runs inside /create-video (worker, launcher, measured limits)"
metadata:
  node_type: memory
  type: reference
  originSessionId: 9fad6529-7aa6-415d-a9ca-f838322c6f37
  modified: 2026-11-29T19:05:57.560Z
---

Local AI machine (checked 2026-11-29): Windows 11, NVIDIA RTX 3060 12 GB, 16 GB system RAM, page file on the NVMe (24 to 32 GB, commit limit about 40 GB), about 530 GB free on C:.

ComfyUI portable is at `C:\Users\Bulzart\Documents\AI\ComfyUI_windows_portable` (v0.44.0 at that date, own embedded Python). It is the same install the /create-video image step uses, so do not update or reinstall it. A second ComfyUI sits inside a work project at `Desktop\alternusai\ai-services\ComfyUI`; do not use that one for personal experiments unless asked.

Every local AI job must run inside the memory guard `C:\Users\Bulzart\Documents\AI\tools\memguard.py` (the PC froze twice before it existed). Never pass `--disable-dynamic-vram` to ComfyUI. The user's own notes on this are in `C:\Users\Bulzart\.claude\projects\C--Users-Bulzart-Documents\memory\local-ai-installs.md`.

LTX 2.5 (distilled 22B, official INT8 file) is installed there since 2026-11-29. Since 2026-11-30 it is part of /create-video: the worker is `C:\Users\Bulzart\.claude\static-studio\scripts\video_worker.py`, started through the launcher `C:\Users\Bulzart\Documents\AI\tools\ltx_python.cmd` (memory guard, 22 GB cap, floors 1 GB free RAM and 3 GB free commit), one take per run, GPU lease kind `ltx`. The first test worker in `ComfyUI_windows_portable\ltx25\` is only the old test and is not used by the pipeline.

Measured limits on this PC (2026-11-29/30): a take is made at 1472x832 and enlarged to the still's 1920x1088; the budget is 200 megapixel-frames per take (320 was stopped by the guard, 249 fell to 0.9 GB free RAM); a 5 s take runs about 4 to 5 minutes, GPU peak about 11.6 GB. Do not run CapCut while a take renders (CapCut holds about 2 GB of RAM), and do not overlap Whisper and LTX on the card. The /create-video test suite (`static-studio\tests`, about 25 minutes) takes a real GPU lease in one test, so run the whole suite only when the GPU is idle.

The Hugging Face CLI (`hf`) is installed and already logged in. Build choice for this card: see [[local-model-build-choice]].
