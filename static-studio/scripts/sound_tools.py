#!/usr/bin/env python3
"""sound_tools.py - the sound of a reference, measured from its mix and from its Demucs stems (static_core sound-profile).

Gather only. Every value here is a measurement with its method named; nothing is scored, ranked, called good or bad, or
decided. The agents read the numbers beside the watch sheets and the words, and judge what they mean.

What it measures (the owner, 2026-12-09: "how much music and instrumentals our references use ... other patterns ... sound
levels and mastering", and "the whole video and the narration mastering too"):
  mastering  the whole video as published: EBU R128 loudness (integrated, range, true peak) read on the source file by the
             studio's own meter (loudness_stats), never through the stems, with the same meter on the extracted mix and
             on the stems added back beside it (cross_checks), the 3 s short-term loudness
             over time (spread, by window, the opening minute beside the rest, by third), dynamics (peak to loudness,
             crest factor, samples near full scale, clipped runs), tonal balance in five bands, stereo width
  narration  the voice alone (the vocals stem): its loudness, how even it is held (crest factor, the spread of word
             levels), its tonal balance (rumble, body, presence, sibilance), the floor in its pauses (the room), its
             level across the video, and the voice against the music
  music      the drums, bass and other stems summed: how loud under the voice, how much of the runtime it is there (a
             ladder of levels, not one threshold), stretches where it plays with no words, where it moves, and which
             pauses are silent, carry music, or carry other sound

How: scan() reads one WAV in 30 s blocks (never whole in memory) into a 50 ms level envelope (RMS of the mono downmix,
dB full scale), its peaks, near-full-scale samples, a power spectrum and the mid/side balance. measure() lines the
envelopes up with Whisper's word times. Levels "rel voice" are relative to the voice's median 50 ms level while it speaks
(the vocals stem inside the words), so a bed "-25" sits 25 dB under the voice.

Not measured: what the music is, its genre or mood, whether a sound is an effect or a note, anything about the picture.
The stems come from a model and carry its errors (LIMITS, written into every file).
"""
import math

import numpy as np

METHOD_VERSION = 'sound-profile-2'
HOP_S = 0.05                 # one envelope value per 50 ms
BLOCK_S = 30.0               # a WAV is read 30 s at a time
NFFT = 8192                  # the spectrum: Hann-windowed frames of 8192 samples, no overlap, averaged
WINDOW_S = 15.0              # the same windows as av-profile
MOVE_WINDOW_S = 5.0          # music moves: the median level of consecutive 5 s windows ...
MOVE_DB = 6.0                # ... changing by 6 dB or more ...
MOVE_FLOOR_DB = -35.0        # ... with one side at or above this (rel voice), so the voice's leak alone is no move
LADDER_DB = (20, 30, 40)     # the share of the runtime where a stem sits no more than N dB under the voice
ALONE_LEVEL_DB = -35.0       # music with no words: the music at or above this (rel voice) ...
ALONE_MIN_S = 2.0            # ... for 2 s or more (runs closer than 0.3 s joined)
ALONE_JOIN_S = 0.3
SILENT_DB = -45.0            # silent: voice and music both at or below this (rel voice) ...
SILENCE_MIN_S = 0.5          # ... for 0.5 s or more
WORD_PAD_S = 0.15            # a word's frames: its Whisper span widened by this on each side
GAP_MIN_S, GAP_TRIM_S = 0.4, 0.1   # a pause between words: 0.4 s or more, measured inside, 0.1 s from each word
PAUSE_CLASS_MIN_S = 0.5      # the pauses sorted into silent / music under / other sound
NEAR_FULL_SCALE = 0.98       # a sample at or above this (absolute) counts as near full scale
CLIP_RUN = 3                 # three or more consecutive near-full-scale samples in one channel: a clipped run
FLOOR_DB = -120.0
# A stem's 50 ms level is capped at the mix's plus this. Measured 2026-12-09 (a real narration and two real music
# tracks mixed at 10 to 30 LU apart): the true separate tracks rose above the mix in 0.1% of frames or fewer, by 3.9 dB
# at most; Demucs's music stem rose above it in up to 17% of the frames, by up to 40 dB, and wrote -55 to -80 dBFS
# of its own sound into 3 s of digital silence, which read as music playing alone and hid every silent pause.
STEM_OVER_MIX_DB = 3.0
MIX_BANDS = (('sub', 20, 60), ('low', 60, 250), ('low_mid', 250, 2000), ('presence', 2000, 5000),
             ('air', 5000, 12000))
VOICE_BANDS = (('rumble', 20, 120), ('body', 120, 500), ('presence', 2000, 5000), ('sibilance', 5000, 9000))
STEMS = ('vocals', 'music', 'drums', 'bass', 'other')
MAX_MOVES = 300

LIMITS = [
    'The stems are a model\'s separation (torchaudio Hybrid Demucs, HDEMUCS_HIGH_MUSDB_PLUS), not the original tracks. '
    'Measured on this PC with two voices (2026-12-04, 2026-12-09): 33 to 41 dB under the voice leaks into the music '
    'stems, so music "under speech" reads no lower than about 30 to 40 dB under the voice even where there is none.',
    'Checked against the truth on a finished film of this pipeline (2026-12-09: its mastered export beside its voice, '
    'music and effects rebuilt from the project\'s own files): every one of its six music pieces read 0.9 to 2.3 LU '
    'further under the voice than it plays, the whole film\'s music 2.2; the music in the pauses 1.4 dB off; the '
    'silent pauses and the pauses with music under them counted as they are; the voice\'s loudness, range, tone and '
    'evenness within 0.1, its crest 1.7 dB low; the moves undercounted (12 where about 20), and the share within 20 '
    'dB of the voice halved (0.14 where 0.27) because the music sat near 20 under. A test mix (a real narration and '
    'two real tracks, one pulsing and one held, mixed 10 to 30 LU apart): music_lu_under_voice within 1 LU (the '
    'pulse) and 2 LU (the held chord, again further under) from 10 to 25 LU under, and 1 to 1.5 LU too loud at 30; the music in the pauses within 2.5 dB down to 25 dB under the voice '
    'and 3 at 30; the music under the words, by 15 s windows, within about 3 dB (a bed under talk read 4 to 9 dB low '
    'in the test of 2026-12-04), and 4 dB too loud at 30 where the voice\'s leak adds; the ladder\'s shares within '
    'about 0.05 (0.1 at 30 dB under); music alone within 0.5 s from 10 to 20 LU under and about 2 s too long at 25 '
    'to 30; the silent pauses within one; the whole video\'s loudness and the voice\'s loudness, tone and evenness '
    'within 0.1. The dB readings are medians of 50 ms frames: a pulse reads about 6 dB further under the voice than '
    'its loudness says, a held chord about 1 dB.',
    'The model writes faint sound of its own where the mix is quiet or silent: each stem\'s 50 ms level is capped at '
    'the mix\'s plus 3 dB (STEM_OVER_MIX_DB), which the true tracks never pass. The voice\'s floor in its pauses '
    'holds some of the music: only pauses with no music read the room.',
    'Sung voices land in the vocals stem with the narrator; a stretch with no Whisper words and a loud vocals stem is '
    'singing, an untranscribed voice, or a voice clip.',
    'Sound effects, risers and impacts land in "other" or "drums": this tells instruments from the voice, not music '
    'from effects.',
    'The reference is a lossy download (AAC or Opus): its peaks and its near-full-scale count are the decoded file\'s, '
    'and its high band can be cut by the codec.',
    'YouTube plays a loud upload quieter (loudness normalisation): the file\'s loudness is what was uploaded, not what '
    'a viewer hears.',
]


def _db(power):
    return float(10.0 * math.log10(power)) if power > 1e-12 else FLOOR_DB


def _r(v, nd=1):
    return None if v is None else round(float(v), nd)


def _pct(vals, q):
    vals = np.asarray(vals, dtype=float)
    vals = vals[np.isfinite(vals)]
    return float(np.percentile(vals, q * 100)) if vals.size else None


def _med(vals):
    return _pct(vals, .5)


def _runs(mask):
    """(start, end) frame index pairs of the True runs of a boolean array, end exclusive."""
    m = np.asarray(mask, dtype=np.int8)
    if not m.size:
        return []
    d = np.diff(np.concatenate([[0], m, [0]]))
    return list(zip(np.flatnonzero(d == 1).tolist(), np.flatnonzero(d == -1).tolist()))


# ---------------------------------------------------------------- one WAV, streamed

def scan(path, hop_s=HOP_S, bands=None, block_s=BLOCK_S):
    """One WAV read block by block: its 50 ms level envelope (dBFS, mono downmix) and per-frame peak, its whole RMS and
    sample peak, samples near full scale and clipped runs, the mid/side balance, and (bands given) each band's share
    of the power, in dB relative to the whole 20 Hz-20 kHz."""
    import soundfile as sf
    info = sf.info(str(path))
    sr, ch = int(info.samplerate), int(info.channels)
    hop = max(1, int(round(sr * hop_s)))
    block = hop * max(1, int(round(block_s / hop_s)))
    env, envpk = [], []
    tot_sq, tot_n, peak = 0.0, 0, 0.0
    near, runs = 0, 0
    mid_sq = side_sq = ll = rr = lr = 0.0
    freqs = np.fft.rfftfreq(NFFT, 1.0 / sr)
    spec, win = np.zeros(freqs.size), np.hanning(NFFT)
    for x in sf.blocks(str(path), blocksize=block, dtype='float32', always_2d=True):
        if not len(x):
            continue
        a = np.abs(x)
        peak = max(peak, float(a.max()))
        nf = a >= NEAR_FULL_SCALE
        near += int(nf.sum())
        for c in range(ch):
            runs += sum(1 for s, e in _runs(nf[:, c]) if e - s >= CLIP_RUN)
        mono = x.mean(axis=1, dtype=np.float64)
        sq = mono * mono
        tot_sq += float(sq.sum())
        tot_n += sq.size
        nfull = sq.size // hop
        if nfull:
            env.extend(sq[:nfull * hop].reshape(nfull, hop).mean(axis=1).tolist())
            envpk.extend(np.abs(mono[:nfull * hop]).reshape(nfull, hop).max(axis=1).tolist())
        if sq.size > nfull * hop:                    # the file's last partial frame
            env.append(float(sq[nfull * hop:].mean()))
            envpk.append(float(np.abs(mono[nfull * hop:]).max()))
        if ch >= 2:
            L, R = x[:, 0].astype(np.float64), x[:, 1].astype(np.float64)
            mid_sq += float((((L + R) / 2) ** 2).sum())
            side_sq += float((((L - R) / 2) ** 2).sum())
            ll += float((L * L).sum())
            rr += float((R * R).sum())
            lr += float((L * R).sum())
        if bands:
            nfr = mono.size // NFFT
            if nfr:
                fr = mono[:nfr * NFFT].reshape(nfr, NFFT) * win
                spec += (np.abs(np.fft.rfft(fr, axis=1)) ** 2).sum(axis=0)
    env = np.array([_db(p) for p in env]) if env else np.zeros(0)
    envpk = np.array(envpk) if envpk else np.zeros(0)
    rms = _db(tot_sq / tot_n) if tot_n else FLOOR_DB
    out = {'sample_rate': sr, 'channels': ch, 'duration_s': round(tot_n / sr, 3) if sr else 0.0, 'hop_s': hop / sr,
           'env_db': env, 'env_peak': envpk,
           'rms_dbfs': _r(rms, 2), 'sample_peak_dbfs': _r(20 * math.log10(peak), 2) if peak > 0 else FLOOR_DB,
           'crest_db': _r(20 * math.log10(peak) - rms, 2) if peak > 0 and tot_n else None,
           'near_full_scale_samples': near, 'clipped_runs': runs,
           'clipped_runs_per_min': _r(runs / (tot_n / sr / 60), 2) if tot_n and sr else None}
    if ch >= 2:
        out['stereo'] = {'side_rel_mid_db': _r(_db(side_sq) - _db(mid_sq), 1) if mid_sq > 0 else None,
                         'lr_correlation': _r(lr / math.sqrt(ll * rr), 3) if ll > 0 and rr > 0 else None}
    if bands:
        whole = spec[(freqs >= 20) & (freqs <= min(20000, sr / 2))].sum()
        out['bands_rel_db'] = {name: (_r(_db(spec[(freqs >= lo) & (freqs < hi)].sum()) - _db(whole), 1)
                                      if whole > 0 else None) for name, lo, hi in bands}
    return out


# ---------------------------------------------------------------- the frames lined up with the words

def speech_mask(n, hop_s, words, pad=WORD_PAD_S):
    m = np.zeros(n, dtype=bool)
    for w in words or []:
        a = max(0, int(math.floor((float(w['start_s']) - pad) / hop_s)))
        b = min(n, int(math.ceil((float(w['end_s']) + pad) / hop_s)))
        if b > a:
            m[a:b] = True
    return m


def word_gaps(words, min_s=GAP_MIN_S):
    """(start, end) of the pauses between consecutive words, min_s or longer."""
    ws = sorted(words or [], key=lambda w: float(w['start_s']))
    return [(float(a['end_s']), float(b['start_s'])) for a, b in zip(ws, ws[1:])
            if float(b['start_s']) - float(a['end_s']) >= min_s]


def _words_near(words, t, half=2.5, most=14):
    said = [str(w.get('text') or '').strip() for w in words or []
            if float(w['end_s']) >= t - half and float(w['start_s']) <= t + half]
    s = ' '.join(x for x in said if x)
    return (' '.join(s.split()[:most]) + (' ...' if len(s.split()) > most else '')) or None


def _sl(t0, t1, hop_s, n):
    return slice(max(0, int(round(t0 / hop_s))), min(n, int(round(t1 / hop_s))))


def short_term_summary(series, duration_s, mask=None, hop_s=HOP_S):
    """EBU 3 s short-term loudness [(t, LUFS)] (from ffmpeg, every 0.1 s): its spread, its median by 15 s window,
    the opening minute beside the rest, and by third. Values from the first 3 s (the meter filling) and below -70 LUFS
    (the meter's floor, digital silence) are left out. mask: only where it is True at t (the voice while speaking)."""
    pts = [(t, s) for t, s in series or [] if t >= 3.0 and s is not None and s > -70]
    if mask is not None:
        pts = [(t, s) for t, s in pts if 0 <= int(t / hop_s) < len(mask) and mask[int(t / hop_s)]]
    if not pts:
        return None
    vals = [s for _, s in pts]
    dur = max(float(duration_s or 0), pts[-1][0])

    def med(t0, t1):
        return _r(_med([s for t, s in pts if t0 <= t < t1]))
    thirds = [med(dur * i / 3, dur * (i + 1) / 3 + (1e-6 if i == 2 else 0)) for i in range(3)]
    out = {'p10': _r(_pct(vals, .1)), 'median': _r(_med(vals)), 'p90': _r(_pct(vals, .9)),
           'p90_minus_p10_lu': _r(_pct(vals, .9) - _pct(vals, .1)), 'by_third': thirds}
    op, rest = med(0, 60), med(60, dur + 1)
    out.update({'opening_minute': op, 'after_the_opening_minute': rest,
                'opening_minus_rest_lu': _r(op - rest) if op is not None and rest is not None else None})
    return out


def measure(mix, stems, words, duration_s, ebu=None, fmt=None, checks=None):
    """Every measurement of one reference. mix: scan() of the extracted mix (bands=MIX_BANDS); stems: {'vocals',
    'music', 'drums', 'bass', 'other'} -> scan() (vocals with bands=VOICE_BANDS); words: Whisper words with start_s,
    end_s, text; ebu: name -> {'integrated_lufs', 'loudness_range_lu', 'true_peak_dbtp'[, 'short_term': [(t, S)]]}
    from ffmpeg's EBU R128 meter: 'source' (the source file, the studio's loudness_stats), 'mix' (the extracted mix,
    with its frame log), 'recombined' (the stems added back), and each stem; fmt: the source's format facts; checks:
    measurements made without the stems to stand beside theirs ('av_gap_level_rel_speech_db': av-profile's level in
    the gaps, 'residual_rel_mix_db': what the separation left out, from the worker). Returns the sound profile
    without its signature."""
    ebu = ebu or {}
    hop = float(mix['hop_s'])
    n = min([len(mix['env_db'])] + [len(stems[k]['env_db']) for k in STEMS if k in stems])
    # a part of the sound is never louder than the whole beyond what two parts cancelling allow: each stem's 50 ms
    # level is capped at the mix's plus STEM_OVER_MIX_DB, which removes what the model writes of its own where the
    # mix is quiet or silent (measured 2026-12-09, see STEM_OVER_MIX_DB)
    cap = mix['env_db'][:n] + STEM_OVER_MIX_DB
    env = {k: np.minimum(stems[k]['env_db'][:n], cap) for k in STEMS if k in stems}
    voc, mus = env['vocals'], env['music']
    sp = speech_mask(n, hop, words)
    vm = _med(voc[sp]) if sp.any() else None
    rel = {k: env[k] - vm for k in env} if vm is not None else {}
    dur = float(duration_s or n * hop)

    def lufs(name, key='integrated_lufs'):
        v = (ebu.get(name) or {}).get(key)
        return None if v is None or (isinstance(v, float) and math.isinf(v)) else v

    # ---- mastering: the whole video. Its loudness is read by the studio's own EBU R128 meter on the source file
    # (static_core.loudness_stats, the meter master-sound uses), never through the stems; the same meter on the
    # extracted mix (with its frame log) and on the stems added back together stand beside it, so a meter or a
    # separation that went wrong shows as a disagreement (the owner, 2026-12-09: "measured by both ... just in case
    # demucs cant do it correctly").
    me = ebu.get('mix') or {}
    src = 'source' if lufs('source') is not None else 'mix'
    tp, il = lufs(src, 'true_peak_dbtp'), lufs(src)

    def meter(name):
        return {'integrated_lufs': _r(lufs(name)), 'loudness_range_lu': _r(lufs(name, 'loudness_range_lu')),
                'true_peak_dbtp': _r(lufs(name, 'true_peak_dbtp'))}

    def minus(a, b):
        return _r(lufs(a) - lufs(b), 2) if lufs(a) is not None and lufs(b) is not None else None
    mastering = {
        'loudness': {'integrated_lufs': _r(il), 'loudness_range_lu': _r(lufs(src, 'loudness_range_lu')),
                     'true_peak_dbtp': _r(tp),
                     'from': ('the source file, by the studio\'s EBU R128 meter (loudness_stats)' if src == 'source'
                              else 'the extracted mix (the source file could not be read by the meter)'),
                     'by_meter': {'source_file': meter('source'), 'extracted_mix_frame_log': meter('mix'),
                                  'stems_added_back': meter('recombined')},
                     'difference_lu': {'extracted_mix_minus_source': minus('mix', 'source'),
                                       'stems_added_back_minus_source': minus('recombined', 'source')}},
        'short_term_lufs': short_term_summary(me.get('short_term'), dur),
        'dynamics': {'peak_to_loudness_db': _r(tp - il) if tp is not None and il is not None else None,
                     'crest_db': mix.get('crest_db'), 'rms_dbfs': mix.get('rms_dbfs'),
                     'sample_peak_dbfs': mix.get('sample_peak_dbfs'),
                     'near_full_scale_samples': mix.get('near_full_scale_samples'),
                     'clipped_runs': mix.get('clipped_runs'), 'clipped_runs_per_min': mix.get('clipped_runs_per_min')},
        'tonal_balance_rel_db': mix.get('bands_rel_db'),
        'format': {**(fmt or {}), 'measured_sample_rate': mix.get('sample_rate'),
                   'measured_channels': mix.get('channels'), **({'stereo': mix['stereo']} if mix.get('stereo') else {})},
    }

    # ---- stem loudness
    sl = {k: {'integrated_lufs': _r(lufs(k)), 'loudness_range_lu': _r(lufs(k, 'loudness_range_lu')),
              **({'true_peak_dbtp': _r(lufs(k, 'true_peak_dbtp'))} if k == 'vocals' else {})} for k in STEMS}
    vi = lufs('vocals')
    for k in ('music', 'drums', 'bass', 'other'):
        mi = lufs(k)
        sl[f'{k}_lu_under_voice'] = _r(vi - mi) if vi is not None and mi is not None else None

    # ---- windows (15 s)
    wins = []
    st_series = [(t, s) for t, s in me.get('short_term') or [] if t >= 3.0 and s is not None and s > -70]
    k = 0
    while k * WINDOW_S < dur - 1e-6:
        t0, t1 = k * WINDOW_S, min(dur, (k + 1) * WINDOW_S)
        s_ = _sl(t0, t1, hop, n)
        m = sp[s_]
        row = {'start_s': round(t0, 1), 'end_s': round(t1, 1), 'speech_share': _r(m.mean() if m.size else 0, 2),
               'mix_short_term_lufs': _r(_med([s for t, s in st_series if t0 <= t < t1]))}
        if rel:
            v_sp = _med(rel['vocals'][s_][m]) if m.any() else None
            mu_sp = _med(rel['music'][s_][m]) if m.any() else None
            row.update({'voice_rel_db': _r(v_sp), 'music_under_speech_rel_db': _r(mu_sp),
                        'music_in_gaps_rel_db': _r(_med(rel['music'][s_][~m])) if (~m).any() else None,
                        **{f'{x}_rel_db': _r(_med(rel[x][s_])) for x in ('drums', 'bass', 'other') if x in rel},
                        'voice_to_music_db': _r(v_sp - mu_sp) if v_sp is not None and mu_sp is not None else None})
        wins.append(row)
        k += 1

    # ---- the same things read without the stems, beside the stems' reading
    mx = mix['env_db'][:n]
    vm_mix = _med(mx[sp]) if sp.any() else None
    gap_mix, gap_mus = [], []
    for g0, g1 in word_gaps(words):
        s_ = _sl(g0 + GAP_TRIM_S, g1 - GAP_TRIM_S, hop, n)
        if s_.stop > s_.start:
            if vm_mix is not None:
                gap_mix.append(_med(mx[s_]) - vm_mix)
            if rel:
                gap_mus.append(_med(rel['music'][s_]))

    def spread(v):
        return {'p10': _r(_pct(v, .1)), 'median': _r(_med(v)), 'p90': _r(_pct(v, .9)), 'pauses': len(v)} if v else None
    checks = checks or {}
    cross = {
        'reads': 'the same quantity read two ways: from the mix alone (no model) and from the stems. Close readings '
                 'support each other; a wide difference says one of them is off here (the stems\' limits are below; '
                 'the mix alone cannot tell music from room tone or effects)',
        'level_in_pauses_rel_speech_db': {
            'from_the_mix': spread(gap_mix),
            'av_profile': checks.get('av_gap_level_rel_speech_db'),
            'music_stem_in_the_same_pauses_rel_voice': spread(gap_mus)},
        'speaking_level_dbfs': {'mix_while_speaking': _r(vm_mix), 'vocals_stem_while_speaking': _r(vm)},
        'separation_residual_rel_mix_db': checks.get('residual_rel_mix_db'),
        'loudness_difference_lu': mastering['loudness']['difference_lu']}

    res = {'duration_s': round(dur, 2), 'voice_median_dbfs': _r(vm), 'mastering': mastering, 'stems_loudness': sl,
           'windows': wins, 'cross_checks': cross}
    if not rel:
        res['note'] = 'no Whisper words: nothing is measured relative to the voice'
        res['summary'] = summary_of(res)
        return res

    # ---- the ladder
    def ladder(arr, mask):
        a = arr[mask] if mask is not None else arr
        return {str(d): (_r((a >= -d).mean(), 3) if a.size else None) for d in LADDER_DB}
    res['ladder'] = {
        'reads': 'share of the runtime (or of the speech or pause frames) where the stem\'s 50 ms level is no more '
                 'than N dB under the voice\'s median level while it speaks',
        'music': {'all': ladder(rel['music'], None), 'under_speech': ladder(rel['music'], sp),
                  'in_pauses': ladder(rel['music'], ~sp)},
        'drums': {'all': ladder(rel['drums'], None)} if 'drums' in rel else None}

    # ---- music with no words
    on = (~sp) & (rel['music'] >= ALONE_LEVEL_DB)
    rr = _runs(on)
    joined = []
    for a, b in rr:
        if joined and (a - joined[-1][1]) * hop < ALONE_JOIN_S:
            joined[-1][1] = b
        else:
            joined.append([a, b])
    alone = []
    for a, b in joined:
        if (b - a) * hop >= ALONE_MIN_S:
            alone.append({'start_s': round(a * hop, 2), 'end_s': round(b * hop, 2), 'dur_s': round((b - a) * hop, 2),
                          'music_rel_db': _r(_med(rel['music'][a:b])), 'vocals_rel_db': _r(_med(rel['vocals'][a:b])),
                          'drums_rel_db': _r(_med(rel['drums'][a:b])) if 'drums' in rel else None})
    tot = sum(x['dur_s'] for x in alone)
    res['music_alone'] = {'reads': f'stretches of {ALONE_MIN_S:g} s or more with no Whisper words where the music sits '
                                   f'at or above {ALONE_LEVEL_DB:g} dB rel voice (a loud vocals_rel_db there: singing or '
                                   'an untranscribed voice)',
                          'count': len(alone), 'total_s': round(tot, 1), 'share': _r(tot / dur, 3) if dur else None,
                          'in_opening_minute_s': round(sum(max(0.0, min(60.0, x['end_s']) - x['start_s'])
                                                           for x in alone if x['start_s'] < 60), 1),
                          'stretches': alone}

    # ---- music moves
    per = int(round(MOVE_WINDOW_S / hop))
    lv = [_med(rel['music'][i:i + per]) for i in range(0, n, per)]
    moves = []
    for i in range(1, len(lv)):
        a, b = lv[i - 1], lv[i]
        if a is None or b is None or abs(b - a) < MOVE_DB or max(a, b) < MOVE_FLOOR_DB:
            continue
        t = i * per * hop
        moves.append({'at_s': round(t, 1), 'from_db': _r(a), 'to_db': _r(b), 'change_db': _r(b - a),
                      'words': _words_near(words, t)})
    res['moves'] = {'reads': f'the music\'s median level (rel voice) in consecutive {MOVE_WINDOW_S:g} s windows '
                             f'changing by {MOVE_DB:g} dB or more, one side at or above {MOVE_FLOOR_DB:g} dB',
                    'count': len(moves), 'per_min': _r(len(moves) / (dur / 60), 2) if dur else None,
                    'list': moves[:MAX_MOVES], **({'list_cut_at': MAX_MOVES} if len(moves) > MAX_MOVES else {})}

    # ---- silences and pauses
    quiet = np.maximum(rel['vocals'], rel['music']) <= SILENT_DB
    sil = [(a, b) for a, b in _runs(quiet) if (b - a) * hop >= SILENCE_MIN_S]
    pauses = {'silent': [0, 0.0], 'music_under': [0, 0.0], 'other_sound': [0, 0.0]}
    longest = []
    for g0, g1 in word_gaps(words, PAUSE_CLASS_MIN_S):
        s_ = _sl(g0 + GAP_TRIM_S, g1 - GAP_TRIM_S, hop, n)
        if s_.stop <= s_.start:
            continue
        mu, vo = _med(rel['music'][s_]), _med(rel['vocals'][s_])
        cls = ('silent' if max(mu, vo) <= SILENT_DB else 'music_under' if mu >= ALONE_LEVEL_DB else 'other_sound')
        pauses[cls][0] += 1
        pauses[cls][1] += g1 - g0
        longest.append({'start_s': round(g0, 2), 'dur_s': round(g1 - g0, 2), 'class': cls,
                        'music_rel_db': _r(mu), 'vocals_rel_db': _r(vo)})
    longest.sort(key=lambda x: -x['dur_s'])
    res['silences'] = {
        'reads': f'silent: voice and music both at or below {SILENT_DB:g} dB rel voice for {SILENCE_MIN_S:g} s or '
                 f'more; pauses of {PAUSE_CLASS_MIN_S:g} s or more between words sorted by what sounds in them '
                 f'(music_under: music at or above {ALONE_LEVEL_DB:g} dB; other_sound: neither, e.g. room tone, an '
                 'effect, a breath)',
        'silent_stretches': len(sil), 'silent_total_s': round(sum((b - a) * hop for a, b in sil), 1),
        'silent_per_min': _r(len(sil) / (dur / 60), 2) if dur else None,
        'pauses': {k: {'count': v[0], 'total_s': round(v[1], 1)} for k, v in pauses.items()},
        'longest_pauses': longest[:20]}

    # ---- narration: the voice alone
    vs = stems['vocals']
    v_power = np.power(10.0, voc[sp] / 10.0)
    v_peak = float(vs['env_peak'][:n][sp].max()) if sp.any() else 0.0
    wl = []
    for w in words:
        s_ = _sl(float(w['start_s']), float(w['end_s']), hop, n)
        if s_.stop > s_.start:
            wl.append(_db(float(np.power(10.0, voc[s_] / 10.0).mean())))
    gaps, bare = [], []
    for g0, g1 in word_gaps(words):
        s_ = _sl(g0 + GAP_TRIM_S, g1 - GAP_TRIM_S, hop, n)
        if s_.stop > s_.start:
            gaps.append(_med(rel['vocals'][s_]))
            if _med(rel['music'][s_]) <= SILENT_DB:
                bare.append(gaps[-1])               # no music under this pause to leak into the vocals stem
    thirds = []
    for i in range(3):
        s_ = _sl(dur * i / 3, dur * (i + 1) / 3 + hop, hop, n)
        m = sp[s_]
        thirds.append(_r(_med(rel['vocals'][s_][m])) if m.any() else None)
    wv = [w['voice_rel_db'] for w in wins if w.get('voice_rel_db') is not None]
    vtm = [w['voice_to_music_db'] for w in wins if w.get('voice_to_music_db') is not None]
    res['narration'] = {
        'loudness': {'integrated_lufs': sl['vocals']['integrated_lufs'],
                     'loudness_range_lu': sl['vocals']['loudness_range_lu'],
                     'true_peak_dbtp': sl['vocals'].get('true_peak_dbtp'),
                     'short_term_while_speaking': short_term_summary((ebu.get('vocals') or {}).get('short_term'), dur,
                                                                     mask=sp, hop_s=hop)},
        'compression': {'crest_while_speaking_db': _r(20 * math.log10(v_peak) - _db(float(v_power.mean())), 1)
                        if v_peak > 0 and v_power.size else None,
                        'word_level_rel_median_word_db': {'p10': _r(_pct(wl, .1) - _med(wl)) if wl else None,
                                                          'p90': _r(_pct(wl, .9) - _med(wl)) if wl else None,
                                                          'p90_minus_p10_db': _r(_pct(wl, .9) - _pct(wl, .1))
                                                          if wl else None, 'words': len(wl)}},
        'tonal_balance_rel_db': vs.get('bands_rel_db'),
        'pause_floor_rel_voice_db': {'p10': _r(_pct(gaps, .1)), 'median': _r(_med(gaps)), 'p90': _r(_pct(gaps, .9)),
                                     'pauses': len(gaps),
                                     'in_pauses_with_no_music': {'median': _r(_med(bare)), 'pauses': len(bare)},
                                     'reads': 'all pauses include the music that leaked into the vocals stem (with '
                                              'music under them it read 45 to 53 dB under the voice where the room '
                                              'was 60 under, 2026-12-09); the pauses with no music read the room'},
        'level_across_windows_rel_db': {'p10': _r(_pct(wv, .1)), 'median': _r(_med(wv)), 'p90': _r(_pct(wv, .9))},
        'level_by_third_rel_db': thirds,
        'voice_to_music_across_windows_db': {'p10': _r(_pct(vtm, .1)), 'median': _r(_med(vtm)),
                                             'p90': _r(_pct(vtm, .9))},
        'reads': 'the vocals stem: its loudness, how evenly it is held (crest factor while speaking; the spread of '
                 'word levels), its tonal balance as heard in the result, the floor in its pauses (room tone and '
                 'breaths, or a gated booth, plus whatever music leaked into the stem), and its level over the video'}
    res['summary'] = summary_of(res)
    return res


def summary_of(res):
    """The few numbers a table row carries (niche-evidence); everything else stays in the file."""
    m, sl = res.get('mastering') or {}, res.get('stems_loudness') or {}
    lad = ((res.get('ladder') or {}).get('music') or {}).get('all') or {}
    sil = res.get('silences') or {}
    diff = (m.get('loudness') or {}).get('difference_lu') or {}
    return {'integrated_lufs': (m.get('loudness') or {}).get('integrated_lufs'),
            'stems_added_back_minus_source_lu': diff.get('stems_added_back_minus_source'),
            'true_peak_dbtp': (m.get('loudness') or {}).get('true_peak_dbtp'),
            'loudness_range_lu': (m.get('loudness') or {}).get('loudness_range_lu'),
            'narration_lufs': (sl.get('vocals') or {}).get('integrated_lufs'),
            'music_lu_under_voice': sl.get('music_lu_under_voice'),
            'music_within_30_db_share': lad.get('30'),
            'music_alone_s': (res.get('music_alone') or {}).get('total_s'),
            'music_moves_per_min': (res.get('moves') or {}).get('per_min'),
            'silent_pauses': ((sil.get('pauses') or {}).get('silent') or {}).get('count')}
