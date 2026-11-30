#!/usr/bin/env python3
"""image_worker.py - FLUX 3 Image Klein (int8) for Static Studio: a video's stills made on this PC.

Run by the /create-video agents (manual 04) with the Python of a ComfyUI Windows portable install (AWL_IMAGE_PYTHON: a .cmd that
runs its python_embeded\\python.exe inside the memory guard) and that install's folder (AWL_IMAGE_ROOT: the folder that holds
python_embeded and ComfyUI). One job file per call. It starts a private headless ComfyUI on a free 127.0.0.1 port (no browser, no
custom nodes, no partner nodes and no internet for the frontend, nothing pinned in RAM, no metadata in the PNGs), sends every image of
the job as an API workflow, moves the PNGs to their paths, stops ComfyUI and prints one JSON object on its last stdout line.

Jobs:
  check    : the install (ComfyUI and its version, torch, CUDA, the GPU) and the four model files; "probe": true also starts ComfyUI
             and asks it for every node the workflow uses
  generate : run, video, purpose (shots | treatment_preview | thumbnail | promise | look_trial; default shots) and images [{shot_id, prompt, out, width,
             height, seed, steps, upsample, refs, content_note, on_caption_refused}] -> one PNG each, with the caption the image
             model got. The upsampler's caption is checked against the approved prompt before anything is drawn from it
             (static_core.caption_issues: an added child, people or written text the prompt has none of, a content flag or
             excluded theme, or a caption that keeps under half of the prompt): a refused caption is never drawn (the item
             fails; on_caption_refused "draw_request" draws the approved prompt itself instead). A job cannot swap the model
             files. Every still is recorded with what the image model was given (submitted_prompt), its seed, references
             (with their hashes) and model files. Refused before ComfyUI
             starts unless Static Studio's production gate passes (static_core.media_gate: the direction locked and current, the
             beat map and shot plan checked, each prompt carrying its shot's approved frame_prompt); each film still made is
             recorded with its shot, beat and direction revision (60-visuals/video-NN/stills-provenance.json)
             (optional job keys: alpha, models, timeout_per_image, start_timeout, reserve_vram_gb: the GPU memory ComfyUI leaves
             unused, default 5, 0 for none; comfy_args: extra ComfyUI flags; log_out: a path ComfyUI's log is copied to;
             gpu_wait_s: a cap on the GPU wait, none by default, and gpu_need_mb: the GPU lease below)

Each image runs in two stages in the same ComfyUI: the upsampler writes the caption, every model is unloaded (POST /free), then the
image model draws it. ComfyUI's dynamic VRAM otherwise keeps the upsampler staged next to the text encoder and the transformer: on a
16 GB PC that reserved about 15.8 GB of commit for a 1 MP image (measured 2026-11-06; 14.1 GB in two stages, 15.3 GB for 1216x2160
with a reference; RAM itself stays mostly free). That commit is the GPU memory itself (Windows charges it to the process), so the
worker also holds 5 GB of VRAM back (reserve_vram_gb): 11.8 GB for caption plus image at 1216x2160, no slower. ComfyUI's classic loader
(--disable-dynamic-vram) fills real RAM instead and was stopped by the memory guard. The same seed gives the same pixels again, in one
process or another, whatever is held back.

While its ComfyUI runs, a generate job holds the PC's GPU lease (gpu_lease.py, next to this file), so the PC's other GPU users make
room: it declares the card's memory less what ComfyUI holds back (reserve_vram_gb, at least 1 GB) and how long it expects to hold
the card (FLUX_EXPECTED_S per image, measured), waits as long as whoever holds the card warrants (gpu_lease.py: an earlier GPU job
until it ends, a recorder while it lets its Whisper go, memory held by another program only briefly; gpu_wait_s caps
it), said on stderr, then goes ahead with the same model and precision; stop() lets it go, also after an error. The answer's
gpu_lease says what it waited for and the card's size.

The workflow is the one of ComfyUI's own FLUX 3 Image Klein templates (comfyui-workflow-templates 0.11.101:
image_flux3_klein_distilled_t2i and image_flux3_klein_distilled_image_edit): UNETLoader (the int8 transformer), CLIPLoader type flux3
(the int8 Qwen3-VL-4B text encoder, and the w4a8 prompt upsampler), VAELoader (flux2-vae), the upsampler as TextGenerateV2 with Black
Forest Labs' own system prompts (flux3_upsampler_prompts.json) and decoding (greedy, presence penalty 1.5 for text-to-image and 0 for
edits, at most 3584 tokens: flux3/pup.py), ReferenceMultiLatent (each reference at 1 MP) for edits, EmptyFlux2LatentImage at the asked
size, KSampler (16 steps, cfg 1, euler, simple). "alpha" sets the timestep shift through ModelSamplingFlux (16 is the reference code's
value since 2026-10-17, flux3/pipeline.py; 6.93 is ComfyUI's built-in launch value); null leaves ComfyUI's own. The upsampler sees
each reference as the reference code prepares it (RGB over white, LANCZOS to its pixel budget, JPEG q92); a transparent reference is
put on white for the image model as well.
"""
import hashlib
import json
import math
import os
import random
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import traceback
import urllib.error
import urllib.request
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
MODELS = {"unet": ("diffusion_models", "flux3-image-klein-int8-convrot.safetensors"),
          "text_encoder": ("text_encoders", "qwen3vl_4b_int8_convrot.safetensors"),
          "vae": ("vae", "flux2-vae.safetensors"),
          "upsampler": ("text_encoders", "qwen3.5_9b_flux3_prompt_upsampler_w4a8.safetensors")}
NODES = ("UNETLoader", "CLIPLoader", "VAELoader", "CLIPTextEncode", "TextGenerateV2", "PreviewAny", "EmptyFlux2LatentImage",
         "ModelSamplingFlux", "KSampler", "VAEDecode", "SaveImage", "LoadImage", "ReferenceMultiLatent", "ConditioningZeroOut")
MAX_REFS = 10
EDGE_MULTIPLE, MIN_EDGE, MAX_EDGE = 16, 64, 4096
STEPS, SAMPLER, SCHEDULER = 16, "euler", "simple"
# Windows (WDDM) counts a program's GPU memory against its commit one to one (a 6 GB CUDA tensor = +6.0 GB, measured 2026-11-06), so
# GPU room ComfyUI leaves unused is commit other programs keep. 5 GB held back: a 1216x2160 image peaked at 11.8 GB instead of about
# 15 GB, with the same speed and the same pixels (dynamic VRAM streams the rest from the mapped model files).
RESERVE_VRAM_GB = 5
# How long one image holds the card, for the others' wait (gpu_lease expected_s): 26-48 s per 1280x720 image, caption
# included, on this PC's RTX 3060 (2026-11-24); 60 s for ComfyUI's start; a larger canvas takes longer in proportion.
FLUX_EXPECTED_S, FLUX_START_S = 45.0, 60.0


def flux_expected_s(imgs):
    return FLUX_START_S + sum(FLUX_EXPECTED_S * max(1.0, im["width"] * im["height"] / (1280 * 720)) for im in imgs)
UPSAMPLER_TOKENS = 3584
PRESENCE = {"t2i": 1.5, "i2i": 0.0}
I2I_SCAFFOLD = "Reference images follow in order (the first image, the second image, ...).\nUser request: {instruction}\nOutput the caption."
REF_MULTIPLE = 32
REF_PIXELS = {1: 1024 * 1024, 2: 724 * 724}          # three or more references: 512 x 512 each (flux3/pup.py)
ASPECTS = ((1, 1), (4, 5), (5, 4), (3, 4), (4, 3), (2, 3), (3, 2), (9, 16), (16, 9), (1, 2), (2, 1), (9, 21), (21, 9))
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))   # 127.0.0.1 only: never through a proxy
ENGINE = "flux3-image-klein-int8"
# Set by main() for a gated job: (approved request, the upsampler's caption, the item's content note) -> the issues of what the
# caption adds that the approved prompt does not ask for (static_core.caption_issues). A refused caption is never drawn.
CAPTION_CHECK = None
CAPTION_ACCEPT = None        # static_core.caption_acceptance: a stopped caption drawn on the director's reason
PEOPLE_QUESTION = None       # static_core.people_question: what the still's content look must answer
_GPU = {}                 # the running ComfyUI's GPU lease: start() takes it, stop() lets it go


def out(obj, code=0):
    s = json.dumps(obj, ensure_ascii=False)
    try:
        s.encode(sys.stdout.encoding or "utf-8")
    except (UnicodeEncodeError, LookupError):
        # a pipe or file in Windows' code page cannot hold every character a caption may carry (2026-11-24: an
        # upsampler caption with a block character lost a whole answer): the same JSON, escaped, never a crash
        s = json.dumps(obj, ensure_ascii=True)
    print(s, flush=True)
    sys.exit(code)


def locate(job):
    """(portable root, its ComfyUI folder, the models folder)."""
    root = Path(job.get("root") or os.environ.get("AWL_IMAGE_ROOT") or Path(sys.executable).resolve().parent.parent)
    return root, root / "ComfyUI", root / "ComfyUI" / "models"


def model_files(job, models_dir):
    names = {k: v[1] for k, v in MODELS.items()}
    names.update({k: v for k, v in (job.get("models") or {}).items() if k in MODELS and v})
    return names, {k: models_dir / MODELS[k][0] / names[k] for k in MODELS}


def comfy_version(comfy):
    try:
        m = re.search(r"__version__\s*=\s*['\"]([^'\"]+)", (comfy / "comfyui_version.py").read_text(encoding="utf-8"))
        return m.group(1) if m else None
    except OSError:
        return None


# ---- the private ComfyUI

def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def gpu_take(gpu):
    """The PC's GPU lease for this ComfyUI (gpu_lease.py, next to this file): FLUX 3 Klein declares the card's memory less the
    part ComfyUI holds back (reserve_vram_gb, at least 1 GB for the desktop), or the job's gpu_need_mb."""
    here = str(HERE)
    if here not in sys.path:
        sys.path.insert(0, here)     # ComfyUI's embedded Python does not put the script's folder on sys.path
    import gpu_lease
    need = gpu.get("need_mb")
    if need is None:
        v = gpu_lease.vram()
        need = int(v["total_mb"] - max(float(gpu.get("reserve_gb") or 0) * 1024, 1024)) if v else 0
    wait = gpu.get("wait_s")
    return gpu_lease.acquire("flux", need_mb=int(need), wait_s=None if wait is None else float(wait),
                             note=str(gpu.get("note") or ENGINE), expected_s=gpu.get("expected_s"))


def start(comfy, work, port, extra=(), gpu=None):
    if gpu is not None:              # the GPU lease first (gpu_take): held while this ComfyUI runs, let go by stop()
        _GPU["lease"] = gpu_take(gpu)
    for d in ("in", "out", "tmp", "user"):
        (work / d).mkdir(parents=True, exist_ok=True)
    log = open(work / "comfyui.log", "w", encoding="utf-8", errors="replace")
    env = {**os.environ, "SSLKEYLOGFILE": "", "HF_HUB_OFFLINE": "1", "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"}
    cmd = [sys.executable, "-s", str(comfy / "main.py"), "--listen", "127.0.0.1", "--port", str(port), "--disable-auto-launch",
           "--disable-all-custom-nodes", "--offline", "--disable-pinned-memory", "--disable-metadata",
           "--output-directory", str(work / "out"), "--input-directory", str(work / "in"), "--temp-directory", str(work / "tmp"),
           "--user-directory", str(work / "user"), "--database-url", "sqlite:///:memory:", *[str(x) for x in extra]]
    proc = subprocess.Popen(cmd, cwd=str(comfy), stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, env=env,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    return proc, log


def http(port, method, path, body=None, timeout=30):
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", data=data, method=method, headers={"Content-Type": "application/json"})
    try:
        with OPENER.open(req, timeout=timeout) as r:
            raw = r.read().decode("utf-8", "replace")
            status = r.status
    except urllib.error.HTTPError as e:
        status, raw = e.code, e.read().decode("utf-8", "replace")
    try:
        return status, json.loads(raw) if raw else None
    except ValueError:
        return status, {"raw": raw[:2000]}


def wait_ready(proc, port, timeout):
    t0 = time.time()
    while time.time() - t0 < timeout:
        if proc.poll() is not None:
            return None, f"ComfyUI stopped while starting (exit {proc.returncode})"
        try:
            status, js = http(port, "GET", "/system_stats", timeout=5)
            if status == 200:
                return js, None
        except OSError:
            pass
        time.sleep(0.5)
    return None, f"ComfyUI gave no answer within {int(timeout)} s"


def stop(proc, log):
    try:
        if proc is not None and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=20)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=20)
        if log is not None:
            log.close()
    finally:                         # ComfyUI has stopped (its GPU memory is free again): the GPU lease goes with it
        lease = _GPU.pop("lease", None)
        if lease is not None:
            lease.release()


def tail(work, n=2500):
    try:
        return (work / "comfyui.log").read_text(encoding="utf-8", errors="replace")[-n:]
    except OSError:
        return ""


# ---- the references

def _on_white(im):
    from PIL import Image
    if im.mode in ("RGBA", "LA", "PA") or (im.mode == "P" and "transparency" in im.info):
        rgba = im.convert("RGBA")
        im = Image.alpha_composite(Image.new("RGBA", rgba.size, (255, 255, 255, 255)), rgba)
    return im.convert("RGB")


def _ref_size(width, height, n_refs):
    """The upsampler's pixel budget for one reference (flux3/pup.py reference_size)."""
    floor = lambda v: max(REF_MULTIPLE, int(math.floor(v / REF_MULTIPLE)) * REF_MULTIPLE)  # noqa: E731
    cap = REF_PIXELS.get(n_refs, 512 * 512)
    w = max(REF_MULTIPLE, round(width / REF_MULTIPLE) * REF_MULTIPLE)
    h = max(REF_MULTIPLE, round(height / REF_MULTIPLE) * REF_MULTIPLE)
    if w * h > cap:
        beta = math.sqrt(width * height / cap)
        w, h = floor(width / beta), floor(height / beta)
    if w * h > cap:
        if w == REF_MULTIPLE:
            h = floor(cap / w)
        else:
            w = floor(cap / h)
    return w, h


def stage_refs(refs, work, tag):
    """Copy each reference into ComfyUI's input folder twice: for the image model (on white when transparent) and as the upsampler
    sees it. Returns [(model file name, upsampler file name)]."""
    from PIL import Image, ImageOps
    staged = []
    for i, src in enumerate(refs):
        with Image.open(src) as im0:
            im = _on_white(ImageOps.exif_transpose(im0))
        model_name = f"{tag}-ref{i}.png"
        im.save(work / "in" / model_name, format="PNG")
        size = _ref_size(im.width, im.height, len(refs))
        pim = im if im.size == size else im.resize(size, Image.Resampling.LANCZOS)
        pup_name = f"{tag}-ref{i}-pup.jpg"
        pim.save(work / "in" / pup_name, format="JPEG", quality=92)
        staged.append((model_name, pup_name))
    return staged


# ---- the workflow (API format)

def canvas_line(w, h):
    """The t2i upsampler's optional first line: the nearest plain aspect of a non-square canvas."""
    if w == h:
        return ""
    r = w / h
    a, b = min(ASPECTS, key=lambda ab: abs(math.log(r / (ab[0] / ab[1]))))
    return f"TARGET CANVAS: {a}:{b}\n"


def build_caption(img, names, prompts, staged):
    """The upsampler's graph: the request (and the references as it sees them) -> one full scene caption (node 'caption')."""
    task = "i2i" if staged else "t2i"
    request = I2I_SCAFFOLD.format(instruction=img["prompt"]) if staged else canvas_line(img["width"], img["height"]) + img["prompt"]
    tg = {"clip": ["up", 0], "prompt": request, "max_length": UPSAMPLER_TOKENS, "sampling_mode": "on",
          "sampling_mode.temperature": 1.0, "sampling_mode.top_k": 1, "sampling_mode.top_p": 0.95, "sampling_mode.min_p": 0.0,
          "sampling_mode.repetition_penalty": 1.0, "sampling_mode.presence_penalty": PRESENCE[task], "sampling_mode.seed": 0,
          "thinking": False, "use_default_template": True, "mtp": img.get("mtp") or "off", "system_prompt": prompts[task]}
    g = {"up": {"class_type": "CLIPLoader", "inputs": {"clip_name": names["upsampler"], "type": "flux3", "device": "default"}}}
    for i, (_m, pup_name) in enumerate(staged):
        g[f"pupref{i}"] = {"class_type": "LoadImage", "inputs": {"image": pup_name}}
        tg[f"images.image{i + 1}"] = [f"pupref{i}", 0]
    g["upsample"] = {"class_type": "TextGenerateV2", "inputs": tg}
    g["caption"] = {"class_type": "PreviewAny", "inputs": {"source": ["upsample", 0]}}
    return g


def build_image(img, names, text, staged, tag):
    """The image model's graph for one caption; returns it (the PNG comes from node 'save')."""
    w, h, steps, seed = img["width"], img["height"], img["steps"], img["seed"]
    g = {"unet": {"class_type": "UNETLoader", "inputs": {"unet_name": names["unet"], "weight_dtype": "default"}},
         "te": {"class_type": "CLIPLoader", "inputs": {"clip_name": names["text_encoder"], "type": "flux3", "device": "default"}},
         "vae": {"class_type": "VAELoader", "inputs": {"vae_name": names["vae"]}}}
    model = ["unet", 0]
    if img.get("alpha"):
        shift = math.log(float(img["alpha"]))
        g["shift"] = {"class_type": "ModelSamplingFlux", "inputs": {"model": ["unet", 0], "max_shift": shift, "base_shift": shift,
                                                                    "width": w, "height": h}}
        model = ["shift", 0]
    g["pos"] = {"class_type": "CLIPTextEncode", "inputs": {"clip": ["te", 0], "text": text}}
    g["latent"] = {"class_type": "EmptyFlux2LatentImage", "inputs": {"width": w, "height": h, "batch_size": 1}}
    if staged:
        g["neg"] = {"class_type": "ConditioningZeroOut", "inputs": {"conditioning": ["pos", 0]}}
        rm = {"positive": ["pos", 0], "negative": ["neg", 0], "vae": ["vae", 0], "resolution": "resize", "resolution.megapixels": 1.0}
        for i, (model_name, _p) in enumerate(staged):
            g[f"ref{i}"] = {"class_type": "LoadImage", "inputs": {"image": model_name}}
            rm[f"images.image{i}"] = [f"ref{i}", 0]
        g["refs"] = {"class_type": "ReferenceMultiLatent", "inputs": rm}
        positive, negative = ["refs", 0], ["refs", 1]
    else:
        g["neg"] = {"class_type": "CLIPTextEncode", "inputs": {"clip": ["te", 0], "text": ""}}
        positive, negative = ["pos", 0], ["neg", 0]
    g["sample"] = {"class_type": "KSampler", "inputs": {"model": model, "seed": seed, "steps": steps, "cfg": 1.0, "sampler_name": SAMPLER,
                                                         "scheduler": SCHEDULER, "positive": positive, "negative": negative,
                                                         "latent_image": ["latent", 0], "denoise": 1.0}}
    g["decode"] = {"class_type": "VAEDecode", "inputs": {"samples": ["sample", 0], "vae": ["vae", 0]}}
    g["save"] = {"class_type": "SaveImage", "inputs": {"images": ["decode", 0], "filename_prefix": tag}}
    return g


def free_models(port):
    """Unload every model and drop ComfyUI's caches between the caption and the image stages, so the upsampler and the image model
    are never held at once (together they reserve about 16 GB of commit on a 16 GB PC)."""
    try:
        http(port, "POST", "/free", {"unload_models": True, "free_memory": True}, timeout=30)
    except OSError:
        pass
    time.sleep(2.0)


def run_prompt(proc, port, graph, timeout):
    """Queue one graph and wait for it; (history entry, error text)."""
    status, js = http(port, "POST", "/prompt", {"prompt": graph, "client_id": uuid.uuid4().hex}, timeout=60)
    if status != 200 or not isinstance(js, dict) or not js.get("prompt_id"):
        return None, "ComfyUI refused the workflow: " + json.dumps(js, ensure_ascii=False)[:1500]
    pid, t0 = js["prompt_id"], time.time()
    while time.time() - t0 < timeout:
        if proc.poll() is not None:
            return None, f"ComfyUI stopped while making the image (exit {proc.returncode})"
        try:
            _s, hist = http(port, "GET", f"/history/{pid}", timeout=30)
        except OSError:
            hist = None
        entry = (hist or {}).get(pid) if isinstance(hist, dict) else None
        st = (entry or {}).get("status") or {}
        if entry and (st.get("completed") or st.get("status_str") in ("success", "error")):
            if st.get("status_str") == "error":
                msgs = [m[1] for m in st.get("messages") or [] if isinstance(m, list) and len(m) == 2 and m[0] == "execution_error"]
                e = msgs[0] if msgs else {}
                return None, (f"{e.get('node_type')}: {e.get('exception_type')}: {e.get('exception_message')}".strip()
                              if e else "ComfyUI reported an error")[:1500]
            return entry, None
        time.sleep(1.0)
    return None, f"no image after {int(timeout)} s"


def _int(v, name):
    try:
        return int(v)
    except (TypeError, ValueError):
        raise ValueError(f"{name} must be a whole number, got {v!r}") from None


def normalise(img, i, earlier_outs=()):
    """One image of the job, checked and with its defaults; a reference may be an earlier image's out (it exists by then)."""
    if not str(img.get("prompt") or "").strip():
        raise ValueError(f"image {i + 1}: no prompt")
    if not img.get("out"):
        raise ValueError(f"image {i + 1}: no out path")
    w, h = _int(img.get("width") or 1024, "width"), _int(img.get("height") or 1024, "height")
    for name, v in (("width", w), ("height", h)):
        if v % EDGE_MULTIPLE or not MIN_EDGE <= v <= MAX_EDGE:
            raise ValueError(f"image {i + 1}: {name} {v} must be a multiple of {EDGE_MULTIPLE} between {MIN_EDGE} and {MAX_EDGE}")
    refs = [Path(r) for r in img.get("refs") or []]
    if len(refs) > MAX_REFS:
        raise ValueError(f"image {i + 1}: at most {MAX_REFS} reference images, got {len(refs)}")
    later = {os.path.normcase(os.path.abspath(o)) for o in earlier_outs}
    missing = [str(r) for r in refs if not r.is_file() and os.path.normcase(os.path.abspath(str(r))) not in later]
    if missing:
        raise ValueError(f"image {i + 1}: reference image(s) not found: " + "; ".join(missing))
    seed = img.get("seed")
    seed = random.randint(0, 2 ** 32 - 1) if seed is None else _int(seed, "seed")
    refused = str(img.get("on_caption_refused") or "stop")
    if refused not in ("stop", "draw_request"):
        raise ValueError(f"image {i + 1}: on_caption_refused must be stop or draw_request, got {refused!r}")
    accept = img.get("accept_caption")
    if accept is not None and not isinstance(accept, dict):
        raise ValueError(f"image {i + 1}: accept_caption is {{\"sha256\": the caption's, \"why\": what its stopped words mean}}")
    return {"prompt": str(img["prompt"]).strip(), "out": str(img["out"]), "width": w, "height": h, "seed": seed,
            "steps": _int(img.get("steps") or STEPS, "steps"), "upsample": img.get("upsample", True) is not False,
            "refs": [str(r) for r in refs], "alpha": img.get("alpha"), "mtp": img.get("mtp"),
            "content_note": img.get("content_note"), "on_caption_refused": refused, "accept_caption": accept}


# ---- the jobs

def op_check(job):
    root, comfy, models_dir = locate(job)
    res = {"ok": False, "root": str(root), "python": sys.executable, "comfyui": comfy_version(comfy)}
    if not (comfy / "main.py").is_file():
        res["error"] = f"no ComfyUI\\main.py under {root} (AWL_IMAGE_ROOT is the portable folder that holds python_embeded and ComfyUI)"
        return res
    try:
        import torch
        res.update({"torch": torch.__version__, "cuda": torch.cuda.is_available()})
        if torch.cuda.is_available():
            p = torch.cuda.get_device_properties(0)
            res.update({"gpu": p.name, "vram_gb": round(p.total_memory / 1024 ** 3, 1), "compute": f"{p.major}.{p.minor}"})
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
    res["ok"] = not missing
    if missing:
        res["error"] = "model files missing: " + ", ".join(f"{k} ({res['models'][k]['file']})" for k in missing)
    if job.get("probe"):
        work = Path(tempfile.mkdtemp(prefix="awl-image-"))
        proc = log = None
        try:
            port, t0 = free_port(), time.time()
            proc, log = start(comfy, work, port)
            stats, err = wait_ready(proc, port, float(job.get("start_timeout") or 300))
            t_start = time.time() - t0
            if err:
                res.update({"ok": False, "error": err, "log_tail": tail(work)})
                return res
            res["system"] = {"comfyui": (stats.get("system") or {}).get("comfyui_version"),
                             "devices": [{k: d.get(k) for k in ("name", "vram_total", "vram_free")} for d in stats.get("devices") or []]}
            absent = []
            for n in NODES:
                status, js = http(port, "GET", f"/object_info/{n}", timeout=30)
                if status != 200 or not isinstance(js, dict) or n not in js:
                    absent.append(n)
            res["nodes_missing"] = absent
            _s, cl = http(port, "GET", "/object_info/CLIPLoader", timeout=30)
            spec = ((((cl or {}).get("CLIPLoader") or {}).get("input") or {}).get("required") or {}).get("type") or [[]]
            types = spec[0] if isinstance(spec[0], list) else ((spec[1] or {}).get("options") if len(spec) > 1 and isinstance(spec[1], dict) else [])
            res["clip_type_flux3"] = "flux3" in (types or [])
            if absent or not res["clip_type_flux3"]:
                res.update({"ok": False, "error": "this ComfyUI lacks a node the FLUX 3 Klein workflow needs: update it (0.41.0 or later)"})
            res["start_s"] = round(t_start, 1)
        finally:
            stop(proc, log)
            shutil.rmtree(work, ignore_errors=True)
    return res


def op_generate(job):
    root, comfy, models_dir = locate(job)
    names, files = model_files(job, models_dir)
    # This worker makes FLUX 3 Image Klein int8 stills with its own model files: another model, size or precision is
    # never swapped in through a job (the user, 2026-11-24: FLUX Klein int8 is the primary engine, never silently changed).
    other = {k: v for k, v in names.items() if v != MODELS[k][1]}
    if other:
        return {"ok": False, "error": "a job cannot swap FLUX 3 Image Klein int8's model files (another model or precision "
                                      "is the user's explicit decision, made in this worker's MODELS)", "models": other}
    missing = [str(f) for f in files.values() if not f.is_file()]
    if missing:
        return {"ok": False, "error": "model files missing: " + "; ".join(missing)}
    try:
        prompts = json.loads((HERE / "flux3_upsampler_prompts.json").read_text(encoding="utf-8"))
        raw = job.get("images") or []
        imgs = [normalise({"alpha": job.get("alpha"), **im}, i, [str(x.get("out") or "") for x in raw[:i]]) for i, im in enumerate(raw)]
    except (OSError, ValueError) as e:
        return {"ok": False, "error": str(e)}
    if not imgs:
        return {"ok": False, "error": "the job has no images"}
    work = Path(tempfile.mkdtemp(prefix="awl-image-"))
    proc = log = None
    results, t_all = [], time.time()
    try:
        port = free_port()
        reserve = job.get("reserve_vram_gb", RESERVE_VRAM_GB)
        extra = ([] if reserve in (None, 0) else ["--reserve-vram", str(reserve)]) + list(job.get("comfy_args") or ())
        gpu = None if "--cpu" in extra else {     # ComfyUI on the GPU: the GPU lease (gpu_lease.py) while it runs
            "need_mb": job.get("gpu_need_mb"), "reserve_gb": reserve or 0, "wait_s": job.get("gpu_wait_s"),
            "note": f"{ENGINE}: {len(imgs)} image(s), {imgs[0]['width']}x{imgs[0]['height']}",
            "expected_s": round(flux_expected_s(imgs), 1)}
        proc, log = start(comfy, work, port, extra, gpu=gpu)
        stats, err = wait_ready(proc, port, float(job.get("start_timeout") or 300))
        if err:
            return {"ok": False, "error": err, "log_tail": tail(work), "images": results}
        version = (stats.get("system") or {}).get("comfyui_version")
        timeout = float(job.get("timeout_per_image") or 1800)
        for i, img in enumerate(imgs):
            tag, t0 = f"img{i:03d}", time.time()
            res = {k: img[k] for k in ("out", "seed", "width", "height", "steps", "upsample", "refs", "alpha")}
            res["request"] = img["prompt"]
            err, caption, entry = None, img["prompt"], None
            try:
                staged = stage_refs(img["refs"], work, tag)
                res["drew_from"] = "request"
                if img["upsample"]:          # stage 1: the caption, then every model unloaded before the image model loads
                    entry, err = run_prompt(proc, port, build_caption(img, names, prompts, staged), timeout)
                    if not err:
                        caption = str((((entry.get("outputs") or {}).get("caption") or {}).get("text") or [""])[0]).strip()
                        err = None if caption else "the prompt upsampler gave an empty caption"
                    res["caption_s"] = round(time.time() - t0, 1)
                    if not err:
                        res["drew_from"] = "caption"
                        # What the upsampler adds is checked against the approved prompt before anything is drawn from it
                        review = (CAPTION_CHECK(img["prompt"], caption, img.get("content_note")) if CAPTION_CHECK
                                  else {"issues": [], "notes": []})
                        refused = review["issues"]
                        res["caption_checks"] = refused
                        if review.get("stopped_on"):
                            res["caption_stopped_on"] = review["stopped_on"]   # the phrase and the words around it
                        res["caption_sha256"] = hashlib.sha256(caption.encode("utf-8")).hexdigest()
                        if review["notes"]:
                            res["caption_notes"] = review["notes"]   # drawn; what to look for when the still lands
                        if review.get("people_hints") is not None and PEOPLE_QUESTION:
                            pq = PEOPLE_QUESTION(img["prompt"], review)
                            if pq:
                                res["people_question"] = pq          # the still's content look must answer it
                        accepted, why_not = (CAPTION_ACCEPT(img.get("accept_caption"), caption, refused)
                                             if CAPTION_ACCEPT else (not refused, None))
                        if refused and accepted:
                            res["caption_accepted"] = {"issues": refused, "why": img["accept_caption"].get("why"),
                                                       "sha256": res["caption_sha256"]}
                        elif refused and img.get("on_caption_refused") == "draw_request":
                            res.update({"caption_refused": caption, "drew_from": "request (its caption was refused)"})
                            caption = img["prompt"]
                        elif refused:
                            res["caption_refused"] = caption
                            on = "; ".join(f'"{x["phrase"]}" in "{x["in"]}"' for x in review.get("stopped_on") or [])
                            err = ("the upsampler's caption adds what the approved prompt does not ask for: "
                                   + "; ".join(refused) + (f" [stopped on {on}]" if on else "")
                                   + " (nothing drawn. Read the caption (caption_refused): when the "
                                   "stopped words do not mean what they seem, accept exactly this caption with the item's "
                                   "accept_caption {\"sha256\": \"" + res["caption_sha256"] + "\", \"why\": \"...\"}; or set "
                                   "on_caption_refused to draw_request to draw the approved prompt itself; or rewrite the "
                                   "prompt" + (f". Not acceptable here: {why_not}" if why_not and why_not != "not accepted"
                                               else "") + ")")
                    if not err:
                        free_models(port)
                if not err:                  # stage 2: the image from the caption
                    entry, err = run_prompt(proc, port, build_image(img, names, caption, staged, tag), timeout)
            except Exception as e:  # noqa: BLE001
                entry, err = None, f"{type(e).__name__}: {e}"
            if err:
                res.update({"ok": False, "error": err, "seconds": round(time.time() - t0, 1)})
                results.append(res)
                if proc.poll() is not None:
                    break
                continue
            files_ = ((entry.get("outputs") or {}).get("save") or {}).get("images") or []
            src = work / "out" / (files_[0].get("subfolder") or "") / files_[0]["filename"] if files_ else None
            if src is None or not src.is_file():
                res.update({"ok": False, "error": "ComfyUI finished without an image file", "seconds": round(time.time() - t0, 1)})
                results.append(res)
                continue
            dest = Path(img["out"])
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(src), str(dest))
            res.update({"ok": True, "caption": caption, "seconds": round(time.time() - t0, 1)})
            results.append(res)
            if i + 1 < len(imgs) and imgs[i + 1]["upsample"]:
                free_models(port)
        ok = bool(results) and all(r.get("ok") for r in results) and len(results) == len(imgs)
        ans = {"ok": ok, "engine": ENGINE, "precision": "int8", "comfyui": version, "models": names,
               "model_bytes": {k: f.stat().st_size for k, f in files.items() if f.is_file()}, "images": results,
               "seconds": round(time.time() - t_all, 1)}
        if _GPU.get("lease") is not None:
            ans["gpu_lease"] = _GPU["lease"].info    # how long it waited for the GPU, and for what
        if not ok:
            ans["error"] = next((r.get("error") for r in results if not r.get("ok")), "not every image was made")
            ans["log_tail"] = tail(work)
        return ans
    finally:
        stop(proc, log)
        if job.get("log_out"):
            try:
                shutil.copyfile(work / "comfyui.log", job["log_out"])
            except OSError:
                pass
        shutil.rmtree(work, ignore_errors=True)


def studio():
    """Static Studio's production gate and provenance record (static_core.py, next to this file; standard library only,
    so it loads in ComfyUI's own Python)."""
    here = str(Path(__file__).resolve().parent)
    if here not in sys.path:
        sys.path.insert(0, here)
    import static_core
    return static_core


def main():
    if len(sys.argv) != 2:
        out({"ok": False, "error": "usage: image_worker.py <job.json>"}, 2)
    try:
        job = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        out({"ok": False, "error": f"job file: {e}"}, 2)
    op = {"check": op_check, "generate": op_generate}.get(job.get("op"))
    if op is None:
        out({"ok": False, "error": f"unknown op {job.get('op')!r} (check | generate)"}, 2)
    global CAPTION_CHECK, CAPTION_ACCEPT, PEOPLE_QUESTION
    gate, sc = None, None
    if job.get("op") == "generate":
        # Before ComfyUI starts: the job names its run and video, every image a shot of the checked shot plan carrying
        # that shot's approved frame_prompt, and the direction, beat map and shot plan are current (static_core.media_gate).
        try:
            sc = studio()
            gate = sc.media_gate(job, "stills", engine=ENGINE)
        except Exception as e:  # noqa: BLE001
            out({"ok": False, "error": f"Static Studio gate unavailable: {type(e).__name__}: {e}"}, 2)
        if not gate["ok"]:
            out({"ok": False, "error": "Static Studio: these stills cannot be generated yet (fix the plan, not the gate).",
                 "issues": gate["issues"]}, 2)
        CAPTION_CHECK = (lambda request, caption, note: sc.caption_review(gate["run"], gate["video"], request, caption, note))
        CAPTION_ACCEPT, PEOPLE_QUESTION = sc.caption_acceptance, sc.people_question
    try:
        res = op(job)
    except Exception as e:  # noqa: BLE001
        out({"ok": False, "error": f"{type(e).__name__}: {e}", "trace": traceback.format_exc()[-1500:]}, 1)
    if gate and not gate.get("untracked"):   # which shot each picture shows, made under which direction revision
        made = {str(Path(r["out"]).resolve()): r for r in res.get("images") or [] if r.get("ok") and r.get("out")}
        entries = []
        for it, rec in zip(job.get("images") or [], gate["records"]):
            key = str(Path(str(it.get("out") or "")).resolve())
            r = made.get(key)
            if not r:
                continue
            # exactly what the image model was given: the caption it drew (or the approved request itself), so the
            # look, the content checks and any later question trace the picture to its real instruction
            given = str(r.get("caption") or r.get("request") or "")
            entries.append({"out": key, **rec, "engine": ENGINE, "precision": "int8", "comfyui": res.get("comfyui"),
                            "models": res.get("models"), "model_bytes": res.get("model_bytes"),
                            "request_sha256": hashlib.sha256(str(r.get("request") or "").encode("utf-8")).hexdigest(),
                            "submitted_prompt": given,
                            "submitted_prompt_sha256": hashlib.sha256(given.encode("utf-8")).hexdigest(),
                            "drew_from": r.get("drew_from"), "caption_checks": r.get("caption_checks") or [],
                            "caption_notes": r.get("caption_notes") or [],
                            **{k: r[k] for k in ("caption_sha256", "caption_accepted", "people_question") if r.get(k)},
                            "seed": r.get("seed"), "steps": r.get("steps"), "size": [r.get("width"), r.get("height")],
                            "refs": [{"file": str(x), "sha256": (hashlib.sha256(Path(x).read_bytes()).hexdigest()
                                                                 if Path(x).is_file() else None)}
                                     for x in r.get("refs") or []]})
        if entries:
            res["provenance"] = sc.record_media(gate["run"], gate["video"], "stills", entries)
    out(res, 0 if res.get("ok") else 1)


if __name__ == "__main__":
    main()
