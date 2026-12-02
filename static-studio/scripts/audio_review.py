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
             + (' Long stretches with none: ' + ', '.join(f'{mmss(a)}-{mmss(b)}' for a, b in music.get('none_for_long') or [])
                + '.' if music.get('plays') and music.get('none_for_long') else ''),
             *([f'- Ambience (background sound that is not music) plays for {pct(amb)} % of the film.']
               if amb.get('plays') else []),
             '- These figures say where sound is and how loud. They do not say how it sounds.', '']
    return '\n'.join(rows)
