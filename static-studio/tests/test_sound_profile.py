"""sound-profile (2026-12-09): the references' loudness and mastering, the voice alone, and the music under and between
the words, from Demucs stems. No GPU and no model here: the measuring is tested on planted sound (sound_tools), the
meters on generated tones, and the command end to end with a stand-in worker that writes known stems."""
from __future__ import annotations
import json
import math
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
import soundfile as sf

HERE = Path(__file__).resolve().parent
SCRIPTS = HERE.parent / 'scripts'
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(HERE))
import sound_tools as stl                                            # noqa: E402
import static_core as sc                                             # noqa: E402

SR = 44100
DUR = 40.0
VOICE_A = 0.2                                     # the voice: a 220 Hz tone at this amplitude while a word is said


def words_in(t0, t1):
    out, t = [], t0
    while t + 0.4 <= t1 + 1e-9:
        out.append({'start_s': round(t, 3), 'end_s': round(t + 0.4, 3), 'text': f'w{len(out)}'})
        t += 0.5
    return out


# speech 0-10 s, music alone 10-15 s (10 dB under the voice), speech with no music 15-25 s, silence 25-28 s
# (a room floor 50 dB under the voice in the vocals stem), speech 28-40 s; a bed 25 dB under the voice under the
# first and last speech
WORDS = words_in(0, 10) + words_in(15, 25) + words_in(28, 40)


def planted():
    n = int(SR * DUR)
    t = np.arange(n) / SR
    voc = np.zeros(n)
    for w in WORDS:
        a, b = int(w['start_s'] * SR), int(w['end_s'] * SR)
        voc[a:b] = VOICE_A * np.sin(2 * np.pi * 220 * t[a:b])
    rng = np.random.default_rng(7)
    a, b = int(24.9 * SR), int(28.0 * SR)
    voc[a:b] = rng.standard_normal(b - a) * (VOICE_A / math.sqrt(2)) * 10 ** (-50 / 20)
    amp = np.zeros(n)
    amp[(t < 10) | (t >= 28)] = VOICE_A * 10 ** (-25 / 20)
    amp[(t >= 10) & (t < 15)] = VOICE_A * 10 ** (-10 / 20)
    mus = amp * np.sin(2 * np.pi * 440 * t)
    return voc, mus


def write(path, mono):
    sf.write(str(path), np.stack([mono, mono], axis=1).astype(np.float32), SR, subtype='FLOAT')
    return path


EBU = {'source': {'integrated_lufs': -16.0, 'loudness_range_lu': 6.0, 'true_peak_dbtp': -1.2},
       'mix': {'integrated_lufs': -16.1, 'loudness_range_lu': 6.1, 'true_peak_dbtp': -1.3,
               'short_term': [(round(x * 0.1, 1), -15.0 if x * 0.1 < 20 else -19.0) for x in range(400)]},
       'recombined': {'integrated_lufs': -16.4, 'loudness_range_lu': 6.0, 'true_peak_dbtp': -1.4},
       'vocals': {'integrated_lufs': -17.0, 'loudness_range_lu': 3.0, 'true_peak_dbtp': -9.0,
                  'short_term': [(round(x * 0.1, 1), -17.0) for x in range(400)]},
       'music': {'integrated_lufs': -38.0, 'loudness_range_lu': 9.0}, 'drums': {'integrated_lufs': float('-inf')},
       'bass': {'integrated_lufs': float('-inf')}, 'other': {'integrated_lufs': -38.0}}


class PlantedSoundTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        d = Path(cls.tmp.name)
        voc, mus = planted()
        zero = np.zeros_like(voc)
        files = {'vocals': voc, 'music': mus, 'other': mus, 'drums': zero, 'bass': zero}
        cls.scans = {k: stl.scan(write(d / f'{k}.wav', v), bands=stl.VOICE_BANDS if k == 'vocals' else None)
                     for k, v in files.items()}
        cls.mix = stl.scan(write(d / 'mix.wav', voc + mus), bands=stl.MIX_BANDS)
        cls.res = stl.measure(cls.mix, cls.scans, WORDS, DUR, ebu=EBU, fmt={'codec': 'aac'},
                              checks={'av_gap_level_rel_speech_db': {'median': -30.0}, 'residual_rel_mix_db': -60.0})

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_the_whole_videos_loudness_is_the_source_meters_and_the_others_stand_beside_it(self):
        loud = self.res['mastering']['loudness']
        self.assertEqual(loud['integrated_lufs'], -16.0)
        self.assertEqual(loud['true_peak_dbtp'], -1.2)
        self.assertIn('loudness_stats', loud['from'])
        self.assertEqual(loud['by_meter']['stems_added_back']['integrated_lufs'], -16.4)
        self.assertEqual(loud['difference_lu'], {'extracted_mix_minus_source': -0.1,
                                                 'stems_added_back_minus_source': -0.4})
        self.assertEqual(self.res['mastering']['dynamics']['peak_to_loudness_db'], 14.8)
        self.assertEqual(self.res['cross_checks']['loudness_difference_lu']['stems_added_back_minus_source'], -0.4)
        self.assertEqual(self.res['cross_checks']['separation_residual_rel_mix_db'], -60.0)
        self.assertEqual(self.res['summary']['integrated_lufs'], -16.0)

    def test_without_the_source_meter_the_extracted_mix_is_read_and_says_so(self):
        ebu = {k: v for k, v in EBU.items() if k != 'source'}
        r = stl.measure(self.mix, self.scans, WORDS, DUR, ebu=ebu)
        self.assertEqual(r['mastering']['loudness']['integrated_lufs'], -16.1)
        self.assertIn('extracted mix', r['mastering']['loudness']['from'])
        self.assertIsNone(r['mastering']['loudness']['difference_lu']['stems_added_back_minus_source'])

    def test_short_term_loudness_over_time(self):
        st = self.res['mastering']['short_term_lufs']
        self.assertEqual(st['opening_minute'], -19.0)              # 3-40 s: 17 s at -15, 20 s at -19
        self.assertEqual(st['by_third'][0], -15.0)
        self.assertEqual(st['by_third'][2], -19.0)
        self.assertIsNone(st['opening_minus_rest_lu'])             # nothing after the first minute here
        self.assertEqual(self.res['windows'][0]['mix_short_term_lufs'], -15.0)

    def test_music_level_under_the_voice_and_the_ladder(self):
        self.assertEqual(self.res['stems_loudness']['music_lu_under_voice'], 21.0)
        self.assertIsNone(self.res['stems_loudness']['drums_lu_under_voice'])      # -inf: no drums at all
        lad = self.res['ladder']['music']['all']
        self.assertAlmostEqual(lad['20'], 5 / 40, delta=0.01)
        self.assertAlmostEqual(lad['30'], 27 / 40, delta=0.01)
        self.assertAlmostEqual(lad['40'], 27 / 40, delta=0.01)
        self.assertEqual(self.res['ladder']['drums']['all']['40'], 0.0)
        w0 = self.res['windows'][0]
        self.assertAlmostEqual(w0['music_under_speech_rel_db'], -25.0, delta=0.3)
        self.assertAlmostEqual(w0['music_in_gaps_rel_db'], -10.0, delta=0.3)
        self.assertAlmostEqual(w0['voice_to_music_db'], 25.0, delta=0.3)

    def test_music_with_no_words(self):
        ma = self.res['music_alone']
        self.assertEqual(ma['count'], 1)
        s = ma['stretches'][0]
        self.assertAlmostEqual(s['start_s'], 10.05, delta=0.06)
        self.assertAlmostEqual(s['dur_s'], 4.8, delta=0.15)
        self.assertAlmostEqual(s['music_rel_db'], -10.0, delta=0.3)
        self.assertAlmostEqual(ma['in_opening_minute_s'], 4.8, delta=0.15)

    def test_music_moves(self):
        mv = self.res['moves']
        self.assertEqual([m['at_s'] for m in mv['list']], [10.0, 15.0, 30.0])
        self.assertAlmostEqual(mv['list'][0]['change_db'], 15.0, delta=0.3)
        self.assertTrue(mv['list'][0]['words'].startswith('w'))

    def test_silences_and_what_sounds_in_the_pauses(self):
        si = self.res['silences']
        self.assertEqual(si['silent_stretches'], 1)
        self.assertAlmostEqual(si['silent_total_s'], 3.1, delta=0.15)
        self.assertEqual(si['pauses']['silent']['count'], 1)
        self.assertEqual(si['pauses']['music_under']['count'], 1)
        self.assertEqual(si['pauses']['other_sound']['count'], 0)
        quiet = next(p for p in si['longest_pauses'] if p['class'] == 'silent')
        self.assertAlmostEqual(quiet['vocals_rel_db'], -50.0, delta=1.0)        # the planted room floor

    def test_the_narrations_own_mastering(self):
        nar = self.res['narration']
        self.assertEqual(nar['loudness']['integrated_lufs'], -17.0)
        self.assertEqual(nar['loudness']['short_term_while_speaking']['median'], -17.0)
        self.assertEqual(nar['compression']['word_level_rel_median_word_db']['p90_minus_p10_db'], 0.0)
        self.assertEqual(nar['compression']['word_level_rel_median_word_db']['p10'], 0.0)
        self.assertGreaterEqual(nar['compression']['crest_while_speaking_db'], 3.0)
        tb = nar['tonal_balance_rel_db']
        self.assertGreater(tb['body'], -1.0)
        self.assertLess(tb['presence'], -20.0)
        self.assertLess(tb['sibilance'], -20.0)
        self.assertEqual(nar['level_by_third_rel_db'], [0.0, 0.0, 0.0])
        self.assertAlmostEqual(self.res['voice_median_dbfs'], 20 * math.log10(VOICE_A / math.sqrt(2)), delta=0.1)

    def test_the_mix_read_without_the_stems_stands_beside_them(self):
        cc = self.res['cross_checks']
        self.assertEqual(cc['level_in_pauses_rel_speech_db']['from_the_mix']['pauses'], 2)
        self.assertEqual(cc['level_in_pauses_rel_speech_db']['av_profile'], {'median': -30.0})
        self.assertAlmostEqual(cc['speaking_level_dbfs']['mix_while_speaking'],
                               cc['speaking_level_dbfs']['vocals_stem_while_speaking'], delta=0.5)

    def test_mix_tone_and_stereo(self):
        tb = self.res['mastering']['tonal_balance_rel_db']
        self.assertEqual(max(tb, key=tb.get), 'low')                # the 220 Hz voice carries most of the power
        self.assertEqual(self.res['mastering']['format']['stereo']['lr_correlation'], 1.0)
        self.assertEqual(self.res['mastering']['format']['codec'], 'aac')

    def test_the_models_own_sound_where_the_mix_is_silent_is_not_read_as_music(self):
        # 2026-12-09: Demucs wrote noise into the music stem at about 33 dB under the voice through 3 s of digital
        # silence; read as it stood, that was music playing alone and no silent pause anywhere
        voc, mus = planted()
        rng = np.random.default_rng(3)
        a, b = int(25.0 * SR), int(28.0 * SR)
        art = mus.copy()
        art[a:b] += rng.standard_normal(b - a) * (VOICE_A / math.sqrt(2)) * 10 ** (-33 / 20)
        with tempfile.TemporaryDirectory() as d:
            m = stl.scan(write(Path(d) / 'music.wav', art))
        scans = {**self.scans, 'music': m, 'other': m}
        r = stl.measure(self.mix, scans, WORDS, DUR, ebu=EBU)
        self.assertEqual(r['music_alone']['count'], 1)                       # 10-15 s only
        self.assertEqual(r['silences']['silent_stretches'], 1)
        self.assertEqual(r['silences']['pauses']['silent']['count'], 1)
        floor = r['narration']['pause_floor_rel_voice_db']['in_pauses_with_no_music']
        self.assertEqual(floor['pauses'], 1)
        self.assertAlmostEqual(floor['median'], -50.0, delta=1.0)              # the planted room

    def test_no_words_measures_nothing_relative_to_the_voice(self):
        r = stl.measure(self.mix, self.scans, [], DUR, ebu=EBU)
        self.assertIn('no Whisper words', r['note'])
        self.assertNotIn('ladder', r)
        self.assertEqual(r['mastering']['loudness']['integrated_lufs'], -16.0)


class ClippingTests(unittest.TestCase):
    def test_a_clipped_burst_is_counted(self):
        with tempfile.TemporaryDirectory() as d:
            t = np.arange(int(SR * 1.2)) / SR
            x = 0.3 * np.sin(2 * np.pi * 300 * t)
            burst = t >= 1.0
            x[burst] = np.sign(np.sin(2 * np.pi * 100 * t[burst]))
            s = stl.scan(write(Path(d) / 'c.wav', x))
            self.assertGreater(s['near_full_scale_samples'], 1000)
            self.assertGreaterEqual(s['clipped_runs'], 2)
            self.assertEqual(s['sample_peak_dbfs'], 0.0)


class MeterTests(unittest.TestCase):
    def test_both_meters_agree_and_stems_add_back_with_no_level_change(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / 'tone.wav'
            subprocess.run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', '-f', 'lavfi', '-i',
                            'sine=f=1000:d=8', '-af', 'volume=0.25', str(f)], check=True)
            a = sc.loudness_stats(f)
            b = sc.loudness_over_time(f)
            self.assertAlmostEqual(a['integrated_lufs'], b['integrated_lufs'], delta=0.1)
            self.assertAlmostEqual(a['true_peak_dbtp'], b['true_peak_dbtp'], delta=0.1)
            self.assertGreater(len(b['short_term']), 60)
            two = sc.loudness_over_time([f, f])                       # the same tone twice, added: +6 dB
            self.assertAlmostEqual(two['integrated_lufs'] - a['integrated_lufs'], 6.0, delta=0.2)


FAKE_WORKER = r'''
import json, sys
from pathlib import Path
import numpy as np, soundfile as sf
job = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
items = []
for it in job["items"]:
    x, sr = sf.read(it["wav_in"], dtype="float32", always_2d=True)
    od = Path(it["out_dir"]); od.mkdir(parents=True, exist_ok=True)
    stems = {"vocals": x * 0.8, "other": x * 0.2, "drums": x * 0, "bass": x * 0, "music": x * 0.2}
    files = {}
    for k, v in stems.items():
        files[k] = str(od / f"{k}.wav"); sf.write(files[k], v, sr, subtype="FLOAT")
    st = Path(it["wav_in"]).stat()
    rec = {"input": {"size": st.st_size, "mtime": round(st.st_mtime, 3)}, "model": "torchaudio HDEMUCS_HIGH_MUSDB_PLUS",
           "sources": ["drums", "bass", "other", "vocals"], "device": job.get("device"), "seconds": 0.1,
           "duration_s": round(len(x) / sr, 3), "files": files, "residual_rel_mix_db": None}
    items.append({**rec, "wav_in": it["wav_in"], "skipped": False})
print(json.dumps({"ok": True, "model": rec["model"], "device": job.get("device"), "items": items}))
'''


class CommandTests(unittest.TestCase):
    def test_sound_profile_end_to_end_with_a_stand_in_worker(self):
        with tempfile.TemporaryDirectory() as d:
            home = Path(d)
            refs = home / 'references'
            refs.mkdir()
            subprocess.run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', '-f', 'lavfi', '-i',
                            'color=c=blue:s=64x36:r=5', '-f', 'lavfi', '-i', 'sine=f=220:d=6', '-t', '6',
                            '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-shortest', str(refs / 'video_1.mp4')], check=True)
            from test_static_core import cli
            run = Path(cli('init', '--references', refs, '--workspace', home / 'runs', '--slug', 't')['run'])
            cli('scan', '--run', run)
            tj = {'segments': [{'words': words_in(0.5, 5.5)}]}
            (run / '10-media' / 'V001').mkdir(parents=True, exist_ok=True)
            (run / '10-media' / 'V001' / 'transcript.json').write_text(json.dumps(tj), encoding='utf-8')
            fake = home / 'fake_worker.py'
            fake.write_text(FAKE_WORKER, encoding='utf-8')
            launcher = home / 'fake_python.cmd'
            launcher.write_text(f'@echo off\r\n"{sys.executable}" "{fake}" %2\r\n', encoding='utf-8')
            old = os.environ.get('AWL_STEMS_PYTHON')
            os.environ['AWL_STEMS_PYTHON'] = str(launcher)
            try:
                out = cli('sound-profile', '--run', run, '--refs', 'all')
                again = cli('sound-profile', '--run', run, '--refs', 'all')
            finally:
                if old is None:
                    os.environ.pop('AWL_STEMS_PYTHON', None)
                else:
                    os.environ['AWL_STEMS_PYTHON'] = old
            self.assertTrue(out['ok'])
            f = run / '20-analysis' / 'sound' / 'V001.json'
            doc = json.loads(f.read_text(encoding='utf-8'))
            for k in ('mastering', 'narration', 'stems_loudness', 'windows', 'ladder', 'music_alone', 'moves',
                      'silences', 'cross_checks', 'method', 'limits', 'signature', 'summary'):
                self.assertIn(k, doc)
            loud = doc['mastering']['loudness']
            self.assertIsNotNone(loud['by_meter']['source_file']['integrated_lufs'])
            self.assertAlmostEqual(loud['difference_lu']['stems_added_back_minus_source'], 0.0, delta=0.5)
            self.assertAlmostEqual(doc['stems_loudness']['music_lu_under_voice'], 12.0, delta=0.3)   # 0.8 vs 0.2
            self.assertEqual(doc['mastering']['format']['codec'], 'aac')
            self.assertTrue(again['profiles']['V001']['cached'])
            self.assertFalse((run / '10-media' / 'V001' / 'stems').exists())          # stems not kept unless asked
            st = json.loads((run / 'state.json').read_text(encoding='utf-8'))
            inv = sc.cards_inventory(run)
            row = sc.ref_evidence_row(run, st, 'V001', inv['V001'], {}, {}, {})
            self.assertEqual(row['sound']['music_lu_under_voice'], doc['summary']['music_lu_under_voice'])
            md = sc.evidence_markdown([row], {})
            self.assertIn('**Sound:**', md)
            self.assertIn('LU under the voice', md)


if __name__ == '__main__':
    unittest.main()
