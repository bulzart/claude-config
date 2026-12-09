# static-studio: the `/create-video` pipeline

Narrated long-form YouTube videos, their pictures (stills, drawings, shots that move) made on one PC. The command is `commands/create-video.md` (in this
repository's root); everything it reuses is in this folder. This page is for whoever (a person or an agent) opens the
repository on another PC: what the pipeline is made of, which model files it needs, where they go, and what was
measured on the PC it was built on.

## What is in this folder

| Path | What |
|---|---|
| `reference/00` to `11` | The manuals the director reads, stage by stage (00 craft core, 02 subject and idea, 03 length and script, 04 pictures and shots that move, 05 voice and edit, 06 quality controls, 07 file formats, 08 install, 09 CapCut toolkit, 10 creative direction, 11 what the picture makers hold and lose, by kind of subject) |
| `reference/templates/` | Briefs for the helper agents (scouts, research hunters, treatment writers, script doctor, readers) |
| `reference/benchmarks/` | Notes on studied videos, and moves sorted by the problem each solves |
| `scripts/` | The code: `static_core.py` (the run, its checks and gates), `director_kit.py` (the director's tools), the workers (`image_worker.py`, `video_worker.py`, `music_worker.py`), the CapCut tools, the drawing tool, and `capcut_clean.py` (behind `/clear-capcut`: it clears CapCut's projects off the disk, keeping the template every project is cloned from and every export) |
| `tests/` | The test suite (`python -m unittest discover -s tests`, about half an hour; one test takes a real GPU lease, so run it with the GPU idle) |
| `data/` | The films ledger (what each finished film did, measured), the CapCut catalogue, the audio tags |
| `machine/` | Copies of this PC's launchers and memory guard, for reference on another PC (below) |
| `runs/` | One folder per production. Not in git. |

## The open-weight models the pipeline uses

All of them run locally. Nothing here downloads them: they are this PC's own installs, and the workers only check that
the files are there (`{"op":"check"}`). Sizes are as installed on 2026-11-30.

### Pictures: FLUX 3 Image Klein, int8 (every still, every thumbnail)

Source: Hugging Face `black-forest-labs/flux-3-image-klein-comfy` (a gated repository: the FLUX Kommunity License has
to be accepted on the account first). Loaded natively by ComfyUI (no GGUF, no extra node pack). Worker:
`scripts/image_worker.py`.

| File | Goes in `ComfyUI\models\` | Size | What it is |
|---|---|---|---|
| `flux3-image-klein-int8-convrot.safetensors` | `diffusion_models\` | 5.43 GB | the image model |
| `qwen3vl_4b_int8_convrot.safetensors` | `text_encoders\` | 4.52 GB | its text encoder (Qwen3-VL 4B) |
| `qwen3.5_9b_flux3_prompt_upsampler_w4a8.safetensors` | `text_encoders\` | 6.26 GB | the prompt upsampler (turns a short request into the full caption) |
| `flux2-vae.safetensors` | `vae\` | 0.31 GB | the VAE |

### Shots that move: LTX 2.5, distilled 22B, int8 (image to video, and first-and-last-frame)

Source: Hugging Face `Lightricks/LTX-2.5`, the official natively loaded files (the same sub-folders as below). Worker:
`scripts/video_worker.py`. Every take starts from a FLUX still of the film; LTX never makes a picture from nothing.

| File | Goes in `ComfyUI\models\` | Size | What it is |
|---|---|---|---|
| `ltx-2.5-22b-distilled-transformer-comfy-int8-convrot.safetensors` | `diffusion_models\` | 20.03 GB | the video model |
| `gemma4-12b-with-proj-ltx-2.5-comfy-int8-convrot.safetensors` | `text_encoders\` | 14.32 GB | its text encoder (Gemma 4 12B with the LTX projection) |
| `ltx-2.5-video-vae-conv-bf16.safetensors` | `vae\` | 1.35 GB | the video VAE |
| `ltx-2.5-audio-vae-bf16.safetensors` | `vae\` | 0.34 GB | the audio VAE (LTX makes sound with each take; the film keeps it only when a shot asks) |
| `ltx-2.5-latent-spatial-upscaler-x2-bf16-1.0.safetensors` | `latent_upscale_models\` | 0.93 GB | the second-stage upscaler |

Which build, and why: on a 12 GB card the official int8 file loaded natively is the one to use, not the lightest
quantisation and not a GGUF (a GGUF build and its node pack were tried on 2026-11-29 and removed).

### Music: ACE-Step 1.5 (instrumental beds)

Source: Hugging Face `ACE-Step/Ace-Step1.5` (MIT licence on its model card), installed as its own project folder with
its own Python environment (`uv sync --locked`, Python 3.11). Worker: `scripts/music_worker.py`, which starts the
`acestep-v15-turbo` model. A job can ask for several takes in one model load, a key and a metre, a cover of a piece
the run already made, or one stretch of a piece redone; the take placed is chosen with its reason (manual 05).

| Folder in `ACE-Step-1.5\checkpoints\` | Size | What it is |
|---|---|---|
| `acestep-v15-turbo\` | 4.5 GB | the music model the worker loads |
| `vae\` | 0.3 GB | its audio VAE |
| `Qwen3-Embedding-0.6B\` | 1.2 GB | its text embedding model |
| `acestep-5Hz-lm-0.6B\`, `acestep-5Hz-lm-1.7B\` | 1.3 GB, 3.5 GB | ACE-Step's language models (part of the install) |

### Speech to text: Whisper medium

`faster-whisper` (CTranslate2) with the model `Systran/faster-whisper-medium`, on the GPU in float16. It is downloaded
by `faster-whisper` into the Hugging Face cache on first use. It times every spoken word of the narration and
transcribes the reference videos. Medium is the owner's rule for all audio; the pipeline accepts no other size.

### Not open-weight (so a clone knows what else a film needs)

- **Narration:** ElevenLabs, model `eleven_v4` (or `eleven_v4_turbo`), on the owner's account. Paid by credits; the
  key comes from the environment (`ELEVENLABS_API_KEY`), never from a file.
- **The edit:** CapCut desktop, driven through the CapCut tools in `scripts/` and the CapCut MCP in
  `analyze-stack/tools/mcp/capcut-mcp/` (its library is used, never edited).
- **No other model is used.** OpenAI Images is selectable for pictures only on the owner's explicit choice.

## What the PC needs around the models

- **ComfyUI portable** (built on v0.44.0, its own embedded Python 3.13, PyTorch 2.14 with CUDA 13) at
  `Documents\AI\ComfyUI_windows_portable`. It is a plain checkout of ComfyUI's own repository with the model files
  added; nothing in it is edited, and it has no custom node packs. Do not run its updater untested, and never start
  it with `--disable-dynamic-vram`.
- **The memory guard and the launchers** (`Documents\AI\tools\`): every local AI job runs inside `memguard.py`, which
  caps the job's memory and stops it before Windows runs short (the PC froze twice before it existed). The workers
  are started through `flux3_python.cmd` (cap 16 GB), `ltx_python.cmd` (cap 22 GB) and `acestep_python.cmd` (cap
  16 GB); each also stops its job when free RAM falls under 1 GB or free commit under 3 GB. Copies of these four
  files, of the example jobs and of that folder's own readme are in `machine/`. They hold this PC's paths: on another
  PC, put them where its installs are and change the paths inside. The live files stay outside this repository by
  design (they belong to the PC, not to the pipeline).
- **Environment variables:** `AWL_IMAGE_PYTHON` (the picture launcher) and `AWL_IMAGE_ROOT` (the ComfyUI portable
  folder); `AWL_VIDEO_PYTHON` to name another video launcher than the default; `AWL_MUSIC_PYTHON` and `AWL_MUSIC_ROOT`
  for ACE-Step; `AWL_STEMS_PYTHON` for the references' Demucs stems (`sound-profile`, `scripts/stems_worker.py`: a
  Python with torch and torchaudio with CUDA; default the ACE-Step launcher `acestep_python.cmd`; the model is
  torchaudio's `HDEMUCS_HIGH_MUSDB_PLUS`, its weights in torch's hub cache, `torchaudio/models/hdemucs_high_trained.pt`);
  `ELEVENLABS_API_KEY`.
- **In the shell's own Python** (3.12 here): `faster-whisper`, `numpy`, `opencv-python`, `librosa`, `soundfile`,
  `Pillow`; and `ffmpeg` and `ffprobe` on the path. `python scripts/static_core.py doctor --whisper` says what is
  missing.

## What was measured on the PC it was built on (RTX 3060 12 GB, 16 GB RAM, Windows 11)

- A film is made at 2560x1440 (every new run and clone), or at 1920x1080 when the user asks (`static_core.py
  film-size`): one size for the whole film.
- A still (2560x1440, 16 steps): about a minute and three quarters (about a minute at 1920x1088, with the same
  memory). One still per worker run.
- A take: made at 1472x832 and enlarged to its still's size. One take may ask at most 200 megapixel-frames: 5 seconds
  at 30 frames a second, or 8 to 10 seconds at 15 with every frame shown twice. About four and a half minutes for five
  seconds; GPU peak about 11.6 GB. One take per worker run. In a 2560x1440 film a take short enough to fit that limit
  is made at 2048x1152 instead (up to 5.4 seconds with every frame shown twice), about half as long again to make;
  no take is made at 2560x1440 itself on this PC.
  These figures are in `config.json` (`video`) and are this PC's: a PC with more memory should measure its own before
  raising them.
- One GPU job at a time (a lease file says who holds the card): a take never runs beside a still, music or Whisper,
  and CapCut stays closed while a take renders.

## How a film uses the two picture makers

Every composition is open. A film may be all FLUX stills, all LTX shots that move, or any mix with camera moves and
drawings, and so may its opening: the director weighs at every scene whether the viewer should watch it happen or
see it held, starting from how the niche's best videos look (manual 04, "Choosing the instrument"). There is no share
of motion to reach and none to stay under. A take is made from a FLUX picture, its first frame, so a film that moves
throughout still makes one picture for each take.

## Where to start reading

The command file first, then manual 00. A run in progress says where it is in its own `todo.md` and `state.json`.
`data/films-ledger.json` has what each finished film did.
