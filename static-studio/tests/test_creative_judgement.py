"""Judgement where the director decides, guarantees where the tools stand (the owner's briefs of 2026-12-08).

A finished film passed every check as one film and was two. Its subject reached the niche's size only because two
separate events were counted as one; its scouts were asked for a composite; its title and picture promised one event;
its final reader never saw either. What changed for it is text the director meets at the decision, and questions the
readers the process already has are now asked. These tests hold the technical side of that and nothing else: the
checks that only counted the director's reasoning are gone, the size check stands exactly as it was, the readers'
briefs are text files loaded under their old names, and the briefs carry the slots and keys the new questions use.

No test here pins the wording of a brief: what a reader is asked is edited as text.

Made-up runs in temp folders; nothing is generated, bought or downloaded."""
from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_static_core as base                                    # noqa: E402
from test_static_core import save                                  # noqa: E402
from test_audit_impl import fixture_only                           # noqa: E402

TEMPLATES = Path(__file__).resolve().parent.parent / 'reference' / 'templates'


def approach_issues(issues):
    return [x for x in issues if x.startswith(('approach', 'chosen_approach', 'direction_needs_its_approaches',
                                               'direction_needs_at_least'))]


@fixture_only
class TheSizeStandsTests(base.StaticStudioTests):
    """The niche's length is the goal and it is met at the subject: a subject that does not reach the locked length is
    still refused, whichever side it misses on, and only the user settles it."""

    def test_a_subject_smaller_than_the_locked_length_is_still_refused(self):
        vd = self.write_plan(lock=False)                 # Standard: ten minutes
        doc = self.direction_doc()
        doc['subject']['candidates'][0]['runtime']['natural_minutes'] = [5, 7]
        save(vd / 'direction.json', doc)
        c = self.load_core()
        need = ('subject_natural_size_5-7_min_is_not_the_locked_10_min:choose_another_candidate_or_angle_or_record_'
                'the_users_decision_in_runtime_decision:never_pad_never_squeeze')
        self.assertIn(need, c.direction_facts(self.run, 1)['issues'])
        doc['subject']['runtime_decision'] = {'decided_by': 'director', 'user_words': 'fine',
                                              'decision': 'a second case is added to reach ten minutes'}
        save(vd / 'direction.json', doc)
        self.assertIn(need, c.direction_facts(self.run, 1)['issues'])          # never the director's to wave through

    def test_material_judged_short_is_still_refused(self):
        vd = self.write_plan(lock=False)
        doc = self.direction_doc()
        doc['subject']['candidates'][0]['runtime']['verdict'] = 'short'
        save(vd / 'direction.json', doc)
        issues = self.load_core().direction_facts(self.run, 1)['issues']
        self.assertTrue([x for x in issues if x.startswith('subject_material_judged_short_for_the_locked_length:')], issues)


@fixture_only
class ApproachesAreReasoningTests(base.StaticStudioTests):
    """How many ways of telling it were weighed, on what they differ and which came second is the director's reasoning.
    What the tools still need is the approach the film is told by, among those written down, with its reason."""

    def facts(self, doc):
        save(self.run / '40-plans/video-01/direction.json', doc)
        return self.load_core().direction_facts(self.run, 1)['issues']

    def one_way(self):
        doc = self.direction_doc()
        a = dict(doc['approaches'][0])
        a.pop('changes', None)
        doc['approaches'] = [a]
        doc['chosen_approach'] = {'id': a['id'], 'why': doc['chosen_approach']['why']}
        return doc

    def test_one_approach_that_is_plainly_right_locks(self):
        self.write_plan(lock=False)
        self.assertEqual(approach_issues(self.facts(self.direction_doc())), [])      # the fuller record still passes
        self.assertEqual(approach_issues(self.facts(self.one_way())), [])            # no count, axes, runner-up or note

    def test_the_chosen_approach_and_its_reason_are_still_needed(self):
        self.write_plan(lock=False)
        doc = self.one_way()
        doc['chosen_approach']['why'] = ''
        self.assertEqual(approach_issues(self.facts(doc)), ['chosen_approach_missing_why'])
        doc = self.one_way()
        doc['chosen_approach']['id'] = 'A9'
        self.assertEqual(approach_issues(self.facts(doc)), ['chosen_approach_must_be_a_listed_approach'])
        doc = self.one_way()
        doc['approaches'][0]['pitch'] = ''
        self.assertEqual(approach_issues(self.facts(doc)), [f'approach_{doc["approaches"][0]["id"]}_missing_pitch'])
        doc = self.one_way()
        doc['approaches'] = []
        self.assertIn('direction_needs_its_approaches_with_distinct_ids', self.facts(doc))


class ReaderBriefsAreTextTests(unittest.TestCase):
    """The five readers' briefs are plain text beside the other briefs, loaded under the names the code always used."""

    FILES = {'SCRIPT_BRIEF': 'reader-script-brief.md', 'TREATMENT_BRIEF': 'reader-treatment-brief.md',
             'FINAL_BRIEF': 'reader-final-brief.md', 'FINAL_MOTION': 'reader-final-motion.md',
             'OPENING_BRIEF': 'reader-opening-brief.md'}

    @classmethod
    def setUpClass(cls):
        cls.core = base.StaticStudioTests.load_core(cls)

    def test_each_brief_is_the_text_of_its_file(self):
        for name, fn in self.FILES.items():
            text = getattr(self.core, name)
            self.assertEqual(text, (TEMPLATES / fn).read_text(encoding='utf-8'), fn)
            self.assertGreater(len(text), 800, fn)

    def test_a_filled_brief_leaves_no_slot_open_and_keeps_its_answer_form(self):
        c = self.core
        fills = {'SCRIPT_BRIEF': dict(TITLE='T', MINUTES=10, OUT='o.json', EX_RANGE='L001-L002', EX_LINE='L001',
                                      VIEWER='', KIND=''),
                 'TREATMENT_BRIEF': dict(K=2, PREMISE='P', LENGTH='About 10 minutes.', FOR_LONG='for 10 minutes',
                                         SIZE_Q='', SIZE_JSON='', HOUSE_RULES='H', OUT='o.json', VIEWER=''),
                 'FINAL_BRIEF': dict(TITLE='T', PACKAGE='- its title: "T"', HOUSE_RULES='H', OUT='o.json', VIEWER='')}
        for name, kw in fills.items():
            text = c._fill(getattr(c, name), **kw)
            self.assertEqual(re.findall(r'\{[A-Z_]+\}', text), [], name)             # every slot was filled
            self.assertNotIn('{{', text, name)
            self.assertIn('"findings": [{"id": "F1"', text, name)                    # the answer is still JSON to fill

    def test_the_readers_are_asked_about_the_whole_video_and_its_package(self):
        c = self.core
        # the final reader meets the package before any sheet and answers for it at the end
        final = c.FINAL_BRIEF
        self.assertLess(final.index('{PACKAGE}'), final.index('Judge it as it comes to you'))
        for key in ('"expected_from_package"', '"package_kept"', '"high_point_at"', '"one_video"'):
            self.assertIn(key, final)
        self.assertIn('another video starting', final)
        self.assertIn('another video starting', c.TREATMENT_BRIEF)
        # the script reader knows the writer's own material belongs, and where research is only read out
        self.assertIn('summary of research', c.SCRIPT_BRIEF)
        self.assertNotIn('1_10', final + c.SCRIPT_BRIEF + c.TREATMENT_BRIEF)         # still no score anywhere


class BriefsCarryTheNewQuestionsTests(unittest.TestCase):
    """The slots and keys the director's briefs use for the niche's experience, the size and the premise."""

    def text(self, name):
        return (TEMPLATES / name).read_text(encoding='utf-8')

    def test_a_scout_is_given_the_niches_experience_and_says_what_a_lead_joins(self):
        scout = self.text('subject-scout-brief.md')
        for want in ('{{EXPERIENCE}}', '"as_this_kind_of_video"', '"how_long_it_runs"', '"joins"'):
            self.assertIn(want, scout)
        self.assertLess(scout.index('{{EXPERIENCE}}'), scout.index('## Your lens'))   # before the scout starts looking

    def test_a_hunter_says_whether_the_record_carries_the_promise(self):
        hunter = self.text('research-hunter-brief.md')
        for want in ('"promise_check"', '"not_carried"', '"would_need"', '"better_film"', 'working guess'):
            self.assertIn(want, hunter)

    def test_a_paper_cut_reader_and_a_treatment_writer_are_asked_whether_it_is_one_video(self):
        self.assertIn('"one_video"', self.text('paper-cut-brief.md'))
        writer = self.text('treatment-writer-brief.md')
        self.assertIn('**One video.**', writer)
        self.assertIn('not what you read out', writer)

    def test_nothing_in_the_briefs_names_one_niche_or_sets_a_number_of_stories(self):
        # written for every niche: no ship, no survival clock, no count of events or stories anywhere in the new text
        for fn in ('subject-scout-brief.md', 'research-hunter-brief.md', 'paper-cut-brief.md',
                   'treatment-writer-brief.md', 'reader-final-brief.md', 'reader-treatment-brief.md',
                   'reader-script-brief.md'):
            low = self.text(fn).lower()
            for never in ('cruise', 'survival', 'exactly one', 'only one story', 'one event only'):
                self.assertNotIn(never, low, (fn, never))


class EveryCompositionIsOpenTests(unittest.TestCase):
    """The owner, 2026-12-08: a film may be all takes, all stills or any mix, its opening included. Nothing the agents
    read settles an instrument in advance, for any niche."""

    STUDIO = TEMPLATES.parent.parent
    BRIEFS = ('treatment-writer-brief.md', 'reader-final-motion.md', 'reader-script-brief.md', 'reader-opening-brief.md',
              'reader-final-brief.md', 'reader-treatment-brief.md', 'paper-cut-brief.md', 'subject-scout-brief.md',
              'research-hunter-brief.md')

    def read(self, path):
        return ' '.join(path.read_text(encoding='utf-8').split())

    def everything(self):
        files = [TEMPLATES / n for n in self.BRIEFS] + sorted((self.STUDIO / 'reference').glob('*.md'))
        return files + [self.STUDIO / 'README.md', self.STUDIO.parent / 'commands' / 'create-video.md']

    def test_no_text_settles_the_opening_or_ranks_an_instrument(self):
        for f in self.everything():
            low = self.read(f).lower()
            for never in ('opens moving', '10 to 15 seconds', 'first ten seconds', 'image-heavy', 'image-led',
                          'stills stay the foundation', 'stills are the foundation', 'stays the foundation',
                          'opening_does_not_move', 'never frozen into a still', 'second medium'):
                self.assertNotIn(never, low, (f.name, never))
        for n in self.BRIEFS:                               # what a reader is told the video is holds for any mix
            self.assertNotIn('illustrated stills', self.read(TEMPLATES / n).lower(), n)

    def test_the_principle_stands_where_the_pictures_are_decided(self):
        for f in (self.STUDIO / 'reference' / '04-visual-direction.md', self.STUDIO / 'reference' / '00-craft-core.md',
                  TEMPLATES / 'treatment-writer-brief.md', self.STUDIO.parent / 'commands' / 'create-video.md'):
            self.assertIn('very composition is open', self.read(f), f.name)
        picture_manual = (self.STUDIO / 'reference' / '04-visual-direction.md').read_text(encoding='utf-8')
        self.assertIn('### How the film opens', picture_manual)
        self.assertIn('all shots that move, all held stills, or any mix', self.read(self.STUDIO / 'reference' / '04-visual-direction.md'))
        # what a take needs on this PC is said as a fact of the tools, never as a rank among the instruments
        self.assertIn('It is a fact of the tools, not a rank among the instruments', self.read(self.STUDIO / 'reference' / '04-visual-direction.md'))

    def test_the_drawing_system_is_still_spoken_of_as_it_was(self):
        # the drawing family, its five ways and the carried-through rule stand word for word
        m = self.read(self.STUDIO / 'reference' / '04-visual-direction.md')
        for kept in ('The drawing is a family of its own, with the same standing as the still and the take',
                     'Carried through, or changed on purpose', 'What the treatment promised to draw is drawn',
                     '## Drawn and animated explanations (encouraged, not an exception)',
                     "## Static plus subtle motion (the still's own instruments)"):
            self.assertIn(kept, m, kept)


class LivingBeingsAreProperlyFormedTests(unittest.TestCase):
    """The owner, 2026-12-09: a person, an animal or any other creature is right in itself in every picture and in
    every style. It is a matter of words at the decisions and of looking; these tests only keep the words in place."""

    STUDIO = TEMPLATES.parent.parent

    def read(self, path):
        return ' '.join(path.read_text(encoding='utf-8').split())

    def test_the_rule_stands_where_a_being_is_planned_made_and_looked_at(self):
        ref = self.STUDIO / 'reference'
        manual = self.read(ref / '04-visual-direction.md')
        head = '## Living beings, properly formed (a person, an animal, a bird, a fish, an insect, any creature)'
        self.assertIn(head, manual)
        section = manual[manual.index(head):manual.index('## A shot that moves')]
        for form in ('still', 'take', 'drawing', 'cartoon', 'diagram'):          # every form the film can show one in
            self.assertIn(form, section, form)
        for part in ('face', 'eyes', 'beak', 'jaw', 'proportions', 'hands', 'paws', 'wings', 'posture', 'age'):
            self.assertIn(part, section, part)
        for f in (ref / '04-visual-direction.md', ref / '06-quality-controls.md',
                  self.STUDIO.parent / 'commands' / 'create-video.md'):
            text = self.read(f)
            self.assertIn('may simplify a being', text, f.name)                  # stylised is allowed, deformed is not
            self.assertIn('malformed_being', text, f.name)
        self.assertIn('malformed_being', self.read(ref / '07-schemas-and-examples.md'))
        self.assertIn('wrongly formed', self.read(TEMPLATES / 'picture-read-brief.md'))
        self.assertIn('properly formed', self.read(TEMPLATES / 'reader-final-brief.md'))

    def test_a_look_can_say_it(self):
        if str(self.STUDIO / 'scripts') not in sys.path:
            sys.path.insert(0, str(self.STUDIO / 'scripts'))
        import static_core
        for category in ('malformed_being', 'wrong_lettering', 'physically_wrong', 'inaccurate_real_thing'):
            self.assertIn(category, static_core.LOOK_CATEGORIES)


class ShownAccuratelyTests(unittest.TestCase):
    """The owner, 2026-12-09: whatever a scene rests on (a particular person, creature, product, building, place,
    machine, document, word or number) is shown as that one. Direct generation by the real name and the researched
    description gets the first serious try, lettering is asked for exactly, and what the image model will not hold is
    drawn. It is a matter of research, words and looking; these tests keep one coherent set of words in place."""

    STUDIO = TEMPLATES.parent.parent
    COMMAND = STUDIO.parent / 'commands' / 'create-video.md'

    def read(self, path):
        return ' '.join(path.read_text(encoding='utf-8').split())

    def everything(self):
        ref = self.STUDIO / 'reference'
        return sorted(ref.glob('*.md')) + sorted(TEMPLATES.glob('*.md')) + [self.COMMAND, self.STUDIO / 'README.md']

    def test_one_standard_stands_where_the_decisions_are_made(self):
        ref = self.STUDIO / 'reference'
        manual = self.read(ref / '04-visual-direction.md')
        heads = ['## Shown accurately (whatever the story needs to be itself)', '## Real things shown truly (',
                 '## Lettering and numbers that carry meaning',
                 '## Living beings, properly formed (a person, an animal, a bird, a fish, an insect, any creature)',
                 '## A shot that moves']
        places = [manual.index(h) for h in heads]                    # all there, in this order
        self.assertEqual(places, sorted(places))
        for words in ('Give direct generation a serious try', 'by its real name', 'in quotation marks',
                      'Accurate after the motion too', 'the method changes', '11-what-the-makers-hold.md',
                      'No logo file, product photo or screenshot is downloaded', 'reconstruction'):
            self.assertIn(words, manual, words)
        record = ref / '11-what-the-makers-hold.md'
        self.assertTrue(record.is_file())
        command = self.read(self.COMMAND)
        for words in ('11-what-the-makers-hold.md', 'Shown accurately', 'real name', 'wrong_lettering',
                      'physically_wrong', 'malformed_being'):
            self.assertIn(words, command, words)
        quality = self.read(ref / '06-quality-controls.md')
        for words in ('wrong_lettering', 'physically_wrong', 'inaccurate_real_thing', 'Shown accurately'):
            self.assertIn(words, quality, words)
        self.assertIn('Lettering or a number that reads wrongly', self.read(TEMPLATES / 'picture-read-brief.md'))
        self.assertIn('does it read rightly', self.read(TEMPLATES / 'reader-final-brief.md'))

    def test_the_older_prohibitions_are_gone_everywhere(self):
        # what the standard replaced: a future production must not inherit both
        gone = ('never asked for a logo', 'never asks for a logo', "never left to the image model's invention",
                'never asked for a chart, arrow, number or word', 'named person is not animated',
                'never its lettering', 'is never given an act, a look or an expression by a take',
                'no prompt asks the image model for a logo')
        for f in self.everything():
            text = self.read(f).lower()
            for words in gone:
                self.assertNotIn(words.lower(), text, (f.name, words))

    def test_a_prompt_may_ask_for_a_mark_and_the_check_only_warns(self):
        if str(self.STUDIO / 'scripts') not in sys.path:
            sys.path.insert(0, str(self.STUDIO / 'scripts'))
        import inspect
        import static_core
        body = inspect.getsource(static_core.real_things_facts)
        self.assertNotIn('asks_the_image_model_for_brand_lettering', body)
        self.assertIn('asks the image model for', body)


if __name__ == '__main__':
    unittest.main()
