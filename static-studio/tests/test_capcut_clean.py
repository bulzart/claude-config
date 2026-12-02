"""/clear-capcut (scripts/capcut_clean.py) on a made-up CapCut folder. No CapCut, no paid calls.

The owner, 2026-12-01: delete all the CapCut projects with their files and proxies, "not the exported files though".
The template every project is cloned from stays (without it no pipeline can make a project), and so does every
exported video; nothing is deleted while CapCut runs."""
from __future__ import annotations

import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import capcut_clean as cc                                          # noqa: E402

TEMPLATE = '_the-template'
PROJECTS = ['01_Dec_2026_v01', '01_Dec_2026_v01-2']


def put(path, data=b'x'):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data if isinstance(data, bytes) else data.encode('utf-8'))
    return path


def line(folder):
    folder = Path(folder)
    return {'draft_name': folder.name, 'draft_fold_path': folder.as_posix(), 'draft_id': folder.name.upper()}


class Fake:
    """A CapCut folder with two projects, one more in CapCut's recycle bin, the template, the proxies and caches, the
    smart-crop renders and CapCut's own exports; and an installation whose configs name the template."""

    def __init__(self, base):
        self.base = Path(base)
        self.capcut = self.base / 'CapCut'
        self.user_data = self.capcut / 'User Data'
        self.drafts = self.user_data / 'Projects' / 'com.lveditor.draft'
        self.claude = self.base / 'claude'
        for pipeline in ('static-studio', 'create-clips'):
            put(self.claude / pipeline / 'config.json', json.dumps({'capcut': {'template_draft': TEMPLATE}}))
        put(self.drafts / TEMPLATE / 'draft_content.json', b'{}')
        for name in PROJECTS:
            put(self.drafts / name / 'draft_content.json', b'{"tracks": []}' * 100)
            put(self.drafts / name / 'Timelines' / 'A1B2' / 'draft_content.json.bak', b'{}' * 50)
            put(self.drafts / name / 'assets' / 'video' / 'clip.mov', b'\0' * 2000)
        put(self.drafts / '.recycle_bin' / 'old_one' / 'draft_content.json', b'{}' * 30)
        listed = {'all_draft_store': [line(self.drafts / n) for n in [TEMPLATE] + PROJECTS + ['gone_long_ago']],
                  'draft_ids': 6, 'root_path': self.drafts.as_posix()}
        for name in ('root_meta_info.json', 'root_meta_info.json.bak'):
            put(self.drafts / name, json.dumps(listed, separators=(',', ':')))
        put(self.drafts / 'root_meta_info.json.before-rename', json.dumps(listed))
        put(self.drafts / '.recycle_bin' / 'root_meta_info.json',
            json.dumps({'all_draft_store': [line(self.drafts / '.recycle_bin' / 'old_one')], 'draft_ids': 0,
                        'root_path': (self.drafts / '.recycle_bin').as_posix()}))
        cache = self.user_data / 'Cache'
        self.proxy = put(cache / 'agencycache' / 'ab12_1280_720.mp4', b'\0' * 3000)
        put(cache / 'agencycache' / 'ab12_1280_720.agency', b'\0' * 10)
        put(cache / 'agencycache' / '.agency_index' / 'draft_proxy_refs', b'{}')
        put(cache / 'audioWave' / 'cd34.waveDataV2', b'\0' * 500)
        put(cache / 'frameThumbnail' / 'ef56' / '1.jpg', b'\0' * 100)
        self.never = [put(cache / 'SmartCrop' / '01_Dec_2026_v01 9-16 Without Text 2026-12-01-10-00-00.mp4',
                          b'\0' * 400),
                      put(cache / 'effect' / 'e1' / 'effect.bin', b'\0' * 100),
                      put(self.capcut / 'Videos' / '01_Dec_2026_v01.mp4', b'\0' * 800),
                      self.drafts / TEMPLATE / 'draft_content.json']

    def run(self, delete=False, running=lambda: False, templates=None):
        return cc.clean(self.drafts, self.user_data,
                        cc.template_names(self.claude, env={}) if templates is None else templates,
                        delete=delete, running=running)

    def listed(self, name):
        return [e['draft_name'] for e in
                json.loads((self.drafts / name).read_text(encoding='utf-8'))['all_draft_store']]


class ClearCapCutTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.f = Fake(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_listing_changes_nothing_and_names_what_would_go(self):
        before = sorted((str(p), p.stat().st_size) for p in self.f.base.rglob('*'))
        code, rep = self.f.run()
        self.assertEqual((code, rep['mode']), (0, 'listed'))
        self.assertEqual(sorted((str(p), p.stat().st_size) for p in self.f.base.rglob('*')), before)
        self.assertEqual(rep['projects']['names'], PROJECTS)
        self.assertEqual(rep['recycle_bin']['count'], 1)
        self.assertEqual(rep['kept']['templates'], [TEMPLATE])
        self.assertEqual(rep['old_lists'], ['root_meta_info.json.before-rename'])
        self.assertEqual(sorted(rep['caches']), ['agencycache', 'audioWave', 'frameThumbnail'])
        lists = {Path(r['file']).relative_to(self.f.drafts).as_posix(): (r['before'], r['after'])
                 for r in rep['project_list']}
        self.assertEqual(lists, {'root_meta_info.json': (4, 1), 'root_meta_info.json.bak': (4, 1),
                                 '.recycle_bin/root_meta_info.json': (1, 0)})
        self.assertGreater(rep['would_free_bytes'], 0)

    def test_deleting_clears_the_projects_their_lines_proxies_and_caches_and_keeps_the_template_and_exports(self):
        ro = self.f.drafts / PROJECTS[0] / 'assets' / 'video' / 'clip.mov'
        os.chmod(ro, stat.S_IREAD)                                  # a read-only file goes too
        _, listed = self.f.run()
        code, rep = self.f.run(delete=True)
        self.assertEqual((code, rep['mode'], rep['errors']), (0, 'deleted', []))
        d = self.f.drafts
        self.assertEqual(sorted(p.name for p in d.iterdir()),
                         ['.recycle_bin', TEMPLATE, 'root_meta_info.json', 'root_meta_info.json.bak'])
        self.assertEqual([p.name for p in (d / '.recycle_bin').iterdir()], ['root_meta_info.json'])
        for name in ('root_meta_info.json', 'root_meta_info.json.bak'):
            self.assertEqual(self.f.listed(name), [TEMPLATE])
            rest = json.loads((d / name).read_text(encoding='utf-8'))
            self.assertEqual((rest['draft_ids'], rest['root_path']), (6, d.as_posix()))   # the rest as CapCut left it
        self.assertEqual(self.f.listed('.recycle_bin/root_meta_info.json'), [])
        for name in ('agencycache', 'audioWave', 'frameThumbnail'):
            folder = self.f.user_data / 'Cache' / name
            self.assertTrue(folder.is_dir(), name)                  # the cache folder stays, empty
            self.assertEqual(list(folder.iterdir()), [], name)
        for kept in self.f.never:
            self.assertTrue(kept.is_file(), kept)
        self.assertEqual(rep['freed_bytes'], listed['would_free_bytes'])

    def test_nothing_is_deleted_while_capcut_runs_or_when_it_cannot_be_told(self):
        for running, said in ((lambda: True, 'CapCut is running'), (lambda: None, 'could not tell')):
            code, rep = self.f.run(delete=True, running=running)
            self.assertEqual((code, rep['mode']), (2, 'refused'))
            self.assertIn(said, rep['why'])
            self.assertTrue((self.f.drafts / PROJECTS[0]).is_dir())
            self.assertTrue(self.f.proxy.is_file())
            self.assertEqual(self.f.listed('root_meta_info.json'), [TEMPLATE] + PROJECTS + ['gone_long_ago'])

    def test_nothing_is_deleted_when_no_config_names_the_template(self):
        code, rep = self.f.run(delete=True, templates=[])
        self.assertEqual((code, rep['mode']), (2, 'refused'))
        self.assertIn('capcut.template_draft', rep['why'])
        self.assertTrue((self.f.drafts / PROJECTS[0]).is_dir())

    def test_a_project_holding_a_video_the_size_of_an_export_is_kept_and_named(self):
        export = put(self.f.drafts / PROJECTS[1] / 'my film.mp4', b'\0' * 5000)
        old, cc.LARGE_VIDEO_BYTES = cc.LARGE_VIDEO_BYTES, 4000
        try:
            code, rep = self.f.run(delete=True)
        finally:
            cc.LARGE_VIDEO_BYTES = old
        self.assertEqual(code, 0)
        self.assertEqual([k['project'] for k in rep['kept']['holding_a_large_video']], [PROJECTS[1]])
        self.assertTrue(export.is_file())
        self.assertFalse((self.f.drafts / PROJECTS[0]).exists())
        self.assertEqual(self.f.listed('root_meta_info.json'), [TEMPLATE, PROJECTS[1]])

    def test_the_templates_come_from_every_pipelines_config_and_the_connectors_setting(self):
        put(self.f.claude / 'create-static' / 'config.json', json.dumps({'capcut': {'template_draft': 'another'}}))
        put(self.f.claude / 'broken' / 'config.json', 'not json')
        self.assertEqual(cc.template_names(self.f.claude, env={'CAPCUT_TEMPLATE_DRAFT': 'third'}),
                         [TEMPLATE, 'another', 'third'])

    def test_the_command_line_lists_unless_told_to_delete(self):
        env = {k: v for k, v in os.environ.items() if k != 'CAPCUT_TEMPLATE_DRAFT'}
        cp = subprocess.run([sys.executable, '-X', 'utf8', str(ROOT / 'scripts' / 'capcut_clean.py'),
                             '--user-data', str(self.f.user_data), '--claude-dir', str(self.f.claude)],
                            capture_output=True, text=True, encoding='utf-8', env=env)
        self.assertEqual(cp.returncode, 0, cp.stderr)
        rep = json.loads(cp.stdout)
        self.assertEqual((rep['mode'], rep['projects']['count']), ('listed', 2))
        self.assertTrue((self.f.drafts / PROJECTS[0]).is_dir())


if __name__ == '__main__':
    unittest.main()
