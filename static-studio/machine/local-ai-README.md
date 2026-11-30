# Local AI: ACE-Step 1.5, FLUX 3 Image Klein (int8), LTX 2.5 (int8)

Installed 2026-11-05 (audio), 2026-11-06 (images) and 2026-11-29 (video) on this PC (RTX 3060 12 GB, 16 GB RAM). Everything makes **files**; no web
interface is needed.

**Qwen3-TTS was uninstalled on 2026-11-09** (its models, its two environments and its launcher; the user: "we will no longer use a
local model for audio generation, we will use elevenlabs"). The /analyze-with-loupe pipeline now makes every narration with ElevenLabs
(Eleven v4) on the user's key; nothing for the voice runs on this PC any more.

## What is here

| Folder | What |
|---|---|
| `ACE-Step-1.5\` | ACE-Step 1.5 (music); models in `checkpoints\` |
| `ComfyUI_windows_portable\` | ComfyUI 0.44 (portable: Python 3.13, PyTorch 2.14 + CUDA 13) running **FLUX 3 Image Klein**, int8; the 4 model files (16.5 GB) are in `ComfyUI\models\`. The same ComfyUI runs **LTX 2.5** (distilled 22B, int8; a still to a short video): its 5 model files (37 GB) are in `ComfyUI\models\` too |
| `tools\memguard.py` | memory guard every AI job runs inside (see below) |
| `tools\*.cmd` | the guarded Pythons the pipelines use: `acestep_python.cmd` (`AWL_MUSIC_PYTHON`), `flux3_python.cmd` (`AWL_IMAGE_PYTHON`), `ltx_python.cmd` (video; /create-video finds it by itself, `AWL_VIDEO_PYTHON` names another) |
| `tools\example-jobs\` | ready job files: make a music bed, make images |
| `test-outputs\` | files from the setup tests |

## Making a music bed by hand (no web interface)

Run it from the ACE-Step folder (PowerShell):

```
cd C:\Users\Bulzart\Documents\AI\ACE-Step-1.5
C:\Users\Bulzart\Documents\AI\tools\acestep_python.cmd -X utf8 C:\Users\Bulzart\.claude\analyze-with-loupe\scripts\music_worker.py C:\Users\Bulzart\Documents\AI\tools\example-jobs\music-generate.json
```

Each run prints one JSON line at the end: `"ok": true` and the file paths it wrote.

## Making images by hand (FLUX 3 Image Klein)

Edit the prompts, sizes and output paths in the job file, then run (PowerShell):

```
C:\Users\Bulzart\Documents\AI\tools\flux3_python.cmd -X utf8 C:\Users\Bulzart\.claude\analyze-with-loupe\scripts\image_worker.py C:\Users\Bulzart\Documents\AI\tools\example-jobs\image-generate.json
```

The worker starts a private ComfyUI in the background (no browser, no web page), makes every image of the job and stops it. Per
image: `prompt` (a short request is fine: Black Forest Labs' prompt upsampler turns it into the full scene caption the model needs;
the answer shows that `caption`), `out` (the PNG path), `width` and `height` (multiples of 16, up to 4096), `seed` (the same seed gives
exactly the same picture again), and `refs` (up to 10 reference images, e.g. a character to keep the same; an image may use an
earlier one of the same job). `"upsample": false` only when the prompt already is a full caption.

Measured 2026-11-06: about 50 s for one 1024×1024 image, about 70 s for a 1216×2160 still, about 90 s with a character reference
(each including ComfyUI's start; more images in one job save the start). The pipeline's /analyze-with-loupe Static mode uses the
same worker when you pick "FLUX 3 Klein on this PC" for its images. The licence (FLUX Kommunity License) is free for non-commercial
use; commercial images only for a business under US$5M a year.

## Shots that move (LTX 2.5), used by /create-video

Added 2026-11-29. The official int8 files from Hugging Face `Lightricks/LTX-2.5`, loaded natively by ComfyUI (no GGUF, no extra
node pack: a GGUF build was tried and removed). /create-video turns one of a film's own stills into a short take
(`C:\Users\Bulzart\.claude\static-studio\scripts\video_worker.py`, started through `tools\ltx_python.cmd`, guard cap 22 GB).
Measured here: a take is made at 1472x832 and enlarged to its still's size; one take can be 5 seconds at 30 frames a second, or
8 to 10 seconds at 15; about four and a half minutes for five seconds; the GPU peaks at about 11.6 GB, so nothing else uses the
GPU while a take renders. Never start ComfyUI with `--disable-dynamic-vram`. The full list of model files, with sizes and where
each came from, is in `C:\Users\Bulzart\.claude\static-studio\README.md` (in the `claude-config` repository, so another PC can be
set up from it).

## The memory guard (why it exists)

Starting ACE-Step's web interface froze Windows twice on 2026-11-05. Loading a model reserves about 13 GB of Windows "commit"
(RAM + page file), and with many apps open the limit was almost used up. The guard stops an AI job before that happens:
a hard cap of 16 GB for the job (22 GB for an LTX take), and it stops the job if free RAM drops under 1 GB or free commit under 3 GB. It never changes the
output; a stopped job just writes no file. If that happens, close some programs and run it again. On this PC Windows counts a
program's GPU memory as commit too, so a model on the GPU "uses" that much commit even though the RAM stays free. FLUX 3 Klein
therefore leaves 5 GB of the GPU unused: about 12 GB of commit for a 1216×2160 image (instead of about 15), at the same speed and
with the same pictures.

**Do not use** `ACE-Step-1.5\start_gradio_ui.bat` (the web interface); it is not guarded.

## Quirks of this PC

- **Smart App Control is off** (turned off 2026-11-05; it had blocked unsigned or brand-new native files such as flash-attn and
  pandas 3.1.1). Versions stay pinned in each `pyproject.toml`; keep them unless you test after an update.
- **Do not update ComfyUI's Python packages** (`update_comfyui_and_python_dependencies.bat`) unless something breaks: FLUX 3 Klein's int8
  runs on the PyTorch, comfy-kitchen and comfy-aimdo versions tested here. `update\update_comfyui.bat` (the code only) is safer.
- **Avast HTTPS scanning:** `UV_SYSTEM_CERTS=1` is set for your account.
- **Network:** the Ethernet link runs at 100 Mbps (the Realtek card supports 1 Gbps): likely a cable or router port.
