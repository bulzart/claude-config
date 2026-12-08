"""The narration is directed before it is recorded and read after it; the length is an estimate until the voice exists.

Two halves of one change (the owner, 2026-12-06):
- a delivery cue is never assumed to work because a catalogue lists it: what a narrator really does with a cue, a
  pause and punctuation is kept across films, shown when a script is planned, and a person's ears outrank a figure;
- "Plan the story professionally. Record it naturally. Build the exact timeline from reality.": the standard and the
  story's own length are estimates, the script is judged by its words, and the recording sets the film's length.

No network, no credits: every narration here is a sine tone with a transcript written by the test.
"""
from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import test_static_core as base                                    # noqa: E402
from test_static_core import cli, save, ROOT, TOOL                 # noqa: E402

GEORGE = {'voice_id': 'VOICE-A', 'model_id': 'eleven_v4', 'settings': {'stability': 0.5, 'similarity_boost': 0.75}}


def load(name, file):
    spec = importlib.util.spec_from_file_location(name, file)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class CoreCase(unittest.TestCase):
    """The main tool loaded once, its shared voice record pointed at a file of the test's own."""

    @classmethod
    def setUpClass(cls):
        cls.core = load('static_core_voice_length', TOOL)

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.record = self.dir / 'voice-cues.json'
        p = mock.patch.object(self.core, 'VOICE_CUES_FILE', self.record)
        p.start()
        self.addCleanup(p.stop)
        self.addCleanup(self.tmp.cleanup)

    def observe(self, tag, result, run='run-a', line='L001', take='t1', **more):
        return self.core.voice_record_update(GEORGE, run, 1, [{'tag': tag, 'line': line, 'take': take, 'result': result,
                                                               **more}], path=self.record)

    def evidence(self, tag, voice=GEORGE):
        c = self.core
        return c.cue_evidence(tag, *c.voice_entries(voice['voice_id'], voice['model_id'], voice['settings']))


class CueEvidenceTests(CoreCase):
    def test_a_cue_is_not_assumed_to_work_because_the_catalogue_lists_it(self):
        # nothing measured on this narrator: a documented tag is "untried", never "works"
        self.assertEqual(self.evidence('[whispers]')['tier'], 'documented_untried')
        self.assertEqual(self.evidence('[softly]')['observations'], 0)
        # our own narrator words are in the catalogue and say that no ElevenLabs page lists them
        for own in ('[wry]', '[deadpan]', '[warmly]', '[amused]', '[matter-of-fact]'):
            self.assertEqual(self.evidence(own)['tier'], 'custom_untried', own)
        self.assertEqual(self.evidence('[a wording nobody listed]')['tier'], 'custom_untried')
        self.assertIn('never tried on this narrator', self.evidence('[whispers]')['says'])

    def test_what_was_measured_sets_the_reading_and_it_is_never_a_threshold(self):
        self.observe('[softly]', 'as_asked', where='a closing line', moved='speech level -8.7 (asked quieter)')
        ev = self.evidence('[softly]')
        self.assertEqual((ev['tier'], ev['measured_here'], ev['where']), ('works_here', {'as_asked': 1}, ['a closing line']))
        # the same cue failing in another place is said as it is: mixed, with both counts
        self.observe('[softly]', 'no_clear_change', line='L009', take='t2', where='mid paragraph')
        ev = self.evidence('[softly]')
        self.assertEqual((ev['tier'], ev['measured_here']), ('mixed_here', {'as_asked': 1, 'no_clear_change': 1}))
        self.observe('[excited]', 'opposite')
        self.assertEqual(self.evidence('[excited]')['tier'], 'opposite_here')
        self.observe('[sighs]', 'no_clear_change')
        self.assertEqual(self.evidence('[sighs]')['tier'], 'no_effect_here')
        # a cue no figure can judge (dry, wry, warm) is settled by ears alone
        self.observe('[deadpan]', 'not_measured')
        self.assertEqual(self.evidence('[deadpan]')['tier'], 'only_ears_can_tell')
        # flat on the figure its word names, yet the line changed against the same line without it: not "no effect"
        self.observe('[serious]', 'no_clear_change', changed=True)
        ev = self.evidence('[serious]')
        self.assertEqual((ev['tier'], ev['changed_the_line']), ('only_ears_can_tell', {'yes': 1, 'no': 0}))
        self.assertIn('the line changed with it', ev['says'])
        # ... while one that left its line as it was stays what it measured, and a person's ears still outrank both
        self.observe('[flatly]', 'no_clear_change', changed=False)
        self.assertEqual(self.evidence('[flatly]')['tier'], 'no_effect_here')
        # the same voice under other settings is another narrator: said, never borrowed as proof
        other = {**GEORGE, 'settings': {'stability': 0.3, 'similarity_boost': 0.75}}
        self.assertEqual(self.evidence('[softly]', other)['tier'], 'other_settings')
        self.assertEqual(self.evidence('[softly]', other)['other_settings'], {'as_asked': 1, 'no_clear_change': 1})

    def test_a_persons_ears_outrank_a_figure(self):
        self.observe('[softly]', 'as_asked')
        self.observe('[softly]', 'opposite', take='heard-1',
                     heard={'who': 'the owner', 'verdict': 'wrong', 'words': 'it sounds sleepy, not soft', 'date': '2026-12-06'})
        ev = self.evidence('[softly]')
        self.assertEqual(ev['tier'], 'opposite_here')
        self.assertEqual(ev['heard_by_a_person'][-1]['words'], 'it sounds sleepy, not soft')

    def test_the_record_keeps_one_observation_per_take_and_line_and_the_voices_rhythm_and_pace(self):
        first = self.observe('[softly]', 'as_asked')
        again = self.observe('[softly]', 'as_asked')                          # the same take measured twice
        self.assertEqual((first['cue_observations_added'], again['cue_observations_added']), (1, 0))
        c = self.core
        rhythm = {'by_mark': {'full_stop': {'n': 40, 'median_s': 0.48}}, 'words': 900, 'longest_unprompted_s': 0.87}
        c.voice_record_update(GEORGE, 'run-a', 1, rhythm=rhythm, pace={'wpm': 166, 'overall_wpm': 160.6, 'words': 900},
                              name='the narrator', path=self.record)
        c.voice_record_update(GEORGE, 'run-b', 1, rhythm={'by_mark': {'comma': {'n': 3, 'median_s': 0.2}}, 'words': 60},
                              pace={'wpm': 170, 'overall_wpm': 163.0, 'words': 60}, path=self.record)
        doc = json.loads(self.record.read_text(encoding='utf-8'))
        key = c.voice_key(GEORGE['voice_id'], GEORGE['model_id'], GEORGE['settings'])
        self.assertEqual(key, 'VOICE-A|eleven_v4|0.5|0.75')
        self.assertEqual(list(doc['voices']), [key])
        entry = doc['voices'][key]
        self.assertEqual(entry['name'], 'the narrator')
        self.assertEqual(c.voice_rhythm(entry)['words'], 900)                 # the fullest narration's rhythm
        self.assertEqual([r['run'] for r in c.voice_paces(entry)], ['run-a', 'run-b'])

    def test_a_script_is_shown_its_cues_beside_what_this_narrator_did_with_them(self):
        self.observe('[softly]', 'no_clear_change', where='mid paragraph')
        rows, notes = self.core.script_cue_evidence(
            [{'tag': '[softly]', 'line': 'L003'}, {'tag': '[deadpan]', 'line': 'L005'}, {'tag': '[softly]', 'line': 'L040'}],
            GEORGE)
        self.assertEqual([(r['line'], r['tier']) for r in rows],
                         [('L003', 'no_effect_here'), ('L005', 'custom_untried'), ('L040', 'no_effect_here')])
        joined = ' | '.join(notes)
        self.assertIn('[softly] (L003, L040): measured on this narrator: no clear change', joined)
        self.assertIn('never tried on this narrator: [deadpan]', joined)
        self.assertIn('calibration part', joined)                             # tested before the whole is paid for
        # no narrator locked yet: the cues are listed, and nothing is claimed about a voice nobody chose
        rows, notes = self.core.script_cue_evidence([{'tag': '[softly]', 'line': 'L003'}], {})
        self.assertEqual((rows[0]['tier'], notes), ('documented_untried', []))


class RhythmTests(CoreCase):
    TEXT = 'One road, then night. And rain... it fell — hard: yes; no? Go! Then on'

    def rows(self, gaps):
        """Fourteen spoken words; gaps[k] is the silence after word k (0.1 s where nothing is said)."""
        t, times = 0.0, []
        for k in range(14):
            times.append([round(t, 3), round(t + 0.3, 3)])
            t += 0.3 + gaps.get(k, 0.1)
        return times

    def test_the_voices_own_pause_at_each_mark_is_read_from_the_recording(self):
        # after: road, (comma) night. (full stop) rain... (ellipsis) fell — (dash) hard: yes; no? Go!
        times = self.rows({1: 0.22, 3: 0.48, 5: 1.05, 7: 0.6, 8: 0.46, 9: 0.4, 10: 0.5, 11: 0.55})
        lines = [{'id': 'L001', 'text': self.TEXT}, {'id': 'L002', 'text': '[pause] Two words'},
                 {'id': 'L003', 'text': 'Last line'}]
        rows = [{'word_times': times, 'gap_after_s': 0.56, 'gap_basis': 'audio'},
                {'word_times': [[20, 20.3], [20.4, 20.7]], 'gap_after_s': 2.4, 'gap_basis': 'audio'},
                {'word_times': [[23, 23.3], [23.4, 23.7]], 'gap_after_s': 0.9, 'gap_basis': 'audio', 'gap_is_tail': True}]
        prof = self.core.rhythm_profile(rows, lines)
        by = {k: v['median_s'] for k, v in prof['by_mark'].items()}
        self.assertEqual((by['comma'], by['full_stop'], by['ellipsis'], by['dash']), (0.22, 0.48, 1.05, 0.6))
        self.assertEqual((by['colon'], by['semicolon'], by['question'], by['exclamation']), (0.46, 0.4, 0.5, 0.55))
        self.assertEqual(by['no_mark'], 0.1)
        # a line carrying a pause cue tells nothing about the voice alone, and the tail after the last line is no gap
        self.assertEqual(prof['by_mark']['line_break'], {'n': 1, 'median_s': 0.56, 'p10_s': 0.56, 'p90_s': 0.56, 'max_s': 0.56})
        self.assertEqual((prof['lines_used'], prof['longest_unprompted_s']), (2, 1.05))

    def test_a_line_whose_words_did_not_line_up_tells_nothing(self):
        prof = self.core.rhythm_profile([{'word_times': [[0, .3], [.4, .7]]}], [{'id': 'L001', 'text': self.TEXT}])
        self.assertEqual((prof['by_mark'], prof['lines_used'], prof['longest_unprompted_s']), ({}, 0, None))


class DeliverySignalTests(CoreCase):
    BEATS = [{'id': 'B01', 'narration_direction': 'plain and steady'},
             {'id': 'B02', 'level_relative': 'quieter', 'narration_direction': 'hushed, close to the microphone'},
             {'id': 'B03', 'energy_relative': 'livelier', 'narration_direction': 'bright, quickening'},
             {'id': 'B04', 'level_relative': 'same'},
             {'id': 'B05', 'level_relative': 'fuller', 'narration_direction': 'full and certain'}]

    def spans(self, levels, ranges):
        return {f'B0{i + 1}': {'speech_level_db': lv, 'pitch_range_st': rg} for i, (lv, rg) in enumerate(zip(levels, ranges))}

    def test_a_beat_that_asked_for_a_change_and_did_not_move_is_a_place_to_listen(self):
        # the hush stayed at the film's usual level; the lively beat did open up; the full ending did rise
        got = self.core.delivery_signals(self.spans([-20.0, -20.1, -19.0, -21.5, -16.0], [4.0, 4.2, 7.5, 2.0, 4.1]), self.BEATS)
        kinds = [(s['beat'], s['kind']) for s in got]
        self.assertEqual(kinds, [('B02', 'asked_quieter_not_measurably_quieter')])
        s = got[0]
        self.assertEqual((s['asked'], s['measure'], s['unit']), ('quieter', 'speech_level_db', 'dB'))
        self.assertIn('cannot hear timbre', s['listen'])                       # a place to listen, never a verdict

    def test_one_register_throughout_is_said_whatever_was_asked(self):
        # the beats sit within a few tenths of each other while single lines wander a decibel and a semitone anyway:
        # nothing in the voice follows the story's turns
        lines = {f'L{i:03}': {'speech_level_db': -20 + d, 'pitch_range_st': 4 + d}
                 for i, d in enumerate((-1.6, -1.1, -0.9, -0.4, 0.0, 0.3, 0.8, 1.0, 1.2, 1.7), 1)}
        spans = self.spans([-20.0, -20.2, -19.8, -20.1, -19.9], [4.0, 4.1, 3.9, 4.0, 4.2])
        got = self.core.delivery_signals(spans, self.BEATS, lines)
        kinds = {s['kind'] for s in got}
        self.assertIn('one_level_throughout', kinds)
        self.assertIn('one_pitch_range_throughout', kinds)
        one = next(s for s in got if s['kind'] == 'one_level_throughout')
        self.assertEqual((one['beat'], one['variation_from'], one['lowest'], one['highest']), ('overall', 'lines', -20.2, -19.8))
        # a voice that does move with the story is not called flat
        moving = self.core.delivery_signals(self.spans([-20.0, -24.0, -19.0, -20.5, -16.0], [4.0, 2.0, 7.5, 4.0, 5.0]),
                                            self.BEATS, lines)
        self.assertEqual([s for s in moving if s['kind'].startswith('one_')], [])
        # without enough lines to know the voice's own variation, nothing is said about one register
        self.assertEqual([s for s in self.core.delivery_signals(spans, self.BEATS) if s['kind'].startswith('one_')], [])
        # a narration with too few beats to compare says nothing
        self.assertEqual(self.core.delivery_signals(self.spans([-20, -26], [4, 4]), self.BEATS[:2]), [])

    def test_a_cue_that_did_not_move_its_line_is_listed_and_one_no_figure_can_judge_is_not(self):
        cues = [{'line': 'L047', 'tag': '[deadpan]', 'outcome': 'no_clear_change'},
                {'line': 'L005', 'tag': '[deadpan]', 'outcome': 'not_measured'},
                {'line': 'L065', 'tag': '[softly]', 'outcome': 'as_asked'},
                {'line': 'L070', 'tag': '[excited]', 'outcome': 'opposite'}]
        got = self.core.delivery_signals({}, [], cue_outcomes=cues)
        self.assertEqual([(s['beat'], s['kind']) for s in got], [('L047', 'cue_no_clear_change'), ('L070', 'cue_opposite')])


class ListeningSheetTests(CoreCase):
    def test_what_only_ears_can_judge_goes_to_the_person_with_what_the_beat_asked_for(self):
        rd = self.dir / 'run'
        vd, ad = rd / '40-plans/video-01', rd / '50-audio/video-01'
        save(vd / 'script.json', {'lines': [{'id': f'L{i:03}', 'text': f'Line {i} says one thing.'} for i in range(1, 7)]})
        save(vd / 'beat-map.json', {'beats': [
            {'id': 'B01', 'line_start': 1, 'line_end': 3, 'narration_direction': 'plain and steady'},
            {'id': 'B02', 'line_start': 4, 'line_end': 6, 'level_relative': 'quieter',
             'narration_direction': 'hushed, close to the microphone'}]})
        save(ad / 'line-times.json', {
            'delivery_signals': [{'beat': 'B02', 'kind': 'asked_quieter_not_measurably_quieter', 'asked': 'quieter',
                                  'measure': 'speech_level_db', 'value': -20.1, 'narration_median': -20.0, 'unit': 'dB'},
                                 {'beat': 'overall', 'kind': 'one_level_throughout'}],
            'cue_outcomes': [{'line': 'L002', 'tag': '[deadpan]', 'outcome': 'not_measured'},
                             {'line': 'L005', 'tag': '[softly]', 'outcome': 'as_asked'}]})
        marks = {f'L{i:03}': {'start': 10.0 * i, 'end': 10.0 * i + 6} for i in range(1, 7)}
        ar = load('audio_review_t', ROOT / 'scripts' / 'audio_review.py')
        items = self.core.narration_listening_items(rd, 1, {'line_marks': marks, 'duration_s': 80.0},
                                                    {'L002': 'Line 2 says one thing.'}, ar)
        self.assertEqual([i['kind'] for i in items], ['delivery', 'delivery cue', 'delivery'])
        asked, cue, turn = items
        self.assertIn('hushed, close to the microphone', asked['question'])    # what the beat asked for, in its words
        self.assertEqual((asked['from_s'], asked['to_s']), (38.0, 68.0))
        self.assertIn('[deadpan]', cue['question'])
        self.assertEqual((cue['measured'], cue['hear']), ('no figure can judge this cue', 'Line 2 says one thing.'))
        self.assertIn('does the voice change with it', turn['question'])       # one register: the first turn of the story
        # a cue that measured as asked is not sent to the person again, and nothing is listed without a recording
        self.assertNotIn('[softly]', ' '.join(i['question'] for i in items))
        self.assertEqual(self.core.narration_listening_items(rd, 1, {'line_marks': {}, 'duration_s': 80.0}, {}, ar), [])


class HoldsAsASetTests(CoreCase):
    def test_a_film_whose_silences_are_all_edit_holds_is_a_place_to_look(self):
        plan = [{'line': 'L010', 'seconds': 2.0, 'via': 'edit'}, {'line': 'L031', 'seconds': 3.5, 'via': 'edit'}]
        said = ' '.join(self.core.hold_signals(plan))
        self.assertIn('every planned silence (L010, L031) is an edit hold', said)
        self.assertIn('voice-cues', said)
        # one of them performed by the narrator, or a single hold: nothing to say (never a count to reach)
        self.assertEqual(self.core.hold_signals([{**plan[0], 'via': 'tag'}, plan[1]]), [])
        self.assertEqual(self.core.hold_signals(plan[:1]), [])

    def test_silence_added_on_top_of_a_pause_the_voice_already_performs_is_seen(self):
        c = self.core
        held = {'pause_via': 'edit', **base.HELD}
        # the older form adds its seconds on top of whatever the voice left: on an ellipsis that is a pause twice
        plan, _ = c.script_pause_plan([{'id': 'L001', 'text': 'And then the watch fell...', 'pause_after_s': 2.5, **held},
                                       {'id': 'L002', 'text': 'Nobody moved.'}])
        self.assertEqual(plan[0]['ends_on'], 'ellipsis')
        said = ' '.join(c.hold_signals(plan))
        self.assertIn('L001 ends on an ellipsis, which this voice already pauses on, and 2.5 s of silence is added on top', said)
        self.assertIn('pause_total_s', said)
        # written as the whole silence wanted, the edit adds only what the voice did not give: nothing to say
        plan, _ = c.script_pause_plan([{'id': 'L001', 'text': 'And then the watch fell...', 'pause_total_s': 2.5, **held},
                                       {'id': 'L002', 'text': 'Nobody moved.'}])
        self.assertEqual(c.hold_signals(plan), [])
        # a hold after a plain full stop is not a pause twice
        plan, _ = c.script_pause_plan([{'id': 'L001', 'text': 'The watch fell.', 'pause_after_s': 2.5, **held},
                                       {'id': 'L002', 'text': 'Nobody moved.'}])
        self.assertEqual(c.hold_signals(plan), [])


class LengthFunctionTests(CoreCase):
    LOCK = {'basis': 'estimate', 'pace_wpm': 170, 'target_words': 1500,
            'reference_durations_s': {'V001': 600.0, 'V004': 660.7},
            'pace_profile': {'references': {'V001': {'overall_wpm': 150.0, 'words': 1500, 'pause_share': 0.1},
                                            'V004': {'overall_wpm': 160.0, 'words': 1722, 'pause_share': 0.08}}}}

    def test_an_estimate_is_a_range_from_the_best_evidence_there_is(self):
        c = self.core
        est = c.length_estimate(1430, self.LOCK)
        self.assertEqual(est['basis'], 'references')
        self.assertTrue(est['low_s'] < 1430 * 60 / 155 < est['high_s'], est)   # a range, never a point
        self.assertIn('about ', est['says'])
        # once the narrator has been measured in an earlier film, that narrator's own pace is the evidence
        c.voice_record_update(GEORGE, 'earlier-film', 1, pace={'wpm': 166, 'overall_wpm': 160.6, 'words': 1430},
                              path=self.record)
        hist = c.length_estimate(1430, self.LOCK, GEORGE)
        self.assertEqual((hist['basis'], hist['paces_words_a_minute_overall'][0]['from']),
                         ('narrator_history', 'this narrator in earlier-film'))
        self.assertLess(hist['high_s'] - hist['low_s'], est['high_s'] - est['low_s'])
        # a film is never estimated from its own recording as if it were history
        self.assertEqual(c.length_estimate(1430, self.LOCK, GEORGE, exclude_run='earlier-film')['basis'], 'references')
        # part of this narration recorded: its own measured pace, the narrowest range; decided holds are added on
        got = c.length_estimate(1430, self.LOCK, GEORGE, {'overall_wpm': 160.6}, extra_s=12.0)
        self.assertEqual(got['basis'], 'measured')
        self.assertAlmostEqual((got['low_s'] + got['high_s']) / 2, 1430 * 60 / 160.6 + 12, delta=2)
        # no reference timings at all: the planning pace less ordinary gaps, with the widest range
        self.assertEqual(c.length_estimate(1430, {'pace_wpm': 170})['basis'], 'planning_pace')
        self.assertIsNone(c.length_estimate(0, self.LOCK))
        self.assertIsNone(c.length_estimate(1430, {}))

    def test_substance_is_measured_in_words_which_no_pace_changes(self):
        c = self.core
        ok = c.length_substance(1430, self.LOCK)
        self.assertEqual((ok['floor_words'], ok['ceiling_words'], ok['under'], ok['over']), (1500, 1722, False, False))
        self.assertTrue(c.length_substance(1200, self.LOCK)['under'])          # under 85 % of the shortest reference
        self.assertTrue(c.length_substance(2200, self.LOCK)['over'])
        # no reference has a word count: the words the estimate was written from stand in, and say so
        bare = {'basis': 'estimate', 'target_words': 1400}
        got = c.length_substance(1000, bare)
        self.assertEqual((got['under'], got['references_words'], got['floor_words']), (True, None, 1400))
        self.assertIn('no reference has a word count', got['compared_with'])
        self.assertEqual(c.length_substance(1000, {}), {})
        self.assertEqual(c.length_substance(0, self.LOCK), {})

    def test_after_recording_the_difference_is_split_by_cause_and_nothing_is_forced(self):
        c = self.core
        # the film that began this rule: about 1,430 words planned at 150 words a minute, spoken at 166
        lock = {**self.LOCK, 'pace_wpm': 150, 'target_words': 1650}
        rec = c.length_reconciliation(lock, GEORGE, 'this-film', 1430, 533.9, 166.0, 160.6)
        # the range read from the niche's own narrators holds the real length that a single planned figure missed
        self.assertEqual(rec['estimate']['basis'], 'references')
        self.assertFalse(rec['outside_estimate'])
        self.assertTrue(rec['estimate']['low_s'] < 533.9 < rec['estimate']['high_s'], rec['estimate'])
        # a voice far faster than any of them falls outside it, and that is examined, never corrected
        fast = c.length_reconciliation(lock, GEORGE, 'this-film', 1430, 430.0, 210.0, 199.5)
        self.assertTrue(fast['outside_estimate'])
        self.assertLess(fast['difference_from_estimate_s'], 0)
        causes = rec['causes']
        self.assertLess(causes['pace_while_speaking']['seconds'], 0)           # the voice spoke faster than planned
        self.assertEqual(causes['pace_while_speaking']['real_wpm'], 166.0)
        self.assertLess(causes['script_size']['seconds'], 0)                   # and the script was smaller than the lock
        self.assertEqual(causes['gaps_and_pauses']['references_share'], {'V001': 0.1, 'V004': 0.08})
        self.assertIn('Never shorten the film', rec['what_follows'])
        self.assertIn('pad', rec['what_follows'])
        # inside the estimate: said as a fact, nothing to examine
        inside = c.length_reconciliation(self.LOCK, GEORGE, 'this-film', 1430, 1430 * 60 / 155, 166.0, 155.0)
        self.assertFalse(inside['outside_estimate'])
        # a committed length (the owner's own minutes, or a lock written before this rule) is not reconciled here
        self.assertIsNone(c.length_reconciliation({'pace_wpm': 150, 'target_words': 1650}, GEORGE, 'x', 1430, 533.9, 166.0, 160.6))
        self.assertTrue(c.length_is_estimate({'basis': 'estimate'}))
        self.assertFalse(c.length_is_estimate({'mode': 'story'}))              # an older lock stays a commitment


class WholeCatalogueTests(CoreCase):
    """Every tag ElevenLabs documents is in the workflow, and the director picks (the user, 2026-12-07)."""

    def test_no_tag_of_the_catalogue_is_refused_and_a_note_is_never_a_ban(self):
        c = self.core
        cat = c.tag_catalogue()
        self.assertGreaterEqual(len(cat), 150)
        self.assertEqual({t['pipeline_status'] for t in cat.values()}, {'available'})
        lines = [{'id': f'L{i + 1:03d}', 'text': f'{t["tag"]} And then the night comes.'}
                 for i, t in enumerate(cat.values())]
        tags, issues = c.script_tags(lines)
        self.assertEqual((len(tags), issues), (len(cat), []))
        # the kinds that used to be refused are there to choose
        for tag in ('[long pause]', '[gunshot]', '[crying]', '[british accent]', '[interrupting]', '[fart]'):
            self.assertIn(tag, cat)
        # wording of our own stays open too, an accent included
        self.assertEqual(c.classify_tag('soft scottish accent')['pipeline_status'], 'custom')
        self.assertEqual(c.script_tags([{'id': 'L001', 'text': '[soft scottish accent] He said no.'}])[1], [])
        for t in cat.values():
            self.assertNotIn('(02)', str(t.get('notes')), t['tag'])
            self.assertNotIn('never ', str(t.get('notes')).lower(), t['tag'])
        # the longest pause cue is not written off on another voice's figure: it is measured on the film's own narrator
        self.assertIn('calibration', cat['[long pause]']['notes'])
        self.assertIn('another voice', cat['[long pause]']['notes'])

    def test_the_director_is_shown_all_of_it_beside_what_the_narrator_has_done(self):
        c = self.core
        self.observe('[softly]', 'as_asked')
        self.observe('[unhurried]', 'opposite')                                # wording of our own
        own, others = c.voice_entries(GEORGE['voice_id'], GEORGE['model_id'], GEORGE['settings'])
        pal = c.cue_palette(own, others, narrator=True)
        cat = c.tag_catalogue()
        self.assertEqual(pal['tags'], len(cat))
        shown = [t for k in pal['kinds'].values()
                 for t in list(k.get('tried_on_this_narrator') or {}) + list(k.get('untried_on_this_narrator') or [])]
        self.assertEqual(sorted(shown), sorted(t['tag'] for t in cat.values()))   # every tag, once
        self.assertEqual(set(pal['kinds']), {t['category'] for t in cat.values()})
        self.assertEqual(pal['kinds']['delivery']['tried_on_this_narrator'], {'[softly]': 'works_here'})
        self.assertIn('[long pause]', pal['kinds']['pause']['untried_on_this_narrator'])
        self.assertIn('[gunshot]', pal['kinds']['sound_effect']['untried_on_this_narrator'])
        # a pause cue measured in a trial is kept by place: every place of it counts, with the silences it left
        c.voice_record_update(GEORGE, 'run-a', 1, path=self.record, pauses=[
            {'technique': '[pause] inside a line', 'take': 't1', 'join': 1, 'gap_s': 0.63},
            {'technique': '[pause] at the start of a new line', 'take': 't2', 'join': 1, 'gap_s': 1.14},
            {'technique': 'ellipsis', 'take': 't3', 'join': 1, 'gap_s': 0.6}])
        own, others = c.voice_entries(GEORGE['voice_id'], GEORGE['model_id'], GEORGE['settings'])
        pause = c.cue_palette(own, others, narrator=True)['kinds']['pause']
        self.assertEqual(pause['tried_on_this_narrator'],
                         {'[pause]': 'measured in 2 takes: 0.63-1.14 s of silence (pause_techniques, by place)'})
        self.assertIn('[long pause]', pause['untried_on_this_narrator'])
        self.assertNotIn('[pause]', pause['untried_on_this_narrator'])
        self.assertEqual(pal['wording_of_our_own_tried_on_this_narrator'], {'[unhurried]': 'opposite_here'})
        self.assertIn('not that it does nothing', pal['reading'])
        # before a narrator is chosen: the same catalogue by kind, and nothing claimed about any voice
        plain = c.cue_palette()
        self.assertIn('[long pause]', plain['kinds']['pause'])
        self.assertEqual(sum(len(v) for v in plain['kinds'].values()), plain['tags'])
        self.assertNotIn('untried', json.dumps(plain['kinds']))


class ListeningAnswersTests(CoreCase):
    """A listener's picks from the listening page, read against the answer key and recorded as the picks they were:
    nothing is judged for the person, and a pick is never turned into more than it said."""

    ANSWERS = ('bench QA: keep A\n'
               'bench QB: keep (no pick). Why: A is more cheerful but a bit too much\n'
               'bench QM: keep same\n'
               'bench QP: keep B. Why: it breathes\n'
               'bench QR: keep same\n'
               'another-trial Q1: keep A\n'
               'bench QZ: keep A\n'
               'not an answer line\n')

    def trial(self):
        self.run = self.dir / 'run'
        t = self.run / '60-voice' / 'video-01' / 'trials' / 'bench'
        (t / 'listening').mkdir(parents=True)
        var = {'voice_id': 'VOICE-A', 'model_id': 'eleven_v4', 'stability': 0.5, 'similarity_boost': 0.75}

        def run(text):
            return {'sent': {'text': text}, 'moment': 'the bench', 'variant': dict(var)}
        save(t / 'report.json', {'trial': 'bench', 'runs': {
            'CA|W': run('A child was bouncing a ball.\n[softly] And he pictured a watch.'),
            'CA|N': run('A child was bouncing a ball.\nAnd he pictured a watch.'),
            'CB|W': run('The ring sold well.\n[amused] And he bought a forest.'),
            'CB|N': run('The ring sold well.\nAnd he bought a forest.'),
            'MA|W': run('The ten breaks first.\nMake it stronger.'),
            'MB|W': run('The ten breaks first.\n[pause] Make it stronger.'),
            'PA|W': run('He waited... Then he left \u2014 quietly.'),
            'PB|W': run('He waited. [pause] Then he left, quietly.'),
            'PA|W2': run('He waited... Then he left \u2014 quietly.')}})
        save(t / 'answer-key.json', {'trial': 'bench', 'labels': [
            {'question': q, 'label': f'{q}-{letter}', 'run': take} for q, letter, take in (
                ('QA', 'A', 'CA-N'), ('QA', 'B', 'CA-W'), ('QB', 'A', 'CB-W'), ('QB', 'B', 'CB-N'),
                ('QM', 'A', 'MB-W'), ('QM', 'B', 'MA-W'), ('QP', 'A', 'PA-W'), ('QP', 'B', 'PB-W'),
                ('QR', 'A', 'PA-W'), ('QR', 'B', 'PA-W2'), ('QX', 'A', 'CA-W'), ('QX', 'B', 'CA-N'))]})
        return t

    def test_each_pick_is_read_against_the_key_and_kept_as_the_pick_it_was(self):
        c = self.core
        got = c.listening_answers(self.trial(), self.ANSWERS)
        by = {a['question']: a for a in got['answers']}
        # the same line with one cue and without it: a hearing of that cue
        self.assertEqual([(a['question'], a['cue'], a['verdict'], a['where']) for a in got['answers'] if a.get('cue')],
                         [('QA', '[softly]', 'better_without', 'the start of its line'),
                          ('QB', '[amused]', 'undecided', 'the start of its line'),
                          ('QM', '[pause]', 'same', 'the start of its line')])
        self.assertEqual(by['QB']['said'], 'keep (no pick). Why: A is more cheerful but a bit too much')   # their words
        # takes that differ in more than one thing stay a pick, with what each take was
        self.assertEqual((by['QP']['kind'], by['QP']['kept']), ('takes that differ in more than one thing', 'B'))
        self.assertEqual(by['QP']['takes']['A'], {'take': 'PA-W', 'cues': [], 'marks': {'ellipses': 1, 'dashes': 1, 'line breaks': 0}})
        self.assertEqual(by['QP']['takes']['B']['cues'], ['[pause]'])
        self.assertEqual((by['QR']['kind'], by['QR']['outcome']), ('one request sent twice', 'same'))
        self.assertEqual([p['question'] for p in got['picks']], ['QP', 'QR'])
        # what was not answered and what could not be read are said, never guessed
        self.assertEqual((got['not_answered'], got['not_read']), (['QX'], ['bench QZ: keep A']))

    def test_a_pick_sets_what_is_said_of_the_cue_and_no_more(self):
        c = self.core
        got = c.listening_answers(self.trial(), self.ANSWERS)
        c.voice_record_update(GEORGE, 'run', 1, got['cues'], path=self.record, source='a person listening')
        soft = self.evidence('[softly]')
        self.assertEqual(soft['tier'], 'not_preferred_here')
        self.assertIn('on the line tried, a person kept the same line without it', soft['says'])
        self.assertEqual(soft['heard_by_a_person'][0]['words'], 'keep A')
        self.assertIsNone(soft['measured_here'])                               # a pick is not a figure
        self.observe('[softly]', 'as_asked', take='t9')                        # ... and a figure is not a pick
        soft = self.evidence('[softly]')
        self.assertEqual((soft['tier'], soft['measured_here']), ('not_preferred_here', {'as_asked': 1}))
        self.assertEqual(soft['heard_by_a_person'][0]['the_take_with_the_cue'], 'B')
        amused = self.evidence('[amused]')
        self.assertEqual(amused['tier'], 'only_ears_can_tell')                 # not chosen is not a verdict
        self.assertIn('did not choose', amused['says'])
        self.assertIn('no difference worth choosing', self.evidence('[pause]')['says'])
        # a script that uses the cue is told, as a place to look, never a refusal
        rows, notes = c.script_cue_evidence([{'tag': '[softly]', 'line': 'L003'}], GEORGE)
        self.assertIn('[softly] (L003): heard on this narrator', ' | '.join(notes))
        self.assertIn("(figures: {'as_asked': 1}; where: the start of its line)", ' | '.join(notes))
        # kept with it on another line: mixed, and both places stay readable
        self.observe('[softly]', 'preferred_with', take='bench2:QA', where='inside its line',
                     heard={'who': 'the owner', 'verdict': 'better_with', 'words': 'keep B', 'date': '2026-12-07'})
        self.assertEqual(self.evidence('[softly]')['tier'], 'mixed_here')
        self.assertEqual(len(self.evidence('[softly]')['heard_by_a_person']), 2)
        # the other picks are kept once per trial and question
        c.voice_listening_update(GEORGE, got['picks'], path=self.record)
        c.voice_listening_update(GEORGE, got['picks'], path=self.record)
        own, _others = c.voice_entries(GEORGE['voice_id'], GEORGE['model_id'], GEORGE['settings'])
        self.assertEqual([(p['question'], p['outcome']) for p in own['listening']], [('QP', 'kept'), ('QR', 'same')])
        self.assertNotIn('voice', own['listening'][0])

    def test_the_command_takes_the_pages_lines_whole(self):
        t = self.trial()
        save(self.run / 'state.json', {'schema': self.core.SCHEMA})
        with mock.patch.dict(os.environ, {'STATIC_STUDIO_VOICE_CUES': str(self.record)}):
            self.assertIn('give --run and --video', cli('voice-cues', '--answers', self.ANSWERS, expected=2)['error'])
            out = cli('voice-cues', '--run', self.run, '--video', 1, '--answers', self.ANSWERS)
            self.assertEqual([x['cue'] for x in out['trials'][0]['cues_heard']], ['[softly]', '[amused]', '[pause]'])
            self.assertEqual([x['question'] for x in out['trials'][0]['other_picks']], ['QP', 'QR'])
            self.assertEqual(out['trials'][0]['not_answered'], ['QX'])
            self.assertEqual(sorted(out['not_read']), ['another-trial Q1: keep A', 'bench QZ: keep A', 'not an answer line'])
            self.assertIn('one person on one line in one place', out['reading'])
            kept = json.loads((t / 'listening' / 'answers.json').read_text(encoding='utf-8'))
            self.assertEqual(len(kept['answers']), 5)
            seen = cli('voice-cues', '--voice', 'VOICE-A', '--stability', 0.5, '--similarity', 0.75)
            self.assertEqual([p['question'] for p in seen['listening']], ['QP', 'QR'])
            self.assertEqual(seen['catalogue']['kinds']['delivery']['tried_on_this_narrator']['[softly]'], 'not_preferred_here')
            # the same lines from a file, and nothing is added twice
            f = self.dir / 'answers.txt'
            f.write_text(self.ANSWERS, encoding='utf-8')
            again = cli('voice-cues', '--run', self.run, '--video', 1, '--answers', f'@{f}')
            self.assertEqual(sum(w.get('cue_observations_added', 0) for w in again['recorded']), 0)


class VoiceCuesCommandTests(unittest.TestCase):
    """The read-only command, and the one thing it writes: what a person heard."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.record = Path(self.tmp.name) / 'voice-cues.json'
        p = mock.patch.dict(os.environ, {'STATIC_STUDIO_VOICE_CUES': str(self.record)})
        p.start()
        self.addCleanup(p.stop)
        self.addCleanup(self.tmp.cleanup)

    def test_a_narrator_nobody_measured_is_said_to_be_unknown(self):
        out = cli('voice-cues', '--voice', 'VOICE-A')
        self.assertEqual((out['known'], out['cues'], out['rhythm'], out['paces']), (False, None, None, None))
        self.assertEqual(out['file'], str(self.record))
        self.assertIn('Heard means a person listened', out['reading'])
        self.assertFalse(self.record.exists())                                 # reading writes nothing
        self.assertIn('Name the narrator', cli('voice-cues', expected=2)['error'])
        # everything there is to choose from: beside a narrator, and before one is chosen
        self.assertIn('[long pause]', out['catalogue']['kinds']['pause']['untried_on_this_narrator'])
        self.assertIn('[long pause]', cli('voice-cues', '--catalogue')['catalogue']['kinds']['pause'])

    def test_what_a_person_heard_is_recorded_in_their_words_and_only_that(self):
        who = ('--voice', 'VOICE-A', '--stability', 0.5, '--similarity', 0.75)
        # an agent's reading of a figure is not listening: a verdict and the person's own words are both needed
        self.assertIn('own words', cli('voice-cues', *who, '--heard', '[softly]', '--verdict', 'works', expected=2)['error'])
        self.assertIn('own words', cli('voice-cues', *who, '--heard', '[softly]', '--verdict', 'works', '--words', 'fine',
                                       expected=2)['error'])
        self.assertFalse(self.record.exists())
        out = cli('voice-cues', *who, '--heard', '[softly]', '--verdict', 'works',
                  '--words', 'it really does sound softer there', '--where', 'a closing line')
        self.assertEqual(out['recorded']['cue_observations_added'], 1)
        self.assertEqual((out['cue']['tier'], out['cue']['where']), ('works_here', ['a closing line']))
        seen = cli('voice-cues', *who)
        self.assertTrue(seen['known'])
        self.assertEqual(seen['voice'], 'VOICE-A|eleven_v4|0.5|0.75')
        heard = seen['cues'][0]['heard_by_a_person'][0]
        self.assertEqual((heard['who'], heard['verdict'], heard['words']),
                         ('the owner', 'works', 'it really does sound softer there'))
        # the same voice at another setting is another narrator: unknown there, and the other set-up is named
        other = cli('voice-cues', '--voice', 'VOICE-A', '--stability', 0.3, '--similarity', 0.75)
        self.assertEqual((other['known'], other['other_setups_of_this_voice']), (False, ['VOICE-A|eleven_v4|0.5|0.75']))


class TrialLearningTests(CoreCase):
    """What a paid trial showed is read into the narrator's record: each way of pausing against his plain full stop at
    the same join, each cue against the same line without it. Nothing is called a change inside what two takes of
    one request differ by, and a figure never says whether a line is better to hear."""

    VAR = {'voice_id': 'VOICE-A', 'model_id': 'eleven_v4', 'stability': 0.5, 'similarity_boost': 0.75}
    S = ('He gave himself a week.', 'If nothing came he would leave.', 'He sat on a bench.')

    def unit(self, text, join=None, gap=None, cues=(), level=-20.0, pitch=0.0, span=6.0, wpm=170, length=2.0):
        return {'text': text, 'join_after': join, 'gap_after_s': gap, 'cues': list(cues),
                'cue_on_new_line': True if cues else None, 'level_db': level, 'pitch_st': pitch, 'pitch_span_st': span,
                'wpm': wpm, 'length_s': length}

    def report(self, takes, questions):
        self.takes = takes
        return {'trial': 'bench', 'questions': questions,
                'runs': {k.replace('-', '|', 1): {'file': k, 'measured_at': '2026-12-06T10:00:00+00:00',
                                                  'variant': {**self.VAR, 'tags': 'none' if k.endswith('-N') else 'as_written'}}
                         for k in takes}}

    def learn(self, report):
        return self.core.trial_learnings(report, units_of=lambda rec: self.takes[rec['file']])

    def test_how_each_join_was_written_is_read_from_what_was_sent(self):
        c = self.core
        u = c.trial_sent_units('He gave himself a week. [short pause] If nothing came, he would leave... He sat on a '
                               'bench \u2014 a child played.\n[softly] And he pictured a watch.')
        self.assertEqual([x['join_after'] for x in u],
                         ['[short pause] inside a line', 'ellipsis', 'dash', 'line break', None])
        self.assertEqual(u[2]['text'], 'He sat on a bench')
        self.assertEqual(([x['cues'] for x in u], u[4]['cue_on_new_line']), ([[], [], [], [], ['[softly]']], True))
        # a pause cue that opens a new line is another technique than the same cue inside one, and it is a join,
        # never a delivery cue of the line that follows
        u = c.trial_sent_units('One thing happened.\n[pause] Then another did.')
        self.assertEqual((u[0]['join_after'], u[1]['cues']), ('[pause] at the start of a new line', []))
        u = c.trial_sent_units('[deadpan] About two hundred times? He is not sure! Fine.')
        self.assertEqual([x['join_after'] for x in u], ['question mark', 'exclamation mark', None])

    def test_a_way_of_pausing_is_read_against_the_plain_full_stop_at_the_same_join(self):
        a, b, c3 = self.S
        rep = self.report({
            'PA-W': [self.unit(a, 'full stop', 0.50), self.unit(b, '[pause] inside a line', 0.95), self.unit(c3)],
            'PA-W2': [self.unit(a, 'full stop', 0.56), self.unit(b, '[pause] inside a line', 0.90), self.unit(c3)],
            'PB-W': [self.unit(a, 'ellipsis', 0.58), self.unit(b, 'full stop', 0.52), self.unit(c3)]},
            [{'id': 'QR', 'varies': [], 'compares': ['PA-W', 'PA-W2']}])
        got = self.learn(rep)
        self.assertEqual(got['yardstick']['gap_s'], 0.06)             # what two takes of one request differ by
        rows = {(p['take'], p['join']): p for p in got['pauses']}
        self.assertEqual(len(rows), 6)
        pause = rows[('bench:PA-W', 2)]
        self.assertEqual((pause['technique'], pause['full_stop_here_s'], pause['over_full_stop_s']),
                         ('[pause] inside a line', 0.52, 0.43))
        dots = rows[('bench:PB-W', 1)]                                 # his full stop at that join: 0.50 and 0.56
        self.assertEqual((dots['technique'], dots['full_stop_here_s'], dots['over_full_stop_s']), ('ellipsis', 0.53, 0.05))
        self.assertIsNone(rows[('bench:PA-W', 1)]['over_full_stop_s'])         # a full stop is the measure itself
        # into the narrator's record, once per take and join, and read back per technique
        setup = {'voice_id': 'VOICE-A', 'model_id': 'eleven_v4', 'settings': {'stability': 0.5, 'similarity_boost': 0.75}}
        for _ in range(2):
            out = self.core.voice_record_update(setup, 'run-a', 1, [], pauses=got['pauses'], source='narration-trial',
                                                path=self.record)
        self.assertEqual(out['pause_observations_added'], 0)                  # the second time nothing is new
        own = self.core.voice_entries('VOICE-A', 'eleven_v4', setup['settings'])[0]
        s = self.core.pause_technique_summary(own)
        self.assertEqual((s['full stop']['measured'], s['full stop']['silence_s']), (3, 0.52))
        self.assertEqual((s['[pause] inside a line']['silence_s'], s['[pause] inside a line']['over_own_full_stop_s']),
                         (0.93, 0.41))
        self.assertEqual(s['ellipsis']['over_own_full_stop_s'], 0.05)

    def test_a_cue_is_read_against_the_same_line_without_it_and_never_inside_a_takes_own_variation(self):
        lead, line = 'A child was bouncing a ball.', 'And he pictured a watch inside it.'
        same = [self.unit(self.S[0], 'full stop', 0.5), self.unit(self.S[1], 'full stop', 0.5), self.unit(self.S[2])]
        again = [self.unit(self.S[0], 'full stop', 0.5, level=-20.4, span=9.0),
                 self.unit(self.S[1], 'full stop', 0.5, wpm=174), self.unit(self.S[2])]

        def pair(cue, **moved):
            return ([self.unit(lead, 'line break', 0.5), self.unit(line, cues=[cue], **moved)],
                    [self.unit(lead, 'line break', 0.5), self.unit(line)])
        takes = {'PA-W': same, 'PA-W2': again}
        for pid, (w, n) in {'CA': pair('[softly]', level=-26.0), 'CB': pair('[quietly]', level=-20.3),
                            'CC': pair('[wry]', wpm=150, length=2.3), 'CD': pair('[deadpan]', span=9.0),
                            'CE': pair('[warmly]')}.items():
            takes[pid + '-W'], takes[pid + '-N'] = w, n
        rep = self.report(takes, [{'id': 'QR', 'varies': ['nothing: the same request twice'], 'compares': ['PA-W', 'PA-W2']}]
                          + [{'id': 'Q' + p, 'varies': ['tags'], 'compares': [p + '-W', p + '-N']}
                             for p in ('CA', 'CB', 'CC', 'CD', 'CE')])
        got = self.learn(rep)
        by = {c['tag']: c for c in got['cues']}
        self.assertEqual((by['[softly]']['result'], by['[softly]']['changed']), ('as_asked', True))
        self.assertIn('level -6 dB', by['[softly]']['moved'])
        self.assertEqual(by['[softly]']['where'], 'the start of its line')
        # a third of a decibel is inside what two takes of one request differ by: no change is claimed
        self.assertEqual((by['[quietly]']['result'], by['[quietly]']['changed']), ('no_clear_change', False))
        # no figure judges "wry": it is for ears, but the record says the line did change
        self.assertEqual((by['[wry]']['result'], by['[wry]']['changed']), ('not_measured', True))
        self.assertIn('pace, length', by['[wry]']['note'])
        # one sentence's pitch span moved by no more than it moves between two identical takes: not "the opposite"
        self.assertEqual(by['[deadpan]']['result'], 'no_clear_change')
        self.assertEqual((by['[warmly]']['result'], by['[warmly]']['changed']), ('not_measured', False))
        self.assertIn('nothing moved beyond', by['[warmly]']['note'])
        # with no repeat take there is no yardstick: the pitch span judges nothing and no change is asserted
        bare = self.learn(self.report({k: v for k, v in takes.items() if not k.startswith('PA')},
                                      [{'id': 'QD', 'varies': ['tags'], 'compares': ['CD-W', 'CD-N']}]))
        self.assertIsNone(bare['yardstick'])
        self.assertEqual((bare['cues'][0]['result'], bare['cues'][0]['changed']), ('not_measured', None))
        self.assertIn('no repeat', bare['cues'][0]['note'])
        # the record keeps both: the cue's own result and whether the line changed at all
        setup = {'voice_id': 'VOICE-A', 'model_id': 'eleven_v4', 'settings': {'stability': 0.5, 'similarity_boost': 0.75}}
        self.core.voice_record_update(setup, 'run-a', 1, got['cues'], source='narration-trial', path=self.record)
        ev = self.evidence('[wry]')
        self.assertEqual((ev['tier'], ev['changed_the_line']), ('only_ears_can_tell', {'yes': 1, 'no': 0}))
        self.assertEqual(self.evidence('[softly]')['tier'], 'works_here')

    def test_a_take_that_cannot_be_read_is_named_and_teaches_nothing(self):
        rep = self.report({'CA-W': [], 'CA-N': [self.unit('A line.')]},
                          [{'id': 'QA', 'varies': ['tags'], 'compares': ['CA-W', 'CA-N']}])
        got = self.learn(rep)
        self.assertEqual((got['cues'], got['takes_not_read']), ([], ['CA-W']))


class _Fixtures(base.StaticStudioTests):
    """The main suite's fixtures (a run, a locked direction, a plan, a narration) without its tests: they run there."""


for _name in dir(base.StaticStudioTests):
    if _name.startswith('test'):
        setattr(_Fixtures, _name, None)


class EstimateLengthTests(_Fixtures):
    """The length through the real commands: an estimate before the voice, the recording after it."""

    def lock(self):
        return json.loads((self.run / '40-plans/video-01/length-lock.json').read_text(encoding='utf-8'))

    def owner_says(self, vd, words):
        doc = json.loads((vd / 'craft-choices.json').read_text(encoding='utf-8'))
        doc['choices'].append({'measure': 'length', 'user_words': words,
                               'why': 'the owner heard the size of this story and chose to keep it as it is, with nothing added'})
        save(vd / 'craft-choices.json', doc)

    def test_the_standard_length_is_an_estimate_and_the_script_is_judged_by_its_words(self):
        vd = self.write_plan()
        core = self.load_core()
        ll = self.lock()
        self.assertEqual((ll['mode'], ll['basis'], ll['rule']), ('standard', 'estimate', core.ESTIMATE_LENGTH_RULE))
        self.assertLess(ll['expected_range_s'][0], ll['expected_range_s'][1])
        res = cli('plan-check', '--run', self.run, '--video', 1)
        self.assertTrue(res['ready'], res['issues'])
        self.assertEqual(res['length_basis'], 'estimate')
        view = res['length']
        self.assertEqual(view['basis'], 'estimate')
        self.assertLess(view['estimate']['low_s'], view['estimate']['high_s'])
        self.assertFalse(view['substance']['under'])
        self.assertIn('judge the script as a story', view['reading'])
        # a far smaller script: no forecast is held against a number of seconds; what is said is its substance, in
        # words, and it goes to the owner before anything is added
        script = json.loads((vd / 'script.json').read_text(encoding='utf-8'))
        for row in script['lines']:
            row['text'] = 'Short line here.'
        save(vd / 'script.json', script)
        res = cli('plan-check', '--run', self.run, '--video', 1, expected=2)
        self.assertNotIn('script_forecast_misses_locked_length_by_over_8pct', res['issues'])
        self.assertIsNone(res['length_conflict'])
        thin = [x for x in res['issues'] if x.startswith('script_carries_fewer_words_than_this_niches_films:156_against_')]
        self.assertEqual(len(thin), 1, res['issues'])
        self.assertIn('tell_the_owner_now', thin[0])
        self.assertIn('never_pad', thin[0])
        # the niche's length is met at the subject (2026-12-08): the stop names deeper research or a better subject,
        # and no longer offers to add story; a second story added for size is named beside padding
        self.assertIn('a_better_subject', thin[0])
        self.assertIn('a_second_story_added_for_size', thin[0])
        self.assertNotIn('add_story', thin[0])
        # the owner's own words settle it: said as a fact from then on, never a refusal
        self.owner_says(vd, 'keep it this short, the story is whole')
        res = cli('plan-check', '--run', self.run, '--video', 1, expected=2)
        self.assertFalse([x for x in res['issues'] if x.startswith('script_carries_fewer_words')], res['issues'])
        self.assertTrue(any('script_carries_fewer_words' in w and 'keep it this short' in w for w in res['warnings']))

    def test_the_owners_own_minutes_stay_a_commitment(self):
        vd = self.write_plan(own_minutes=10)
        ll = self.lock()
        self.assertNotIn('basis', ll)
        self.assertEqual(ll['rule'], 'Immutable unless user explicitly approves a revised length.')
        res = cli('plan-check', '--run', self.run, '--video', 1)
        self.assertEqual((res['length_basis'], res['length']), ('commitment', None))

    def test_the_recording_sets_the_length_and_a_difference_is_examined_not_forced(self):
        vd, d, out = self.narrated()
        lt = json.loads((d / 'line-times.json').read_text(encoding='utf-8'))
        rec = lt['length']
        self.assertTrue(rec['outside_estimate'])                               # the test voice races through its lines
        self.assertTrue(30 < rec['real_s'] < 45, rec['real_s'])
        self.assertLess(rec['causes']['pace_while_speaking']['seconds'], 0)
        self.assertTrue(lt['rhythm']['by_mark'])                               # the voice's own pauses, from this recording
        subprocess.run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', '-i', str(d / 'part-001.mp3'),
                        str(d / 'narration.wav')], check=True)                 # the one part, joined
        res = cli('audio-check', '--run', self.run, '--video', 1, expected=2)
        self.assertNotIn('narration_duration_outside_locked_tolerance', res['issues'])
        why = [x for x in res['issues'] if x.startswith('length_difference_not_examined_in_the_editorial_review')]
        short = [x for x in res['issues'] if x.startswith('film_runs_shorter_than_this_niches_films:')]
        self.assertEqual((len(why), len(short)), (1, 1), res['issues'])
        self.assertIn('nothing_is_cut,_sped_up,_held_silent_or_padded', why[0])
        self.assertIn('tell_the_owner_now', short[0])
        # the film's window follows the narration, not the old estimate
        lo, hi = res['export_window_s']
        self.assertTrue(lo < res['duration_s'] < hi, res['export_window_s'])
        # examined under its own heading, and the owner's words on the short film: both are answered
        with (vd / 'editorial-review.md').open('a', encoding='utf-8') as f:
            f.write('\n## Length\nThe voice speaks far faster than the planning pace; the story is whole as recorded.\n')
        self.owner_says(vd, 'a short film is fine here')
        res = cli('audio-check', '--run', self.run, '--video', 1, expected=None)
        self.assertFalse([x for x in res['issues'] if x.startswith(('length_difference', 'film_runs_shorter'))], res['issues'])
        self.assertTrue(any('film_runs_shorter_than_this_niches_films' in w and 'a short film is fine here' in w
                            for w in res['warnings']), res['warnings'])

    def test_the_exact_timeline_is_built_on_the_recording_and_a_film_take_waits_for_it(self):
        vd, d, core, shots, stills = self.moving_shot_run()
        vis = self.run / '60-visuals/video-01'
        ep_file = self.run / '70-edit/video-01/edit-plan.json'
        ep = json.loads(ep_file.read_text(encoding='utf-8'))
        self.assertEqual(ep['length_basis'], 'the recorded narration and its decided holds')
        timed = json.loads((vis / 'shot-plan.json').read_text(encoding='utf-8'))['timed_to']
        self.assertEqual(Path(timed['narration']).name, 'narration.wav')
        self.assertAlmostEqual(timed['edit_duration_s'], ep['shots'][-1]['end_s'], delta=0.05)
        self.look_at_pictures([stills / 'S1.png', stills / 'S2.png'])
        job = {'op': 'generate', 'run': str(self.run), 'video': 1, 'clips': [self.clip_item(core, shots, stills, conform=None)]}
        self.assertEqual(core.media_gate(job, 'clips')['issues'], [])
        # before the shots are timed to the real narration there is no exact timeline: a take for the film waits
        ep_file.rename(ep_file.with_suffix('.away'))
        waits = core.media_gate(job, 'clips')['issues']
        self.assertEqual(len(waits), 1, waits)
        self.assertTrue(waits[0].startswith('takes_wait_for_the_real_narration:'), waits)
        # a trial of the motion is evidence, not a shot of the film: it is made whenever the director needs it
        pilot = {'op': 'generate', 'run': str(self.run), 'video': 1, 'purpose': 'motion_pilot', 'clips': [
            {'mode': 'i2v', 'image': str(stills / 'S2.png'), 'seconds': 4, 'fps': 30,
             'prompt': 'the rope swings slowly in the cold wind beside the broken bridge',
             'raw_out': str(vis / 'clips/pilots/p1.mp4')}]}
        self.assertEqual(core.media_gate(pilot, 'clips')['issues'], [])

    def test_a_narration_measured_before_the_record_existed_is_learned_from_its_own_files(self):
        vd, d, out = self.narrated()
        self.assertNotIn('error', out.get('voice_record') or {})
        before = {p: p.stat().st_mtime_ns for p in self.run.rglob('*') if p.is_file()}
        record = self.home / 'voice-cues.json'
        with mock.patch.dict(os.environ, {'STATIC_STUDIO_VOICE_CUES': str(record)}):
            got = cli('voice-cues', '--run', self.run, '--video', 1, '--learn', '--name', 'the test narrator')
            seen = cli('voice-cues', '--voice', 'TESTID')
        self.assertEqual((got['learned']['rhythm'], got['learned']['pace'], got['learned']['voice']),
                         (True, True, 'TESTID|eleven_v4|-|-'))
        self.assertEqual((seen['known'], seen['name']), (True, 'the test narrator'))
        self.assertEqual(seen['paces'][0]['run'], self.run.name)
        self.assertTrue(seen['rhythm']['by_mark'])
        # the run it was learned from is only read
        self.assertEqual(before, {p: p.stat().st_mtime_ns for p in self.run.rglob('*') if p.is_file()})
        # a video with nothing recorded has nothing to teach
        with mock.patch.dict(os.environ, {'STATIC_STUDIO_VOICE_CUES': str(record)}):
            self.assertIn('give --run and --video', cli('voice-cues', '--voice', 'TESTID', '--learn', expected=2)['error'])

    def test_a_beat_says_how_the_voice_gets_there_before_anything_is_recorded(self):
        vd = self.write_plan()
        bm = json.loads((vd / 'beat-map.json').read_text(encoding='utf-8'))
        del bm['beats'][1]['delivery_plan']
        bm['beats'][2]['level_relative'] = 'louder'
        bm['beats'][3].update(level_relative='quieter', energy_relative='calmer')
        save(vd / 'beat-map.json', bm)
        res = cli('plan-check', '--run', self.run, '--video', 1, expected=2)
        self.assertTrue(any(x.startswith('beat_B02_needs_its_delivery_plan:') for x in res['issues']), res['issues'])
        self.assertIn('beat_B03_level_relative_is_not_one_of_quieter_same_fuller', res['issues'])
        self.assertFalse([x for x in res['issues'] if x.startswith('beat_B04_')], res['issues'])
        # a direction approved before the rule is told about it and not stopped by it
        lock = json.loads((vd / 'direction-lock.json').read_text(encoding='utf-8'))
        save(vd / 'direction-lock.json', {**lock, 'planning_rules': 8})
        res = cli('plan-check', '--run', self.run, '--video', 1, expected=None)
        self.assertFalse([x for x in res['issues'] if x.startswith('beat_B02_needs_its_delivery_plan')], res['issues'])
        self.assertTrue(any('beat_B02_needs_its_delivery_plan' in w for w in res['warnings']), res['warnings'])


if __name__ == '__main__':
    unittest.main()
