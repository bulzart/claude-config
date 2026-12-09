#!/usr/bin/env python3
"""stems_worker.py - Demucs stems of a reference's sound for Static Studio's sound-profile (static_core.py).

Run with a Python that has torch and torchaudio with CUDA (AWL_STEMS_PYTHON; on this PC the ACE-Step 1.5 venv through
Documents\\AI\\tools\\acestep_python.cmd, which runs it inside the memory guard), one job file per call, one model load
per call. It prints one JSON object on its last stdout line. Static Studio's own code: nothing is imported from another
pipeline.

The model: torchaudio's Hybrid Demucs, HDEMUCS_HIGH_MUSDB_PLUS (drums, bass, other, vocals; 44.1 kHz stereo), its
weights in torch's hub cache (torchaudio/models/hdemucs_high_trained.pt, downloaded once).

Jobs:
  check    : torch, torchaudio, CUDA and the card, whether the weights are in the cache
  separate : items [{wav_in, out_dir}] -> in out_dir: vocals.wav, drums.wav, bass.wav, other.wav and music.wav (drums +
             bass + other), 32-bit float, 44.1 kHz stereo, and stems.json (the input's size and time, the model, the
             duration, the separation's residual). An item whose stems.json matches its input is skipped (a stopped
             batch resumes). The input is read whole into memory (a 30-minute reference is about 0.6 GB) and separated
             in 11 s chunks (10 s apart, 1 s linear crossfades) one at a time on the card; each finished stretch is
             written at once, so only one chunk's stems are ever held.
             residual_rel_mix_db: the level of the input minus the four stems added back, relative to the input's
             (how much of the sound the separation did not account for; very low = the stems add back to the mix).

The device is CUDA: with no card the job stops and says so; "device": "cpu" runs on the processor (only on the
owner's word, the same rule as Whisper). While the model runs, a separate job holds the PC's GPU lease (gpu_lease.py,
next to this file) as "stems", so the PC's other GPU users make room; it is let go however the job ends.
"""
import json
import os
import sys
import time
import traceback
from pathlib import Path

GPU_NEED_MB = 1500                # measured on this PC 2026-12-04: about 1.2 GB peak for 10 s chunks
LOAD_S, S_PER_AUDIO_S = 15.0, 0.03   # how long a job holds the card (gpu_lease expected_s): ~50x real time
SEGMENT_S, OVERLAP_S = 10.0, 1.0
MODEL = 'torchaudio HDEMUCS_HIGH_MUSDB_PLUS'


def out(obj, code=0):
    s = json.dumps(obj, ensure_ascii=False)
    try:
        s.encode(sys.stdout.encoding or "utf-8")
    except (UnicodeEncodeError, LookupError):
        s = json.dumps(obj, ensure_ascii=True)
    print(s, flush=True)
    sys.exit(code)


def weights_path():
    import torch
    return Path(torch.hub.get_dir()) / "torchaudio" / "models" / "hdemucs_high_trained.pt"


def op_check(job):
    import torch
    import torchaudio
    cuda = bool(torch.cuda.is_available())
    w = weights_path()
    return {"ok": True, "torch": torch.__version__, "torchaudio": torchaudio.__version__, "cuda": cuda,
            "card": torch.cuda.get_device_name(0) if cuda else None, "model": MODEL,
            "weights": str(w), "weights_present": w.is_file(),
            "audio_backends": list(torchaudio.list_audio_backends()) if hasattr(torchaudio, "list_audio_backends") else None}


def _sig(p):
    st = Path(p).stat()
    return {"size": st.st_size, "mtime": round(st.st_mtime, 3)}


def gpu_take(job, secs):
    here = str(Path(__file__).resolve().parent)
    if here not in sys.path:
        sys.path.insert(0, here)
    import gpu_lease
    if not str(job.get("device") or "cuda").startswith("cuda"):
        return gpu_lease.unheld("the job runs on the CPU")
    wait = job.get("gpu_wait_s")
    return gpu_lease.acquire("stems", need_mb=int(job.get("gpu_need_mb") or GPU_NEED_MB),
                             wait_s=None if wait is None else float(wait),
                             note=f"Demucs stems: {len(job.get('items') or [])} reference(s)",
                             expected_s=round(LOAD_S + S_PER_AUDIO_S * secs, 1))


def separate_one(model, sources, sr, device, wav_in, out_dir):
    import numpy as np
    import soundfile as sf
    import torch
    import torchaudio
    x, in_sr = sf.read(str(wav_in), dtype="float32", always_2d=True)      # (n, ch)
    wav = torch.from_numpy(x.T.copy())
    del x
    if in_sr != sr:
        wav = torchaudio.functional.resample(wav, in_sr, sr)
    if wav.shape[0] == 1:
        wav = wav.repeat(2, 1)
    wav = wav[:2]
    n = wav.shape[-1]
    ref = wav.mean(0)
    mean, std = float(ref.mean()), float(ref.std()) + 1e-8
    del ref
    hop, ov = int(SEGMENT_S * sr), int(OVERLAP_S * sr)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    names = list(sources) + ["music"]
    writers = {k: sf.SoundFile(str(out_dir / f"{k}.wav"), "w", samplerate=sr, channels=2, subtype="FLOAT")
               for k in names}
    music_idx = [i for i, s in enumerate(sources) if s != "vocals"]
    res_sq, mix_sq = 0.0, 0.0
    tail, pos = None, 0
    try:
        while pos < n:
            end = min(n, pos + hop + ov)
            chunk = ((wav[:, pos:end] - mean) / std).to(device)
            with torch.no_grad():
                o = model(chunk[None])[0]                                   # (sources, 2, L)
            o = o * std + mean / len(sources)
            if tail is not None:
                k = tail.shape[-1]
                ramp = torch.linspace(0.0, 1.0, k, device=o.device)
                o[..., :k] = o[..., :k] * ramp + tail * (1.0 - ramp)
            last = end >= n
            take = (end - pos) if last else hop
            part = o[..., :take]
            tail = None if last else o[..., hop:end - pos].clone()
            mixp = wav[:, pos:pos + take].to(o.device)
            res_sq += float(((mixp - part.sum(0)) ** 2).sum())
            mix_sq += float((mixp ** 2).sum())
            arr = part.float().cpu().numpy()
            for i, s in enumerate(sources):
                writers[s].write(arr[i].T)
            writers["music"].write(arr[music_idx].sum(0).T)
            pos += take
    finally:
        for w in writers.values():
            w.close()
    import math
    resid = round(10 * math.log10(res_sq / mix_sq), 2) if mix_sq > 0 and res_sq > 0 else None
    return {"duration_s": round(n / sr, 3), "files": {k: str(out_dir / f"{k}.wav") for k in names},
            "residual_rel_mix_db": resid}


def op_separate(job):
    import torch
    import torchaudio
    device = str(job.get("device") or "cuda")
    if device.startswith("cuda") and not torch.cuda.is_available():
        return {"ok": False, "error": "no CUDA card is available to this Python: the stems are made on the GPU; "
                                      "the CPU only on the owner's word (job device \"cpu\")"}
    items = job.get("items") or []
    todo, done = [], []
    for it in items:
        sc = Path(it["out_dir"]) / "stems.json"
        try:
            old = json.loads(sc.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            old = {}
        if old.get("input") == _sig(it["wav_in"]) and old.get("model") == MODEL and \
                all(Path(f).is_file() for f in (old.get("files") or {}).values()):
            done.append({**old, "wav_in": it["wav_in"], "skipped": True})
        else:
            todo.append(it)
    if not todo:
        return {"ok": True, "model": MODEL, "device": device, "items": done, "gpu_lease": None}
    import soundfile as sf
    secs = sum(sf.info(str(it["wav_in"])).duration for it in todo)
    with gpu_take(job, secs) as gpu:
        t0 = time.time()
        bundle = torchaudio.pipelines.HDEMUCS_HIGH_MUSDB_PLUS
        model = bundle.get_model().to(device).eval()
        sources = list(model.sources)
        load_s = round(time.time() - t0, 1)
        peak = None
        for it in todo:
            t1 = time.time()
            if device.startswith("cuda"):
                torch.cuda.reset_peak_memory_stats()
            r = separate_one(model, sources, bundle.sample_rate, device, it["wav_in"], it["out_dir"])
            if device.startswith("cuda"):
                peak = max(peak or 0, int(torch.cuda.max_memory_allocated() / 2 ** 20))
            rec = {"input": _sig(it["wav_in"]), "model": MODEL, "sources": sources, "device": device,
                   "seconds": round(time.time() - t1, 1), **r}
            (Path(it["out_dir"]) / "stems.json").write_text(json.dumps(rec, indent=1), encoding="utf-8")
            done.append({**rec, "wav_in": it["wav_in"], "skipped": False})
            print(f"stems: {Path(it['wav_in']).name} {r['duration_s']:.0f} s of sound in {rec['seconds']} s",
                  file=sys.stderr, flush=True)
    return {"ok": True, "model": MODEL, "device": device, "load_s": load_s, "gpu_peak_mb": peak, "items": done,
            "gpu_lease": gpu}


def main():
    if len(sys.argv) != 2:
        out({"ok": False, "error": "usage: stems_worker.py <job.json>"}, 2)
    try:
        job = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    except Exception as e:  # noqa: BLE001
        out({"ok": False, "error": f"job file: {e}"}, 2)
    ops = {"check": op_check, "separate": op_separate}
    if job.get("op") not in ops:
        out({"ok": False, "error": f"unknown op {job.get('op')!r}"}, 2)
    try:
        res = ops[job["op"]](job)
    except Exception as e:  # noqa: BLE001
        out({"ok": False, "error": f"{type(e).__name__}: {e}", "trace": traceback.format_exc()[-1500:]}, 1)
    out(res, 0 if res.get("ok") else 1)


if __name__ == "__main__":
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")
    main()
