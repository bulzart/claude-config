"""Where the creative principles meet the decision (the owner's briefs of 2026-12-07, planning rules 10).

A film passed every check while its treatments were written to a benchmark, its title and picture were never seen on
a shelf, its whole draft was never read on paper and its script was read five times and only got shorter. These
tests hold what was changed for it: facts shown where the decision is made (never a new gate), the director's own
repair after the reads the process asks for, three levels of "ready" kept apart, a drawing or a moving shot carried
through or changed on purpose, and the one-page handoff.

Made-up runs in temp folders; nothing is generated, bought or downloaded."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_static_core as base                                    # noqa: E402
from test_static_core import cli, save                             # noqa: E402

WHY = 'the working title is the owner\'s own and the picture is fixed by their channel, so a shelf would change nothing'


class _Core(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.core = base.StaticStudioTests.load_core(cls)


class LengthIsNotATargetTests(_Core):
    """An estimated length is what the audience is used to, never a size the treatments are written to."""

    def test_treatments_that_all_land_on_an_estimate_are_said_as_a_question(self):
        c = self.core
        said = c.treatments_on_the_estimate({'T1': 16.8, 'T2': 16.8, 'T3': 16.9}, 16.83, (12, 16))
        self.assertIn('every treatment adds up to about 16.8 min', said)
        self.assertIn('12-16 min', said)
        self.assertIn('never a size to write to', said)
        # without the subject's own range the fact is still said
        self.assertIn('estimated length:', c.treatments_on_the_estimate({'T1': 16.8, 'T2': 16.7}, 16.83, None))

    def test_tellings_of_their_own_size_a_single_treatment_and_a_committed_length_say_nothing(self):
        c = self.core
        self.assertIsNone(c.treatments_on_the_estimate({'T1': 16.8, 'T2': 13.0}, 16.83, (12, 16)))
        self.assertIsNone(c.treatments_on_the_estimate({'T1': 16.8}, 16.83, (12, 16)))
        self.assertIsNone(c.treatments_on_the_estimate({'T1': 16.8, 'T2': 16.8}, None, (12, 16)))   # the owner's minutes
        self.assertIsNone(c.treatments_on_the_estimate({}, 16.83, None))


class EarlyLooksTests(_Core):
    """The shelf and the paper cut: free, said while they are open, answered by doing them or by a reason."""

    def test_nothing_on_record_is_said_and_never_refused(self):
        c = self.core
        with tempfile.TemporaryDirectory() as tmp:
            rd = Path(tmp)
            looks = c.early_looks(rd, 1)
            self.assertEqual(looks, {'shelf': {'on_record': [], 'skipped_because': None},
                                     'paper_cut': {'on_record': [], 'skipped_because': None}})
            said = c.early_looks_said(looks)
            self.assertEqual(len(said), 2)
            self.assertTrue(said[0].startswith('the promise on the shelf:') and 'measure "shelf"' in said[0])
            self.assertTrue(said[1].startswith('the whole film on paper:') and 'measure "paper_cut"' in said[1])
            # before a whole draft exists only the shelf is asked for
            self.assertEqual(len(c.early_looks_said(looks, whole_draft=False)), 1)

    def test_a_look_taken_is_on_record_and_a_shelf_of_another_video_is_not_this_ones(self):
        c = self.core
        with tempfile.TemporaryDirectory() as tmp:
            rd = Path(tmp)
            save(rd / 'workbench/shelf/first/key.json', {'name': 'first', 'video': 2, 'items': []})
            self.assertEqual(c.early_looks(rd, 1)['shelf']['on_record'], [])
            save(rd / 'workbench/shelf/promise/key.json', {'name': 'promise', 'video': 1, 'items': []})
            save(rd / 'workbench/shelf/older/key.json', {'name': 'older', 'items': []})     # made before the stamp
            cut = rd / 'workbench/paper-cut/video-01/draft/paper-cut.md'
            cut.parent.mkdir(parents=True)
            cut.write_text('# the film on paper\n', encoding='utf-8')
            looks = c.early_looks(rd, 1)
            self.assertEqual(looks['shelf']['on_record'], ['older', 'promise'])
            self.assertEqual(looks['paper_cut']['on_record'], ['draft'])
            self.assertEqual(c.early_looks_said(looks), [])
            self.assertEqual(c.early_looks(rd, 2)['paper_cut']['on_record'], [])            # video 2 has none

    def test_a_look_left_out_for_a_reason_is_the_directors_choice_and_a_thin_reason_is_not_one(self):
        c = self.core
        with tempfile.TemporaryDirectory() as tmp:
            rd = Path(tmp)
            save(c.craft_choices_path(rd, 1), {'choices': [{'measure': 'shelf', 'why': WHY},
                                                           {'measure': 'paper_cut', 'why': 'no time'}]})
            looks = c.early_looks(rd, 1)
            self.assertEqual(looks['shelf']['skipped_because'], WHY)
            self.assertIsNone(looks['paper_cut']['skipped_because'])
            said = c.early_looks_said(looks)
            self.assertTrue(said[0].startswith('the promise on the shelf: left out by the director ('))
            self.assertIn('do it while a change is still free', said[1])


class BetweenReadsTests(_Core):
    """What a script lost and gained between its reads, and the director's own repair once the reads are done."""

    OLD = {'L001': 'You wake in the car and the road is gone.', 'L002': 'The alert reaches every phone at midnight.',
           'L003': 'Nobody on the road knows what it means.', 'L004': 'By morning the answer is in the tank.'}

    def _run(self, tmp, rounds, repair=None, now=None, majors=()):
        c = self.core
        rd = Path(tmp)
        vd = c.video_dir(rd, 1)
        now = now or dict(self.OLD)
        save(vd / 'script.json', {'lines': [{'id': k, 'text': v} for k, v in now.items()]})
        save(vd / 'beat-map.json', {'beats': [{'id': 'B01', 'line_start': 1, 'line_end': len(now), 'key_moment': 'the turn'}]})
        for r in range(1, rounds + 1):
            fs = [{'id': f'F{i + 1}', 'severity': 'major', 'problem': 'x'} for i in range(majors[r - 1] if majors else 0)]
            save(vd / f'reviews/script-r{r}.json', {
                'kind': 'script', 'round': r, 'findings': fs, 'findings_sha256': c.canonical_sha(fs),
                'subject_sha256': c.script_hash([{'text': v} for v in self.OLD.values()]),
                'subject_snapshot': self.OLD, 'answer_rules': 1, 'line_matching': c.LINE_MATCHING,
                'recorded_at': f'2026-12-07T07:0{r}:00+00:00'})
            save(vd / f'reviews/script-r{r}-answers.json', {
                'answers': {f['id']: {'action': 'disputed', 'note': 'the script says so on the line the reader names'}
                            for f in fs},
                **({'repair_notes': repair} if repair and r == rounds else {})})
        lines = [{'id': k, 'text': v} for k, v in now.items()]
        return c, rd, vd, lines, now

    def test_script_change_facts_count_words_and_lines_by_their_words(self):
        c = self.core
        # a line cut and the rest renumbered: one line out, none reworded
        cut = {'L001': self.OLD['L001'], 'L002': self.OLD['L003'], 'L003': self.OLD['L004']}
        got = c.script_change_facts(self.OLD, cut)
        self.assertEqual(got['words_then'], sum(len(v.split()) for v in self.OLD.values()))
        self.assertEqual(got['words_now'], sum(len(v.split()) for v in cut.values()))
        self.assertEqual((got['lines_removed'], got['lines_added'], got['lines_reworded']), (1, 0, 0))
        # a line put in and the rest renumbered: one line in, nothing lost
        grown = {'L001': self.OLD['L001'], 'L002': self.OLD['L002'],
                 'L003': 'A plough driver, forty cars back, is the first to read it twice.',
                 'L004': self.OLD['L003'], 'L005': self.OLD['L004']}
        got = c.script_change_facts(self.OLD, grown)
        self.assertEqual((got['lines_removed'], got['lines_added'], got['lines_reworded']), (0, 1, 0))
        self.assertGreater(got['words_now'], got['words_then'])
        # the same numbers with other words: reworded where it stands
        same_ids = {**self.OLD, 'L002': 'At midnight the alert lands on every phone.'}
        self.assertEqual(c.script_change_facts(self.OLD, same_ids)['lines_reworded'], 1)

    def test_a_repair_after_the_reads_is_the_directors_to_stand_behind(self):
        changed = {**self.OLD, 'L002': 'At midnight every phone on the road lights up with the same nine words.'}
        note = {'L002': 'the viewer now sees the alert arrive in the car, instead of being told about it'}
        with tempfile.TemporaryDirectory() as tmp:           # one read done: a fresh read still follows
            c, rd, vd, lines, now = self._run(tmp, 1, repair=note, now=changed)
            st = c.review_state(vd, 'script', c.script_hash(lines), now)
            self.assertTrue(any(x.startswith('script_revised_where_it_matters_since_its_last_read:L002') for x in st['issues']),
                            st['issues'])
            self.assertNotIn('repaired_after_the_reads', st)
        with tempfile.TemporaryDirectory() as tmp:           # both reads done, no note: the issue says both ways out
            c, rd, vd, lines, now = self._run(tmp, 2, now=changed)
            st = c.review_state(vd, 'script', c.script_hash(lines), now)
            hit = [x for x in st['issues'] if x.startswith('script_revised_where_it_matters_since_its_last_read:')]
            self.assertTrue(hit and 'repair_note' in hit[0], st['issues'])
        with tempfile.TemporaryDirectory() as tmp:           # both reads done and the repair said: no further read
            c, rd, vd, lines, now = self._run(tmp, 2, repair=note, now=changed)
            st = c.review_state(vd, 'script', c.script_hash(lines), now)
            self.assertFalse([x for x in st['issues'] if x.startswith('script_revised') or x.startswith('script_changed')],
                             st['issues'])
            self.assertEqual(st['repaired_after_the_reads'], ['L002'])
            self.assertTrue(any('the director stands behind them without another read' in w for w in st['warnings']))
            self.assertEqual(c.readiness_view(True, st)['director_judged']['repaired_without_another_read'], ['L002'])
        with tempfile.TemporaryDirectory() as tmp:           # a note of two words is not a repair said
            c, rd, vd, lines, now = self._run(tmp, 2, repair={'L002': 'better now'}, now=changed)
            st = c.review_state(vd, 'script', c.script_hash(lines), now)
            self.assertTrue(any(x.startswith('script_revised_where_it_matters') for x in st['issues']))

    def test_reads_past_the_ones_the_process_asks_for_are_said_with_what_each_found(self):
        shorter = {k: v for k, v in self.OLD.items() if k != 'L003'}
        with tempfile.TemporaryDirectory() as tmp:
            c, rd, vd, lines, now = self._run(tmp, 3, now=shorter, majors=(2, 1, 2))
            said, facts = c.creative_advisories(rd, 1, lines, [], now)
            hit = [x for x in said if x.startswith('the script has been read 3 times')]
            self.assertTrue(hit, said)
            self.assertIn('major findings per read: 2, 1, 2', hit[0])
            self.assertIn('1 line(s) out and 0 in', hit[0])
            self.assertEqual(facts['script_reads']['majors_per_read'], [2, 1, 2])
            self.assertEqual(facts['script_reads']['since_the_first_read']['lines_removed'], 1)

    def test_a_script_that_only_lost_material_between_its_reads_is_asked_about_and_one_that_gained_is_not(self):
        shorter = {k: v for k, v in self.OLD.items() if k != 'L003'}
        with tempfile.TemporaryDirectory() as tmp:
            c, rd, vd, lines, now = self._run(tmp, 2, now=shorter)
            said, _ = c.creative_advisories(rd, 1, lines, [], now)
            self.assertTrue(any(x.startswith('since its first read the script only lost material') for x in said), said)
        swapped = {'L001': self.OLD['L001'], 'L002': self.OLD['L002'],
                   'L003': 'A plough driver, forty cars back, is the first to read it twice.', 'L004': self.OLD['L004']}
        with tempfile.TemporaryDirectory() as tmp:
            c, rd, vd, lines, now = self._run(tmp, 2, now=swapped)
            said, _ = c.creative_advisories(rd, 1, lines, [], now)
            self.assertFalse([x for x in said if 'only lost material' in x or 'has been read' in x], said)


class GroundTests(_Core):
    """A film that mixes imagined, real and measured material may mark it; an ordinary film marks nothing."""

    def test_an_unmarked_film_is_left_alone(self):
        self.assertEqual(self.core.ground_changes([{'id': 'B01'}, {'id': 'B02'}]), (None, []))

    def test_a_change_of_ground_no_line_announces_is_listed_and_an_announced_one_is_not(self):
        c = self.core
        beats = [{'id': 'B01', 'reality': 'recreated'}, {'id': 'B02'},
                 {'id': 'B03', 'reality': 'real_incident', 'switch_line': 'L031'},
                 {'id': 'B04', 'reality': 'measured_finding'}, {'id': 'B05', 'reality': 'recreated', 'switch_line': 'L060'}]
        facts, said = c.ground_changes(beats)
        self.assertEqual(facts['kinds'], ['measured_finding', 'real_incident', 'recreated'])
        self.assertEqual([(x['at'], x['announced_by']) for x in facts['changes']],
                         [('B03', 'L031'), ('B04', None), ('B05', 'L060')])
        self.assertEqual(len(said), 1)
        self.assertIn('B04 (real incident to measured finding)', said[0])
        self.assertNotIn('B03', said[0])
        self.assertIn('never a disclaimer', said[0])

    def test_an_unknown_kind_is_named(self):
        _, said = self.core.ground_changes([{'id': 'B01', 'reality': 'dramatised'}])
        self.assertTrue(said and said[0].startswith('beat(s) B01: reality is one of recreated'))


class ReadinessTests(_Core):
    """Checks passed, the director judged, the audience not known: never one word."""

    def test_the_three_levels_stay_apart(self):
        c = self.core
        got = c.readiness_view(True, {'rounds': 5, 'majors_closed_by_decision': ['F1', 'S1']})
        self.assertEqual(got['checks'], 'passed')
        self.assertEqual(got['director_judged'], {'script_reads': 5, 'majors_closed_by_decision': ['F1', 'S1'],
                                                  'repaired_without_another_read': []})
        self.assertEqual(got['audience'], 'not known')
        self.assertEqual(c.readiness_view(False, {})['checks'], 'open')


class CarriedThroughTests(_Core):
    """A drawing or a moving shot the approved plan gave a beat reaches the film, or goes on purpose."""

    SHOTS = [{'id': 'S01', 'beat_id': 'B01', 'frame_prompt': 'a road at night'},
             {'id': 'S02', 'beat_id': 'B02', 'frame_prompt': 'a table', 'diagram_or_overlay': 'the two bars to one scale'},
             {'id': 'S03', 'beat_id': 'B03', 'frame_prompt': 'snow on a windscreen', 'medium': 'clip',
              'motion': {'prompt': 'snow gathers on the glass and slides', 'seconds': 5}},
             {'id': 'S04', 'beat_id': 'B04', 'ground': True, 'diagram_or_overlay': 'the route drawn stop by stop'}]

    def test_what_each_beat_uses_beyond_a_still(self):
        self.assertEqual(self.core.beat_instruments(self.SHOTS),
                         {'B02': ['drawing'], 'B03': ['moving'], 'B04': ['drawing']})

    def test_a_plan_checked_before_instruments_were_kept_compares_nothing(self):
        c = self.core
        with tempfile.TemporaryDirectory() as tmp:
            rd = Path(tmp)
            save(c.shot_check_path(rd, 1), {'checked_at': 'x', 'beats': {}, 'shots': {}})
            iss, warn, facts = c.instrument_change_facts(rd, 1, [self.SHOTS[0]])
            self.assertEqual((iss, warn, facts['approved'], facts['dropped']), ([], [], None, []))

    def test_a_drawing_dropped_quietly_is_refused_and_one_changed_on_purpose_is_the_directors(self):
        c = self.core
        with tempfile.TemporaryDirectory() as tmp:
            rd = Path(tmp)
            save(c.shot_check_path(rd, 1), {'checked_at': 'x', 'instruments': c.beat_instruments(self.SHOTS)})
            self.assertEqual(c.instrument_change_facts(rd, 1, self.SHOTS)[0], [])            # nothing changed
            # the bars are now painted into the picture and the take is gone
            painted = [dict(s) for s in self.SHOTS]
            painted[1] = {'id': 'S02', 'beat_id': 'B02', 'frame_prompt': 'a table with two labelled bars painted on it'}
            painted[2] = {k: v for k, v in painted[2].items() if k not in ('medium', 'motion')}
            iss, warn, facts = c.instrument_change_facts(rd, 1, painted)
            self.assertEqual(len(iss), 2)
            self.assertTrue(iss[0].startswith('beat_B02_had_a_drawing_in_the_approved_plan_and_has_none:'), iss)
            self.assertTrue(iss[1].startswith('beat_B03_had_a_shot_that_moves_in_the_approved_plan_and_has_none:'), iss)
            self.assertTrue(all(c.PLANNING_RULES_V10.match(x) for x in iss))
            self.assertEqual([(d['beat'], d['had']) for d in facts['dropped']], [('B02', 'drawing'), ('B03', 'moving')])
            # the director says why: a decision, listed
            painted[2]['instrument_change'] = 'two tries gave a smear; the held still reads better under these words'
            iss, warn, _ = c.instrument_change_facts(rd, 1, painted)
            self.assertEqual(len(iss), 1)
            self.assertTrue(warn and warn[0].startswith('beat B03 had a shot that moves in the approved plan and has none now'))
            # a beat that is gone altogether is the beat map's matter
            self.assertEqual(c.instrument_change_facts(rd, 1, [self.SHOTS[0]])[0], [])

    def test_a_direction_locked_before_the_rule_hears_it_as_advice(self):
        c = self.core
        self.assertEqual(c.PLANNING_RULES, 10)
        with tempfile.TemporaryDirectory() as tmp:
            rd = Path(tmp)
            save(c.video_dir(rd, 1) / 'direction-lock.json', {'planning_rules': 9})
            issues = ['beat_B02_had_a_drawing_in_the_approved_plan_and_has_none:give_it_back']
            warnings = []
            c.older_plan_advisory(rd, 1, issues, warnings)
            self.assertEqual(issues, [])
            self.assertTrue(warnings and warnings[0].startswith('advisory ('))
            save(c.video_dir(rd, 1) / 'direction-lock.json', {'planning_rules': 10})
            issues = ['beat_B02_had_a_drawing_in_the_approved_plan_and_has_none:give_it_back']
            c.older_plan_advisory(rd, 1, issues, [])
            self.assertEqual(len(issues), 1)


class HandoffTests(_Core):
    """One page from the records for whoever picks the run up; --look writes nothing."""

    def test_the_page_is_written_from_the_records_and_look_leaves_the_run_alone(self):
        c = self.core
        with tempfile.TemporaryDirectory() as tmp:
            rd = Path(tmp)
            save(rd / 'state.json', {'schema': c.SCHEMA, 'video_count': 1, 'selected_niche': 'Quiet machines',
                                     'selected_niche_id': 'N2', 'stage': 'planning', 'caption_style': 'luckiest-guy'})
            (rd / 'todo.md').write_text('- [x] niche locked\n- [ ] the promise on a shelf\n', encoding='utf-8')
            out = cli('handoff', '--run', rd, '--look')
            self.assertEqual(out['handoff'], 'not written (--look)')
            self.assertFalse((rd / 'handoff.md').exists())
            page = '\n'.join(out['page'])
            self.assertIn('- niche: Quiet machines (N2)', page)
            self.assertIn('## Video 01', page)
            self.assertIn('- length: not locked', page)
            self.assertIn('  - the promise on a shelf', page)
            out = cli('handoff', '--run', rd)
            self.assertTrue((rd / 'handoff.md').is_file())
            self.assertEqual((rd / 'handoff.md').read_text(encoding='utf-8').rstrip('\n'), '\n'.join(out['page']))
            # the stage on record is left as it was: a handoff reports, it never corrects
            self.assertEqual(json.loads((rd / 'state.json').read_text(encoding='utf-8'))['stage'], 'planning')


if __name__ == '__main__':
    unittest.main()
