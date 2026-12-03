"""Sound review: what a film's sound measurably does, from the files its run already has, and the few passages worth a
person's ears (the listening sheet).

Why this exists (2026-11-26): no agent can hear. A finished film had been checked by records and by one whole-film
figure; nobody had measured each piece of music against the voice where it plays, a sound cut off between two lines,
the air at the turns, or the names the transcript did not recognise, and nobody had been given a short list of what
to listen to. This module measures those things and builds that list.

What it is not: a judge. It uses no model and gives no verdict on how a voice sounds, whether music suits a story or
whether a pause works. A survey of speech-quality predictors and audio language models (same date) found none
installed here and none reliable enough on modern synthetic speech to stand in for a listener. Every figure here is a
level, a time or a count; every question on the sheet is for a person.

What its first run on a real film taught (same date; 51 sounds placed): sounds overlap, so a finished file is compared
with all the project's sounds playing in a passage together, never with one of them alone (a faint piece of music
over a room tone had read as five wrong levels, none of them real); a sound that plays to the film's last frame ends
with the film, not "between two lines"; and a room tone under everything is not music, so music and ambience are
counted apart (it had hidden six stretches of 45 seconds or more with no music). And a finished file is read on the
project's clock: a CapCut export plays about 21 ms late, enough to move a pulsing bed's beats into the next frame and
read a bed played exactly as asked as 6 dB too quiet (2026-11-30), so the file is first lined up with the narration.

Levels are decoded with ffmpeg to mono 16 kHz and read in 50 ms frames; what a listener's loudness meter reads
(heard_frames: K-weighted, both channels, 48 kHz) on the same frames, and the bands that carry the words (band_frames:
1-4 and 4-8 kHz, both channels) on them too. Only bake_lift, bake_band_duck and bake_duck write, and only over the
baked copy of a sound they are handed."""
from __future__ import annotations

import statistics
import subprocess
from pathlib import Path

SR = 16000
HOP_S = 0.05                 # one level frame
ACTIVE_UNDER_DB = 30.0       # the voice counts as speaking within this many dB of its own level
SOUNDING_UNDER_DB = 40.0     # a placed sound counts as sounding within this many dB of its own loudest frame
CLEAR_RUN_S = 0.4            # a stretch with no voice this long lets what is under it be heard alone
EARLY_STOP_S = 0.2           # a placement this much shorter than its file was cut before the file ended
TAIL_FADED_DB = 12.0         # a tail this far under the sound's own level has been faded out
NO_BED_S = 45.0              # a stretch this long with no music is listed (a fact, not a fault)
EXPORT_DIFFERS_DB = 6.0      # the finished file plays a passage this far from what the project's sounds ask: look there
FILM_END_S = 0.5             # a sound that plays to within this of the film's end ends with the film
WORDS_OVER_IT = 0.5          # the voice is over at least this share of a sound: one the words must be heard over
BETWEEN_WORDS_S = 0.4        # a pause of the voice this long is where the sound between the words is read (av_tools GAP_MIN_S)
BETWEEN_TRIM = 2             # level frames left out at each edge of it: the voice's tail and onset (av_tools GAP_TRIM_S)
LIFT_RAMP_S = 0.6            # how long a lifted bed takes to rise and to come back, unless its plan says
LIFT_GUARD_S = 0.15          # a rise starts this long after the voice stops and is over this long before it returns
LAG_HOP_S = 0.001            # the envelopes a finished file is lined up with the narration on
LAG_MAX_S = 0.3              # how far either way the narration is looked for in a finished file (an encoder: ~0.02 s)
LAG_MIN_MATCH = 0.3          # below this correlation the file is not lined up at all (no voice, or another film)


def _np():
    import numpy as np
    return np


def load_mono(path):
    """A file's sound as mono 16 kHz samples (empty when it has none or cannot be read)."""
    np = _np()
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(path), '-vn', '-ac', '1', '-ar', str(SR), '-f', 'f32le', '-'],
                         capture_output=True).stdout
    return np.frombuffer(raw, dtype=np.float32).astype(np.float64)


SMALL_SPEAKER_HZ = 200.0     # a phone or a laptop speaker gives almost nothing under this
SMALL_SPEAKER_SHARE = 0.05   # a sound with less of its energy above it than this plays there as near silence


def small_speaker_share(path, hz=SMALL_SPEAKER_HZ, first_s=120.0):
    """Share (0..1) of a sound file's energy that lies above hz, read on its first two minutes; None when the file
    has no sound to read. A low tone or a rumble can measure loud and still be silence on the speaker most viewers
    hear a film on: a held tone built on 55 and 110 Hz carried the whole second half of a film and its held silences,
    and a bought 'steam hiss' was nine tenths rumble under 40 Hz (2026-11-28)."""
    np = _np()
    y = load_mono(path)[:int(SR * first_s)]
    if len(y) < SR // 10:
        return None
    spec = np.abs(np.fft.rfft(y)) ** 2
    total = float(spec.sum())
    if total <= 0:
        return None
    return round(float(spec[np.fft.rfftfreq(len(y), 1.0 / SR) >= hz].sum()) / total, 3)


def levels(y):
    """Level in dB of every 50 ms."""
    np = _np()
    hop = int(SR * HOP_S)
    n = len(y) // hop
    if n == 0:
        return np.full(1, -140.0)
    return 10 * np.log10((y[:n * hop].reshape(n, hop) ** 2).mean(1) + 1e-14)


def clip_gain_db(volume):
    """A clip's volume in the project as dB (1 or nothing recorded: 0)."""
    import math
    try:
        v = float(volume)
    except (TypeError, ValueError):
        return 0.0
    return 0.0 if v <= 0 or abs(v - 1.0) < 1e-3 else 20 * math.log10(v)


def envelope(y, hop_s=LAG_HOP_S):
    """Amplitude of every hop_s (1 ms): fine enough to line two files up, coarse enough to ignore the waveform."""
    np = _np()
    hop = max(1, int(SR * hop_s))
    n = len(y) // hop
    return np.sqrt((y[:n * hop].reshape(n, hop) ** 2).mean(1)) if n > 0 else np.zeros(0)


def file_lag_s(env_file, env_ref, max_s=LAG_MAX_S, hop_s=LAG_HOP_S):
    """How late a finished file plays the narration, in seconds (negative: early), by the cross-correlation of their
    envelopes within max_s either way; 0.0 when nothing there lines up (no voice in the file, or another film)."""
    np = _np()
    m = min(len(env_file), len(env_ref))
    k = int(round(max_s / hop_s))
    if m < 4 * k:
        return 0.0
    a, b = env_file[:m] - env_file[:m].mean(), env_ref[:m] - env_ref[:m].mean()
    nfft = 1 << int(2 * m - 1).bit_length()
    c = np.fft.irfft(np.fft.rfft(a, nfft) * np.conj(np.fft.rfft(b, nfft)), nfft)
    vals, lags = np.r_[c[:k + 1], c[nfft - k:]], np.r_[np.arange(0, k + 1), np.arange(-k, 0)]
    best = int(np.argmax(vals))
    norm = float(np.sqrt((a * a).sum() * (b * b).sum()))
    if not norm or vals[best] / norm < LAG_MIN_MATCH:
        return 0.0
    return round(float(lags[best]) * hop_s, 4)


def voice_profile(narration_file, volume=None):
    """The narration's level frames, where it is speaking, and the level it speaks at (the edit's narration plays from
    0, so its clock is the film's); its fine envelope lines a finished file up with it."""
    np = _np()
    y = load_mono(narration_file)
    lv = levels(y) + clip_gain_db(volume)
    ref = float(np.percentile(lv, 90))
    active = lv > ref - ACTIVE_UNDER_DB
    return {'levels': lv, 'active': active, 'speech_db': round(float(np.median(lv[active])) if active.any() else ref, 1),
            'duration_s': round(len(lv) * HOP_S, 2), 'envelope': envelope(y), 'file': str(narration_file),
            'volume': volume}


def export_profile(export_file, voice):
    """A finished file (the export, or its master) on the same frames, read on the project's clock: its level through
    the film and the level it plays the voice at, read where the narration speaks. A file that plays late or early
    (a CapCut export: about 21 ms late) is first lined up with the narration (lag_s); read as it lies, a pulsing bed's
    beats fall into the next frame and a bed played exactly as asked reads several dB off. None when the file has no
    sound to read."""
    np = _np()
    y = load_mono(export_file)
    duration = round((len(y) // int(SR * HOP_S)) * HOP_S, 2)
    env = voice.get('envelope')
    lag = file_lag_s(envelope(y), env) if env is not None and len(env) else 0.0
    shift = int(round(lag * SR))
    if shift > 0:
        y = y[shift:]
    elif shift < 0:
        y = np.concatenate([np.zeros(-shift), y])
    lv = levels(y)
    m = min(len(lv), len(voice['active']))
    if m < 20 or not voice['active'][:m].any():
        return None
    return {'levels': lv, 'speech_db': round(float(np.median(lv[:m][voice['active'][:m]])), 1),
            'duration_s': duration, 'lag_s': lag}


def _runs(mask):
    """(start index, end index) of every run of True."""
    out, start = [], None
    for i, v in enumerate(list(mask) + [False]):
        if v and start is None:
            start = i
        elif not v and start is not None:
            out.append((start, i))
            start = None
    return out


def _placed(track, voice, keep=None):
    """One placed sound on the film's clock: (its facts, its first frame, its level frames, its runs with no voice
    over it). The frames are None when its file cannot be read. A list given as `keep` gets (kind, first frame, heard
    frames, band frames) for beds_together."""
    np = _np()
    a, b = float(track['start_s']), float(track['end_s'])
    out = {'kind': track.get('kind'), 'file': Path(str(track.get('file'))).name, 'start_s': round(a, 2), 'end_s': round(b, 2)}
    y = load_mono(track['file'])
    src0 = max(0.0, float(track.get('source_start_s') or 0.0))
    if not len(y) or b <= a or src0 * SR >= len(y):
        return {**out, 'unreadable': True}, None, None, []
    file_s = len(y) / SR
    gain = clip_gain_db(track.get('volume'))
    lv = levels(y[int(src0 * SR):int((src0 + b - a) * SR)]) + gain
    sounding = lv > max(float(lv.max()) - SOUNDING_UNDER_DB, -90.0)
    level = float(np.median(lv[sounding])) if sounding.any() else float(lv.max())
    i0 = int(round(a / HOP_S))
    va = np.zeros(len(lv), dtype=bool)
    seg = voice['active'][i0:i0 + len(lv)]
    va[:len(seg)] = seg
    vl = voice['levels'][i0:i0 + len(lv)]
    voice_here = float(np.median(vl[seg])) if len(seg) and seg.any() else None
    clear = [(s, e) for s, e in _runs(sounding & ~va) if (e - s) * HOP_S >= CLEAR_RUN_S]
    longest = max(clear, key=lambda r: r[1] - r[0]) if clear else None
    early = file_s - src0 - (b - a)
    tail = float(np.median(lv[-2:]))
    alone = np.concatenate([lv[s:e] for s, e in clear]) if clear else None
    j0, j1 = int(round((b - 0.15) / HOP_S)), int(round((b + 0.4) / HOP_S))
    out.update({
        'level_db': round(level, 1), 'peak_db': round(float(lv.max()), 1),
        'under_voice_db': round((voice_here if voice_here is not None else voice['speech_db']) - level, 1),
        'voice_over_it_share': round(float((sounding & va).sum()) / max(1, int(sounding.sum())), 2),
        'in_the_clear_s': round(sum(e - s for s, e in clear) * HOP_S, 1),
        'longest_clear_s': [round(a + longest[0] * HOP_S, 2), round(a + longest[1] * HOP_S, 2)] if longest else None,
        # its level where it is heard alone, against the level the voice speaks at
        'alone_under_voice_db': round(voice['speech_db'] - float(np.median(alone)), 1) if alone is not None else None,
        'file_s': round(file_s, 2),
        'stops_early_s': round(early, 2) if early > EARLY_STOP_S else 0.0,
        'cut_while_sounding': bool(early > EARLY_STOP_S and level - tail < TAIL_FADED_DB),
        'end_between_lines': not bool(voice['active'][max(0, j0):j1].any())})
    if abs(gain) > 0.05:
        out['clip_volume'] = round(float(track['volume']), 3)        # a level set in the project, not in the file
    if voice.get('file'):
        # as a listener's meter reads it: its loudest moment, and how close it comes to the words said over it
        pw = heard_frames(track['file'], src0, b - a, gain)
        hf = heard_facts(pw, i0, voice)
        bf = None
        if hf or keep is not None:
            bf = band_frames(track['file'], src0, b - a, gain)
        if hf:
            # and where the words are carried (1-4 and 4-8 kHz): a wind at the music's loudness covered the words there
            # and the music did not (2026-12-01)
            bx = band_facts(bf, i0, voice)
            if bx:
                hf['bands'] = bx
            out['heard'] = hf
        if keep is not None:
            keep.append((track.get('kind'), i0, pw, bf))
        # and its loudness over the stretch it plays against the voice's, both as that meter reads them: the reading
        # bed-levels sets a bed by. The median of 50 ms frames counts the quiet between a pulse's beats as its level:
        # a dry pulse set 19 under the voice by its loudness read 26.6 under that way, beside a tune that read as it
        # was set, and a final reader took the change for the film ending (2026-12-01).
        body = integrated(pw)
        voice_heard(voice)
        if body is not None and voice.get('heard_lufs') is not None:
            out['heard_under_voice_db'] = round(voice['heard_lufs'] - body, 1)
    return out, i0, lv, clear


def placement_facts(track, voice):
    """One placed sound against the voice where it plays, by the project's own files: how far under the voice it sits,
    how long it is heard with no voice over it, and whether it was cut off before its file ended, still sounding.
    The level is the file's own with the clip's volume in the project (the house way bakes the level into the file and
    places it at volume 1)."""
    return _placed(track, voice)[0]


def project_mix(placed, voice):
    """The level of everything the project plays, frame by frame: the narration (its own floor in its pauses) and
    every placed sound, summed as power."""
    np = _np()
    live = [(i0, lv) for _, i0, lv, _ in placed if lv is not None]
    n = max([len(voice['levels'])] + [i0 + len(lv) for i0, lv in live])
    power = np.zeros(n)
    power[:len(voice['levels'])] += 10 ** (voice['levels'] / 10)
    for i0, lv in live:
        power[i0:i0 + len(lv)] += 10 ** (lv / 10)
    return 10 * np.log10(power + 1e-14)


def between_words(mix, voice):
    """What plays between the words, by the project's own files: in every pause of the voice of BETWEEN_WORDS_S or
    more (the silence before the first word and after the last left out), the level of everything the project plays
    there against the level the voice speaks at. The reading the reference measurements take from a finished film
    (av_tools gap_level_rel_speech_db: the same pause length and the same trim), so a mix can be set beside its models
    before it is exported. A forecast: the export is measured from its own sound, on Whisper's word times."""
    np = _np()
    m = len(voice['levels'])
    rel = []
    for s, e in _runs(~voice['active'][:m]):
        if s == 0 or e >= m or (e - s) * HOP_S < BETWEEN_WORDS_S:
            continue
        a, b = s + BETWEEN_TRIM, e - BETWEEN_TRIM
        if b > a:
            rel.append(float(np.median(mix[a:b])) - voice['speech_db'])
    if not rel:
        return {'pauses': 0, 'gap_level_rel_speech_db': None}
    return {'pauses': len(rel), 'gap_level_rel_speech_db': {
        k: round(float(np.percentile(rel, q)), 1) for k, q in (('p10', 10), ('median', 50), ('p90', 90))}}


def beds_together(kept, voice, kinds=('music', 'ambience')):
    """All the beds (music and ambience) as they play together, against the voice as a listener's meter reads both
    (2026-12-02, the sound standard): under the words, how far under the voice there they sit (under_words, on their
    summed power), at their closest tenth and typically; between the words (the voice's pauses of BETWEEN_WORDS_S or
    more, their edges left out), their 400 ms level against the voice's; and where the voice carries 1-4 and 4-8 kHz
    under the words, a typical moment of them there and their closest tenth (band_gaps). One bed at its planned level
    can sit well under the voice and still crowd the words with two more over it. kept: (kind, first frame, heard
    frames, band frames) per placement (placements_review). None when no bed is placed."""
    np = _np()
    live = [(i0, pw, bf) for kind, i0, pw, bf in kept or []
            if kind in kinds and i0 is not None and i0 >= 0 and pw is not None and len(pw)]
    if not live:
        return None
    heard = voice_heard(voice)
    if voice.get('heard_lufs') is None:
        return None
    n = max([len(heard)] + [i0 + len(pw) for i0, pw, _ in live])
    tot, bands = np.zeros(n), np.zeros((n, len(SPEECH_BANDS)))
    for i0, pw, bf in live:
        tot[i0:i0 + len(pw)] += pw
        if bf is not None and len(bf):
            bands[i0:i0 + len(bf)] += np.asarray(bf)[:, :len(SPEECH_BANDS)]
    out = {'kinds': list(kinds)}
    idx, d = under_words(tot, 0, voice)
    if len(idx):
        out['under_words_db'] = {'p10': round(float(np.percentile(d, 10)), 1), 'median': round(float(np.median(d)), 1),
                                 'seconds': round(len(idx) * HOP_S, 1)}
    m = min(len(voice['active']), n)
    level = lufs(momentary(tot))
    rel = []
    for s, e in _runs(~voice['active'][:m]):
        if s == 0 or e >= m or (e - s) * HOP_S < BETWEEN_WORDS_S:
            continue
        a, b = s + BETWEEN_TRIM, e - BETWEEN_TRIM
        if b > a:
            rel += [float(voice['heard_lufs'] - x) for x in level[a:b] if x > -70]   # where a bed sounds at all
    if rel:
        out['between_words_db'] = {'p10': round(float(np.percentile(rel, 10)), 1),
                                   'median': round(float(np.median(rel)), 1), 'seconds': round(len(rel) * HOP_S, 1)}
    if bands.any():
        typical, close = band_gaps(bands, 0, voice), band_gaps(bands, 0, voice, q=10)
        if any(x is not None for x in typical):
            out['bands_under_words_db'] = {nm: {'p10': c, 'median': t}
                                           for nm, t, c in zip(SPEECH_BAND_NAMES, typical, close)}
    return out


def music_alone(placements):
    """Where music is heard with no voice over it: for how long in all, its longest such stretch, how far under the
    voice's level it plays there, and the most any piece comes up there above its own level through the film
    (rises_when_alone_db: near 0 when one level was set for the whole of it). None when the film has no music."""
    ps = [p for p in placements if p.get('kind') == 'music' and not p.get('unreadable')]
    if not ps:
        return None
    spans = [p['longest_clear_s'] for p in ps if p.get('longest_clear_s')]
    rows = [(p['under_voice_db'], p['alone_under_voice_db']) for p in ps if p.get('alone_under_voice_db') is not None]
    return {'seconds': round(sum(p.get('in_the_clear_s') or 0 for p in ps), 1),
            'longest': max(spans, key=lambda s: s[1] - s[0]) if spans else None,
            'under_voice_db_there': [min(a for _, a in rows), max(a for _, a in rows)] if rows else None,
            'rises_when_alone_db': round(max(u - a for u, a in rows), 1) if rows else None}


def voice_silences(voice, min_s, a=0.0, b=None):
    """Where the voice is silent for min_s or more on the film's clock, inside [a, b]; after the narration's last word
    the film has no voice, to b. [(from_s, to_s)]."""
    import math
    np = _np()
    m = len(voice['levels'])
    end = float(b) if b is not None else m * HOP_S
    quiet = np.ones(max(m, int(math.ceil(end / HOP_S))), dtype=bool)
    quiet[:m] = ~voice['active'][:m]
    out = []
    for s, e in _runs(quiet):
        x, y = max(float(a), s * HOP_S), min(end, e * HOP_S)
        if y - x >= float(min_s):
            out.append((round(x, 2), round(y, 2)))
    return out


def level_move(track, a, b, lead_s=3.0, q=90, basis=False):
    """How far a placed sound's own level moves in [a, b] of the film against the lead_s before it, in dB (positive: it
    comes up there): its level there less its level before, each read at the q-th percentile of its 50 ms frames (90:
    its loud tenth, where a swell shows; 50: its middle, where a dip does). What a swell or a dip decided for a held
    silence looks like in the file itself. The music's own writing moves the level too, so this is a fact to listen
    beside. A sound that starts inside the lead is read from its start when it has a second of it there; one that
    enters later (on the line before the silence, where its entrance is the swell) is read against the lead_s after
    the silence instead, with the voice back over it. With basis, (move, 'before' or 'after'). None when no stretch to
    compare with lies inside the file."""
    np = _np()
    y = load_mono(track['file'])
    off = max(0.0, float(track.get('source_start_s') or 0.0)) - float(track['start_s'])

    def level(x0, x1):
        i, j = int(round((x0 + off) * SR)), int(round((x1 + off) * SR))
        if i < 0 or j > len(y) or j - i < 2 * int(SR * HOP_S):
            return None
        return float(np.percentile(levels(y[i:j]), q))
    a, b, lead_s = float(a), float(b), float(lead_s)
    inside, side = level(a, b), 'before'
    start = max(a - lead_s, float(track['start_s']))
    base = level(start, a - 0.1) if a - 0.1 - start >= 1.0 else None
    if base is None:
        base, side = level(b + 0.1, b + lead_s), 'after'
    move = None if inside is None or base is None else round(inside - base, 1)
    return (move, side) if basis and move is not None else move


def bake_lift(path, at_s, windows, by_db, ramp_s=LIFT_RAMP_S, guard_s=LIFT_GUARD_S):
    """Raise a baked bed where it is meant to be heard. Inside each window (the film's clock; the file starts at at_s)
    its level climbs by up to by_db over ramp_s, holds, and is back at its own level before the window ends, a guard
    inside each edge so a rise never sits on a word. A window too short for both ramps rises only as far as its length
    allows: the slope stays the same, so nothing pumps. Written over the file itself, in its own sample format; refused
    when the rise would clip. Returns the windows that changed the file, each with the rise it reached."""
    import os
    import soundfile as sf
    np = _np()
    by, ramp = float(by_db), max(0.05, float(ramp_s))
    wins = sorted((float(a) + guard_s, float(b) - guard_s) for a, b in windows if float(b) - float(a) > 2 * guard_s)
    used, peak, lifted = {}, 0.0, 0
    tmp = str(path) + '.lifting'
    with sf.SoundFile(str(path)) as src:
        sr = src.samplerate
        with sf.SoundFile(tmp, 'w', samplerate=sr, channels=src.channels, subtype=src.subtype, format=src.format) as dst:
            pos = 0
            while True:
                block = src.read(sr * 20, dtype='float32', always_2d=True)
                if not len(block):
                    break
                t0 = float(at_s) + pos / sr
                env = None
                for k, (a, b) in enumerate(wins):
                    if b <= t0 or a >= t0 + len(block) / sr:
                        continue
                    if env is None:
                        t = t0 + np.arange(len(block)) / sr
                        env = np.zeros(len(block))
                    e = by * np.clip(np.minimum(t - a, b - t) / ramp, 0.0, 1.0)
                    used[k] = max(used.get(k, 0.0), float(e.max()))
                    env = np.maximum(env, e)
                if env is not None and (env > 0).any():
                    block = block * (10 ** (env / 20)).astype('float32')[:, None]
                    lifted += int((env > 0.05).sum())
                    peak = max(peak, float(np.abs(block[env > 0]).max()))
                dst.write(block)
                pos += len(block)
    if peak > 1.0:
        os.remove(tmp)
        raise ValueError(f'the rise would clip the file (its peak would reach {peak:.2f} of full scale): lift it less, '
                         'or set the bed lower')
    os.replace(tmp, str(path))
    return {'windows': [[round(wins[k][0], 2), round(wins[k][1], 2), round(v, 1)] for k, v in sorted(used.items())
                        if v > 0.05],
            'lifted_s': round(lifted / sr, 1), 'ramp_s': ramp}


def move_windows(move, guard_s=LIFT_GUARD_S, file_end_s=None):
    """A planned move's windows as they are baked: [(from_s, to_s)] inside the guards (a move that goes over the words
    keeps its edges), a move held to the end running to file_end_s."""
    g = 0.0 if move.get('over_words') else float(guard_s)
    out = []
    for a, b in move.get('windows') or []:
        a, b = float(a) + g, (float(file_end_s) if move.get('to_end') and file_end_s is not None else float(b) - g)
        if b - a > 0.05:
            out.append((a, b))
    return sorted(out)


def bake_moves(path, at_s, moves, guard_s=LIFT_GUARD_S):
    """Raise or lower a baked bed where its plan moves it (manual 05, "Scoring against the narration"): moves are
    [{"by_db": a rise (above 0) or a dip (below 0), "windows": [[from_s, to_s]] on the film's clock (the file starts at
    at_s), "ramp_in_s", "ramp_out_s", "to_end", "over_words"}]. Inside each window the level travels by_db over
    ramp_in_s, holds, and is back by the window's end over ramp_out_s; a move held to the end stays there to the end of
    the file. A guard inside each edge keeps a move off the words unless the move says it goes over them. A window too
    short for its ramps travels only as far as its length allows: the slope stays the same, so nothing pumps. Moves do
    not overlap (bed-levels refuses that). Written over the file itself, in its own sample format; refused when a rise
    would clip. Returns each move's windows with how far it went there."""
    import os
    import soundfile as sf
    np = _np()
    info = sf.info(str(path))
    file_end = float(at_s) + info.frames / info.samplerate
    plan = []
    for m in moves:
        by = float(m['by_db'])
        rin = max(0.05, float(m.get('ramp_in_s') or m.get('ramp_s') or LIFT_RAMP_S))
        rout = max(0.05, float(m.get('ramp_out_s') or m.get('ramp_s') or LIFT_RAMP_S))
        plan.append((by, rin, rout, bool(m.get('to_end')), move_windows(m, guard_s, file_end)))
    reached = [dict() for _ in plan]
    peak, moved = 0.0, 0
    tmp = str(path) + '.moving'
    with sf.SoundFile(str(path)) as src:
        sr = src.samplerate
        with sf.SoundFile(tmp, 'w', samplerate=sr, channels=src.channels, subtype=src.subtype, format=src.format) as dst:
            pos = 0
            while True:
                block = src.read(sr * 20, dtype='float32', always_2d=True)
                if not len(block):
                    break
                t0 = float(at_s) + pos / sr
                env = None
                for k, (by, rin, rout, to_end, wins) in enumerate(plan):
                    shape = None
                    for w, (a, b) in enumerate(wins):
                        if b <= t0 or a >= t0 + len(block) / sr:
                            continue
                        t = t0 + np.arange(len(block)) / sr
                        rise = np.clip((t - a) / rin, 0.0, 1.0)
                        fall = np.ones(len(block)) if to_end else np.clip((b - t) / rout, 0.0, 1.0)
                        s = np.where((t >= a) & (t <= b), np.minimum(rise, fall), 0.0)
                        reached[k][w] = max(reached[k].get(w, 0.0), float(s.max()) * abs(by))
                        shape = s if shape is None else np.maximum(shape, s)
                    if shape is not None:
                        env = by * shape if env is None else env + by * shape
                if env is not None and (np.abs(env) > 0.01).any():
                    block = block * (10 ** (env / 20)).astype('float32')[:, None]
                    moved += int((np.abs(env) > 0.05).sum())
                    peak = max(peak, float(np.abs(block[np.abs(env) > 0.01]).max()))
                dst.write(block)
                pos += len(block)
    if peak > 1.0:
        os.remove(tmp)
        raise ValueError(f'a rise would clip the file (its peak would reach {peak:.2f} of full scale): move it less, '
                         'or set the bed lower')
    os.replace(tmp, str(path))
    return {'moves': [{'by_db': by, 'ramp_in_s': rin, 'ramp_out_s': rout, **({'to_end': True} if to_end else {}),
                       'windows': [[round(a, 2), round(b, 2), round(reached[k].get(w, 0.0), 1)]
                                   for w, (a, b) in enumerate(wins)]}
                      for k, (by, rin, rout, to_end, wins) in enumerate(plan)],
            'moved_s': round(moved / sr, 1)}


# ------------------------------------------------------------------------------- a piece of music's own moments
# Why (the owner, 2026-12-02): the soundtrack is to feel composed around the narration, its entrances, exits and
# arrivals placed where the story needs them, on the piece's own phrases. These readings say where a piece's own
# moments are. They guide a placement and never judge it: a key, a tempo or a spectrum that matches does not make two
# parts sound right together, and nobody hears the file here (the owner: "musical and emotional quality must always
# take precedence over technical alignment, measurements, or tool capabilities").
MUSIC_READ_SR = 22050        # a piece is read at this rate (its notes, beats and key)
MUSIC_HOP = 512              # one reading every 23 ms
PHRASE_AIR_DB = 15.0         # a piece this far under its own middle level has stopped between two phrases: its air
PHRASE_AIR_S = 0.2           # ... for at least this long
BREATH_DB = 6.0              # a softer point this far under the level either side of it: a breath, not a stop
STRONG_NOTE_Q = 80           # a note is strong at this percentile of the piece's note strengths (1.0 in the readings)
BUSY_WINDOW_S = 2.0          # how busy a piece is: its notes in each window this long
NOTE_FLOOR = 0.5             # an onset weaker than this (librosa's onset strength: the mean rise in dB across the mel
                             # bands) is no note. Measured 2026-12-03: the softest tenth of the notes in six generated
                             # takes read 2.1 to 2.5; a held sine's own flutter 0.02 to 0.06, which read as 7 to 12
                             # "notes" a second without the floor
LANDMARKS_READER = 2         # the reading's version: a cached reading made by another version is read again
# Krumhansl and Kessler's key profiles (1982): how strongly each pitch class belongs to a major and to a minor key
KEY_PROFILE_MAJOR = (6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88)
KEY_PROFILE_MINOR = (6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17)
PITCH_NAMES = ('C', 'C#', 'D', 'Eb', 'E', 'F', 'F#', 'G', 'Ab', 'A', 'Bb', 'B')
LANDMARKS_FILE = 'landmarks.json'


def _key_of(chroma_mean):
    """(best key, its fit, the next key, its fit): the major or minor key whose profile best follows the piece's
    pitch classes (a correlation, -1 to 1). Close fits mean the readings cannot tell them apart."""
    np = _np()
    fits = []
    for prof, mode in ((KEY_PROFILE_MAJOR, 'major'), (KEY_PROFILE_MINOR, 'minor')):
        for k in range(12):
            fits.append((float(np.corrcoef(np.roll(prof, k), chroma_mean)[0, 1]), f'{PITCH_NAMES[k]} {mode}'))
    fits.sort(reverse=True)
    return fits[0][1], round(fits[0][0], 2), fits[1][1], round(fits[1][0], 2)


def music_landmarks(path, bpm=None, meter=4):
    """A piece's own moments, read from its audio, every time in seconds on the file's own clock:
    its notes (onsets) with their strength against its strong ones (1.0 = among its strongest fifth); a beat grid
    seeded with the tempo it was asked for (bpm) and its bars (`meter` beats, from the beat its notes stress most); its
    air (where it nearly stops, between phrases); its breaths (softer points that are not stops); its phrases (from the
    first note after a stop to the next stop); its first note, its last strong note and how fast it then dies away; an
    estimate of its key and of its tuning against A = 440 Hz; and how busy it is over time. Guidance for placing it,
    never a verdict on how it sounds: no reading here hears whether two parts belong together."""
    np = _np()
    import librosa
    from scipy.signal import find_peaks
    y, sr = librosa.load(str(path), sr=MUSIC_READ_SR, mono=True)
    out = {'file': str(path), 'seconds': round(len(y) / sr, 2)}
    if len(y) < sr // 2 or float(np.abs(y).max()) < 1e-5:
        return {**out, 'has_sound': False}
    hop = MUSIC_HOP

    def t_of(f):
        return round(float(f) * hop / sr, 2)
    db = 20 * np.log10(librosa.feature.rms(y=y, frame_length=2048, hop_length=hop)[0] + 1e-9)
    middle = float(np.median(db[db > db.max() - 60]))
    env = librosa.onset.onset_strength(y=y, sr=sr, hop_length=hop)
    of = librosa.onset.onset_detect(onset_envelope=env, sr=sr, hop_length=hop, units='frames')
    # the peak picker scales the envelope to its own maximum, so a held tone's flutter would pass as notes
    of = of[env[of] >= NOTE_FLOOR] if len(of) else of
    st = env[of] if len(of) else np.zeros(0)
    strong = float(np.percentile(st, STRONG_NOTE_Q)) if len(st) else 0.0
    notes = [[t_of(f), round(float(s) / strong, 2) if strong > 0 else 0.0] for f, s in zip(of, st)]
    tempo, beats = librosa.beat.beat_track(onset_envelope=env, sr=sr, hop_length=hop,
                                           start_bpm=float(bpm) if bpm else 120.0, units='frames')
    beat_t = [t_of(f) for f in beats]
    bars = []
    if len(beats) >= meter:
        phase = max(range(meter), key=lambda k: float(env[beats[k::meter]].sum()))
        bars = beat_t[phase::meter]
    air = []
    for s, e in _runs(db < middle - PHRASE_AIR_DB):
        if (e - s) * hop / sr >= PHRASE_AIR_S:
            air.append([t_of(s), t_of(e), round(middle - float(db[s:e].max()), 1)])
    n_sm = max(1, int(round(0.25 * sr / hop)))
    smooth = np.convolve(db, np.ones(n_sm) / n_sm, mode='same')
    pk, props = find_peaks(-smooth, prominence=BREATH_DB, distance=max(1, int(round(1.0 * sr / hop))))
    breaths = [[t_of(f), round(float(p), 1)] for f, p in zip(pk, props['prominences'])
               if not any(a <= t_of(f) <= b for a, b, _ in air)]
    first = notes[0][0] if notes else None
    phrases, start = [], first
    for a, b, _ in air:
        if start is not None and a > start:
            phrases.append([start, a])
            start = None
        nxt = next((t for t, _ in notes if t >= b - 0.05), None)
        if nxt is not None and (start is None or nxt > start):
            start = nxt if start is None else start
    last_strong = next((t for t, s in reversed(notes) if s >= 0.5), notes[-1][0] if notes else None)
    dies = {}
    if last_strong is not None:
        f0 = int(round(last_strong * sr / hop))
        top = float(db[f0:f0 + max(1, int(round(0.3 * sr / hop)))].max()) if f0 < len(db) else None
        if top is not None:
            for drop in (20, 40):
                below = np.nonzero(db[f0:] < top - drop)[0]
                dies[f'by_{drop}_db_s'] = t_of(f0 + below[0]) if len(below) else None
    end_of_sound = next((t_of(i + 1) for i in range(len(db) - 1, -1, -1) if db[i] >= middle - PHRASE_AIR_DB), out['seconds'])
    if start is not None and end_of_sound > start:
        phrases.append([start, end_of_sound])
    harm = librosa.effects.harmonic(y)
    chroma = librosa.feature.chroma_cqt(y=harm, sr=sr, hop_length=hop)
    w = librosa.feature.rms(y=harm, frame_length=2048, hop_length=hop)[0][:chroma.shape[1]]
    key, fit, nxt_key, nxt_fit = _key_of((chroma[:, :len(w)] * w).sum(1) / max(float(w.sum()), 1e-9))
    tuning = float(librosa.estimate_tuning(y=harm, sr=sr))
    n_win = int(np.ceil(out['seconds'] / BUSY_WINDOW_S))
    busy = [[round(k * BUSY_WINDOW_S, 1), sum(1 for t, _ in notes if k * BUSY_WINDOW_S <= t < (k + 1) * BUSY_WINDOW_S)]
            for k in range(n_win)]
    return {**out, 'has_sound': True, 'level_middle_db': round(middle, 1),
            'tempo_bpm': round(float(np.atleast_1d(tempo)[0]), 1), 'asked_bpm': bpm, 'meter': meter,
            'beats': beat_t, 'bars': bars, 'notes': notes, 'strong_notes': [t for t, s in notes if s >= 1.0],
            'air': air, 'breaths': breaths, 'phrases': phrases, 'first_note_s': first,
            'last_strong_note_s': last_strong, 'dies_away': dies, 'sound_ends_s': end_of_sound,
            'key': {'best': key, 'fit': fit, 'next': nxt_key, 'next_fit': nxt_fit},
            'tuning_cents': round(tuning * 100), 'busy': busy,
            'note': ('read from the audio: guidance for placing it, never a verdict. A key, a tempo or a spectrum that '
                     'matches does not make two parts sound right together; nobody hears the file here.')}


def landmarks_cached(path, bpm=None, meter=4, refresh=False, write=True):
    """music_landmarks for a file, with its take_fit under "fit", kept in the landmarks.json beside it under its name
    and its sha256 (read again when the file changes, or with refresh). write=False reads and keeps nothing (a folder
    that must not be written to)."""
    import hashlib
    import json
    p = Path(str(path))
    sha = hashlib.sha256(p.read_bytes()).hexdigest()
    cache = p.parent / LANDMARKS_FILE
    try:
        data = json.loads(cache.read_text(encoding='utf-8')) if cache.is_file() else {}
    except ValueError:
        data = {}
    row = data.get(p.name)
    if not refresh and isinstance(row, dict) and row.get('sha256') == sha and row.get('asked_bpm') == bpm \
            and row.get('meter') == meter and row.get('reader') == LANDMARKS_READER \
            and ('fit' in row or not row.get('has_sound')):
        return row
    row = {**music_landmarks(p, bpm=bpm, meter=meter), 'sha256': sha, 'reader': LANDMARKS_READER}
    if row.get('has_sound'):
        row['fit'] = take_fit(p, row)
    if not write:
        return row
    data[p.name] = row
    try:
        cache.write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')
    except OSError:
        pass
    return row


def piece_at(lm, u):
    """What a piece is doing at moment u of its own clock (music_landmarks): in its air, starting a phrase, ending one,
    at its ending, or in the middle of a phrase (with how far the next stop and the next breath lie). None without
    readings."""
    if not lm or not lm.get('has_sound'):
        return None
    u = float(u)
    # the quiet after its last sound is its end, not a stop between two phrases
    if lm.get('sound_ends_s') is not None and u >= float(lm['sound_ends_s']) - 0.05:
        return {'where': 'after its last sound'}
    for a, b, _ in lm.get('air') or []:
        if a - 0.05 <= u <= b:
            return {'where': 'in its air (it has stopped between two phrases)', 'stop': [a, b]}
    for a, b in lm.get('phrases') or []:
        if abs(u - a) <= 0.25:
            return {'where': 'on a phrase start', 'phrase': [a, b]}
        if abs(u - b) <= 0.3:
            return {'where': 'at a phrase end', 'phrase': [a, b]}
    if lm.get('last_strong_note_s') is not None and abs(u - float(lm['last_strong_note_s'])) <= 0.3:
        return {'where': 'on its last strong note'}
    nxt_stop = next((a for a, _, _ in lm.get('air') or [] if a > u), lm.get('sound_ends_s'))
    nxt_breath = next((t for t, _ in lm.get('breaths') or [] if t > u), None)
    out = {'where': 'in the middle of a phrase'}
    if nxt_stop is not None:
        out['next_stop_in_s'] = round(float(nxt_stop) - u, 2)
    if nxt_breath is not None:
        out['next_breath_in_s'] = round(float(nxt_breath) - u, 2)
    return out


# How a take fits the job it was made for. A director once judged this by eye and by measured loudness alone: a take
# asked for as "one sustained low note" came out as groups of struck notes with silences between them, and a small
# plucked figure came out sustained and dense; both were dropped, and a held tone was synthesised in place of the first.
# These readings put those judgments in figures, beside the narrator's own: signals for choosing among takes, never a
# verdict (a take that reads right can still sound wrong, and nobody hears it here).
FIT_LOW_HZ = 150.0           # under this a phone or a laptop gives almost nothing, and a drone or a rumble lives
FIT_BRIGHT_BAND = (1000.0, 4000.0)   # where the narrator's words are carried (SPEECH_BANDS' first)
SHORT_TERM_S = 3.0           # the loudness meter's short-term window (EBU Tech 3342, the loudness range)
LRA_GATE_LU = 20.0           # the loudness range's relative gate (EBU Tech 3342)
BUSY_SPAN_S = 10.0           # a take's busiest stretch: its notes in the window this long that holds the most
NOTE_PEAK_S = 0.15           # a note's peak lies this soon after its onset
NOTE_TAIL_GUARD_S = 0.05     # its decay is read up to this long before the next note


def loudness_range(power):
    """EBU Tech 3342's loudness range (LU) of these frames (heard_frames): the spread between the 10th and 95th
    percentiles of the short-term (3 s) loudness every 100 ms, gated at -70 LUFS and 20 LU under the gated mean. None
    when too little passes."""
    np = _np()
    k = int(round(SHORT_TERM_S / HOP_S))
    if len(power) < k:
        return None
    st = np.convolve(power, np.ones(k) / k, mode='valid')[::2]
    st = st[lufs(st) > -70]
    if len(st) < 3:
        return None
    lv = lufs(st[lufs(st) > float(lufs(st.mean())) - LRA_GATE_LU])
    return round(float(np.percentile(lv, 95) - np.percentile(lv, 10)), 1)


def spectrum_shares(y, bands, sr=SR):
    """Share (0..1) of a sound's energy in each band [(low_hz, high_hz)], from its averaged power spectrum."""
    np = _np()
    from scipy.signal import welch
    f, pxx = welch(y, fs=sr, nperseg=min(len(y), 4096))
    total = float(pxx.sum()) or 1.0
    return [float(pxx[(f >= a) & (f < b)].sum()) / total for a, b in bands]


def voice_bright_share(narration):
    """The narrator's share of energy in the band that carries the words (FIT_BRIGHT_BAND); None without sound."""
    y = load_mono(narration)
    return round(spectrum_shares(y, (FIT_BRIGHT_BAND,))[0], 3) if len(y) >= SR // 2 else None


def take_fit(path, lm=None):
    """How a take sits for its job, from its audio: its share of energy under 150 Hz (what a phone loses and where a
    drone lives); how many notes it plays a second, overall and in its busiest ten seconds, and the share of two-second
    windows with no note (its air); how far each note dies away before the next (near 0 dB: sustained, a pad or a
    held note; 10 dB or more: struck or plucked); its loudness range (EBU Tech 3342) and its swing (its loud tenth over
    its body, as bed-levels reads it); and its share in the band that carries the words. Compared with the narrator's
    share by fit_against_voice. lm: its music_landmarks (read when not given)."""
    np = _np()
    y = load_mono(path)
    if len(y) < SR // 2 or float(np.abs(y).max()) < 1e-5:
        return {'has_sound': False}
    lm = lm or music_landmarks(path)
    low, bright = spectrum_shares(y, ((0.0, FIT_LOW_HZ), FIT_BRIGHT_BAND))
    p = heard_frames(path)
    body = integrated(p)
    mom = lufs(momentary(p))
    sounding = mom > float(mom.max()) - SOUNDING_HEARD_DB
    notes = [t for t, _ in lm.get('notes') or []]
    secs = float(lm.get('seconds') or len(y) / SR)
    ts = np.asarray(notes, dtype=float)
    busiest = 0
    if len(ts):
        for a in np.arange(0.0, max(secs - BUSY_SPAN_S, 0.0) + 0.25, 0.25):
            busiest = max(busiest, int(((ts >= a) & (ts < a + BUSY_SPAN_S)).sum()))
    busy = lm.get('busy') or []
    db = levels(y)
    depths = []
    for t, nxt in zip(notes, notes[1:] + [None]):
        i0 = int(t / HOP_S)
        pk = db[i0:i0 + max(1, int(round(NOTE_PEAK_S / HOP_S))) + 1]
        end = int(((nxt - NOTE_TAIL_GUARD_S) if nxt is not None else min(secs, t + 2.0)) / HOP_S)
        tail = db[i0 + 1:end]
        if len(pk) and len(tail):
            depths.append(float(pk.max() - tail.min()))
    out = {'has_sound': True,
           'low_share_under_150_hz': round(low, 3),
           'notes_per_s': round(len(notes) / max(secs, 1e-6), 2),
           'busiest_10_s_notes_per_s': round(busiest / BUSY_SPAN_S, 2),
           'windows_without_a_note': round(sum(1 for _, n in busy if n == 0) / len(busy), 2) if busy else None,
           'decay_between_notes_db': round(float(np.median(depths)), 1) if depths else None,
           'loudness_range_lu': loudness_range(p),
           'swing_db': (round(float(np.percentile(mom[sounding], 90)) - body, 1)
                        if body is not None and sounding.any() else None),
           'share_1_4_khz': round(bright, 3)}
    return out


def fit_against_voice(fit, voice_share):
    """A take's fit (take_fit) with its brightness where the words are carried set against the narrator's own share
    there (voice_bright_share): over 0 dB, more of the take's energy lies where the words are carried than the voice's
    does, and under the words it competes with them (the sound standard's bands)."""
    import math
    if not fit or not fit.get('has_sound') or not voice_share or not fit.get('share_1_4_khz'):
        return fit
    return {**fit, 'voice_share_1_4_khz': voice_share,
            'brighter_than_the_voice_there_db': round(10 * math.log10(fit['share_1_4_khz'] / voice_share), 1)}


EXTEND_CROSS_S = 0.03        # a repeat joins over this long, on an equal-power curve (no click, no dip)


def extend_piece(src, out, a_s, b_s, times=1, cross_s=EXTEND_CROSS_S):
    """A piece made longer by playing its stretch [a_s, b_s] again `times` times right after it plays (bars that
    belong together, chosen by their starts: music_landmarks' bars), each return joined over cross_s on an
    equal-power curve; the rest of the piece follows as it was. Written to `out` in the source's sample format.
    Returns where each repeat starts on the new file's clock and how much longer it is."""
    import soundfile as sf
    np = _np()
    info = sf.info(str(src))
    y, sr = sf.read(str(src), dtype='float32', always_2d=True)
    a, b, c = int(round(float(a_s) * sr)), int(round(float(b_s) * sr)), int(round(float(cross_s) * sr))
    if not (0 <= a < b <= len(y)) or b - a < 2 * c or int(times) < 1:
        raise ValueError(f'a repeat is a stretch inside the piece ({len(y) / sr:.2f} s) longer than two joins, played '
                         'at least once more')
    parts, starts, pos = [y[:b]], [], b
    for _ in range(int(times)):
        tail, head = y[b:b + c], y[a:a + c]
        n = min(len(tail), len(head))
        x = ((np.arange(n) + 0.5) / max(n, 1))[:, None]
        parts += [tail[:n] * np.cos(np.pi / 2 * x) + head[:n] * np.sin(np.pi / 2 * x), y[a + n:b]]
        starts.append(round(pos / sr, 3))
        pos += b - a
    parts.append(y[b:])
    z = np.concatenate(parts)
    peak = float(np.abs(z).max())
    Path(str(out)).parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(out), z, sr, subtype=info.subtype)
    return {'file': str(out), 'seconds': round(len(z) / sr, 3), 'repeat_s': [round(a / sr, 3), round(b / sr, 3)],
            'times': int(times), 'repeats_start_s': starts, 'added_s': round(int(times) * (b - a) / sr, 3),
            'cross_s': round(c / sr, 3), 'peak': round(peak, 3)}


TAKE_FIT_READING = ('Signals for choosing a take for its job, never a verdict. A drone or a held tone reads few notes, '
                    'little decay between them and a narrow loudness range; a small plucked figure reads many short '
                    'notes, deep decay and air in many windows; a dense sustained take reads little decay and few '
                    'windows of air. Much energy under 150 Hz plays as near silence on a phone. A take brighter than '
                    'the voice where the words are carried competes with them under the words. Nobody has heard the '
                    'file here: a take that reads right can still sound wrong, and two parts that match in key or '
                    'tempo can still not belong together.')


# ------------------------------------------------------------------------------- the score as the film plays it
# Why (2026-12-03): a soundtrack meant to feel composed around the narration is checked where it meets the narration:
# each cue's entrance and exit against the words, the cuts and the held silences, what the piece itself is doing
# there, where its strongest notes fall (in a word or in a pause), what plays over each held silence and key moment,
# which theme comes back where, and where the film goes without music. Signals for the director and the listener,
# never a verdict: a landing exactly on a word can still feel mechanical, and a bare stretch can be the strongest
# choice.
MEET_WINDOW_S = 0.6          # a cue's edge meets a word, a cut or a silence this close
MID_WORD_EDGE_S = 0.06       # an edge this far inside a word cuts into it
ACCENT_STRENGTH = 1.2        # a note this strong against the piece's strong notes (music_landmarks) is an accent
ACCENTS_PER_CUE = 8          # the strongest accents listed per cue
BARE_LIST_S = 8.0            # a stretch this long with no music is listed in the score map
HEARD_EDGE_FADE_S = 0.3      # a cue's fade shorter than this is heard as an edge (an entrance, a stop)
REPEAT_LISTEN_S = 8.0        # the same stretch of a piece heard again this long goes on the listening sheet


def _meets(t, words, cuts, holds):
    """What a moment of the film meets: the nearest word edge (and whether it falls inside a word), the nearest cut,
    and a held silence it lies in."""
    out = {}
    inside = next((w for w in words if w[0] + MID_WORD_EDGE_S < t < w[1] - MID_WORD_EDGE_S), None)
    if inside:
        out['inside_word'] = {'word': inside[2], 'line': inside[3], 'word_s': [inside[0], inside[1]]}
    best = None
    for w in words:
        for edge, name in ((w[0], 'start'), (w[1], 'end')):
            d = t - edge
            if abs(d) <= MEET_WINDOW_S and (best is None or abs(d) < abs(best[0])):
                best = (d, name, w)
    if best:
        out['word'] = {'word': best[2][2], 'line': best[2][3], 'its': best[1], 'offset_s': round(best[0], 2)}
    cut = min(cuts, key=lambda c: abs(c - t), default=None)
    if cut is not None and abs(cut - t) <= MEET_WINDOW_S:
        out['cut'] = {'at_s': round(cut, 2), 'offset_s': round(t - cut, 2)}
    hold = next((h for h in holds if h['from_s'] - 0.05 <= t <= h['to_s'] + 0.05), None)
    if hold:
        out['held_silence'] = {'after_line': hold.get('after_line'), 'span_s': [hold['from_s'], hold['to_s']]}
    return out


def score_map(cues, words, cuts=(), holds=(), key_moments=(), film_s=None, landmarks=None, bare=()):
    """The score as the film plays it. cues: [{id, kind, at, end, motif?, source?, source_start_s?, tempo?,
    fade_in_s?, fade_out_s?, moves?, lift?}] (sound-placements beds with their "score"); words: [(start_s, end_s,
    word, line)] on the film's clock; cuts: shot starts; holds: [{after_line, from_s, to_s}]; key_moments: [{beat,
    at_s}]; landmarks: {source path: music_landmarks}; bare: the stretches the cue script leaves without music on
    purpose [{from_s, to_s, why}]. Returns rows per music cue and the film-wide facts."""
    landmarks = landmarks or {}
    music = sorted((c for c in cues if (c.get('kind') or 'music') == 'music'), key=lambda c: float(c['at']))
    rows = []
    for c in music:
        at, end = float(c['at']), float(c['end'])
        tempo = float(c.get('tempo') or 1.0)
        src = float(c.get('source_start_s') or 0.0)
        lm = landmarks.get(str(c.get('source') or ''))
        def edge(fade):
            # a fade this short is heard as an edge; a longer one comes or goes under the words
            return 'heard' if fade is None or float(fade) < HEARD_EDGE_FADE_S else 'faded'
        row = {'id': c.get('id'), 'motif': c.get('motif'), 'plays_s': [round(at, 2), round(end, 2)],
               'enters': {**_meets(at, words, cuts, holds), 'fade_s': c.get('fade_in_s'),
                          'edge': edge(c.get('fade_in_s'))},
               'leaves': {**_meets(end, words, cuts, holds), 'fade_s': c.get('fade_out_s'),
                          'edge': edge(c.get('fade_out_s'))}}
        fo = float(c.get('fade_out_s') or 0.0)
        if fo >= HEARD_EDGE_FADE_S:
            # where a long fade-out begins is where the music starts to leave
            row['leaves']['fade_begins'] = {'at_s': round(end - fo, 2), **_meets(end - fo, words, cuts, holds)}
        if lm and lm.get('has_sound'):
            u0, u1 = src, src + (end - at) * tempo
            row['piece_s'] = [round(u0, 2), round(u1, 2)]
            row['enters']['piece'] = piece_at(lm, u0)
            row['leaves']['piece'] = piece_at(lm, u1)

            def film_t(u):
                return at + (u - src) / tempo
            acc = sorted(((s, t) for t, s in lm.get('notes') or [] if u0 <= t <= u1 and s >= ACCENT_STRENGTH),
                         reverse=True)[:ACCENTS_PER_CUE]
            row['accents'] = []
            for s, u in sorted(acc, key=lambda x: x[1]):
                t = film_t(u)
                inw = next((w for w in words if w[0] - 0.03 <= t <= w[1] + 0.03), None)
                row['accents'].append({'at_s': round(t, 2), 'strength': s,
                                       **({'on_word': inw[2], 'line': inw[3]} if inw else {'in_a_pause': True})})
            ends = [film_t(b) for a, b in lm.get('phrases') or [] if u0 < b < u1]
            row['phrase_ends_s'] = [round(t, 2) for t in ends]
        if c.get('moves') or c.get('lift'):
            row['level_moves'] = c.get('moves') or [c.get('lift')]
        rows.append(row)
    # what plays over each held silence and each key moment
    def playing(a, b):
        return [r['id'] for r in rows if r['plays_s'][0] < b and r['plays_s'][1] > a]
    held = [{**h, 'music': playing(h['from_s'], h['to_s']),
             'accents_inside': [x['at_s'] for r in rows for x in r.get('accents') or []
                                if h['from_s'] <= x['at_s'] <= h['to_s']]} for h in holds]
    keys = [{**k, 'music': playing(float(k['at_s']) - 0.5, float(k['at_s']) + 0.5)} for k in key_moments]
    motifs = {}
    for r in rows:
        if r.get('motif'):
            motifs.setdefault(r['motif'], []).append({'id': r['id'], 'plays_s': r['plays_s']})
    # the same stretch of a piece heard twice
    twice = []
    for i, a in enumerate(music):
        for b in music[i + 1:]:
            if a.get('source') and a.get('source') == b.get('source'):
                ua = (float(a.get('source_start_s') or 0), float(a.get('source_start_s') or 0)
                      + (float(a['end']) - float(a['at'])) * float(a.get('tempo') or 1))
                ub = (float(b.get('source_start_s') or 0), float(b.get('source_start_s') or 0)
                      + (float(b['end']) - float(b['at'])) * float(b.get('tempo') or 1))
                ov = min(ua[1], ub[1]) - max(ua[0], ub[0])
                if ov >= 2.0:
                    s0 = max(ua[0], ub[0])
                    heard = [float(x['at']) + (s0 - u[0]) / float(x.get('tempo') or 1) for x, u in ((a, ua), (b, ub))]
                    twice.append({'cues': [a.get('id'), b.get('id')], 'same_seconds_of_the_piece': round(ov, 1),
                                  'heard_at_s': [round(t, 2) for t in heard]})
    # where the film goes without music, and why where the cue script says
    spans = sorted((r['plays_s'][0], r['plays_s'][1]) for r in rows)
    merged = []
    for a, b in spans:
        if merged and a <= merged[-1][1] + 0.3:
            merged[-1][1] = max(merged[-1][1], b)
        else:
            merged.append([a, b])
    total = float(film_s or (max([b for _, b in spans] + [w[1] for w in words]) if spans or words else 0.0))
    gaps, t = [], 0.0
    for a, b in merged + [[total, total]]:
        if a - t >= BARE_LIST_S:
            why = [x for x in bare if float(x['from_s']) < a and float(x['to_s']) > t]
            gaps.append({'from_s': round(t, 1), 'to_s': round(a, 1), 'seconds': round(a - t, 1),
                         **({'why': [x['why'] for x in why]} if why else {'why': None})})
        t = max(t, b)
    covered = sum(b - a for a, b in merged)
    return {'cues': rows, 'held_silences': held, 'key_moments': keys, 'motifs': motifs, 'heard_twice': twice,
            'without_music': gaps, 'music_share_of_runtime': round(covered / total, 2) if total else None,
            'reading': ('Signals, never a verdict: an entrance on a word, a phrase that ends on a punchline or an '
                        'accent in a pause can still feel mechanical, and a stretch without music can be the '
                        'strongest choice. What a person hears decides.')}


REBUILD_SR = 22050           # the soundtrack is compared at this rate (to 11 kHz: the bands that carry the words)
REBUILD_BLOCK_S = 0.5        # ... in blocks this long
REBUILD_FLOOR_DB = -50.0     # a block quieter than this in the rebuild is not compared
REBUILD_OFF_DB = 1.5         # a block this far from the rebuild plays something other than the project
REBUILD_BANDS = ((0.0, 1000.0), (1000.0, 4000.0), (4000.0, 8000.0))


def _stereo_mean(path, sr=REBUILD_SR):
    """A file's sound as the mean of its two channels (a mono file plays on both: the same level as its own), float32."""
    np = _np()
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(path), '-vn', '-ac', '2', '-ar', str(sr), '-f', 'f32le',
                          '-'], capture_output=True).stdout
    x = np.frombuffer(raw, dtype=np.float32)
    return x[:len(x) // 2 * 2].reshape(-1, 2).mean(axis=1) if len(x) >= 2 else np.zeros(0, dtype=np.float32)


def rebuild_check(export_file, tracks, sr=REBUILD_SR):
    """Does the finished file carry the project's sound? Its soundtrack against the plain sum of the project's
    sounds (tracks: timeline.json's audio_tracks: file, start_s, end_s, volume, source_start_s), lined up first (an
    export plays about 20 ms late), compared every half-second in level and in three bands. Two films rebuilt this
    way matched their exports within about 0.15 dB (2026-12-03): the project's sounds are what plays. It proves the
    export carries the plan; it never judges the sound. A mastered file reads its gain as the offset."""
    np = _np()
    ex = _stereo_mean(export_file, sr)
    if not len(ex):
        return {'unreadable': True}
    mix = np.zeros(len(ex) + sr, dtype=np.float32)
    for t in tracks:
        try:
            y = _stereo_mean(t['file'], sr)
            src = int(round(float(t.get('source_start_s') or 0.0) * sr))
            n = int(round((float(t['end_s']) - float(t['start_s'])) * sr))
            vol = float(t.get('volume') if t.get('volume') is not None else 1.0)
        except (KeyError, TypeError, ValueError, OSError):
            continue
        seg = y[src:src + n] * vol
        i0 = int(round(float(t['start_s']) * sr))
        m = max(0, min(len(seg), len(mix) - i0))
        mix[i0:i0 + m] += seg[:m]
    # line them up on their envelopes (2 ms), within 0.25 s either way
    hop = int(sr * 0.002)
    k = int(0.25 / 0.002)

    def env(x):
        n = min(len(x), int(120 * sr)) // hop
        return np.sqrt((x[:n * hop].astype(np.float64).reshape(n, hop) ** 2).mean(1))
    ea, eb = env(ex), env(mix)
    m = min(len(ea), len(eb))
    ea, eb = ea[:m] - ea[:m].mean(), eb[:m] - eb[:m].mean()
    best = max(range(-k, k + 1), key=lambda L: float(np.dot(ea[max(0, L):m + min(0, L)], eb[max(0, -L):m - max(0, L)])))
    lag = best * hop
    mix = mix[max(0, -lag):] if lag < 0 else np.concatenate([np.zeros(lag, dtype=np.float32), mix])
    b = int(sr * REBUILD_BLOCK_S)
    nb = min(len(ex), len(mix)) // b
    xa = ex[:nb * b].astype(np.float64).reshape(nb, b)
    xb = mix[:nb * b].astype(np.float64).reshape(nb, b)
    la = 10 * np.log10((xa ** 2).mean(1) + 1e-14)
    lb = 10 * np.log10((xb ** 2).mean(1) + 1e-14)
    use = lb > REBUILD_FLOOR_DB
    d = (la - lb)[use]
    out = {'lag_s': round(lag / sr, 3), 'blocks_compared': int(use.sum())}
    if not len(d):
        return {**out, 'note': 'nothing loud enough to compare'}
    off = np.abs(d - np.median(d)) > REBUILD_OFF_DB
    times = (np.nonzero(use)[0][off] * REBUILD_BLOCK_S).tolist()
    out.update({'level_diff_db': {q: round(float(np.percentile(d, p)), 2) for q, p in (('p5', 5), ('p50', 50), ('p95', 95))},
                'blocks_off': int(off.sum()), 'off_at_s': [round(t, 1) for t in times[:12]]})
    fa, fb = np.abs(np.fft.rfft(xa[use], axis=1)) ** 2, np.abs(np.fft.rfft(xb[use], axis=1)) ** 2
    f = np.fft.rfftfreq(b, 1.0 / sr)
    bands = {}
    for lo, hi in REBUILD_BANDS:
        sel = (f >= lo) & (f < hi)
        pa, pb = fa[:, sel].sum(1), fb[:, sel].sum(1)
        ok = pb > pb.max() * 1e-5
        if ok.any():
            db = 10 * np.log10((pa[ok] + 1e-20) / (pb[ok] + 1e-20))
            bands[f'{lo / 1000:g}-{hi / 1000:g} kHz'] = {q: round(float(np.percentile(db, p)), 2)
                                                         for q, p in (('p5', 5), ('p50', 50), ('p95', 95))}
    out['bands_diff_db'] = bands
    out['reading'] = ('the finished file against the plain sum of the project\'s sounds: a median near 0 dB and a '
                      'narrow spread mean the export plays the project as made (a mastered file shows its gain as '
                      'the median); blocks off are where it plays something else. Nothing here judges the sound.')
    return out


def _segment(path, a_s, dur_s):
    """A stretch of a file's sound as mono 16 kHz samples."""
    np = _np()
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-ss', f'{max(0.0, float(a_s)):.3f}', '-t', f'{float(dur_s):.3f}',
                          '-i', str(path), '-vn', '-ac', '1', '-ar', str(SR), '-f', 'f32le', '-'],
                         capture_output=True).stdout
    return np.frombuffer(raw, dtype=np.float32).astype(np.float64)


def placed_offset(copy_path, mix_path, at_s, probe_s=None, window_s=4.0, max_lag_s=0.3):
    """Where a placed sound really plays in a finished file: its baked copy (placed at at_s on the film's clock), from
    probe_s (by default its loudest stretch of window_s), matched against the file around that moment. Returns
    {"probe_s", "offset_s": the file plays it this much later (negative: earlier), "clarity": the match's peak over
    the typical match nearby (a large number is an unmistakable match)}, or None when the copy is silent there or the
    file too short."""
    np = _np()
    from scipy.signal import correlate
    y = load_mono(copy_path)
    n = int(window_s * SR)
    if len(y) < n // 2:
        return None
    if probe_s is None:
        # the energy of every window of window_s, by a running sum (a convolution would take minutes on a long bed)
        cs = np.concatenate([[0.0], np.cumsum(y ** 2)])
        e = cs[n:] - cs[:-n] if len(y) > n else np.array([float(cs[-1])])
        i0 = int(np.argmax(e[::SR // 20])) * (SR // 20) if len(e) > 1 else 0
    else:
        i0 = max(0, int(round((float(probe_s) - float(at_s)) * SR)))
    x = y[i0:i0 + n]
    if len(x) < SR or float((x ** 2).sum()) < 1e-10:
        return None
    probe = float(at_s) + i0 / SR
    m = int(max_lag_s * SR)
    z = _segment(mix_path, probe - max_lag_s, len(x) / SR + 2 * max_lag_s)
    if len(z) < len(x) + m:
        return None
    c = np.abs(correlate(z, x, mode='valid', method='fft'))
    k = int(np.argmax(c))
    clarity = float(c[k] / (np.median(c) + 1e-12))
    return {'probe_s': round(probe, 2), 'offset_s': round((k - m) / SR, 3), 'clarity': round(clarity, 1)}


# ------------------------------------------------------------------------------- how a sound sits against the words
# Why (the owner, 2026-11-30): sound effects played too loud beside the narration. Measured in the finished film, a
# fork in soil rose 3 LU over the voice's own level on the last words of a line and a knife came within 4 LU of the
# words it was cut on, while each read 5 to 9 dB "under the voice" by its file's overall loudness: a short, sharp
# sound's loud moment lies far above its overall loudness, and nothing lowered a sound where words were said over
# it. So a sound is read here as a listener's meter reads it (K-weighted, both channels, 400 ms) at its loudest moment
# and wherever words are said over it, and a baked sound can be held down under the words and nowhere else.
HEARD_SR = 48000             # read at full bandwidth: a knife's scrape or a hiss lies above the 8 kHz the levels keep
MOMENTARY_S = 0.4            # the loudness meter's momentary window (ITU-R BS.1770, EBU R128)
WORDS_FILL_S = CLEAR_RUN_S   # a gap in the voice shorter than this lies inside one stretch of words
LOCAL_VOICE_S = 1.5          # the voice's level near a moment: its speaking frames this far either way
SOUNDING_HEARD_DB = 40.0     # a sound's frames within this of its own loudest moment are where it sounds
DUCK_HOLD_S = 0.2            # a duck is fully down this long before the loud moment and lets go this long after it
DUCK_MAX_DB = 24.0           # a duck lowers a sound by this much at most: more is a sound placed on the wrong words
DUCK_MIN_DB = 0.5            # a cut smaller than this is not made: the file stays as it was baked
WORDS_SHORT_LU = 2.0         # a sound this much closer to the words than its plan holds it is listed (sound-review)


def kweight(sr):
    """ITU-R BS.1770's K-weighting at this sample rate: the shelf that stands for the head and the low cut (RLB), as
    two biquads [(b, a), (b, a)] from the standard's analog prototypes (at 48 kHz, its published coefficients)."""
    import math
    f0, g, q = 1681.974450955533, 3.999843853973347, 0.7071752369554196
    k = math.tan(math.pi * f0 / sr)
    vh = 10 ** (g / 20)
    vb = vh ** 0.4996667741545416
    a0 = 1 + k / q + k * k
    shelf = ([(vh + vb * k / q + k * k) / a0, 2 * (k * k - vh) / a0, (vh - vb * k / q + k * k) / a0],
             [1.0, 2 * (k * k - 1) / a0, (1 - k / q + k * k) / a0])
    f0, q = 38.13547087602444, 0.5003270373238773
    k = math.tan(math.pi * f0 / sr)
    a0 = 1 + k / q + k * k
    low_cut = ([1.0, -2.0, 1.0], [1.0, 2 * (k * k - 1) / a0, (1 - k / q + k * k) / a0])
    return shelf, low_cut


def heard_frames(path, src_start=0.0, dur=None, gain_db=0.0, af=None):
    """A file as a stereo film plays it, every 50 ms (the frames of `levels`, on the file's own clock): K-weighted power
    summed over two channels (a mono file plays on both), the loudness meter before its window. Read at 48 kHz in
    blocks of ten seconds, so a whole narration never sits in memory at once. af: a filter the sound goes through first
    (a plan's high or low cut). Empty when the file has no sound."""
    np = _np()
    from scipy.signal import lfilter
    (b1, a1), (b2, a2) = kweight(HEARD_SR)
    n = int(round(HEARD_SR * HOP_S))
    cmd = ['ffmpeg', '-v', 'error', '-ss', f'{max(0.0, float(src_start or 0.0)):.3f}']
    if dur:
        cmd += ['-t', f'{float(dur):.3f}']
    cmd += ['-i', str(path), '-vn', *(['-af', af] if af else []), '-ac', '2', '-ar', str(HEARD_SR), '-f', 'f32le', '-']
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    state = [[np.zeros(2), np.zeros(2)] for _ in range(2)]
    out = []
    try:
        while True:
            x = np.frombuffer(proc.stdout.read(n * 200 * 2 * 4), dtype=np.float32)
            m = len(x) // 2 // n
            if m == 0:
                break
            x = x[:m * n * 2].reshape(-1, 2)
            p = np.zeros(m)
            for ch in range(2):
                y, state[ch][0] = lfilter(b1, a1, x[:, ch].astype(np.float64), zi=state[ch][0])
                y, state[ch][1] = lfilter(b2, a2, y, zi=state[ch][1])
                p += (y ** 2).reshape(m, n).mean(1)
            out.append(p)
    finally:
        proc.stdout.close()
        proc.wait()
    p = np.concatenate(out) if out else np.zeros(0)
    return p * 10 ** (float(gain_db or 0.0) / 10)


def lufs(power):
    """Mean K-weighted power as a loudness level (LUFS on a stereo film's meter)."""
    np = _np()
    return -0.691 + 10 * np.log10(np.maximum(np.asarray(power, dtype=float), 1e-20))


def momentary(power):
    """Mean power over the meter's momentary window (400 ms) centred on each frame."""
    np = _np()
    k = int(round(MOMENTARY_S / HOP_S))
    return np.convolve(power, np.ones(k) / k, mode='same') if len(power) else np.zeros(0)


def integrated(power):
    """BS.1770's gated integrated loudness of these frames (400 ms blocks every 100 ms, gated at -70 LUFS and then
    10 LU under the mean of what passed); None when nothing passes."""
    np = _np()
    k = int(round(MOMENTARY_S / HOP_S))
    if len(power) < k:
        return None
    c = np.convolve(power, np.ones(k) / k, mode='valid')[::2]
    c = c[lufs(c) > -70]
    if not len(c):
        return None
    c = c[lufs(c) > float(lufs(c.mean())) - 10]
    return round(float(lufs(c.mean())), 2)


def loudest_moment(power):
    """A sound's loudest momentary level as heard (LUFS) and the frame it is centred on; None for silence."""
    np = _np()
    if not len(power):
        return None
    m = lufs(momentary(power))
    j = int(np.argmax(m))
    return (round(float(m[j]), 2), j) if m[j] > -70 else None


def words_mask(voice):
    """Where words are being said: the voice's speaking frames, each gap inside a phrase shorter than WORDS_FILL_S
    filled (a sound between two syllables is still under the words). Kept in the profile."""
    if voice.get('words') is None:
        a = voice['active'].copy()
        for s, e in _runs(~a):
            if s > 0 and e < len(a) and (e - s) * HOP_S < WORDS_FILL_S:
                a[s:e] = True
        voice['words'] = a
    return voice['words']


def voice_heard(voice):
    """The voice as heard (heard_frames, its clip volume included), with its integrated loudness under 'heard_lufs':
    read once and kept in the profile."""
    if voice.get('heard') is None:
        voice['heard'] = heard_frames(voice['file'], gain_db=clip_gain_db(voice.get('volume')))
        voice['heard_lufs'] = integrated(voice['heard'])
    return voice['heard']


def local_voice(voice):
    """The level the voice speaks at around each frame, as heard (LUFS): the mean power of its speaking frames within
    LOCAL_VOICE_S either way, so a soft passage reads soft and a loud one loud; NaN where it is silent that long.
    Kept in the profile."""
    np = _np()
    if voice.get('local') is None:
        p = voice_heard(voice)
        m = min(len(p), len(voice['active']))
        act = voice['active'][:m]
        ker = np.ones(2 * int(round(LOCAL_VOICE_S / HOP_S)) + 1)
        s = np.convolve(np.where(act, p[:m], 0.0), ker, mode='same')
        c = np.convolve(act.astype(float), ker, mode='same')
        out = np.full(m, np.nan)
        ok = c > 0.5
        out[ok] = lufs(s[ok] / c[ok])
        voice['local'] = out
    return voice['local']


def under_words(power, i0, voice):
    """How far under the words a sound plays, frame by frame, as heard: wherever words are said over it while it
    sounds, the voice's own level there less the sound's level during those words (its 400 ms window counts only the
    frames under the words, so a sound that starts as the voice stops is not read as under it). power: the sound's
    heard frames; i0: its first frame on the film's clock. (frame indices into power, LU under the voice there)."""
    np = _np()
    n = len(power)
    words, local = words_mask(voice), local_voice(voice)
    w, lv = np.zeros(n, dtype=bool), np.full(n, np.nan)
    if 0 <= i0 < len(words):
        seg = words[i0:i0 + n]
        w[:len(seg)] = seg
    if 0 <= i0 < len(local):
        seg = local[i0:i0 + n]
        lv[:len(seg)] = seg
    if not n or not w.any():
        return np.zeros(0, dtype=int), np.zeros(0)
    ker = np.ones(int(round(MOMENTARY_S / HOP_S)))
    s = np.convolve(np.where(w, power, 0.0), ker, mode='same')
    c = np.convolve(w.astype(float), ker, mode='same')
    level = np.full(n, -200.0)
    ok = c > 0.5
    level[ok] = lufs(s[ok] / c[ok])
    loud = float(lufs(momentary(power)).max())
    idx = np.where(w & (level > max(loud - SOUNDING_HEARD_DB, -70.0)) & ~np.isnan(lv))[0]
    return idx, lv[idx] - level[idx]


def words_facts(power, i0, voice):
    """A placed sound against the words said over it, as heard: the closest it comes (LU under the voice there, and
    when on the film's clock), the distance of its closest tenth, and for how long words are said over it while it
    sounds. None when no words meet it."""
    np = _np()
    idx, d = under_words(power, i0, voice)
    if not len(idx):
        return None
    j = int(np.argmin(d))
    return {'closest_db': round(float(d[j]), 1), 'closest_at_s': round((i0 + int(idx[j]) + 0.5) * HOP_S, 2),
            'closest_tenth_db': round(float(np.percentile(d, 10)), 1), 'seconds': round(len(idx) * HOP_S, 1)}


def heard_facts(power, i0, voice):
    """A placed sound as a listener's meter reads it: its loudest moment against the voice's own level (and when), how
    it sits under the words said over it (words_facts), and its hits against the voice's own (hit_facts). None for a
    sound with nothing to read."""
    lm = loudest_moment(power)
    voice_heard(voice)
    if lm is None or voice.get('heard_lufs') is None:
        return None
    return {'loudest_under_voice_db': round(voice['heard_lufs'] - lm[0], 1),
            'loudest_at_s': round((i0 + lm[1] + 0.5) * HOP_S, 2), 'words': words_facts(power, i0, voice),
            'hits': hit_facts(power, i0, voice)}


# --------------------------------------------------------------------------------- a sound's hits against the voice's
# Why a second window (the owner, 2026-12-01: "some sound effects and VFX audio in the finished video play too loudly
# alongside the narration", heard in a cut whose every sound sat at its planned distance on the 400 ms window): a short
# hit is averaged away in 400 ms. Read in that cut's master against the voice's own 50 ms hits nearby, a fork in soil
# came 1.6 dB under them in a pause its plan held it 6 dB under, a knife 5.2 dB under where 8 were planned, and water
# drops 4.6 dB under where 14 were. So a sound is also read on its 50 ms frames against the voice's own on the
# same frames (its hits), and the distance a plan asks holds on both windows (static_core.bed_levels, bake_duck).
VOICE_HITS_Q = 90            # the voice's hits near a moment: the loud tenth of its 50 ms frames there
RECURRING_HITS_Q = 95        # a sound's recurring hits, and the voice's stressed syllables: the loud twentieth
HITS_MIN_FRAMES = 5          # the voice's hits near a moment are read where it speaks this many frames (0.25 s)


def voice_hits(voice):
    """The voice's hits around each frame, as heard (the meter's scale, 50 ms frames): the loud tenth of its speaking
    frames within LOCAL_VOICE_S either way, the syllables a listener hears it by; NaN where it says too little that
    near. Kept in the profile."""
    np = _np()
    if voice.get('hits') is None:
        p = voice_heard(voice)
        m = min(len(p), len(voice['active']))
        if not m:
            voice['hits'] = np.zeros(0)
            return voice['hits']
        from numpy.lib.stride_tricks import sliding_window_view
        half = int(round(LOCAL_VOICE_S / HOP_S))
        x = np.where(voice['active'][:m], lufs(p[:m]), np.nan)
        win = np.sort(sliding_window_view(np.pad(x, half, constant_values=np.nan), 2 * half + 1), axis=1)  # NaN last
        count = (~np.isnan(win)).sum(1)
        pos = np.maximum(count - 1, 0) * (VOICE_HITS_Q / 100.0)          # numpy's linear percentile, over what is there
        lo, hi = np.floor(pos).astype(int), np.ceil(pos).astype(int)
        rows = np.arange(len(win))
        val = win[rows, lo] + (win[rows, hi] - win[rows, lo]) * (pos - lo)
        voice['hits'] = np.where(count >= HITS_MIN_FRAMES, val, np.nan)
    return voice['hits']


def voice_hits_near(voice):
    """The voice's hits a sound is heard against at each frame: under the words, the voice's hits there; in a pause,
    those of the nearest words on either side, the louder, so a hit just after a soft line is read against that line.
    Kept in the profile."""
    np = _np()
    if voice.get('hits_near') is None:
        hits = voice_hits(voice)
        m = len(hits)
        ok = words_mask(voice)[:m] & ~np.isnan(hits)
        k = np.arange(m)
        last = np.maximum.accumulate(np.where(ok, k, -1)) if m else np.zeros(0, dtype=int)
        nxt = np.minimum.accumulate(np.where(ok, k, m)[::-1])[::-1] if m else np.zeros(0, dtype=int)
        h = np.append(hits, np.nan)                                       # index m: no words that way
        near = np.fmax(h[np.where(last >= 0, last, m)], h[nxt])
        voice['hits_near'] = np.where(ok, hits, near)
    return voice['hits_near']


def voice_hits_whole(voice):
    """The voice's hits over the whole narration (the loud tenth of its speaking frames), for a sound with no place in
    the film yet; None when it never speaks."""
    np = _np()
    p = voice_heard(voice)
    m = min(len(p), len(voice['active']))
    act = voice['active'][:m]
    return float(np.percentile(lufs(p[:m])[act], VOICE_HITS_Q)) if m and act.any() else None


def hits_over_body(power, where=None):
    """How far a sound's recurring hits stand above its loudness (dB): the loud twentieth of its 50 ms frames, where it
    sounds (or over the frames `where` marks), less its integrated loudness. For the voice, over its speaking frames:
    its stressed syllables over its level. None for silence."""
    np = _np()
    body = integrated(power)
    if body is None:
        return None
    own = lufs(power)
    if where is None:
        where = own > max(float(lufs(momentary(power)).max()) - SOUNDING_HEARD_DB, -70.0)
    else:
        m = min(len(own), len(where))
        own, where = own[:m], np.asarray(where[:m], dtype=bool)
    if not where.any():
        return None
    return round(float(np.percentile(own[where], RECURRING_HITS_Q)) - body, 2)


def hit_gaps(power, i0, voice):
    """How far a placed sound's own 50 ms frames sit under the voice's hits there (voice_hits_near), frame by frame
    where it sounds: (frame indices into power, dB under the voice's hits (negative: over them), whether words are said
    there). power: the sound's heard frames; i0: its first frame on the film's clock."""
    np = _np()
    n = len(power)
    if not n:
        return np.zeros(0, dtype=int), np.zeros(0), np.zeros(0, dtype=bool)
    near, words = voice_hits_near(voice), words_mask(voice)
    ref, w = np.full(n, np.nan), np.zeros(n, dtype=bool)
    if 0 <= i0 < len(near):
        seg = near[i0:i0 + n]
        ref[:len(seg)] = seg
    if 0 <= i0 < len(words):
        seg = words[i0:i0 + n]
        w[:len(seg)] = seg
    own = lufs(power)
    idx = np.where((own > max(float(lufs(momentary(power)).max()) - SOUNDING_HEARD_DB, -70.0)) & ~np.isnan(ref))[0]
    return idx, ref[idx] - own[idx], w[idx]


def hit_facts(power, i0, voice):
    """A placed sound's hits against the voice's (hit_gaps): the closest it comes under the words and in the voice's
    pauses, in dB under the voice's hits there (negative: over them), and when on the film's clock. None when no part
    of it can be read against the voice."""
    np = _np()
    idx, d, w = hit_gaps(power, i0, voice)
    out = {}
    for key, sel in (('words', w), ('pauses', ~w)):
        if sel.any():
            j = int(np.argmin(np.where(sel, d, np.inf)))
            out[key] = {'closest_db': round(float(d[j]), 1), 'at_s': round((i0 + int(idx[j]) + 0.5) * HOP_S, 2)}
    return out or None


# ------------------------------------------------------------- a sound against the voice where the words are carried
# Why a third reading (the owner, 2026-12-01, having listened to the eighth cut of a film: "the wind sound at the
# beginning is still too high too and i can barely hear the narration, and all similar sounds to it too(not the music
# though it okay)"): on both windows the breezes and the music sat about as far under the voice as planned (15 to 21
# LU), so the meter could not tell them apart. In the bands that carry the words it could. Where the voice carried
# 1-4 kHz, the music sat 20 to 42 dB under it and the breezes, the winds and a stream 10 to 14; at 4-8 kHz the music
# 31 to 55, the winds and the stream 6 to 16, a rustle of leaves 7 and a pencil 6 (a typical moment under the words,
# as a stereo film plays them). Music spends its loudness low; a noise spends it where the words are. So a sound is
# read in those bands too, and the distance its plan asks holds there as well (static_core.bed_levels). A sound that
# holds it already, as every piece of music did, is left as it is.
SPEECH_BANDS = ((1000.0, 4000.0), (4000.0, 7800.0))   # most of what makes words understood; their consonants (to 7.8 kHz, under the read's 8 kHz edge)
SPEECH_BAND_NAMES = ('1-4 kHz', '4-8 kHz')
BAND_CARRIES_DB = 20.0       # the voice carries a band in a frame within this of its own loud tenth there. Read at 15 or
                             # 25, that film's cuts moved by up to 4 dB; no piece of music needed one at any reading 15 to 30
BAND_USED_DB = 40.0          # a band the voice uses at all: its loud tenth there within this of its loud tenth over the
                             # whole spectrum (a spoken voice: 10 to 25 dB; a pure low tone, as a test voice is: over 50)
BAND_MIN_FRAMES = 5          # a band is read where the voice carries it over the sound this many frames (0.25 s)


def band_frames(path, src_start=0.0, dur=None, gain_db=0.0, whole=False, af=None):
    """A file in the bands that carry the words, as a stereo film plays it, every 50 ms (the frames of `levels`, on the
    file's own clock): the power of each of SPEECH_BANDS summed over two channels (a mono file plays on both), shape
    (frames, bands); with whole, one column more: the power over the whole spectrum. Read at 16 kHz in blocks of ten
    seconds. af: a filter the sound goes through first (a plan's high or low cut). Empty when the file has no sound."""
    np = _np()
    from scipy.signal import butter, sosfilt
    sos = [butter(4, b, btype='band', fs=SR, output='sos') for b in SPEECH_BANDS]
    n = int(round(SR * HOP_S))
    cols = len(sos) + (1 if whole else 0)
    cmd = ['ffmpeg', '-v', 'error', '-ss', f'{max(0.0, float(src_start or 0.0)):.3f}']
    if dur:
        cmd += ['-t', f'{float(dur):.3f}']
    cmd += ['-i', str(path), '-vn', *(['-af', af] if af else []), '-ac', '2', '-ar', str(SR), '-f', 'f32le', '-']
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    state = [[np.zeros((s.shape[0], 2)) for s in sos] for _ in range(2)]
    out = []
    try:
        while True:
            x = np.frombuffer(proc.stdout.read(n * 200 * 2 * 4), dtype=np.float32)
            m = len(x) // 2 // n
            if m == 0:
                break
            x = x[:m * n * 2].reshape(-1, 2).astype(np.float64)
            p = np.zeros((m, cols))
            for ch in range(2):
                for k, s in enumerate(sos):
                    y, state[ch][k] = sosfilt(s, x[:, ch], zi=state[ch][k])
                    p[:, k] += (y ** 2).reshape(m, n).mean(1)
                if whole:
                    p[:, -1] += (x[:, ch] ** 2).reshape(m, n).mean(1)
            out.append(p)
    finally:
        proc.stdout.close()
        proc.wait()
    p = np.concatenate(out) if out else np.zeros((0, cols))
    return p * 10 ** (float(gain_db or 0.0) / 10)


def voice_bands(voice):
    """The voice in the bands that carry the words (band_frames, its clip volume included) and where it carries each:
    its speaking frames within BAND_CARRIES_DB of its own loud tenth in that band, in a band it uses at all
    (BAND_USED_DB). (power, carries), each (frames, bands); read once and kept in the profile."""
    np = _np()
    if voice.get('bands') is None:
        b = band_frames(voice['file'], gain_db=clip_gain_db(voice.get('volume')), whole=True)
        m = min(len(b), len(voice['active']))
        b, act = b[:m], voice['active'][:m]
        lv = 10 * np.log10(b + 1e-20)
        carries = np.zeros((m, len(SPEECH_BANDS)), dtype=bool)
        if act.any():
            whole = float(np.percentile(lv[act, -1], 90))
            for k in range(len(SPEECH_BANDS)):
                loud = float(np.percentile(lv[act, k], 90))
                if loud > whole - BAND_USED_DB:
                    carries[:, k] = act & (lv[:, k] > loud - BAND_CARRIES_DB)
        voice['bands'], voice['band_carries'] = b[:, :len(SPEECH_BANDS)], carries
    return voice['bands'], voice['band_carries']


def band_gaps(bands, i0, voice, q=50):
    """How far a sound sits under the voice in the bands that carry the words (dB, one per band; None where it cannot be
    read): over the frames where words are said over it while it sounds and the voice carries that band, the median of
    the voice's level there less the sound's. A typical moment, not the mean power: a band is carried in bursts (a
    consonant's hiss, a vowel's upper formants), and the voice's mean power there is its loudest bursts; read that way,
    a breeze that left the owner straining for the words sat 12 to 13 dB under the voice, as though it were fine.
    bands: the sound's band_frames as it plays; i0: its first frame on the film's clock, or None for a sound with no
    place in the film yet (then its median where it sounds, against the voice's median where it carries the band over
    the whole narration). q: another percentile of the same differences (10: its closest tenth), placed sounds only."""
    np = _np()
    vb, carries = voice_bands(voice)
    nb = len(SPEECH_BANDS)
    b = np.asarray(bands, dtype=float)
    if not len(b) or not len(vb):
        return [None] * nb
    b = b[:, :nb]
    full = 10 * np.log10(b.sum(1) + 1e-20)
    sounding = full > max(float(full.max()) - SOUNDING_UNDER_DB, -120.0)
    own = 10 * np.log10(b + 1e-20)
    vdb = 10 * np.log10(vb + 1e-20)
    out = []
    if i0 is None:
        for k in range(nb):
            ok = carries[:, k]
            out.append(round(float(np.median(vdb[ok, k]) - np.median(own[sounding, k])), 1)
                       if ok.sum() >= BAND_MIN_FRAMES and sounding.sum() >= BAND_MIN_FRAMES else None)
        return out
    n = len(b)
    w, c, v = np.zeros(n, dtype=bool), np.zeros((n, nb), dtype=bool), np.full((n, nb), np.nan)
    if 0 <= i0 < len(vb):
        k1 = min(len(vb), i0 + n) - i0
        w[:k1] = words_mask(voice)[i0:i0 + k1]
        c[:k1] = carries[i0:i0 + k1]
        v[:k1] = vdb[i0:i0 + k1]
    for k in range(nb):
        sel = sounding & w & c[:, k]
        out.append(round(float(np.percentile(v[sel, k] - own[sel, k], q)), 1) if sel.sum() >= BAND_MIN_FRAMES else None)
    return out


def band_facts(bands, i0, voice):
    """A placed sound against the voice where the words are carried (band_gaps), by band, with the band where it sits
    closest; None when it never meets the words there."""
    gaps = band_gaps(bands, i0, voice)
    known = [(g, name) for g, name in zip(gaps, SPEECH_BAND_NAMES) if g is not None]
    if not known:
        return None
    g, name = min(known)
    return {'under_voice_db': dict(zip(SPEECH_BAND_NAMES, gaps)), 'closest_db': g, 'closest_band': name}


def bake_duck(path, at_s, voice, under_words_db, hold_s=DUCK_HOLD_S, max_db=DUCK_MAX_DB):
    """Hold a baked sound down under the words: wherever words are said over it and it would come closer to the voice
    than under_words_db (LU, as heard, against the voice's own level there), it is lowered by just enough, and nowhere
    else. Baked ahead of time, the cut can look ahead as no live ducker can: it is fully down hold_s before the words
    that need it and stays down hold_s after them, moving over about twice hold_s on either side, so a word's start is
    never covered and nothing pumps between syllables; in the voice's pauses the sound plays as its file goes (a lift
    may raise it there). A cut under DUCK_MIN_DB leaves the file as it is. Written over the file, in its own sample
    format. at_s: where the file starts on the film's clock. Returns what it did: the stretches it lowered with the
    deepest cut in each, and the closest the sound comes to the words before and after, on both windows.

    Both windows (2026-12-01): under_words_db holds on the meter's 400 ms window and on the sound's 50 ms frames
    against the voice's own hits there (hit_gaps), so a short hit the 400 ms window averages away is held down too."""
    import os
    import soundfile as sf
    from scipy.ndimage import maximum_filter1d
    np = _np()
    want = float(under_words_db)
    p = heard_frames(path)
    i0 = int(round(float(at_s) / HOP_S))
    res = {'under_words_db': want, 'before': words_facts(p, i0, voice),
           'hits_before': (hit_facts(p, i0, voice) or {}).get('words'), 'cut': [], 'deepest_db': 0.0, 'cut_s': 0.0}
    idx, d = under_words(p, i0, voice)
    need = np.zeros(len(p))
    if len(idx):
        need[idx] = np.clip(want - d, 0.0, float(max_db))
    hidx, hd, hw = hit_gaps(p, i0, voice)
    if hw.any():
        under = hidx[hw]
        need[under] = np.maximum(need[under], np.clip(want - hd[hw], 0.0, float(max_db)))
    k = max(1, int(round(float(hold_s) / HOP_S)))
    # spread each need 2k frames either way, then smooth over 2k + 1: full depth from k before to k after, ramps beyond.
    # The file's own edges are held as they are: a sound that starts while words are said is down from its first frame.
    cut = need
    if len(need):
        spread = np.pad(maximum_filter1d(need, size=4 * k + 1, mode='nearest'), k, mode='edge')
        cut = np.convolve(spread, np.ones(2 * k + 1) / (2 * k + 1), mode='valid')
    if not len(cut) or float(cut.max()) < DUCK_MIN_DB:
        res['after'], res['hits_after'] = res['before'], res['hits_before']
        return res
    centres = (np.arange(len(cut)) + 0.5) * HOP_S
    tmp = str(path) + '.ducking'
    with sf.SoundFile(str(path)) as src:
        sr = src.samplerate
        with sf.SoundFile(tmp, 'w', samplerate=sr, channels=src.channels, subtype=src.subtype, format=src.format) as dst:
            pos = 0
            while True:
                block = src.read(sr * 20, dtype='float32', always_2d=True)
                if not len(block):
                    break
                g = np.interp((pos + np.arange(len(block))) / sr, centres, cut)
                dst.write(block * (10 ** (-g / 20)).astype('float32')[:, None])
                pos += len(block)
    os.replace(tmp, str(path))
    runs = [(s, e) for s, e in _runs(cut >= DUCK_MIN_DB)]
    pa = heard_frames(path)
    res.update({'cut': [[round((i0 + s) * HOP_S, 2), round((i0 + e) * HOP_S, 2), round(float(cut[s:e].max()), 1)]
                        for s, e in runs],
                'deepest_db': round(float(cut.max()), 1), 'cut_s': round(sum(e - s for s, e in runs) * HOP_S, 1),
                'after': words_facts(pa, i0, voice), 'hits_after': (hit_facts(pa, i0, voice) or {}).get('words')})
    return res


# ------------------------------------------------------ a sound's top stepped back under the words (the sound standard)
# Why (2026-12-02): the owner held up a finished film as the example of a clean mix, beside one whose voice sounded
# "faded" though both narrations went in untouched and were mastered alike. Traced from its own files, the example's
# beds kept their energy below the words (a wind 95 % at 200-1000 Hz, a room tone and a held tone under 1 kHz): under
# the words the voice owned 1-8 kHz while the beds stayed full. The other film's airs, stream, rustle and pencil spent
# their loudness at 1-8 kHz and sat 12 to 20 dB under the voice there. Under the words, and only there, such a sound's
# top steps back: it blends toward its own low-passed self, so its body and its level stay, and where nobody speaks it
# plays whole. Natural first (the owner, same day: no pumping, no muffling, no unnatural change between speech and
# silence): one steady depth through a stretch of speech, never following the syllables; a long hold that bridges the
# ordinary pauses and opens only in a real silence, over about a second; never deeper than BAND_STEP_MAX_DB; and never
# on a hit, whose transient stays as it is (static_core.bed_levels decides where it is needed).
BAND_STEP_SPLIT_HZ = 800.0   # the top that steps back: what lies above about this; its body below stays
BAND_STEP_MAX_DB = 8.0       # at most this much: deeper, a sound reads as muffled under the words
BAND_STEP_HOLD_S = 0.5       # fully back this long before a stretch of words and after it, moving over twice this more
BAND_STEP_SHORT_DB = 2.0     # a bed this much closer to the voice than the standard where the words are carried gets it


def bake_band_duck(path, at_s, voice, targets_db, max_db=BAND_STEP_MAX_DB, split_hz=BAND_STEP_SPLIT_HZ,
                   hold_s=BAND_STEP_HOLD_S):
    """Step a baked sound's top back under the words: where words are said over it, what lies above about split_hz is
    lowered by one depth, just enough that a typical moment of it under the words sits targets_db under the voice in
    each band the voice carries (band_gaps), and never more than max_db; its body below split_hz, and all of it where
    nobody speaks, stay as baked. It blends toward its own zero-phase low-passed copy (low + g * (x - low)), so nothing
    moves in time and g = 1 gives the file back as it was. The depth is reached hold_s before a stretch of words, holds
    through every pause shorter than about four times hold_s, and lets go over about twice hold_s after it. Measured
    once written; when it falls short (the split's own slope), deepened once, within max_db. targets_db: one per
    SPEECH_BANDS (None: not asked there). Written over the file, in its own sample format. Returns what it did: the
    bands before and after, the depth, the stretches stepped back, and what is left short of the targets."""
    import os
    import soundfile as sf
    from scipy.ndimage import maximum_filter1d
    from scipy.signal import butter, sosfiltfilt
    np = _np()
    i0 = int(round(float(at_s) / HOP_S))
    names = SPEECH_BAND_NAMES
    gaps = band_gaps(band_frames(path), i0, voice)
    res = {'targets_db': dict(zip(names, targets_db)), 'before': dict(zip(names, gaps)), 'depth_db': 0.0,
           'split_hz': float(split_hz), 'cut': [], 'cut_s': 0.0}

    def short_of(gs):
        s = [float(t) - g for t, g in zip(targets_db, gs) if t is not None and g is not None]
        return max(s) if s else 0.0

    need = short_of(gaps)
    with sf.SoundFile(str(path)) as src:
        sr, total, channels, subtype, fmt = src.samplerate, src.frames, src.channels, src.subtype, src.format
    n = int(np.ceil(total / sr / HOP_S))
    words, w = words_mask(voice), np.zeros(n, dtype=bool)
    if 0 <= i0 < len(words):
        seg = words[i0:i0 + n]
        w[:len(seg)] = seg
    if need < DUCK_MIN_DB or not w.any() or total < sr // 10:
        res.update({'after': res['before'], 'short_db': round(max(0.0, need), 1)})
        return res
    k = max(1, int(round(float(hold_s) / HOP_S)))
    spread = np.pad(maximum_filter1d(w.astype(float), size=4 * k + 1, mode='nearest'), k, mode='edge')
    shape = np.convolve(spread, np.ones(2 * k + 1) / (2 * k + 1), mode='valid')        # 0 to 1, frame by frame
    centres = (np.arange(len(shape)) + 0.5) * HOP_S
    sos = butter(2, float(split_hz), btype='low', fs=sr, output='sos')
    block, margin = sr * 20, sr
    p = Path(str(path))
    tmp = str(p.with_name(p.stem + '.stepping' + p.suffix))

    def write(depth):
        with sf.SoundFile(str(path)) as src, \
                sf.SoundFile(tmp, 'w', samplerate=sr, channels=channels, subtype=subtype, format=fmt) as dst:
            for s in range(0, total, block):
                e = min(total, s + block)
                cut = np.interp((np.arange(s, e) + 0.5) / sr, centres, shape) * depth
                a0, b0 = max(0, s - margin), min(total, e + margin)
                src.seek(a0)
                x = src.read(b0 - a0, dtype='float64', always_2d=True)
                xs = x[s - a0:e - a0]
                if float(cut.max()) < 0.01:
                    dst.write(xs.astype('float32'))                  # nothing said over it here: as baked
                    continue
                ls = sosfiltfilt(sos, x, axis=0)[s - a0:e - a0]      # its own body, with no shift in time
                dst.write((ls + (10 ** (-cut / 20))[:, None] * (xs - ls)).astype('float32'))

    depth = min(float(max_db), need)
    write(depth)
    after = band_gaps(band_frames(tmp), i0, voice)
    left = short_of(after)
    if left > 0.5 and depth < float(max_db):
        depth = min(float(max_db), depth + left)
        write(depth)
        after = band_gaps(band_frames(tmp), i0, voice)
        left = short_of(after)
    os.replace(tmp, str(path))
    runs = _runs(shape * depth >= DUCK_MIN_DB)
    res.update({'depth_db': round(depth, 1), 'after': dict(zip(names, after)), 'short_db': round(max(0.0, left), 1),
                'cut': [[round((i0 + s) * HOP_S, 2), round((i0 + e) * HOP_S, 2)] for s, e in runs],
                'cut_s': round(sum(e - s for s, e in runs) * HOP_S, 1)})
    return res


def placements_review(tracks, voice, export=None, total_s=None, between=None, together=None):
    """Every placed sound against the voice (placement_facts), which of them play to the film's last frame (total_s),
    and, with a finished file (export_profile), that file measured where no voice covers each sound, beside what all
    the project's sounds playing there ask for together. Together, because sounds overlap: a faint piece of music over
    a room tone is heard alone in no file, and comparing the file with that one piece reads the room tone as a wrong
    level. A dict given as `between` is filled with between_words (what the whole mix plays in the voice's pauses);
    one given as `together` with beds_together (all the beds against the voice, under the words and between them)."""
    np = _np()
    kept = [] if together is not None else None
    placed = [_placed(t, voice, kept) for t in tracks]
    if together is not None:
        together.update(beds_together(kept, voice) or {})
    if total_s:
        for facts, *_ in placed:
            if not facts.get('unreadable') and facts['end_s'] >= float(total_s) - FILM_END_S:
                facts['ends_with_the_film'] = True
    mix = project_mix(placed, voice) if export or between is not None else None
    if between is not None:
        between.update(between_words(mix, voice))
    if export:
        m = min(len(mix), len(export['levels']))
        for facts, i0, lv, clear in placed:
            # Two frames in from each side of a run with no voice, so the voice's tail and onset are not read as music.
            idx = [k for s, e in clear if e - s > 6 for k in range(i0 + s + 2, min(i0 + e - 2, m))]
            if len(idx) >= 4:
                under = export['speech_db'] - float(np.median(export['levels'][idx]))
                asked = voice['speech_db'] - float(np.median(mix[idx]))
                facts['in_export'] = {'under_voice_db': round(under, 1), 'project_asks_db': round(asked, 1),
                                      'differs_db': round(under - asked, 1)}
    return [facts for facts, *_ in placed]


def is_cut_off(p):
    """A sound cut before its file ended, still sounding, where no line covers the cut and the film goes on: the stop
    a listener may hear as a mistake. (One that plays to the film's last frame ends with the film.)"""
    return bool(p.get('cut_while_sounding') and p.get('end_between_lines') and not p.get('ends_with_the_film'))


def short_name(file_name):
    """A sound's file as a person would name it: no baking suffix, no extension
    ('M2-letters.bed-m28.3dB.from68.2s-29.27s.wav' is 'M2-letters')."""
    s = str(file_name)
    return s.split('.bed-')[0] if '.bed-' in s else (s.rsplit('.', 1)[0] if '.' in s else s)


def bed_stretches(placements, total_s, kinds=('music', 'ambience')):
    """Where sounds of these kinds play at all, and the long stretches with none."""
    spans = sorted((p['start_s'], p['end_s']) for p in placements if p.get('kind') in kinds and not p.get('unreadable'))
    merged = []
    for s, e in spans:
        if merged and s <= merged[-1][1] + 0.5:
            merged[-1][1] = max(merged[-1][1], e)
        else:
            merged.append([s, e])
    gaps, t = [], 0.0
    for s, e in merged + [[total_s, total_s]]:
        if s - t >= NO_BED_S:
            gaps.append([round(t, 1), round(s, 1)])
        t = max(t, e)
    covered = sum(e - s for s, e in merged)
    return {'plays': [[round(s, 1), round(e, 1)] for s, e in merged], 'none_for_long': gaps,
            'share_of_runtime': round(covered / total_s, 2) if total_s else None}


def bare_reasons(a, b, bare):
    """The cue script's reasons for playing [a, b] without music (Sound.bare: sound-placements' "bare"), from the
    declared stretches that overlap it."""
    out = []
    for x in bare or []:
        try:
            if float(x['from_s']) < float(b) and float(x['to_s']) > float(a) and x.get('why'):
                out.append(str(x['why']))
        except (KeyError, TypeError, ValueError):
            continue
    return out


def beds_by_kind(placements, total_s):
    """Music and ambience apart: a room tone under a whole film is not music, and counted with it would hide every
    stretch the film plays without any."""
    return {'music': bed_stretches(placements, total_s, ('music',)),
            'ambience': bed_stretches(placements, total_s, ('ambience',))}


def line_gaps(marks, order):
    """The silence after each line on the edit clock (holds included): [{line, next, at_s, gap_s}]."""
    out = []
    for cur, nxt in zip(order, order[1:]):
        if cur in marks and nxt in marks:
            out.append({'line': cur, 'next': nxt, 'at_s': round(float(marks[cur]['end']), 2),
                        'gap_s': round(float(marks[nxt]['start']) - float(marks[cur]['end']), 2)})
    return out


def turn_facts(gaps, first_lines):
    """The air before each part's first line, beside the film's ordinary gap between lines.
    first_lines: {line id: {'beat': id, 'why': 'chapter' | 'key moment'}}."""
    plain = [g['gap_s'] for g in gaps if g['next'] not in first_lines and g['gap_s'] >= 0]
    usual = round(statistics.median(plain), 2) if plain else None
    turns = [{**g, **first_lines[g['next']], 'ordinary_gap_s': usual} for g in gaps if g['next'] in first_lines]
    return {'ordinary_gap_s': usual, 'turns': turns}


def pace_facts(marks, order, words):
    """Words per second of each line of eight words or more, with the film's median: the fastest and slowest lines."""
    rows = []
    for lid in order:
        m, w = marks.get(lid), words.get(lid) or 0
        if m and w >= 8 and float(m['end']) - float(m['start']) > 0.5:
            rows.append({'line': lid, 'at_s': round(float(m['start']), 2), 'end_s': round(float(m['end']), 2),
                         'words_per_s': round(w / (float(m['end']) - float(m['start'])), 2)})
    if len(rows) < 5:
        return {'median_words_per_s': None, 'fastest': [], 'slowest': []}
    med = statistics.median(r['words_per_s'] for r in rows)
    by = sorted(rows, key=lambda r: r['words_per_s'])
    rel = lambda r: {**r, 'against_median_pct': round(100 * (r['words_per_s'] / med - 1))}
    return {'median_words_per_s': round(med, 2), 'fastest': [rel(r) for r in by[-2:][::-1]],
            'slowest': [rel(r) for r in by[:2]]}


def mmss(t):
    t = max(0.0, float(t or 0))
    return f'{int(t // 60):02d}:{int(t % 60):02d}'


def export_gap_words(p):
    """How the finished file differs from the project at this sound, when it does by enough to look ('' otherwise)."""
    d = (p.get('in_export') or {}).get('differs_db')
    if d is None or abs(d) < EXPORT_DIFFERS_DB:
        return ''
    return f'the finished file plays this passage {abs(d):g} dB {"louder" if d < 0 else "quieter"} than the project asks'


def level_under_voice(p):
    """How far under the voice a placed sound plays: as a loudness meter reads both (heard_under_voice_db: ITU-R
    BS.1770 over the stretch it plays, against the voice's integrated loudness), else by the project's 50 ms frames
    (under_voice_db), which read a sparse or pulsing sound far quieter than it plays."""
    v = p.get('heard_under_voice_db')
    return v if v is not None else p['under_voice_db']


def under_voice_words(p, file_measured=False):
    """How far under the voice a sound plays, by the project's own files, and what the finished file does there when
    one was measured (file_measured) and has a stretch of this sound with no voice over it."""
    d = (p.get('in_export') or {}).get('differs_db')
    said = (f'{level_under_voice(p):g} dB under the voice by the project\'s files'
            + (', as a loudness meter reads both' if p.get('heard_under_voice_db') is not None else ''))
    if d is None:
        return said + ('; the voice is over all of it, so the finished file could not be read here' if file_measured
                       else '')
    return said + ('; the finished file plays the same there' if abs(d) < 0.05 else
                   f'; the finished file is {abs(d):g} dB {"louder" if d < 0 else "quieter"} there')


def _item(kind, a, b, total, question, measured, hear=''):
    a, b = max(0.0, a), min(total, b) if total else b
    return {'kind': kind, 'from_s': round(a, 1), 'to_s': round(b, 1), 'where': f'{mmss(a)}-{mmss(b)}',
            'hear': hear, 'question': question, 'measured': measured, 'answer': ''}


def listening_items(facts, texts=None, key_lines=None, limit_names=5):
    """The passages worth a person's ears, with one question each. Chosen from the measurements as places to listen,
    never as faults: the quietest music, the least quiet sound the words must be heard over, the sound of any kind
    that comes closest to the words, the hit that comes closest to the voice's own, the sound that sits closest to
    the voice where the words are carried, a sound cut off between lines, the turn with the least air, silences nobody has listened to, the names the transcript recognised least,
    the fastest line, the opening, each key moment's landing, the ending. A short list on purpose: a person's
    attention is the scarce thing here."""
    texts, total = texts or {}, float(facts.get('duration_s') or 0)
    marks = facts.get('line_marks') or {}
    items = [_item('voice', 0, min(25.0, total), total,
                   'Is this the narrator and the tone you want for this film? Does the first line make you want the next?',
                   'the opening, as it plays')]

    def line_window(lid, lead=6.0, tail=3.0):
        m = marks.get(lid)
        return (float(m['start']) - lead, float(m.get('silence_end') or m['end']) + tail) if m else None
    for lid, beat in list((key_lines or {}).items())[:3]:
        w = line_window(lid)
        if w:
            items.append(_item('key moment', w[0], w[1], total,
                               'Does this moment land: the way the line is said, the pause after it, what plays under it?',
                               f'the last line of key moment {beat}', hear=str(texts.get(lid, ''))[:110]))
    for n in (facts.get('names') or [])[:limit_names]:
        m = marks.get(n['line'])
        if m:
            seen = f' (recognised in {n.get("recognised") or 0} of its {n["uses"]} uses)' if (n.get('uses') or 0) > 1 else ''
            heard = f'heard "{n["nearest_heard"]}"' if n.get('nearest_heard') else 'heard nothing near it'
            items.append(_item('name', float(m['start']) - 1, min(float(m['end']) + 1, float(m['start']) + 14), total,
                               f'Is "{n["term"]}" said the way you want?',
                               f'planned as "{n.get("say") or n["term"]}"; the transcript {heard}{seen}',
                               hear=str(texts.get(n['line'], ''))[:110]))
    placed = [p for p in facts.get('placements') or [] if not p.get('unreadable')]
    in_file = 'speech_db' in (facts.get('export') or {})          # a finished file was measured too
    music = [p for p in placed if p.get('kind') == 'music']
    quiet = max(music, key=level_under_voice) if music else None
    if quiet:
        c = quiet.get('longest_clear_s') or [quiet['start_s'], min(quiet['end_s'], quiet['start_s'] + 10)]
        items.append(_item('music', c[0] - 4, c[1] + 4, total,
                           'Can you hear the music here? Is it as present as you want it?',
                           f'"{short_name(quiet["file"])}": {under_voice_words(quiet, in_file)}; '
                           f'{quiet["in_the_clear_s"]:g} s of it with no voice over it (the quietest music in the film)'))
    over = [p for p in placed if p.get('kind') in ('music', 'ambience')
            and (p.get('voice_over_it_share') or 0) >= WORDS_OVER_IT]
    loud = min(over, key=level_under_voice) if over else None
    # the sound of any kind that comes closest to the words as a listener's meter reads both: where a sharp sound's
    # loud moment meets a word (2026-11-30: a fork in soil, 5 dB "under the voice" by its level, rose 3 LU over it)
    near = [p for p in placed if ((p.get('heard') or {}).get('words') or {}).get('closest_db') is not None]
    closest = min(near, key=lambda p: p['heard']['words']['closest_db']) if near else None
    close_words = ''
    if closest:
        w = closest['heard']['words']
        close_words = (f'at its closest {abs(w["closest_db"]):g} LU {"under" if w["closest_db"] >= 0 else "over"} the '
                       f'voice there, as a loudness meter reads both, on the words at {mmss(w["closest_at_s"])} (the '
                       'closest any sound comes to the words in the film)')
    loud_listed = bool(loud and loud is not quiet
                       and (not quiet or level_under_voice(quiet) - level_under_voice(loud) >= 3))
    if loud_listed:
        mid = (loud['start_s'] + loud['end_s']) / 2
        items.append(_item(str(loud.get('kind')), max(loud['start_s'] - 2, mid - 7), min(loud['end_s'] + 2, mid + 7), total,
                           f'Does the {loud.get("kind")} get in the way of the words here?',
                           f'"{short_name(loud["file"])}": {under_voice_words(loud, in_file)} '
                           '(the least quiet sound under the voice in the film)'
                           + (f'; {close_words}' if closest is loud else '')))
    if closest and not (closest is loud and loud_listed):
        t = closest['heard']['words']['closest_at_s']
        kind = 'sound effect' if closest.get('kind') == 'sfx' else str(closest.get('kind'))
        items.append(_item(kind, t - 5, t + 3, total, 'Does this sound get in the way of the words here?',
                           f'"{short_name(closest["file"])}": {close_words}'))
    # the hit of any sound that comes closest to the voice's own hits, a planned lift aside (2026-12-01: a fork's thud
    # came 1.6 dB under the narrator's hits in a pause where its plan held it 6 under, on its 400 ms reading alone)
    best = None
    for p in placed:
        for where, v in ((p.get('heard') or {}).get('hits') or {}).items():
            if any(float(w[0]) <= v['at_s'] <= float(w[1]) for w in p.get('planned_lifts') or []):
                continue
            if best is None or v['closest_db'] < best[0]:
                best = (v['closest_db'], where, v['at_s'], p)
    if best:
        d, where, t, hp = best
        said = (f'its loudest 50 ms comes {abs(d):g} dB {"under" if d >= 0 else "over"} the voice\'s own hits '
                f'{"under the words" if where == "words" else "in the pause"} at {mmss(t)} (the closest any sound\'s '
                'hit comes to the voice in the film, planned lifts aside)')
        same = next((i for i in items if i['from_s'] <= t <= i['to_s']
                     and f'"{short_name(hp["file"])}"' in str(i.get('measured'))), None)
        if same:
            same['measured'] += f'; {said}'
        else:
            kind = 'sound effect' if hp.get('kind') == 'sfx' else str(hp.get('kind'))
            items.append(_item(kind, t - 5, t + 3, total, 'Does this hit stand out against the narrator here?',
                               f'"{short_name(hp["file"])}": {said}'))
    # the sound that sits closest to the voice where the words are carried (1-4 and 4-8 kHz): a wind at the music's
    # loudness covered the words and the music did not (2026-12-01, the owner)
    banded = [p for p in placed if ((p.get('heard') or {}).get('bands') or {}).get('closest_db') is not None]
    bnear = min(banded, key=lambda p: p['heard']['bands']['closest_db']) if banded else None
    if bnear:
        bx = bnear['heard']['bands']
        said = (f'on a typical moment under the words it sits {abs(bx["closest_db"]):g} dB '
                f'{"under" if bx["closest_db"] >= 0 else "over"} the voice where the voice carries {bx["closest_band"]} '
                '(the closest any sound sits to the voice in the bands that carry the words)')
        a0 = float(bnear['start_s'])
        same = next((i for i in items if i['from_s'] <= a0 + 7 and i['to_s'] >= a0
                     and f'"{short_name(bnear["file"])}"' in str(i.get('measured'))), None)
        if same:
            same['measured'] += f'; {said}'
        else:
            kind = 'sound effect' if bnear.get('kind') == 'sfx' else str(bnear.get('kind'))
            items.append(_item(kind, a0 - 2, min(float(bnear['end_s']), a0 + 14), total,
                               'Can you follow the words over this sound here without straining?',
                               f'"{short_name(bnear["file"])}": {said}'))
    for p in [p for p in placed if is_cut_off(p)][:3]:
        items.append(_item('sound stop', p['end_s'] - 5, p['end_s'] + 3, total,
                           f'Do you hear a sound cut off at {mmss(p["end_s"])}?',
                           f'"{short_name(p["file"])}" stops {p["stops_early_s"]:g} s before its file ends, still '
                           'sounding, between two lines'))
    turns = (facts.get('turns') or {}).get('turns') or []
    usual = (facts.get('turns') or {}).get('ordinary_gap_s')
    tight = sorted((t for t in turns if t.get('why') == 'chapter' and usual and t['gap_s'] <= usual * 1.3),
                   key=lambda t: t['gap_s'])[:2]
    for t in tight:
        items.append(_item('turn', t['at_s'] - 8, t['at_s'] + t['gap_s'] + 6, total,
                           'A new part begins here. Does the turn have room, or does the film run straight on?',
                           f'{t["gap_s"]:g} s of air before {t["next"]} ({t["beat"]}); between ordinary lines it is {usual:g} s'))
    for h in sorted(facts.get('holds_not_listened') or [], key=lambda h: -float(h.get('total_s') or 0))[:3]:
        items.append(_item('silence', h['from_s'] - 8, h['to_s'] + 4, total,
                           'Does this silence work, or does it stall?',
                           f'{h.get("total_s")} s held after {h["line"]}; nobody is on record as having listened to it'))
    # the longest stretch with no music, with the cue script's reason (Sound.bare) or none: music carries most of a
    # film (manual 05), and a long stretch without it can read as an ending (2026-11-28: a reader heard a false ending
    # in one) or can be the strongest choice; only a person hears which
    mus = (facts.get('beds') or {}).get('music') or {}
    gaps = mus.get('none_for_long') or [] if mus.get('plays') else []
    if gaps:
        a, b = max(gaps, key=lambda g: g[1] - g[0])
        why = bare_reasons(a, b, facts.get('bare'))
        items.append(_item('no music', a - 4, min(b, a + 40), total,
                           'No music here. Does the passage hold without it, or does it feel unfinished, or like an '
                           'ending?', f'{b - a:.0f} s with no music (the longest stretch without it); '
                           + (f'left without on purpose: {why[0]}' if why else 'no reason on record for leaving it '
                              'without')))
    # the longest stretch of a piece heard a second time: a theme that returns can mean something, the same seconds
    # again can sound like a loop (the score map's heard_twice)
    tw = max(facts.get('heard_twice') or [], key=lambda x: x['same_seconds_of_the_piece'], default=None)
    if tw and tw['same_seconds_of_the_piece'] >= REPEAT_LISTEN_S and len(tw.get('heard_at_s') or []) == 2:
        t0, t1 = sorted(tw['heard_at_s'])
        items.append(_item('music heard again', t1 - 2, t1 + min(20.0, tw['same_seconds_of_the_piece']), total,
                           'This music was heard before. Does it come back as a return that means something, or does '
                           'it sound repeated?', f'the same {tw["same_seconds_of_the_piece"]:g} s of the piece first '
                           f'heard at {mmss(t0)}'))
    fast = ((facts.get('pace') or {}).get('fastest') or [None])[0]
    if fast and fast['against_median_pct'] >= 25:
        items.append(_item('pace', fast['at_s'] - 2, fast['end_s'] + 2, total, 'Is this line rushed?',
                           f'{fast["line"]}: {fast["against_median_pct"]} % faster than the film\'s median line',
                           hear=str(texts.get(fast['line'], ''))[:110]))
    if total > 60:
        on = sorted({str(p.get('kind')) for p in placed if p.get('ends_with_the_film') and p.get('cut_while_sounding')})
        items.append(_item('ending', total - 25, total, total,
                           'Does the ending land, and does the sound close cleanly?',
                           'the last 25 seconds' + (f'; {" and ".join(on)} still sounding at the film\'s last frame, '
                                                    'with no fade of its own' if on else '')))
    items.sort(key=lambda i: i['from_s'])
    for k, it in enumerate(items, 1):
        it['id'] = f'H{k}'
    return items


def sheet_markdown(items, title, file_name, facts):
    """The listening sheet as a page a person can follow with the film open."""
    secs = sum(i['to_s'] - i['from_s'] for i in items)
    beds = facts.get('beds') or {}
    music, amb = beds.get('music') or {}, beds.get('ambience') or {}
    pct = lambda d: int(round(100 * (d.get('share_of_runtime') or 0)))
    rows = [f'# Listening sheet: {title}', '',
            f'File: `{file_name}`. {len(items)} passages, about {int(round(secs / 60)) or 1} min of listening.',
            '', 'No check in this system can hear. Everything else was measured; these are the places where only your '
            'ears can decide. Use headphones first; play the music passages once more on a phone speaker.',
            'For each one, answer in a few words. "Fine" is an answer. Then tell the director, who records it '
            '(`human-review --answers`).', '',
            '| # | When | What | Listen for | Measured | Your answer |', '|---|---|---|---|---|---|']
    for i in items:
        hear = f' "{i["hear"]}"' if i.get('hear') else ''
        rows.append(f'| {i["id"]} | {i["where"]} | {i["kind"]}{hear} | {i["question"]} | {i["measured"]} |  |'
                    .replace('\n', ' '))
    rows += ['', '## What was measured, for reference', '',
             f'- The voice speaks at about {facts.get("speech_db")} dB (file level); ordinary gap between lines '
             f'{(facts.get("turns") or {}).get("ordinary_gap_s")} s.',
             f'- Music plays for {pct(music)} % of the film.'
             + (' Long stretches with none: ' + ', '.join(
                 f'{mmss(a)}-{mmss(b)}' + (f' (left without on purpose: {"; ".join(bare_reasons(a, b, facts.get("bare")))})'
                                           if bare_reasons(a, b, facts.get('bare')) else '')
                 for a, b in music.get('none_for_long') or []) + '.'
                if music.get('plays') and music.get('none_for_long') else ''),
             *([f'- Ambience (background sound that is not music) plays for {pct(amb)} % of the film.']
               if amb.get('plays') else []),
             '- These figures say where sound is and how loud. They do not say how it sounds.', '']
    return '\n'.join(rows)
