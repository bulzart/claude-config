#!/usr/bin/env python3
"""Static Studio's audiovisual measurements: what the narration, the picture and the sound do over time.

Gather only. Every value here is a measurement or a mechanical extraction with its method named; nothing is
scored, ranked, called good or bad, or decided. The agents read the numbers and the watch sheets and judge what
they mean. The same functions measure the references, this run's narration and the finished export, so the three
compare on one yardstick (as pace already does).

What is measured, and how:
- Picture, from the sampled frames (the run's analysis rate: 2 fps for a new run, the rate a run was analysed at for
  an older one; the export's frames are taken at the same rate; each frame at its own source timestamp on the
  transcript's clock, see sample_frames): the change between consecutive frames (mean
  absolute grey difference at 64x36) and their colour histograms. A single big change is a cut; a few hard,
  recolouring changes in a row whose changes add up to much more than the run's own change are a quick series of
  cuts; any other short run of changes (up to TRANSITION_MAX_S) that ends on a different picture is a transition
  (dissolve, wipe, fast move); a long run is motion inside a shot (a camera move, animation); a change that returns
  to the same picture is a flash (at a low rate: anything seen in one sample only, a burst or a short cutaway).
  Stretches the samples cannot settle (a flash, a cut series, a transition, a shot shorter than two samples) are
  listed as inspect_candidates for a closer look at a higher rate (static_core.py inspect-window).
  Shots get their length, the share of time they move, brightness and saturation, and whether the same picture
  came back earlier (difference hash and histogram).
- Narration, from the audio and Whisper's word times: pitch (pYIN) and loudness per word, pitch range and pitch
  movement from word to word, loudness contrast between words, speaking rate per window, where the pauses fall
  (after a sentence, a clause, or inside a phrase), and the level in the gaps between words relative to speech
  (a music or ambience bed under the voice reads high, silence reads very low).
- Windows of WINDOW_S seconds hold all of it side by side, with the words spoken, so a moment can be read as a
  whole: what was said, what was shown, how fast it cut, how the voice moved.
- Watch sheets: one image per minute, a frame every SHEET_STEP_S seconds with the words spoken under it, so an
  agent can read a video the way an editor scrubs a timeline.

Not measured: on-screen text (no OCR here), what the music is, sound effects as such, exact frame times (the
sampled frames sit on nominal slots), voice and music separately (pitch and loudness come from the mixed track),
and anything a viewer feels.

Needs numpy, opencv-python (cv2), librosa, soundfile and Pillow, all local; ffmpeg extracts audio and frames.
"""
from __future__ import annotations

import bisect
import json
import math
import re
import statistics
import subprocess
from pathlib import Path

METHOD_VERSION = 'av-profile-3'          # 3: picture thresholds in seconds (any sampling rate), quick cut series
WINDOW_S = 15.0
SHEET_STEP_S = 5.0
SHEET_COLS, SHEET_ROWS = 4, 3            # 12 tiles: one sheet = 60 s
TILE_W, TILE_H, CAPTION_H = 320, 180, 82
GREY_W, GREY_H = 64, 36
CUT_DIFF = 8.0              # mean absolute grey difference (0-255) of two consecutive sampled frames: a hard change
MOTION_DIFF = 0.6           # above the still-frame noise floor (an unchanged still measures 0-0.1 on the references),
MOTION_STEP_S = 0.2         # between frames 0.2 s apart (tuned at 5 fps). Frames further apart change more for the
MOTION_SCALE_EXP = 0.75     # same motion, so the threshold grows with the interval: x (interval / 0.2 s) ** 0.75, 2.0
                            # at 1 fps. Calibrated 2026-11-20 on 3,770 one-second intervals of seven moving references:
                            # 2.0 agreed with their 5 fps reading 81 % of the time and gave the same moving share (58 %
                            # vs 56 %); 0.6 unchanged read 92 %, 3.0 (fully linear) 40 %. Half-second spacing (2 fps,
                            # bracketed by frames 0.4 and 0.6 s apart on the same references): the formula's 1.01 and
                            # 1.37 agreed 86 % and 86 % (best thresholds there: 1.2 at 87 %, 1.4 at 86 %); 1.19 at 0.5 s.
TRANSITION_MAX_S = 1.6      # a run of changes lasting up to this long that lands on another picture: a transition
                            # (8 frame pairs at 5 fps, 2 at 1 fps: the same 1.6 s at any sampling rate)
CUT_SERIES_PATH = 1.4       # a run whose every pair is a hard, recolouring change, and whose changes add up to this many
                            # times the run's own change, is a quick series of cuts (a dissolve's add up to about 1)
HIST_CUT = 0.3              # inside long motion, a big change counts as a cut only if the colours change this much too
DUP_BITS = 6                # difference-hash distance (of 64 bits) for "the same picture again"
DUP_HIST = 0.2
DUP_MIN_GAP_S = 10.0
F0_MIN, F0_MAX = 65.0, 500.0
SR = 16000
HOP = 512
FRAME = 2048
CHUNK_S = 60.0              # pYIN runs in chunks so memory stays small on a long video
GAP_MIN_S = 0.4             # gaps this long are where the level under the voice is read
GAP_TRIM_S = 0.1
PAUSE_MIN_S = 0.3           # the pipeline's pause threshold (pause_profile)


def transition_pairs(step_s):
    """TRANSITION_MAX_S as frame pairs at this sampling interval."""
    return max(1, int(round(TRANSITION_MAX_S / step_s))) if step_s and step_s > 0 else 8


def motion_diff(step_s):
    """MOTION_DIFF for frames this far apart (MOTION_SCALE_EXP), never below the 5 fps value."""
    return round(MOTION_DIFF * max(1.0, (step_s or MOTION_STEP_S) / MOTION_STEP_S) ** MOTION_SCALE_EXP, 3)


def thresholds(fps=None):
    out = {'window_s': WINDOW_S, 'cut_grey_diff': CUT_DIFF, 'motion_grey_diff_per_0_2s': MOTION_DIFF,
           'transition_max_s': TRANSITION_MAX_S, 'cut_series_path': CUT_SERIES_PATH, 'hist_cut_inside_motion': HIST_CUT,
           'same_picture_hash_bits': DUP_BITS, 'pitch_tracker': f'librosa.pyin {F0_MIN:g}-{F0_MAX:g} Hz',
           'pause_s': PAUSE_MIN_S, 'gap_level_min_gap_s': GAP_MIN_S}
    if fps:
        out.update({'sampled_fps': fps, 'transition_max_frame_pairs': transition_pairs(1.0 / fps),
                    'motion_grey_diff_per_frame_pair': motion_diff(1.0 / fps)})
    return out


def unknowns(fps=None, sampler=None):
    rate = f'{fps:g} fps' if fps else 'the analysis rate'
    tol = f'+-{0.5 / fps:g} s' if fps else 'half a sample interval'
    out = ['on-screen text (no OCR in this setup)',
           'voice and music are not separated: pitch and loudness come from the mixed track, so a loud bed can '
           'disturb them; compare loudness contrast only between tracks with a similar level under the voice '
           '(gap_level_rel_speech_db): a bed flattens it, a dry voice reads higher',
           (f'frames are samples ({rate}), each at its own exact timestamp on the transcript\'s clock; what happens '
            'between two samples is unseen, so a cut is known only to within one sample interval'
            if sampler == SAMPLER else
            f'frame times are nominal sample slots ({rate}: each frame shows the picture within {tol} of its slot), '
            'not exact cut frames'),
           'what a viewer feels, and whether the video kept its audience (no retention data)']
    if fps and fps < 10:
        out.append(f'at {rate} a shot shorter than about two samples ({2 / fps:g} s) can merge with its neighbours, a '
                   'flash shorter than a sample interval is rarely seen, and a "flash" is any picture seen in one '
                   'sample only; compare cut counts only with videos measured at the same rate; inspect_candidates '
                   'lists the stretches the samples cannot settle (inspect-window looks closer)')
    return out


def _np_cv():
    try:
        import numpy as np
        import cv2
    except ImportError as exc:
        raise RuntimeError(f'picture analysis needs numpy and opencv-python ({exc})') from exc
    return np, cv2


def _audio_deps():
    try:
        import numpy as np
        import librosa
        import soundfile as sf
    except ImportError as exc:
        raise RuntimeError(f'narration analysis needs numpy, librosa and soundfile ({exc})') from exc
    return np, librosa, sf


def _pct(vals, q):
    vals = sorted(v for v in vals if v is not None)
    if not vals:
        return None
    pos = (len(vals) - 1) * q
    lo, hi = int(math.floor(pos)), int(math.ceil(pos))
    return vals[lo] + (vals[hi] - vals[lo]) * (pos - lo)


def _r(x, nd=2):
    return None if x is None else round(float(x), nd)


def _dist(vals, nd=2):
    vals = [v for v in vals if v is not None]
    if not vals:
        return None
    return {'p10': _r(_pct(vals, .1), nd), 'median': _r(_pct(vals, .5), nd), 'p90': _r(_pct(vals, .9), nd)}


# ---------------------------------------------------------------- extraction

def extract_audio(src, out_wav):
    """Mono 16 kHz PCM of a video or audio file. Raises RuntimeError when the file has no audio stream."""
    out_wav = Path(out_wav)
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    p = subprocess.run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-nostdin', '-y', '-i', str(src), '-vn',
                        '-ac', '1', '-ar', str(SR), '-c:a', 'pcm_s16le', str(out_wav)],
                       capture_output=True, text=True, encoding='utf-8', errors='replace')
    if p.returncode or not out_wav.is_file() or out_wav.stat().st_size < 1024:
        raise RuntimeError('no audio extracted: ' + (p.stderr or '')[-300:])
    return out_wav


def concat_audio(files, out_wav):
    """Several audio files joined into one mono 16 kHz PCM file (the parts of a narration)."""
    out_wav = Path(out_wav)
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    cmd = ['ffmpeg', '-hide_banner', '-loglevel', 'error', '-nostdin', '-y']
    for f in files:
        cmd += ['-i', str(f)]
    cmd += ['-filter_complex', ''.join(f'[{i}:a]' for i in range(len(files))) + f'concat=n={len(files)}:v=0:a=1[a]',
            '-map', '[a]', '-ac', '1', '-ar', str(SR), '-c:a', 'pcm_s16le', str(out_wav)]
    p = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8', errors='replace')
    if p.returncode:
        raise RuntimeError('audio join failed: ' + (p.stderr or '')[-300:])
    return out_wav


SAMPLER = 'pts-v1'          # each frame picked by its real time and kept with its own timestamp (older: nominal slots)
_SHOWINFO = re.compile(r'\bn:\s*\d+\s+pts:\s*-?\d+\s+pts_time:(-?[\d.]+)')


def clock_origin(src):
    """The source time a transcript of this file counts from: its audio stream's start (Whisper decodes the audio
    from its first sample), else its video stream's. A frame's source timestamp minus this is on the transcript's
    clock, the clock of every word time and speech segment."""
    try:
        p = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'stream=codec_type,start_time', '-of', 'json',
                            str(src)], capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=60)
        streams = json.loads(p.stdout or '{}').get('streams') or []
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return 0.0

    def start(kind):
        for s in streams:
            if s.get('codec_type') == kind:
                try:
                    return float(s.get('start_time'))
                except (TypeError, ValueError):
                    return None
        return None
    a, v = start('audio'), start('video')
    return a if a is not None else (v if v is not None else 0.0)


def sample_frames(src, out_dir, fps=2.0, width=960, start_s=None, end_s=None, native=False):
    """Frames of a video by their real timestamps: the first frame of each 1/fps slot of source time (or, with
    native, every frame), optionally only from start_s to end_s (transcript clock). Nothing is inferred from frame
    numbers: each frame keeps its own timestamp, so a variable frame rate, a start offset or a dropped frame never
    shifts the frames after it. Returns (frames, origin): frames [{'file', 't_s' (transcript clock), 'pts_s'
    (source), 'slot_s'}], origin as clock_origin."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob('*.jpg'):
        old.unlink()
    origin = clock_origin(src)
    conds = []
    if start_s is not None:
        conds.append(f'gte(t\\,{start_s + origin:.6f})')
    if end_s is not None:
        conds.append(f'lte(t\\,{end_s + origin:.6f})')
    if not native:
        conds.append(f'(isnan(prev_selected_t)+gt(floor(t*{fps:g})\\,floor(prev_selected_t*{fps:g})))')
    cmd = ['ffmpeg', '-hide_banner', '-nostdin', '-nostats', '-y', '-loglevel', 'info', '-copyts']
    if start_s is not None:
        cmd += ['-ss', f'{max(0.0, start_s + origin - 2.0):.3f}']
    cmd += ['-i', str(src), '-vf', f"select='{'*'.join(conds) or '1'}',scale={width}:-2,showinfo", '-fps_mode', 'vfr',
            '-q:v', '5', str(out_dir / '%07d.jpg')]
    p = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8', errors='replace')
    if p.returncode:
        raise RuntimeError('frame extraction failed: ' + (p.stderr or '')[-300:])
    times = [float(m.group(1)) for m in _SHOWINFO.finditer(p.stderr or '')]
    files = sorted(out_dir.glob('*.jpg'))
    if len(times) != len(files):
        raise RuntimeError(f'frame timestamps not read ({len(files)} frames, {len(times)} times): nothing is guessed')
    frames = [{'file': f.name, 't_s': round(pts - origin, 4), 'pts_s': round(pts, 4),
               'slot_s': None if native else round(math.floor(pts * fps + 1e-6) / fps - origin, 4)}
              for f, pts in zip(files, times)]
    return frames, origin


def extract_frames(src, out_dir, fps=2.0, width=960):
    """Frames of a video at the analysis rate, each at its own time on the transcript's clock: (time, path) pairs."""
    frames, _ = sample_frames(src, out_dir, fps=fps, width=width)
    return [(f['t_s'], Path(out_dir) / f['file']) for f in frames]


# ---------------------------------------------------------------- picture

def frame_features(frames):
    """Per sampled frame: a small grey copy, colour histogram, difference hash, brightness and saturation."""
    np, cv2 = _np_cv()
    feats = []
    for t, path in frames:
        im = cv2.imread(str(path), cv2.IMREAD_REDUCED_COLOR_4)
        if im is None or im.size == 0:
            im = cv2.imread(str(path))
        if im is None or im.size == 0:
            continue
        small = cv2.resize(im, (GREY_W, GREY_H), interpolation=cv2.INTER_AREA)
        grey = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
        hsv = cv2.cvtColor(small, cv2.COLOR_BGR2HSV)
        hist = cv2.calcHist([hsv], [0, 1, 2], None, [16, 4, 4], [0, 180, 0, 256, 0, 256])
        cv2.normalize(hist, hist)
        d9 = cv2.resize(grey, (9, 8), interpolation=cv2.INTER_AREA).astype('int16')
        bits = (d9[:, 1:] > d9[:, :-1]).flatten()
        dhash = 0
        for b in bits:
            dhash = (dhash << 1) | int(bool(b))
        feats.append({'t': float(t), 'path': str(path), 'grey': grey, 'hist': hist, 'dhash': dhash,
                      'luma': float(grey.mean()), 'sat': float(hsv[..., 1].mean())})
    return feats


def _grey_diff(np, a, b):
    return float(np.mean(np.abs(a.astype('float32') - b.astype('float32'))))


def segment_shots(feats):
    """Shots from consecutive frame changes. Returns (shots, pair_kind, pair_diff): pair k is the change from frame
    k-1 to frame k, kind one of still / motion / cut / transition / flash."""
    np, cv2 = _np_cv()
    n = len(feats)
    if not n:
        return [], [], []
    d, h = [0.0] * n, [0.0] * n
    for k in range(1, n):
        d[k] = _grey_diff(np, feats[k]['grey'], feats[k - 1]['grey'])
        h[k] = float(cv2.compareHist(feats[k - 1]['hist'], feats[k]['hist'], cv2.HISTCMP_BHATTACHARYYA))
    kind = ['still'] * n
    kind[0] = 'start'
    starts = [(0, 'start')]
    gaps = sorted(feats[j]['t'] - feats[j - 1]['t'] for j in range(1, n))
    step = gaps[len(gaps) // 2] if gaps else 1.0
    max_pairs = transition_pairs(step)
    moving = motion_diff(step)

    def cut_series(lo, hi, net):
        # every pair a hard change that recolours, and the changes add up to far more than the net change: a quick
        # series of cuts (each sample a different picture), not one transition (a dissolve's pairs add up to its net)
        return (hi > lo and all(d[j] > CUT_DIFF and h[j] > HIST_CUT for j in range(lo, hi + 1))
                and sum(d[lo:hi + 1]) >= CUT_SERIES_PATH * net)
    k = 1
    while k < n:
        if d[k] <= moving:
            k += 1
            continue
        a = k
        while k < n and d[k] > moving:
            k += 1
        b = k - 1                      # pairs a..b change; frame a-1 is before the run, frame b after it
        length = b - a + 1
        total = _grey_diff(np, feats[b]['grey'], feats[a - 1]['grey'])
        if length <= max_pairs:
            if total > CUT_DIFF:
                if length == 1:
                    kind[a] = 'cut'
                    starts.append((a, 'cut'))
                elif cut_series(a, b, total):
                    for j in range(a, b + 1):
                        kind[j] = 'cut'
                        starts.append((j, 'cut'))
                else:
                    for j in range(a, b + 1):
                        kind[j] = 'transition'
                    starts.append((a + length // 2, 'transition'))
            else:
                flash = length <= 2 and max(d[a:b + 1]) > CUT_DIFF
                for j in range(a, b + 1):
                    kind[j] = 'flash' if flash else 'motion'
        else:
            # A long run is movement inside a shot (camera moves, animation). Big changes inside it are grouped and
            # read as a whole: one that comes back to the same picture is a flash (a muzzle burst, a dip to white);
            # one that lands on a new picture with new colours is a cut (one pair) or a transition (several); one
            # that keeps the colours is a fast move.
            j = a
            while j <= b:
                if d[j] <= CUT_DIFF:
                    kind[j] = 'motion'
                    j += 1
                    continue
                s0 = j
                while j <= b and d[j] > CUT_DIFF:
                    j += 1
                s1 = j - 1
                moved = _grey_diff(np, feats[s1]['grey'], feats[s0 - 1]['grey'])
                recoloured = float(cv2.compareHist(feats[s0 - 1]['hist'], feats[s1]['hist'],
                                                   cv2.HISTCMP_BHATTACHARYYA)) > HIST_CUT
                if moved <= CUT_DIFF:
                    label = 'flash'
                elif not recoloured:
                    label = 'motion'
                elif s1 == s0:
                    label = 'cut'
                    starts.append((s0, 'cut'))
                elif cut_series(s0, s1, moved):
                    label = 'cut'
                    starts += [(q, 'cut') for q in range(s0, s1 + 1)]
                else:
                    label = 'transition'
                    starts.append((s0 + (s1 - s0 + 1) // 2, 'transition'))
                for q in range(s0, s1 + 1):
                    kind[q] = label
    shots = []
    for i, (s0, how) in enumerate(starts):
        s1 = starts[i + 1][0] if i + 1 < len(starts) else n
        if s1 <= s0:
            continue
        t0 = feats[s0]['t']
        t1 = feats[s1]['t'] if s1 < n else feats[-1]['t'] + step
        inner = kind[s0 + 1:s1]
        key = feats[(s0 + s1 - 1) // 2]
        idx = range(s0, s1)
        shots.append({'start_s': _r(t0), 'end_s': _r(t1), 'length_s': _r(t1 - t0), 'begins_with': how,
                      'motion_share': _r(sum(1 for x in inner if x == 'motion') / len(inner) if inner else 0.0, 3),
                      'luma': _r(statistics.mean(feats[j]['luma'] for j in idx), 1),
                      'saturation': _r(statistics.mean(feats[j]['sat'] for j in idx), 1),
                      'keyframe': key['path'], '_dhash': key['dhash'], '_hist': key['hist']})
    for i, s in enumerate(shots):
        s['shot'] = i + 1
        for j in range(i - 1, -1, -1):
            o = shots[j]
            if s['start_s'] - o['end_s'] < DUP_MIN_GAP_S:
                continue
            if (bin(s['_dhash'] ^ o['_dhash']).count('1') <= DUP_BITS
                    and cv2.compareHist(o['_hist'], s['_hist'], cv2.HISTCMP_BHATTACHARYYA) <= DUP_HIST):
                s['same_picture_as_shot'] = o['shot']
                break
    for s in shots:
        s.pop('_dhash', None)
        s.pop('_hist', None)
    return shots, kind, d


def inspect_candidates(feats, kinds, shots, limit=None):
    """Stretches the samples cannot settle, for a closer look at a higher rate (inspect-window): a flash (a picture
    seen in one sample only), a transition or a cut series (what happened between the samples), and a shot shorter
    than two samples. [{'from_s', 'to_s', 'why'}], merged where they touch, in time order."""
    if len(feats) < 2:
        return []
    gaps = sorted(feats[j]['t'] - feats[j - 1]['t'] for j in range(1, len(feats)))
    step = gaps[len(gaps) // 2]
    out = []
    for k in range(1, len(feats)):
        if kinds[k] in ('flash', 'transition'):
            out.append([feats[k - 1]['t'], feats[k]['t'], kinds[k]])
        elif kinds[k] == 'cut' and k + 1 < len(feats) and kinds[k + 1] == 'cut':
            out.append([feats[k - 1]['t'], feats[k + 1]['t'], 'cut series'])
    for s in shots:
        if s['length_s'] < 2 * step - 1e-6 and s['begins_with'] != 'start':
            out.append([max(0.0, s['start_s'] - step), s['end_s'], 'short shot'])
    out.sort()
    merged = []
    for a, b, why in out:
        if merged and a <= merged[-1][1] + 1e-6:
            merged[-1][1] = max(merged[-1][1], b)
            if why not in merged[-1][2]:
                merged[-1][2].append(why)
        else:
            merged.append([a, b, [why]])
    # every candidate, never a silent first-N (a caller that shows fewer says how many it left out)
    return [{'from_s': _r(a, 3), 'to_s': _r(b, 3), 'why': ', '.join(w)} for a, b, w in (merged[:limit] if limit else merged)]


# ---------------------------------------------------------------- narration

def _clean(word):
    return str(word or '').strip()


def audio_features(wav, words):
    """Pitch and loudness of the narration around Whisper's word times. Returns per-word rows and the frame
    arrays the windows read. Pitch is in semitones from this narrator's own median, so voices compare by how
    much they move, not by how high they are."""
    np, librosa, sf = _audio_deps()
    y, sr = sf.read(str(wav), dtype='float32', always_2d=False)
    if getattr(y, 'ndim', 1) > 1:
        y = y.mean(axis=1)
    if sr != SR:
        y = librosa.resample(y, orig_sr=sr, target_sr=SR)
        sr = SR
    if len(y) < FRAME:
        y = np.pad(y, (0, FRAME - len(y)))
    chunk = max(HOP, int(CHUNK_S * sr) // HOP * HOP)
    f0_parts, v_parts = [], []
    for start in range(0, len(y), chunk):
        seg = y[start:start + chunk]
        nfr = int(math.ceil(len(seg) / HOP))
        if len(seg) < FRAME:
            seg = np.pad(seg, (0, FRAME - len(seg)))
        f0, vflag, _ = librosa.pyin(seg, fmin=F0_MIN, fmax=F0_MAX, sr=sr, frame_length=FRAME, hop_length=HOP)
        f0_parts.append(f0[:nfr])
        v_parts.append(vflag[:nfr])
    f0 = np.concatenate(f0_parts)
    voiced = np.concatenate(v_parts) & np.isfinite(f0)
    rms = librosa.feature.rms(y=y, frame_length=FRAME, hop_length=HOP)[0]
    nfr = min(len(f0), len(rms))
    f0, voiced, rms = f0[:nfr], voiced[:nfr], rms[:nfr]
    db = 20 * np.log10(np.maximum(rms, 1e-6))

    def span(a, b):
        i0 = max(0, int(a * sr / HOP))
        i1 = min(nfr, max(i0 + 1, int(math.ceil(b * sr / HOP))))
        return i0, i1

    in_word = np.zeros(nfr, dtype=bool)
    rows = []
    for w in words:
        i0, i1 = span(w['start_s'], w['end_s'])
        if i1 <= i0:
            rows.append({**w, 'db': None, 'f0': None})
            continue
        in_word[i0:i1] = True
        seg_f0 = f0[i0:i1][voiced[i0:i1]]
        rows.append({'start_s': float(w['start_s']), 'end_s': float(w['end_s']), 'text': w['text'],
                     'db': float(db[i0:i1].mean()),
                     'f0': float(np.median(seg_f0)) if len(seg_f0) else None})
    word_voiced = f0[voiced & in_word]
    ref_f0 = float(np.median(word_voiced)) if len(word_voiced) else None
    for r in rows:
        r['st'] = (12 * math.log2(r['f0'] / ref_f0)) if (r.get('f0') and ref_f0) else None
    speech_db = _pct([r['db'] for r in rows], .5)
    gaps = []
    for a, b in zip(rows, rows[1:]):
        g = b['start_s'] - a['end_s']
        if g >= GAP_MIN_S and speech_db is not None:
            i0, i1 = span(a['end_s'] + GAP_TRIM_S, b['start_s'] - GAP_TRIM_S)
            if i1 > i0:
                gaps.append({'start_s': a['end_s'], 'end_s': b['start_s'],
                             'rel_db': float(np.median(db[i0:i1]) - speech_db)})
    return {'ref_f0_hz': _r(ref_f0, 1), 'speech_db': _r(speech_db, 1), 'words': rows,
            'gaps': gaps, 'duration_s': nfr * HOP / sr}


# ---------------------------------------------------------------- windows and summary

def _speech_time(ws, segments=None, a=None, b=None):
    """Speaking time: Whisper's speech segments inside the stretch (the yardstick of the pipeline's WPM), or, with no
    segments, the words' own spans plus the short gaps between them (a pause of PAUSE_MIN_S or more is not speech)."""
    if segments:
        lo = float('-inf') if a is None else a
        hi = float('inf') if b is None else b
        return sum(max(0.0, min(e, hi) - max(s, lo)) for s, e in segments)
    if not ws:
        return 0.0
    t = sum(max(0.0, w['end_s'] - w['start_s']) for w in ws)
    t += sum(g for g in (y['start_s'] - x['end_s'] for x, y in zip(ws, ws[1:])) if 0 < g < PAUSE_MIN_S)
    return t


def span_stats(words, audio=None, a=None, b=None, segments=None):
    """Narration measurements over one stretch of time (a window, a beat, a whole film)."""
    ws = [w for w in words if (a is None or w['start_s'] >= a) and (b is None or w['start_s'] < b)]
    out = {'words': len(ws)}
    sp = _speech_time(ws, segments, a, b)
    out['speech_rate_wpm'] = _r(len(ws) / (sp / 60), 0) if sp >= 3 and len(ws) >= 6 else None
    # a pause belongs to the stretch it starts in: measured over all the words, so one that crosses a window's edge
    # is counted once (it used to be counted in neither window; 2026-11-24 audit)
    pauses = [y['start_s'] - x['end_s'] for x, y in zip(words, words[1:])
              if y['start_s'] - x['end_s'] >= PAUSE_MIN_S and (a is None or x['end_s'] >= a)
              and (b is None or x['end_s'] < b)]
    out['pauses'] = len(pauses)
    out['longest_pause_s'] = _r(max(pauses, default=0.0))
    if audio:
        rows = [r for r in audio['words'] if (a is None or r['start_s'] >= a) and (b is None or r['start_s'] < b)]
        sts = [r['st'] for r in rows if r.get('st') is not None]
        # Per-word pitch (each word's median), so one octave slip in a frame doesn't widen the range.
        out['pitch_range_st'] = _r(_pct(sts, .9) - _pct(sts, .1)) if len(sts) >= 8 else None
        moves = [abs(y - x) for x, y in zip(sts, sts[1:])]
        out['pitch_movement_st'] = _r(statistics.mean(moves)) if len(moves) >= 4 else None
        dbs = [r['db'] for r in rows if r.get('db') is not None]
        out['loudness_contrast_db'] = _r(statistics.pstdev(dbs)) if len(dbs) >= 4 else None
        out['speech_level_db'] = _r(statistics.median(dbs), 1) if dbs else None
        lv = [g['rel_db'] for g in audio['gaps'] if (a is None or g['start_s'] >= a) and (b is None or g['start_s'] < b)]
        out['gap_level_rel_speech_db'] = _r(statistics.median(lv), 1) if lv else None
    return out


def windows(duration, words, audio, feats, shots, pair_kind, segments=None):
    out = []
    times = [f['t'] for f in feats]
    n = max(1, int(math.ceil(duration / WINDOW_S)))
    for k in range(n):
        a, b = k * WINDOW_S, min(duration, (k + 1) * WINDOW_S)
        row = {'start_s': _r(a), 'end_s': _r(b), **span_stats(words, audio, a, b, segments)}
        text = ' '.join(_clean(w['text']) for w in words if a <= w['start_s'] < b)
        row['said'] = (text[:420] + '...') if len(text) > 420 else text
        if feats:
            lo, hi = bisect.bisect_left(times, a), bisect.bisect_left(times, b)
            kinds = pair_kind[max(1, lo):hi]
            row['cuts'] = sum(1 for s in shots if a <= s['start_s'] < b and s['begins_with'] in ('cut', 'transition'))
            row['motion_share'] = _r(sum(1 for x in kinds if x == 'motion') / len(kinds), 3) if kinds else None
            fr = feats[lo:hi]
            row['luma'] = _r(statistics.mean(f['luma'] for f in fr), 1) if fr else None
            row['saturation'] = _r(statistics.mean(f['sat'] for f in fr), 1) if fr else None
            row['shots_seen'] = sum(1 for s in shots if s['start_s'] < b and s['end_s'] > a)
        out.append(row)
    return out


def _thirds(wins, key, duration):
    if not wins or not duration:
        return None
    res = []
    for i in range(3):
        a, b = duration * i / 3, duration * (i + 1) / 3
        vals = [w.get(key) for w in wins if a <= w['start_s'] < b and w.get(key) is not None]
        res.append(_r(statistics.median(vals)) if vals else None)
    return res


def summarize(duration, words, audio, shots, pair_kind, wins, segments=None):
    s = {'duration_s': _r(duration)}
    if words:
        whole = span_stats(words, audio, segments=segments)
        nar = {'words': len(words), 'speech_rate_wpm': whole.get('speech_rate_wpm'),
               'pauses_per_min': _r(whole['pauses'] / (duration / 60), 2) if duration else None,
               'rate_across_windows_wpm': _dist([w.get('speech_rate_wpm') for w in wins], 0),
               'by_third': {'speech_rate_wpm': _thirds(wins, 'speech_rate_wpm', duration)}}
        if audio:
            nar.update({'register_hz': audio.get('ref_f0_hz'),
                        'pitch_range_st': _dist([w.get('pitch_range_st') for w in wins]),
                        'pitch_movement_st': _dist([w.get('pitch_movement_st') for w in wins]),
                        'loudness_contrast_db': _dist([w.get('loudness_contrast_db') for w in wins]),
                        'gap_level_rel_speech_db': _dist([g['rel_db'] for g in audio['gaps']], 1)})
            nar['by_third'].update({k: _thirds(wins, k, duration) for k in
                                    ('pitch_range_st', 'pitch_movement_st', 'loudness_contrast_db')})
        s['narration'] = nar
    if shots:
        lengths = [x['length_s'] for x in shots]
        kinds = [k for k in pair_kind[1:]]
        s['picture'] = {
            'shots': len(shots),
            'cuts_per_min': _r((len(shots) - 1) / (duration / 60), 2) if duration else None,
            'shot_length_s': _dist(lengths, 1), 'longest_shot_s': _r(max(lengths), 1),
            'boundaries': {k: sum(1 for x in shots if x['begins_with'] == k) for k in ('cut', 'transition')},
            'moving_time_share': _r(sum(1 for k in kinds if k == 'motion') / len(kinds), 3) if kinds else None,
            'still_time_share': _r(sum(1 for k in kinds if k == 'still') / len(kinds), 3) if kinds else None,
            'flashes': sum(1 for k in kinds if k == 'flash'),
            'same_picture_again': sum(1 for x in shots if x.get('same_picture_as_shot')),
            'brightness_across_shots': _dist([x['luma'] for x in shots], 1),
            'saturation_across_shots': _dist([x['saturation'] for x in shots], 1),
            'by_third': {'cuts': [sum(w.get('cuts') or 0 for w in wins if duration * i / 3 <= w['start_s'] < duration * (i + 1) / 3)
                                  for i in range(3)],
                         'motion_share': _thirds(wins, 'motion_share', duration)}}
    return s


# ---------------------------------------------------------------- watch sheets

def _font(size):
    try:
        from PIL import ImageFont
    except ImportError:
        return None
    for name in ('arial.ttf', 'segoeui.ttf', 'DejaVuSans.ttf', 'LiberationSans-Regular.ttf'):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def _wrap(text, width, lines):
    words, rows, cur = text.split(), [], ''
    for w in words:
        if len(cur) + len(w) + 1 > width:
            rows.append(cur)
            cur = w
            if len(rows) == lines:
                break
        else:
            cur = (cur + ' ' + w).strip()
    if len(rows) < lines and cur:
        rows.append(cur)
    if len(rows) == lines and len(' '.join(rows)) < len(text):
        rows[-1] = rows[-1][:max(0, width - 3)] + '...'
    return rows


def _mmss(t):
    t = max(0, int(round(t)))
    return f'{t // 60:02d}:{t % 60:02d}'


def _mmss_tenths(t):
    t = max(0.0, float(t or 0))
    tenths = int(round(t * 10))
    return f'{tenths // 600:02d}:{(tenths // 10) % 60:02d}.{tenths % 10}'


def window_sheet(frames, out_path, title, words=()):
    """One contact sheet of a closer look (inspect-window): every frame of the window in order, each with its own
    time, and the words said during the window under the title. frames: [(t_s, path)]."""
    from PIL import Image, ImageDraw
    cols = 6
    tw, th = 240, 135
    rows = max(1, math.ceil(len(frames) / cols))
    head = 52
    sheet = Image.new('RGB', (cols * tw, head + rows * (th + 18)), (18, 18, 18))
    draw = ImageDraw.Draw(sheet)
    f_small, f_head = _font(12), _font(15)
    draw.text((8, 6), title, fill=(235, 235, 235), font=f_head)
    said = ' '.join(_clean(w.get('text') or '') for w in words)
    if said:
        draw.text((8, 27), _wrap(said, 150, 1)[0], fill=(200, 200, 200), font=f_small)
    for j, (ts, fp) in enumerate(frames):
        x, y = (j % cols) * tw, head + (j // cols) * (th + 18)
        try:
            im = Image.open(fp).convert('RGB')
            im.thumbnail((tw - 4, th - 4))
            sheet.paste(im, (x + (tw - im.width) // 2, y + (th - im.height) // 2))
        except OSError:
            pass
        draw.text((x + 4, y + th + 1), _mmss_tenths(ts), fill=(255, 210, 90), font=f_small)
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_path, quality=85)
    return str(out_path)


def render_sheets(feats, words, wins, out_dir, label, duration, tiles=None):
    """One JPEG per minute: a frame every SHEET_STEP_S seconds with the words spoken during those seconds. tiles, when
    a list, gets each tile's step start and the time of the frame it shows."""
    from PIL import Image, ImageDraw
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob('sheet-*.jpg'):
        old.unlink()
    times = [f['t'] for f in feats]
    f_small, f_head = _font(13), _font(16)
    per = SHEET_COLS * SHEET_ROWS
    span = per * SHEET_STEP_S
    paths = []
    for m in range(int(math.ceil(duration / span))):
        t0 = m * span
        sheet = Image.new('RGB', (SHEET_COLS * TILE_W, 34 + SHEET_ROWS * (TILE_H + CAPTION_H)), (18, 18, 18))
        draw = ImageDraw.Draw(sheet)
        mw = [w for w in wins if t0 <= w['start_s'] < t0 + span]

        def agg(key, fn=sum):
            vals = [w.get(key) for w in mw if w.get(key) is not None]
            return fn(vals) if vals else None
        bits = [f'{label}  {_mmss(t0)}-{_mmss(min(duration, t0 + span))}']
        if agg('cuts') is not None:
            bits.append(f'cuts {agg("cuts")}')
        mo = agg('motion_share', lambda v: statistics.mean(v))
        if mo is not None:
            bits.append(f'moving {mo:.0%}')
        rate = agg('speech_rate_wpm', lambda v: statistics.median(v))
        if rate is not None:
            bits.append(f'{rate:.0f} wpm')
        pr = agg('pitch_range_st', lambda v: statistics.median(v))
        if pr is not None:
            bits.append(f'pitch range {pr:.1f} st')
        draw.text((8, 8), '   '.join(bits), fill=(235, 235, 235), font=f_head)
        for j in range(per):
            t = t0 + j * SHEET_STEP_S
            if t >= duration:
                break
            x, y = (j % SHEET_COLS) * TILE_W, 34 + (j // SHEET_COLS) * (TILE_H + CAPTION_H)
            shown = t
            if times:
                i = min(len(times) - 1, max(0, bisect.bisect_left(times, t + SHEET_STEP_S / 2) - 1))
                shown = times[i]
                if tiles is not None:
                    tiles.append({'step_s': _r(t, 3), 'frame_s': _r(shown, 4)})
                try:
                    im = Image.open(feats[i]['path']).convert('RGB')
                    im.thumbnail((TILE_W - 4, TILE_H - 4))
                    sheet.paste(im, (x + (TILE_W - im.width) // 2, y + (TILE_H - im.height) // 2))
                except OSError:
                    pass
            said = ' '.join(_clean(w['text']) for w in words if t <= w['start_s'] < t + SHEET_STEP_S)
            # the picture's own time; the words are those said from the step's start, five seconds of them
            draw.text((x + 6, y + TILE_H + 2), f'{_mmss_tenths(shown)}  words {_mmss(t)}-{_mmss(t + SHEET_STEP_S)}',
                      fill=(255, 210, 90), font=f_small)
            for li, row in enumerate(_wrap(said, 44, 4)):
                draw.text((x + 6, y + TILE_H + 17 + li * 15), row, fill=(225, 225, 225), font=f_small)
        p = out_dir / f'sheet-{m + 1:03d}.jpg'
        sheet.save(p, quality=82)
        paths.append(str(p))
    return paths


# ---------------------------------------------------------------- one call

READING = ('Measurements, not verdicts. Compare with the references measured the same way and decide what they mean '
           'for this story; a number that differs from the references is a question to look into, not a fault.')


def profile(label, duration, frames=None, wav=None, words=None, sheets_dir=None, segments=None, fps=None,
            sampler=None):
    """Everything above for one video (or one narration, with no frames): summary, windows, shots, sheets.
    segments: Whisper's speech segments as (start_s, end_s), the pipeline's WPM yardstick for speaking time. fps: the
    rate the frames were sampled at (read from their times when not given); it is written beside the measurements,
    since a cut count depends on it. sampler: how the frames were picked (SAMPLER: each at its own timestamp)."""
    words = words or []
    feats = frame_features(frames) if frames else []
    if feats and not fps and len(feats) > 1:
        gaps = sorted(feats[j]['t'] - feats[j - 1]['t'] for j in range(1, len(feats)))
        fps = round(1.0 / gaps[len(gaps) // 2], 3) if gaps[len(gaps) // 2] > 0 else None
    shots, kinds, _ = segment_shots(feats) if feats else ([], [], [])
    audio = audio_features(wav, words) if (wav and words) else None
    if not duration:
        duration = max([feats[-1]['t'] if feats else 0.0, words[-1]['end_s'] if words else 0.0])
    wins = windows(duration, words, audio, feats, shots, kinds, segments)
    summ = summarize(duration, words, audio, shots, kinds, wins, segments)
    if summ.get('picture') is not None:
        summ['picture']['sampled_fps'] = fps
    tiles = []
    sheets = render_sheets(feats, words, wins, sheets_dir, label, duration, tiles) if (sheets_dir and feats) else []
    return {'label': label, 'method': METHOD_VERSION, 'duration_s': _r(duration), 'sampled_fps': fps if feats else None,
            'summary': summ, 'windows': wins, 'shots': shots, 'sheets': sheets, 'sheet_tiles': tiles,
            'inspect_candidates': inspect_candidates(feats, kinds, shots) if feats else [],
            'sampler': sampler if feats else None,
            'thresholds': thresholds(fps if feats else None),
            'unknowns': unknowns(fps if feats else None, sampler if feats else None),
            'reading': READING}


ENV_HOP = 320                # 20 ms at 16 kHz: the loudness envelopes a narration is found by inside a mix


def _load_mono(path):
    np, librosa, sf = _audio_deps()
    y, sr = sf.read(str(path), dtype='float32', always_2d=False)
    if getattr(y, 'ndim', 1) > 1:
        y = y.mean(axis=1)
    if sr != SR:
        y = librosa.resample(y, orig_sr=sr, target_sr=SR)
    return y


# ---------------------------------------------------------------- the silence between two lines, from the audio itself
# Whisper's word times place a line's end and the next line's start to within about 0.2 s (measured 2026-11-21 on a
# 35-line Eleven v4 part: the medians agree within 0.01 s, single lines differ by up to 0.2 s). A held silence is
# measured where it really is: frames more than QUIET_UNDER_DB under the narration's speech level (its 90th-percentile
# frame) are quiet, and the gap is the quiet run around Whisper's boundary. On that part, 35 dB matched Whisper's
# median gap within 0.01 s (30 dB: +0.01, 40 dB: -0.03, 45 dB: -0.05). A breath or a click inside a gap (a short stretch
# that stays well under speech) does not split it. The same measure reads the narration before and after a hold is
# inserted, so the edit's silences are verified with the yardstick that decided them.
GAP_HOP_S = 0.01
QUIET_UNDER_DB = 35.0
BRIDGE_MAX_S = 0.12         # a non-quiet stretch this short inside a gap ...
BRIDGE_UNDER_DB = 25.0      # ... that stays this far under the speech level is a breath or a click, not a word
GAP_SEARCH_S = 0.4          # how far from Whisper's boundary the silence may lie


def level_frames(y):
    """Loudness in dB of every 10 ms of a mono 16 kHz signal (20 ms windows)."""
    np, _, _ = _audio_deps()
    hop = int(SR * GAP_HOP_S)
    win = 2 * hop
    if len(y) < win:
        return np.full(1, -140.0)
    c = np.concatenate(([0.0], np.cumsum(np.asarray(y, dtype='float64') ** 2)))
    starts = np.arange(0, len(y) - win + 1, hop)
    power = (c[starts + win] - c[starts]) / win
    return 20 * np.log10(np.sqrt(np.maximum(power, 0)) + 1e-7)


def speech_level(levels):
    """The narration's speech level: its 90th-percentile 10 ms frame (the voice, not the silences)."""
    np, _, _ = _audio_deps()
    return float(np.percentile(levels, 90)) if len(levels) else 0.0


def quiet_run(levels, ref_db, t_s, duration_s=None, search_s=GAP_SEARCH_S):
    """The silence around time t_s: the run of quiet 10 ms frames nearest to it (within search_s), widened across
    breath- or click-short stretches that stay well under speech. (start_s, end_s), or None when nothing near t_s is
    quiet. A run that reaches the last frame ends at duration_s (the file's own end)."""
    n = len(levels)
    if not n:
        return None
    quiet = levels < ref_db - QUIET_UNDER_DB
    low = levels < ref_db - BRIDGE_UNDER_DB
    i = min(n - 1, max(0, int(round(t_s / GAP_HOP_S))))
    k = int(round(search_s / GAP_HOP_S))
    near = [j for j in range(max(0, i - k), min(n, i + k + 1)) if quiet[j]]
    if not near:
        return None
    j = min(near, key=lambda x: (abs(x - i), x))
    a = b = j
    bridge = int(round(BRIDGE_MAX_S / GAP_HOP_S))
    while True:
        while a > 0 and quiet[a - 1]:
            a -= 1
        m = a - 1          # a short low stretch, then quiet again: still the same silence
        while m >= 0 and not quiet[m] and low[m] and a - m <= bridge:
            m -= 1
        if m >= 0 and quiet[m] and a - m - 1 <= bridge and m < a - 1:
            a = m
            continue
        break
    while True:
        while b < n - 1 and quiet[b + 1]:
            b += 1
        m = b + 1
        while m < n and not quiet[m] and low[m] and m - b <= bridge:
            m += 1
        if m < n and quiet[m] and m - b - 1 <= bridge and m > b + 1:
            b = m
            continue
        break
    start = (a + 0.5) * GAP_HOP_S
    end = (b + 1.5) * GAP_HOP_S
    if b >= n - 1 and duration_s is not None:
        end = float(duration_s)
    if a == 0:
        start = 0.0
    return (round(start, 3), round(end, 3))


def line_gaps(wav, rows, last_index=None):
    """The silence after each line as the audio has it. rows: [{'index', 'start_s', 'end_s'}] in narration order, on
    the file's clock (Whisper's times); last_index: the script's last line. For each line: {'index', 'gap_s', 'span_s':
    [start, end], 'basis'}: 'audio' (the quiet run around Whisper's boundary, or the quiet tail after the script's last
    line) or 'whisper' (no quiet run near the boundary: Whisper's own gap is all there is). A line whose next line is not
    in this audio yet (its part not recorded) has gap_s None and basis 'unknown': the silence after it exists only once
    both sides are recorded."""
    y = _load_mono(wav)
    levels = level_frames(y)
    ref = speech_level(levels)
    dur = len(y) / SR
    out = []
    order = [r for r in rows if r.get('start_s') is not None and r.get('end_s') is not None]
    for r, nx in zip(order, order[1:] + [None]):
        if nx is not None and int(nx['index']) != int(r['index']) + 1:
            nx = 'gap'
        if nx == 'gap' or (nx is None and last_index is not None and int(r['index']) != int(last_index)):
            out.append({'index': r['index'], 'gap_s': None, 'span_s': None, 'basis': 'unknown'})
            continue
        if nx is None:      # after the script's last line: the quiet tail of the file, if it has one
            run = quiet_run(levels, ref, dur, duration_s=dur, search_s=0.05)
            run = run if run and run[1] >= dur - GAP_HOP_S else None
            span = [run[0], round(dur, 3)] if run else [round(min(float(r['end_s']), dur), 3), round(dur, 3)]
            out.append({'index': r['index'], 'gap_s': round(max(0.0, span[1] - span[0]), 3), 'span_s': span,
                        'basis': 'audio' if run else 'whisper', 'last_line': True})
            continue
        mid = (float(r['end_s']) + float(nx['start_s'])) / 2
        run = quiet_run(levels, ref, mid, duration_s=dur)
        if run:
            out.append({'index': r['index'], 'gap_s': round(run[1] - run[0], 3), 'span_s': list(run), 'basis': 'audio'})
        else:
            out.append({'index': r['index'], 'gap_s': round(max(0.0, float(nx['start_s']) - float(r['end_s'])), 3),
                        'span_s': [round(float(r['end_s']), 3), round(float(nx['start_s']), 3)], 'basis': 'whisper'})
    for g in out:
        if g['basis'] == 'audio' and g.get('span_s'):
            detail = gap_detail(levels, ref, g['span_s'], dur, last_line=bool(g.get('last_line')))
            if detail:
                g.update(detail)
    return {'speech_level_db': round(ref, 1), 'quiet_under_db': QUIET_UNDER_DB, 'duration_s': round(dur, 3),
            'gaps': out}


# Inside one silence. A gap can hold a breath or a click between stretches of true quiet (bridged above). An added
# silence goes in the middle of the LONGEST quiet stretch: an intake of breath just before the next line stays with
# that line, a release just after the last word stays with it, and the decaying end of the last word is never cut.
# How loud the voice's own silence is (its room tone, in dB under the speech level) decides whether there is any
# material a fade could work on: under AUDIBLE_FLOOR_UNDER_DB it is silence already (one eleven_v4 voice measured
# about 62 dB under its speech, 2026-11-21), and a fade would change nothing anyone can hear.
AUDIBLE_FLOOR_UNDER_DB = 55.0


def gap_detail(levels, ref, span, dur, last_line=False):
    """The quiet stretches inside one silence (span_s, on the file's clock): the longest one (`subrun_s`), where an added
    silence goes (`insert_at_s`: its middle; after the script's last line, the end of the file), the level of the
    voice's own silence there (`floor_under_speech_db`) and how much non-quiet material (a breath, a click) the
    silence holds (`other_material_s`). None when nothing in it is quiet."""
    np, _, _ = _audio_deps()
    a = max(0, min(int(round(span[0] / GAP_HOP_S)), len(levels) - 1))
    b = max(a + 1, min(int(round(span[1] / GAP_HOP_S)), len(levels)))
    seg = levels[a:b]
    quiet = seg < ref - QUIET_UNDER_DB
    runs, k = [], 0
    while k < len(seg):
        if quiet[k]:
            j = k
            while j + 1 < len(seg) and quiet[j + 1]:
                j += 1
            runs.append((k, j))
            k = j + 1
        else:
            k += 1
    if not runs:
        return None
    lo, hi = max(runs, key=lambda x: (x[1] - x[0], -x[0]))
    if len(runs) > 1:
        # Something sounds inside the silence (a breath, a release). An intake of breath leads into the next phrase,
        # a release ends the last one: one past the middle of the silence (or at it) stays with the next line, the
        # added silence goes before it; one in the first half stays with the line before, the silence goes after it.
        # A stretch too short to split (under 40 ms) falls back to the longest quiet stretch.
        sounds = [(runs[k][1] + 1, runs[k + 1][0] - 1) for k in range(len(runs) - 1)]
        s0, s1 = max(sounds, key=lambda x: x[1] - x[0])
        k = sounds.index((s0, s1))
        pick = runs[k] if (s0 + s1) / 2 >= 0.45 * len(seg) else runs[k + 1]
        if (pick[1] - pick[0] + 1) * GAP_HOP_S >= 0.04:
            lo, hi = pick
    sub = [round((a + lo + 0.5) * GAP_HOP_S, 3), round(min(dur, (a + hi + 1.5) * GAP_HOP_S), 3)]
    if hi >= len(seg) - 1 and b >= len(levels):
        sub[1] = round(dur, 3)
    floor = float(np.median(seg[quiet]))
    return {'subrun_s': sub, 'insert_at_s': round(dur, 3) if last_line else round((sub[0] + sub[1]) / 2, 3),
            'floor_under_speech_db': round(ref - floor, 1),
            'other_material_s': round(float((~quiet).sum()) * GAP_HOP_S, 3)}


# ---------------------------------------------------------------- how a line ends and the next begins
# The pitch and level of the last quarter-second of a line, next to the line's own and to the same voice's other
# endings, say whether the voice lands the sentence (falls, softens: a silence after it reads as meant) or leaves it
# hanging (stays level or rises: a long silence after it can sound like a dropout). The next line's first quarter-
# second says how it starts again (a pitch reset is a fresh start). Facts for the director, never a verdict: a
# suspended ending can be exactly the joke. Pitch: pYIN at CADENCE_HOP (16 ms). Its floor is 40 Hz and its frame
# 128 ms because narrators often land a sentence in creaky voice, far below their speaking pitch: one eleven_v4 voice
# ended a line at about 50 Hz (2026-11-21), which a 65 Hz floor clipped and a 500 Hz ceiling stopped calling voiced,
# reading a falling ending as a rising one. The 400 Hz ceiling covers narration; a shout above it reads unvoiced.
CADENCE_HOP = 256
CADENCE_FMIN, CADENCE_FMAX, CADENCE_FRAME = 40.0, 400.0, 2048
LOUD_VOWEL_UNDER_DB = 25.0      # a pitched frame within 25 dB of the speech level: a vowel, not a creak or a breath
END_WINDOW_S = 0.25
BEFORE_WINDOW_S = 0.5


def line_cadence(wav, rows):
    """For each pair of consecutive lines (rows: [{'index', 'start_s', 'end_s', 'gap_span_s'?}] in order, on the
    file's clock): how the first ends: `last_vowel_vs_line_st` (the pitch of its last clearly voiced, loud quarter-
    second against the line's, in semitones: below = falling), `last_vowel_fall_st` (against the half-second before),
    `soft_end_s` (sound after that vowel before the silence: a creaky or breathy landing, a release, final
    consonants; a creak lands a line but cannot be pitch-read, so read it with the next two), `end_level_db` (its last
    quarter-second of sound against the line's level); what the silence holds (`other_material_s`: a breath, a click);
    and how the next line begins: `next_reset_st` (its first vowels against this ending: a reset up is a fresh start),
    `next_lead_in_s` (sound before its first vowel: a breath, unvoiced consonants), `next_onset_level_db`. `usual`:
    this voice's median of each, the yardstick one ending is read against. Measurements, never a verdict."""
    np, librosa, _ = _audio_deps()
    y = _load_mono(wav)
    levels = level_frames(y)
    ref = speech_level(levels)
    f0, voiced, _ = librosa.pyin(y, fmin=CADENCE_FMIN, fmax=CADENCE_FMAX, sr=SR, frame_length=CADENCE_FRAME,
                                 hop_length=CADENCE_HOP)
    voiced = voiced & np.isfinite(f0)
    out = {}
    if not voiced.any():
        return {'boundaries': out, 'usual': {}, 'speech_level_dbfs': round(ref, 1)}
    st = np.full(len(f0), np.nan)
    st[voiced] = 12 * np.log2(f0[voiced] / float(np.median(f0[voiced])))
    hop_s = CADENCE_HOP / SR

    def vframes(a, b):
        i0, i1 = max(0, int(a / hop_s)), min(len(st), int(math.ceil(b / hop_s)))
        return [i for i in range(i0, i1) if voiced[i]]

    def med(ix):
        return float(np.median(st[ix])) if ix else None

    def level(a, b, speech_only=False):
        i0, i1 = max(0, int(a / GAP_HOP_S)), min(len(levels), max(int(a / GAP_HOP_S) + 1, int(math.ceil(b / GAP_HOP_S))))
        seg = levels[i0:i1]
        if speech_only:
            seg = seg[seg >= ref - QUIET_UNDER_DB]
        return float(np.median(seg)) if len(seg) else None
    # Pitch is read only on clearly voiced, LOUD frames (vowels): a creaky or breathy ending is too aperiodic for any
    # pitch tracker (its voicing confidence measured about 0.01, the same as ordinary vowels of a synthetic voice, so
    # the tracker's yes/no there depends on context). That soft end is measured by what can be measured: how long it
    # lasts after the last vowel and how far the level has dropped.
    lvl_at = lambda i: levels[min(len(levels) - 1, int(i * hop_s / GAP_HOP_S))]
    loud = [bool(voiced[i]) and lvl_at(i) >= ref - LOUD_VOWEL_UNDER_DB for i in range(len(st))]

    def vowels(a, b):
        i0, i1 = max(0, int(a / hop_s)), min(len(st), int(math.ceil(b / hop_s)))
        return [i for i in range(i0, i1) if loud[i]]
    order = [r for r in rows if r.get('start_s') is not None and r.get('end_s') is not None]
    for r, nx in zip(order, order[1:]):
        if int(nx['index']) != int(r['index']) + 1:
            continue
        span = r.get('gap_span_s') or [float(r['end_s']), float(nx['start_s'])]
        line_v = vowels(float(r['start_s']), float(span[0]))
        if len(line_v) < 8:
            continue
        t_last = line_v[-1] * hop_s
        last = [i for i in line_v if i * hop_s >= t_last - END_WINDOW_S]
        before = [i for i in line_v if t_last - END_WINDOW_S - BEFORE_WINDOW_S <= i * hop_s < t_last - END_WINDOW_S]
        line_level = level(float(r['start_s']), float(span[0]), speech_only=True)
        end_level = level(float(span[0]) - END_WINDOW_S, float(span[0]), speech_only=True)
        row = {'last_vowel_vs_line_st': _r(med(last) - med(line_v), 1),
               'last_vowel_fall_st': _r(med(last) - med(before), 1) if before else None,
               'end_level_db': _r(end_level - line_level, 1) if end_level is not None and line_level is not None else None,
               'soft_end_s': _r(max(0.0, float(span[0]) - (t_last + hop_s)), 2)}
        a, b = max(0, int(round(span[0] / GAP_HOP_S))), min(len(levels), int(round(span[1] / GAP_HOP_S)))
        row['other_material_s'] = _r(float((levels[a:b] >= ref - QUIET_UNDER_DB).sum()) * GAP_HOP_S, 2) if b > a else 0.0
        next_v = vowels(float(nx['start_s']), float(nx['end_s']))
        if next_v:
            t_first = next_v[0] * hop_s
            first = [i for i in next_v if i * hop_s <= t_first + END_WINDOW_S]
            nl = level(float(nx['start_s']), float(nx['end_s']), speech_only=True)
            ol = level(float(span[1]), float(span[1]) + END_WINDOW_S, speech_only=True)
            row.update({'next_reset_st': _r(med(first) - med(last), 1),
                        'next_lead_in_s': _r(max(0.0, t_first - float(span[1])), 2),
                        'next_onset_level_db': _r(ol - nl, 1) if ol is not None and nl is not None else None})
        out[int(r['index'])] = row
    usual = {}
    for k in ('last_vowel_vs_line_st', 'last_vowel_fall_st', 'end_level_db', 'soft_end_s', 'next_reset_st',
              'next_lead_in_s', 'next_onset_level_db'):
        vals = [v[k] for v in out.values() if v.get(k) is not None]
        if vals:
            usual[k] = _r(statistics.median(vals), 2)
    return {'boundaries': out, 'usual': usual, 'lines_read': len(out), 'speech_level_dbfs': round(ref, 1),
            'pitch_hop_s': round(hop_s, 3)}


def voice_unchanged(orig_wav, edit_wav, cuts, excluded=(), probe_s=0.02, max_lag=4, tol=3):
    """The edit's narration is the recording, sample for sample, outside its added silences and decided fades. cuts:
    [(at_s, added_s)] in order on the recording's clock; excluded: [[a, b]] stretches (fades) on the same clock. For
    each stretch between splices, probes at a quarter, half and three quarters of it (away from splices and fades) are
    looked up in the edit within a few samples of where they must be and compared on the first channel. Returns the
    probes that do not match (empty: the voice is untouched)."""
    np, _, sf = _audio_deps()
    a, sra = sf.read(str(orig_wav), dtype='int16', always_2d=True)
    b, srb = sf.read(str(edit_wav), dtype='int16', always_2d=True)
    if sra != srb:
        return [{'problem': f'sample rates differ ({sra} and {srb}): the edit was resampled'}]
    a, b = a[:, 0].astype('int32'), b[:, 0].astype('int32')
    n = int(round(probe_s * sra))
    edges = [0.0] + [float(c[0]) for c in cuts] + [len(a) / sra]
    shifts = [0.0]
    for c in cuts:
        shifts.append(shifts[-1] + float(c[1]))
    bad = []
    for k in range(len(edges) - 1):
        lo, hi = edges[k] + 0.03, edges[k + 1] - 0.03
        if hi - lo < 3 * probe_s:
            continue
        for frac in (0.25, 0.5, 0.75):
            t = lo + (hi - lo) * frac
            if any(float(x0) - probe_s <= t <= float(x1) for x0, x1 in excluded):
                continue
            i = int(round(t * sra))
            o = a[i:i + n]
            j = i + int(round(shifts[k] * sra))
            best = None
            for lag in range(-max_lag, max_lag + 1):
                if j + lag < 0:
                    continue
                e = b[j + lag:j + lag + n]
                if len(e) == len(o) and len(o):
                    d = int(np.max(np.abs(o - e)))
                    best = d if best is None else min(best, d)
            if best is None or best > tol:
                bad.append({'at_s': round(t, 3), 'max_difference': best})
    return bad


def silence_at(wav, t_s, search_s=GAP_SEARCH_S):
    """The quiet run around one moment of a file (the check that an inserted hold is where it was decided, as long as
    decided): (start_s, end_s) or None."""
    y = _load_mono(wav)
    levels = level_frames(y)
    return quiet_run(levels, speech_level(levels), t_s, duration_s=len(y) / SR, search_s=search_s)


def silences_at(wav, times, search_s=GAP_SEARCH_S):
    """silence_at for several moments of one file, loading it once."""
    y = _load_mono(wav)
    levels = level_frames(y)
    ref = speech_level(levels)
    return [quiet_run(levels, ref, t, duration_s=len(y) / SR, search_s=search_s) for t in times]


def _envelope(y):
    """Loudness per 20 ms (dB) of a pre-emphasised signal: speech stands out over a low music bed."""
    np, _, _ = _audio_deps()
    if len(y) < 2 * ENV_HOP:
        return np.zeros(1)
    y = np.append(y[0], y[1:] - 0.97 * y[:-1])
    n = len(y) // ENV_HOP
    frames = y[:n * ENV_HOP].reshape(n, ENV_HOP)
    return 20 * np.log10(np.sqrt((frames ** 2).mean(axis=1)) + 1e-6)


def narration_in_mix(mix_wav, narration_wav, windows=12, win_s=20.0, search_s=3.0):
    """Where an approved narration sits inside a mix (the export): their loudness envelopes compared window by window
    along the narration, each window searched within +-search_s. Per window: the lag and how closely the two match.
    Over the film: the spread and the slope of the lag (a speed change drifts, a cut or an insert jumps; a stretch
    the narration has and the mix lacks is not found), and the level of everything else under the voice: the mix
    where the narration is silent against the mix where it speaks. Measurement only: what it means is read by the
    checks and the agents."""
    np, _, _ = _audio_deps()
    nar, mix = _envelope(_load_mono(narration_wav)), _envelope(_load_mono(mix_wav))
    fps = SR / ENV_HOP
    W, S = int(win_s * fps), int(search_s * fps)
    if len(nar) <= W:
        W = max(10, len(nar) - 1)
    speaking = nar > (np.percentile(nar, 98) - 30)
    starts = sorted(set(int(x) for x in np.linspace(0, max(0, len(nar) - W), max(1, windows))))
    rows = []
    for p in starts:
        seg = nar[p:p + W]
        if len(seg) < 10 or speaking[p:p + W].mean() < 0.25:
            continue
        sz = (seg - seg.mean()) / (seg.std() + 1e-9)
        best_c, best_l = -2.0, None
        for lag in range(-S, S + 1):
            q = p + lag
            if q < 0 or q + W > len(mix):
                continue
            c = mix[q:q + W]
            cz = (c - c.mean()) / (c.std() + 1e-9)
            v = float(np.dot(sz, cz) / len(sz))
            if v > best_c:
                best_c, best_l = v, lag
        rows.append({'at_s': _r(p / fps, 1), 'lag_s': _r(best_l / fps, 3) if best_l is not None else None,
                     'match': _r(best_c, 3)})
    good = [r for r in rows if r['lag_s'] is not None and r['match'] >= 0.5]
    lags = [r['lag_s'] for r in good]
    slope = None
    if len(good) >= 3:
        xs = np.array([r['at_s'] for r in good]) / 60.0
        slope = _r(float(np.polyfit(xs, np.array(lags), 1)[0]), 3)
    n = min(len(nar), len(mix))
    quiet, loud = mix[:n][~speaking[:n]], mix[:n][speaking[:n]]
    bed = _r(float(np.median(quiet) - np.median(loud)), 1) if len(quiet) > 50 and len(loud) > 50 else None
    return {'windows': rows, 'weak_windows': [r['at_s'] for r in rows if r['lag_s'] is None or r['match'] < 0.5],
            'median_lag_s': _r(statistics.median(lags), 3) if lags else None,
            'lag_spread_s': _r(max(lags) - min(lags), 3) if lags else None, 'lag_slope_s_per_min': slope,
            'bed_level_rel_speech_db': bed, 'narration_s': _r(len(nar) / fps, 1), 'mix_s': _r(len(mix) / fps, 1),
            'method': 'pre-emphasised 20 ms loudness envelopes, z-normalised, best lag per window within '
                      f'+-{search_s:g} s'}


def _frame_at(video, t, width=320):
    """One frame of a video at t seconds (BGR array), through ffmpeg; None when there is none."""
    np, cv2 = _np_cv()
    cmd = ['ffmpeg', '-hide_banner', '-loglevel', 'error', '-nostdin', '-ss', f'{max(0.0, float(t)):.3f}', '-i', str(video),
           '-frames:v', '1', '-vf', f'scale={int(width)}:-2', '-f', 'image2pipe', '-vcodec', 'png', '-']
    try:
        p = subprocess.run(cmd, capture_output=True, timeout=120)
    except (OSError, subprocess.SubprocessError):
        return None
    if p.returncode != 0 or not p.stdout:
        return None
    return cv2.imdecode(np.frombuffer(p.stdout, dtype=np.uint8), cv2.IMREAD_COLOR)


def _picture_features(img, cv2, width=640, n=1500):
    """ORB keypoints and descriptors of a picture at a working width: they survive a move, a zoom, a caption and an
    overlay over part of the frame, as a whole-picture comparison does not."""
    h, w = img.shape[:2]
    if w != width:
        img = cv2.resize(img, (int(width), max(2, int(h * width / w))), interpolation=cv2.INTER_AREA)
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY) if img.ndim == 3 else img
    return cv2.ORB_create(nfeatures=n).detectAndCompute(g, None)


def _picture_inliers(fa, fb, np, cv2):
    """How many keypoints of two pictures agree on one geometric mapping (ratio-tested matches, RANSAC homography)."""
    (ka, da), (kb, db) = fa, fb
    if da is None or db is None or len(ka) < 8 or len(kb) < 8:
        return 0
    pairs = cv2.BFMatcher(cv2.NORM_HAMMING).knnMatch(da, db, k=2)
    good = [q[0] for q in pairs if len(q) == 2 and q[0].distance < 0.75 * q[1].distance]
    if len(good) < 8:
        return 0
    src = np.float32([ka[g.queryIdx].pt for g in good]).reshape(-1, 1, 2)
    dst = np.float32([kb[g.trainIdx].pt for g in good]).reshape(-1, 1, 2)
    _h, mask = cv2.findHomography(src, dst, cv2.RANSAC, 5.0)
    return int(mask.sum()) if mask is not None else 0


PICTURE_FOUND = 15          # inliers: the still is in the frame (measured on a real export: median 362 when it is)
PICTURE_OTHER = 30          # inliers another still needs to say the frame shows it instead


def picture_matches(video, samples, stills):
    """For each sample {'at_s', 'expect'} (a time in the export and the still file the project shows there): whether the
    export's frame there shows that still, by keypoints that agree on one geometric mapping (a camera move, a caption or
    an overlay over part of the frame leaves plenty). When the expected still is not found, every other still of the
    project is tried. verdict: 'found'; 'another' (another still clearly matches and the expected does not); 'unseen'
    (nothing matches well: a full-frame card, a dark frame). Measurement only: the checks say what a verdict means.
    Measured on one real export (2026-11-24): 85 of 92 shots found, 7 under full-frame overlays unseen, none 'another'.
    A sample with 'expect_at_s' expects a moving picture: 'expect' is then a clip, and the export's frame is held to that
    clip's own frame at expect_at_s seconds into its file."""
    np, cv2 = _np_cv()
    feats = {}
    for st in stills:
        try:
            img = cv2.imdecode(np.fromfile(str(st), dtype=np.uint8), cv2.IMREAD_COLOR)
        except (OSError, ValueError):
            img = None
        if img is not None:
            feats[str(st).lower().replace(chr(92), '/')] = (str(st), _picture_features(img, cv2))
    rows = []
    for smp in samples:
        exp = str(smp['expect']).lower().replace(chr(92), '/')
        row = {'at_s': smp['at_s'], 'expect': str(smp['expect']), 'shot': smp.get('shot')}
        frame = _frame_at(video, smp['at_s'], width=640)
        want = feats.get(exp, (None, None))[1]
        if smp.get('expect_at_s') is not None:
            # a shot that moves: the expected picture is its clip's own frame at that moment of the clip
            row['expect_at_s'] = smp['expect_at_s']
            own = _frame_at(smp['expect'], smp['expect_at_s'], width=640)
            want = _picture_features(own, cv2) if own is not None else None
        if frame is None or want is None:
            rows.append({**row, 'verdict': 'unseen', 'error': 'no frame' if frame is None else 'still not readable'})
            continue
        ff = _picture_features(frame, cv2)
        e = _picture_inliers(ff, want, np, cv2)
        if e >= PICTURE_FOUND:
            rows.append({**row, 'verdict': 'found', 'inliers': e})
            continue
        best = max(((_picture_inliers(ff, v[1], np, cv2), v[0]) for k, v in feats.items() if k != exp),
                   default=(0, None))
        verdict = 'another' if best[0] >= PICTURE_OTHER and best[0] >= 2 * e + 10 else 'unseen'
        rows.append({**row, 'verdict': verdict, 'inliers': e, 'best': best[1], 'best_inliers': best[0]})
    return rows


def delivery(label, wav, words, spans=None, segments=None):
    """The narration alone (a recorded part, a whole narration, a voice preview): its delivery over the whole and,
    when spans are given ({name: (start_s, end_s)}), over each span (a beat)."""
    audio = audio_features(wav, words) if words else None
    duration = audio['duration_s'] if audio else (words[-1]['end_s'] if words else 0.0)
    wins = windows(duration, words, audio, [], [], [], segments)
    out = {'label': label, 'method': METHOD_VERSION, 'duration_s': _r(duration),
           'summary': summarize(duration, words, audio, [], [], wins, segments).get('narration'), 'windows': wins,
           'thresholds': thresholds(), 'unknowns': unknowns(), 'reading': READING}
    if spans:
        out['spans'] = {k: {'start_s': _r(a), 'end_s': _r(b), **span_stats(words, audio, a, b, segments)}
                        for k, (a, b) in spans.items()}
    return out


# ---------------------------------------------------------------- the voice sheet: how a stretch was really spoken
# No agent here hears. A voice still has a shape that can be drawn: where the pitch lifts and lands, which words are
# pushed (higher, louder or held longer than the words around them), where the silences fall and how the stretch ends.
# The sheet draws that over the words, so a director reads a line the way an editor reads a waveform, and sets two
# takes of one line beside each other by what each really did. It measures the sound; it does not hear it: warmth,
# charm and whether a line is believable are not on the sheet.
VS_PAD_S = 0.3               # sound shown before and after the stretch
VS_ROW_S = 9.0               # seconds per drawn row (a longer stretch wraps onto more rows)
VS_PX_PER_S = 170
VS_PAUSE_S = 0.18            # a silence this long inside the stretch is drawn with its length
VS_ST_LO, VS_ST_HI = -12.0, 14.0
VS_DB_LO, VS_DB_HI = -36.0, 6.0
VS_STANDOUT = 1.5            # a word this many (robust) deviations above the stretch's other words stands out
VS_READING = ('A drawing of the sound, never a hearing of it. It shows where the pitch lifts and lands, which words '
              'were pushed (higher, louder or held longer than the words around them), where the silences fall and '
              'how the stretch ends, so a line can be read beside what its beat asked for and two takes beside each '
              'other. Warmth, charm and whether a line is believable are not on it: those are a person\'s ear. Word '
              'edges are Whisper\'s (about a tenth of a second loose), so a push shown on a small word beside a strong '
              'one usually belongs to the strong one; a creaky or whispered sound has no readable pitch.')


def syllables(word):
    """A rough syllable count (groups of vowels; a figure counts by its digits): the yardstick for how long a word was
    held. Rough on purpose: it only has to tell a held word from a quick one."""
    w = str(word or '').lower()
    letters = re.sub(r'[^a-z]', '', w)
    if not letters:
        digits = sum(ch.isdigit() for ch in w)
        return max(1, round(digits * 1.6)) if digits else 1
    n = len(re.findall(r'[aeiouy]+', letters))
    if letters.endswith('e') and not letters.endswith(('le', 'ee', 'ie')) and n > 1:
        n -= 1
    return max(1, n)


def _robust(vals, floor):
    vs = [v for v in vals if v is not None]
    if len(vs) < 4:
        return None, None
    med = statistics.median(vs)
    mad = statistics.median([abs(v - med) for v in vs]) * 1.4826
    return med, max(mad, floor)


def voice_stretch(y, words, a, b, ref_f0=None, ref_db=None):
    """What the voice did between a and b seconds of a mono 16 kHz signal y. The contours every 10 ms (pitch in
    semitones from ref_f0, the narrator's usual, or from this stretch's own middle; level in dB from ref_db, the
    narrator's speech level, or this stretch's), and for each word its pitch, level and length per syllable, with how
    far each stands out from the other words of the stretch. words: [{'start_s', 'end_s', 'text'}] on the signal's
    clock. Returns the facts and, under '_draw', the arrays the sheet is drawn from."""
    np, librosa, _ = _audio_deps()
    total = len(y) / SR
    lo, hi = max(0.0, a - VS_PAD_S), min(total, b + VS_PAD_S)
    seg = np.asarray(y[int(lo * SR):int(hi * SR)], dtype='float32')
    if len(seg) < CADENCE_FRAME:
        seg = np.pad(seg, (0, CADENCE_FRAME - len(seg)))
    hop = int(SR * GAP_HOP_S)
    f0, voiced, _ = librosa.pyin(seg, fmin=CADENCE_FMIN, fmax=CADENCE_FMAX, sr=SR, frame_length=CADENCE_FRAME,
                                 hop_length=hop)
    voiced = voiced & np.isfinite(f0)
    lv = level_frames(seg)
    n = min(len(f0), len(lv))
    f0, voiced, lv = f0[:n], voiced[:n], lv[:n]
    own_db = float(speech_level(lv))
    ref_db = own_db if ref_db is None else float(ref_db)
    loud = voiced & (lv >= ref_db - LOUD_VOWEL_UNDER_DB)
    own = float(np.median(f0[loud])) if loud.any() else None
    ref = float(ref_f0) if ref_f0 else own
    st = np.full(n, np.nan)
    if ref:
        st[voiced] = 12 * np.log2(f0[voiced] / ref)
    quiet = lv < ref_db - QUIET_UNDER_DB

    def fr(t):
        return int(round((float(t) - lo) / GAP_HOP_S))

    rows = []
    for w in words:
        if float(w['end_s']) <= a - 0.05 or float(w['start_s']) >= b + 0.05:
            continue
        k0 = max(0, min(n - 1, fr(w['start_s'])))
        k1 = max(k0 + 1, min(n, fr(w['end_s'])))
        vl = [k for k in range(k0, k1) if loud[k]]
        snd = [k for k in range(k0, k1) if not quiet[k]]        # Whisper's edges run into the silence: the sound only
        dur = (snd[-1] - snd[0] + 1) * GAP_HOP_S if snd else max(0.0, float(w['end_s']) - float(w['start_s']))
        syl = syllables(w['text'])
        rows.append({'text': _clean(w['text']), 'start_s': _r(w['start_s'], 3), 'end_s': _r(w['end_s'], 3),
                     'pitch_st': _r(float(np.median(st[vl])), 1) if vl and ref else None,
                     'pitch_peak_st': _r(float(np.percentile(st[vl], 90)), 1) if vl and ref else None,
                     'level_db': _r(float(np.percentile(lv[k0:k1], 75)) - ref_db, 1),
                     'sound_s': _r(dur, 2), 'syllables': syl, 's_per_syllable': _r(dur / syl, 3)})
    # how far each word stands out from the others of this stretch, on each of the three ways a word is pushed
    mp, sp = _robust([r['pitch_peak_st'] for r in rows], 1.0)
    ml, sl = _robust([r['level_db'] for r in rows], 1.5)
    lens = [math.log2(r['s_per_syllable']) if r['s_per_syllable'] and r['s_per_syllable'] > 0 else None for r in rows]
    md, sd = _robust(lens, 0.35)
    for r, ln in zip(rows, lens):
        z = {'pitch': _r((r['pitch_peak_st'] - mp) / sp, 1) if mp is not None and r['pitch_peak_st'] is not None else None,
             'level': _r((r['level_db'] - ml) / sl, 1) if ml is not None and r['level_db'] is not None else None,
             'length': _r((ln - md) / sd, 1) if md is not None and ln is not None else None}
        r['stands_out'] = z
        r['weight'] = _r(sum(max(0.0, v) for v in z.values() if v is not None), 1)
    ranked = sorted([r for r in rows if (r['weight'] or 0) >= VS_STANDOUT], key=lambda r: -r['weight'])[:3]
    standouts = []
    for k, r in enumerate(ranked):
        r['rank'] = k + 1
        how = []
        z = r['stands_out']
        if (z.get('pitch') or 0) >= 1 and mp is not None:
            how.append(f"{r['pitch_peak_st'] - mp:+.1f} st above the stretch's words")
        if (z.get('level') or 0) >= 1 and ml is not None:
            how.append(f"{r['level_db'] - ml:+.1f} dB louder")
        if (z.get('length') or 0) >= 1 and md is not None:
            how.append(f"held {2 ** (math.log2(r['s_per_syllable']) - md):.1f}x the usual length per syllable")
        standouts.append({'rank': k + 1, 'word': r['text'], 'at_s': r['start_s'], 'weight': r['weight'], 'how': how})
    # the silences inside the stretch, from the sound itself
    pauses, k = [], max(0, fr(a))
    end_k = min(n, fr(b))
    while k < end_k:
        if quiet[k]:
            j = k
            while j < end_k and quiet[j]:
                j += 1
            if (j - k) * GAP_HOP_S >= VS_PAUSE_S and k > fr(a) and j < end_k:
                t0, t1 = lo + k * GAP_HOP_S, lo + j * GAP_HOP_S
                before = [r for r in rows if (r['start_s'] + r['end_s']) / 2 <= t0 + 0.05]
                pauses.append({'after': before[-1]['text'] if before else None, 'start_s': _r(t0, 2),
                               'length_s': _r(t1 - t0, 2)})
            k = j
        else:
            k += 1
    in_k = [k for k in range(max(0, fr(a)), min(n, fr(b))) if loud[k]]
    sts = st[in_k] if in_k and ref else np.array([])
    ending = {}
    if len(in_k) >= 8 and ref:
        t_last = in_k[-1] * GAP_HOP_S
        last = [k for k in in_k if k * GAP_HOP_S >= t_last - END_WINDOW_S]
        ending = {'last_vowel_vs_stretch_st': _r(float(np.median(st[last]) - np.median(sts)), 1),
                  'reads': 'falls' if np.median(st[last]) - np.median(sts) <= -1.5 else
                           'rises' if np.median(st[last]) - np.median(sts) >= 1.5 else 'stays level'}
    span = max(0.01, b - a)
    spoken = sum(r['sound_s'] or 0 for r in rows)
    facts = {'start_s': _r(a, 2), 'end_s': _r(b, 2), 'duration_s': _r(span, 2), 'words': rows,
             'word_count': len(rows), 'speech_rate_wpm': _r(len(rows) / (span / 60), 0) if len(rows) >= 3 else None,
             'syllables_per_s': _r(sum(r['syllables'] for r in rows) / spoken, 1) if spoken > 0.3 else None,
             'pitch_range_st': _r(float(np.percentile(sts, 90) - np.percentile(sts, 10)), 1) if len(sts) >= 8 else None,
             'pitch_low_st': _r(float(np.percentile(sts, 5)), 1) if len(sts) >= 8 else None,
             'pitch_high_st': _r(float(np.percentile(sts, 95)), 1) if len(sts) >= 8 else None,
             'level_range_db': _r(float(np.percentile(lv[in_k], 90) - np.percentile(lv[in_k], 10)), 1) if len(in_k) >= 8 else None,
             'pauses': pauses, 'longest_pause_s': max([p['length_s'] for p in pauses], default=0.0),
             'standouts': standouts, 'ending': ending,
             'register_hz': _r(ref, 1), 'own_middle_hz': _r(own, 1), 'speech_level_dbfs': _r(ref_db, 1),
             'reading': VS_READING}
    facts['_draw'] = {'lo': lo, 'hi': hi, 'st': st, 'loud': loud, 'voiced': voiced, 'lv': lv - ref_db, 'quiet': quiet}
    return facts


def voice_sheet(y, words, a, b, out_path, title, ref_f0=None, ref_db=None, notes=(), marks=()):
    """Draw one stretch as a sheet (PNG) and return its facts (voice_stretch, without the arrays). notes: lines printed
    under the title (what the moment asked for). marks: [(t_s, label)] drawn as upright lines (where a script line
    starts)."""
    from PIL import Image, ImageDraw
    facts = voice_stretch(y, words, a, b, ref_f0=ref_f0, ref_db=ref_db)
    d = facts.pop('_draw')
    lo, hi, st, loud, voiced, lv, quiet = d['lo'], d['hi'], d['st'], d['loud'], d['voiced'], d['lv'], d['quiet']
    n = len(st)
    ML, MR = 60, 24
    row_w = int(VS_ROW_S * VS_PX_PER_S)
    W = ML + row_w + MR
    P_H, L_H, B_H, GAP = 190, 54, 60, 30
    row_h = GAP + P_H + 6 + L_H + 4 + B_H
    span_all = max(0.5, hi - lo)
    nrows = max(1, int(round(span_all / VS_ROW_S)))     # a little over one row is squeezed into it, never a sliver
    if span_all / nrows > VS_ROW_S * 1.35:
        nrows += 1
    row_s = max(span_all / nrows, VS_ROW_S * 0.5)       # a short line is drawn larger, up to twice
    px_s = row_w / row_s
    f_title, f_txt, f_small, f_word = _font(20), _font(14), _font(12), _font(15)
    note_rows = []
    for nt in notes:
        note_rows += _wrap(str(nt), 200, 3)
    head_h = 70 + 18 * len(note_rows) + 6
    foot_h = 64
    img = Image.new('RGB', (W, head_h + nrows * row_h + foot_h), (16, 16, 20))
    dr = ImageDraw.Draw(img)
    dr.text((ML, 10), str(title), fill=(240, 240, 240), font=f_title)
    bits = [f"{facts['duration_s']:.1f} s", f"{facts['word_count']} words"]
    if facts['speech_rate_wpm']:
        bits.append(f"{facts['speech_rate_wpm']:.0f} wpm")
    if facts['syllables_per_s']:
        bits.append(f"{facts['syllables_per_s']:.1f} syllables/s while speaking")
    if facts['pitch_range_st'] is not None:
        bits.append(f"pitch range {facts['pitch_range_st']:.1f} st")
    if facts['level_range_db'] is not None:
        bits.append(f"level range {facts['level_range_db']:.1f} dB")
    if facts['ending']:
        bits.append(f"ending {facts['ending']['reads']} ({facts['ending']['last_vowel_vs_stretch_st']:+.1f} st)")
    bits.append(f"{len(facts['pauses'])} silences" + (f" (longest {facts['longest_pause_s']:.2f} s)" if facts['pauses'] else ''))
    dr.text((ML, 40), '   |   '.join(bits), fill=(200, 205, 215), font=f_txt)
    for i, row in enumerate(note_rows):
        dr.text((ML, 64 + 18 * i), row, fill=(170, 190, 170), font=f_txt)

    def y_st(v):
        v = min(VS_ST_HI, max(VS_ST_LO, v))
        return (VS_ST_HI - v) / (VS_ST_HI - VS_ST_LO) * P_H

    def y_db(v):
        v = min(VS_DB_HI, max(VS_DB_LO, v))
        return (VS_DB_HI - v) / (VS_DB_HI - VS_DB_LO) * L_H

    for r_i in range(nrows):
        t0 = lo + r_i * row_s
        t1 = min(hi, t0 + row_s)
        top = head_h + r_i * row_h + GAP
        p_top, l_top = top, top + P_H + 6
        b_top = l_top + L_H + 4

        def x_of(t, t0=t0):
            return ML + (t - t0) * px_s
        x_end = x_of(t1)
        dr.rectangle([ML, p_top, x_end, p_top + P_H], fill=(24, 24, 30))
        dr.rectangle([ML, l_top, x_end, l_top + L_H], fill=(24, 24, 30))
        # silences first, so everything else is drawn over them
        for p in facts['pauses']:
            pa, pb = p['start_s'], p['start_s'] + p['length_s']
            if pb > t0 and pa < t1:
                xa, xb = x_of(max(pa, t0)), x_of(min(pb, t1))
                dr.rectangle([xa, p_top, xb, l_top + L_H], fill=(40, 42, 62))
                if pa >= t0:
                    dr.text((xa + 3, p_top + 3), f"{p['length_s']:.2f} s", fill=(150, 170, 255), font=f_small)
        for v in (-12, -6, 0, 6, 12):
            yy = p_top + y_st(v)
            dr.line([ML, yy, x_end, yy], fill=(92, 92, 104) if v == 0 else (46, 46, 54), width=1)
            dr.text((ML - 30, yy - 7), f'{v:+d}' if v else ' 0', fill=(150, 150, 160), font=f_small)
        dr.text((6, p_top + 2), 'pitch', fill=(150, 150, 160), font=f_small)
        dr.text((6, p_top + 16), '(st)', fill=(150, 150, 160), font=f_small)
        yy = l_top + y_db(0)
        dr.line([ML, yy, x_end, yy], fill=(70, 70, 82), width=1)
        dr.text((6, l_top + 2), 'level', fill=(150, 150, 160), font=f_small)
        dr.text((6, l_top + 16), '(dB)', fill=(150, 150, 160), font=f_small)
        sec = int(math.ceil(t0 - 1e-6))
        while sec <= t1 + 1e-6:
            xx = x_of(sec)
            dr.line([xx, p_top - 4, xx, p_top], fill=(120, 120, 130), width=1)
            dr.text((xx - 16, p_top - 18), _mmss_tenths(sec)[:-2], fill=(130, 130, 140), font=f_small)
            sec += 1
        for (mt, label) in marks:
            if t0 <= mt < t1:
                xx = x_of(mt)
                dr.line([xx, p_top, xx, l_top + L_H], fill=(110, 110, 150), width=1)
                dr.text((xx + 3, p_top + P_H - 16), str(label), fill=(160, 160, 210), font=f_small)
        k0 = max(0, int(round((t0 - lo) / GAP_HOP_S)))
        k1 = min(n, int(round((t1 - lo) / GAP_HOP_S)))
        # level: one bar every 10 ms
        base = l_top + L_H
        for k in range(k0, k1):
            xx = x_of(lo + k * GAP_HOP_S)
            dr.line([xx, l_top + y_db(float(lv[k])), xx, base], fill=(60, 150, 172),
                    width=max(2, int(px_s * GAP_HOP_S) + 1))
        # pitch: bright where the sound is a clear vowel, thin where it is soft or creaky
        prev = None
        for k in range(k0, k1):
            if not voiced[k] or st[k] != st[k]:
                prev = None
                continue
            pt = (x_of(lo + k * GAP_HOP_S), p_top + y_st(float(st[k])))
            strong = bool(loud[k])
            if prev is not None and abs(prev[2] - float(st[k])) < 5:
                dr.line([prev[0], prev[1], pt[0], pt[1]], fill=(255, 198, 64) if strong else (132, 104, 60),
                        width=3 if strong else 1)
            else:
                dr.ellipse([pt[0] - 1, pt[1] - 1, pt[0] + 1, pt[1] + 1], fill=(255, 198, 64) if strong else (132, 104, 60))
            prev = (pt[0], pt[1], float(st[k]))
        # the words, each under its own stretch of time
        edge = [ML - 4, ML - 4]
        for w in facts['words']:
            ws, we = max(w['start_s'], t0), min(w['end_s'], t1)
            if w['start_s'] >= t1 or w['start_s'] < t0:
                continue
            xa, xb = x_of(ws), x_of(we)
            rank = w.get('rank')
            col = (255, 132, 96) if rank else (214, 214, 220)
            dr.line([xa, b_top + 3, max(xa + 2, xb - 2), b_top + 3], fill=col, width=3 if rank else 1)
            dr.line([xa, b_top, xa, b_top + 6], fill=col, width=1)
            label = w['text'] + (f' ({rank})' if rank else '')
            tw = dr.textlength(label, font=f_word)
            tx = max(ML, min(xa, x_end - tw))
            lane = 0 if tx >= edge[0] + 6 else 1 if tx >= edge[1] + 6 else (0 if edge[0] <= edge[1] else 1)
            tx = max(tx, edge[lane] + 6)
            dr.text((tx, b_top + 10 + lane * 22), label, fill=col, font=f_word)
            edge[lane] = tx + tw
            if rank:
                cx = (xa + xb) / 2
                dr.polygon([(cx - 6, p_top + 2), (cx + 6, p_top + 2), (cx, p_top + 12)], fill=(255, 132, 96))
    fy = head_h + nrows * row_h + 10
    reg = f"0 = {facts['register_hz']:.0f} Hz" if facts.get('register_hz') else 'no clear pitch in this stretch'
    legend = [f'Yellow: pitch in semitones from this narrator\'s usual ({reg}); thin = a soft or creaky sound, not reliable. '
              'Blue: loudness against the speech level. Dark bands: silences, with their length.',
              'Numbered words in red: the ones pushed most (higher, louder or held longer than the words around them). '
              'A drawing of the sound, not a hearing of it: warmth and belief are a person\'s ear.']
    for i, row in enumerate(legend):
        dr.text((ML, fy + 20 * i), row, fill=(140, 140, 150), font=f_small)
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path)
    facts['sheet'] = str(out_path)
    return facts


def stack_sheets(paths, out_path):
    """Several sheets one under another in one image (two takes of one line, read together)."""
    from PIL import Image
    ims = [Image.open(p).convert('RGB') for p in paths]
    W = max(im.width for im in ims)
    out = Image.new('RGB', (W, sum(im.height for im in ims) + 8 * (len(ims) - 1)), (70, 70, 80))
    yy = 0
    for im in ims:
        out.paste(im, (0, yy))
        yy += im.height + 8
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out.save(out_path)
    return str(out_path)


# ---------------------------------------------------------------- a generated take's motion (see the motion)
# An agent cannot play a clip. These read every frame of a short take and draw what it does: where it changes, how far it
# leaves its first frame, whether the whole frame travels, what its edges do, whether its look holds, and what the
# pipeline's own cut detector reads on it; motion_sheet puts the frames beside those lines. Measurements and a drawing:
# whether a movement is believable, beautiful or right for the beat is decided by looking at the frames.
CLIP_W = 320                 # the working width every frame is read at
CLIP_STILL_DIFF = 0.25       # mean grey change (0-255) between two consecutive frames under which nothing moved
CLIP_EDGE = 0.06             # the outer band of the frame read as its edge (a paper border, a drawn frame line)
CLIP_DARK_LUMA = 16.0        # a frame whose mean brightness is under this reads as black
# a jump: a frame that differs from the one before it by more than CLIP_STEP_FLOOR grey levels and CLIP_STEP_RATIO times
# the take's median change, after the settle of a take made from its still alone (video_worker.py: STEP_RATIO,
# STEP_FLOOR, SETTLE_FRAMES; the rule a shot's blend_steps dissolves)
CLIP_STEP_RATIO, CLIP_STEP_FLOOR, CLIP_SETTLE_FRAMES = 3.0, 2.0, 8
MS_READING = ('A drawing of the motion, never a viewing of it. It shows where in the take things change, how far the '
              'picture leaves its first frame, whether the frame itself travels, what the edges do and whether fine detail '
              'and colour hold. It cannot say whether the movement is believable or beautiful: look at the frames, and '
              'pull full-size ones where a hand, a face or a line matters.')


def clip_frames(video, width=CLIP_W):
    """Every frame of a short clip as small BGR arrays: (frames [n, h, w, 3], fps). Through ffmpeg, nothing inferred."""
    np, _cv2 = _np_cv()
    p = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height,r_frame_rate',
                        '-of', 'json', str(video)], capture_output=True, text=True, timeout=120)
    try:
        s = json.loads(p.stdout)['streams'][0]
        a, b = str(s['r_frame_rate']).split('/')
        fps, w0, h0 = float(a) / float(b), int(s['width']), int(s['height'])
    except (ValueError, KeyError, IndexError, ZeroDivisionError):
        raise RuntimeError(f'no readable picture in {video}') from None
    h = max(2, int(round(h0 * width / w0 / 2)) * 2)
    p = subprocess.run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-nostdin', '-i', str(video), '-vf',
                        f'scale={width}:{h}:flags=area', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-'],
                       capture_output=True, timeout=900)
    n = len(p.stdout) // (width * h * 3)
    if p.returncode != 0 or n < 2:
        raise RuntimeError(f'frames of {video} not read: ' + (p.stderr or b'').decode('utf-8', 'replace')[-200:])
    return np.frombuffer(p.stdout[:n * width * h * 3], dtype=np.uint8).reshape(n, h, width, 3), fps


def _frame_travel(fa, fb, np, cv2, width, height):
    """How the whole frame travelled between two pictures: a similarity (scale, shift) the matched keypoints agree on.
    {'scale', 'shift_x', 'shift_y' (fractions of the frame, x right, y down), 'agree', 'of'} or None when too few agree."""
    (ka, da), (kb, db) = fa, fb
    if da is None or db is None or len(ka) < 12 or len(kb) < 12:
        return None
    pairs = cv2.BFMatcher(cv2.NORM_HAMMING).knnMatch(da, db, k=2)
    good = [q[0] for q in pairs if len(q) == 2 and q[0].distance < 0.75 * q[1].distance]
    if len(good) < 12:
        return None
    src = np.float32([ka[g.queryIdx].pt for g in good]).reshape(-1, 1, 2)
    dst = np.float32([kb[g.trainIdx].pt for g in good]).reshape(-1, 1, 2)
    m, mask = cv2.estimateAffinePartial2D(src, dst, method=cv2.RANSAC, ransacReprojThreshold=3.0)
    if m is None or mask is None or int(mask.sum()) < 10:
        return None
    cx, cy = width / 2, height / 2
    # where the frame's centre went: the shift of the picture's middle, as a fraction of the frame
    nx, ny = m[0, 0] * cx + m[0, 1] * cy + m[0, 2], m[1, 0] * cx + m[1, 1] * cy + m[1, 2]
    return {'scale': round(float(math.hypot(m[0, 0], m[1, 0])), 4), 'shift_x': round((nx - cx) / width, 4),
            'shift_y': round((ny - cy) / height, 4), 'agree': int(mask.sum()), 'of': len(good)}


def clip_motion(video, still=None, end_still=None):
    """What a generated take does, measured: where it changes over its length, how far it leaves its first frame, whether
    the whole frame travels (a camera move nobody asked for, or the one that was), what its edges do, whether its fine
    detail and colour hold from first frame to last, its darkest moment, how its first frame sits against the still it
    was made from (and its last against the end still), and what the pipeline's own cut detector reads on it. Keys that
    start with '_' are the series the sheet draws (not JSON)."""
    import tempfile
    np, cv2 = _np_cv()
    frames, fps = clip_frames(video)
    n, h, w = frames.shape[:3]
    grey = np.stack([cv2.cvtColor(f, cv2.COLOR_BGR2GRAY) for f in frames]).astype('float32')
    step = np.abs(grey[1:] - grey[:-1])                       # [n-1, h, w]
    change = step.mean(axis=(1, 2))                           # per frame pair
    eb = max(2, int(round(min(h, w) * CLIP_EDGE)))
    edge = np.ones((h, w), dtype=bool)
    edge[eb:h - eb, eb:w - eb] = False
    edge_change = step[:, edge].mean(axis=1)
    centre_change = step[:, ~edge].mean(axis=1)
    from_first = np.abs(grey - grey[0])
    drift = from_first.mean(axis=(1, 2))                      # per frame, against the first
    edge_drift = from_first[:, edge].mean(axis=1)
    luma = grey.mean(axis=(1, 2))
    moving = change > CLIP_STILL_DIFF
    settle = 0 if end_still else CLIP_SETTLE_FRAMES
    rest = change[settle:]
    lim = max(CLIP_STEP_FLOOR, CLIP_STEP_RATIO * float(np.median(rest))) if len(rest) else float('inf')
    jumps = [int(i) + 1 for i in np.nonzero(change > lim)[0] if int(i) + 1 > settle]
    # the longest stretch in which nothing moves, and whether the take is still moving as it ends
    run = best = best_at = 0
    for i, mv in enumerate(moving):
        run = 0 if mv else run + 1
        if run > best:
            best, best_at = run, i - run + 1
    half = max(1, int(round(fps / 2)))
    bins = [float(change[i:i + half].mean()) for i in range(0, len(change), half)]
    drun = dbest = 0
    for dk in luma < CLIP_DARK_LUMA:
        drun = drun + 1 if dk else 0
        dbest = max(dbest, drun)

    def q(arr, share):
        return float(arr[min(len(arr) - 1, int(round(share * (len(arr) - 1))))])

    def look(i):
        # fine detail (variance of the Laplacian) and colour strength (mean saturation) of one frame
        sat = cv2.cvtColor(frames[i], cv2.COLOR_BGR2HSV)[..., 1].astype('float32').mean()
        return float(cv2.Laplacian(grey[i], cv2.CV_32F, ksize=3).var()), float(sat)
    d0, s0 = look(0)
    dm, sm = look(n // 2)
    d1, s1 = look(n - 1)
    out = {'file': str(video), 'frames': int(n), 'fps': round(fps, 3), 'seconds': round(n / fps, 3),
           'change': {'mean': _r(float(change.mean()), 3), 'peak': _r(float(change.max()), 3),
                      'peak_at_s': _r(float(change.argmax() + 1) / fps, 2),
                      'per_half_second': [_r(b, 3) for b in bins],
                      'moving_share': _r(float(moving.mean()), 3),
                      'longest_still_s': _r(best / fps, 2), 'longest_still_from_s': _r(best_at / fps, 2),
                      'first_half_s': _r(float(change[:half].mean()), 3), 'last_half_s': _r(float(change[-half:].mean()), 3),
                      'ends_moving': bool(change[-half:].mean() > CLIP_STILL_DIFF),
                      'jumps': len(jumps), 'jumps_at_s': [_r(j / fps, 2) for j in jumps[:12]]},
           'drift_from_first': {'at_25': _r(q(drift, .25), 2), 'at_50': _r(q(drift, .5), 2), 'at_75': _r(q(drift, .75), 2),
                                'at_end': _r(float(drift[-1]), 2), 'peak': _r(float(drift.max()), 2)},
           'edges': {'band': CLIP_EDGE, 'change': _r(float(edge_change.mean()), 3),
                     'centre_change': _r(float(centre_change.mean()), 3), 'drift_at_end': _r(float(edge_drift[-1]), 2)},
           'look': {'detail_first': _r(d0, 1), 'detail_middle': _r(dm, 1), 'detail_last': _r(d1, 1),
                    'detail_kept': _r(d1 / d0, 2) if d0 else None,
                    'saturation_first': _r(s0, 1), 'saturation_middle': _r(sm, 1), 'saturation_last': _r(s1, 1)},
           'brightness': {'first': _r(float(luma[0]), 1), 'last': _r(float(luma[-1]), 1), 'darkest': _r(float(luma.min()), 1),
                          'darkest_at_s': _r(float(luma.argmin()) / fps, 2), 'longest_dark_s': _r(dbest / fps, 2)},
           'reading': MS_READING}
    # the whole frame's travel against the first frame, each second and at the end
    f0 = _picture_features(frames[0], cv2, width=w, n=1200)
    cam = []
    for i in sorted({min(n - 1, int(round(t * fps))) for t in range(1, int(n / fps) + 1)} | {n - 1}):
        c = _frame_travel(f0, _picture_features(frames[i], cv2, width=w, n=1200), np, cv2, w, h)
        cam.append({'at_s': _r(i / fps, 2), **(c or {'agree': 0})})
    out['frame_travel'] = cam
    last = next((c for c in reversed(cam) if c.get('scale')), None)
    if last:
        out['frame_travel_at_end'] = {k: last[k] for k in ('scale', 'shift_x', 'shift_y', 'agree', 'at_s')}

    def against(img_path, frame):
        try:
            img = cv2.imdecode(np.fromfile(str(img_path), dtype=np.uint8), cv2.IMREAD_COLOR)
        except (OSError, ValueError):
            img = None
        if img is None:
            return {'error': 'still not readable'}
        # the still as the model was given it: covering the take's frame, cut at the centre where the shapes differ
        k = max(w / img.shape[1], h / img.shape[0])
        big = cv2.resize(img, (max(w, int(round(img.shape[1] * k))), max(h, int(round(img.shape[0] * k)))),
                         interpolation=cv2.INTER_AREA)
        ox, oy = (big.shape[1] - w) // 2, (big.shape[0] - h) // 2
        small = big[oy:oy + h, ox:ox + w]
        g = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY).astype('float32')
        fg = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY).astype('float32')
        c = _frame_travel(_picture_features(small, cv2, width=w, n=1200), _picture_features(frame, cv2, width=w, n=1200),
                          np, cv2, w, h)
        colour = [_r(float(frame[..., j].mean()) - float(small[..., j].mean()), 1) for j in (2, 1, 0)]
        return {'grey_difference': _r(float(np.abs(g - fg).mean()), 2), 'colour_shift_rgb': colour,
                **({'scale': c['scale'], 'shift_x': c['shift_x'], 'shift_y': c['shift_y'], 'agree': c['agree']} if c
                   else {'agree': 0})}
    if still:
        out['first_frame_against_its_still'] = against(still, frames[0])
        out['last_frame_against_its_still'] = against(still, frames[-1])
    if end_still:
        out['last_frame_against_the_end_still'] = against(end_still, frames[-1])
    # what the pipeline's own cut detector reads (the same sampling and code as av-profile)
    with tempfile.TemporaryDirectory(prefix='clip-motion-') as td:
        try:
            feats = frame_features(extract_frames(video, td, fps=2.0, width=960))
            shots, kinds, _d = segment_shots(feats)
            out['cut_detector'] = {'sampled_frames': len(feats), 'shots': len(shots),
                                   'kinds': {k: kinds.count(k) for k in sorted(set(kinds)) if k != 'start'}}
        except (RuntimeError, OSError) as e:
            out['cut_detector'] = {'error': str(e)[:200]}
    out['_series'] = {'change': [float(x) for x in change], 'drift': [float(x) for x in drift]}
    out['_map'] = step.mean(axis=0)                           # where in the frame the change happened
    return out


def motion_facts(facts):
    """clip_motion's answer as it is written to a file: without the drawing's own series."""
    return {k: v for k, v in facts.items() if not str(k).startswith('_')}


def motion_sheet(video, facts, out_path, title='', per_s=2.0, cols=4, tile_w=480, notes=()):
    """One sheet of a take for an agent that cannot play it: the frames in order (first, then every 1/per_s seconds, last),
    each with its time; a strip showing how much changes at every moment and how far the picture is from its first frame;
    a map of where in the frame the change happened; and the measured lines. Returns the sheet's path."""
    from PIL import Image, ImageDraw
    np, cv2 = _np_cv()
    n, fps = facts['frames'], facts['fps']
    times = sorted({0.0} | {round(k / per_s, 3) for k in range(1, int((n - 1) / fps * per_s) + 1)} | {round((n - 1) / fps, 3)})
    if len(times) > 2 and times[-1] - times[-2] < 0.5 / per_s:
        times.pop(-2)
    tile_h = int(round(tile_w * 9 / 16))
    rows = math.ceil((len(times) + 1) / cols)
    notes = [str(x) for x in notes if str(x).strip()][:3]
    head, strip_h, lab = 118 + 20 * len(notes), 112, 20
    W = cols * tile_w
    sheet = Image.new('RGB', (W, head + strip_h + rows * (tile_h + lab) + 8), (18, 18, 18))
    d = ImageDraw.Draw(sheet)
    f_s, f_m, f_h = _font(13), _font(15), _font(18)
    ch, dr, ed, br, lk = facts['change'], facts['drift_from_first'], facts['edges'], facts['brightness'], facts.get('look') or {}
    tr = facts.get('frame_travel_at_end') or {}
    d.text((10, 6), (title or Path(video).name)[:150], fill=(240, 240, 240), font=f_h)
    line1 = (f"{facts['seconds']:g} s, {n} frames at {fps:g} fps   moving {round(100 * ch['moving_share'])}% of the take   "
             f"longest still stretch {ch['longest_still_s']:g} s (from {ch['longest_still_from_s']:g} s)   "
             f"{'still moving as it ends' if ch['ends_moving'] else 'at rest as it ends'}"
             + (f"   jumps: {ch['jumps']} (at {', '.join(f'{x:g}' for x in ch.get('jumps_at_s') or [])} s)"
                if ch.get('jumps') else ''))
    line2 = (f"distance from frame 1: {dr['at_25']} / {dr['at_50']} / {dr['at_75']} / {dr['at_end']} (at 25, 50, 75, 100%)   "
             + (f"whole frame at {tr.get('at_s', 'the end')} s: scale x{tr['scale']:.3f}, shift {100 * tr['shift_x']:+.1f}% across, "
                f"{100 * tr['shift_y']:+.1f}% down   " if tr else 'whole frame: no agreement (it changed too much to say)   ')
             + f"edges change {ed['change']} against {ed['centre_change']} inside")
    ff = facts.get('first_frame_against_its_still') or {}
    le = facts.get('last_frame_against_the_end_still') or {}
    line3 = ((f"first frame against its still: grey difference {ff.get('grey_difference')}, colour shift RGB "
              f"{ff.get('colour_shift_rgb')}   " if ff and not ff.get('error') else '')
             + (f"last frame against the end still: grey difference {le.get('grey_difference')}   " if le and not le.get('error') else '')
             + f"darkest frame {br['darkest']} at {br['darkest_at_s']} s   "
             + f"cut detector: {(facts.get('cut_detector') or {}).get('kinds')}")
    line4 = ((f"fine detail first / middle / last: {lk.get('detail_first')} / {lk.get('detail_middle')} / {lk.get('detail_last')} "
              f"(kept x{lk.get('detail_kept')})   colour strength: {lk.get('saturation_first')} / {lk.get('saturation_middle')} / "
              f"{lk.get('saturation_last')}   " if lk else '')
             + 'strip: blue = change between frames, orange = distance from frame 1')
    for i, ln in enumerate([line1, line2, line3, line4] + notes):
        d.text((10, 32 + i * 20), ln[:240], fill=(205, 205, 205) if i < 4 else (255, 210, 90), font=f_m)
    # the strip: change per frame (bars) and distance from the first frame (line), over the take's length
    x0, x1, y0, y1 = 60, W - 20, head + 6, head + strip_h - 22
    d.rectangle([x0, y0, x1, y1], outline=(70, 70, 70))
    cs, ds = facts['_series']['change'], facts['_series']['drift']
    top_c = max(1.0, max(cs) * 1.05)
    top_d = max(4.0, max(ds) * 1.05)
    for i, c in enumerate(cs):
        xa = x0 + (x1 - x0) * i / len(cs)
        xb = x0 + (x1 - x0) * (i + 1) / len(cs)
        yy = y1 - (y1 - y0) * min(1.0, c / top_c)
        d.rectangle([xa, yy, max(xa + 1, xb - 1), y1], fill=(90, 150, 230) if c > CLIP_STILL_DIFF else (70, 70, 70))
    pts = [(x0 + (x1 - x0) * i / max(1, len(ds) - 1), y1 - (y1 - y0) * min(1.0, v / top_d)) for i, v in enumerate(ds)]
    d.line(pts, fill=(255, 190, 70), width=2)
    d.text((4, y0 - 2), f'{top_c:.1f}', fill=(120, 170, 240), font=f_s)
    d.text((4, y0 + 14), f'{top_d:.0f}', fill=(255, 190, 70), font=f_s)
    for s in range(0, int(n / fps) + 1):
        xs = x0 + (x1 - x0) * (s * fps) / max(1, n - 1)
        if xs <= x1:
            d.line([xs, y1, xs, y1 + 4], fill=(150, 150, 150))
            d.text((xs - 6, y1 + 5), f'{s}s', fill=(150, 150, 150), font=f_s)
    # the frames
    top = head + strip_h
    for j, t in enumerate(times):
        fr = _frame_at(video, max(0.0, t - 0.001) if t else 0.0, width=tile_w)
        x, y = (j % cols) * tile_w, top + (j // cols) * (tile_h + lab)
        if fr is not None:
            im = Image.fromarray(cv2.cvtColor(fr, cv2.COLOR_BGR2RGB))
            im.thumbnail((tile_w - 4, tile_h - 2))
            sheet.paste(im, (x + (tile_w - im.width) // 2, y + 1))
        tag = f'{t:.1f} s' + ('  first frame' if j == 0 else '  last frame' if j == len(times) - 1 else '')
        d.text((x + 6, y + tile_h + 1), tag, fill=(255, 210, 90), font=f_s)
    # where the change happened: brighter = more change over the whole take
    j = len(times)
    x, y = (j % cols) * tile_w, top + (j // cols) * (tile_h + lab)
    m = facts['_map']
    m = np.clip(m / max(0.5, float(np.percentile(m, 99.5))), 0, 1)
    heat = cv2.applyColorMap((m * 255).astype('uint8'), cv2.COLORMAP_INFERNO)
    heat = cv2.resize(heat, (tile_w - 4, tile_h - 2), interpolation=cv2.INTER_LINEAR)
    sheet.paste(Image.fromarray(cv2.cvtColor(heat, cv2.COLOR_BGR2RGB)), (x + 2, y + 1))
    d.text((x + 6, y + tile_h + 1), 'where it changed (bright = most)', fill=(255, 210, 90), font=f_s)
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_path, quality=88)
    return str(out_path)
