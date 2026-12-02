"""cut_diff.py - what changed between two exports of one film, measured in the two files (manual 06, "Know when to
stop"). The owner, 2026-12-01: a correction is checked in the actual exported file, and nothing unrelated or unverified
slips through; a recorded fingerprint or a completed checklist never stands in for that check.

The narration is the same recording in both files and moves only where a held silence changed, so each file is
aligned to it piece by piece: a step in the offset is a timing change, placed at the narration's quietest moment, and
speech of the new file found nowhere in the old one is a narration change. The new file's picture (10 frames a second,
160x90 grey, in 10x10 blocks) and sound (four bands every 50 ms) are then compared with the old file at the same moment
of the story, against a noise floor measured from the two files themselves (two encodes of one picture never match
exactly). Changed moments are grouped into regions. It measures and draws sheets; it never judges.
static_core.py cut-diff names each region by its shots and lines, lists the placed sounds under each sound change and
what changed in them between the two exports' projects (placed_sounds), and seals the record that review_state checks a
final read's corrections against."""
import io
import ntpath
import subprocess
from pathlib import Path

import numpy as np

import audio_review as ar

SR = ar.SR                      # the narration is found in 16 kHz mono
HOP = ar.HOP_S                  # sound frames: 50 ms
ALIGN_WIN_S, ALIGN_STEP_S = 4.0, 2.0
ALIGN_SEARCH_S = 3.0            # first searched this near the offset last found
ALIGN_WIDE_S = 90.0             # then this far either way (a long hold added or taken out)
ALIGN_MIN_CORR = 0.4
ALIGN_ACTIVE_SHARE = 0.4        # a window is aligned where the voice speaks this share of it
LAG_STEP_S = 0.01               # offsets further apart than this are two placements of the narration
NARRATION_CHANGED_S = 3.0       # this much of the new file's speech found nowhere in the old: the narration changed
SEG_QUIET_DB = 10.0             # a held silence: the narration's frames within this of its quietest between two windows
PIC_FPS, OLD_FPS = 10, 30       # the new file sampled 10 times a second, each moment matched in the old within a frame
PIC_W, PIC_H, BLOCK = 160, 90, 10
PIC_MIN_DIFF = 6.0              # a block differs at least this much (grey levels, 0-255) to count as changed
PIC_NOISE_K = 6.0               # and this many times the two files' typical block difference
PIC_GAP_S = 1.0                 # changed moments closer than this are one region
BANDS = ((20, 250), (250, 1000), (1000, 4000), (4000, 8000))
BAND_NAMES = ('low', 'low-mid', 'mid', 'high')
SND_RANGE_DB = 45.0             # a band is read where it plays within this of its loudest (quieter: encoder noise)
SND_MIN_DB = 1.0                # a band differs at least this much to count as changed
SND_NOISE_K = 5.0               # and this many times the two files' typical difference
SND_MIN_FRAMES = 3              # a sound change lasts at least this many frames (150 ms) within a run
SND_GAP_S = 1.0                 # sound changes closer than this are one region
SND_SHIFT_S = 0.01              # the old frame is read at the same story moment to the sample, and 10 ms either side
# Measured 2026-12-01 on two exports of one mix and on two cuts around changed holds: at the bottom of a band's range
# two encodes differ by 2 to 4 dB for a frame or three (under a loud consonant), and a noise bed that ran on across a
# changed hold differs by a dB or two in the pauses. Neither is a change anyone hears.
SND_QUIET_DB = 35.0             # a band more than this under its loudest, in both files, is quiet there
SND_QUIET_MIN_DB = 3.0          # a quiet band's difference counts from this much
SND_QUIET_LAST_S = 0.5          # and only when it lasts this long (a louder band changing with it counts at once)
SHEET_W, SHEET_H = 480, 270


def _np_runs(mask, gap):
    """[(i0, i1)] runs of True, gaps of up to `gap` False frames bridged (i1 exclusive)."""
    idx = np.flatnonzero(mask)
    if not len(idx):
        return []
    out, s, p = [], int(idx[0]), int(idx[0])
    for i in idx[1:]:
        i = int(i)
        if i - p > gap + 1:
            out.append((s, p + 1))
            s = i
        p = i
    out.append((s, p + 1))
    return out


# ------------------------------------------------------------------------------------------- the narration's clock
def _best_match(audio, v):
    from scipy.signal import fftconvolve
    w = len(v)
    c = fftconvolve(audio, v[::-1], mode='valid')
    e = np.sqrt(np.maximum(fftconvolve(audio * audio, np.ones(w), mode='valid'), 1e-12))
    vn = float(np.sqrt((v * v).sum())) or 1e-12
    corr = c / (e * vn)
    k = int(np.argmax(corr))
    return k, float(corr[k])


def align(audio, narr, active):
    """Where each stretch of the narration plays in a file: ([(narration centre s, offset s, corr)], [centres of the
    stretches found nowhere]). Windows where the voice speaks; the offset is searched near the last one found, then
    widely."""
    w, st = int(ALIGN_WIN_S * SR), int(ALIGN_STEP_S * SR)
    found, missed, lag = [], [], 0
    for a in range(0, max(0, len(narr) - w), st):
        fa, fb = int(a / SR / HOP), int((a + w) / SR / HOP)
        if not len(active[fa:fb]) or active[fa:fb].mean() < ALIGN_ACTIVE_SHARE:
            continue
        v = narr[a:a + w]
        best = None
        for search in (ALIGN_SEARCH_S, ALIGN_WIDE_S):
            s = int(search * SR)
            lo, hi = max(0, a + lag - s), min(len(audio), a + lag + w + s)
            if hi - lo < w + 10:
                continue
            k, c = _best_match(audio[lo:hi], v)
            if c >= ALIGN_MIN_CORR:
                best = (lo + k - a, c)
                break
        centre = (a + w / 2) / SR
        if best is None:
            missed.append(round(centre, 2))
            continue
        lag = best[0]
        found.append((centre, lag / SR, best[1]))
    # a lone window placed apart from both neighbours is a mismatch (a phrase heard twice), not a timing change
    if len(found) >= 3:
        lags = np.array([x[1] for x in found])
        sm = lags.copy()
        sm[1:-1] = np.median(np.stack([lags[:-2], lags[1:-1], lags[2:]]), axis=0)
        found = [(c, float(l), r) for (c, _, r), l in zip(found, sm)]
    return found, missed


def segments(found, levels):
    """Constant-offset pieces of the narration: [[narration t0, t1, offset s]], cut where a held silence changed:
    between two windows whose offsets differ, in the middle of the narration's quietest stretch there. Where the
    file's offset falls, the file skipped that much of the narration's silence (its hold is shorter): the skipped
    stretch is centred in the silence, so the moment the file moves on lies inside its own shorter silence."""
    if not found:
        return []
    segs, t0 = [], 0.0
    for (c0, l0, _), (c1, l1, _) in zip(found, found[1:]):
        if abs(l1 - l0) > LAG_STEP_S:
            i0, i1 = int(c0 / HOP), int(c1 / HOP)
            cut = c0
            if i1 > i0:
                lv = np.asarray(levels[i0:i1], dtype=float)
                k = int(np.argmin(lv))
                quiet = lv <= lv[k] + SEG_QUIET_DB
                a = b = k
                while a > 0 and quiet[a - 1]:
                    a -= 1
                while b < len(lv) - 1 and quiet[b + 1]:
                    b += 1
                r0, r1 = (i0 + a) * HOP, (i0 + b + 1) * HOP
                cut = max(r0, (r0 + r1 - max(0.0, l0 - l1)) / 2)
            segs.append([t0, cut, l0])
            t0 = cut
    segs.append([t0, float('inf'), found[-1][1]])
    return segs


def _pieces(segs):
    """[(first narration moment the file plays in the piece, t1, offset, t0)]: where a file's offset falls between two
    pieces, the file skipped that much of the narration, and the later piece plays from after it."""
    out, prev = [], None
    for t0, t1, lag in segs:
        skip = max(0.0, prev - lag) if prev is not None else 0.0
        out.append((min(t0 + skip, t1), t1, lag, t0))
        prev = lag
    return out


def _lag(tn, segs):
    """The offset of the piece that holds the narration's moment tn."""
    for t0, t1, lag in segs:
        if t0 <= tn < t1:
            return lag
    return segs[-1][2]


def story_time(t, segs):
    """The narration's moment a file plays at its times t. A stretch no piece covers (a hold made longer in the file)
    stands at the first moment of the piece that plays next."""
    t = np.atleast_1d(np.asarray(t, dtype=float))
    tn = np.full(t.shape, np.nan)
    pieces = _pieces(segs)
    for s0, t1, lag, _ in pieces:
        m = (t - lag >= s0) & (t - lag < t1)
        tn[m] = t[m] - lag
    gap = np.isnan(tn)
    if gap.any():
        starts = np.array([p[0] + p[2] for p in pieces])
        firsts = np.array([p[0] for p in pieces])
        idx = np.clip(np.searchsorted(starts, t[gap], side='right'), 0, len(pieces) - 1)
        tn[gap] = firsts[idx]
    return tn


def file_time(tn, segs):
    """Where a file plays the narration's moments tn. A moment the file skipped (its hold is shorter) stands at the
    moment the file moves on, inside its own silence."""
    tn = np.atleast_1d(np.asarray(tn, dtype=float))
    out = tn + segs[-1][2]
    for s0, t1, lag, t0 in _pieces(segs):
        out[(tn >= s0) & (tn < t1)] = tn[(tn >= s0) & (tn < t1)] + lag
        out[(tn >= t0) & (tn < s0)] = s0 + lag
    return out


def new_to_old(t, seg_new, seg_old):
    return file_time(story_time(t, seg_new), seg_old)


def timing_steps(seg_new, seg_old):
    """Where the two files' offsets part: [{'new_s', 'old_s', 'shift_s'}] (shift > 0: the new file holds longer there),
    each the moment both files reach the step; the longer hold's extra time follows it in its own file. Two steps a
    few seconds apart that undo each other are one silence placed differently, not a change."""
    if not seg_new or not seg_old:
        return []
    bounds = sorted({s[0] for s in seg_new[1:]} | {s[0] for s in seg_old[1:]})

    def delta(tn):
        return float(_lag(tn, seg_new) - _lag(tn, seg_old))
    steps = []
    for b in bounds:
        d = delta(b) - delta(b - 1e-3)
        if abs(d) > LAG_STEP_S:
            steps.append({'tn': b, 'shift_s': round(d, 3)})
    keep = []
    for s in steps:
        if keep and abs(s['tn'] - keep[-1]['tn']) < 3.0 and abs(s['shift_s'] + keep[-1]['shift_s']) <= LAG_STEP_S:
            keep.pop()
            continue
        keep.append(s)
    return [{'new_s': round(s['tn'] + _lag(s['tn'] - 1e-3, seg_new), 2),
             'old_s': round(s['tn'] + _lag(s['tn'] - 1e-3, seg_old), 2), 'shift_s': s['shift_s']} for s in keep]


# --------------------------------------------------------------------------------------------------- the picture
def grey_frames(path, fps):
    cmd = ['ffmpeg', '-v', 'error', '-i', str(path), '-an', '-vf',
           f'fps={fps},scale={PIC_W}:{PIC_H}:flags=area,format=gray', '-f', 'rawvideo', '-']
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.uint8).reshape(-1, PIC_H, PIC_W)


def picture_changes(new_frames, old_frames, old_index):
    """Block differences of each new frame against the old frame at the same story moment (the closest of three
    neighbouring old frames): (blocks [frames, 9, 16], chosen old frame per new frame)."""
    nb, bh, bw = len(new_frames), PIC_H // BLOCK, PIC_W // BLOCK
    blocks = np.zeros((nb, bh, bw), dtype=np.float32)
    chosen = np.zeros(nb, dtype=int)
    last = len(old_frames) - 1
    for a in range(0, nb, 400):
        b = min(nb, a + 400)
        cur = new_frames[a:b].astype(np.int16)
        best_mean, best_blocks, best_idx = None, None, None
        for c in (-1, 0, 1):
            idx = np.clip(old_index[a:b] + c, 0, last)
            d = np.abs(cur - old_frames[idx].astype(np.int16)).astype(np.float32)
            bl = d.reshape(b - a, bh, BLOCK, bw, BLOCK).mean(axis=(2, 4))
            mean = bl.mean(axis=(1, 2))
            if best_mean is None:
                best_mean, best_blocks, best_idx = mean, bl, idx
            else:
                better = mean < best_mean
                best_mean = np.where(better, mean, best_mean)
                best_blocks = np.where(better[:, None, None], bl, best_blocks)
                best_idx = np.where(better, idx, best_idx)
        blocks[a:b], chosen[a:b] = best_blocks, best_idx
    return blocks, chosen


def _where_on_screen(box):
    r0, c0, r1, c1 = box
    if (r1 - r0) >= 0.8 and (c1 - c0) >= 0.8:
        return 'the whole frame'
    rows = ['top', 'middle', 'bottom']
    cols = ['left', 'centre', 'right']
    ys = sorted({rows[min(2, int(y * 3))] for y in (r0, (r0 + r1) / 2, r1 - 1e-6)}, key=rows.index)
    xs = sorted({cols[min(2, int(x * 3))] for x in (c0, (c0 + c1) / 2, c1 - 1e-6)}, key=cols.index)
    return '-'.join(ys) + ' ' + '-'.join(xs)


def picture_regions(blocks, times):
    nb = blocks.shape[1] * blocks.shape[2]
    typical = float(np.median(blocks)) if blocks.size else 0.0
    thr = max(PIC_MIN_DIFF, PIC_NOISE_K * typical)
    over = blocks > thr
    count = over.reshape(len(blocks), -1).sum(axis=1)
    peak = blocks.reshape(len(blocks), -1).max(axis=1) if len(blocks) else np.zeros(0)
    changed = (count >= 2) | (peak > 2 * thr)
    regions = []
    for i0, i1 in _np_runs(changed, int(round(PIC_GAP_S * PIC_FPS))):
        sel = np.arange(i0, i1)[changed[i0:i1]]
        if len(sel) < 2:
            # one sampled frame alone: two encodes, or a cut or caption page one frame apart (two retimed edits
            # rounded to the frame grid differently). Ten samples a second catch such a shift only by chance, and no
            # viewer sees it; a change anyone can see lasts two samples
            continue
        rows = np.flatnonzero(over[sel].any(axis=(0, 2)))
        cols = np.flatnonzero(over[sel].any(axis=(0, 1)))
        if len(rows) and len(cols):
            box = (rows[0] / blocks.shape[1], cols[0] / blocks.shape[2], (rows[-1] + 1) / blocks.shape[1],
                   (cols[-1] + 1) / blocks.shape[2])
        else:
            box = (0.0, 0.0, 1.0, 1.0)
        most = int(sel[np.argmax(count[sel])])
        regions.append({'i0': int(i0), 'i1': int(i1), 'frames': [int(sel[0]), most, int(sel[-1])],
                        'new': [round(float(times[i0]), 2), round(float(times[i1 - 1]) + 1.0 / PIC_FPS, 2)],
                        'detail': {'changed_s': round(len(sel) / PIC_FPS, 1),
                                   'most_of_the_frame': round(float(count[sel].max()) / nb, 2),
                                   'peak_difference': round(float(peak[sel].max()), 1),
                                   'where_on_screen': _where_on_screen(box),
                                   'box': [round(x, 3) for x in box]}})
    return regions, {'threshold': round(thr, 2), 'typical_block_difference': round(typical, 2),
                     'changed_s': round(float(changed.sum()) / PIC_FPS, 1)}


# ----------------------------------------------------------------------------------------------------- the sound
def band_levels(audio):
    """dB in four bands every 50 ms (16 kHz mono)."""
    n = int(round(SR * HOP))
    m = len(audio) // n
    if m < 1:
        return np.zeros((0, len(BANDS)))
    win = np.hanning(n)
    freqs = np.fft.rfftfreq(n, 1.0 / SR)
    out = np.zeros((m, len(BANDS)))
    for a in range(0, m, 2000):
        b = min(m, a + 2000)
        spec = np.abs(np.fft.rfft(audio[a * n:b * n].reshape(b - a, n) * win, axis=1)) ** 2
        for k, (lo, hi) in enumerate(BANDS):
            sel = (freqs >= lo) & (freqs < hi)
            out[a:b, k] = 10 * np.log10(np.maximum(spec[:, sel].sum(axis=1), 1e-12))
    return out


def band_levels_at(audio, starts_s):
    """dB in four bands for one 50 ms frame starting at each given time (s), read to the sample."""
    n = int(round(SR * HOP))
    idx = np.clip(np.round(np.asarray(starts_s, dtype=float) * SR).astype(int), 0, max(0, len(audio) - n))
    win = np.hanning(n)
    freqs = np.fft.rfftfreq(n, 1.0 / SR)
    sels = [(freqs >= lo) & (freqs < hi) for lo, hi in BANDS]
    out = np.zeros((len(idx), len(BANDS)))
    span = np.arange(n)
    for a in range(0, len(idx), 2000):
        b = min(len(idx), a + 2000)
        spec = np.abs(np.fft.rfft(audio[idx[a:b, None] + span[None, :]] * win, axis=1)) ** 2
        for k, sel in enumerate(sels):
            out[a:b, k] = 10 * np.log10(np.maximum(spec[:, sel].sum(axis=1), 1e-12))
    return out


def old_levels(audio, old_t):
    """The old file's band levels for each new frame, read at the same story moment to the sample (old_t: the frame's
    centre on the old file's clock; a 50 ms frame read 17 ms off differs by more than a dB in most speech) and 10 ms
    either side: three candidates, of which the closest is compared."""
    start = np.asarray(old_t, dtype=float) - HOP / 2
    return [band_levels_at(audio, start + c * SND_SHIFT_S) for c in (-1, 0, 1)]


def _closest(new_l, cands):
    """new minus old per frame and band, the old frame being the closest of the candidates."""
    best, err = None, None
    for c in cands:
        d = new_l - c[:len(new_l)]
        e = np.abs(d).sum(axis=1)
        if best is None:
            best, err = d, e
        else:
            better = e < err
            best = np.where(better[:, None], d, best)
            err = np.where(better, e, err)
    return best


def sound_regions(new_l, old_cands, alt_cands=None):
    """Stretches where the new file's sound differs from the old one's at the same story moment, the overall level
    difference taken out first (a master's gain is not a change). old_cands: the old file's levels per new frame
    (old_levels). alt_cands: the same, read as if the timing steps before each frame had not moved the story (a change
    that disappears read that way belongs to the step). A band near the bottom of its range counts only for a large
    and lasting difference (SND_QUIET_*)."""
    m = min([len(new_l)] + [len(c) for c in old_cands])
    new_l = new_l[:m]
    d = _closest(new_l, [c[:m] for c in old_cands])
    old_l = new_l - d
    top = np.percentile(new_l, 99, axis=0)
    valid = (new_l > top - SND_RANGE_DB) | (old_l > top - SND_RANGE_DB)
    quiet = (new_l < top - SND_QUIET_DB) & (old_l < top - SND_QUIET_DB)
    offset = np.array([float(np.median(d[valid[:, k], k])) if valid[:, k].any() else 0.0 for k in range(d.shape[1])])
    dd = d - offset
    noise = np.array([1.4826 * float(np.median(np.abs(dd[valid[:, k], k]))) if valid[:, k].any() else 0.0
                      for k in range(d.shape[1])])
    thr = np.maximum(SND_MIN_DB, SND_NOISE_K * noise)

    def over_of(diff):
        return valid & np.where(quiet, np.abs(diff) > np.maximum(thr, SND_QUIET_MIN_DB), np.abs(diff) > thr)
    over = over_of(dd)
    loud = (over & ~quiet).any(axis=1)
    changed = over.any(axis=1)
    alt = None
    if alt_cands is not None:
        alt = over_of(_closest(new_l, [c[:m] for c in alt_cands]) - offset).any(axis=1)
    keep = np.zeros(m, dtype=bool)
    for i0, i1 in _np_runs(changed, 2):
        if loud[i0:i1].sum() >= SND_MIN_FRAMES or changed[i0:i1].sum() * HOP >= SND_QUIET_LAST_S:
            keep[i0:i1] = changed[i0:i1]
    regions = []
    for i0, i1 in _np_runs(keep, int(round(SND_GAP_S / HOP))):
        sel = np.arange(i0, i1)[keep[i0:i1]]
        per_band = {}
        for k, name in enumerate(BAND_NAMES):
            vals = dd[sel, k][over[sel, k]]
            if len(vals):
                per_band[name] = round(float(np.median(vals)), 1)
        louder = float(np.median([v for v in per_band.values()])) if per_band else 0.0
        r = {'new': [round(i0 * HOP, 2), round(i1 * HOP, 2)],
             'detail': {'changed_s': round(len(sel) * HOP, 2), 'by_band_db': per_band,
                        'said': ('louder' if louder > 0 else 'quieter') + ' in the new file'}}
        if alt is not None and len(sel) and float(alt[sel].mean()) <= 0.3:
            r['timing_explains_it'] = True
        regions.append(r)
    return regions, {'offset_db': [round(float(x), 2) for x in offset], 'threshold_db': [round(float(x), 2) for x in thr],
                     'bands_hz': [list(b) for b in BANDS], 'changed_s': round(float(keep.sum()) * HOP, 2)}


# ------------------------------------------------------------------------------------------------------ the sheets
def _frame_png(path, t):
    # half a frame early: the first frame at or after that is the frame the comparison read at t (a cut moved by one
    # frame is then seen on its sheet)
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-ss', f'{max(0.0, t - 0.5 / OLD_FPS):.3f}', '-i', str(path),
                          '-frames:v', '1',
                          '-vf', f'scale={SHEET_W}:{SHEET_H}', '-f', 'image2pipe', '-vcodec', 'png', '-'],
                         capture_output=True).stdout
    from PIL import Image
    try:
        return Image.open(io.BytesIO(raw)).convert('RGB')
    except Exception:  # noqa: BLE001 - a frame past the end is drawn blank
        return Image.new('RGB', (SHEET_W, SHEET_H), (40, 40, 40))


def sheet(new_path, old_path, rows, out, title):
    """One picture region side by side: each row the old file's frame (left) and the new file's (right) at the same
    story moment, the changed blocks outlined on the new one."""
    from PIL import Image, ImageDraw
    pad, label = 8, 18
    w = 2 * SHEET_W + 3 * pad
    h = label + len(rows) * (SHEET_H + label + pad) + pad
    im = Image.new('RGB', (w, h), (18, 18, 18))
    dr = ImageDraw.Draw(im)
    dr.text((pad, 3), title, fill=(235, 235, 235))
    y = label
    for t_new, t_old, box in rows:
        a, b = _frame_png(old_path, t_old), _frame_png(new_path, t_new)
        dr.text((pad, y + 2), f'old {_clock(t_old)}', fill=(200, 200, 200))
        dr.text((2 * pad + SHEET_W, y + 2), f'new {_clock(t_new)}', fill=(200, 200, 200))
        im.paste(a, (pad, y + label))
        im.paste(b, (2 * pad + SHEET_W, y + label))
        if box:
            r0, c0, r1, c1 = box
            x0 = 2 * pad + SHEET_W
            dr.rectangle([x0 + c0 * SHEET_W, y + label + r0 * SHEET_H, x0 + c1 * SHEET_W - 1,
                          y + label + r1 * SHEET_H - 1], outline=(255, 60, 60), width=2)
        y += SHEET_H + label + pad
    out.parent.mkdir(parents=True, exist_ok=True)
    im.save(out, quality=88)
    return out


def _clock(t):
    t = max(0.0, float(t))
    return f'{int(t // 60):02d}:{t % 60:04.1f}'


# --------------------------------------------------------------------------------------------------------- measure
def measure(new_path, old_path, narration_path, sheet_dir=None):
    """Everything cut-diff measures, on the new file's clock. Regions are returned unnamed (static_core names them by
    shots and lines)."""
    new_path, old_path = Path(new_path), Path(old_path)
    narr = ar.load_mono(narration_path)
    lv = ar.levels(narr)
    active = lv > float(np.percentile(lv, 90)) - ar.ACTIVE_UNDER_DB
    a_new, a_old = ar.load_mono(new_path), ar.load_mono(old_path)
    f_new, miss_new = align(a_new, narr, active)
    f_old, miss_old = align(a_old, narr, active)
    if not f_new:
        raise ValueError('the new file does not play this narration')
    if not f_old:
        raise ValueError('the old file does not play this narration: it is another film')
    seg_new, seg_old = segments(f_new, lv), segments(f_old, lv)
    steps = timing_steps(seg_new, seg_old)
    unmatched = [c for c in miss_old if c not in miss_new]
    narration = {'windows': len(f_new) + len(miss_new), 'found_in_new': len(f_new), 'found_in_old': len(f_old),
                 'unmatched_s': round(len(unmatched) * ALIGN_STEP_S, 1),
                 'unmatched_at_new_s': [round(float(file_time(c, seg_new)[0]), 1) for c in unmatched[:20]],
                 'pieces_new': len(seg_new), 'pieces_old': len(seg_old)}
    regions = []
    for k, s in enumerate(steps):
        regions.append({'what': 'timing', 'step': f'T{k + 1}',
                        'new': [s['new_s'], round(s['new_s'] + max(0.0, s['shift_s']), 2)],
                        'old': [s['old_s'], round(s['old_s'] + max(0.0, -s['shift_s']), 2)],
                        'detail': {'shift_s': s['shift_s'],
                                   'said': (f'the new file holds {abs(s["shift_s"]):g} s '
                                            + ('longer' if s['shift_s'] > 0 else 'shorter') + ' here')}})
    # the sound: every 50 ms of the new file against the old at the same story moment
    l_new = band_levels(a_new)
    t_snd = (np.arange(len(l_new)) + 0.5) * HOP
    o_snd = new_to_old(t_snd, seg_new, seg_old)
    alt = None
    if steps:
        # read as if the latest step before each frame had not moved the story: what a bed that ran on across a
        # changed hold sounds like
        tn = story_time(t_snd, seg_new)
        alt = o_snd.copy()
        for s in steps:
            tn_s = float(story_time(s['new_s'], seg_new)[0])
            before = float(file_time(tn_s - 1e-3, seg_new)[0] - file_time(tn_s - 1e-3, seg_old)[0])
            after = tn >= tn_s
            alt[after] = t_snd[after] - before
    s_regions, s_facts = sound_regions(l_new, old_levels(a_old, o_snd), old_levels(a_old, alt) if alt is not None
                                       else None)
    for r in s_regions:
        o = new_to_old(np.array(r['new']), seg_new, seg_old)
        r.update({'what': 'sound', 'old': [round(float(o[0]), 2), round(float(o[1]), 2)]})
        if r.pop('timing_explains_it', False):
            prev = [k for k, s in enumerate(steps) if s['new_s'] <= r['new'][0] + 0.5]
            if prev:
                r['follows_step'] = f'T{prev[-1] + 1}'
        regions.append(r)
    # the picture: 10 frames a second of the new file against the old at the same story moment
    # every third frame of each file's own 30 a second, so a sheet shows the very frame that was compared (a frame
    # rate filter would pick a neighbour at a cut)
    step = OLD_FPS // PIC_FPS
    pn, po = grey_frames(new_path, OLD_FPS)[::step].copy(), grey_frames(old_path, OLD_FPS)
    t_pic = np.arange(len(pn)) * step / OLD_FPS
    o_pic = new_to_old(t_pic, seg_new, seg_old)
    blocks, chosen = picture_changes(pn, po, np.round(o_pic * OLD_FPS).astype(int))
    p_regions, p_facts = picture_regions(blocks, t_pic)
    for r in p_regions:
        f0, fm, f1 = r.pop('frames')
        r.pop('i0'), r.pop('i1')
        r.update({'what': 'picture',
                  'old': [round(float(chosen[f0]) / OLD_FPS, 2), round(float(chosen[f1]) / OLD_FPS + 1.0 / PIC_FPS, 2)],
                  '_rows': [(float(t_pic[i]), float(chosen[i]) / OLD_FPS) for i in sorted({f0, fm, f1})]})
        regions.append(r)
    regions.sort(key=lambda r: (r['new'][0], r['what']))
    for k, r in enumerate(regions):
        r['id'] = f'C{k + 1:02d}'
    # a step's own region carries its sheet: the held picture around it
    for r in regions:
        if r['what'] == 'timing':
            t0 = r['new'][0]
            r['_rows'] = [(max(0.0, t0 - 0.5), float(new_to_old(max(0.0, t0 - 0.5), seg_new, seg_old)[0])),
                          (t0 + 1.0 + max(0.0, r['detail']['shift_s']),
                           float(new_to_old(t0 + 1.0 + max(0.0, r['detail']['shift_s']), seg_new, seg_old)[0]))]
    if sheet_dir is not None:
        for r in regions:
            rows = r.pop('_rows', None)
            if rows:
                box = (r.get('detail') or {}).get('box')
                out = Path(sheet_dir) / f'{r["id"]}.jpg'
                sheet(new_path, old_path, [(tn_, to_, box) for tn_, to_ in rows], out,
                      f'{r["id"]} {r["what"]}: new {_clock(r["new"][0])}-{_clock(r["new"][1])} beside the old file')
                r['sheet'] = str(out)
    else:
        for r in regions:
            r.pop('_rows', None)
    dur_new = len(a_new) / SR
    return {'duration_s': {'new': round(dur_new, 2), 'old': round(len(a_old) / SR, 2)},
            'narration': narration, 'timing': steps,
            'picture': dict(p_facts, share_of_runtime=round(p_facts['changed_s'] / dur_new, 3) if dur_new else 0.0),
            'sound': s_facts, 'regions': regions,
            'method': {'narration_windows_s': [ALIGN_WIN_S, ALIGN_STEP_S], 'picture': f'{PIC_FPS} fps, {PIC_W}x{PIC_H} '
                       f'grey, {BLOCK}x{BLOCK} blocks, each matched within one old frame ({OLD_FPS} fps)',
                       'sound': 'four bands every 50 ms, each old frame read at the same story moment to the sample '
                                '(10 ms either side), the overall difference taken out, against the noise of the two '
                                f'files; a band more than {SND_QUIET_DB:g} dB under its loudest counts from '
                                f'{SND_QUIET_MIN_DB:g} dB and {SND_QUIET_LAST_S:g} s'}}


# ------------------------------------------------------------------------------ the placed sounds under a sound change
SOUND_NEAR_S = 0.3              # a placement this close to a sound change is listed with it
SOUND_MOVED_S = 0.05            # placed further than this from where it was (after the timing steps): it moved
SOUND_SAME_USE_S = 5.0          # further than this from every old use of its sound: a new use, and the old one is gone


def sound_name(path):
    """A placed sound's name: its file's name without what the bake wrote into it (its level, low cut, lift and span):
    fork-soil.bed-m12.6db.wav and fork-soil.bed-m8.7db.wav are both fork-soil."""
    base = ntpath.basename(str(path))
    return base.rsplit('.', 1)[0].split('.bed')[0]


def old_to_new(t, steps):
    """A moment of the old file on the new file's clock, through the measured timing steps; a moment inside a stretch
    the new file no longer has (a hold made shorter) lands where that stretch was."""
    off = 0.0
    for s in sorted(steps or [], key=lambda s: float(s['old_s'])):
        o, sh = float(s['old_s']), float(s['shift_s'])
        if t >= o + max(0.0, -sh):
            off += sh
        elif t >= o:
            return float(s['new_s'])
    return t + off


def placed_sounds(regions, new_snap, old_snap, steps, near=SOUND_NEAR_S):
    """Each sound region with the placed sounds under it, from the two exports' projects as export-check recorded them
    (`snapshot`: every sound's file, start, end, speed and volume, and a fingerprint of each file), and what changed in
    each between the two: its file (another bake, or the same name made again), its place on the film's clock (the old
    place moved through the timing steps first, so a sound that only followed a changed hold has not moved), its volume
    or speed; and an old use there that the new project no longer has. A file written again is compared by its own
    samples where both projects printed them (`media_sound`): the same sound written again is unchanged, and where a
    print is missing the record says it cannot tell the sound from the file's header. Facts for finding a change's
    cause, written into each sound region as `sounds`; it never judges one (manual 06, "A correction is checked in the
    file it went into")."""
    if not new_snap:
        for r in regions:
            if r.get('what') == 'sound':
                r['sounds'] = {'note': 'the new export\'s project is not on record: run export-check --deep on it, '
                                       'then cut-diff again'}
        return regions

    def rows(snap, move):
        out, media, heard = [], snap.get('media') or {}, snap.get('media_sound') or {}
        for a in snap.get('audio') or []:
            try:
                kind, f, s, e = str(a[0]), str(a[1]), float(a[2]), float(a[3])
            except (IndexError, TypeError, ValueError):
                continue
            if kind == 'narration':
                continue
            if move:
                s, e = old_to_new(s, steps), old_to_new(e, steps)
            out.append({'name': sound_name(f), 'file': f, 's': s, 'e': e, 'print': media.get(f),
                        'sound_print': heard.get(f),
                        'speed': a[4] if len(a) > 4 else None, 'volume': a[5] if len(a) > 5 else None})
        return out
    new = rows(new_snap, False)
    old = rows(old_snap, True) if old_snap else []
    pairs = sorted((abs(o['s'] - p['s']) + abs(o['e'] - p['e']), i, j) for i, p in enumerate(new)
                   for j, o in enumerate(old) if o['name'] == p['name'] and abs(o['s'] - p['s']) <= SOUND_SAME_USE_S)
    match, used = {}, set()
    for _, i, j in pairs:                              # the closest uses of one sound are paired first
        if i not in match and j not in used:
            match[i] = j
            used.add(j)

    def what_changed(p, o):
        if o is None:
            return ['placed here only in the new export']
        out = []
        both = bool(p['sound_print'] and o['sound_print'])         # each file's own samples, apart from its header
        if p['file'] != o['file']:
            same = (p['sound_print'] == o['sound_print']) if both else bool(p['print'] and p['print'] == o['print'])
            out.append(f"its file: {ntpath.basename(o['file'])} -> {ntpath.basename(p['file'])}"
                       + (' (the same content)' if same else ''))
        elif p['print'] != o['print'] and p['print'] and o['print']:
            if not both:
                out.append(f"its file {ntpath.basename(p['file'])} was written again: its bytes differ, which is other "
                           "content or only its header (a float WAV records when it was written); this record cannot "
                           "tell which")
            elif p['sound_print'] != o['sound_print']:
                out.append(f"its file {ntpath.basename(p['file'])} was made again with other content")
        if abs(p['s'] - o['s']) > SOUND_MOVED_S or abs(p['e'] - o['e']) > SOUND_MOVED_S:
            out.append(f"placed {_clock(o['s'])}-{_clock(o['e'])} -> {_clock(p['s'])}-{_clock(p['e'])} (the old place "
                       'on this clock)')
        for k in ('volume', 'speed'):
            if p[k] != o[k]:
                out.append(f'{k} {o[k]} -> {p[k]}')
        return out
    for r in regions:
        if r.get('what') != 'sound':
            continue
        a, b = float(r['new'][0]) - near, float(r['new'][1]) + near
        here = [i for i, p in enumerate(new) if p['s'] < b and a < p['e']]
        if not old_snap:
            r['sounds'] = {'placed': sorted({new[i]['name'] for i in here}),
                           'note': 'the old export\'s project is not on record: what changed in these is not known'}
            continue
        changed, same = [], set()
        for i in here:
            ch = what_changed(new[i], old[match[i]] if i in match else None)
            if ch:
                changed.append({'sound': new[i]['name'], 'placed': f"{_clock(new[i]['s'])}-{_clock(new[i]['e'])}",
                                'what': ch})
            else:
                same.add(new[i]['name'])
        gone = [{'sound': o['name'], 'placed': f"{_clock(o['s'])}-{_clock(o['e'])} (the old place on this clock)"}
                for j, o in enumerate(old) if j not in used and o['s'] < b and a < o['e']]
        r['sounds'] = {'changed': changed, 'same': sorted(same), 'gone': gone}
    return regions
