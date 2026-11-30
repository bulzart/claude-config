#!/usr/bin/env python3
"""video_worker.py - LTX 2.5 (distilled, int8) for Static Studio: a shot's still made to move, on this PC.

Run by the /create-video agents (manual 04) with the Python of the ComfyUI Windows portable install inside the video
maker's memory guard (AWL_VIDEO_PYTHON, or the built-in C:\\Users\\...\\AI\\tools\\ltx_python.cmd: a 22 GB cap, because one
clip commits about 17 GB where a still stays under 16). One job file per call, one clip per job. It starts a private headless
ComfyUI on a free 127.0.0.1 port exactly as image_worker.py does (no browser, no custom nodes, no internet, nothing pinned in
RAM), runs the clip as an API workflow, keeps the take, conforms it for the edit, stops ComfyUI and prints one JSON object on
its last stdout line.

Jobs:
  check    : the install, the five model files, ffmpeg; "probe": true also starts ComfyUI and asks it for every node used
  generate : run, video, purpose (shots | motion_pilot; default shots) and clips: ONE item {shot_id, mode (i2v | flf), image
             (the shot's still: the first frame), end_image (flf: the last frame), prompt, negative, seconds, width, height,
             fps, seed, raw_out, conform {out, width, height, shot_s, lead_hold_s, handle_s, blend_steps, fill}, sound_out} -> the take as
             ComfyUI wrote it (raw_out, with the sound LTX made), the clip the edit places (conform.out) and, when asked,
             the take's sound as a WAV (sound_out). Refused before ComfyUI starts unless Static Studio's production gate
             passes (static_core.media_gate, kind "clips": the direction locked and current, the shot a clip shot of the
             checked plan, the prompt carrying its motion prompt, its still recorded, unchanged and looked at); each clip
             made is recorded with its shot, its still and its take (60-visuals/video-NN/clips-provenance.json).
  conform  : the clip of a kept take made again for another shot length or lead hold (no GPU, no model): raw, out, width,
             height, fps, shot_s, lead_hold_s, handle_s, blend_steps, fill; with run, video and shot_id the clip's record is
             brought up to date.

The clip the edit places (conform) is one file for the whole shot, at the still's own pixel size, at the film's frame rate,
with no sound stream. A take is made at the film's rate or at a whole fraction of it (15 for 30: every frame shown twice,
"on twos", which is exact); a take at any other rate is refused, never converted:

    [handle: first frame held] [lead hold: first frame] [the motion] [tail hold: last frame, to the shot's end] [handle]

The handles (1 s each) are what a join into or out of the shot plays over, so the edit starts the clip one handle in. The
holds are the take's own first and last frames, never the FLUX still: LTX redraws its first frame, so a cut from the still
to the take would show as a jump. A take longer than the room its shot leaves is cut at the shot's end, and the answer says
by how much. A take shorter than that room holds its last frame to the shot's end, or, when the shot asks for fill "slow",
is slowed with motion interpolation until it fills it (slow_take).

The workflow is ComfyUI's own LTX-2.5 templates (comfyui-workflow-templates, video_ltx2_5_i2v and video_ltx2_5_flf2v) with
the template arithmetic done here and the prompt-enhancer branch left out: two stages (half size for 8 steps, the 2x latent
upscaler, 3 refining steps), picture and sound made together, the lighter "conv" video VAE. i2v sets the still into the
first latent frame of both stages (LTXVImgToVideoInplace); flf guides both stages with the first and the last frame
(LTXVAddGuide at frame 0 and -1, LTXVCropGuides before the upscale and before decoding). Lightricks' own int8 model is read
by ComfyUI's built-in loader straight from disk to the card, so RAM stays free. A GGUF build loads through RAM: on this PC
(16 GB) the memory guard stopped it after 27 seconds, so a .gguf file is refused.

While its ComfyUI runs the worker holds the PC's GPU lease (gpu_lease.py, kind "ltx"): the card's memory less 1 GB, for as
long as the clip is expected to take (measured: about 1.15 s per megapixel and frame, plus a minute of loading). The same
seed gives the same file again."""
import hashlib
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import time
import traceback
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))        # ComfyUI's embedded Python does not put the script's folder on sys.path
import image_worker as iw                # the private ComfyUI (start, stop, http, wait_ready) is the picture maker's own  # noqa: E402

ENGINE = "ltx-2.5-22b-distilled-int8"
MODELS = {"unet": ("diffusion_models", "ltx-2.5-22b-distilled-transformer-comfy-int8-convrot.safetensors"),
          "text_encoder": ("text_encoders", "gemma4-12b-with-proj-ltx-2.5-comfy-int8-convrot.safetensors"),
          "video_vae": ("vae", "ltx-2.5-video-vae-conv-bf16.safetensors"),
          "audio_vae": ("vae", "ltx-2.5-audio-vae-bf16.safetensors"),
          "upscaler": ("latent_upscale_models", "ltx-2.5-latent-spatial-upscaler-x2-bf16-1.0.safetensors")}
NODES = ("UNETLoader", "CLIPLoader", "VAELoader", "LatentUpscaleModelLoader", "CLIPTextEncode", "LTXVConditioning",
         "EmptyLTXVLatentVideo", "LTXVEmptyLatentAudio", "LTXVConcatAVLatent", "LTXVSeparateAVLatent", "RandomNoise",
         "KSamplerSelect", "ManualSigmas", "LTXVDualCFGGuider", "SamplerCustomAdvanced", "LTXVLatentUpsampler",
         "VAEDecodeTiled", "LTXVAudioVAEDecode", "CreateVideo", "SaveVideo", "LoadImage", "ResizeImageMaskNode",
         "LTXVPreprocess", "LTXVImgToVideoInplace", "LTXVAddGuide", "LTXVCropGuides")
MODES = ("i2v", "flf")
PURPOSES = ("shots", "motion_pilot")
SIZE_MULTIPLE, MIN_EDGE, MAX_EDGE = 64, 256, 2048    # both stages need whole 32-pixel latent cells
FPS = 30
HANDLE_S = 1.0
DEFAULT_NEGATIVE = "blurry, distorted, low quality, text, watermark"
STAGE1_SIGMAS = "1.0, 0.99375, 0.9875, 0.98125, 0.975, 0.909375, 0.725, 0.421875, 0.0"
STAGE2_SIGMAS = "0.85, 0.7250, 0.4219, 0.0"
STAGE2_SEED = 42                                       # the template's own fixed refining noise
# How long one clip holds the card, for the others' wait (gpu_lease expected_s), measured on this PC's RTX 3060 (2026-11-29):
# 160 s for 121 frames at 1280x704, 198 s for 153 at 1344x768, 345 s for 121 at 1920x1088.
LTX_START_S, LTX_S_PER_MP_FRAME = 60.0, 1.15
# What one take may ask of this PC's 16 GB of RAM: megapixels x frames (the decoded frames live in RAM before they are
# written). Measured 2026-11-29 with the user's own programs open: 158 left 4.6 GB of RAM free, 253 left 2.6 GB, 249 (8 s at
# 1344x768) fell to 0.9 GB and 320 (5 s at 1920x1088) was stopped by the memory guard at 0.2 GB. A job may name another
# budget (max_megapixel_frames, from config.json "video"); the guard stays the last word either way.
MAX_MP_FRAMES = 200.0
# The clip the edit places is the take enlarged to the still's size, then sharpened lightly (luma only): a take's line work
# carries about 0.4 of its still's fine detail (variance of the Laplacian, measured on a hand-drawn look 2026-11-29); 0.5
# brings it to about 0.7 with no halo seen at 100 %, 0.9 to about 0.9 with the edges starting to show. 0 leaves it out.
FINISH_UNSHARP = 0.5
# LTX is given its first frame compressed (the template's LTXVPreprocess), and every take spends its first latent frame
# leaving it: the picture changes 4 to 5 times faster than the motion that follows and gains fine detail (measured on four
# takes at 15, 24 and 30 fps: settled by the 7th to the 11th frame). The clip starts after it, so a hold on the take's first
# shown frame and the motion out of it are one drawing.
SETTLE_FRAMES = 8


def settle_frames(mode, given=None):
    """How many of a take's first frames its clip leaves out: the settle of a take made from its still alone; none for a
    first-and-last-frame take, which is guided to both stills and starts at its settled change (measured 2026-11-29: 0.36,
    0.33, 0.34 for a median of 0.33). A job may name its own (skip_frames)."""
    if given is not None:
        return max(0, int(given))
    return SETTLE_FRAMES if mode != "flf" else 0


def take_rate(fps, film_fps=FPS):
    """How many times each frame of a take at fps is shown at the film's rate (1, 2 or 3), or None when it does not divide."""
    try:
        k = float(film_fps) / float(fps)
    except (TypeError, ValueError, ZeroDivisionError):
        return None
    return int(round(k)) if abs(k - round(k)) < 1e-6 and 1 <= round(k) <= 3 else None


def frames_for(seconds, fps):
    """The model's frame count for a length: 8n + 1."""
    return max(1, int(round(float(seconds) * fps / 8))) * 8 + 1


def expected_s(width, height, frames):
    return round(LTX_START_S + LTX_S_PER_MP_FRAME * (width * height / 1e6) * frames, 1)


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def model_files(job, models_dir):
    names = {k: v[1] for k, v in MODELS.items()}
    names.update({k: v for k, v in (job.get("models") or {}).items() if k in MODELS and v})
    return names, {k: models_dir / MODELS[k][0] / names[k] for k in MODELS}


def probe(path):
    """The streams of a media file as ffprobe counts them (frames read, not the header's claim)."""
    cp = subprocess.run(["ffprobe", "-v", "error", "-count_frames", "-show_entries",
                         "stream=codec_type,codec_name,width,height,r_frame_rate,nb_read_frames,duration,sample_rate,pix_fmt",
                         "-of", "json", str(path)], capture_output=True, text=True, timeout=600)
    try:
        return json.loads(cp.stdout).get("streams") or []
    except ValueError:
        return []


def video_facts(path):
    """{width, height, fps, frames, has_sound} of a clip, or None when it has no readable picture."""
    streams = probe(path)
    v = next((s for s in streams if s.get("codec_type") == "video"), None)
    if not v:
        return None
    try:
        a, b = str(v.get("r_frame_rate") or "0/1").split("/")
        fps = float(a) / float(b or 1)
        frames = int(v.get("nb_read_frames") or 0)
    except (ValueError, ZeroDivisionError):
        return None
    return {"width": int(v.get("width") or 0), "height": int(v.get("height") or 0), "fps": round(fps, 3), "frames": frames,
            "has_sound": any(s.get("codec_type") == "audio" for s in streams)}


# ---- the workflow (API format)

def build_graph(c, names, first_name, last_name):
    """One clip's graph: the take comes from node 'save'."""
    w, h, frames, fps = c["width"], c["height"], c["frames"], c["fps"]
    g = {
        "unet": {"class_type": "UNETLoader", "inputs": {"unet_name": names["unet"], "weight_dtype": "default"}},
        "clip": {"class_type": "CLIPLoader", "inputs": {"clip_name": names["text_encoder"], "type": "ltxv", "device": "default"}},
        "vae": {"class_type": "VAELoader", "inputs": {"vae_name": names["video_vae"]}},
        "avae": {"class_type": "VAELoader", "inputs": {"vae_name": names["audio_vae"]}},
        "upmodel": {"class_type": "LatentUpscaleModelLoader", "inputs": {"model_name": names["upscaler"]}},
        "pos": {"class_type": "CLIPTextEncode", "inputs": {"text": c["prompt"], "clip": ["clip", 0]}},
        "neg": {"class_type": "CLIPTextEncode", "inputs": {"text": c["negative"], "clip": ["clip", 0]}},
        "cond": {"class_type": "LTXVConditioning",
                 "inputs": {"frame_rate": float(fps), "positive": ["pos", 0], "negative": ["neg", 0]}},
        # the first frame as the model sees it (the template's preparation)
        "load": {"class_type": "LoadImage", "inputs": {"image": first_name}},
        "resize": {"class_type": "ResizeImageMaskNode",
                   "inputs": {"input": ["load", 0], "resize_type": "scale longer dimension",
                              "resize_type.longer_size": 1536, "scale_method": "lanczos"}},
        "prep": {"class_type": "LTXVPreprocess",
                 "inputs": {"image": ["resize", 0], "img_compression": int(c["image_compression"])}},
        # stage 1: half size, 8 steps
        "empty": {"class_type": "EmptyLTXVLatentVideo",
                  "inputs": {"width": w // 2, "height": h // 2, "length": frames, "batch_size": 1}},
        "empty_audio": {"class_type": "LTXVEmptyLatentAudio",
                        "inputs": {"frames_number": frames, "frame_rate": fps, "batch_size": 1, "audio_vae": ["avae", 0]}},
        "noise1": {"class_type": "RandomNoise", "inputs": {"noise_seed": c["seed"]}},
        "sampler1": {"class_type": "KSamplerSelect", "inputs": {"sampler_name": "euler_ancestral"}},
        "sigmas1": {"class_type": "ManualSigmas", "inputs": {"sigmas": STAGE1_SIGMAS}},
        "split1": {"class_type": "LTXVSeparateAVLatent", "inputs": {"av_latent": ["sample1", 0]}},
        # stage 2: the 2x latent upscale, 3 refining steps
        "noise2": {"class_type": "RandomNoise", "inputs": {"noise_seed": STAGE2_SEED}},
        "sampler2": {"class_type": "KSamplerSelect", "inputs": {"sampler_name": "euler_ancestral"}},
        "sigmas2": {"class_type": "ManualSigmas", "inputs": {"sigmas": STAGE2_SIGMAS}},
        "split2": {"class_type": "LTXVSeparateAVLatent", "inputs": {"av_latent": ["sample2", 0]}},
        "decode_audio": {"class_type": "LTXVAudioVAEDecode", "inputs": {"samples": ["split2", 1], "audio_vae": ["avae", 0]}},
    }
    if c["mode"] == "flf":
        # both ends given: each stage is guided by the first and the last frame, and the guides are cropped out again
        g["load_end"] = {"class_type": "LoadImage", "inputs": {"image": last_name}}
        g["resize_end"] = {"class_type": "ResizeImageMaskNode",
                           "inputs": {"input": ["load_end", 0], "resize_type": "scale longer dimension",
                                      "resize_type.longer_size": 1536, "scale_method": "lanczos"}}
        g["prep_end"] = {"class_type": "LTXVPreprocess", "inputs": {"image": ["resize_end", 0], "img_compression": 18}}

        def guides(tag, cond_from, latent_from, strength):
            g[f"{tag}a"] = {"class_type": "LTXVAddGuide",
                            "inputs": {"positive": [cond_from, 0], "negative": [cond_from, 1], "vae": ["vae", 0],
                                       "latent": latent_from, "image": ["prep", 0], "frame_idx": 0, "strength": strength}}
            g[f"{tag}b"] = {"class_type": "LTXVAddGuide",
                            "inputs": {"positive": [f"{tag}a", 0], "negative": [f"{tag}a", 1], "vae": ["vae", 0],
                                       "latent": [f"{tag}a", 2], "image": ["prep_end", 0], "frame_idx": -1,
                                       "strength": strength}}
            return f"{tag}b"
        g1 = guides("guide1", "cond", ["empty", 0], float(c["guide_strength"]))
        g["crop1"] = {"class_type": "LTXVCropGuides",
                      "inputs": {"positive": [g1, 0], "negative": [g1, 1], "latent": ["split1", 0]}}
        up_from, cond1, lat1 = ["crop1", 2], g1, [g1, 2]
    else:
        g["i2v1"] = {"class_type": "LTXVImgToVideoInplace",
                     "inputs": {"vae": ["vae", 0], "image": ["prep", 0], "latent": ["empty", 0],
                                "strength": float(c["image_strength"]), "bypass": False}}
        up_from, cond1, lat1 = ["split1", 0], "cond", ["i2v1", 0]
    g["av1"] = {"class_type": "LTXVConcatAVLatent", "inputs": {"video_latent": lat1, "audio_latent": ["empty_audio", 0]}}
    g["guider1"] = {"class_type": "LTXVDualCFGGuider",
                    "inputs": {"video_cfg": 1, "audio_cfg": 1, "model": ["unet", 0], "positive": [cond1, 0],
                               "negative": [cond1, 1]}}
    g["sample1"] = {"class_type": "SamplerCustomAdvanced",
                    "inputs": {"noise": ["noise1", 0], "guider": ["guider1", 0], "sampler": ["sampler1", 0],
                               "sigmas": ["sigmas1", 0], "latent_image": ["av1", 0]}}
    g["upscale"] = {"class_type": "LTXVLatentUpsampler",
                    "inputs": {"samples": up_from, "upscale_model": ["upmodel", 0], "vae": ["vae", 0]}}
    if c["mode"] == "flf":
        g2 = guides("guide2", "crop1", ["upscale", 0], float(c["guide_strength_2"]))
        g["crop2"] = {"class_type": "LTXVCropGuides",
                      "inputs": {"positive": [g2, 0], "negative": [g2, 1], "latent": ["split2", 0]}}
        cond2, lat2, decode_from = g2, [g2, 2], ["crop2", 2]
    else:
        prep2 = "prep"
        if c["image_compression_2"] is not None and int(c["image_compression_2"]) != int(c["image_compression"]):
            # the refining stage may be given the still less compressed than the stage that finds the motion
            g["prep2"] = {"class_type": "LTXVPreprocess",
                          "inputs": {"image": ["resize", 0], "img_compression": int(c["image_compression_2"])}}
            prep2 = "prep2"
        g["i2v2"] = {"class_type": "LTXVImgToVideoInplace",
                     "inputs": {"vae": ["vae", 0], "image": [prep2, 0], "latent": ["upscale", 0], "strength": 1.0,
                                "bypass": False}}
        cond2, lat2, decode_from = "cond", ["i2v2", 0], ["split2", 0]
    g["av2"] = {"class_type": "LTXVConcatAVLatent", "inputs": {"video_latent": lat2, "audio_latent": ["split1", 1]}}
    g["guider2"] = {"class_type": "LTXVDualCFGGuider",
                    "inputs": {"video_cfg": 1, "audio_cfg": 1, "model": ["unet", 0], "positive": [cond2, 0],
                               "negative": [cond2, 1]}}
    g["sample2"] = {"class_type": "SamplerCustomAdvanced",
                    "inputs": {"noise": ["noise2", 0], "guider": ["guider2", 0], "sampler": ["sampler2", 0],
                               "sigmas": ["sigmas2", 0], "latent_image": ["av2", 0]}}
    g["decode"] = {"class_type": "VAEDecodeTiled",
                   "inputs": {"tile_size": int(c["tile"]), "overlap": 64, "temporal_size": int(c["temporal_tile"]),
                              "temporal_overlap": 16, "samples": decode_from, "vae": ["vae", 0]}}
    g["video"] = {"class_type": "CreateVideo",
                  "inputs": {"fps": float(fps), "bit_depth": 8, "color_space": "sRGB", "chroma_subsampling": "auto",
                             "codec": "none", "images": ["decode", 0], "audio": ["decode_audio", 0]}}
    # the take is kept as a master: H.264 at a low crf, so the clip the edit places is not a copy of a copy
    g["save"] = {"class_type": "SaveVideo",
                 "inputs": {"filename_prefix": "ltx25", "format": "mp4", "format.codec": "h264",
                            "format.codec.encoding": "re-encode", "format.codec.encoding.crf": float(c["raw_crf"]),
                            "video": ["video", 0]}}
    return g


# ---- one clip of the job, checked

def normalise(c):
    if not str(c.get("prompt") or "").strip():
        raise ValueError("the clip has no prompt")
    mode = str(c.get("mode") or "i2v")
    if mode not in MODES:
        raise ValueError(f"mode must be one of {', '.join(MODES)}, got {mode!r}")
    image = Path(str(c.get("image") or ""))
    if not image.is_file():
        raise ValueError(f"the clip's still (image) was not found: {image}")
    end = c.get("end_image")
    if mode == "flf" and not (end and Path(str(end)).is_file()):
        raise ValueError(f"mode flf needs end_image, the still the take ends on: {end}")
    if not c.get("raw_out"):
        raise ValueError("the clip has no raw_out path (where the take is kept)")
    try:
        w, h, fps = int(c.get("width") or 0), int(c.get("height") or 0), int(c.get("fps") or FPS)
        seconds, seed = float(c.get("seconds") or 0), int(c.get("seed") if c.get("seed") is not None else 0)
    except (TypeError, ValueError):
        raise ValueError("width, height, fps and seed are whole numbers, seconds a number") from None
    for name, v in (("width", w), ("height", h)):
        if v % SIZE_MULTIPLE or not MIN_EDGE <= v <= MAX_EDGE:
            raise ValueError(f"{name} {v} must be a multiple of {SIZE_MULTIPLE} between {MIN_EDGE} and {MAX_EDGE}")
    if seconds <= 0:
        raise ValueError("seconds must be more than 0")
    if take_rate(fps) is None:
        raise ValueError(f"fps {fps} must be the film's {FPS} or a whole fraction of it (15: every frame shown twice)")
    frames = frames_for(seconds, fps)
    cf = c.get("conform")
    if cf is not None:
        if not isinstance(cf, dict) or not cf.get("out"):
            raise ValueError('conform is {"out", "width", "height", "shot_s", "lead_hold_s", "handle_s", "blend_steps", "fill"}')
        if os.path.normcase(os.path.abspath(str(cf["out"]))) == os.path.normcase(os.path.abspath(str(c["raw_out"]))):
            raise ValueError("conform.out and raw_out are two files: the take is kept as it was made")
        if str(cf.get("fill") or "hold") not in FILLS:      # refused before ComfyUI starts, not after the take
            raise ValueError(f"conform.fill is one of {', '.join(FILLS)}")
    return {"shot_id": str(c.get("shot_id") or ""), "mode": mode, "image": str(image), "end_image": str(end) if mode == "flf" else None,
            "prompt": str(c["prompt"]).strip(), "negative": str(c.get("negative") or DEFAULT_NEGATIVE).strip(),
            "width": w, "height": h, "fps": fps, "frames": frames, "seconds": round((frames - 1) / fps, 3), "seed": seed,
            "image_strength": float(c.get("image_strength", 0.7)), "guide_strength": float(c.get("guide_strength", 0.7)),
            "image_compression": int(c.get("image_compression", 18)),
            "image_compression_2": c.get("image_compression_2"),
            "guide_strength_2": float(c.get("guide_strength_2", 1.0)), "tile": int(c.get("tile", 512)),
            "temporal_tile": int(c.get("temporal_tile", 64)), "raw_crf": float(c.get("raw_crf", 10)),
            "raw_out": str(c["raw_out"]), "conform": cf, "sound_out": c.get("sound_out")}


# ---- a take that changes in steps

# A growth, a flowering or a frost asked of a take, and a take between two stills near its end (where it snaps to its end
# still), often changes in steps: one frame differs from the one before it many times more than the frames around it do,
# with almost nothing between (measured 2026-11-30 on one film: a runner's tip swelled into a potato in six jumps 0.2 s
# apart, buds opened into flowers in three, frost arrived with one pop 3.5 s in). A shot may ask for its jumps to be
# blended (motion "blend_steps"): when its clip is cut, each jump becomes a dissolve between the real frames either side of
# it (STEP_HALF_S each way), so every stage shown is the model's and only the jumps between them are softened. A jump is a
# change larger than STEP_FLOOR grey levels and STEP_RATIO times the take's median change, on frames STEP_W wide (av_tools
# counts them on the motion sheet by the same rule).
STEP_RATIO, STEP_FLOOR, STEP_HALF_S, STEP_W = 3.0, 2.0, 0.12, 320


def take_changes(raw, width=STEP_W):
    """How much each frame of a take differs from the one before it (mean grey levels on a copy `width` wide, read the
    way av_tools reads a motion sheet): [i] is frame i + 1 against frame i."""
    import numpy as np
    f = video_facts(raw)
    if not f or f["frames"] < 2 or not f["width"]:
        return []
    h = max(2, int(round(width * f["height"] / f["width"] / 2)) * 2)
    cp = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-i", str(raw), "-an", "-vf", f"scale={width}:{h}:flags=area",
                         "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, timeout=1800)
    a = np.frombuffer(cp.stdout, dtype=np.uint8)
    n = a.size // (width * h * 3)
    rgb = a[:n * width * h * 3].reshape(n, h, width, 3).astype(np.float32)
    g = np.round(rgb @ np.float32([0.299, 0.587, 0.114]))
    return [round(float(x), 3) for x in np.abs(g[1:] - g[:-1]).mean(axis=(1, 2))]


def find_steps(changes, skip=0, ratio=STEP_RATIO, floor=STEP_FLOOR):
    """The frames a take jumps to (frame i differs from frame i - 1 by more than `floor` grey levels and `ratio` times the
    take's median change), after its settle (the first `skip` frames, which its clip leaves out)."""
    rest = sorted(changes[skip:])
    if not rest:
        return []
    lim = max(float(floor), float(ratio) * rest[len(rest) // 2])
    return [i + 1 for i, c in enumerate(changes) if i + 1 > skip and c > lim]


def step_windows(steps, frames, skip=0, half=4):
    """Where each jump is dissolved: [a, b] in take frames, every frame strictly between a and b replaced by a dissolve
    from frame a to frame b. A jump inside the dissolve before it lengthens that one; two dissolves never overlap."""
    out = []
    for s in steps:
        if out and s <= out[-1][1]:
            out[-1][1] = min(frames - 1, max(out[-1][1], s + half - 1))
            continue
        a, b = max(skip, s - half, out[-1][1] if out else 0), min(frames - 1, s + half - 1)
        if b - a >= 2:
            out.append([a, b])
    return out


def colour_args(path):
    """A picture's colour tags as ffmpeg options, so a working copy is read exactly as the take it came from."""
    cp = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                         "stream=color_range,color_space,color_transfer,color_primaries", "-of", "json", str(path)],
                        capture_output=True, text=True, timeout=120)
    try:
        s = (json.loads(cp.stdout).get("streams") or [{}])[0]
    except ValueError:
        s = {}
    out = []
    for key, opt in (("color_range", "-color_range"), ("color_space", "-colorspace"),
                     ("color_transfer", "-color_trc"), ("color_primaries", "-color_primaries")):
        v = str(s.get(key) or "")
        if v and v not in ("unknown", "reserved", "unspecified"):
            out += [opt, v]
    return out


def blend_steps(raw, out_path, skip=0, half=None):
    """A copy of the take with its jumps dissolved (its size, rate, frame count and colour; no sound): what conform cuts
    when the shot asks for blend_steps. The dissolve is made on the take's own picture format (no colour conversion) and
    kept lossless, so every frame outside a dissolve is the take's frame. Returns {"steps", "windows" (take frames),
    "half_frames", "file"}; with no jump found no copy is made ("file" None) and the take is cut as it is."""
    import numpy as np
    f = video_facts(raw)
    if not f or f["frames"] < 3:
        raise ValueError(f"the take has no readable picture: {raw}")
    n, w, h = f["frames"], f["width"], f["height"]
    steps = find_steps(take_changes(raw), skip)
    half = int(half) if half else max(2, int(round(STEP_HALF_S * f["fps"])))
    wins = step_windows(steps, n, skip, half)
    res = {"steps": steps, "windows": wins, "half_frames": half, "file": None}
    if not wins:
        return res
    if w % 2 or h % 2:
        raise ValueError(f"a take of odd size cannot be blended: {w}x{h}")
    size, ends, tags = w * h * 3 // 2, {a: b for a, b in wins}, colour_args(raw)
    dec = subprocess.Popen(["ffmpeg", "-v", "error", "-nostdin", "-i", str(raw), "-an", "-f", "rawvideo", "-pix_fmt", "yuv420p",
                            "-"], stdout=subprocess.PIPE)
    log = tempfile.TemporaryFile()
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "yuv420p", "-s", f"{w}x{h}",
                            "-r", f"{f['fps']:g}", *tags, "-i", "-", "-c:v", "libx264", "-qp", "0", "-preset", "veryfast",
                            "-pix_fmt", "yuv420p", *tags, str(out_path)], stdin=subprocess.PIPE, stderr=log)
    anchor, a, b, written = None, -1, -1, 0
    try:
        for j in range(n):
            buf = dec.stdout.read(size)
            if len(buf) < size:
                break
            if anchor is not None and j < b:                     # inside a dissolve: its far frame is not read yet
                continue
            if anchor is not None and j == b:
                far = np.frombuffer(buf, dtype=np.uint8).astype(np.float32)
                for k in range(a + 1, b):
                    t = (k - a) / (b - a)
                    enc.stdin.write(((1.0 - t) * anchor + t * far + 0.5).astype(np.uint8).tobytes())
                    written += 1
                anchor = None
            enc.stdin.write(buf)
            written += 1
            if j in ends:                                        # a dissolve starts on this frame
                anchor, a, b = np.frombuffer(buf, dtype=np.uint8).astype(np.float32), j, ends[j]
    finally:
        try:
            enc.stdin.close()
        except OSError:
            pass
        enc.wait()
        dec.stdout.close()
        dec.wait()
        log.seek(0)
        err = log.read().decode("utf-8", "replace")
        log.close()
    made = video_facts(out_path) if enc.returncode == 0 and Path(out_path).is_file() else None
    if written != n or not made or made["frames"] != n:
        raise ValueError(f"the take's jumps were not blended ({written} of {n} frames written): {err.strip()[-300:]}")
    res["file"] = str(out_path)
    return res


# ---- a take shorter than its shot

# On this PC a take runs about 4 s at 30 fps; a shot that the words make longer than its take holds the take's last frame
# for the rest ("hold"), which is right when the action has come to rest and reads as the picture stopping when it has not
# (2026-11-30, one film: buds opening stopped dead for 3 s; a camera drifting toward a plant stopped a second before its
# cut). A shot may ask for its take to be slowed instead (motion "fill": "slow"): the take's own frames from its settle on,
# their clock stretched until they span the shot, and the frames between them made by motion interpolation at the film's
# rate, so every frame of the shot moves, more slowly than the take did (its speed is recorded). Slowed to 0.8 and to 0.58
# of their speed, a camera drift through stirring leaves and a bloom came out without a held frame or a visible seam on
# the frames looked at close (same day; nobody has watched them play); a gesture or a walk slowed looks slowed. Which one
# a shot gets is the director's choice (manual 04).
FILLS = ("hold", "slow")
SLOW_INTERP = "minterpolate=fps={fps}:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1"


def slow_take(raw, out_path, room_f, skip=0, fps=FPS):
    """A working copy of the take from its settle on, slowed so that its motion spans room_f frames at the film's rate and
    ends on the take's own last frame: lossless, at the take's size and colour, no sound, exactly room_f frames. Returns
    {"file", "frames", "speed"}: speed is the take's own motion over the room (under 1: slowed). A take that already fills
    the room is not copied (file None)."""
    raw, out_path = Path(raw), Path(out_path)
    f = video_facts(raw)
    rep = take_rate(f["fps"], fps) if f else None
    if not f or rep is None or f["frames"] < skip + 3:
        raise ValueError(f"the take cannot be slowed (no picture, or a rate that does not divide the film's): {raw}")
    have = (f["frames"] - skip) * rep                            # the take's motion in film frames at its own speed
    room_f = int(room_f)
    if have >= room_f:
        return {"file": None, "frames": None, "speed": 1.0}
    # the take's last frame placed on the room's last frame. The interpolation stops one source frame short of its
    # input's end (measured: 178 frames for 180 asked, 892 for 900), so the last frame is first held a few times there
    k = (room_f - 1) / ((f["frames"] - skip - 1) * rep)
    tags = colour_args(raw)
    vf = (f"trim=start_frame={skip},setpts=PTS-STARTPTS,tpad=stop=4:stop_mode=clone,setpts={k:.6f}*PTS,"
          + SLOW_INTERP.format(fps=int(fps)))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    cp = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", "-i", str(raw), "-an", "-vf", vf, "-frames:v", str(room_f),
                         "-c:v", "libx264", "-qp", "0", "-preset", "veryfast", "-pix_fmt", "yuv420p", *tags, str(out_path)],
                        capture_output=True, text=True, timeout=3600)
    made = video_facts(out_path) if cp.returncode == 0 and out_path.is_file() else None
    if not made or made["frames"] < 2 or take_rate(made["fps"], fps) != 1:
        raise ValueError("the take could not be slowed: " + ((cp.stderr or "").strip()[-300:] or f"got {made}"))
    return {"file": str(out_path), "frames": made["frames"], "speed": round(have / room_f, 3)}


# ---- the clip the edit places

def conform(raw, out_path, width, height, shot_s, lead_hold_s=0.0, handle_s=HANDLE_S, fps=FPS, crf=12, finish=None,
            skip_frames=None, blend=False, fill="hold"):
    """The take made into the one file its shot plays: handle, lead hold, motion, tail hold, handle, at width x height and the
    film's fps, with no sound. finish is the strength of the light sharpening after the enlargement (FINISH_UNSHARP when
    None, 0 for none); skip_frames how many of the take's first frames are left out (SETTLE_FRAMES when None); blend: the
    take's jumps dissolved first (blend_steps, above); fill: what a take shorter than its shot does after its motion,
    "hold" its last frame or be "slow"ed to fill the shot (slow_take, above). Returns its facts; raises ValueError when the
    take cannot serve (no picture, a frame rate that does not divide the film's, no room)."""
    raw, out_path = Path(raw), Path(out_path)
    f = video_facts(raw)
    skip = SETTLE_FRAMES if skip_frames is None else max(0, int(skip_frames))
    if not f or f["frames"] < skip + 2:
        raise ValueError(f"the take has no readable picture, or fewer than {skip + 2} frames: {raw}")
    rep = take_rate(f["fps"], fps)
    if rep is None:
        raise ValueError(f"the take runs at {f['fps']:g} fps and the film at {fps} fps: a clip is generated at the film's own "
                         "rate or a whole fraction of it, never converted")
    fill = str(fill or "hold").strip().lower()
    if fill not in FILLS:
        raise ValueError(f"fill is one of {', '.join(FILLS)}, not {fill!r}")
    shot_f = int(math.ceil(float(shot_s) * fps - 1e-6))
    lead_f, hf = int(round(float(lead_hold_s) * fps)), int(round(float(handle_s) * fps))
    if shot_f < 2 or lead_f < 0 or hf < 0:
        raise ValueError(f"shot_s {shot_s}, lead_hold_s {lead_hold_s} and handle_s {handle_s} give no clip")
    if lead_f >= shot_f:
        raise ValueError(f"a lead hold of {lead_hold_s} s leaves the motion no time in a shot of {shot_s} s")
    room_f = shot_f - lead_f
    slow = fill == "slow" and (f["frames"] - skip) * rep < room_f
    finish = FINISH_UNSHARP if finish is None else max(0.0, min(1.5, float(finish)))
    sharp = f"unsharp=5:5:{finish:g}:5:5:0.0," if finish > 0 else ""
    total_f = hf + shot_f + hf
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = out_path.with_name(out_path.stem + ".conform-tmp" + out_path.suffix)
    work = Path(tempfile.mkdtemp(prefix=out_path.stem + ".work-", dir=str(out_path.parent))) if blend or slow else None
    blended = slowed = None
    try:
        blended = blend_steps(raw, work / "blended.mp4", skip) if blend else None
        src = Path(blended["file"]) if blended and blended["file"] else raw
        c_skip, c_rep, c_frames = skip, rep, f["frames"]
        if slow:                                                 # the take, slowed until its motion fills the shot
            slowed = slow_take(src, work / "slowed.mp4", room_f, skip, fps)
            src, c_skip, c_rep, c_frames = Path(slowed["file"]), 0, 1, slowed["frames"]
        usable = c_frames - c_skip                               # the take from where it has left its given first frame
        motion_f = min(usable * c_rep, room_f)                   # in the film's frames
        tail_f = room_f - motion_f
        # each of the take's frames shown rep times (exact: the rates divide), then the holds; -frames:v ends the file
        twos = f"fps={fps}," if c_rep > 1 else ""
        vf = (f"trim=start_frame={c_skip}:end_frame={c_skip + int(math.ceil(motion_f / c_rep))},setpts=PTS-STARTPTS,{twos}"
              f"scale={int(width)}:{int(height)}:force_original_aspect_ratio=increase:flags=lanczos,crop={int(width)}:{int(height)},"
              f"{sharp}tpad=start={hf + lead_f}:start_mode=clone:stop={tail_f + hf + c_rep + 1}:stop_mode=clone,format=yuv420p")
        cp = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-an", "-vf", vf, "-frames:v", str(total_f),
                             "-r", str(fps), "-c:v", "libx264", "-crf", str(crf), "-preset", "medium", "-g", str(max(1, fps // 2)),
                             "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(tmp)], capture_output=True, text=True,
                            timeout=3600)
    finally:
        if work is not None:
            shutil.rmtree(work, ignore_errors=True)
    made = video_facts(tmp) if cp.returncode == 0 and tmp.is_file() else None
    if not made or made["frames"] != total_f or made["has_sound"] or (made["width"], made["height"]) != (int(width), int(height)):
        try:
            tmp.unlink()
        except OSError:
            pass
        raise ValueError("ffmpeg did not make the clip: " + ((cp.stderr or "").strip()[-400:] or f"got {made}, wanted {total_f} frames"))
    os.replace(tmp, out_path)
    return {"out": str(out_path), "width": int(width), "height": int(height), "fps": fps, "frames": total_f,
            "handle_s": round(hf / fps, 3), "lead_hold_s": round(lead_f / fps, 3), "motion_s": round(motion_f / fps, 3),
            "tail_hold_s": round(tail_f / fps, 3), "shot_s": round(shot_f / fps, 3), "file_s": round(total_f / fps, 3),
            "src_start_s": round(hf / fps, 3), "frames_shown_each": c_rep, "finish_unsharp": finish,
            "take_frames_skipped": skip,
            "motion_cut_s": round(max(0, usable * c_rep - motion_f) / fps, 3), "raw_size": [f["width"], f["height"]],
            **({"blend": True, "steps_blended": blended["steps"], "blend_windows": blended["windows"]} if blend else {}),
            # asked to fill: the speed it was slowed to (1.0 when the take already filled the shot), and the take's own
            # motion before it was slowed
            **({"fill": "slow", "speed": slowed["speed"] if slowed else 1.0,
                "take_motion_s": round((f["frames"] - skip) * rep / fps, 3)} if fill == "slow" else {})}


def take_sound(raw, out_path):
    """The take's own sound as a 48 kHz stereo WAV (the sound LTX made with the picture); None when the take has none."""
    f = video_facts(raw)
    if not f or not f["has_sound"]:
        return None
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    cp = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(raw), "-vn", "-ac", "2", "-ar", "48000", "-c:a", "pcm_s16le",
                         str(out_path)], capture_output=True, text=True, timeout=600)
    return str(out_path) if cp.returncode == 0 and out_path.is_file() else None


# ---- the jobs

def gpu_mb():
    try:
        cp = subprocess.run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"], capture_output=True,
                            text=True, timeout=10, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return int(cp.stdout.splitlines()[0].strip())
    except Exception:  # noqa: BLE001  (no reading is no reading)
        return None


def run_prompt(proc, port, graph, timeout):
    """Queue one graph and wait for it; (history entry, error text, the card's highest reading in MB)."""
    status, js = iw.http(port, "POST", "/prompt", {"prompt": graph, "client_id": uuid.uuid4().hex}, timeout=60)
    if status != 200 or not isinstance(js, dict) or not js.get("prompt_id"):
        return None, "ComfyUI refused the workflow: " + json.dumps(js, ensure_ascii=False)[:1500], None
    pid, t0, peak, last = js["prompt_id"], time.time(), 0, 0.0
    while time.time() - t0 < timeout:
        if proc.poll() is not None:
            return None, f"ComfyUI stopped while making the clip (exit {proc.returncode})", peak or None
        if time.time() - last > 5:
            peak, last = max(peak, gpu_mb() or 0), time.time()
        try:
            _s, hist = iw.http(port, "GET", f"/history/{pid}", timeout=30)
        except OSError:
            hist = None
        entry = (hist or {}).get(pid) if isinstance(hist, dict) else None
        st = (entry or {}).get("status") or {}
        if entry and (st.get("completed") or st.get("status_str") in ("success", "error")):
            if st.get("status_str") == "error":
                msgs = [m[1] for m in st.get("messages") or [] if isinstance(m, list) and len(m) == 2 and m[0] == "execution_error"]
                e = msgs[0] if msgs else {}
                return None, (f"{e.get('node_type')}: {e.get('exception_type')}: {e.get('exception_message')}".strip()
                              if e else "ComfyUI reported an error")[:1500], peak or None
            return entry, None, peak or None
        time.sleep(2.0)
    return None, f"no clip after {int(timeout)} s", peak or None


def op_check(job):
    root, comfy, models_dir = iw.locate(job)
    res = {"ok": False, "engine": ENGINE, "root": str(root), "python": sys.executable, "comfyui": iw.comfy_version(comfy),
           "ffmpeg": bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))}
    if not (comfy / "main.py").is_file():
        res["error"] = f"no ComfyUI\\main.py under {root} (the portable folder that holds python_embeded and ComfyUI)"
        return res
    try:
        import torch
        res.update({"torch": torch.__version__, "cuda": torch.cuda.is_available()})
        if torch.cuda.is_available():
            p = torch.cuda.get_device_properties(0)
            res.update({"gpu": p.name, "vram_gb": round(p.total_memory / 1024 ** 3, 1)})
    except Exception as e:  # noqa: BLE001
        res["error"] = f"torch: {type(e).__name__}: {e} (run this with the portable's python_embeded\\python.exe)"
        return res
    _names, files = model_files(job, models_dir)
    res["models"] = {k: {"file": str(f), "present": f.is_file(), "gb": round(f.stat().st_size / 1e9, 2) if f.is_file() else None}
                     for k, f in files.items()}
    missing = [k for k, v in res["models"].items() if not v["present"]]
    if not res.get("cuda"):
        res["error"] = "CUDA is not available to this torch"
        return res
    if not res["ffmpeg"]:
        res["error"] = "ffmpeg and ffprobe are not on PATH: the clip the edit places is made with them"
        return res
    res["ok"] = not missing
    if missing:
        res["error"] = "model files missing: " + ", ".join(f"{k} ({res['models'][k]['file']})" for k in missing)
    if job.get("probe"):
        work = Path(tempfile.mkdtemp(prefix="awl-video-"))
        proc = log = None
        try:
            port, t0 = iw.free_port(), time.time()
            proc, log = iw.start(comfy, work, port)
            stats, err = iw.wait_ready(proc, port, float(job.get("start_timeout") or 300))
            if err:
                res.update({"ok": False, "error": err, "log_tail": iw.tail(work)})
                return res
            res["system"] = {"comfyui": (stats.get("system") or {}).get("comfyui_version")}
            absent = []
            for n in NODES:
                status, js = iw.http(port, "GET", f"/object_info/{n}", timeout=30)
                if status != 200 or not isinstance(js, dict) or n not in js:
                    absent.append(n)
            res["nodes_missing"] = absent
            if absent:
                res.update({"ok": False, "error": "this ComfyUI lacks a node the LTX 2.5 workflow needs: " + ", ".join(absent)})
            res["start_s"] = round(time.time() - t0, 1)
        finally:
            iw.stop(proc, log)
            shutil.rmtree(work, ignore_errors=True)
    return res


def op_generate(job):
    root, comfy, models_dir = iw.locate(job)
    names, files = model_files(job, models_dir)
    other = {k: v for k, v in names.items() if v != MODELS[k][1]}
    if other:       # the tested model files only: a GGUF build fills RAM here, another precision is the user's decision
        return {"ok": False, "error": "a job cannot swap LTX 2.5's model files (the int8 files in this worker's MODELS are the "
                                      "ones measured on this PC; a GGUF build is stopped by the memory guard)", "models": other}
    missing = [str(f) for f in files.values() if not f.is_file()]
    if missing:
        return {"ok": False, "error": "model files missing: " + "; ".join(missing)}
    raw = job.get("clips") or []
    if len(raw) != 1:
        return {"ok": False, "error": f"one clip per job (a failure costs one clip, never a batch): this job has {len(raw)}"}
    try:
        c = normalise(raw[0])
    except ValueError as e:
        return {"ok": False, "error": str(e)}
    if not (shutil.which("ffmpeg") and shutil.which("ffprobe")):
        return {"ok": False, "error": "ffmpeg and ffprobe are not on PATH"}
    asks = round(c["width"] * c["height"] / 1e6 * c["frames"], 1)
    budget = float(job.get("max_megapixel_frames") or MAX_MP_FRAMES)
    if asks > budget:
        return {"ok": False, "megapixel_frames": asks, "budget": budget,
                "error": f"this take asks {asks:g} megapixel-frames ({c['frames']} frames at {c['width']}x{c['height']}) and this "
                         f"PC's RAM carries {budget:g} (measured): make it shorter, smaller, or at {FPS // 2} fps shown twice"}
    work = Path(tempfile.mkdtemp(prefix="awl-video-"))
    proc = log = lease = None
    res = {k: c[k] for k in ("shot_id", "mode", "image", "end_image", "width", "height", "fps", "frames", "seconds", "seed",
                             "prompt", "negative", "raw_out")}
    res["megapixel_frames"] = asks
    ans, t_all = {"ok": False, "engine": ENGINE, "precision": "int8", "models": names, "clips": [res]}, time.time()
    try:
        for d in ("in", "out", "tmp", "user"):
            (work / d).mkdir(parents=True, exist_ok=True)
        first_name = "first" + Path(c["image"]).suffix.lower()
        shutil.copyfile(c["image"], work / "in" / first_name)
        last_name = None
        if c["end_image"]:
            last_name = "last" + Path(c["end_image"]).suffix.lower()
            shutil.copyfile(c["end_image"], work / "in" / last_name)
        reserve = job.get("reserve_vram_gb")
        extra = ([] if reserve in (None, 0) else ["--reserve-vram", str(reserve)]) + list(job.get("comfy_args") or ())
        if "--cpu" not in extra:
            import gpu_lease
            v = gpu_lease.vram()
            need = job.get("gpu_need_mb")
            if need is None:
                need = int(v["total_mb"] - max(float(reserve or 0) * 1024, 1024)) if v else 0
            wait = job.get("gpu_wait_s")
            lease = gpu_lease.acquire("ltx", need_mb=int(need), wait_s=None if wait is None else float(wait),
                                      note=f"{ENGINE}: {c['frames']} frames, {c['width']}x{c['height']}",
                                      expected_s=expected_s(c["width"], c["height"], c["frames"]))
            ans["gpu_lease"] = lease.info
        port = iw.free_port()
        proc, log = iw.start(comfy, work, port, extra)
        stats, err = iw.wait_ready(proc, port, float(job.get("start_timeout") or 300))
        if err:
            ans.update({"error": err, "log_tail": iw.tail(work)})
            return ans
        ans["comfyui"] = (stats.get("system") or {}).get("comfyui_version")
        t0 = time.time()
        entry, err, peak = run_prompt(proc, port, build_graph(c, names, first_name, last_name), float(job.get("timeout") or 3600))
        res["generate_s"], res["gpu_peak_mb"] = round(time.time() - t0, 1), peak
        if err:
            res.update({"ok": False, "error": err})
            ans.update({"error": err, "log_tail": iw.tail(work)})
            return ans
        files_ = [it for o in (entry.get("outputs") or {}).values() for items in o.values() if isinstance(items, list)
                  for it in items if isinstance(it, dict) and "filename" in it]
        src = work / "out" / (files_[0].get("subfolder") or "") / files_[0]["filename"] if files_ else None
        if src is None or not src.is_file():
            res.update({"ok": False, "error": "ComfyUI finished without a clip file"})
            ans["error"] = res["error"]
            return ans
        dest = Path(c["raw_out"])
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(src), str(dest))
    except Exception as e:  # noqa: BLE001
        ans.update({"error": f"{type(e).__name__}: {e}", "trace": traceback.format_exc()[-1500:]})
        return ans
    finally:
        try:
            iw.stop(proc, log)       # ComfyUI has stopped (its GPU memory is free again): the lease goes with it
        finally:
            if lease is not None:
                lease.release()
            if job.get("log_out"):
                try:
                    Path(job["log_out"]).parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(work / "comfyui.log", job["log_out"])
                except OSError:
                    pass
            shutil.rmtree(work, ignore_errors=True)
    # the card is free again: what follows is ffmpeg only
    facts = video_facts(dest)
    res.update({"raw_sha256": sha256_file(dest), "raw_bytes": dest.stat().st_size, "raw": facts})
    if not facts or facts["frames"] != c["frames"] or (facts["width"], facts["height"]) != (c["width"], c["height"]):
        res.update({"ok": False, "error": f"the take is not what was asked: {facts} for {c['frames']} frames at "
                                          f"{c['width']}x{c['height']}"})
        ans["error"] = res["error"]
        return ans
    try:
        if c["conform"]:
            cf = c["conform"]
            still = video_facts(c["image"]) or {}       # the clip is the size of its still: the pictures around it are
            res["conform"] = conform(dest, cf["out"], cf.get("width") or still.get("width") or c["width"],
                                     cf.get("height") or still.get("height") or c["height"],
                                     cf["shot_s"], cf.get("lead_hold_s") or 0.0, cf.get("handle_s", HANDLE_S), FPS,
                                     finish=cf.get("finish"), skip_frames=settle_frames(c["mode"], cf.get("skip_frames")),
                                     blend=bool(cf.get("blend_steps")), fill=cf.get("fill") or "hold")
            res["file_sha256"] = sha256_file(cf["out"])
        if c["sound_out"]:
            res["sound_out"] = take_sound(dest, c["sound_out"])
            if res["sound_out"]:
                res["sound_sha256"] = sha256_file(res["sound_out"])
    except (ValueError, OSError, subprocess.SubprocessError) as e:
        res.update({"ok": False, "error": f"the take was made and kept ({dest}); its clip was not: {e}"})
        ans["error"] = res["error"]
        ans["seconds"] = round(time.time() - t_all, 1)
        return ans
    res["ok"] = True
    ans.update({"ok": True, "model_bytes": {k: f.stat().st_size for k, f in files.items()}, "seconds": round(time.time() - t_all, 1)})
    return ans


def op_conform(job):
    for k in ("raw", "out", "width", "height", "shot_s"):
        if job.get(k) in (None, ""):
            return {"ok": False, "error": f"conform needs {k} (raw, out, width, height, shot_s; lead_hold_s, handle_s, fps, "
                                          "mode, skip_frames, blend_steps and fill optional)"}
    if not Path(str(job["raw"])).is_file():
        return {"ok": False, "error": f"the take was not found: {job['raw']}"}
    try:
        facts = conform(job["raw"], job["out"], job["width"], job["height"], job["shot_s"], job.get("lead_hold_s") or 0.0,
                        job.get("handle_s", HANDLE_S), int(job.get("fps") or FPS), finish=job.get("finish"),
                        skip_frames=settle_frames(str(job.get("mode") or "i2v"), job.get("skip_frames")),
                        blend=bool(job.get("blend_steps")), fill=job.get("fill") or "hold")
    except (ValueError, OSError, subprocess.SubprocessError) as e:
        return {"ok": False, "error": str(e)}
    res = {"ok": True, "engine": ENGINE, "conform": facts, "raw": str(job["raw"]), "raw_sha256": sha256_file(job["raw"]),
           "file_sha256": sha256_file(job["out"])}
    if job.get("sound_out"):
        res["sound_out"] = take_sound(job["raw"], job["sound_out"])
    return res


def main():
    if len(sys.argv) != 2:
        iw.out({"ok": False, "error": "usage: video_worker.py <job.json>"}, 2)
    try:
        job = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        iw.out({"ok": False, "error": f"job file: {e}"}, 2)
    op = {"check": op_check, "generate": op_generate, "conform": op_conform}.get(job.get("op"))
    if op is None:
        iw.out({"ok": False, "error": f"unknown op {job.get('op')!r} (check | generate | conform)"}, 2)
    gate, sc = None, None
    if job.get("op") == "generate":
        # Before ComfyUI starts: the job names its run and video, its clip a clip shot of the checked shot plan carrying
        # that shot's motion prompt, made from that shot's own recorded still (static_core.media_gate).
        try:
            sc = iw.studio()
            gate = sc.media_gate(job, "clips", engine=ENGINE)
        except Exception as e:  # noqa: BLE001
            iw.out({"ok": False, "error": f"Static Studio gate unavailable: {type(e).__name__}: {e}"}, 2)
        if not gate["ok"]:
            iw.out({"ok": False, "error": "Static Studio: this clip cannot be generated yet (fix the plan, not the gate).",
                    "issues": gate["issues"]}, 2)
    tracked_cut = job.get("op") == "conform" and job.get("run") and job.get("video") and job.get("shot_id")
    if tracked_cut:
        # a kept take cut again for its shot (no GPU): the take on record, to the clip's own place, at the edit plan's length
        try:
            sc = iw.studio()
            found = sc.clip_conform_issues(job)
        except Exception as e:  # noqa: BLE001
            iw.out({"ok": False, "error": f"Static Studio gate unavailable: {type(e).__name__}: {e}"}, 2)
        if found:
            iw.out({"ok": False, "error": "Static Studio: this take cannot be cut for its shot (fix the job, not the gate).",
                    "issues": found}, 2)
    try:
        res = op(job)
    except Exception as e:  # noqa: BLE001
        iw.out({"ok": False, "error": f"{type(e).__name__}: {e}", "trace": traceback.format_exc()[-1500:]}, 1)
    if job.get("op") == "generate" and gate and not gate.get("untracked") and res.get("clips") and res["clips"][0].get("raw_sha256"):
        # The take exists: it is recorded at its shot's own place whether or not its clip was cut (a take may be made before
        # the edit is timed, and a take whose cut failed is still the take). Which shot, from which still, under which
        # direction revision.
        r, rec = res["clips"][0], gate["records"][0]
        entry = {"out": rec["clip"], **rec, "engine": ENGINE, "precision": "int8", "comfyui": res.get("comfyui"),
                 "models": res.get("models"), "model_bytes": res.get("model_bytes"), "mode": r["mode"],
                 "submitted_prompt": r["prompt"],
                 "submitted_prompt_sha256": hashlib.sha256(r["prompt"].encode("utf-8")).hexdigest(),
                 "negative": r["negative"], "seed": r["seed"], "size": [r["width"], r["height"]], "fps": r["fps"],
                 "frames": r["frames"], "seconds": r["seconds"], "megapixel_frames": r.get("megapixel_frames"),
                 "raw": str(Path(r["raw_out"]).resolve()), "raw_sha256": r["raw_sha256"],
                 "generate_s": r.get("generate_s"), "gpu_peak_mb": r.get("gpu_peak_mb"),
                 **({"conform": r["conform"], "file_sha256": r["file_sha256"]} if r.get("conform") else {}),
                 **({"sound": r["sound_out"], "sound_sha256": r.get("sound_sha256")} if r.get("sound_out") else {})}
        try:
            res["provenance"] = sc.record_media(gate["run"], gate["video"], "clips", [entry])
        except Exception as e:  # noqa: BLE001
            res.update({"ok": False, "error": f"the take was made and kept ({r['raw_out']}); its record was not written: "
                                              f"{type(e).__name__}: {e}"})
    if tracked_cut and res.get("ok"):
        try:
            res["provenance"] = sc.record_clip_conform(job["run"], job["video"], job["shot_id"], res)
        except Exception as e:  # noqa: BLE001
            res.update({"ok": False, "error": f"the clip was made again but its record was not updated: {type(e).__name__}: {e}"})
    iw.out(res, 0 if res.get("ok") else 1)


if __name__ == "__main__":
    main()
