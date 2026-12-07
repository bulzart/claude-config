"""Real drawings beyond lines and words (2026-12-06): a picture of the film placed in a drawing, vector shapes from SVG
path data and simple SVG files drawn stroke by stroke and then filled, one outline changing into another, reveals (a
wipe, a brush that uncovers) on any element, and a ground for a scene that is only drawn. Local work only: tiny
renders, no API calls."""
from __future__ import annotations

import importlib.util
import json
import math
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / 'scripts' / 'draw_tool.py'
HAVE_FFMPEG = shutil.which('ffmpeg') is not None and shutil.which('ffprobe') is not None


def load_tool():
    spec = importlib.util.spec_from_file_location('draw_tool_vector_under_test', TOOL)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


DT = load_tool()


def cli(*args, expected=0):
    r = subprocess.run([sys.executable, '-B', str(TOOL), *map(str, args)], capture_output=True, text=True, check=False)
    try:
        out = json.loads(r.stdout)
    except ValueError:
        raise AssertionError(f'the CLI reply is not JSON: {r.stdout}\n{r.stderr}')
    if expected is not None:
        assert r.returncode == expected, f'expected exit {expected}, got {r.returncode}: {out}'
    return out


SQUARE_SVG = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">'
              '<title>a test square with a hole</title>'
              '<g transform="translate(10 10)">'
              '<path d="M0 0 H80 V80 H0 Z M20 20 V60 H60 V20 Z" fill="#aa0000"/>'
              '<circle cx="40" cy="40" r="10" fill="#0000aa" stroke="#000000" stroke-width="2"/>'
              '</g></svg>')
BAD_SVG = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">'
           '<defs><linearGradient id="g"><stop offset="0" stop-color="#fff"/></linearGradient></defs>'
           '<rect x="10" y="10" width="80" height="80" fill="url(#g)"/><text x="10" y="50">BRAND</text></svg>')


def frame(spec, t, folder):
    """One frame of a spec in `folder`, as an RGBA image at the canvas size."""
    p = Path(folder) / 'spec.json'
    p.write_text(json.dumps(spec), encoding='utf-8')
    s, cw, ch = DT.load_spec(p)
    return DT.render_frame(s, s['elements'], t, int(t * s.get('fps', 10)), cw, ch, 2, s['dur_s'], s.get('fps', 10))


def alpha_at(img, fx, fy):
    return img.getpixel((int(fx * img.width), int(fy * img.height)))[3]


class PathDataTests(unittest.TestCase):
    """SVG path data is read whole: every command, relative and absolute, curves and arcs as short steps."""

    def test_lines_relative_and_closed(self):
        subs = DT.parse_path_d('M10 10 h20 v20 h-20 z m40 0 L90 10 90 30')
        self.assertEqual(len(subs), 2)
        self.assertEqual(subs[0]['points'], [(10.0, 10.0), (30.0, 10.0), (30.0, 30.0), (10.0, 30.0)])
        self.assertTrue(subs[0]['closed'])
        # after z the pen is back at the start of the closed outline: "m40 0" starts from (10, 10)
        self.assertEqual(subs[1]['points'], [(50.0, 10.0), (90.0, 10.0), (90.0, 30.0)])
        self.assertFalse(subs[1]['closed'])

    def test_curves_end_where_they_say(self):
        subs = DT.parse_path_d('M0 0 C0 50 100 50 100 0 S200 -50 200 0 Q250 80 300 0 T400 0')
        pts = subs[0]['points']
        self.assertEqual(pts[-1], (400.0, 0.0))
        for x in (100.0, 200.0, 300.0):
            self.assertTrue(any(abs(p[0] - x) < 1e-6 and abs(p[1]) < 1e-6 for p in pts), x)
        # the first cubic bulges downwards (positive y) to three quarters of its control height at the middle
        mid = min(pts, key=lambda p: abs(p[0] - 50))
        self.assertAlmostEqual(mid[1], 37.5, delta=1.0)

    def test_an_arc_is_a_circle_and_its_flags_may_be_written_together(self):
        subs = DT.parse_path_d('M50 5 A45 45 0 1 1 49.9 5 Z')
        for x, y in subs[0]['points']:
            self.assertAlmostEqual(math.hypot(x - 50, y - 50), 45, delta=0.6)
        packed = DT.parse_path_d('M0 0a10 10 0 0110 10')      # flags "0" and "1" with no space before the 10
        self.assertEqual(packed[0]['points'][-1], (10.0, 10.0))

    def test_what_cannot_be_read_is_an_error_never_a_skip(self):
        for bad in ('M0 0 X5 5', '10 10 L5 5', 'M0 0 L5'):
            with self.assertRaises(ValueError, msg=bad):
                DT.parse_path_d(bad)


class SvgReaderTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_shapes_groups_transforms_and_plain_colours(self):
        p = self.dir / 'sq.svg'
        p.write_text(SQUARE_SVG, encoding='utf-8')
        got = DT.read_svg(p)
        self.assertEqual(got['viewbox'], [0.0, 0.0, 100.0, 100.0])
        self.assertEqual(got['unsupported'], [])
        self.assertEqual([s['fill'] for s in got['shapes']], ['#aa0000', '#0000aa'])
        self.assertEqual(got['shapes'][1]['stroke'], '#000000')
        outer = got['shapes'][0]['subpaths'][0]['points']
        self.assertEqual(outer[0], (10.0, 10.0))            # moved by the group's translate
        self.assertEqual(len(got['shapes'][0]['subpaths']), 2)

    def test_what_the_reader_does_not_draw_is_listed(self):
        p = self.dir / 'bad.svg'
        p.write_text(BAD_SVG, encoding='utf-8')
        got = DT.read_svg(p)
        self.assertTrue(any('url(#g)' in u for u in got['unsupported']), got['unsupported'])
        self.assertTrue(any('<text>' in u for u in got['unsupported']), got['unsupported'])

    def test_a_render_refuses_such_a_file_until_the_spec_accepts_the_loss(self):
        (self.dir / 'bad.svg').write_text(BAD_SVG, encoding='utf-8')
        el = {'id': 'b', 'type': 'shape', 'svg': 'bad.svg', 'center': [0.5, 0.5], 'w': 0.5}
        spec = {'canvas': '96x54', 'fps': 10, 'dur_s': 0.5, 'elements': [el]}
        with self.assertRaises(ValueError) as ctx:
            frame(spec, 0.2, self.dir)
        self.assertIn('does not draw', str(ctx.exception))
        (self.dir / 'spec.json').write_text(json.dumps(spec), encoding='utf-8')
        out = cli('check', '--spec', self.dir / 'spec.json', expected=1)
        self.assertFalse(out['ok'])
        self.assertTrue(any('<text>' in p for p in out['problems']), out['problems'])
        # accepted knowingly, the rect is still not painted (its paint is no plain colour): nothing to draw
        spec['elements'][0]['skip_unsupported'] = True
        img = frame(spec, 0.2, self.dir)
        self.assertEqual(alpha_at(img, 0.5, 0.5), 0)


class VectorRenderTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        (self.dir / 'sq.svg').write_text(SQUARE_SVG, encoding='utf-8')

    def tearDown(self):
        self.tmp.cleanup()

    def spec(self, *elements, dur=2.0):
        return {'canvas': '160x90', 'fps': 10, 'dur_s': dur, 'elements': list(elements)}

    def test_an_svg_is_drawn_first_and_filled_after_with_its_hole_kept(self):
        el = {'id': 'sq', 'type': 'shape', 'svg': 'sq.svg', 'center': [0.5, 0.5], 'h': 0.9,
              'in': {'kind': 'draw', 'start_s': 0.0, 'dur_s': 1.0}, 'fill_in': {'start_s': 1.0, 'dur_s': 0.5}}
        early = frame(self.spec(el), 0.5, self.dir)
        late = frame(self.spec(el), 1.9, self.dir)
        # the red body (between the outer edge and the hole): empty while the outline is drawn, red once filled
        body = (0.5 - 0.30 * 90 / 160, 0.5)
        self.assertLess(alpha_at(early, *body), 40)
        px = late.getpixel((int(body[0] * late.width), int(body[1] * late.height)))
        self.assertGreater(px[3], 240)
        self.assertGreater(px[0], 140)
        self.assertLess(px[2], 40)
        # the hole between the body and the blue circle stays open
        hole = (0.5 - 0.17 * 90 / 160, 0.5)
        self.assertLess(alpha_at(late, *hole), 40)
        # the blue circle in the middle
        mid = late.getpixel((late.width // 2, late.height // 2))
        self.assertGreater(mid[2], 140)
        # something of the outline is there early
        self.assertGreater(early.getchannel('A').getextrema()[1], 80)

    def test_path_data_in_a_box_on_a_plain_path(self):
        el = {'id': 'tri', 'type': 'path', 'd': 'M0 100 L50 0 L100 100 Z', 'center': [0.5, 0.5], 'h': 0.8,
              'fill': '#00aa00', 'stroke': '#003300', 'width': 6}
        img = frame(self.spec(el), 1.0, self.dir)
        px = img.getpixel((img.width // 2, int(img.height * 0.7)))
        self.assertGreater(px[1], 120)
        self.assertEqual(alpha_at(img, 0.1, 0.2), 0)
        facts = DT.spec_facts(self.spec(el))
        self.assertEqual(facts['colors'], ['#003300', '#00aa00'])

    def test_a_morph_is_its_first_outline_then_its_second(self):
        el = {'id': 'm', 'type': 'morph', 'from': {'d': 'M0 40 H100 V60 H0 Z'}, 'to': {'d': 'M40 0 H60 V100 H40 Z'},
              'viewbox': [0, 0, 100, 100], 'center': [0.5, 0.5], 'h': 0.8, 'fill': '#2f6f8f',
              'over': {'start_s': 0.5, 'dur_s': 1.0}}
        first = frame(self.spec(el), 0.2, self.dir)
        last = frame(self.spec(el), 1.8, self.dir)
        side, top = (0.5 - 0.3 * 90 / 160, 0.5), (0.5, 0.2)
        self.assertGreater(alpha_at(first, *side), 200)     # the bar lies flat
        self.assertEqual(alpha_at(first, *top), 0)
        self.assertEqual(alpha_at(last, *side), 0)          # then stands upright
        self.assertGreater(alpha_at(last, *top), 200)


class PictureAndRevealTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        from PIL import Image
        Image.new('RGB', (80, 40), (200, 30, 30)).save(self.dir / 'pic.png')

    def tearDown(self):
        self.tmp.cleanup()

    def spec(self, *elements, dur=2.0, **over):
        return {'canvas': '160x90', 'fps': 10, 'dur_s': dur, 'elements': list(elements), **over}

    def test_a_picture_of_the_run_is_placed_and_keeps_its_shape(self):
        el = {'id': 'p', 'type': 'image', 'file': 'pic.png', 'center': [0.5, 0.5], 'w': 0.8}
        img = frame(self.spec(el), 1.0, self.dir)
        self.assertEqual(img.getpixel((img.width // 2, img.height // 2))[:3], (200, 30, 30))
        # 0.8 of the short side wide (72 of 160), half as tall (36 of 90): nothing above or beside it
        self.assertEqual(alpha_at(img, 0.5, 0.2), 0)
        self.assertEqual(alpha_at(img, 0.2, 0.5), 0)
        self.assertGreater(alpha_at(img, 0.5, 0.35), 200)

    def test_a_file_outside_the_run_is_refused(self):
        outside = Path(tempfile.gettempdir()) / 'draw-tool-test-outside.png'
        from PIL import Image
        Image.new('RGB', (4, 4), (0, 0, 0)).save(outside)
        try:
            el = {'id': 'p', 'type': 'image', 'file': str(outside), 'center': [0.5, 0.5], 'w': 0.5}
            with self.assertRaises(ValueError) as ctx:
                frame(self.spec(el), 0.5, self.dir)
            self.assertIn('outside the run', str(ctx.exception))
            rows = DT.spec_files(self.spec(el), self.dir)
            self.assertIn('outside the run', rows[0]['problem'])
        finally:
            outside.unlink()

    def test_a_run_reaches_its_own_stills_from_the_drawings_folder(self):
        run = self.dir / 'run'
        (run / '60-visuals' / 'video-01' / 'drawings').mkdir(parents=True)
        (run / '60-visuals' / 'video-01' / 'stills').mkdir()
        (run / 'state.json').write_text('{}', encoding='utf-8')
        shutil.copy(self.dir / 'pic.png', run / '60-visuals' / 'video-01' / 'stills' / 'S001.png')
        base = run / '60-visuals' / 'video-01' / 'drawings'
        self.assertEqual(DT.run_root(base), run.resolve())
        self.assertTrue(DT.asset_path('../stills/S001.png', base).is_file())
        with self.assertRaises(ValueError):
            DT.asset_path('../../../../pic.png', base)       # the folder above the run

    def test_a_wipe_shows_one_side_first_and_all_of_it_at_the_end(self):
        el = {'id': 'p', 'type': 'image', 'file': 'pic.png', 'center': [0.5, 0.5], 'w': 0.8,
              'in': {'kind': 'wipe', 'from': 'left', 'start_s': 0.0, 'dur_s': 1.0, 'ease': 'linear'}}
        half = frame(self.spec(el), 0.5, self.dir)
        self.assertGreater(alpha_at(half, 0.35, 0.5), 200)
        self.assertEqual(alpha_at(half, 0.65, 0.5), 0)
        done = frame(self.spec(el), 1.5, self.dir)
        self.assertGreater(alpha_at(done, 0.65, 0.5), 200)
        el['in']['from'] = 'center'
        iris = frame(self.spec(el), 0.3, self.dir)
        self.assertGreater(alpha_at(iris, 0.5, 0.5), 200)
        self.assertEqual(alpha_at(iris, 0.3, 0.5), 0)

    def test_a_brush_uncovers_the_top_before_the_bottom(self):
        el = {'id': 'p', 'type': 'image', 'file': 'pic.png', 'center': [0.5, 0.5], 'w': 0.8,
              'in': {'kind': 'paint', 'start_s': 0.0, 'dur_s': 1.0, 'passes': 3, 'ease': 'linear'}}
        early = frame(self.spec(el), 0.3, self.dir)
        self.assertGreater(alpha_at(early, 0.35, 0.36), 200)
        self.assertEqual(alpha_at(early, 0.5, 0.66), 0)
        done = frame(self.spec(el), 1.2, self.dir)
        self.assertGreater(alpha_at(done, 0.5, 0.66), 200)

    def test_a_wipe_takes_an_element_away_too_and_works_on_a_group(self):
        grp = {'id': 'g', 'type': 'group', 'out': {'kind': 'wipe', 'from': 'left', 'start_s': 1.0, 'dur_s': 1.0,
                                                    'ease': 'linear'},
               'children': [{'id': 'r', 'type': 'rect', 'center': [0.5, 0.5], 'w': 0.8, 'h': 0.4, 'fill': '#112233'}]}
        before = frame(self.spec(grp, dur=3.0), 0.5, self.dir)
        self.assertGreater(alpha_at(before, 0.35, 0.5), 200)
        mid = frame(self.spec(grp, dur=3.0), 1.5, self.dir)
        self.assertEqual(alpha_at(mid, 0.35, 0.5), 0)       # gone from the left
        self.assertGreater(alpha_at(mid, 0.65, 0.5), 200)   # still there on the right


PIECES = ROOT / 'tests' / 'fixtures' / 'drawn-pieces'


class KeptPiecesTests(unittest.TestCase):
    """Three pieces made for a real film (a drawn scene of bars that break, a product built stroke by stroke beside
    its cutaway, a reference drawing laid over a painted still) still pass the tool's own check and still draw."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        run = Path(self.tmp.name) / 'run'
        self.base = run / '60-visuals' / 'video-01' / 'drawn-pieces'
        self.base.mkdir(parents=True)
        (run / 'state.json').write_text('{}', encoding='utf-8')
        for p in PIECES.glob('*.json'):
            shutil.copy(p, self.base / p.name)
        shutil.copytree(PIECES / 'reference-drawings', run / '60-visuals' / 'video-01' / 'reference-drawings')

    def tearDown(self):
        self.tmp.cleanup()

    def test_each_kept_piece_passes_the_check_and_draws(self):
        for name, at_least in (('A', 20), ('B', 20), ('C', 1)):
            p = self.base / f'{name}.json'
            out = cli('check', '--spec', p)
            self.assertTrue(out['ok'], (name, out.get('problems')))
            self.assertEqual(out['problems'], [], name)
            s, cw, ch = DT.load_spec(p)
            self.assertGreaterEqual(len(s['elements']), at_least, name)
            t = round(s['dur_s'] * 0.8, 2)
            img = DT.render_frame(s, s['elements'], t, int(t * s['fps']), cw, ch, 1, s['dur_s'], s['fps'])
            box = img.getbbox()
            self.assertIsNotNone(box, f'{name} draws nothing at {t} s')
            # late in each piece the drawing covers a real part of the frame, not a stray mark
            self.assertGreater((box[2] - box[0]) * (box[3] - box[1]), 0.02 * img.width * img.height, name)

    def test_the_picture_a_piece_places_is_named_among_its_files(self):
        out = cli('check', '--spec', self.base / 'C.json')
        files = out['files']
        self.assertEqual(len(files), 1)
        self.assertTrue(str(files[0].get('file') or files[0].get('path') or '').replace('\\', '/').endswith('R01-cut.png'), files)
        self.assertFalse(files[0].get('problem'))


class GroundTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_a_ground_is_the_same_every_time_and_says_who_made_it(self):
        a = cli('ground', '--out', self.dir / 'a.png', '--size', '192x108', '--color', '#efe7d6', '--paper', '0.6')
        b = cli('ground', '--out', self.dir / 'b.png', '--size', '192x108', '--color', '#efe7d6', '--paper', '0.6')
        self.assertEqual(Path(a['file']).read_bytes(), Path(b['file']).read_bytes())
        st = DT.ground_status(self.dir / 'a.png')
        self.assertTrue(st['ground'] and st['current'])
        from PIL import Image
        im = Image.open(self.dir / 'a.png')
        self.assertEqual(im.size, (192, 108))
        r, g, bl = im.getpixel((96, 54))
        self.assertTrue(200 < r < 255 and 190 < g < 250 and 170 < bl < 240, (r, g, bl))
        # a paper is not one flat colour; a flat ground is
        self.assertGreater(len(im.getcolors(192 * 108)), 50)
        cli('ground', '--out', self.dir / 'flat.png', '--size', '64x36', '--color', '#102030', '--paper', '0')
        self.assertEqual(Image.open(self.dir / 'flat.png').getcolors(), [(64 * 36, (16, 32, 48))])
        # changed by hand afterwards, it is no longer the ground the tool made
        Image.new('RGB', (192, 108), (0, 0, 0)).save(self.dir / 'a.png')
        self.assertFalse(DT.ground_status(self.dir / 'a.png')['current'])
        self.assertFalse(DT.ground_status(self.dir / 'never.png')['ground'])

    def test_a_spec_with_a_ground_gives_its_ground_and_lists_it_in_its_facts(self):
        spec = {'canvas': '96x54', 'fps': 10, 'dur_s': 0.5, 'ground': {'color': '#203040', 'paper': 0},
                'elements': [{'id': 'l', 'type': 'line', 'points': [[0.1, 0.5], [0.9, 0.5]], 'stroke': '#ffffff'}]}
        p = self.dir / 'spec.json'
        p.write_text(json.dumps(spec), encoding='utf-8')
        out = cli('ground', '--spec', p, '--out', self.dir / 'g.png')
        self.assertEqual(out['size'], [96, 54])
        facts = DT.spec_facts(spec)
        self.assertEqual(facts['ground'], {'color': '#203040', 'paper': 0})
        self.assertIn('#203040', facts['colors'])


@unittest.skipUnless(HAVE_FFMPEG, 'ffmpeg and ffprobe are needed to render')
class RecordOfFilesTests(unittest.TestCase):
    """A clip rendered with a picture or a vector file is stale once that file changes."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        from PIL import Image
        Image.new('RGB', (40, 20), (10, 120, 60)).save(self.dir / 'pic.png')
        (self.dir / 'sq.svg').write_text(SQUARE_SVG, encoding='utf-8')
        spec = {'canvas': '96x54', 'fps': 10, 'dur_s': 0.3, 'elements': [
            {'id': 'p', 'type': 'image', 'file': 'pic.png', 'center': [0.3, 0.5], 'w': 0.5},
            {'id': 's', 'type': 'shape', 'svg': 'sq.svg', 'center': [0.75, 0.5], 'h': 0.6}]}
        self.spec = self.dir / 'd.json'
        self.spec.write_text(json.dumps(spec), encoding='utf-8')
        self.mov = self.dir / 'd.mov'
        cli('render', '--spec', self.spec, '--out', self.mov, '--supersample', 1)

    def tearDown(self):
        self.tmp.cleanup()

    def test_the_record_names_its_files_and_their_colours(self):
        rec = json.loads(DT.record_path(self.mov).read_text(encoding='utf-8'))
        self.assertEqual(sorted(r['file'] for r in rec['files']), ['pic.png', 'sq.svg'])
        self.assertTrue(all(r['sha256'] for r in rec['files']))
        self.assertIn('#aa0000', rec['colors'])             # read from the SVG file, for the palette check
        self.assertTrue(DT.render_status(self.spec, self.mov)['current'])

    def test_a_changed_or_missing_file_makes_the_clip_stale(self):
        from PIL import Image
        Image.new('RGB', (40, 20), (0, 0, 0)).save(self.dir / 'pic.png')
        st = DT.render_status(self.spec, self.mov)
        self.assertFalse(st['current'])
        self.assertEqual([r['code'] for r in st['reasons']], ['file_changed'])
        (self.dir / 'sq.svg').unlink()
        codes = [r['code'] for r in DT.render_status(self.spec, self.mov)['reasons']]
        self.assertEqual(sorted(codes), ['file_changed', 'file_missing'])


if __name__ == '__main__':
    unittest.main()
