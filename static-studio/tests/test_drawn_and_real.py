"""Real drawings in the plan, and real things shown truly (the owner's briefs of 2026-12-06, planning rules 9).

A drawing has the same standing as a still and a take: what only a drawing does exactly is never asked of the image
model, a promise of the treatment to draw is kept, a scene can be only drawn (the film's paper as its still), and a
drawing the plan gives a shot is made. A real brand, product or object is looked at, written down and shown from a
checked reference drawing, never from the model's invention. Nothing here counts drawings or asks for one.

A made-up run in a temp folder; nothing is generated, bought or downloaded."""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_static_core as base                                    # noqa: E402
from test_static_core import cli, save                             # noqa: E402


class _Fixtures(base.StaticStudioTests):
    """The main suite's fixtures (a run, a locked direction, a plan, a narration) without its tests: they run there."""


for _name in dir(base.StaticStudioTests):
    if _name.startswith('test'):
        setattr(_Fixtures, _name, None)


class WordingTests(unittest.TestCase):
    """What a prompt or a treatment asks for, read with its own negations."""

    @classmethod
    def setUpClass(cls):
        cls.core = base.StaticStudioTests.load_core(cls)

    def test_what_a_drawing_does_exactly_is_seen_in_a_prompt_and_a_ruled_out_word_is_not(self):
        c = self.core
        self.assertEqual(c.asked_for('four labelled bars on a table, a red arrow pointing at the tallest', c.MODEL_DRAWS),
                         ['labelled', 'arrow'])
        self.assertEqual(c.asked_for('a quiet bench, no writing, lettering, labels or arrows anywhere', c.MODEL_DRAWS), [])
        self.assertEqual(c.asked_for('a sea chart spread on the captain\'s table under a lamp', c.MODEL_DRAWS), [])
        self.assertEqual(c.asked_for('a wall chart of the output with a rising graph', c.MODEL_DRAWS), ['chart', 'graph'])
        # an archer's arrow is a thing in the world
        self.assertTrue(c.PHYSICAL_ARROW.search('an archer nocks an arrow on a longbow at dawn'))

    def test_a_look_called_hand_drawn_promises_no_drawing_and_a_named_build_does(self):
        c = self.core
        self.assertEqual(c.asked_for('hand-drawn ink illustrations on warm paper, muted palette', c.PROMISES_DRAWING), [])
        self.assertEqual(c.asked_for('ingredients laid out on a kitchen counter in morning light', c.PROMISES_DRAWING), [])
        self.assertEqual(c.asked_for('pictures alone, with no overlays or diagrams', c.PROMISES_DRAWING), [])
        got = c.asked_for('warm ink pictures; drawn explanations with labelled bars, a counter to 341 and a ruler that '
                          'grows', c.PROMISES_DRAWING)
        self.assertEqual(got, ['drawn explanations', 'labelled', 'counter to', 'ruler'])

    def test_brand_lettering_asked_of_the_image_model_is_seen(self):
        c = self.core
        self.assertEqual(c.asked_for('the watch with its logo on the dial and the brand name under it', c.BRAND_LETTERING),
                         ['logo', 'brand name'])
        self.assertEqual(c.asked_for('a plain dark watch, no logo, no brand lettering', c.BRAND_LETTERING), [])

    def test_a_drawn_scene_is_known_by_its_ground_and_its_still_by_what_it_was_made_from(self):
        c = self.core
        self.assertIsNone(c.ground_of({'frame_prompt': 'a road'}))
        self.assertIsNone(c.ground_of({'ground': False}))
        self.assertEqual(c.ground_of({'ground': True}), {})
        self.assertEqual(c.ground_of({'ground': {'paper': 0.4}}), {'paper': 0.4})
        self.assertEqual(c.shot_picture_words({'frame_prompt': 'a road'}), 'a road')
        a, b = c.shot_picture_words({'ground': {'paper': 0.4}}), c.shot_picture_words({'ground': {'paper': 0.8}})
        self.assertTrue(a.startswith('ground ') and a != b)


class EndorsementLineTests(unittest.TestCase):
    """A film that shows a maker's product or mark says in its description that it is not theirs."""

    @classmethod
    def setUpClass(cls):
        cls.core = base.StaticStudioTests.load_core(cls)

    def test_it_is_asked_only_of_a_film_that_shows_a_makers_thing_and_answered_by_one_line(self):
        import tempfile
        c = self.core
        with tempfile.TemporaryDirectory() as tmp:
            rd = Path(tmp)
            self.assertIsNone(c.endorsement_note_issue(rd, 1))                 # no record of real things: not asked here
            save(rd / '30-research/video-01/real-things.json', {'things': [
                {'id': 'R01', 'name': 'the old river map', 'kind': 'map', 'shown_as': 'reference_drawing'},
                {'id': 'R02', 'name': 'Acme Stopwatch', 'kind': 'product', 'shown_as': 'not_shown'}]})
            self.assertIsNone(c.endorsement_note_issue(rd, 1))                 # a map; a product the film does not show
            save(rd / '30-research/video-01/real-things.json', {'things': [
                {'id': 'R02', 'name': 'Acme Stopwatch', 'kind': 'Product', 'shown_as': 'reference_drawing'}]})
            got = c.endorsement_note_issue(rd, 1)
            self.assertTrue(got.startswith('publishing_note_needs_its_no_endorsement_line:the_film_shows_Acme_Stopwatch:'), got)
            self.assertTrue(c.PLANNING_RULES_V9.match(got))                    # an older direction sees an advisory
            note = rd / '70-edit/video-01/publishing.md'
            note.parent.mkdir(parents=True)
            note.write_text('# Title\n\nHow a stopwatch came to be.\n', encoding='utf-8')
            self.assertIsNotNone(c.endorsement_note_issue(rd, 1))
            note.write_text('# Title\n\nHow a stopwatch came to be.\n\nThis film is not affiliated with or endorsed by Acme.\n',
                            encoding='utf-8')
            self.assertIsNone(c.endorsement_note_issue(rd, 1))


class DrawnPlanTests(_Fixtures):
    """The shot plan through the real commands."""

    def plan(self):
        return json.loads((self.run / '60-visuals/video-01/shot-plan.json').read_text(encoding='utf-8'))

    def check(self, expected=0):
        return cli('shot-check', '--run', self.run, '--video', 1, expected=expected)

    def test_what_is_exact_goes_to_a_drawing_and_a_promise_to_draw_is_kept(self):
        vd = self.write_plan()
        self.shots_for_plan()
        core = self.load_core()
        res = self.check()
        self.assertTrue(res['ready'], res['issues'])
        self.assertEqual((res['drawn']['shots_with_a_drawing'], res['drawn']['drawn_scenes']), (0, 0))
        self.assertIn('no share is right', res['drawn']['reading'])
        plan = self.plan()
        words = plan['shots'][0]['frame_prompt']
        # the image model is asked for what a drawing does exactly
        plan['shots'][0]['frame_prompt'] = words + ', a red arrow pointing at the bridge and labelled bars beside it'
        save(self.run / '60-visuals/video-01/shot-plan.json', plan)
        hit = [x for x in self.check(2)['issues'] if x.startswith('shot_S1_asks_the_image_model_to_draw:arrow,labelled:')]
        self.assertEqual(len(hit), 1)
        self.assertIn('give_them_to_a_real_drawing', hit[0])
        # ruled out in the prompt's own words: nothing is asked for
        plan['shots'][0]['frame_prompt'] = words + ', no arrows, labels or lettering anywhere'
        save(self.run / '60-visuals/video-01/shot-plan.json', plan)
        self.assertTrue(self.check()['ready'])
        # kept painted, with the director's reason: said, never refused
        plan['shots'][0].update(frame_prompt=words + ', a painted arrow on a road sign',
                                painted_graphic='the arrow is a road sign standing in the scene itself')
        save(self.run / '60-visuals/video-01/shot-plan.json', plan)
        res = self.check()
        self.assertTrue(any('keeps it painted' in w and 'road sign' in w for w in res['warnings']), res['warnings'])
        # given to a drawing: the plan says where the film draws, as a fact
        plan['shots'][0].update(frame_prompt=words, diagram_or_overlay='a red arrow drawn to the bridge on its word')
        del plan['shots'][0]['painted_graphic']
        save(self.run / '60-visuals/video-01/shot-plan.json', plan)
        res = self.check()
        self.assertEqual((res['drawn']['shots_with_a_drawing'], res['drawn']['by_beat']), (1, {'B01': ['S1']}))
        self.assertEqual(res['drawn']['beats_without'], ['B02', 'B03', 'B04', 'B05'])
        # a beat whose intent names something drawn while none of its shots draws is a place to look
        beats = json.loads((vd / 'beat-map.json').read_text(encoding='utf-8'))['beats']
        beats[1]['visual_intent'] = 'the depots shown as labelled bars that grow as each is named'
        iss, warn, facts = core.drawn_plan_facts(self.run, 1, plan['shots'], beats)
        self.assertEqual(iss, [])
        self.assertTrue(any(w.startswith("beat B02's visual intent names something drawn") for w in warn), warn)
        # a treatment that promises drawn explanations over a plan with none: kept, or the direction is changed
        d = json.loads((vd / 'direction.json').read_text(encoding='utf-8'))
        chosen = next(t for t in d['treatments'] if t['id'] == d['decision']['treatment'])
        chosen['visual_language'] += ' Drawn explanations: labelled bars and a time line the story moves along.'
        save(vd / 'direction.json', d)
        iss, _w, facts = core.drawn_plan_facts(self.run, 1, plan['shots'], beats)
        self.assertEqual(iss, [])                                              # one shot draws: the promise is carried
        plan['shots'][0]['diagram_or_overlay'] = 'none'
        iss, _w, facts = core.drawn_plan_facts(self.run, 1, plan['shots'], beats)
        self.assertEqual(len(iss), 1)
        self.assertTrue(iss[0].startswith('treatment_promises_drawn_explanations_and_the_plan_has_none:drawn_explanations,'
                                          'labelled,time_line:'), iss)
        self.assertIn('never_dropped_in_a_note', iss[0])
        # a direction approved before these rules is told and not stopped
        self.assertTrue(core.PLANNING_RULES_V9.match(iss[0]))
        self.assertTrue(core.PLANNING_RULES_V9.match('shot_S1_asks_the_image_model_to_draw:arrow'))
        self.assertTrue(core.PLANNING_RULES_V9.match('real_things_not_considered:does_this_film'))

    def test_a_drawn_scene_has_the_films_paper_for_its_still_and_its_drawing_is_made(self):
        self.write_plan()
        shots = self.shots_for_plan()
        core = self.load_core()
        vis = self.run / '60-visuals/video-01'
        plan = self.plan()
        s3 = plan['shots'][2]
        del s3['frame_prompt']
        s3['ground'] = {'color': '#efe7d6', 'paper': 0.4}
        save(vis / 'shot-plan.json', plan)
        self.assertTrue(any(x.startswith('shot_S3_ground_needs_its_drawing:') for x in self.check(2)['issues']))
        s3['diagram_or_overlay'] = 'the supply chain drawn as four steps, each arriving on its word'
        save(vis / 'shot-plan.json', plan)
        res = self.check()
        self.assertEqual((res['drawn']['drawn_scenes'], res['drawn']['shots_with_a_drawing']), (1, 1))
        # the image model is never asked for a drawn scene's picture
        job = {'op': 'generate', 'run': str(self.run), 'video': 1,
               'images': [{'shot_id': 'S3', 'prompt': 'a paper, painterly, soft edges', 'out': str(vis / 'stills/S3.png')}]}
        gate = core.media_gate(job, 'stills')
        self.assertTrue(any(x.startswith('item_1_shot_S3_is_a_drawn_scene:') for x in gate['issues']), gate['issues'])
        # the drawing tool makes the paper, recorded as that shot's still: no model, the same every time
        out = cli('ground-stills', '--run', self.run, '--video', 1, '--size', '384x216')
        self.assertEqual((out['made'], out['kept']), (['S3'], []))
        self.assertTrue((vis / 'stills/S3.png').is_file() and (vis / 'stills/S3.ground.json').is_file())
        rec = core.latest_stills(self.run, 1)['S3'][1]
        self.assertEqual((rec['engine'], rec['ground']), (core.GROUND_ENGINE, {'color': '#efe7d6', 'paper': 0.4}))
        self.assertEqual(cli('ground-stills', '--run', self.run, '--video', 1, '--size', '384x216')['kept'], ['S3'])
        sf = core.stills_facts(self.run, 1)
        self.assertEqual(sf['issues'], ['stills_missing_or_untraced:S1,S2,S4,S5'])
        # a changed paper is a changed still
        s3['ground']['paper'] = 0.8
        save(vis / 'shot-plan.json', plan)
        self.assertIn('stills_show_an_older_shot_prompt:S3', core.stills_facts(self.run, 1)['issues'])
        self.assertEqual(cli('ground-stills', '--run', self.run, '--video', 1, '--size', '384x216')['made'], ['S3'])
        # a bare paper where the plan asks for a picture is not that shot's still
        s3.pop('ground')
        s3['frame_prompt'] = shots[2]['frame_prompt']
        save(vis / 'shot-plan.json', plan)
        self.assertIn('stills_made_with_an_engine_the_run_did_not_choose:S3', core.stills_facts(self.run, 1)['issues'])
        s3.pop('frame_prompt')
        s3['ground'] = {'color': '#efe7d6', 'paper': 0.8}
        save(vis / 'shot-plan.json', plan)
        # the plan gave the shot a drawing: a film without it is said, and a rendered drawing that names it answers
        self.assertEqual([x.split(':')[0] for x in core.planned_drawing_issues(self.run, 1)],
                         ['drawing_planned_for_S3_was_never_made'])
        save(vis / 'drawings/D01.json', {'canvas': '1920x1080', 'fps': 30, 'dur_s': 2.0, 'shot': 'S3', 'elements': []})
        self.assertEqual(len(core.planned_drawing_issues(self.run, 1)), 1)      # a spec alone is not a drawing in the film
        (vis / 'drawings/D01.mov').write_bytes(b'a rendered drawing')
        self.assertEqual(core.planned_drawing_issues(self.run, 1), [])

    def test_a_real_thing_is_written_down_and_shown_from_its_checked_reference_drawing(self):
        self.write_plan()
        self.shots_for_plan()
        vis = self.run / '60-visuals/video-01'
        rt = self.run / '30-research/video-01/real-things.json'
        # the question is asked of every film once
        rt.unlink()
        self.assertTrue(any(x.startswith('real_things_not_considered:does_this_film_show_a_real_brand')
                            for x in self.check(2)['issues']))
        save(rt, {'things': []})
        self.assertTrue(any(x.startswith('real_things_not_considered:an_empty_list_says_why') for x in self.check(2)['issues']))
        thing = {'id': 'R01', 'name': 'Halden field stove', 'kind': 'product'}
        save(rt, {'things': [thing]})
        iss = self.check(2)['issues']
        for want in ('real_thing_R01_needs_what_a_viewer_recognises_it_by(recognised_by)',
                     'real_thing_R01_needs_the_pages_it_was_looked_at_on(sources)'):
            self.assertIn(want, iss)
        self.assertTrue(any(x.startswith('real_thing_R01_needs_how_the_film_shows_it(shown_as):') for x in iss))
        thing.update(recognised_by='a squat brass tank on three folding legs with a round burner ring on top',
                     sources=['https://example.org/the-makers-own-page'], shown_as='reference_drawing',
                     reference_drawing='60-visuals/video-01/reference-drawings/R01.png')
        save(rt, {'things': [thing]})
        self.assertIn('real_thing_R01_has_no_reference_drawing_in_this_run(reference_drawing)', self.check(2)['issues'])
        ref = vis / 'reference-drawings/R01.png'
        ref.parent.mkdir(parents=True)
        ref.write_bytes(b'the drawn stove')
        self.assertIn('real_thing_R01_needs_its_comparison_with_the_real_thing(real-things_--compared)', self.check(2)['issues'])
        # the side-by-side look is recorded in words, stamped with the drawing it looked at
        self.assertIn('how the drawing was compared', cli('real-things', '--run', self.run, '--video', 1, '--compared', 'R01',
                                                          expected=2)['error'])
        got = cli('real-things', '--run', self.run, '--video', 1, '--compared', 'R01',
                  '--how', 'side by side with the maker page in the browser pane', '--differences', 'none seen',
                  expected=2)
        self.assertEqual(got['things'][0]['compared']['differences'], 'none seen')
        self.assertIn('no authentic file is placed in a film', got['rule'])
        # the record says the film shows it and no shot of the plan says so: its pictures would be made from a loose
        # description, and nobody would set them beside the real one
        unshown = ('real_thing_R01_has_no_shot_that_shows_it:name_it_in_the_shots_that_show_it(shows_real),'
                   'or_record_it_as_described_only_or_not_shown')
        self.assertEqual(got['issues'], [unshown])
        self.assertIn(unshown, self.check(2)['issues'])
        self.assertTrue(self.load_core().PLANNING_RULES_V9.match(unshown))
        # ... a thing the film only describes, or does not show, is asked nothing of the kind
        thing_now = json.loads(rt.read_text(encoding='utf-8'))['things'][0]
        save(rt, {'things': [{**thing_now, 'shown_as': 'described_only'}]})
        self.assertTrue(self.check()['ready'])
        save(rt, {'things': [thing_now]})
        # a shot says which real thing it shows; a generated picture of it is steered by the reference drawing
        plan = json.loads((vis / 'shot-plan.json').read_text(encoding='utf-8'))
        plan['shots'][1]['shows_real'] = ['R09']
        save(vis / 'shot-plan.json', plan)
        self.assertIn('shot_S2_names_no_real_thing_on_record:R09', self.check(2)['issues'])
        plan['shots'][1]['shows_real'] = ['R01']
        save(vis / 'shot-plan.json', plan)
        self.assertTrue(any(x.startswith('shot_S2_shows_a_real_thing_with_no_reference_drawing:R01:')
                            for x in self.check(2)['issues']))
        plan['shots'][1]['refs'] = [str(ref)]
        save(vis / 'shot-plan.json', plan)
        res = self.check()
        self.assertEqual(res['real_things']['shown_in'], {'R01': ['S2']})
        # ... or the accurate drawing is laid on the shot itself
        del plan['shots'][1]['refs']
        plan['shots'][1]['diagram_or_overlay'] = 'the stove drawn accurately over the painted bench, its parts named'
        save(vis / 'shot-plan.json', plan)
        self.assertTrue(self.check()['ready'])
        # a prompt may ask the image model for the mark (the owner, 2026-12-09). A shot that does so and names no real
        # thing is told that nothing sets its picture beside the real mark; a shot that names the thing is asked nothing.
        # And a prompt naming the thing says that it shows it
        words = plan['shots'][3]['frame_prompt']
        before = dict(plan['shots'][3])
        plan['shots'][3]['frame_prompt'] = words + ', the maker logo stamped on the tank'
        save(vis / 'shot-plan.json', plan)
        res = self.check()
        self.assertFalse(any('brand_lettering' in x for x in res['issues']), res['issues'])
        self.assertTrue(any(w.startswith('shot S4 asks the image model for logo and names no real thing it shows')
                            for w in res['warnings']), res['warnings'])
        plan['shots'][3].update(shows_real=['R01'], refs=[str(ref)])
        save(vis / 'shot-plan.json', plan)
        self.assertFalse(any('asks the image model for' in w for w in self.check()['warnings']))
        plan['shots'][3] = before
        plan['shots'][3]['frame_prompt'] = words + ', beside a Halden field stove'
        save(vis / 'shot-plan.json', plan)
        res = self.check()
        self.assertTrue(any('names Halden field stove in its prompt' in w for w in res['warnings']), res['warnings'])
        # a reference drawing changed since it was compared is compared again
        ref.write_bytes(b'the stove, redrawn')
        self.assertIn('real_thing_R01_needs_a_new_comparison:its_reference_drawing_changed_since_the_last_one',
                      self.check(2)['issues'])

    def test_a_real_thing_painted_from_precise_words_asks_for_no_drawing_and_is_still_named_by_its_shots(self):
        # The owner, 2026-12-08: how a real thing is shown is the director's judgement, thing by thing. Precise words
        # are one way: no reference drawing is asked for, and its pictures are still named (so each is set beside it).
        self.write_plan()
        self.shots_for_plan()
        vis = self.run / '60-visuals/video-01'
        rt = self.run / '30-research/video-01/real-things.json'
        self.assertIn('precise_prompt', self.load_core().REAL_SHOWN_AS)
        save(rt, {'things': [{'id': 'R01', 'name': 'Halden field stove', 'kind': 'product',
                              'recognised_by': 'a squat brass tank on three folding legs with a round burner ring on top',
                              'sources': ['https://example.org/the-makers-own-page'], 'shown_as': 'precise_prompt',
                              'prompt_words': 'a squat brass tank on three folding legs, a round burner ring on top, '
                                              'a small filler cap on its shoulder'}]})
        iss = self.check(2)['issues']
        self.assertEqual([x for x in iss if x.startswith('real_thing_')],
                         ['real_thing_R01_has_no_shot_that_shows_it:name_it_in_the_shots_that_show_it(shows_real),'
                          'or_record_it_as_described_only_or_not_shown'])
        plan = self.plan()
        plan['shots'][1]['shows_real'] = ['R01']
        save(vis / 'shot-plan.json', plan)
        res = self.check()
        self.assertTrue(res['ready'], res['issues'])
        self.assertEqual(res['real_things']['shown_in'], {'R01': ['S2']})

    def test_a_picture_of_a_real_thing_is_looked_at_beside_the_real_thing(self):
        vd, d, core, shots, stills = self.moving_shot_run()
        vis = self.run / '60-visuals/video-01'
        save(self.run / '30-research/video-01/real-things.json', {'things': [{
            'id': 'R01', 'name': 'Halden ridge road', 'kind': 'place',
            'recognised_by': 'a single-track road cut into the north face with stone markers every hundred metres',
            'sources': ['https://example.org/the-road'], 'shown_as': 'described_only'}]})
        plan = json.loads((vis / 'shot-plan.json').read_text(encoding='utf-8'))
        plan['shots'][0]['shows_real'] = ['R01']
        save(vis / 'shot-plan.json', plan)
        # the look says whether the real thing is shown accurately, in words
        said = self.look_at_pictures([stills / 'S1.png'], expected=2)
        self.assertTrue(any(x.startswith('look_1_must_say_whether_the_real_thing_is_shown_accurately') for x in said['details']),
                        said)
        # an inaccurate one is an issue: remade or drawn, never accepted because the model produced it
        wrong = {'matches': False, 'note': 'the road is drawn two lanes wide and has no stone markers'}
        said = self.look_at_pictures([stills / 'S1.png'], expected=2, accuracy=wrong)
        self.assertTrue(any(x.startswith('look_1_an_inaccurate_real_thing_is_an_issue') for x in said['details']), said)
        self.look_at_pictures([stills / 'S1.png'], result='issue', category='inaccurate_real_thing', accuracy=wrong)
        right = {'matches': True, 'note': 'one track, the markers and the north face are as the notes describe'}
        self.look_at_pictures([stills / 'S1.png'], accuracy=right)
        look = next(iter(json.loads((vis / 'content-looks.json').read_text(encoding='utf-8'))['looks'].values()))
        self.assertEqual((look['accuracy'], look['real_things']), (right, ['R01']))
        # a picture of no real thing is asked nothing more
        self.look_at_pictures([stills / 'S2.png'])


if __name__ == '__main__':
    unittest.main()
