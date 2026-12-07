"""The listening page of a recorded narration trial (2026-12-06): one file with every take as a player, the words shown
only where they cannot tell the takes apart, and nothing that names a take. Local work only."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / 'scripts' / 'listening_page.py'


def cli(*args, expected=0):
    r = subprocess.run([sys.executable, '-B', str(TOOL), *map(str, args)], capture_output=True, text=True, check=False)
    out = json.loads(r.stdout)
    assert r.returncode == expected, f'expected exit {expected}, got {r.returncode}: {out}'
    return out


class ListeningPageTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.trial = Path(self.tmp.name) / 'trials' / 'one-narrator-two-ways'
        (self.trial / 'listening').mkdir(parents=True)

        def run(text, moment='the bench'):
            return {'sent': {'text': text}, 'moment': moment, 'intended_delivery': 'hushed and precise'}
        report = {'trial': 'one-narrator-two-ways', 'questions': [
            {'id': 'QA', 'asks': 'Is the second line better to hear with its cue than without it?',
             'compares': ['CA-W', 'CA-N'], 'varies': ['tags']},
            {'id': 'QB', 'asks': 'Which way of pausing sounds like a breath of the narrator?',
             'compares': ['PA-W', 'PB-W'], 'varies': ['passage']},
            {'id': 'QC', 'asks': 'Which of two different moments is told better?',
             'compares': ['MA-W', 'MB-W'], 'varies': ['passage']},
            {'id': 'QR', 'asks': 'How much do two takes of one request differ by themselves?',
             'compares': ['PA-W', 'PA-W2'], 'varies': []},
            {'id': 'QN', 'asks': 'Do two takes of a line with a name in it sound alike?',
             'compares': ['NA-W', 'NA-W2'], 'varies': []},
            {'id': 'QZ', 'asks': 'A question whose takes were never recorded', 'compares': ['ZA-W'], 'varies': []}],
            'runs': {'CA|W': run('A child was bouncing a ball.\n[softly] And he pictured a watch.'),
                     'CA|N': run('A child was bouncing a ball.\nAnd he pictured a watch.'),
                     'PA|W': run('He waited... Then he left — quietly.'),
                     'PB|W': run('He waited. [pause] Then he left, quietly.'),
                     'PA|W2': run('He waited... Then he left — quietly.'),
                     'NA|W': run('EE-beh sat down.'), 'NA|W2': run('EE-beh sat down.'),
                     'MA|W': run('The first relay clicked.', 'the relay'),
                     'MB|W': run('It sold a million.', 'the calculator')}}
        (self.trial / 'report.json').write_text(json.dumps(report), encoding='utf-8')
        (self.trial / 'plan.json').write_text(json.dumps({'questions': [
            {'id': 'QA', 'listen_for': 'the second line only'}], 'passages': [
            {'id': 'MA', 'text': 'The first relay clicked.'},
            {'id': 'NA', 'text': 'Ibe sat down.'}]}), encoding='utf-8')
        (self.trial / 'answer-key.md').write_text('| QA-A | CA-N |\n| QA-B | CA-W |\n', encoding='utf-8')
        for name in ('QA-A', 'QA-B', 'QB-A', 'QB-B', 'QC-A', 'QC-B', 'QR-A', 'QR-B', 'QN-A', 'QN-B',
                     'QB-as-the-edit-cut-it'):
            (self.trial / 'listening' / f'{name}.mp3').write_bytes(b'ID3' + name.encode())
        (self.trial / 'listening' / 'QB-as-the-edit-cut-it.txt').write_text(
            'the take without a pause cue, with a silence cut in at the join', encoding='utf-8')
        self.out = Path(self.tmp.name) / 'page' / 'listening.html'

    def tearDown(self):
        self.tmp.cleanup()

    def test_every_take_is_a_player_and_nothing_names_a_take(self):
        got = cli('--trial', self.trial, '--out', self.out, '--title', 'Two ways to tell it')
        self.assertTrue(got['ok'])
        self.assertEqual(got['trials'], [{'trial': 'one-narrator-two-ways', 'questions': 5, 'takes': 10, 'extras': 1}])
        page = self.out.read_text(encoding='utf-8')
        self.assertEqual(page.count('<audio controls'), 11)
        self.assertEqual(page.count('src="data:audio/mpeg;base64,'), 11)      # the audio is inside the page
        self.assertNotIn('http', page)                                        # nothing is fetched
        for take in ('CA-W', 'CA-N', 'PA-W', 'PB-W', 'PA-W2', 'MA-W', 'MB-W'):
            self.assertNotIn(take, page)                                      # ... and no take is named
        self.assertNotIn('QZ', page)                                          # a question with nothing to hear is left out
        self.assertIn('Two ways to tell it', page)
        self.assertIn('Listen for: the second line only', page)
        self.assertIn('Meant to feel: hushed and precise', page)
        # what was varied is the experimenter's question: it stays in the answer key, as in the trial's own guide
        for asked in ('with its cue than without it', 'Which way of pausing', 'two takes of one request'):
            self.assertNotIn(asked, page)

    def test_the_words_never_tell_the_takes_apart(self):
        cli('--trial', self.trial, '--out', self.out)
        page = self.out.read_text(encoding='utf-8')
        # the same words with and without a cue: shown once, without the cue
        self.assertIn('<blockquote>A child was bouncing a ball. And he pictured a watch.</blockquote>', page)
        self.assertNotIn('[softly]', page)
        # the same words paused two ways: the marks that are a way of pausing are set back to plain ones
        self.assertIn('<blockquote>He waited. Then he left, quietly.</blockquote>', page)
        self.assertNotIn('[pause]', page)
        self.assertNotIn('...', page.split('<main>')[1].split('<footer>')[0])
        # the words are the script's own, not the respelling sent to the voice for a name
        self.assertIn('<blockquote>Ibe sat down.</blockquote>', page)
        self.assertNotIn('EE-beh', page)
        # two different moments: their words would name them, so none are shown
        self.assertNotIn('The first relay clicked', page)
        self.assertIn('the relay / the calculator', page)
        # that some pairs are one request sent twice is said once, at the top, never beside the pair itself
        self.assertEqual(page.count('the very same request was sent twice'), 1)
        self.assertLess(page.index('the very same request was sent twice'), page.index('<section'))

    def test_an_extra_file_is_shown_by_its_name_with_its_note_and_can_be_picked(self):
        cli('--trial', self.trial, '--out', self.out)
        page = self.out.read_text(encoding='utf-8')
        self.assertIn('<figcaption>as the edit cut it</figcaption>', page)
        self.assertIn('<small>the take without a pause cue, with a silence cut in at the join</small>', page)
        self.assertIn('value="as the edit cut it"', page)
        for pick in ('value="A"', 'value="B"', 'value="same"', 'value="none of them"'):
            self.assertIn(pick, page)

    def test_a_folder_that_is_no_recorded_trial_is_said_plainly(self):
        empty = Path(self.tmp.name) / 'not-a-trial'
        empty.mkdir()
        got = cli('--trial', empty, '--out', self.out, expected=2)
        self.assertIn('report.json cannot be read', got['error'])
        self.assertFalse(self.out.exists())
        (self.trial / 'listening' / 'QA-A.mp3').unlink()
        for f in (self.trial / 'listening').glob('*.mp3'):
            f.unlink()
        self.assertIn('no question of these trials has takes', cli('--trial', self.trial, '--out', self.out, expected=2)['error'])


if __name__ == '__main__':
    unittest.main()
