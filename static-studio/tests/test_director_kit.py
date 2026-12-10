"""The director's kit (scripts/director_kit.py): word-anchored time, the drawn parts, still jobs, framing, sound plans.

A small made-up run in a temp folder; nothing is generated, bought or rendered."""
import contextlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / 'scripts'
sys.path.insert(0, str(SCRIPTS))
import director_kit as dk  # noqa: E402


def put(path, doc):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc), encoding='utf-8')


def make_run(root):
    run = Path(root) / 'run'
    put(run / '40-plans/video-01/script.json', {'lines': [
        {'id': 'L001', 'text': '[quietly] The ground is minus four degrees.'},
        {'id': 'L002', 'text': 'It read one hundred and nineteen of them that day.'}]})
    put(run / '50-audio/video-01/line-times.json', {'lines': [
        {'id': 'L001', 'word_times': [[0.0, 0.2], [0.2, 0.6], [0.6, 0.7], [0.7, 1.0], [1.0, 1.3], [1.3, 1.9]]},
        # the transcript writes "one hundred and nineteen" as one word: seven timed words for ten in the script
        {'id': 'L002', 'word_times': [[2.0, 2.2], [2.2, 2.5], [2.5, 3.3], [3.3, 3.4], [3.4, 3.7], [3.7, 3.9],
                                      [3.9, 4.3]]}]})
    stills = run / '60-visuals/video-01/stills'
    put(run / '60-visuals/video-01/shot-plan.json', {'shots': [
        {'id': 'S001', 'composition': 'place-wide', 'frame_prompt': 'A street.', 'content_note': 'nobody in sight'},
        {'id': 'S002', 'composition': 'section-master', 'frame_prompt': 'A cut.', 'refs': [str(stills / 'S001.png')]},
        {'id': 'S003', 'composition': 'place-wide', 'reuses': 'S001'}]})
    put(run / '60-visuals/video-01/style-lock.json', {'style_prompt': 'Flat ink.'})
    put(run / '70-edit/video-01/edit-plan.json', {
        'holds': [{'at_audio_s': 1.9, 'hold_s': 1.0}], 'edit_duration_s': 8.0,
        'narration_for_edit': {'file': 'narration.mp3'},
        'pauses': [{'after_line': 'L001', 'times_in_edit': {'silence_from_s': 1.9, 'silence_to_s': 2.9,
                                                              'next_line_s': 3.0}}],
        'beats': [{'id': 'B01', 'start_s': 0.0, 'end_s': 2.9}, {'id': 'B02', 'start_s': 2.9, 'end_s': 8.0}],
        'shots': [{'id': 'S001', 'start_s': 0.0, 'end_s': 2.9}, {'id': 'S002', 'start_s': 2.9, 'end_s': 6.0},
                  {'id': 'S003', 'start_s': 6.0, 'end_s': 8.0}]})
    return run


class KitCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.run = make_run(self.tmp)
        self.kit = dk.Kit(self.run, 1)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)


class WordTime(KitCase):
    def test_a_phrase_before_the_hold_keeps_its_time(self):
        self.assertAlmostEqual(self.kit.word_time(1, 'minus four'), 0.7)
        self.assertAlmostEqual(self.kit.word_time('L001', 'minus four', end=True), 1.3)

    def test_a_hold_moves_what_comes_after_it_on_the_edit_clock_only(self):
        self.assertAlmostEqual(self.kit.word_time(2), 3.0)
        self.assertAlmostEqual(self.kit.word_time(2, clock='narration'), 2.0)

    def test_a_phrase_after_a_spoken_figure_is_counted_from_the_end(self):
        # counted from the start, "that day" would fall on the last timed word; from the end it is found
        self.assertAlmostEqual(self.kit.word_time(2, 'that day', rev=True, clock='narration'), 3.7)
        self.assertAlmostEqual(self.kit.word_time(2, 'that day', rev=True), 4.7)

    def test_a_delivery_tag_is_not_a_word(self):
        self.assertEqual(self.kit.text['L001'][0], 'The')

    def test_a_phrase_the_line_does_not_hold_is_refused(self):
        with self.assertRaises(dk.KitError):
            self.kit.word_time(1, 'plus thirty-five')

    def test_a_word_the_transcript_did_not_match_is_timed_between_its_neighbours(self):
        # line-times holds None where a script word found no match (one film had nineteen such lines): a mark
        # set on that word used to stop the builder with a TypeError
        wt = [[0.0, 0.2], None, None, [0.8, 1.0], None]
        self.assertAlmostEqual(dk.Kit._word_s(wt, 1), 0.2)
        self.assertAlmostEqual(dk.Kit._word_s(wt, 2), 0.5)
        self.assertAlmostEqual(dk.Kit._word_s(wt, 2, end=True), 0.8)
        self.assertAlmostEqual(dk.Kit._word_s(wt, 4), 1.0)                 # nothing timed after it: the last word's end
        self.assertAlmostEqual(dk.Kit._word_s([None, [0.4, 0.6]], 0), 0.4)   # nothing timed before it
        self.kit.lines['L001']['word_times'][2] = None                      # "is"
        self.assertAlmostEqual(self.kit.word_time(1, 'is minus'), 0.6)
        self.kit.lines['L001']['word_times'][0] = None
        self.assertAlmostEqual(self.kit.word_time(1), 0.2)                  # the line starts at its first timed word

    def test_the_pause_and_the_beats_of_a_stretch(self):
        self.assertEqual(self.kit.pause(1)['silence_to_s'], 2.9)
        self.assertEqual(self.kit.beats_of(2.0, 3.5), ['B01', 'B02'])
        with self.assertRaises(dk.KitError):
            self.kit.pause(2)

    def test_the_command_line_answers_with_the_time_inside_a_shot(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = dk.main(['word-time', '--run', str(self.run), '--line', 'L002', '--phrase', 'that day', '--rev',
                            '--shot', 'S002'])
        out = json.loads(buf.getvalue())
        self.assertEqual(code, 0)
        self.assertAlmostEqual(out['edit_s'], 4.7)
        self.assertAlmostEqual(out['in_shot_s'], 1.8)


class OverlayParts(KitCase):
    def overlay(self, **kw):
        return dk.Overlay(self.kit, 'S002', **kw)

    def test_a_mark_is_timed_on_its_word_and_kept_inside_the_clip(self):
        d = self.overlay()
        self.assertAlmostEqual(d.at(2, 'that day', rev=True), 1.8)
        self.assertAlmostEqual(d.at(2, 'that day', rev=True, lead=9.0), 0.05)

    def test_a_value_that_stands_from_the_cut_has_no_entrance_and_no_hyphen(self):
        d = self.overlay(value_color=lambda v: '#1F5FA8' if v.startswith('-') else '#F08A1C')
        d.readout([0.7, 0.4], [(0, '-4 °C'), (1.2, '+35 °C')], pin=[0.5, 0.6])
        cards = [e for e in d.el if e['type'] == 'card']
        self.assertEqual(cards[0]['in'], {'kind': 'fade', 'start_s': 0, 'dur_s': 0.03})
        self.assertEqual(cards[0]['lines'], ['–4 °C'])
        self.assertEqual(cards[0]['text_color'], '#1F5FA8')
        self.assertEqual(cards[1]['in']['kind'], 'flip')
        self.assertEqual(cards[1]['text_color'], '#F08A1C')

    def test_a_counted_mark_is_bold_and_can_let_go(self):
        d = self.overlay()
        d.grip(0.5, 0.2, 0.8, 0.3, open_={4: 1.5}, color='#F2EDE2')
        marks = [e for e in d.el if e['id'].startswith('grip')]
        self.assertEqual(len(marks), 10)                       # five marks, each a dark edge under a colour
        self.assertGreaterEqual(min(e['width'] for e in marks), 17.0)
        self.assertEqual([e['out']['kind'] for e in marks if e['id'].startswith('grip4')], ['undraw', 'undraw'])

    def test_with_no_palette_every_mark_is_ink(self):
        d = self.overlay()
        d.cross([0.5, 0.5], 0.2)
        d.bar(0.5, 0.8, 0.05, 2, 0.2)
        self.assertEqual({e.get('stroke', e.get('fill')) for e in d.el if e['type'] == 'mark'}, {'#141414'})
        self.assertEqual({e['fill'] for e in d.el if e['type'] == 'rect'}, {'#141414'})

    def test_the_spec_carries_the_stills_own_move(self):
        put(self.run / '70-edit/video-01/capcut-images.json',
            {'images': [{'shot_id': 'S002', 'scale': [1.1, 1.12], 'x': [0.0, 0.0], 'y': [0.1, 0.1]}]})
        spec = self.overlay().spec()
        self.assertEqual(spec['still_motion'], {'scale': [1.1, 1.12], 'x': [0.0, 0.0], 'y': [0.1, 0.1]})
        self.assertEqual((spec['canvas'], spec['dur_s'], spec['shot']), ('1920x1080', 3.1, 'S002'))

    def test_every_part_is_a_spec_the_drawing_tool_accepts(self):
        d = self.overlay(palette={'main': '#1F5FA8', 'alert': '#F08A1C', 'light': '#A9C8E6'})
        d.tag([0.3, 0.2], 'January', 0.2)
        d.word([0.5, 0.3], 'DRY', 0.4)
        d.hand([0.6, 0.3], 'really?', 0.5)
        e = d.hand([0.6, 0.4], 'about 5 million', 0.6, halo='paper')        # thin handwriting over a busy picture
        self.assertEqual((e['stroke_color'], e['glow']['color']), (d.paper, d.paper))
        d.q([0.8, 0.3], 0.6)
        d.readout([0.7, 0.5], [(0, '-4 °C'), (1.0, '+35 °C')], pin=[0.5, 0.6])
        d.tick([0.2, 0.5], 0.7)
        d.cross([0.25, 0.5], 0.8)
        d.ring([0.4, 0.5], 0.1, 0.1, 0.9)
        d.arrow([[0.1, 0.1], [0.2, 0.2]], 1.0)
        d.line([[0.1, 0.7], [0.4, 0.7]], 1.1)
        d.bracket(0.9, 0.3, 0.6, 1.2, label='10 m')
        d.grip(0.5, 0.2, 0.8, 0.3, open_={4: 1.5})
        d.panel([0.5, 0.5], 0.3, 0.2, 0.1)
        d.bar(0.3, 0.8, 0.04, 3, 1.3, label='CAN HOLD', lose={2: 2.0})
        d.strip(0.1, 0.9, 0.9, 1.4, 2.4)
        d.scale(0.08, 0.3, 0.8, 0.2, marks=[(0.5, '10 m', 0.6)])
        d.wind(0.1, 0.9, 0.4, 0.45, 0.5)
        d.stamp([0.5, 0.6], 'NOT ASSURED', 2.0)
        d.dots([[0.1 + 0.01 * i, 0.9] for i in range(30)], 0.5, 1.0)
        spec = Path(self.tmp) / 'spec.json'
        put(spec, d.spec())
        sheet = Path(self.tmp) / 'sheet.jpg'
        for args in (['texts', '--spec', str(spec)],
                     ['preview', '--spec', str(spec), '--out', str(sheet), '--times', '1.0,2.9', '--width', '240',
                      '--grid']):                              # the renderer itself draws every part, twice
            r = subprocess.run([sys.executable, '-X', 'utf8', str(SCRIPTS / 'draw_tool.py'), *args],
                               capture_output=True, text=True, encoding='utf-8', errors='replace')
            self.assertEqual(r.returncode, 0, (r.stdout + r.stderr)[-800:])
        self.assertTrue(sheet.is_file())

    def test_a_shot_that_is_not_in_the_edit_is_refused(self):
        with self.assertRaises(dk.KitError):
            dk.Overlay(self.kit, 'S099')

    def test_drawings_are_named_in_shot_order(self):
        dr = dk.Drawings(self.kit)

        @dr.draw('S003')
        def _(d):
            d.tag([0.5, 0.2], 'later', 0.2)

        @dr.draw('S001')
        def _(d):
            d.tag([0.5, 0.2], 'first', 0.2)
        self.assertEqual([(n, s) for n, s, _d in dr.build()], [('D01', 'S001'), ('D02', 'S003')])
        self.assertEqual(dr.write(), 2)
        self.assertEqual(json.loads((self.kit.vis / 'drawings' / 'D02.json').read_text(encoding='utf-8'))['shot'],
                         'S003')

    def test_a_drawing_whose_number_moved_is_not_drawn_again(self):
        # a drawing put on an early shot renamed every drawing after it, and each would have been drawn again: most of
        # a minute apiece, 47 of them (2026-11-30)
        import draw_tool as dt
        dr, drawn, quiet = dk.Drawings(self.kit), [], (lambda *a, **k: None)

        def render(*args):                  # what draw_tool's render leaves behind: the clip and its record
            spec_p, out = Path(args[2]), Path(args[4])
            spec = json.loads(spec_p.read_text(encoding='utf-8'))
            out.write_bytes(('clip of ' + spec['shot']).encode())
            still, how = dt.spec_still(spec, spec_p)
            dt.write_record(spec, spec_p, out, dt.spec_sha256(spec), dt.tool_sha256(), still, how, None, (1920, 1080),
                            30.0, 60, 2.0, 1)
            drawn.append(spec['shot'])
            return subprocess.CompletedProcess(args, 0, '', '')
        dr._run = render

        @dr.draw('S003')
        def _(d):
            d.tag([0.5, 0.2], 'later', 0.2)
        dr.write()
        self.assertTrue(dr.render(say=quiet))

        @dr.draw('S001')
        def _(d):
            d.tag([0.5, 0.2], 'first', 0.2)
        dr.write()
        self.assertTrue(dr.render(say=quiet))
        self.assertEqual(drawn, ['S003', 'S001'])           # S003, now D02, was not drawn a second time
        ddir = self.kit.vis / 'drawings'
        self.assertEqual((ddir / 'D02.mov').read_bytes(), b'clip of S003')
        rec = json.loads((ddir / 'D02.render-record.json').read_text(encoding='utf-8'))
        self.assertEqual((rec['shot'], rec['out_rel'], rec['out_sha256']), ('S003', 'D02.mov', dt.file_sha256(ddir / 'D02.mov')))
        self.assertTrue(dr.render(say=quiet, reuse=False))
        self.assertEqual(drawn, ['S003', 'S001', 'S001', 'S003'])


class DrawnExplanations(KitCase):
    """Real drawings as a family of their own (2026-12-06): a picture of the film placed and uncovered, vector shapes
    drawn and filled, one outline becoming another, and the builders for a chain, a time line and a comparison."""

    def setUp(self):
        super().setUp()
        put(self.run / 'state.json', {'schema': 'test'})                       # a run: its files may be drawn with
        self.still = self.kit.vis / 'stills' / 'S001.png'
        self.still.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', '-f', 'lavfi', '-i', 'testsrc2=s=192x108:r=1',
                        '-frames:v', '1', str(self.still)], check=True)

    def overlay(self, **kw):
        return dk.Overlay(self.kit, 'S002', **kw)

    def tool(self, *args):
        return subprocess.run([sys.executable, '-X', 'utf8', str(SCRIPTS / 'draw_tool.py'), *[str(a) for a in args]],
                              capture_output=True, text=True, encoding='utf-8', errors='replace')

    def test_every_new_part_is_a_spec_the_drawing_tool_draws(self):
        d = self.overlay(palette={'main': '#1F5FA8', 'alert': '#F08A1C'})
        d.picture('S001', [0.5, 0.5], 0.2, w=0.5, enter=d.reveal(0.2, 0.8, 'paint', passes=3, soft=0.2))
        d.picture('S001', [0.2, 0.2], 0.4, h=0.2, crop=[0.0, 0.0, 0.5, 0.5], radius=0.01, until=2.6)
        d.shape([0.3, 0.4], 0.3, path='M0 0 L10 0 L10 10 Z', w=0.2, fill='#1F5FA8', fill_at=1.0)
        d.shape([0.3, 0.7], 0.3, paths=[{'d': 'M0 0 H10 V4 H0 Z', 'fill': '#F08A1C'}, {'d': 'M2 4 V8'}],
                viewbox=[0, 0, 10, 10], h=0.15, order='long_first')
        d.morph([0.7, 0.4], 'M0 0 L10 0 L10 10 Z', [[0, 0], [10, 0], [10, 10], [0, 10]], 0.5, viewbox=[0, 0, 10, 10], w=0.2)
        d.group(lambda g: (g.tag([0.7, 0.75], 'TOGETHER', 0.4), g.arrow([[0.6, 0.8], [0.8, 0.8]], 0.5)),
                enter=d.reveal(0.4, 0.6, 'wipe', **{'from': 'left'}))
        d.flow([('ORE', 0.2), ('STEEL', 0.9), ('CASE', 1.6)], y=0.9)
        d.timeline([(1974, '1974', 0.3), (1983, '1983', 1.2), (1989, '1989', 2.0)], y=0.6)
        d.compare([('A', 3, 0.3), ('B', 9, 1.0)], unit=' kg', base=0.5, top=0.2, x0=0.75, x1=0.9)
        d.counter([0.5, 0.12], 0, 341, 0.3, 1.2, suffix=' m')
        ddir = self.kit.vis / 'drawings'
        spec_p = ddir / 'D01.json'
        put(spec_p, d.spec(ddir))
        spec = json.loads(spec_p.read_text(encoding='utf-8'))
        # a file of the run is named from the spec's own folder, so a copy of the run still finds it
        self.assertEqual([e['file'] for e in spec['elements'] if e['type'] == 'image'], ['../stills/S001.png'] * 2)
        self.assertEqual({e['type'] for e in spec['elements']} >= {'image', 'shape', 'morph', 'group', 'counter'}, True)
        said = self.tool('check', '--spec', spec_p)
        self.assertEqual(said.returncode, 0, (said.stdout + said.stderr)[-800:])
        sheet = Path(self.tmp) / 'sheet.jpg'
        drawn = self.tool('preview', '--spec', spec_p, '--bg', self.still, '--out', sheet, '--times', '0.6,1.4,2.9',
                          '--width', '240')
        self.assertEqual(drawn.returncode, 0, (drawn.stdout + drawn.stderr)[-800:])
        self.assertTrue(sheet.is_file())

    def test_only_a_file_of_the_run_is_placed_in_a_drawing(self):
        outside = Path(self.tmp) / 'a-logo-from-somewhere.png'
        shutil.copy2(self.still, outside)
        d = self.overlay()
        with self.assertRaises(dk.KitError) as e:
            d.picture(str(outside), [0.5, 0.5], 0.2, w=0.3)
        self.assertIn('only files of its own run', str(e.exception))
        with self.assertRaises(dk.KitError):
            d.shape([0.5, 0.5], 0.2)                           # one of svg, path or paths

    def test_a_comparison_is_drawn_to_one_scale_and_a_chain_in_the_order_it_is_told(self):
        d = self.overlay()
        d.compare([('SMALL', 3, 0.3), ('LARGE', 9, 1.0)], base=0.8, top=0.2)
        bars = [e for e in d.el if e['type'] == 'rect']
        self.assertAlmostEqual(bars[1]['h'] / bars[0]['h'], 3.0)               # never larger than its number
        self.assertAlmostEqual(bars[1]['center'][1] - bars[1]['h'] / 2, 0.2)   # the largest reaches the top
        self.assertEqual([b['in']['from'] for b in bars], ['bottom', 'bottom'])  # each rises from the base line
        d = self.overlay()
        d.flow([('ORE', 0.2), ('STEEL', 0.9), ('CASE', 1.6)])
        tags = [e for e in d.el if e['type'] == 'text']
        arrows = [e for e in d.el if e['type'] == 'arrow']
        self.assertEqual([t['text'] for t in tags], ['ORE', 'STEEL', 'CASE'])
        self.assertEqual(len(arrows), 2)
        self.assertTrue(all(0.2 < a['in']['start_s'] < t['in']['start_s'] + 0.01 for a, t in zip(arrows, tags[1:])))
        d = self.overlay()
        d.timeline([(1974, 'first', 0.3), (1989, 'last', 2.0), (1979, 'between', 1.0)], x0=0.1, x1=0.9)
        xs = {e['text']: e['at'][0] for e in d.el if e['type'] == 'text'}
        self.assertAlmostEqual(xs['first'], 0.1)
        self.assertAlmostEqual(xs['last'], 0.9)
        self.assertAlmostEqual(xs['between'], 0.1 + 0.8 * 5 / 15)              # placed to scale, not evenly

    def test_a_clip_is_drawn_again_once_a_picture_it_shows_has_changed(self):
        import draw_tool as dt
        dr, drawn, quiet = dk.Drawings(self.kit), [], (lambda *a, **k: None)

        def render(*args):                  # what draw_tool's render leaves behind: the clip and its record
            spec_p, out = Path(args[2]), Path(args[4])
            spec = json.loads(spec_p.read_text(encoding='utf-8'))
            out.write_bytes(('clip of ' + spec['shot']).encode())
            still, how = dt.spec_still(spec, spec_p)
            dt.write_record(spec, spec_p, out, dt.spec_sha256(spec), dt.tool_sha256(), still, how, None, (1920, 1080),
                            30.0, 60, 2.0, 1)
            drawn.append(spec['shot'])
            return subprocess.CompletedProcess(args, 0, '', '')
        dr._run = render

        @dr.draw('S002')
        def _(d):
            d.picture('S001', [0.5, 0.5], 0.2, w=0.4)
        dr.write()
        self.assertTrue(dr.render(say=quiet))
        self.assertTrue(dr.render(say=quiet))
        self.assertEqual(drawn, ['S002'])                      # the same drawing of the same picture: reused
        subprocess.run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', '-f', 'lavfi', '-i',
                        'testsrc2=s=192x108:r=1,hue=h=90', '-frames:v', '1', str(self.still)], check=True)
        self.assertTrue(dr.render(say=quiet))
        self.assertEqual(drawn, ['S002', 'S002'])              # the picture it shows was made again: so is the drawing


class StillJobs(KitCase):
    def test_one_job_per_still_with_the_look_and_a_diagram_drawn_direct(self):
        st = dk.Stills(self.kit, python_cmd='none.cmd', root='none')
        self.assertEqual(st.write_jobs(), 2)                   # S003 returns to S001: no still of its own
        a = json.loads((self.kit.vis / 'jobs' / 'still-S001.json').read_text(encoding='utf-8'))
        b = json.loads((self.kit.vis / 'jobs' / 'still-S002.json').read_text(encoding='utf-8'))
        self.assertEqual((a['op'], a['purpose'], len(a['images'])), ('generate', 'shots', 1))
        self.assertEqual(a['images'][0]['prompt'], 'A street. Flat ink.')
        self.assertEqual(a['images'][0]['content_note'], 'nobody in sight')
        self.assertTrue(a['images'][0]['upsample'])
        self.assertFalse(b['images'][0]['upsample'])           # a section is drawn straight from its prompt
        self.assertEqual(b['images'][0]['refs'], [str(self.kit.vis / 'stills' / 'S001.png')])
        self.assertNotEqual(a['images'][0]['seed'], b['images'][0]['seed'])

    def test_a_run_named_from_the_working_folder_writes_jobs_any_worker_can_open(self):
        here = os.getcwd()
        os.chdir(self.tmp)
        try:
            kit = dk.Kit(os.path.relpath(self.run, self.tmp), 1)
            dk.Stills(kit, python_cmd='none.cmd', root='none').write_jobs()
        finally:
            os.chdir(here)
        a = json.loads((self.kit.vis / 'jobs' / 'still-S001.json').read_text(encoding='utf-8'))
        self.assertTrue(Path(a['run']).is_absolute())
        self.assertEqual(os.path.normcase(a['images'][0]['out']),
                         os.path.normcase(str(self.kit.vis / 'stills' / 'S001.png')))

    def test_overrides_reach_one_still_or_every_job(self):
        put(self.kit.vis / 'jobs' / 'overrides.json', {'S002': {'seed': 11, 'upsample': True},
                                                       '_job': {'reserve_vram_gb': 8}})
        dk.Stills(self.kit, python_cmd='none.cmd', root='none').write_jobs()
        b = json.loads((self.kit.vis / 'jobs' / 'still-S002.json').read_text(encoding='utf-8'))
        self.assertEqual((b['images'][0]['seed'], b['images'][0]['upsample'], b['reserve_vram_gb']), (11, True, 8))

    def test_a_still_waits_for_the_still_it_is_made_from(self):
        st = dk.Stills(self.kit, python_cmd='none.cmd', root='none')
        self.assertEqual(st.todo(), ['S001', 'S002'])
        (self.kit.vis / 'stills').mkdir(parents=True, exist_ok=True)
        (self.kit.vis / 'stills' / 'S001.png').write_bytes(b'x')
        self.assertEqual(st.todo(), ['S002'])
        self.assertEqual(st.status(), (['S001'], {'S002': 'no picture'}))

    def test_a_still_from_an_older_prompt_or_reference_is_drawn_again(self):
        # stills status used to count a still as made whenever its file existed: a prompt rewritten after its picture
        # was drawn, and the picture drawn from that one, were never drawn again (one film's fix round)
        import hashlib
        stills = self.kit.vis / 'stills'
        stills.mkdir(parents=True, exist_ok=True)
        (stills / 'S001.png').write_bytes(b'street')
        (stills / 'S002.png').write_bytes(b'cut')

        def sha(b):
            return hashlib.sha256(b).hexdigest()

        def prompt_sha(text):
            return sha(' '.join(text.lower().split()).encode('utf-8'))
        put(self.kit.vis / 'stills-provenance.json', {'images': {
            str(stills / 'S001.png'): {'shot_id': 'S001', 'made_at': '2026-11-30T10:00:00',
                                       'frame_prompt_sha256': prompt_sha('A street.')},
            str(stills / 'S002.png'): {'shot_id': 'S002', 'made_at': '2026-11-30T10:01:00',
                                       'frame_prompt_sha256': prompt_sha('A cut.'),
                                       'refs': [{'file': str(stills / 'S001.png'), 'sha256': sha(b'street')}]}}})
        st = dk.Stills(self.kit, python_cmd='none.cmd', root='none')
        self.assertEqual(st.state(), {'S001': 'made', 'S002': 'made'})
        self.assertEqual(st.todo(), [])
        # the picture a still was drawn from has changed since: that still is drawn again
        (stills / 'S001.png').write_bytes(b'street, redrawn')
        self.assertEqual(st.state(), {'S001': 'made', 'S002': 'older reference'})
        self.assertEqual(st.todo(), ['S002'])
        (stills / 'S001.png').write_bytes(b'street')
        # a prompt rewritten after its picture was drawn: that still, then the one drawn from it
        plan = json.loads((self.kit.vis / 'shot-plan.json').read_text(encoding='utf-8'))
        plan['shots'][0]['frame_prompt'] = 'A street at night.'
        put(self.kit.vis / 'shot-plan.json', plan)
        st = dk.Stills(dk.Kit(self.run, 1), python_cmd='none.cmd', root='none')
        self.assertEqual(st.state(), {'S001': 'older prompt', 'S002': 'older reference'})
        self.assertEqual(st.todo(), ['S001', 'S002'])
        self.assertEqual(st.status(), ([], {'S001': 'older prompt', 'S002': 'older reference'}))

    def test_a_still_made_from_a_later_shots_still_is_drawn_after_it(self):
        # a change built from its end: the stem that turns up is drawn whole, and the picture before it is made from
        # that one by taking the growth away
        stills = self.kit.vis / 'stills'
        put(self.kit.vis / 'shot-plan.json', {'shots': [
            {'id': 'S001', 'composition': 'section', 'frame_prompt': 'The stem stops short.',
             'refs': [str(stills / 'S002.png')]},
            {'id': 'S002', 'composition': 'section', 'frame_prompt': 'A stem that turns up.'},
            {'id': 'S003', 'composition': 'section', 'frame_prompt': 'A potato at its tip.',
             'refs': [str(stills / 'S001.png')]}]})
        st = dk.Stills(dk.Kit(self.run, 1), python_cmd='none.cmd', root='none')
        self.assertEqual(st.todo(), ['S002', 'S001', 'S003'])
        self.assertEqual(st.todo(1), ['S002'])
        stills.mkdir(parents=True, exist_ok=True)
        (stills / 'S002.png').write_bytes(b'x')
        self.assertEqual(st.todo(), ['S001', 'S003'])

    def test_a_family_follows_the_whole_chain_of_pictures_made_from_pictures(self):
        stills = self.kit.vis / 'stills'
        put(self.kit.vis / 'shot-plan.json', {'shots': [
            {'id': 'S001', 'frame_prompt': 'The stem stops short.', 'refs': [str(stills / 'S002.png')]},
            {'id': 'S002', 'frame_prompt': 'A stem that turns up.'},
            {'id': 'S003', 'frame_prompt': 'A potato at its tip.', 'refs': [str(stills / 'S001.png')]},
            {'id': 'S004', 'frame_prompt': 'From a picture that is no shot.', 'refs': [str(stills / 'elsewhere.png')]}]})
        kit = dk.Kit(self.run, 1)
        self.assertEqual([kit.root_of(s) for s in ('S001', 'S002', 'S003', 'S004')],
                         ['S002', 'S002', 'S002', 'elsewhere'])

    def test_a_still_without_a_job_file_is_refused(self):
        with self.assertRaises(dk.KitError):
            dk.Stills(self.kit, python_cmd='none.cmd', root='none').run_one('S001')


class MotionPilot(KitCase):
    def test_a_pilot_whose_worker_died_says_why(self):
        # a motion pilot came back {"ok": false, "error": null}: the worker's exit code and its last words were
        # thrown away, so nothing said why the take failed (the same job then worked when run by hand)
        import types
        clips = dk.Clips(self.kit, python_cmd='none.cmd', root='none')
        died = types.SimpleNamespace(returncode=3, stdout='', stderr='loading...\nmemory guard: over the limit, stopped')
        clips._worker = lambda job, guarded=True: (died, {})
        out = clips.pilot('clock', self.kit.vis / 'stills' / 'S001.png', 'The hands turn.', say=lambda *a, **k: None)
        self.assertFalse(out['ok'])
        self.assertEqual(out['exit'], 3)
        self.assertIn('memory guard', out['stderr_tail'])
        self.assertIsNone(out['stdout_tail'])
        self.assertTrue((self.kit.vis / 'pilots' / 'clock.json').is_file())     # the job stays, to be run again

    def test_a_take_that_continues_another_starts_on_its_last_frame(self):
        # The owner's rule (2026-12-06): takes of one continuous scene are connected. The kit cuts the source take's real
        # last frame out, makes the continuing take wait for its source, and makes it again when the source is made again.
        import subprocess
        stills = self.kit.vis / 'stills'
        words = 'The camera glides slowly forward over the flat roofs while the dust drifts.'
        put(self.kit.vis / 'shot-plan.json', {'shots': [
            {'id': 'S001', 'frame_prompt': 'Roofs.', 'medium': 'clip', 'motion': {'prompt': words, 'seconds': 4}},
            {'id': 'S002', 'frame_prompt': 'A tower.', 'medium': 'clip',
             'motion': {'prompt': words, 'seconds': 4, 'mode': 'flf', 'start_from': 'S001'}}]})
        self.kit = dk.Kit(self.run, 1)
        clips = dk.Clips(self.kit, python_cmd='none.cmd', root='none')
        for sid in ('S001', 'S002'):
            (stills / f'{sid}.png').parent.mkdir(parents=True, exist_ok=True)
            (stills / f'{sid}.png').write_bytes(b'png')
        self.assertEqual(clips.todo(), ['S001'])                          # S002 waits for the take it continues
        with self.assertRaises(dk.KitError):
            clips.start_frame('S002')
        raw = self.kit.vis / 'clips' / 'raw' / 'S001.a.mp4'
        raw.parent.mkdir(parents=True, exist_ok=True)
        # a take whose frames count up in brightness: the last frame is the brightest
        subprocess.run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', '-f', 'lavfi', '-i',
                        "color=c=black:s=64x36:r=30,geq=lum='min(255,N*8)':cb=128:cr=128", '-t', '1', '-pix_fmt', 'yuv420p', str(raw)],
                       check=True)
        sc = dk._core()
        rec = {'raw': str(raw), 'motion_sha256': sc.motion_sha(self.kit.plan['S001'])}
        put(self.kit.vis / 'clips-provenance.json', {'video': 1, 'clips': {sc._pkey(sc.clip_path(self.run, 1, 'S001')): rec}})
        frame = clips.start_frame('S002')
        from PIL import Image
        self.assertGreater(Image.open(frame).convert('L').getpixel((5, 5)), 228)     # the last frame (232), not one before it (224)
        doc = json.loads(frame.with_suffix('.json').read_text(encoding='utf-8'))
        self.assertEqual(doc['source_raw_sha256'], dk._file_sha(raw))
        self.assertEqual(clips.start_frame('S002'), frame)                 # the same take: not cut again
        self.assertEqual(clips.write_jobs(), ['S001', 'S002'])
        job = json.loads((clips.jobs / 'clip-S002.json').read_text(encoding='utf-8'))['clips'][0]
        self.assertEqual((job['mode'], job['image'], job['end_image']),
                         ('flf', str(frame), str(stills / 'S002.png')))     # starts on the last frame, ends on its own still
        job1 = json.loads((clips.jobs / 'clip-S001.json').read_text(encoding='utf-8'))['clips'][0]
        self.assertEqual(job1['image'], str(stills / 'S001.png'))
        # S002 made from this take; then the source is made again: S002 follows an older take
        put(self.kit.vis / 'clips-provenance.json', {'video': 1, 'clips': {
            sc._pkey(sc.clip_path(self.run, 1, 'S001')): rec,
            sc._pkey(sc.clip_path(self.run, 1, 'S002')): {'raw': str(raw), 'motion_sha256': sc.motion_sha(self.kit.plan['S002']),
                                                           'start_take_sha256': dk._file_sha(raw)}}})
        self.assertNotEqual(clips.state()['S002'], 'older start')
        raw.write_bytes(raw.read_bytes() + b'x')                           # another take of S001
        self.assertEqual(clips.state()['S002'], 'older start')
        self.assertIn('S002', clips.todo())

    def test_a_refused_or_stopped_take_says_what_to_do(self):
        # a take was refused because its job still asked for the seconds the plan had before, and another was stopped by
        # the memory guard: both came back with only a code name or the guard's words (2026-11-30)
        import types
        clips = dk.Clips(self.kit, python_cmd='none.cmd', root='none')
        (self.kit.vis / 'jobs').mkdir(parents=True, exist_ok=True)
        (self.kit.vis / 'jobs' / 'clip-S001.json').write_text('{}', encoding='utf-8')
        quiet = lambda *a, **k: None
        refused = types.SimpleNamespace(returncode=2, stdout='', stderr='')
        clips._worker = lambda job, guarded=True: (refused, {
            'ok': False, 'issues': ['item_1_mode_seconds_or_fps_differ_from_shot_S001_motion']})
        self.assertFalse(clips.run_one('S001', say=quiet))
        stopped = types.SimpleNamespace(returncode=1, stdout='', stderr='[memguard] STOPPED the app to protect Windows')
        clips._worker = lambda job, guarded=True: (stopped, {})
        self.assertFalse(clips.run_one('S001', say=quiet))
        recs = [json.loads(x) for x in (self.kit.vis / 'jobs' / 'clip-runs.jsonl').read_text(encoding='utf-8').splitlines()]
        self.assertIn('clip-jobs', recs[0]['fix'])
        self.assertIn('fewer seconds', recs[1]['fix'])


class FramingRows(KitCase):
    def picture(self, border=0, line=False, pale_top=0):
        from PIL import Image, ImageDraw
        im = Image.new('RGB', (1920, 1088), (120, 130, 140))
        d = ImageDraw.Draw(im)
        if border:
            for box in ((0, 0, 1919, border - 1), (0, 1088 - border, 1919, 1087), (0, 0, border - 1, 1087),
                        (1920 - border, 0, 1919, 1087)):
                d.rectangle(box, fill=(242, 237, 226))
            if line:
                d.rectangle((border, border, 1919 - border, 1087 - border), outline=(20, 20, 20), width=2)
        if pale_top:
            d.rectangle((0, 0, 1919, pale_top - 1), fill=(240, 240, 240))
        return im

    def test_a_paper_border_and_its_frame_line_are_measured(self):
        self.assertEqual(dk.margin(self.picture(border=12), 'top'), 12)
        self.assertEqual(dk.margin(self.picture(border=12, line=True), 'left'), 16)
        self.assertEqual(dk.margin(self.picture(), 'bottom'), 0)

    def test_a_deep_pale_edge_is_the_picture_not_a_margin(self):
        self.assertEqual(dk.margin(self.picture(pale_top=140), 'top'), 0)       # snow, a pale sky

    def test_the_y_that_puts_a_band_under_the_frame(self):
        self.assertAlmostEqual(dk.hide_band_y(0.75, 1.36), -0.32)
        self.assertAlmostEqual(dk.hide_band_y(0.6, 1.1), -0.1)                  # never past the picture's own edge

    def test_a_family_shares_one_framing_a_variant_dissolves_and_a_hand_setting_wins(self):
        fr = dk.Framing(self.kit, overrides={'S003': {'scale': [1.2, 1.2], 'x': [0.0, 0.0], 'y': [-0.1, -0.1]}})
        crop = {'S001': {'min_scale': 1.06}, 'S002': {'min_scale': 1.02}}
        rows = fr.rows(crop, lambda i: dk.held(i) if i['has_drawing'] else dk.breathe(i, 0.02), drawn={'S002'})
        self.assertEqual(rows[0]['scale'], [1.06, 1.08])
        self.assertEqual((rows[1]['scale'], rows[1]['kind']), ([1.06, 1.06], 'held'))   # the family's largest need
        self.assertEqual((rows[1].get('transition'), rows[1].get('trans_s')), ('mix', 0.5))
        self.assertEqual((rows[2]['kind'], rows[2]['y']), ('set by hand', [-0.1, -0.1]))
        self.assertEqual([r['image'] for r in rows], [1, 2, 3])
        fr.write(crop, rows)
        self.assertEqual(self.kit.frame_of('S001'), {'scale': [1.06, 1.08], 'x': [0.0, 0.0], 'y': [0.0, 0.0]})


class SoundPlan(KitCase):
    def test_a_cue_is_placed_on_a_word_and_each_placement_is_its_own_copy(self):
        so = dk.Sound(self.kit)
        so.bed('wind', 'wind.wav', 0.0, so.S('S002'), 20, 'the open street', kind='ambience',
               lift={'by_db': 6, 'why': 'alone in the silence', 'moments': [[1.9, 2.9]]}, high_cut=6000, bands=[30, 24])
        so.fx('flip-1', 'flip.mp3', so.W(2, 'that day', rev=True), 11, 'the read-out flips')
        so.fx('flip-2', 'flip.mp3', 6.0, 11, 'it flips again')
        so.fx('flip-3', 'flip.mp3', 7.0, 6, 'and louder', dur=0.5, fade_out=0.1, words=12)
        so.bed('theme', 'theme.wav', 1.0, 2.0, 20, 'the theme under the voice', words=False,
               words_why='it carries the last words of the part over the voice')
        beds, sfx = so.plan_docs()
        # each bed says what it is (bed-levels starts music 19 dB under the voice and any other bed 15: the sound
        # standard, manual 05); an EQ and the step-back's own targets go into the plan only when the cue asks
        self.assertEqual([t['kind'] for t in beds['tracks']], ['ambience', 'music'])
        self.assertFalse(any('low_cut' in t or 'low_cut_hz' in t for t in beds['tracks']))
        self.assertEqual((beds['tracks'][0]['high_cut_hz'], beds['tracks'][0]['bands']), (6000, [30, 24]))
        self.assertFalse(any(k in beds['tracks'][1] for k in ('high_cut_hz', 'bands', 'standard_why')))
        self.assertFalse(any(k in t for t in beds['tracks'] for k in ('high_cut', 'standard_why')))
        self.assertEqual(beds['narration'], 'narration.mp3')
        self.assertEqual((beds['tracks'][0]['dur'], beds['tracks'][0]['under_speech_db']), (2.9, 20))
        self.assertIn('lift', beds['tracks'][0])
        # a bed is levelled by its body and held under the words by its own level unless the plan says otherwise
        self.assertNotIn('basis', beds['tracks'][0])
        self.assertNotIn('under_words_db', beds['tracks'][0])
        self.assertEqual((beds['tracks'][1]['under_words_db'], beds['tracks'][1]['under_words_why']),
                         (False, 'it carries the last words of the part over the voice'))
        # a single sound: by its loudest moment, one copy per placement (each is held under its own words)
        self.assertEqual([t['id'] for t in sfx['tracks']], ['flip-1', 'flip-2', 'flip-3'])
        self.assertEqual([f['baked_as'] for f in so.sounds], ['flip-1', 'flip-2', 'flip-3'])
        self.assertEqual([t['at'] for t in sfx['tracks']], [4.7, 6.0, 7.0])
        self.assertEqual({t['basis'] for t in sfx['tracks']}, {'loudest'})
        self.assertEqual([t.get('under_words_db') for t in sfx['tracks']], [None, None, 12])
        self.assertEqual(so.sounds[0]['at'], 4.7)
        self.assertEqual(Path(so.sounds[0]['file']), self.kit.sfx / 'flip.mp3')
        so.plans()
        self.assertTrue((self.kit.edit / 'bed-plan.json').is_file() and (self.kit.edit / 'sfx-plan.json').is_file())

    def test_the_placements_record_the_edit_clock_they_were_read_from(self):
        # seconds read off the edit plan are right only on that plan's clock: capcut-build compares this record
        so = dk.Sound(self.kit)
        so.bed('wind', 'wind.wav', 0.0, so.S('S002'), 20, 'the open street', kind='ambience')
        so.fx('flip-1', 'flip.mp3', 6.0, 11, 'the read-out flips')
        baked = {'tracks': [{'id': 'wind', 'baked': {'file': 'wind.baked.wav'}},
                            {'id': 'flip-1', 'baked': {'file': 'flip.baked.wav'}}]}
        so._levels = lambda plan, bake, out: baked
        real_seconds = dk.media_seconds
        dk.media_seconds = lambda f: 0.5
        try:
            out = so.bake(say=lambda *a, **k: None)
        finally:
            dk.media_seconds = real_seconds
        stamp = out['placed_on_edit']
        self.assertEqual(stamp['timing_sha256'], dk._core().edit_timing_sha(self.kit.edit_plan))
        written = json.loads((self.kit.edit / 'sound-placements.json').read_text(encoding='utf-8'))
        self.assertEqual(written['placed_on_edit'], stamp)
        self.assertEqual([b['id'] for b in written['beds']], ['wind'])


@unittest.skipUnless(shutil.which('ffmpeg'), 'ffmpeg is not installed')
class HeldTone(unittest.TestCase):
    def test_the_synthesised_tone_can_be_played_by_a_small_speaker(self):
        import audio_review as ar
        tmp = tempfile.mkdtemp()
        try:
            f = Path(tmp) / 'tone.wav'
            self.assertAlmostEqual(dk.tone(f, 6), 6.0, places=1)
            self.assertGreater(ar.small_speaker_share(f), ar.SMALL_SPEAKER_SHARE)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


@unittest.skipUnless(shutil.which('ffmpeg'), 'ffmpeg is not installed')
class SoundLook(unittest.TestCase):
    def test_a_moving_air_reads_as_noise_and_a_held_note_as_pitched(self):
        tmp = tempfile.mkdtemp()
        try:
            wind, note = Path(tmp) / 'air.wav', Path(tmp) / 'note.wav'
            self.assertAlmostEqual(dk.air(wind, 6), 6.0, places=1)
            dk.tone(note, 6)
            a, b = dk.sound_look(wind), dk.sound_look(note)
            self.assertEqual((a['has_sound'], len(a['level_db_each_second'])), (True, 6))
            self.assertLess(a['pitched']['share_of_frames_pitched'], 0.1)
            self.assertGreater(b['pitched']['share_of_frames_pitched'], 0.9)
            self.assertGreater(a['energy_share']['1000-4000 Hz'], b['energy_share']['1000-4000 Hz'])
            self.assertGreater(a['phone_loss_db'], -1.0)                      # air: a phone plays nearly all of it
            self.assertLess(b['phone_loss_db'], -6.0)                         # a tone built on 55 and 110 Hz: little
            self.assertAlmostEqual(sum(a['energy_share'].values()), 1.0, places=1)
            (Path(tmp) / 'empty.wav').write_bytes(b'')
            self.assertEqual(dk.sound_look(Path(tmp) / 'empty.wav')['has_sound'], False)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


def tone_wav(path, seconds, freq=220):
    path.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i',
                    f'sine=frequency={freq}:sample_rate=48000:duration={seconds}', str(path)], check=True)


def moving_take(path, seconds=3.0, fps=30, size='320x180'):
    path.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', f'testsrc2=size={size}:rate={fps}:duration={seconds}',
                    '-pix_fmt', 'yuv420p', str(path)], check=True)


def frame_rgb(film, t):
    """The mean colour of the film's frame at t, and its pixels (small)."""
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-ss', f'{t:.3f}', '-i', str(film), '-frames:v', '1', '-vf', 'scale=32:18',
                          '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], capture_output=True, check=True).stdout
    px = [tuple(raw[i:i + 3]) for i in range(0, len(raw) - 2, 3)]
    return tuple(sum(p[i] for p in px) / len(px) for i in range(3)), px


def film_facts(film):
    p = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'stream=codec_type,width,height:format=duration',
                        '-of', 'json', str(film)], capture_output=True, text=True, check=True)
    return json.loads(p.stdout)


class TheOpeningProved(unittest.TestCase):
    """director_kit.animatic: a stretch of the film as a small preview with its watch sheets, cut on the measured lines
    before the edit is timed and on the edit plan after it; and picture_read, the pictures alone for one fresh reader.
    A made-up run: a tone for the voice, flat pictures, a test pattern for the take."""

    def setUp(self):
        from PIL import Image
        import static_core as sc
        self.tmp = tempfile.mkdtemp()
        run = self.run = Path(self.tmp) / 'run'
        put(run / '40-plans/video-01/script.json', {'language': 'en', 'lines': [
            {'id': 'L001', 'text': 'The ground here never thaws.'},
            {'id': 'L002', 'text': '[quietly] Then one summer it did.'},
            {'id': 'L003', 'text': 'Nobody had planned for water.'},
            {'id': 'L004', 'text': 'This line is not recorded yet.'}]})
        # the first recorded part only: three lines measured, the fourth not yet
        put(run / '50-audio/video-01/line-times.json', {'complete': False, 'lines': [
            {'id': 'L001', 'index': 1, 'start_s': 0.0, 'end_s': 1.8, 'gap_basis': 'audio', 'gap_span_s': [1.8, 2.2],
             'gap_insert_at_s': 2.0, 'word_times': [[0.0, 0.3], [0.3, 0.7], [0.7, 1.0], [1.0, 1.4], [1.4, 1.8]]},
            {'id': 'L002', 'index': 2, 'start_s': 2.2, 'end_s': 4.4, 'gap_basis': 'whisper',
             'word_times': [[2.2, 2.6], [2.6, 3.0], [3.0, 3.5], [3.5, 3.9], [3.9, 4.4]]},
            {'id': 'L003', 'index': 3, 'start_s': 5.0, 'end_s': 6.9,
             'word_times': [[5.0, 5.4], [5.4, 5.8], [5.8, 6.2], [6.2, 6.6], [6.6, 6.9]]}]})
        tone_wav(run / '50-audio/video-01/part-001.wav', 7.5)
        put(run / '50-audio/video-01/manifest.json', {'chunks': [{'id': 1, 'file': 'part-001.wav'}]})
        vis = self.vis = run / '60-visuals/video-01'
        self.plan = {'shots': [
            {'id': 'S001', 'line_start': 'L001', 'line_end': 'L001', 'new_thing': 'a house on stilts over frozen ground'},
            {'id': 'S002', 'line_start': 'L002', 'line_end': 'L002', 'new_thing': 'meltwater running down a crack',
             'medium': 'clip', 'motion': {'prompt': 'Meltwater runs slowly down the crack and pools at its foot.', 'seconds': 3}},
            {'id': 'S003', 'line_start': 'L003', 'line_end': 'L003', 'new_thing': 'a street under water'},
            {'id': 'S004', 'line_start': 'L004', 'line_end': 'L004', 'new_thing': 'the plan on a desk'}]}
        put(vis / 'shot-plan.json', self.plan)
        (vis / 'stills').mkdir(parents=True)
        Image.new('RGB', (480, 272), (200, 40, 40)).save(vis / 'stills/S001.png')
        Image.new('RGB', (480, 272), (40, 40, 200)).save(vis / 'stills/S002.png')
        # S003's still is not made yet; S002 has a take on record
        raw = vis / 'clips/raw/S002.take.mp4'
        moving_take(raw)
        put(vis / 'clips-provenance.json', {'video': 1, 'clips': {
            sc._pkey(sc.clip_path(run, 1, 'S002')): {'shot_id': 'S002', 'mode': 'i2v', 'raw': str(raw)}}})
        self.kit = dk.Kit(run, 1)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def edit_timed(self):
        tone_wav(self.run / '50-audio/video-01/narration-edit.wav', 8.0)
        put(self.run / '70-edit/video-01/edit-plan.json', {
            'holds': [{'at_audio_s': 2.0, 'hold_s': 0.5}], 'edit_duration_s': 7.7,
            # named where the run was made: a copied run still finds the file of that name in its own folder
            'narration_for_edit': {'file': str(Path(self.tmp) / 'elsewhere' / 'narration-edit.wav')},
            'shots': [{'id': 'S001', 'start_s': 0.0, 'end_s': 2.5}, {'id': 'S002', 'start_s': 2.5, 'end_s': 5.2},
                      {'id': 'S003', 'start_s': 5.2, 'end_s': 7.7}]})
        return dk.Kit(self.run, 1)

    def test_before_the_edit_is_timed_each_cut_sits_in_the_gap_the_voice_leaves(self):
        doc = dk.animatic(self.kit, seconds=60, size=(320, 180), step_s=2.0)
        self.assertEqual([(r['id'], r['medium']) for r in doc['shots']],
                         [('S001', 'still'), ('S002', 'clip'), ('S003', 'not made yet')])
        # the audio's own gap, the middle between two measured lines, a breath after the last recorded line
        self.assertEqual([r['start_s'] for r in doc['shots']], [0.0, 2.0, 4.7])
        self.assertAlmostEqual(doc['seconds'], 7.2, delta=0.04)
        self.assertIn('measured lines', doc['basis'])
        self.assertEqual(doc['not_made_yet'], ['S003'])
        self.assertEqual((doc['pictures'], doc['cuts_per_minute']), (3, round(2 / (doc['seconds'] / 60), 1)))
        self.assertGreater(doc['moving_s'], 2.0)
        self.assertIn('held silences (decided after the whole narration)', doc['not_shown'])
        film = Path(doc['film'])
        self.assertEqual(film.parent, self.run / 'workbench' / 'animatic' / 'video-01')
        facts = film_facts(film)
        self.assertEqual(sorted(s['codec_type'] for s in facts['streams']), ['audio', 'video'])
        self.assertEqual([(s['width'], s['height']) for s in facts['streams'] if s['codec_type'] == 'video'], [(320, 180)])
        self.assertAlmostEqual(float(facts['format']['duration']), 7.2, delta=0.12)
        (r, g, b), _ = frame_rgb(film, 1.0)                 # the first still
        self.assertTrue(r > 150 and b < 90, (r, g, b))
        _, a = frame_rgb(film, 3.0)                         # the take moves
        _, z = frame_rgb(film, 4.0)
        self.assertGreater(sum(abs(x[i] - y[i]) for x, y in zip(a, z) for i in range(3)) / (len(a) * 3), 2.0)
        (r, g, b), _ = frame_rgb(film, 6.0)                 # the card of a picture not made yet: grey
        self.assertTrue(abs(r - b) < 25 and r < 120, (r, g, b))
        self.assertTrue(doc['sheets'] and all(Path(s).is_file() for s in doc['sheets']))
        self.assertEqual(json.loads((film.parent / 'animatic.json').read_text(encoding='utf-8'))['seconds'], doc['seconds'])

    def test_once_the_edit_is_timed_it_follows_the_edit_plan(self):
        doc = dk.animatic(self.edit_timed(), seconds=4, size=(320, 180))
        self.assertIn('edit plan', doc['basis'])
        self.assertEqual([(r['id'], r['start_s'], r['end_s']) for r in doc['shots']], [('S001', 0.0, 2.5), ('S002', 2.5, 4.0)])
        self.assertAlmostEqual(doc['seconds'], 4.0, delta=0.04)
        self.assertNotIn('held silences (decided after the whole narration)', doc['not_shown'])

    def test_another_stretch_starts_at_the_cut_before_the_second_asked_for(self):
        doc = dk.animatic(self.edit_timed(), seconds=4, size=(320, 180), start_s=3.4)
        self.assertEqual(doc['from_s'], 2.5)                # S002's own cut, not the middle of the shot
        self.assertEqual([(r['id'], r['start_s'], r['end_s']) for r in doc['shots']], [('S002', 2.5, 5.2), ('S003', 5.2, 6.5)])
        _, a = frame_rgb(doc['film'], 0.5)                  # the preview opens on the take, moving
        _, z = frame_rgb(doc['film'], 1.5)
        self.assertGreater(sum(abs(x[i] - y[i]) for x, y in zip(a, z) for i in range(3)) / (len(a) * 3), 2.0)

    def test_nothing_recorded_is_said_plainly(self):
        (self.run / '50-audio/video-01/part-001.wav').unlink()
        with self.assertRaises(dk.KitError) as e:
            dk.animatic(self.kit, seconds=30, size=(320, 180))
        self.assertIn('narration', str(e.exception))

    def test_the_command_line_writes_it_and_says_what_is_not_in_it(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = dk.main(['animatic', '--run', str(self.run), '--video', '1', '--seconds', '5', '--step', '2.5'])
        doc = json.loads(out.getvalue())
        self.assertEqual(code, 0)
        self.assertTrue(Path(doc['film']).is_file())
        self.assertLessEqual(doc['seconds'], 5.04)
        self.assertIn('the drawn overlays', doc['not_shown'])
        self.assertIn('Nobody has watched or heard this file', doc['reading'])

    def test_the_pictures_alone_are_packed_for_one_fresh_reader(self):
        with self.assertRaises(dk.KitError):                # no shot has its times yet
            dk.picture_read(self.kit, out_dir=Path(self.tmp) / 'read0')
        for k, s in enumerate(self.plan['shots']):          # the shot plan's own times: before any export
            s['start_s'], s['end_s'] = k * 2.0, k * 2.0 + 2.0
        put(self.vis / 'shot-plan.json', self.plan)
        out = Path(self.tmp) / 'read'
        doc = dk.picture_read(dk.Kit(self.run, 1), out_dir=out)
        self.assertEqual((doc['pictures'], doc['not_made_yet']), (4, ['S003', 'S004']))
        self.assertEqual([Path(s).name for s in doc['sheets']], ['pictures-01.jpg'])
        self.assertIn('static-cold-reader', doc['spawn'])
        packet = Path(doc['packet']).read_text(encoding='utf-8')
        self.assertNotIn('{{', packet)
        self.assertIn(doc['sheets'][0], packet)
        self.assertIn(doc['answers'], packet)
        self.assertIn('has 4 pictures', packet)
        # what the reader is given holds no word of the script and no name from the plan
        self.assertNotIn('thaws', packet)
        self.assertNotIn('meltwater', packet.lower())
        self.assertEqual(sorted(p.name for p in out.iterdir()), ['packet.md', 'pictures-01.jpg'])
        self.assertIn('none written', doc['viewer'])
        self.assertNotIn('The viewer you are', packet)
        # the niche's viewer paragraph, when the run has one, tells the reader who they are (the owner, 2026-12-09)
        put(self.run / 'state.json', {'schema': 'test', 'selected_niche_id': 'N1'})
        (self.run / '20-analysis' / 'audience').mkdir(parents=True, exist_ok=True)
        (self.run / '20-analysis' / 'audience' / 'viewer-N1.md').write_text(
            'You watch history explainers for the cause behind the famous event.', encoding='utf-8')
        doc = dk.picture_read(dk.Kit(self.run, 1), out_dir=Path(self.tmp) / 'read2')
        packet = Path(doc['packet']).read_text(encoding='utf-8')
        self.assertIn('## The viewer you are', packet)
        self.assertIn('the cause behind the famous event', packet)
        self.assertNotIn('{{', packet)
        self.assertTrue(doc['viewer'].endswith('viewer-N1.md'))


class TheShelf(KitCase):
    """director_kit.shelf: titles and thumbnails as pictures at phone size, ours among neighbours, one packet for each
    stance with an order of its own; shelf_collect turns the readers' numbers back into the items."""

    def setUp(self):
        super().setUp()
        from PIL import Image
        self.pics = Path(self.tmp) / 'pics'
        self.pics.mkdir()
        cols = {'A': (200, 60, 40), 'R1': (40, 90, 200), 'R2': (40, 160, 90), 'R3': (220, 200, 60)}
        for k, c in cols.items():
            Image.new('RGB', (1920, 1088) if k == 'A' else (1280, 720), c).save(self.pics / f'{k}.png')
        self.items = self.pics / 'shelf.json'
        put(self.items, {'items': [
            {'id': 'A', 'title': 'What is that bird on your street?', 'image': 'A.png', 'ours': True, 'words': 'NOT WILD'},
            {'id': 'R1', 'title': 'How humans accidentally created dogs', 'image': str(self.pics / 'R1.png')},
            {'id': 'R2', 'title': 'A much longer title that has to be wrapped over more than one line under its picture',
             'image': 'R2.png'},
            {'id': 'R3', 'title': 'What if it rained for a year', 'image': 'R3.png'}],
            'stances': [{'id': 'new', 'text': '**Your stance: new to all of it.**'},
                        {'id': 'regular', 'text': '**Your stance: you watch this kind of video every week.**'}]})

    def test_ours_stands_among_its_neighbours_as_pictures_and_each_stance_gets_its_own_order(self):
        from PIL import Image
        out = Path(self.tmp) / 'reads'
        doc = dk.shelf(self.kit, self.items, name='first', out_dir=out)
        home = self.run / 'workbench' / 'shelf' / 'first'
        self.assertEqual(doc['neighbours'], 3)
        with Image.open(doc['look_first']['list']) as im:           # the small tile really is small
            self.assertLess(im.size[0], 1000)
        self.assertTrue((home / 'ours-A.jpg').is_file())
        with Image.open(home / 'ours-A.jpg') as im:                 # cropped to the frame, the lettering drawn on it
            self.assertEqual(im.size, (1280, 720))
            self.assertNotEqual(len(im.getcolors(maxcolors=100000)), 1)
        key = json.loads((home / 'key.json').read_text(encoding='utf-8'))
        self.assertEqual([r['stance'] for r in key['readers']], ['new', 'regular'])
        for r in key['readers']:
            self.assertEqual(sorted(r['order']), ['A', 'R1', 'R2', 'R3'])
            packet = Path(r['packet']).read_text(encoding='utf-8')
            self.assertNotIn('{{', packet)
            self.assertNotIn('ours', packet.lower())                 # nothing tells the reader which is ours
            self.assertNotIn(str(self.run), packet)                  # and nothing points into the run
            self.assertIn('shelf-list.jpg', packet)
            self.assertTrue((Path(r['packet']).parent / 'shelf-feed.jpg').is_file())
        self.assertNotEqual(key['readers'][0]['order'], key['readers'][1]['order'])
        # the answers come back by number and are read back by item
        for r in key['readers']:
            n = r['order'].index('A') + 1
            other = 2 if n == 1 else 1
            put(Path(r['answer']), {'would_click': [n], 'would_scroll_past': [other], 'strongest_promise': n,
                                    'why': 'a bird I see daily', 'weakest_promise': other, 'why_weakest': 'seen it',
                                    'per_item': [{'n': n, 'picture': 'a red field with white letters',
                                                  'expects': 'what the bird is', 'pull': 'mine', 'regret': 'one line'}]})
        got = dk.shelf_collect(self.kit, 'first')
        self.assertEqual(got['not_answered'], [])
        self.assertEqual(got['ours']['A']['clicked'], {'new': 1, 'regular': 1})
        self.assertEqual(got['ours']['A']['strongest_for'], ['new', 'regular'])
        res = json.loads(Path(got['result']).read_text(encoding='utf-8'))
        self.assertEqual(res['items']['A']['said']['new']['picture'], 'a red field with white letters')
        self.assertEqual(sum(len(v['weakest_for']) for v in res['items'].values()), 2)
        self.assertTrue((home / 'answer-reader-1.json').is_file())  # the run keeps the evidence

    def test_a_shelf_needs_real_pictures_and_ids(self):
        put(self.items, {'items': [{'id': 'A', 'title': 'One', 'image': 'missing.png', 'ours': True},
                                   {'id': 'B', 'title': 'Two', 'image': 'R1.png'}]})
        with self.assertRaises(dk.KitError) as e:
            dk.shelf(self.kit, self.items, out_dir=Path(self.tmp) / 'r2')
        self.assertIn('no picture', str(e.exception))
        put(self.items, {'items': [{'id': 'A', 'title': 'One', 'image': 'A.png'}]})
        with self.assertRaises(dk.KitError):
            dk.shelf(self.kit, self.items, out_dir=Path(self.tmp) / 'r3')
        with self.assertRaises(dk.KitError):                         # nothing to collect before a shelf was made
            dk.shelf_collect(self.kit, 'never')

    def test_the_finished_thumbnail_is_lettered_as_the_shelf_showed_it(self):
        from PIL import Image, ImageChops
        pic = self.run / '60-visuals' / 'video-01' / 'thumb-base.png'
        pic.parent.mkdir(parents=True, exist_ok=True)
        Image.new('RGB', (1920, 1088), (120, 90, 60)).save(pic)
        doc = dk.thumbnail(self.kit, pic, words='9 MILLION|YEARS')
        home = self.run / '80-deliverables' / 'video-01' / 'thumbnail'
        self.assertEqual(Path(doc['jpg']), home / 'thumbnail.jpg')
        with Image.open(doc['jpg']) as im:
            self.assertEqual(im.size, (1280, 720))
        self.assertLess(doc['jpg_bytes'], 2_000_000)
        self.assertEqual(doc['words'], ['9 MILLION', 'YEARS'])
        rec = json.loads((home / 'thumbnail.json').read_text(encoding='utf-8'))
        self.assertEqual(rec['picture_sha256'], dk._file_sha(pic))
        # the same picture and words make the shelf's mock: what was looked at is what is published
        mock = dk._shelf_thumb({'id': 'x', 'image': str(pic), 'words': '9 MILLION|YEARS'}, pic.parent)
        with Image.open(doc['png']) as im:
            self.assertIsNone(ImageChops.difference(im.convert('RGB'), mock).getbbox())
            self.assertGreater(len(im.convert('RGB').getcolors(maxcolors=100000)), 1)   # the words are on it
        plain = dk.thumbnail(self.kit, pic, name='plain')            # an alternative with no lettering
        with Image.open(plain['png']) as im:
            self.assertEqual(len(im.convert('RGB').getcolors(maxcolors=100000)), 1)
        self.assertEqual(plain['words'], [])
        with self.assertRaises(dk.KitError):                         # a picture from outside the run
            dk.thumbnail(self.kit, self.pics / 'A.png')
        with self.assertRaises(dk.KitError):                         # a name, not a file
            dk.thumbnail(self.kit, pic, name='thumb.jpg')

    def test_our_promise_pictures_are_made_one_per_run_before_any_direction_exists(self):
        # a stand-in for the picture maker's launcher: it reads the job it is handed, writes the picture, answers ok
        fake = Path(self.tmp) / 'fake_worker.py'
        fake.write_text('import json, sys\nfrom PIL import Image\n'
                        'job = json.load(open(sys.argv[2], encoding="utf-8"))\n'
                        'im = job["images"][0]\nImage.new("RGB", (im["width"], im["height"]), (9, 9, 9)).save(im["out"])\n'
                        'print(json.dumps({"ok": True}))\n', encoding='utf-8')
        launcher = Path(self.tmp) / 'fake_python.cmd'
        launcher.write_text(f'@"{sys.executable}" "{fake}" %*\r\n', encoding='utf-8')
        home = self.run / '30-research' / 'video-01' / 'shelf'
        items = home / 'shelf.json'
        put(items, {'items': [
            {'id': 'ours-a', 'title': 'One', 'image': 'ours-a.png', 'ours': True, 'seed': 21,
             'prompt': 'a bold cartoon of a potato cut open on a kitchen counter, bright and simple'},
            {'id': 'ours-b', 'title': 'Two', 'image': 'ours-b.png', 'ours': True, 'prompt': 'a bold cartoon of two plants'},
            {'id': 'n1', 'title': 'A neighbour', 'image': str(self.pics / 'R1.png')}]})
        from PIL import Image
        Image.new('RGB', (1280, 720), (1, 2, 3)).save(home / 'ours-b.png')      # this one exists already
        said = []
        got = dk.shelf_make(self.kit, items, say=lambda *a, **k: said.append(a), python_cmd=str(launcher), root=self.tmp)
        self.assertTrue(got['ok'], got)
        self.assertEqual([m['id'] for m in got['made']], ['ours-a'])
        self.assertEqual(got['already_there'], ['ours-b'])           # nothing is drawn twice, and a neighbour never
        job = json.loads((self.run / 'workbench/shelf/jobs/promise-ours-a.json').read_text(encoding='utf-8'))
        self.assertEqual(job['purpose'], 'promise')                  # the purpose the gate lets through before a direction
        self.assertEqual(len(job['images']), 1)                      # one picture per worker run
        self.assertEqual((job['images'][0]['width'], job['images'][0]['height'], job['images'][0]['seed']), (1280, 720, 21))
        self.assertTrue((home / 'ours-a.png').is_file())
        # a promise picture is kept inside the run
        put(items, {'items': [{'id': 'x', 'title': 'Out', 'image': str(Path(self.tmp) / 'elsewhere' / 'x.png'),
                               'ours': True, 'prompt': 'a bold cartoon of something on a table, bright'},
                              {'id': 'n1', 'title': 'A neighbour', 'image': str(self.pics / 'R1.png')}]})
        with self.assertRaises(dk.KitError) as e:
            dk.shelf_make(self.kit, items, say=lambda *a, **k: None, python_cmd=str(launcher), root=self.tmp)
        self.assertIn('inside the run', str(e.exception))

    def test_candidate_looks_are_tried_on_real_pictures_one_per_run_and_laid_on_one_sheet(self):
        fake = Path(self.tmp) / 'fake_worker.py'
        fake.write_text('import json, sys\nfrom PIL import Image\n'
                        'job = json.load(open(sys.argv[2], encoding="utf-8"))\n'
                        'im = job["images"][0]\nImage.new("RGB", (im["width"], im["height"]), (9, 9, 9)).save(im["out"])\n'
                        'print(json.dumps({"ok": True}))\n', encoding='utf-8')
        launcher = Path(self.tmp) / 'fake_python.cmd'
        launcher.write_text(f'@"{sys.executable}" "{fake}" %*\r\n', encoding='utf-8')
        trials = Path(self.tmp) / 'trials.json'
        put(trials, {'items': [
            {'id': 'L1-plant', 'look': 'L1', 'prompt': 'a potato plant in flower, gouache, the painting fills the picture', 'seed': 31},
            {'id': 'L1-cut', 'look': 'L1', 'prompt': 'three plants cut through at the soil line, gouache', 'upsample': False},
            {'id': 'L2-plant', 'look': 'L2', 'prompt': 'a potato plant in flower, flat field-guide gouache with an ink line'}]})
        home = self.run / '60-visuals' / 'video-01' / 'look-trials'
        home.mkdir(parents=True, exist_ok=True)
        from PIL import Image
        Image.new('RGB', (1920, 1088), (1, 2, 3)).save(home / 'L2-plant.png')      # this one exists already
        got = dk.look_trials(self.kit, trials, say=lambda *a, **k: None, python_cmd=str(launcher), root=self.tmp)
        self.assertTrue(got['ok'], got)
        self.assertEqual([m['id'] for m in got['made']], ['L1-plant', 'L1-cut'])
        self.assertEqual(got['already_there'], ['L2-plant'])                       # nothing is drawn twice
        job = json.loads((home / 'jobs' / 'L1-cut.json').read_text(encoding='utf-8'))
        self.assertEqual(job['purpose'], 'look_trial')                             # never a shot of the film
        self.assertEqual(len(job['images']), 1)                                    # one picture per worker run
        self.assertEqual((job['images'][0]['width'], job['images'][0]['height'], job['images'][0]['upsample']), (1920, 1088, False))
        with Image.open(got['sheet']) as sheet:                                    # a row for each look, the widest row two across
            self.assertEqual(sheet.size, (2 * 640, 2 * (round(640 * 1088 / 1920) + 26)))
        put(trials, {'items': [{'id': 'a', 'prompt': 'one'}, {'id': 'a', 'prompt': 'two'}]})
        with self.assertRaises(dk.KitError):
            dk.look_trials(self.kit, trials, say=lambda *a, **k: None, python_cmd=str(launcher), root=self.tmp)


PROFILE = '# N1 creative profile: Cold\n\nMembers: V001, V002, V003. Measured minutes: V001 9.6, V002 13.7,\nV003 29.8.\n\n## 1. What this niche gives its viewer\n\nThe viewer comes to feel the cold from the inside (V001 00:29). [I] One number carries it.\n\n## 7. Pacing and breathing room\n\n| ref | min | wpm | cuts/min |\n|---|---|---|---|\n| V001 | 9.6 | 164 | 19.06 |\n| V002 | 13.7 | 208 | 9.79 |\n\n## 13. The bar to beat\n\n- **V001** best: 00:00-00:48, the dial.\n- Where these videos lose the viewer, and what a better video does there:\n  - The generalities and lists: V001 06:30-07:00, V002 08:44-09:51. [I] A better video names one person.\n  - Recaps that repeat the opening answer before the end (V001 08:22). [I] Drop them.\n\n## 14. Accuracy traps\n\n- none\n'


NICHE_SHAPE = {'niche': 'N1', 'members': [
    {'ref': 'V001', 'role': 'core', 'minutes': 9.6, 'sections': {'count': 12, 'median_s': 45, 'longest_s': 78},
     'new_things': {'count': 12, 'every_s': 48, 'longest_s': 78}, 'key_moments': {'count': 11, 'first_at_s': 29,
                                                                                  'longest_between_s': 110}},
    {'ref': 'V003', 'role': 'core', 'minutes': 29.8, 'sections': {'count': 15, 'median_s': 112, 'longest_s': 222}}],
    'across': {'minutes': {'low': 9.6, 'middle': 19.7, 'high': 29.8, 'members': 2},
               'sections.count': {'low': 12, 'middle': 13.5, 'high': 15, 'members': 2},
               'new_things.every_s': {'low': 48, 'middle': 48, 'high': 48, 'members': 1},
               'new_things.longest_s': {'low': 78, 'middle': 78, 'high': 78, 'members': 1}}}


def paper_fixture(case):
    """The draft the paper cut and the listening relay are tried on."""
    self = case
    put(self.run / '40-plans/video-01/script.json', {'pace_wpm': 120, 'lines': [
        {'id': 'L001', 'text': '[quietly] The ground is minus four degrees.', 'pause_total_s': 2,
         'pause_picture': 'the street stays empty'},
        {'id': 'L002', 'text': 'It read one hundred and nineteen of them that day.'}]})
    put(self.run / '40-plans/video-01/beat-map.json', {'beats': [
        {'id': 'B01', 'line_start': 'L001', 'line_end': 'L001', 'visual_intent': 'A frozen street at dawn.',
         'sound_direction': 'wind, no music', 'key_moment': 'the number', 'viewer_question': 'how cold is it?'},
        {'id': 'B02', 'line_start': 'L002', 'line_end': 'L002', 'visual_intent': 'A hand on a dial.'}]})
    put(self.run / '40-plans/video-01/direction.json', {'subject': {'selection': {'promise': {
        'working_title': 'The street that reads the cold', 'thumbnail_idea': 'a dial under frost'}}}})
    # what the relay judges against (the owner, 2026-12-10): the niche's profile, the film's blueprint and length
    put(self.run / 'state.json', {'selected_niche_id': 'N1'})
    (self.run / '20-analysis/creative-profiles').mkdir(parents=True, exist_ok=True)
    (self.run / '20-analysis/creative-profiles/n1-cold.md').write_text(PROFILE, encoding='utf-8')
    put(self.run / '40-plans/video-01/blueprint.json', {
        'audience_promise': 'the coldest street, measured', 'audience_knows': 'that winters are cold',
        'central_question': 'How cold can a street get?', 'ending_payoff': 'the dial read nineteen below',
        'human_lens': 'the man who reads the dial'})
    put(self.run / '40-plans/video-01/length-lock.json', {'target_length_s': 600, 'expected_range_s': [500, 700]})
    beats = json.loads((self.run / '40-plans/video-01/beat-map.json').read_text(encoding='utf-8'))
    beats['beats'][0].update(narrative_job='Show the cold by one number', experience='a shiver',
                             significance={'matters_because': 'it is the cold the film is about'})
    put(self.run / '40-plans/video-01/beat-map.json', beats)


class ThePaperCut(KitCase):
    """director_kit.paper_cut: the written draft as a viewer would get it, stretch by stretch, for the director and for
    readers who trace the experience; paper_cut_collect sets their traces side by side."""

    def setUp(self):
        super().setUp()
        paper_fixture(self)

    def test_the_draft_is_laid_out_as_the_viewer_gets_it_and_the_traces_come_back_side_by_side(self):
        doc = dk.paper_cut(self.kit)                                    # the director's copy needs no reader
        own = Path(doc['paper_cut']).read_text(encoding='utf-8')
        self.assertEqual((doc['stops'], doc['pace_wpm']), (2, 120.0))
        self.assertNotIn('readers', doc)
        self.assertIn('`L001` The ground is minus four degrees.', own)   # the tag is not spoken
        self.assertIn('KEY: the number', own)
        self.assertIn('the voice stops for about 2 s; on screen: the street stays empty', own)
        self.assertAlmostEqual(doc['about_s'], 6 / 120 * 60 + 2 + 10 / 120 * 60, places=1)
        self.assertEqual(doc['key_moments'], [{'stop': 1, 'at_s': 0.0, 'what': 'the number'}])
        stances = Path(self.tmp) / 'stances.json'
        put(stances, {'stances': [{'id': 'new', 'text': '**New to it.**'}, {'id': 'tired', 'text': '**Half attending.**'}]})
        out = Path(self.tmp) / 'reads'
        doc = dk.paper_cut(self.kit, stances, name='first', out_dir=out)
        self.assertEqual([r['stance'] for r in doc['readers']], ['new', 'tired'])
        for r in doc['readers']:
            packet = Path(r['packet']).read_text(encoding='utf-8')
            video = (Path(r['packet']).parent / 'video.md').read_text(encoding='utf-8')
            self.assertNotIn('{{', packet)
            self.assertNotIn(str(self.run), packet + video)              # nothing points into the run
            self.assertNotIn('L001', video)                              # no ids, no plan: what a viewer gets
            self.assertNotIn('how cold is it', video)
            self.assertIn('The street that reads the cold', video)
            self.assertIn('**On screen:** A frozen street at dawn.', video)
        home = self.run / 'workbench/paper-cut/video-01/first'
        key = json.loads((home / 'key.json').read_text(encoding='utf-8'))
        put(Path(key['readers'][0]['answer']), {
            'stops': [{'stop': 1, 'wondering': 'why minus four', 'got': 'a number'}, {'stop': 2, 'wondering': 'nothing',
                                                                                     'got': 'nothing new', 'drift': 'It read'}],
            'to_a_friend': 'a street with a dial', 'left_at': 'stayed', 'wished_for': ['who reads it'],
            'title_delivered': 'partly', 'one_video': 'no: after stop 1 it reads like another video starting'})
        got = dk.paper_cut_collect(self.kit, 'first')
        self.assertEqual((got['not_answered'], got['left_at']), (['tired'], {'new': 'stayed'}))
        trace = Path(got['trace']).read_text(encoding='utf-8')
        self.assertIn('Stop 2', trace)
        # The whole comes first, and in it what the title led the reader to expect: a draft that is another video
        # than the one promised is the first thing the director reads, in the answer and on the page.
        self.assertEqual(got['title_delivered'], {'new': 'partly'})
        self.assertEqual(got['one_video'], {'new': 'no: after stop 1 it reads like another video starting'})
        self.assertTrue(got['note'].startswith('Start with the whole'))
        self.assertLess(trace.index('## The whole, first'), trace.index('Stop 1'))
        self.assertLess(trace.index('title_delivered: partly'), trace.index('to_a_friend'))
        self.assertIn('one_video: no: after stop 1', trace)
        result = json.loads(Path(got['result']).read_text(encoding='utf-8'))
        self.assertLess(list(result).index('whole'), list(result).index('stops'))
        self.assertEqual(list(result['whole']['new'])[:2], ['title_delivered', 'one_video'])
        self.assertIn('"one_video"', Path(doc['readers'][0]['packet']).read_text(encoding='utf-8'))
        self.assertIn('*drift:* It read', trace)
        self.assertIn('who reads it', trace)

    def test_the_desk_reads_it_as_heard_against_the_listeners_aim(self):
        s = json.loads((self.run / '40-plans/video-01/script.json').read_text(encoding='utf-8'))
        s['lines'][0]['text'] = 'Then Anna met Basil, Doukas and Orban at the gate.'
        s['lines'][1]['text'] = 'So Anna, Basil, Doukas and Orban met again.'
        put(self.run / '40-plans/video-01/script.json', s)
        doc = dk.paper_cut(self.kit)
        md = Path(doc['paper_cut']).read_text(encoding='utf-8')
        self.assertEqual(doc['names_to_hold'], 1)
        first, second = md.split('## Stop 2')
        self.assertIn('_names to hold: L001-L001: 4 names to hold arrive', first)     # under the stretch it falls in
        self.assertNotIn('names to hold', second)
        self.assertEqual(Path(doc['aim']).parent, Path(doc['paper_cut']).parent)
        aim = Path(doc['aim']).read_text(encoding='utf-8')
        for want in ('## What you know before pressing play', 'They run 9.6 to 29.8 minutes',
                     'a listener reads its own only after hearing it', 'Its job: Show the cold by one number',
                     "The film's aim (the keeper checks it after its retelling)", 'How cold can a street get?'):
            self.assertIn(want, aim)
        self.assertIn('Heard once', doc['note'])

    def test_the_draft_is_set_beside_what_the_niches_videos_carry(self):
        """The owner, 2026-12-10: how much the film carries is judged on the niche's own counted measures, "not just
        suppose": the director's copy and aim.md open with the draft beside the members of a similar length and the
        whole niche, as facts; without the niche counted, only the draft is shown."""
        put(self.run / '20-analysis/niche-lock.json', {'niche_id': 'N1'})
        put(self.run / '20-analysis/niche-shapes/N1.json', NICHE_SHAPE)
        doc = dk.paper_cut(self.kit)
        own = Path(doc['paper_cut']).read_text(encoding='utf-8')
        self.assertLess(own.index('## This draft beside its niche'), own.index('## Stop 1'))
        for want in ('members of a similar length (V001, 9.6 min · V003, 29.8 min)', '| sections (its beats) | 2 | 12 · 15 | 12 · 13.5 · 15 |',
                     '| key moments | 1 | 11 · - |', '| the longest stretch without a new thing, seconds | (the relay reports it as heard) | 78 · - | 78 · 78 · 78 |'):
            self.assertIn(want, own)
        self.assertNotIn('target', own.split('## Stop 1')[0].replace('never a target', ''))
        self.assertIn('## This draft beside its niche', Path(doc['aim']).read_text(encoding='utf-8'))
        (self.run / '20-analysis/niche-shapes/N1.json').unlink()
        own = Path(dk.paper_cut(self.kit)['paper_cut']).read_text(encoding='utf-8')
        self.assertIn('The niche has not been counted in this run yet', own)

    def test_a_paper_cut_needs_a_written_draft(self):
        put(self.run / '40-plans/video-01/beat-map.json', {'beats': [{'id': 'B01', 'line_start': 'L001', 'line_end': 'L009'}]})
        with self.assertRaises(dk.KitError):
            dk.paper_cut(self.kit)

    def test_a_scene_plan_that_names_its_lines_by_position_is_laid_out_the_same(self):
        # the checked beat map counts its lines from 1 (static_core); the paper cut reads that form and line ids alike
        by_id = dk.paper_cut(self.kit)
        text_by_id = Path(by_id['paper_cut']).read_text(encoding='utf-8')
        beats = json.loads((self.run / '40-plans/video-01/beat-map.json').read_text(encoding='utf-8'))
        for n, b in enumerate(beats['beats'], 1):                       # the same beats, lines named by position
            b.update(line_start=n, line_end=n)
        put(self.run / '40-plans/video-01/beat-map.json', beats)
        by_place = dk.paper_cut(self.kit)
        self.assertEqual(Path(by_place['paper_cut']).read_text(encoding='utf-8'), text_by_id)
        self.assertEqual((by_place['stops'], by_place['about_s']), (by_id['stops'], by_id['about_s']))
        put(self.run / '40-plans/video-01/beat-map.json', {'beats': [{'id': 'B01', 'line_start': 1, 'line_end': 9}]})
        with self.assertRaises(dk.KitError):                             # a place past the last line is no line
            dk.paper_cut(self.kit)


class TheListeningRelay(KitCase):
    """director_kit.paper_relay (the owner, 2026-12-10): each stretch heard once by a fresh listener who has only the
    memory the one before handed on; the keeper retells the whole from the last memory; every mark is answered by a
    revision and heard again until a relay comes back clean."""

    def setUp(self):
        super().setUp()
        paper_fixture(self)

    def test_the_screen_is_told_as_a_viewer_sees_it(self):
        self.assertEqual(dk._as_seen("the broken cross-section of B11; on 'too few' three dots"),
                         "the broken cross-section from before")
        self.assertEqual(dk._as_seen("the reference drawing R05-city-plan (the city plan, placed with the image element)"),
                         "the drawing (the city plan)")

    def test_every_reader_knows_what_it_judges_against_and_what_is_only_curiosity(self):
        doc = dk.paper_relay(self.kit, 'relay-1', out_dir=Path(self.tmp) / 'r1')
        one = Path(doc['listeners'][0]).read_text(encoding='utf-8')
        for want in ('They run 9.6 to 29.8 minutes, most about 13.7', 'about 164 to 208 words a minute',
                     'feel the cold from the inside', 'the generalities and lists; recaps that repeat',
                     'planned at about 10, 8 to 12', 'information, not a limit', 'the coldest street, measured',
                     'that winters are cold', str(Path(self.tmp) / 'r1' / 'stop-01' / 'aim.md')):
            self.assertIn(want, one)
        for gone in ('V001', '00:29', '[I]', 'How cold can a street get', 'Show the cold by one number',
                     'it is the cold the film is about', 'nineteen below', '{{'):
            self.assertNotIn(gone, one)                                  # before hearing: no plan, no ids
        aim1 = (Path(self.tmp) / 'r1' / 'stop-01' / 'aim.md').read_text(encoding='utf-8')
        for want in ('Its job: Show the cold by one number.', '"how cold is it?"', 'What it means you to feel: a shiver.',
                     'The moment it builds to: the number, which matters because it is the cold the film is about.'):
            self.assertIn(want, aim1)
        self.assertIn('no job of its own', (Path(self.tmp) / 'r1' / 'stop-02' / 'aim.md').read_text(encoding='utf-8'))
        keeper = Path(doc['keeper']).read_text(encoding='utf-8')
        self.assertIn(str(Path(self.tmp) / 'r1' / 'keeper' / 'aim.md'), keeper)
        self.assertNotIn('How cold can a street get', keeper)
        whole = (Path(self.tmp) / 'r1' / 'keeper' / 'aim.md').read_text(encoding='utf-8')
        for want in ('1. **The question it asks:** How cold can a street get?', '2. **Where it means to end:** the dial',
                     '3. **The people it follows:** the man', '4. **A moment to carry out (stretch 1):** the number: it is'):
            self.assertIn(want, whole)
        key = json.loads((self.run / 'workbench/paper-cut/video-01/relay-1/key.json').read_text(encoding='utf-8'))
        self.assertEqual((key['length']['target_s'], key['length']['range_s']), (600, [500, 700]))
        self.answer(key, 1, {'snag': [{'words': 'The ground', 'what': 'minus four what, for a second'}],
                             'curious_about': ['which street'], 'stay': 'yes',
                             'aim_check': {'did_its_job': 'partly', 'why': 'the number went by too fast',
                                           'needs': ['the number held a moment']}}, {'story_so_far': 'a cold street'})
        self.answer(key, 2, {'stay': 'yes', 'aim_check': {'did_its_job': 'yes'}}, {'story_so_far': 'a dial'})
        put(Path(key['keeper']['answer']), {
            'retelling': 'a cold street and a dial', 'title_delivered': 'yes', 'curious_about': ['who built the dial'],
            'would_skip': 'the dial part', 'would_skip_needed': 'no',
            'aim_check': [{'item': 1, 'carried': 'yes'}, {'item': 2, 'carried': 'yes'},
                          {'item': '3', 'carried': 'partly', 'had': 'a man, no more'},
                          {'item': 4, 'carried': 'yes', 'had': 'minus four'}]})
        got = dk.paper_relay_collect(self.kit, 'relay-1')
        res = json.loads((self.run / 'workbench/paper-cut/video-01/relay-1/result.json').read_text(encoding='utf-8'))
        self.assertEqual([(m['id'], m['kind']) for m in res['marks']], [('R01.1', 'aim_missed'), ('K.1', 'aim_missed')])
        self.assertIn('it needed: the number held a moment', res['marks'][0]['what'])
        self.assertIn('The people it follows: carried partly; the memory had: a man, no more', res['marks'][1]['what'])
        self.assertEqual((res['snags'], res['curious'], got['clean']), (1, 2, False))   # shown, never marked
        ans = json.loads(Path(got['answers']).read_text(encoding='utf-8'))
        self.assertEqual(ans['key_moments']['B01'], {'planned': 'the number', 'in_retelling': 'yes',
                                                     'note': "the keeper's memory had: minus four"})
        md = Path(got['relay']).read_text(encoding='utf-8')
        for want in ('Length: about', 'the aim was 10:00 (08:20 to 11:40). Information, not a limit',
                     '2 marks; 1 snags and 2 things', '**would_skip_needed:** no', '**aim 3** The people it follows: partly',
                     '*its job:* partly: the number went by too fast', '*snag* "The ground"', '*curious about:* which street'):
            self.assertIn(want, md)
        home = self.run / 'workbench/paper-cut/video-01/relay-1'
        self.assertIn('Its job: Show the cold by one number', (home / 'aim.md').read_text(encoding='utf-8'))

    def test_an_aim_item_the_keeper_left_unchecked_is_not_carried(self):
        dk.paper_relay(self.kit, 'relay-1', out_dir=Path(self.tmp) / 'r1')
        key = json.loads((self.run / 'workbench/paper-cut/video-01/relay-1/key.json').read_text(encoding='utf-8'))
        self.answer(key, 1, {'stay': 'yes', 'aim_check': {'did_its_job': 'yes'}}, {'story_so_far': 'a cold street'})
        self.answer(key, 2, {'stay': 'yes', 'aim_check': {'did_its_job': 'yes'}}, {'story_so_far': 'a dial'})
        put(Path(key['keeper']['answer']), {'retelling': 'a cold street', 'title_delivered': 'yes',
                                            'aim_check': [{'item': 1, 'carried': 'yes'}, {'item': 2, 'carried': 'yes'},
                                                          {'item': 4, 'carried': 'yes'}]})
        got = dk.paper_relay_collect(self.kit, 'relay-1')
        res = json.loads((self.run / 'workbench/paper-cut/video-01/relay-1/result.json').read_text(encoding='utf-8'))
        self.assertEqual([(m['id'], m['kind']) for m in res['marks']], [('K.1', 'aim_missed')])
        self.assertIn('The people it follows: not checked', res['marks'][0]['what'])
        self.assertFalse(got['clean'])

    def test_the_film_as_heard_is_set_beside_what_the_niches_videos_carry(self):
        """The owner, 2026-12-10: complete, compelling and curious judged on measured ground: from the listeners' own
        answers, which stretches gave something new, the longest heard run with nothing new, where no question went
        on and where a listener would leave, beside the niche's counted pace of new things. Every reader also hears
        how much videos of this kind carry (the profile's own words), and an answer with its reason after the word is
        read by that word."""
        put(self.run / '20-analysis/niche-lock.json', {'niche_id': 'N1'})
        put(self.run / '20-analysis/niche-shapes/N1.json', NICHE_SHAPE)
        prof = self.run / '20-analysis/creative-profiles/n1-cold.md'
        prof.write_text(PROFILE.replace('## 13. The bar to beat', '## 11b. How much a video here carries\n\n'
                                        'A video of about 10 minutes here gives about 12 new things.\n\n'
                                        '| ref | new things |\n|---|---|\n| V001 | 12 |\n\n## 13. The bar to beat'),
                        encoding='utf-8')
        doc = dk.paper_relay(self.kit, 'relay-1', out_dir=Path(self.tmp) / 'r1')
        one = Path(doc['listeners'][0]).read_text(encoding='utf-8')
        self.assertIn('How much they carry: a video of about 10 minutes here gives about 12 new things.', one)
        self.assertNotIn('V001', one)
        key = json.loads((self.run / 'workbench/paper-cut/video-01/relay-1/key.json').read_text(encoding='utf-8'))
        self.answer(key, 1, {'got': 'a number I can feel', 'stay': 'yes',
                             'relook': [{'words': 'The ground', 'leans_on': 'the street', 'in_memory': 'no (gone by then)',
                                         'told_again': 'yes (the line names it)'},
                                        {'words': 'The ground', 'leans_on': 'the cold', 'in_memory': 'no (lost it)',
                                         'told_again': 'no'}]},
                    {'story_so_far': 'a cold street', 'question_I_carry': 'how cold does it get?'})
        self.answer(key, 2, {'got': 'nothing new', 'stay': 'no (a list of numbers)'},
                    {'story_so_far': 'a dial', 'question_I_carry': 'nothing'})
        put(Path(key['keeper']['answer']), {'retelling': 'a street and a dial', 'title_delivered': 'yes'})
        got = dk.paper_relay_collect(self.kit, 'relay-1')
        res = json.loads((self.run / 'workbench/paper-cut/video-01/relay-1/result.json').read_text(encoding='utf-8'))
        self.assertEqual([(m['id'], m['kind']) for m in res['marks']], [('R01.1', 'relook'), ('R02.1', 'would_leave')])
        self.assertEqual([(h['stop'], h['new'], h['question'], h['leave']) for h in res['heard']],
                         [(1, True, True, False), (2, False, False, True)])
        md = Path(got['relay']).read_text(encoding='utf-8')
        for want in ('1 of 2 stretches gave something new', 'the longest heard run with nothing new: 5 s (stops 2)',
                     'a question carried out of every stretch before the last: yes', 'would leave at: stop 2',
                     "The niche's videos give a new thing about every 48 s", 'runs 78 to 78 s'):
            self.assertIn(want, md)

    def test_a_stretch_whose_job_was_missed_is_struck_only_by_that_same_miss(self):
        """A mark on a whole stretch covers all its lines: it is the same spot failing again only when that stretch was
        marked the same way before, never because some earlier mark fell on one of its lines (relay 4, 2026-12-10)."""
        script = self.run / '40-plans/video-01/script.json'

        def relay(name, ans1, revise=None):
            if revise:                                                    # a relay hears only a revised draft
                s = json.loads(script.read_text(encoding='utf-8'))
                s['lines'][0]['text'] = revise                              # the marked stretch, revised
                put(script, s)
            dk.paper_relay(self.kit, name, out_dir=Path(self.tmp) / name)
            home = self.run / 'workbench/paper-cut/video-01' / name
            key = json.loads((home / 'key.json').read_text(encoding='utf-8'))
            self.answer(key, 1, ans1, {'story_so_far': 'a cold street', 'question_I_carry': 'how cold?'})
            self.answer(key, 2, {'stay': 'yes'}, {'story_so_far': 'a dial'})
            put(Path(key['keeper']['answer']), {'retelling': 'a street and a dial', 'title_delivered': 'yes'})
            dk.paper_relay_collect(self.kit, name)
            ans = json.loads((home / 'relay-answers.json').read_text(encoding='utf-8'))
            return {v['kind']: v['strike'] for v in ans['answers'].values()}
        relay('relay-1', {'stay': 'yes', 'lost': [{'words': 'The ground', 'what': 'minus four what', 'why': 'no unit'}]})
        got = relay('relay-2', {'stay': 'yes', 'aim_check': {'did_its_job': 'partly', 'why': 'too fast'},
                                'lost': [{'words': 'The ground', 'what': 'still minus four what', 'why': 'no unit'}]},
                    revise='[quietly] The ground is minus four degrees, in the shade.')
        self.assertEqual(got, {'lost': 2, 'aim_missed': 1})              # the line twice; the stretch's job missed once
        got = relay('relay-3', {'stay': 'yes', 'aim_check': {'did_its_job': 'no', 'why': 'still too fast'}},
                    revise='[quietly] The ground is minus four degrees Celsius.')
        self.assertEqual(got, {'aim_missed': 2})

    def answer(self, key, stop, ans, mem):
        p = next(x for x in key['packets'] if x['stop'] == stop)
        put(Path(p['answer']), {'stop': stop, **ans})
        put(Path(p['memory']), {'after_stop': stop, **mem})

    def test_each_stretch_is_heard_with_only_the_memory_handed_on_and_every_mark_is_answered_until_clean(self):
        (self.run / 'owner-words.md').write_text('# The owner\n- "make the script easy to follow"\n', encoding='utf-8')
        self.assertFalse(dk.relay_state(self.run, 1)['clean'])          # nothing heard yet
        doc = dk.paper_relay(self.kit, 'relay-1', out_dir=Path(self.tmp) / 'r1')
        self.assertEqual((doc['stops'], doc['from_stop'], len(doc['listeners'])), (2, 1, 2))
        self.assertIn('forecast', doc['clock'])                           # nothing recorded: a forecast clock
        one, two = (Path(p).read_text(encoding='utf-8') for p in doc['listeners'])
        self.assertIn('you remember nothing of it yet', one)
        self.assertIn(str(Path(self.tmp) / 'r1' / 'stop-01' / 'memory.json'), two)   # handed only the memory before it
        for p in doc['listeners'] + [doc['keeper']]:
            text = Path(p).read_text(encoding='utf-8')
            self.assertNotIn('{{', text)
            self.assertNotIn(str(self.run), text)                         # nothing points into the run
        heard = (Path(self.tmp) / 'r1' / 'stop-01' / 'heard.md').read_text(encoding='utf-8')
        self.assertNotIn('L001', heard)                                   # no ids, no plan
        self.assertNotIn('how cold is it', heard)
        self.assertIn('Stretch 1 of 2', heard)
        self.assertIn('The street that reads the cold', heard)
        self.assertIn('the voice stops for about 2 s', heard)
        self.assertNotIn('The street that reads', (Path(self.tmp) / 'r1' / 'stop-02' / 'heard.md').read_text(encoding='utf-8'))
        self.assertIn(str(Path(self.tmp) / 'r1' / 'stop-02' / 'memory.json'), Path(doc['keeper']).read_text(encoding='utf-8'))
        key = json.loads((self.run / 'workbench/paper-cut/video-01/relay-1/key.json').read_text(encoding='utf-8'))
        self.answer(key, 1, {'lost': [{'words': 'The ground is minus four', 'what': 'minus four what', 'why': 'no unit'}],
                             'relook': [{'words': 'The ground', 'leans_on': 'the street', 'in_memory': 'no'},
                                        {'words': 'The ground', 'leans_on': 'the cold', 'in_memory': 'yes'},
                                        {'words': 'The ground', 'leans_on': 'the dial', 'in_memory': 'no',
                                         'told_again': 'yes'}],                  # a recap: told again, no mark
                             'stay': 'yes'}, {'story_so_far': 'a cold street', 'question_I_carry': 'how cold?'})
        self.answer(key, 2, {'stay': 'no', 'stay_why': 'a list of numbers'}, {'story_so_far': 'a dial read a number'})
        put(Path(key['keeper']['answer']), {'retelling': 'a street and a dial', 'unclear': ['who reads the dial'],
                                            'curious_about': ['what the street is called'],   # curiosity: no mark
                                            'would_skip': 'none', 'title_delivered': 'partly', 'title_why': 'no reading'})
        got = dk.paper_relay_collect(self.kit, 'relay-1')
        res = json.loads((self.run / 'workbench/paper-cut/video-01/relay-1/result.json').read_text(encoding='utf-8'))
        self.assertEqual([(m['id'], m['kind'], m['lines']) for m in res['marks']],
                         [('R01.1', 'lost', ['L001']), ('R01.2', 'relook', ['L001']), ('R02.1', 'would_leave', ['L002']),
                          ('K.1', 'unclear', []), ('K.2', 'title', [])])
        self.assertEqual((got['marks'], got['clean']), (5, False))
        md = Path(got['relay']).read_text(encoding='utf-8')
        self.assertLess(md.index('The whole, from memory'), md.index('Stop by stop'))
        self.assertIn('the dial: no (the line told it again)', md)        # shown, not marked
        self.assertIn('**curious_about:** what the street is called', md)  # shown, not marked
        self.assertIn('stop 1 · B01: the number', md)                     # the key moments beside the retelling
        ans = json.loads(Path(got['answers']).read_text(encoding='utf-8'))
        self.assertIn('make the script easy to follow', ans['read_first']['owner_words'])
        self.assertEqual(set(ans['answers']), {'R01.1', 'R01.2', 'R02.1', 'K.1', 'K.2'})
        self.assertEqual(ans['key_moments'], {'B01': {'planned': 'the number', 'in_retelling': '', 'note': ''}})
        self.assertFalse(dk.relay_state(self.run, 1)['clean'])
        with self.assertRaises(dk.KitError) as e:                         # hearing it again changes nothing
            dk.paper_relay(self.kit, 'relay-again', out_dir=Path(self.tmp) / 'r0')
        self.assertIn('in place of a repair', str(e.exception))
        # stop 2 is revised; stop 1's marks still stand, so the relay cannot start after them
        script = json.loads((self.run / '40-plans/video-01/script.json').read_text(encoding='utf-8'))
        script['lines'][1]['text'] = 'The dial read nineteen below that day.'
        put(self.run / '40-plans/video-01/script.json', script)
        with self.assertRaises(dk.KitError) as e:
            dk.paper_relay(self.kit, 'relay-2', out_dir=Path(self.tmp) / 'r2')
        self.assertIn('[1]', str(e.exception))
        ans['answers']['R01.1'].update(action='owner_decision', owner_said='the owner: keep minus four as it is')
        ans['answers']['R01.2'].update(action='owner_decision', owner_said='the owner: the street needs no name')
        put(Path(got['answers']), ans)
        doc = dk.paper_relay(self.kit, 'relay-2', out_dir=Path(self.tmp) / 'r2')
        self.assertEqual((doc['from_stop'], doc['memory_from'], len(doc['listeners'])), (2, 'relay-1', 1))
        self.assertEqual(json.loads((Path(self.tmp) / 'r2' / 'stop-01' / 'memory.json').read_text(encoding='utf-8'))
                         ['story_so_far'], 'a cold street')               # the memory before it is relay-1's
        key = json.loads((self.run / 'workbench/paper-cut/video-01/relay-2/key.json').read_text(encoding='utf-8'))
        self.answer(key, 2, {'stay': 'yes'}, {'story_so_far': 'a dial read nineteen below'})
        put(Path(key['keeper']['answer']), {'retelling': 'the number of the cold', 'unclear': [], 'half_told': [],
                                            'would_skip': 'none', 'title_delivered': 'yes'})
        got = dk.paper_relay_collect(self.kit, 'relay-2')
        self.assertEqual((got['marks'], got['clean']), (0, True))
        state = dk.relay_state(self.run, 1)                               # the director still says the moment is retold
        self.assertEqual((state['clean'], state['latest']), (False, 'relay-2'))
        ans = json.loads(Path(got['answers']).read_text(encoding='utf-8'))
        ans['key_moments']['B01']['in_retelling'] = 'yes'
        put(Path(got['answers']), ans)
        self.assertEqual(dk.relay_state(self.run, 1), {'clean': True, 'latest': 'relay-2', 'why': []})
        script['lines'][0]['text'] = 'The ground is four below.'
        put(self.run / '40-plans/video-01/script.json', script)
        self.assertIn('stops 1 changed', dk.relay_state(self.run, 1)['why'][0])

    def test_a_spot_marked_again_counts_its_strikes(self):
        doc = dk.paper_relay(self.kit, 'relay-1', out_dir=Path(self.tmp) / 'r1')
        key = json.loads((self.run / 'workbench/paper-cut/video-01/relay-1/key.json').read_text(encoding='utf-8'))
        self.answer(key, 1, {'stay': 'yes'}, {'story_so_far': 'a cold street'})
        self.answer(key, 2, {'lost': [{'words': 'It read', 'what': 'what read', 'why': 'no subject'}]}, {'story_so_far': 'x'})
        put(Path(key['keeper']['answer']), {'retelling': 'x', 'title_delivered': 'yes'})
        dk.paper_relay_collect(self.kit, 'relay-1')
        script = json.loads((self.run / '40-plans/video-01/script.json').read_text(encoding='utf-8'))
        script['lines'][1]['text'] = 'It read nineteen of them that day.'
        put(self.run / '40-plans/video-01/script.json', script)
        doc = dk.paper_relay(self.kit, 'relay-2', out_dir=Path(self.tmp) / 'r2')
        key = json.loads((self.run / 'workbench/paper-cut/video-01/relay-2/key.json').read_text(encoding='utf-8'))
        self.answer(key, 2, {'lost': [{'words': 'It read', 'what': 'still: what read', 'why': 'no subject'}]}, {'story_so_far': 'x'})
        put(Path(key['keeper']['answer']), {'retelling': 'x', 'title_delivered': 'yes'})
        got = dk.paper_relay_collect(self.kit, 'relay-2')
        res = json.loads((self.run / 'workbench/paper-cut/video-01/relay-2/result.json').read_text(encoding='utf-8'))
        self.assertEqual([(m['id'], m['strike'], m['also_in']) for m in res['marks']], [('R02.1', 2, ['relay-1'])])
        ans = json.loads(Path(got['answers']).read_text(encoding='utf-8'))
        self.assertEqual(ans['answers']['R02.1']['earlier'][0]['read'], 'relay relay-1')   # what was said there before
        self.assertNotIn('to_owner', ans['answers']['R02.1'])            # the third strike goes to the owner


class TheFilmsLedger(KitCase):
    def test_a_films_row_is_drafted_from_its_run_and_added_once_its_director_filled_it(self):
        row = dk.ledger_row(self.kit)
        self.assertEqual(row['run'], 'run')
        self.assertEqual(row['opening']['first_words'], 'The ground is minus four degrees.')
        self.assertEqual(row['ending']['last_words'], 'It read one hundred and nineteen of them that day.')
        self.assertEqual(row['pictures'], {'shots': 3, 'per_minute': 22.5, 'seen_again': 1, 'with_drawings': 0, 'moving': 0})
        self.assertTrue(row['ending']['returns_to_opening_picture'])       # the last shot shows the first still again
        self.assertEqual((row['look'], row['sound']['held_silences']), ('Flat ink.', 1))
        self.assertEqual(row['yours'], list(dk.LEDGER_YOURS))
        ledger = Path(self.tmp) / 'films-ledger.json'
        put(ledger, {'across': ['every film so far ends on its opening picture'], 'films': []})
        with self.assertRaises(dk.KitError) as e:                           # the director's part is what it is read for
            dk.ledger_add(row, ledger)
        self.assertIn('opening.kind', str(e.exception))
        row['subject'] = 'how a city on frozen ground keeps its buildings standing'
        row['opening']['kind'], row['ending']['kind'] = 'a number stated cold', 'the opening picture again, changed'
        row['structure'], row['devices'] = 'one question answered in three steps', ['a read-out that returns']
        row['weakest_stretch'] = {'where': 'B02', 'what': 'the middle lists figures', 'source': 'the final reader'}
        self.assertEqual(dk.ledger_add(row, ledger)['films'], 1)
        row['notes'] = 'second writing'
        self.assertEqual(dk.ledger_add(row, ledger)['films'], 1)            # the same film again replaces its row
        doc = json.loads(ledger.read_text(encoding='utf-8'))
        self.assertEqual((doc['films'][0]['notes'], 'yours' in doc['films'][0]), ('second writing', False))
        self.assertEqual(doc['across'], ['every film so far ends on its opening picture'])   # what a director wrote stays

    def test_the_owners_own_words_come_into_the_row_as_human_review_recorded_them(self):
        words = 'the wind at the start is too loud, I can barely hear the narration'
        put(self.run / '80-deliverables/video-01/human-review.json', {'video': 1, 'reviews': [
            {'at': '2026-12-01T07:19:07+00:00', 'file': 'C:\\runs\\x\\superseded\\film.before-wind.mp4', 'sha256': 'e2d9',
             'kind': 'listened', 'user_words': words, 'answers': {'H2': 'too loud'}}]})
        row = dk.ledger_row(self.kit)
        self.assertEqual(row['owner_feedback'], [{'on': '2026-12-01', 'file': 'film.before-wind.mp4', 'kind': 'listened',
                                                  'words': words, 'answers': {'H2': 'too loud'}, 'found': '', 'done': ''}])
        self.assertEqual(row['yours'][-2:], ['owner_feedback.found', 'owner_feedback.done'])   # what the director adds
        row['subject'], row['structure'], row['devices'] = 'frozen ground', 'one question in three steps', ['a read-out']
        row['opening']['kind'], row['ending']['kind'] = 'a number stated cold', 'the opening picture again'
        row['weakest_stretch']['what'] = 'the middle lists figures'
        ledger = Path(self.tmp) / 'films-ledger.json'
        with self.assertRaises(dk.KitError) as e:                           # their words are answered before it goes in
            dk.ledger_add(row, ledger)
        self.assertIn('owner_feedback[0].found, owner_feedback[0].done', str(e.exception))
        row['owner_feedback'][0].update(found='the wind sat 12 dB under the words', done='the wind baked 7 dB lower')
        self.assertEqual(dk.ledger_add(row, ledger)['films'], 1)

    def test_the_command_line_drafts_the_row_into_the_runs_workbench(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = dk.main(['ledger', '--run', str(self.run), '--video', '1'])
        doc = json.loads(out.getvalue())
        self.assertEqual(code, 0)
        self.assertEqual(Path(doc['file']), self.run / 'workbench' / 'films-ledger-row-video-01.json')
        self.assertEqual(json.loads(Path(doc['file']).read_text(encoding='utf-8'))['yours'], list(dk.LEDGER_YOURS))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):                               # an unfinished row is refused by name
            code = dk.main(['ledger', '--run', str(self.run), '--video', '1', '--add', doc['file'],
                            '--ledger', str(Path(self.tmp) / 'l.json')])
        self.assertEqual(code, 1)
        self.assertIn('not finished', json.loads(out.getvalue())['error'])


class WritingByTheWords(KitCase):
    """The script, the scene plan, the notes, the answers and the shot plan as builders that name a line by its words."""

    BEATS = [('B01', ['The ground here never thaws.',
                      ('So the houses stand on stilts.',
                       dk.hold(1.5, 'edit', 'the stilts are looked at', 'the stilts', 'wind', 'flat', 'lower'))]),
             ('B02', ['[quietly] Drive a pile into warm ground, and the house sinks.', 'Nobody builds that way here.'])]
    CUES = {'[quietly] Drive a pile into warm ground, and the house sinks.': 'this line only'}
    CLAIMS = {'C01': ['never thaws'], 'C02': ['stilts', 'house sinks']}

    def start(self):
        put(self.run / 'state.json', {})
        put(self.run / '40-plans/video-01/length-lock.json', {'target_length_s': 20, 'pace_wpm': 150.0, 'language': 'en',
                                                               'pace_profile': {'overall_wpm': 140}})
        claims = self.run / '30-research/video-01/claims.json'
        claims.parent.mkdir(parents=True, exist_ok=True)
        claims.write_bytes(json.dumps({'claims': [{'id': 'C01'}, {'id': 'C02'}, {'id': 'C03'}]}, indent=2)
                           .replace('\n', '\r\n').encode('utf-8'))
        return claims

    def read(self, rel):
        return json.loads((self.run / rel).read_text(encoding='utf-8'))

    def test_a_line_is_found_by_words_that_it_alone_has(self):
        ls = dk.Lines.of_script(self.run, 1)
        self.assertEqual((ls.id('minus four'), ls.number('nineteen'), ls.has('no such words')), ('L001', 2, False))
        self.assertEqual(ls.fill('See {{minus four}} and {{that day}}.'), 'See L001 and L002.')
        for words, why in (('ee', 'lines L001, L002'), ('no such words', 'no line')):
            with self.assertRaises(dk.KitError) as e:                    # words two lines share, or none has, name no line
                ls.id(words)
            self.assertIn(why, str(e.exception))
        # a cut inside a line falls on a phrase: its place among the line's words as the captions count them
        self.assertEqual((ls.word_at('L001', 'ground is'), ls.word_at('L002', 'and nineteen')), (2, 5))
        with self.assertRaises(dk.KitError):
            ls.word_at('L001', 'not said here')

    def test_the_script_is_written_sized_and_tied_to_its_claims(self):
        claims = self.start()
        r = dk.write_script(self.run, 1, self.BEATS, cue_scope=self.CUES, claim_lines=self.CLAIMS)
        doc = self.read('40-plans/video-01/script.json')
        self.assertEqual([x['id'] for x in doc['lines']], ['L001', 'L002', 'L003', 'L004'])
        self.assertEqual((doc['language'], doc['pace_wpm']), ('en', 150.0))
        self.assertEqual((doc['lines'][1]['pause_total_s'], doc['lines'][2]['cue_scope']), (1.5, 'this line only'))
        self.assertEqual((r['lines'], r['words'], r['holds_s'], r['changed'], r['forecast_s']), (4, 26, 1.5, True, 12.6))
        # the beats are laid out to end on the locked length, the held silence counted in its beat
        self.assertEqual([(s['beat'], s['line_start'], s['line_end'], s['words'], s['end_s']) for s in r['sizes']],
                         [('B01', 1, 2, 11, 9.3), ('B02', 3, 4, 15, 20.0)])
        self.assertEqual(self.read('workbench/script/lines.json')['L004'], 'Nobody builds that way here.')
        raw = claims.read_bytes()
        self.assertTrue(b'\r\n' in raw and b'\r\r' not in raw)            # a file of the run keeps its own line endings
        self.assertEqual({c['id']: c['line_refs'] for c in json.loads(raw)['claims']},
                         {'C01': ['L001'], 'C02': ['L002', 'L003'], 'C03': []})
        before = (self.run / '40-plans/video-01/script.json').read_bytes()
        with self.assertRaises(dk.KitError):                              # a cue scope for a line the script does not hold
            dk.write_script(self.run, 1, self.BEATS, cue_scope={'A line that was cut.': 'x'})
        self.assertEqual((self.run / '40-plans/video-01/script.json').read_bytes(), before)
        # once the narration is recorded, the same script is written again freely and a changed one is refused
        put(self.run / '50-audio/video-01/manifest.json', {'parts': []})
        self.assertFalse(dk.write_script(self.run, 1, self.BEATS, cue_scope=self.CUES, claim_lines=self.CLAIMS)['changed'])
        with self.assertRaises(dk.KitError) as e:
            dk.write_script(self.run, 1, [('B01', ['A new first line.'])])
        self.assertIn('recorded', str(e.exception))
        self.assertEqual((self.run / '40-plans/video-01/script.json').read_bytes(), before)
        self.assertTrue(dk.write_script(self.run, 1, [('B01', ['A new first line.'])], recorded_ok=True)['changed'])
        # claim ties are the research's notes, never a check (the owner, 2026-12-10): words in no line and an unknown
        # claim are reported back, and the script is written all the same
        r = dk.write_script(self.run, 1, [('B01', ['Another first line.'])], claim_lines={'C01': ['never thaws'], 'C09': ['x']},
                            recorded_ok=True)
        self.assertEqual((r['changed'], r['claims_untied']), (True, ['C09: not in claims.json', 'C01: "never thaws"']))
        self.assertEqual(self.read('workbench/script/lines.json'), {'L001': 'Another first line.'})

    def test_the_scene_plan_and_the_notes_follow_the_script(self):
        self.start()
        dk.write_script(self.run, 1, self.BEATS)
        with self.assertRaises(dk.KitError) as e:                         # a beat of the script with no entry
            dk.write_scene_plan(self.run, 1, {'B01': {'narrative_job': 'the ground'}})
        self.assertIn('B02', str(e.exception))
        dk.write_scene_plan(self.run, 1, {'B01': {'narrative_job': 'the ground'}, 'B02': {'narrative_job': 'the pile'}},
                            {'audience_promise': 'why the houses stand on stilts'})
        bm = self.read('40-plans/video-01/beat-map.json')
        self.assertEqual(bm['target_length_s'], 20)
        self.assertEqual([(b['id'], b['line_start'], b['line_end'], b['end_s'], b['narrative_job']) for b in bm['beats']],
                         [('B01', 1, 2, 9.3, 'the ground'), ('B02', 3, 4, 20.0, 'the pile')])
        self.assertEqual(self.read('40-plans/video-01/blueprint.json'), {'audience_promise': 'why the houses stand on stilts'})
        (dk.bench(self.run, 1) / 'reads-taken.md').write_text('Taken from the read: nothing.\n', encoding='utf-8')
        out = dk.write_notes(self.run, 1, '# Notes\n\n{{house sinks}} is said quietly.\n\n\n\n__HOLDS__\n\n__READS__\n__NONE__\n',
                             {'__READS__': 'reads-taken.md', '__NONE__': 'not-there.md'})
        text = Path(out['file']).read_text(encoding='utf-8')
        self.assertEqual(Path(out['file']), self.run / '40-plans/video-01/editorial-review.md')
        self.assertIn('L003 is said quietly.', text)
        self.assertIn('- Hold after L002 ("So the houses stand on stilts."), 1.5 s in all, made in the edit: the stilts '
                      'are looked at. Seen: the stilts. Heard: wind.', text)
        self.assertIn('Taken from the read: nothing.', text)
        self.assertTrue('__' not in text and '\n\n\n' not in text)
        # a line put in before it: the same notes name the line by its new number
        dk.write_script(self.run, 1, [('B01', ['A line put in first.'] + self.BEATS[0][1]), self.BEATS[1]])
        again = dk.write_notes(self.run, 1, '{{house sinks}} is said quietly.')
        self.assertEqual(Path(again['file']).read_text(encoding='utf-8'), 'L004 is said quietly.')

    def test_a_drawn_scene_is_a_shot_with_the_films_paper_and_a_drawing(self):
        self.start()
        dk.write_script(self.run, 1, self.BEATS)
        dk.write_scene_plan(self.run, 1, {'B01': {}, 'B02': {}})
        p = dk.ShotPlan(self.run, 1)
        p.shot('street', 'B01', 'never thaws', comp='place-wide', fam='establish', new='a street on frozen ground',
               prompt='A street of houses on stilts.')
        with self.assertRaises(dk.KitError):                   # a paper alone shows nothing
            p.shot('heat', 'B02', 'Drive a pile', comp='diagram', fam='explain', new='where the heat goes', ground=True)
        with self.assertRaises(dk.KitError):                   # one of the three, never two
            p.shot('heat', 'B02', 'Drive a pile', comp='diagram', fam='explain', new='where the heat goes', ground=True,
                   prompt='A diagram.', overlay='the heat drawn as arrows')
        with self.assertRaises(dk.KitError):                   # a drawn scene moves by its drawing
            p.shot('heat', 'B02', 'Drive a pile', comp='diagram', fam='explain', new='where the heat goes', ground=True,
                   overlay='the heat drawn as arrows', clip=p.take('It moves.', 3))
        p.shot('heat', 'B02', 'Drive a pile', 'Nobody builds', comp='diagram', fam='explain', new='where the heat goes',
               ground={'color': '#efe7d6', 'paper': 0.3}, overlay='the heat drawn as arrows from the pile into the ice')
        self.assertEqual(p.write(), {'shots': 2, 'own_pictures': 1, 'drawn_scenes': 1, 'drawings': 1, 'reuses': 0,
                                     'takes': 0, 'take_seconds': 0})
        heat = self.read('60-visuals/video-01/shot-plan.json')['shots'][1]
        self.assertEqual(heat['ground'], {'color': '#efe7d6', 'paper': 0.3})
        self.assertNotIn('frame_prompt', heat)
        self.assertTrue(heat['diagram_or_overlay'].startswith('the heat drawn'))
        # the image model is given no job for it
        put(self.run / '60-visuals/video-01/style-lock.json', {'style_prompt': 'Flat ink.'})
        self.assertEqual([s['id'] for s in dk.Stills(dk.Kit(self.run, 1)).shots()], ['S001'])

    def test_the_shot_plan_is_numbered_from_named_shots_tied_to_their_words(self):
        self.start()
        dk.write_script(self.run, 1, self.BEATS)
        dk.write_scene_plan(self.run, 1, {'B01': {}, 'B02': {}})
        put(self.run / '40-plans/video-01/direction-lock.json', {'treatment': 'T2', 'production_rev': 3})
        p = dk.ShotPlan(self.run, 1)
        p.shot('street', 'B01', 'never thaws', comp='place-wide', fam='establish', new='a street on frozen ground',
               prompt='A street of houses on stilts.', clip=p.take('Snow drifts across the street.', 5, sound='keep'))
        p.shot('stilts', 'B01', ('houses stand', 'on stilts'), comp='object-close', fam='detail', new='the stilts close',
               prompt='Concrete stilts under a house.', refs=['street'], content_note='nobody in sight')
        p.shot('pile', 'B02', 'Drive a pile', comp='section', fam='evidence', new='a pile going in',
               prompt='A pile over warm ground.', clip=p.take('The pile sinks.', 3, mode='flf', lead=2.0, end='pile-sunk',
                                                              blend=True))
        p.shot('pile-sunk', 'B02', 'Nobody builds', comp='section', fam='evidence', new='the pile sunk',
               prompt='A sunk pile.')
        p.shot('street-again', 'B02', ('Nobody builds', 'that way'), comp='place-wide', fam='callback', reuses='street',
               new='the street again')
        self.assertEqual(p.write(note='plain painted scenes'),
                         {'shots': 5, 'own_pictures': 4, 'drawn_scenes': 0, 'drawings': 0, 'reuses': 1, 'takes': 2,
                          'take_seconds': 8})
        plan = self.read('60-visuals/video-01/shot-plan.json')
        self.assertEqual((plan['treatment'], plan['production_rev'], plan['note']), ('T2', 3, 'plain painted scenes'))
        self.assertEqual([x['id'] for x in plan['shots']], ['S001', 'S002', 'S003', 'S004', 'S005'])
        s = {x['name']: x for x in plan['shots']}
        self.assertEqual((s['stilts']['line_start'], s['stilts']['start_word'], s['stilts']['content_note']),
                         ('L002', 5, 'nobody in sight'))
        self.assertEqual(s['stilts']['refs'], [str(self.run / '60-visuals/video-01/stills/S001.png')])
        self.assertEqual(s['pile']['motion'], {'prompt': 'The pile sinks.', 'seconds': 3, 'mode': 'flf', 'fps': 30,
                                               'lead_hold_s': 2.0, 'sound': 'drop', 'end_still': 'S004',   # a later shot's still
                                               'blend_steps': True})
        self.assertNotIn('blend_steps', s['street']['motion'])
        self.assertEqual((s['street']['medium'], s['street-again']['reuses'], s['street-again']['start_word']),
                         ('clip', 'S001', 3))
        q = dk.ShotPlan(self.run, 1)
        q.shot('late', 'B01', 'Drive a pile', comp='c', fam='f', new='n', prompt='A pile.')   # a line of another beat
        with self.assertRaises(dk.KitError) as e:
            q.build()
        self.assertIn('not inside beat B01', str(e.exception))
        q = dk.ShotPlan(self.run, 1)
        q.shot('again', 'B01', 'never thaws', comp='c', fam='f', new='n', reuses='later')     # only an earlier shot comes back
        with self.assertRaises(dk.KitError):
            q.build()
        # a change built from its end: the earlier shot's picture is made from the later, whole one
        q = dk.ShotPlan(self.run, 1)
        q.shot('short', 'B01', 'never thaws', comp='section', fam='f', new='n', prompt='The stem stops short.',
               refs=['whole'])
        q.shot('whole', 'B01', ('houses stand', 'on stilts'), comp='section', fam='f', new='n',
               prompt='A stem that turns up.')
        self.assertEqual(q.build()[0]['refs'], [str(self.run / '60-visuals/video-01/stills/S002.png')])
        q = dk.ShotPlan(self.run, 1)                                      # each drawn from the other: neither could be
        q.shot('a', 'B01', 'never thaws', comp='c', fam='f', new='n', prompt='A.', refs=['b'])
        q.shot('b', 'B01', ('houses stand', 'on stilts'), comp='c', fam='f', new='n', prompt='B.', refs=['a'])
        with self.assertRaises(dk.KitError) as e:
            q.build()
        self.assertIn('whose picture is drawn from it', str(e.exception))
        q = dk.ShotPlan(self.run, 1)                                      # a shot that shows another's has none to draw from
        q.shot('a', 'B01', 'never thaws', comp='c', fam='f', new='n', prompt='A.')
        q.shot('b', 'B01', ('houses stand', 'on stilts'), comp='c', fam='f', new='n', reuses='a')
        q.shot('c', 'B02', 'Drive a pile', comp='c', fam='f', new='n', prompt='C.', refs=['b'])
        with self.assertRaises(dk.KitError) as e:
            q.build()
        self.assertIn("another shot's picture", str(e.exception))
        q = dk.ShotPlan(self.run, 1)                                      # a name no shot has
        q.shot('a', 'B01', 'never thaws', comp='c', fam='f', new='n', prompt='A.', refs=['nobody'])
        with self.assertRaises(dk.KitError):
            q.build()
        with self.assertRaises(dk.KitError):                              # a picture of its own or another shot's: one of the two
            q.shot('neither', 'B01', 'never thaws', comp='c', fam='f', new='n')

    def test_a_shot_put_in_before_pictures_already_drawn_is_refused(self):
        # stills, drawings (@draw("S012")) and hand framings are keyed by number: in one film's fix round a shot
        # put in mid-film after 73 pictures were drawn would have moved every later picture to the wrong shot
        self.start()
        dk.write_script(self.run, 1, self.BEATS)
        dk.write_scene_plan(self.run, 1, {'B01': {}, 'B02': {}})

        def plan(extra):
            p = dk.ShotPlan(self.run, 1)
            p.shot('street', 'B01', 'never thaws', comp='c', fam='f', new='n', prompt='A street.')
            if extra:
                p.shot('lamp', 'B01', ('houses stand', 'on stilts'), comp='c', fam='f', new='n', prompt='A lamp.')
            p.shot('pile', 'B02', 'Drive a pile', comp='c', fam='f', new='n', prompt='A pile.')
            return p
        plan(False).write()
        plan(True).write()                                  # no picture drawn yet: the numbers are free to move
        plan(False).write()
        stills = self.run / '60-visuals/video-01/stills'
        stills.mkdir(parents=True, exist_ok=True)
        (stills / 'S002.png').write_bytes(b'pile')
        with self.assertRaises(dk.KitError) as e:
            plan(True).write()
        self.assertIn('pile S002 -> S003', str(e.exception))
        self.assertEqual([x['name'] for x in self.read('60-visuals/video-01/shot-plan.json')['shots']], ['street', 'pile'])
        self.assertEqual(plan(True).write(renumber=True)['shots'], 3)    # its files moved to the new number first

    def test_one_wrong_detail_is_touched_up_in_the_picture_itself(self):
        # a final reader of one film saw two sweet potatoes at the end of a row of potatoes (2026-12-01): drawn
        # again from its words, the whole row and the strips drawn over it would have moved. A shot could not name its
        # own picture, so there was no way to change one thing and keep the rest
        import hashlib
        self.start()
        dk.write_script(self.run, 1, self.BEATS)
        dk.write_scene_plan(self.run, 1, {'B01': {}, 'B02': {}})
        vis = self.run / '60-visuals/video-01'
        keep = 'Keep the picture exactly as it is. Change only this: the two long tubers at the right become potatoes.'

        def plan(touched):
            p = dk.ShotPlan(self.run, 1)
            p.shot('row', 'B01', 'never thaws', comp='c', fam='f', new='n',
                   prompt=keep if touched else 'A row of potatoes.', refs=['row'] if touched else ())
            p.shot('row-again', 'B02', 'Drive a pile', comp='c', fam='f', new='n', reuses='row')
            return p
        with self.assertRaises(dk.KitError) as e:                         # nothing drawn yet: nothing to touch up
            plan(True).write()
        self.assertIn('has none yet', str(e.exception))
        def sha(b):
            return hashlib.sha256(b).hexdigest()
        plan(False).write()
        (vis / 'stills').mkdir(parents=True, exist_ok=True)
        (vis / 'stills' / 'S001.png').write_bytes(b'row')
        put(vis / 'stills-provenance.json', {'images': {str(vis / 'stills' / 'S001.png'): {
            'shot_id': 'S001', 'made_at': '2026-11-30T10:00:00',
            'frame_prompt_sha256': sha(b'a row of potatoes.')}}})
        plan(True).write()
        base = vis / 'still-bases' / 'S001.png'
        self.assertEqual(self.read('60-visuals/video-01/shot-plan.json')['shots'][0]['refs'], [str(base)])
        self.assertEqual(base.read_bytes(), b'row')                       # the picture as it stood, kept
        st = dk.Stills(dk.Kit(self.run, 1), python_cmd='none.cmd', root='none')
        self.assertEqual((st.state(), st.todo()), ({'S001': 'older prompt'}, ['S001']))   # waits for nothing but its copy
        (vis / 'stills' / 'S001.png').write_bytes(b'row, touched up')    # drawn from the copy, as the gate records it
        put(vis / 'stills-provenance.json', {'images': {str(vis / 'stills' / 'S001.png'): {
            'shot_id': 'S001', 'made_at': '2026-12-01T10:00:00',
            'frame_prompt_sha256': sha(' '.join(keep.lower().split()).encode('utf-8')),
            'refs': [{'file': str(base), 'sha256': sha(b'row')}]}}})
        st = dk.Stills(dk.Kit(self.run, 1), python_cmd='none.cmd', root='none')
        self.assertEqual((st.state(), st.todo()), ({'S001': 'made'}, []))
        plan(True).write()                                                # written again: the copy is never replaced
        self.assertEqual(base.read_bytes(), b'row')                       # by the touched-up picture (or a failed one)
        self.assertEqual(dk.Kit(self.run, 1).root_of('S001'), 'S001')     # still its own family for framing

    def test_a_read_is_answered_by_the_readers_numbers_and_by_todays(self):
        self.start()
        dk.write_script(self.run, 1, self.BEATS)
        rev = self.run / '40-plans/video-01/reviews'
        put(rev / 'script-r1.json', {'subject_snapshot': {'L001': 'The ground here never thaws.',
                                                           'L002': 'Drive a pile into warm ground, and the house sinks.'}})
        put(rev / 'script-r1-answers.json', {'answers': {'F1': {}, 'F2': {}}, 'reconcile': {'B01': {'planned': 'x'}}})
        a = dk.Answers(self.run, 1)
        self.assertEqual((a.round, a.L('house sinks'), a.N('house sinks')), (1, 'L002', 'L003'))
        a.answer('F1', 'revised', [a.L('house sinks')], 'said more plainly', cause='two ideas in one line')
        a.answer('F2', 'kept', [], 'the breath before the turn', kept_because='subjective')
        a.reconcile('B01', 'same', 'as planned')
        a.notes({'house sinks': 'the same fact, one idea at a time'})
        with self.assertRaises(dk.KitError):
            a.answer('F9', 'kept', [], 'no such finding')
        self.assertEqual(a.save(), {'answered': 2, 'reconciled': 1, 'notes': 1, 'other_changes': 0})
        doc = self.read('40-plans/video-01/reviews/script-r1-answers.json')
        self.assertEqual(doc['answers']['F1'], {'action': 'revised', 'lines': ['L002'], 'note': 'said more plainly',
                                                'cause': 'two ideas in one line'})
        self.assertEqual(doc['answers']['F2']['kept_because'], 'subjective')
        self.assertEqual((doc['reconcile']['B01']['verdict'], doc['reconcile']['B01']['planned']), ('same', 'x'))
        self.assertEqual(doc['revision_notes'], {'L003': 'the same fact, one idea at a time'})

    def test_a_final_read_is_answered_by_places_in_the_film(self):
        self.start()
        dk.write_script(self.run, 1, self.BEATS)
        rev = self.run / '40-plans/video-01/reviews'
        put(rev / 'final-r1.json', {'subject_sha256': 'seen', 'subject_snapshot': None})
        put(rev / 'final-r1-answers.json', {'answers': {'F1': {}, 'F2': {}}})
        a = dk.Answers(self.run, 1, 'final')
        with self.assertRaises(dk.KitError):
            a.L('house sinks')                                            # a final read watched an export, not lines
        a.answer('F1', 'revised', [], 'the strips sit above the potatoes now', where=['S066-S067', '06:33-06:52'],
                 verified='at 06:40 the strips stand above the potatoes, taller and bolder')
        a.answer('F2', 'kept', [], 'the berry shot reads as it is', kept_because='marginal')
        a.other_change('sound', ['01:14-01:17'], 'the knife sat too close to the voice', 'measured 7 dB under the voice')
        a.other_change('sound', ['01:14-01:17'], 'the knife sat too close to the voice', 'measured 7.1 dB under it')
        self.assertEqual(a.save(), {'answered': 2, 'reconciled': 0, 'notes': 0, 'other_changes': 1})
        doc = self.read('40-plans/video-01/reviews/final-r1-answers.json')
        self.assertEqual(doc['answers']['F1']['where'], ['S066-S067', '06:33-06:52'])
        self.assertEqual(doc['answers']['F2']['kept_because'], 'marginal')
        self.assertEqual(doc['other_changes'], [{'what': 'sound', 'where': ['01:14-01:17'],     # the same place again
                                                 'why': 'the knife sat too close to the voice',  # replaces the entry
                                                 'verified': 'measured 7.1 dB under it'}])
        # filled again for a newer export: the earlier export's entries go, and only the new export's are named
        b = dk.Answers(self.run, 1, 'final')
        b.other_changes_afresh()
        b.other_change('sound', ['00:00-00:32'], 'the breeze covered the words', 'measured 15 dB under the voice there')
        self.assertEqual(b.save()['other_changes'], 1)
        doc = self.read('40-plans/video-01/reviews/final-r1-answers.json')
        self.assertEqual([r['where'] for r in doc['other_changes']], [['00:00-00:32']])
        self.assertEqual(doc['answers']['F1']['where'], ['S066-S067', '06:33-06:52'])   # the answers stay as they were

    def test_wording_answers_follow_their_lines(self):
        self.start()
        dk.write_script(self.run, 1, self.BEATS)
        put(self.run / '40-plans/video-01/claim-wording.json', {'how': '...', 'answers': {
            'L001': {'text': 'The ground here never thaws.', 'how': ''},
            'L003': {'text': 'A line that was since rewritten.', 'how': 'plain', 'why': 'old'},
            'L004': {'text': 'Nobody builds that way here.', 'how': ''}}})
        self.assertEqual(dk.fill_wording(self.run, 1, [('never thaws', {'how': 'hedged', 'words': 'never'})]),
                         {'answered': 1, 'dropped': ['L003'], 'left': ['L004']})
        got = self.read('40-plans/video-01/claim-wording.json')['answers']
        self.assertEqual((sorted(got), got['L001']['how'], got['L001']['words']), (['L001', 'L004'], 'hedged', 'never'))
        # no hedge is required or checked any more (the owner, 2026-12-10): older runs' answers are only kept on their lines
        self.assertEqual(dk.fill_wording(self.run, 1, [('never thaws', {'how': 'hedged', 'words': 'probably'})])['answered'], 1)

    def test_the_builder_templates_are_copied_once_and_run_from_the_run(self):
        self.start()
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = dk.main(['workbench', '--run', str(self.run), '--video', '1'])
        self.assertEqual((code, len(json.loads(out.getvalue())['made'])), (0, len(dk.WORKBENCH_FILES)))

        def fill(path, mark, with_):
            text = path.read_text(encoding='utf-8')
            self.assertEqual(text.count(mark), 1, path.name)
            path.write_text(text.replace(mark, with_), encoding='utf-8')
        script, plan = dk.bench(self.run, 1) / 'build_script.py', dk.bench(self.run, 1) / 'build_plan.py'
        shots = dk.bench(self.run, 1, 'shots') / 'build_shots.py'
        for part, name in (('picture', 'build_picture.py'), ('sound', 'build_sound.py')):   # the edit's two builders
            text = (dk.bench(self.run, 1, part) / name).read_text(encoding='utf-8')
            self.assertIn(f'STUDIO_SCRIPTS = r"{dk.SCRIPTS.as_posix()}"', text, name)
            self.assertNotIn('runs/', text.replace(str(self.run.as_posix()), ''), name)
        fill(script, 'BEATS = [\n', 'BEATS = [("B01", ["The ground here never thaws.", "Nobody builds that way here."]),\n')
        fill(plan, 'B = {}\n', 'B = {"B01": {"narrative_job": "the ground"}}\n')
        fill(shots, '# SHOTS\n', 'shot("street", "B01", "never thaws", "Nobody builds", comp="place-wide", '
                                 'fam="establish", new="a street on frozen ground", prompt="A street of houses.")\n')
        again = dk.workbench(self.run, 1)                                 # a builder already there is the director's
        self.assertEqual((again['made'], len(again['left_as_they_were'])), ([], len(dk.WORKBENCH_FILES)))
        self.assertIn('never thaws', script.read_text(encoding='utf-8'))
        for f in (script, plan, dk.bench(self.run, 1) / 'write_notes.py', shots):
            r = subprocess.run([sys.executable, str(f)], capture_output=True, text=True, cwd=self.tmp)
            self.assertEqual(r.returncode, 0, f.name + ': ' + r.stderr[-600:])
        self.assertEqual(len(self.read('40-plans/video-01/script.json')['lines']), 2)
        self.assertEqual(self.read('40-plans/video-01/beat-map.json')['beats'][0]['narrative_job'], 'the ground')
        self.assertEqual(self.read('60-visuals/video-01/shot-plan.json')['shots'][0]['line_end'], 'L002')
        self.assertIn('# Editorial review', (self.run / '40-plans/video-01/editorial-review.md').read_text(encoding='utf-8'))
        for name in dk.WORKBENCH_FILES:                                   # every template is a program
            compile((dk.STUDIO / 'reference/templates/workbench' / name).read_text(encoding='utf-8'), name, 'exec')


class TheSystemStandsOnItsOwn(unittest.TestCase):
    def test_nothing_reusable_points_into_a_run_a_temporary_or_a_development_folder(self):
        # Everything a run needs is in STUDIO or in the run (manual 08). A path into one film's run, into a temp
        # folder or into a development workspace is a hidden dependency: the next run would break without it.
        studio = dk.STUDIO
        files = [p for pat in ('scripts/*.py', 'scripts/*.mjs', 'scripts/*.json', 'reference/*.md',
                               'reference/templates/**/*', 'machine/**/*', 'README.md') for p in studio.glob(pat)]
        files += [studio.parent / 'commands' / 'create-video.md', studio.parent / 'agents' / 'static-cold-reader.md']
        bad = re.compile('|'.join([
            r'create-video-' + 'dev',                         # the development workspace
            r'AppData[\\/]+Local[\\/]+' + 'Temp', 'scratch' + 'pad',     # temporary folders
            r'runs[\\/]+\d{8}-\d{6}']), re.I)                 # one film's run folder
        found = []
        for p in files:
            if p.is_file() and p.suffix.lower() in ('.py', '.mjs', '.json', '.md', '.cmd', '.txt', ''):
                for n, line in enumerate(p.read_text(encoding='utf-8', errors='replace').splitlines(), 1):
                    if bad.search(line):
                        found.append(f'{p.relative_to(studio.parent)}:{n}: {line.strip()[:120]}')
        self.assertEqual(found, [])
        self.assertGreater(len(files), 30)                    # the scan really saw the system


if __name__ == '__main__':
    unittest.main()
