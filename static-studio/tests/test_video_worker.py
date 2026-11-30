"""The video worker (scripts/video_worker.py): everything it does without the GPU. A take is made here by ffmpeg, never by
the model: how a job's clip is checked, the graph it would send, and the clip a take is cut into for its shot (handles, holds
of its own frames, the settle left out, 'on twos', no sound, the kept sound as its own file). No ComfyUI is started."""
from __future__ import annotations
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
WORKER = ROOT / 'scripts' / 'video_worker.py'
HAVE_FFMPEG = bool(shutil.which('ffmpeg')) and bool(shutil.which('ffprobe'))


def load():
    spec = importlib.util.spec_from_file_location('video_worker_under_test', WORKER)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def take(path, seconds=4, fps=30, size='320x176', sound=True):
    """A take as the model's SaveVideo leaves one: H.264 with a sound stream, a counter drawn into the picture."""
    path.parent.mkdir(parents=True, exist_ok=True)
    cmd = ['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', '-f', 'lavfi', '-i', f'testsrc2=s={size}:r={fps}:d={seconds}']
    if sound:
        cmd += ['-f', 'lavfi', '-i', f'sine=frequency=220:duration={seconds}']
    cmd += ['-pix_fmt', 'yuv420p', *(['-shortest'] if sound else ['-an']), str(path)]
    subprocess.run(cmd, check=True, capture_output=True)
    return path


def stepped(path, frames=90, fps=30, every=10, size=(320, 176)):
    """A take that changes only in steps: a pale square on a dark ground that grows every `every` frames, still between."""
    import numpy as np
    w, h = size
    path.parent.mkdir(parents=True, exist_ok=True)
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'gray', '-s', f'{w}x{h}', '-r', str(fps),
                          '-i', '-', '-c:v', 'libx264', '-crf', '10', '-pix_fmt', 'yuv420p', str(path)], stdin=subprocess.PIPE)
    for i in range(frames):
        im = np.full((h, w), 40, np.uint8)
        r = 12 + 8 * (i // every)
        im[h // 2 - r:h // 2 + r, w // 2 - r:w // 2 + r] = 220
        p.stdin.write(im.tobytes())
    p.stdin.close()
    p.wait()
    return path


HELD, MOVED = 0.5, 1.0     # grey levels: measured on these fixtures, a held frame changes under 0.15 and a new one over 1.6


def frame_changes(path, w=64, h=36):
    """How much each frame of a clip differs from the one before it (mean grey levels on a small copy): [0] is frame 1
    against frame 0. A compressed clip never repeats a frame bit for bit, so a hold is read as almost no change."""
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(path), '-vf', f'scale={w}:{h},format=gray', '-f', 'rawvideo', '-'],
                         capture_output=True).stdout
    n = w * h
    fr = [raw[i:i + n] for i in range(0, len(raw), n)]
    return [sum(abs(a - b) for a, b in zip(fr[i], fr[i - 1])) / n for i in range(1, len(fr))]


class TheNumbersOfATake(unittest.TestCase):
    def setUp(self):
        self.vw = load()

    def test_the_models_frame_counts_and_the_films_rate(self):
        vw = self.vw
        self.assertEqual([vw.frames_for(s, 30) for s in (4, 5, 8)], [121, 153, 241])
        self.assertEqual(vw.frames_for(8, 15), 121)                          # on twos: 8 s from the frames of 4
        self.assertEqual((vw.take_rate(30), vw.take_rate(15), vw.take_rate(10), vw.take_rate(24), vw.take_rate(0)), (1, 2, 3, None, None))
        self.assertEqual((vw.settle_frames('i2v'), vw.settle_frames('flf'), vw.settle_frames('i2v', 0), vw.settle_frames('flf', 3)),
                         (vw.SETTLE_FRAMES, 0, 0, 3))
        self.assertGreater(vw.expected_s(1472, 832, 153), vw.expected_s(1472, 832, 121))

    def test_a_clip_of_a_job_is_checked_before_anything_loads(self):
        vw = self.vw
        with tempfile.TemporaryDirectory() as t:
            still = Path(t) / 's.png'
            still.write_bytes(b'x')
            ok = {'prompt': 'Smoke rises.', 'image': str(still), 'width': 1472, 'height': 832, 'seconds': 5, 'seed': 3,
                  'raw_out': str(Path(t) / 'raw' / 'a.mp4')}
            c = vw.normalise(ok)
            self.assertEqual((c['mode'], c['fps'], c['frames'], c['seconds'], c['end_image'], c['conform']), ('i2v', 30, 153, 5.067, None, None))
            self.assertEqual(vw.normalise({**ok, 'fps': 15, 'seconds': 8})['frames'], 121)

            def refused(**change):
                with self.assertRaises(ValueError) as e:
                    vw.normalise({**ok, **change})
                return str(e.exception)
            self.assertIn('no prompt', refused(prompt=' '))
            self.assertIn('multiple of', refused(width=1470))
            self.assertIn('must be the film', refused(fps=24))
            self.assertIn('needs end_image', refused(mode='flf'))
            self.assertIn('mode must be', refused(mode='loop'))
            self.assertIn('was not found', refused(image=str(Path(t) / 'none.png')))
            self.assertIn('two files', refused(conform={'out': ok['raw_out']}))
            self.assertIn('more than 0', refused(seconds=0))
            self.assertEqual(vw.normalise({**ok, 'mode': 'flf', 'end_image': str(still)})['end_image'], str(still))

    def test_the_graph_of_a_take_from_one_still_and_of_one_between_two(self):
        vw = self.vw
        names = {k: v[1] for k, v in vw.MODELS.items()}
        base = {'prompt': 'p', 'negative': 'n', 'width': 1472, 'height': 832, 'frames': 153, 'fps': 30, 'seed': 9, 'image_strength': 0.7,
                'guide_strength': 0.7, 'guide_strength_2': 1.0, 'image_compression': 18, 'image_compression_2': None, 'tile': 512,
                'temporal_tile': 64, 'raw_crf': 10}
        g = vw.build_graph({**base, 'mode': 'i2v'}, names, 'a.png', None)
        used = {n['class_type'] for n in g.values()}
        self.assertTrue(used <= set(vw.NODES), used - set(vw.NODES))        # nothing the probe (check) does not ask ComfyUI for
        self.assertEqual((g['empty']['inputs']['width'], g['empty']['inputs']['height'], g['empty']['inputs']['length']), (736, 416, 153))
        self.assertEqual(g['noise1']['inputs']['noise_seed'], 9)
        self.assertNotIn('load_end', g)
        self.assertEqual(g['decode']['inputs']['samples'], ['split2', 0])
        f = vw.build_graph({**base, 'mode': 'flf'}, names, 'a.png', 'b.png')
        self.assertTrue({n['class_type'] for n in f.values()} <= set(vw.NODES))
        self.assertEqual((f['guide1b']['inputs']['frame_idx'], f['guide2b']['inputs']['frame_idx']), (-1, -1))
        self.assertEqual(f['load_end']['inputs']['image'], 'b.png')
        self.assertEqual(f['decode']['inputs']['samples'], ['crop2', 2])     # the guide frames are cropped out again
        self.assertNotIn('i2v1', f)

        def refs(graph):
            return {v[0] for n in graph.values() for v in n['inputs'].values() if isinstance(v, list) and len(v) == 2 and isinstance(v[0], str)}
        self.assertTrue(refs(g) <= set(g) and refs(f) <= set(f))             # every link points at a node of the graph


@unittest.skipUnless(HAVE_FFMPEG, 'needs ffmpeg and ffprobe')
class TheClipATakeIsCutInto(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.vw = load()
        cls.tmp = tempfile.TemporaryDirectory()
        cls.dir = Path(cls.tmp.name)
        cls.raw = take(cls.dir / 'raw' / 'S1.mp4')                           # 120 frames at 30 fps, with sound
        cls.twos = take(cls.dir / 'raw' / 'S2.mp4', seconds=4, fps=15, sound=False)   # 60 frames at 15 fps

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def cut(self, name, shot_s, raw=None, **kw):
        out = self.dir / 'clips' / f'{name}.mp4'
        return self.vw.conform(raw or self.raw, out, 384, 216, shot_s, **kw), out

    def test_one_silent_file_for_the_whole_shot_at_the_stills_size(self):
        c, out = self.cut('whole', 6.0)
        f = self.vw.video_facts(out)
        self.assertEqual((f['width'], f['height'], f['fps'], f['has_sound'], f['frames']), (384, 216, 30.0, False, 240))
        self.assertEqual((c['handle_s'], c['src_start_s'], c['file_s'], c['shot_s'], c['raw_size']), (1.0, 1.0, 8.0, 6.0, [320, 176]))
        # the take's first 8 frames (its settle) are left out: 112 frames of motion, then its own last frame held
        self.assertEqual((c['take_frames_skipped'], c['motion_s'], c['tail_hold_s'], c['motion_cut_s']), (8, round(112 / 30, 3), round(68 / 30, 3), 0.0))
        ch = frame_changes(out)
        self.assertEqual(len(ch), 239)
        self.assertLess(max(ch[:30]), HELD)                                 # the handle and the shot's first frame: one picture
        self.assertGreater(min(ch[30:141]), MOVED)                          # the motion: every frame another (112 frames)
        self.assertLess(max(ch[141:]), HELD)                                # the hold and the closing handle: the take's last frame

    def test_a_lead_hold_and_a_shot_shorter_than_its_take(self):
        c, out = self.cut('lead', 3.0, lead_hold_s=1.0)
        self.assertEqual((c['lead_hold_s'], c['motion_s'], c['tail_hold_s'], c['frames']), (1.0, 2.0, 0.0, 150))
        self.assertEqual(c['motion_cut_s'], round((112 - 60) / 30, 3))      # the end of the motion is not shown, and it says so
        ch = frame_changes(out)
        self.assertLess(max(ch[:60]), HELD)                                 # handle + lead hold on the first shown frame
        self.assertGreater(min(ch[60:119]), MOVED)                          # then 60 frames of motion to the shot's end
        self.assertLess(max(ch[119:]), HELD)                                # and the closing handle on the last frame shown
        with self.assertRaises(ValueError):
            self.cut('none', 2.0, lead_hold_s=2.0)                          # a lead hold as long as the shot leaves no motion

    def test_a_take_guided_to_both_stills_keeps_its_first_frames(self):
        c, _ = self.cut('flf', 6.0, skip_frames=self.vw.settle_frames('flf'))
        self.assertEqual((c['take_frames_skipped'], c['motion_s'], c['tail_hold_s']), (0, 4.0, 2.0))

    def test_on_twos_each_frame_is_shown_twice(self):
        c, out = self.cut('twos', 5.0, raw=self.twos)
        self.assertEqual((c['frames_shown_each'], c['motion_s'], c['tail_hold_s']), (2, round(52 * 2 / 30, 3), round((150 - 104) / 30, 3)))
        ch = frame_changes(out)[30:30 + 103]                                # the 104 frames of motion
        self.assertLess(max(ch[0::2]), HELD)                                # each drawn frame is held for a second film frame
        self.assertGreater(min(ch[1::2]), MOVED)                            # and then a new one comes

    def test_a_take_that_changes_in_steps_can_have_its_jumps_dissolved(self):
        try:
            grow = stepped(self.dir / 'raw' / 'grow.mp4')                   # 90 frames, a jump every 10
        except ImportError:
            self.skipTest('needs numpy')
        ch = self.vw.take_changes(grow)
        self.assertEqual(len(ch), 89)
        self.assertEqual(self.vw.find_steps(ch), [10, 20, 30, 40, 50, 60, 70, 80])
        self.assertEqual(self.vw.find_steps(ch, skip=25), [30, 40, 50, 60, 70, 80])   # none inside the settle
        self.assertEqual(self.vw.step_windows([10, 12, 30], 90, half=4), [[6, 15], [26, 33]])   # a jump inside a dissolve
        self.assertEqual(self.vw.find_steps(self.vw.take_changes(self.raw), skip=8), [])          # a take that flows has none
        c0, plain = self.cut('grow-plain', 3.0, raw=grow, skip_frames=0)
        c1, soft = self.cut('grow-soft', 3.0, raw=grow, skip_frames=0, blend=True)
        self.assertNotIn('blend', c0)
        self.assertEqual((c1['blend'], c1['steps_blended'], c1['frames'], c1['motion_s']),
                         (True, [10, 20, 30, 40, 50, 60, 70, 80], c0['frames'], c0['motion_s']))
        self.assertEqual(c1['blend_windows'][:2], [[6, 13], [16, 23]])     # each jump a dissolve, 4 frames each way
        a, b = frame_changes(plain), frame_changes(soft)
        self.assertGreater(max(a), 4 * max(b))                              # no jump is left whole
        self.assertLess(max(b[:30] + b[121:]), HELD)                        # the handles and the holds are untouched
        self.assertEqual(list(self.dir.glob('clips/*.blend-*')), [])        # its working copy is gone
        # the cut job by hand asks for it the same way
        job = self.dir / 'cut-steps.json'
        job.write_text(json.dumps({'op': 'conform', 'raw': str(grow), 'out': str(self.dir / 'clips' / 'by-hand-steps.mp4'),
                                   'width': 384, 'height': 216, 'shot_s': 3.0, 'mode': 'flf', 'blend_steps': True}),
                       encoding='utf-8')
        p = subprocess.run([sys.executable, str(WORKER), str(job)], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertEqual(json.loads(p.stdout.strip().splitlines()[-1])['conform']['steps_blended'], [10, 20, 30, 40, 50, 60, 70, 80])

    def test_a_take_shorter_than_its_shot_can_be_slowed_to_fill_it(self):
        held, _ = self.cut('held', 6.0)
        c, out = self.cut('slowed', 6.0, fill='slow')
        # held: 112 frames of motion, then its last frame for 68; slowed: the same 112 frames spread over the whole shot
        self.assertEqual((held['tail_hold_s'], 'fill' in held), (round(68 / 30, 3), False))
        self.assertEqual((c['fill'], c['speed'], c['take_motion_s'], c['frames'], c['frames_shown_each']),
                         ('slow', round(112 / 180, 3), round(112 / 30, 3), 240, 1))
        self.assertEqual((c['motion_s'], c['tail_hold_s'], c['motion_cut_s']), (6.0, 0.0, 0.0))
        ch = frame_changes(out)
        self.assertLess(max(ch[:30]), HELD)                                 # the handle: the first frame
        self.assertGreater(min(ch[30:30 + 180 - 3]), HELD)                  # no frame of the shot is held (its last two
        #                                                                     are interpolated toward the take's last one)
        self.assertEqual(list(self.dir.glob('clips/*.work-*')), [])          # its working copy is gone
        # a take on twos, slowed, has no frame shown twice
        t, out2 = self.cut('twos-slowed', 5.0, raw=self.twos, fill='slow')
        self.assertEqual((t['frames_shown_each'], t['speed'], t['tail_hold_s']), (1, round(104 / 150, 3), 0.0))
        self.assertGreater(min(frame_changes(out2)[30:30 + 150 - 3]), HELD)
        # a take that already fills its shot is cut as before, and says it was not slowed
        whole, _ = self.cut('whole-slow', 3.0, fill='slow')
        self.assertEqual((whole['speed'], whole['tail_hold_s'], whole['motion_cut_s']), (1.0, 0.0, round((112 - 90) / 30, 3)))
        with self.assertRaises(ValueError):
            self.cut('odd-fill', 6.0, fill='stretch')

    def test_a_take_at_another_rate_is_refused_never_converted(self):
        odd = take(self.dir / 'raw' / 'odd.mp4', seconds=2, fps=24, sound=False)
        with self.assertRaises(ValueError) as e:
            self.cut('odd', 3.0, raw=odd)
        self.assertIn('never converted', str(e.exception))
        self.assertFalse((self.dir / 'clips' / 'odd.mp4').exists())

    def test_the_kept_sound_is_its_own_file(self):
        wav = self.vw.take_sound(self.raw, self.dir / 'sfx' / 'clip-S1.wav')
        self.assertTrue(wav and Path(wav).is_file())
        a = [s for s in self.vw.probe(wav) if s.get('codec_type') == 'audio']
        self.assertEqual((len(a), a[0]['sample_rate']), (1, '48000'))
        self.assertIsNone(self.vw.take_sound(self.twos, self.dir / 'sfx' / 'none.wav'))

    def test_the_conform_job_by_hand_needs_no_run_and_no_gpu(self):
        job = self.dir / 'cut.json'
        out = self.dir / 'clips' / 'by-hand.mp4'
        job.write_text(json.dumps({'op': 'conform', 'raw': str(self.raw), 'out': str(out), 'width': 384, 'height': 216, 'shot_s': 4.5}),
                       encoding='utf-8')
        p = subprocess.run([sys.executable, str(WORKER), str(job)], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        res = json.loads(p.stdout.strip().splitlines()[-1])
        self.assertTrue(res['ok'] and out.is_file())
        self.assertEqual((res['conform']['shot_s'], res['raw_sha256']), (4.5, self.vw.sha256_file(self.raw)))

    def test_a_generate_job_without_its_run_is_refused_before_comfyui(self):
        job = self.dir / 'loose.json'
        job.write_text(json.dumps({'op': 'generate', 'clips': [{'prompt': 'Smoke rises.', 'image': str(self.raw), 'width': 1472,
                                                                 'height': 832, 'seconds': 4, 'raw_out': str(self.dir / 'x.mp4')}]}),
                       encoding='utf-8')
        p = subprocess.run([sys.executable, str(WORKER), str(job)], capture_output=True, text=True)
        self.assertEqual(p.returncode, 2, p.stdout + p.stderr)
        self.assertIn('job_must_name_its_run_and_video', p.stdout)
        self.assertFalse((self.dir / 'x.mp4').exists())


if __name__ == '__main__':
    unittest.main()
