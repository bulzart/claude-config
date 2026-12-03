"""Scoring against the narration (2026-12-03): a piece's own moments and how a take fits its job, placing music by
those moments (landing, stretch, pitch, curves, a handover), level moves baked into a bed, the composer's controls of
the music worker, a take chosen on record, a bought sound on record, the score map, the stretches left without music
on purpose, the listening sheet's music items and the rebuild check of an export.

Made-up sound in temp folders: a plucked figure, a held tone, a voice of tones with pauses. Nothing is generated,
bought or heard; every reading here is a signal, and the tests check the arithmetic and the refusals, not taste."""
import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / 'scripts'
TOOL = SCRIPTS / 'static_core.py'
sys.path.insert(0, str(SCRIPTS))
import audio_review as ar  # noqa: E402
import director_kit as dk  # noqa: E402

np = ar._np()
import soundfile as sf  # noqa: E402

HAVE_FFMPEG = bool(shutil.which('ffmpeg'))
WHY = 'a reason given in plain words for the test'


def core():
    return dk._core()


def cli(*args, expected=0):
    r = subprocess.run([sys.executable, str(TOOL), *map(str, args)], capture_output=True, text=True,
                       encoding='utf-8', errors='replace', check=False)
    out = json.loads(r.stdout)
    if expected is not None:
        assert r.returncode == expected, f'expected {expected}, got {r.returncode}: {out}'
    return out


def save(path, d):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(d), encoding='utf-8')


def plucked(path, onsets, freqs, secs, sr=22050, decay=8.0, amp=0.5):
    """A plucked figure: each note struck at its onset and dying away."""
    t = np.arange(int(secs * sr)) / sr
    y = np.zeros_like(t)
    for o, f in zip(onsets, freqs):
        m = t >= o
        y[m] += amp * np.exp(-decay * (t[m] - o)) * np.sin(2 * np.pi * f * (t[m] - o))
    path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(path), y.astype('float32'), sr)
    return path


def held(path, freq, secs, sr=22050, amp=0.3):
    t = np.arange(int(secs * sr)) / sr
    path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(path), (amp * np.sin(2 * np.pi * freq * t)).astype('float32'), sr)
    return path


def voice(path, lines, secs, sr=44100, amp=0.5):
    """A voice of syllables: a tone pulsing three times a second inside each (from_s, to_s) line."""
    t = np.arange(int(secs * sr)) / sr
    on = np.zeros_like(t)
    for a, b in lines:
        on[(t >= a) & (t < b)] = 1.0
    y = amp * np.sin(2 * np.pi * 220 * t) * (0.35 + 0.65 * np.abs(np.sin(2 * np.pi * 3 * t))) * on
    path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(path), y.astype('float32'), sr)
    return path


# a G major figure at 120 bpm: two phrases with two seconds of air between them
ONSETS = [0.5 + 0.5 * k for k in range(8)] + [6.5 + 0.5 * k for k in range(7)]
FREQS = [392.0, 493.88, 587.33, 783.99] * 4


class PieceMoments(unittest.TestCase):
    """audio_review.music_landmarks, piece_at, take_fit, landmarks_cached."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp())
        cls.fig = plucked(cls.tmp / 'figure.wav', ONSETS, FREQS, 11.0)
        cls.lm = ar.music_landmarks(cls.fig, bpm=120)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_its_notes_air_and_phrases_are_found_where_they_are(self):
        lm = self.lm
        self.assertTrue(lm['has_sound'])
        found = [t for t, _ in lm['notes']]
        for o in ONSETS:
            self.assertTrue(any(abs(t - o) <= 0.06 for t in found), (o, found))
        self.assertLessEqual(len(found), len(ONSETS) + 2)
        self.assertAlmostEqual(lm['first_note_s'], 0.5, delta=0.06)
        # it stops between the two phrases, and the second phrase starts on its first note
        self.assertTrue(any(a <= 5.5 <= b for a, b, _ in lm['air']), lm['air'])
        self.assertEqual(len(lm['phrases']), 2, lm['phrases'])
        self.assertAlmostEqual(lm['phrases'][1][0], 6.5, delta=0.06)
        self.assertAlmostEqual(lm['tempo_bpm'], 120, delta=8)
        self.assertIn('G major', (lm['key']['best'], lm['key']['next']))
        self.assertIn('never a verdict', lm['note'])

    def test_what_the_piece_is_doing_at_a_moment(self):
        lm = self.lm
        self.assertIn('in its air', ar.piece_at(lm, 5.5)['where'])
        self.assertEqual(ar.piece_at(lm, lm['phrases'][1][0] + 0.1)['where'], 'on a phrase start')
        self.assertEqual(ar.piece_at(lm, lm['seconds'])['where'], 'after its last sound')
        mid = ar.piece_at(lm, 2.1)
        self.assertEqual(mid['where'], 'in the middle of a phrase')
        self.assertGreater(mid['next_stop_in_s'], 0)
        self.assertIsNone(ar.piece_at({'has_sound': False}, 1.0))

    def test_a_take_is_read_for_its_job(self):
        drone = held(self.tmp / 'drone.wav', 80.0, 11.0)
        f, d = ar.take_fit(self.fig, self.lm), ar.take_fit(drone)
        # a plucked figure: its notes die away between them, and it has air; a drone lives under 150 Hz
        self.assertGreater(f['decay_between_notes_db'], 10.0, f)
        self.assertGreater(f['windows_without_a_note'], 0.0)
        self.assertGreater(f['notes_per_s'], d['notes_per_s'])
        self.assertLess(f['low_share_under_150_hz'], 0.05)
        self.assertGreater(d['low_share_under_150_hz'], 0.9)
        # against the narrator where the words are carried
        g = ar.fit_against_voice({'has_sound': True, 'share_1_4_khz': 0.04}, 0.08)
        self.assertAlmostEqual(g['brighter_than_the_voice_there_db'], -3.0, delta=0.05)
        self.assertEqual(ar.fit_against_voice({'has_sound': False}, 0.08), {'has_sound': False})

    def test_the_reading_is_kept_beside_the_file_until_the_file_changes(self):
        d = self.tmp / 'cache'
        f = plucked(d / 'p.wav', ONSETS[:8], FREQS[:8], 5.0)
        row = ar.landmarks_cached(f, bpm=120)
        cache = d / ar.LANDMARKS_FILE
        data = json.loads(cache.read_text(encoding='utf-8'))
        self.assertEqual(data['p.wav']['sha256'], row['sha256'])
        self.assertIn('fit', data['p.wav'])
        data['p.wav']['marker'] = 1
        cache.write_text(json.dumps(data), encoding='utf-8')
        self.assertEqual(ar.landmarks_cached(f, bpm=120).get('marker'), 1)        # read from the cache
        self.assertNotIn('marker', ar.landmarks_cached(f, bpm=100))                 # asked another tempo: read again
        plucked(f, ONSETS[:6], FREQS[:6], 5.0)
        self.assertNotIn('marker', ar.landmarks_cached(f, bpm=120))                 # the file changed: read again
        e = self.tmp / 'nowrite'
        g = plucked(e / 'q.wav', ONSETS[:4], FREQS[:4], 3.0)
        ar.landmarks_cached(g, write=False)
        self.assertFalse((e / ar.LANDMARKS_FILE).exists())

    def test_a_piece_is_made_longer_by_its_own_stretch(self):
        sr = 22050
        y = np.random.default_rng(3).standard_normal((3 * sr, 2)).astype('float32') * 0.1
        src, out = self.tmp / 'src.wav', self.tmp / 'long.wav'
        sf.write(str(src), y, sr, subtype='FLOAT')
        res = ar.extend_piece(src, out, 1.0, 2.0, times=1)
        z, _ = sf.read(str(out), dtype='float32', always_2d=True)
        self.assertEqual(len(z), 4 * sr)
        self.assertEqual(res['repeats_start_s'], [2.0])
        c = int(res['cross_s'] * sr) + 1
        np.testing.assert_allclose(z[2 * sr + c:3 * sr], y[sr + c:2 * sr], atol=1e-6)    # the stretch again
        np.testing.assert_allclose(z[3 * sr:], y[2 * sr:], atol=1e-6)                   # then the rest as it was
        with self.assertRaises(ValueError):
            ar.extend_piece(src, out, 2.0, 1.0)


class PlacingByMoments(unittest.TestCase):
    """Sound.bed's land and end_on, the stretch limits, pitch, a handover and the plan they write."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        sys.path.insert(0, str(ROOT / 'tests'))
        from test_director_kit import make_run
        self.kit = dk.Kit(make_run(self.tmp), 1)
        self.real = dk.media_seconds
        dk.media_seconds = lambda f: 60.0

    def tearDown(self):
        dk.media_seconds = self.real
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_a_moment_of_the_piece_lands_on_its_mark(self):
        so = dk.Sound(self.kit)
        so.bed('walk', 'T1.wav', 4.0, 20.0, 20, 'the figure walks under the turn', land=(10.0, 5.0), motif='walk')
        b = so.beds[0]
        self.assertEqual((b['src'], b['tempo']), (9.0, 1.0))             # its 10 s plays at 5 s: from 9 s at 4 s
        so.bed('arrive', 'T3.wav', 4.0, 20.0, 20, 'the tune arrives on its word', land=(10.0, 5.0),
               end_on=(20.3, 15.0))
        b = so.beds[1]
        self.assertAlmostEqual(b['tempo'], 1.03, places=4)                # 10.3 s of the piece in 10 s of the film
        self.assertAlmostEqual(b['src'], 8.97, places=3)
        beds, _ = so.plan_docs()
        rows = {t['id']: t for t in beds['tracks']}
        self.assertNotIn('tempo', rows['walk'])
        self.assertEqual((rows['walk']['motif'], rows['walk']['land']), ('walk', [10.0, 5.0]))
        self.assertEqual((rows['arrive']['tempo'], rows['arrive']['end_on']), (1.03, [20.3, 15.0]))

    def test_a_stretch_beyond_what_a_piece_takes_unnoticed_needs_its_reason_and_has_a_limit(self):
        so = dk.Sound(self.kit)
        with self.assertRaises(dk.KitError) as e:
            so.bed('x', 'T.wav', 4.0, 20.0, 20, 'too fast', land=(10.0, 5.0), end_on=(20.8, 15.0))
        self.assertIn('stretch_why', str(e.exception))
        so.bed('x', 'T.wav', 4.0, 20.0, 20, 'faster on purpose', land=(10.0, 5.0), end_on=(20.8, 15.0),
               stretch_why='the phrase must end on the punchline and no other stretch does')
        self.assertAlmostEqual(so.beds[0]['tempo'], 1.08, places=4)
        with self.assertRaises(dk.KitError):
            so.bed('y', 'T.wav', 4.0, 20.0, 20, 'far too fast', land=(10.0, 5.0), end_on=(23.0, 15.0),
                   stretch_why='the phrase must end on the punchline and no other stretch does')
        with self.assertRaises(dk.KitError):
            so.bed('z', 'T.wav', 4.0, 20.0, 20, 'backwards', land=(10.0, 5.0), end_on=(8.0, 15.0))

    def test_a_landing_the_file_cannot_cover_is_refused_with_how_far_it_reaches(self):
        so = dk.Sound(self.kit)
        with self.assertRaises(dk.KitError) as e:
            so.bed('early', 'T.wav', 4.0, 20.0, 20, 'enters before its file', land=(0.5, 5.0))
        self.assertIn('at the earliest', str(e.exception))
        dk.media_seconds = lambda f: 12.0
        with self.assertRaises(dk.KitError) as e:
            so.bed('long', 'T.wav', 4.0, 20.0, 20, 'runs past its file', land=(10.0, 5.0))
        self.assertIn('extend the piece', str(e.exception))

    def test_a_handover_is_an_equal_power_cross_over_the_overlap(self):
        so = dk.Sound(self.kit)
        so.bed('a', 'A.wav', 0.0, 10.0, 20, 'the first piece')
        so.bed('b', 'B.wav', 8.0, 20.0, 20, 'the second piece')
        self.assertEqual(so.cross('a', 'b'), 2.0)
        beds, _ = so.plan_docs()
        a, b = beds['tracks']
        self.assertEqual((a['fade_out'], a['fade_out_curve']), (2.0, 'equal_power'))
        self.assertEqual((b['fade_in'], b['fade_in_curve']), (2.0, 'equal_power'))
        self.assertNotIn('fade_in_curve', a)
        so.bed('c', 'C.wav', 30.0, 40.0, 20, 'a piece after a gap')
        with self.assertRaises(dk.KitError):
            so.cross('b', 'c')

    def test_a_stretch_without_music_is_declared_with_what_the_silence_does(self):
        so = dk.Sound(self.kit)
        with self.assertRaises(dk.KitError):
            so.bare(5.0, 5.0, 'the answer is left alone with the room')
        with self.assertRaises(dk.KitError):
            so.bare(5.0, 9.0, 'bare')
        so.bare(6.0, 7.5, 'the guess is made with only the room')
        so.bare(0.0, 2.0, 'the garden and the voice before the turn')
        so.bed('wind', 'wind.wav', 0.0, 3.0, 20, 'the open street', kind='ambience', motif=None)
        so.fx('flip', 'flip.mp3', 6.0, 11, 'the read-out flips')
        baked = {'tracks': [{'id': 'wind', 'baked': {'file': 'wind.baked.wav', 'fade_in_s': 0.6, 'fade_out_s': 1.2}},
                            {'id': 'flip', 'baked': {'file': 'flip.baked.wav'}}]}
        so._levels = lambda plan, bake, out: baked
        dk.media_seconds = lambda f: 0.5
        out = so.bake(say=lambda *a, **k: None)
        written = json.loads((self.kit.edit / 'sound-placements.json').read_text(encoding='utf-8'))
        self.assertEqual([x['from_s'] for x in written['bare']], [0.0, 6.0])
        self.assertEqual(out['bare'][1]['why'], 'the guess is made with only the room')
        sc = written['beds'][0]['score']
        self.assertEqual((sc['source'], sc['source_start_s'], sc['tempo'], sc['fade_in_s']), ('wind.wav', 0.0, 1.0, 0.6))


class ShapeAndMoves(unittest.TestCase):
    """static_core's stretch, pitch and curve checks, and level moves (rises and dips) checked and named."""

    def test_a_stretch_and_a_pitch_are_named_in_the_copy(self):
        c = core()
        f, tempo, tag = c.shape_of({'tempo': 1.03})
        self.assertIn('rubberband=tempo=1.03000', f)
        self.assertEqual((tempo, tag), (1.03, '.tempo1.03'))
        self.assertEqual(c.shape_of({'pitch_semitones': 2})[2], '.pitchp2st')
        self.assertEqual(c.shape_of({'pitch_semitones': -1})[2], '.pitchm1st')
        self.assertEqual(c.shape_of({}), (None, 1.0, ''))

    def test_a_shape_that_cannot_be_made_is_refused_with_why(self):
        c = core()
        self.assertIn('stretch_why', c.shape_problem({'tempo': 1.08}))
        self.assertIsNone(c.shape_problem({'tempo': 1.08, 'stretch_why': WHY}))
        self.assertIn('heard as a stretch', c.shape_problem({'tempo': 1.3, 'stretch_why': WHY}))
        self.assertIn('at most 12', c.shape_problem({'pitch_semitones': 13}))
        self.assertIn('is one of', c.shape_problem({'fade_in_curve': 'cubic'}))
        self.assertIsNone(c.shape_problem({'fade_out_curve': 'equal_power'}))

    def test_moves_say_what_they_do_and_where(self):
        c = core()
        ok = {'at': 0.0, 'moves': [{'by_db': -4, 'why': 'it steps back for the plain explanation',
                                    'moments': [[1.0, 2.0]]}]}
        self.assertIsNone(c.moves_problem(ok))
        self.assertIn('not both', c.moves_problem({**ok, 'lift': {'by_db': 6}}))
        self.assertIn('"at"', c.moves_problem({'moves': ok['moves']}))
        for by in (0, 13):
            self.assertIn('rise (above 0) or a dip', c.moves_problem({'at': 0.0, 'moves': [{**ok['moves'][0], 'by_db': by}]}))
        self.assertIn('say where it moves', c.moves_problem({'at': 0.0, 'moves': [{'by_db': 3, 'why': WHY}]}))
        self.assertIn('what the move is for', c.moves_problem({'at': 0.0, 'moves': [{**ok['moves'][0], 'why': 'down'}]}))
        rise = {'by_db': 6, 'why': WHY, 'moments': [[1.0, 2.0]], 'over_words': True}
        self.assertIn('over_words_why', c.moves_problem({'at': 0.0, 'moves': [rise]}))
        self.assertIsNone(c.moves_problem({'at': 0.0, 'moves': [{**rise, 'over_words_why': WHY}]}))
        tag = c.moves_tag(ok['moves'])
        self.assertTrue(tag.startswith('.mv') and len(tag) == 9)
        self.assertEqual(tag, c.moves_tag(json.loads(json.dumps(ok['moves']))))
        self.assertNotEqual(tag, c.moves_tag([{**ok['moves'][0], 'by_db': -5}]))
        self.assertEqual(c.moves_tag(None), '')


@unittest.skipUnless(HAVE_FFMPEG, 'ffmpeg is not installed')
class MovesBaked(unittest.TestCase):
    """bed-levels --bake with moves: a rise where nobody speaks, a dip held to the end, each in the file; overlapping
    moves and a rise on the words are refused; the old lift is unchanged."""

    def setUp(self):
        self.t = Path(tempfile.mkdtemp())
        self.rd = self.t / 'run'
        save(self.rd / 'state.json', {'schema': 'static-youtube-longform-v1'})
        self.mus = self.rd / '70-edit/video-01/music'
        voice(self.t / 'voice.wav', [(0.5, 3.0), (6.0, 9.5)], 10.0)
        held(self.mus / 'M.wav', 330.0, 10.0, sr=44100, amp=0.2)

    def tearDown(self):
        shutil.rmtree(self.t, ignore_errors=True)

    def bake(self, track):
        save(self.t / 'plan.json', {'narration': str(self.t / 'voice.wav'), 'tracks': [
            {'id': 'M', 'file': str(self.mus / 'M.wav'), 'under_speech_db': 20, 'kind': 'music', 'at': 0.0, **track}]})
        return cli('bed-levels', '--plan', self.t / 'plan.json', '--bake', self.mus / 'baked', '--run', self.rd,
                   '--video', 1, expected=None)

    def level(self, file, a, b):
        p = ar.heard_frames(file)
        return float(ar.lufs(p[int(a / ar.HOP_S):int(b / ar.HOP_S)].mean()))

    def test_a_rise_and_a_dip_are_baked_where_the_plan_moves_the_bed(self):
        out = self.bake({'moves': [
            {'by_db': 8, 'why': 'nobody speaks and the picture is watched', 'where_voice_is_silent_s': 2.0},
            {'by_db': -6, 'why': 'it steps back for the last line and stays down', 'moments': [[6.5, 7.0]],
             'to_end': True}]})
        row = out['tracks'][0]
        self.assertNotIn('error', row, row)
        f = row['baked']['file']
        self.assertIn('.mv', Path(f).name)
        plain = self.level(f, 1.0, 2.5)
        self.assertAlmostEqual(self.level(f, 4.0, 5.0) - plain, 8.0, delta=0.6)       # up where nobody speaks
        self.assertAlmostEqual(self.level(f, 8.0, 9.5) - plain, -6.0, delta=0.6)      # down to the end
        rise, dip = row['moves']['moves']
        self.assertEqual(rise['windows'][0][2], 8.0)
        self.assertTrue(dip.get('to_end'))

    def test_two_moves_on_one_moment_and_a_rise_on_the_words_are_refused(self):
        m = {'by_db': -4, 'why': 'it steps back for the plain explanation', 'moments': [[4.0, 5.0]]}
        row = self.bake({'moves': [m, {**m, 'by_db': -2}]})['tracks'][0]
        self.assertIn('do not overlap', row['error'])
        row = self.bake({'moves': [{'by_db': 6, 'why': 'a swell meant to be heard here', 'moments': [[1.0, 2.5]]}]})['tracks'][0]
        self.assertIn('over words', row['error'])
        row = self.bake({'moves': [{'by_db': 3, 'why': 'a swell meant to be heard here', 'moments': [[1.0, 2.5]],
                                    'over_words': True, 'over_words_why': 'the music carries the line on purpose'}]})['tracks'][0]
        self.assertNotIn('error', row, row)

    def test_the_older_lift_still_bakes_as_before(self):
        out = self.bake({'lift': {'by_db': 6, 'why': 'nobody speaks here and it is heard',
                                  'where_voice_is_silent_s': 2.0}})
        row = out['tracks'][0]
        self.assertNotIn('error', row, row)
        self.assertIn('.lift6dB', Path(row['baked']['file']).name)
        self.assertEqual(row['lift']['full_rises'], 1)

    @unittest.skipUnless(HAVE_FFMPEG and 'rubberband' in subprocess.run(['ffmpeg', '-hide_banner', '-filters'],
                                                                        capture_output=True, text=True).stdout,
                         'ffmpeg has no rubberband')
    def test_a_stretched_copy_plays_its_film_length_and_is_named_for_it(self):
        row = self.bake({'tempo': 1.04, 'src_start': 0.0, 'dur': 5.0})['tracks'][0]
        self.assertNotIn('error', row, row)
        f = Path(row['baked']['file'])
        self.assertIn('.tempo1.04', f.name)
        self.assertAlmostEqual(sf.info(str(f)).duration, 5.0, delta=0.05)


class ComposerControls(unittest.TestCase):
    """The music worker's arguments (no model loads) and the gate's checks of a track's controls."""

    def test_the_worker_sends_the_controls_as_asked(self):
        import music_worker as mw
        kw = mw.track_params({'steps': 8}, {'caption': 'c' * 600, 'duration': 30, 'bpm': 92, 'keyscale': 'G major',
                                            'timesignature': 4}, 7)
        self.assertEqual((len(kw['caption']), kw['keyscale'], kw['timesignature'], kw['bpm']), (500, 'G major', '4', 92))
        self.assertEqual((kw['task_type'], kw['seed'], kw['duration']), ('text2music', 7, 30.0))
        self.assertNotIn('instruction', kw)
        cov = mw.track_params({}, {'task': 'cover', 'caption': 'x', 'src_audio': 'a.wav', 'cover_strength': 0.6}, 1)
        self.assertEqual((cov['src_audio'], cov['audio_cover_strength']), ('a.wav', 0.6))
        self.assertNotIn('duration', cov)                     # a cover is as long as its source
        self.assertTrue(cov['instruction'])
        rep = mw.track_params({}, {'task': 'repaint', 'caption': 'x', 'src_audio': 'a.wav', 'repaint_start_s': 10,
                                   'repaint_end_s': -1}, 1)
        self.assertEqual((rep['repainting_start'], rep['repainting_end']), (10.0, -1.0))
        self.assertEqual(mw.track_seeds({'seed': 10, 'takes': 3}), [10, 11, 12])
        self.assertEqual(mw.track_seeds({'takes': [5, 9]}), [5, 9])
        self.assertEqual(mw.take_out('M/T.wav', 11, [10, 11]).name, 'T.s11.wav')
        self.assertEqual(mw.take_out('M/T.wav', 10, [10]).name, 'T.wav')

    def test_the_gate_checks_each_control_before_any_model_loads(self):
        c = core()
        with tempfile.TemporaryDirectory() as td:
            rd = Path(td)
            src = held(rd / '70-edit/video-01/music/T1.wav', 220.0, 2.0)
            other = held(rd / 'loose.wav', 220.0, 2.0)
            save(c.artifact_path(rd, 1, 'music'), {'video': 1, 'tracks': {c._pkey(src): {'beats': ['B01']}}})
            issues = lambda it: ' '.join(c.music_track_problems(rd, 1, it, 1)['issues'])
            self.assertIn('keyscale', issues({'keyscale': 'H major'}))
            self.assertIn('timesignature', issues({'timesignature': 5}))
            self.assertIn('takes', issues({'takes': 5}))
            self.assertIn('takes', issues({'takes': [3, 3]}))
            self.assertIn('needs_src_audio', issues({'task': 'cover'}))
            self.assertIn('not_a_recorded_piece', issues({'task': 'cover', 'src_audio': str(other)}))
            self.assertIn('task_is_one_of', issues({'task': 'remix'}))
            self.assertIn('repaint_start_s', issues({'task': 'repaint', 'src_audio': str(src), 'repaint_start_s': 5,
                                                     'repaint_end_s': 2}))
            ok = c.music_track_problems(rd, 1, {'keyscale': 'F# minor', 'timesignature': 3, 'takes': [1, 2],
                                                'task': 'cover', 'src_audio': str(src), 'cover_strength': 0.6}, 1)
            self.assertEqual(ok['issues'], [])
            self.assertEqual((ok['record']['keyscale'], ok['record']['timesignature'], ok['record']['takes']),
                             ('F# minor', 3, [1, 2]))
            self.assertEqual(ok['record']['src_audio_sha256'], c.file_sha256(src))

    def test_the_tempo_a_take_was_asked_for_is_found_from_its_job(self):
        c = core()
        with tempfile.TemporaryDirectory() as td:
            rd = Path(td)
            save(rd / '70-edit/video-01/music/music-job-2.json',
                 {'tracks': [{'out': 'C:/x/70-edit/video-01/music/T4-solo.wav', 'bpm': 92}]})
            self.assertEqual(c.music_asked_bpm(rd, 1, 'T4-solo.s7401.wav'), 92)
            self.assertEqual(c.music_asked_bpm(rd, 1, 'D:/y/T4-solo.wav'), 92)
            self.assertIsNone(c.music_asked_bpm(rd, 1, 'T4-solo-other.wav'))


class TakesAndBoughtSounds(unittest.TestCase):
    """music-choose and sfx-record: the choice and the purchase on record, in the run."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        sys.path.insert(0, str(ROOT / 'tests'))
        from test_director_kit import make_run
        self.kit = dk.Kit(make_run(self.tmp), 1)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_the_take_placed_is_on_record_with_why_and_the_others_are_kept(self):
        c = core()
        mus = self.kit.edit / 'music'
        a, b = mus / 'T4.s1.wav', mus / 'T4.s2.wav'
        save(c.artifact_path(self.kit.run, 1, 'music'), {'video': 1, 'tracks': {
            c._pkey(a): {'take_of': 'T4.wav', 'seed': 1}, c._pkey(b): {'take_of': 'T4.wav', 'seed': 2},
            c._pkey(mus / 'T1.wav'): {'seed': 3}}})
        with self.assertRaises(dk.KitError):
            dk.choose_take(self.kit, a, 'cleaner')
        with self.assertRaises(dk.KitError):
            dk.choose_take(self.kit, mus / 'T1.wav', 'the only take of its piece, kept')
        res = dk.choose_take(self.kit, a, 'the flute plays alone, the other has a piano under it')
        self.assertEqual(res['over'], [c._pkey(b)])
        rec = json.loads(c.artifact_path(self.kit.run, 1, 'music').read_text(encoding='utf-8'))['tracks']
        self.assertIn('alone', rec[c._pkey(a)]['chosen']['why'])
        self.assertEqual(rec[c._pkey(b)]['not_chosen']['chosen'], c._pkey(a))
        dk.choose_take(self.kit, b, 'chosen again later for a reason of its own')      # a later cut may choose again
        rec = json.loads(c.artifact_path(self.kit.run, 1, 'music').read_text(encoding='utf-8'))['tracks']
        self.assertNotIn('chosen', rec[c._pkey(a)])
        self.assertIn('not_chosen', rec[c._pkey(a)])

    def test_a_bought_sound_goes_into_the_runs_paid_ledger(self):
        c = core()
        f = self.kit.sfx / 'knife.mp3'
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(b'not really an mp3')
        with self.assertRaises(dk.KitError):
            dk.sfx_record(self.kit, f, 'a knife', 100, 60, 'needed')
        res = dk.sfx_record(self.kit, f, 'a door closing in an empty hall', 1000, 960,
                            'nothing local makes a door closing in an empty hall')
        row = json.loads(c.ledger_path(Path(self.kit.run)).read_text(encoding='utf-8').strip().splitlines()[-1])
        self.assertEqual((row['kind'], row['delta'], row['file_sha256']), ('sfx', 40, c.file_sha256(f)))
        self.assertEqual(res['row']['text'], 'a door closing in an empty hall')

    def test_a_synthesised_tone_goes_on_the_music_record_as_part_of_the_score(self):
        c = core()
        f = self.kit.edit / 'music' / 'held-a.wav'
        f.parent.mkdir(parents=True, exist_ok=True)
        dk.tone(f, 2.0, fade_s=0.5)
        beat = str((self.kit.edit_plan.get('beats') or [{}])[0].get('id'))
        with self.assertRaises(dk.KitError):
            dk.tone_record(self.kit, f, [beat], 'a held note')                  # says too little of what it does
        with self.assertRaises(dk.KitError):
            dk.tone_record(self.kit, f, ['B99'], 'one long held note under the quiet stretch, no tune')
        with self.assertRaises(dk.KitError):
            dk.tone_record(self.kit, f.with_name('none.wav'), [beat], 'one long held note under the quiet stretch, no tune')
        dk.tone_record(self.kit, f, [beat], 'one long held note under the quiet stretch, no tune')
        rec = json.loads(c.artifact_path(self.kit.run, 1, 'music').read_text(encoding='utf-8'))['tracks'][c._pkey(f)]
        self.assertEqual((rec['engine'], rec['beats'], rec['file_sha256']), ('synthesised', [beat], c.file_sha256(f)))
        self.assertIn('production_rev', rec)


class ScoreMap(unittest.TestCase):
    """audio_review.score_map on made-up cues and words, and static_core.score_cues on a cut's records."""

    WORDS = [(0.5, 0.9, 'Go', 'L001'), (1.0, 1.4, 'back', 'L001'), (5.0, 5.6, 'Tidy', 'L002'),
             (5.7, 6.3, 'answers.', 'L002'), (20.0, 20.5, 'Later', 'L003')]
    LM = {'T1.wav': {'has_sound': True, 'notes': [[1.0, 1.5], [2.0, 0.5], [3.2, 1.3]], 'phrases': [[0.0, 2.8], [3.0, 5.0]],
                     'air': [[2.8, 3.0, 20.0]], 'breaths': [], 'sound_ends_s': 12.0, 'last_strong_note_s': 11.0}}

    def facts(self, bare=()):
        cues = [{'id': 'walk', 'kind': 'music', 'at': 0.5, 'end': 5.9, 'source': 'T1.wav', 'source_start_s': 0.0,
                 'fade_in_s': 0.1, 'fade_out_s': 0.08, 'motif': 'walk'},
                {'id': 'walk-again', 'kind': 'music', 'at': 21.0, 'end': 30.0, 'source': 'T1.wav',
                 'source_start_s': 2.0, 'fade_in_s': 1.0, 'fade_out_s': 2.0,
                 'moves': [{'by_db': -3, 'windows': [[22, 23]]}]},
                {'id': 'room', 'kind': 'ambience', 'at': 0.0, 'end': 30.0}]
        return ar.score_map(cues, self.WORDS, cuts=[5.85, 21.0], holds=[{'after_line': 'L002', 'from_s': 6.3, 'to_s': 9.0}],
                            key_moments=[{'beat': 'B01', 'at_s': 6.3}], film_s=30.0, landmarks=self.LM, bare=bare)

    def test_each_cue_meets_the_words_cuts_and_silences_it_meets(self):
        f = self.facts()
        self.assertEqual([r['id'] for r in f['cues']], ['walk', 'walk-again'])       # the room is not music
        walk, again = f['cues']
        self.assertEqual(walk['enters']['word'], {'word': 'Go', 'line': 'L001', 'its': 'start', 'offset_s': 0.0})
        self.assertEqual(walk['enters']['edge'], 'heard')
        self.assertEqual(walk['enters']['piece']['where'], 'on a phrase start')
        self.assertEqual(walk['leaves']['inside_word']['word'], 'answers.')          # it stops inside a word
        self.assertEqual(walk['leaves']['cut']['at_s'], 5.85)
        self.assertEqual(walk['leaves']['edge'], 'heard')
        self.assertEqual(again['leaves']['edge'], 'faded')
        self.assertEqual(again['leaves']['fade_begins']['at_s'], 28.0)
        self.assertEqual(again['level_moves'][0]['by_db'], -3)
        # its strongest notes, on the film's clock: both fall between words
        self.assertEqual([(a['at_s'], a.get('in_a_pause')) for a in walk['accents']], [(1.5, True), (3.7, True)])
        self.assertEqual(walk['phrase_ends_s'], [3.3, 5.5])

    def test_the_film_wide_facts(self):
        f = self.facts(bare=[{'from_s': 6.0, 'to_s': 20.0, 'why': 'the answer is left alone with the room'}])
        self.assertEqual(f['held_silences'][0]['music'], [])
        self.assertEqual(f['key_moments'][0]['music'], ['walk'])
        self.assertEqual(list(f['motifs']), ['walk'])
        tw = f['heard_twice'][0]
        self.assertEqual((tw['cues'], tw['same_seconds_of_the_piece'], tw['heard_at_s']),
                         (['walk', 'walk-again'], 3.4, [2.5, 21.0]))
        gap = f['without_music'][0]
        self.assertEqual((gap['from_s'], gap['to_s'], gap['why']), (5.9, 21.0, ['the answer is left alone with the room']))
        self.assertIsNone(self.facts()['without_music'][0]['why'])
        self.assertAlmostEqual(f['music_share_of_runtime'], 0.48, places=2)
        self.assertIn('never a verdict', f['reading'])

    def test_the_cuts_beds_are_read_from_their_placements_or_from_the_levels_they_were_baked_with(self):
        c = core()
        with tempfile.TemporaryDirectory() as td:
            rd = Path(td)
            ed = rd / '70-edit/video-01'
            old = ed / 'music/baked/T1.bed-m20dB.from5s-10s.wav'
            save(ed / 'sound-placements.json', {'beds': [
                {'id': 'old', 'file': str(old), 'at': 3.0, 'end': 13.0, 'kind': 'music'},
                {'id': 'new', 'file': str(ed / 'music/baked/T2.bed-m20dB.wav'), 'at': 20.0, 'end': 30.0,
                 'score': {'source': str(ed / 'music/T2.wav'), 'source_start_s': 1.5, 'tempo': 1.02, 'fade_in_s': 0.5,
                           'fade_out_s': 1.0, 'motif': 'low'}}],
                'bare': [{'from_s': 13.0, 'to_s': 20.0, 'why': 'the guess is made with only the room'}]})
            save(ed / 'bed-levels.json', {'tracks': [{'id': 'old', 'file': str(ed / 'music/T1.wav'),
                                                      'baked': {'file': str(old), 'src_start_s': 5.0, 'fade_in_s': 0.6,
                                                                'fade_out_s': 1.2},
                                                      'lift': {'by_db': 8, 'windows': [[5, 6, 8]], 'why': 'x'}}]})
            sp, cues = c.score_cues(rd, 1)
            self.assertEqual(sp['bare'][0]['why'], 'the guess is made with only the room')
            o, n = cues
            self.assertTrue(o['source'].endswith('T1.wav'))
            self.assertEqual((o['source_start_s'], o['fade_in_s'], o['lift']), (5.0, 0.6, {'by_db': 8, 'windows': [[5, 6, 8]]}))
            self.assertEqual((n['source_start_s'], n['tempo'], n['motif'], n['fade_out_s']), (1.5, 1.02, 'low', 1.0))


class ListeningSheetMusic(unittest.TestCase):
    """The listening sheet asks about the longest stretch without music and the longest stretch heard again."""

    def items(self, **extra):
        facts = {'duration_s': 120.0, 'beds': {'music': {'plays': [[0.0, 30.0], [90.0, 120.0]],
                                                         'none_for_long': [[30.0, 90.0]]}}, **extra}
        return {i['kind']: i for i in ar.listening_items(facts)}

    def test_the_longest_stretch_without_music_is_asked_about_with_its_reason(self):
        it = self.items(bare=[{'from_s': 40.0, 'to_s': 80.0, 'why': 'the test is told with the voice alone'}])['no music']
        self.assertEqual((it['from_s'], it['to_s']), (26.0, 70.0))
        self.assertIn('left without on purpose: the test is told with the voice alone', it['measured'])
        self.assertIn('no reason on record', self.items()['no music']['measured'])

    def test_music_heard_again_is_asked_about_once_it_is_long_enough(self):
        tw = {'cues': ['a', 'b'], 'same_seconds_of_the_piece': 12.0, 'heard_at_s': [5.0, 95.0]}
        it = self.items(heard_twice=[tw])['music heard again']
        self.assertEqual(it['from_s'], 93.0)
        self.assertIn('first heard at 00:05', it['measured'])
        self.assertNotIn('music heard again', self.items(heard_twice=[{**tw, 'same_seconds_of_the_piece': 5.0}]))


@unittest.skipUnless(HAVE_FFMPEG, 'ffmpeg is not installed')
class RebuildCheck(unittest.TestCase):
    """An export against the plain sum of the project's sounds: lined up, level by level and band by band."""

    @classmethod
    def setUpClass(cls):
        cls.t = Path(tempfile.mkdtemp())
        sr = 22050
        cls.narr = voice(cls.t / 'narr.wav', [(0.5, 2.5), (4.5, 7.5)], 8.0, sr=sr, amp=0.3)
        rng = np.random.default_rng(5)
        cls.bed = cls.t / 'bed.wav'
        sf.write(str(cls.bed), (0.05 * rng.standard_normal(8 * sr)).astype('float32'), sr)
        n, b = sf.read(str(cls.narr), dtype='float32')[0], sf.read(str(cls.bed), dtype='float32')[0]
        lag = int(0.02 * sr)
        cls.mix = n + np.concatenate([np.zeros(lag, 'float32'), b[:-lag]])
        cls.tracks = [{'file': str(cls.narr), 'start_s': 0.0, 'end_s': 8.0, 'volume': 1.0},
                      {'file': str(cls.bed), 'start_s': 0.0, 'end_s': 8.0}]
        cls.sr = sr
        # an export plays about 20 ms late: everything here is shifted by that much
        cls.export = cls.t / 'export.wav'
        sf.write(str(cls.export), np.concatenate([np.zeros(lag, 'float32'), n[:-lag]]) + cls.mix - n, sr)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.t, ignore_errors=True)

    def test_an_export_that_plays_the_project_matches_it(self):
        r = ar.rebuild_check(self.export, self.tracks)
        self.assertAlmostEqual(r['lag_s'], 0.02, delta=0.005)
        self.assertLess(abs(r['level_diff_db']['p50']), 0.3, r)
        self.assertEqual(r['blocks_off'], 0, r)
        self.assertIn('Nothing here judges the sound', r['reading'])

    def test_a_missing_sound_and_a_master_gain_show_as_what_they_are(self):
        y, sr = sf.read(str(self.export), dtype='float32')
        gone = y.copy()
        a, b = int(3.0 * sr), int(4.0 * sr)
        gone[a:b] = 0.0                                     # nothing plays there, where only the bed should
        sf.write(str(self.t / 'gone.wav'), gone, sr)
        r = ar.rebuild_check(self.t / 'gone.wav', self.tracks)
        self.assertGreaterEqual(r['blocks_off'], 1, r)
        self.assertTrue(any(2.9 <= t <= 4.0 for t in r['off_at_s']), r)
        sf.write(str(self.t / 'loud.wav'), y * 2.0, sr)
        r = ar.rebuild_check(self.t / 'loud.wav', self.tracks)
        self.assertAlmostEqual(r['level_diff_db']['p50'], 6.02, delta=0.2)          # a master's gain reads as the offset
        self.assertEqual(r['blocks_off'], 0, r)


if __name__ == '__main__':
    unittest.main()
