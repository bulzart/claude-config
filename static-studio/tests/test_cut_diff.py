"""cut-diff and the final read that stands for a later export (manual 06, "Know when to stop"). No paid API calls.

The owner, 2026-12-01: a correction is checked in the actual exported file, and nothing unrelated or unverified slips
through; a recorded fingerprint or a completed checklist never stands in for that check. cut_diff.py measures two
exports of one film on the narration's clock; review_state lets the last final read stand for the new one only when
every measured change is named by a correction and every correction is found in the file."""
from __future__ import annotations
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_static_core as base                                    # noqa: E402
from test_static_core import cli, save                             # noqa: E402

SCRIPTS = base.ROOT / 'scripts'
sys.path.insert(0, str(SCRIPTS))
import cut_diff as cd                                              # noqa: E402

SR = 48000


def load_core():
    spec = importlib.util.spec_from_file_location('static_studio_core_cut_diff', base.TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ----------------------------------------------------------------------------------------------- made-up films
def voice(seconds, seed=7, hold_at=None, hold_s=0.0, swap=None):
    """A narration of noise bursts in the speech band (seeded, so every stretch is found in one place only), with a
    silence of hold_s inserted at hold_at, or the bursts between swap=(t0, t1) drawn from another seed."""
    rng = np.random.default_rng(seed)
    other = np.random.default_rng(seed + 100)
    n = int(seconds * SR)
    out = np.zeros(n)
    t = 0.5
    while t < seconds - 0.6:
        on = rng.uniform(0.25, 0.5)
        src = other if swap and swap[0] <= t < swap[1] else rng
        burst = src.standard_normal(int(on * SR))
        spec = np.fft.rfft(burst)
        f = np.fft.rfftfreq(len(burst), 1.0 / SR)
        spec[(f < 300) | (f > 3000)] = 0
        burst = np.fft.irfft(spec, len(burst))
        burst *= 0.3 / (np.abs(burst).max() or 1.0) * np.hanning(len(burst)) ** 0.2
        a = int(t * SR)
        out[a:a + len(burst)] += burst[:max(0, n - a)]
        t += on + rng.uniform(0.12, 0.3)
    if hold_at is not None:
        a = int(hold_at * SR)
        out = np.concatenate([out[:a], np.zeros(int(hold_s * SR)), out[a:]])
    return out


def bed(n, quieter=None):
    """A steady low hum under the voice (110 and 220 Hz), lowered by quieter=(t0, t1, dB) over a stretch."""
    t = np.arange(n) / SR
    out = 0.05 * np.sin(2 * np.pi * 110 * t) + 0.02 * np.sin(2 * np.pi * 220 * t)
    if quieter:
        t0, t1, db = quieter
        out[(t >= t0) & (t < t1)] *= 10 ** (-db / 20)
    return out


def write_wav(path, x):
    import soundfile as sf
    sf.write(str(path), np.clip(x, -1, 1).astype(np.float32), SR)
    return path


def film(folder, name, audio, box=None):
    """An mp4 of a still picture (shapes on a gradient) with the given sound; box=(t0, t1) draws a white box at the
    top left for that stretch."""
    from PIL import Image, ImageDraw
    folder.mkdir(parents=True, exist_ok=True)
    still = folder / 'still.png'
    if not still.exists():
        im = Image.new('RGB', (320, 180))
        px = im.load()
        for y in range(180):
            for x in range(320):
                px[x, y] = (40 + x // 3, 60 + y // 2, 120)
        d = ImageDraw.Draw(im)
        d.ellipse([200, 60, 280, 140], fill=(200, 160, 60))
        d.rectangle([130, 100, 180, 160], fill=(90, 30, 30))
        im.save(still)
    wav = write_wav(folder / f'{name}.wav', audio)
    vf = 'format=yuv420p' + (f",drawbox=x=8:y=8:w=70:h=40:color=white:t=fill:enable='between(t,{box[0]},{box[1]})'"
                             if box else '')
    out = folder / f'{name}.mp4'
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-loop', '1', '-framerate', '30', '-i', str(still), '-i', str(wav),
                    '-t', f'{len(audio) / SR:.3f}', '-vf', vf, '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20',
                    '-c:a', 'aac', '-b:a', '192k', '-shortest', str(out)], check=True)
    return out


class CutDiffMeasureTests(unittest.TestCase):
    """What cut_diff measures in two exports: nothing in two encodes of one film; one region for one change."""

    @classmethod
    def setUpClass(cls):
        cls.td = tempfile.TemporaryDirectory()
        cls.dir = Path(cls.td.name)
        v = voice(16.0)
        cls.narr = write_wav(cls.dir / 'narration.wav', v)
        cls.old = film(cls.dir / 'old', 'old', v + bed(len(v)))
        # the same film with a second more silence in the first pause after 8 s; the hum runs on through it
        gap = 8.0
        while np.abs(v[int(gap * SR):int((gap + 0.08) * SR)]).max() > 1e-6:
            gap += 0.01
        cls.gap = gap
        nv = voice(16.0, hold_at=gap + 0.04, hold_s=1.0)
        cls.narr_held = write_wav(cls.dir / 'narration-held.wav', nv)
        cls.held = film(cls.dir / 'held', 'held', nv + bed(len(nv)))

    @classmethod
    def tearDownClass(cls):
        cls.td.cleanup()

    def measure(self, new, narr=None):
        return cd.measure(new, self.old, narr or self.narr, self.dir / 'sheets' / new.stem)

    def test_two_encodes_of_one_film_differ_nowhere(self):
        v = voice(16.0)
        new = film(self.dir / 'same', 'same', v + bed(len(v)))
        res = self.measure(new)
        self.assertEqual((res['timing'], res['regions']), ([], []))
        self.assertEqual(res['narration']['unmatched_s'], 0.0)

    def test_a_picture_change_is_one_region_with_its_sheet(self):
        v = voice(16.0)
        new = film(self.dir / 'box', 'box', v + bed(len(v)), box=(4.0, 6.0))
        res = self.measure(new)
        self.assertEqual([r['what'] for r in res['regions']], ['picture'], res['regions'])
        r = res['regions'][0]
        self.assertAlmostEqual(r['new'][0], 4.0, delta=0.15)
        self.assertAlmostEqual(r['new'][1], 6.0, delta=0.15)
        self.assertEqual(r['detail']['where_on_screen'], 'top left')
        self.assertTrue(Path(r['sheet']).is_file())

    def test_a_lowered_sound_is_one_region_said_quieter(self):
        v = voice(16.0)
        new = film(self.dir / 'low', 'low', v + bed(len(v), quieter=(7.0, 9.0, 8.0)))
        res = self.measure(new)
        self.assertEqual([r['what'] for r in res['regions']], ['sound'], res['regions'])
        r = res['regions'][0]
        self.assertAlmostEqual(r['new'][0], 7.0, delta=0.2)
        self.assertAlmostEqual(r['new'][1], 9.0, delta=0.2)
        self.assertEqual(r['detail']['said'], 'quieter in the new file')
        self.assertLess(r['detail']['by_band_db']['low'], -6.0)

    def test_a_longer_hold_is_a_timing_step_and_nothing_else(self):
        # the new edit holds a second longer: its extra silence is compared with the old file's own silence there,
        # never with the words before it
        res = self.measure(self.held, self.narr_held)
        self.assertEqual(len(res['timing']), 1, res['timing'])
        step = res['timing'][0]
        self.assertAlmostEqual(step['shift_s'], 1.0, delta=0.02)
        self.assertAlmostEqual(step['new_s'], self.gap, delta=0.6)
        self.assertAlmostEqual(step['old_s'], step['new_s'], delta=0.02)      # the same moment in both files
        self.assertEqual([r['what'] for r in res['regions'] if r['what'] != 'timing'], [], res['regions'])
        r = res['regions'][0]
        self.assertAlmostEqual(r['new'][1] - r['new'][0], 1.0, delta=0.02)
        self.assertEqual(r['old'][0], r['old'][1])

    def test_a_shorter_hold_is_the_old_files_extra_time(self):
        # the other way round: the old file held a second longer, so the step's extra time is in the old file
        res = cd.measure(self.old, self.held, self.narr, self.dir / 'sheets' / 'shorter')
        self.assertEqual(len(res['timing']), 1, res['timing'])
        step = res['timing'][0]
        self.assertAlmostEqual(step['shift_s'], -1.0, delta=0.02)
        self.assertAlmostEqual(step['old_s'], step['new_s'], delta=0.02)
        self.assertEqual([r['what'] for r in res['regions'] if r['what'] != 'timing'], [], res['regions'])
        r = res['regions'][0]
        self.assertEqual(r['new'][0], r['new'][1])
        self.assertAlmostEqual(r['old'][1] - r['old'][0], 1.0, delta=0.02)

    def test_new_words_are_speech_found_nowhere_in_the_old_file(self):
        nv = voice(16.0, swap=(3.0, 11.0))
        narr = write_wav(self.dir / 'narration-new-words.wav', nv)
        new = film(self.dir / 'words', 'words', nv + bed(len(nv)))
        res = self.measure(new, narr)
        self.assertGreaterEqual(res['narration']['unmatched_s'], cd.NARRATION_CHANGED_S)


# ------------------------------------------------------------------------------------------------- the route
SHOTS = [{'id': 'S001', 'start_s': '0.0', 'end_s': '10.0'}, {'id': 'S002', 'start_s': '10.0', 'end_s': '20.0'},
         {'id': 'S003', 'start_s': '20.0', 'end_s': '30.0'}]
LINES = [{'id': 'L001', 'start_s': 0.5, 'end_s': 9.0}, {'id': 'L002', 'start_s': 10.5, 'end_s': 19.0},
         {'id': 'L003', 'start_s': 20.5, 'end_s': 29.0}]
F1 = {'id': 'F1', 'severity': 'minor', 'problem': 'the drawn counts are too thin to read'}
SEEN = 'at 00:11 in the new export the counts read clearly at the size of the sheet'
FIXED = {'action': 'revised', 'lines': [], 'note': 'the counts are drawn twice as thick and darker', 'verified': SEEN,
         'where': ['S002']}
KNIFE = {'what': 'sound', 'where': ['00:24-00:27'], 'why': 'the knife sat too close to the narrator in the pause',
         'verified': 'measured on the new master: the knife now sits eight dB under the voice'}
PICTURE = {'id': 'C01', 'what': 'picture', 'new': [11.0, 12.0], 'mmss': '00:11.0-00:12.0'}
SOUND = {'id': 'C02', 'what': 'sound', 'new': [25.0, 26.0], 'mmss': '00:25.0-00:26.0'}


class CutDiffRouteTests(unittest.TestCase):
    """review_state for a later export of the film the last final read saw."""

    @classmethod
    def setUpClass(cls):
        cls.core = load_core()

    def film(self, td, answers, regions, *, findings=(F1,), other=None, broad=(), new=('new-fp', 'new-sha'),
             old_fp='old-fp'):
        c = self.core
        rd = Path(td)
        vd = rd / '40-plans' / 'video-01'
        save(rd / '70-edit' / 'video-01' / 'edit-plan.json', {'shots': SHOTS})
        save(rd / '50-audio' / 'video-01' / 'line-times.json', {'lines': LINES})
        fs = list(findings)
        save(vd / 'reviews' / 'final-r1.json', {'kind': 'final', 'round': 1, 'findings': fs, 'answer_rules': 6,
                                                'findings_sha256': c.canonical_sha(fs), 'subject_sha256': 'old-fp'})
        save(vd / 'reviews' / 'final-r1-answers.json', {'answers': answers,
                                                        **({'other_changes': other} if other is not None else {})})
        rec = {'kind': 'final-cut-diff', 'read_round': 1, 'video': 1,
               'old': {'file': 'old.mp4', 'fingerprint': old_fp, 'sha256': 'old-sha'},
               'new': {'file': 'new.mp4', 'fingerprint': new[0], 'sha256': new[1]},
               'regions': [dict(r) for r in regions], 'broad': list(broad)}
        rec['seal'] = c.canonical_sha(rec)
        save(c.cut_diff_path(vd, 1), rec)
        return vd

    def state(self, vd, current='new-fp', sha='new-sha'):
        return self.core.review_state(vd, 'final', current, file_sha=sha)

    def test_the_read_stands_when_every_change_is_named_and_found(self):
        with tempfile.TemporaryDirectory() as td:
            vd = self.film(td, {'F1': FIXED}, [PICTURE, SOUND], other=[KNIFE])
            st = self.state(vd)
            self.assertEqual(st['issues'], [])
            self.assertTrue(any('final read r1 stands for this file' in w and 'F1' in w and 'other_changes[1]' in w
                                for w in st['warnings']), st['warnings'])
            # lines name places too: L002 runs from its first word to its last
            save(vd / 'reviews' / 'final-r1-answers.json', {'answers': {'F1': dict(FIXED, where='L002')},
                                                            'other_changes': [KNIFE]})
            self.assertEqual(self.state(vd)['issues'], [])

    def test_without_a_measured_cut_diff_the_new_file_needs_its_own_read(self):
        with tempfile.TemporaryDirectory() as td:
            vd = self.film(td, {'F1': FIXED}, [PICTURE])
            self.core.cut_diff_path(vd, 1).unlink()
            self.assertIn('final_review_outdated', self.state(vd)['issues'])
            self.assertNotIn('final_review_outdated', self.state(vd, current='old-fp', sha=None)['issues'])

    def test_a_record_for_another_file_or_altered_by_hand_does_not_count(self):
        with tempfile.TemporaryDirectory() as td:
            vd = self.film(td, {'F1': FIXED}, [PICTURE, SOUND], other=[KNIFE])
            self.assertTrue(any('measured_for_another_file' in x for x in self.state(vd, current='other-fp')['issues']))
            self.assertTrue(any('measured_for_another_file' in x for x in self.state(vd, sha='one-byte-changed')['issues']))
            p = self.core.cut_diff_path(vd, 1)
            rec = json.loads(p.read_text(encoding='utf-8'))
            rec['regions'] = rec['regions'][:1]                       # a change taken out of the record
            save(p, rec)
            self.assertTrue(any('record_was_altered' in x for x in self.state(vd)['issues']))
        with tempfile.TemporaryDirectory() as td:
            vd = self.film(td, {'F1': FIXED}, [PICTURE], old_fp='a-file-no-read-saw')
            self.assertTrue(any('not_measured_against_the_file_read_r1_saw' in x for x in self.state(vd)['issues']))

    def test_a_change_no_correction_names_keeps_the_film_from_release(self):
        with tempfile.TemporaryDirectory() as td:
            vd = self.film(td, {'F1': FIXED}, [PICTURE, SOUND])
            issues = self.state(vd)['issues']
            self.assertTrue(any(x.startswith('final_cut_changed_where_no_correction_says:C02(sound 00:25.0-00:26.0)')
                                for x in issues), issues)

    def test_a_sound_correction_never_stands_for_a_picture_change(self):
        with tempfile.TemporaryDirectory() as td:
            wide = dict(KNIFE, where=['00:00-00:30'])                 # the whole film, said to be sound
            vd = self.film(td, {'F1': dict(FIXED, where=['S003'])}, [PICTURE, SOUND], other=[wide])
            issues = self.state(vd)['issues']
            self.assertTrue(any('C01(picture' in x for x in issues if x.startswith('final_cut_changed')), issues)
            for what in (None, 'smell'):
                vd = self.film(td, {'F1': FIXED}, [PICTURE, SOUND], other=[dict(KNIFE, what=what)])
                self.assertTrue(any('other_changes[1]_says_what_changed' in x for x in self.state(vd)['issues']))
            vd = self.film(td, {'F1': FIXED}, [PICTURE, SOUND], other=[dict(KNIFE, what='picture')])
            self.assertTrue(any('other_changes[1]_the_file_shows_no_such_change_there' in x
                                for x in self.state(vd)['issues']))
            vd = self.film(td, {'F1': FIXED}, [PICTURE, SOUND], other=[dict(KNIFE, why='louder')])
            self.assertTrue(any('needs_why_and_verified' in x for x in self.state(vd)['issues']))

    def test_a_correction_the_file_does_not_show_is_not_taken_on_its_word(self):
        with tempfile.TemporaryDirectory() as td:
            vd = self.film(td, {'F1': dict(FIXED, where=['S001'])}, [PICTURE, SOUND], other=[KNIFE])
            issues = self.state(vd)['issues']
            self.assertIn('final_review_r1_F1_revised_but_the_file_shows_no_change_there:S001', issues)
            vd = self.film(td, {'F1': dict(FIXED, where=['S099'])}, [PICTURE, SOUND], other=[KNIFE])
            self.assertIn('final_review_r1_F1_where_not_in_this_edit:S099', self.state(vd)['issues'])

    def test_a_broad_change_needs_a_read_of_its_own(self):
        with tempfile.TemporaryDirectory() as td:
            vd = self.film(td, {'F1': FIXED}, [PICTURE, SOUND], other=[KNIFE],
                           broad=['the picture changed over 300 s of 686 s'])
            issues = self.state(vd)['issues']
            self.assertTrue(any(x.startswith('final_review_outdated:the_film_changed_broadly_since_read_r1')
                                for x in issues), issues)

    def test_a_major_finding_still_gets_its_next_round(self):
        with tempfile.TemporaryDirectory() as td:
            major = dict(F1, severity='major')
            vd = self.film(td, {'F1': FIXED}, [PICTURE, SOUND], findings=(major,), other=[KNIFE])
            self.assertIn('final_review_round_2_required', self.state(vd)['issues'])


def snap(*rows, prints=None, sounds=None):
    """A project as export-check records it: [kind, file, start, end, speed, volume] per sound, a print per file, and
    (from 2026-12-02) a print of each sound file's own samples."""
    return {'audio': [list(r) for r in rows], 'media': dict(prints or {}),
            **({'media_sound': dict(sounds)} if sounds is not None else {})}


class PlacedSoundsTests(unittest.TestCase):
    """The placed sounds under each sound change and what changed in them, from the two exports' projects: the facts a
    director needs to find a change's cause (the owner, 2026-12-01: nothing unrelated or unverified slips through)."""

    STEPS = [{'new_s': 20.0, 'old_s': 20.0, 'shift_s': -0.4}]           # a hold 0.4 s shorter at 00:20

    def test_an_old_moment_is_read_on_the_new_clock_through_the_timing_steps(self):
        self.assertEqual(cd.old_to_new(10.0, self.STEPS), 10.0)
        self.assertEqual(cd.old_to_new(20.2, self.STEPS), 20.0)            # inside the stretch the new file left out
        self.assertAlmostEqual(cd.old_to_new(25.0, self.STEPS), 24.6)
        self.assertAlmostEqual(cd.old_to_new(25.0, [{'new_s': 20.0, 'old_s': 20.0, 'shift_s': 0.17}]), 25.17)
        self.assertEqual((cd.sound_name('C:/x/fork-soil.bed-m12.6db.wav'), cd.sound_name('b/pencil.wav'),
                          cd.sound_name('t3-tune.bed-m23.6db.lowcut.lift8db.from0s-87.79s.wav')),
                         ('fork-soil', 'pencil', 't3-tune'))

    def test_each_sound_change_lists_what_changed_in_the_sounds_placed_there(self):
        old = snap(('narration', 'n.wav', 0.0, 60.4, 1.0, 1.0), ('sound', 'b/breeze.bed-m14.9db.wav', 0.0, 10.0, 1.0, 1.0),
                   ('sound', 'b/knife.bed-m8.3db.wav', 30.4, 31.4, 1.0, 1.0), ('sound', 'b/leaf.bed-m12db.wav', 40.4, 41.4, 1.0, 1.0),
                   ('sound', 'b/pencil.bed-m3db.wav', 50.4, 51.0, 1.0, 1.0), ('sound', 'b/room.bed-m36db.wav', 0.0, 60.4, 1.0, 1.0),
                   prints={'b/breeze.bed-m14.9db.wav': 'a:1', 'b/knife.bed-m8.3db.wav': 'k:1', 'b/leaf.bed-m12db.wav': 'l:1',
                           'b/pencil.bed-m3db.wav': 'p:1', 'b/room.bed-m36db.wav': 'r:1'})
        new = snap(('narration', 'n.wav', 0.0, 60.0, 1.0, 1.0), ('sound', 'b/breeze.bed-m22.3db.wav', 0.0, 10.0, 1.0, 1.0),
                   ('sound', 'b/knife.bed-m8.3db.wav', 30.0, 31.0, 1.0, 1.0), ('sound', 'b/drip.bed-m14db.wav', 45.0, 46.0, 1.0, 1.0),
                   ('sound', 'b/pencil.bed-m3db.wav', 50.0, 50.6, 1.0, 0.7), ('sound', 'b/room.bed-m36db.wav', 0.0, 60.0, 1.0, 1.0),
                   prints={'b/breeze.bed-m22.3db.wav': 'a:2', 'b/knife.bed-m8.3db.wav': 'k:1', 'b/drip.bed-m14db.wav': 'd:1',
                           'b/pencil.bed-m3db.wav': 'p:1', 'b/room.bed-m36db.wav': 'r:1'})
        regions = [{'id': 'C01', 'what': 'sound', 'new': [2.0, 3.0]}, {'id': 'C02', 'what': 'sound', 'new': [30.1, 30.4]},
                   {'id': 'C03', 'what': 'sound', 'new': [40.1, 40.6]}, {'id': 'C04', 'what': 'sound', 'new': [45.2, 45.5]},
                   {'id': 'C05', 'what': 'sound', 'new': [50.1, 50.3]}, {'id': 'C06', 'what': 'picture', 'new': [2.0, 3.0]}]
        cd.placed_sounds(regions, new, old, self.STEPS)
        s = {r['id']: r.get('sounds') for r in regions}
        self.assertEqual([(c['sound'], c['what']) for c in s['C01']['changed']],
                         [('breeze', ['its file: breeze.bed-m14.9db.wav -> breeze.bed-m22.3db.wav'])])
        self.assertEqual(s['C01']['same'], ['room'])                       # the room tone only followed the hold
        self.assertEqual((s['C02']['changed'], s['C02']['same']), ([], ['knife', 'room']))   # so did the knife
        self.assertEqual([g['sound'] for g in s['C03']['gone']], ['leaf'])
        self.assertEqual(s['C04']['changed'][0]['what'], ['placed here only in the new export'])
        self.assertEqual(s['C05']['changed'][0]['what'], ['volume 1.0 -> 0.7'])
        self.assertNotIn('sounds', regions[-1])                            # a picture change has no placed sounds
        cd.placed_sounds(regions, new, None, self.STEPS)                   # an export checked before projects were kept
        self.assertEqual((regions[0]['sounds']['placed'], 'not on record' in regions[0]['sounds']['note']),
                         (['breeze', 'room'], True))

    def test_a_sound_baked_again_unchanged_is_the_same_sound(self):
        """A re-bake writes a music piece again under its name; a float WAV's header records when it was written, so
        its bytes differ while its sound does not (seen 2026-12-02). Its samples' print tells the two apart; where an
        older export has none, the record says it cannot tell."""
        files = ('b/tune.bed-m28db.wav', 'b/pulse.bed-m25db.wav', 'b/air.bed-m20db.wav', 'b/wind.bed-m15db.wav')
        rows = [('sound', f, 0.0, 10.0, 1.0, 1.0) for f in files]
        old = snap(*rows, ('sound', 'b/leaf.bed-m1db.wav', 0.0, 2.0, 1.0, 1.0),
                   prints={'b/tune.bed-m28db.wav': 't:1', 'b/pulse.bed-m25db.wav': 'p:1', 'b/air.bed-m20db.wav': 'a:1',
                           'b/wind.bed-m15db.wav': 'w:1', 'b/leaf.bed-m1db.wav': 'l:1'},
                   sounds={'b/tune.bed-m28db.wav': 'data:t', 'b/pulse.bed-m25db.wav': 'data:p',
                           'b/wind.bed-m15db.wav': 'data:w', 'b/leaf.bed-m1db.wav': 'data:l'})
        new = snap(*rows, ('sound', 'b/leaf.bed-m1db.topback8db.wav', 0.0, 2.0, 1.0, 1.0),
                   prints={'b/tune.bed-m28db.wav': 't:2', 'b/pulse.bed-m25db.wav': 'p:2', 'b/air.bed-m20db.wav': 'a:2',
                           'b/wind.bed-m15db.wav': 'w:1', 'b/leaf.bed-m1db.topback8db.wav': 'l:2'},
                   sounds={'b/tune.bed-m28db.wav': 'data:t', 'b/pulse.bed-m25db.wav': 'data:p2',
                           'b/air.bed-m20db.wav': 'data:a', 'b/wind.bed-m15db.wav': 'data:w',
                           'b/leaf.bed-m1db.topback8db.wav': 'data:l'})
        regions = [{'id': 'C01', 'what': 'sound', 'new': [1.0, 2.0]}]
        cd.placed_sounds(regions, new, old, [])
        s = regions[0]['sounds']
        said = {c['sound']: c['what'] for c in s['changed']}
        self.assertEqual(s['same'], ['tune', 'wind'])        # written again with the same sound; untouched
        self.assertEqual(said['pulse'], ['its file pulse.bed-m25db.wav was made again with other content'])
        self.assertIn('cannot tell', said['air'][0])          # the old export printed no samples for it
        self.assertEqual(said['leaf'], ['its file: leaf.bed-m1db.wav -> leaf.bed-m1db.topback8db.wav (the same content)'])

    def test_a_wavs_sound_print_reads_its_samples_and_never_its_header(self):
        import soundfile as sf
        core = load_core()
        rng = np.random.default_rng(3)
        x = (rng.standard_normal((SR * 3, 2)) * 0.1).astype(np.float32)
        with tempfile.TemporaryDirectory() as td:
            a, b, c = Path(td) / 'a.wav', Path(td) / 'b.wav', Path(td) / 'c.wav'
            sf.write(str(a), x, SR, subtype='FLOAT')
            raw = bytearray(a.read_bytes())
            k = raw.find(b'PEAK')
            self.assertGreater(k, 0)                          # a float WAV carries a PEAK chunk with its write time
            raw[k + 12:k + 16] = (int.from_bytes(raw[k + 12:k + 16], 'little') + 7).to_bytes(4, 'little')
            b.write_bytes(bytes(raw))                         # the same sound written seven seconds later
            y = x.copy()
            y[SR, 0] += 0.25
            sf.write(str(c), y, SR, subtype='FLOAT')          # one sample changed
            self.assertNotEqual(core.quick_fingerprint(a), core.quick_fingerprint(b))
            self.assertEqual(core.sound_fingerprint(a), core.sound_fingerprint(b))
            self.assertNotEqual(core.sound_fingerprint(a), core.sound_fingerprint(c))
            self.assertTrue(core.sound_fingerprint(a).startswith('data:'))
            other = Path(td) / 'note.mp3'                    # anything else: its whole file
            other.write_bytes(b'ID3' + bytes(range(256)) * 4000)
            first = core.sound_fingerprint(other)
            other.write_bytes(b'ID3' + bytes(range(256)) * 2000 + b'x' + bytes(range(256))[1:] + bytes(range(256)) * 1999)
            self.assertTrue(first.startswith('file:'))
            self.assertNotEqual(core.sound_fingerprint(other), first)   # one byte in the middle
            self.assertIsNone(core.sound_fingerprint(Path(td) / 'gone.wav'))


class CutDiffCommandTests(unittest.TestCase):
    """static_core.py cut-diff on a run: refuses a file no final read saw, records and seals what it measured."""

    def test_each_sound_change_carries_the_sounds_placed_there_from_both_exports_projects(self):
        core = load_core()
        with tempfile.TemporaryDirectory() as td:
            rd = Path(td) / 'run'
            save(rd / 'state.json', {'schema': core.SCHEMA})
            v = voice(16.0)
            narr = write_wav(Path(td) / 'narration.wav', v)
            save(rd / '70-edit' / 'video-01' / 'edit-plan.json', {'narration_for_edit': {'file': str(narr)}, 'shots': []})
            old = film(Path(td) / 'a', 'old', v + bed(len(v)))
            new = film(Path(td) / 'b', 'new', v + bed(len(v), quieter=(7.0, 9.0, 8.0)))
            vd = rd / '40-plans' / 'video-01'
            save(vd / 'reviews' / 'final-r1.json', {'kind': 'final', 'round': 1, 'findings': [],
                                                    'findings_sha256': core.canonical_sha([]),
                                                    'subject_sha256': core.quick_fingerprint(old)})
            hum = lambda f, p: {'project': {'snapshot': snap(('sound', f, 0.0, 16.0, 1.0, 1.0), prints={f: p})}}
            save(core.export_provenance_path(rd, 1), {'video': 1, 'exports': {
                core.file_sha256(old): hum('m/hum.bed-m20db.wav', 'h:1'), core.file_sha256(new): hum('m/hum.bed-m28db.wav', 'h:2')}})
            res = cli('cut-diff', '--run', rd, '--video', 1, '--old', old, '--file', new)
            self.assertEqual(res['changes'], {'sound': 1, 'picture': 0, 'timing': 0})
            self.assertIn('sounds placed here, changed: hum', res['regions'][0])
            rec = json.loads(core.cut_diff_path(vd, 1).read_text(encoding='utf-8'))
            self.assertEqual(rec['regions'][0]['sounds']['changed'][0]['what'],
                             ['its file: hum.bed-m20db.wav -> hum.bed-m28db.wav'])
            self.assertEqual(rec['seal'], core.canonical_sha({k: v for k, v in rec.items() if k != 'seal'}))

    def test_it_measures_against_the_file_the_last_read_saw_and_seals_the_record(self):
        core = load_core()
        with tempfile.TemporaryDirectory() as td:
            rd = Path(td) / 'run'
            save(rd / 'state.json', {'schema': core.SCHEMA})
            v = voice(16.0)
            narr = write_wav(Path(td) / 'narration.wav', v)
            save(rd / '70-edit' / 'video-01' / 'edit-plan.json',
                 {'narration_for_edit': {'file': str(narr)},
                  'shots': [{'id': 'S001', 'start_s': '0.0', 'end_s': '8.0'}, {'id': 'S002', 'start_s': '8.0',
                                                                                 'end_s': '16.0'}]})
            old = film(Path(td) / 'a', 'old', v + bed(len(v)))
            new = film(Path(td) / 'b', 'new', v + bed(len(v)), box=(9.0, 11.0))
            vd = rd / '40-plans' / 'video-01'
            save(vd / 'reviews' / 'final-r1.json', {'kind': 'final', 'round': 1, 'findings': [],
                                                    'findings_sha256': core.canonical_sha([]),
                                                    'subject_sha256': 'not-this-file'})
            res = cli('cut-diff', '--run', rd, '--video', 1, '--old', old, '--file', new, expected=2)
            self.assertIn('not a file a final read saw', res['error'])
            save(vd / 'reviews' / 'final-r1.json', {'kind': 'final', 'round': 1, 'findings': [],
                                                    'findings_sha256': core.canonical_sha([]),
                                                    'subject_sha256': core.quick_fingerprint(old)})
            res = cli('cut-diff', '--run', rd, '--video', 1, '--old', old, '--file', new)
            self.assertEqual((res['changes'], res['broad']), ({'sound': 0, 'picture': 1, 'timing': 0}, []))
            rec = json.loads(core.cut_diff_path(vd, 1).read_text(encoding='utf-8'))
            self.assertEqual(rec['seal'], core.canonical_sha({k: v for k, v in rec.items() if k != 'seal'}))
            self.assertEqual((rec['new']['sha256'], rec['old']['fingerprint']),
                             (core.file_sha256(new), core.quick_fingerprint(old)))
            r = rec['regions'][0]
            self.assertEqual((r['shots'], r['mmss'][:5]), (['S002'], '00:09'))
            self.assertTrue(Path(r['sheet']).is_file())
            # named by a correction, the read stands for the new file; the same file with one byte changed does not
            save(vd / 'reviews' / 'final-r1-answers.json', {'answers': {}, 'other_changes': [
                {'what': 'picture', 'where': ['S002'], 'why': 'a white label was added at the top left',
                 'verified': 'the sheet shows the label in the new file from 00:09 to 00:11'}]})
            st = core.review_state(vd, 'final', core.quick_fingerprint(new), file_sha=core.file_sha256(new))
            self.assertEqual(st['issues'], [])
            st = core.review_state(vd, 'final', core.quick_fingerprint(new), file_sha='0' * 64)
            self.assertTrue(any('measured_for_another_file' in x for x in st['issues']), st['issues'])


if __name__ == '__main__':
    unittest.main()
