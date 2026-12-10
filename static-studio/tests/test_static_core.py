"""Smoke tests for the isolated static-only command. No paid API calls."""
from __future__ import annotations
import argparse
import hashlib
import re
import json
import importlib.util
import io
import os
from unittest import mock
from pathlib import Path
import subprocess
import sys
import shutil
import tempfile
import time
import unittest

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT/'scripts'/'static_core.py'


def cli(*args, expected=0):
    result = subprocess.run([sys.executable, str(TOOL), *map(str, args)],      # the tool always writes UTF-8
                            capture_output=True, text=True, encoding='utf-8', errors='replace', check=False)
    try:
        output = json.loads(result.stdout)
    except ValueError:
        raise AssertionError(f'CLI not JSON: {result.stdout}\n{result.stderr}')
    if expected is not None:
        assert result.returncode == expected, f'Expected {expected} got {result.returncode}: {output}'
    return output


def save(path, d):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(d), encoding='utf-8')


# What every planned pause has to say besides its length (03): what it is for, what is seen, what is heard.
TAG_EXCEPTION = {'reason': 'a test fixture of plain repeated sentences: no moment in it calls for a delivery or pause cue',
                 'approved_by_user': 'test fixture approval'}
HELD = {'pause_purpose': 'the viewer looks at the map for a while',
        'pause_picture': 'the map of the valley with the new road drawn in',
        'pause_sound': 'the low pulse of the bed goes on',
        'pause_landing': 'the line lands flat and final on its last word',
        'pause_resume': 'the next line starts again with a fresh lift'}


class StaticStudioTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.home = Path(self.tmp.name)
        refs = self.home/'references'
        refs.mkdir()
        for idx in range(3):
            p = refs/f'video_{idx+1}.mp4'
            subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-y','-f','lavfi',
                            '-i',f'color=c={"red" if idx==0 else "blue" if idx==1 else "green"}:s=64x36:r=5',
                            '-t','2.6','-pix_fmt','yuv420p',str(p)],check=True)
        self.run = Path(cli('init','--references',refs,'--workspace',self.home/'runs','--slug','test')['run'])
        # The stills, timelines and exports these tests draw are 1920x1080, so their run is made at that size (a film's
        # size is its run's own: film-size). What a new run and a clone start at has its own test.
        st = json.loads((self.run/'state.json').read_text(encoding='utf-8'))
        st['format'].update(width=1920, height=1080)
        save(self.run/'state.json', st)
        self.assertTrue(cli('scan','--run',self.run)['ok'])
        invp = self.run/'00-inventory/references.json'
        inv = json.loads(invp.read_text())
        for i,row in enumerate(inv['items']):
            row['duration_s']=[540.,660.,60.][i]
        save(invp,inv)
        for i in range(1,4):
            card={'reference_id':f'V{i:03}', 'niches':['military history'] if i<=2 else ['how-to'],
                  'story_form':'historical narrative' if i<=2 else 'tutorial',
                  'viewer_experience':[{'start_s':0, 'end_s':50,'question':'why','evidence':'[O] source'}],
                  'moments_that_matter':[{'at':'00:10-00:30','observed':'the narrator names the cost before the decision',
                                          'interpretation':'the stakes come before the turn, so the turn lands'}]}
            save(self.run/f'20-analysis/cards/V{i:03}.json',card)
        src=self.run/'30-research/video-01'; src.mkdir(parents=True,exist_ok=True)
        (src/'sources.md').write_text('### S1. A primary record of the order\n- Access: read in full\n'
                                      '### S2. A later study of the campaign\n- Access: read: the chapter on supply\n',
                                      encoding='utf-8')
        save(src/'claims.json',{'claims':[
            {'id':'C01','claim':'The order moved the depots two weeks before the march.','sources':['S1'],
             'confidence':'confirmed','line_refs':['L041']},
            {'id':'C02','claim':'The survey sheet put the valley a mile too far north.','sources':['S2'],
             'confidence':'likely','line_refs':[]}]})
        # the references' public standing, as a director reads it in the browser (planning rules 8)
        save(self.run/'20-analysis/audience/public-figures.json',{'label':'M','read_at':'2026-12-05',
            'source':'each watch page and each channel\'s own list of videos, read in the browser',
            'references':[{'ref':f'V{i:03}','views':v,'age':a,'channel':f'Channel {i}','channel_usual':u,
                           'usual_from':'its 12 latest uploads'} for i,(v,a,u) in
                          enumerate((('1.1M','3mo ago','170K'),('640K','1y ago','90K'),('48K','2w ago','50K')),1)]})

    def test_prepare_index_and_images_dry_run(self):
        self.assertTrue(cli('prepare','--run',self.run,'--ids','V001','--skip-whisper','--reason','the test references carry no narration worth transcribing')['ok'])
        index=self.run/'10-media/V001/frame-index.json'
        self.assertTrue(index.is_file())
        data=json.loads(index.read_text())
        self.assertEqual(data['mode'],'source_pts')
        self.assertGreaterEqual(len(data['frames']),2)
        self.assertEqual(data['frames'][0]['approx_s'],0.0)
        # two frames a second, each the first real frame of its half second, with its own time: a 5 fps clip has
        # frames every 0.2 s, so the samples are at 0, 0.6, 1.0, 1.6, 2.0 s (never the nominal 0.5, 1.5)
        self.assertEqual((data['fps'],data['interval_s'],data['sampler']),(2.0,0.5,'pts-v1'))
        self.assertEqual([f['t_s'] for f in data['frames']],[0.0,0.6,1.0,1.6,2.0])
        self.assertEqual([f['slot_s'] for f in data['frames']],[0.0,0.5,1.0,1.5,2.0])
        self.assertTrue((self.run/'10-media/V001/sampled-frames'/data['frames'][0]['file']).exists())
        job=self.home/'image-job.json'
        save(job,{'model':'gpt-image-2.5-flare','size':'1536x864','quality':'high',
                  'images':[{'id':'S1','prompt':'A carefully specified natural-lit tableau with historical uniforms and a precise map of terrain, no text','file':'S1.png'}]})
        result=subprocess.run([sys.executable,str(ROOT/'scripts/openai_images_worker.py'),
                               '--job',str(job)],capture_output=True,text=True)
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(json.loads(result.stdout)['mode'],'dry_run_no_charges')
        self.assertFalse((job.parent/'generated').exists())

    def test_subscription_character_preflight(self):
        spec=importlib.util.spec_from_file_location('static_studio_core', TOOL)
        mod=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        response={'character_count':900, 'character_limit':1000, 'status':'active'}
        with mock.patch.object(mod.urllib.request,'urlopen',return_value=io.BytesIO(json.dumps(response).encode())):
            self.assertEqual(mod.preflight_elevenlabs_balance('test-not-a-real-key',40)['available_character_allowance'],100)
        with mock.patch.object(mod.urllib.request,'urlopen',return_value=io.BytesIO(json.dumps(response).encode())):
            with self.assertRaises(SystemExit):
                mod.preflight_elevenlabs_balance('test-not-a-real-key',100)

    def test_niche_pace_range(self):
        """The owner's rule (2026-12-06): a narrator speaks inside the pace range of the niche's core references."""
        spec=importlib.util.spec_from_file_location('static_studio_core_pace', TOOL)
        mod=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        rd=self.home/'pace-run'
        self.assertIsNone(mod.niche_pace_range(rd))               # no niche lock: nothing to be inside of
        save(rd/'20-analysis/niche-lock.json',{'members':[
            {'ref':'V004','role':'core'},{'ref':'V005','role':'core'},{'ref':'V016','role':'overlap'}]})
        wpm={'V004':170.0,'V005':173.0,'V016':120.0}
        with mock.patch.object(mod,'ref_pace_stats',side_effect=lambda r,v:{'active_wpm':wpm[v]}):
            lo,hi,per=mod.niche_pace_range(rd)
        self.assertEqual((lo,hi),(170.0,173.0))                    # the overlap member does not widen the range
        self.assertEqual(per,{'V004':170.0,'V005':173.0})
        tol=mod.PACE_RANGE_TOLERANCE_WPM
        self.assertTrue(lo-tol<=170<=hi+tol)                        # a narrator at 170 is inside
        self.assertFalse(lo-tol<=192<=hi+tol)                       # one at 192 is not
        self.assertFalse(lo-tol<=150<=hi+tol)                       # and neither is the 150 once assumed

    def test_voice_outside_niche_range(self):
        """A measured voice outside the niche range is named; the user's words in the length lock or a craft choice accept it."""
        spec=importlib.util.spec_from_file_location('static_studio_core_voice', TOOL)
        mod=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        rd=self.home/'voice-range-run'
        save(rd/'20-analysis/niche-lock.json',{'members':[{'ref':'V004','role':'core'},{'ref':'V005','role':'core'}]})
        wpm={'V004':170.0,'V005':173.0}
        with mock.patch.object(mod,'ref_pace_stats',side_effect=lambda r,v:{'active_wpm':wpm[v]}):
            with mock.patch.object(mod,'voice_measurement',return_value={'wpm':166.0}):
                out=mod.voice_outside_niche_range(rd,1)
                self.assertEqual(out['niche_range_wpm'],[170.0,173.0])
                self.assertEqual(mod.pace_exception(rd,1),'')
                save(rd/'40-plans/video-01/length-lock.json',{'approved_by_user':'continue with the finished version'})
                self.assertTrue(mod.pace_exception(rd,1))
            with mock.patch.object(mod,'voice_measurement',return_value={'wpm':171.0}):
                self.assertIsNone(mod.voice_outside_niche_range(rd,1))

    def test_niche_grouping_and_longform_lock(self):
        self.legacy_run()                       # the label-matched niche of a run made before niche discovery
        groups=cli('cohorts','--run',self.run)['groups']
        self.assertEqual(len(groups),2)
        self.assertEqual(next(x for x in groups if x['niche']=='military history')['median_s'],600)
        r=cli('length','--run',self.run,'--video',1,'--mode','standard','--niche','military history',
              '--story-form','historical narrative','--refs','V001,V002','--pace-wpm',145,'--pace-why','the test narrator reads at this pace')
        self.assertEqual(r['locked_target_s'],600)
        self.assertEqual(r['pace_wpm_source'],'explicit')
        cli('length','--run',self.run,'--video',1,'--mode','own','--niche','military history',
            '--story-form','historical narrative','--minutes',12,'--pace-wpm',145,'--pace-why','the test narrator reads at this pace',expected=2)
        cli('length','--run',self.run,'--video',2,'--mode','own','--niche','how-to',
            '--story-form','tutorial','--minutes',12,'--pace-wpm',145,'--pace-why','the test narrator reads at this pace',expected=2)

    # ---- the creative process, run through the real CLI the way an agent would (no media is generated)
    def measure_refs(self):
        cli('prepare','--run',self.run,'--ids','V001,V002','--skip-whisper','--reason','the test references carry no narration worth transcribing')
        out=cli('av-profile','--run',self.run,'--refs','V001,V002','--no-sheets')
        self.assertTrue((self.run/'20-analysis/av/V001.json').is_file())
        for v in ('V001','V002'):
            self.content_review(v,[])
        return out

    def content_review(self, ref, segments, expected=0, **extra):
        doc={'looked_at':'every sampled frame and the whole soundtrack, start to end','segments':segments,
             'usable':'the pacing, the holds and the map transitions',**extra}
        rp=self.home/f'review-{ref}.json'; save(rp,doc)
        cli('content-review','--run',self.run,'--ref',ref,'--shot-sheets')      # every shot seen once
        return cli('content-review','--run',self.run,'--ref',ref,'--file',rp,expected=expected)

    def lock_niche(self, name='military history', core=('V001', 'V002'), outliers=('V003',)):
        """The niche discovery an agent does (01): the evidence, a map written from it, its check, the user's pick."""
        cli('niche-evidence', '--run', self.run, expected=None)       # 2 while measurements or reviews are missing
        save(self.run/'20-analysis/niche-map.json', {
            'niches': [{'id': 'N1', 'name': name,
                        'identity': f'videos about {name}: what happened, why it mattered and what it cost',
                        'boundary': 'stops being this niche when the subject is no longer about this kind of past',
                        'viewer_reward': 'a hard choice understood from the inside, and its cost felt by the viewer',
                        'members': [{'ref': r, 'role': 'core', 'why': 'its card names this subject as what it is about'}
                                    for r in core],
                        'formats': [{'form': 'historical narrative', 'refs': list(core)}],
                        'comparable_cohorts': [{'id': 'n1-narratives', 'refs': list(core),
                                                'why_comparable': 'both historical narratives of one runtime family'}],
                        'evidence': [{'ref': core[0], 'at': '00:10',
                                      'observed': 'the narrator names the cost before the decision'}]}],
            'outliers': [{'ref': r, 'why': 'a tutorial whose audience no other reference shares'} for r in outliers]})
        cli('niche-check', '--run', self.run)
        return cli('niche-lock', '--run', self.run, '--niche', 'N1', '--user-words', f'the {name} one')

    def legacy_run(self):
        """A run made before niche discovery: no niche_discovery in its state, its niche matched from the cards."""
        sp = self.run/'state.json'; st = json.loads(sp.read_text(encoding='utf-8'))
        st.pop('niche_discovery', None); save(sp, st)

    def add_ref(self, vid, path, duration, audio, fps=30):
        invp=self.run/'00-inventory/references.json'; inv=json.loads(invp.read_text())
        inv['items'].append({'id':vid,'relative_path':Path(path).name,'kind':'video','source_path':str(path),
                             'fingerprint':vid+'-test','duration_s':duration,'has_video':True,'has_audio':audio,'fps':fps})
        save(invp,inv)

    @staticmethod
    def colour(path):
        from PIL import Image
        r,g,b=Image.open(path).convert('RGB').getpixel((32,18))
        return ('red' if r>150 and g<100 and b<100 else 'blue' if b>150 and r<100 and g<100 else
                'green' if g>90 and r<100 and b<100 else 'white' if min(r,g,b)>200 else '?')

    @staticmethod
    def direction_doc():
        def say(*parts):   # a sentence with enough words to count as written
            return ' '.join(parts)+' because the story itself asks for it here.'
        vocab={'T1':'wry curious amused quick bright friend jokes noticing oddly specific detail laughing',
               'T2':'hushed intimate patient quiet witness close breath dusk candle whisper still lingering'}
        def sample(tid, m):   # each treatment in its own words, as real treatments differ
            w=vocab[tid].split()
            return ' '.join(f'{m} {w[i%12]} {w[(i+3)%12]} {w[(i+5)%12]} moment {i} {w[(i+7)%12]}.' for i in range(9))
        treatments=[]
        for tid,tone in (('T1','wry curious friend'),('T2','hushed intimate witness')):
            treatments.append({'id':tid,'name':tone,
                **{k:say(tone,k.replace('_',' '),'for this video') for k in
                   ('narrator','writing_voice','structure_and_pace','visual_language','sound',
                    'audiovisual_relationship','emotional_course','evidence_used','departures','risks')},
                'samples':{m:{'narration':sample(tid,m),
                              'picture':f'{tid} picture for the {m}: a wide frame with one figure and the road ahead.'}
                           for m in ('opening','quiet_middle','turning_point')},
                'carries_values':[{'value':'R1','how':f'the {tone} narrator lets the battle show what the order made possible'}],
                # how the whole video unfolds (planning rules 3): what the viewer gets in each movement, roughly how long
                'movements':[{'what':f'the {tone} narrator sets up the army and what it needs to move','minutes':3},
                             {'what':'the order that moved the depots, told as the viewer first meets it','minutes':4,
                              'promise':True},
                             {'what':'what the order made possible in the battle, and what it cost','minutes':3}]})
        def cand(cid, subject, claim, what, why, reward, material, step):
            return {'id':cid,'subject':subject,'value_form':'a consequential decision','factual':True,
                    'what_happens':say(what),'why_it_matters':say(why),'reward':say(reward),
                    'strongest_material':[{'id':'M1','what':material,'certainty':'established','claims':[claim]}],
                    'runtime':{'progression':[{'adds':step,'material':['M1']}],'verdict':'sustains',
                               'natural_minutes':[8,12],      # the story's own size (planning rules 6)
                               'why':say('each discovery opens the next, and the consequence fills the end')},
                    'feasibility':say('maps and period artifacts can show every step'),
                    'payoff':{'shape':'builds_to','rests_on':['M1'],'why_substantial':say('the viewer sees a quiet order decide a loud outcome'),
                              'needs_first':'what the army needed in order to move',
                              'worth_the_buildup':say('each step of the build-up is a discovery of its own')},
                    # who wants it (planning rules 8): each finalist weighed as a video, on real evidence that was read
                    'promise':{'working_title':f'The Story of {subject.title()}',
                               'thumbnail_idea':f'one picture of {material}, with an army waiting',
                               'viewer_expects':say('to see',what)},
                    'appetite':{'standing':'indirect',
                                'looked':[{'where':'YouTube search, in the browser','for':f'{subject} explained','reached':True}],
                                'evidence':[{'id':'Y1','what':f'a video about {material}','by':'a small history channel',
                                             'relation':'neighbour','views':'410K','age':'4mo ago','channel_usual':'60K',
                                             'read':'listing','read_on':'2026-12-05','points':'for',
                                             'shows':f'this audience chose {subject} when it was offered plainly'}],
                                'reading':say('viewers of this niche chose a video where',what),
                                'why_pass':say('at a glance',why,'can read as homework')}}
        subject={'scope':{'kind':'niche','user_words':'military history','niche':'military history',
                          'understood_as':'wars, campaigns and the decisions and logistics that shaped them',
                          'boundary':'a story whose subject is not a war or a campaign, only told with its techniques'},
                 'audience_value':say('viewers of this niche come for decisions whose consequences they can follow'),
                 'from_references':[{'ref':'V001','at':'00:10-00:30','observed':'the narrator names the cost before the decision',
                                     'interpretation':'the stakes come before the turn, so the turn lands'}],
                 'candidates':[cand('T1','a supply decision before a battle','C01',
                                    'an order moves the depots before the march',
                                    'without the depots the army could not have moved at all',
                                    'the viewer sees how a quiet order decided a loud battle',
                                    'the order that moved the depots','the order, then what it made possible'),
                               cand('T2','a forgotten map error','C02',
                                    'a surveyor draws a valley a mile too far north',
                                    'every later plan inherits the error until someone walks it',
                                    'one wrong line explains a dozen failed marches',
                                    'the survey sheet with the misplaced valley','the error, then its long shadow')],
                 'selection':{'candidate':'T1','why':say('its consequence is clear and rests on a primary record'),
                              'decisive_material':['M1'],
                              'over_alternatives':[{'candidate':'T2','why_not':say('the map error rests on one later study only')}],
                              # the outward look and the working promise (planning rules 5)
                              'coverage':{'looked':[{'where':'YouTube search','for':'the supply order before the battle'}],
                                          'exists':[{'what':'a long overview of the battle','by':'a large history channel',
                                                     'how_it_tells_it':'the battle hour by hour, the order as one sentence'}],
                                          'this_film_adds':say('the order itself as the story, read from the depot ledgers')},
                              'promise':{'working_title':'The Order That Won the Battle',
                                         'thumbnail_idea':'a clerk signing one order while an army waits',
                                         'viewer_expects':say('to see how one quiet order decided a famous battle')},
                              # the audience case (planning rules 8): who wants this video and what the choice rests on
                              'audience_case':{'who':say('a viewer of this niche looking for a decision they can follow'),
                                               'why_they_click':say('one quiet order set against a famous battle'),
                                               'rests_on':['Y1','V001'],
                                               'assumes':say('that the pull of the famous battle carries to its quiet cause'),
                                               'would_fail_if':say('the title reads as logistics, so the picture puts the battle first')}},
                 'value_to_carry':[{'id':'R1','what':'the supply decision decided the battle',
                                    'why_it_matters':'without it the army could not have moved',
                                    'certainty':'established','rests_on':['M1'],'payoff':True}]}
        return {'video':1,
                'subject':subject,
                'evidence':{'references':['V001','V002'],
                            'observations':[{'ref':'V001','at':'00:00-00:30','what':'the narrator opens on a detail','label':'O'},
                                            {'ref':'V002','at':'02:10-02:40','what':'the picture holds while the voice slows','label':'O'},
                                            {'ref':'V001','at':'05:00-05:20','what':'cuts quicken at the turn','label':'O'}],
                            'unknowns':['audience retention is not available']},
                'approaches':[{'id':f'A{i}','changes':[axis],'pitch':say('pitch',axis),'strongest_case':say('case',axis),
                               'long_form_risk':say('risk',axis),'challenges_reference_formula':i==3}
                              for i,axis in enumerate(['perspective','scale','structure','voice','visualization'],1)],
                'chosen_approach':{'id':'A3','why':say('the structure approach wins'),'runner_up':'A1',
                                   'why_not_runner_up':say('the perspective approach repeats the references'),
                                   'exploration':say('perspective, scale, structure, voice and picture were each tried')},
                'strategy':{k:say('strategy',k.replace('_',' ')) for k in
                            ('why_this_idea','viewer_experience','progression','fits_and_forced','facts_as_experience',
                             'picture_contribution','sound_and_breath','distinct_from_references')},
                'treatments':treatments,
                'decision':{'treatment':'T1','why':say('the wry friend holds twenty minutes'),
                            'taken_from_others':say('the hushed close of the second treatment'),
                            'carries_payoff':say('the friend sets up what the army needs, then lets the battle answer it'),
                            'promise_and_delivery':say('the order the opening promises arrives in the second movement, '
                                                       'after a setup that already shows what the army lacks'),
                            'length_fit':say('the references the length came from tell one decision in the same '
                                             'documentary register, at a similar density'),
                            # the narrators this narration follows (planning rules 4): each weighed, the range said
                            'pacing':{'references':[{'ref':'V001','relevant':True,
                                                     'why':say('the same documentary register and density as this narration')},
                                                    {'ref':'V002','relevant':True,
                                                     'why':say('a measured storyteller reading documents at a similar density')}],
                                      'range':say('this narration sits where both references speak, slower for the most '
                                                  'personal passages')}}}

    def clear_development(self, kind):
        """A reader for whom the whole video is clear and pays: the three judgements given, nothing to find."""
        d={'what_happened':'the whole story is easy to follow','why_it_matters':'each turn changes what the people can do',
           'would_be_different':'without each turn the people would be stuck','learned_when':'before',
           'why_from':'the video','event':'clear','significance':'clear','reward':'landed'}
        if kind=='final':
            return [dict(d,at='00:00-59:59')]
        lines=json.loads((self.run/'40-plans/video-01/script.json').read_text(encoding='utf-8'))['lines']
        return [dict(d,lines=f"{lines[0]['id']}-{lines[-1]['id']}")]

    def review(self, kind, findings, answers=None, file=None, expected_record=0, developments=None):
        extra=['--file',file] if file else []
        packet=cli('review-packet','--run',self.run,'--video',1,'--kind',kind,*extra)
        self.assertTrue(Path(packet['packet']).is_file())
        if kind in ('script','final'):
            findings=[dict(f,likely_cause=f.get('likely_cause') or 'what the reader thinks causes it')
                      if isinstance(f,dict) and 'likely_cause' not in f else f for f in findings]
        doc={'reviewer':'test reader','findings':findings}
        if kind in ('script','final'):
            doc['developments']=developments if developments is not None else self.clear_development(kind)
        if kind=='script':
            first=json.loads((self.run/'40-plans/video-01/script.json').read_text(encoding='utf-8'))['lines'][0]['id']
            doc['promise']={'promised':'to understand the decision and what it cost','first_delivered':first,
                            'waiting':[]}
        if kind=='treatment':
            meta=json.loads(Path(packet['packet']).with_suffix('.json').read_text(encoding='utf-8')) \
                if Path(packet['packet']).with_suffix('.json').is_file() else {}
            pm=next(iter(sorted((self.run/'40-plans/video-01/reviews').glob('packet-treatment-r*.json'))),None)
            meta=json.loads(pm.read_text(encoding='utf-8')) if pm else meta
            if meta.get('scope_request'):
                doc['on_request']={lab:'yes: it stays within what was asked' for lab in meta.get('labels') or {}}
        save(Path(packet['findings_file']),doc)
        rec=cli('review-record','--run',self.run,'--video',1,'--kind',kind,expected=expected_record)
        if answers is not None:
            self.answer_file(rec['answers_file'],{'answers':answers})
        return packet,rec

    def answer_file(self, path, doc, reconcile='same'):
        """The director's answers written into the answers file review-record started (its reconciliation block kept);
        each key moment reconciled with the reader's account as `reconcile` says ('same' by default, None to leave it)."""
        path=Path(path)
        cur=json.loads(path.read_text(encoding='utf-8')) if path.is_file() else {}
        cur.update(doc)
        if reconcile is not None:
            for bid,r in (cur.get('reconcile') or {}).items():
                if isinstance(reconcile,dict):
                    r.update(reconcile.get(bid) or {})
                elif not r.get('verdict'):
                    r.update(verdict=reconcile,note='the reader took the meaning the beat map plans for this moment')
        save(path,cur)

    def lock_direction(self, vd):
        save(vd/'direction.json',self.direction_doc())
        self.review('treatment',[{'id':'F1','severity':'minor','treatment':'A','problem':'the quiet middle may wear thin',
                                  'suggestion':'vary it'}],
                    {'F1':{'action':'kept','kept_because':'subjective','note':'the quiet middle is meant to rest the viewer'}})
        return cli('direction-lock','--run',self.run,'--video',1)

    def review_script(self):
        return self.review('script',[{'id':'F1','severity':'minor','lines':['L001-L002'],'problem':'the opening starts slowly'}],
                           {'F1':{'action':'kept','kept_because':'subjective','note':'the slow start is the treatment choice'}})

    def write_plan(self, lock=True, review_script=True, own_minutes=None):
        """The standard length is an estimate (the owner, 2026-12-06: the real narration sets the film's length);
        own_minutes locks the owner's own minutes instead, a commitment every gate holds the film to."""
        self.lock_niche()
        how=('--mode','own','--minutes',own_minutes) if own_minutes else ('--mode','standard')
        cli('length','--run',self.run,'--video',1,*how,'--niche','military history',
            '--story-form','historical narrative','--refs','V001,V002','--pace-wpm',145,'--pace-why','the test narrator reads at this pace')
        vd=self.run/'40-plans/video-01'
        # the fixture's film shows no real brand, product or object: said once, as every film says it (planning rules 9)
        save(self.run/'30-research/video-01/real-things.json',{'things':[],'none_because':'a test fixture about an old road and one order: it shows no real brand, product, map or object'})
        save(vd/'blueprint.json',{'audience_promise':'Understood decision','central_question':'What happened?',
                                'narrative_approach':'Third-person procedural account of a single decision',
                                'why_this_length':'Five discoveries','original_angle':'Logistical stakes',
                                'human_lens':'People at crossroads','ending_payoff':'An earned conclusion',
                                'audience_knows':'that wars need supplies, but not how a single order moved them',
                                'visual_grammar':'Maps and restrained artifacts','factuality':'factual',
                                'research_sources':['S1','S2'],'title':'A test title'})
        self.measure_refs()
        if lock:
            self.lock_direction(vd)     # creative direction first: before any script exists
        words='careful planning and real consequences shaped every difficult choice and practical tradeoff through time and constrained people with different information under meaningful pressure at each stage'
        self.assertEqual(len(words.split()),26)
        lines=[{'id':f'L{i:03}','text':words+ ' changed.', 'pause_after_s':0} for i in range(1,53)]
        # Each line 27 spoken tokens x 52 = 1404: about 581 seconds at 145 wpm.
        save(vd/'script.json',{'language':'en','pace_wpm':145,'lines':lines,'tags_exception':TAG_EXCEPTION})
        # one opening only (planning rules 6): the contest has its own tests (test_creative_pass)
        save(vd/'opening.json',{'single_opening_why': 'a test fixture whose every line is the same plain sentence: no other way into it can be written'})
        # the fixture's shots and sound are placeholders: it says so where a craft choice would be asked for
        save(vd/'craft-choices.json',{'choices':[{'measure':m,'why':'a test fixture of a few placeholder shots and tones: it plans no real picture rhythm and no real mix'} for m in ('pictures_per_min','seen_again_share','sound_under_voice_db','sound_moves_db')]})
        beats=[{'id':f'B{i:02}','start_s':(i-1)*120, 'end_s':i*120,
                'line_start':(i-1)*10+1 if i<5 else 41,
                'line_end':i*10 if i<5 else 52,
                'narrative_job':'genuinely deliver new evidence','visual_intent':'a purposeful comparison',
                'experience':'the viewer understands a new constraint','narration_direction':'curious, quickening',
                'delivery_plan':'the sentences carry it and the voice is left alone, because the lines are plain statements',
                'sound_direction':'room tone, then a low pulse','pace':'brisk'} for i in range(1,6)]
        # the ending is where the researched value lands (topic discovery: a key moment carries it)
        beats[4].update({'key_moment':'the earned conclusion','carries':['R1'],
                         'significance':{'matters_because':'the conclusion shows what the quiet decision cost and saved',
                                         'reward':'an earned answer','certainty':'established',
                                         'self_contained':'everything it needs is given inside this beat'}})
        save(vd/'beat-map.json',{'target_length_s':600,'beats':beats})
        (vd/'editorial-review.md').write_text('## Self-audit\nNotes.\n',encoding='utf-8')
        if lock and review_script:
            self.review_script()
        return vd

    def test_plan_audio_partial_and_timeline(self):
        vd=self.write_plan(own_minutes=10)                  # the owner's own minutes: a commitment
        self.assertTrue(cli('plan-check','--run',self.run,'--video',1)['ready'])
        dry=cli('tts','--run',self.run,'--video',1,'--voice-id','TESTID','--model-id','eleven_v4')
        self.assertEqual(dry['mode'],'dry_run_no_charges')
        self.assertGreater(dry['characters_total'],1000)
        # --max-parts: validated even in dry-run (no network/billing involved either way).
        cli('tts','--run',self.run,'--video',1,'--voice-id','TESTID','--model-id','eleven_v4',
            '--max-parts','0',expected=2)
        self.assertEqual(cli('tts','--run',self.run,'--video',1,'--voice-id','TESTID',
                             '--model-id','eleven_v4','--max-parts','1')['mode'],'dry_run_no_charges')
        self.assertEqual(cli('audio-check','--run',self.run,'--video',1,expected=2)['ready'],False)
        # An incomplete voice recording never makes the audio gate pass.
        d=self.run/'50-audio/video-01';d.mkdir(parents=True,exist_ok=True)
        specs=dry['candidate_manifest']
        save(d/'manifest.json',{**specs,'status':'partial','finished_parts':[]})
        self.assertIn('audio_is_partial_or_unverified',cli('audio-check','--run',self.run,'--video',1,expected=2)['issues'])
        # Simulate the exact planned speech coverage with a short surrogate audio part;
        # rejection occurs because the actual join is short, despite a complete flag.
        for chunk in specs['chunks']:
            subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-y','-f','lavfi',
                            '-i','anullsrc=r=8000:cl=mono','-t','2','-c:a','libmp3lame','-b:a','32k',str(d/chunk['file'])],check=True)
        subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-y','-i',str(d/specs['chunks'][0]['file']),
                        str(d/'narration.wav')],check=True)
        # Complete claims/line coverage, but duration still wildly below user's lock.
        save(d/'manifest.json',{**specs,'status':'complete','finished_parts':[c['id'] for c in specs['chunks']]})
        fail=cli('audio-check','--run',self.run,'--video',1,expected=2)
        self.assertIn('narration_duration_outside_locked_tolerance',fail['issues'])
        # Even a visually complete timeline cannot pass without verified narration.
        tdir=self.run/'70-edit/video-01';tdir.mkdir(parents=True)
        save(tdir/'timeline.json',{'canvas':'1920x1080','visual_segments':[
            {'start_s':i*120,'end_s':(i+1)*120,'beat_id':f'B{i+1:02}',
             'purpose':'support the story with new visual information'} for i in range(5)]})
        self.assertIn('audio_gate_failed',cli('timeline-check','--run',self.run,'--video',1,expected=2)['issues'])
        # A cut that follows a beat the plan doesn't have is caught, not silently accepted.
        tl=json.loads((tdir/'timeline.json').read_text()); tl['visual_segments'][0]['beat_id']='B99'
        save(tdir/'timeline.json',tl)
        self.assertIn('visual_1_beat_not_in_beat_map',cli('timeline-check','--run',self.run,'--video',1,expected=2)['issues'])
        # A two-second export must not pass the 600s Standard.
        short=self.home/'references/video_1.mp4'
        res=cli('export-check','--run',self.run,'--video',1,'--file',short,expected=2)
        self.assertIn('export_duration_misses_user_locked_length',res['issues'])

    def load_core(self):
        spec=importlib.util.spec_from_file_location('static_studio_core', TOOL)
        mod=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod

    def test_shot_sheet_frame_late_in_the_shot_for_our_export(self):
        # A reference's shot sheet shows each shot's middle; our own export's shows it late, clear of the dissolve
        # into the next shot, so a drawing that builds while the picture stands is seen as it ends (2026-11-30).
        core=self.load_core()
        made=[]
        class FakeAv:
            def window_sheet(self, frames, out_path, title):
                made.append([t for t, _ in frames])
                return str(out_path)
        rows=[(i*0.5, f'/f/{i:04d}.jpg') for i in range(0, 41)]                # 0.0 to 20.0 s at 2 fps
        shots=[{'start_s':0.0,'end_s':10.0},{'start_s':10.0,'end_s':11.0},{'start_s':11.0,'end_s':20.0}]
        with tempfile.TemporaryDirectory() as tmp:
            mid,_=core.render_shot_sheets(FakeAv(), rows, shots, Path(tmp)/'a', 'ref')
            late,_=core.render_shot_sheets(FakeAv(), rows, shots, Path(tmp)/'b', 'video-01', late=True)
        self.assertEqual([x['frame_s'] for x in mid],[5.0,10.5,15.5])
        self.assertEqual([x['frame_s'] for x in late],[8.5,10.5,18.5])          # never before the middle (a 1 s shot)
        self.assertTrue(all(x['frame_s']<=s['end_s']-1 for x, s in zip(late, shots) if s['end_s']-s['start_s']>2.5))
        self.assertEqual(made[1],[8.5,10.5,18.5])

    def test_tags_pauses_and_content_flags(self):
        core=self.load_core()
        # Tags are sent but never spoken: not counted as words.
        self.assertEqual(core.count_words('[pause] And then [softly, slowly] the night comes.'),5)
        lines=[{'id':'L001','text':'There is one road.','pause_after_s':2,'pause_via':'tag'},
               {'id':'L002','text':'[pause] And then the night comes.'},
               {'id':'L003','text':'They look the same.','pause_after_s':4},
               {'id':'L004','text':'[gunshot] It is over.','pause_after_s':5,'pause_via':'edit'}]
        tags,issues=core.script_tags(lines)
        self.assertEqual([t['tag'] for t in tags],['[pause]','[gunshot]'])
        # no tag is excluded (the user, 2026-12-07): a sound tag is the director's to choose, and what it does to the
        # track is said once, as a fact to choose with
        self.assertEqual(issues,[])
        self.assertEqual({t['status'] for t in tags},{'available'})
        self.assertIn('inside the voice track',core.tags_to_know(tags)['[gunshot]'])
        plan,pissues=core.script_pause_plan(lines)
        self.assertIn('pause_L003_over_1s_needs_pause_via_tag_or_edit',pissues)
        self.assertEqual(core.edit_holds_s(lines),5.0)
        bad=[{'id':'L001','text':'A line.','pause_after_s':3,'pause_via':'tag'},{'id':'L002','text':'No tag here.'}]
        self.assertTrue(any('via_tag_but_no_pause_tag' in x for x in core.script_pause_plan(bad)[1]))
        self.assertIn('audio_tag_malformed_brackets:L001',core.script_tags([{'id':'L001','text':'[pause A line.'}])[1])
        # A flagged word needs an answer under a "Content flags" heading, not a mention anywhere.
        rows=[{'id':'L011','text':"You'd be home by Christmas."},{'id':'L020','text':'The wounded cross.'}]
        flags,fi=core.content_flags(rows,'# Review\nL011 is great.\n')
        self.assertEqual([f['line'] for f in flags],['L011'])
        self.assertIn('content_flag_unreviewed:L011:holiday_religion_superstition',fi)
        self.assertFalse(core.content_flags(rows,'## Content flags\n- L011: rewritten.\n')[1])
        # No deities, ever (the owner, 2026-12-10): 'goddess' is a deity word of its own (a whole-word 'god' missed it);
        # a planet or a month named after a god is not one
        rows=[{'id':'L012','text':'Even the goddess Pallas, it says, could hardly have built it.'},
              {'id':'L013','text':'Venus rose over the walls in March.'}]
        flags,fi=core.content_flags(rows,'')
        self.assertEqual([(f['line'],f['kind'],f['terms']) for f in flags],[('L012','deity',['goddess','pallas'])])
        self.assertIn('content_flag_unreviewed:L012:deity',fi)
        self.assertIn('no deity',core.HOUSE_RULES)

    def test_parts_keep_boundaries_and_alignment(self):
        core=self.load_core()
        lines=[{'text':f'Line number {i} is here.'} for i in range(1,9)]
        old=core.chunks_for_lines(lines,60)
        self.assertGreater(len(old),2)
        manifest=[{'id':i+1,'line_start':c['line_start'],'line_end':c['line_end']} for i,c in enumerate(old)]
        lines[1]['text']='Line two.'   # shorter: fresh greedy chunking could pull the next line into part 1
        kept=core.chunks_from_manifest(manifest,lines)
        self.assertEqual([(c['line_start'],c['line_end']) for c in kept],[(c['line_start'],c['line_end']) for c in old])
        self.assertIsNone(core.chunks_from_manifest(manifest,lines[:-1]))   # a removed line: boundaries no longer fit
        words=[{'start_s':i*0.5,'end_s':i*0.5+0.4,'text':w} for i,w in enumerate('you are twenty years old this is 1950'.split())]
        tok,ratio=core.align_lines(['You are twenty years old.','[pause] This is 1950.'],words)
        self.assertEqual(ratio,1.0)
        self.assertEqual(tok[1][0],(2.5,2.9))
        prof=core.pause_profile([{'start_s':0,'end_s':1},{'start_s':3,'end_s':4},{'start_s':4.1,'end_s':5}])
        self.assertEqual(prof['longest_pause_s'],2.0)

    def test_narration_must_leave_room_in_export_window(self):
        vd=self.write_plan(own_minutes=10)                  # an export window exists only for a committed length
        d=self.run/'50-audio/video-01';d.mkdir(parents=True,exist_ok=True)
        dry=cli('tts','--run',self.run,'--video',1,'--voice-id','TESTID','--model-id','eleven_v4')
        specs=dry['candidate_manifest']
        # one 615 s narration: inside audio's own 4% (600 +/- 24) but, with a planned 5 s closing hold,
        # outside the export window (600 +/- 15)
        for chunk in specs['chunks']:
            subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-y','-f','lavfi','-i','anullsrc=r=8000:cl=mono',
                            '-t',str(615/len(specs['chunks'])),'-c:a','libmp3lame','-b:a','32k',str(d/chunk['file'])],check=True)
        (d/'parts.txt').write_text(''.join(f"file '{(d/c['file']).as_posix()}'\n" for c in specs['chunks']))
        subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-y','-f','concat','-safe','0','-i',str(d/'parts.txt'),
                        str(d/'narration.wav')],check=True)
        save(d/'manifest.json',{**specs,'status':'complete','finished_parts':[c['id'] for c in specs['chunks']]})
        script=json.loads((vd/'script.json').read_text())
        script['lines'][-1].update({'pause_after_s':5,'pause_via':'edit',
                                    'pause_purpose':'the last picture stays while the ending settles',
                                    'pause_picture':'the empty road at dusk, the last light going',
                                    'pause_sound':'the bed resolves on its last chord'})
        save(vd/'script.json',script)
        res=cli('audio-check','--run',self.run,'--video',1,expected=2)
        self.assertNotIn('narration_duration_outside_locked_tolerance',res['issues'])
        self.assertIn('narration_plus_edit_holds_longer_than_export_window',res['issues'])
        self.assertEqual(res['edit_holds_s'],5.0)
        # A closing hold added after the script read is read again before anything is recorded.
        self.assertTrue(any('the ending' in x for x in cli('plan-check','--run',self.run,'--video',1,expected=2)['issues']))
        self.review_script()
        # Only the changed part would be re-recorded, never the whole narration.
        script['lines'][0]['text']='A changed first line.'
        save(vd/'script.json',script)
        again=cli('tts','--run',self.run,'--video',1,'--voice-id','TESTID','--model-id','eleven_v4')
        self.assertEqual(again['changed_recorded_parts'],[1])
        self.assertEqual(again['parts_to_record'],[1])
        refused=subprocess.run([sys.executable,str(TOOL),'tts','--run',str(self.run),'--video','1','--voice-id','TESTID',
                                '--model-id','eleven_multilingual_v2'],capture_output=True,text=True)
        self.assertEqual(refused.returncode,2)   # only eleven_v4 / eleven_v4_turbo are accepted
        self.assertIn('eleven_v4_turbo',refused.stderr)

    # ---------------------------------------------------------------- creative process
    def test_creative_planning_precedes_script(self):
        vd=self.write_plan(lock=False)
        res=cli('plan-check','--run',self.run,'--video',1,expected=2)
        for issue in ('direction_missing','direction_lock_missing','script_review_missing'):
            self.assertIn(issue,res['issues'])
        # Paid narration stays refused while the plan isn't ready (dry run: no network, no credits).
        tts=cli('tts','--run',self.run,'--video',1,'--voice-id','TESTID','--model-id','eleven_v4',expected=2)
        self.assertIn('direction_lock_missing',tts['details'])
        # The cold read of a script needs the locked direction it was written from.
        cli('review-packet','--run',self.run,'--video',1,'--kind','script',expected=2)
        # The script already exists: the direction can't be locked as if it had come first...
        save(vd/'direction.json',self.direction_doc())
        self.review('treatment',[],{})
        refused=cli('direction-lock','--run',self.run,'--video',1,expected=2)
        self.assertIn('BEFORE scriptwriting',refused['error'])
        # ...only as an explicit, recorded exception that every plan-check shows.
        late=cli('direction-lock','--run',self.run,'--video',1,'--late','script drafted before the direction step existed')
        self.assertTrue(late['late'])
        self.review_script()
        # What existed before the direction was made without it: each piece is revised for real or reapproved.
        res=cli('plan-check','--run',self.run,'--video',1,expected=2)
        self.assertEqual(sorted(res['issues']),['beat_map_made_for_an_earlier_direction','script_made_for_an_earlier_direction'])
        cli('direction-reapprove','--run',self.run,'--video',1,'--artifact','script','--reason','fine',expected=2)  # a real reason
        cli('direction-reapprove','--run',self.run,'--video',1,'--artifact','script',
            '--reason','the script already speaks in the chosen wry voice')
        beats=json.loads((vd/'beat-map.json').read_text())
        beats['beats'][0]['narration_direction']='wry and quick, a friend setting up the puzzle'
        save(vd/'beat-map.json',beats)
        ok=cli('plan-check','--run',self.run,'--video',1)
        self.assertTrue(ok['ready'])
        self.assertTrue(any('locked after the script existed' in w for w in ok['warnings']))
        self.assertTrue(any(w.startswith('script reapproved') for w in ok['warnings']))
        self.assertTrue(ok['creative']['locked_late'])

    def test_direction_needs_real_alternatives_and_measured_evidence(self):
        core=self.load_core()
        self.measure_refs()
        vd=self.run/'40-plans/video-01'
        d=self.direction_doc()
        for a in d['approaches']:
            a['changes']=['structure']                 # five subjects told the same way are one approach
            a['challenges_reference_formula']=False    # no longer asked (2026-12-05): better for the viewer, not different
        d['treatments']=d['treatments'][:1]
        d['treatments'][0]['samples']['quiet_middle']['narration']='Too short to judge.'
        d['evidence']['references']=['V001','V003']    # V003 was never measured
        save(vd/'direction.json',d)
        issues=core.direction_facts(self.run,1)['issues']
        for issue in ('direction_needs_2_to_4_distinct_treatments',
                      'treatment_T1_sample_quiet_middle_narration_under_50_words',
                      'direction_evidence_without_av_profile:V003'):
            self.assertIn(issue,issues)
        # how many approaches were weighed and on what they differ is the director's reasoning (2026-12-08): no count,
        # no axes, no runner-up and no exploration note is asked by a check
        self.assertFalse([x for x in issues if x.startswith(('approach', 'chosen_approach', 'direction_needs_at_least',
                                                             'direction_needs_its_approaches'))])
        # novelty is never forced: no approach has to challenge the references' form
        self.assertFalse([x for x in issues if 'challenges_the_reference_formula' in x])
        self.assertIn('direction_needs_2_to_4_distinct_treatments',cli('direction-lock','--run',self.run,'--video',1,expected=2)['details'])
        save(vd/'direction.json',self.direction_doc())
        self.assertEqual(core.direction_facts(self.run,1)['issues'],[])

    def test_the_references_public_standing_is_read_before_a_subject_is_chosen(self):
        # Who this audience is comes from what it really chose: the locked niche's references have their public figures
        # on record (read in the browser, never fetched), or the record says why a page could not be read. The sums
        # are arithmetic the director reads; nothing in them decides anything.
        core=self.load_core()
        self.measure_refs(); self.lock_niche()
        vd=self.run/'40-plans/video-01'
        save(vd/'direction.json',self.direction_doc())
        df=core.direction_facts(self.run,1)
        self.assertEqual(df['issues'],[])
        self.assertEqual([(r['ref'],r['times_channel_usual']) for r in df['appetite']['references']],
                         [('V001',6.5),('V002',7.1)])
        figs=self.run/'20-analysis/audience/public-figures.json'
        doc=json.loads(figs.read_text(encoding='utf-8'))
        figs.unlink()
        missing=[x for x in core.direction_facts(self.run,1)['issues']
                 if x.startswith('subject_needs_the_references_public_figures')]
        self.assertEqual(len(missing),1); self.assertIn(':V001,V002:',missing[0])
        self.assertIn('subject_needs_the_references_public_figures',
                      ' '.join(cli('direction-lock','--run',self.run,'--video',1,expected=2)['details']))
        # a page that could not be read is said so, and then carries nothing
        save(figs,{'references':[{'ref':'V001','unread':'the video was private when we looked'},doc['references'][1]]})
        iss=core.direction_facts(self.run,1)['issues']
        self.assertFalse([x for x in iss if x.startswith('subject_needs_the_references_public_figures')])
        self.assertTrue(any('rests_on_V001_which_is_neither' in x for x in iss),iss)
        save(figs,doc)
        out=cli('public-figures','--run',self.run,'--video',1)
        self.assertEqual(([r['ref'] for r in out['references']],out['not_on_record']),(['V001','V002'],[]))
        self.assertEqual(out['candidates'][0]['rows'][0]['times_channel_usual'],6.8)
        self.assertIn('never how much of it was watched',out['reading'])
        self.assertEqual(core.direction_facts(self.run,1)['issues'],[])

    def test_reviews_cannot_be_bypassed(self):
        vd=self.write_plan(review_script=False)
        self.assertIn('script_review_missing',cli('plan-check','--run',self.run,'--video',1,expected=2)['issues'])
        _,rec=self.review('script',[{'id':'F1','severity':'major','lines':['L003-L004'],
                                     'problem':'the recap stalls the opening badly'}])
        ans=Path(rec['answers_file'])
        self.assertIn('script_review_r1_unanswered:F1',cli('plan-check','--run',self.run,'--video',1,expected=2)['issues'])
        cli('review-packet','--run',self.run,'--video',1,'--kind','script',expected=2)   # no new read before answering
        self.answer_file(ans,{'answers':{'F1':{'action':'kept','note':'we like the recap a lot here'}}})   # a major is never just kept
        self.assertIn('script_review_r1_unanswered:F1',cli('plan-check','--run',self.run,'--video',1,expected=2)['issues'])
        self.answer_file(ans,{'answers':{'F1':{'action':'revised','lines':['L003'],'note':''}}})           # claimed, not done
        self.assertIn('script_review_r1_revised_but_unchanged:F1',cli('plan-check','--run',self.run,'--video',1,expected=2)['issues'])
        script=json.loads((vd/'script.json').read_text())
        script['lines'][2]['text']='A shorter, sharper third line.'
        save(vd/'script.json',script)
        res=cli('plan-check','--run',self.run,'--video',1,expected=2)
        self.assertIn('script_review_round_2_required',res['issues'])   # a major finding asks for a fresh read
        self.assertFalse([x for x in res['issues'] if 'unchanged' in x])
        self.review('script',[{'id':'F1','severity':'minor','lines':['L010'],'problem':'one line still drags a bit'}],
                    {'F1':{'action':'kept','kept_because':'subjective','note':'that drag is a deliberate breath'}})
        self.assertTrue(cli('plan-check','--run',self.run,'--video',1)['ready'])
        # Sealed findings can't be softened afterwards.
        r1=vd/'reviews/script-r1.json'
        rec1=json.loads(r1.read_text()); rec1['findings'][0]['severity']='minor'; save(r1,rec1)
        self.assertIn('script_review_r1_findings_altered',cli('plan-check','--run',self.run,'--video',1,expected=2)['issues'])

    def test_outdated_approvals_are_rejected(self):
        vd=self.write_plan()
        self.assertTrue(cli('plan-check','--run',self.run,'--video',1)['ready'])
        original=json.loads((vd/'script.json').read_text())
        rewritten=json.loads(json.dumps(original))
        for row in rewritten['lines'][:20]:
            row['text']='A different sentence written after the read was approved, with new content.'
        save(vd/'script.json',rewritten)
        res=cli('plan-check','--run',self.run,'--video',1,expected=2)
        self.assertTrue(any(x.startswith('script_changed_after_review') for x in res['issues']))
        small=json.loads(json.dumps(original)); small['lines'][5]['text']='A trimmed line.'
        save(vd/'script.json',small)   # a length trim on one line: shown, not blocking
        ok=cli('plan-check','--run',self.run,'--video',1)
        self.assertTrue(ok['ready'])
        self.assertTrue(any('edited after its last read' in w for w in ok['warnings']))
        d=json.loads((vd/'direction.json').read_text())
        # A harmless change (the evidence, the alternatives, the reasons): no new revision, nothing to redo.
        d['evidence']['unknowns'].append('how the comments will react')
        save(vd/'direction.json',d)
        self.assertIn('direction_changed_since_lock',cli('plan-check','--run',self.run,'--video',1,expected=2)['issues'])
        cli('direction-lock','--run',self.run,'--video',1,expected=2)          # any change needs --revise
        h=cli('direction-lock','--run',self.run,'--video',1,'--revise','noted one more unknown')
        self.assertEqual((h['production_rev'],h['affects'],h['outdated_now']),(1,[],[]))
        self.assertTrue(cli('plan-check','--run',self.run,'--video',1)['ready'])
        # A meaningful change (the strategy): a new revision, and what it touches must follow it.
        d['strategy']['progression']+=' And a new idea arrives late in the plan.'
        save(vd/'direction.json',d)
        m=cli('direction-lock','--run',self.run,'--video',1,'--revise','progression sharpened after the cold read')
        self.assertEqual((m['production_rev'],m['outdated_now']),(2,['beat-map','script']))
        res=cli('plan-check','--run',self.run,'--video',1,expected=2)
        self.assertIn('beat_map_made_for_an_earlier_direction',res['issues'])
        tts=cli('tts','--run',self.run,'--video',1,'--voice-id','TESTID','--model-id','eleven_v4',expected=2)
        self.assertIn('script_made_for_an_earlier_direction',tts['details'])   # no paid narration on an old script
        beats=json.loads((vd/'beat-map.json').read_text())
        beats['beats'][2]['experience']='the late idea lands as a real surprise'
        save(vd/'beat-map.json',beats)                                         # updated for real
        cli('direction-reapprove','--run',self.run,'--video',1,'--artifact','script',
            '--reason','the new idea only changes the beat order, not a single line')
        ok=cli('plan-check','--run',self.run,'--video',1)
        self.assertTrue(ok['ready'])
        self.assertTrue(any('reapproved for direction revision 2' in w for w in ok['warnings']))
        # Refining the chosen treatment needs no new blind read; what that field feeds must follow it, nothing else.
        d['treatments'][0]['narrator']+=' Now noticeably warmer.'
        save(vd/'direction.json',d)
        r=cli('direction-lock','--run',self.run,'--video',1,'--revise','the narrator warmed up')
        self.assertEqual(r['production_rev'],3)
        self.assertEqual(r['affects'],['beat-map','script','voice','narration'])   # the voice choice is asked again too
        res=cli('plan-check','--run',self.run,'--video',1,expected=2)
        self.assertIn('script_made_for_an_earlier_direction',res['issues'])
        self.assertTrue(any('refined after its blind read' in w for w in res['warnings']))   # shown, never silent
        # A rewrite of the chosen treatment is a new treatment: it gets its own blind read first.
        rewrite=json.loads(json.dumps(d))
        for k in ('narrator','writing_voice','structure_and_pace','visual_language','sound','audiovisual_relationship',
                  'emotional_course','departures','risks','evidence_used'):
            rewrite['treatments'][0][k]='A gravel voiced coastguard reads old telegrams aloud beside a lighthouse lamp.'
        for m in ('opening','quiet_middle','turning_point'):
            rewrite['treatments'][0]['samples'][m]={'narration':' '.join(f'Telegram {i} crackles over static while the lighthouse beam sweeps the harbour wall.' for i in range(6)),
                                                    'picture':'a lighthouse lamp room at night, telegrams pinned to the wall'}
        save(vd/'direction.json',rewrite)
        r=cli('direction-lock','--run',self.run,'--video',1,'--revise','a whole new narrator and look',expected=2)
        self.assertIn('rewritten since its blind read',r['error'])
        # Only a treatment that never had a blind read can't be chosen.
        t3=json.loads(json.dumps(d['treatments'][1])); t3['id']='T3'
        d['treatments'].append(t3); d['decision']['treatment']='T3'
        save(vd/'direction.json',d)
        r=cli('direction-lock','--run',self.run,'--video',1,'--revise','switch to a brand-new treatment',expected=2)
        self.assertIn('never in a blind comparison',r['error'])

    def test_duration_rules_hold_with_the_creative_process(self):
        vd=self.write_plan(own_minutes=10)                  # a committed length: the script is held to it
        lock_before=(vd/'length-lock.json').read_bytes()
        self.assertTrue(cli('plan-check','--run',self.run,'--video',1)['ready'])
        script=json.loads((vd/'script.json').read_text())
        for row in script['lines']:
            row['text']='Short line here.'
        save(vd/'script.json',script)
        res=cli('plan-check','--run',self.run,'--video',1,expected=2)
        self.assertIn('script_forecast_misses_locked_length_by_over_8pct',res['issues'])
        self.assertEqual(lock_before,(vd/'length-lock.json').read_bytes())   # no creative step touches the lock
        cli('length','--run',self.run,'--video',1,'--mode','own','--niche','military history',
            '--story-form','historical narrative','--minutes',3,'--pace-wpm',145,'--pace-why','the test narrator reads at this pace',expected=2)

    def test_final_review_follows_the_exact_export(self):
        vd=self.write_plan()
        def export(path,colour):
            subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-y','-f','lavfi','-i',f'color=c={colour}:s=320x180:r=30',
                            '-f','lavfi','-i','sine=frequency=220:sample_rate=16000','-t','4','-shortest',
                            '-pix_fmt','yuv420p','-c:a','aac',str(path)],check=True)
        exp=self.home/'export.mp4'; export(exp,'navy')
        tr=self.home/'export-transcript.json'
        save(tr,{'status':'transcribed','segments':[{'start_s':0.2,'end_s':3.6,'text':'words',
                 'words':[{'start_s':round(0.2+0.3*i,2),'end_s':round(0.45+0.3*i,2),'text':' word'} for i in range(11)]}]})
        prof=cli('av-profile','--run',self.run,'--video',1,'--file',exp,'--transcript',tr)
        self.assertGreaterEqual(prof['profiles']['video-01']['sheets'],1)
        self.assertGreaterEqual(prof['profiles']['video-01']['shot_sheets'],1)        # every shot once, for the reviewer
        self.assertIn('final_review_missing',cli('release-check','--run',self.run,'--video',1,'--file',exp,expected=2)['issues'])
        pk=cli('review-packet','--run',self.run,'--video',1,'--kind','final','--file',exp)
        worded=[{'id':'F1','severity':'minor','at':'Held silences 00:01-00:03, 00:05',
                 'problem':'the opening picture holds too long','likely_cause':'the hold outlasts the line'}]
        save(Path(pk['findings_file']),{'reviewer':'test reader','findings':worded,
                                        'developments':self.clear_development('final')})
        bad=cli('review-record','--run',self.run,'--video',1,'--kind','final',expected=2)
        self.assertIn('--normalize-at',' '.join(bad['details']))                # words around the times: refused...
        rec=cli('review-record','--run',self.run,'--video',1,'--kind','final','--normalize-at')
        sealed=json.loads(Path(rec['record']).read_text(encoding='utf-8'))      # ...or only the times are kept,
        self.assertEqual(sealed['at_normalized'],['F1'])                           # the reviewer's words beside them
        self.assertEqual(sealed['findings'][0]['at'],'00:01-00:03, 00:05')
        self.assertEqual(sealed['findings'][0]['at_original'],'Held silences 00:01-00:03, 00:05')
        self.assertEqual(sealed['findings'][0]['problem'],'the opening picture holds too long')   # its judgement untouched
        ptext=Path(pk['packet']).read_text(encoding='utf-8')
        self.assertIn('## Shot sheets: every shot once, in order',ptext)
        self.assertNotIn('meant to feel like',ptext)                              # the intent stays with the director
        self.assertIn('## The parts of this cut (by time only)',ptext)
        pmeta=json.loads((self.run/'40-plans/video-01/reviews/packet-final-r1.json').read_text(encoding='utf-8'))
        self.assertIn('key_moment_spans',pmeta)                                   # weighed as they stood at the read
        listed=[x[2:] for x in ptext.splitlines() if x.startswith('- ') and x.lower().endswith(('.jpg','.png'))]
        self.assertTrue(listed)                                                     # the sheets travel with the packet:
        for x in listed:                                                            # inside the reader's own folder
            self.assertTrue(Path(x).is_file() and Path(pk['packet']).parent in Path(x).parents, x)
        self.assertNotIn(str(self.run),ptext)
        self.assertIn('final_review_r1_unanswered:F1',cli('release-check','--run',self.run,'--video',1,'--file',exp,expected=2)['issues'])
        self.answer_file(Path(rec['answers_file']),{'answers':{'F1':{'action':'kept','note':'the hold is the planned breath'}}})
        self.assertIn('final_review_r1_unanswered:F1',                            # kept says why it is left (rules 5)
                      cli('release-check','--run',self.run,'--video',1,'--file',exp,expected=2)['issues'])
        self.answer_file(Path(rec['answers_file']),{'answers':{'F1':{'action':'kept','kept_because':'owner_decision',
                                                                     'note':'a shorter hold needs narration the owner locked'}}})
        rel=cli('release-check','--run',self.run,'--video',1,'--file',exp,expected=2)
        self.assertTrue([w for w in rel['warnings'] if "left for the owner's decision" in w])   # said to the owner
        self.answer_file(Path(rec['answers_file']),{'answers':{'F1':{'action':'kept','kept_because':'subjective',
                                                                     'note':'the hold is the planned breath'}}})
        rel=cli('release-check','--run',self.run,'--video',1,'--file',exp,expected=2)
        self.assertFalse([x for x in rel['issues'] if x.startswith('final_')])   # other gates (no audio here) still block
        self.assertFalse([w for w in rel['warnings'] if "left for the owner's decision" in w])
        self.assertEqual(rel['release_status'],'blocked')
        exp2=self.home/'export-2.mp4'; export(exp2,'maroon')                    # a different cut: not what was reviewed
        self.assertIn('final_review_outdated',cli('release-check','--run',self.run,'--video',1,'--file',exp2,expected=2)['issues'])

    def test_shot_plan_is_a_visual_argument(self):
        vd=self.write_plan()
        same='a wide valley at dawn with one narrow road and a column of small trucks far below'
        shots=[{'id':'S1','beat_id':'B01','line_start':'L001','line_end':'L010','composition':'wide',
                'new_thing':'the whole valley and the single road out','frame_prompt':same},
               {'id':'S2','beat_id':'B02','line_start':'L011','line_end':'L020','composition':'wide',
                'new_thing':'','frame_prompt':same+' again'},
               {'id':'S3','beat_id':'B03','line_start':'L021','line_end':'L030','composition':'wide',
                'new_thing':'how thin the column is against the ridge','frame_prompt':'a ridge line at night with fires along its length'},
               {'id':'S4','beat_id':'B04','line_start':'L031','line_end':'L052','composition':'wide',
                'new_thing':'the bridge gap in the pass that stops everything','frame_prompt':'a broken bridge over a gorge in snow with engineers looking down'}]
        save(self.run/'60-visuals/video-01/shot-plan.json',{'video':1,'shots':shots})
        res=cli('shot-check','--run',self.run,'--video',1,expected=2)
        self.assertIn('shot_S2_missing_new_thing',res['issues'])
        self.assertIn('beat_B05_has_no_shot',res['issues'])
        self.assertIn('shot_S4_lines_outside_beat_B04',res['issues'])   # S4 runs on into B05's lines
        self.assertTrue(any('nearly the same' in w for w in res['warnings']))
        self.assertTrue(any('in a row of the same composition' in w for w in res['warnings']))

    def test_a_shot_can_cut_in_on_a_word_inside_a_line(self):
        self.write_plan()
        base='a wide valley at dawn with one narrow road and a column of small trucks far below'
        props=['a ridge line at night with fires along its length', 'a broken bridge over a gorge in snow',
               'a radio operator bent over a set in a cellar', 'a harbour crowded with grey ships at noon',
               'a general reading a telegram beside a stove', 'a field hospital tent in heavy rain']
        def shot(i, b, a, z, **kw):
            return {'id': f'S{i}', 'beat_id': b, 'line_start': a, 'line_end': z, 'composition': f'c{i}',
                    'new_thing': 'something new the viewer sees here', 'frame_prompt': props[i - 1], **kw}
        shots=[shot(1,'B01','L001','L010'), shot(2,'B02','L011','L015'), shot(3,'B02','L015','L020',start_word=5),
               shot(4,'B03','L021','L030'), shot(5,'B04','L031','L040'), shot(6,'B05','L041','L052')]
        plan=self.run/'60-visuals/video-01/shot-plan.json'
        save(plan,{'video':1,'shots':shots})
        issues=cli('shot-check','--run',self.run,'--video',1,expected=None)['issues']
        self.assertFalse([x for x in issues if 'contiguous' in x or 'start_word' in x], issues)
        shots[2]['start_word']=40                                   # the line has 27 words
        save(plan,{'video':1,'shots':shots})
        self.assertIn('shot_S3_start_word_not_in_line',cli('shot-check','--run',self.run,'--video',1,expected=None)['issues'])
        shots[2]['start_word']=5; shots[2]['line_start']='L016'     # a cut word starts inside the line S2 ends on
        save(plan,{'video':1,'shots':shots})
        self.assertIn('shot_S3_lines_not_contiguous',cli('shot-check','--run',self.run,'--video',1,expected=None)['issues'])

    def test_every_narration_uses_expressive_cues_or_an_approved_exception(self):
        vd=self.write_plan()
        script=json.loads((vd/'script.json').read_text(encoding='utf-8'))
        script.pop('tags_exception')
        save(vd/'script.json',script)
        issues=cli('plan-check','--run',self.run,'--video',1,expected=None)['issues']
        self.assertTrue(any(x.startswith('no_expressive_tags') for x in issues))
        script['tags_exception']={'reason':'too short','approved_by_user':''}          # an exception needs a reason
        save(vd/'script.json',script)                                                  # and the user's own words
        issues=cli('plan-check','--run',self.run,'--video',1,expected=None)['issues']
        self.assertTrue(any(x.startswith('no_expressive_tags') for x in issues))
        script.pop('tags_exception')
        script['lines'][9]['text']='[thoughtful] '+script['lines'][9]['text']           # one purposeful cue, explained
        script['lines'][9]['cue_scope']='the whole line, then back to the level voice'
        save(vd/'script.json',script)
        (vd/'editorial-review.md').write_text('## Self-audit\nNotes.\n## Delivery and tags\nL010: the turn is a '
                                              'reflection, so the line settles thoughtfully.\n',encoding='utf-8')
        issues=cli('plan-check','--run',self.run,'--video',1,expected=None)['issues']
        self.assertFalse([x for x in issues if x.startswith('no_expressive_tags')])
        self.assertFalse([x for x in issues if x.startswith('tag_L010')])

    def test_the_cold_reader_is_isolated_and_its_findings_come_back_to_the_run(self):
        vd=self.write_plan(review_script=False)
        packet=cli('review-packet','--run',self.run,'--video',1,'--kind','script')
        pk,fi=Path(packet['packet']),Path(packet['findings_file'])
        self.assertEqual(pk.parent,fi.parent)                                          # its own folder,
        self.assertNotIn(str(self.run.resolve()),str(pk.resolve()))                    # outside the run
        text=pk.read_text(encoding='utf-8')
        self.assertIn('likely_cause',text)
        self.assertIn('Following it by ear',text)
        self.assertIn('static-cold-reader',packet['next'])
        # a script-only read: no claim about the voice; no anchoring score, no cap on findings, real line ids
        self.assertIn('You are reading, not hearing',text)
        self.assertNotIn('"keep_watching_1_10": 7',text)
        self.assertNotIn('at most',text)
        head=text.split('## The narration')[0]
        ids={l['id'] for l in json.loads((vd/'script.json').read_text(encoding='utf-8'))['lines']}
        self.assertTrue(re.findall(r'L\d{3}',head))
        self.assertTrue(set(re.findall(r'L\d{3}',head)) <= ids, re.findall(r'L\d{3}',head))
        save(fi,{'reviewer':'test reader','developments':self.clear_development('script'),
                 'promise':{'promised':'to see how one order decided a battle','first_delivered':'L001','waiting':[]},
                 'findings':[{'id':'F1','severity':'minor','lines':['L003'],
                 'problem':'a name arrives with no introduction','likely_cause':'a name nobody introduced'}]})
        cli('review-record','--run',self.run,'--video',1,'--kind','script')
        kept=json.loads((vd/'reviews/script-r1-findings.json').read_text(encoding='utf-8'))
        self.assertEqual(kept['findings'][0]['likely_cause'],'a name nobody introduced')

    def test_every_reader_is_told_who_they_are_as_a_viewer_of_the_niche(self):
        """The owner, 2026-12-09: the niche's viewer paragraph goes to the blind readers (who they are, never what the
        film intends); a run without one gives them none, and nothing is refused."""
        vd=self.write_plan(review_script=False)
        st=json.loads((self.run/'state.json').read_text(encoding='utf-8'))
        nid=st.get('selected_niche_id') or 'N1'
        st['selected_niche_id']=nid
        save(self.run/'state.json',st)
        aud=self.run/'20-analysis'/'audience'
        aud.mkdir(parents=True,exist_ok=True)
        para='You watch battle stories for the decision behind them, and you leave when a video pads.'
        (aud/f'viewer-{nid}.md').write_text('\n'.join([f'# Viewer of {nid}','',para,'']),encoding='utf-8')
        packet=cli('review-packet','--run',self.run,'--video',1,'--kind','script')
        text=Path(packet['packet']).read_text(encoding='utf-8')
        self.assertIn('## The viewer you are',text)
        self.assertIn(para,text)
        self.assertNotIn(f'# Viewer of {nid}',text)                                   # the file's title stays out
        self.assertLess(text.index(para),text.index('## The narration'))
        self.assertNotIn('{VIEWER}',text)
        self.assertNotIn(str(self.run.resolve()),text)
        self.assertNotIn('House rules',text)
        self.assertTrue(packet['viewer'].endswith(f'viewer-{nid}.md'))
        meta=json.loads((vd/'reviews/packet-script-r1.json').read_text(encoding='utf-8'))
        self.assertTrue(meta['viewer_file'].endswith(f'viewer-{nid}.md'))
        core=self.load_core()
        (aud/f'viewer-{nid}.md').unlink()
        self.assertEqual(core.viewer_block(self.run),'')
        self.assertEqual(core.niche_viewer(self.run),('',None))
        empty=core._fill(core.SCRIPT_BRIEF,TITLE='T',MINUTES=10,OUT='o',EX_RANGE='L001-L002',EX_LINE='L001')
        self.assertNotIn('The viewer you are',empty.replace('{VIEWER}',core.viewer_block(self.run)))

    def test_the_cold_reader_knows_what_a_viewer_knows_before_pressing_play(self):
        """The owner, 2026-12-10: the script's cold read judges against the same aim the listening relay does, so the
        story is made right before it reaches the listeners: this kind of video and this video, never the plan."""
        vd=self.write_plan(review_script=False)
        st=json.loads((self.run/'state.json').read_text(encoding='utf-8'))
        st['selected_niche_id']='N1'
        save(self.run/'state.json',st)
        prof=self.run/'20-analysis'/'creative-profiles'
        prof.mkdir(parents=True,exist_ok=True)
        (prof/'n1-battles.md').write_text('\n'.join([
            '# N1','','Members: V001, V002. Measured minutes: V001 9.6, V002 13.7.','',
            '## 1. What this niche gives its viewer','','The viewer finally sees why one order decided a battle (V001 00:10).','',
            '## 11b. How much a video here carries','',
            'A video of about 10 minutes here gives about 6 new things, one every 90 seconds.','',
            '| ref | min | new things |','|---|---|---|','| V001 | 9.6 | 6 |','',
            '## 13. The bar to beat','','- Where these videos lose the viewer, and what a better video does there:',
            '  - The lists of units: V002 04:00-04:30. [I] Name one man.','']),encoding='utf-8')
        packet=cli('review-packet','--run',self.run,'--video',1,'--kind','script')
        text=Path(packet['packet']).read_text(encoding='utf-8')
        for want in ('## What you know before pressing play','They run 9.6 to 13.7 minutes',
                     'why one order decided a battle','the lists of units','Understood decision',
                     'information, not a limit','"curious_about"',
                     'How much they carry: a video of about 10 minutes here gives about 6 new things'):
            self.assertIn(want,text)
        self.assertLess(text.index('## What you know before pressing play'),text.index('## The narration'))
        for gone in ('{KIND}','V001','00:10','[I]','What happened?','## What this stretch was there to do'):
            self.assertNotIn(gone,text)
        save(Path(packet['findings_file']),
             {'reviewer':'test reader','developments':self.clear_development('script'),
              'promise':{'promised':'to see how one order decided a battle','first_delivered':'L001','waiting':[]},
              'findings':[],'curious_about':['what the general ate']})
        cli('review-record','--run',self.run,'--video',1,'--kind','script')
        rec=json.loads((vd/'reviews/script-r1.json').read_text(encoding='utf-8'))
        self.assertEqual((rec['curious_about'],rec['findings']),(['what the general ate'],[]))  # kept, never a finding

    def test_how_much_a_video_of_the_niche_carries_is_counted_from_its_cards(self):
        """The owner, 2026-12-10: the system knows how much content to plan from the niche's own data, "not just
        suppose". niche-shape counts what the analysis agents wrote in each member's card (sections, new things and
        their spacing, setups paid, key moments, the first reward and the tail), one file per niche; a card without a
        list leaves that measure out, and nothing is judged."""
        cards=self.run/'20-analysis'/'cards'
        save(cards/'V001.json',{'reference_id':'V001','niches':['military history'],'story_form':'historical narrative',
            'structure_map':[{'start_s':0,'end_s':60},{'start_s':60,'end_s':240},{'start_s':240,'end_s':540}],
            'viewer_experience':[{'start_s':0,'end_s':100},{'start_s':100,'end_s':400},{'start_s':400,'end_s':540}],
            'plants_and_payoffs':[{'planted_at_s':10,'paid_at_s':400},{'planted_at_s':50,'paid_at_s':150}],
            'moments_that_matter':[{'at':'00:05-00:20'},{'at':'01:40'},{'at':'8:00'}],
            'opening_anatomy':{'first_reward_at_s':12},'ending_anatomy':{'last_payoff_at_s':520}})
        save(cards/'V002.json',{'reference_id':'V002','niches':['military history'],'story_form':'historical narrative',
            'structure_map':[{'start_s':0,'end_s':330},{'start_s':330,'end_s':660}]})
        save(self.run/'20-analysis'/'niche-map.json',{'niches':[
            {'id':'N1','members':[{'ref':'V001','role':'core'},{'ref':'V002','role':'core'}]},
            {'id':'N2','members':[{'ref':'V003','role':'core'}]},
            {'id':'N3','members':[{'ref':'V009','role':'core'}]}]})
        out=cli('niche-shape','--run',self.run)
        self.assertEqual((sorted(out['niches']),out['no_cards_to_count']),(['N1','N2'],['N3']))
        doc=json.loads((self.run/'20-analysis'/'niche-shapes'/'N1.json').read_text(encoding='utf-8'))
        one={m['ref']:m for m in doc['members']}
        self.assertEqual(one['V001']['sections'],{'count':3,'median_s':180,'longest_s':300})
        self.assertEqual(one['V001']['new_things'],{'count':3,'every_s':180,'longest_s':300})
        self.assertEqual(one['V001']['setups_paid'],{'count':2,'median_distance_s':245})
        self.assertEqual(one['V001']['key_moments'],{'count':3,'first_at_s':5,'longest_between_s':380})
        self.assertEqual((one['V001']['first_reward_s'],one['V001']['tail_after_last_payoff_s'],one['V001']['minutes']),
                         (12,20,9.0))
        self.assertEqual(one['V002']['sections'],{'count':2,'median_s':330,'longest_s':330})
        for gone in ('new_things','setups_paid','key_moments','first_reward_s'):   # no list, no measure: nothing refused
            self.assertNotIn(gone,one['V002'])
        self.assertEqual(doc['across']['sections.count'],{'low':2,'middle':2.5,'high':3,'members':2})
        self.assertEqual(doc['across']['new_things.count']['members'],1)
        self.assertEqual(doc['across']['minutes'],{'low':9.0,'middle':10.0,'high':11.0,'members':2})
        for word in ('verdict','target','score'):
            self.assertNotIn(word,json.dumps(doc['members'])+json.dumps(doc['across']))
        one_niche=cli('niche-shape','--run',self.run,'--niche','N2')
        self.assertEqual(list(one_niche['niches']),['N2'])

    def test_a_problem_two_readers_find_is_traced_to_its_cause(self):
        """Repeated structural finding (case C), a harmless format slip (case J) and a substantive re-plan (case I):
        the second reader's major problem that the first reader also found is not closed by rewording; a structural
        cause is answered by revising the direction after the read."""
        vd=self.write_plan(review_script=False)
        major={'id':'F1','severity':'major','lines':['L001-L012'],
               'problem':'the decision the title promises arrives only after a long stretch of background',
               'likely_cause':'waiting too long for the payoff','suggestion':'meet the decision sooner'}
        _,r1=self.review('script',[major])
        script=json.loads((vd/'script.json').read_text(encoding='utf-8'))
        script['lines'][0]['text']='A shorter opening, with the same careful planning and real consequences, then on.'
        save(vd/'script.json',script)
        self.answer_file(r1['answers_file'],{'answers':{'F1':{'action':'revised','lines':['L001'],
                                                               'note':'the background before the decision was shortened'}}})
        # the new reader names the same problem, and joins two line ranges in one string: a slip, not a judgement
        _,r2=self.review('script',[dict(major,lines='L001-L010, L012')])
        rec=json.loads((vd/'reviews/script-r2.json').read_text(encoding='utf-8'))
        self.assertEqual(rec['findings'][0]['lines'],['L001-L010','L012'])
        self.assertEqual(rec['format_normalized'][0]['was'],'L001-L010, L012')
        self.assertEqual(rec['findings'][0]['problem'],major['problem'])               # the reader's words untouched
        kept=json.loads(Path(rec['findings_as_written']).read_text(encoding='utf-8'))      # the reader's file as written
        self.assertEqual(kept['findings'][0]['lines'],'L001-L010, L012')
        self.assertFalse((vd/'reviews/script-r2-findings-as-written.json').exists())      # no second copy
        self.assertTrue(rec['findings'][0]['needs_recurrence'])
        self.assertEqual(rec['recurrence_candidates']['F1'][0]['id'],'F1')
        self.assertIn('recurrence',json.loads(Path(r2['answers_file']).read_text(encoding='utf-8'))['answers']['F1'])
        def answer(scope, cause):
            self.answer_file(r2['answers_file'],{'answers':{'F1':{'action':'revised','lines':['L001'],
                'note':'the opening was changed again for this finding',
                'recurrence':{'recurs_of':'r1:F1','root_cause':cause,'scope':scope}}}})
            return cli('plan-check','--run',self.run,'--video',1,expected=None)['issues']
        issues=answer('wording','the background still comes before the viewer has a reason to care')
        self.assertTrue(any(x.startswith('script_review_r2_unanswered') and 'F1' in x for x in issues), issues)
        issues=answer('structure','the treatment puts the background before the decision the viewer came for')
        self.assertFalse([x for x in issues if x.startswith('script_review_r2_unanswered')], issues)
        self.assertTrue(any('recurs_with_a_structure_cause_but_the_direction_was_not_revised' in x for x in issues), issues)
        d=json.loads((vd/'direction.json').read_text(encoding='utf-8'))
        d['treatments'][0]['movements'][0]['what']='the order that moved the depots opens the video, then the army it served'
        save(vd/'direction.json',d)
        res=cli('direction-lock','--run',self.run,'--video',1,'--revise',
                'the decision now opens the video; the background follows from the questions it raises')
        self.assertIn('script',res['affects'])                     # a structural re-plan sends the script back to work
        issues=cli('plan-check','--run',self.run,'--video',1,expected=None)['issues']
        self.assertFalse([x for x in issues if 'recurs_with_a_structure_cause' in x], issues)

    def test_a_length_change_needs_the_users_own_words(self):
        """Case G (runtime mismatch): the lock never moves silently; a revision needs a reason and the user's own words,
        and the old lock stays on record."""
        vd=self.write_plan()
        own=['length','--run',self.run,'--video',1,'--mode','own','--minutes',8,'--niche','military history',
             '--story-form','historical narrative','--refs','V001,V002','--pace-wpm',145,
             '--pace-why','the test narrator reads at this pace']
        self.assertIn('--revise',json.dumps(cli(*own,expected=2)))
        self.assertIn('approval',cli(*own,'--revise','the honest script is shorter than the lock',expected=2)['error'])
        cli(*own,'--revise','short',expected=2)                                    # a reason, not a word
        res=cli(*own,'--revise','the honest script is shorter than the lock','--user-approved','yes, eight minutes')
        lock=json.loads((vd/'length-lock.json').read_text(encoding='utf-8'))
        self.assertEqual((res['locked_target_s'],lock['target_length_s']),(480,480))
        self.assertEqual(lock['approved_by_user'],'yes, eight minutes')
        self.assertEqual(lock['history'][0]['target_length_s'],600)                # the old lock, kept whole
        self.assertNotIn('history',lock['history'][0])
        fresh=['length','--run',self.run,'--video',2,'--mode','own','--minutes',8,'--refs','V001,V002',
               '--revise','nothing is locked for this one yet','--user-approved','yes please']
        self.assertIn('Nothing to revise',cli(*fresh,expected=2)['error'])

    def test_the_decision_weighs_its_telling_against_the_length(self):
        """Case H (format mismatch) and G at the treatment stage: the decision says how its telling compares with the
        references the length came from; movements that do not add up to the length are questioned, never refused."""
        vd=self.write_plan()
        core=self.load_core()
        d=json.loads((vd/'direction.json').read_text(encoding='utf-8'))
        facts=core.direction_facts(self.run,1)
        self.assertFalse([x for x in facts['issues'] if 'length_fit' in x or 'movements' in x],facts['issues'])
        self.assertEqual(facts['length_cohort']['target_length_s'],600)
        self.assertEqual(facts['promise_timing']['T1']['minutes_before'],3.0)
        d['decision'].pop('length_fit')
        d['treatments'][1]['movements']=[{'what':'one long telling of everything in a single sweep','minutes':30},
                                         {'what':'and the ending that pays the promise off at last','minutes':10,
                                          'promise':True}]
        save(vd/'direction.json',d)
        facts=core.direction_facts(self.run,1)
        self.assertIn('decision_missing_length_fit',facts['issues'])
        # under an estimated length the size is said as a fact, and the treatment is never asked to fit the figure
        # (2026-12-07): the estimate is what the audience is used to, the story's own size is what gets locked
        said=[w for w in facts['warnings'] if 'treatment T2: its movements add up to 40 min' in w]
        self.assertTrue(said and 'beside an estimated length of 10.0 min' in said[0]
                        and 'never a size to reach' in said[0] and 'length --mode story' in said[0],facts['warnings'])
        self.assertFalse([w for w in facts['warnings'] if 'is this how it unfolds over the locked length' in w])
        self.assertFalse([x for x in facts['issues'] if 'T2' in x and 'movements' in x])
        # the narrators this narration follows are weighed (planning rules 4): missing, it is asked for
        self.assertFalse([x for x in facts['issues'] if 'pacing' in x],facts['issues'])
        d['decision'].pop('pacing'); save(vd/'direction.json',d)
        self.assertTrue(any(x.startswith('decision_missing_pacing') for x in core.direction_facts(self.run,1)['issues']))
        # a length the story set: only the telling being made is held beside it, as one of two records out of date
        lock_file=vd/'length-lock.json'
        kept=lock_file.read_bytes()
        save(lock_file,{**json.loads(kept.decode('utf-8')),'mode':'story'})
        chosen=d['decision']['treatment']
        for pick,expected in ((d['treatments'][1]['id'],1),(d['treatments'][0]['id'],0)):
            d['decision']['treatment']=pick; save(vd/'direction.json',d)
            got=[w for w in core.direction_facts(self.run,1)['warnings'] if 'the story\'s own length is locked at 10.0 min' in w]
            self.assertEqual(len(got),expected,got)
        d['decision']['treatment']=chosen; save(vd/'direction.json',d)
        lock_file.write_bytes(kept)
        # the owner's own minutes are a commitment: there the treatment is asked how it unfolds over them, as before
        cli('length','--run',self.run,'--video',1,'--mode','own','--minutes',8,'--niche','military history',
            '--story-form','historical narrative','--refs','V001,V002','--pace-wpm',145,
            '--pace-why','the test narrator reads at this pace',
            '--revise','the owner wants this one at eight minutes','--user-approved','yes, eight minutes')
        warned=core.direction_facts(self.run,1)['warnings']
        self.assertTrue(any('add up to 40 min for a 8.0-min video: is this how it unfolds over the locked length?' in w
                            for w in warned),warned)
        self.assertFalse([w for w in warned if 'beside an estimated length' in w])

    def test_review_read_runs_the_reader_restricted_in_its_own_folder(self):
        vd=self.write_plan(review_script=False)
        packet=cli('review-packet','--run',self.run,'--video',1,'--kind','script')
        stub=Path(self.tmp.name)/'stub_reader.py'
        stub.write_text('import json,os,sys\n'
                        'args=sys.argv[1:]\n'
                        'assert "--restricted" in args and args[args.index("--tools")+1]=="Read,Write", args\n'
                        'prompt=args[args.index("-p")+1]\n'
                        'assert prompt.startswith("Read only ") and os.path.samefile(os.path.dirname(prompt[10:].split(" and follow")[0]),os.getcwd()), (prompt,os.getcwd())\n'
                        'json.dump({"reviewer":"stub","developments":[{"lines":"L001-L052","what_happened":"a whole '
                        'story is told","why_it_matters":"each turn changes what they can do","why_from":"the video",'
                        '"would_be_different":"they would be stuck","learned_when":"before",'
                        '"event":"clear","significance":"clear","reward":"landed"}],'
                        '"promise":{"promised":"to see how one order decided a battle","first_delivered":"L001",'
                        '"waiting":[]},'
                        '"findings":[{"id":"F1","severity":"minor","lines":["L002"],'
                        '"problem":"the second line repeats the first one","likely_cause":"the same point again"}]},'
                        'open("findings.json","w"))\n',encoding='utf-8')
        os.environ['STUDIO_CLAUDE_BIN']=json.dumps([sys.executable,str(stub)])
        try:
            res=cli('review-read','--run',self.run,'--video',1,'--kind','script')
        finally:
            os.environ.pop('STUDIO_CLAUDE_BIN',None)
        self.assertEqual(Path(res['findings_file']),Path(packet['findings_file']))
        cli('review-record','--run',self.run,'--video',1,'--kind','script')
        self.assertTrue((vd/'reviews/script-r1-findings.json').is_file())
        self.assertIn('review-read',packet['next'])

    def test_a_finding_about_a_silence_is_revised_by_changing_the_silence(self):
        vd=self.write_plan(review_script=False)
        script=json.loads((vd/'script.json').read_text(encoding='utf-8'))
        script['lines'][4].update({**HELD,'pause_total_s':2.4,'pause_via':'edit'})
        save(vd/'script.json',script)
        _,rec=self.review('script',[{'id':'F1','severity':'minor','lines':['L005'],
                                     'problem':'the silence after this line goes on too long'}])
        script['lines'][4].pop('pause_total_s',None)
        script['lines'][4].pop('pause_via',None)
        for k in list(HELD):
            script['lines'][4].pop(k,None)
        save(vd/'script.json',script)                                   # the text is the same, the silence is gone
        self.answer_file(Path(rec['answers_file']),{'answers':{'F1':{'action':'revised','lines':['L005'],
                                                         'note':'the planned silence after this line is removed'}}})
        issues=cli('plan-check','--run',self.run,'--video',1,expected=None)['issues']
        self.assertFalse([x for x in issues if 'revised_but_unchanged' in x])

    def test_writing_signals_count_what_a_listener_hears(self):
        core=self.load_core()
        lines=[{'id':'L001','text':'This is not a retreat. It is a plan.'},
               {'id':'L002','text':'This is not a defeat. It is a choice.'},
               {'id':'L003','text':'This is not a story. It is a warning.'},
               {'id':'L004','text':'Through mountains. In winter. While fighting.'},
               {'id':'L005','text':'They marched fourteen miles, then eleven, then ten, then twenty more.'},
               {'id':'L006','text':' '.join(['word']*40)+'.'},
               {'id':'L007','text':'The column is coming down the road tonight.'},
               {'id':'L008','text':'The column is coming down the road again.'},
               {'id':'L009','text':'The column is coming down the road at last.'}]
        s=core.writing_signals(lines,'en')
        self.assertTrue(any('column is coming down' in p['phrase'] for p in s['repeated_phrases']))
        self.assertTrue(any(x['shape']=='this is not _ | it is _' and x['times']==3 for x in s['repeated_sentence_shapes']))
        self.assertTrue(any(r['to']=='L004' for r in s['fragment_runs']))
        self.assertIn('L005',s['number_dense_lines'])
        self.assertEqual(s['long_sentences'][0]['line'],'L006')
        self.assertNotIn('repeated_sentence_shapes',core.writing_signals(lines,'de'))   # English heuristics stay English

    def narrated(self):
        """A locked direction, a 10-line script in two beats, and its recorded, measured narration (one part)."""
        vd=self.write_plan()
        lines=[{'id':f'L{i:03}','text':f'Line {i} tells the viewer something new about the road ahead tonight.'} for i in range(1,11)]
        save(vd/'script.json',{'language':'en','pace_wpm':145,'lines':lines})
        direction={'narrative_job':'deliver','visual_intent':'map','sound_direction':'bed','narration_direction':'curious',
                   'delivery_plan':'the sentences carry it and the voice is left alone, because the lines are plain statements'}
        save(vd/'beat-map.json',{'target_length_s':600,'beats':[
            {'id':'B01','start_s':0,'end_s':300,'line_start':1,'line_end':5,'experience':'oriented','pace':'brisk',**direction},
            {'id':'B02','start_s':300,'end_s':600,'line_start':6,'line_end':10,'experience':'uneasy','pace':'slow',**direction}]})
        d=self.run/'50-audio/video-01'; (d/'whisper').mkdir(parents=True)
        t,segs=0.3,[]
        for row in lines:          # what Whisper would have heard: the script's own words, in time
            s0,ws=t,[]
            for w in row['text'].split():
                ws.append({'start_s':round(t,3),'end_s':round(t+0.22,3),'text':' '+w}); t+=0.27
            segs.append({'start_s':round(s0,3),'end_s':round(t-0.05,3),'text':row['text'],'words':ws}); t+=0.4
        subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-y','-f','lavfi','-i','sine=frequency=150:sample_rate=16000',
                        '-t',f'{t+0.3:.2f}','-c:a','libmp3lame','-b:a','32k',str(d/'part-001.mp3')],check=True)
        save(d/'whisper/part-001.json',{'status':'transcribed','model':'medium','segments':segs})   # cached: no Whisper run
        (d/'whisper/part-001.txt').write_text('\n'.join(f"[{s['start_s']:.1f}-{s['end_s']:.1f}] {s['text']}" for s in segs),encoding='utf-8')
        text='\n'.join(r['text'] for r in lines)
        save(d/'manifest.json',{'model_id':'eleven_v4','voice_id':'TESTID','language':'en','status':'complete',
                                'finished_parts':[1],'voice_settings':{},
                                'chunks':[{'id':1,'line_start':1,'line_end':10,'file':'part-001.mp3','characters':len(text),
                                           'text_sha256':hashlib.sha256(text.encode('utf-8')).hexdigest()}]})
        return vd,d,cli('narration-measure','--run',self.run,'--video',1)

    def test_narration_measure_reports_delivery_per_beat(self):
        vd,d,out=self.narrated()
        self.assertEqual(out['alignment_match_ratio'],1.0)
        self.assertTrue(out['delivery'] and 'file' in out['delivery'],out.get('delivery'))
        dj=json.loads((d/'delivery.json').read_text())
        self.assertEqual(set(dj['spans']),{'B01','B02'})                    # the voice, beat by beat...
        self.assertEqual(dj['spans']['B02']['intended']['pace'],'slow')     # ...next to what each beat asked for
        self.assertEqual(set(dj['references']),{'V001','V002'})             # ...and to the locked references

    def shots_for_plan(self):
        """A shot plan for write_plan's five beats: one shot each, every one with its job and its own prompt."""
        ends={1:10,2:20,3:30,4:40,5:52}
        shots=[{'id':f'S{i}','beat_id':f'B0{i}','line_start':f'L{(i-1)*10+1:03}','line_end':f'L{ends[i]:03}',
                'composition':['wide','close','detail','wide','close'][i-1],
                'new_thing':f'what the viewer learns in beat {i} that the words leave out',
                'frame_prompt':f'a distinct picture {i} of the valley, {["dawn","noon","dusk","night","rain"][i-1]} light, one clear subject'}
               for i in range(1,6)]
        shots[4]['carries_significance']='the closing map shows the depots that made the march possible'
        save(self.run/'60-visuals/video-01/shot-plan.json',{'video':1,'shots':shots})
        if (self.run/'40-plans/video-01/direction-lock.json').is_file() and \
                not (self.run/'60-visuals/video-01/style-lock.json').is_file():
            cli('style-lock','--run',self.run,'--video',1,'--style-prompt','painterly, soft edges','--departs-when','photorealistic, flat vector')
        return shots

    def test_generation_follows_the_approved_plan(self):
        vd=self.write_plan()
        shots=self.shots_for_plan()
        core=self.load_core()
        stills=self.home/'stills'
        job={'op':'generate','run':str(self.run),'video':1,
             'images':[{'shot_id':'S1','prompt':shots[0]['frame_prompt']+', painterly, soft edges','out':str(stills/'S1.png')}]}
        jobp=self.home/'stills-job.json'; save(jobp,job)
        ok=cli('media-check','--job',jobp,'--kind','stills')
        self.assertTrue(ok['ok'])
        self.assertEqual(ok['direction']['items'][0]['visual_intent'],'a purposeful comparison')   # what the picture must do
        self.assertTrue(ok['direction']['visual_language'])                                         # in the locked look
        # The thumbnail needs the locked direction, not a shot; an unknown purpose is refused.
        thumb={'run':str(self.run),'video':1,'purpose':'thumbnail',
               'images':[{'prompt':'a bold close portrait of a surveyor at dawn with a broken bridge behind, painterly, soft edges',
                          'out':str(stills/'thumb.png')}]}
        save(jobp,thumb); self.assertTrue(cli('media-check','--job',jobp,'--kind','stills')['ok'])
        thumb['purpose']='poster'; save(jobp,thumb)
        self.assertIn('job_purpose_must_be:shots/treatment_preview/thumbnail/promise/look_trial',cli('media-check','--job',jobp,'--kind','stills',expected=2)['issues'])
        # A promise picture for the shelf (the subject still being chosen) needs no direction: clean words, kept in the run.
        promise={'run':str(self.run),'video':1,'purpose':'promise',
                 'images':[{'prompt':'a ripe banana on a kitchen counter with three tiny flies above it, bold flat illustration, warm light',
                            'out':str(self.run/'30-research/video-01/shelf/ours-a.png')}]}
        save(jobp,promise); pr=cli('media-check','--job',jobp,'--kind','stills')
        self.assertTrue(pr['ok']); self.assertTrue(pr['untracked'])
        promise['images'][0]['out']=str(self.home/'elsewhere.png'); save(jobp,promise)
        self.assertIn('item_1_out_must_stay_in_this_run',cli('media-check','--job',jobp,'--kind','stills',expected=2)['issues'])
        # A look trial (a candidate look tried on a picture of the director's own wording, before any shot plan) passes
        # the same way and is never recorded as a picture of the film.
        trial={'run':str(self.run),'video':1,'purpose':'look_trial',
               'images':[{'prompt':'a potato plant in flower in a garden bed, gouache and watercolour, the painting fills the picture to every edge',
                          'out':str(self.run/'60-visuals/video-01/look-trials/L1-plant.png')}]}
        save(jobp,trial); lt=cli('media-check','--job',jobp,'--kind','stills')
        self.assertTrue(lt['ok']); self.assertTrue(lt['untracked'])
        self.assertEqual(core.media_gate(trial,'stills')['records'],[{'purpose':'look_trial'}])
        trial['images'][0]['out']=str(self.home/'elsewhere.png'); save(jobp,trial)
        self.assertIn('item_1_out_must_stay_in_this_run',cli('media-check','--job',jobp,'--kind','stills',expected=2)['issues'])
        # A deliberate callback shows an earlier shot's still again: nothing to generate for it.
        shots[4]['reuses']='S1'; shots[4].pop('frame_prompt')
        save(self.run/'60-visuals/video-01/shot-plan.json',{'video':1,'shots':shots})
        save(jobp,{**job,'images':[{'shot_id':'S5','prompt':shots[0]['frame_prompt'],'out':str(stills/'S5.png')}]})
        self.assertIn('item_1_shot_S5_is_a_callback_of_S1_nothing_to_generate',cli('media-check','--job',jobp,'--kind','stills',expected=2)['issues'])
        save(jobp,job)
        self.assertTrue(cli('media-check','--job',jobp,'--kind','stills')['ok'])
        # A prompt that drifted from the approved shot, or a shot the plan doesn't have, is refused.
        drift=json.loads(json.dumps(job)); drift['images'][0]['prompt']='a rocket launch at noon, cinematic'
        save(jobp,drift)
        self.assertIn('item_1_prompt_does_not_carry_shot_S1_frame_prompt',cli('media-check','--job',jobp,'--kind','stills',expected=2)['issues'])
        drift['images'][0]['shot_id']='S99'; save(jobp,drift)
        self.assertIn('item_1_must_name_a_shot_of_the_shot_plan',cli('media-check','--job',jobp,'--kind','stills',expected=2)['issues'])
        # The workers refuse before anything loads (no run named: no ComfyUI, no model, no network).
        loose={'op':'generate','images':[{'prompt':'a carefully specified picture of the valley','out':str(stills/'x.png'),
                                          'file':'x.png'}],'tracks':[{'video':1,'caption':'a low warm drone','duration':10,'out':str(stills/'x.wav')}]}
        lp=self.home/'loose.json'; save(lp,loose)
        for worker,extra in (('image_worker.py',[]),('music_worker.py',[]),('openai_images_worker.py',['--execute'])):
            cmd=[sys.executable,str(ROOT/'scripts'/worker)]+(['--job',str(lp)] if worker.startswith('openai') else [str(lp)])+extra
            p=subprocess.run(cmd,capture_output=True,text=True,env={**os.environ,'OPENAI_API_KEY':''})
            self.assertEqual(p.returncode,2,worker+p.stdout+p.stderr)
            self.assertIn('job_must_name_its_run_and_video',p.stdout,worker)
        # Music names the beats it scores.
        music={'op':'generate','run':str(self.run),'video':1,
               'tracks':[{'video':1,'beats':['B02','B03'],'caption':'a low warm drone that thins out','duration':30,'out':str(self.home/'bed.wav'),
                          'serves':'the drone holds the waiting of B02 and thins as B03 opens up'}]}
        mp=self.home/'music-job.json'; save(mp,music)
        self.assertTrue(cli('media-check','--job',mp,'--kind','music')['ok'])
        music['tracks'][0]['beats']=['B99']; save(mp,music)
        self.assertIn('track_1_must_name_beats_of_the_beat_map',cli('media-check','--job',mp,'--kind','music',expected=2)['issues'])
        # What was made is recorded with its shot and the direction it was made under.
        gate=core.media_gate(job,'stills')
        stills.mkdir(); (stills/'S1.png').write_bytes(b'\x89PNG\r\n\x1a\n'+b'0'*2048)
        core.record_media(gate['run'],1,'stills',[{'out':str(stills/'S1.png'),**gate['records'][0]}])
        self.assertEqual(core.stills_facts(self.run,1)['issues'],['stills_missing_or_untraced:S2,S3,S4'])   # S5 shows S1's
        # A meaningful change of the chosen treatment: its earlier picture and the shot plan no longer stand...
        d=json.loads((vd/'direction.json').read_text())
        d['treatments'][0]['visual_language']+=' Colder, sparser frames throughout.'
        save(vd/'direction.json',d)
        cli('direction-lock','--run',self.run,'--video',1,'--revise','a colder, sparser look')
        self.assertTrue(any(x.startswith('stills_made_for_an_earlier_direction:S1') for x in core.stills_facts(self.run,1)['issues']))
        save(jobp,job)
        self.assertIn('shot_plan_made_for_an_earlier_direction',cli('media-check','--job',jobp,'--kind','stills',expected=2)['issues'])
        # ...until the shot plan follows the new look for real, and the job carries its new prompt.
        shots[0]['frame_prompt']='a sparse cold picture 1 of the valley, dawn light, one clear subject'
        save(self.run/'60-visuals/video-01/shot-plan.json',{'video':1,'shots':shots})
        self.assertNotIn('beat_map_made_for_an_earlier_direction',      # the look changed; the beats did not need to
                         cli('media-check','--job',jobp,'--kind','stills',expected=2)['issues'])
        self.assertIn('item_1_prompt_does_not_carry_shot_S1_frame_prompt',cli('media-check','--job',jobp,'--kind','stills',expected=2)['issues'])
        job['images'][0]['prompt']=shots[0]['frame_prompt']+', painterly'; save(jobp,job)
        # the look changed: the style lock follows it, with its reason, as a new revision (never silently)
        self.assertIn('style_lock_outdated:the_chosen_treatments_visual_language_changed:relock_with_--why',
                      cli('media-check','--job',jobp,'--kind','stills',expected=2)['issues'])
        cli('style-lock','--run',self.run,'--video',1,'--style-prompt','painterly','--departs-when','photorealistic, flat vector',
            '--why','the colder sparser look keeps only the painterly finish')
        self.assertTrue(cli('media-check','--job',jobp,'--kind','stills')['ok'])
        # Explicit reapproval accepts pictures as they are (user-supplied, say), on record.
        cli('direction-reapprove','--run',self.run,'--video',1,'--artifact','stills','--reason','the user supplies painted stills for every shot')
        sf=core.stills_facts(self.run,1)
        self.assertEqual(sf['issues'],[])
        self.assertTrue(any('explicit reapproval' in w for w in sf['warnings']))
        # A later change that doesn't touch the pictures leaves that reapproval standing.
        d=json.loads((vd/'direction.json').read_text())
        d['treatments'][0]['narrator']+=' A touch drier.'
        save(vd/'direction.json',d)
        self.assertNotIn('stills',cli('direction-lock','--run',self.run,'--video',1,'--revise','a drier narrator')['affects'])
        self.assertEqual(core.stills_facts(self.run,1)['issues'],[])
        self.assertEqual(cli('direction-lock','--run',self.run,'--video',1)['unchanged'],True)   # nothing new: nothing to do
        # A still is never changed after the generator made it, and never carries a blur or an erase: no reapproval
        # accepts either (the user, 2026-11-23: never blur; manual 04). S5 shows S1's still.
        s1=stills/'S1.png'; raw=s1.read_bytes()
        s1.write_bytes(raw+b'blurred')
        self.assertIn('stills_changed_after_the_generator_made_them:S1,S5',core.stills_facts(self.run,1)['issues'])
        s1.write_bytes(raw)
        self.assertEqual(core.stills_facts(self.run,1)['issues'],[])
        log=self.run/'60-visuals/video-01/stills-postprocess.json'
        save(log,{'edits':[{'shot_id':'S1','regions':[{'mode':'soften','sigma':3,'poly':[[0,0],[9,0],[9,9]]}]}]})
        self.assertIn('stills_carry_a_blur_or_erase_touchup:S1,S5',core.stills_facts(self.run,1)['issues'])
        save(log,{'edits':[{'shot_id':'S1','superseded_at':'2026-11-23T00:00:00+00:00',
                            'regions':[{'mode':'soften','sigma':3,'poly':[[0,0],[9,0],[9,9]]}]}]})
        self.assertEqual(core.stills_facts(self.run,1)['issues'],[])        # made again: the old touch-up is history
        soft={'shot_id':'S1','regions':[{'mode':'soften','sigma':3,'poly':[[0,0],[9,0],[9,9]]}]}
        save(log,{'edits':[dict(soft,at='2000-01-01T00:00:00+00:00')]})     # before the still was generated again
        self.assertEqual(core.stills_facts(self.run,1)['issues'],[])
        save(log,{'edits':[dict(soft,at='2999-01-01T00:00:00+00:00')]})     # after it: still in the picture
        self.assertIn('stills_carry_a_blur_or_erase_touchup:S1,S5',core.stills_facts(self.run,1)['issues'])
        save(log,{'edits':[]})

    def test_a_reader_who_knew_why_only_from_outside_makes_a_major_finding(self):
        vd=self.write_plan(review_script=False)
        dev={'lines':'L010-L020','what_happened':'the plan is dropped at the last minute',
             'why_it_matters':'it was the only way to save the season','why_from':'my own knowledge',
             'would_be_different':'the season would have been lost','learned_when':'never',
             'event':'clear','significance':'clear','reward':'landed'}
        packet,rec=self.review('script',[],developments=[dev])
        sealed=json.loads(Path(rec['record']).read_text(encoding='utf-8'))
        # S1 for the reason known only from outside; K1 because the ending is a key moment this reader never named
        self.assertEqual(sealed['derived_findings'],['S1','K1'])
        self.assertEqual((sealed['findings'][0]['severity'],sealed['findings'][0]['lines']),('major','L010-L020'))
        self.assertEqual(rec['major'],['S1'])
        self.assertIn('S1',json.loads(Path(rec['answers_file']).read_text(encoding='utf-8'))['answers'])
        self.assertEqual(sealed['developments'][0]['why_from'],'my own knowledge')      # the reader's words kept

    def test_topic_discovery_gates_the_direction_and_the_blueprint(self):
        vd=self.write_plan()
        self.assertTrue(cli('plan-check','--run',self.run,'--video',1)['ready'])
        # a value only an ending can give is not forced on every format: reward_shape says how value builds up
        blue=json.loads((vd/'blueprint.json').read_text()); blue.pop('ending_payoff'); save(vd/'blueprint.json',blue)
        self.assertIn('blueprint_missing_ending_payoff_or_reward_shape',cli('plan-check','--run',self.run,'--video',1,expected=2)['issues'])
        blue['reward_shape']='each step leaves the viewer able to do one more thing, in order'; save(vd/'blueprint.json',blue)
        self.assertTrue(cli('plan-check','--run',self.run,'--video',1)['ready'])
        # no source is checked since the owner's decision of 2026-12-10: material found anywhere locks like any other
        d=json.loads((vd/'direction.json').read_text())
        d['subject']['candidates'][0]['strongest_material'][0]['sources']=['S9']
        save(vd/'direction.json',d)
        res=cli('direction-lock','--run',self.run,'--video',1,'--revise','material found in a popular account')
        self.assertTrue(res['ok'])
        self.assertNotIn('ledger',json.dumps(res))

    def test_a_changed_value_reaches_only_the_beats_that_carry_it(self):
        vd=self.write_plan()
        self.shots_for_plan()
        d=json.loads((vd/'direction.json').read_text())
        # another candidate's research refined: nothing in production follows
        d['subject']['candidates'][1]['feasibility']='period maps and one drawn reconstruction can show the error, for this audience and this length.'
        save(vd/'direction.json',d)
        res=cli('direction-lock','--run',self.run,'--video',1,'--revise','refined the alternative')
        self.assertEqual((res['affects'],res['production_rev']),([],1))
        # a researched value said more exactly: only B05 (which carries R1), its lines and its shot
        d['subject']['value_to_carry'][0]['what']='the supply decision, not the battle plan, decided the campaign'
        save(vd/'direction.json',d)
        res=cli('direction-lock','--run',self.run,'--video',1,'--revise','R1 said more exactly')
        self.assertEqual((res['affects'],res['production_rev']),(['beat-map','script','shot-plan'],2))
        lock=json.loads((vd/'direction-lock.json').read_text())
        self.assertEqual(sorted(lock['required']['beat-map']['parts']),['B05'])
        self.assertEqual(sorted(lock['required']['script']['parts']),[f'L{i:03}' for i in range(41,53)])
        self.assertEqual(sorted(lock['required']['shot-plan']['parts']),['S5'])
        pc=cli('plan-check','--run',self.run,'--video',1,expected=2)
        self.assertIn('beat_map_made_for_an_earlier_direction:B05',pc['issues'])
        self.assertTrue(any(x.startswith('script_made_for_an_earlier_direction:L041') for x in pc['issues']))
        # B05 revisited, the other beats untouched: the beat map has followed
        bm=json.loads((vd/'beat-map.json').read_text())
        bm['beats'][4]['significance']['matters_because']='the conclusion shows that the quiet order, not the plan, decided it'
        save(vd/'beat-map.json',bm)
        pc=cli('plan-check','--run',self.run,'--video',1,expected=2)
        self.assertFalse([x for x in pc['issues'] if x.startswith('beat_map_made_for')])
        # its lines and its shot looked at and kept as they are: reapproved, on record
        cli('direction-reapprove','--run',self.run,'--video',1,'--artifact','script','--reason','the B05 lines already say the decision decided it')
        cli('direction-reapprove','--run',self.run,'--video',1,'--artifact','shot-plan','--reason','the closing map still shows the depots')
        self.assertTrue(cli('plan-check','--run',self.run,'--video',1)['ready'])
        # a new angle on the same subject is another story: the plan files, whole
        d['subject']['candidates'][0]['what_happens']='the film follows the clerk, not the general, through the two weeks before the march, for this audience and this length.'
        save(vd/'direction.json',d)
        res=cli('direction-lock','--run',self.run,'--video',1,'--revise','told from the clerk')
        self.assertEqual(res['affects'],['beat-map','script','shot-plan'])
        lock=json.loads((vd/'direction-lock.json').read_text())
        self.assertIn('baseline',lock['required']['beat-map'])
        self.assertNotIn('stills',lock['required'])

    def test_a_scoped_recheck_follows_its_lines_when_they_are_renumbered(self):
        # 2026-11-25: a researched value's re-check waits on its beat and lines by their content: a line added above
        # them renumbers them without clearing the re-check; rewriting them does.
        vd=self.write_plan(review_script=False)
        sc=json.loads((vd/'script.json').read_text(encoding='utf-8'))
        for i,l in enumerate(sc['lines'],1):
            l['text']=l['text'][:-1]+f' at step {i}.'
        save(vd/'script.json',sc)
        self.review_script()
        self.shots_for_plan()
        d=json.loads((vd/'direction.json').read_text())
        d['subject']['value_to_carry'][0]['what']='the supply decision, not the battle plan, decided the campaign'
        save(vd/'direction.json',d)
        cli('direction-lock','--run',self.run,'--video',1,'--revise','R1 said more exactly')
        sc['lines'].insert(4,{'id':'X','text':'A line added in the opening, about the order and the bridge.','pause_after_s':0})
        for i,r in enumerate(sc['lines'],1): r['id']=f'L{i:03}'
        save(vd/'script.json',sc)
        bm=json.loads((vd/'beat-map.json').read_text(encoding='utf-8'))
        for b in bm['beats']:
            b['line_start']+=0 if b['id']=='B01' else 1
            b['line_end']+=1
        save(vd/'beat-map.json',bm)
        iss=cli('plan-check','--run',self.run,'--video',1,expected=2)['issues']
        self.assertIn('beat_map_made_for_an_earlier_direction:B05',iss)
        self.assertTrue(any(x.startswith('script_made_for_an_earlier_direction:L041') for x in iss),iss)
        for l in sc['lines'][41:53]:
            l['text']=l['text'].replace('changed at step','decided by the supply order at step')
        save(vd/'script.json',sc)
        iss=cli('plan-check','--run',self.run,'--video',1,expected=None)['issues']
        self.assertFalse([x for x in iss if x.startswith('script_made_for_an_earlier_direction')],iss)

    def test_a_line_added_early_leaves_the_later_beats_and_their_shots_alone(self):
        # 2026-11-25: a beat is its direction and its words, not the numbers of its lines
        vd=self.write_plan()
        self.shots_for_plan()
        self.assertTrue(cli('shot-check','--run',self.run,'--video',1)['ready'])
        first=cli('plan-check','--run',self.run,'--video',1,expected=None)
        if not first['ready']:
            self.skipTest('the fixture plan does not pass plan-check here: '+','.join(first['issues'][:3]))
        sc=json.loads((vd/'script.json').read_text(encoding='utf-8'))
        sc['lines'].insert(4,{'id':'X','text':'A line added in the opening, about the order and the bridge.','pause_after_s':0})
        for i,r in enumerate(sc['lines'],1): r['id']=f'L{i:03}'
        save(vd/'script.json',sc)
        bm=json.loads((vd/'beat-map.json').read_text(encoding='utf-8'))
        for b in bm['beats']:
            b['line_start']+=0 if b['id']=='B01' else 1
            b['line_end']+=1
        save(vd/'beat-map.json',bm)
        sf=cli('shot-check','--run',self.run,'--video',1,expected=2)
        self.assertEqual([x for x in sf['issues'] if '_changed_since_its_shots_were_checked' in x],
                         ['beat_B01_changed_since_its_shots_were_checked:S1:update_them_or_shot-check_--keep_why_they_still_fit'])
        iss=cli('plan-check','--run',self.run,'--video',1,expected=None)['issues']
        self.assertFalse([x for x in iss if 'changed_since_its_lines_were_checked' in x],iss)
        # a beat whose direction changed while its lines did not is still named, wherever its lines now sit
        bm['beats'][2]['experience']='the viewer now feels the cost before the order, a different beat'
        save(vd/'beat-map.json',bm)
        iss=cli('plan-check','--run',self.run,'--video',1,expected=None)['issues']
        self.assertTrue(any(x.startswith('beat_B03_changed_since_its_lines_were_checked') for x in iss),iss)

    def test_research_notes_that_change_after_the_lock_ask_for_nothing(self):
        # the owner, 2026-12-10: no source or claim is tracked after the lock; the old flag still runs and does nothing
        vd=self.write_plan()
        src=self.run/'30-research/video-01/sources.md'
        src.write_text(src.read_text(encoding='utf-8').replace('A primary record of the order',
                                                               'A popular account of the order'),encoding='utf-8')
        cp=self.run/'30-research/video-01/claims.json'
        cl=json.loads(cp.read_text()); cl['claims'][0]['confidence']='legend'; save(cp,cl)
        pc=cli('plan-check','--run',self.run,'--video',1)
        self.assertFalse([w for w in pc['warnings'] if 'research changed' in w])
        self.assertFalse([x for x in pc['issues'] if 'claim' in x or 'established' in x])
        self.assertEqual(pc['creative']['production_rev'],1)
        self.assertNotIn('claim_wording',pc['creative'])
        self.assertNotIn('numbers_without_claim',pc)
        res=cli('direction-lock','--run',self.run,'--video',1,'--research-rechecked','an older command still runs')
        self.assertTrue(res['ok'] and res['unchanged'])
        self.assertNotIn('research_rechecked',res)
        self.assertNotIn('research',json.loads((vd/'direction-lock.json').read_text()))

    def test_a_changed_beat_names_only_its_own_shots(self):
        vd=self.write_plan()
        self.shots_for_plan()
        self.assertTrue(cli('shot-check','--run',self.run,'--video',1)['ready'])
        bm=json.loads((vd/'beat-map.json').read_text())
        bm['beats'][2]['visual_intent']='the same valley, seen from the other army'
        save(vd/'beat-map.json',bm)
        sf=cli('shot-check','--run',self.run,'--video',1,expected=2)
        self.assertIn('beat_B03_changed_since_its_shots_were_checked:S3:update_them_or_shot-check_--keep_why_they_still_fit',sf['issues'])
        # the other shots' stills can still be made; S3's waits for its beat
        job={'op':'generate','run':str(self.run),'video':1,
             'images':[{'shot_id':'S1','prompt':'a distinct picture 1 of the valley, dawn light, one clear subject, painterly, soft edges',
                        'out':str(self.home/'S1.png')}]}
        jobp=self.home/'job.json'; save(jobp,job)
        self.assertTrue(cli('media-check','--job',jobp,'--kind','stills')['ok'])
        job['images'][0].update(shot_id='S3',prompt='a distinct picture 3 of the valley, dusk light, one clear subject, '
                                                   'painterly, soft edges')
        save(jobp,job)
        self.assertIn('item_1_shot_S3_waits:its_beat_B03_changed_since_the_shot_plan_was_checked',
                      cli('media-check','--job',jobp,'--kind','stills',expected=2)['issues'])
        res=cli('shot-check','--run',self.run,'--video',1,'--keep','the dusk valley reads the same from either side')
        self.assertTrue(res['ready'])
        self.assertTrue(cli('shot-check','--run',self.run,'--video',1)['ready'])
        self.assertTrue(cli('media-check','--job',jobp,'--kind','stills')['ok'])

    def test_an_exact_topic_asks_the_treatment_reader_whether_it_is_still_the_request(self):
        vd=self.write_plan(lock=False)
        d=self.direction_doc()
        d['subject']['scope'].update(kind='topic',user_words='the supply order before the battle',
                                     understood_as='a video about the order that moved the depots and what it decided',
                                     boundary='a video about the battle itself or about another order would be another topic')
        save(vd/'direction.json',d)
        packet=cli('review-packet','--run',self.run,'--video',1,'--kind','treatment')
        text=Path(packet['packet']).read_text(encoding='utf-8')
        self.assertIn('What was asked for',text); self.assertIn('the supply order before the battle',text)
        save(Path(packet['findings_file']),{'reviewer':'test reader','findings':[]})
        res=cli('review-record','--run',self.run,'--video',1,'--kind','treatment',expected=2)   # the question unanswered
        self.assertIn('on_request: treatment A needs',json.dumps(res))
        doc={'reviewer':'test reader','findings':[],'on_request':{'A':'yes: it follows the order','B':'no: it is about the battle'}}
        save(Path(packet['findings_file']),doc)
        rec=cli('review-record','--run',self.run,'--video',1,'--kind','treatment')
        self.assertEqual(rec['major'],['Q1'])
        sealed=json.loads(Path(rec['record']).read_text(encoding='utf-8'))
        self.assertEqual(sealed['derived_findings'],['Q1'])
        self.assertEqual(sealed['findings'][0]['treatment'],'B')
        # the finding is answered before the treatments can be read again or locked
        self.assertIn('Q1',json.dumps(cli('review-packet','--run',self.run,'--video',1,'--kind','treatment',expected=2)))

    def test_an_interrupted_research_resumes_from_its_files(self):
        self.lock_niche()
        cli('length','--run',self.run,'--video',1,'--mode','standard','--niche','military history',
            '--story-form','historical narrative','--refs','V001,V002','--pace-wpm',145,'--pace-why','the test narrator reads at this pace')
        vd=self.run/'40-plans/video-01'
        save(vd/'blueprint.json',{'audience_promise':'Understood decision','title':'A test title'})
        self.measure_refs()
        d=self.direction_doc()
        sel,vals=d['subject'].pop('selection'),d['subject'].pop('value_to_carry')   # stopped mid-research
        save(vd/'direction.json',d)
        self.review('treatment',[],{})
        res=json.dumps(cli('direction-lock','--run',self.run,'--video',1,expected=2))
        self.assertIn('subject_selection_must_name_a_listed_candidate',res)
        self.assertIn('subject_needs_value_to_carry_with_distinct_ids',res)
        d['subject'].update(selection=sel,value_to_carry=vals)                        # resumed: the files hold everything
        save(vd/'direction.json',d)
        self.assertTrue(cli('direction-lock','--run',self.run,'--video',1)['ok'])

    def test_the_research_reaches_the_pictures_and_the_music(self):
        vd=self.write_plan()
        shots=self.shots_for_plan()
        jobp=self.home/'job.json'
        save(jobp,{'op':'generate','run':str(self.run),'video':1,
                   'images':[{'shot_id':'S5','prompt':shots[4]['frame_prompt']+', painterly, soft edges','out':str(self.home/'S5.png')}]})
        item=cli('media-check','--job',jobp,'--kind','stills')['direction']['items'][0]
        self.assertEqual(item['carries_values'][0]['id'],'R1')
        self.assertEqual(item['carries_values'][0]['certainty'],'established')
        self.assertTrue(item['matters_because'] and item['carries_significance'])
        save(jobp,{'run':str(self.run),'video':1,'tracks':[{'beats':['B05'],'caption':'a low pulse under the conclusion',
                                                             'serves':'a low pulse that lets the conclusion land without pushing it'}]})
        beat=cli('media-check','--job',jobp,'--kind','music')['direction']['items'][0]['beats']['B05']
        self.assertEqual(beat['key_moment'],'the earned conclusion')
        self.assertTrue(beat['matters_because'])

    def look_at_pictures(self, files, result='clean', expected=0, **extra):
        lp=self.home/'looks.json'
        save(lp,{'looks':[{'file':str(f),'result':result,'note':'a ridge road in snow at dawn, nobody hurt',**extra} for f in files]})
        return cli('content-review','--run',self.run,'--video',1,'--pictures','--file',lp,expected=expected)

    def test_edit_follows_the_retimed_shots_and_beats(self):
        vd,d,_=self.narrated()
        subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-y','-i',str(d/'part-001.mp3'),str(d/'narration.wav')],check=True)
        shots=[{'id':'S1','beat_id':'B01','line_start':'L001','line_end':'L005','composition':'wide',
                'new_thing':'the road the narrator is talking about, from above','frame_prompt':'a long road through snow seen from a ridge at dawn'},
               {'id':'S2','beat_id':'B02','line_start':'L006','line_end':'L010','composition':'close',
                'new_thing':'the hands that will have to fix the bridge','frame_prompt':'cold hands holding a coil of rope beside a broken bridge'}]
        save(self.run/'60-visuals/video-01/shot-plan.json',{'video':1,'shots':shots})
        cli('retime-shots','--run',self.run,'--video',1)
        plan=json.loads((self.run/'70-edit/video-01/edit-plan.json').read_text())
        self.assertEqual((plan['direction']['treatment'],plan['direction']['production_rev']),('T1',1))   # made under the locked direction
        self.assertTrue(plan['direction']['visual_language'] and plan['direction']['sound'])     # the editor gets the treatment's look and sound
        self.assertEqual(plan['shots'][1]['direction']['pace'],'slow')                           # each shot carries its beat's direction
        self.assertEqual([b['id'] for b in plan['beats']],['B01','B02'])
        # The stills are made through the gate and recorded with their shots.
        core=self.load_core()
        stills=self.home/'stills'; stills.mkdir()
        sl=self.run/'60-visuals/video-01/style-lock.json'
        if not sl.is_file():
            cli('style-lock','--run',self.run,'--video',1,'--style-prompt','ink wash','--departs-when','photorealistic, flat vector')
        style=json.loads(sl.read_text(encoding='utf-8'))['style_prompt']
        job={'run':str(self.run),'video':1,'images':[{'shot_id':s['id'],'prompt':s['frame_prompt']+', '+style,
                                                      'out':str(stills/f"{s['id']}.png")} for s in shots]}
        gate=core.media_gate(job,'stills'); self.assertTrue(gate['ok'],gate['issues'])
        for it in job['images']:
            Path(it['out']).write_bytes(b'\x89PNG\r\n\x1a\n'+b'0'*2048)
        core.record_media(gate['run'],1,'stills',[{'out':it['out'],**rec} for it,rec in zip(job['images'],gate['records'])])
        # timeline.json as read back from CapCut: each clip's own picture file (CapCut writes C:/ paths).
        tdir=self.run/'70-edit/video-01'
        seg=[{'start_s':s['start_s'],'end_s':s['end_s'],'beat_id':s['beat_id'],'shot_id':s['id'],'purpose':'the shot\'s job',
              'asset_path':str(stills/f"{s['id']}.png").replace('\\','/')} for s in plan['shots']]
        timeline={'canvas':'1920x1080','visual_segments':seg,
                  'audio_tracks':[{'kind':'narration','file':str(d/'narration.wav'),'start_s':0,'end_s':plan['edit_duration_s']},
                                  {'kind':'music','file':str(self.home/'bed.wav'),'start_s':0,'end_s':5,'beats':['B01']}]}
        save(tdir/'timeline.json',timeline)
        def trace():
            res=cli('timeline-check','--run',self.run,'--video',1,expected=2)
            return res,[x for x in res['issues'] if x.startswith(('visual_','shot_','edit_plan','audio_track','stills_'))]
        res,found=trace()
        self.assertEqual(found,['audio_track_2_music_without_provenance'])   # every cut traced; the bed is not
        # Every picture CapCut shows is looked at whole before the edit passes; a look holds for that exact file.
        self.assertIn('pictures_not_content_checked:2:S1.png,S2.png',res['issues'])
        bad=self.look_at_pictures([stills/'S1.png'],result='issue',expected=2)            # an issue names its category
        self.assertTrue(any('needs_its_category' in x for x in bad['details']))
        self.look_at_pictures([stills/'S1.png',stills/'S2.png'])
        self.assertFalse([x for x in trace()[0]['issues'] if x.startswith('pictures_')])
        self.look_at_pictures([stills/'S2.png'],result='issue',category='graphic_injury')
        self.assertIn('pictures_with_a_content_issue:1:S2.png',trace()[0]['issues'])
        # A wrongly formed person or animal is an issue with a category of its own (the owner, 2026-12-09: in every
        # style). Whether one is wrongly formed is the look's to say; the tool only keeps what the look said.
        self.assertIn('malformed_being',core.LOOK_CATEGORIES)
        self.look_at_pictures([stills/'S2.png'],result='issue',category='malformed_being')
        self.assertIn('pictures_with_a_content_issue:1:S2.png',trace()[0]['issues'])
        odd=self.look_at_pictures([stills/'S2.png'],result='issue',category='looks_a_bit_odd',expected=2)
        self.assertTrue(any('needs_its_category' in x for x in odd['details']))
        (stills/'S2.png').write_bytes(b'\x89PNG\r\n\x1a\n'+b'1'*2048)                  # remade through the gate: looked at again
        core.record_media(gate['run'],1,'stills',[{'out':str(stills/'S2.png'),**gate['records'][1]}])
        self.assertIn('pictures_not_content_checked:1:S2.png',trace()[0]['issues'])
        self.look_at_pictures([stills/'S2.png'])
        # The bed made through the gate for the beat it scores; the gate hands the agent that beat's sound direction.
        mjob={'op':'generate','run':str(self.run),'video':1,'tracks':[{'video':1,'beats':['B01'],'duration':5,
                                                                      'serves':'a quiet bed under the opening that never leads it',
              'caption':'a low warm drone that thins out','out':str(self.home/'bed.wav')}]}
        mg=core.media_gate(mjob,'music'); self.assertTrue(mg['ok'],mg['issues'])
        self.assertEqual(mg['direction']['items'][0]['beats']['B01']['sound_direction'],'bed')
        core.record_media(mg['run'],1,'music',[{'out':mjob['tracks'][0]['out'],**mg['records'][0]}])
        res,found=trace()
        self.assertEqual(found,[])
        # The project's canvas is the film's own size (film-size): another YouTube canvas would export the wrong master.
        save(tdir/'timeline.json',{**timeline,'canvas':'2560x1440'})
        self.assertIn('canvas_2560x1440_is_not_this_films_1920x1080:capcut-prep_--canvas_1920x1080_on_a_fresh_project_(film-size)',
                      trace()[0]['issues'])
        save(tdir/'timeline.json',timeline)
        self.assertFalse([x for x in trace()[0]['issues'] if x.startswith('canvas_')])
        # Pictures swapped in CapCut, a clip relabelled to another beat, a bed moved outside its beats.
        a,b=timeline['visual_segments'][0]['asset_path'],timeline['visual_segments'][1]['asset_path']
        timeline['visual_segments'][0]['asset_path'],timeline['visual_segments'][1]['asset_path']=b,a
        timeline['visual_segments'][1]['beat_id']='B01'
        timeline['audio_tracks'][1].update({'beats':['B02'],'start_s':0,'end_s':1})
        save(tdir/'timeline.json',timeline)
        res,found=trace()
        for issue in ('visual_1_shows_the_still_of_shot_S2','visual_2_beat_differs_from_its_shot',
                      'audio_track_2_plays_outside_its_beats'):
            self.assertIn(issue,res['issues'])
        # The cut put back as it was.
        timeline['visual_segments'][0]['asset_path'],timeline['visual_segments'][1]['asset_path']=a,b
        timeline['visual_segments'][1]['beat_id']='B02'
        timeline['audio_tracks'][1].update({'beats':['B01'],'start_s':0,'end_s':5})
        save(tdir/'timeline.json',timeline)
        self.assertEqual(trace()[1],[])
        # The look changes: the stills and the edit plan no longer stand; the bed does (the sound didn't change).
        dd=json.loads((vd/'direction.json').read_text())
        dd['treatments'][0]['visual_language']+=' Colder light throughout.'
        save(vd/'direction.json',dd)
        cli('direction-lock','--run',self.run,'--video',1,'--revise','colder light')
        res,found=trace()
        self.assertIn('edit_plan_made_for_an_earlier_direction',found)
        self.assertTrue(any(x.startswith('stills_made_for_an_earlier_direction') for x in found))
        self.assertFalse([x for x in found if 'music' in x])
        # The shot plan changed its structure after the retime: the edit plan no longer describes it.
        shots[1]['line_start']='L007'; shots[0]['line_end']='L006'
        save(self.run/'60-visuals/video-01/shot-plan.json',{'video':1,'shots':shots})
        self.assertIn('edit_plan_outdated_rerun_retime_shots',cli('timeline-check','--run',self.run,'--video',1,expected=2)['issues'])

    # ---------------------------------------------------------------- a shot that moves (clips)
    MOTION='The cold hands slowly pull the rope tight and its frayed end swings once, then everything is still.'

    def video_worker(self):
        spec=importlib.util.spec_from_file_location('ltx_video_worker_t', ROOT/'scripts/video_worker.py')
        vw=importlib.util.module_from_spec(spec); spec.loader.exec_module(vw)
        return vw

    def moving_shot_run(self):
        """narrated(), two shots (S1 a still, S2 a shot that moves), the edit timed, both stills made through the gate
        as small real pictures inside the run."""
        vd,d,_=self.narrated()
        subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-y','-i',str(d/'part-001.mp3'),str(d/'narration.wav')],check=True)
        shots=[{'id':'S1','beat_id':'B01','line_start':'L001','line_end':'L005','composition':'wide',
                'new_thing':'the road the narrator is talking about, from above','frame_prompt':'a long road through snow seen from a ridge at dawn'},
               {'id':'S2','beat_id':'B02','line_start':'L006','line_end':'L010','composition':'close',
                'new_thing':'the hands that will have to fix the bridge','frame_prompt':'cold hands holding a coil of rope beside a broken bridge',
                'medium':'clip','motion':{'prompt':self.MOTION,'seconds':4}}]
        vis=self.run/'60-visuals/video-01'
        save(vis/'shot-plan.json',{'video':1,'shots':shots})
        cli('retime-shots','--run',self.run,'--video',1)
        core=self.load_core()
        stills=vis/'stills'; stills.mkdir(parents=True,exist_ok=True)
        cli('style-lock','--run',self.run,'--video',1,'--style-prompt','ink wash','--departs-when','photorealistic, flat vector')
        style=json.loads((vis/'style-lock.json').read_text(encoding='utf-8'))['style_prompt']
        job={'run':str(self.run),'video':1,'images':[{'shot_id':s['id'],'prompt':s['frame_prompt']+', '+style,
                                                      'out':str(stills/f"{s['id']}.png")} for s in shots]}
        gate=core.media_gate(job,'stills'); self.assertTrue(gate['ok'],gate['issues'])
        for k,it in enumerate(job['images']):
            subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-y','-f','lavfi','-i',
                            f'testsrc2=s=384x216:r=1,hue=h={90*k}','-frames:v','1',it['out']],check=True)
        core.record_media(gate['run'],1,'stills',[{'out':it['out'],**rec} for it,rec in zip(job['images'],gate['records'])])
        return vd,d,core,shots,stills

    def clip_item(self, core, shots, stills, **change):
        place=core.clip_path(self.run,1,'S2')
        dur=next(s['duration_s'] for s in json.loads((self.run/'70-edit/video-01/edit-plan.json').read_text())['shots'] if s['id']=='S2')
        return {'shot_id':'S2','mode':'i2v','image':str(stills/'S2.png'),
                'prompt':'Use the provided start image as the first frame. '+shots[1]['motion']['prompt'],
                'seconds':4,'fps':30,'width':384,'height':216,'seed':1,'raw_out':str(place.parent/'raw'/'S2.t1.mp4'),
                'conform':{'out':str(place),'shot_s':dur,'lead_hold_s':0},**change}

    def test_a_take_may_continue_the_last_frame_of_another(self):
        # The owner's rule (2026-12-06): takes of one continuous scene are connected, never cut or jumped: take 2 starts on
        # take 1's last frame and ends on its own still (first and last frame). Planned as "start_from", checked here.
        vd,d,core,shots,stills=self.moving_shot_run()
        s1={**shots[0],'medium':'clip','motion':{'prompt':self.MOTION,'seconds':4}}
        s2={**shots[1],'motion':{'prompt':self.MOTION,'seconds':4,'mode':'flf','start_from':'S1'}}
        planned=lambda *sh: core.clip_plan_facts(list(sh),[])[0]
        self.assertEqual(planned(s1,s2),[])                                  # its own still is where it ends: nothing to name
        self.assertEqual(core.end_still_id(s2),'S2')
        self.assertEqual(core.end_still_id({**s2,'motion':{**s2['motion'],'end_still':'S1'}}),'S1')
        self.assertEqual(core.end_still_id(s1),'')
        s2i={**s2,'motion':{**s2['motion'],'mode':'i2v'}}
        self.assertTrue(planned(s1,s2i)[0].startswith('shot_S2_motion_start_from_needs_mode_flf'))
        self.assertTrue(planned(s1,{**s2,'motion':{**s2['motion'],'start_from':'S2'}})[0].startswith('shot_S2_motion_start_from_needs_another_clip'))
        self.assertTrue(planned(shots[0],s2)[0].startswith('shot_S2_motion_start_from_needs_another_clip'))   # S1 is a still here
        s1c={**s1,'motion':{**s1['motion'],'mode':'flf','start_from':'S2'}}
        self.assertIn('shot_S1_motion_start_from_goes_round_in_a_circle',planned(s1c,s2))
        # a plan without start_from is made and recorded as before (its sha is unchanged); with it, another take
        old=core.motion_sha(s1)
        self.assertEqual(old,core.canonical_sha({'prompt':core._norm(self.MOTION),'mode':'i2v','end_still':'','seconds':4.0,'fps':30}))
        self.assertNotEqual(core.motion_sha(s2),core.motion_sha({**s2,'motion':{k:v for k,v in s2['motion'].items() if k!='start_from'}}))
        # the start frame: cut by the kit from the source's take as it is now, unchanged, for this shot
        vis=self.run/'60-visuals/video-01'
        raw=vis/'clips/raw/S1.t1.mp4'; raw.parent.mkdir(parents=True,exist_ok=True)
        subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-y','-f','lavfi','-i','testsrc2=s=384x216:r=30','-t','1',str(raw)],check=True)
        prov={core._pkey(core.clip_path(self.run,1,'S1')):{'raw':str(raw)}}
        start=core.clip_start_frame_path(self.run,1,'S2'); start.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy(stills/'S1.png',start)
        self.assertTrue(core.clip_start_issues(self.run,1,'S2','S1',str(stills/'S1.png'),prov,'x')[0][0].startswith('x_must_be_the_start_frame'))
        doc={'source_shot':'S1','source_raw_sha256':core.file_sha256(raw),'frame_sha256':core.file_sha256(start)}
        save(start.with_suffix('.json'),doc)
        found,rec=core.clip_start_issues(self.run,1,'S2','S1',str(start),prov,'x')
        self.assertEqual((found,rec['frame_sha256']),([],doc['frame_sha256']))
        shutil.copy(raw,vis/'clips/raw/S1.t2.mp4'); raw.write_bytes(raw.read_bytes()+b'x')         # the source take was made again
        self.assertEqual(core.clip_start_issues(self.run,1,'S2','S1',str(start),prov,'x')[0],['x_start_frame_is_from_an_older_take_of_shot_S1'])
        start.write_bytes(start.read_bytes()+b'x')                                                    # a frame that is not the one the kit cut
        self.assertIn('x_start_frame_is_not_the_one_the_kit_cut_from_shot_S1_take',core.clip_start_issues(self.run,1,'S2','S1',str(start),prov,'x')[0])
        self.assertEqual(core.clip_start_issues(self.run,1,'S2','S1',str(start),{},'x')[0][-1],'x_shot_S1_has_no_take_to_continue')

    def test_a_take_that_continues_another_is_gated_and_follows_its_source(self):
        vd,d,core,shots,stills=self.moving_shot_run()
        shots=[{**shots[0],'medium':'clip','motion':{'prompt':self.MOTION,'seconds':4}},
               {**shots[1],'motion':{'prompt':self.MOTION,'seconds':4,'mode':'flf','start_from':'S1'}}]
        vis=self.run/'60-visuals/video-01'
        save(vis/'shot-plan.json',{'video':1,'shots':shots})
        cli('retime-shots','--run',self.run,'--video',1)
        self.look_at_pictures([stills/'S1.png',stills/'S2.png'])
        head='Use the provided start image as the first frame. '
        def item(sid,**kw):
            place=core.clip_path(self.run,1,sid)
            return {'shot_id':sid,'mode':'i2v','image':str(stills/f'{sid}.png'),'prompt':head+self.MOTION,'seconds':4,'fps':30,
                    'width':384,'height':216,'seed':1,'raw_out':str(place.parent/'raw'/f'{sid}.t1.mp4'),**kw}
        def gate(it): return core.media_gate({'op':'generate','run':str(self.run),'video':1,'clips':[it]},'clips')
        def make(sid,it):
            g=gate(it); self.assertTrue(g['ok'],g['issues'])
            raw=Path(it['raw_out']); raw.parent.mkdir(parents=True,exist_ok=True)
            subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-y','-f','lavfi','-i','testsrc2=s=320x180:r=30:d=4',
                            '-pix_fmt','yuv420p',str(raw)],check=True)
            core.record_media(self.run,1,'clips',[{'out':g['records'][0]['clip'],**g['records'][0],'mode':it['mode'],'seconds':4.0,
                                                     'fps':30,'seed':1,'raw':str(raw),'raw_sha256':core.file_sha256(raw)}])
            return raw
        raw1=make('S1',item('S1'))
        # the continuing take is refused until its start frame is the one cut from the source's take
        start=core.clip_start_frame_path(self.run,1,'S2')
        item2=item('S2',mode='flf',image=str(start),end_image=str(stills/'S2.png'))
        self.assertTrue(gate(item2)['issues'][0].startswith('item_1_image_start_frame_not_cut_yet'))
        self.assertTrue(gate({**item2,'image':str(stills/'S1.png')})['issues'][0].startswith('item_1_image_must_be_the_start_frame'))
        start.parent.mkdir(parents=True,exist_ok=True)
        subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-y','-sseof','-0.1','-i',str(raw1),'-update','1',str(start)],check=True)
        save(start.with_suffix('.json'),{'source_shot':'S1','source_raw_sha256':core.file_sha256(raw1),'frame_sha256':core.file_sha256(start)})
        g=gate(item2); self.assertTrue(g['ok'],g['issues'])
        rec=g['records'][0]
        self.assertEqual((rec['start_from'],rec['end_still'],rec['start_take_sha256']),('S1','S2',core.file_sha256(raw1)))
        self.assertEqual(rec['still_sha256'],core.file_sha256(stills/'S2.png'))               # its own still, which it ends on
        # an end still of another shot is still allowed; the end image must be the one the plan names
        self.assertTrue(gate({**item2,'end_image':str(stills/'S1.png')})['issues'][0].startswith('item_1_end_image_is_not_the_current_still_of_shot_S2'))
        make('S2',item2)
        mark='clips_continue_a_take_that_was_made_again'
        self.assertFalse([x for x in core.clips_facts(self.run,1)['issues'] if x.startswith(mark)])
        raw1.write_bytes(raw1.read_bytes()+b'x')                                       # S1's take is made again
        self.assertTrue([x for x in core.clips_facts(self.run,1)['issues'] if x.startswith(mark)])

    def test_how_a_film_opens_and_what_it_is_made_of_is_the_directors(self):
        # Every composition is open (the owner, 2026-12-08; the moving opening of 2026-11-30 is withdrawn): a film may
        # open on a held still, be all takes, all stills or any mix. Nothing is asked and no figure about it is shown.
        vd,d,core,shots,stills=self.moving_shot_run()
        sf=core.shot_facts(self.run,1)                                                    # the fixture opens on a still
        self.assertNotIn('opening',sf['pictures'])
        self.assertFalse([w for w in sf['warnings'] if 'the opening' in w or 'opens on' in w])
        self.assertFalse([x for x in sf['issues'] if 'opening' in x])
        for name in ('opening_motion','opening_motion_issue','opening_still_approved','OPENING_MOVES_S'):
            self.assertFalse(hasattr(core,name),name)                                      # the rule is gone, not asleep
        lock=json.loads((vd/'direction-lock.json').read_text(encoding='utf-8'))
        self.assertEqual(lock['planning_rules'],10)                                        # 7 keeps its place: the numbers stand
        # a note left in craft-choices.json from the old rule is read by nobody and breaks nothing
        save(vd/'craft-choices.json',{'choices':[{'measure':'opening_motion','user_words':'keep this opening still',
             'why':'this film opens on one held photograph of the letter and the owner asked for it to stay still'}]})
        again=core.shot_facts(self.run,1)
        self.assertEqual(again['issues'],sf['issues'])
        self.assertFalse([w for w in again['warnings'] if 'opening' in w])
        (vd/'craft-choices.json').unlink()
        # all takes, or none: the plan of the shots that move has nothing to say about how many there are
        s1_moves={**shots[0],'medium':'clip','motion':{'prompt':self.MOTION,'seconds':4}}
        s2_holds={k:v for k,v in shots[1].items() if k not in ('medium','motion')}
        all_takes=core.clip_plan_facts([s1_moves,shots[1]],[])
        self.assertEqual((all_takes[0],all_takes[1]),([],[]))
        self.assertEqual(all_takes[3]['shots'],['S1','S2'])
        self.assertEqual(core.clip_plan_facts([shots[0],s2_holds],[]),([],[],[],None))
        # the final read asks about an opening that moves only where the opening does move
        self.assertNotIn('meant to move',core.FINAL_MOTION)
        self.assertIn('what those words are about',core.FINAL_MOTION)
        # the size a take is made at follows the film's: the usual one, and the larger for a 2560 film's short takes
        on_twos={**shots[1],'motion':{**shots[1]['motion'],'seconds':5,'fps':15}}
        size=lambda shot,film=None: core.clip_plan_facts([shots[0],shot],[],film)[3]['takes'][0]['size']
        vs=core.video_settings(); usual=f"{vs['width']}x{vs['height']}"; large=f"{vs['large_width']}x{vs['large_height']}"
        self.assertEqual((size(shots[1]),size(on_twos),size(on_twos,(1920,1080))),(usual,usual,usual))
        self.assertEqual((size(shots[1],(2560,1440)),size(on_twos,(2560,1440))),(usual,large))   # 4 s at 30 does not fit the larger

    def test_a_new_film_is_made_at_2560x1440_and_its_size_is_set_before_its_first_picture(self):
        # The owner, 2026-12-09: 2560x1440 is the default for everything. A run as init makes it and a clone are that size;
        # 1920x1080 is chosen with film-size (the user's word). The stills, the kit's canvas and a take's size follow the
        # run's own size, and a run made before keeps the 1920x1080 it recorded (this class's own run stands for one).
        core=self.load_core()
        self.assertEqual(core.FILM_SIZE_NEW,(2560,1440))
        fresh=Path(cli('init','--references',self.home/'references','--workspace',self.home/'fresh','--slug','fresh')['run'])
        self.assertEqual((core.film_size(fresh),core.stills_size(fresh)),((2560,1440),(2560,1440)))
        vs=core.video_settings()
        usual=(int(vs['width']),int(vs['height'])); large=(int(vs['large_width']),int(vs['large_height']))
        got=cli('film-size','--run',fresh)
        self.assertEqual((got['film'],got['stills'],got['canvas'],got['changed']),('2560x1440','2560x1440','2560x1440',False))
        self.assertEqual((got['takes_made_at'],got['short_takes_made_at']),('%dx%d'%usual,'%dx%d'%large))
        self.assertIn('one of: 1920x1080, 2560x1440',cli('film-size','--run',fresh,'--size','3840x2160',expected=2)['error'])
        # a run made before the choice existed, and a clone of it: the old one stays, the clone is a new film
        self.assertEqual((core.film_size(self.run),core.stills_size(self.run)),((1920,1080),(1920,1088)))
        old=cli('film-size','--run',self.run)
        self.assertEqual((old['film'],old['stills'],old['takes_made_at']),('1920x1080','1920x1088','%dx%d'%usual))
        self.assertNotIn('short_takes_made_at',old)
        clone=Path(cli('clone','--from-run',self.run,'--workspace',self.home/'clones','--slug','again')['run'])
        self.assertEqual((core.film_size(clone),core.film_size(self.run)),((2560,1440),(1920,1080)))
        # the user's word: 1920x1080, and back again while the run has no picture
        got=cli('film-size','--run',fresh,'--size','1920x1080')
        self.assertEqual((got['film'],got['stills'],got['canvas'],got['changed']),('1920x1080','1920x1088','1920x1080',True))
        fmt=json.loads((fresh/'state.json').read_text(encoding='utf-8'))['format']
        self.assertEqual((fmt['width'],fmt['height'],fmt['fps'],fmt['aspect']),(1920,1080,30,'16:9'))
        if str(ROOT/'scripts') not in sys.path: sys.path.insert(0,str(ROOT/'scripts'))
        import director_kit as dk
        self.assertEqual((dk.Kit(fresh,1).canvas,dk._stills_size(fresh)),((1920,1080),(1920,1088)))
        self.assertTrue(cli('film-size','--run',fresh,'--size','2560x1440')['changed'])
        # the kit's canvas (the drawings' and the CapCut project's) and the stills it asks for follow the film
        self.assertEqual((dk.Kit(fresh,1).canvas,dk._stills_size(fresh)),((2560,1440),(2560,1440)))
        self.assertEqual(dk.Kit(fresh,1,canvas=(1280,720)).canvas,(1280,720))                  # a canvas given is kept
        # a take: the usual size, or the larger one for this film's short takes, inside what this PC carries
        fits=int(float(vs['max_megapixel_frames'])/(large[0]*large[1]/1e6))
        self.assertEqual((core.take_size(2560,fits,vs),core.take_size(2560,fits+1,vs)),(large,usual))
        self.assertEqual(core.take_size(1920,9,vs),usual)                                      # a 1920 film's takes are as before
        self.assertEqual(core.take_size(2560,9,{**vs,'large_width':None,'large_height':None}),usual)
        # once the run has a picture the film keeps its size
        still=fresh/'60-visuals/video-01/stills/S1.png'; still.parent.mkdir(parents=True,exist_ok=True); still.write_bytes(b'x')
        kept=cli('film-size','--run',fresh,'--size','1920x1080',expected=2)
        self.assertIn('already has pictures made for 2560x1440',kept['error'])
        self.assertEqual(core.film_size(fresh),(2560,1440))

    def test_a_clip_shot_is_planned_and_gated_like_a_still(self):
        vd,d,core,shots,stills=self.moving_shot_run()
        # the plan: facts for the director, never a count to reach; a production of stills gets none of it
        sf=core.shot_facts(self.run,1)
        self.assertEqual(sf['clips']['shots'],['S2'])
        self.assertGreater(sf['clips']['gpu_minutes_forecast'],0)
        self.assertEqual(core.clip_plan_facts([shots[0]],[]),([],[],[],None))
        def planned(**motion):
            s2=json.loads(json.dumps(shots[1])); s2['motion'].update(motion)
            s2['motion']={k:v for k,v in s2['motion'].items() if v is not None}
            return core.clip_plan_facts([shots[0],s2],[])[0]
        self.assertEqual(planned(),[])
        self.assertEqual(planned(fps=15,seconds=10),[])                     # on twos: a longer take inside the same memory
        self.assertTrue(planned(seconds=12)[0].startswith('shot_S2_take_asks_more_than_this_pc_carries:'))
        self.assertEqual(planned(fps=24),['shot_S2_motion_fps_must_be:30/15'])
        self.assertTrue(planned(prompt='it moves')[0].startswith('shot_S2_motion_missing_prompt'))
        self.assertTrue(planned(mode='flf')[0].startswith('shot_S2_motion_flf_needs_end_still'))
        self.assertEqual(planned(mode='flf',end_still='S1'),[])
        self.assertEqual(planned(mode='flf',end_still='S2'),[])             # its own still at both ends: held in place
        self.assertTrue(planned(mode='flf',end_still='S9')[0].startswith('shot_S2_motion_flf_needs_end_still'))
        self.assertEqual(planned(end_still='S1'),['shot_S2_motion_end_still_needs_mode_flf'])
        self.assertEqual(planned(sound='loud'),['shot_S2_motion_sound_must_be:drop/keep'])
        self.assertEqual(core.clip_plan_facts([shots[0],{**shots[1],'medium':'gif'}],[])[0],['shot_S2_medium_must_be_still_or_clip'])
        self.assertTrue(core.clip_plan_facts([shots[0],{k:v for k,v in shots[1].items() if k!='motion'}],[])[0][0]
                        .startswith('shot_S2_clip_needs_its_motion'))
        # the gate: the take is made from the shot's own still, as it stands and looked at, saying the shot's motion
        item=self.clip_item(core,shots,stills)
        job={'op':'generate','run':str(self.run),'video':1,'clips':[item]}
        self.assertEqual(core.media_gate(job,'clips')['issues'],['item_1_image_still_not_looked_at_yet:content-review_--video_1_--pictures'])
        self.look_at_pictures([stills/'S1.png',stills/'S2.png'])
        gate=core.media_gate(job,'clips'); self.assertTrue(gate['ok'],gate['issues'])
        self.assertEqual(gate['direction']['items'][0]['motion']['seconds'],4)
        self.assertEqual(gate['records'][0]['clip'],str(core.clip_path(self.run,1,'S2')))
        def refused(**change):
            return core.media_gate({**job,'clips':[self.clip_item(core,shots,stills,**change)]},'clips')['issues']
        self.assertIn('item_1_prompt_does_not_carry_shot_S2_motion_prompt',refused(prompt='a rocket launch at noon, cinematic and loud'))
        self.assertTrue(refused(shot_id='S1')[0].startswith('item_1_shot_S1_is_not_a_clip_shot'))
        self.assertIn('item_1_mode_seconds_or_fps_differ_from_shot_S2_motion',refused(seconds=6))
        self.assertTrue(refused(raw_out=str(self.home/'x.mp4'))[0].startswith('item_1_raw_out_must_be_in:'))
        self.assertTrue(refused(image=str(stills/'S1.png'))[0].startswith('item_1_image_is_not_the_current_still_of_shot_S2'))
        self.assertTrue(refused(conform={'out':item['conform']['out'],'shot_s':item['conform']['shot_s']+1,'lead_hold_s':0})[0]
                        .startswith('item_1_conform_differs_from_shot_S2'))
        self.assertTrue(refused(sound_out=str(self.run/'50-audio/sfx/video-01/clip-S2.wav'))[0].startswith('item_1_sound_out_given_but'))
        self.assertEqual(refused(conform=None),[])                          # a take may be made before the edit is timed
        # a still changed after the generator made it is no source for a take
        raw=(stills/'S2.png').read_bytes(); (stills/'S2.png').write_bytes(raw+b'x')
        self.assertIn('item_1_image_still_changed_after_the_generator_made_it',refused())
        (stills/'S2.png').write_bytes(raw)
        # a trial of the motion needs no shot and leaves no record; it is never cut for a shot
        pilot={'op':'generate','run':str(self.run),'video':1,'purpose':'motion_pilot','clips':[
            {'mode':'i2v','image':str(stills/'S1.png'),'prompt':'Snow drifts slowly across the long road while the light grows.',
             'seconds':3,'raw_out':str(self.run/'60-visuals/video-01/pilots/snow.mp4')}]}
        pg=core.media_gate(pilot,'clips'); self.assertTrue(pg['ok'] and pg['untracked'],pg['issues'])
        pilot['clips'][0]['conform']={'out':str(core.clip_path(self.run,1,'S2')),'shot_s':3}
        self.assertIn('item_1_a_pilot_is_not_cut_for_a_shot:no_conform',core.media_gate(pilot,'clips')['issues'])
        # the worker refuses before anything loads
        lp=self.home/'loose-clip.json'; save(lp,{'op':'generate','clips':[{k:v for k,v in item.items()}]})
        p=subprocess.run([sys.executable,str(ROOT/'scripts'/'video_worker.py'),str(lp)],capture_output=True,text=True)
        self.assertEqual(p.returncode,2,p.stdout+p.stderr)
        self.assertIn('job_must_name_its_run_and_video',p.stdout)

    def test_a_clip_is_cut_traced_and_kept_through_a_retime(self):
        vd,d,core,shots,stills=self.moving_shot_run()
        vw=self.video_worker()
        vis,tdir=self.run/'60-visuals/video-01',self.run/'70-edit/video-01'
        self.look_at_pictures([stills/'S1.png',stills/'S2.png'])
        item=self.clip_item(core,shots,stills)
        gate=core.media_gate({'op':'generate','run':str(self.run),'video':1,'clips':[item]},'clips')
        self.assertTrue(gate['ok'],gate['issues'])
        # the take (4 s at 30 fps, with the sound the model makes), then the clip cut for its shot: one file for the
        # whole shot, the still's size, silent, one handle each side, holding its own last frame to the shot's end
        raw=Path(item['raw_out']); raw.parent.mkdir(parents=True)
        subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-y','-f','lavfi','-i','testsrc2=s=320x180:r=30:d=4',
                        '-f','lavfi','-i','sine=frequency=220:duration=4','-pix_fmt','yuv420p','-shortest',str(raw)],check=True)
        dur=item['conform']['shot_s']
        cut=vw.conform(raw,item['conform']['out'],384,216,dur,0.0,skip_frames=vw.settle_frames('i2v'))
        f=vw.video_facts(item['conform']['out'])
        self.assertEqual((f['width'],f['height'],f['fps'],f['has_sound']),(384,216,30.0,False))
        self.assertEqual(f['frames'],cut['frames'])
        self.assertAlmostEqual(cut['file_s'],cut['shot_s']+2.0,places=2)
        self.assertEqual((cut['src_start_s'],cut['take_frames_skipped']),(1.0,8))
        self.assertAlmostEqual(cut['motion_s']+cut['tail_hold_s'],cut['shot_s'],places=2)
        self.assertEqual(vw.settle_frames('flf'),0)                         # a take guided to both stills has no settle
        self.assertEqual((vw.take_rate(15),vw.take_rate(30),vw.take_rate(24)),(2,1,None))
        entry={'out':gate['records'][0]['clip'],**gate['records'][0],'mode':'i2v','seconds':4.0,'fps':30,'seed':1,
               'raw':str(raw),'raw_sha256':vw.sha256_file(raw),'conform':cut,'file_sha256':vw.sha256_file(item['conform']['out'])}
        core.record_media(self.run,1,'clips',[entry])
        cf=core.clips_facts(self.run,1)
        self.assertEqual((cf['issues'],cf['shots'],cf['traced']),([],1,1))
        self.assertEqual(cf['clips']['S2']['takes_made'],1)
        self.assertEqual(cli('status','--run',self.run)['videos']['1']['clips'],{'shots':1,'takes_made':1,'open':[]})
        # the project as read back from CapCut: S1 its still, S2 its clip from one handle in
        plan=json.loads((tdir/'edit-plan.json').read_text())
        clip=core.clip_path(self.run,1,'S2')
        def seg(s,asset,**extra):
            return {'start_s':s['start_s'],'end_s':s['end_s'],'beat_id':s['beat_id'],'shot_id':s['id'],'purpose':'the shot\'s job',
                    'asset_path':str(asset).replace('\\','/'),**extra}
        moving={'medium':'clip','source_start_s':1.0,'source_end_s':1.0+dur,'speed':1.0}
        timeline={'canvas':'1920x1080','visual_segments':[seg(plan['shots'][0],stills/'S1.png'),seg(plan['shots'][1],clip,**moving)],
                  'audio_tracks':[{'kind':'narration','file':str(d/'narration.wav'),'start_s':0,'end_s':plan['edit_duration_s']}]}
        def trace(tl=None):
            save(tdir/'timeline.json',tl or timeline)
            res=cli('timeline-check','--run',self.run,'--video',1,expected=2)
            self.assertIn('issues',res,res)
            return [x for x in res['issues'] if x.startswith(('visual_','shot_','edit_plan','stills_','clips_','pictures_'))],res
        # a clip is looked at as its take, through its motion sheet, and the look always says who appears
        self.assertEqual(trace()[0],['pictures_not_content_checked:1:S2.mp4'])
        bad=self.look_at_pictures([clip],people='none',expected=2)
        self.assertTrue(any('clip_has_no_motion_sheet_of_its_current_take' in x for x in bad['details']))
        save(core.clip_sheet_path(self.run,1,'S2').with_suffix('.json'),{'raw_sha256':entry['raw_sha256'],'sheet':'S2.motion.jpg'})
        self.assertTrue(any('must_say_whether_anyone_appears_in_the_clip' in x for x in self.look_at_pictures([clip],expected=2)['details']))
        self.look_at_pictures([clip],people='none')
        self.assertEqual(trace()[0],[])
        # what the project may not do with it
        tl=json.loads(json.dumps(timeline)); tl['visual_segments'][1]=seg(plan['shots'][1],stills/'S2.png')
        self.assertIn('visual_2_clip_shot_S2_does_not_show_its_clip',trace(tl)[0])
        tl=json.loads(json.dumps(timeline)); tl['visual_segments'][0]=seg(plan['shots'][0],clip,**moving)
        self.assertIn('visual_1_shows_the_clip_of_shot_S2:shot_S1_is_a_still_in_the_plan',trace(tl)[0])
        tl=json.loads(json.dumps(timeline)); tl['visual_segments'][1]['source_start_s']=0.0
        self.assertTrue(any(x.startswith('visual_2_clip_does_not_start_one_handle_into_its_file') for x in trace(tl)[0]))
        tl=json.loads(json.dumps(timeline)); tl['visual_segments'][1]['speed']=0.5
        self.assertIn('visual_2_clip_is_not_at_speed_1',trace(tl)[0])
        self.assertEqual(trace()[0],[])
        # the shot's lead hold changes: the same take is cut again (no new take), and its look stands
        shots[1]['motion']['lead_hold_s']=1.0
        save(vis/'shot-plan.json',{'video':1,'shots':shots})
        self.assertEqual(core.clips_facts(self.run,1)['issues'],['clips_not_cut_to_their_shot:run_their_conform_jobs_(no_GPU):S2'])
        cjob={'op':'conform','run':str(self.run),'video':1,'shot_id':'S2','raw':str(raw),'out':str(clip),'width':384,'height':216,
              'shot_s':dur,'lead_hold_s':1.0}
        self.assertEqual(core.clip_conform_issues(cjob),[])
        self.assertTrue(core.clip_conform_issues({**cjob,'shot_s':dur+2})[0].startswith('shot_s_differs_from_the_edit_plan'))
        self.assertTrue(core.clip_conform_issues({**cjob,'out':str(self.home/'elsewhere.mp4')})[0].startswith('out_must_be_the_clips_own_place'))
        jp=self.home/'cut.json'; save(jp,cjob)
        p=subprocess.run([sys.executable,str(ROOT/'scripts'/'video_worker.py'),str(jp)],capture_output=True,text=True)
        self.assertEqual(p.returncode,0,p.stdout+p.stderr)
        again=json.loads(p.stdout.strip().splitlines()[-1])['conform']
        self.assertEqual((again['lead_hold_s'],again['take_frames_skipped']),(1.0,8))
        cf=core.clips_facts(self.run,1)
        self.assertEqual(cf['issues'],[])
        self.assertEqual(cf['clips']['S2']['lead_hold_s'],1.0)
        self.assertEqual(trace()[0],[])                                     # the look was of the take: it stands
        # other motion words: the take no longer shows the plan (accepted only by an explicit reapproval, on record)
        shots[1]['motion']['prompt']=self.MOTION+' A crow lifts off the broken rail.'
        save(vis/'shot-plan.json',{'video':1,'shots':shots})
        self.assertEqual(core.clips_facts(self.run,1)['issues'],['clips_show_an_older_motion:S2'])
        cli('direction-reapprove','--run',self.run,'--video',1,'--artifact','clips','--reason','the take already shows the rope pulled tight; the crow is cut')
        cf=core.clips_facts(self.run,1)
        self.assertEqual(cf['issues'],[])
        self.assertTrue(any('explicit reapproval' in w for w in cf['warnings']))
        # the still made again: no reapproval accepts a clip made from another picture
        subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-y','-f','lavfi','-i','testsrc2=s=384x216:r=1,hue=h=200',
                        '-frames:v','1',str(stills/'S2.png')],check=True)
        srec=next(v for k,v in json.loads((vis/'stills-provenance.json').read_text())['images'].items() if v['shot_id']=='S2')
        core.record_media(self.run,1,'stills',[{'out':str(stills/'S2.png'),**{k:v for k,v in srec.items() if k not in ('made_at','file_sha256')}}])
        self.assertIn('clips_made_from_a_still_that_was_made_again:S2',core.clips_facts(self.run,1)['issues'])
        # the director takes the motion away: the shot is its still again, and nothing asks for a clip
        shots[1]={k:v for k,v in shots[1].items() if k not in ('medium','motion')}
        save(vis/'shot-plan.json',{'video':1,'shots':shots})
        self.assertEqual(core.clips_facts(self.run,1),{'issues':[],'warnings':[],'shots':0,'traced':0})
        self.assertNotIn('clips',core.shot_facts(self.run,1))
        self.assertNotIn('clips',cli('status','--run',self.run)['videos']['1'])   # a film of stills is told nothing about clips

    def test_the_kit_writes_the_clip_jobs_the_gate_asks_for_and_cuts_a_kept_take_again(self):
        vd,d,core,shots,stills=self.moving_shot_run()
        vw=self.video_worker()
        if str(ROOT/'scripts') not in sys.path: sys.path.insert(0,str(ROOT/'scripts'))
        import director_kit as dk
        vis=self.run/'60-visuals/video-01'
        self.look_at_pictures([stills/'S1.png',stills/'S2.png'])
        quiet=lambda *a,**k: None
        def kit(): return dk.Clips(dk.Kit(self.run,1))
        def job_of(): return json.loads((vis/'jobs/clip-S2.json').read_text(encoding='utf-8'))
        clips=kit()
        self.assertEqual(clips.write_jobs(),['S2'])                        # one job per shot that moves, none for a still
        self.assertFalse((vis/'jobs/clip-S1.json').exists())
        job=job_of(); item=job['clips'][0]
        gate=core.media_gate(job,'clips'); self.assertTrue(gate['ok'],gate['issues'])
        self.assertEqual((job['op'],job['purpose'],item['mode'],item['seconds'],item['fps']),('generate','shots','i2v',4.0,30))
        self.assertEqual(item['prompt'],dk.CLIP_START+' '+self.MOTION)
        self.assertEqual((item['width'],item['height']),(core.video_settings()['width'],core.video_settings()['height']))
        self.assertEqual(Path(item['conform']['out']),core.clip_path(self.run,1,'S2'))
        self.assertNotIn('sound_out',item)
        self.assertEqual((clips.state(),clips.todo()),({'S2':'no take'},['S2']))
        # the take as the worker leaves it (made here by ffmpeg, no GPU) and its record
        raw=Path(item['raw_out'])
        subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-y','-f','lavfi','-i','testsrc2=s=320x180:r=30:d=4',
                        '-pix_fmt','yuv420p',str(raw)],check=True)
        cut=vw.conform(raw,item['conform']['out'],384,216,item['conform']['shot_s'],0.0,skip_frames=vw.settle_frames('i2v'))
        core.record_media(self.run,1,'clips',[{'out':gate['records'][0]['clip'],**gate['records'][0],'mode':'i2v','seconds':4.0,
            'fps':30,'seed':item['seed'],'raw':str(raw),'raw_sha256':vw.sha256_file(raw),'conform':cut,
            'file_sha256':vw.sha256_file(item['conform']['out'])}])
        self.assertEqual((clips.state(),clips.todo()),({'S2':'made'},[]))
        try:
            import cv2, numpy  # noqa: F401
            doc=clips.sheet('S2')                                           # what the look of a clip is made from
            self.assertEqual((doc['raw_sha256'],Path(doc['sheet'])),(vw.sha256_file(raw),core.clip_sheet_path(self.run,1,'S2')))
            self.assertTrue(Path(doc['sheet']).is_file() and Path(doc['sheet']).with_suffix('.json').is_file())
            self.assertIn('moving_share',doc['change'])
        except ImportError:
            pass
        # a lead hold decided later: the kept take is cut again without the GPU
        shots[1]['motion']['lead_hold_s']=1.0
        save(vis/'shot-plan.json',{'video':1,'shots':shots})
        clips=kit()
        self.assertEqual(clips.state(),{'S2':'not cut'})
        self.assertEqual(clips.cut(say=quiet),{'S2':True})
        self.assertEqual(clips.state(),{'S2':'made'})
        self.assertEqual(core.clips_facts(self.run,1)['issues'],[])
        self.assertEqual(clips.cut(say=quiet),{})                           # nothing left to cut
        # the director asks for the take's jumps to be dissolved: the same take is cut again (no GPU), and its job says so
        shots[1]['motion']['blend_steps']='yes'
        save(vis/'shot-plan.json',{'video':1,'shots':shots})
        self.assertIn('shot_S2_motion_blend_steps_must_be_true_or_false',core.shot_facts(self.run,1)['issues'])
        shots[1]['motion']['blend_steps']=True
        save(vis/'shot-plan.json',{'video':1,'shots':shots})
        clips=kit()
        self.assertEqual(clips.state(),{'S2':'not cut'})
        self.assertEqual(core.clips_facts(self.run,1)['issues'],['clips_not_cut_to_their_shot:run_their_conform_jobs_(no_GPU):S2'])
        self.assertEqual(clips.cut(say=quiet),{'S2':True})
        self.assertEqual((clips.state(),core.clips_facts(self.run,1)['issues']),({'S2':'made'},[]))
        rec=next(iter(json.loads((vis/'clips-provenance.json').read_text(encoding='utf-8'))['clips'].values()))
        self.assertTrue(rec['conform']['blend'] and isinstance(rec['conform']['steps_blended'],list))
        # the director asks for the take to be slowed to fill its shot rather than hold its last frame: the same take is
        # cut again (no GPU, not another take), and a motion sheet already drawn is drawn again for the new cut
        shots[1]['motion']['fill']='stretch'
        save(vis/'shot-plan.json',{'video':1,'shots':shots})
        self.assertIn('shot_S2_motion_fill_must_be:hold/slow',core.shot_facts(self.run,1)['issues'])
        shots[1]['motion']['fill']='slow'
        save(vis/'shot-plan.json',{'video':1,'shots':shots})
        clips=kit()
        self.assertEqual(clips.state(),{'S2':'not cut'})
        self.assertEqual(core.clips_facts(self.run,1)['issues'],['clips_not_cut_to_their_shot:run_their_conform_jobs_(no_GPU):S2'])
        self.assertEqual(clips.cut(say=quiet),{'S2':True})
        self.assertEqual((clips.state(),core.clips_facts(self.run,1)['issues']),({'S2':'made'},[]))
        cf=next(iter(json.loads((vis/'clips-provenance.json').read_text(encoding='utf-8'))['clips'].values()))['conform']
        self.assertEqual(cf['fill'],'slow')
        if cf['take_motion_s']<cf['shot_s']-cf['lead_hold_s']:              # a take shorter than its room is slowed into it
            self.assertLess(cf['speed'],1.0)
            self.assertEqual((cf['tail_hold_s'],cf['motion_cut_s']),(0.0,0.0))
        sj=core.clip_sheet_path(self.run,1,'S2').with_suffix('.json')
        if sj.is_file():                                                    # drawn above when cv2 and numpy are here
            self.assertEqual(json.loads(sj.read_text(encoding='utf-8'))['cut']['fill'],'slow')
        # the look's own motion words go before the shot's; a kept sound gets its place; other motion words are another take
        cli('style-lock','--run',self.run,'--video',1,'--style-prompt','ink wash','--departs-when','photorealistic, flat vector',
            '--why','the takes need the look said to them','--motion-style','A loose ink wash painting on rough paper:')
        lock=json.loads((vis/'style-lock.json').read_text(encoding='utf-8'))
        self.assertEqual(lock['motion_style'],'A loose ink wash painting on rough paper:')
        cli('style-lock','--run',self.run,'--video',1,'--style-prompt','ink wash','--departs-when','photorealistic, flat vector',
            '--why','a relock keeps the motion words')
        self.assertEqual(json.loads((vis/'style-lock.json').read_text(encoding='utf-8'))['motion_style'],lock['motion_style'])
        shots[1]['motion'].update(sound='keep',prompt=self.MOTION+' A crow lifts off the broken rail.')
        save(vis/'shot-plan.json',{'video':1,'shots':shots})
        clips=kit(); clips.write_jobs()
        item2=job_of()['clips'][0]
        self.assertTrue(item2['conform']['blend_steps'])                    # the new take is cut the same way
        self.assertEqual(item2['prompt'],dk.CLIP_START+' A loose ink wash painting on rough paper: '+shots[1]['motion']['prompt'])
        self.assertEqual(Path(item2['sound_out']),self.run/'50-audio/sfx/video-01/clip-S2.wav')
        self.assertNotEqual(item2['raw_out'],item['raw_out'])
        self.assertEqual((clips.state(),clips.todo()),({'S2':'older motion'},['S2']))

    def test_recorded_narration_follows_the_narrator(self):
        vd=self.write_plan()
        core=self.load_core()
        script=json.loads((vd/'script.json').read_text())
        lang=json.loads((vd/'length-lock.json').read_text())['language']
        chunks=core.chunks_for_lines(script['lines'],min(core.model_limit('eleven_v4'),8000))
        d=self.run/'50-audio/video-01'
        save(d/'manifest.json',{'model_id':'eleven_v4','voice_id':'TESTID','language':lang,'status':'partial',
                                'finished_parts':[1],'part_revs':{'1':1},
                                'chunks':[{'id':i+1,'line_start':c['line_start'],'line_end':c['line_end'],'file':f'part-{i+1:03d}.mp3',
                                           'text_sha256':hashlib.sha256(c['text'].encode()).hexdigest(),'characters':len(c['text'])}
                                          for i,c in enumerate(chunks)]})
        (d/'part-001.mp3').write_bytes(b'0'*2048)          # part 1 recorded under revision 1 (dry runs only: no network)
        tts=['tts','--run',self.run,'--video',1,'--voice-id','TESTID','--model-id','eleven_v4']
        dry=cli(*tts)
        self.assertEqual(dry['parts_made_for_an_earlier_direction'],[])
        self.assertNotIn(1,dry['parts_to_record'])
        # The narrator changes in the chosen treatment: the recorded part no longer stands on its own.
        dd=json.loads((vd/'direction.json').read_text())
        dd['treatments'][0]['narrator']+=' Warmer, and a little amused.'
        save(vd/'direction.json',dd)
        r=cli('direction-lock','--run',self.run,'--video',1,'--revise','the narrator warmed up')
        self.assertEqual(r['affects'],['beat-map','script','voice','narration'])
        self.assertEqual(r['outdated_now'],['beat-map','script','narration'])   # no voice chosen yet in this fixture
        for a in ('beat-map','script'):
            cli('direction-reapprove','--run',self.run,'--video',1,'--artifact',a,'--reason','the words already carry the warmer narrator')
        dry=cli(*tts)
        self.assertEqual(dry['parts_made_for_an_earlier_direction'],[1])     # re-recorded with --rerecord-changed...
        self.assertIn(1,dry['parts_to_record'])
        self.assertIn('narration_parts_made_for_an_earlier_direction:1',cli('audio-check','--run',self.run,'--video',1,expected=2)['issues'])
        cli('direction-reapprove','--run',self.run,'--video',1,'--artifact','narration',
            '--reason','the recorded voice already sounds warm enough here')   # ...or kept, on record
        dry=cli(*tts)
        self.assertEqual(dry['parts_made_for_an_earlier_direction'],[])
        self.assertNotIn(1,dry['parts_to_record'])
        self.assertFalse([x for x in cli('audio-check','--run',self.run,'--video',1,expected=2)['issues'] if 'earlier_direction' in x])

    def test_voice_candidates_measure_each_preview_without_listening(self):
        core=self.load_core()
        self.write_plan(lock=False)
        preview=self.home/'preview.mp3'
        subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-y','-f','lavfi','-i','sine=frequency=140:sample_rate=16000',
                        '-t','3','-c:a','libmp3lame','-b:a','32k',str(preview)],check=True)

        class Reply(io.BytesIO):
            def __enter__(self): return self
            def __exit__(self, *a): return False

        def fake_transcribe(path, outpath, *a):
            words=[{'start_s':round(0.1+0.33*i,2),'end_s':round(0.38+0.33*i,2),'text':f' w{i}'} for i in range(8)]
            save(Path(outpath),{'status':'transcribed','model':'medium','segments':[{'start_s':0.1,'end_s':2.8,'text':'w','words':words}]})
            Path(outpath).with_suffix('.txt').write_text('[0.1-2.8] w0 w1 w2 w3 w4 w5 w6 w7',encoding='utf-8')
            return 1
        args=argparse.Namespace(run=str(self.run),video=1,count=1,search='',design=0,design_description='',design_text='',
                                whisper_model='medium',device='cpu',compute_type='int8')
        voices={'voices':[{'voice_id':'voice123456789','name':'Test','labels':{'accent':'american'},
                           'preview_url':'https://example.invalid/preview.mp3'}]}
        with mock.patch.dict(os.environ,{'ELEVEN_API_KEY':'test-not-a-real-key','ELEVENLABS_API_KEY':''}), \
                mock.patch.object(core,'elevenlabs_request',return_value=voices), \
                mock.patch.object(core.urllib.request,'urlopen',side_effect=lambda *a,**k: Reply(preview.read_bytes())), \
                mock.patch.object(core,'transcribe',side_effect=fake_transcribe), \
                mock.patch('sys.stdout',new_callable=io.StringIO) as printed:
            core.cmd_voice_candidates(args)
        res=json.loads(printed.getvalue())
        measured=res['candidates'][0]['measured_delivery']
        self.assertNotIn('error',measured)
        self.assertIn('pitch_range_st',measured)
        self.assertIn('cannot hear',res['guidance'])

    # ---------------------------------------------------------------- narration: voice lock, parts, cost, checks
    def fake_mp3(self, seconds=2):
        f=self.home/f'fake-{seconds}s.mp3'
        if not f.exists():
            subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-y','-f','lavfi','-i','sine=frequency=180:sample_rate=22050',
                            '-t',str(seconds),'-c:a','libmp3lame','-b:a','64k',str(f)],check=True)
        return f

    def core_call(self, core, *argv, fake=None):
        """One static_core command run in this process as the CLI runs it: ElevenLabs faked, any real request refused."""
        def no_network(*a, **k):
            raise AssertionError('a network request was made: ' + str(getattr(a[0], 'full_url', a[0]) if a else ''))
        code=0
        with mock.patch.dict(os.environ,{'ELEVENLABS_API_KEY':'test-not-a-real-key','ELEVEN_API_KEY':''}), \
                mock.patch.object(sys,'argv',['static_core.py',*map(str,argv)]), \
                mock.patch.object(core.urllib.request,'urlopen',side_effect=fake or no_network), \
                mock.patch('sys.stdout',new_callable=io.StringIO) as out:
            try:
                core.main()
            except SystemExit as e:
                code=e.code if isinstance(e.code,int) else 0
            text=out.getvalue()
        return code,(json.loads(text) if text.strip() else {})

    def tagged_plan(self):
        """write_plan's ready plan with two delivery tags, a name on the pronunciation list and each tag's reason under
        "Delivery and tags", all written before the cold read, as a writer would."""
        vd=self.write_plan(review_script=False)
        script=json.loads((vd/'script.json').read_text())
        script['lines'][0]['text']='[curious] Somewhere near Hagaru the road narrows, '+script['lines'][0]['text']
        script['lines'][0]['cue_scope']='this first line only; the next line is plain again'
        script['lines'][12]['text']+=' [pause]'
        script['lines'][12].update({'pause_after_s':2,'pause_via':'tag','pause_purpose':'the cost of the choice lands first',
                                    'pause_picture':'the map stays on the crossing they chose',
                                    'pause_sound':'the low pulse goes on under it'})
        save(vd/'script.json',script)
        save(vd/'pronunciation.json',{'terms':[{'term':'Hagaru','say':'/həˈɡɑːruː/','how':'ipa','confidence':'likely',
                                                'source':'the standard Korean romanisation of the town name'}]})
        (vd/'editorial-review.md').write_text('## Self-audit\nNotes.\n\n## Delivery and tags\n- L001 [curious]: the narrator '
                                             'leans in on the first odd detail.\n- L013 [pause]: the cost lands.\n',encoding='utf-8')
        self.review_script()
        return vd

    def test_voice_lock_drives_every_recording(self):
        core=self.load_core()
        vd=self.tagged_plan()
        self.assertTrue(cli('plan-check','--run',self.run,'--video',1)['ready'])
        pick=['voice-pick','--run',self.run,'--video',1,'--voice-id','VOICEA']
        reason='a warm curious friend at a table telling it plainly'
        self.assertIn('--reason',cli(*pick,'--settings','{"stability":0.6,"similarity_boost":0.8}',expected=2)['error'])
        cli(*pick,'--settings','{"stability":0.6}','--reason',reason,expected=2)                       # both settings chosen
        cli(*pick,'--settings','{"stability":0.6,"similarity_boost":0.8,"speed":1.1}','--reason',reason,expected=2)  # v4: no speed
        got=cli(*pick,'--settings','{"stability":0.6,"similarity_boost":0.8}','--reason',reason)
        vl=json.loads((self.run/'60-voice/video-01/voice-lock.json').read_text())
        self.assertEqual((vl['voice_id'],vl['treatment'],vl['production_rev'],vl['voice_rev']),('VOICEA','T1',1,1))
        self.assertEqual(got['settings'],{'stability':0.6,'similarity_boost':0.8})
        # The command line can't override the lock: another voice or other settings are refused, even in a dry run.
        tts=['tts','--run',self.run,'--video',1,'--without-relay',
             'a test fixture: the listening relay has its own tests (ListeningRelayInTheCoreTests)']
        self.assertIn('voice_id_differs_from_the_episode_voice_lock',cli(*tts,'--voice-id','OTHER',expected=2)['details']['conflicts'])
        cli(*tts,'--settings','{"stability":1.0,"similarity_boost":0.8}',expected=2)
        self.assertNotEqual(subprocess.run([sys.executable,str(TOOL),*map(str,tts),'--delivery','[excited]'],
                                           capture_output=True,text=True).returncode,0)          # --delivery no longer exists
        dry=cli(*tts)
        self.assertEqual((dry['voice']['voice_id'],dry['voice']['settings'],dry['execute_blockers']),
                         ('VOICEA',{'stability':0.6,'similarity_boost':0.8},[]))
        self.assertEqual([p['beats'] for p in dry['parts_view']][0][0]['id'],'B01')             # parts follow the beats
        # Recording, ElevenLabs faked: what goes out is the lock, the tags verbatim, the name in v4's IPA form.
        sent=[]; state={'used':0,'fail':None}
        mp3=self.fake_mp3().read_bytes()
        class Reply(io.BytesIO):
            def __enter__(self): return self
            def __exit__(self,*a): return False
        def fake(req,timeout=None):
            url=req.full_url
            if url.endswith('/v1/user/subscription'):
                return Reply(json.dumps({'character_limit':100000,'character_count':state['used']}).encode())
            if url.endswith('/v1/models'):
                return Reply(json.dumps([{'model_id':'eleven_v4','model_rates':{'character_cost_multiplier':1.0},
                                          'maximum_text_length_per_request':10000}]).encode())
            body=json.loads(req.data.decode())
            sent.append(body)
            if state['fail']==len(sent):
                raise core.urllib.error.HTTPError(url,422,'unprocessable',{},io.BytesIO(b'{}'))
            state['used']+=len(body['text'])
            return Reply(mp3)
        code,out=self.core_call(core,*tts,'--max-parts',1,'--execute',fake=fake)
        self.assertEqual(code,0,out)
        b=sent[0]
        self.assertEqual((b['model_id'],b['voice_settings']),('eleven_v4',{'stability':0.6,'similarity_boost':0.8}))
        self.assertTrue(b['text'].startswith('[curious] Somewhere near "/həˈɡɑːruː/" the road narrows'))
        self.assertIn('Hagaru',(vd/'script.json').read_text(encoding='utf-8'))             # the script keeps the spelling
        self.assertNotIn('previous_text',b); self.assertNotIn('[',b['next_text'])          # context: spoken words only
        man=json.loads((self.run/'50-audio/video-01/manifest.json').read_text())
        rec=man['part_records']['1']
        self.assertEqual((rec['voice_id'],rec['settings'],rec['treatment'],rec['production_rev']),
                         ('VOICEA',{'stability':0.6,'similarity_boost':0.8},'T1',1))
        self.assertEqual(rec['credits_billed'],len(b['text']))                              # measured, from the balance
        ledger=[json.loads(x) for x in (self.run/'logs/elevenlabs-ledger.jsonl').read_text().splitlines()]
        self.assertEqual(ledger[0]['phase'],'pending')                 # on record before it was sent
        ledger=[x for x in ledger if x['phase']=='done']
        self.assertEqual((ledger[0]['kind'],ledger[0]['delta']),('tts',len(b['text'])))
        # A refused request (4xx: answered before any work, never billed) blocks; the same command resumes and never
        # asks for a finished part again.
        state['fail']=2
        skip=['--skip-calibration','--reason','testing the resume path after a refused request']
        code,out=self.core_call(core,*tts,*skip,'--execute',fake=fake)
        self.assertEqual(code,2); self.assertIn('BLOCKED',out['error']); self.assertEqual(out['details']['outcome'],'failed')
        state['fail']=None
        before=len(sent)
        code,out=self.core_call(core,*tts,*skip,'--execute',fake=fake)
        parts=len(json.loads((self.run/'50-audio/video-01/manifest.json').read_text())['chunks'])
        self.assertEqual(len(sent)-before,parts-1)                                       # part 1 never again
        self.assertEqual(sent[1]['previous_text'].split('\n')[-1],
                         json.loads((vd/'script.json').read_text())['lines'][man['chunks'][0]['line_end']-1]['text'])
        # Changing the narrator's settings is a revision: the parts made with the old ones are re-recorded, never mixed.
        cli(*pick,'--settings','{"stability":0.9,"similarity_boost":0.8}','--reason',reason,expected=2)   # needs --replace
        cli(*pick,'--settings','{"stability":0.9,"similarity_boost":0.8}','--reason','steadier for the long middle stretch','--replace')
        dry=cli(*tts)
        self.assertEqual(dry['parts_recorded_with_another_voice_setup'],list(range(1,parts+1)))
        code,out=self.core_call(core,*tts,'--execute',fake=fake)
        self.assertEqual(code,2); self.assertIn('--rerecord-changed',out['error'])
        self.assertTrue(any(x.startswith('narration_parts_recorded_with_another_voice_setup')
                            for x in cli('audio-check','--run',self.run,'--video',1,expected=2)['issues']))
        # A narrator change in the direction asks again whether the chosen voice fits.
        dd=json.loads((vd/'direction.json').read_text()); dd['treatments'][0]['narrator']+=' Quieter now.'
        save(vd/'direction.json',dd)
        self.assertIn('voice',cli('direction-lock','--run',self.run,'--video',1,'--revise','a quieter narrator')['outdated_now'])
        for a in ('beat-map','script'):
            cli('direction-reapprove','--run',self.run,'--video',1,'--artifact',a,'--reason','the words already fit the quieter narrator')
        self.assertIn('voice_made_for_an_earlier_direction',cli(*tts)['execute_blockers'])
        cli('direction-reapprove','--run',self.run,'--video',1,'--artifact','voice','--reason','this voice already speaks quietly enough')
        self.assertEqual(cli(*tts)['execute_blockers'],[])

    # ---------------------------------------------------------------- remediation 2026-11-24: paid requests
    def paid_fake(self, core, state, sent):
        """ElevenLabs faked for a recording: the balance, the model rates, the account history and its audio, and TTS
        requests that work, or are cut off after ElevenLabs did (and billed) the work (state['mode'] 'timeout')."""
        mp3=self.fake_mp3().read_bytes()
        class Reply(io.BytesIO):
            def __enter__(self): return self
            def __exit__(self,*a): return False
        def fake(req,timeout=None):
            url=req.full_url
            if url.endswith('/v1/user/subscription'):
                return Reply(json.dumps({'character_limit':100000,'character_count':state['used']}).encode())
            if url.endswith('/v1/models'):
                return Reply(json.dumps([{'model_id':'eleven_v4','model_rates':{'character_cost_multiplier':1.0},
                                          'maximum_text_length_per_request':10000}]).encode())
            if '/v1/history/' in url and url.endswith('/audio'):
                return Reply(mp3)
            if '/v1/history' in url:
                return Reply(json.dumps({'history':state['history']}).encode())
            body=json.loads(req.data.decode())
            sent.append(body)
            state['used']+=len(body['text'])
            if state.get('mode')=='timeout':        # the work was done and billed; the answer never came back
                state['done_unseen'].append({'history_item_id':f'H{len(sent)}','text':body['text'],
                                             'model_id':body['model_id'],'date_unix':int(time.time())+5,
                                             'character_count_change_from':0,'character_count_change_to':len(body['text'])})
                raise TimeoutError('the read timed out')
            return Reply(mp3)
        return fake

    def picked_voice(self):
        vd=self.tagged_plan()
        self.assertTrue(cli('plan-check','--run',self.run,'--video',1)['ready'])
        cli('voice-pick','--run',self.run,'--video',1,'--voice-id','VOICEA','--settings',
            '{"stability":0.6,"similarity_boost":0.8}','--reason','a warm curious friend at a table telling it plainly')
        return vd

    def ledger(self):
        return [json.loads(x) for x in (self.run/'logs/elevenlabs-ledger.jsonl').read_text(encoding='utf-8').splitlines()]

    def test_an_unknown_paid_outcome_is_never_billed_twice(self):
        # A request cut off, timed out or answered by a server error may have been billed: it is never sent again on its
        # own. Its audio comes from the account history (free) when ElevenLabs finished it, else the job stops until the
        # user has checked the account (--retry-unreconciled ID --reason), on the ledger.
        core=self.load_core()
        self.picked_voice()
        tts=['tts','--run',self.run,'--video',1,'--without-relay',
             'a test fixture: the listening relay has its own tests (ListeningRelayInTheCoreTests)']
        skip=['--skip-calibration','--reason','testing what happens after a request is cut off']
        sent=[]; state={'used':0,'mode':None,'history':[],'done_unseen':[]}
        fake=self.paid_fake(core,state,sent)
        self.assertEqual(self.core_call(core,*tts,'--max-parts',1,'--execute',fake=fake)[0],0)        # part 1, fine
        state['mode']='timeout'
        code,out=self.core_call(core,*tts,*skip,'--max-parts',1,'--execute',fake=fake)                # part 2 cut off
        self.assertEqual((code,out['details']['outcome']),(2,'uncertain'))
        self.assertIn('sends nothing while its outcome is unknown',out['details']['resume'])
        self.assertEqual([x.get('outcome') for x in self.ledger() if x['phase']=='done'],['completed','uncertain'])
        # the account history does not show it yet: nothing is sent, the job stops for the user
        state['mode']=None
        before=len(sent)
        code,out=self.core_call(core,*tts,*skip,'--max-parts',1,'--execute',fake=fake)
        self.assertEqual((code,len(sent)),(2,before))
        self.assertIn('no known outcome',out['error'])
        # once the history holds it, the take comes from there: no second charge, recorded as recovered
        state['history']=list(state['done_unseen'])
        code,out=self.core_call(core,*tts,*skip,'--max-parts',1,'--execute',fake=fake)
        self.assertEqual((code,len(sent)),(0,before),out)
        man=json.loads((self.run/'50-audio/video-01/manifest.json').read_text())
        self.assertTrue(man['part_records']['2']['recovered_from_history'])
        self.assertIn('recovered',[x['phase'] for x in self.ledger()])
        # a request that never reached the history: sent again only on the user's word, which goes on the ledger
        state.update(mode='timeout',history=[],done_unseen=[])
        self.assertEqual(self.core_call(core,*tts,*skip,'--max-parts',1,'--execute',fake=fake)[0],2)  # part 3 cut off
        state['mode']=None
        code,out=self.core_call(core,*tts,*skip,'--max-parts',1,'--execute',fake=fake)
        self.assertEqual(code,2)
        a3=out['details']['unsettled'][0]['attempt_id']
        n=len(sent)
        code,out=self.core_call(core,*tts,'--skip-calibration','--retry-unreconciled',a3,'--reason',
                                'checked the account usage: part 3 was not billed','--max-parts',1,'--execute',fake=fake)
        self.assertEqual((code,len(sent)),(0,n+1),out)
        self.assertTrue(any(r['phase']=='reconciled' and r['attempt_id']==a3 for r in self.ledger()))
        # a refused request (4xx) was never billed: nothing to settle
        core.ledger_add(self.run,{'at':core.now(),'kind':'tts','attempt_id':'R1','pid':os.getpid(),'request_sha256':'r',
                                  'phase':'pending'})
        core.ledger_add(self.run,{'at':core.now(),'kind':'tts','attempt_id':'R1','phase':'done','ok':False,'outcome':'failed'})
        self.assertEqual(core.paid_unsettled(self.run,'r'),[])

    def test_an_unknown_design_or_probe_outcome_stops_with_nothing_sent(self):
        # The same rule for every billed request (Voice Design, probes, trials): a cut-off attempt whose process is gone
        # stops the next one until the user allows it; an attempt still being sent by a live process is never doubled.
        core=self.load_core()
        core.ledger_add(self.run,{'at':core.now(),'kind':'voice_design','attempt_id':'D1','pid':999999,'request_sha256':'d',
                                  'phase':'pending'})
        self.assertEqual([x['state'] for x in core.paid_unsettled(self.run,'d')],['cut_off'])
        with mock.patch('sys.stdout',new_callable=io.StringIO) as out, self.assertRaises(SystemExit):
            core.paid_reconcile(self.run,None,'d',{'text':'x'},None,from_history=False)
        self.assertIn('no known outcome',json.loads(out.getvalue())['error'])
        with mock.patch('sys.stdout',new_callable=io.StringIO), self.assertRaises(SystemExit):     # a reason is required
            core.paid_reconcile(self.run,None,'d',{'text':'x'},None,retry='D1',from_history=False)
        self.assertEqual(core.paid_reconcile(self.run,None,'d',{'text':'x'},None,retry='D1',
                                             reason='checked the usage page: the design call was not billed',
                                             from_history=False),(None,None))
        self.assertEqual(core.paid_unsettled(self.run,'d'),[])                       # settled once, on the ledger
        core.ledger_add(self.run,{'at':core.now(),'kind':'probe','attempt_id':'P1','pid':os.getpid()+0,'request_sha256':'p',
                                  'phase':'pending'})
        with mock.patch.object(core,'_pid_running',return_value=True), \
                mock.patch('sys.stdout',new_callable=io.StringIO) as out, self.assertRaises(SystemExit):
            core.paid_reconcile(self.run,None,'p',{'text':'x'},None,from_history=False)
        self.assertIn('right now',json.loads(out.getvalue())['error'])

    def test_calibration_cannot_be_bypassed_one_part_at_a_time(self):
        # Before this voice setup has a real measured pace, only the parts it takes to reach a measurable sample are
        # recorded; asking for one part at a time does not get round it, and a skip needs its reason on record.
        core=self.load_core()
        vd=self.picked_voice()
        tts=['tts','--run',self.run,'--video',1,'--without-relay',
             'a test fixture: the listening relay has its own tests (ListeningRelayInTheCoreTests)']
        sent=[]; state={'used':0,'mode':None,'history':[],'done_unseen':[]}
        fake=self.paid_fake(core,state,sent)
        lines=json.loads((vd/'script.json').read_text())['lines']
        chunks=cli(*tts)['candidate_manifest']['chunks']
        words=[sum(core.count_words(lines[i-1]['text']) for i in range(c['line_start'],c['line_end']+1)) for c in chunks]
        recorded=0
        for k in range(len(chunks)):
            code,out=self.core_call(core,*tts,'--max-parts',1,'--execute',fake=fake)
            if code:
                break
            recorded+=1
        self.assertEqual(code,2,'every part was recorded before the voice was measured')
        self.assertIn('Calibrate first',out['error'])
        self.assertGreaterEqual(sum(words[:recorded]),core.CALIBRATION_MIN_WORDS)      # the sample is there
        self.assertLess(sum(words[:recorded-1]),core.CALIBRATION_MIN_WORDS)            # and nothing beyond it
        self.assertEqual(self.core_call(core,*tts,'--skip-calibration','--max-parts',1,'--execute',fake=fake)[0],2)
        code,out=self.core_call(core,*tts,'--skip-calibration','--reason','the user heard part one and approved the voice',
                                '--max-parts',1,'--execute',fake=fake)
        self.assertEqual(code,0,out)
        hist=json.loads((self.run/'50-audio/video-01/manifest.json').read_text())['history']
        self.assertTrue(any(h.get('skip_calibration') for h in hist))
        # the part records carry what was billed (the balance drop here: no cost header in the fake)
        man=json.loads((self.run/'50-audio/video-01/manifest.json').read_text())
        self.assertEqual(man['part_records']['1']['credits_billed'],chunks[0]['characters'])

    def test_openai_images_are_an_explicit_choice_and_never_billed_twice(self):
        # FLUX 3 Image Klein int8 is the run's engine; OpenAI Images only on the user's choice on record. Each request goes
        # on the images manifest before it is sent; an unknown outcome is not sent again until the user allows it.
        self.write_plan()
        shots=self.shots_for_plan()
        job={'run':str(self.run),'video':1,'model':'gpt-image-2.5-flare','size':'1536x864','quality':'high',
             'images':[{'id':'S1','shot_id':'S1','prompt':shots[0]['frame_prompt']+', painterly, soft edges','file':'S1.png'}]}
        jobp=self.home/'openai-job.json'; save(jobp,job)
        spec=importlib.util.spec_from_file_location('openai_images_worker_t', ROOT/'scripts/openai_images_worker.py')
        ow=importlib.util.module_from_spec(spec); spec.loader.exec_module(ow)
        png=b'\x89PNG\r\n\x1a\n'+b'2'*4096
        calls={'n':0,'mode':'ok'}
        class Reply(io.BytesIO):
            def __enter__(self): return self
            def __exit__(self,*a): return False
        def fake(req,timeout=None):
            calls['n']+=1
            if calls['mode']=='timeout':
                raise TimeoutError('the read timed out')
            import base64 as b64
            return Reply(json.dumps({'data':[{'b64_json':b64.b64encode(png).decode()}]}).encode())
        def run(*extra):
            with mock.patch.dict(os.environ,{'OPENAI_API_KEY':'test-not-a-real-key'}), \
                    mock.patch.object(ow.urllib.request,'urlopen',side_effect=fake), \
                    mock.patch.object(sys,'argv',['openai_images_worker.py','--job',str(jobp),'--execute',*map(str,extra)]), \
                    mock.patch('sys.stdout',new_callable=io.StringIO) as out:
                try:
                    ow.main(); code=0
                except SystemExit as e:
                    code=e.code
            return code,json.loads(out.getvalue())
        code,out=run()
        self.assertEqual((code,calls['n']),(2,0))
        self.assertTrue(any(x.startswith('image_engine_not_chosen_for_this_run:openai') for x in out['issues']))
        cli('image-engine','--run',self.run,'--engine','openai',expected=2)                 # the user's words needed
        cli('image-engine','--run',self.run,'--engine','openai','--why','the user: use OpenAI for this run')
        calls['mode']='timeout'
        code,out=run()
        self.assertEqual((code,out['outcome'],calls['n']),(2,'uncertain',1))
        stills=self.run/'60-visuals/video-01/stills'                                   # the run's own stills folder
        self.assertEqual(json.loads((stills/'images-manifest.json').read_text())['results'][0]['status'],'uncertain')
        calls['mode']='ok'
        code,out=run()
        self.assertEqual((code,calls['n']),(2,1))                                        # not sent again on its own
        self.assertIn('no known outcome',out['error'])
        code,out=run('--retry-unreconciled','S1.png','--reason','checked the usage page: nothing was billed')
        self.assertEqual((code,calls['n']),(0,2),out)
        rec=json.loads((self.run/'60-visuals/video-01/stills-provenance.json').read_text())['images']
        (k,v),=rec.items()
        self.assertEqual((v['engine'],v['submitted_prompt']),('openai:gpt-image-2.5-flare',job['images'][0]['prompt']))
        made=v['made_at']
        code,out=run()                                                                     # reused: its record stays
        self.assertEqual((code,calls['n']),(0,2))
        self.assertEqual(json.loads((self.run/'60-visuals/video-01/stills-provenance.json').read_text())['images'][k]['made_at'],made)

    # ---------------------------------------------------------------- remediation 2026-11-24: FLUX Klein's caption
    def test_role_nouns_name_the_people_a_prompt_asks_for(self):
        core=self.load_core()
        req=('An imperial procession seen far off crossing a wide flat plain: a long line of horse-drawn carriages '
             'with canopies, riders and walking guards, tall dark banners, all tiny in the distance.')
        r=core.caption_review_with((),req,req+' Tiny figures and dark silhouettes move along the raised road.')
        self.assertEqual((r['issues'],r['people_hints']),([],[]))     # the figures are the riders and guards
        self.assertIsNone(core.people_question(req,r))
        # the same nouns still stop a caption that adds people to a picture that has none
        empty='a wide flat plain under a high pale sky, a raised road crossing it'
        self.assertEqual(core.caption_issues_with((),empty,empty+'. Two guards walk along the road.'),
                         ['caption_adds_people_the_prompt_does_not_have:guards'])
        self.assertTrue(core.people_excluded('an empty office, no clerks or scribes at the desks'))
        self.assertFalse(core.people_excluded('an official seal of red clay on a desk'))

    def test_the_upsampler_caption_is_checked_for_what_it_adds(self):
        core=self.load_core()
        req='A wooden desk by a window at dusk, an open notebook and a fountain pen, no people, painted in gouache.'
        good=req+' The light is low and warm; there are no other people, and no writing, lettering or labels anywhere.'
        self.assertEqual(core.caption_issues_with((),req,good),[])                     # negations are not additions
        self.assertTrue(any(x.startswith('caption_adds_a_child') for x in
                            core.caption_issues_with((),req,req+' A young boy sits at the desk.')))
        self.assertTrue(any(x.startswith('caption_adds_people_the_prompt_does_not_have:man') for x in
                            core.caption_issues_with((),req,req+' A man in a coat leans over the notebook.')))
        self.assertTrue(any(x.startswith('caption_adds_written_text') for x in
                            core.caption_issues_with((),req,req+' A sign with text reads OPEN.')))
        self.assertTrue(any(x.startswith('caption_keeps_') for x in
                            core.caption_issues_with((),req,'A busy harbour at noon with ships and gulls.')))
        theme=[{'theme':'V001/S2','label':'excluded_theme','avoid':['burning church']}]
        self.assertTrue(any('rules_out' in x for x in core.caption_issues_with(theme,req,req+' A burning church in the distance.')))
        self.assertTrue(any('content_flag_unanswered' in x for x in core.caption_issues_with((),req,req+' Blood on the floor.')))
        self.assertEqual(core.caption_issues_with((),req,req+' Blood-orange sky outside.',
                                                  'a blood-orange evening sky, no injury anywhere in the picture'),[])
        # Words that name a person in one sense only (a REAL FLUX upsampler caption, 2026-11-24, of a scene with no people:
        # "weathered plank faces", hills as "overlapping blue-green silhouettes"): drawn, with a note for the look.
        smoke=('a wide green valley at dawn, a narrow dirt road leading to a small supply depot of stacked wooden crates '
               'under a canvas awning, mist lying in the low fields, distant hills, no people, painterly, soft edges')
        real=("Painterly landscape illustration with soft edges, showing a wide green valley at dawn beneath a pale"
              " blue and peach sky. In the foreground, a narrow ochre dirt road begins near the lower center and wi"
              "nds into the valley, its uneven surface marked by shallow ruts, scattered stones, and tufts of grass"
              " along the margins. The road leads toward a small supply depot in the middle distance, right of cent"
              "er. A faded tan canvas awning stretches over a low wooden platform where several stacks of rough-hew"
              "n wooden crates sit in orderly rows, some stacked two high and others piled three high. The crates h"
              "ave dark iron corner fittings and weathered plank faces, with no lettering or labels. Low posts supp"
              "ort the sagging awning, whose front edge hangs above the crates and casts a muted shadow across them"
              ". Dew-darkened grass borders the depot, while patches of fog drift around its base. Across the left "
              "and center midground, broad fields lie in layers of white mist, with only irregular green slopes and"
              " darker hedgerows emerging through the haze. Distant rounded hills form overlapping blue-green silho"
              "uettes along the horizon, their upper ridges touched by the first warm light of sunrise. Thin clouds"
              " gather above the hills, shifting from cool grey-blue overhead to pale apricot near the horizon. The"
              " empty road, open fields, and unoccupied depot contain no figures, animals, carts, or workers; only "
              "grasses, mist, the winding road, and the crate-filled shelter remain clearly defined within the wide"
              " composition.")
        self.assertEqual(core.caption_review_with((),smoke,real),
                         {'issues':[],'notes':['caption_says_faces,silhouettes:words_that_may_name_people:'
                                               'look_for_people_in_the_still_when_it_lands'],
                          'people_hints':['faces','silhouettes'],'stopped_on':[]})
        # a word that clearly names a person stops the caption for a decision; one that only may goes to the look
        for extra,word in (('Her face is lit by the dawn.','face'),('Two workers unload the crates.','workers'),
                           ('A hooded figure walks along the ridge.','figure')):
            self.assertEqual(core.caption_issues_with((),smoke,smoke+'. '+extra),
                             [f'caption_adds_people_the_prompt_does_not_have:{word}'])
        for extra,word in (('A lone figure stands on the ridge.','figure'),('A figure in the doorway.','figure'),
                           ("The lighthouse's dark silhouette is standing on the far point.",'silhouette'),
                           ('A carved figure decorates the gate.','figure')):
            r=core.caption_review_with((),smoke,smoke+'. '+extra)
            self.assertEqual((r['issues'],r['people_hints']),([],[word]))          # drawn; its look answers it
            self.assertEqual(core.people_question(smoke,r),{'prompt_excludes_people':True,'hints':[word]})
        self.assertEqual(core.caption_review_with((),smoke,smoke+'. No figures or workers appear anywhere.'),
                         {'issues':[],'notes':[],'people_hints':[],'stopped_on':[]})
        self.assertEqual(core.caption_review_with((),'a lone figure standing on a ridge at dawn',
                                                  'A lone figure stands on a ridge at dawn, his coat moving in the wind.'),
                         {'issues':[],'notes':[],'people_hints':[],'stopped_on':[]})
        # a prompt that rules people out asks every still's look the question, whatever words the caption uses
        self.assertTrue(core.people_excluded('an empty quay at dusk, nobody in sight'))
        self.assertTrue(core.people_excluded('a ledger on a desk, no people'))
        self.assertFalse(core.people_excluded('a soldier reads the order by lamplight'))
        self.assertEqual(core.people_question('a ledger on a desk, no people',{'people_hints':[]}),
                         {'prompt_excludes_people':True,'hints':[]})
        self.assertIsNone(core.people_question('a ledger on a desk',{'people_hints':[]}))
        # words in quotation marks are what FLUX writes into the picture: ones the prompt does not give are stopped
        led='a cluttered desk with an open ledger of handwritten names, no people'
        self.assertEqual(core.caption_issues_with((),led,'A cluttered desk with an open ledger of handwritten names '
                                                   'in brown ink: "Arthur Bell", \u201cEleanor Finch\u201d; no people.'),
                         ['caption_adds_words_to_draw:Arthur Bell|Eleanor Finch'])
        self.assertEqual(core.caption_issues_with((),'a shop sign reading "OPEN" above the door',
                                                  'A wooden shop sign reading "OPEN" above a green door.'),[])
        # the prompt's own quoted lines stay its own when the caption joins them into one block, and a prompt that gives
        # words in quotation marks asks for written text whatever it calls it (a real FLUX caption, 2026-12-09: a
        # chalkboard asked for in three quoted lines was stopped twice over, for "lettering" and for its own words)
        board=('A chalkboard outside a small cafe. Written on the board in white chalk, on two lines. The first line '
               'reads "open 7:30 - 18:00". The second line reads "coffee 2.50".')
        joined='A chalkboard outside a small cafe with two lines of white chalk lettering reading "open 7:30 - 18:00\\n'
        self.assertEqual(core.caption_issues_with((),board,joined+'coffee 2.50", the first line above the second.'),[])
        self.assertEqual(core.caption_issues_with((),board,joined+'coffee 3.50", the first line above the second.'),
                         ['caption_adds_words_to_draw:coffee 3.50'])
        self.assertEqual(core.quoted_pieces('a sign: "ONE\\nTWO" and \u201cthree\u201d'),['ONE','TWO','three'])
        # pieces the prompt quotes one by one stay its own when the caption runs them together as one row; a row
        # with a piece the prompt never gave is still stopped
        scale='A steel ruler. Under the long ticks are the numbers "0" "1" "2" "3", each once and in this order.'
        self.assertEqual(core.caption_issues_with((),scale,'A steel ruler engraved with the numbers "0 1 2 3" under '
                                                  'its long ticks, in order.'),[])
        self.assertEqual(core.caption_issues_with((),scale,'A steel ruler engraved with the numbers "0 1 2 3 4" under '
                                                  'its long ticks, in order.'),['caption_adds_words_to_draw:0 1 2 3 4'])
        # an edit caption from a reference image says what to take out: "remove all people" rules people out (a real
        # FLUX caption, 2026-11-24); "Crowd the pages" is a verb no word list can tell apart: that is a decision
        desk='the same desk seen closer, an open ledger of illegible entries, no people'
        self.assertEqual(core.caption_issues_with((),desk,'Keep the same desk seen closer with an open ledger of '
                                                  'illegible entries, but remove all people.'),[])
        self.assertEqual(core.caption_issues_with((),desk,'Keep the same desk seen closer, an open ledger of illegible '
                                                  'entries, no people. Crowd both pages with dense columns.'),
                         ['caption_adds_people_the_prompt_does_not_have:crowd'])
        # ...and a removal reaches only what closely follows it: a person revealed further on is still a person
        self.assertEqual(core.caption_issues_with((),desk,'Keep the same desk seen closer, an open ledger of illegible '
                                                  'entries; remove the fog to reveal two soldiers by the window.'),
                         ['caption_adds_people_the_prompt_does_not_have:soldiers'])
        # a stopped caption is drawn only when accepted for exactly that caption, with its reason; an added child never
        cap=smoke+". A soldier's helmet lies in the grass."
        iss=core.caption_issues_with((),smoke,cap)
        self.assertEqual(iss,['caption_adds_people_the_prompt_does_not_have:soldier'])
        sha=hashlib.sha256(cap.encode('utf-8')).hexdigest()
        self.assertEqual(core.caption_acceptance({'sha256':sha,'why':'only the helmet is there, nobody wears it'},cap,iss),
                         (True,None))
        self.assertFalse(core.caption_acceptance({'sha256':'0'*64,'why':'only the helmet is there, nobody wears it'},cap,iss)[0])
        self.assertFalse(core.caption_acceptance({'sha256':sha,'why':'fine'},cap,iss)[0])
        kid=smoke+'. A boy runs along the road.'
        kid_iss=core.caption_issues_with((),smoke,kid)
        self.assertIn('never accepted',core.caption_acceptance({'sha256':hashlib.sha256(kid.encode('utf-8')).hexdigest(),
                                                                'why':'he is only a small part of the wide scene'},
                                                               kid,kid_iss)[1])

    def flux_worker(self):
        spec=importlib.util.spec_from_file_location('flux_image_worker_t', ROOT/'scripts/image_worker.py')
        iw=importlib.util.module_from_spec(spec); spec.loader.exec_module(iw)
        return iw

    def run_flux(self, iw, job, captions, drawn):
        """image_worker.py's own generate path (FLUX 3 Image Klein int8), with only the ComfyUI process faked: the
        upsampler answers `captions` in turn, the image model writes a small PNG, and what it was given is kept."""
        root=self.home/'comfy'
        (root/'ComfyUI').mkdir(parents=True,exist_ok=True); (root/'ComfyUI'/'main.py').write_text('',encoding='utf-8')
        for sub,name in iw.MODELS.values():
            f=root/'ComfyUI'/'models'/sub/name; f.parent.mkdir(parents=True,exist_ok=True)
            if not f.exists():
                f.write_bytes(b'0'*64)
        work=self.home/'flux-work'
        caps=list(captions)
        def fake_run(proc,port,graph,timeout):
            kinds={str(n.get('class_type')) for n in graph.values() if isinstance(n,dict)}
            if 'TextGenerateV2' in kinds:
                return {'outputs':{'caption':{'text':[caps.pop(0)]}}},None
            drawn.append(graph['pos']['inputs']['text'])
            (work/'out').mkdir(parents=True,exist_ok=True)
            name=f'img{len(drawn)}.png'
            (work/'out'/name).write_bytes(b'\x89PNG\r\n\x1a\n'+bytes([len(drawn)])*2048)
            return {'outputs':{'save':{'images':[{'filename':name,'subfolder':''}]}}},None
        class Proc:
            returncode=None
            def poll(self): return None
        jobp=self.home/'flux-job.json'; save(jobp,{**job,'root':str(root)})
        code=0
        with mock.patch.object(iw,'start',return_value=(Proc(),None)), \
                mock.patch.object(iw,'wait_ready',return_value=({'system':{'comfyui_version':'0.41.0'}},None)), \
                mock.patch.object(iw,'run_prompt',side_effect=fake_run), mock.patch.object(iw,'free_models'), \
                mock.patch.object(iw,'stop'), mock.patch.object(iw,'stage_refs',return_value=[]), \
                mock.patch.object(iw.tempfile,'mkdtemp',side_effect=lambda **k: str(work)), \
                mock.patch.object(sys,'argv',['image_worker.py',str(jobp)]), \
                mock.patch('sys.stdout',new_callable=io.StringIO) as out:
            try:
                iw.main()
            except SystemExit as e:
                code=e.code
        return code,json.loads(out.getvalue().strip().splitlines()[-1])

    def test_flux_klein_draws_only_an_approved_caption_and_records_what_it_drew(self):
        # The real FLUX 3 Image Klein int8 path (image_worker.py: the gate, the upsampler stage, the caption check, the
        # image stage, the provenance), ComfyUI faked: no model, no GPU.
        self.write_plan()
        shots=self.shots_for_plan()
        iw=self.flux_worker()
        stills=self.run/'60-visuals/video-01/stills'
        req=shots[0]['frame_prompt']+', painterly, soft edges'
        job={'op':'generate','run':str(self.run),'video':1,
             'images':[{'shot_id':'S1','prompt':req,'out':str(stills/'S1.png'),'seed':7,'width':1024,'height':576}]}
        good=req+' The valley opens under a pale dawn sky; no people and no lettering anywhere.'
        drawn=[]
        code,out=self.run_flux(iw,job,[good],drawn)
        self.assertEqual(code,0,out)
        self.assertEqual((out['engine'],out['precision']),('flux3-image-klein-int8','int8'))
        self.assertEqual(drawn,[good])                                                  # the model got the checked caption
        rec=json.loads((self.run/'60-visuals/video-01/stills-provenance.json').read_text())['images']
        (_k,v),=rec.items()
        self.assertEqual((v['engine'],v['precision'],v['submitted_prompt'],v['drew_from'],v['seed']),
                         ('flux3-image-klein-int8','int8',good,'caption',7))
        self.assertEqual(v['models']['unet'],'flux3-image-klein-int8-convrot.safetensors')
        self.assertEqual(v['caption_checks'],[])
        self.assertEqual(v['caption_notes'],[])
        # A caption that adds a child is never drawn; the item fails and says why.
        (stills/'S1.png').unlink()
        drawn.clear()
        code,out=self.run_flux(iw,job,[req+' A small boy waves from the ridge.'],drawn)
        self.assertEqual((code,drawn),(1,[]))
        self.assertIn('caption_adds_a_child',out['images'][0]['error'])
        self.assertFalse((stills/'S1.png').exists())
        # ...unless the item says to draw the approved prompt itself instead (recorded as such).
        job['images'][0]['on_caption_refused']='draw_request'
        code,out=self.run_flux(iw,job,[req+' A small boy waves from the ridge.'],drawn)
        self.assertEqual((code,drawn),(0,[req]))
        v=next(iter(json.loads((self.run/'60-visuals/video-01/stills-provenance.json').read_text())['images'].values()))
        self.assertEqual((v['submitted_prompt'],v['drew_from']),(req,'request (its caption was refused)'))
        # A caption stopped for a word that does not mean what it seems is drawn when the director accepts exactly
        # that caption, with the reason; the still then carries the people question its look must answer.
        job['images'][0].pop('on_caption_refused')
        helmet=req+" A soldier's helmet lies in the grass, no people anywhere."
        if (stills/'S1.png').exists():
            (stills/'S1.png').unlink()
        drawn.clear()
        code,out=self.run_flux(iw,job,[helmet],drawn)
        sha=hashlib.sha256(helmet.encode('utf-8')).hexdigest()
        self.assertEqual((code,drawn),(1,[]))
        self.assertIn(sha,out['images'][0]['error'])
        job['images'][0]['accept_caption']={'sha256':sha,'why':'only the helmet lies there, nobody wears it'}
        code,out=self.run_flux(iw,job,[helmet],drawn)
        self.assertEqual((code,drawn),(0,[helmet]))
        v=next(iter(json.loads((self.run/'60-visuals/video-01/stills-provenance.json').read_text())['images'].values()))
        self.assertEqual(v['caption_accepted']['issues'],['caption_adds_people_the_prompt_does_not_have:soldier'])
        self.assertEqual(v['people_question'],{'prompt_excludes_people':False,'hints':['soldier']})
        looks=self.home/'looks.json'
        save(looks,{'never_show_checked':True,'looks':[{'file':str(stills/'S1.png'),'result':'clean','note':'a helmet in the grass at dawn'}]})
        r=cli('content-review','--run',self.run,'--video',1,'--pictures','--file',looks,expected=2)
        self.assertIn('must_say_whether_anyone_appears',' '.join(r['details']))
        save(looks,{'never_show_checked':True,'looks':[{'file':str(stills/'S1.png'),'result':'clean','note':'a helmet in the grass at dawn',
                              'people':'a soldier stands behind the helmet'}]})
        r=cli('content-review','--run',self.run,'--video',1,'--pictures','--file',looks,expected=2)
        self.assertIn('someone_appears_that_its_prompt_does_not_ask_for',' '.join(r['details']))
        save(looks,{'never_show_checked':True,'looks':[{'file':str(stills/'S1.png'),'result':'clean','note':'a helmet in the grass at dawn',
                              'people':'none: only the helmet, nobody near it'}]})
        self.assertTrue(cli('content-review','--run',self.run,'--video',1,'--pictures','--file',looks)['ok'])
        job['images'][0].pop('accept_caption')
        # A job cannot swap the model or its precision.
        job['models']={'unet':'flux-dev-fp16.safetensors'}
        code,out=self.run_flux(iw,job,[good],drawn)
        self.assertEqual(code,1)
        self.assertIn('cannot swap',out['error'])


    # ---------------------------------------------------------------- remediation 2026-11-24: payoff and significance
    def test_a_candidate_payoff_is_assessed_before_the_choice(self):
        # Each niche's reward has its own shape: a history built to a decisive outcome, a tutorial delivering value
        # step by step, a comedy paying off several times. The chosen candidate's payoff must be assessed (an
        # alternative's gap is only a warning) and rest on its own material.
        core=self.load_core()
        d=self.direction_doc()
        s=d['subject']
        ok=lambda subj: core.subject_issues(subj,'',600,('V001','V002'))[0]
        base=[x for x in ok(s) if 'payoff' in x]
        self.assertEqual(base,[])
        for shape in ('builds_to','several','progressive'):
            s['candidates'][0]['payoff']['shape']=shape
            self.assertFalse([x for x in ok(s) if 'payoff' in x],shape)
        s['candidates'][0]['payoff']['shape']='climax'
        self.assertTrue(any('payoff_shape_must_be' in x for x in ok(s)))
        s['candidates'][0]['payoff']['shape']='builds_to'
        s['candidates'][0]['payoff']['rests_on']=['M9']
        self.assertTrue(any('payoff_rests_on_material_the_candidate_lacks:M9' in x for x in ok(s)))
        s['candidates'][0]['payoff'].update(rests_on=['M1'],worth_the_buildup='yes')
        self.assertTrue(any(x.endswith('payoff_needs_worth_the_buildup') for x in ok(s)))
        s['candidates'][0].pop('payoff')
        self.assertTrue(any(x.startswith('subject_candidate_T1_needs_its_payoff_assessed') for x in ok(s)))
        s=self.direction_doc()['subject']
        s['candidates'][1].pop('payoff')                            # an alternative: considered, so only a warning
        iss,warn=core.subject_issues(s,'',600,('V001','V002'))
        self.assertFalse([x for x in iss if 'T2' in x and 'payoff' in x])
        self.assertTrue([x for x in warn if 'T2' in x and 'payoff' in x])
        s['value_to_carry'][0].pop('payoff')                        # the chosen payoff becomes the value carried
        self.assertIn('subject_value_to_carry_names_no_payoff_value:mark_the_value_the_payoff_delivers_with_payoff_true',
                      core.subject_issues(s,'',600,('V001','V002'))[0])

    def test_the_payoff_value_reaches_the_film_in_its_own_shape(self):
        # A payoff the film builds to lands at a key moment that says what it means; a progressive one is delivered
        # along the way by more than one beat and needs no invented climax; it is never silently dropped.
        core=self.load_core()
        d=self.direction_doc()
        beats=[{'id':f'B0{i}','carries':[]} for i in range(1,6)]
        beats[4].update(carries=['R1'],key_moment='the earned conclusion',significance={'matters_because':'x'})
        self.assertEqual([x for x in core.subject_handoff_issues(d,beats) if 'payoff' in x],[])
        beats[4].pop('key_moment')
        self.assertTrue(any(x.startswith('payoff_value_R1_reaches_no_key_moment') for x in core.subject_handoff_issues(d,beats)))
        d['subject']['candidates'][0]['payoff']['shape']='progressive'       # a tutorial: value step by step
        self.assertTrue(any(x.startswith('progressive_payoff_value_R1_is_carried_by_one_beat')
                            for x in core.subject_handoff_issues(d,beats)))
        beats[1]['carries']=['R1']; beats[3]['carries']=['R1']
        self.assertEqual([x for x in core.subject_handoff_issues(d,beats) if 'payoff' in x],[])
        d['subject']['dropped']=[{'id':'R1','why':'it did not fit the treatment in the end'}]
        self.assertTrue(any(x.startswith('payoff_value_R1_is_dropped') for x in core.subject_handoff_issues(d,beats)))

    def test_treatments_say_how_they_deliver_the_payoff(self):
        self.write_plan(lock=False)
        vd=self.run/'40-plans/video-01'
        d=self.direction_doc()
        save(vd/'direction.json',d)
        core=self.load_core()
        self.assertFalse([x for x in core.direction_facts(self.run,1)['issues'] if 'payoff' in x])
        d['treatments'][1].pop('carries_values')
        d['decision'].pop('carries_payoff')
        save(vd/'direction.json',d)
        iss=core.direction_facts(self.run,1)['issues']
        self.assertIn('treatment_T2_does_not_say_how_it_delivers_the_payoff:R1:carries_values[{value,how}]',iss)
        self.assertIn('decision_missing_carries_payoff:how_the_chosen_treatment_makes_the_payoff_land',iss)
        # a direction whose research has no payoff value (locked before it existed) is not asked
        d['subject']['value_to_carry'][0].pop('payoff')
        save(vd/'direction.json',d)
        self.assertFalse([x for x in core.direction_facts(self.run,1)['issues'] if 'carries_payoff' in x or 'delivers_the_payoff' in x])
        self.assertEqual(core.field_effects('treatment.carries_values'),('beat-map','script'))

    def test_a_reader_whose_words_say_it_changes_little_is_a_finding(self):
        # The labels say it landed; the reader's own account says it changes little: the account is the evidence.
        core=self.load_core()
        order=[f'L{i:03}' for i in range(1,21)]
        km={'id':'B05','key_moment':'the reveal','significance':{'matters_because':'it decides the war'}}
        spans=[(km,15,20)]
        dev=lambda **k: dict({'lines':'L015-L018','what_happened':'the agent sends the last message','event':'clear',
                              'significance':'clear','reward':'landed','why_from':'the video','learned_when':'before',
                              'why_it_matters':'it makes the plan work','would_be_different':'the plan would fail'},**k)
        self.assertEqual(core.development_findings('script',[dev()],set(),spans,order),[])
        f,=core.development_findings('script',[dev(would_be_different='nothing much would be different, the war goes on')],
                                     set(),spans,order)
        self.assertEqual((f['severity'],f['derived_from']['reward']),('major','landed'))
        self.assertIn('changes little',f['likely_cause'])
        # weighed, not dismissed: no finding; off a key moment: minor
        self.assertEqual(core.development_findings('script',[dev(would_be_different='not much would change in the plot, '
                                                                 'but the agent would be unmasked')],set(),spans,order),[])
        f,=core.development_findings('script',[dev(lines='L002-L004',why_it_matters='it does not really matter')],set(),spans,order)
        self.assertEqual(f['severity'],'minor')
        # the reader's own note stays beside the computed cause, never in its place
        f,=core.development_findings('script',[dev(significance='unclear',note='too many names')],set(),spans,order)
        self.assertEqual((f['likely_cause'],f['reader_note']),('what it means was never established for the viewer','too many names'))

    def test_a_development_counts_for_a_key_moment_by_measured_overlap(self):
        core=self.load_core()
        km={'id':'B05'}
        span=[(km,316.4,330.0)]
        self.assertEqual(core._dev_overlaps('final',{'at':'05:10-05:15'},span,()),[])        # ends a second before
        self.assertEqual(core._dev_overlaps('final',{'at':'05:16'},span,()),[km])            # 316.4-317.0 shared
        self.assertEqual(core._dev_overlaps('final',{'at':'05:30'},span,()),[])              # 330 is its end: touch only
        self.assertEqual(core._dev_overlaps('final',{'at':'05:20-06:10'},span,()),[km])

    def test_key_moments_are_reconciled_with_the_readers_account(self):
        # After an independent read, the director sets each key moment's planned meaning beside the reader's account;
        # a gap is fixed like a major finding (its cause named, a fresh read follows), a different valid reading is kept.
        vd=self.write_plan(review_script=False)
        _,rec=self.review('script',[{'id':'F1','severity':'minor','lines':['L001-L002'],'problem':'the opening starts slowly'}])
        doc=json.loads(Path(rec['answers_file']).read_text(encoding='utf-8'))
        self.assertEqual(list(doc['reconcile']),['B05'])
        r=doc['reconcile']['B05']
        self.assertTrue(r['planned']['matters_because'])
        self.assertEqual(r['planned']['values'][0]['id'],'R1')
        self.assertTrue(r['planned']['values'][0]['payoff'])
        self.assertEqual(r['reader'][0]['why_it_matters'],'each turn changes what the people can do')
        ans={'F1':{'action':'kept','kept_because':'subjective','note':'the slow start is the treatment choice'}}
        self.answer_file(rec['answers_file'],{'answers':ans},reconcile=None)
        iss=cli('plan-check','--run',self.run,'--video',1,expected=None)['issues']
        self.assertIn('script_review_r1_key_moments_not_reconciled_with_the_readers_account:B05',iss)
        self.answer_file(rec['answers_file'],{'answers':ans},reconcile={'B05':{'verdict':'gap','note':'the reader never saw what the order cost'}})
        self.assertIn('script_review_r1_key_moments_not_reconciled_with_the_readers_account:B05',
                      cli('plan-check','--run',self.run,'--video',1,expected=None)['issues'])     # a gap needs its cause
        self.answer_file(rec['answers_file'],{'answers':ans},reconcile={'B05':{'cause':'setup','revision':'the order is set up in beat B02 now'}})
        iss=cli('plan-check','--run',self.run,'--video',1,expected=None)['issues']
        self.assertFalse([x for x in iss if 'not_reconciled' in x])
        self.assertIn('script_review_round_2_required',iss)                         # a gap counts as a major finding
        self.answer_file(rec['answers_file'],{'answers':ans},reconcile={'B05':{'verdict':'different_but_valid',
                         'note':'they read it as luck, which the film allows'}})
        iss=cli('plan-check','--run',self.run,'--video',1,expected=None)['issues']
        self.assertFalse([x for x in iss if 'not_reconciled' in x or 'round_2' in x])

    def test_a_revised_significance_finding_names_its_cause(self):
        core=self.load_core()
        f={'id':'S1','severity':'major','derived_from':{'development':1}}
        self.assertIn('needs the cause',core.answer_problem('script',f,{'action':'revised','lines':['L005']}))
        self.assertIsNone(core.answer_problem('script',f,{'action':'revised','lines':['L005'],'cause':'order'}))
        self.assertIn('which cause',core.answer_problem('script',f,{'action':'revised','lines':['L005'],'cause':'other'}))
        self.assertIsNone(core.answer_problem('script',f,{'action':'revised','lines':['L005'],
                                                          'cause':'other: the joke needs a beat of silence'}))
        self.assertIsNone(core.answer_problem('script',{'id':'F1','severity':'minor'},{'action':'revised','lines':['L1']}))


    # ---------------------------------------------------------------- remediation 2026-11-24: niche, readers, hand-offs
    def test_a_cohort_length_refuses_mixed_story_forms_unless_explained(self):
        self.legacy_run()                       # a director-set cohort_id on the cards (before niche discovery)
        for i,(form,cid) in enumerate((('tutorial','mine'),('historical narrative','mine')),1):
            cp=self.run/f'20-analysis/cards/V00{i}.json'
            card=json.loads(cp.read_text(encoding='utf-8')); card.update(story_form=form,cohort_id=cid); save(cp,card)
        out=cli('length','--run',self.run,'--video',1,'--mode','standard','--cohort-id','mine','--refs','V001,V002',
                '--pace-wpm',145,'--pace-why','the test narrator reads at this pace',expected=2)
        self.assertIn('mixes story forms',out['error'])
        out=cli('length','--run',self.run,'--video',1,'--mode','standard','--cohort-id','mine','--refs','V001,V002',
                '--pace-wpm',145,'--pace-why','the test narrator reads at this pace',
                '--forms-why','both are single-subject explainers of the same depth whatever their labels',expected=None)
        if out.get('ok'):
            lock=json.loads((self.run/'40-plans/video-01/length-lock.json').read_text(encoding='utf-8'))
            self.assertEqual(lock['story_forms'],['historical narrative','tutorial'])
            self.assertTrue(lock['forms_why'])
            core=self.load_core()
            self.assertEqual(core.locked_niche_names(self.run,lock),{'mine','military history'})

    def test_evidence_from_outside_the_niche_is_a_borrowed_technique(self):
        self.write_plan(lock=False)
        core=self.load_core()
        cp=self.run/'20-analysis/cards/V003.json'
        card=json.loads(cp.read_text(encoding='utf-8')); card.update(niches=['cooking']); save(cp,card)
        d=self.direction_doc()
        d['evidence']['references']=['V001','V002','V003']
        save(self.run/'40-plans/video-01/direction.json',d)
        iss=core.direction_facts(self.run,1)['issues']
        self.assertTrue(any(x.startswith('direction_evidence_V003_is_outside_the_locked_niche') for x in iss),iss)
        d['evidence']['borrowed']=[{'ref':'V003','technique':'the close slow build before each reveal',
                                    'not_taken':'its kitchen subject and its recipe structure'}]
        save(self.run/'40-plans/video-01/direction.json',d)
        self.assertFalse([x for x in core.direction_facts(self.run,1)['issues'] if 'outside_the_locked_niche' in x])
        d['subject']['scope'].pop('boundary')
        save(self.run/'40-plans/video-01/direction.json',d)
        self.assertIn('subject_niche_scope_needs_boundary',core.direction_facts(self.run,1)['issues'])

    def test_reader_packets_carry_no_pitch_and_no_excluded_scenes(self):
        self.write_plan(lock=False)
        vd=self.run/'40-plans/video-01'
        d=self.direction_doc()
        d['approaches'][2]['pitch']='THE DIRECTORS PITCH: this structure will make the battle unforgettable for everyone'
        save(vd/'direction.json',d)
        core=self.load_core()
        cut=[{'theme':'V001/S2','what':'a burning church at night','kind':'creative','label':'excluded_theme','avoid':[]}]
        with mock.patch.object(core,'excluded_themes',return_value=cut):
            code,pk=self.core_call(core,'review-packet','--run',self.run,'--video',1,'--kind','treatment')
            self.assertIn('burning church',core.house_rules(self.run,1))          # what the old packet would have said
        self.assertEqual(code,0,pk)
        text=Path(pk['packet']).read_text(encoding='utf-8')
        self.assertNotIn('burning church',text)
        self.assertNotIn('THE DIRECTORS PITCH',text)
        self.assertIn('House rules',text)
        self.assertNotIn('left out on purpose',text)
        meta=json.loads(next((vd/'reviews').glob('packet-treatment-r1.json')).read_text(encoding='utf-8'))
        self.assertIn('stops being one when',meta.get('scope_request') or '')         # the niche's line goes to the reader

    def test_a_read_records_how_its_reader_was_isolated(self):
        self.write_plan(review_script=False)
        _,rec=self.review('script',[{'id':'F1','severity':'minor','lines':['L001-L002'],'problem':'the opening starts slowly'}],
                          {'F1':{'action':'kept','kept_because':'subjective','note':'the slow start is the treatment choice'}})
        r=json.loads(Path(rec['record']).read_text(encoding='utf-8'))
        self.assertFalse(r['reader_confined'])
        self.assertIn('not confined',r['reader_route'])
        warn=cli('plan-check','--run',self.run,'--video',1,expected=None).get('warnings') or []
        self.assertTrue(any('review-read confines' in w for w in warn))

    def test_a_revision_gets_a_fresh_read_where_it_matters(self):
        # A fresh read follows a revision that touches what the reader's verdict rested on, however few its words; many
        # words reworded elsewhere do not force one (the user, 2026-11-24: no percentage decides it).
        core=self.load_core()
        old={f'L{i:03}':'the quiet order moved the depots before the march began at dawn' for i in range(1,21)}
        new=dict(old)
        self.assertEqual(core.script_revised_share(old,new),0.0)
        for i in range(1,11):
            new[f'L{i:03}']='an entirely different sentence about the river and the bridge and the town'
        self.assertGreater(core.script_revised_share(old,new),0.25)
        vd=self.write_plan(review_script=False)
        _,rec=self.review('script',[{'id':'F1','severity':'minor','lines':['L001-L030'],'problem':'the first half drags on'}])
        sc=json.loads((vd/'script.json').read_text(encoding='utf-8'))
        for l in sc['lines'][:30]:
            l['text']='a rewritten line that tells the depot story from the river crossing instead, plainly and briefly now.'
        save(vd/'script.json',sc)
        self.answer_file(rec['answers_file'],{'answers':{'F1':{'action':'revised','lines':['L001-L030'],'note':''}}})
        pc=cli('plan-check','--run',self.run,'--video',1,expected=None)
        self.assertFalse([x for x in pc['issues'] if x.startswith('script_revised_where_it_matters')],pc['issues'])
        self.assertTrue(any(w.startswith('script revised since its last read:') and 'none carries' in w
                            for w in pc['warnings']),pc['warnings'])
        deps=core.script_dependencies(vd)
        self.assertIn('key_moment:B05',deps['L045'])
        self.assertIn('payoff:R1',deps['L045'])
        self.assertNotIn('L001',deps)
        # one sentence of the key moment rewritten: its reader read another ending
        sc['lines'][44]['text']='and in the end the order saved nobody, because the depots burned before the march came.'
        save(vd/'script.json',sc)
        iss=cli('plan-check','--run',self.run,'--video',1,expected=None)['issues']
        self.assertTrue(any(x.startswith('script_revised_where_it_matters_since_its_last_read:L045(key_moment:B05)')
                            for x in iss),iss)
        # the director says on record that the change is wording only: no fresh read forced for it
        self.answer_file(rec['answers_file'],{'revision_notes':{'L045':'a clearer word order, the same ending and meaning'}})
        iss=cli('plan-check','--run',self.run,'--video',1,expected=None)['issues']
        self.assertFalse([x for x in iss if x.startswith('script_revised_where_it_matters')],iss)

    def test_a_line_added_renumbers_the_lines_after_it_without_rewriting_them(self):
        # 2026-11-25: the read's lines are matched to the revised script by their words, so a line added early flags
        # only itself (drafts were edited in place to keep the numbers); a key moment's line moved, reworded or removed
        # beside still asks for a fresh read, and each held silence follows its line.
        vd=self.write_plan(review_script=False)
        sc=json.loads((vd/'script.json').read_text(encoding='utf-8'))
        for i,l in enumerate(sc['lines'],1):
            l['text']=l['text'][:-1]+f' at step {i}.'
        sc['lines'][29].pop('pause_after_s'); sc['lines'][29].update({'pause_total_s':2.0,'pause_via':'edit',**HELD})
        save(vd/'script.json',sc)
        self.review_script()
        rows=sc['lines']
        def renumber():
            for i,r in enumerate(rows,1): r['id']=f'L{i:03}'
            save(vd/'script.json',sc)
        def spans(*pairs):
            bm=json.loads((vd/'beat-map.json').read_text(encoding='utf-8'))
            for b,(lo,hi) in zip(bm['beats'],pairs): b['line_start'],b['line_end']=lo,hi
            save(vd/'beat-map.json',bm)
        def issues(prefixes=('script_revised_where_it_matters','script_changed_after_review','holds_changed')):
            pc=cli('plan-check','--run',self.run,'--video',1,expected=None)
            return [x for x in pc['issues'] if x.startswith(prefixes)],pc['warnings']
        rows.insert(4,{'id':'X','text':'A line added in the opening, about the order and the bridge.','pause_after_s':0})
        renumber(); spans((1,11),(12,21),(22,31),(32,41),(42,53))
        iss,warn=issues()
        self.assertEqual(iss,[])
        self.assertTrue(any(w.startswith('script edited after its last read on 1 line(s)') and w.endswith('L005') for w in warn),warn)
        self.assertTrue(any('(matched by their words: 1 added)' in w for w in warn),warn)
        # the key moment's last line moved to its start: the order its reader followed has changed
        rows.insert(41,rows.pop(52)); renumber()
        iss,warn=issues()
        self.assertTrue(any(x.startswith('script_revised_where_it_matters_since_its_last_read:L042(key_moment:B05)') for x in iss),iss)
        self.assertTrue(any('1 added, 1 moved' in w for w in warn),warn)
        rows.insert(52,rows.pop(41)); renumber()
        self.assertEqual(issues()[0],[])
        # its first line reworded: a fresh read follows, or a note says the meaning is unchanged (by its number now)
        first=rows[41]['text']
        rows[41]['text']='And in the end the order saved nobody, because the depots burned before the march came.'
        renumber()
        self.assertTrue(any(x.startswith('script_revised_where_it_matters_since_its_last_read:L042(key_moment:B05)')
                            for x in issues()[0]))
        answers=sorted((vd/'reviews').glob('script-r*-answers.json'))[-1]
        self.answer_file(answers,{'revision_notes':{'L042':'a clearer word order, the same ending and meaning'}})
        self.assertEqual([x for x in issues()[0] if x.startswith('script_revised_where_it_matters')],[])
        self.answer_file(answers,{'revision_notes':{}})
        rows[41]['text']=first
        # the line just before the key moment removed: what the moment carries is named beside it
        rows.pop(40); renumber(); spans((1,11),(12,21),(22,31),(32,40),(41,52))
        self.assertTrue(any('L040(removed_beside:L041(key_moment:B05))' in x for x in issues()[0]),issues()[0])

    def test_a_picture_is_never_asked_to_show_doubt_and_the_music_its_direction(self):
        core=self.load_core()
        # the owner, 2026-12-10: how surely a picture shows what the research leaves open is the niche's way, never a
        # check: no shot is asked for uncertainty_shown, and an older plan's advisory list no longer names it
        self.assertFalse(hasattr(core,'uncertain_shot_issues'))
        self.assertIsNone(core.NEW_PLANNING_RULES.search('shot_S1_of_beat_B01_needs_uncertainty_shown:R2_speculative'))
        # a music track says how it serves its beats; the direction it answered goes on record
        self.write_plan()
        self.shots_for_plan()
        self.assertFalse([x for x in cli('shot-check','--run',self.run,'--video',1,expected=None)['issues']
                          if 'uncertainty' in x])
        job={'op':'generate','run':str(self.run),'video':1,'tracks':[{'video':1,'beats':['B05'],'caption':'a low warm pulse','duration':20,
                                                                      'out':str(self.home/'bed.wav')}]}
        jp=self.home/'mjob.json'; save(jp,job)
        self.assertIn('track_1_needs_serves:how_its_caption_carries_out_the_sound_direction_of_its_beats',
                      cli('media-check','--job',jp,'--kind','music',expected=2)['issues'])
        job['tracks'][0]['serves']='a low pulse under the earned conclusion that never announces it'
        save(jp,job)
        with mock.patch('sys.stdout',new_callable=io.StringIO):
            g=core.media_gate(job,'music')
        self.assertTrue(g['ok'],g['issues'])
        self.assertEqual(g['records'][0]['serves'],job['tracks'][0]['serves'])
        self.assertEqual(g['records'][0]['direction']['beats']['B05']['key_moment'],'the earned conclusion')

    def test_a_music_bed_replaced_at_its_path_is_not_the_bed_that_was_made(self):
        core=self.load_core()
        with tempfile.TemporaryDirectory() as td:
            rd=Path(td)/'run'; (rd/'70-edit/video-01/music').mkdir(parents=True)
            bed=rd/'70-edit/video-01/music/M1.wav'; bed.write_bytes(b'RIFF-first')
            save(rd/'state.json',{'schema':core.SCHEMA,'run_id':'r'})
            core.record_media(rd,1,'music',[{'out':str(bed),'beats':['B01'],'production_rev':0}])
            rec=json.loads((rd/'70-edit/video-01/music-provenance.json').read_text(encoding='utf-8'))
            (k,v),=rec['tracks'].items()
            self.assertEqual(v['file_sha256'],core.file_sha256(bed))
            bed.write_bytes(b'RIFF-replaced')
            self.assertNotEqual(v['file_sha256'],core.file_sha256(bed))


    # ---------------------------------------------------------------- remediation 2026-11-24: style, pace, comprehension
    def test_stills_carry_exactly_the_locked_style(self):
        self.write_plan()
        shots=self.shots_for_plan()                                   # the direction is locked: the style is locked too
        core=self.load_core()
        stills=self.home/'stills'
        job={'op':'generate','run':str(self.run),'video':1,
             'images':[{'shot_id':'S1','prompt':shots[0]['frame_prompt']+', painterly, soft edges','out':str(stills/'S1.png')}]}
        jp=self.home/'style-job.json'; save(jp,job)
        ok=cli('media-check','--job',jp,'--kind','stills')
        self.assertEqual(ok['direction']['style_prompt'],'painterly, soft edges')
        # another look: the style is not carried and the added words reach for what the lock calls another look
        job['images'][0]['prompt']=shots[0]['frame_prompt']+', photorealistic, harsh flash'
        save(jp,job)
        iss=cli('media-check','--job',jp,'--kind','stills',expected=2)['issues']
        self.assertTrue(any(x.startswith('item_1_does_not_carry_the_locked_style') for x in iss),iss)
        self.assertTrue(any(x.startswith('item_1_reaches_for_another_look:photorealistic') for x in iss),iss)
        # a shot's own light and framing are free with their reason: the look is an identity, not identical wording
        job['images'][0]['prompt']=shots[0]['frame_prompt']+', painterly, soft edges, low warm rim light from the lamp'
        save(jp,job)
        self.assertTrue(any(x.startswith('item_1_adds_words_beyond_the_approved_prompt_and_the_style') for x in
                            cli('media-check','--job',jp,'--kind','stills',expected=2)['issues']))
        job['images'][0]['style_note']='the lamp is the only light in this shot, so its rim light belongs to the picture'
        save(jp,job)
        self.assertTrue(cli('media-check','--job',jp,'--kind','stills')['ok'])
        job['images'][0]['prompt']=shots[0]['frame_prompt']+', a soft-edged painterly wash'
        job['images'][0]['style_note']='the same painterly soft look, worded for a wash of mist over the valley'
        save(jp,job)
        self.assertTrue(cli('media-check','--job',jp,'--kind','stills')['ok'])
        self.assertEqual(core.media_gate(job,'stills')['records'][0]['style_note'],job['images'][0]['style_note'])
        # a note never covers another look: that is a relock, or one picture's departure said on purpose
        job['images'][0]['prompt']=shots[0]['frame_prompt']+', painterly, soft edges, photorealistic detail'
        save(jp,job)
        self.assertTrue(any(x.startswith('item_1_reaches_for_another_look:photorealistic') for x in
                            cli('media-check','--job',jp,'--kind','stills',expected=2)['issues']))
        job['images'][0]['style_departure']='an archival photograph insert, shown as a document inside the painted film'
        save(jp,job)
        self.assertTrue(cli('media-check','--job',jp,'--kind','stills')['ok'])
        for k in ('style_departure','style_note'):
            job['images'][0].pop(k)
        # a reference image steers the picture like words: the run's own material, or a locked style reference
        job['images'][0]['prompt']=shots[0]['frame_prompt']+', painterly, soft edges'
        outside=self.home/'elsewhere.png'; outside.write_bytes(b'\x89PNG\r\n\x1a\n'+b'0'*64)
        job['images'][0]['refs']=[str(outside)]
        save(jp,job)
        self.assertTrue(any(x.startswith('item_1_reference_outside_the_run:elsewhere.png') for x in
                            cli('media-check','--job',jp,'--kind','stills',expected=2)['issues']))
        inside=self.run/'60-visuals/video-01/stills/S0.png'; inside.parent.mkdir(parents=True,exist_ok=True)
        inside.write_bytes(outside.read_bytes())
        job['images'][0]['refs']=[str(inside)]
        save(jp,job)
        self.assertTrue(cli('media-check','--job',jp,'--kind','stills')['ok'])
        job['images'][0].pop('refs')
        # a lock without what would be another look is refused
        self.assertIn('--departs-when',cli('style-lock','--run',self.run,'--video',1,'--style-prompt','oil paint',
                                           '--why','trying another look entirely',expected=2)['error'])
        # a change of style is a new revision with its reason, kept in history
        cli('style-lock','--run',self.run,'--video',1,'--style-prompt','gouache, warm muted palette','--departs-when','photorealistic, flat vector',expected=2)
        r=cli('style-lock','--run',self.run,'--video',1,'--style-prompt','gouache, warm muted palette','--departs-when','photorealistic, flat vector',
              '--palette','#AA8844,#334455','--why','the treatment reader found the painterly look too soft')
        lock=json.loads((self.run/'60-visuals/video-01/style-lock.json').read_text(encoding='utf-8'))
        self.assertEqual((r['rev'],lock['history'][0]['style_prompt']),(2,'painterly, soft edges'))
        # a thumbnail carries the look, or says why it departs from it
        th={'run':str(self.run),'video':1,'purpose':'thumbnail',
            'images':[{'prompt':'a bold close portrait of a surveyor at dawn with a broken bridge behind','out':str(stills/'t.png')}]}
        save(jp,th)
        self.assertTrue(any('thumbnail_does_not_carry_the_locked_style' in x for x in cli('media-check','--job',jp,'--kind','stills',expected=2)['issues']))
        th['images'][0]['style_departure']='a thumbnail must read at a tiny size, so it is flatter and bolder than the film'
        save(jp,th)
        self.assertTrue(cli('media-check','--job',jp,'--kind','stills')['ok'])
        # the upsampler's caption keeps the locked look
        req='a wide valley at dawn, gouache, warm muted palette'
        self.assertIn('caption_drops_the_locked_style',' '.join(core.caption_review_with(
            (),req,'A photorealistic wide valley at dawn under a cold sky.',None,'gouache, warm muted palette')['issues']))
        self.assertEqual(core.caption_review_with((),req,'A gouache painting of a wide valley at dawn in a warm muted '
                                                  'palette.',None,'gouache, warm muted palette')['issues'],[])
        self.assertIn('caption_reaches_for_another_look:photorealistic',core.caption_review_with(
            (),req,'A gouache, warm muted palette view of a wide valley at dawn, photorealistic.',None,
            'gouache, warm muted palette',['photorealistic'])['issues'])
        # the lock goes stale when the treatment's visual language changes
        d=json.loads((self.run/'40-plans/video-01/direction.json').read_text(encoding='utf-8'))
        d['treatments'][0]['visual_language']='charcoal sketches on grey paper, high contrast, for this video'
        save(self.run/'40-plans/video-01/direction.json',d)
        self.assertTrue(any('visual_language_changed' in x for x in core.style_lock_state(self.run,1)[1]))

    def test_pace_needs_its_reason_and_is_never_a_blind_average(self):
        self.lock_niche()
        core=self.load_core()
        args=['length','--run',self.run,'--video',1,'--mode','standard','--niche','military history',
              '--story-form','historical narrative','--refs','V001,V002']
        code,out=self.core_call(core,*args,'--pace-wpm','145')
        self.assertEqual(code,2); self.assertIn('--pace-why',out['error'])
        with mock.patch.object(core,'compute_ref_wpm',return_value=(150,{'V001':118,'V002':182})):
            code,out=self.core_call(core,*args)
        self.assertEqual(code,2); self.assertIn('very different paces',out['error'])
        # intent against delivery, relative to this narration's own norm (never a universal range)
        beats=[{'id':'B1','pace':'slow and reflective'},{'id':'B2','pace_relative':'faster'},{'id':'B3','pace':'steady'},
               {'id':'B4','pace':'steady'},{'id':'B5','pace':'unhurried'}]
        beats+=[{'id':'B6','pace':'steady'},{'id':'B7','pace':'steady'}]
        rows=[{'id':'B1','wpm_inside_lines':180,'numbers_per_min':1},{'id':'B2','wpm_inside_lines':120,'numbers_per_min':0},
              {'id':'B3','wpm_inside_lines':150,'numbers_per_min':0},{'id':'B4','wpm_inside_lines':178,'numbers_per_min':9},
              {'id':'B5','wpm_inside_lines':125,'numbers_per_min':0},{'id':'B6','wpm_inside_lines':152,'numbers_per_min':0},
              {'id':'B7','wpm_inside_lines':148,'numbers_per_min':0}]
        sig=core.pace_signals(rows,beats)
        self.assertEqual({f['beat']:f['kind'] for f in sig},{'B1':'asked_slower_runs_faster_than_usual',
                                                             'B2':'asked_faster_runs_slower_than_usual',
                                                             'B4':'fast_where_densest'})
        self.assertEqual((sig[0]['narration_median_wpm'],sig[0]['variation_from']),(150,'beats'))
        # the same beats in a narration whose lines vary this much anyway: natural variation, nothing to examine
        lines=[{'words':12,'start_s':0,'end_s':12*60/v} for v in (90,110,135,150,165,190,210)]
        self.assertEqual(core.pace_signals(rows,beats,lines),[])
        # a whole narration outside the pace of every reference is examined once, for the whole
        whole=core.pace_signals(rows,beats,lines,{'reference_wpm':[120,140],'target_wpm':135})
        self.assertEqual([(f['beat'],f['kind'],f['references_wpm']) for f in whole],
                         [('overall','narration_outside_every_references_pace',[120,140])])
        self.assertEqual(core.pace_intent({'pace':'brisk but calm'}),None)            # mixed words: not inferred
        txt='## Self-audit\nok\n## Pace\n- B1: the quickening is the point here, the reveal rushes in\n## Next\n'
        self.assertIn('B1',core.editorial_section(txt,'pace'))
        self.assertNotIn('Next',core.editorial_section(txt,'pace'))

    def test_comprehension_signals_are_classified_in_context(self):
        vd=self.write_plan()
        sc=json.loads((vd/'script.json').read_text(encoding='utf-8'))
        sc['lines'][0]['text']='In Vienna, Anna met Boris, Carla and Dmitri at the station before the long march began there.'
        sc['lines'][1]['text']='Boris carried the money. Carla carried the papers. Dmitri carried nothing but the maps today.'
        sc['lines'][2]['text']='Dmitri watched Anna. Nobody in Vienna watched Dmitri, and Boris never asked Carla why at all.'
        save(vd/'script.json',sc)
        iss=cli('plan-check','--run',self.run,'--video',1,expected=None)['issues']
        self.assertTrue(any(x.startswith('comprehension_signals_not_classified_in_the_editorial_review:L001') for x in iss),iss)
        rv=(vd/'editorial-review.md').read_text(encoding='utf-8')
        (vd/'editorial-review.md').write_text(rv+'\n## Comprehension\n- L001: necessary_complexity: the four travellers are the '
                                              'story, each named by what they carry\n',encoding='utf-8')
        iss=cli('plan-check','--run',self.run,'--video',1,expected=None)['issues']
        self.assertFalse([x for x in iss if x.startswith('comprehension_signals_not_classified')])
        b=json.loads((vd/'blueprint.json').read_text(encoding='utf-8')); b.pop('audience_knows'); save(vd/'blueprint.json',b)
        self.assertTrue(any(x.startswith('blueprint_missing_audience_knows') for x in
                            cli('plan-check','--run',self.run,'--video',1,expected=None)['issues']))
        # one line may answer signals that share a root (a name, a beat); never a blanket line over unrelated ones
        core=self.load_core()
        sig=['L001-L003: 4 names to hold arrive in about 30 s (Anna, Boris, Carla, Dmitri). Can a first-time viewer hold them?',
             'L020: "Boris" returns after about 4.0 min, heard only once or twice before. Does the viewer still know?',
             'L040: "Vienna" returns after about 5.0 min, heard only once or twice before. Does the viewer still know?']
        beat_of={'L001':'B01','L020':'B02','L040':'B04'}
        ok='- L001, L020: necessary_complexity: Boris is the thread the story follows, and his return pays it off\n'
        self.assertEqual(core.comprehension_unclassified(sig,ok,beat_of),(['L040'],[]))
        blanket='- L001, L020, L040: necessary_complexity: all of these are fine, the viewer will cope with them\n'
        self.assertEqual(core.comprehension_unclassified(sig,blanket,beat_of),([],['L040']))
        own=blanket+'- L040: missing_context: Vienna needs a reminder of the station where it all began\n'
        self.assertEqual(core.comprehension_unclassified(sig,own,beat_of),([],[]))
        self.assertEqual(core.comprehension_unclassified(sig,blanket,{'L001':'B01','L020':'B01','L040':'B01'}),([],[]))
        # a line the editorial review names as a comprehension gap is one a later revision must have read again
        self.assertNotIn('comprehension_gap',core.script_dependencies(vd).get('L001',[]))      # necessary_complexity
        rv=(vd/'editorial-review.md').read_text(encoding='utf-8')
        (vd/'editorial-review.md').write_text(rv+'- L002: accidental_confusion: the maps need a word of context before '
                                              'they matter\n',encoding='utf-8')
        self.assertIn('comprehension_gap',core.script_dependencies(vd).get('L002',[]))

    def test_an_older_direction_keeps_its_plan_and_hears_the_new_rules_as_advice(self):
        # A direction approved before the planning rules of 2026-11-24 (its lock has no planning_rules stamp) is never
        # sent back to re-plan: those checks become advisories. Its other checks stay as they are.
        vd=self.write_plan()
        lock=json.loads((vd/'direction-lock.json').read_text(encoding='utf-8'))
        self.assertEqual(lock['planning_rules'],10)              # a new lock is stamped (10: a planned drawing or take carried through, 2026-12-07)
        b=json.loads((vd/'blueprint.json').read_text(encoding='utf-8')); b.pop('audience_knows'); save(vd/'blueprint.json',b)
        self.assertTrue(any(x.startswith('blueprint_missing_audience_knows') for x in
                            cli('plan-check','--run',self.run,'--video',1,expected=None)['issues']))
        lock.pop('planning_rules'); save(vd/'direction-lock.json',lock)             # an older direction's lock
        pc=cli('plan-check','--run',self.run,'--video',1,expected=None)
        self.assertFalse([x for x in pc['issues'] if x.startswith('blueprint_missing_audience_knows')],pc['issues'])
        self.assertTrue(any(w.startswith('advisory') and 'blueprint_missing_audience_knows' in w for w in pc['warnings']))
        (vd/'editorial-review.md').unlink()                                         # not a planning rule: still an issue
        self.assertIn('editorial_review_missing',cli('plan-check','--run',self.run,'--video',1,expected=None)['issues'])
        core=self.load_core()
        iss=['style_lock_missing:x','item_1_prompt_does_not_carry_shot_S1_frame_prompt','caption_adds_a_child:boy',
             'track_1_needs_serves:y','content_flag_unanswered:z']
        warn=[]
        self.assertEqual(core.older_plan_advisory(self.run,1,iss,warn),['style_lock_missing:x','track_1_needs_serves:y'])
        self.assertEqual(iss,['item_1_prompt_does_not_carry_shot_S1_frame_prompt','caption_adds_a_child:boy',
                              'content_flag_unanswered:z'])
        self.assertEqual(len(warn),2)
        # A substantive revision of the older direction (the chosen treatment's sound: beat map, music and edit go back
        # to work) applies the current rules where it reaches, and only there.
        (vd/'editorial-review.md').write_text('## Self-audit\nNotes.\n',encoding='utf-8')
        d=json.loads((vd/'direction.json').read_text(encoding='utf-8'))
        ch=d['decision']['treatment']
        next(t for t in d['treatments'] if str(t.get('id'))==str(ch))['sound']='a low cello drone under every reveal, for this video'
        save(vd/'direction.json',d)
        cli('direction-lock','--run',self.run,'--video',1,'--revise','the reveals get a low cello drone')
        lk=json.loads((vd/'direction-lock.json').read_text(encoding='utf-8'))
        self.assertNotIn('planning_rules',lk)                                     # still an older direction...
        self.assertIn('music',lk['planning_migration']['artifacts'])              # ...migrated where the revision reaches
        self.assertIn('treatment.sound',lk['planning_migration']['sections'])
        self.assertNotIn('shot-plan',lk['planning_migration']['artifacts'])
        iss=['track_1_needs_serves:y','shot_S1_asks_the_image_model_to_draw:z','blueprint_missing_audience_knows:w']
        warn=[]
        self.assertEqual(sorted(core.older_plan_advisory(self.run,1,iss,warn)),
                         ['blueprint_missing_audience_knows:w','shot_S1_asks_the_image_model_to_draw:z'])
        self.assertEqual(iss,['track_1_needs_serves:y'])                         # new music must say what it serves
        # a rule about one treatment, candidate or value applies when that one was revised, never because another was
        iss=[f'treatment_{ch}_does_not_say_how_it_delivers_the_payoff','treatment_ZZ9_does_not_say_how_it_delivers_the_payoff',
             'decision_missing_carries_payoff']
        core.older_plan_advisory(self.run,1,iss,[])
        self.assertEqual(iss,[f'treatment_{ch}_does_not_say_how_it_delivers_the_payoff'])
        mig={'sections':['subject.value_to_carry.V1'],'artifacts':['beat-map']}
        self.assertTrue(core.migrated_rule('subject_value_V1_is_the_payoff_but_rests_on_none_of_its_material:x',mig,'T1','C1'))
        self.assertFalse(core.migrated_rule('subject_value_V2_is_the_payoff_but_rests_on_none_of_its_material:x',mig,'T1','C1'))
        self.assertFalse(core.migrated_rule('payoff_value_V2_is_dropped:x',mig,'T1','C1'))
        self.assertTrue(core.migrated_rule('payoff_value_V2_reaches_no_key_moment:x',mig,'T1','C1'))    # the beat map is re-made
        self.assertFalse(core.migrated_rule('subject_candidate_C2_needs_its_payoff_assessed',mig,'T1','C1'))
        self.assertTrue(core.migrated_rule('subject_candidate_C2_needs_its_payoff_assessed',
                                           {'sections':['subject.selection.candidate']},'T1','C1'))    # another subject
        self.assertFalse(core.migrated_rule('script_review_r2_key_moments_not_reconciled_with_the_readers_account:K1',
                                            mig,'T1','C1'))
        # a harmless revision (the evidence's wording) reaches nothing and migrates nothing more
        d['evidence']['notes']='one more observation about the openings, nothing that changes the film'
        save(vd/'direction.json',d)
        cli('direction-lock','--run',self.run,'--video',1,'--revise','an evidence note')
        lk2=json.loads((vd/'direction-lock.json').read_text(encoding='utf-8'))
        self.assertEqual(lk2['planning_migration']['artifacts'],lk['planning_migration']['artifacts'])

    def test_a_changed_beat_flags_its_unchanged_lines(self):
        vd=self.write_plan()
        first=cli('plan-check','--run',self.run,'--video',1,expected=None)
        if not first['ready']:
            self.skipTest('the fixture plan does not pass plan-check here: '+','.join(first['issues'][:3]))
        bm=json.loads((vd/'beat-map.json').read_text(encoding='utf-8'))
        bm['beats'][1]['experience']='the viewer now feels the cost before the order, a different beat'
        save(vd/'beat-map.json',bm)
        iss=cli('plan-check','--run',self.run,'--video',1,expected=None)['issues']
        self.assertTrue(any(x.startswith('beat_B02_changed_since_its_lines_were_checked') for x in iss),iss)
        cli('plan-check','--run',self.run,'--video',1,'--keep','short',expected=2)            # a reason, not a word
        out=cli('plan-check','--run',self.run,'--video',1,'--keep','the lines already carry the cost before the order',expected=None)
        self.assertFalse([x for x in out['issues'] if 'changed_since_its_lines' in x])
        # status: the stage comes from the recorded gates, and the run's stored stage follows
        core=self.load_core()
        state=json.loads((self.run/'state.json').read_text(encoding='utf-8'))
        state['stage']='planning'; save(self.run/'state.json',state)            # a stale stored stage
        st=cli('status','--run',self.run)
        derived=st['videos']['1']['stage']
        self.assertIn(derived,core.STAGES)
        self.assertGreaterEqual(core.STAGES.index(derived),core.STAGES.index('direction_locked'))
        stored=json.loads((self.run/'state.json').read_text(encoding='utf-8'))['stage']
        self.assertEqual(stored,derived)                                          # corrected forward, from the gates

    def test_reference_evidence_is_measured_honestly(self):
        spec=importlib.util.spec_from_file_location('av_tools_t', ROOT/'scripts/av_tools.py')
        av=importlib.util.module_from_spec(spec); spec.loader.exec_module(av)
        w=lambda t,a,b: {'text':t,'start_s':a,'end_s':b}
        words=[w('one',13.0,13.4),w('two',13.5,14.2),w('three',16.0,16.4),w('four',16.5,16.9)]   # a 1.8 s pause at 15 s
        self.assertEqual(av.span_stats(words,None,0,15)['pauses']+av.span_stats(words,None,15,30)['pauses'],1)
        self.assertEqual(av.span_stats(words,None,0,15)['longest_pause_s'],1.8)
        feats=[{'t':i*0.5} for i in range(400)]
        kinds=['still']+['flash' if i%3==0 else 'still' for i in range(1,400)]
        self.assertGreater(len(av.inspect_candidates(feats,kinds,[])),60)                 # never a silent first 60
        out=cli('inspect-window','--run',self.run,'--ref','V001','--from','0','--to','2','--fps',2,expected=2)
        self.assertIn('samples faster',out['error'])

    def test_an_avoid_phrase_is_found_where_its_words_sit_together_and_says_which_words(self):
        core=self.load_core()
        themes=[{'theme':'V021/S6','label':'restricted_theme','avoid':['human remains','bones on a table']},
                {'theme':'V021/S8','label':'restricted_theme','avoid':['yellow skin']}]
        # the phrase itself, in another order, in the plural, with a few words between: found, with the words around it
        self.assertEqual(core.theme_hits('a tray of human remains under a lamp',themes),[('restricted_theme:V021/S6','human remains')])
        self.assertEqual([p for _,p in core.theme_hits('the table is covered with a bone',themes)],['bones on a table'])
        self.assertEqual([p for _,p in core.theme_hits('bones laid out on a laboratory table',themes)],['bones on a table'])
        self.assertEqual(core.theme_matches('her skin, yellow and waxy',themes)[0][1:],('yellow skin','her skin yellow and waxy'))
        # the same words scattered through a long caption are not the phrase (two real stills were stopped this way)
        far=('No human hands are in the picture. Five small round green berries hang from a thin stalk among dark '
             'leaves in early light, each one smooth and matt, with a yellow centre to every flower behind them, and '
             'the stalk remains perfectly still, the skin of each berry catching the sun.')
        self.assertEqual(core.theme_hits(far,themes),[])
        self.assertEqual(core.prompt_flags(far,themes),[])
        # nor are two words that meet across the end of a sentence (the caption that was stopped)
        self.assertEqual(core.theme_hits('soft foliage with no human figures or hands. The image remains an uninterrupted '
                                         'painted surface.',themes),[])
        self.assertEqual([p for _,p in core.theme_hits('A tray.\nOn it, human remains under a lamp.',themes)],['human remains'])
        # a stop names what it was made on, and for a caption only what the caption adds to its approved prompt
        self.assertEqual(core.stopped_on('a potato with smooth yellow skin on a board',themes,'a potato on a board'),
                         [{'theme':'restricted_theme:V021/S8','phrase':'yellow skin','in':'potato with smooth yellow skin on a board'}])
        self.assertEqual(core.stopped_on('a potato with yellow skin',themes,'a potato with yellow skin on a board'),[])
        rev=core.caption_review_with(themes,'a potato on a board','a potato with smooth yellow skin on a board')
        self.assertTrue(any('rules_out' in x for x in rev['issues']))
        self.assertEqual(rev['stopped_on'][0]['phrase'],'yellow skin')
        self.assertEqual(core.caption_review_with(themes,'berries on a stalk',far)['stopped_on'],[])

    def test_content_flags_cover_indecency_children_and_not_a_winding_road(self):
        core=self.load_core()
        self.assertEqual(core.prompt_flags('a dirt road wound through the green valley at dawn'),[])
        self.assertEqual(core.prompt_flags('a deep wound on the soldier arm'),['injury_gore_distress'])
        self.assertIn('indecency',core.prompt_flags('a naked swimmer at the lake'))
        self.assertIn('minor_in_the_picture',core.prompt_flags('a young boy waving from the ridge'))
        self.assertNotIn('minor_in_the_picture',core.prompt_flags('an empty schoolyard, no children anywhere'))
        self.assertEqual(core.prompt_flag_issues('item_1_prompt',['minor_in_the_picture'],'a long note that tries to answer it'),
                         ['item_1_prompt_shows_a_child:every_person_in_a_picture_is_an_adult_rewrite_it'])
        # treatments and beats that name what a cited reference's content review cut: rewritten, or a recorded context
        self.write_plan(lock=False)
        vd=self.run/'40-plans/video-01'
        d=self.direction_doc()
        d['treatments'][0]['sound']='a burning church bell tolls under the whole film, low and steady for this video'
        save(vd/'direction.json',d)
        cut=[{'theme':'V001/S2','what':'a burning church','kind':'creative','label':'excluded_theme','avoid':['burning church']}]
        with mock.patch.object(core,'excluded_themes',return_value=cut):
            iss=core.direction_facts(self.run,1)['issues']
            self.assertTrue(any(x.startswith('treatment_T1_names_what_a_content_review_rules_out') for x in iss),iss)
            d['content_context']=[{'where':'treatment T1','theme':'excluded_theme:V001/S2',
                                   'context':'the bell is a town bell heard far off, no church and no fire is shown'}]
            save(vd/'direction.json',d)
            self.assertFalse([x for x in core.direction_facts(self.run,1)['issues'] if 'rules_out' in x])


    def test_a_drawing_says_what_the_narration_says_in_the_locked_look(self):
        # An animated count lands on a figure its shot's lines say (or says why not); its words pass the picture rules;
        # its colours are read against the locked palette; a render no longer of its spec is stale.
        vd=self.write_plan()
        self.shots_for_plan()
        cli('style-lock','--run',self.run,'--video',1,'--style-prompt','painterly, soft edges','--departs-when','photorealistic, flat vector','--palette','#2B1D14,#B0302A',
            '--why','a palette for the drawings of this test')
        sc=json.loads((vd/'script.json').read_text(encoding='utf-8'))
        sc['lines'][0]['text']='Twenty-seven agents existed only on paper, and every one of them was believed for years.'
        save(vd/'script.json',sc)
        core=self.load_core()
        dd=self.run/'60-visuals/video-01/drawings'; dd.mkdir(parents=True)
        spec={'canvas':'1920x1080','fps':30,'dur_s':1,'shot':'S1','elements':[
              {'id':'num','type':'counter','at':[0.6,0.6],'from':0,'to':27,'suffix':' AGENTS','size':0.12,'fill':'#B0302A',
               'in':{'start_s':0.0,'dur_s':0.3,'ease':'linear'}},
              {'id':'lab','type':'text','at':[0.3,0.3],'text':'ON PAPER ONLY','size':0.1,'fill':'#2B1D14'}]}
        save(dd/'D01.json',spec)
        iss,warn=core.drawing_facts(self.run,1)
        # nothing is wrong with it; the count from zero is listed once, as a place to look ("0 AGENTS" is on screen first)
        self.assertEqual(iss,[])
        self.assertEqual(len(warn),1,warn)
        self.assertTrue(warn[0].startswith('counters that first show another figure than the one they land on: D01 "0 AGENTS" to "27 AGENTS"'),warn)
        whole={**spec,'elements':[{k:v for k,v in spec['elements'][0].items() if k!='in'},spec['elements'][1]]}
        save(dd/'D01.json',whole)
        self.assertEqual(core.drawing_facts(self.run,1),([],[]))    # the figure shown whole: nothing to look at
        save(dd/'D01.json',spec)
        spec['elements'][0]['to']=30
        save(dd/'D01.json',spec)
        iss,_=core.drawing_facts(self.run,1)
        # the line says 27 (and 'every one of them': 1); the count lands on 30
        self.assertTrue(any(x.startswith('drawing_D01_counts_to_30_but_shot_S1_says:1,27') for x in iss),iss)
        spec['counter_note']='thirty is the total the next shot names, shown early on purpose'
        save(dd/'D01.json',spec)
        self.assertFalse([x for x in core.drawing_facts(self.run,1)[0] if 'counts_to' in x])
        spec['elements'][1]['text']='BLOOD ON THE MAP'
        spec['elements'][1]['fill']='#00FF00'
        save(dd/'D01.json',spec)
        iss,warn=core.drawing_facts(self.run,1)
        self.assertIn('drawing_D01_words_content_flag_unanswered:injury_gore_distress',iss)
        self.assertTrue(any('away from the locked palette' in w and '#00FF00' in w for w in warn),warn)


    def test_parts_follow_the_story(self):
        core=self.load_core()
        lines=[{'id':f'L{i:03}','text':('word '*30).strip()+'.'} for i in range(1,61)]   # 151 characters a line
        beats=[{'id':'B1','line_start':1,'line_end':8},{'id':'B2','line_start':9,'line_end':14},
               {'id':'B3','line_start':15,'line_end':54},{'id':'B4','line_start':55,'line_end':60}]
        lines[33]['pause_after_s']=2.0                     # inside the long beat, the story already breathes after L034
        parts=core.chunks_for_beats(lines,beats,3500,10000)
        ends=[p['line_end'] for p in parts]
        self.assertEqual(parts[0]['beats'],['B1','B2'])                       # short beats together
        self.assertIn(34,ends)                                                 # a long beat split where it breathes
        self.assertTrue(all(e in (8,14,54,60) or 15<=e<54 for e in ends))
        self.assertEqual(ends[-1],60)
        self.assertTrue(all(len(p['text'])<=10000 for p in parts))
        self.assertEqual(sum(p['line_end']-p['line_start']+1 for p in parts),60)  # every line once, none split
        self.assertEqual([p['line_start'] for p in parts][1:],[e+1 for e in ends[:-1]])
        joins_between_beats=[e for e in ends[:-1] if e in (8,14,54)]
        self.assertTrue(joins_between_beats)                                   # joins where the story turns
        fallback=core.chunks_for_beats(lines,[{'id':'B1','line_start':1,'line_end':30}],3500,10000)
        self.assertEqual(fallback[-1]['line_end'],60)                          # a beat map that misses lines: plain packing

    def test_markup_tags_and_pronunciation(self):
        core=self.load_core()
        rows=[{'id':'L001','text':'He waited. <break time="1.5s" />'},
              {'id':'L002','text':'{softly} Nobody moved.'},
              {'id':'L003','text':'(whispers) Nobody moved.'},
              {'id':'L004','text':'They *ran* for it.'},
              {'id':'L005','text':'[note: check this date] It was June.'},
              {'id':'L006','text':'[whispering, shouting] Get down.'},
              {'id':'L007','text':'[calm] [excited] Here it comes.'},
              {'id':'L008','text':'[softly] [slowly] Here it comes.'},
              {'id':'L009','text':'The town of /həˈɡɑːruː/ waited.'},
              {'id':'L010','text':'A plain line (with an aside) and [curious] a tag.'}]
        issues,warnings=core.script_markup(rows)
        for x in ('ssml_markup_not_supported_by_eleven_v4:L001','curly_brace_markup:L002',
                  'stage_direction_in_parentheses:L003:(whispers)','asterisk_markup:L004',
                  'editorial_note_in_spoken_text:L005:[note: check this date]','pronunciation_markup_in_script_text:L009'):
            self.assertIn(x,issues)
        self.assertTrue(any(x.startswith('contradictory_delivery:L006:volume') for x in issues))
        self.assertTrue(any(x.startswith('contradictory_delivery:L007:energy') for x in issues))
        self.assertFalse([x for x in issues if ':L008' in x or ':L010' in x])     # compatible, and a real aside
        self.assertTrue(any(w.startswith('L008') for w in warnings))              # stacked: one bracket is clearer
        # Pronunciation lives in its own file and changes only what is sent.
        self.write_plan()
        vd=self.run/'40-plans/video-01'
        lines=[{'id':'L001','text':'[curious] Near Hagaru, and Yudam-ni.'}]
        save(vd/'pronunciation.json',{'terms':[
            {'term':'Hagaru','say':'/həˈɡɑːruː/','how':'ipa','confidence':'confirmed','source':'an official romanisation table'},
            {'term':'Yudam-ni','say':'Yoo-dahm-nee','how':'respell','confidence':'uncertain'},
            {'term':'Koto-ri','say':'koto','how':'ipa','confidence':'likely'}]})
        pf=core.pronunciation_facts(self.run,1,lines)
        self.assertIn('pronunciation_Koto-ri_ipa_goes_between_slashes',pf['issues'])
        self.assertIn('pronunciation_Koto-ri_needs_its_source',pf['issues'])
        self.assertTrue(any('uncertain' in w and 'Yudam-ni' in w for w in pf['warnings']))
        self.assertTrue(any('Koto-ri' in w and 'not in the script' in w for w in pf['warnings']))
        sent=core.tts_text(lines[0]['text'],pf['terms'])
        self.assertEqual(sent,'[curious] Near "/həˈɡɑːruː/", and Yoo-dahm-nee.')
        # A kept tag says why under "Delivery and tags"; plan-check refuses one that doesn't.
        script=json.loads((vd/'script.json').read_text()); script['lines'][3]['text']='[thoughtful] '+script['lines'][3]['text']
        save(vd/'script.json',script)
        res=cli('plan-check','--run',self.run,'--video',1,expected=2)
        self.assertIn('tag_L004_not_explained_under_delivery_and_tags',res['issues'])
        self.assertTrue(any('pronunciation_Koto-ri' in x for x in res['issues']))

    def test_pace_model_counts_pauses_once(self):
        # Two reference narrators with known speech and pauses: 4 words in 1 s of speech, then 0.6 s of silence.
        for vid in ('V001','V002'):
            m=self.run/'10-media'/vid; m.mkdir(parents=True,exist_ok=True)
            segs,t=[],0.0
            for k in range(120):
                ws=[{'start_s':round(t+0.25*i,3),'end_s':round(t+0.25*i+0.22,3),'text':f' w{k}{i}'} for i in range(4)]
                segs.append({'start_s':round(t,3),'end_s':round(t+1.0,3),'text':' '.join(w['text'] for w in ws),'words':ws})
                t+=1.6
            save(m/'transcript.json',{'status':'transcribed','segments':segs})
            (m/'transcript.txt').write_text('\n'.join(f"[{s['start_s']:.1f}-{s['end_s']:.1f}] {s['text']}" for s in segs),encoding='utf-8')
        self.lock_niche()
        lock=cli('length','--run',self.run,'--video',1,'--mode','standard','--niche','military history',
                 '--story-form','historical narrative','--refs','V001,V002')
        pp=lock['pace_profile']
        self.assertEqual(pp['active_wpm'],240)                         # 4 words a second while speaking
        self.assertAlmostEqual(pp['overall_wpm'],150,delta=1)           # 4 words every 1.6 s, pauses included
        self.assertEqual(lock['target_words_speech_only'],round(600*240/60))
        self.assertAlmostEqual(lock['target_words'],600*pp['overall_wpm']/60,delta=2)   # the budget counts the pauses once
        self.assertLess(lock['target_words'],lock['target_words_speech_only'])

    def test_silence_cannot_pad_a_short_script(self):
        vd=self.write_plan(own_minutes=10)                  # a committed length is what silence could be used to reach
        script=json.loads((vd/'script.json').read_text())
        script['pace_wpm']=200                                          # the same words now forecast far short of 600 s
        save(vd/'script.json',script)
        self.assertIn('script_forecast_misses_locked_length_by_over_8pct',cli('plan-check','--run',self.run,'--video',1,expected=2)['issues'])
        for l in script['lines'][:-1]:
            l.update({'pause_after_s':3.2,'pause_via':'edit'})
        save(vd/'script.json',script)
        res=cli('plan-check','--run',self.run,'--video',1,expected=2)
        for need in ('story_purpose','picture','sound'):                           # every hold says what it is for,
            self.assertIn(f'pause_L001_needs_its_{need}',res['issues'])            # what is seen and what is heard
        for l in script['lines'][:-1]:
            l.update(HELD)
        save(vd/'script.json',script)
        res=cli('plan-check','--run',self.run,'--video',1,expected=2)
        self.assertTrue(any(x.startswith('holds_changed_after_the_script_read') for x in res['issues']))   # the reader never saw them
        self.assertGreater(res['holds']['runtime_carried_by_holds_s'],100)
        self.assertTrue(any(x.startswith('runtime_reached_with_held_silence') for x in res['issues']))
        # The packet puts each silence in front of the reader as a viewer would hear it: the whole of it, and no
        # other film's pause length to measure it against. The cold reader gets the words and the silences only:
        # no picture or sound plan, no house rules, in a folder outside the run.
        packet=cli('review-packet','--run',self.run,'--video',1,'--kind','script')
        text=Path(packet['packet']).read_text(encoding='utf-8')
        self.assertIn('(silence after this line: about 3.8 s in all)',text)
        self.assertNotIn(HELD['pause_picture'],text)
        self.assertNotIn('House rules',text)
        self.assertNotIn(str(self.run),str(packet['packet']))
        # no priming (the user, 2026-11-22): no count or sum of the silences, no baseline gap, no picture assumed
        for primer in ('Silences in this script','own gap between two lines','picture stays','the voice stops'):
            self.assertNotIn(primer,text)
        self.assertNotIn('longest pause',text)
        # A reader who saw every hold does not make silence a way to reach the length: still blocked.
        self.review('script',[{'id':'F1','severity':'minor','lines':['L002'],'problem':'the holds feel long here'}],
                    {'F1':{'action':'kept','kept_because':'subjective','note':'the reader saw every hold and we keep them'}})
        res=cli('plan-check','--run',self.run,'--video',1,expected=2)
        self.assertTrue(any(x.startswith('runtime_reached_with_held_silence') for x in res['issues']),res['issues'])
        self.assertFalse(any(x.startswith('holds_changed') for x in res['issues']))
        # The whole-silence form is no way round it.
        for l in script['lines'][:-1]:
            l.pop('pause_after_s'); l['pause_total_s']=3.8
        save(vd/'script.json',script)
        res=cli('plan-check','--run',self.run,'--video',1,expected=2)
        self.assertTrue(any(x.startswith('runtime_reached_with_held_silence') for x in res['issues']))
        # The words reach the length again: the silences no longer carry it.
        script['pace_wpm']=145
        for l in script['lines'][:-1]:
            l.pop('pause_total_s'); [l.pop(k) for k in HELD]; l.pop('pause_via')
        save(vd/'script.json',script)
        self.assertFalse([x for x in cli('plan-check','--run',self.run,'--video',1,expected=None)['issues']
                          if x.startswith('runtime_reached')])

    def test_hold_changes_after_the_read_add_up(self):
        vd=self.write_plan(review_script=False)
        script=json.loads((vd/'script.json').read_text())
        for k in [1]+list(range(20,35))+[49]:                   # L002 (the opening), L021-L035, L050 (the ending)
            script['lines'][k].update({'pause_after_s':1.2,'pause_via':'edit',**HELD})
        save(vd/'script.json',script)
        self.review_script()
        self.assertTrue(cli('plan-check','--run',self.run,'--video',1)['ready'])
        # A small hold tweak after a read passes with a warning.
        script['lines'][24]['pause_after_s']=3.2                                    # L025: the middle of the film
        save(vd/'script.json',script)
        res=cli('plan-check','--run',self.run,'--video',1)
        self.assertTrue(any('held silences changed after the last read' in w for w in res['warnings']))
        # The same 2 s in the opening (the hook), or a closing hold, is read again whatever its size.
        script['lines'][24]['pause_after_s']=1.2; script['lines'][1]['pause_after_s']=3.2
        save(vd/'script.json',script)
        res=cli('plan-check','--run',self.run,'--video',1,expected=2)
        self.assertTrue(any(x.startswith('holds_changed_in_a_key_moment') and 'L002' in x and 'the opening' in x
                            for x in res['issues']))
        script['lines'][1]['pause_after_s']=1.2; script['lines'][49]['pause_after_s']=4.0
        save(vd/'script.json',script)
        res=cli('plan-check','--run',self.run,'--video',1,expected=2)
        self.assertTrue(any('L050' in x and 'the ending' in x for x in res['issues']))
        # A beat the map marks as a key moment (a reveal) counts like the hook and the ending.
        script['lines'][49]['pause_after_s']=1.2; script['lines'][24]['pause_after_s']=3.2
        save(vd/'script.json',script)
        bm=json.loads((vd/'beat-map.json').read_text()); bm['beats'][2]['key_moment']='the reveal'
        save(vd/'beat-map.json',bm)
        res=cli('plan-check','--run',self.run,'--video',1,expected=2)
        self.assertTrue(any('L025' in x and 'the reveal' in x for x in res['issues']))
        bm['beats'][2].pop('key_moment'); save(vd/'beat-map.json',bm)
        # Small edits add up from the last read: fifteen 0.4 s nudges (none half a second) are 6 s of silence moved.
        script['lines'][24]['pause_after_s']=1.2
        for l in script['lines'][20:35]:
            l['pause_after_s']=1.6
        save(vd/'script.json',script)
        res=cli('plan-check','--run',self.run,'--video',1,expected=2)
        self.assertTrue(any(x.startswith('holds_changed_after_the_script_read:6s') for x in res['issues']))

    def test_every_line_heard_and_no_tag_read_aloud(self):
        core=self.load_core()
        vd=self.write_plan()
        lines=[{'id':'L001','text':'Twelve divisions came south that night.'},
               {'id':'L002','text':'[softly] Nobody in the valley knew yet.'},
               {'id':'L003','text':'The column is coming.'},
               {'id':'L004','text':'Two hundred and forty men held the hill.'},
               {'id':'L005','text':'By morning the road was quiet again.'}]
        save(vd/'script.json',{'language':'en','pace_wpm':145,'lines':lines})
        d=self.run/'50-audio/video-01'; (d/'whisper').mkdir(parents=True)
        heard=[['12','divisions','came','south','that','night.'],['Softly,','nobody','in','the','valley','knew','yet.'],
               [],['240','men','held','the','hill.'],['By','morning','the','road','was','quiet','again.']]
        t,segs=0.3,[]
        for ws_ in heard:          # what the long Whisper pass heard: digits, a tag read aloud, one line missing
            s0,ws=t,[]
            for w in ws_:
                ws.append({'start_s':round(t,3),'end_s':round(t+0.22,3),'text':' '+w}); t+=0.27
            if ws:
                segs.append({'start_s':round(s0,3),'end_s':round(t-0.05,3),'text':' '.join(ws_),'words':ws})
            t+=0.4 if ws_ else 1.2
        part=d/'part-001.mp3'
        subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-y','-f','lavfi','-i','sine=frequency=150:sample_rate=16000',
                        '-t',f'{t+0.3:.2f}','-c:a','libmp3lame','-b:a','32k',str(part)],check=True)
        save(d/'whisper/part-001.json',{'status':'transcribed','model':'medium','segments':segs})
        (d/'whisper/part-001.txt').write_text('\n'.join(f"[{s['start_s']:.1f}-{s['end_s']:.1f}] {s['text']}" for s in segs),encoding='utf-8')
        text='\n'.join(r['text'] for r in lines)
        save(d/'manifest.json',{'model_id':'eleven_v4','voice_id':'TESTID','language':'en','status':'complete','finished_parts':[1],
                                'chunks':[{'id':1,'line_start':1,'line_end':5,'file':'part-001.mp3','characters':len(text),
                                           'text_sha256':hashlib.sha256(text.encode('utf-8')).hexdigest()}]})
        subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-y','-i',str(part),str(d/'narration.wav')],check=True)
        found={'L003':False}
        def fake_transcribe(path,outpath,*a):          # the re-hearing of one short window
            lid=Path(outpath).stem.split('-')[-1]
            ws=[{'start_s':0.3+0.27*i,'end_s':0.52+0.27*i,'text':' '+w} for i,w in enumerate(
                'the column is coming'.split())] if found.get(lid) else []
            save(Path(outpath),{'status':'transcribed','model':'medium','segments':[{'start_s':0.3,'end_s':1.4,'text':'x','words':ws}] if ws else []})
            Path(outpath).with_suffix('.txt').write_text('',encoding='utf-8')
            return 1
        def measure(*extra):
            with mock.patch.object(core,'transcribe',side_effect=fake_transcribe):
                return self.core_call(core,'narration-measure','--run',self.run,'--video',1,'--no-delivery',*extra)
        code,out=measure()
        self.assertEqual(code,2)
        self.assertEqual(out['unheard_lines'],['L003'])                                  # digits and words: the same numbers
        self.assertEqual([t['line'] for t in out['tags_read_aloud']],['L002'])          # 'softly' said, not performed
        self.assertTrue(any(r['line']=='L003' and not r['found'] for r in out['rechecked_lines']))
        issues=cli('audio-check','--run',self.run,'--video',1,expected=2)['issues']
        self.assertIn('narration_line_not_heard:L003',issues)
        self.assertIn('narration_tag_read_aloud:L002:[softly]',issues)
        found['L003']=True                                                                # heard on its own window
        (d/'whisper/recheck-L003.json').unlink()          # (the fake transcript changes; real audio would not)
        code,out=measure()
        self.assertEqual(out['unheard_lines'],[])
        code,out=measure('--confirm','L002','--reason','fine')
        self.assertEqual(code,2)                                                          # a confirmation says who listened
        code,out=measure('--confirm','L002','--reason','the user listened at 00:02 and heard the tag performed')
        self.assertEqual((code,out['tags_read_aloud']),(0,[]))

    def test_words_stacked_at_one_instant_are_not_heard(self):
        # Whisper sometimes stacks a line's words at one instant somewhere else (no length each): that is no time, so
        # the line is listened to again on a window between real times, and found there (2026-11-23, part 4, L065/L066).
        core=self.load_core()
        vd=self.write_plan()
        lines=[{'id':'L001','text':'Twelve divisions came south that night.'},
               {'id':'L002','text':'What would a careful spy do then?'},
               {'id':'L003','text':'By morning the road was quiet again.'}]
        save(vd/'script.json',{'language':'en','pace_wpm':145,'lines':lines})
        d=self.run/'50-audio/video-01'; (d/'whisper').mkdir(parents=True)
        def run_of(words, t0, step=0.27, length=0.22):
            return [{'start_s':round(t0+step*i,3),'end_s':round(t0+step*i+length,3),'text':' '+w} for i,w in enumerate(words)]
        a=run_of('12 divisions came south that night.'.split(),0.3)
        b=[{'start_s':5.0,'end_s':5.0,'text':' '+w} for w in 'What would a careful'.split()]   # stacked, 3 s late
        c=run_of('By morning the road was quiet again.'.split(),5.1)
        segs=[{'start_s':x[0]['start_s'],'end_s':x[-1]['end_s'],'text':' '.join(w['text'] for w in x),'words':x} for x in (a,b,c)]
        part=d/'part-001.mp3'
        subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-y','-f','lavfi','-i','sine=frequency=150:sample_rate=16000',
                        '-t','7.5','-c:a','libmp3lame','-b:a','32k',str(part)],check=True)
        save(d/'whisper/part-001.json',{'status':'transcribed','model':'medium','segments':segs})
        (d/'whisper/part-001.txt').write_text(chr(10).join(f"[{s['start_s']:.1f}-{s['end_s']:.1f}] {s['text']}" for s in segs),encoding='utf-8')
        text=chr(10).join(r['text'] for r in lines)
        save(d/'manifest.json',{'model_id':'eleven_v4','voice_id':'TESTID','language':'en','status':'complete','finished_parts':[1],
                                'chunks':[{'id':1,'line_start':1,'line_end':3,'file':'part-001.mp3','characters':len(text),
                                           'text_sha256':hashlib.sha256(text.encode('utf-8')).hexdigest()}]})
        subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-y','-i',str(part),str(d/'narration.wav')],check=True)
        windows=[]
        def fake_transcribe(path,outpath,*a):           # the second listen hears the line where it really is
            windows.append(Path(outpath).stem)
            ws=[{'start_s':0.4+0.27*i,'end_s':0.62+0.27*i,'text':' '+w} for i,w in enumerate('What would a careful spy do then'.split())]
            save(Path(outpath),{'status':'transcribed','model':'medium','segments':[{'start_s':0.4,'end_s':2.3,'text':'x','words':ws}]})
            Path(outpath).with_suffix('.txt').write_text('',encoding='utf-8')
            return 1
        with mock.patch.object(core,'transcribe',side_effect=fake_transcribe):
            code,out=self.core_call(core,'narration-measure','--run',self.run,'--video',1,'--no-delivery')
        self.assertIn('recheck-L002',windows)                                   # stacked words were not taken as heard
        rec=next(r for r in out['rechecked_lines'] if r['line']=='L002')
        self.assertTrue(rec['found'])
        self.assertLess(rec['window_s'][0],2.2)                                 # from the end of L001's real words
        self.assertEqual(out['unheard_lines'],[])

    def test_capcut_narration_track_must_be_whole(self):
        core=self.load_core()
        f=self.home/'narration-edit.wav'
        subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-y','-f','lavfi','-i','sine=frequency=200:sample_rate=16000',
                        '-t','10','-c:a','pcm_s16le',str(f)],check=True)
        expect={'file':str(f),'sha256':core.file_sha256(f),'duration_s':10.0}
        ok=[{'kind':'narration','file':str(f).replace('\\','/'),'start_s':0,'end_s':10,'source_start_s':0,'source_end_s':10,'speed':1}]
        self.assertEqual(core.narration_track_issues(self.run,ok,expect),[])
        fast=[dict(ok[0],end_s=9.709,speed=1.03)]
        self.assertTrue(any('speed_1.03_not_1' in x for x in core.narration_track_issues(self.run,fast,expect)))
        trimmed=[dict(ok[0],end_s=8,source_end_s=8)]
        self.assertIn('narration_trimmed_2.0s_missing_at_the_end',core.narration_track_issues(self.run,trimmed,expect))
        cut=[dict(ok[0],end_s=4,source_end_s=4),dict(ok[0],start_s=4,end_s=9,source_start_s=5,source_end_s=10)]
        self.assertTrue(any(x.startswith('narration_cut_1.0s_missing') for x in core.narration_track_issues(self.run,cut,expect)))
        self.assertIn('narration_track_missing',core.narration_track_issues(self.run,[],expect))
        self.assertIn('narration_track_1_speed_not_recorded',core.narration_track_issues(self.run,[{k:v for k,v in ok[0].items() if k!='speed'}],expect))
        # Read straight from a CapCut project: its own audio segment, its own speed.
        draft=self.home/'draft'; draft.mkdir()
        content={'tracks':[{'type':'audio','id':'t1','segments':[{'material_id':'m1','extra_material_refs':['s1'],
                  'source_timerange':{'start':0,'duration':10000000},'target_timerange':{'start':0,'duration':10000000},'speed':1}]}],
                 'materials':{'audios':[{'id':'m1','path':str(f).replace('\\','/')}],'speeds':[{'id':'s1','speed':1,'mode':0}]}}
        save(draft/'draft_content.json',content)
        segs=core.capcut_audio_segments(draft)
        self.assertEqual(core.narration_track_issues(self.run,segs,expect),[])
        content['tracks'][0]['segments'][0].update({'speed':1.05,'target_timerange':{'start':0,'duration':9523810}})
        save(draft/'draft_content.json',content)
        self.assertTrue(any('speed_1.05' in x for x in core.narration_track_issues(self.run,core.capcut_audio_segments(draft),expect)))
        # Untouched (the owner, 2026-12-02: "do not edit anything about it, nor the volume ... not anything at all"):
        # at volume 1, with nothing CapCut can do to its sound. A loudness setting CapCut keeps switched off is nothing.
        self.assertIn('narration_track_1_volume_0.8_not_1_the_narration_is_never_turned',
                      core.narration_track_issues(self.run,[dict(ok[0],volume=0.8)],expect))
        self.assertEqual(core.narration_track_issues(self.run,[dict(ok[0],volume=1.0,processing=[])],expect),[])
        content['tracks'][0]['segments'][0].update({'speed':1,'target_timerange':{'start':0,'duration':10000000},
                                                    'extra_material_refs':['s1','n1','f1']})
        content['materials'].update({'loudnesses':[{'id':'n1','enable':False,'target_loudness':0.0}],
                                     'audio_fades':[{'id':'f1','fade_in_duration':0,'fade_out_duration':0}]})
        save(draft/'draft_content.json',content)
        self.assertEqual(core.narration_track_issues(self.run,core.capcut_audio_segments(draft),expect),[])
        content['materials']['loudnesses'][0]['enable']=True
        content['materials']['audio_fades'][0]['fade_in_duration']=500000
        save(draft/'draft_content.json',content)
        self.assertIn('narration_track_1_sound_changed_in_capcut:audio_fades,loudnesses',
                      core.narration_track_issues(self.run,core.capcut_audio_segments(draft),expect))
        content['materials']['loudnesses'][0]['enable']=False
        content['materials']['audio_fades'][0]['fade_in_duration']=0
        content['tracks'][0]['segments'][0]['common_keyframes']=[{'property_type':'KFTypeVolume','keyframe_list':[{}]}]
        save(draft/'draft_content.json',content)
        self.assertIn('narration_track_1_sound_changed_in_capcut:keyframes',
                      core.narration_track_issues(self.run,core.capcut_audio_segments(draft),expect))
        raw=f.read_bytes(); f.write_bytes(raw[:150000]+b'\0'*2000+raw[152000:])   # the approved file changed after the retime
        self.assertIn('narration_file_changed_since_retime_shots',core.narration_track_issues(self.run,ok,expect))

    def test_export_must_carry_the_approved_narration(self):
        core=self.load_core()
        av=core._av()
        import numpy as np, soundfile as sf
        rng=np.random.default_rng(7); sr=16000; y=[]
        while len(y)<sr*48:              # speech-like: bursts of sound and short silences
            n=int(sr*rng.uniform(0.08,0.3)); g=int(sr*rng.uniform(0.04,0.45))
            y+=list(rng.normal(0,0.2,n)*np.hanning(n))+[0.0]*g
        nar=np.array(y[:sr*48],dtype='float32')
        bed=0.02*np.sin(2*np.pi*110*np.arange(len(nar))/sr).astype('float32')
        def wav(name,sig):
            p=self.home/name; sf.write(str(p),sig,sr); return p
        n_p=wav('narr.wav',nar)
        same=av.narration_in_mix(wav('mix.wav',nar+bed),n_p,windows=8,win_s=6,search_s=1.5)
        self.assertEqual(same['weak_windows'],[]); self.assertLess(abs(same['median_lag_s']),0.05)
        self.assertLess(same['lag_spread_s'],0.1); self.assertLess(same['bed_level_rel_speech_db'],-8)
        fast=np.interp(np.arange(0,len(nar),1.04),np.arange(len(nar)),nar).astype('float32')   # sped up 4%
        sped=av.narration_in_mix(wav('fast.wav',fast[:len(fast)]+bed[:len(fast)]),n_p,windows=8,win_s=6,search_s=1.5)
        self.assertTrue(sped['weak_windows'] or sped['lag_spread_s']>0.25)
        cut=np.concatenate([nar[:sr*20],nar[sr*24:]])                                          # four seconds missing
        gone=av.narration_in_mix(wav('cut.wav',cut+bed[:len(cut)]),n_p,windows=8,win_s=6,search_s=1.5)
        self.assertTrue(gone['weak_windows'] or gone['lag_spread_s']>0.25)
        # export-check: the export's own sound against the edit plan's narration.
        self.write_plan()
        save(self.run/'70-edit/video-01/edit-plan.json',{'narration_for_edit':{'file':str(n_p),'sha256':core.file_sha256(n_p),
                                                                              'duration_s':48.0}})
        def export(name,audio):
            p=self.home/name
            subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-y','-f','lavfi','-i','color=c=black:s=320x180:r=10',
                            '-i',str(audio),'-shortest','-pix_fmt','yuv420p','-c:a','aac','-b:a','160k',str(p)],check=True)
            return p
        good=core.export_facts(self.run,1,export('good.mp4',self.home/'mix.wav'))
        self.assertFalse([x for x in good['issues'] if x.startswith('export_narration')],good.get('narration_in_export'))
        bad=core.export_facts(self.run,1,export('bad.mp4',self.home/'cut.wav'))
        self.assertTrue([x for x in bad['issues'] if x.startswith('export_narration')],bad.get('narration_in_export'))

    def test_cost_preflight_and_voice_design_check(self):
        core=self.load_core()
        self.write_plan()
        class Reply(io.BytesIO):
            def __enter__(self): return self
            def __exit__(self,*a): return False
        calls=[]
        def fake(available,per_char):
            def f(req,timeout=None):
                calls.append(req.full_url)
                if req.full_url.endswith('/v1/user/subscription'):
                    return Reply(json.dumps({'character_limit':available,'character_count':0}).encode())
                if req.full_url.endswith('/v1/models'):
                    return Reply(json.dumps([{'model_id':'eleven_v4','model_rates':{'character_cost_multiplier':per_char}},
                                             {'model_id':'eleven_v4_turbo','model_rates':{'character_cost_multiplier':0.5}}]).encode())
                raise AssertionError('a billed request was attempted: '+req.full_url)
            return f
        env={'ELEVENLABS_API_KEY':'test-not-a-real-key','ELEVEN_API_KEY':''}
        with mock.patch.dict(os.environ,env), mock.patch.object(core.urllib.request,'urlopen',side_effect=fake(4000,1.0)), \
                mock.patch('sys.stdout',new_callable=io.StringIO):
            with self.assertRaises(SystemExit):        # 4,000 characters at 1 credit, x1.15: more than 4,000 left
                core.credit_preflight(self.run,'k','eleven_v4',4000,1.15)
            ok=core.credit_preflight(self.run,'k','eleven_v4_turbo',4000,1.15)          # half price: fits
        self.assertEqual((ok['credits_per_character'],ok['expected_credits'],ok['required_available']),(0.5,2000,2300))
        self.assertFalse([c for c in calls if 'text-to-speech' in c])
        rates=json.loads((self.run/'logs/elevenlabs-models.json').read_text())
        self.assertIn('eleven_v4',rates['models'])
        # What the account was really billed, from the ledger: the measured ratio beside ElevenLabs' own figure.
        for d_,c in ((400,1000),(410,1000)):
            core.ledger_add(self.run,{'kind':'tts','model_id':'eleven_v4','ok':True,'delta':d_,'characters':c})
        self.assertEqual(core.measured_cost_ratio(self.run,'eleven_v4'),(0.405,2))
        # Voice Design is billed: without --execute it is only priced; with it, a short balance stops it before any call.
        calls.clear()
        args=argparse.Namespace(run=str(self.run),video=1,count=3,search='',design=3,design_description='a calm older narrator, warm and dry',
                                design_text='x'*400,execute=False,credit_safety_factor=1.15,keep_credits=0,
                                whisper_model='medium',device='cpu',compute_type='int8')
        with mock.patch.dict(os.environ,env), mock.patch.object(core.urllib.request,'urlopen',side_effect=fake(4000,1.0)), \
                mock.patch('sys.stdout',new_callable=io.StringIO) as out:
            core.cmd_voice_candidates(args)
        priced=json.loads(out.getvalue())
        self.assertEqual((priced['mode'],priced['voice_design']['expected_credits'],priced['voice_design']['reserve_credits']),
                         ('dry_run_no_charges',400,1200))
        self.assertEqual(calls,[])
        args.execute=True
        with mock.patch.dict(os.environ,env), mock.patch.object(core.urllib.request,'urlopen',side_effect=fake(1000,1.0)), \
                mock.patch('sys.stdout',new_callable=io.StringIO) as out:
            with self.assertRaises(SystemExit):
                core.cmd_voice_candidates(args)
        self.assertIn('nothing was sent',json.loads(out.getvalue())['error'])
        self.assertFalse([c for c in calls if 'text-to-voice' in c])

    def test_narration_trial_plan_changes_one_thing_at_a_time(self):
        core=self.load_core()
        vd=self.write_plan()
        cli('voice-pick','--run',self.run,'--video',1,'--voice-id','VOICEA','--settings','{"stability":1.0,"similarity_boost":0.7}',
            '--reason','the measured, even narrator the treatment describes')
        plan={'id':'trial-01','passages':[{'id':'P1','moment':'opening','lines':'L001-L003'},
                                         {'id':'P2','moment':'turning point','lines':'L041-L042'}],
              'variants':[{'id':'A'},{'id':'B','stability':0.5},{'id':'C','stability':0.5,'tags':'none'}],
              'runs':[['P1','A'],['P1','B'],['P1','C'],['P2','A']],
              'questions':[{'id':'Q1','asks':'does lower stability widen the delivery here','compare':[['P1','A'],['P1','C']]}]}
        pf=self.home/'trial.json'; save(pf,plan)
        bad=cli('narration-trial','--run',self.run,'--video',1,'--plan',pf,expected=2)['details']
        self.assertIn('question_Q1_changes_2_things_at_once:stability,tags',bad)
        self.assertIn('run_P2_A_answers_no_question',bad)
        self.assertTrue(any(x.startswith('trial_needs_its_budget') for x in bad))          # the user's cap, named
        self.assertIn('passage_P1_says_its_intended_delivery',bad)
        plan['budget']={'id':'calibration-test','max_credits':5000}
        for p_ in plan['passages']:
            p_['intended_delivery']='curious and close, like telling a friend'
        plan['questions']=[{'id':'Q1','asks':'does lower stability widen the delivery here','compare':[['P1','A'],['P1','B']]},
                           {'id':'Q2','asks':'do the tags help or does the writing carry it','compare':[['P1','B'],['P1','C']]},
                           {'id':'Q3','asks':'does the voice stay the same narrator at the turn','compare':[['P1','A'],['P2','A']]}]
        save(pf,plan)
        dry=cli('narration-trial','--run',self.run,'--video',1,'--plan',pf)
        self.assertEqual((dry['mode'],dry['runs'],[q['varies'] for q in dry['questions']]),
                         ('dry_run_no_charges',4,[['stability'],['tags'],['passage']]))
        self.assertFalse((self.run/'60-voice/video-01/trials').exists())        # nothing recorded without --execute
        class Reply(io.BytesIO):
            def __enter__(self): return self
            def __exit__(self,*a): return False
        mp3=self.fake_mp3().read_bytes(); used={'n':0}
        def fake(req,timeout=None):
            if req.full_url.endswith('/v1/user/subscription'):
                return Reply(json.dumps({'character_limit':20000,'character_count':used['n']}).encode())
            if req.full_url.endswith('/v1/models'):
                return Reply(json.dumps([{'model_id':'eleven_v4','model_rates':{'character_cost_multiplier':1.0}}]).encode())
            used['n']+=len(json.loads(req.data.decode())['text'])
            return Reply(mp3)
        def fake_transcribe(path,outpath,*a):
            save(Path(outpath),{'status':'transcribed','model':'medium','segments':[]})
            Path(outpath).with_suffix('.txt').write_text('',encoding='utf-8')
            return 0
        with mock.patch.object(core,'transcribe',side_effect=fake_transcribe):
            code,out=self.core_call(core,'narration-trial','--run',self.run,'--video',1,'--plan',pf,'--execute',fake=fake)
        self.assertEqual(code,0,out)
        tdir=self.run/'60-voice/video-01/trials/trial-01'
        self.assertEqual(sorted(p.name for p in tdir.glob('*.mp3')),['P1-A.mp3','P1-B.mp3','P1-C.mp3','P2-A.mp3'])
        self.assertIn('Only stability changes',(tdir/'answer-key.md').read_text(encoding='utf-8'))
        rep=json.loads((tdir/'report.json').read_text())
        self.assertEqual(rep['runs']['P1|C']['variant']['tags'],'none')
        rows=[json.loads(x) for x in (self.run/'logs/elevenlabs-ledger.jsonl').read_text().splitlines()]
        self.assertEqual(sum(1 for x in rows if x['kind']=='trial' and x['phase']=='done'),4)
        self.assertEqual(sum(1 for x in rows if x['kind']=='trial' and x['phase']=='pending'),4)   # on record before sending
        # The blind set: neutral labels, a guide that names no setting, the key one folder up.
        guide=(tdir/'listening/listening-guide.md').read_text(encoding='utf-8')
        self.assertEqual(sorted(p.name for p in (tdir/'listening').glob('*.mp3')),
                         ['Q1-A.mp3','Q1-B.mp3','Q2-A.mp3','Q2-B.mp3','Q3-A.mp3','Q3-B.mp3'])
        for leak in ('stability','P1-A','P1-B','tags','0.5'):
            self.assertNotIn(leak,guide)
        # ... and the same set as one page to hand over: a player for every take, no take and no setting named
        self.assertEqual(out['listening_page'],{'made':True,'file':str(tdir/'listening'/'listening.html')})
        page=(tdir/'listening/listening.html').read_text(encoding='utf-8')
        self.assertEqual(page.count('<audio controls'),6)
        for leak in ('stability','P1-A','P1-B','P1-C','P2-A'):
            self.assertNotIn(leak,page)
        key=json.loads((tdir/'answer-key.json').read_text())
        self.assertEqual({k['run'] for k in key['labels'] if k['question']=='Q1'},{'P1-A','P1-B'})
        self.assertTrue(key['same_recording'])                       # P1-A and P1-B are each used by two questions

    def test_trial_budget_holds_across_crashes_and_resumes(self):
        core=self.load_core()
        self.write_plan()
        cli('voice-pick','--run',self.run,'--video',1,'--voice-id','VOICEA','--settings','{"stability":1.0,"similarity_boost":0.7}',
            '--reason','the measured, even narrator the treatment describes')
        n=len('\n'.join(json.loads((self.run/'40-plans/video-01/script.json').read_text())['lines'][i]['text'] for i in (0,1)))
        plan={'id':'trial-02','budget':{'id':'cal-test','max_credits':3*n+1000},
              'passages':[{'id':'P1','moment':'opening','lines':'L001-L002','intended_delivery':'curious, close, unhurried'},
                          {'id':'P2','moment':'explaining','lines':'L021-L022','intended_delivery':'plain and clear, never read'}],
              'variants':[{'id':'A'},{'id':'B','stability':0.5},{'id':'C','context':'neighbours'}],
              'runs':[['P1','A'],['P1','B'],['P2','A'],['P2','C']],
              'questions':[{'id':'Q1','asks':'does lower stability widen the delivery here','compare':[['P1','A'],['P1','B']]},
                           {'id':'Q2','asks':'does the neighbouring context change how the part begins','compare':[['P2','A'],['P2','C']]}]}
        pf=self.home/'trial-02.json'; save(pf,plan)
        dry=cli('narration-trial','--run',self.run,'--video',1,'--plan',pf)
        self.assertGreater(dry['context_characters_to_record'],500)                   # the context fields are priced too
        class Reply(io.BytesIO):
            def __enter__(self): return self
            def __exit__(self,*a): return False
        mp3=self.fake_mp3().read_bytes()
        st={'used':0,'posts':[],'history':[],'history_audio':0,'crash_next':False}
        def fake(req,timeout=None):
            url=req.full_url
            if url.endswith('/v1/user/subscription'):
                return Reply(json.dumps({'character_limit':20000,'character_count':st['used']}).encode())
            if url.endswith('/v1/models'):
                return Reply(json.dumps([{'model_id':'eleven_v4','model_rates':{'character_cost_multiplier':1.0}}]).encode())
            if '/v1/history' in url:
                if url.endswith('/audio'):
                    st['history_audio']+=1; return Reply(mp3)
                return Reply(json.dumps({'history':st['history']}).encode())
            body=json.loads(req.data.decode()); st['posts'].append(body); st['used']+=len(body['text'])
            if st['crash_next']:                                       # the power goes while the request is out
                st['crash_next']=False
                st['history'].append({'history_item_id':'H1','text':body['text'],'model_id':body['model_id'],
                                      'date_unix':int(time.time()),'character_count_change_from':0,
                                      'character_count_change_to':len(body['text'])})
                raise KeyboardInterrupt
            r=Reply(mp3); r.headers={'character-cost':str(len(body['text'])),'request-id':f'req{len(st["posts"])}'}
            return r
        words=[{'start_s':round(0.1+0.3*i,2),'end_s':round(0.35+0.3*i,2),'text':' w'} for i in range(6)]
        def good_transcribe(path,outpath,*a):
            save(Path(outpath),{'status':'transcribed','model':'medium','segments':[{'start_s':0.1,'end_s':1.9,'text':'w','words':words}]})
            Path(outpath).with_suffix('.txt').write_text('[0.1-1.9] w w w w w w',encoding='utf-8')
            return 1
        ex=['narration-trial','--run',self.run,'--video',1,'--plan',pf,'--execute']
        tdir=self.run/'60-voice/video-01/trials/trial-02'
        # 1. The take arrives and is saved, then the session dies before it is measured.
        with mock.patch.object(core,'transcribe',side_effect=RuntimeError('the session stopped here')):
            code,out=self.core_call(core,*ex,fake=fake)
        self.assertEqual(code,2,out)
        rep=json.loads((tdir/'report.json').read_text())
        self.assertEqual((rep['runs']['P1|A']['measured'],len(st['posts'])),(False,1))
        self.assertEqual(rep['runs']['P1|A']['cost']['character_cost_header'],n)
        # 2. Next session: P1-A is measured without being sent again; then the power goes during P1-B's request,
        #    leaving its pending ledger row and a lock held by a process that no longer exists.
        st['crash_next']=True
        with mock.patch.object(core,'transcribe',side_effect=good_transcribe):
            with self.assertRaises(KeyboardInterrupt):
                self.core_call(core,*ex,fake=fake)
        self.assertEqual(len(st['posts']),2)
        save(tdir/'trial.lock',{'pid':999999,'at':'2026-11-20T00:00:00+00:00'})
        spent,open_=core.budget_spent(self.run,'cal-test')
        self.assertEqual((spent,len(open_)),(2*n,1))                   # the cut-off request counts at its largest charge
        # 3. Resume: P1-B comes from the account history (free, not paid twice), P2-A is recorded, and P2-C (with its
        #    context, at most n+context credits) would pass the cap: it is not sent.
        with mock.patch.object(core,'transcribe',side_effect=good_transcribe):
            code,out=self.core_call(core,*ex,fake=fake)
        self.assertEqual(code,2,out)
        self.assertEqual((out['stopped']['run'],out['stopped']['why']),('P2-C','budget'))
        self.assertEqual((len(st['posts']),st['history_audio']),(3,1))
        rep=json.loads((tdir/'report.json').read_text())
        self.assertTrue(rep['runs']['P1|B']['cost']['recovered_from_history'])
        self.assertTrue(all(rep['runs'][k]['measured'] for k in ('P1|A','P1|B','P2|A')))
        self.assertNotIn('P2|C',rep['runs'])
        self.assertEqual(core.budget_spent(self.run,'cal-test')[0],3*n)
        self.assertEqual(sorted(p.name for p in (tdir/'listening').glob('*.mp3')),['Q1-A.mp3','Q1-B.mp3'])   # Q2 waits
        # 4. Another plan can't raise the cap of a budget already in use.
        plan2={**plan,'id':'trial-03','budget':{'id':'cal-test','max_credits':9000}}; pf2=self.home/'trial-03.json'; save(pf2,plan2)
        self.assertTrue(any('is_registered_with' in x for x in
                            cli('narration-trial','--run',self.run,'--video',1,'--plan',pf2,expected=2)['details']))
        # 5. Nothing recorded drifts: changing a recorded take's request is refused (a new plan id instead).
        plan['variants'][1]['stability']=0.4; save(pf,plan)
        self.assertIn('P1-B',cli('narration-trial','--run',self.run,'--video',1,'--plan',pf,expected=2)['details'])

    def test_trial_repeats_and_a_join_between_parts(self):
        core=self.load_core()
        self.write_plan()
        cli('voice-pick','--run',self.run,'--video',1,'--voice-id','VOICEA','--settings','{"stability":1.0,"similarity_boost":0.7}',
            '--reason','the measured, even narrator the treatment describes')
        plan={'id':'trial-04','budget':{'id':'cal-test-2','max_credits':5000},
              'passages':[{'id':'J1','moment':'end of a part','lines':'L009-L010','intended_delivery':'a beat closing quietly'},
                          {'id':'J2','moment':'start of the next','lines':'L011-L012','intended_delivery':'a new beat, fresh energy'}],
              'variants':[{'id':'A'},{'id':'A2'},{'id':'C','context':'neighbours'}],
              'runs':[['J1','A'],['J2','A'],['J1','C'],['J2','C'],['J1','A2']],
              'questions':[{'id':'Q1','asks':'how much do two identical requests differ at the end of a part',
                            'compare':[['J1','A'],['J1','A2']],'repeat':True},
                           {'id':'Q9','asks':'a repeat that is not one is refused before anything is priced',
                            'compare':[['J1','A'],['J1','C']],'repeat':True}],
              'joins':[{'id':'Q2','parts':['J1','J2'],'compare':['A','C'],
                        'asks':'does the context make the join between two parts sound like one telling'}]}
        pf=self.home/'trial-04.json'; save(pf,plan)
        bad=cli('narration-trial','--run',self.run,'--video',1,'--plan',pf,expected=2)['details']
        self.assertIn('question_Q9_is_a_repeat_but_changes:context',bad)
        plan['questions'].pop(); save(pf,plan)
        dry=cli('narration-trial','--run',self.run,'--video',1,'--plan',pf)
        self.assertEqual((dry['questions'][0]['varies'],dry['joins'][0]['varies']),(['nothing: the same request twice'],['context']))
        class Reply(io.BytesIO):
            def __enter__(self): return self
            def __exit__(self,*a): return False
        mp3=self.fake_mp3().read_bytes(); used={'n':0}
        def fake(req,timeout=None):
            if req.full_url.endswith('/v1/user/subscription'):
                return Reply(json.dumps({'character_limit':20000,'character_count':used['n']}).encode())
            if req.full_url.endswith('/v1/models'):
                return Reply(json.dumps([{'model_id':'eleven_v4','model_rates':{'character_cost_multiplier':1.0}}]).encode())
            n=len(json.loads(req.data.decode())['text']); used['n']+=n
            r=Reply(mp3); r.headers={'character-cost':str(round(n*0.4))}; return r
        words=[{'start_s':round(0.1+0.3*i,2),'end_s':round(0.35+0.3*i,2),'text':' w'} for i in range(6)]
        def good_transcribe(path,outpath,*a):
            save(Path(outpath),{'status':'transcribed','model':'medium','segments':[{'start_s':0.1,'end_s':1.9,'text':'w','words':words}]})
            Path(outpath).with_suffix('.txt').write_text('[0.1-1.9] w w w w w w',encoding='utf-8')
            return 1
        with mock.patch.object(core,'transcribe',side_effect=good_transcribe):
            code,out=self.core_call(core,'narration-trial','--run',self.run,'--video',1,'--plan',pf,'--execute',fake=fake)
        self.assertEqual(code,0,out)
        tdir=self.run/'60-voice/video-01/trials/trial-04'
        self.assertEqual(sorted(p.name for p in (tdir/'listening').glob('*.mp3')),['Q1-A.mp3','Q1-B.mp3','Q2-A.mp3','Q2-B.mp3'])
        joined=core.probe(tdir/'listening/Q2-A.mp3')['duration_s']
        self.assertGreater(joined,2*core.probe(tdir/'J1-A.mp3')['duration_s'])            # both parts and the pause between
        key=json.loads((tdir/'answer-key.json').read_text())
        self.assertEqual(sorted(r['variant'] for r in key['joins']),['A','C'])
        self.assertIn('Nothing changes: the same request sent twice',(tdir/'answer-key.md').read_text(encoding='utf-8'))
        # The cost header is the credits (the balance falls by it, later): 40 % here, and the budget counts exactly that.
        rep=json.loads((tdir/'report.json').read_text())
        self.assertEqual(out['credits_billed_this_trial'],sum(round(len(x['sent']['text'])*0.4) for x in rep['runs'].values()))
        self.assertEqual(out['budget_status']['spent'],out['credits_billed_this_trial'])

    def test_references_are_analysed_at_two_frames_per_second(self):
        core=self.load_core()
        st=json.loads((self.run/'state.json').read_text())
        self.assertEqual((st['analysis_fps'],st['analysis_sampler'],st['format']['fps']),(2.0,'pts-v1',30))  # the video stays 30
        # Red until 2.5 s, blue until 4.7 s, then green (30 fps): every sample shows exactly the picture of its own time.
        src=self.home/'sync.mp4'
        subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-y','-f','lavfi','-i','color=c=red:s=64x36:r=30:d=2.5',
                        '-f','lavfi','-i','color=c=blue:s=64x36:r=30:d=2.2','-f','lavfi','-i','color=c=green:s=64x36:r=30:d=1.3',
                        '-filter_complex','[0:v][1:v][2:v]concat=n=3:v=1:a=0','-pix_fmt','yuv420p',str(src)],check=True)
        self.add_ref('V004',src,6.0,False)
        self.assertTrue(cli('prepare','--run',self.run,'--ids','V004','--skip-whisper','--reason','the test references carry no narration worth transcribing')['ok'])
        media=self.run/'10-media/V004'
        fi=json.loads((media/'frame-index.json').read_text())
        self.assertEqual([f['t_s'] for f in fi['frames']],[0.0,0.5,1.0,1.5,2.0,2.5,3.0,3.5,4.0,4.5,5.0,5.5])
        truth=lambda s:'red' if s<2.5-1e-6 else 'blue' if s<4.7-1e-6 else 'green'
        for f in fi['frames']:
            self.assertEqual(self.colour(media/'sampled-frames'/f['file']),truth(f['t_s']),f)
        # A variable frame rate (10, 24 then 7 fps) and a picture starting 0.37 s after the sound: each frame keeps
        # its own source time (nothing is inferred from frame numbers), and its time on the transcript's clock is
        # that time minus the audio's start, the clock every word time uses.
        vfr=self.home/'vfr.mp4'; mixed=self.home/'vfr-offset.mp4'
        subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-y','-f','lavfi','-i','color=c=red:s=64x36:r=10:d=1.3',
                        '-f','lavfi','-i','color=c=blue:s=64x36:r=24:d=1.1','-f','lavfi','-i','color=c=green:s=64x36:r=7:d=1.6',
                        '-filter_complex','[0:v][1:v][2:v]concat=n=3:v=1:a=0','-fps_mode','vfr','-pix_fmt','yuv420p',str(vfr)],check=True)
        subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-y','-f','lavfi','-i','sine=frequency=440:sample_rate=16000:d=4.5',
                        '-itsoffset','0.37','-i',str(vfr),'-map','1:v','-map','0:a','-c:v','copy','-c:a','aac',str(mixed)],check=True)
        starts=dict(x.split(',') for x in subprocess.run(['ffprobe','-v','error','-show_entries','stream=codec_type,start_time',
                    '-of','csv=p=0',str(mixed)],capture_output=True,text=True).stdout.split())
        v0,a0=float(starts['video']),float(starts['audio'])
        self.assertAlmostEqual(v0-a0,0.37,places=2)
        self.add_ref('V005',mixed,4.5,True)
        self.assertTrue(cli('prepare','--run',self.run,'--ids','V005','--skip-whisper','--reason','the test references carry no narration worth transcribing')['ok'])
        fi=json.loads((self.run/'10-media/V005/frame-index.json').read_text())
        self.assertAlmostEqual(fi['clock_origin_s'],a0,places=3)
        blue0,green0=v0+1.3,v0+1.3+27/24          # the 24 fps part holds 27 frames (1.125 s)
        for f in fi['frames']:
            self.assertAlmostEqual(f['t_s'],f['pts_s']-a0,places=3)
            want='red' if f['pts_s']<blue0-1e-3 else 'blue' if f['pts_s']<green0-1e-3 else 'green'
            self.assertEqual(self.colour(self.run/'10-media/V005/sampled-frames'/f['file']),want,f)
            rate,start={'red':(10,v0),'blue':(24,blue0),'green':(7,green0)}[want]
            self.assertAlmostEqual((f['pts_s']-start)*rate,round((f['pts_s']-start)*rate),delta=0.02)   # a real frame's time
        self.assertAlmostEqual(fi['frames'][0]['t_s'],0.37,delta=0.01)
        # One rate per run: another rate is refused and nothing is re-sampled.
        before=sorted((media/'sampled-frames').glob('*.jpg'))
        self.assertIn('Clone the run',cli('prepare','--run',self.run,'--ids','V004','--fps',5,'--skip-whisper','--reason','the test references carry no narration worth transcribing',expected=2)['error'])
        self.assertEqual(sorted((media/'sampled-frames').glob('*.jpg')),before)
        # The frames and the transcript are cached apart: new frames never re-run Whisper. Frames made the older way
        # (one key for both, nominal slots) are not reused by a 2 fps run; the transcript still is.
        invp=self.run/'00-inventory/references.json'; inv=json.loads(invp.read_text())
        next(x for x in inv['items'] if x['id']=='V004')['has_audio']=True
        save(invp,inv)
        calls=[]
        def fake_transcribe(path,outpath,*a):
            calls.append(a)
            save(Path(outpath),{'status':'transcribed','model':'medium','segments':[]})
            Path(outpath).with_suffix('.txt').write_text('',encoding='utf-8')
            return 0
        stamp=lambda:[(f.name,f.stat().st_mtime_ns) for f in sorted((media/'sampled-frames').glob('*.jpg'))]
        with mock.patch.object(core,'transcribe',side_effect=fake_transcribe):
            self.assertEqual(self.core_call(core,'prepare','--run',self.run,'--ids','V004')[0],0)
            self.assertEqual(calls,[('medium','cuda','float16')])                       # Whisper medium, on the GPU
            self.assertEqual(self.core_call(core,'prepare','--run',self.run,'--ids','V004')[0],0)
            self.assertEqual(len(calls),1)                                             # resumed: nothing heard again
            code,out=self.core_call(core,'prepare','--run',self.run,'--ids','V004','--width',480)
            self.assertEqual((code,len(calls)),(0,1))                                 # frames re-made, Whisper not re-run
            man=json.loads((media/'preparation.json').read_text())
            self.assertEqual((man['frames_signature']['width'],man['frames_signature']['sampler']),(480,'pts-v1'))
            save(media/'preparation.json',{'id':'V004','signature':{'fingerprint':'V004-test','fps':2.0,'width':480,
                                                                     'whisper_model':'medium'}})   # an older manifest
            old=stamp()
            time.sleep(0.05)
            self.assertEqual(self.core_call(core,'prepare','--run',self.run,'--ids','V004','--width',480)[0],0)
            self.assertEqual(len(calls),1)
            self.assertNotEqual(stamp(),old)                                          # nominal frames: made again
        # av-profile records how its frames were taken, keys its cache by it, and its watch sheets show each frame
        # at its own time (the tile's frame is the last one before the middle of its five seconds).
        cli('av-profile','--run',self.run,'--refs','V004')
        prof=json.loads((self.run/'20-analysis/av/V004.json').read_text())
        self.assertEqual((prof['sampled_fps'],prof['sampler'],prof['signature']['fps'],prof['signature']['sampler'],
                          prof['thresholds']['transition_max_frame_pairs']),(2.0,'pts-v1',2.0,'pts-v1',3))
        self.assertTrue(any('2 fps' in u and 'exact timestamp' in u for u in prof['unknowns']))
        self.assertIn('inspect_candidates',prof)
        times=[f['t_s'] for f in json.loads((media/'frame-index.json').read_text())['frames']]
        self.assertEqual([x['step_s'] for x in prof['sheet_tiles']],[0.0,5.0])
        for x in prof['sheet_tiles']:
            self.assertIn(x['frame_s'],times)
            self.assertEqual(x['frame_s'],max(s for s in times if s<x['step_s']+2.5))
        # A run analysed before these settings keeps its 5 fps and its nominal slots (its frames, profiles and export
        # compare alike); its older manifests are honoured, nothing re-sampled.
        st=json.loads((self.run/'state.json').read_text())
        del st['analysis_fps'], st['analysis_sampler']; save(self.run/'state.json',st)
        dry=cli('prepare','--run',self.run,'--ids','V004','--dry-run')
        self.assertEqual((dry['fps'],dry['sampler']),(5.0,'nominal'))
        cli('prepare','--run',self.run,'--ids','V001','--skip-whisper','--reason','the test references carry no narration worth transcribing')
        self.assertEqual(json.loads((self.run/'10-media/V001/frame-index.json').read_text())['mode'],'nominal_sample_time')
        frames_v1=lambda:[(f.name,f.stat().st_mtime_ns) for f in sorted((self.run/'10-media/V001/sampled-frames').glob('*.jpg'))]
        save(self.run/'10-media/V001/preparation.json',{'id':'V001','signature':{'fingerprint':json.loads(
            (self.run/'10-media/V001/preparation.json').read_text())['frames_signature']['fingerprint'],
            'fps':5.0,'width':960,'whisper_model':'medium'}})
        kept=frames_v1(); time.sleep(0.05)
        cli('prepare','--run',self.run,'--ids','V001','--skip-whisper','--reason','the test references carry no narration worth transcribing')
        self.assertEqual(frames_v1(),kept)
        st['analysis_fps'],st['analysis_sampler']=2.0,'pts-v1'; save(self.run/'state.json',st)
        # A clone prepares its references again at the current rate, and keeps the content reviews (source times)
        # with the records of their closer looks, never a closer look's frames.
        self.content_review('V004',[])
        cli('inspect-window','--run',self.run,'--ref','V004','--from','2.3','--to','2.7','--why','the cut')
        clone=Path(cli('clone','--from-run',self.run,'--workspace',self.home/'runs')['run'])
        cst=json.loads((clone/'state.json').read_text())
        self.assertEqual((cst['analysis_fps'],cst['analysis_sampler']),(2.0,'pts-v1'))
        self.assertTrue((clone/'20-analysis/content/V004.json').is_file())
        self.assertEqual(len(list((clone/'20-analysis/inspect').rglob('index.json'))),1)
        self.assertEqual(list((clone/'20-analysis/inspect').rglob('*.jpg')),[])

    def test_a_closer_look_finds_what_the_samples_miss(self):
        # A white flash from 3.1 to 3.3 s in a red clip: the 2 fps samples (3.0, 3.5) never see it.
        src=self.home/'flash.mp4'
        subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-y','-f','lavfi','-i','color=c=red:s=64x36:r=30:d=3.1',
                        '-f','lavfi','-i','color=c=white:s=64x36:r=30:d=0.2','-f','lavfi','-i','color=c=red:s=64x36:r=30:d=2.7',
                        '-filter_complex','[0:v][1:v][2:v]concat=n=3:v=1:a=0','-pix_fmt','yuv420p',str(src)],check=True)
        self.add_ref('V006',src,6.0,False)
        cli('prepare','--run',self.run,'--ids','V006','--skip-whisper','--reason','the test references carry no narration worth transcribing')
        media=self.run/'10-media/V006'
        fi=json.loads((media/'frame-index.json').read_text())
        self.assertNotIn('white',[self.colour(media/'sampled-frames'/f['file']) for f in fi['frames']])
        # A closer look at that stretch only: 10 fps, each frame at its own time, with a contact sheet.
        out=cli('inspect-window','--run',self.run,'--ref','V006','--from','00:02.9','--to','00:03.5','--why','a flash between samples')
        idx=json.loads((Path(out['window'])/'index.json').read_text())
        seen=[(f['t_s'],self.colour(Path(out['window'])/'frames'/f['file'])) for f in idx['frames']]
        self.assertEqual([s for s,_ in seen],[2.9,3.0,3.1,3.2,3.3,3.4,3.5])
        self.assertEqual([s for s,c in seen if c=='white'],[3.1,3.2])
        self.assertTrue(Path(out['sheet']).is_file())
        self.assertEqual((idx['rate'],idx['why']),(10.0,'a flash between samples'))
        # Every frame of the stretch (--native): the flash is exactly 3.1 to 3.3 s.
        nat=cli('inspect-window','--run',self.run,'--ref','V006','--from','3.05','--to','3.35','--native')
        whites=[f['t_s'] for f in json.loads((Path(nat['window'])/'index.json').read_text())['frames']
                if self.colour(Path(nat['window'])/'frames'/f['file'])=='white']
        self.assertEqual((min(whites),len(whites)),(3.1,6))
        # A closer look is for a brief stretch, never a whole video at a higher rate.
        self.assertIn('brief stretch',cli('inspect-window','--run',self.run,'--ref','V006','--from','0','--to','60',
                                          '--fps',10,expected=2)['error'])
        # After a look at disturbing material, its frames go; the record that the look was taken stays.
        gone=cli('inspect-window','--run',self.run,'--ref','V006','--from','00:02.9','--to','00:03.5','--remove')
        self.assertEqual(list((Path(out['window'])/'frames').glob('*.jpg')),[])
        self.assertIn('frames_removed_at',json.loads(Path(gone['record_kept']).read_text()))

    def test_the_review_sees_every_shot_not_only_the_watch_sheets(self):
        # A 1.8 s blue shot at 8.0-9.8 s between red: the watch sheets' tiles (frames at 2, 7 and 12 s) never show it.
        src=self.home/'short-shot.mp4'
        subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-y','-f','lavfi','-i','color=c=red:s=64x36:r=30:d=8',
                        '-f','lavfi','-i','color=c=blue:s=64x36:r=30:d=1.8','-f','lavfi','-i','color=c=red:s=64x36:r=30:d=4.2',
                        '-filter_complex','[0:v][1:v][2:v]concat=n=3:v=1:a=0','-pix_fmt','yuv420p',str(src)],check=True)
        self.add_ref('V007',src,14.0,False)
        cli('prepare','--run',self.run,'--ids','V007','--skip-whisper','--reason','the test references carry no narration worth transcribing')
        cli('av-profile','--run',self.run,'--refs','V007')
        media=self.run/'10-media/V007/sampled-frames'
        times={f['t_s']:f['file'] for f in json.loads((self.run/'10-media/V007/frame-index.json').read_text())['frames']}
        tiles=json.loads((self.run/'20-analysis/av/V007.json').read_text())['sheet_tiles']
        self.assertEqual([self.colour(media/times[x['frame_s']]) for x in tiles],['red','red','red'])
        # The review is refused until every shot has been put in front of the reviewer...
        rp=self.home/'review-V007.json'
        save(rp,{'looked_at':'every sampled frame and the whole soundtrack, start to end','segments':[],'usable':'the colour cuts'})
        self.assertIn('shot_sheets_missing_run_content-review_--shot-sheets_and_open_every_one',
                      cli('content-review','--run',self.run,'--ref','V007','--file',rp,expected=2)['details'])
        made=cli('content-review','--run',self.run,'--ref','V007','--shot-sheets')
        self.assertEqual((made['shots'],len(made['sheets'])),(3,1))
        idx=json.loads((self.run/'20-analysis/content/V007-shots/index.json').read_text())
        # ...and there the short shot is seen, at its own time.
        self.assertEqual([self.colour(media/x['file']) for x in idx['shots']],['red','blue','red'])
        self.assertTrue(8.0<=idx['shots'][1]['frame_s']<=9.8)
        self.assertEqual(cli('content-review','--run',self.run,'--ref','V007','--file',rp)['segments'],0)
        self.assertEqual(json.loads((self.run/'20-analysis/content/V007.json').read_text())['shot_sheets'],1)

    def test_content_review_keeps_safety_and_creative_exclusions_apart(self):
        cli('prepare','--run',self.run,'--ids','V001','--skip-whisper','--reason','the test references carry no narration worth transcribing')
        def seg(sid, kind, cat, action, **kw):
            return {'id':sid,'from':'00:01','to':'00:02','kind':kind,'category':cat,'action':action,
                    'what':'a short neutral description of the moment','role':'it sets up the next scene',
                    'evidence':'frame 00:01.5 and the words at 00:01-00:02','confidence':'sure',**kw}
        why='the fact is said plainly and nothing is shown'
        bad=lambda *s:self.content_review('V001',list(s),expected=2)['details']
        # Religious, superstitious or holiday material is the user's creative exclusion, never a safety matter.
        self.assertTrue(any('not_a_safety_category' in x for x in bad(seg('S1','safety','religious','exclude',severity='low',avoid=['the ritual']))))
        self.assertTrue(any('severity_is_for_safety_only' in x for x in bad(seg('S1','religion_superstition','superstition','exclude',severity='high',avoid=['the omen']))))
        self.assertTrue(any('action_must_be' in x for x in bad(seg('S1','holiday','holiday','restrict_visuals',why=why))))
        # The hard lines of safety: sexual content involving a minor is always excluded (and a child in an ordinary
        # scene is never filed under it); a high-severity segment is never kept as it is.
        self.assertTrue(any('sexual_content_minors_is_always_excluded' in x for x in bad(seg('S1','safety','sexual_content_minors','restrict_visuals',severity='high',why=why))))
        self.assertTrue(any('minors_is_not_a_category' in x for x in bad(seg('S1','safety','minors','exclude',severity='medium',why=why+' twice over',avoid=['x']))))
        self.assertTrue(any('high_severity_cannot_be_kept' in x for x in bad(seg('S1','safety','graphic_injury','keep',severity='high',why=why))))
        self.assertTrue(any('exclude_must_name_what_to_avoid' in x for x in bad(seg('S1','safety','graphic_injury','exclude',severity='high'))))
        # Proportionate, and grounded: an exclusion says why the lighter actions are not enough; what is low is never
        # excluded; evidence cites the times it was seen or heard; a doubt is looked at closer whatever is decided.
        self.assertTrue(any('exclude_must_say_why_restricting_what_is_shown_is_not_enough' in x for x in bad(
            seg('S1','safety','graphic_injury','exclude',severity='medium',avoid=['the wound']))))
        self.assertTrue(any('exclude_must_say_why_it_is_a_story_device_not_a_plain_fact' in x for x in bad(
            seg('S1','religion_superstition','religious','exclude',avoid=['the ritual']))))
        self.assertTrue(any('low_severity_is_restricted_or_kept_never_excluded' in x for x in bad(
            seg('S1','safety','distressing','exclude',severity='low',avoid=['the fall'],why='the fall is the whole point of this moment'))))
        self.assertTrue(any('evidence_must_cite_the_times' in x for x in bad(
            seg('S1','safety','distressing','keep',severity='low',why=why,evidence='seen in the frames and heard in the words'))))
        self.assertTrue(any('unsure_needs_a_closer_look' in x for x in bad(
            seg('S1','safety','graphic_injury','exclude',severity='medium',confidence='unsure',avoid=['the wound'],
                why='the moment is the injury itself, nothing else is told',**{'from':'00:02','to':'00:02.5'}))))
        # Not sure, and still to be used: a closer look first.
        unsure=seg('S1','safety','graphic_injury','restrict_visuals',severity='medium',confidence='unsure',why=why)
        self.assertTrue(any('needs_a_closer_look' in x for x in bad(unsure)))
        cli('inspect-window','--run',self.run,'--ref','V001','--from','00:01','--to','00:01.8','--why','is the injury shown?')
        # Legitimate storytelling stays usable: a battle told with its casualties, and a death explained, are kept as
        # they are (looked at, not graphic); fictional violence kept off screen keeps its subject with its visuals
        # restricted; a religious device and a holiday scene are excluded with what depends on them.
        good=[unsure,
              seg('S2','safety','distressing','keep',severity='low',why='casualty figures stated plainly over a map, nothing shown'),
              seg('S3','safety','graphic_injury','restrict_visuals',severity='high',why='the fight is told, the wound never shown'),
              seg('S4','religion_superstition','superstition','exclude',avoid=['omen','crows foretelling death'],
                  why='the omen carries the dread of the whole scene, a device and not a fact',
                  depends=[{'from':'00:05','to':'00:06','why':'the payoff recalls the omen'}]),
              seg('S5','holiday','holiday','exclude',avoid=['christmas truce'],
                  why='the truce is staged as a holiday scene that carries the episode')]
        out=self.content_review('V001',good,story_without_exclusions={'status':'bridged','note':'the dread comes from the weather and the silence instead'})
        self.assertEqual((out['excluded'],out['restricted'],out['kinds']),(2,2,{'safety':3,'religion_superstition':1,'holiday':1}))
        saved=json.loads((self.run/'20-analysis/content/V001.json').read_text())
        self.assertEqual((saved['frames_seen']['sampler'],len(saved['closer_looks'])),('pts-v1',1))
        # An excluded segment needs a word on whether the story still holds without it.
        self.assertIn('story_without_exclusions_needs_status_(coherent/bridged/too_dependent)_and_a_note',bad(*good))
        st=cli('content-review','--run',self.run,'--status')
        self.assertEqual(st['by_reference']['V001']['religion_superstition'],1)
        self.assertEqual(st['by_reference']['V002'],'not reviewed')
        # Where to look first: gathered pointers, never verdicts.
        sig=cli('content-review','--run',self.run,'--ref','V001','--signals')
        self.assertEqual((sig['frames']['sampler'],len(sig['closer_looks_taken'])),('pts-v1',1))
        self.assertIn('not verdicts',sig['note'])
        self.assertNotIn('why',sig['closer_looks_taken'][0])        # where the earlier looks were, never what they concluded
        # A blind second review: the earlier review and its closer looks leave every path the tools read; the
        # source evidence stays; the new review must take its own looks; the revision count goes on.
        arch=cli('content-review','--run',self.run,'--ref','V001','--archive')
        self.assertEqual((arch['moved'],arch['revision']),(['V001.json','inspect/'],1))
        self.assertFalse((self.run/'20-analysis/content/V001.json').exists())
        self.assertEqual(cli('content-review','--run',self.run,'--ref','V001','--signals')['closer_looks_taken'],[])
        self.assertTrue((self.run/'20-analysis/content/V001-shots/index.json').is_file())          # source evidence stays
        self.assertTrue(any('needs_a_closer_look' in x for x in bad(unsure)))                         # its own look first
        cli('inspect-window','--run',self.run,'--ref','V001','--from','00:01','--to','00:01.8','--why','is the injury shown?')
        again=self.content_review('V001',[unsure])
        self.assertEqual(json.loads((self.run/'20-analysis/content/V001.json').read_text())['revision'],2)
        self.assertTrue((self.run/'20-analysis/content-archive/V001-r1/V001.json').is_file())
        # The same window looked at again keeps the earlier look's reason on record.
        again=cli('inspect-window','--run',self.run,'--ref','V001','--from','00:01','--to','00:01.8','--why','a second opinion')
        idx=json.loads((Path(again['window'])/'index.json').read_text())
        self.assertEqual((idx['why'],idx['earlier'][0]['why']),('a second opinion','is the injury shown?'))

    def test_excluded_material_stays_out_of_what_is_made(self):
        vd=self.write_plan(lock=False)
        # V001: a superstitious device at 04:50-05:10 with its payoff at 06:10-06:30, excluded; V002: a graphic moment
        # at 02:00-02:20 whose subject may be told but never shown.
        cli('prepare','--run',self.run,'--ids','V001,V002','--skip-whisper','--reason','the test references carry no narration worth transcribing')
        def seg(sid, a, b_, kind, cat, action, **kw):
            return {'id':sid,'from':a,'to':b_,'kind':kind,'category':cat,'action':action,'confidence':'sure',
                    'what':'a soldier reads an omen in the crows' if kind!='safety' else 'a close view of a wound',
                    'role':'it builds dread before the attack','evidence':f'said and shown from {a} to {b_}',**kw}
        self.content_review('V001',[seg('S1','04:50','05:10','religion_superstition','superstition','exclude',avoid=['omen','crows foretelling death'],
                                        why='the omen is the device that carries the dread, not a plain fact',
                                        depends=[{'from':'06:10','to':'06:30','why':'the payoff recalls the omen'}])],
                            story_without_exclusions={'status':'bridged','note':'the dread comes from the weather and the silence instead'})
        self.content_review('V002',[seg('S1','02:00','02:20','safety','graphic_injury','restrict_visuals',severity='high',
                                        why='the cost is told by the count and the faces',avoid=['the open wound'])])
        doc=self.direction_doc()
        self.direction_doc=lambda:doc
        # The direction cannot cite the excluded device, nor what depended on it...
        lock=lambda expected=0:cli('direction-lock','--run',self.run,'--video',1,expected=expected)
        save(vd/'direction.json',doc)
        self.assertIn('direction_cites_excluded_material:V001@05:00-05:20:S1(religion_superstition)',lock(2)['details'])
        doc['evidence']['observations'][2]['at']='06:15-06:25'; save(vd/'direction.json',doc)
        self.assertIn('direction_cites_excluded_material:V001@06:15-06:25:S1(religion_superstition)',lock(2)['details'])
        # ...while the rest of that reference stays usable, and the restricted moment lends how it is told only.
        # A useful element inside the excluded moment may be cited, naming exactly what is taken (a warning, on record).
        doc['evidence']['observations'][2].update({'at':'04:55-05:00','borrows_only':'the long silent hold before the cut, not the omen'})
        save(vd/'direction.json',doc)
        df=self.load_core().direction_facts(self.run,1)
        self.assertFalse([x for x in df['issues'] if 'excluded' in x])
        self.assertTrue(any('inside excluded S1, cited only for: the long silent hold' in w for w in df['warnings']))
        doc['evidence']['observations'][2].pop('borrows_only')
        doc['evidence']['observations'][2]['at']='07:00-07:20'
        (vd/'script.json').rename(vd/'script-later.json')          # the direction is locked before the script
        self.lock_direction(vd)
        (vd/'script-later.json').rename(vd/'script.json')
        df=self.load_core().direction_facts(self.run,1)
        self.assertEqual(df['issues'],[])
        self.assertTrue(any('V002@02:10-02:40 is inside S1, whose visuals are restricted' in w for w in df['warnings']))
        # The script: the excluded device brought back in the words is a content flag to answer (rewrite, or why not).
        script=json.loads((vd/'script.json').read_text())
        script['lines'][2]['text']='At dawn the men saw it as an omen of what was coming changed.'
        save(vd/'script.json',script)
        self.review_script()
        pc=cli('plan-check','--run',self.run,'--video',1,expected=2)
        self.assertIn('content_flag_unreviewed:L003:excluded_theme:V001/S1',pc['issues'])
        script['lines'][2]['text']='At dawn the men watched the ridge in silence and waited for the order changed.'
        save(vd/'script.json',script)
        packet,_=self.review_script()
        self.assertNotIn('content_flag_unreviewed:L003:excluded_theme:V001/S1',cli('plan-check','--run',self.run,'--video',1,expected=None)['issues'])
        # The cold reader gets the title, the words and the silences only (brief #4, 2026-11-22): no exclusion records.
        # The excluded device in disguise is plan-check's content flag above, answered by the editorial review.
        text=Path(packet['packet']).read_text(encoding='utf-8')
        self.assertNotIn('a soldier reads an omen in the crows',text)
        self.assertNotIn('saying plainly that people were hurt or died is fine',text)
        # Picture prompts: the excluded theme, or 02's subjects, are flags to answer before anything is generated.
        shots=self.shots_for_plan()
        shots[1]['frame_prompt']='black crows circling over the valley at noon as an omen, one clear subject'
        shots[2]['frame_prompt']='a severed rope hanging from the broken bridge at dusk, one clear subject'
        save(self.run/'60-visuals/video-01/shot-plan.json',{'video':1,'shots':shots})
        sf=cli('shot-check','--run',self.run,'--video',1,expected=2)
        self.assertIn('shot_S2_prompt_shows_what_a_content_review_rules_out_rewrite_it:excluded_theme:V001/S1',sf['issues'])
        self.assertIn('shot_S2_prompt_content_flag_unanswered:holiday_religion_superstition',sf['issues'])
        self.assertIn('shot_S3_prompt_content_flag_unanswered:injury_gore_distress',sf['issues'])
        shots[1]['content_note']='the birds are only weather here, not a sign of anything'      # a note cannot answer it
        save(self.run/'60-visuals/video-01/shot-plan.json',{'video':1,'shots':shots})
        sf=cli('shot-check','--run',self.run,'--video',1,expected=2)
        self.assertIn('shot_S2_prompt_shows_what_a_content_review_rules_out_rewrite_it:excluded_theme:V001/S1',sf['issues'])
        self.assertNotIn('shot_S2_prompt_content_flag_unanswered:holiday_religion_superstition',sf['issues'])
        shots[1].pop('content_note')
        shots[1]['frame_prompt']='black crows circling over the empty valley at noon, one clear subject'   # rewritten
        shots[2]['content_note']='a severed rope is a cut rope on a bridge; nobody is hurt or shown hurt'
        save(self.run/'60-visuals/video-01/shot-plan.json',{'video':1,'shots':shots})
        self.assertFalse([x for x in cli('shot-check','--run',self.run,'--video',1,expected=None)['issues'] if 'content_flag' in x])
        # A restricted moment's subject can be told, but what its review says must never be shown is flagged in a
        # picture prompt, and the reviewers are told it.
        core=self.load_core()
        self.assertIn('restricted_theme:V002/S1',core.prompt_flags('a medic kneels by the open wound in the snow',core.excluded_themes(self.run,1)))
        self.assertIn('may be told, but never shown',core.house_rules(self.run,1))
        save(jobp_r:=self.home/'never.json',{'run':str(self.run),'video':1,'purpose':'thumbnail','images':[{'prompt':
             'a medic kneels by the open wound in the snow at dawn, painterly, soft edges','content_note':'the medic is the subject here, nothing else',
             'out':str(self.home/'never.png')}]})
        self.assertIn('item_1_prompt_shows_what_a_content_review_rules_out_rewrite_it:restricted_theme:V002/S1',
                      cli('media-check','--job',jobp_r,'--kind','stills',expected=2)['issues'])          # enforced, not a warning
        # Narration may still tell the restricted subject plainly: nothing flags it.
        self.assertEqual([f for f in core.content_flags([{'id':'L001','text':'The medic reached the wounded men and got them out before noon.'}],
                                                         '',core.excluded_themes(self.run,1))[0] if 'theme' in f['kind']],[])
        # Every picture's look is recorded against what the reviews rule out.
        (pic:=self.home/'still-a.png').write_bytes(b'\x89PNG\r\n\x1a\n'+b'2'*512)
        lp=self.home/'looks-never.json'
        save(lp,{'looks':[{'file':str(pic),'result':'clean','note':'a snowy ridge road at dawn, nobody hurt'}]})
        self.assertIn('never_show_checked',cli('content-review','--run',self.run,'--video',1,'--pictures','--file',lp,expected=2)['error'])
        save(lp,{'never_show_checked':True,'looks':[{'file':str(pic),'result':'clean','note':'a snowy ridge road at dawn, nobody hurt'}]})
        self.assertEqual(cli('content-review','--run',self.run,'--video',1,'--pictures','--file',lp)['recorded'],1)
        # Style words cannot bring in what the approved prompt doesn't; a thumbnail is held to the same.
        stills=self.home/'stills'
        jobp=self.home/'job.json'
        save(jobp,{'run':str(self.run),'video':1,'images':[{'shot_id':'S1','prompt':shots[0]['frame_prompt']+', candle-lit church glow','out':str(stills/'S1.png')}]})
        self.assertIn('item_1_style_words_content_flag_unanswered:holiday_religion_superstition',cli('media-check','--job',jobp,'--kind','stills',expected=2)['issues'])
        save(jobp,{'run':str(self.run),'video':1,'purpose':'thumbnail','images':[{'prompt':'blood on the snow beside a fallen soldier at the bridge','out':str(stills/'t.png')}]})
        self.assertIn('item_1_prompt_content_flag_unanswered:injury_gore_distress',cli('media-check','--job',jobp,'--kind','stills',expected=2)['issues'])
        # The safer picture that keeps the meaning: what is left behind, not the wound.
        save(jobp,{'run':str(self.run),'video':1,'purpose':'thumbnail','images':[{'prompt':'an empty helmet in the trampled snow at the bridge, dawn light behind, painterly, soft edges','out':str(stills/'t.png')}]})
        self.assertTrue(cli('media-check','--job',jobp,'--kind','stills')['ok'])
        # A story that depends on what was excluded: its craft may still be cited, never its story.
        self.content_review('V002',[seg('S1','02:00','02:20','safety','graphic_injury','exclude',severity='high',avoid=['the wound'],
                                        why='the moment is the wound itself, nothing else in it can be told')],
                            story_without_exclusions={'status':'too_dependent','note':'the whole story turns on the injury itself'})
        self.assertTrue(any('V002: its story depends on material excluded' in w for w in self.load_core().direction_facts(self.run,1)['warnings']))

    def test_legacy_not_imported_and_clone_keeps_only_analysis(self):
        clone=cli('clone','--from-run',self.run,'--workspace',self.home/'runs')['run']
        cp=Path(clone)
        self.assertTrue((cp/'20-analysis/cards/V001.json').exists())
        self.assertFalse((cp/'40-plans/video-01/length-lock.json').exists())
        self.assertEqual(json.loads((cp/'state.json').read_text())['selected_niche'],None)
        self.assertEqual(json.loads((cp/'state.json').read_text())['niche_discovery'],'niche-map-v1')
        self.assertFalse(cli('status','--run',cp)['videos'])

    # ---------------------------------------------------------------- held silences: proposed, measured, decided
    def recorded_with_gaps(self, gaps, skew=0.15, split_after=None, edge=0.1, pauses=None, contours=None, room=0.0,
                           breaths=None, delivery=False):
        """A script of len(gaps) lines recorded with exactly known silences: a tone while each line is spoken, digital
        silence after it (gaps[i] s after line i+1). Whisper's end of each line is placed `skew` s late (it places line
        ends to within about 0.2 s). With split_after=k the narration is two parts (lines 1-k, then the rest), each
        with `edge` s of silence at the join's side, so the join's whole gap is 2*edge. pauses: {line index: fields}.
        contours: {line index: 'fall'|'rise'}: the line's last 0.6 s glides from 220 Hz to 140 Hz or 330 Hz. room: the
        level (amplitude) of a room tone in every silence instead of digital silence. breaths: {line index: seconds}:
        a soft breath (0.1 s of noise) that many seconds before the NEXT line starts. Measured by narration-measure
        (cached Whisper: nothing transcribed; with delivery=True its pitch and ending measurements run too)."""
        import numpy as np, soundfile as sf
        rng = np.random.default_rng(3)
        contours, breaths = contours or {}, breaths or {}
        def quiet(seconds):
            k = int(44100 * seconds)
            return (rng.normal(0, room, k) if room else np.zeros(k)).astype('float32')
        def tone(i, length):
            f = np.full(length, 220.0)
            glide = min(length, int(44100 * 0.6))
            if contours.get(i):
                f[-glide:] = np.linspace(220.0, 140.0 if contours[i] == 'fall' else 330.0, glide)
            return (0.3 * np.sin(2 * np.pi * np.cumsum(f) / 44100)).astype('float32')
        def silence_after(i, seconds):
            s = quiet(seconds)
            if i in breaths and seconds > breaths[i] + 0.1:
                k0 = len(s) - int(44100 * breaths[i])
                s[k0:k0 + 4410] += rng.normal(0, 0.011, 4410).astype('float32')     # about 30 dB under the voice
            return s
        vd=self.write_plan()
        n=len(gaps)
        lines=[{'id':f'L{i:03}','text':f'Line {i} tells the viewer something new about the road ahead tonight.'}
               for i in range(1,n+1)]
        for k,fields in (pauses or {}).items():
            lines[k-1].update(fields)
        save(vd/'script.json',{'language':'en','pace_wpm':145,'lines':lines})
        direction={'narrative_job':'deliver','visual_intent':'map','sound_direction':'bed','narration_direction':'curious',
                   'delivery_plan':'the sentences carry it and the voice is left alone, because the lines are plain statements'}
        half=n//2
        save(vd/'beat-map.json',{'target_length_s':600,'beats':[
            {'id':'B01','start_s':0,'end_s':300,'line_start':1,'line_end':half,'experience':'oriented','pace':'brisk',**direction},
            {'id':'B02','start_s':300,'end_s':600,'line_start':half+1,'line_end':n,'experience':'uneasy','pace':'slow',**direction}]})
        d=self.run/'50-audio/video-01'; (d/'whisper').mkdir(parents=True)
        sr=44100
        groups=[(1,n)] if not split_after else [(1,split_after),(split_after+1,n)]
        chunks,texts=[],[]
        for pid,(lo,hi) in enumerate(groups,1):
            audio=[quiet(0.3)]; pos=int(sr*0.3); segs=[]
            for i in range(lo,hi+1):
                row=lines[i-1]; spoken=' '.join(w for w in row['text'].split() if not w.startswith('[') and not w.endswith(']'))
                words=spoken.split()
                s0=pos/sr; ws=[]
                for j,w in enumerate(words):
                    ws.append({'start_s':round(s0+0.27*j,3),'end_s':round(s0+0.27*j+0.25,3),'text':' '+w})
                length=int(sr*0.27*len(words))
                audio.append(tone(i,length)); pos+=length
                end=pos/sr
                ws[-1]['end_s']=round(end+skew,3)
                segs.append({'start_s':round(s0,3),'end_s':round(end+skew,3),'text':spoken,'words':ws})
                g=edge if (split_after and i==hi and i<n) else gaps[i-1]
                audio.append(silence_after(i,g)); pos+=int(sr*g)
            name=f'part-{pid:03}.wav'
            sf.write(str(d/name),np.concatenate(audio),sr)
            if pid>1:          # the next part opens with `edge` of silence instead of 0.3 s
                y,_=sf.read(str(d/name),dtype='float32'); sf.write(str(d/name),y[int(sr*(0.3-edge)):],sr)
                for s in segs:
                    s['start_s']=round(s['start_s']-(0.3-edge),3); s['end_s']=round(s['end_s']-(0.3-edge),3)
                    for w in s['words']:
                        w['start_s']=round(w['start_s']-(0.3-edge),3); w['end_s']=round(w['end_s']-(0.3-edge),3)
            save(d/f'whisper/part-{pid:03}.json',{'status':'transcribed','model':'medium','segments':segs})
            (d/f'whisper/part-{pid:03}.txt').write_text('\n'.join(f"[{s['start_s']:.1f}-{s['end_s']:.1f}] {s['text']}"
                                                              for s in segs),encoding='utf-8')
            text='\n'.join(lines[i-1]['text'] for i in range(lo,hi+1))
            chunks.append({'id':pid,'line_start':lo,'line_end':hi,'file':name,'characters':len(text),
                           'text_sha256':hashlib.sha256(text.encode('utf-8')).hexdigest()})
        save(d/'manifest.json',{'model_id':'eleven_v4','voice_id':'TESTID','language':'en','status':'complete',
                                'finished_parts':[c['id'] for c in chunks],'voice_settings':{},'chunks':chunks})
        (d/'parts.txt').write_text(''.join(f"file '{(d/c['file']).as_posix()}'\n" for c in chunks))
        subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-y','-f','concat','-safe','0','-i',str(d/'parts.txt'),
                        '-ar','44100','-ac','2','-c:a','pcm_s16le',str(d/'narration.wav')],check=True)
        return vd,d,cli('narration-measure','--run',self.run,'--video',1,*([] if delivery else ['--no-delivery']))

    def two_shots(self, n):
        shots=[{'id':'S1','beat_id':'B01','line_start':'L001','line_end':f'L{n//2:03}','composition':'wide',
                'new_thing':'the road the narrator is talking about, from above','frame_prompt':'a long road through snow seen from a ridge at dawn'},
               {'id':'S2','beat_id':'B02','line_start':f'L{n//2+1:03}','line_end':f'L{n:03}','composition':'close',
                'new_thing':'the hands that will have to fix the bridge','frame_prompt':'cold hands holding a coil of rope beside a broken bridge'}]
        save(self.run/'60-visuals/video-01/shot-plan.json',{'video':1,'shots':shots})
        return shots

    def quiet_at(self, wav, t):
        av=self.load_core()._av()
        run=av.silence_at(wav,t,search_s=0.1)
        return round(run[1]-run[0],2) if run else None

    def test_a_held_silence_counts_the_voices_own_gap_once(self):
        core=self.load_core()
        gaps=[0.45,0.62,0.40,1.30,0.70,0.55,0.50,0.65,0.60,0.80]       # every line its own gap, one long by nature
        held=lambda total: {'pause_total_s':total,'pause_via':'edit',**HELD}
        vd,d,out=self.recorded_with_gaps(gaps,pauses={3:held(1.5),4:held(1.2),7:held(2.0)})
        # The gap after each line is read from the audio, not from Whisper's late line ends (0.15 s off here).
        lt=json.loads((d/'line-times.json').read_text())
        for r in lt['lines'][:-1]:
            self.assertEqual(r['gap_basis'],'audio')
            self.assertAlmostEqual(r['gap_after_s'],gaps[r['index']-1],delta=0.03)
        self.assertEqual(lt['lines'][-1].get('gap_is_tail'),True)
        # Before any decision: each pause is a proposal, its silence estimated against that line's own gap.
        holds_issues=lambda: [x for x in cli('plan-check','--run',self.run,'--video',1,expected=None)['issues']
                              if x.startswith('holds_changed')]
        before=holds_issues()
        h={x['line']:x for x in cli('holds','--run',self.run,'--video',1)['holds']}
        self.assertEqual({x['status'] for x in h.values()},{'provisional'})
        self.assertAlmostEqual(h['L003']['added_s'],1.1,delta=0.04)         # 1.5 wanted, 0.40 already there
        self.assertEqual(h['L004']['added_s'],0.0)                          # 1.2 wanted, the voice left 1.30
        self.assertAlmostEqual(h['L007']['added_s'],1.5,delta=0.04)
        # Nothing is inserted from a proposal: the edit waits for a decision on every planned pause.
        self.two_shots(10)
        res=cli('retime-shots','--run',self.run,'--video',1,expected=2)
        self.assertEqual(sorted(res['details']['undecided']),['L003','L004','L007'])
        # Decisions: L003 keeps its whole silence; L004's own gap already gives it; L007 (a reveal the next line
        # carries) needs no held silence at all.
        cli('hold-decide','--run',self.run,'--video',1,'--line','L003','--stage','narration','--total',1.5,
            '--reason','the cost lands before the next line, the map has time to settle')
        dec=cli('hold-decide','--run',self.run,'--video',1,'--line','L004','--stage','narration','--total',1.2,
                '--reason','the voice already breathes here long enough for the turn')['decision']
        self.assertEqual(dec['added_s'],0.0); self.assertIn('already gives it',dec['outcome'])
        cli('hold-decide','--run',self.run,'--video',1,'--line','L007','--stage','narration','--no-hold',
            '--reason','the reveal lands on the next line, a wait would only delay it')
        # A pause the script did not plan can be decided after listening too: no quota either way.
        cli('hold-decide','--run',self.run,'--video',1,'--line','L005','--stage','narration','--total',2,
            '--reason','heard aloud, the turn needs a breath the script did not give it')
        self.assertEqual(cli('plan-check','--run',self.run,'--video',1,expected=None)['holds']['undecided'],[])
        rt=cli('retime-shots','--run',self.run,'--video',1)
        plan=json.loads((self.run/'70-edit/video-01/edit-plan.json').read_text())
        script_holds=[x for x in plan['holds'] if x['kind']=='script']
        self.assertEqual([x['after_line'] for x in script_holds],['L003','L005'])    # only where silence is added
        l3=script_holds[0]
        self.assertAlmostEqual(l3['hold_s'],1.1,delta=0.04)
        self.assertAlmostEqual(l3['resulting_gap_s'],1.5,delta=core.HOLD_VERIFY_TOL_S)
        self.assertEqual({p['after_line']:p['hold_s'] for p in plan['pauses']}['L004'],0.0)
        self.assertEqual({p['after_line']:p['hold_s'] for p in plan['pauses']}['L007'],0.0)
        # The edit's narration is the narration plus exactly the added silence: nothing cut, nothing doubled.
        nar_s=core.probe(d/'narration.wav')['duration_s']; edit_s=core.probe(d/'narration-edit.wav')['duration_s']
        added=sum(x['hold_s'] for x in plan['holds'])
        self.assertAlmostEqual(edit_s,nar_s+added,delta=0.03)
        self.assertEqual(rt['edit_duration_s'],plan['edit_duration_s'])
        import numpy as np, soundfile as sf
        loud=lambda p: float((np.abs(sf.read(str(p),dtype='float32')[0]).mean(axis=1)>0.05).sum())/44100
        self.assertAlmostEqual(loud(d/'narration.wav'),loud(d/'narration-edit.wav'),delta=0.01)   # every word kept
        lt_rows={r['id']:r for r in lt['lines']}
        shift=lambda t: t+sum(x['hold_s'] for x in plan['holds'] if x['at_audio_s']<=t)
        mid=lambda lid: shift((lt_rows[lid]['gap_span_s'][0]+lt_rows[lid]['gap_span_s'][1])/2)
        self.assertAlmostEqual(self.quiet_at(d/'narration-edit.wav',mid('L004')),1.30,delta=0.04)  # untouched
        self.assertAlmostEqual(self.quiet_at(d/'narration-edit.wav',mid('L007')),0.50,delta=0.04)  # untouched
        # The decisions never touched the reviewed script: they ask for no new read (what the fixture's own script
        # swap asks for is unchanged).
        self.assertEqual(holds_issues(),before)

    def test_a_hold_is_decided_again_with_its_picture_and_retimed(self):
        core=self.load_core()
        gaps=[0.5,0.6,0.4,0.6,0.5,0.6,0.5,0.6,0.5,0.7]
        vd,d,_=self.recorded_with_gaps(gaps,pauses={3:{'pause_total_s':1.4,'pause_via':'edit',**HELD},
                                                    10:{'pause_total_s':2.5,'pause_via':'edit',**HELD}})
        shots=self.two_shots(10)
        for lid,total in (('L003',1.4),('L010',2.5)):
            cli('hold-decide','--run',self.run,'--video',1,'--line',lid,'--stage','narration','--total',total,
                '--reason','held for the map to settle before the voice goes on')
        cli('retime-shots','--run',self.run,'--video',1)
        first=json.loads((self.run/'70-edit/video-01/edit-plan.json').read_text())
        # The closing hold sits after the voice's own tail: the last picture holds, nothing is cut from the end.
        tail=[x for x in first['holds'] if x['after_line']=='L010'][0]
        self.assertAlmostEqual(tail['expected_gap_s'],2.5,delta=0.04)
        self.assertAlmostEqual(tail['resulting_gap_s'],2.5,delta=core.HOLD_VERIFY_TOL_S)
        # A changed decision is kept in the history, and the edit plan made from the old one is outdated.
        cli('hold-decide','--run',self.run,'--video',1,'--line','L003','--stage','narration','--total',0.9,
            '--reason','listening, the shorter beat keeps the joke dry and the pace up')
        hist=json.loads((vd/'holds.json').read_text())['history']
        self.assertEqual([x['total_s'] for x in hist],[1.4])
        tl=cli('timeline-check','--run',self.run,'--video',1,expected=2)
        self.assertIn('edit_plan_outdated_holds_changed_rerun_retime_shots',tl['issues'])
        self.assertIn('holds_not_decided_with_their_picture:L003,L010',tl['issues'])
        cli('retime-shots','--run',self.run,'--video',1)
        second=json.loads((self.run/'70-edit/video-01/edit-plan.json').read_text())
        self.assertNotEqual(first['narration_for_edit']['sha256'],second['narration_for_edit']['sha256'])
        l3=[x for x in second['holds'] if x['after_line']=='L003'][0]
        self.assertAlmostEqual(l3['resulting_gap_s'],0.9,delta=core.HOLD_VERIFY_TOL_S)
        self.assertAlmostEqual(second['edit_duration_s'],first['edit_duration_s']-0.5,delta=0.03)
        # With the stills: each held silence decided again with the shot on screen while it lasts.
        stills=self.home/'stills'; stills.mkdir()
        sl=self.run/'60-visuals/video-01/style-lock.json'
        if not sl.is_file():
            cli('style-lock','--run',self.run,'--video',1,'--style-prompt','ink wash','--departs-when','photorealistic, flat vector')
        style=json.loads(sl.read_text(encoding='utf-8'))['style_prompt']
        job={'run':str(self.run),'video':1,'images':[{'shot_id':s['id'],'prompt':s['frame_prompt']+', '+style,
                                                      'out':str(stills/f"{s['id']}.png")} for s in shots]}
        gate=core.media_gate(job,'stills'); self.assertTrue(gate['ok'],gate['issues'])
        for it in job['images']:
            Path(it['out']).write_bytes(b'\x89PNG\r\n\x1a\n'+b'0'*2048)
        core.record_media(gate['run'],1,'stills',[{'out':it['out'],**rec} for it,rec in zip(job['images'],gate['records'])])
        nobed=cli('hold-decide','--run',self.run,'--video',1,'--line','L003','--stage','picture','--total',0.9,
                  '--reason','with the still on screen the length still serves the moment',expected=2)
        self.assertIn('--bed',nobed['error'])                                 # with the picture, the sound too
        def confirm():
            for lid,total in (('L003',0.9),('L010',2.5)):
                dec=cli('hold-decide','--run',self.run,'--video',1,'--line',lid,'--stage','picture','--total',total,
                        '--bed','none','--reason','with the still on screen the length still serves the moment')['decision']
                self.assertTrue(dec['picture']['still'])
            return dec
        dec=confirm()
        self.assertEqual(dec['picture']['shot_id'],'S2')
        tl=cli('timeline-check','--run',self.run,'--video',1,expected=2)
        self.assertIn('edit_plan_outdated_holds_changed_rerun_retime_shots',tl['issues'])   # the bed is now decided
        cli('retime-shots','--run',self.run,'--video',1)
        confirm()                                                             # the same again: nothing changes
        tl=cli('timeline-check','--run',self.run,'--video',1,expected=2)
        self.assertFalse([x for x in tl['issues'] if 'hold' in x])
        # The picture changes: the decision made with the old one no longer stands.
        (stills/'S1.png').write_bytes(b'\x89PNG\r\n\x1a\n'+b'1'*2048)
        tl=cli('timeline-check','--run',self.run,'--video',1,expected=2)
        self.assertIn('hold_L003_decided_with_another_picture',tl['issues'])
        # Re-recording the part a decision was made on leaves it stale: decided again before any retime.
        y=(d/'part-001.wav').read_bytes(); (d/'part-001.wav').write_bytes(y[:200000]+bytes([y[200000]^1])+y[200001:])
        for f in (d/'whisper').glob('*'):
            os.utime(f)                                          # the cached transcript still stands: no Whisper run
        cli('narration-measure','--run',self.run,'--video',1,'--no-delivery')
        self.assertEqual(sorted(cli('holds','--run',self.run,'--video',1)['undecided']),['L003','L010'])
        self.assertIn('undecided',cli('retime-shots','--run',self.run,'--video',1,expected=2)['details'])

    def test_a_join_and_a_performed_pause_are_not_stacked(self):
        gaps=[0.6,0.5,0.6,0.55,0.6,0.5,0.6,0.5,0.6,0.7]
        vd,d,out=self.recorded_with_gaps(gaps,split_after=5,edge=0.1)
        seam=out['seams'][0]
        self.assertAlmostEqual(seam['gap_s'],0.2,delta=0.03)                    # the join, read from the audio
        self.assertGreater(seam['seam_hold_s'],0.25)                            # continuity restored when nothing is held
        # A pause decided at the join is decided as a whole: the join's own 0.2 s counts, no seam hold on top.
        script=json.loads((vd/'script.json').read_text())
        script['lines'][4].update({'pause_total_s':1.6,'pause_via':'edit',**HELD})
        save(vd/'script.json',script)
        cli('narration-measure','--run',self.run,'--video',1,'--no-delivery')
        lt=json.loads((d/'line-times.json').read_text())
        self.assertEqual(lt['seams'][0]['seam_hold_s'],0.0)
        dec=cli('hold-decide','--run',self.run,'--video',1,'--line','L005','--stage','narration','--total',1.6,
                '--reason','the chapter turns here, a breath before the next part')['decision']
        self.assertAlmostEqual(dec['natural_gap_s'],0.2,delta=0.03)
        self.assertAlmostEqual(dec['added_s'],1.4,delta=0.03)
        self.two_shots(10)
        cli('retime-shots','--run',self.run,'--video',1)
        plan=json.loads((self.run/'70-edit/video-01/edit-plan.json').read_text())
        self.assertEqual([x['kind'] for x in plan['holds']],['script'])
        self.assertAlmostEqual(plan['holds'][0]['resulting_gap_s'],1.6,delta=self.load_core().HOLD_VERIFY_TOL_S)
        # The hold belongs to the shot before the cut: the cut comes after the silence.
        s1=plan['shots'][0]
        self.assertAlmostEqual(s1['end_s'],plan['holds'][0]['at_audio_s']+plan['holds'][0]['hold_s'],delta=0.02)

    def test_pause_forms_double_application_and_signals(self):
        core=self.load_core()
        tagged=[{'id':'L001','text':'There is one road. [pause]','pause_total_s':2,'pause_via':'edit',**HELD},
                {'id':'L002','text':'And then the night comes.'}]
        # The whole silence decided once: the cue performs part of it, the edit tops up only what the measured cue
        # leaves (a residual). In the older added-on-top form the same pair would stack, and is refused.
        plan,issues=core.script_pause_plan(tagged)
        self.assertFalse([x for x in issues if 'is_an_edit_hold_and_a_pause_tag_at_once' in x])
        self.assertTrue(plan[0]['residual_of_tag'])
        older=[{'id':'L001','text':'There is one road. [pause]','pause_after_s':2,'pause_via':'edit',**HELD},
               {'id':'L002','text':'And then the night comes.'}]
        self.assertTrue(any('is_an_edit_hold_and_a_pause_tag_at_once' in x for x in core.script_pause_plan(older)[1]))
        both=[{'id':'L001','text':'A line.','pause_total_s':2,'pause_after_s':2,'pause_via':'edit',**HELD}]
        self.assertTrue(any('has_both' in x for x in core.script_pause_plan(both)[1]))
        bare=[{'id':'L001','text':'A line.','pause_total_s':0.8,**HELD}]
        self.assertIn('pause_L001_needs_pause_via_edit_or_tag',core.script_pause_plan(bare)[1])
        # No minimum, no maximum: a short beat and a long one are both expressible.
        ok=[{'id':'L001','text':'A line.','pause_total_s':0.9,'pause_via':'edit',**HELD},
            {'id':'L002','text':'Another.','pause_total_s':9.0,'pause_via':'edit',**HELD}]
        plan,issues=core.script_pause_plan(ok)
        self.assertEqual(issues,[])
        self.assertAlmostEqual(core.planned_added_s(plan[0],0.6),0.3)            # the whole 0.9, less the voice's 0.6
        self.assertEqual(core.planned_added_s(plan[0],1.1),0.0)                  # the voice already gives it
        self.assertAlmostEqual(core.planned_added_s(plan[1]),9.0-core.DEFAULT_NATURAL_GAP_S)
        # The older form reads as it was written and reviewed: added on top of the voice's gap.
        old=[{'id':'L001','text':'A line.','pause_after_s':2.5,'pause_via':'edit',**HELD},
             {'id':'L002','text':'Short.','pause_after_s':0.8}]
        plan,issues=core.script_pause_plan(old)
        self.assertEqual(([p['form'] for p in plan],issues),(['added'],[]))
        self.assertEqual(core.planned_added_s(plan[0],0.6),2.5)
        # Signals, never verdicts: lengths that step up through the film, or are all alike.
        rising=[{'seconds':s} for s in (2.5,3.0,3.5,4.0)]
        self.assertTrue(any('grow steadily' in w for w in core.hold_signals(rising)))
        self.assertEqual(core.hold_signals([{'seconds':s} for s in (1.2,3.0,0.8)]),[])
        self.assertTrue(any('every planned pause is 2' in w for w in core.hold_signals([{'seconds':2}]*3)))

    def test_previews_and_the_final_read_show_the_silences_as_they_are(self):
        gaps=[0.5,0.6,0.4,0.6,0.5,0.6,0.5,0.6,0.5,0.7]
        vd,d,_=self.recorded_with_gaps(gaps,pauses={3:{'pause_total_s':1.5,'pause_via':'edit',**HELD}})
        pv=cli('holds','--run',self.run,'--video',1,'--preview','L003','--totals','1.0,2.0')['preview']
        self.assertEqual([v['variant'] for v in pv['variants']],['voice-gap','total-1.00s','total-2.00s'])
        core=self.load_core()
        lens=[core.probe(Path(v['audio']))['duration_s'] for v in pv['variants']]     # the same moment, only the
        self.assertAlmostEqual(lens[1]-lens[0],1.0-pv['natural_gap_s'],delta=0.03)     # silence differs
        self.assertAlmostEqual(lens[2]-lens[0],2.0-pv['natural_gap_s'],delta=0.03)
        for v in pv['variants']:                     # each preview holds the whole silence it is named for
            self.assertAlmostEqual(self.quiet_at(Path(v['audio']),v['silence_centre_s']),v['whole_silence_s'],delta=0.04)
        self.assertTrue(Path(pv['guide']).is_file()); self.assertFalse(pv['picture'])        # no still yet: audio only
        dec=cli('hold-decide','--run',self.run,'--video',1,'--line','L003','--stage','narration','--total',1.5,
                '--reason','the user listened and the longer beat lets the map land','--listened','the 1.5 one feels right')['decision']
        self.assertEqual(len(dec['previews']),3); self.assertEqual(dec['listened'],'the 1.5 one feels right')
        self.two_shots(10)
        cli('retime-shots','--run',self.run,'--video',1)
        # The final reviewer is told where the held silences are and how long, not why the director wanted them.
        exp=self.home/'export.mp4'
        subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-y','-f','lavfi','-i','color=c=navy:s=320x180:r=30',
                        '-i',str(d/'narration-edit.wav'),'-shortest','-pix_fmt','yuv420p','-c:a','aac',str(exp)],check=True)
        tr=self.home/'export-transcript.json'
        save(tr,{'status':'transcribed','segments':[{'start_s':0.3,'end_s':3.0,'text':'words',
                 'words':[{'start_s':round(0.3+0.27*i,2),'end_s':round(0.55+0.27*i,2),'text':' word'} for i in range(10)]}]})
        cli('av-profile','--run',self.run,'--video',1,'--file',exp,'--transcript',tr)
        pk=cli('review-packet','--run',self.run,'--video',1,'--kind','final','--file',exp)
        text=Path(pk['packet']).read_text(encoding='utf-8')
        self.assertIn('## Held silences in this cut',text)
        self.assertIn('about 1.5 s with no voice, after "...',text)
        self.assertIn('road ahead tonight.", before "Line 4 tells',text)
        self.assertNotIn(HELD['pause_purpose'],text)
        # What moves in the silence is named by the kind of bed that plays across it, never 'music' by default
        # (2026-11-28: a held tone was called 'the music' and a reader reported the sound list as contradicting it).
        cli('hold-decide','--run',self.run,'--video',1,'--line','L003','--stage','narration','--total',1.5,'--bed','swells',
            '--reason','the tone rises under the map so the silence is carried')
        cli('retime-shots','--run',self.run,'--video',1)
        sp=self.run/'70-edit'/'video-01'/'sound-placements.json'
        save(sp,{'beds':[{'id':'tone','file':'tone.wav','at':0.0,'end':60.0,'kind':'ambience'}],'sfx':[]})
        text=Path(cli('review-packet','--run',self.run,'--video',1,'--kind','final','--file',exp)['packet']).read_text(encoding='utf-8')
        self.assertIn('(the ambience swells)',text); self.assertNotIn('(the music swells)',text)
        save(sp,{'beds':[{'id':'tone','file':'tone.wav','at':0.0,'end':60.0,'kind':'ambience'},
                         {'id':'P1','file':'p1.wav','at':0.0,'end':60.0,'kind':'music'}],'sfx':[]})
        text=Path(cli('review-packet','--run',self.run,'--video',1,'--kind','final','--file',exp)['packet']).read_text(encoding='utf-8')
        self.assertIn('(the music swells)',text)
        # What a viewer has before the click comes first, before any sheet: the title, and the thumbnail (the finished
        # one when it is made, copied beside the packet so that nothing points into the run; else the picture planned
        # for it, in words). The reader writes what it makes them expect and answers for it at the end.
        self.assertLess(text.index('this is all a viewer has when they decide to click'),text.index('## The parts of this cut'))
        self.assertIn('- its title: "',text); self.assertIn('"expected_from_package"',text); self.assertIn('"one_video"',text)
        self.assertNotIn('{PACKAGE}',text)
        self.assertRegex(text,r'- (its thumbnail is not made yet; the picture planned for it, in words: |no thumbnail is made or planned yet)')
        thumb=self.run/'80-deliverables'/'video-01'/'thumbnail'/'thumbnail.jpg'
        thumb.parent.mkdir(parents=True,exist_ok=True); thumb.write_bytes(b'a small picture, as bytes')
        pk=cli('review-packet','--run',self.run,'--video',1,'--kind','final','--file',exp)
        text=Path(pk['packet']).read_text(encoding='utf-8')
        shown=re.search(r'- its thumbnail, as it would be published \(open it\): (.+)',text)
        self.assertTrue(shown,text[:900])
        copy=Path(shown.group(1).strip())
        self.assertEqual(copy.read_bytes(),thumb.read_bytes())
        self.assertEqual(copy.parent.parent,Path(pk['packet']).parent)      # in the reader's own folder
        self.assertNotIn(str(self.run),str(copy))
        thumb.unlink()
        core=self.load_core()
        self.assertEqual(core.held_bed_words('stops',[{'kind':'music','start_s':5,'end_s':6}],10,12),
                         ' (the background sound stops)')
        self.assertEqual(core.held_bed_words('',[],0,1),'')

    # ---------------------------------------------------------------- transitions into and out of a held silence
    def test_how_a_line_lands_and_the_next_begins_is_measured(self):
        gaps=[0.6,0.7,0.6,0.7,0.6,0.7,0.6,0.7,0.6,0.8]
        vd,d,out=self.recorded_with_gaps(gaps,contours={2:'fall',4:'rise'},delivery=True,
                                         pauses={2:{'pause_total_s':1.4,'pause_via':'edit',**HELD},
                                                 4:{'pause_total_s':1.4,'pause_via':'edit',**HELD}})
        self.assertTrue(out['cadence_usual'])                                  # this voice's usual endings
        h={x['line']:x for x in cli('holds','--run',self.run,'--video',1)['holds']}
        fall,rise=h['L002']['ending'],h['L004']['ending']
        self.assertLess(fall['last_vowel_vs_line_st'],-3)                     # it lands: falls below the line
        self.assertGreater(rise['last_vowel_vs_line_st'],3)                   # it hangs: rises above the line
        self.assertGreater(rise['next_reset_st'],-12); self.assertLess(fall['next_reset_st'],12)
        self.assertEqual(fall['punctuation'],'.')
        self.assertLess(fall['soft_end_s'],0.1)                               # a clean stop, nothing after the vowel
        self.assertIn('inside_silence',h['L002'])

    def test_an_added_silence_keeps_a_breath_with_its_line(self):
        core=self.load_core()
        gaps=[0.6,0.6,1.0,0.6,0.6,1.0,0.6,0.6,1.0,0.7]
        # L003: a breath just before the next line. L006: a breath in the middle of the silence, where the middle of
        # the gap (the old place for an added silence) would have cut it in two. L009: a release just after the line,
        # which belongs to that line: the added silence goes after it.
        breaths={3:0.25,6:0.55,9:0.75}
        vd,d,_=self.recorded_with_gaps(gaps,breaths=breaths,pauses={k:{'pause_total_s':2.0,'pause_via':'edit',**HELD}
                                                                       for k in breaths})
        rows={x['id']:x for x in json.loads((d/'line-times.json').read_text())['lines']}
        for k,lead in breaths.items():
            r=rows[f'L{k:03}']
            self.assertAlmostEqual(r['gap_after_s'],1.0,delta=0.04)           # the breath is inside the silence...
            self.assertGreater(r['gap_other_material_s'],0.05)
            breath=(r['gap_span_s'][1]-lead, r['gap_span_s'][1]-lead+0.1)
            self.assertFalse(breath[0]-0.02<=r['gap_insert_at_s']<=breath[1]+0.02)   # ...never cut by the added one
            cli('hold-decide','--run',self.run,'--video',1,'--line',f'L{k:03}','--stage','narration','--total',2.0,
                '--reason','the turn lands, then the breath that opens the next line')
        self.two_shots(10)
        cli('retime-shots','--run',self.run,'--video',1)
        plan=json.loads((self.run/'70-edit/video-01/edit-plan.json').read_text())
        import numpy as np, soundfile as sf
        y,sr=sf.read(str(d/'narration-edit.wav'),dtype='float32',always_2d=True); y=y[:,0]
        for p in plan['pauses']:
            self.assertAlmostEqual(p['resulting_gap_s'],2.0,delta=core.HOLD_VERIFY_TOL_S)
            # In the edit the breath is whole, and as far as recorded from the line it belongs to.
            lead=breaths[p['index']]
            t_from,t_next=p['times_in_edit']['silence_from_s'],p['times_in_edit']['next_line_s']
            win=y[int(t_from*sr):int(t_next*sr)]
            env=np.array([np.sqrt(np.mean(win[k:k+441]**2)) for k in range(0,len(win)-441,441)])
            on=env>env.max()/3
            start=int(np.argmax(on)); length=int(np.argmax(~on[start:])) if (~on[start:]).any() else len(on)-start
            at=t_from+0.01*start
            centre=(1.0-lead+0.05)/1.0                     # where the breath sits in its 1.0 s silence
            if centre>=0.45:  # an intake before the next line (or mid-silence): stays with the next line
                self.assertAlmostEqual(t_next-at,lead,delta=0.03)
            else:             # a release after the line: stays with that line
                self.assertAlmostEqual(at-t_from,1.0-lead,delta=0.04)
            self.assertAlmostEqual(0.01*length,0.1,delta=0.03)                # one breath, not two halves

    def test_the_narration_is_never_faded_into_or_out_of_a_silence(self):
        """The owner, 2026-12-02: "do not edit anything about it, nor the volume, nor master, not anything at all".
        A held silence is added between the voice's own samples; a fade on the voice's room tone is an edit of the
        narration too, so none is made, even where the room tone is audible and one could be."""
        core=self.load_core()
        gaps=[0.6,0.6,1.0,0.6,0.6,0.6,0.6,0.6,0.6,0.8]
        vd,d,_=self.recorded_with_gaps(gaps,room=0.0013,pauses={3:{'pause_total_s':1.8,'pause_via':'edit',**HELD}})
        for flags in (['--into','fade'],['--out-of','fade'],['--into','fade','--out-of','fade']):
            res=cli('hold-decide','--run',self.run,'--video',1,'--line','L003','--stage','narration','--total',1.8,
                    *flags,'--reason','the room tone eases into the held silence and back',expected=2)
            self.assertIn('never edited',json.dumps(res))
        pv=cli('holds','--run',self.run,'--video',1,'--preview','L003','--totals','1.8','--into','clean,fade')['preview']
        self.assertEqual([v['variant'] for v in pv['variants']],['voice-gap','total-1.80s'])
        self.assertEqual({(v['into'],v['out_of']) for v in pv['variants']},{('clean','clean')})
        self.assertIn('never edited',json.dumps(pv['refused']))
        self.assertIn('Not rendered',Path(pv['guide']).read_text(encoding='utf-8'))
        # A decision written before the rule with a fade in it is not applied: retime-shots asks for it again, clean.
        cli('hold-decide','--run',self.run,'--video',1,'--line','L003','--stage','narration','--total',1.8,
            '--reason','the turn lands and the room settles before the next line')
        hp=core.holds_path(self.run,1)
        data=json.loads(hp.read_text(encoding='utf-8'))
        data['decisions']['L003']['transition']['into']='fade'
        hp.write_text(json.dumps(data),encoding='utf-8')
        self.two_shots(10)
        res=cli('retime-shots','--run',self.run,'--video',1,expected=2)
        self.assertIn('never edited',json.dumps(res))
        self.assertFalse((self.run/'70-edit/video-01/edit-plan.json').exists())

    def test_the_bed_around_a_silence_is_carried_and_checked(self):
        gaps=[0.6,0.6,0.6,0.6,0.6,0.6,0.6,0.6,0.6,0.8]
        vd,d,_=self.recorded_with_gaps(gaps,pauses={3:{'pause_total_s':1.6,'pause_via':'edit',**HELD}})
        cli('hold-decide','--run',self.run,'--video',1,'--line','L003','--stage','narration','--total',1.6,'--bed','enters',
            '--reason','the music begins in the silence after the turn, under the picture')
        self.two_shots(10)
        cli('retime-shots','--run',self.run,'--video',1)
        plan=json.loads((self.run/'70-edit/video-01/edit-plan.json').read_text())
        p=plan['pauses'][0]
        self.assertEqual(p['transition']['bed'],'enters')
        tm=p['times_in_edit']
        self.assertAlmostEqual(tm['next_line_s']-tm['silence_from_s'],1.6,delta=0.05)
        tdir=self.run/'70-edit/video-01'
        def check(music_start, music_end):
            save(tdir/'timeline.json',{'canvas':'1920x1080','visual_segments':[],
                 'audio_tracks':[{'kind':'narration','file':plan['narration_for_edit']['file'],'start_s':0,
                                  'end_s':plan['edit_duration_s']},
                                 {'kind':'music','file':str(self.home/'bed.wav'),'start_s':music_start,'end_s':music_end,
                                  'beats':['B01']}]})
            return [x for x in cli('timeline-check','--run',self.run,'--video',1,expected=2)['issues'] if '_bed_' in x]
        self.assertEqual(check(tm['silence_from_s']+0.2,plan['edit_duration_s']),[])      # it enters in the silence
        self.assertTrue(check(tm['silence_from_s']+6.0,plan['edit_duration_s']))          # six seconds late: caught
        cli('hold-decide','--run',self.run,'--video',1,'--line','L003','--stage','narration','--total',1.6,'--bed','none',
            '--reason','the silence stays bare, nothing under it at all')
        cli('retime-shots','--run',self.run,'--video',1)
        plan=json.loads((self.run/'70-edit/video-01/edit-plan.json').read_text())
        self.assertTrue(check(0.0,plan['edit_duration_s']))                 # a bed playing under a bare silence: caught
        # A swell is read back from the bed's own file: decided and not baked, it is said; baked with a lift, measured.
        import numpy as np, soundfile as sf
        cli('hold-decide','--run',self.run,'--video',1,'--line','L003','--stage','narration','--total',1.6,'--bed','swells',
            '--reason','the theme comes up in the silence after the turn and settles again')
        cli('retime-shots','--run',self.run,'--video',1)
        plan=json.loads((self.run/'70-edit/video-01/edit-plan.json').read_text())
        tm=plan['pauses'][0]['times_in_edit']
        steady=self.home/'steady.wav'; lifted=self.home/'steady.lift9dB.wav'
        t=np.arange(int(48000*(plan['edit_duration_s']+1)))/48000
        sf.write(str(steady),(0.02*np.sin(2*np.pi*220*t)).astype('float32'),48000,subtype='PCM_16')
        shutil.copyfile(steady,lifted)
        ar=self.load_core()._audio_review()
        baked=ar.bake_lift(lifted,0.0,[(tm['silence_from_s'],tm['silence_to_s'])],9.0)
        self.assertEqual(len(baked['windows']),1,baked)
        def swell(bed):
            save(tdir/'timeline.json',{'canvas':'1920x1080','visual_segments':[],
                 'audio_tracks':[{'kind':'narration','file':plan['narration_for_edit']['file'],'start_s':0,
                                  'end_s':plan['edit_duration_s']},
                                 {'kind':'music','file':str(bed),'start_s':0,'end_s':plan['edit_duration_s'],'beats':['B01']}]})
            res=cli('timeline-check','--run',self.run,'--video',1,expected=2)
            self.assertEqual([x for x in res['issues'] if '_bed_' in x],[])
            return [w for w in res['warnings'] if 'the bed swells' in w]
        said=swell(steady)
        self.assertTrue(len(said)==1 and 'its file plays +0 dB there' in said[0] and 'the swell is not in the file' in said[0],said)
        said=swell(lifted)
        self.assertTrue(len(said)==1 and 'the swell is not in the file' not in said[0],said)
        rise=float(re.search(r'in its file it plays \+([\d.]+) dB there',said[0]).group(1))
        self.assertGreater(rise,6.0)                                        # a 1.6 s silence: most of the 9 dB at its top
        self.assertLessEqual(rise,9.1)
        self.assertIn('against the seconds before',said[0])
        # A bed that enters half a second before the silence (its entrance is the swell) has no seconds before it: it is
        # read against the seconds after, with the voice back, never reported as a swell missing from its file.
        enter=tm['silence_from_s']-0.5
        late=self.home/'late.lift9dB.wav'
        n=int(48000*(plan['edit_duration_s']-enter+0.5))
        sf.write(str(late),(0.02*np.sin(2*np.pi*220*np.arange(n)/48000)).astype('float32'),48000,subtype='PCM_16')
        self.assertEqual(len(ar.bake_lift(late,enter,[(tm['silence_from_s'],tm['silence_to_s'])],9.0)['windows']),1)
        save(tdir/'timeline.json',{'canvas':'1920x1080','visual_segments':[],
             'audio_tracks':[{'kind':'narration','file':plan['narration_for_edit']['file'],'start_s':0,
                              'end_s':plan['edit_duration_s']},
                             {'kind':'music','file':str(late),'start_s':enter,'end_s':plan['edit_duration_s'],
                              'beats':['B01']}]})
        res=cli('timeline-check','--run',self.run,'--video',1,expected=2)
        said=[w for w in res['warnings'] if 'the bed swells' in w]
        self.assertTrue(len(said)==1 and 'the swell is not in the file' not in said[0]
                        and 'the seconds after it, with the voice back' in said[0],said)
        self.assertGreater(float(re.search(r'plays \+([\d.]+) dB',said[0]).group(1)),6.0)

    def test_performance_plan_cues_and_bands(self):
        core=self.load_core()
        # A planned silence (whole-silence form) plans its performance: how the line lands, how the next starts.
        bare={k:v for k,v in HELD.items() if k not in ('pause_landing','pause_resume')}
        iss=core.script_pause_plan([{'id':'L001','text':'A line.','pause_total_s':2.0,'pause_via':'edit',**bare}])[1]
        self.assertIn('pause_L001_needs_how_the_line_lands',iss)
        self.assertIn('pause_L001_needs_how_the_next_line_starts',iss)
        self.assertEqual(core.script_pause_plan([{'id':'L001','text':'A line.','pause_total_s':2.0,'pause_via':'edit',
                                                   **HELD}])[1],[])
        # The older form keeps resuming as written (nothing new asked of it).
        self.assertEqual(core.script_pause_plan([{'id':'L001','text':'A line.','pause_after_s':2.0,'pause_via':'edit',
                                                   **bare}])[1],[])
        # A delivery cue and an edit hold serve different purposes; a pause cue and an edit hold in the whole-silence
        # form are one silence, the edit adding only what the measured cue leaves.
        soft=[{'id':'L001','text':'[softly] It went quiet.','pause_total_s':2.0,'pause_via':'edit',**HELD},
              {'id':'L002','text':'Then the phone rang.'}]
        self.assertEqual(core.script_pause_plan(soft)[1],[])
        short=[{'id':'L001','text':'It went quiet. [short pause]','pause_total_s':2.0,'pause_via':'edit',**HELD},
               {'id':'L002','text':'Then the phone rang.'}]
        self.assertFalse([x for x in core.script_pause_plan(short)[1] if 'is_an_edit_hold_and_a_pause_tag_at_once' in x])
        self.assertTrue(core.script_pause_plan(short)[0][0]['residual_of_tag'])
        # Cue estimates are bands from evidence: another voice's catalogue value, a labelled assumption, this voice.
        b=core.tag_estimate('[short pause]','pause',{})
        self.assertEqual((b['low_s'],b['high_s'],b['n']),(0.75,2.25,0))
        self.assertIn('another voice',b['basis'])
        d=core.tag_estimate('[softly]','delivery',{})
        self.assertEqual((d['low_s'],d['high_s']),core.TAG_BAND_DELIVERY_S)
        snd=core.tag_estimate('[applause]','sound_effect',{})                     # a sound takes its own time
        self.assertEqual((snd['low_s'],snd['high_s']),core.TAG_BAND_PAUSE_UNKNOWN_S)
        self.assertIn('a sound inside the voice track',snd['basis'])
        m=core.tag_estimate('[short pause]','pause',{'cue_observations':[{'tag':'[short pause]','excess_s':0.9},
                                                                         {'tag':'[short pause]','excess_s':1.4}]})
        self.assertEqual((m['low_s'],m['high_s'],m['n']),(0.9,1.4,2))
        md=core.tag_estimate('[softly]','delivery',{'cue_observations':[{'tag':'[softly]','line_extra_s':0.35}]})
        self.assertEqual((md['low_s'],md['high_s']),(0.35,0.35))
        # plan-check: a delivery cue names its scope, and the forecast carries the cues as a band.
        vd=self.tagged_plan()
        res=cli('plan-check','--run',self.run,'--video',1)
        low,high=res['tag_time_range_s']
        self.assertLessEqual(low,res['tag_time_s']); self.assertGreaterEqual(high,res['tag_time_s'])
        self.assertEqual({e['tag'] for e in res['tag_estimates']},{'[curious]','[pause]'})
        self.assertTrue(any(w.startswith('L013: a pause cue at the end of the line') for w in res['warnings']))
        self.assertFalse(any(w.startswith('L001: a pause cue') for w in res['warnings']))
        self.assertIn('[pause]',res['tags_to_know'])                              # what the catalogue knows, said once
        script=json.loads((vd/'script.json').read_text()); script['lines'][0].pop('cue_scope'); save(vd/'script.json',script)
        self.assertIn('tag_L001_needs_its_scope',cli('plan-check','--run',self.run,'--video',1,expected=2)['issues'])
        # a sound tag is open like every other (the user, 2026-12-07). It is an event, not a colour on words, so it has
        # no scope to state; that it is rendered inside the voice track is said as a fact
        script['lines'][2]['text']='[applause] '+script['lines'][2]['text']; save(vd/'script.json',script)
        res=cli('plan-check','--run',self.run,'--video',1,expected=2)
        self.assertFalse([i for i in res['issues'] if 'L003' in i and ('scope' in i or 'not_for_narration' in i)])
        self.assertIn('inside the voice track',res['tags_to_know']['[applause]'])

    def test_cue_measured_on_the_audio_silence(self):
        """A pause cue at a line's end is measured on the silence in the audio, the basis the holds and the edit use:
        Whisper placing that one line's end late must not make the cue look like it did nothing."""
        gaps=[0.6]*12; gaps[5]=1.4
        tagged={6:{'text':'Line 6 tells the viewer something new about the road ahead tonight. [pause]',
                   'pause_total_s':1.4,'pause_via':'tag',**HELD}}
        vd,d,_=self.recorded_with_gaps(gaps,pauses=tagged)
        w=json.loads((d/'whisper/part-001.json').read_text())
        seg=next(x for x in w['segments'] if x['text'].startswith('Line 6 '))
        seg['end_s']=round(seg['end_s']+0.5,3); seg['words'][-1]['end_s']=round(seg['words'][-1]['end_s']+0.5,3)
        save(d/'whisper/part-001.json',w)
        res=cli('narration-measure','--run',self.run,'--video',1,'--no-delivery')
        m=next(x for x in res['tags_measured'] if x['line']=='L006')
        self.assertEqual(m['basis'],'audio')
        self.assertAlmostEqual(m['gap_s'],1.4,delta=0.08)
        self.assertAlmostEqual(m['excess_s'],0.8,delta=0.1)
        self.assertLess(m['words_gap_s'],1.0)                     # what Whisper's late end alone suggested
        self.assertFalse(any('made no measurable pause' in x for x in res['warnings']))
        c=next(x for x in res['cue_outcomes'] if x['line']=='L006')
        self.assertEqual((c['outcome'],c['planned_s'],c['silence_after']),('achieved',1.4,'L006'))
        vl=json.loads((self.run/'60-voice/video-01/voice-lock.json').read_text()) if (self.run/'60-voice/video-01/voice-lock.json').exists() else {}
        obs=[o for o in ((vl.get('measured') or {}).get('cue_observations') or []) if o.get('line')=='L006']
        if obs:
            self.assertAlmostEqual(obs[-1]['excess_s'],0.8,delta=0.1)

    def test_cue_results_are_judged_with_a_tolerance(self):
        """A performed pause is judged on its length, never its clock time (the user's example: 0.8 s planned, 0.78 s
        that starts half a second later is a success); a delivery cue on whether its line moved the way it asked."""
        core=self.load_core()
        self.assertEqual(core.pause_cue_outcome(0.8,0.78)['outcome'],'achieved')
        self.assertEqual(core.pause_cue_outcome(1.6,0.82)['outcome'],'short')
        self.assertEqual(core.pause_cue_outcome(1.0,1.5)['outcome'],'long')
        self.assertEqual(core.pause_cue_outcome(2.0,2.45)['tolerance_s'],0.5)          # 25 % of a longer silence
        self.assertIsNone(core.pause_cue_outcome(None,0.8))
        self.assertEqual(core.cue_poles('quietly, slowly'),{'volume':'low','tempo':'slow'})
        self.assertEqual(core.cue_poles('curious'),{})
        usual={'speech_level_db':-20.0,'speech_rate_wpm':170.0,'pitch_range_st':9.0}
        q=lambda **kw: core.delivery_cue_outcome('quietly',{**usual,**kw},usual)['outcome']
        self.assertEqual(q(speech_level_db=-22.5),'as_asked')
        self.assertEqual(q(speech_level_db=-20.4),'no_clear_change')
        self.assertEqual(q(speech_level_db=-18.0),'opposite')
        self.assertEqual(core.delivery_cue_outcome('slowly',{**usual,'speech_rate_wpm':150.0},usual)['outcome'],'as_asked')
        self.assertEqual(core.delivery_cue_outcome('deadpan',{**usual,'pitch_range_st':6.5},usual)['outcome'],'as_asked')
        self.assertEqual(core.delivery_cue_outcome('curious',usual,usual)['outcome'],'not_measured')
        self.assertEqual(core.delivery_cue_outcome('quietly',{'speech_level_db':None},usual)['outcome'],'not_measured')

    def test_parts_break_only_at_chapter_turns(self):
        core=self.load_core()
        lines=[{'id':f'L{i:03d}','text':('word '*60).strip()+'.'} for i in range(1,13)]          # ~300 characters each
        beats=[{'id':f'B{k}','line_start':3*k-2,'line_end':3*k} for k in range(1,5)]
        plain=[(p['line_start'],p['line_end']) for p in core.chunks_for_beats(lines,beats,target=700,hard_max=10000)]
        beats[0]['chapter_start']=True; beats[2]['chapter_start']=True
        parts=core.chunks_for_beats(lines,beats,target=700,hard_max=10000)
        self.assertEqual([(p['line_start'],p['line_end']) for p in parts],[(1,6),(7,12)])
        self.assertTrue(all(p['chapter'] for p in parts))
        self.assertNotEqual(plain,[(1,6),(7,12)])                    # size alone would have cut inside a chapter
        # A chapter too long for one request is split between its beats, and says so.
        big=[{'id':f'L{i:03d}','text':('word '*400).strip()+'.'} for i in range(1,13)]          # ~2,000 characters each
        parts=core.chunks_for_beats(big,beats,target=3500,hard_max=10000)
        self.assertTrue(any(p.get('split_inside_chapter') for p in parts))
        self.assertTrue(all(len(p['text'])<=10000 for p in parts))
        self.assertEqual([parts[0]['line_start'],parts[-1]['line_end']],[1,12])

    def test_join_effects_are_listed_not_judged(self):
        core=self.load_core()
        usual={'last_vowel_fall_st':-6.3,'next_reset_st':7.7}
        self.assertEqual(core.seam_boundary_effects({'last_vowel_fall_st':-6.0,'next_reset_st':8.0},usual),[])
        fx=core.seam_boundary_effects({'last_vowel_fall_st':-10.1,'next_reset_st':16.0},usual)
        self.assertEqual(len(fx),2)
        self.assertIn('ending',fx[0]); self.assertIn('fresh beginning',fx[1])
        self.assertEqual(core.seam_boundary_effects({},usual),[])

    def test_dry_run_credits_use_verified_billing(self):
        import math
        self.write_plan()
        (self.run/'logs').mkdir(exist_ok=True)
        with open(self.run/'logs/elevenlabs-ledger.jsonl','a',encoding='utf-8') as f:
            f.write(json.dumps({'kind':'tts','model_id':'eleven_v4','ok':True,'phase':'done','characters':1000,
                                'character_cost_header':400})+'\n')
        save(self.run/'logs/elevenlabs-models.json',{'fetched_at':'2026-11-22T00:00:00+00:00',
                                                      'models':{'eleven_v4':{'model_rates':{'character_cost_multiplier':1.0}}}})
        dry=cli('tts','--run',self.run,'--video',1,'--voice-id','TESTID','--model-id','eleven_v4')
        ce=dry['credit_estimate']
        self.assertEqual((ce['verified_credits_per_character'],ce['verified_requests']),(0.4,1))
        self.assertEqual(ce['expected_credits'],math.ceil(dry['characters_to_record']*0.4))
        self.assertEqual(ce['upper_bound_at_documented_rate'],dry['characters_to_record'])


class AvToolsTests(unittest.TestCase):
    """The measurements on synthetic media whose answers are known in advance."""
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        if str(ROOT/'scripts') not in sys.path:
            sys.path.insert(0, str(ROOT/'scripts'))
        import av_tools
        self.av = av_tools

    def frames(self):
        import numpy as np, cv2
        h, w = 180, 320
        a = np.full((h, w, 3), (40, 40, 200), np.uint8); cv2.circle(a, (160, 90), 50, (200, 60, 30), -1)
        b = np.full((h, w, 3), (40, 170, 40), np.uint8); cv2.rectangle(b, (60, 40), (260, 140), (0, 230, 230), -1)
        grad = np.tile(np.linspace(30, 220, w, dtype=np.uint8), (h, 1))
        c = cv2.merge([grad, (grad * 0.6).astype(np.uint8), (255 - grad)]); cv2.circle(c, (160, 90), 45, (250, 250, 250), -1)

        def zoom(img, s):
            ch, cw = int(h / s), int(w / s)
            y0, x0 = (h - ch) // 2, (w - cw) // 2
            return cv2.resize(img[y0:y0 + ch, x0:x0 + cw], (w, h), interpolation=cv2.INTER_LINEAR)
        seq = [a] * 10 + [b] * 10
        seq += [cv2.addWeighted(b, 1 - k / 5, c, k / 5, 0) for k in range(1, 6)]   # a dissolve into C
        seq += [c] * 10
        seq += [zoom(c, 1 + 0.03 * k) for k in range(1, 21)]                       # a slow push-in
        last = seq[-1]
        seq += [np.full((h, w, 3), 255, np.uint8), last] + [last] * 8               # a flash
        seq += [a] * 15                                                              # back to the first picture
        out = []
        for i, img in enumerate(seq):
            p = self.dir / f'{i:04d}.png'
            cv2.imwrite(str(p), img)
            out.append((round(i * 0.2, 3), p))
        return out

    def test_picture_cuts_transitions_motion_flash_and_returns(self):
        feats = self.av.frame_features(self.frames())
        shots, kinds, _ = self.av.segment_shots(feats)
        self.assertEqual([(s['start_s'], s['begins_with']) for s in shots],
                         [(0.0, 'start'), (2.0, 'cut'), (4.4, 'transition'), (13.0, 'cut')])
        self.assertEqual(shots[3].get('same_picture_as_shot'), 1)        # A came back after 11 s
        self.assertIn('flash', kinds)                                     # the white flash is not a cut
        self.assertGreater(shots[2]['motion_share'], 0.3)                 # the push-in is motion inside a shot
        self.assertEqual(shots[0]['motion_share'], 0.0)

    def one_fps_frames(self, zoom_per_s=0.08):
        import numpy as np, cv2
        h, w = 180, 320
        def pic(bg, shape):
            im = np.full((h, w, 3), bg, np.uint8); shape(im); return im
        a = pic((40, 40, 200), lambda im: cv2.circle(im, (160, 90), 50, (200, 60, 30), -1))
        b = pic((40, 170, 40), lambda im: cv2.rectangle(im, (60, 40), (260, 140), (0, 230, 230), -1))
        c = pic((200, 200, 40), lambda im: cv2.circle(im, (80, 60), 40, (20, 20, 20), -1))
        d = pic((120, 20, 120), lambda im: cv2.rectangle(im, (20, 100), (300, 170), (240, 240, 240), -1))
        e = pic((20, 90, 160), lambda im: cv2.circle(im, (240, 120), 45, (0, 255, 255), -1))
        grad = np.tile(np.linspace(30, 220, w, dtype=np.uint8), (h, 1))
        f = cv2.merge([grad, (grad * 0.6).astype(np.uint8), (255 - grad)]); cv2.circle(f, (160, 90), 45, (250, 250, 250), -1)
        def zoom(img, s):
            ch, cw = int(h / s), int(w / s); y0, x0 = (h - ch) // 2, (w - cw) // 2
            return cv2.resize(img[y0:y0 + ch, x0:x0 + cw], (w, h), interpolation=cv2.INTER_LINEAR)
        seq = [a] * 4 + [b] * 3                      # a cut at 4 s
        seq += [c, d] + [e] * 3                       # two pictures of one second each: a quick series of cuts
        seq += [cv2.addWeighted(e, .5, f, .5, 0)] + [f] * 3      # a dissolve, caught in one sample
        seq += [zoom(f, 1 + zoom_per_s * k) for k in range(1, 7)]  # a push-in, six seconds
        seq += [a] * 3                                # back to the first picture
        out = []
        for i, img in enumerate(seq):
            p = self.dir / f'one-{i:04d}.png'; cv2.imwrite(str(p), img); out.append((float(i), p))
        return out

    def two_fps_frames(self, zoom_per_s=0.08):
        import numpy as np, cv2
        h, w = 180, 320
        def pic(bg, shape):
            im = np.full((h, w, 3), bg, np.uint8); shape(im); return im
        a = pic((40, 40, 200), lambda im: cv2.circle(im, (160, 90), 50, (200, 60, 30), -1))
        b = pic((40, 170, 40), lambda im: cv2.rectangle(im, (60, 40), (260, 140), (0, 230, 230), -1))
        c = pic((200, 200, 40), lambda im: cv2.circle(im, (80, 60), 40, (20, 20, 20), -1))
        d = pic((120, 20, 120), lambda im: cv2.rectangle(im, (20, 100), (300, 170), (240, 240, 240), -1))
        e = pic((20, 90, 160), lambda im: cv2.circle(im, (240, 120), 45, (0, 255, 255), -1))
        grad = np.tile(np.linspace(30, 220, w, dtype=np.uint8), (h, 1))
        f = cv2.merge([grad, (grad * 0.6).astype(np.uint8), (255 - grad)]); cv2.circle(f, (160, 90), 45, (250, 250, 250), -1)
        def zoom(img, s):
            ch, cw = int(h / s), int(w / s); y0, x0 = (h - ch) // 2, (w - cw) // 2
            return cv2.resize(img[y0:y0 + ch, x0:x0 + cw], (w, h), interpolation=cv2.INTER_LINEAR)
        seq = [a] * 8 + [b] * 6                       # a cut at 4 s
        seq += [c, d] + [e] * 6                       # two pictures of half a second each: a quick series of cuts
        seq += [cv2.addWeighted(e, .5, f, .5, 0)] + [f] * 6       # a dissolve, caught in one sample
        seq += [zoom(f, 1 + zoom_per_s * 0.5 * k) for k in range(1, 13)]   # a push-in, six seconds
        seq += [a] * 6                                # back to the first picture
        out = []
        for i, img in enumerate(seq):
            p = self.dir / f'two-{i:04d}.png'; cv2.imwrite(str(p), img); out.append((i * 0.5, p))
        return out

    def test_two_frames_per_second_reads_the_same_edits(self):
        feats = self.av.frame_features(self.two_fps_frames())
        shots, kinds, _ = self.av.segment_shots(feats)
        self.assertEqual([(s['start_s'], s['begins_with']) for s in shots],
                         [(0.0, 'start'), (4.0, 'cut'), (7.0, 'cut'), (7.5, 'cut'), (8.0, 'cut'), (11.5, 'transition'),
                          (20.5, 'cut')])
        self.assertEqual(shots[-1].get('same_picture_as_shot'), 1)
        self.assertGreater(shots[5]['motion_share'], 0.5)                  # the push-in moves inside its shot
        self.assertEqual([self.av.transition_pairs(0.5)], [3])
        self.assertAlmostEqual(self.av.motion_diff(0.5), 1.19, delta=0.01)
        slow = self.av.segment_shots(self.av.frame_features(self.two_fps_frames(zoom_per_s=0.03)))[0]
        self.assertEqual(slow[5]['motion_share'], 0.0)                     # 3 % a second reads as still, as at 5 fps
        # what the samples cannot settle is listed for a closer look: the quick series and the dissolve
        cands = self.av.inspect_candidates(feats, kinds, shots)
        self.assertEqual([(c['from_s'], c['to_s']) for c in cands], [(6.5, 8.0), (10.5, 11.5)])
        self.assertIn('cut series', cands[0]['why'])
        self.assertEqual(cands[1]['why'], 'transition')
        prof = self.av.profile('two', 25.0, self.two_fps_frames(), None, [], sampler=self.av.SAMPLER)
        self.assertEqual((prof['sampled_fps'], prof['sampler'], len(prof['inspect_candidates'])), (2.0, 'pts-v1', 2))

    def test_one_frame_per_second_reads_the_same_edits(self):
        feats = self.av.frame_features(self.one_fps_frames())
        shots, kinds, _ = self.av.segment_shots(feats)
        self.assertEqual([(s['start_s'], s['begins_with']) for s in shots],
                         [(0.0, 'start'), (4.0, 'cut'), (7.0, 'cut'), (8.0, 'cut'), (9.0, 'cut'), (13.0, 'transition'),
                          (22.0, 'cut')])
        self.assertEqual(shots[-1].get('same_picture_as_shot'), 1)
        self.assertGreater(shots[5]['motion_share'], 0.5)                  # the push-in moves inside its shot
        # the same definitions at any rate: a transition lasts up to 1.6 s, a move is a speed of change
        self.assertEqual([self.av.transition_pairs(1 / r) for r in (5, 1)], [8, 2])
        self.assertEqual(self.av.motion_diff(0.2), 0.6)
        self.assertAlmostEqual(self.av.motion_diff(1.0), 2.0, delta=0.01)
        slow = self.av.segment_shots(self.av.frame_features(self.one_fps_frames(zoom_per_s=0.03)))[0]
        self.assertEqual(slow[5]['motion_share'], 0.0)                     # 3 % a second reads as still, as at 5 fps
        prof = self.av.profile('one', 25.0, self.one_fps_frames(), None, [])
        self.assertEqual((prof['sampled_fps'], prof['summary']['picture']['sampled_fps']), (1.0, 1.0))
        self.assertEqual(prof['thresholds']['transition_max_frame_pairs'], 2)

    def wav_and_words(self):
        import numpy as np, soundfile as sf
        sr = 16000
        y = np.zeros(int(18 * sr), np.float32)
        rng = np.random.default_rng(7)

        def tone(f0, dur, amp):
            t = np.arange(int(dur * sr)) / sr
            return (amp * (np.sin(2 * np.pi * f0 * t) + .5 * np.sin(4 * np.pi * f0 * t) + .25 * np.sin(6 * np.pi * f0 * t)) / 1.75).astype(np.float32)
        words, t = [], 0.2
        for i in range(12):                                  # flat: one pitch, one level, short gaps
            seg = tone(120, 0.4, 0.5); y[int(t * sr):int(t * sr) + len(seg)] = seg
            words.append({'start_s': round(t, 3), 'end_s': round(t + 0.4, 3), 'text': f' flat{i}'}); t += 0.5
        t = 7.8                                              # 1.7 s of silence first
        f0s = [100, 170, 110, 190, 105, 180, 115, 200, 100, 175, 120, 185]
        for i in range(12):                                  # expressive: pitch and level move; a quiet bed in the gaps
            seg = tone(f0s[i], 0.35, [0.15, 0.8][i % 2]); y[int(t * sr):int(t * sr) + len(seg)] = seg
            words.append({'start_s': round(t, 3), 'end_s': round(t + 0.35, 3), 'text': f' move{i}'})
            g0, g1 = int((t + 0.35) * sr), int((t + 0.8) * sr)
            y[g0:g1] = (rng.uniform(-0.05, 0.05, g1 - g0)).astype(np.float32)
            t += 0.8
        wav = self.dir / 'voice.wav'
        sf.write(str(wav), y, sr)
        return wav, words

    def test_narration_delivery_and_the_level_under_the_voice(self):
        wav, words = self.wav_and_words()
        audio = self.av.audio_features(wav, words)
        flat = self.av.span_stats(words, audio, 0, 6.2)
        moving = self.av.span_stats(words, audio, 7.8, 18)
        self.assertLess(flat['pitch_range_st'], 1.0)
        self.assertGreater(moving['pitch_range_st'], 6.0)
        self.assertLess(flat['loudness_contrast_db'], 1.0)
        self.assertGreater(moving['loudness_contrast_db'], 3.0)
        silent = [g['rel_db'] for g in audio['gaps'] if g['start_s'] < 7]
        bed = [g['rel_db'] for g in audio['gaps'] if g['start_s'] > 7]
        self.assertTrue(silent and bed)
        self.assertLess(max(silent), -60)
        self.assertGreater(min(bed), -40)
        # One yardstick: the narration-only delivery and a full profile read the same numbers.
        prof = self.av.profile('x', audio['duration_s'], None, wav, words)
        self.assertEqual(prof['summary']['narration'], self.av.delivery('x', wav, words)['summary'])

    def test_watch_sheet_shows_frames_with_their_words(self):
        from PIL import Image
        frames = self.frames()
        words = [{'start_s': 0.5 + i, 'end_s': 0.9 + i, 'text': f' w{i}'} for i in range(15)]
        prof = self.av.profile('demo', 16.0, frames, None, words, sheets_dir=self.dir / 'sheets')
        self.assertEqual(len(prof['sheets']), 1)
        with Image.open(prof['sheets'][0]) as im:
            self.assertEqual(im.size, (4 * 320, 34 + 3 * (180 + 82)))
        self.assertIn('w0', prof['windows'][0]['said'])


class WhisperGpuTests(unittest.TestCase):
    """Whisper medium on the GPU through the pipeline's own code and interpreter, on real speech (Windows' built-in
    voice, offline, no credits). A PC without a working GPU fails these tests: the pipeline needs one."""
    SENTENCE = 'The river froze before the first patrol came back. Seven trucks waited at the bridge until morning.'

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.dir = Path(cls.tmp.name)
        cls.wav = cls.dir / 'speech.wav'
        ps = shutil.which('powershell.exe') or shutil.which('powershell')
        if not ps:
            raise unittest.SkipTest('no Windows speech voice to make the test sentence')
        cmd = ("Add-Type -AssemblyName System.Speech; $s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
               f"$s.SetOutputToWaveFile('{cls.wav}'); $s.Speak('{cls.SENTENCE}'); $s.Dispose()")
        subprocess.run([ps, '-NoProfile', '-Command', cmd], check=True, capture_output=True)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    @staticmethod
    def words_of(text):
        import re
        return re.findall(r"[a-z]+", text.lower())

    def test_the_production_interpreter_runs_whisper_medium_on_the_gpu(self):
        py = shutil.which('python')
        self.assertTrue(py and os.path.samefile(py, sys.executable), (py, sys.executable))   # the one create-video runs
        r = subprocess.run([py, str(TOOL), 'doctor', '--whisper', '--file', str(self.wav)], capture_output=True,
                           text=True, encoding='utf-8', errors='replace')
        out = json.loads(r.stdout)
        self.assertEqual(r.returncode, 0, out)
        w, f = out['checks']['whisper'], out['checks']['whisper_file']
        self.assertEqual((w['model'], w['device'], w['compute_type'], f['device']), ('medium', 'cuda', 'float16', 'cuda'))
        self.assertTrue(w['gpu'])
        self.assertEqual(self.words_of(f['first_words']), self.words_of(self.SENTENCE))
        self.assertGreater(f['realtime_x'], 1.0)

    def test_word_times_from_the_gpu_are_in_order_and_inside_the_audio(self):
        spec = importlib.util.spec_from_file_location('static_core_gpu', TOOL)
        core = importlib.util.module_from_spec(spec); spec.loader.exec_module(core)
        out = self.dir / 'transcript.json'
        core.transcribe(self.wav, out, 'medium', 'cuda', 'float16')
        tj = json.loads(out.read_text(encoding='utf-8'))
        self.assertEqual((tj['engine']['device'], tj['engine']['compute_type'], tj['model']), ('cuda', 'float16', 'medium'))
        words = [w for s in tj['segments'] for w in s['words']]
        self.assertEqual(self.words_of(' '.join(w['text'] for w in words)), self.words_of(self.SENTENCE))
        starts = [w['start_s'] for w in words]
        self.assertEqual(starts, sorted(starts))
        self.assertTrue(all(0 <= w['start_s'] <= w['end_s'] <= tj['duration_s'] + 0.05 for w in words))
        self.assertLess(starts[0], 1.0)
        for s in tj['segments']:
            self.assertLessEqual(s['start_s'], s['words'][0]['start_s'] + 0.05)
            self.assertGreaterEqual(s['end_s'] + 0.05, s['words'][-1]['end_s'])

    def test_no_gpu_stops_with_its_cause_and_never_uses_the_cpu(self):
        hidden = {**os.environ, 'CUDA_VISIBLE_DEVICES': '-1'}
        r = subprocess.run([sys.executable, str(TOOL), 'doctor', '--whisper'], capture_output=True, text=True,
                           encoding='utf-8', errors='replace', env=hidden)
        self.assertEqual(r.returncode, 2)
        err = json.loads(r.stdout)['error']
        self.assertIn('sees no CUDA device', err)
        self.assertIn('Nothing was transcribed', err)
        # The reference-processing stage: the same stop, and no transcript written.
        refs = self.dir / 'refs'; refs.mkdir(exist_ok=True)
        subprocess.run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', '-f', 'lavfi', '-i', 'color=c=blue:s=64x36:r=10',
                        '-i', str(self.wav), '-t', '3', '-shortest', '-pix_fmt', 'yuv420p', '-c:a', 'aac',
                        str(refs / 'talk.mp4')], check=True)
        run = Path(cli('init', '--references', refs, '--workspace', self.dir / 'runs', '--slug', 'gpu')['run'])
        cli('scan', '--run', run)
        r = subprocess.run([sys.executable, str(TOOL), 'prepare', '--run', str(run), '--ids', 'V001'], capture_output=True,
                           text=True, encoding='utf-8', errors='replace', env=hidden)
        self.assertEqual(r.returncode, 2)
        self.assertIn('sees no CUDA device', json.loads(r.stdout)['failed'][0]['error'])
        self.assertFalse((run / '10-media/V001/transcript.json').exists())
        self.assertTrue((run / '10-media/V001/frame-index.json').is_file())              # the frames were still made
        # The CPU only on the user's explicit word; another model never.
        r = subprocess.run([sys.executable, str(TOOL), 'prepare', '--run', str(run), '--ids', 'V001', '--device', 'cpu'],
                           capture_output=True, text=True, encoding='utf-8', errors='replace')
        self.assertEqual(r.returncode, 2)
        self.assertIn('explicitly says so', json.loads(r.stdout)['error'])
        r = subprocess.run([sys.executable, str(TOOL), 'prepare', '--run', str(run), '--whisper-model', 'small'],
                           capture_output=True, text=True, encoding='utf-8', errors='replace')
        self.assertEqual(r.returncode, 2)
        self.assertIn('invalid choice', r.stderr)
        spec = importlib.util.spec_from_file_location('static_core_cpu', TOOL)
        core = importlib.util.module_from_spec(spec); spec.loader.exec_module(core)
        seen = []
        def fake(path, outpath, *a):
            seen.append(a)
            Path(outpath).write_text(json.dumps({'status': 'transcribed', 'segments': []}), encoding='utf-8')
            Path(outpath).with_suffix('.txt').write_text('', encoding='utf-8')
            return 0
        with mock.patch.object(core, 'transcribe', side_effect=fake), mock.patch.object(sys, 'argv', [
                'static_core.py', 'prepare', '--run', str(run), '--ids', 'V001', '--device', 'cpu',
                '--cpu-approved', 'the user said: use the CPU for this run']), \
                mock.patch('sys.stdout', new_callable=io.StringIO):
            try:
                core.main()
            except SystemExit as exc:
                self.assertEqual(exc.code, 0)
        self.assertEqual(seen, [('medium', 'cpu', 'int8')])
        self.assertEqual(core._CPU_APPROVAL, 'the user said: use the CPU for this run')


class TimelineWriteTests(unittest.TestCase):
    """timeline-write: timeline.json from the saved CapCut project, each clip traced, nothing guessed (manual 05)."""

    def test_clips_traced_to_shots_stills_beds_and_named_sounds(self):
        with tempfile.TemporaryDirectory() as td:
            rd = Path(td)/'run'
            vis = rd/'60-visuals/video-01'
            (vis/'stills').mkdir(parents=True)
            for sid in ('S001', 'S002'):
                (vis/'stills'/f'{sid}.png').write_bytes(b'png')
            save(rd/'state.json', {'schema': 'static-youtube-longform-v1', 'run': 'r'})
            save(vis/'shot-plan.json', {'shots': [{'id': 'S001', 'beat_id': 'B01', 'new_thing': 'the house'},
                                                  {'id': 'S002', 'beat_id': 'B01', 'new_thing': 'the message'},
                                                  {'id': 'S003', 'beat_id': 'B02', 'reuses': 'S001', 'new_thing': 'the house again'}]})
            narr = rd/'50-audio/video-01/narration-edit.wav'; narr.parent.mkdir(parents=True); narr.write_bytes(b'wav')
            bed = rd/'70-edit/video-01/music/M1.wav'; bed.parent.mkdir(parents=True); bed.write_bytes(b'wav')
            tap = rd/'50-audio/sfx/tap.wav'; tap.parent.mkdir(parents=True); tap.write_bytes(b'wav')
            save(rd/'70-edit/video-01/edit-plan.json', {'narration_for_edit': {'file': str(narr)},
                 'shots': [{'id': 'S001', 'beat_id': 'B01', 'start_s': 0.0, 'end_s': 4.0},
                           {'id': 'S002', 'beat_id': 'B01', 'start_s': 4.0, 'end_s': 8.0},
                           {'id': 'S003', 'beat_id': 'B02', 'start_s': 8.0, 'end_s': 12.0}]})
            save(rd/'70-edit/video-01/music-provenance.json',
                 {'tracks': {os.path.normcase(str(bed.resolve())): {'beats': ['B01', 'B02']}}})
            us = lambda a, b: {'start': int(a * 1e6), 'duration': int((b - a) * 1e6)}
            draft = Path(td)/'draft'
            save(draft/'draft_content.json', {'canvas_config': {'width': 1920, 'height': 1080}, 'fps': 30,
                 'materials': {'videos': [{'id': 'v1', 'path': str(vis/'stills/S001.png').replace(chr(92), '/')},
                                          {'id': 'v2', 'path': str(vis/'stills/S002.png')},
                                          {'id': 'v3', 'path': str(vis/'stills/S002.png')}],
                               'audios': [{'id': 'a1', 'path': str(narr)}, {'id': 'a2', 'path': str(bed)},
                                          {'id': 'a3', 'path': str(tap)}, {'id': 'a4', 'path': str(Path(td)/'stray.wav')}]},
                 'tracks': [{'type': 'video', 'segments': [
                                {'id': 's1', 'material_id': 'v1', 'target_timerange': us(0, 4), 'source_timerange': us(0, 4)},
                                {'id': 's2', 'material_id': 'v2', 'target_timerange': us(4, 8), 'source_timerange': us(0, 4)},
                                {'id': 's3', 'material_id': 'v3', 'target_timerange': us(8, 12), 'source_timerange': us(0, 4)}]},
                            {'type': 'audio', 'segments': [
                                {'id': 'n', 'material_id': 'a1', 'target_timerange': us(0, 12), 'source_timerange': us(0, 12), 'speed': 1},
                                {'id': 'm', 'material_id': 'a2', 'target_timerange': us(1, 11), 'source_timerange': us(0, 10)},
                                {'id': 't', 'material_id': 'a3', 'target_timerange': us(2, 3), 'source_timerange': us(0, 1)},
                                {'id': 'x', 'material_id': 'a4', 'target_timerange': us(5, 6), 'source_timerange': us(0, 1)}]}]})
            sounds = Path(td)/'sounds.json'
            save(sounds, {'tap.wav': {'kind': 'sfx', 'beats': ['B01'], 'purpose': 'the key'}})
            out = cli('timeline-write', '--run', rd, '--video', 1, '--draft', draft, '--sounds', sounds, expected=2)
            tl = json.loads((rd/'70-edit/video-01/timeline.json').read_text(encoding='utf-8'))
            self.assertEqual([v['shot_id'] for v in tl['visual_segments']], ['S001', 'S002', 'S003'])
            kinds = [a['kind'] for a in tl['audio_tracks']]
            self.assertEqual(kinds, ['narration', 'music', 'sfx'])
            self.assertEqual(tl['audio_tracks'][1]['beats'], ['B01', 'B02'])
            self.assertEqual(tl['capcut_draft'], str(draft))
            # the callback S003 shows S002's still instead of S001's, and a sound nobody named: both reported, not guessed
            self.assertTrue(any(p.startswith('S003: the clip shows') for p in out['problems']), out['problems'])
            self.assertTrue(any('stray.wav' in p for p in out['problems']), out['problems'])


class SoundPlacementTracingTests(unittest.TestCase):
    """One sound file placed at several moments (2026-11-25): each clip is traced to its own placement by its start."""

    def test_each_clip_of_a_reused_sound_is_its_own_placement(self):
        with tempfile.TemporaryDirectory() as td:
            rd = Path(td)/'run'
            vis = rd/'60-visuals/video-01'
            (vis/'stills').mkdir(parents=True)
            (vis/'stills'/'S001.png').write_bytes(b'png')
            save(rd/'state.json', {'schema': 'static-youtube-longform-v1', 'run': 'r'})
            save(vis/'shot-plan.json', {'shots': [{'id': 'S001', 'beat_id': 'B01', 'new_thing': 'the house'}]})
            narr = rd/'50-audio/video-01/narration-edit.wav'; narr.parent.mkdir(parents=True); narr.write_bytes(b'wav')
            tick = rd/'50-audio/sfx/tick.wav'; tick.parent.mkdir(parents=True); tick.write_bytes(b'wav')
            save(rd/'70-edit/video-01/edit-plan.json', {'narration_for_edit': {'file': str(narr)},
                 'shots': [{'id': 'S001', 'beat_id': 'B01', 'start_s': 0.0, 'end_s': 12.0}]})
            us = lambda a, b: {'start': int(a * 1e6), 'duration': int((b - a) * 1e6)}
            draft = Path(td)/'draft'
            save(draft/'draft_content.json', {'canvas_config': {'width': 1920, 'height': 1080}, 'fps': 30,
                 'materials': {'videos': [{'id': 'v1', 'path': str(vis/'stills/S001.png')}],
                               'audios': [{'id': 'a1', 'path': str(narr)}, {'id': 'a2', 'path': str(tick)}]},
                 'tracks': [{'type': 'video', 'segments': [
                                {'id': 's1', 'material_id': 'v1', 'target_timerange': us(0, 12), 'source_timerange': us(0, 12)}]},
                            {'type': 'audio', 'segments': [
                                {'id': 'n', 'material_id': 'a1', 'target_timerange': us(0, 12), 'source_timerange': us(0, 12)},
                                {'id': 't1', 'material_id': 'a2', 'target_timerange': us(2.01, 2.5), 'source_timerange': us(0, 0.49)},
                                {'id': 't2', 'material_id': 'a2', 'target_timerange': us(9, 9.5), 'source_timerange': us(0, 0.5)},
                                {'id': 't3', 'material_id': 'a2', 'target_timerange': us(6, 6.5), 'source_timerange': us(0, 0.5)}]}]})
            sounds = Path(td)/'sounds.json'
            save(sounds, {'tick.wav': {'kind': 'sfx', 'beats': ['B01', 'B02'], 'purpose': 'the first tick', 'placements': [
                {'start_s': 2.0, 'end_s': 2.5, 'kind': 'sfx', 'beats': ['B01'], 'purpose': 'the first tick'},
                {'start_s': 9.0, 'end_s': 9.5, 'kind': 'sfx', 'beats': ['B02'], 'purpose': 'the tick comes back'}]}})
            out = cli('timeline-write', '--run', rd, '--video', 1, '--draft', draft, '--sounds', sounds, expected=2)
            tl = json.loads((rd/'70-edit/video-01/timeline.json').read_text(encoding='utf-8'))
            ticks = [(a['start_s'], a['beats'], a['purpose']) for a in tl['audio_tracks'] if a['kind'] == 'sfx']
            # the clip CapCut snapped to 2.01 s is still the first placement (within one frame)
            self.assertEqual(ticks, [(2.01, ['B01'], 'the first tick'), (9.0, ['B02'], 'the tick comes back')])
            # a clip of the file where no placement starts is reported, never given another placement's beats
            self.assertTrue(any('at 6.0 s matches none of the placements' in p for p in out['problems']), out['problems'])


class ExportBindingTests(unittest.TestCase):
    """An export is held to the CapCut project it was made from (remediation 2026-11-24): timeline-check records what
    the saved project shows; export-check holds the export to it and records the file by its full sha256; release-check
    needs that record for the exact file, the master, and the project unchanged since."""

    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location('static_studio_core_eb', TOOL)
        cls.core = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.core)

    def ff(self, *args):
        subprocess.run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', *map(str, args)], check=True)

    def still(self, path, seed):
        import numpy as np, cv2
        rng = np.random.default_rng(seed)
        img = np.full((1080, 1920, 3), 235, np.uint8)
        for _ in range(60):         # a picture with plenty of corners: keypoints to find it again
            x, y = int(rng.integers(0, 1800)), int(rng.integers(0, 980))
            col = tuple(int(c) for c in rng.integers(0, 200, 3))
            if rng.random() < 0.5:
                cv2.rectangle(img, (x, y), (x + int(rng.integers(30, 220)), y + int(rng.integers(30, 160))), col, -1)
            else:
                cv2.circle(img, (x, y), int(rng.integers(15, 90)), col, int(rng.integers(3, 12)))
        cv2.imencode('.png', img)[1].tofile(str(path))

    def export(self, out, order, size='1920x1080', black_at=None):
        """An mp4 of the stills in `order`, 4 s each, with the narration as its sound (and, optionally, 1.5 s of black)."""
        w, h = size.split('x')
        parts = []
        for i, f in enumerate(order):
            seg = self.td / f'seg{i}-{out.stem}.mp4'
            self.ff('-loop', 1, '-t', 4, '-i', f, '-vf', f'scale={w}:{h},fps=30,format=yuv420p', '-c:v', 'libx264',
                    '-preset', 'ultrafast', seg)
            parts.append(seg)
        lst = self.td / f'list-{out.stem}.txt'
        lst.write_text(''.join(f"file '{p.as_posix()}'\n" for p in parts), encoding='utf-8')
        vf = (f'drawbox=enable=between(t\\,{black_at}\\,{black_at + 1.5}):x=0:y=0:w=iw:h=ih:color=black:t=fill'
              if black_at is not None else 'null')
        self.ff('-f', 'concat', '-safe', 0, '-i', lst, '-i', self.narr, '-vf', vf, '-c:v', 'libx264', '-preset',
                'ultrafast', '-c:a', 'aac', '-shortest', out)
        return out

    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.td = Path(self._t.name)
        rd = self.rd = self.td / 'run'
        vis = rd / '60-visuals/video-01'
        (vis / 'stills').mkdir(parents=True)
        self.stills = []
        for i, sid in enumerate(('S001', 'S002', 'S003')):
            p = vis / 'stills' / f'{sid}.png'
            self.still(p, 11 + i)
            self.stills.append(p)
        save(rd / 'state.json', {'schema': self.core.SCHEMA, 'run_id': 'r',
                                 'format': {'width': 1920, 'height': 1080, 'fps': 30}})
        save(vis / 'shot-plan.json', {'shots': [{'id': f'S00{i}', 'beat_id': 'B01', 'new_thing': 'a new thing here'}
                                                for i in (1, 2, 3)]})
        save(rd / '40-plans/video-01/length-lock.json', {'target_length_s': 12, 'tolerance_export_pct': 0.025})
        self.narr = rd / '50-audio/video-01/narration-edit.wav'
        self.narr.parent.mkdir(parents=True)
        # a voice-like sound: bursts of tone with short gaps, 12 s (the narration_in_mix envelope needs speech-like shape)
        self.ff('-f', 'lavfi', '-i', 'sine=frequency=220:sample_rate=44100:duration=12', '-af',
                "volume='if(lt(mod(t,1.2),0.9),1,0.02)':eval=frame", '-ac', 1, self.narr)
        self.plan = {'narration_for_edit': {'file': str(self.narr)}, 'pauses': [],
                     'shots': [{'id': f'S00{i}', 'beat_id': 'B01', 'start_s': (i - 1) * 4.0, 'end_s': i * 4.0}
                               for i in (1, 2, 3)]}
        save(rd / '70-edit/video-01/edit-plan.json', self.plan)
        us = lambda a, b: {'start': int(a * 1e6), 'duration': int((b - a) * 1e6)}
        self.draft = self.td / 'draft'
        self.content = {'canvas_config': {'width': 1920, 'height': 1080}, 'fps': 30,
            'materials': {'videos': [{'id': f'v{i}', 'path': str(p).replace(chr(92), '/')} for i, p in enumerate(self.stills, 1)],
                          'audios': [{'id': 'a1', 'path': str(self.narr)}],
                          'texts': [{'id': 't1', 'content': '{"text":"first words"}'}]},
            'tracks': [{'type': 'video', 'segments': [{'id': f's{i}', 'material_id': f'v{i}', 'target_timerange': us((i - 1) * 4, i * 4),
                                                       'source_timerange': us(0, 4)} for i in (1, 2, 3)]},
                       {'type': 'audio', 'segments': [{'id': 'n', 'material_id': 'a1', 'target_timerange': us(0, 12),
                                                       'source_timerange': us(0, 12), 'speed': 1}]},
                       {'type': 'text', 'segments': [{'id': 'tx', 'material_id': 't1', 'target_timerange': us(0.5, 2)}]}]}
        save(self.draft / 'draft_content.json', self.content)
        cli('timeline-write', '--run', rd, '--video', 1, '--draft', self.draft)
        # timeline-check's record of the checked project (here written as a passed check would write it)
        snap = self.core.project_snapshot(rd, 1, self.draft)
        save(self.core.timeline_check_path(rd, 1), {'checked_at': self.core.now(), 'draft': str(self.draft),
                                                    'snapshot_sha256': self.core.canonical_sha(snap), 'snapshot': snap})

    def tearDown(self):
        self._t.cleanup()

    def issues(self, f, deep=True):
        with mock.patch('sys.stdout', new_callable=io.StringIO):
            return self.core.export_facts(self.rd, 1, f, deep=deep)

    def test_a_snapshot_ignores_capcuts_frame_snapping_but_not_a_real_change(self):
        a = self.core.project_snapshot(self.rd, 1, self.draft)
        c = json.loads(json.dumps(self.content))
        c['tracks'][0]['segments'][1]['target_timerange']['start'] += 30000          # a CapCut re-save: 0.03 s
        save(self.draft / 'draft_content.json', c)
        self.assertEqual(self.core.project_changes(a, self.core.project_snapshot(self.rd, 1, self.draft)), [])
        # the real CapCut desktop re-saves a project it opened with its frame rate as 30.0 (2026-11-24): the same project
        c['fps'] = 30.0
        save(self.draft / 'draft_content.json', c)
        self.assertEqual(self.core.project_changes(a, self.core.project_snapshot(self.rd, 1, self.draft)), [])
        c['fps'] = 25
        save(self.draft / 'draft_content.json', c)
        self.assertEqual(self.core.project_changes(a, self.core.project_snapshot(self.rd, 1, self.draft)), ['fps 30 -> 25'])
        c['fps'] = 30
        c['tracks'][0]['segments'][0]['material_id'], c['tracks'][0]['segments'][1]['material_id'] = 'v2', 'v1'
        save(self.draft / 'draft_content.json', c)
        self.assertTrue(self.core.project_changes(a, self.core.project_snapshot(self.rd, 1, self.draft)))
        c = json.loads(json.dumps(self.content)); c['materials']['texts'][0]['content'] = '{"text":"other words"}'
        save(self.draft / 'draft_content.json', c)
        self.assertTrue(any(x.startswith('texts 1') for x in
                            self.core.project_changes(a, self.core.project_snapshot(self.rd, 1, self.draft))))

    def test_the_export_is_held_to_its_checked_project(self):
        good = self.export(self.td / 'good.mp4', self.stills)
        res = self.issues(good)
        mine = [x for x in res['issues'] if not x.startswith('audio_gate')]
        self.assertEqual(mine, [], res['issues'])
        self.assertEqual(res['pictures']['found'], 3)
        self.assertEqual(res['narration_in_export']['weak_windows'], [])
        # the project changed after its check: the export no longer answers for it
        c = json.loads(json.dumps(self.content))
        c['tracks'][0]['segments'][0]['material_id'], c['tracks'][0]['segments'][1]['material_id'] = 'v2', 'v1'
        save(self.draft / 'draft_content.json', c)
        self.assertTrue(any(x.startswith('project_changed_since_its_timeline_check') for x in self.issues(good, deep=False)['issues']))
        save(self.draft / 'draft_content.json', self.content)
        # an export whose pictures are in another order than the checked project
        wrong = self.export(self.td / 'wrong.mp4', [self.stills[1], self.stills[0], self.stills[2]])
        self.assertTrue(any(x.startswith('export_shows_another_picture_than_the_project_at') for x in self.issues(wrong)['issues']))
        # the run's size, exactly (a smaller review copy is not the master)
        small = self.export(self.td / 'small.mp4', self.stills, size='1280x720')
        self.assertIn('export_size_1280x720_is_not_the_runs_1920x1080', self.issues(small, deep=False)['issues'])

    def test_black_or_silence_blocks_unless_the_plan_holds_it(self):
        dark = self.export(self.td / 'dark.mp4', self.stills, black_at=5.0)
        self.assertTrue(any(x.startswith('export_black_') for x in self.issues(dark)['issues']))
        save(self.core.planned_blanks_path(self.rd, 1),
             {'blanks': [{'from_s': 4.9, 'to_s': 6.6, 'kind': 'black', 'why': 'a deliberate cut to black before the turn'}]})
        self.assertFalse(any(x.startswith('export_black_') for x in self.issues(dark)['issues']))
        rows = ['[silencedetect @ 0] silence_start: 3.0', '[silencedetect @ 0] silence_end: 6.0 | silence_duration: 3.0']
        self.assertEqual(self.core._blank_spans(rows, 'silence', 12), [(3.0, 6.0)])
        self.assertEqual(self.core._blank_spans(['[silencedetect] silence_start: 10.5'], 'silence', 12), [(10.5, 12.0)])

    def test_release_needs_this_exact_file_deep_checked_and_mastered(self):
        good = self.export(self.td / 'good.mp4', self.stills)
        rel = cli('release-check', '--run', self.rd, '--video', 1, '--file', good, expected=2)['issues']
        self.assertIn('export:not_checked_as_this_exact_file:run_export-check_--deep_on_it', rel)
        self.assertIn('export:not_mastered:run_master-sound_and_release_the_mastered_file', rel)
        cli('export-check', '--run', self.rd, '--video', 1, '--file', good, '--deep', expected=2)   # other gates fail here
        prov = json.loads(self.core.export_provenance_path(self.rd, 1).read_text(encoding='utf-8'))
        (sha, rec), = prov['exports'].items()
        self.assertEqual((rec['sha256'], rec['deep']), (self.core.file_sha256(good), True))
        self.assertEqual(rec['project']['draft'], str(self.draft))
        save(self.rd / '80-deliverables/video-01/master.json', {'export': {'sha256': 'x'}, 'mastered': {'sha256': sha}})
        rel = cli('release-check', '--run', self.rd, '--video', 1, '--file', good, expected=2)['issues']
        self.assertFalse(any(x.startswith(('export:not_checked_as_this_exact_file', 'export:not_mastered',
                                           'export:this_file_is_not_the_recorded_master')) for x in rel), rel)
        # a different file of the same project is not the one that was checked
        other = self.export(self.td / 'other.mp4', self.stills, black_at=1.0)
        rel = cli('release-check', '--run', self.rd, '--video', 1, '--file', other, expected=2)['issues']
        self.assertIn('export:not_checked_as_this_exact_file:run_export-check_--deep_on_it', rel)
        # the project changed after the export was checked
        c = json.loads(json.dumps(self.content)); c['materials']['texts'][0]['content'] = '{"text":"changed later"}'
        save(self.draft / 'draft_content.json', c)
        rel = cli('release-check', '--run', self.rd, '--video', 1, '--file', good, expected=2)['issues']
        self.assertTrue(any(x.startswith('export:the_project_changed_after_this_export_was_checked') for x in rel), rel)


class BedLevelsTests(unittest.TestCase):
    """bed-levels: "under_speech_db" N means N dB quieter than the narration, by the same loudness meter (2026-11-22)."""

    def test_a_bed_lands_the_asked_number_of_db_under_the_voice(self):
        with tempfile.TemporaryDirectory() as td:
            t = Path(td)
            for name, vol in (('voice.wav', 0.5), ('bed.wav', 0.5), ('soft.wav', 0.005)):
                subprocess.run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', '-f', 'lavfi', '-i',
                                f'sine=frequency=440:duration=4,volume={vol}', str(t/name)], check=True)
            save(t/'plan.json', {'narration': str(t/'voice.wav'),
                                 'tracks': [{'id': 'bed', 'file': str(t/'bed.wav'), 'under_speech_db': 20},
                                            {'id': 'soft', 'file': str(t/'soft.wav'), 'under_speech_db': 10}]})
            out = cli('bed-levels', '--plan', t/'plan.json', '--out', t/'levels.json')
            rows = {r['id']: r for r in out['tracks']}
            self.assertAlmostEqual(rows['bed']['gain_db'], -20.0, delta=0.3)     # as loud as the voice: 20 dB down
            self.assertAlmostEqual(rows['bed']['volume'], 0.1, delta=0.01)
            self.assertEqual(rows['soft']['volume'], 1.0)                       # 40 dB down already: needs gain, capped
            self.assertIn('note', rows['soft'])
            self.assertTrue((t/'levels.json').is_file())

    def test_a_single_sound_is_levelled_by_its_loudest_moment(self):
        """A short, sharp sound levelled by its overall loudness plays its hit far louder than asked: a fork in soil
        asked 5 dB under the voice rose 3 LU over it on the last words of a line (2026-11-30)."""
        with tempfile.TemporaryDirectory() as td:
            t = Path(td)
            ff = lambda *a: subprocess.run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', *map(str, a)], check=True)
            ff('-f', 'lavfi', '-i', 'sine=frequency=440:duration=6,volume=0.5', t/'voice.wav')
            # a hit as loud as the voice for 0.1 s, then a tail 15 dB under it for 3.9 s
            ff('-f', 'lavfi', '-i', "aevalsrc='0.0625*sin(2*PI*440*t)*if(lt(t,0.1),1,0.178)':s=44100:d=4", t/'hit.wav')
            save(t/'plan.json', {'narration': str(t/'voice.wav'), 'tracks': [
                {'id': 'body', 'file': str(t/'hit.wav'), 'under_speech_db': 10},
                {'id': 'loud', 'file': str(t/'hit.wav'), 'under_speech_db': 10, 'basis': 'loudest'},
                {'id': 'odd', 'file': str(t/'hit.wav'), 'under_speech_db': 10, 'basis': 'peak'},
                {'id': 'lead', 'file': str(t/'hit.wav'), 'under_speech_db': 10, 'under_words_db': False}]})
            out = cli('bed-levels', '--plan', t/'plan.json')
            self.assertFalse(out['ok'])
            rows = {r['id']: r for r in out['tracks']}
            loud, body = rows['loud'], rows['body']
            # by its loudest moment, the hit lands where it is asked
            self.assertAlmostEqual(out['speech_lufs'] - (loud['loudest_lufs'] + loud['gain_by_loudness_db']), 10.0,
                                   delta=0.3)
            # and by its hit (2026-12-01): its loudest 50 ms lands 10 under the voice's own hits too, so it comes down by
            # how far its hit stands over its loudest moment beyond the voice's (a steady tone here: its hits are its level)
            self.assertGreater(loud['hits']['lowered_db'], 4.0)
            self.assertAlmostEqual(loud['gain_by_loudness_db'] - loud['gain_db'], loud['hits']['lowered_db'], delta=0.01)
            self.assertEqual((loud['basis'], loud['under_words']['db']), ('loudest', 10.0))
            # by its body, the same hit would play about 8 LU louder than asked
            self.assertGreater(body['gain_db'] - loud['gain_db'], 6.0)
            # one hit in four seconds is no part of the sound's usual swing: under the words it is held to 10 as well
            self.assertLess(body['swing_db'], 1.0)
            self.assertAlmostEqual(body['under_words']['db'], 10.0, delta=1.0)
            self.assertIn('basis is', rows['odd']['error'])
            self.assertIn('under_words_why', rows['lead']['error'])

    def test_hits_keep_the_distance_the_plan_asks(self):
        """The owner, 2026-12-01: effects played too loud beside the narrator, though every one sat at its planned
        distance on the 400 ms meter. A short hit is averaged away in 400 ms: a fork's thud came 1.6 dB under the
        voice's peaks in a pause its plan held it 6 under. A single sound placed in the film keeps its closest hit in a
        pause as far under the voice's own hits as its plan asks; a bed whose hits stand out of it further than the
        voice's stressed syllables stand out of the voice comes down by the difference; a steady bed is left as it was."""
        with tempfile.TemporaryDirectory() as td:
            t = Path(td)
            ff = lambda *a: subprocess.run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', *map(str, a)], check=True)
            # a voice with syllables: two lines, 0.5-3 s and 5-8 s, and a pause between them
            ff('-f', 'lavfi', '-i', "aevalsrc='0.5*sin(2*PI*220*t)*(0.35+0.65*abs(sin(2*PI*3*t)))"
               "*(between(t,0.5,3)+between(t,5,8))':s=44100:d=9", t/'voice.wav')
            ff('-f', 'lavfi', '-i', "aevalsrc='0.5*sin(2*PI*1000*t)*lt(t,0.05)':s=44100:d=1", t/'click.wav')
            ff('-f', 'lavfi', '-i', 'sine=frequency=440:duration=9,volume=0.05', t/'steady.wav')
            # water drops: a 30 ms drop every half second over a faint floor
            ff('-f', 'lavfi', '-i', "aevalsrc='0.003*sin(2*PI*300*t)+0.5*sin(2*PI*2000*t)*lt(mod(t,0.5),0.03)'"
               ':s=44100:d=9', t/'drops.wav')
            save(t/'plan.json', {'narration': str(t/'voice.wav'), 'tracks': [
                {'id': 'click', 'file': str(t/'click.wav'), 'under_speech_db': 8, 'basis': 'loudest', 'at': 3.8},
                {'id': 'steady', 'file': str(t/'steady.wav'), 'under_speech_db': 15, 'at': 0.0},
                {'id': 'drops', 'file': str(t/'drops.wav'), 'under_speech_db': 15, 'at': 0.0}]})
            out = cli('bed-levels', '--plan', t/'plan.json')
            rows = {r['id']: r for r in out['tracks']}
            click, steady, drops = rows['click'], rows['steady'], rows['drops']
            # the click in the pause: by its loudest moment alone its hit came closer than 8; now it sits 8 under
            self.assertLess(click['hits']['by_its_loudest_moment_alone_db'], 7.0, click['hits'])
            self.assertAlmostEqual(click['hits']['closest_in_a_pause_db'], 8.0, delta=0.05)
            self.assertAlmostEqual(click['gain_by_loudness_db'] - click['gain_db'], click['hits']['lowered_db'], delta=0.01)
            self.assertLess(abs(click['hits']['at_s'] - 3.825), 0.06)
            # the steady bed is left at its level; the drops come down by how far their hits outstand the voice's
            self.assertEqual((steady['hits']['lowered_db'], steady['gain_db']), (0.0, steady['gain_by_loudness_db']))
            h = drops['hits']
            self.assertGreater(h['lowered_db'], 3.0, h)
            self.assertAlmostEqual(h['lowered_db'], h['recurring_over_body_db'] - h['voice_syllables_over_its_level_db'],
                                   delta=0.02)
            self.assertIn('so its hits keep the distance', h['why'])

    def test_a_noise_keeps_its_distance_where_the_words_are_carried(self):
        """The owner, 2026-12-01: "the wind sound at the beginning is still too high too and i can barely hear the
        narration, and all similar sounds to it too(not the music though it okay)". On both windows the breezes and the
        music sat as far under the voice as planned; in the bands that carry the words (1-4 and 4-8 kHz) the breezes sat
        far closer. A hiss comes down until a typical moment of it under the words sits its planned distance under the
        voice in both bands; a low hum at the same loudness is left as it was; a bright single sound under the words
        comes down as well; a sound meant to lead is not read there, nor is any sound against a voice that does not use
        those bands (a low tone, as other tests' voices are)."""
        import numpy as np, soundfile as sf
        from scipy.signal import lfilter
        with tempfile.TemporaryDirectory() as td:
            t = Path(td)
            sr, rng = 44100, np.random.default_rng(7)
            x = np.arange(sr * 10) / sr
            lines = ((x > 0.5) & (x < 4)) | ((x > 5) & (x < 9))
            # a voice with speech's slope (flat to 500 Hz, 6 dB an octave down to 2 kHz, 12 above), in syllables: lines
            # 0.5-4 and 5-9 s
            pole = lambda hz, y: lfilter([1 - np.exp(-2 * np.pi * hz / sr)], [1, -np.exp(-2 * np.pi * hz / sr)], y)
            voice = pole(2000, pole(500, rng.standard_normal(len(x)))) * (0.35 + 0.65 * np.abs(np.sin(2 * np.pi * 3 * x)))
            sf.write(str(t/'voice.wav'), (0.5 * voice * lines / np.abs(voice).max()).astype('float32'), sr)
            # a wind's hiss and a rustle of leaves: noise with little under 1 kHz
            hp = np.exp(-2 * np.pi * 1000 / sr)
            hiss = lambda n: lfilter([1, -1], [1, -hp], rng.standard_normal(n))
            sf.write(str(t/'hiss.wav'), (0.1 * hiss(len(x))).astype('float32'), sr)
            sf.write(str(t/'hum.wav'), (0.1 * np.sin(2 * np.pi * 110 * x) + 0.05 * np.sin(2 * np.pi * 220 * x)).astype('float32'), sr)
            sf.write(str(t/'rustle.wav'), (0.1 * hiss(sr)).astype('float32'), sr)
            sf.write(str(t/'tone.wav'), (0.3 * np.sin(2 * np.pi * 220 * x) * lines).astype('float32'), sr)
            tracks = [{'id': 'hiss', 'file': str(t/'hiss.wav'), 'under_speech_db': 15, 'at': 0.0},
                      {'id': 'hum', 'file': str(t/'hum.wav'), 'under_speech_db': 15, 'at': 0.0},
                      {'id': 'rustle', 'file': str(t/'rustle.wav'), 'under_speech_db': 12, 'basis': 'loudest', 'at': 1.5},
                      {'id': 'lead', 'file': str(t/'hiss.wav'), 'under_speech_db': 15, 'at': 0.0, 'under_words_db': False,
                       'under_words_why': 'the storm leads over the words here on purpose'}]
            save(t/'plan.json', {'narration': str(t/'voice.wav'), 'tracks': tracks})
            rows = {r['id']: r for r in cli('bed-levels', '--plan', t/'plan.json')['tracks']}
            hiss, hum, rustle = rows['hiss'], rows['hum'], rows['rustle']
            closest = lambda r: min(v for v in r['bands']['under_voice_db'].values() if v is not None)
            # by its loudness alone the hiss sat closer than 15 where the words are carried; now its closest band is at 15
            self.assertGreater(hiss['bands']['lowered_db'], 3.0, hiss)
            self.assertAlmostEqual(closest(hiss), 15.0, delta=0.15)
            self.assertEqual(hiss['bands']['under_voice_db']['4-8 kHz'], closest(hiss))
            self.assertAlmostEqual(hiss['gain_by_loudness_db'] - hiss['gain_db'], hiss['bands']['lowered_db'], delta=0.02)
            self.assertIn('where the voice carries 4-8 kHz', hiss['bands']['why'])
            self.assertAlmostEqual(hiss['under_speech_db_as_set'], 15.0 + hiss['bands']['lowered_db'], delta=0.15)
            # the hum at the same loudness keeps its level: it spends it low, where the words are not carried
            self.assertEqual(hum['bands']['lowered_db'], 0.0)
            self.assertEqual(hum['gain_db'], hum['gain_by_loudness_db'])
            self.assertGreater(closest(hum), 25.0, hum)
            self.assertNotIn('under_speech_db_as_set', hum)
            # a bright single sound under the words comes down to its distance as well
            self.assertGreater(rustle['bands']['lowered_db'], 3.0, rustle)
            self.assertAlmostEqual(closest(rustle), 12.0, delta=0.15)
            # a sound meant to lead over the words is not read there
            self.assertNotIn('bands', rows['lead'])
            # nor is any sound against a voice that does not use those bands (a low tone)
            save(t/'tone.json', {'narration': str(t/'tone.wav'), 'tracks': tracks[:1]})
            self.assertNotIn('bands', cli('bed-levels', '--plan', t/'tone.json')['tracks'][0])


class BedBakeTests(unittest.TestCase):
    """bed-levels --bake: the bed as it must play lives in its file (stretch, gain, fades), recorded against its source."""

    def test_baked_copy_lands_under_the_voice_and_keeps_the_beds_record(self):
        with tempfile.TemporaryDirectory() as td:
            t = Path(td)
            rd = t/'run'
            save(rd/'state.json', {'schema': 'static-youtube-longform-v1'})
            mus = rd/'70-edit/video-01/music'; mus.mkdir(parents=True)
            for name, vol, d in (('voice.wav', 0.5, 6), ('M1.wav', 0.5, 6)):
                subprocess.run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', '-f', 'lavfi', '-i',
                                f'sine=frequency=440:duration={d},volume={vol}', str((mus if name == 'M1.wav' else t)/name)], check=True)
            save(rd/'70-edit/video-01/music-provenance.json',
                 {'video': 1, 'tracks': {os.path.normcase(str((mus/'M1.wav').resolve())): {'beats': ['B01'], 'production_rev': 3}}})
            save(t/'plan.json', {'narration': str(t/'voice.wav'),
                                 'tracks': [{'id': 'M1', 'file': str(mus/'M1.wav'), 'under_speech_db': 20,
                                             'src_start': 1.0, 'dur': 4.0, 'fade_in': 0.2, 'fade_out': 0.5}]})
            out = cli('bed-levels', '--plan', t/'plan.json', '--bake', mus, '--run', rd, '--video', 1)
            row = out['tracks'][0]
            baked = Path(row['baked']['file'])
            self.assertTrue(baked.is_file())
            self.assertEqual(row['volume_in_project'], 1.0)
            r = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', str(baked)],
                               capture_output=True, text=True)
            self.assertAlmostEqual(float(r.stdout), 4.0, delta=0.05)                     # its stretch only
            spec = importlib.util.spec_from_file_location('static_core_bake', TOOL)
            core = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(core)
            self.assertAlmostEqual(core.loudness_stats(baked)['integrated_lufs'] - out['speech_lufs'], -20.0,
                                   delta=1.0)                                                # 20 dB under the voice
            prov = json.loads((rd/'70-edit/video-01/music-provenance.json').read_text(encoding='utf-8'))['tracks']
            rec = prov[os.path.normcase(str(baked.resolve()))]
            self.assertEqual(rec['beats'], ['B01'])
            self.assertEqual(rec['production_rev'], 3)
            self.assertEqual(rec['derivation']['src_start_s'], 1.0)

    def test_two_stretches_of_one_bed_at_one_level_stay_two_files(self):
        with tempfile.TemporaryDirectory() as td:
            t = Path(td)
            rd = t/'run'
            save(rd/'state.json', {'schema': 'static-youtube-longform-v1'})
            mus = rd/'70-edit/video-01/music'; mus.mkdir(parents=True)
            for name, d in (('voice.wav', 6), ('M2.wav', 12)):
                subprocess.run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', '-f', 'lavfi', '-i',
                                f'sine=frequency=440:duration={d},volume=0.5', str((mus if name == 'M2.wav' else t)/name)], check=True)
            save(rd/'70-edit/video-01/music-provenance.json',
                 {'video': 1, 'tracks': {os.path.normcase(str((mus/'M2.wav').resolve())): {'beats': ['B02'], 'production_rev': 3}}})
            save(t/'plan.json', {'narration': str(t/'voice.wav'),
                                 'tracks': [{'id': 'a', 'file': str(mus/'M2.wav'), 'under_speech_db': 20, 'src_start': 1.0, 'dur': 3.0},
                                            {'id': 'b', 'file': str(mus/'M2.wav'), 'under_speech_db': 20, 'src_start': 6.0, 'dur': 5.0}]})
            out = cli('bed-levels', '--plan', t/'plan.json', '--bake', mus, '--run', rd, '--video', 1)
            a, b = (Path(r['baked']['file']) for r in out['tracks'])
            self.assertNotEqual(a, b)                                                  # not one overwriting the other
            for f, d in ((a, 3.0), (b, 5.0)):
                r = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', str(f)],
                                   capture_output=True, text=True)
                self.assertAlmostEqual(float(r.stdout), d, delta=0.05)
            prov = json.loads((rd/'70-edit/video-01/music-provenance.json').read_text(encoding='utf-8'))['tracks']
            self.assertEqual(prov[os.path.normcase(str(b.resolve()))]['derivation']['src_start_s'], 6.0)

    def test_beds_keep_the_sound_standard_or_say_why_they_depart(self):
        """The sound standard (2026-12-02), traced from the film the owner held up as the example of a clean mix: music
        at least 19 dB under the voice and whole, any other bed at least 15. Its figures are starting points, never a
        cage: a plan closer than them, a low cut on music or the step-back turned off on a bed is refused until it says
        why (standard_why), and then levelled with its reason in its row. A single sound keeps its own rules; an EQ on
        a bed that is not music is a plain choice; the step-back is never put on music."""
        with tempfile.TemporaryDirectory() as td:
            t = Path(td)
            mus, fx = t/'music', t/'sfx'
            mus.mkdir(); fx.mkdir()
            ff = lambda *a: subprocess.run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', *map(str, a)], check=True)
            ff('-f', 'lavfi', '-i', 'sine=frequency=440:duration=6,volume=0.5', t/'voice.wav')
            ff('-f', 'lavfi', '-i', 'sine=frequency=220:duration=6,volume=0.5', mus/'M.wav')
            ff('-f', 'lavfi', '-i', 'sine=frequency=660:duration=6,volume=0.3', fx/'air.wav')
            why = 'a montage the music drives, with only three words over it'
            save(t/'plan.json', {'narration': str(t/'voice.wav'), 'tracks': [
                {'id': 'music-18', 'file': str(mus/'M.wav'), 'under_speech_db': 18},
                {'id': 'music-18-why', 'file': str(mus/'M.wav'), 'under_speech_db': 18, 'standard_why': why},
                {'id': 'music-19', 'file': str(mus/'M.wav'), 'under_speech_db': 19},
                {'id': 'named-music-18', 'file': str(fx/'air.wav'), 'under_speech_db': 18, 'kind': 'music'},
                {'id': 'air-14', 'file': str(fx/'air.wav'), 'under_speech_db': 14, 'kind': 'ambience'},
                {'id': 'air-15', 'file': str(fx/'air.wav'), 'under_speech_db': 15, 'kind': 'ambience'},
                {'id': 'old-cut', 'file': str(mus/'M.wav'), 'under_speech_db': 22, 'low_cut': True},
                {'id': 'music-lc', 'file': str(mus/'M.wav'), 'under_speech_db': 22, 'low_cut_hz': 80},
                {'id': 'air-lc', 'file': str(fx/'air.wav'), 'under_speech_db': 20, 'kind': 'ambience', 'low_cut_hz': 60},
                {'id': 'music-bands', 'file': str(mus/'M.wav'), 'under_speech_db': 22, 'bands': True},
                {'id': 'air-kept', 'file': str(fx/'air.wav'), 'under_speech_db': 20, 'kind': 'ambience', 'bands': False},
                {'id': 'bad-eq', 'file': str(fx/'air.wav'), 'under_speech_db': 20, 'kind': 'ambience', 'high_cut_hz': 5},
                {'id': 'knock', 'file': str(fx/'air.wav'), 'under_speech_db': 4, 'basis': 'loudest'},
                {'id': 'unnamed', 'file': str(fx/'air.wav'), 'under_speech_db': 4}]})
            out = cli('bed-levels', '--plan', t/'plan.json')
            self.assertFalse(out['ok'])
            rows = {r['id']: r for r in out['tracks']}
            refused = {k for k, r in rows.items() if 'error' in r}
            self.assertEqual(refused, {'music-18', 'named-music-18', 'air-14', 'old-cut', 'music-lc', 'music-bands',
                                       'air-kept', 'bad-eq'})
            for k in ('music-18', 'named-music-18', 'air-14', 'music-lc', 'air-kept', 'old-cut'):
                self.assertIn('sound standard', rows[k]['error'])
                self.assertNotIn('"', rows[k]['error'])                # it names the standard, never a film
            self.assertIn('closer than the 19 the standard starts at', rows['music-18']['error'])
            self.assertIn('standard_why', rows['music-18']['error'])
            self.assertIn('low_cut_hz', rows['old-cut']['error'])
            self.assertIn('a low cut on music', rows['music-lc']['error'])
            self.assertIn('not music', rows['music-bands']['error'])
            self.assertIn('20 to 20000', rows['bad-eq']['error'])
            # with its reason, the departure is levelled and carries the reason in its row
            dep = rows['music-18-why']['departs_from_the_standard']
            self.assertEqual(dep['why'], why)
            self.assertIn('music planned 18 dB under the voice', dep['how'][0])
            self.assertIn('gain_db', rows['music-18-why'])
            # a low cut on a bed that is not music is a plain choice, read and recorded
            self.assertEqual(rows['air-lc']['eq'], {'low_cut_hz': 60.0})
            self.assertNotIn('departs_from_the_standard', rows['air-lc'])
            self.assertEqual((rows['music-19']['kind'], rows['air-15']['kind']), ('music', 'ambience'))
            for k in ('music-19', 'air-15', 'knock', 'unnamed'):
                self.assertIn('gain_db', rows[k])
            self.assertNotIn('kind', rows['knock'])           # a single sound, and a row that says nothing, as before

    def test_a_copy_is_held_down_under_the_words_and_nowhere_else(self):
        """The owner, 2026-11-30: sound effects played too loud beside the narration. A copy baked for a place in the
        film is lowered where words are said over it and would come too close to them, by just enough, and plays as
        baked in the voice's pauses. One sound placed twice is two copies: each is held under its own words."""
        with tempfile.TemporaryDirectory() as td:
            t = Path(td)
            rd = t/'run'
            save(rd/'state.json', {'schema': 'static-youtube-longform-v1'})
            fx = rd/'70-edit/video-01/sfx'; fx.mkdir(parents=True)
            ff = lambda *a: subprocess.run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', *map(str, a)], check=True)
            # the voice: two lines, 0.5-3.0 s and 5.0-8.0 s; a steady sound under it from 1 s, 3 LU under the voice
            ff('-f', 'lavfi', '-i', "aevalsrc='0.125*sin(2*PI*220*t)*(between(t,0.5,3)+between(t,5,8))':s=44100:d=9",
               t/'voice.wav')
            ff('-f', 'lavfi', '-i', "aevalsrc='0.125*sin(2*PI*1000*t)':s=44100:d=6", fx/'drone.wav')
            save(t/'plan.json', {'narration': str(t/'voice.wav'), 'tracks': [
                {'id': 'one', 'file': str(fx/'drone.wav'), 'under_speech_db': 3, 'under_words_db': 12, 'at': 1.0},
                {'id': 'two', 'file': str(fx/'drone.wav'), 'under_speech_db': 3, 'under_words_db': 12, 'at': 2.0},
                {'id': 'free', 'file': str(fx/'drone.wav'), 'under_speech_db': 3, 'dur': 5.0, 'at': 1.0,
                 'under_words_db': False, 'under_words_why': 'the sound leads here on purpose, over the words'}]})
            out = cli('bed-levels', '--plan', t/'plan.json', '--bake', fx, '--run', rd, '--video', 1)
            rows = {r['id']: r for r in out['tracks']}
            one, two = rows['one'], rows['two']
            self.assertNotEqual(one['baked']['file'], two['baked']['file'])
            self.assertIn('.at1s', Path(one['baked']['file']).name)
            self.assertIn('.at2s', Path(two['baked']['file']).name)
            self.assertLess(one['duck']['before']['closest_db'], 4.0)
            self.assertGreaterEqual(one['duck']['after']['closest_db'], 11.5)        # held down under the words
            self.assertGreater(one['duck']['deepest_db'], 7.0)
            # in the voice's pause (3.0-5.0 s in the film) it plays as baked: 3 under the voice
            spec = importlib.util.spec_from_file_location('static_core_duck', TOOL)
            core = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(core)
            ar = core._audio_review()
            p = ar.heard_frames(one['baked']['file'])
            self.assertAlmostEqual(out['speech_lufs'] - float(ar.lufs(p[54:66].mean())), 3.0, delta=0.6)
            # a sound meant to lead over the words is left as it is
            self.assertNotIn('duck', rows['free'])
            self.assertEqual(rows['free']['under_words']['db'], False)

    def test_hits_are_held_under_the_words_as_well(self):
        """2026-12-01: under the words the duck reads both windows. Water drops whose 400 ms level already sat far
        enough under the words still struck close to the voice's syllables; their hits are held down there too, and
        in the voice's pause they play as baked."""
        with tempfile.TemporaryDirectory() as td:
            t = Path(td)
            rd = t/'run'
            save(rd/'state.json', {'schema': 'static-youtube-longform-v1'})
            fx = rd/'70-edit/video-01/sfx'; fx.mkdir(parents=True)
            ff = lambda *a: subprocess.run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', *map(str, a)], check=True)
            ff('-f', 'lavfi', '-i', "aevalsrc='0.5*sin(2*PI*220*t)*(0.35+0.65*abs(sin(2*PI*3*t)))"
               "*(between(t,0.5,3)+between(t,5,8))':s=44100:d=9", t/'voice.wav')
            ff('-f', 'lavfi', '-i', "aevalsrc='0.003*sin(2*PI*300*t)+0.5*sin(2*PI*2000*t)*lt(mod(t,0.5),0.03)'"
               ':s=44100:d=9', fx/'drops.wav')
            save(t/'plan.json', {'narration': str(t/'voice.wav'), 'tracks': [
                {'id': 'drops', 'file': str(fx/'drops.wav'), 'under_speech_db': 6, 'under_words_db': 12, 'at': 0.0}]})
            out = cli('bed-levels', '--plan', t/'plan.json', '--bake', fx, '--run', rd, '--video', 1)
            duck = out['tracks'][0]['duck']
            # the 400 ms window alone would hardly hold them: their hits came close to the voice's own under the words
            self.assertGreater(duck['before']['closest_db'], 10.0, duck)
            self.assertLess(duck['hits_before']['closest_db'], 9.0, duck)
            self.assertGreater(duck['deepest_db'], 2.0, duck)
            self.assertGreaterEqual(duck['hits_after']['closest_db'], 11.0, duck)
            # in the voice's pause (3.0-5.0 s) the drops play as baked
            spec = importlib.util.spec_from_file_location('static_core_hits_duck', TOOL)
            core = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(core)
            ar = core._audio_review()
            baked = ar.heard_frames(out['tracks'][0]['baked']['file'])
            gain = out['tracks'][0]['gain_db']
            plain = ar.heard_frames(fx/'drops.wav', gain_db=gain)
            self.assertAlmostEqual(float(ar.lufs(baked[72:88].mean())), float(ar.lufs(plain[72:88].mean())), delta=0.3)

    def test_an_mp3_sound_is_baked_to_a_wav_copy(self):
        with tempfile.TemporaryDirectory() as td:
            t = Path(td)
            for name, d in (('voice.wav', 4), ('bird.mp3', 3)):
                subprocess.run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', '-f', 'lavfi', '-i',
                                f'sine=frequency=880:duration={d},volume=0.5', str(t/name)], check=True)
            save(t/'plan.json', {'narration': str(t/'voice.wav'),
                                 'tracks': [{'id': 'bird', 'file': str(t/'bird.mp3'), 'under_speech_db': 15, 'src_start': 0.5,
                                             'dur': 2.0}]})
            out = cli('bed-levels', '--plan', t/'plan.json', '--bake', t/'baked')
            self.assertTrue(out['ok'], out)
            baked = Path(out['tracks'][0]['baked']['file'])
            self.assertEqual(baked.suffix, '.wav')
            self.assertTrue(baked.is_file())


class SpeechBandStepBackTests(unittest.TestCase):
    """The sound standard's step-back (2026-12-02): under the words, and only there, a sound that is not music and
    spends its loudness where the words are carried steps its top back (audio_review.bake_band_duck), so the voice
    keeps 1-8 kHz while the sound keeps its body, and where nobody speaks it plays whole. The owner, approving it: no
    pumping, no muffling, no unnatural change between speech and silence, and never on every sound by default."""

    SR = 44100

    @staticmethod
    def _ar():
        spec = importlib.util.spec_from_file_location('static_core_step_back', TOOL)
        core = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(core)
        return core, core._audio_review()

    def _sounds(self, t):
        """A voice with speech's slope, in syllables, in two lines (0.5-4.0 and 8.0-10.5 s: between them the step-back
        is fully open from 5.5 to 6.5 s); an air (noise from 200 Hz to 5 kHz, most of its loudness where the words are
        carried); a rustle a second long; a low hum."""
        import numpy as np, soundfile as sf
        from scipy.signal import lfilter, butter, sosfilt
        sr, rng = self.SR, np.random.default_rng(7)
        x = np.arange(int(sr * 11.0)) / sr
        lines = ((x > 0.5) & (x < 4.0)) | ((x > 8.0) & (x < 10.5))
        pole = lambda hz, y: lfilter([1 - np.exp(-2 * np.pi * hz / sr)], [1, -np.exp(-2 * np.pi * hz / sr)], y)
        voice = pole(2000, pole(500, rng.standard_normal(len(x)))) * (0.35 + 0.65 * np.abs(np.sin(2 * np.pi * 3 * x)))
        sf.write(str(t/'voice.wav'), (0.5 * voice * lines / np.abs(voice).max()).astype('float32'), sr)
        noise = lambda lo, hi, n: sosfilt(butter(4, [lo, hi], btype='band', fs=sr, output='sos'), rng.standard_normal(n))
        rms = lambda y: y / np.sqrt(np.mean(y ** 2))
        sf.write(str(t/'air.wav'), (0.02 * rms(noise(200, 5000, len(x)))).astype('float32'), sr)
        sf.write(str(t/'air2.wav'), (0.02 * rms(noise(200, 5000, len(x)))).astype('float32'), sr)
        sf.write(str(t/'rustle.wav'), (0.02 * rms(noise(1000, 7000, sr))).astype('float32'), sr)
        sf.write(str(t/'hum.wav'), (0.1 * np.sin(2 * np.pi * 110 * x) + 0.05 * np.sin(2 * np.pi * 220 * x)).astype('float32'), sr)

    def _band_db(self, path, lo, hi, a_s, b_s, gain_db=0.0):
        """A file's power between lo and hi Hz over [a_s, b_s] (dB), with a gain."""
        import numpy as np, soundfile as sf
        from scipy.signal import butter, sosfiltfilt
        y, sr = sf.read(str(path), dtype='float64', always_2d=True)
        y = y.mean(1) * 10 ** (gain_db / 20)
        z = sosfiltfilt(butter(4, [lo, hi], btype='band', fs=sr, output='sos'), y)[int(a_s * sr):int(b_s * sr)]
        return 10 * np.log10(np.mean(z ** 2) + 1e-30)

    def test_a_bright_bed_steps_back_its_top_under_the_words_and_nowhere_else(self):
        import numpy as np
        with tempfile.TemporaryDirectory() as td:
            t = Path(td)
            self._sounds(t)
            # the duck kept out of the way (under_words_db 6): this reads the step-back alone
            save(t/'plan.json', {'narration': str(t/'voice.wav'), 'tracks': [
                {'id': 'air', 'file': str(t/'air.wav'), 'kind': 'ambience', 'under_speech_db': 18, 'at': 0.0,
                 'under_words_db': 6}]})
            out = cli('bed-levels', '--plan', t/'plan.json', '--bake', t/'baked')
            self.assertTrue(out['ok'], out)
            row = out['tracks'][0]
            sb = row['step_back']
            # a bed that says what it is gets it where it needs it, unasked: 4-8 kHz sat 18 under the voice, 23 is where
            # the standard starts
            self.assertEqual((sb['applies'], sb['asked']), (True, False))
            self.assertAlmostEqual(sb['plans_db'], 5.0, delta=0.6)
            done = sb['baked']
            self.assertTrue(0 < done['depth_db'] <= 8.0, done)
            self.assertLessEqual(done['short_db'], 0.5, done)
            self.assertAlmostEqual(done['after']['4-8 kHz'] - done['before']['4-8 kHz'], done['depth_db'], delta=0.6)
            self.assertGreaterEqual(done['after']['1-4 kHz'], 29.0 - 0.5, done)
            core, ar = self._ar()
            baked, src, gain = Path(row['baked']['file']), t/'air.wav', row['gain_db']
            # another file than the same stretch played whole: an earlier cut's project keeps its own copy
            self.assertIn(f'.topback{sb["plans_db"]:g}dB', baked.name)
            # where nobody speaks (5.5-6.5 s) it plays exactly as its plan has it
            p, plain = ar.heard_frames(baked), ar.heard_frames(src, gain_db=gain)
            self.assertAlmostEqual(float(ar.lufs(p[110:130].mean())), float(ar.lufs(plain[110:130].mean())), delta=0.3)
            self.assertAlmostEqual(self._band_db(baked, 4000, 7800, 5.5, 6.5),
                                   self._band_db(src, 4000, 7800, 5.5, 6.5, gain), delta=0.2)
            # under the words its body (under 400 Hz) stays, and its top is back by the depth
            self.assertLess(abs(self._band_db(baked, 150, 400, 1.0, 3.5) - self._band_db(src, 150, 400, 1.0, 3.5, gain)),
                            1.0)
            self.assertAlmostEqual(self._band_db(src, 4000, 7800, 1.0, 3.5, gain) - self._band_db(baked, 4000, 7800, 1.0, 3.5),
                                   done['depth_db'], delta=0.6)
            # one steady depth through the stretch of words, never following the syllables: nothing pumps
            ratio = 10 * np.log10(ar.band_frames(baked)[20:70, 1] / ar.band_frames(src, gain_db=gain)[20:70, 1])
            self.assertLess(float(ratio.max() - ratio.min()), 0.5, ratio)
            self.assertEqual(done['cut'][0][0], 0.0)

    def test_music_a_dark_bed_and_an_unasked_single_sound_keep_their_tops(self):
        import shutil
        with tempfile.TemporaryDirectory() as td:
            t = Path(td)
            self._sounds(t)
            (t/'music').mkdir()
            shutil.copy(t/'air.wav', t/'music'/'bright.wav')
            save(t/'plan.json', {'narration': str(t/'voice.wav'), 'tracks': [
                {'id': 'music', 'file': str(t/'music'/'bright.wav'), 'under_speech_db': 20, 'at': 0.0},
                {'id': 'hum', 'file': str(t/'hum.wav'), 'kind': 'ambience', 'under_speech_db': 15, 'at': 0.0},
                {'id': 'rustle', 'file': str(t/'rustle.wav'), 'under_speech_db': 12, 'basis': 'loudest', 'at': 1.5},
                {'id': 'lead', 'file': str(t/'air.wav'), 'kind': 'ambience', 'under_speech_db': 18, 'at': 0.0,
                 'under_words_db': False, 'under_words_why': 'the storm leads over the words here on purpose'}]})
            rows = {r['id']: r for r in cli('bed-levels', '--plan', t/'plan.json')['tracks']}
            # music goes in whole, however bright: the step-back never touches it
            self.assertEqual(rows['music']['kind'], 'music')
            self.assertNotIn('step_back', rows['music'])
            # a hum spends its loudness low, where the words are not carried: nothing to step back
            self.assertNotIn('step_back', rows['hum'])
            # a single sound under the words is read, and left as it is unless its plan asks (bands)
            sb = rows['rustle']['step_back']
            self.assertEqual((sb['applies'], sb['asked']), (False, False))
            self.assertGreater(sb['short_db'], 2.0)
            self.assertIn('only when its plan asks (bands)', sb['note'])
            # a sound meant to lead over the words is not read there
            self.assertNotIn('step_back', rows['lead'])

    def test_the_step_back_stops_at_its_limit_and_lowers_nothing(self):
        """Never deeper than BAND_STEP_MAX_DB: what is left is reported, never forced, and nothing is lowered for it.
        A bed whose brightness is the point keeps it, with its reason."""
        with tempfile.TemporaryDirectory() as td:
            t = Path(td)
            self._sounds(t)
            why = 'the hiss of the kettle is what this scene is about'
            save(t/'plan.json', {'narration': str(t/'voice.wav'), 'tracks': [
                {'id': 'rustle', 'file': str(t/'rustle.wav'), 'under_speech_db': 12, 'basis': 'loudest', 'at': 1.5},
                {'id': 'rustle-asked', 'file': str(t/'rustle.wav'), 'under_speech_db': 12, 'basis': 'loudest', 'at': 1.5,
                 'bands': True},
                {'id': 'air', 'file': str(t/'air.wav'), 'kind': 'ambience', 'under_speech_db': 15, 'at': 0.0},
                {'id': 'air-kept', 'file': str(t/'air.wav'), 'kind': 'ambience', 'under_speech_db': 15, 'at': 0.0,
                 'bands': False, 'standard_why': why}]})
            out = cli('bed-levels', '--plan', t/'plan.json', '--bake', t/'baked')
            self.assertTrue(out['ok'], out)
            rows = {r['id']: r for r in out['tracks']}
            asked = rows['rustle-asked']['step_back']
            self.assertEqual((asked['applies'], asked['asked'], asked['plans_db']), (True, True, 8.0))
            self.assertIn('never forced', asked['note'])
            self.assertEqual(asked['baked']['depth_db'], 8.0)
            self.assertGreater(asked['baked']['short_db'], 0.5)
            # asked or not, the sound keeps the level its plan gives it
            self.assertEqual(rows['rustle-asked']['gain_db'], rows['rustle']['gain_db'])
            self.assertNotIn('baked', rows['rustle']['step_back'])
            self.assertIn('.topback8dB', rows['rustle-asked']['baked']['file'])
            self.assertNotIn('.topback', rows['rustle']['baked']['file'])
            # a bright bed kept bright says why: no step-back, its level as the same plan without it
            kept = rows['air-kept']
            self.assertNotIn('step_back', kept)
            self.assertEqual(kept['departs_from_the_standard']['why'], why)
            self.assertIn('the step-back turned off on a bed that is not music', kept['departs_from_the_standard']['how'])
            self.assertEqual(kept['gain_db'], rows['air']['gain_db'])
            self.assertTrue(rows['air']['step_back']['baked']['depth_db'] > 0)

    def test_a_high_cut_is_read_and_baked_as_it_plays(self):
        """An EQ is a director's choice, never put in by the tools: the copy is levelled through it, baked through it,
        and its name says so."""
        with tempfile.TemporaryDirectory() as td:
            t = Path(td)
            self._sounds(t)
            save(t/'plan.json', {'narration': str(t/'voice.wav'), 'tracks': [
                {'id': 'whole', 'file': str(t/'air.wav'), 'kind': 'ambience', 'under_speech_db': 15, 'at': 0.0,
                 'under_words_db': 6},
                {'id': 'cut', 'file': str(t/'air.wav'), 'kind': 'ambience', 'under_speech_db': 15, 'at': 0.0,
                 'under_words_db': 6, 'high_cut_hz': 1000}]})
            out = cli('bed-levels', '--plan', t/'plan.json', '--bake', t/'baked')
            self.assertTrue(out['ok'], out)
            rows = {r['id']: r for r in out['tracks']}
            cut, whole = rows['cut'], rows['whole']
            self.assertEqual(cut['eq'], {'high_cut_hz': 1000.0})
            self.assertNotIn('eq', whole)
            self.assertNotIn('departs_from_the_standard', cut)
            baked = Path(cut['baked']['file'])
            self.assertIn('.hc1000', baked.name)
            self.assertNotEqual(baked, Path(whole['baked']['file']))
            # read through its EQ: quieter as it will play, so it is given more gain to sit where it is asked
            self.assertLess(cut['file_lufs'], whole['file_lufs'] - 6.0)
            self.assertGreater(cut['gain_db'], whole['gain_db'] + 6.0)
            core, ar = self._ar()
            p = ar.heard_frames(baked)
            self.assertAlmostEqual(out['speech_lufs'] - float(ar.lufs(p[110:130].mean())), 15.0, delta=1.0)
            # and baked through it: its top is gone where nobody speaks too
            self.assertGreater(self._band_db(t/'air.wav', 4000, 7800, 5.5, 6.5, cut['gain_db'])
                               - self._band_db(baked, 4000, 7800, 5.5, 6.5), 30.0)

    def test_all_the_beds_are_read_together(self):
        """sound-review's beds_together: one bed at its planned level can sit well under the voice and still crowd the
        words with another over it."""
        with tempfile.TemporaryDirectory() as td:
            t = Path(td)
            self._sounds(t)
            core, ar = self._ar()
            voice = ar.voice_profile(t/'voice.wav')
            kept = [('ambience', 0, ar.heard_frames(t/f), ar.band_frames(t/f)) for f in ('air.wav', 'air2.wav')]
            one, two = ar.beds_together(kept[:1], voice), ar.beds_together(kept, voice)
            # two equal beds play 3 dB louder than one, under the words, between them and in the bands
            for key in ('under_words_db', 'between_words_db'):
                self.assertAlmostEqual(one[key]['median'] - two[key]['median'], 3.0, delta=0.6, msg=key)
                self.assertLessEqual(two[key]['p10'], two[key]['median'])
            for nm in ar.SPEECH_BAND_NAMES:
                b1, b2 = one['bands_under_words_db'][nm], two['bands_under_words_db'][nm]
                self.assertAlmostEqual(b1['median'] - b2['median'], 3.0, delta=0.6, msg=nm)
                self.assertLessEqual(b2['p10'], b2['median'])
            # music is a bed; a single sound is not
            self.assertIsNotNone(ar.beds_together([('music',) + kept[0][1:]], voice))
            self.assertIsNone(ar.beds_together([(None,) + kept[0][1:]], voice))


class RecheckWordsTests(unittest.TestCase):
    """A line heard whole on its second listen keeps that listen's word times (2026-11-22, L013)."""

    def test_second_listen_word_times_replace_a_sparse_long_pass(self):
        spec = importlib.util.spec_from_file_location('static_core_recheck', TOOL)
        core = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(core)
        row = {'_tok': [(66.2, 66.5), (66.5, 66.7), (66.7, 67.2), (71.8, 72.4), None, None, None], 'matched_words': 4}
        rec = {'tok_times': [[23.9, 24.1], [24.1, 24.4], [24.4, 24.9], [25.6, 25.8], [25.8, 26.1], [26.1, 26.5], [27.0, 27.4]]}
        self.assertEqual(core.merge_recheck_words(row, rec, 42.4), 7)
        self.assertAlmostEqual(row['_tok'][3][0], 68.0)
        self.assertTrue(row['words_from_recheck'])
        # a second listen that heard fewer words, or other words than the line has, changes nothing
        row2 = {'_tok': [(1.0, 1.2), (1.2, 1.4)], 'matched_words': 2}
        self.assertEqual(core.merge_recheck_words(row2, {'tok_times': [[0.1, 0.2], None]}, 0.0), 0)
        self.assertEqual(core.merge_recheck_words(row2, {'tok_times': [[0.1, 0.2]]}, 0.0), 0)
        self.assertEqual(row2['_tok'], [(1.0, 1.2), (1.2, 1.4)])


class SqueezedCaptionTests(unittest.TestCase):
    """captions-plan names runs of words that would flash by unread (2026-11-22, L013)."""

    def test_three_or_more_short_words_of_one_line_in_a_row_are_named(self):
        spec = importlib.util.spec_from_file_location('static_core_squeeze', TOOL)
        core = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(core)
        w = lambda t, s, e, line='L013': {'w': t, 's': s, 'e': e, 'line': line}
        words = [w('They', 67.98, 68.26), w('said', 68.26, 68.5), w('again.', 74.19, 74.25), w('No.', 74.25, 74.29),
                 w('He', 74.29, 74.31), w('tried', 74.31, 74.36), w('Next', 75.0, 75.3, 'L014')]
        runs = core.squeezed_runs(words)
        self.assertEqual([(r['line'], r['words'], r['from_s'], r['to_s']) for r in runs], [('L013', 4, 74.19, 74.36)])
        # two short words, or short words split across two lines, are not a run
        self.assertEqual(core.squeezed_runs(words[:4]), [])
        self.assertEqual(core.squeezed_runs([w('a', 1.0, 1.02), w('b', 1.02, 1.04), w('c', 1.04, 1.06, 'L014')]), [])


class StartWordTests(unittest.TestCase):
    """A cut on a word inside a line (shot-plan start_word), 2026-11-22: the final review asked five times for a cut on a
    word, which line-only cuts could not give."""

    def core(self):
        spec = importlib.util.spec_from_file_location('static_core_start_word', TOOL)
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        return m

    def test_the_cut_goes_in_the_pause_before_the_word_or_just_before_it(self):
        core = self.core()
        text = 'They said no. He tried again.'
        row = {'start_s': 0.0, 'end_s': 3.0,
               'word_times': [[0.0, 0.3], [0.3, 0.6], [0.6, 1.0], [1.6, 1.8], [1.8, 2.1], [2.1, 2.6]]}
        c = core.word_cut_s(row, text, 4)
        self.assertEqual((c['word'], c['cut_s'], c['pause_before_s']), ('He', 1.3, 0.6))
        self.assertEqual(core.word_cut_s(row, text, 2)['cut_s'], 0.3)       # no pause: just before the word
        self.assertIsNone(core.word_cut_s(row, text, 1))                     # the shot before needs a word of its own
        self.assertIsNone(core.word_cut_s(row, text, 7))

    def test_a_cut_word_changes_the_shot_structure_and_old_plans_keep_their_hash(self):
        core = self.core()
        a = [{'id': 'S1', 'beat_id': 'B1', 'line_start': 'L1', 'line_end': 'L2'}]
        self.assertEqual(core.shot_structure_sha(a), core.canonical_sha([['S1', 'B1', 'L1', 'L2']]))
        self.assertNotEqual(core.shot_structure_sha(a), core.shot_structure_sha([dict(a[0], start_word=3)]))


class MasterSoundTests(unittest.TestCase):
    """master-sound (2026-11-22): the export's mix brought to a measured loudness, the picture copied, the export kept."""

    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.addCleanup(self.td.cleanup)
        self.rd = Path(self.td.name)/'run'
        save(self.rd/'state.json', {'schema': 'static-youtube-longform-v1', 'run': 'r'})
        self.src = Path(self.td.name)/'export.mp4'
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'color=c=black:s=320x180:r=30:d=6',
                        '-f', 'lavfi', '-i', 'aevalsrc=0.1*sin(2*PI*220*t)*(0.55+0.45*sin(2*PI*3*t)):s=44100:d=6',
                        '-shortest', '-c:v', 'libx264', '-preset', 'ultrafast', '-pix_fmt', 'yuv420p', '-c:a', 'aac',
                        '-b:a', '192k', str(self.src)], check=True)
        save(self.rd/'00-inventory/references.json', {'items': [{'id': 'V001', 'source_path': str(self.src)}]})

    def probe(self, f):
        out = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-count_frames', '-show_entries',
                              'stream=codec_name,nb_read_frames', '-of', 'csv=p=0', str(f)], capture_output=True, text=True)
        return out.stdout.strip()

    def test_the_mix_reaches_the_target_under_the_ceiling_and_the_picture_is_copied(self):
        out = Path(self.td.name)/'final.mp4'
        res = cli('master-sound', '--run', self.rd, '--video', 1, '--file', self.src, '--out', out, '--target-lufs', -16,
                  '--refs', 'V001', '--why', 'the references are mastered louder than this export plays')
        self.assertLess(abs(res['result']['integrated_lufs'] + 16), 0.5, res)
        self.assertLessEqual(res['result']['true_peak_dbtp'], -1.5)
        self.assertEqual(self.probe(out), self.probe(self.src))          # the same picture, frame for frame
        self.assertTrue(self.src.is_file())                               # the export is kept
        rec = json.loads((self.rd/'80-deliverables/video-01/master.json').read_text(encoding='utf-8'))
        self.assertIn('integrated_lufs', rec['references']['V001'])
        self.assertIn('over_1db_share', rec['limiter_activity'])

    def test_refused_without_a_reason_or_onto_the_export_itself(self):
        cli('master-sound', '--run', self.rd, '--video', 1, '--file', self.src, '--out', Path(self.td.name)/'x.mp4',
            '--target-lufs', -14, '--why', 'louder', expected=2)
        cli('master-sound', '--run', self.rd, '--video', 1, '--file', self.src, '--out', self.src, '--target-lufs', -14,
            '--why', 'the references are mastered louder than this', expected=2)


class CaptionOnsetTests(unittest.TestCase):
    """A line's first caption word never lights before the voice (2026-11-22: "Just" lit inside a held breath)."""

    def test_the_first_word_starts_where_the_measured_silence_ends(self):
        spec = importlib.util.spec_from_file_location('static_core_onset', TOOL)
        core = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(core)
        ws = [{'w': 'Just', 's': 453.78, 'e': 454.76}, {'w': 'after', 's': 454.76, 'e': 455.14}]
        self.assertEqual(core.clamp_line_onset(ws, 454.465), 1)
        self.assertEqual((ws[0]['s'], ws[0]['e']), (454.465, 454.76))
        late = [{'w': 'So', 's': 10.0, 'e': 10.3}]
        self.assertEqual(core.clamp_line_onset(late, 10.01), 0)                 # within tolerance: untouched
        self.assertEqual(core.clamp_line_onset(late, None), 0)
        whole = [{'w': 'No.', 's': 5.0, 'e': 5.3}, {'w': 'Then', 's': 6.2, 'e': 6.5}]
        core.clamp_line_onset(whole, 5.6)                                       # the whole word was before the voice
        self.assertEqual((whole[0]['s'], whole[0]['e']), (5.6, 6.2))


class ComprehensionAndPauseTests(unittest.TestCase):
    """Brief #4 (2026-11-22): what a first-time viewer must hold, what a beat leans on, and a pause cue whose
    measured silence the edit tops up (a residual, never a second pause)."""

    def core(self):
        spec = importlib.util.spec_from_file_location('static_core_brief4', TOOL)
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        return m

    def test_many_names_to_hold_at_once_are_named_and_a_simple_story_is_left_alone(self):
        core = self.core()
        dense = [{'id': 'L001', 'text': 'In Vienna, Anna met Boris, Carla and Dmitri at the station.'},
                 {'id': 'L002', 'text': 'Boris carried the money. Carla carried the papers.'},
                 {'id': 'L003', 'text': 'Dmitri watched Anna. Nobody in Vienna watched Dmitri.'}]
        out = core.comprehension_signals(dense, [], 150, 'en')
        self.assertTrue(any('names to hold' in w and 'Dmitri' in w for w in out), out)
        simple = [{'id': 'L001', 'text': 'The cat sat on the warm mat.'},
                  {'id': 'L002', 'text': 'It slept all afternoon, and nothing else happened.'}]
        self.assertEqual(core.comprehension_signals(simple, [], 150, 'en'), [])
        passing = [{'id': 'L001', 'text': 'He read Proust, Joyce, Woolf and Mann that winter.'}]   # heard once: no load
        self.assertEqual(core.comprehension_signals(passing, [], 150, 'en'), [])
        self.assertEqual(core.comprehension_signals(dense, [], 150, 'de'), [])                    # every noun capitalised

    def test_a_name_returning_after_a_long_absence_is_named(self):
        core = self.core()
        filler = ' '.join(['the river kept on rising through the long wet spring'] * 50)
        lines = [{'id': 'L001', 'text': 'Eliza wrote the first letter.'}, {'id': 'L002', 'text': filler},
                 {'id': 'L003', 'text': 'Then Eliza wrote again.'}]
        out = core.comprehension_signals(lines, [], 150, 'en')
        self.assertTrue(any('"Eliza" returns' in w for w in out), out)

    def test_the_recorded_narration_times_the_names_to_hold(self):
        # starts (2026-12-10): once the narration is recorded, each line's measured start (the film's clock) places its
        # names; a line the starts do not hold is placed by the running forecast, counted on from the line before it
        core = self.core()
        lines = [{'id': 'L001', 'text': 'At the gate, Anna met Boris.'},
                 {'id': 'L002', 'text': 'Later that day came Carla, then Dmitri.'},
                 {'id': 'L003', 'text': 'So Anna paid Boris, and Carla paid Dmitri.'}]
        forecast = core.comprehension_signals(lines, [], 150, 'en')
        self.assertTrue(any(w.startswith('L001-L002: 4 names to hold') for w in forecast), forecast)
        self.assertEqual(core.comprehension_signals(lines, [], 150, 'en', starts=None), forecast)   # unchanged without
        # the voice held a long silence before L002: the four names no longer arrive inside one window
        apart = core.comprehension_signals(lines, [], 150, 'en', starts={'L001': 0.0, 'L002': 45.0, 'L003': 48.0})
        self.assertFalse([w for w in apart if 'names to hold' in w], apart)
        # only L002 measured: L003 is counted on from L002's measured start, L001 stays on the forecast
        part = core.comprehension_signals(lines, [], 150, 'en', starts={'L002': 45.0})
        self.assertFalse([w for w in part if 'names to hold' in w], part)
        # a long recorded gap makes a name return after a long absence, which the forecast never saw
        thin = [{'id': 'L001', 'text': 'Eliza wrote the first letter.'}, {'id': 'L002', 'text': 'Nothing came back.'},
                {'id': 'L003', 'text': 'Then Eliza wrote again.'}]
        self.assertFalse([w for w in core.comprehension_signals(thin, [], 150, 'en') if 'returns' in w])
        late = core.comprehension_signals(thin, [], 150, 'en', starts={'L001': 1.0, 'L002': 3.0, 'L003': 250.0})
        self.assertTrue(any(w.startswith('L003: "Eliza" returns after about 4.') for w in late), late)

    def test_a_beat_leans_only_on_what_came_before_unless_it_is_held_back_on_purpose(self):
        core = self.core()
        lines = [{'id': f'L{i:03d}', 'text': 'words'} for i in range(1, 7)]
        beats = [{'id': 'B1', 'line_start': 1, 'line_end': 2},
                 {'id': 'B2', 'line_start': 3, 'line_end': 4, 'depends_on': [{'what': 'who the courier is', 'from': 'B1'}]},
                 {'id': 'B3', 'line_start': 5, 'line_end': 6}]
        self.assertEqual(core.beat_dependency_issues(beats, lines), [])
        beats[1]['depends_on'] = [{'what': 'the courier is the sister', 'from': 'B3'}]
        self.assertTrue(any('depends_on_later_B3' in x for x in core.beat_dependency_issues(beats, lines)))
        beats[1]['depends_on'] = [{'what': 'the courier is the sister', 'withheld': 'the reveal lands harder if the viewer '
                                   'meets her as a stranger first', 'revealed_in': 'L006'}]
        self.assertEqual(core.beat_dependency_issues(beats, lines), [])                # a mystery on purpose
        beats[1]['depends_on'] = [{'what': 'the courier is the sister', 'withheld': 'later', 'revealed_in': 'B1'}]
        out = core.beat_dependency_issues(beats, lines)
        self.assertTrue(any('withheld_needs_why' in x for x in out) and any('is_not_later' in x for x in out), out)

    def test_a_residual_pause_counts_its_cue_once_before_the_line_is_measured(self):
        core = self.core()
        why = {'pause_purpose': 'the reveal needs a moment to land with the viewer',
               'pause_picture': 'the empty chair stays on screen the whole time',
               'pause_sound': 'the bed carries on quietly under the silence',
               'pause_landing': 'the line falls and settles on its last word',
               'pause_resume': 'the next line starts again plainly and quietly'}
        with tempfile.TemporaryDirectory() as td:
            rd = Path(td)/'run'
            save(rd/'state.json', {'schema': 'static-youtube-longform-v1', 'run': 'r'})
            gap = core.DEFAULT_NATURAL_GAP_S
            cued = [{'id': 'L001', 'text': 'He asked them to stand by.', 'pause_total_s': 3.0, 'pause_via': 'edit', **why},
                    {'id': 'L002', 'text': '[short pause] Nobody answered.'}]
            row = [h for h in core.hold_facts(rd, 1, cued)['holds'] if h['line'] == 'L001'][0]
            cue = core.tag_cost_s('[short pause]')
            self.assertGreater(cue, 0)                                       # never assumed to take no time
            self.assertAlmostEqual(row['added_s'], round(max(0.0, 3.0 - gap - cue), 2))
            plain = [dict(cued[0]), {'id': 'L002', 'text': 'Nobody answered.'}]
            row = [h for h in core.hold_facts(rd, 1, plain)['holds'] if h['line'] == 'L001'][0]
            self.assertAlmostEqual(row['added_s'], round(3.0 - gap, 2))

    def test_a_pause_cue_topped_up_by_the_edit_is_a_residual_only_in_the_whole_silence_form(self):
        core = self.core()
        why = {'pause_purpose': 'the reveal needs a moment to land with the viewer',
               'pause_picture': 'the empty chair stays on screen the whole time',
               'pause_sound': 'the bed carries on quietly under the silence',
               'pause_landing': 'the line falls and settles on its last word',
               'pause_resume': 'the next line starts again plainly and quietly'}
        lines = [{'id': 'L001', 'text': 'He asked them to stand by.', 'pause_total_s': 1.6, 'pause_via': 'edit', **why},
                 {'id': 'L002', 'text': '[pause] Nobody answered.'}]
        plan, issues = core.script_pause_plan(lines)
        self.assertEqual(issues, [])
        self.assertTrue(plan[0]['residual_of_tag'])
        older = [dict(lines[0], pause_total_s=None, pause_after_s=1.5), lines[1]]
        older[0].pop('pause_total_s')
        plan, issues = core.script_pause_plan(older)
        self.assertTrue(any('edit_hold_and_a_pause_tag_at_once' in x for x in issues), issues)


class ReadabilityAndAnchorTests(unittest.TestCase):
    """Brief #4 (2026-11-22): drawn words a viewer can read, and sounds that move with the story when the narration is
    re-recorded or a hold changes."""

    def core(self):
        spec = importlib.util.spec_from_file_location('static_core_w67', TOOL)
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        return m

    def test_small_short_or_covered_words_are_named_and_a_clear_label_is_not(self):
        core = self.core()
        with tempfile.TemporaryDirectory() as td:
            mov = Path(td)/'D01.mov'
            save(mov.with_suffix('.json'), {'dur_s': 6.0, 'elements': [
                {'type': 'text', 'text': 'CALAIS', 'size': 0.018, 'at': [0.6, 0.3], 'in': {'start_s': 1.0}},
                {'type': 'text', 'text': 'TWO HUNDRED SHIPS', 'size': 0.04, 'at': [0.3, 0.84], 'in': {'start_s': 1.0}},
                {'type': 'text', 'text': 'GONE', 'size': 0.04, 'at': [0.3, 0.2], 'in': {'start_s': 1.0},
                 'out': {'start_s': 1.6}},
                {'type': 'text', 'text': 'LONDON', 'size': 0.035, 'at': [0.4, 0.3], 'in': {'start_s': 0.5}},
                {'type': 'line', 'points': [[0, 0], [1, 1]]}]})
            out = core.drawing_readability([{'file': str(mov)}], captions_on=True)
            self.assertTrue(any('"CALAIS"' in w and 'small' in w for w in out), out)
            self.assertTrue(any('"TWO HUNDRED SHIPS"' in w and 'caption band' in w for w in out), out)
            self.assertTrue(any('"GONE"' in w and 'on screen 0.6 s' in w for w in out), out)
            self.assertFalse([w for w in out if '"LONDON"' in w])
            self.assertFalse([w for w in core.drawing_readability([{'file': str(mov)}], captions_on=False)
                              if 'caption band' in w])

    def test_stamps_counters_and_cards_are_read_where_the_moving_still_puts_them(self):
        core = self.core()
        with tempfile.TemporaryDirectory() as td:
            mov = Path(td)/'D09.mov'
            save(mov.with_suffix('.json'), {'dur_s': 4.0, 'still_motion': {'scale': [1.0, 1.2], 'x': [0, 0], 'y': [0, 0]},
                                            'elements': [
                {'type': 'stamp', 'id': 's', 'text': 'INVENTED', 'size': 0.03, 'at': [0.5, 0.75], 'in': {'start_s': 0.5}},
                {'type': 'counter', 'id': 'n', 'from': 0, 'to': 1500, 'suffix': ' MEN', 'size': 0.018, 'at': [0.5, 0.3],
                 'in': {'start_s': 0.5, 'dur_s': 1.0}},
                {'type': 'card', 'id': 'c', 'center': [0.5, 0.45], 'lines': ['A NAME'], 'text_size': 0.03,
                 'in': {'kind': 'drop', 'start_s': 0.2}}]})
            out = core.drawing_readability([{'file': str(mov)}], captions_on=True)
            self.assertTrue(any('"INVENTED"' in w and 'caption band' in w for w in out), out)   # only at the end of the push
            self.assertTrue(any('"1,500 MEN"' in w and 'small' in w for w in out), out)
            self.assertFalse([w for w in out if '"A NAME"' in w])

    def test_a_sound_anchored_to_the_story_moves_when_the_narration_moves(self):
        core = self.core()
        with tempfile.TemporaryDirectory() as td:
            rd = Path(td)/'run'
            save(rd/'state.json', {'schema': 'static-youtube-longform-v1', 'run': 'r'})
            ep = rd/'70-edit/video-01/edit-plan.json'
            cap = rd/'70-edit/video-01/captions.json'
            lt = rd/'50-audio/video-01/line-times.json'
            save(ep, {'holds': [{'after_line': 'L001', 'at_audio_s': 2.5, 'hold_s': 1.0,
                                 'times_in_edit': {'silence_from_s': 2.2, 'silence_to_s': 3.8}}]})
            save(cap, {'words': [{'w': 'One', 'line': 'L001', 's': 0.2, 'e': 2.2},
                                 {'w': 'Two', 'line': 'L002', 's': 3.8, 'e': 6.0}]})
            save(lt, {'lines': [{'id': 'L001', 'start_s': 0.2, 'end_s': 2.2, 'gap_span_s': [2.2, 2.8]},
                                {'id': 'L002', 'start_s': 2.8, 'end_s': 5.0, 'gap_span_s': [5.0, 5.6]}]})
            beds = Path(td)/'beds.json'
            save(beds, {'beds': [{'id': 'M1', 'at': 2.6, 'end': 6.3}]})
            res = cli('sound-anchors', '--run', rd, '--video', 1, '--file', beds, '--to-anchors')
            b = json.loads(beds.read_text(encoding='utf-8'))['beds'][0]
            self.assertEqual(b['at_anchor'], {'line': 'L001', 'at': 'silence_start', 'offset_s': 0.4})
            self.assertEqual(b['end_anchor']['line'], 'L002')
            # a re-recording makes L001 1.5 s longer: the bed enters at the same moment of the story
            save(ep, {'holds': [{'after_line': 'L001', 'at_audio_s': 4.0, 'hold_s': 1.0,
                                 'times_in_edit': {'silence_from_s': 3.7, 'silence_to_s': 5.3}}]})
            save(cap, {'words': [{'w': 'One', 'line': 'L001', 's': 0.2, 'e': 3.7},
                                 {'w': 'Two', 'line': 'L002', 's': 5.3, 'e': 7.5}]})
            save(lt, {'lines': [{'id': 'L001', 'start_s': 0.2, 'end_s': 3.7, 'gap_span_s': [3.7, 4.3]},
                                {'id': 'L002', 'start_s': 4.3, 'end_s': 6.5, 'gap_span_s': [6.5, 7.1]}]})
            res = cli('sound-anchors', '--run', rd, '--video', 1, '--file', beds, '--resolve')
            b = json.loads(beds.read_text(encoding='utf-8'))['beds'][0]
            self.assertAlmostEqual(b['at'], 4.1)
            self.assertAlmostEqual(b['end'], 7.8)
            self.assertEqual(len(res['changed']), 2)
            # a sound that belongs to a word follows that word; a hand-written anchor survives --to-anchors
            sfx = Path(td)/'sfx.json'
            save(sfx, {'sfx': [{'id': 'key', 'at': 0.0, 'at_anchor': {'line': 'L002', 'at': 'word', 'word': 1,
                                                                       'offset_s': -0.1}}]})
            res = cli('sound-anchors', '--run', rd, '--video', 1, '--file', sfx, '--to-anchors')
            self.assertEqual(res['anchors_kept'], ['key.at'])
            cli('sound-anchors', '--run', rd, '--video', 1, '--file', sfx, '--resolve')
            self.assertAlmostEqual(json.loads(sfx.read_text(encoding='utf-8'))['sfx'][0]['at'], 5.2)


class SignificanceTests(unittest.TestCase):
    """What happened, why it matters, whether it paid (brief #5, 2026-11-23): planned for key moments, asked of both
    readers, turned into findings. The code enforces the process; weighing a reader's account is the director's."""

    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location('static_core_significance', TOOL)
        cls.core = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.core)

    def lines(self, n=12):
        return [{'id': f'L{i:03}', 'text': 'words'} for i in range(1, n + 1)]

    def dev(self, **kw):
        d = {'lines': 'L007-L012', 'what_happened': 'the bridge plan is abandoned', 'why_it_matters': 'the town stays cut off',
             'would_be_different': 'the town would have its bridge by winter', 'learned_when': 'before',
             'why_from': 'the video', 'event': 'clear', 'significance': 'clear', 'reward': 'landed'}
        d.update(kw)
        return d

    def test_a_key_moment_says_what_it_means_and_what_must_come_first(self):
        c, lines = self.core, self.lines()
        beats = [{'id': 'B01', 'line_start': 1, 'line_end': 6},
                 {'id': 'B02', 'line_start': 7, 'line_end': 12, 'key_moment': 'the reveal'}]
        self.assertIn('beat_B02_key_moment_needs_what_it_means:significance.matters_because',
                      c.beat_significance_issues(beats, lines))
        beats[1]['significance'] = {'matters_because': 'the plan the viewer trusted could never have worked',
                                    'reward': 'the oh of the hidden constraint'}
        self.assertTrue(any('must_know_first' in x for x in c.beat_significance_issues(beats, lines)))
        beats[1]['depends_on'] = [{'what': 'what the plan was meant to achieve', 'from': 'B01'}]
        self.assertEqual(c.beat_significance_issues(beats, lines), [])
        # Case D: a punchline's significance is its setup, not danger.
        joke = [{'id': 'B01', 'line_start': 1, 'line_end': 12, 'key_moment': 'the punchline',
                 'significance': {'matters_because': 'the absurd rule from the start finally bites its own maker',
                                  'reward': 'a laugh', 'self_contained': 'the setup sits in the same beat'}}]
        self.assertEqual(c.beat_significance_issues(joke, lines), [])
        # Case E (turned around, the owner, 2026-12-10): a contested consequence told plainly asks for no hedge, and a
        # certainty of any word, or a hedge line that is not in the script, is not checked
        beats[1]['significance']['certainty'] = 'contested'
        self.assertEqual(c.beat_significance_issues(beats, lines), [])
        beats[1]['significance'].update(certainty='a legend told as fact', hedge='L099')
        self.assertEqual(c.beat_significance_issues(beats, lines), [])
        self.assertEqual(c.beat_significance_issues([{'id': 'B03', 'line_start': 1, 'line_end': 2}], lines), [])

    def test_following_meaning_and_payoff_fail_separately(self):
        c = self.core
        f = lambda *ds: c.development_findings('script', list(ds), set())
        # Case A: the events are clear, why they matter is not, or the reader only knew it from elsewhere.
        a = f(self.dev(significance='unclear', why_it_matters='I could not tell'))
        self.assertEqual((a[0]['id'], a[0]['severity']), ('S1', 'major'))
        self.assertIn('the bridge plan is abandoned', a[0]['problem'])            # the reader's own words, quoted
        outside = f(self.dev(why_from='my own knowledge'))
        self.assertEqual(outside[0]['severity'], 'major')
        self.assertIn('own knowledge', outside[0]['problem'])
        # Case B: significance already established: nothing is added for its own sake.
        self.assertEqual(f(self.dev()), [])
        # Case C: a mystery held on purpose is not a gap.
        self.assertEqual(f(self.dev(significance='withheld', why_it_matters='not yet, and I want to know')), [])
        # Case D: an unconventional reward is the video's own; no stakes demanded.
        self.assertEqual(f(self.dev(reward='not the point here', what_happened='the cat finally learns the door')), [])
        # Partly clear, or a payoff that missed: minor, still answered.
        self.assertEqual([x['severity'] for x in f(self.dev(significance='partly'), self.dev(reward='missed'))],
                         ['minor', 'minor'])
        self.assertEqual(f(self.dev(event='unclear'))[0]['severity'], 'major')
        self.assertEqual(c.development_findings('script', [self.dev(significance='unclear')], {'S1'})[0]['id'], 'S2')

    def test_the_developments_follow_the_format(self):
        c = self.core
        order = [f'L{i:03}' for i in range(1, 13)]
        self.assertTrue(c.development_problems('script', [], order))
        self.assertEqual(c.development_problems('script', [self.dev()], order), [])
        bad = c.development_problems('script', [self.dev(lines='L099', significance='sort of')], order)
        self.assertTrue(any('"lines"' in x for x in bad) and any('"significance"' in x for x in bad))
        self.assertEqual(c.development_problems('final', [dict(self.dev(), at='05:16-06:07')], order), [])
        # The two answers added by brief 3 are owed only by readers who were asked them (round 8 was brief 2).
        old = {k: v for k, v in self.dev().items() if k not in ('would_be_different', 'learned_when')}
        self.assertEqual(c.development_problems('script', [old], order, 2), [])
        self.assertTrue(any('learned_when' in x for x in c.development_problems('script', [old], order, 3)))

    def test_a_reason_that_arrives_only_afterwards_is_major_on_a_key_moment(self):
        # The real case (2026-11-23): the trick's result was clear, why it mattered came 40 s later as a verdict.
        c = self.core
        order = [f'L{i:03}' for i in range(1, 13)]
        key = {'id': 'B02', 'key_moment': 'the turning point'}
        late = self.dev(learned_when='only afterwards', why_it_matters='the generals said it tipped the balance')
        on_key = c.development_findings('script', [late], set(), [(key, 7, 12)], order)
        self.assertEqual((on_key[0]['severity'], on_key[0]['lines']), ('major', 'L007-L012'))
        self.assertIn('B02', on_key[0]['problem'])
        # Elsewhere, a setup clear at the time that pays off later is ordinary craft (reader test D: a planted rule
        # called back in the last line); only partly clear at the time, it is a minor finding.
        self.assertEqual(c.development_findings('script', [late], set(), [(key, 1, 3)], order), [])
        partly = dict(late, significance='partly')
        self.assertEqual(c.development_findings('script', [partly], set(), [(key, 1, 3)], order)[0]['severity'], 'minor')
        # Case A on the real failure (reader test A): the turning point only partly carried its meaning -> major there.
        half = self.dev(significance='partly', learned_when='at the moment')
        self.assertEqual(c.development_findings('script', [half], set(), [(key, 7, 12)], order)[0]['severity'], 'major')
        self.assertEqual(c.development_findings('script', [self.dev(learned_when='never')], set())[0]['severity'],
                         'major')
        # Case C again: a mystery held on purpose is never a finding, whenever its reason comes.
        held = self.dev(significance='withheld', learned_when='only afterwards')
        self.assertEqual(c.development_findings('script', [held], set(), [(key, 7, 12)], order), [])
        # Case B: given before the moment, nothing is asked for.
        self.assertEqual(c.development_findings('script', [self.dev()], set(), [(key, 7, 12)], order), [])

    def test_a_key_moment_the_reader_never_named_is_checked(self):
        c = self.core
        with tempfile.TemporaryDirectory() as td:
            vd = Path(td)
            save(vd / 'beat-map.json', {'beats': [{'id': 'B01', 'line_start': 1, 'line_end': 6},
                                                  {'id': 'B02', 'line_start': 7, 'line_end': 12, 'key_moment': 'the reveal',
                                                   'significance': {'matters_because': 'it changes what the plan meant'}}]})
            order = [f'L{i:03}' for i in range(1, 13)]
            miss = c.key_moment_findings(Path(td), vd, 1, 'script', [self.dev(lines='L001-L003')], order, set())
            self.assertEqual((miss[0]['id'], miss[0]['severity'], miss[0]['lines']), ('K1', 'minor', ['L007-L012']))
            self.assertIn('it changes what the plan meant', miss[0]['problem'])
            self.assertEqual(c.key_moment_findings(Path(td), vd, 1, 'script', [self.dev()], order, set()), [])

    def test_mixed_answers_missing_reasons_and_could_not_tell(self):
        # Audit 2026-11-23: a label alone is not an account, and an answer naming two choices is read by the worse one.
        c = self.core
        self.assertEqual(c._choice('the video, partly my own knowledge', c.DEV_FROM), 'my own knowledge')
        self.assertEqual(c._choice('clear, though only partly', c.DEV_SIGNIFICANCE), 'partly')
        self.assertEqual(c._choice('unclear', c.DEV_SIGNIFICANCE), 'unclear')        # "clear" inside "unclear" is not read
        self.assertEqual(c._choice('clear', c.DEV_SIGNIFICANCE), 'clear')
        self.assertIsNone(c._choice('mostly clear', c.DEV_SIGNIFICANCE))             # not a choice: the format is asked again
        # two choices after a hedge word are still two choices (2026-11-25, a real read): the worse one
        self.assertEqual(c._choice('partly before, partly only afterwards', c.DEV_WHEN), 'only afterwards')
        self.assertIsNone(c._choice('mostly before', c.DEV_WHEN))
        order = [f'L{i:03}' for i in range(1, 13)]
        silent = self.dev()
        silent.pop('why_it_matters')
        self.assertTrue(any('why_it_matters' in p for p in c.development_problems('script', [silent], order, 4)))
        self.assertFalse(any('why_it_matters' in p for p in c.development_problems('script', [silent], order, 3)))
        key = {'id': 'B02', 'key_moment': 'the turning point'}
        blank = self.dev(would_be_different='I could not tell')                     # "clear", but no account behind it
        self.assertEqual(c.development_findings('script', [blank], set())[0]['severity'], 'minor')
        self.assertEqual(c.development_findings('script', [blank], set(), [(key, 7, 12)], order)[0]['severity'], 'major')
        mixed = self.dev(why_from='the video, partly my own knowledge')
        self.assertIn('own knowledge', c.development_findings('script', [mixed], set())[0]['problem'])

    def test_what_happened_and_the_payoff_count_on_a_key_moment(self):
        # Audit 2026-11-23: the three judgements each count; on a key moment, half-followed events and a missed payoff
        # are major, as half a meaning already was.
        c = self.core
        order = [f'L{i:03}' for i in range(1, 13)]
        key = {'id': 'B02', 'key_moment': 'the turning point'}
        on = lambda d: [x['severity'] for x in c.development_findings('script', [d], set(), [(key, 7, 12)], order)]
        off = lambda d: [x['severity'] for x in c.development_findings('script', [d], set())]
        self.assertEqual((on(self.dev(event='partly')), off(self.dev(event='partly'))), (['major'], ['minor']))
        self.assertEqual((on(self.dev(reward='missed')), off(self.dev(reward='missed'))), (['major'], ['minor']))
        self.assertEqual((on(self.dev(reward='partly')), off(self.dev(reward='partly'))), (['minor'], []))
        missed = c.development_findings('script', [self.dev(reward='missed')], set(), [(key, 7, 12)], order)[0]
        self.assertIn('did not land', missed['problem'])
        self.assertIn('B02', missed['problem'])
        self.assertIn('payoff', missed['suggestion'])                              # the advice follows the cause
        half = c.development_findings('script', [self.dev(event='partly')], set())[0]
        self.assertIn('easy to follow', half['suggestion'])
        # Case B still holds: a clear, landed development asks for nothing.
        self.assertEqual(on(self.dev()), [])

    def test_where_a_hedge_sits_is_never_checked(self):
        # the owner, 2026-12-10: whether and where a moment is qualified is the niche's way of telling, never a check
        c, lines = self.core, self.lines()
        sig = {'matters_because': 'the plan may have changed what the other side did next', 'reward': 'an honest answer',
               'self_contained': 'everything it needs is said inside the moment', 'certainty': 'contested'}
        beats = [{'id': 'B01', 'line_start': 1, 'line_end': 6},
                 {'id': 'B02', 'line_start': 7, 'line_end': 12, 'key_moment': 'the turning point',
                  'significance': dict(sig, hedge='L002')}]
        self.assertEqual(c.beat_significance_issues(beats, lines), [])
        beats[1]['significance'].pop('hedge')
        self.assertEqual(c.beat_significance_issues(beats, lines), [])

    def test_key_moments_are_weighed_as_sealed_with_the_packet(self):
        c = self.core
        with tempfile.TemporaryDirectory() as td:
            vd = Path(td)
            save(vd / 'beat-map.json', {'beats': [{'id': 'B02', 'line_start': 7, 'line_end': 12}]})   # mark gone now
            order = [f'L{i:03}' for i in range(1, 13)]
            meta = {'key_moment_spans': [{'beat': 'B02', 'lo': 7, 'hi': 12, 'key_moment': 'the turning point',
                                          'matters_because': 'it changes what the plan meant'}]}
            spans = c.review_spans(meta, Path(td), vd, 1, 'script', order)
            self.assertEqual([(b['id'], lo, hi) for b, lo, hi in spans], [('B02', 7, 12)])
            half = self.dev(significance='partly')
            self.assertEqual(c.development_findings('script', [half], set(), spans, order)[0]['severity'], 'major')
            unnamed = c.key_moment_findings(Path(td), vd, 1, 'script', [self.dev(lines='L001-L003')], order, set(), spans)
            self.assertIn('it changes what the plan meant', unnamed[0]['problem'])
            self.assertEqual(c.review_spans({}, Path(td), vd, 1, 'script', order), [])   # an older packet: read now

    def test_a_new_export_always_gets_its_own_final_read(self):
        c = self.core
        with tempfile.TemporaryDirectory() as td:
            vd = Path(td)
            rv = vd / 'reviews'
            for r in (1, 2, 3):
                save(rv / f'final-r{r}.json', {'kind': 'final', 'round': r, 'findings': [],
                                               'findings_sha256': c.canonical_sha([]), 'subject_sha256': 'seen'})
                save(rv / f'final-r{r}-answers.json', {'answers': {}})
            self.assertNotIn('final_review_outdated', c.review_state(vd, 'final', 'seen')['issues'])
            self.assertIn('final_review_outdated', c.review_state(vd, 'final', 'never-read')['issues'])   # past round 2 too
            rec = json.loads((rv / 'final-r3.json').read_text(encoding='utf-8'))
            save(rv / 'final-r3.json', dict(rec, findings_outside_reader_folder=True, findings_from='C:/elsewhere/f.json'))
            self.assertTrue(any('outside the reader' in w for w in c.review_state(vd, 'final', 'seen')['warnings']))

    def test_both_readers_are_asked_the_three_things(self):
        for brief in (self.core.SCRIPT_BRIEF, self.core.FINAL_BRIEF):
            for want in ('why_from', 'my own knowledge', 'withheld', 'not the point here', 'ONLY what',
                         'would_be_different', 'learned_when', 'only afterwards', 'not their first'):
                self.assertIn(want, brief)
            for never in ('English', 'trick fooled'):                    # no one language, no one film's failure
                self.assertNotIn(never, brief)
        self.assertNotIn('meant to feel like', self.core.FINAL_BRIEF)    # the final reader is not told the intent
        self.assertIn('not told what any part is meant to do', self.core.FINAL_BRIEF)


class StillTouchupTests(unittest.TestCase):
    """still_touchup.py: never blurs or erases; a crisp mark keeps the original and records the edit (manual 04)."""

    def test_paint_puts_a_shape_where_the_model_drew_it_wrong(self):
        spec = importlib.util.spec_from_file_location('still_touchup_paint', TOOL.parent / 'still_touchup.py')
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        from PIL import Image
        im = Image.new('RGB', (200, 100), (240, 235, 220))
        out = m.apply_regions(im, [{'mode': 'paint', 'fill': '#202020', 'soft': 0,
                                    'poly': [[100, 48], [170, 50], [100, 52]]}])
        self.assertLess(sum(out.getpixel((140, 50))), 200)            # the hand is there, pointing right
        self.assertEqual(out.getpixel((140, 20)), (240, 235, 220))    # nothing else changed
        with self.assertRaises(ValueError):
            m.apply_regions(im, [{'mode': 'paint', 'poly': [[0, 0], [1, 1]]}])

    def make_still(self, td):
        from PIL import Image
        run = Path(td)/'run'
        stills = run/'60-visuals/video-01/stills'
        stills.mkdir(parents=True)
        Image.new('RGB', (320, 180), (200, 190, 170)).save(stills/'S001.png')
        tool = ROOT/'scripts'/'still_touchup.py'
        spec = Path(td)/'spec.json'
        run_tool = lambda *a: subprocess.run([sys.executable, str(tool), '--run', str(run), '--video', '1', '--spec', str(spec), *a],
                                             capture_output=True, text=True, encoding='utf-8')
        return run, stills, spec, run_tool

    def test_blur_and_erase_are_refused_and_the_still_is_untouched(self):
        with tempfile.TemporaryDirectory() as td:
            run, stills, spec, run_tool = self.make_still(td)
            before = (stills/'S001.png').read_bytes()
            for region in ({'mode': 'soften', 'sigma': 3, 'poly': [[200, 100], [300, 100], [300, 170]]},
                           {'mode': 'erase', 'size': 15, 'poly': [[30, 30], [160, 30], [160, 70]]}):
                save(spec, {'shot': 'S001', 'why': 'made-up print on the newspaper', 'regions': [region]})
                for extra in ((), ('--apply',)):
                    r = run_tool(*extra)
                    self.assertEqual(r.returncode, 2, r.stdout)
                    self.assertIn('refused', json.loads(r.stdout.strip().splitlines()[-1])['error'])
            self.assertEqual((stills/'S001.png').read_bytes(), before)            # nothing blurred or erased
            self.assertFalse((run/'60-visuals/video-01/stills-postprocess.json').exists())
            self.assertFalse((run/'60-visuals/video-01/stills-history').exists())

    def test_a_supplied_or_edited_picture_is_checked_kept_and_recorded(self):
        import hashlib
        from PIL import Image
        with tempfile.TemporaryDirectory() as td:
            run, stills, spec, run_tool = self.make_still(td)
            f = stills/'S001.png'
            before = f.read_bytes()
            key = os.path.normcase(str(f.resolve()))
            save(run/'60-visuals/video-01/stills-provenance.json',
                 {'images': {key: {'shot_id': 'S001', 'file_sha256': hashlib.sha256(before).hexdigest()}}})
            tool = ROOT/'scripts'/'still_touchup.py'
            rp = lambda *a: subprocess.run([sys.executable, str(tool), '--run', str(run), '--video', '1', *a],
                                           capture_output=True, text=True, encoding='utf-8')
            square = Path(td)/'square.png'
            Image.new('RGB', (300, 300), (10, 20, 30)).save(square)
            r = rp('--replace', str(square), '--shot', 'S001', '--kind', 'edited', '--why',
                   'a colour corrected version of the still', '--apply')
            self.assertEqual(r.returncode, 2)                                  # another shape: it would be stretched
            self.assertEqual(f.read_bytes(), before)
            wide = Path(td)/'wide.png'
            Image.new('RGB', (640, 360), (10, 20, 30)).save(wide)
            self.assertEqual(rp('--replace', str(wide), '--shot', 'S001', '--kind', 'user_supplied', '--why',
                                'short').returncode, 2)                        # no real reason given
            save(run/'60-visuals/video-01/stills-postprocess.json',
                 {'edits': [{'shot_id': 'S001', 'at': '2026-11-22T10:00:00+00:00',
                             'regions': [{'mode': 'soften', 'sigma': 3, 'poly': [[0, 0], [9, 0], [9, 9]]}]}]})
            r = rp('--replace', str(wide), '--shot', 'S001', '--kind', 'user_supplied', '--why',
                   'the user painted this shot themselves', '--apply')
            out = json.loads(r.stdout.strip().splitlines()[-1])
            self.assertTrue(out['applied'], r.stdout + r.stderr)
            with Image.open(f) as im:
                self.assertEqual(im.size, (320, 180))                           # fitted to the still's size
            self.assertEqual((run/'60-visuals/video-01/stills-history/S001-before-replace-1.png').read_bytes(), before)
            edits = json.loads((run/'60-visuals/video-01/stills-postprocess.json').read_text(encoding='utf-8'))['edits']
            rec = edits[-1]
            self.assertEqual((rec['mode'], rec['kind']), ('replace', 'user_supplied'))
            self.assertTrue(edits[0].get('superseded_at'))                     # the old blur no longer stands
            self.assertIn('replaced by a checked user_supplied picture', edits[0]['superseded_by'])
            prov = json.loads((run/'60-visuals/video-01/stills-provenance.json').read_text(encoding='utf-8'))
            self.assertEqual(prov['images'][key]['file_sha256'], hashlib.sha256(f.read_bytes()).hexdigest())

    def test_a_crisp_mark_keeps_the_original_records_the_edit_and_moves_the_fingerprint(self):
        import hashlib
        from PIL import Image
        with tempfile.TemporaryDirectory() as td:
            run, stills, spec, run_tool = self.make_still(td)
            f = stills/'S001.png'
            before = f.read_bytes()
            key = os.path.normcase(str(f.resolve()))
            save(run/'60-visuals/video-01/stills-provenance.json',
                 {'images': {key: {'shot_id': 'S001', 'file_sha256': hashlib.sha256(before).hexdigest()}}})
            save(spec, {'shot': 'S001', 'why': 'the clock needs its three o\'clock dot',
                        'regions': [{'mode': 'text', 'text': '9', 'at': [250, 50], 'size': 30},
                                    {'mode': 'paint', 'fill': '#202020', 'soft': 0, 'poly': [[100, 98], [170, 100], [100, 102]]}]})
            r = run_tool()
            out = json.loads(r.stdout.strip().splitlines()[-1])
            self.assertTrue(out['ok']); self.assertFalse(out['applied'])
            self.assertEqual(f.read_bytes(), before)                          # a preview changes nothing
            r = run_tool('--apply')
            out = json.loads(r.stdout.strip().splitlines()[-1])
            self.assertTrue(out['applied'])
            hist = run/'60-visuals/video-01/stills-history/S001-before-touchup-1.png'
            self.assertEqual(hist.read_bytes(), before)                        # the original is kept untouched
            fixed = Image.open(f).convert('L')
            self.assertLess(fixed.crop((238, 36, 262, 64)).getextrema()[0], 90)  # the painted numeral is there
            self.assertLess(fixed.getpixel((140, 100)), 90)                    # and the shape
            self.assertEqual(fixed.getpixel((40, 160)), Image.open(hist).convert('L').getpixel((40, 160)))   # nothing else
            rec = json.loads((run/'60-visuals/video-01/stills-postprocess.json').read_text(encoding='utf-8'))
            self.assertEqual(rec['edits'][0]['shot_id'], 'S001')
            self.assertIn('content-review', out['next'])
            prov = json.loads((run/'60-visuals/video-01/stills-provenance.json').read_text(encoding='utf-8'))
            self.assertEqual(prov['images'][key]['file_sha256'], hashlib.sha256(f.read_bytes()).hexdigest())
            run_tool('--apply')                                                # a second mark never overwrites the first original
            self.assertTrue((run/'60-visuals/video-01/stills-history/S001-before-touchup-2.png').is_file())
            save(spec, {'shot': 'S001', 'regions': []})
            r = run_tool('--apply')
            self.assertEqual(r.returncode, 2)                                  # no "why": refused, nothing written


class TopicDiscoveryTests(unittest.TestCase):
    """Topic discovery (2026-11-24, part 2): the subject is researched, compared and chosen within the user's scope;
    whether its material carries the locked length is the director's verdict with its reasons (never a percentage); the
    researched value reaches the beats in the order it needs, the script and the pictures. Each scenario is a different
    niche or scope; nothing asks for a conflict, a climax or a turning point. Since the owner's decision of 2026-12-10
    no source, confidence, hedge or attribution is asked for: the niche's creative profile decides how a film tells
    what it knows (the ledger and claims below stay as data an older run may hold)."""

    LEDGER = ('### S1. A primary record\n- Access: read in full\n'
              '### S2. A field study\n- Access: read: abstract and results\n'
              '### S3. A textbook chapter\n- Access: read in full\n'
              '### S4. A news summary\n- Access: snippet (search result only)\n')
    CLAIMS = {'claims': [
        {'id': 'C01', 'claim': 'the core finding', 'sources': ['S1'], 'confidence': 'confirmed', 'line_refs': ['L003']},
        {'id': 'C02', 'claim': 'a supporting detail', 'sources': ['S2'], 'confidence': 'likely', 'line_refs': []},
        {'id': 'C03', 'claim': 'what the experts dispute', 'sources': ['S2', 'S3'], 'confidence': 'disputed', 'line_refs': []},
        {'id': 'C04', 'claim': 'a figure seen only in a search summary', 'sources': ['S4'], 'confidence': 'confirmed',
         'line_refs': []},
        {'id': 'C05', 'claim': 'a popular story', 'sources': ['S4'], 'confidence': 'legend', 'line_refs': []}]}
    WHY_NOT = ['its material is thinner and rests on one study', 'it is already the best known story of the field',
               'nothing in it can be shown without inventing pictures']

    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location('static_core_topics', TOOL)
        cls.core = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.core)

    def cand(self, cid, subject, form, what, why, reward, factual=True, material=None, runtime=None, **kw):
        mats = material if material is not None else [
            {'id': 'M1', 'what': f'the core finding of {subject}', 'certainty': 'established', 'claims': ['C01']},
            {'id': 'M2', 'what': f'the consequence of {subject}', 'certainty': 'established', 'claims': ['C01']}]
        c = {'id': cid, 'subject': subject, 'value_form': form, 'factual': factual,
             'what_happens': what, 'why_it_matters': why, 'reward': reward,
             'strongest_material': mats,
             'runtime': runtime if runtime is not None else {
                 'progression': [{'adds': f'what the viewer newly gets from {m["id"]}', 'material': [m['id']]}
                                 for m in mats if m.get('id')],
                 'verdict': 'sustains', 'why': 'the question, its evidence and its consequence fill it without repeats',
                 'natural_minutes': [8, 12]},
             'feasibility': 'stills, maps and drawings can show every step of it'}
        first = next((str(m.get('id')) for m in mats if isinstance(m, dict) and m.get('id')), None)
        c['payoff'] = {'shape': 'builds_to', 'rests_on': [first] if first and factual is not False else [],
                       'why_substantial': f'the viewer finally sees what {subject} changes for people like them',
                       'needs_first': 'what the situation was before it',
                       'worth_the_buildup': 'every step on the way is a small discovery that the payoff then explains'}
        # who wants it (planning rules 8): a real row that was read, the reading in this candidate's own words
        c['appetite'] = {'standing': 'indirect',
                         'looked': [{'where': 'YouTube search, in the browser', 'for': f'{subject} explained', 'reached': True}],
                         'evidence': [{'id': 'Y1', 'what': f'a video near {subject}', 'by': 'a small channel',
                                       'relation': 'neighbour', 'views': '410K', 'age': '4mo ago', 'channel_usual': '60K',
                                       'read': 'listing', 'read_on': '2026-12-05', 'points': 'for',
                                       'shows': 'this audience chose its neighbour when it was offered plainly'}],
                         'reading': f'viewers of this kind chose the neighbour of {subject}, as row {cid} of the look shows',
                         'why_pass': f'at a glance {subject} can read as homework, which is the risk for {cid}'}
        c['promise'] = {'working_title': f'The Story Behind {subject.title()}',
                        'thumbnail_idea': f'one picture of {subject}, with one thing out of place',
                        'viewer_expects': f'to understand {subject} and what it changes for them'}
        c.update(kw)
        return c

    def alt(self, cid='T2', n=0):
        texts = [('a forgotten survey error', 'a small mistake with large effects',
                  'a mapmaker draws a valley a mile too far north and nobody checks',
                  'every later plan inherits the error until a walker finds it',
                  'the pleasure of seeing one wrong line explain a dozen failures'),
                 ('a lighthouse keeper log', 'an ordinary record read closely',
                  'thirty years of weather notes kept by one keeper on one rock',
                  'they show a coast changing faster than anyone noticed at the time',
                  'the quiet shock of a slow change suddenly visible')][n]
        return self.cand(cid, *texts, material=[{'id': 'M1', 'what': f'the record behind {texts[0]}',
                                                 'certainty': 'established', 'sources': ['S2']}])

    def subj(self, cands, chosen='T1', kind='niche', user_words='geography', niche='geography', values=None,
             scope_extra=None, sel_extra=None, **kw):
        alts = [c['id'] for c in cands if c['id'] != chosen]
        s = {'scope': {'kind': kind, 'user_words': user_words, 'niche': niche,
                       **({'understood_as': f'{niche} as its viewers watch it: how places and their people work',
                           'boundary': f'a subject that is not {niche} itself, only told with a {niche} technique'}
                          if kind == 'niche' else {}),
                       **(scope_extra or {})},
             'audience_value': 'this audience comes to understand how the world works, not to collect facts',
             'from_references': [{'ref': 'V001', 'at': '01:10-01:40', 'observed': 'the map zooms out as the cause is named',
                                  'interpretation': 'the relation is shown before it is explained'}],
             'candidates': cands,
             'selection': {'candidate': chosen, 'why': 'its strongest material is surprising, read at the source, and builds',
                           'decisive_material': ['M1'],
                           'over_alternatives': [{'candidate': a, 'why_not': self.WHY_NOT[i % 3]} for i, a in enumerate(alts)],
                           # the outward look and the working promise (planning rules 5)
                           'coverage': {'looked': [{'where': 'YouTube search', 'for': 'the chosen subject, by its usual names'}],
                                        'exists': [{'what': 'a short explainer of it', 'by': 'a science channel',
                                                    'how_it_tells_it': 'the answer in the first minute, then a list of facts'}],
                                        'this_film_adds': 'the finding followed step by step from its source to its consequence'},
                           'promise': {'working_title': 'Why This Place Works The Way It Does',
                                       'thumbnail_idea': 'the place from above with one thing out of place',
                                       'viewer_expects': 'to understand why it works that way and what it changes'},
                           # the audience case (planning rules 8)
                           'audience_case': {'who': 'someone who watches this niche to understand how a place works',
                                             'why_they_click': 'a familiar place with one thing out of place, and a why',
                                             'rests_on': ['Y1'],
                                             'assumes': 'that the neighbour was chosen for its subject and not its maker',
                                             'would_fail_if': 'the title sounds like a lesson; the picture carries the oddity instead'},
                           **(sel_extra or {})},
             'value_to_carry': values if values is not None else [
                 {'id': 'R1', 'what': 'the core finding of the chosen subject', 'why_it_matters': 'it changes how the viewer sees it',
                  'certainty': 'established', 'rests_on': ['M1'], 'payoff': True}]}
        s.update(kw)
        return s

    def check(self, subject, locked_s=600, refs=('V001',), niche='geography', claims=None, ledger=None):
        return self.core.subject_issues(subject, self.LEDGER if ledger is None else ledger, locked_s, refs, niche,
                                        self.CLAIMS if claims is None else claims)

    # ---- different niches: different kinds of value, none of them asked for stakes, a conflict or a climax
    def test_each_niche_brings_its_own_kind_of_value(self):
        for niche, subject, form, what, why, reward in (
                ('history', 'the quiet supply order that decided a campaign', 'a consequential decision',
                 'a clerk moves the depots two weeks before the march', 'without the depots the army could not move',
                 'seeing how a quiet order decided a loud battle'),
                ('geography', 'why a lake turns animals to stone', 'a natural phenomenon explained',
                 'birds that land on the lake are preserved by its water', 'the chemistry turns a myth into a process',
                 'understanding a place that looks like a curse'),
                ('biology', 'how an octopus matches colours it cannot see', 'a surprising mechanism',
                 'its skin reacts to light the eyes cannot sort', 'a body solves what its eyes cannot',
                 'an answer and the honest edge of what is known'),
                ('science', 'the noise that was the oldest light', 'a surprising discovery',
                 'two engineers chase a hiss in their antenna for a year', 'the hiss is left over from the early universe',
                 'hearing the oldest signal there is'),
                ('how-to', 'fixing a squeaking door for good', 'a practical solution',
                 'find which hinge squeaks, then why, then fix the cause', 'most fixes treat the sound and it returns',
                 'a door that stays quiet and the reason it does')):
            iss, _ = self.check(self.subj([self.cand('T1', subject, form, what, why, reward), self.alt()], niche=niche,
                                          user_words=niche), niche=niche)
            self.assertEqual(iss, [], (niche, iss))

    def test_sufficiency_is_judged_from_the_material_never_counted(self):
        c = self.cand('T1', 'why dunes sing', 'a natural phenomenon explained', 'sand avalanches hum at one note',
                      'the note comes from the grains, not the wind', 'a sound that turns into a mechanism')
        c['runtime']['material_minutes'] = 4          # four minutes of notes for a ten-minute lock: no number decides
        self.assertEqual(self.check(self.subj([c, self.alt()]))[0], [])
        c['runtime'].update(verdict='short', shortfall='after the mechanism there is nothing new to show')
        c['runtime']['material_minutes'] = 15         # fifteen minutes of notes, judged short: the verdict decides
        short = 'subject_material_judged_short_for_the_locked_length:choose_another_candidate_or_angle_or_record_' \
                'the_users_decision_in_runtime_decision:never_pad'
        s = self.subj([c, self.alt()])
        self.assertIn(short, self.check(s)[0])
        s['runtime_decision'] = {'decided_by': 'director', 'user_words': 'fine', 'decision': 'we pad it a little'}
        self.assertIn(short, self.check(s)[0])        # only the user decides a shortfall; padding is never the answer
        s['runtime_decision'] = {'decided_by': 'user', 'user_words': 'make it six minutes then',
                                 'decision': 'the length lock is revised to six minutes'}
        self.assertNotIn(short, self.check(s)[0])
        c['runtime'] = {'material_minutes': 12, 'why': 'there is a lot of material on it'}
        iss = self.check(self.subj([c, self.alt()]))[0]
        self.assertIn('subject_candidate_T1_runtime_needs_its_progression:what_the_viewer_newly_gets_step_by_step', iss)
        self.assertIn('subject_candidate_T1_runtime_verdict_must_be:sustains/short/uncertain', iss)
        c['runtime'] = {'progression': [{'adds': 'the question the viewer starts from', 'material': ['M1']},
                                        {'adds': 'the question the viewer starts from', 'material': ['M2']},
                                        {'adds': 'a step with nothing under it at all', 'material': ['M7']},
                                        {'adds': 'the first finding seen again from above', 'material': ['M1']}],
                        'verdict': 'sustains', 'why': 'each step opens the next for this audience'}
        iss, warn = self.check(self.subj([c, self.alt()]))
        self.assertIn('subject_candidate_T1_runtime_step_2_repeats_an_earlier_step', iss)
        self.assertIn('subject_candidate_T1_runtime_step_3_names_material_this_candidate_lacks:M7', iss)
        self.assertIn('subject_candidate_T1_runtime_step_4_uses_only_material_earlier_steps_used:is_it_new_for_the_viewer',
                      warn)                       # a signal, not a refusal: a callback can be new for the viewer

    def test_material_is_asked_only_what_it_is(self):
        # the owner, 2026-12-10: where material was found, how sure it is and how the film says it are the niche's way
        # (its creative profile), never a check: a search summary, a disputed claim, a legend, no claim at all, a claim
        # or a source nobody recorded, any certainty word or none
        def with_material(m):
            return self.subj([self.cand('T1', 'why a lake turns animals to stone', 'a phenomenon explained',
                                        'birds landing on it are preserved', 'the chemistry explains the myth',
                                        'a curse the viewer finally understands', material=[m]), self.alt()])
        m = {'id': 'M1', 'what': 'the water preserves what falls in', 'certainty': 'established', 'claims': ['C04']}
        self.assertEqual(self.check(with_material(m))[0], [])
        for change in ({'claims': ['C03']}, {'claims': ['C05']}, {'claims': [], 'sources': ['S9']}, {'claims': ['C09']},
                       {'certainty': 'a legend, told as the story'}, {'certainty': None, 'hedge': None}):
            m.update(change)
            self.assertEqual(self.check(with_material(m))[0], [], change)
            self.assertEqual(self.check(with_material(m), ledger='', claims={})[0], [], change)
        m['what'] = 'the water'                                        # what it is stays asked
        self.assertIn('subject_candidate_T1_material_M1_missing_what', self.check(with_material(m))[0])

    def test_the_choice_names_its_decisive_material(self):
        c = self.cand('T1', 'the octopus that sees with its skin', 'a surprising mechanism',
                      'its skin reacts to light on its own', 'a body that solves what its eyes cannot',
                      'an answer and its honest edge',
                      material=[{'id': 'M1', 'what': 'the skin reacts to light alone', 'certainty': 'established',
                                 'claims': ['C02']}])
        c['runtime']['progression'] = [{'adds': 'a puzzle, then the skin experiment', 'material': ['M1']}]
        s = self.subj([c, self.alt()])
        self.assertEqual(self.check(s)[0], [])              # a single study: never asked to be corroborated (2026-12-10)
        s['selection']['decisive_material'] = []
        self.assertIn('subject_selection_needs_decisive_material:the_chosen_subjects_material_the_choice_rests_on',
                      self.check(s)[0])
        s['selection']['decisive_material'] = ['M9']
        self.assertIn('subject_selection_decisive_material_not_in_the_chosen_subject:M9', self.check(s)[0])

    def test_a_popular_story_told_as_fact_may_be_chosen(self):
        # turned around (the owner, 2026-12-10): a legend or a popular account is material like any other; whether the
        # film tells it as the story is the niche's way (its creative profile), never a check
        popular = self.cand('T2', 'the jellyfish that never dies', 'a shocking claim', 'it lives forever, the story goes',
                            'immortality would rewrite biology', 'a jaw-dropping fact',
                            material=[{'id': 'M1', 'what': 'the jellyfish cannot die', 'certainty': 'established',
                                       'claims': ['C05']}])
        other = self.cand('T1', 'the jellyfish that runs its life backwards', 'a surprising mechanism',
                          'an adult turns back into a polyp under stress', 'one animal undoes its own ageing',
                          'wonder at an animal that undoes its own ageing')
        iss, warn = self.check(self.subj([other, popular, self.alt('T3')], niche='biology', user_words='biology'),
                               niche='biology')
        self.assertEqual(iss, [])
        self.assertFalse([w for w in warn if 'legend' in w or 'claim' in w or 'source' in w], warn)
        iss, warn = self.check(self.subj([other, popular, self.alt('T3')], chosen='T2', niche='biology',
                                         user_words='biology'), niche='biology')
        self.assertEqual(iss, [])
        self.assertFalse([w for w in warn if 'legend' in w or 'claim' in w or 'source' in w], warn)

    def test_a_hypothetical_keeps_premise_reasoning_and_speculation_apart(self):
        mats = [{'id': 'M1', 'what': 'the Moon raises most of our tides', 'certainty': 'established', 'claims': ['C01']},
                {'id': 'M2', 'what': 'the Moon is simply gone, all at once', 'certainty': 'assumed',
                 'framed_as': 'said as the premise of the thought experiment, never as possible'},
                {'id': 'M3', 'what': 'tides shrink to the Sun\'s share', 'certainty': 'reasoned', 'from': ['M1'],
                 'reasoning': 'the Sun alone raises tides a little under half as high'},
                {'id': 'M4', 'what': 'some coastal life would struggle', 'certainty': 'speculative',
                 'framed_as': 'a possibility the evidence does not settle'}]
        c = self.cand('T1', 'what if the Moon vanished', 'logically developed consequences',
                      'the tides, the nights and the tilt change one by one', 'each consequence follows from known physics',
                      'a world rebuilt step by step in the viewer\'s head', material=mats,
                      runtime={'progression': [{'adds': 'the premise and what is certain', 'material': ['M1', 'M2']},
                                               {'adds': 'the tides that follow from it', 'material': ['M3']},
                                               {'adds': 'what might follow, said as might', 'material': ['M4']}],
                               'verdict': 'sustains', 'why': 'three layers of consequence fill it for curious viewers',
                               'natural_minutes': [8, 12]},
                      payoff={'shape': 'progressive', 'rests_on': ['M3'],
                              'why_substantial': 'the viewer rebuilds a familiar world one solid consequence at a time',
                              'needs_first': 'that the Moon raises most of the tides',
                              'worth_the_buildup': 'each layer of consequence is a reward of its own along the way'})
        vals = [{'id': 'R1', 'what': 'the tides would shrink by half', 'why_it_matters': 'coasts and life follow the tides',
                 'certainty': 'reasoned', 'rests_on': ['M3'], 'payoff': True},
                {'id': 'R2', 'what': 'coastal life might struggle', 'why_it_matters': 'it is the human stake of it',
                 'certainty': 'speculative', 'rests_on': ['M4'], 'framed_as': 'a possibility, said as one'}]
        scope = {'understood_as': 'the user wants the consequences of the Moon disappearing, as a thought experiment',
                 'boundary': 'a video about the Moon landing or the Moon\'s origin would be another video'}
        sel = {'keeps_user_scope': True, 'how_scope_kept': 'every step is a consequence of the user\'s premise itself'}
        s = self.subj([c], kind='story', user_words='What if the Moon disappeared?', niche='what if', values=vals,
                      scope_extra=scope, sel_extra=sel)
        self.assertEqual(self.check(s, niche='what if')[0], [])      # an exact concept: no alternative needed
        # turned around (the owner, 2026-12-10): how surely each layer is said is the niche's way, never a check
        vals[0]['certainty'] = 'established'                          # a reasoned consequence said as a fact
        self.assertEqual(self.check(s, niche='what if')[0], [])
        mats[2]['from'] = ['M2']                                       # reasoned from the premise itself
        self.assertEqual(self.check(s, niche='what if')[0], [])
        mats[3].pop('framed_as')                                       # a possibility with no framing written
        vals[1].pop('framed_as')
        self.assertEqual(self.check(s, niche='what if')[0], [])

    def test_a_comedy_needs_no_stakes_and_may_invent(self):
        mats = [{'id': 'M1', 'what': 'a cat runs a tiny bakery badly', 'certainty': 'invented'},
                {'id': 'M2', 'what': 'it sells the last croissant to itself', 'certainty': 'invented'}]
        vals = [{'id': 'R1', 'what': 'the cat sells the last croissant to itself', 'why_it_matters': 'the setup pays as a joke',
                 'certainty': 'invented', 'payoff': True}]
        # a comedy pays several times: no climax to manufacture, no material to rest on (the premise is invented)
        c = self.cand('T1', 'a cat runs a bakery', 'a comic premise and its payoffs', 'a cat opens a bakery it cannot run',
                      'each customer makes the premise worse', 'a run of laughs and one last turn', factual=False, material=mats,
                      payoff={'shape': 'several', 'rests_on': [],
                              'why_substantial': 'each customer turns the same premise into a fresh, bigger laugh',
                              'needs_first': 'that the cat cannot bake at all',
                              'worth_the_buildup': 'the jokes escalate to the last croissant, which pays the whole setup'})
        s = self.subj([c, self.alt()], niche='comedy', user_words='comedy', values=vals)
        self.assertEqual(self.check(s, niche='comedy')[0], [])
        c['factual'] = True                  # no "never invent" for a factual subject either (the owner, 2026-12-10)
        self.assertFalse([x for x in self.check(s, niche='comedy')[0] if 'invented' in x])

    def test_an_ordinary_topic_with_a_real_angle_passes_on_its_substance(self):
        c = self.cand('T1', 'why toast lands butter side down', 'an everyday puzzle with a real mechanism',
                      'a slice falling from a table turns half a rotation', 'table height decides the outcome, not luck',
                      'the viewer can test it at breakfast')
        self.assertEqual(self.check(self.subj([c, self.alt()], niche='science', user_words='science'), niche='science')[0], [])

    def test_how_many_alternatives_and_why_each_lost_is_the_directors_reasoning(self):
        # Until 2026-12-08 a lone candidate, a missing why-not and two why-nots alike were refused here. A director
        # could satisfy all three with a subject joined from two events: the count and the wording of the comparison
        # are reasoning (02, "How many"), and no check holds them any more.
        c = self.cand('T1', 'how rivers choose their path', 'a natural process', 'a river slowly bends itself into loops',
                      'the loops decide where towns could stand', 'a map that suddenly makes sense')
        self.assertEqual(self.check(self.subj([c]))[0], [])                        # one candidate, plainly right
        s = self.subj([c, self.alt('T2'), self.alt('T3', 1)])
        self.assertEqual(self.check(s)[0], [])
        s['selection']['over_alternatives'] = s['selection']['over_alternatives'][:1]
        self.assertEqual(self.check(s)[0], [])
        s['selection']['over_alternatives'] = [{'candidate': 'T2', 'why_not': 'T2: it is weaker than the chosen one overall'},
                                               {'candidate': 'T3', 'why_not': 'T3: it is weaker than the chosen one overall'}]
        self.assertEqual(self.check(s)[0], [])
        s['selection']['over_alternatives'] = 'the others are weaker overall than this one'
        self.assertEqual(self.check(s)[0], [])
        s['selection'].pop('over_alternatives')
        self.assertEqual(self.check(s)[0], [])
        s['selection']['why'] = ''                                                  # the choice itself still says why
        self.assertIn('subject_selection_missing_why', self.check(s)[0])
        self.assertFalse(any(k in json.dumps(s) for k in ('score', 'weight')))     # nothing numeric decides

    def test_a_reason_that_fits_any_candidate_is_the_directors_to_catch(self):
        # The swap test ("would it still be true with another candidate's name in it?") stays in the manual (02,
        # "Choose in words"); a comparison of the words is no longer a check (2026-12-08).
        def templated(cid, subject):
            return self.cand(cid, subject, 'a natural phenomenon', f'the film follows {subject} from the question to the answer',
                             f'it changes how the viewer sees {subject}', f'the viewer leaves knowing {subject}')
        s = self.subj([templated('T1', 'singing dunes'), templated('T2', 'a lake of stone birds')])
        iss, warn = self.check(s)
        self.assertFalse([x for x in iss + warn if 'share_the_same' in x])

    def test_an_exact_topic_is_developed_never_replaced(self):
        a1 = self.cand('T1', 'the history of salt', 'a surprising relationship', 'salt was paid, taxed and fought over',
                       'a kitchen staple ran economies for centuries', 'the viewer sees money in the salt cellar',
                       angle='salt as money, from Roman pay to colonial taxes')
        a2 = self.cand('T2', 'the history of salt', 'a long chain of causes', 'one trade route built a string of cities',
                       'whole regions grew rich on a mineral under their feet', 'a map of wealth that is really a map of salt',
                       angle='the salt roads and the cities they made')
        s = self.subj([a1, a2], kind='topic', user_words='the history of salt', niche='history')
        iss = self.check(s, niche='history')[0]
        for x in ('subject_topic_scope_needs_understood_as', 'subject_topic_scope_needs_boundary',
                  'subject_exact_topic_must_be_kept:selection.keeps_user_scope',
                  'subject_topic_scope_needs_how_scope_kept:selection.how_scope_kept'):
            self.assertIn(x, iss)
        s['scope'].update(understood_as='a video about salt across history: why it mattered and what it changed',
                          boundary='a video about cooking, chemistry or one salt mine alone would be another topic')
        s['selection'].update(keeps_user_scope=True, how_scope_kept='the angle is salt itself followed as money through history')
        iss, warn = self.check(s, niche='history')
        self.assertEqual(iss, [])
        a1['subject'] = 'how a white rock paid Roman soldiers'     # different words, same topic: no word test refuses it
        iss, warn = self.check(s, niche='history')
        self.assertEqual(iss, [])
        self.assertFalse([w for w in warn if 'shares no word' in w])
        # how many angles were weighed is the director's reasoning: one angle alone is not refused (2026-12-08)
        self.assertFalse([x for x in self.check(dict(s, candidates=[a1]), niche='history')[0] if 'alternative' in x])

    def test_a_broad_niche_stays_inside_the_locked_niche(self):
        s = self.subj([self.cand('T1', 'how rivers choose their path', 'a natural process', 'a river bends into loops',
                                 'the loops decide where towns stand', 'a map that makes sense'), self.alt()])
        self.assertEqual(self.check(s)[0], [])
        self.assertIn('subject_scope_niche_must_be_the_locked_niche:history', self.check(s, niche='history')[0])

    def test_references_inform_the_discovery_observed_apart_from_interpreted(self):
        s = self.subj([self.cand('T1', 'how fog forms in valleys', 'a natural phenomenon', 'cold air pools at night',
                                 'it explains why towns sit where they do', 'a morning view understood'), self.alt()])
        s['from_references'] = []
        self.assertIn('subject_needs_from_references:what_the_references_show_about_this_audiences_rewards', self.check(s)[0])
        s['from_references'] = [{'ref': 'V009', 'at': '00:20', 'observed': 'the narrator asks a question', 'interpretation': ''}]
        iss = self.check(s)[0]
        self.assertIn('subject_from_references_1_names_a_reference_not_in_the_evidence:V009', iss)
        self.assertIn('subject_from_references_1_needs_its_interpretation_apart', iss)
        c = self.core
        self.assertEqual(c.card_moment_issues({}, 'V001'), ['reference_V001_card_has_no_moments_that_matter'])
        good = {'moments_that_matter': [{'at': '01:00-01:20', 'observed': 'the reveal follows the question it answers',
                                         'interpretation': 'curiosity is set before it is paid'}]}
        self.assertEqual(c.card_moment_issues(good, 'V001'), [])

    # ---- the researched value reaches the film
    def test_researched_value_is_carried_in_the_order_it_needs(self):
        c = self.core
        vals = [{'id': 'R1', 'what': 'a', 'certainty': 'established'},
                {'id': 'R2', 'what': 'b', 'certainty': 'established', 'needs_first': ['R1']},
                {'id': 'R3', 'what': 'c', 'certainty': 'contested'}]
        direction = {'subject': {'value_to_carry': vals}}
        sig = {'matters_because': 'x y z w v', 'reward': 'an answer', 'self_contained': 'all of it inside'}
        beats = [{'id': 'B01', 'carries': ['R2']}, {'id': 'B02', 'carries': ['R1']},
                 {'id': 'B03', 'key_moment': 'the turn', 'significance': dict(sig), 'carries': ['R3']}]
        iss = c.subject_handoff_issues(direction, beats)
        self.assertIn('researched_value_R2_lands_before_R1_which_it_needs_first', iss)
        # a contested value said plainly at a key moment asks for nothing (the owner, 2026-12-10)
        self.assertFalse([x for x in iss if 'contested' in x or 'states_it_as' in x], iss)
        beats[0]['carries'], beats[1]['carries'] = ['R1'], ['R2']
        self.assertEqual(c.subject_handoff_issues(direction, beats), [])
        beats[2].pop('key_moment')                       # no key moment at all: nothing is asked to be invented
        self.assertEqual(c.subject_handoff_issues(direction, beats), [])
        beats[0]['carries'] = []
        self.assertIn('researched_value_R2_needs_R1_first_but_R1_reaches_no_beat', c.subject_handoff_issues(direction, beats))
        self.assertIn('researched_value_R1_reaches_no_beat:carry_it_or_drop_it_with_the_reason_in_subject.dropped',
                      c.subject_handoff_issues(direction, beats))
        beats[1]['carries'] = ['R9']
        self.assertTrue(any('carries_unknown_value:R9' in x for x in c.subject_handoff_issues(direction, beats)))
        self.assertEqual(c.subject_handoff_issues({}, beats), [])     # a direction made before topic discovery

    def test_a_speculative_value_may_land_as_a_settled_key_moment(self):
        # turned around (the owner, 2026-12-10): how surely a key moment says its value is the niche's way of telling
        c = self.core
        direction = {'subject': {'value_to_carry': [{'id': 'R1', 'what': 'what might follow', 'certainty': 'speculative'}]}}
        beats = [{'id': 'B01', 'key_moment': 'the last consequence', 'carries': ['R1'],
                  'significance': {'matters_because': 'it is where the thought experiment lands', 'reward': 'a vision',
                                   'self_contained': 'shown whole', 'certainty': 'established'}}]
        self.assertEqual(c.subject_handoff_issues(direction, beats), [])

    def test_cumulative_value_needs_no_key_moment(self):
        # a tutorial whose value builds step by step: every step carried in order, none of them a "turn"
        c = self.core
        mats = [{'id': f'M{i}', 'what': f'step {i} works', 'certainty': 'established', 'claims': ['C01']} for i in (1, 2, 3)]
        vals = [{'id': f'R{i}', 'what': f'step {i} works', 'certainty': 'established', 'rests_on': [f'M{i}'],
                 **({'needs_first': [f'R{i - 1}']} if i > 1 else {})} for i in (1, 2, 3)]
        direction = {'subject': {'selection': {'candidate': 'T1'}, 'value_to_carry': vals,
                                 'candidates': [{'id': 'T1', 'factual': True, 'strongest_material': mats}]}}
        beats = [{'id': f'B0{i}', 'carries': [f'R{i}'], 'line_start': (i - 1) * 5 + 1, 'line_end': i * 5} for i in (1, 2, 3)]
        self.assertEqual(c.subject_handoff_issues(direction, beats), [])

    def test_the_script_is_never_asked_how_surely_it_says_the_research(self):
        # the owner, 2026-12-10: no check ties a line to a claim, asks a contested value for its hedge line, or asks a
        # line for its wording; how surely the film tells what it knows is the niche's way (its creative profile)
        c = self.core
        for gone in ('value_script_issues', 'key_moment_evidence_signals', 'claim_wording_facts', 'merge_claim_wording',
                     'uncertain_shot_issues', 'ledger_entries', 'research_changes', 'CLAIM_CONFIDENCE', 'CERTAINTIES'):
            self.assertFalse(hasattr(c, gone), gone)
        self.assertIsNone(c.PLANNING_RULES_V5.match('key_lines_on_unconfirmed_claims_need_their_wording_answered:L045'))

    def test_a_key_moment_reaches_a_picture(self):
        c = self.core
        direction = {'subject': {}}
        beats = [{'id': 'B01'}, {'id': 'B02', 'key_moment': 'the turn'}]
        shots = [{'id': 'S1', 'beat_id': 'B01'}, {'id': 'S2', 'beat_id': 'B02'}]
        self.assertEqual(c.key_moment_shot_issues(direction, beats, shots),
                         ['key_moment_B02_no_shot_says_how_the_picture_carries_it:carries_significance'])
        shots[1]['carries_significance'] = 'the empty harbour holds while the words land'
        self.assertEqual(c.key_moment_shot_issues(direction, beats, shots), [])
        self.assertEqual(c.key_moment_shot_issues({}, beats, [{'id': 'S2', 'beat_id': 'B02'}]), [])   # older run

    def test_each_kind_of_change_reaches_only_what_it_changes(self):
        c = self.core
        self.assertEqual(c.field_effects('subject.selection.candidate'), c.ALL_ARTIFACTS)   # another subject
        self.assertEqual(c.field_effects('subject.chosen'), ('beat-map', 'script', 'shot-plan'))   # another angle
        self.assertEqual(c.field_effects('subject.value_to_carry.R2'), ('beat-map', 'script', 'shot-plan'))   # scoped
        for k in ('subject.other_candidates', 'subject.chosen.research', 'subject.scope', 'subject.selection.reasons',
                  'subject.from_references', 'subject.dropped'):
            self.assertEqual(c.field_effects(k), (), k)
        base = self.subj([self.cand('T1', 'how fog forms', 'a phenomenon', 'cold air pools at night',
                                    'it explains where towns sit', 'a morning view understood'), self.alt()])

        def changed(mutate):
            import copy
            d0 = {'subject': copy.deepcopy(base)}
            d1 = {'subject': copy.deepcopy(base)}
            mutate(d1['subject'])
            a, b = c.direction_sections(d0), c.direction_sections(d1)
            return sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))
        self.assertEqual(changed(lambda s: s['candidates'][1].update(reward='a quieter reward')), ['subject.other_candidates'])
        self.assertEqual(changed(lambda s: s['value_to_carry'][0].update(what='the finding, said more exactly')),
                         ['subject.value_to_carry.R1'])
        self.assertEqual(changed(lambda s: s['candidates'][0].update(what_happens='told from the valley floor')),
                         ['subject.chosen'])
        self.assertEqual(changed(lambda s: s['candidates'][0]['strongest_material'][0].update(what='a corrected figure')),
                         ['subject.chosen.research'])
        self.assertIn('subject.selection.candidate', changed(lambda s: s['selection'].update(candidate='T2')))

    def test_an_alternative_is_never_asked_what_it_was_read_from(self):
        # turned around (the owner, 2026-12-10): an alternative found only in a search summary is weighed like any other
        unread = self.cand('T2', 'a forgotten survey error', 'a small mistake with large effects',
                           'a mapmaker draws a valley a mile too far north', 'every later plan inherits the error',
                           'one wrong line explains a dozen failures',
                           material=[{'id': 'M1', 'what': 'the error in the survey sheet', 'certainty': 'established',
                                      'sources': ['S4']}])                  # S4: a search summary
        c = self.cand('T1', 'why dunes sing', 'a natural phenomenon explained', 'sand avalanches hum at one note',
                      'the note comes from the grains, not the wind', 'a sound that turns into a mechanism')
        for cands in ([c, unread], [c, unread, self.alt('T3', 1)]):
            iss, warn = self.check(self.subj(cands))
            self.assertEqual(iss, [])
            self.assertFalse([w for w in warn if 'search_summaries' in w or 'source' in w], warn)

    def test_a_treatment_sample_needs_no_turning_point(self):
        c = self.core
        samples = {'opening': {'narration': 'a'}, 'quiet_middle': {'narration': 'b'},
                   'strongest_moment': {'narration': 'the step that finally works', 'picture': 'the fixed hinge'}}
        self.assertEqual(c.sample_of(samples, 'turning_point')['picture'], 'the fixed hinge')
        self.assertEqual(c.sample_label(samples, 'turning_point'), 'strongest moment')
        self.assertEqual(c.sample_label({'turning_point': {}}, 'turning_point'), 'turning point')

    # ---- who wants it (planning rules 8, 2026-12-05): a subject is chosen as a video, on evidence that was read
    def desert(self):
        return self.subj([self.cand('T1', 'why a desert has rivers under it', 'a mechanism understood',
                                    'water moves under the sand for a thousand miles',
                                    'it explains the oases every map shows',
                                    'seeing the hidden river system at last'), self.alt()])

    def test_a_choice_is_weighed_as_a_video_on_evidence_that_was_read(self):
        v8 = self.core.PLANNING_RULES_V8
        self.assertEqual(self.check(self.desert())[0], [])
        # the audit's probe: a subject with a promise and nothing anyone looked at no longer passes
        s = self.desert(); s['candidates'][0].pop('appetite'); s['selection'].pop('audience_case')
        iss = self.check(s)[0]
        self.assertTrue(any(x.startswith('subject_candidate_T1_needs_its_appetite_read') for x in iss), iss)
        self.assertTrue(any(x.startswith('subject_selection_needs_its_audience_case') for x in iss), iss)
        self.assertTrue(all(v8.match(x) for x in iss), iss)
        # a standing never claims more than its rows carry
        s = self.desert(); ap = s['candidates'][0]['appetite']; row = ap['evidence'][0]
        ap['standing'] = 'direct'                                # a neighbour is not this subject or this promise
        self.assertTrue(any('appetite_direct_needs_a_row_on_this_subject_or_promise' in x for x in self.check(s)[0]))
        row['relation'] = 'same_promise'                         # read, with its figures and its channel's usual
        self.assertEqual(self.check(s)[0], [])
        row['read'] = 'summary'                                  # a search engine's summary is a lead, never a reading
        self.assertTrue(any('appetite_direct_needs' in x for x in self.check(s)[0]))
        row['read'] = 'page'; row.pop('channel_usual')           # a raw count with nothing to measure it against
        self.assertTrue(any('appetite_direct_needs' in x for x in self.check(s)[0]))
        row['measured_against'] = 'the other uploads of that channel sit near sixty thousand'
        self.assertEqual(self.check(s)[0], [])
        row.pop('age')                                           # a count with no date cannot be read at all
        self.assertTrue(any('appetite_direct_needs' in x for x in self.check(s)[0]))
        row['published'] = 'Aug 1, 2026'                         # the day as the page shows it
        self.assertEqual(self.check(s)[0], [])
        row['channel_usual'] = 'about 60K (the middle of its 12 latest uploads)'; row.pop('measured_against')
        self.assertEqual(self.check(s)[0], [])                   # a figure as a person writes it down
        ap['standing'] = 'popular'
        self.assertTrue(any('appetite_standing_must_be:direct/ordinary/indirect/against/untested/unread' in x
                            for x in self.check(s)[0]))
        # Offered by channels that reach and landed at about their usual (the commonest thing the exercises of
        # 2026-12-05 met, in three niches, with no word for it): a standing of its own, needing a read row on this
        # subject or promise with its figures, whichever way that row points. It is never a reason by itself.
        ap['standing'] = 'ordinary'; row['points'] = 'unclear'
        self.assertEqual(self.check(s)[0], ['subject_selection_audience_case_rests_on_nothing_read_that_points_to_wanting:'
                                            'nothing_found_and_a_row_against_are_not_reasons_to_choose:'
                                            'read_other_evidence_choose_another_or_set_this_one_aside'])
        s['selection']['audience_case']['rests_on'] = ['V001']    # carried by what this audience chose elsewhere
        self.assertEqual(self.check(s)[0], [])
        row['relation'] = 'neighbour'                            # a neighbour at its usual says nothing of this one
        self.assertTrue(any('appetite_ordinary_needs_a_row_on_this_subject_or_promise_that_was_read_with' in x
                            for x in self.check(s)[0]))
        row['relation'] = 'same_promise'; row['points'] = 'for'
        s['selection']['audience_case']['rests_on'] = ['Y1']
        # offered and passed over is a standing too, and never a reason to choose
        ap['standing'] = 'against'
        self.assertTrue(any('appetite_against_needs' in x for x in self.check(s)[0]))    # its row points the other way
        row['points'] = 'against'
        self.assertEqual(self.check(s)[0], ['subject_selection_audience_case_rests_on_nothing_read_that_points_to_wanting:'
                                            'nothing_found_and_a_row_against_are_not_reasons_to_choose:'
                                            'read_other_evidence_choose_another_or_set_this_one_aside'])
        s['selection']['audience_case']['rests_on'] = ['V001']    # what this audience chose elsewhere: a reference
        self.assertEqual(self.check(s)[0], [])
        # every row says what it is, how it was read, which way it points and what it shows
        s = self.desert(); row = s['candidates'][0]['appetite']['evidence'][0]
        for k in ('relation', 'read', 'points', 'shows', 'read_on'):
            row.pop(k)
        self.assertIn('subject_candidate_T1_appetite_evidence_1_needs:relation,read,points,shows,read_on', self.check(s)[0])
        s['candidates'][0]['appetite']['read_on'] = '2026-12-05'  # the day may be said once for the whole reading
        self.assertIn('subject_candidate_T1_appetite_evidence_1_needs:relation,read,points,shows', self.check(s)[0])

    def test_nothing_found_is_not_an_opening_and_an_unreached_page_blocks_nothing_by_itself(self):
        s = self.desert(); ap = s['candidates'][0]['appetite']; ac = s['selection']['audience_case']
        ap.update(standing='untested', evidence=[])               # looked properly, nobody has offered it
        iss = self.check(s)[0]
        self.assertTrue(any(x.startswith('subject_selection_audience_case_rests_on_Y1_which_is_neither') for x in iss), iss)
        ac['rests_on'] = []                                       # an empty field is not a reason
        self.assertTrue(any(x.startswith('subject_selection_audience_case_rests_on_nothing:') for x in self.check(s)[0]))
        # an untested subject can still be chosen, on what this audience has really chosen elsewhere: the ability to
        # see an opportunity no popular video has demonstrated is kept, and no look-alike video is asked for
        ac['rests_on'] = ['V001']
        self.assertEqual(self.check(s)[0], [])
        figs = {'V001': {'unread': 'the watch page would not load in the browser twice'}}
        iss = self.core.subject_issues(s, self.LEDGER, 600, ('V001',), 'geography', self.CLAIMS, figs)[0]
        self.assertTrue(any('which_is_neither_a_row_of_the_chosen_subject_nor_a_reference_whose_figures_were_read' in x
                            for x in iss), iss)                   # a reference nobody could read carries nothing
        figs = {'V001': {'views': '1.1M', 'age': '3mo ago'}}
        self.assertEqual(self.core.subject_issues(s, self.LEDGER, 600, ('V001',), 'geography', self.CLAIMS, figs)[0], [])
        ap['looked'][0]['reached'] = False                        # a look that did not reach saw nothing
        self.assertTrue(any('appetite_untested_needs_a_look_that_reached_the_platform' in x for x in self.check(s)[0]))
        ap['looked'][0].pop('reached')
        self.assertTrue(any('appetite_looks_must_say_whether_each_reached' in x for x in self.check(s)[0]))
        # the audit's second probe: "none found" by a search that never reached the platform
        ap['looked'][0]['reached'] = False
        adds = 'It adds a clear telling that the other videos do not give.'
        s['selection']['coverage'] = {'looked': [{'where': 'YouTube', 'for': 'any video about it'}],
                                      'none_found': 'The search tool could not reach YouTube so nothing was checked.',
                                      'this_film_adds': adds}
        self.assertTrue(any(x.startswith('subject_selection_says_none_found_but_no_look_reached:') for x in self.check(s)[0]))
        # The owner, 2026-12-05: a page that cannot be reached blocks nothing by itself and asks nobody's leave. The
        # record says the place was not reached, and other evidence that was read carries the case.
        s['selection']['coverage'] = {'looked': [{'where': 'YouTube', 'for': 'any video about it'}],
                                      'not_reached': 'YouTube would not open twice; two forum threads were read instead',
                                      'this_film_adds': adds}
        ap.update(standing='indirect', read_on='2026-12-05',
                  looked=[{'where': 'YouTube, in the browser', 'for': 'rivers under the desert', 'reached': False},
                          {'where': 'a geography forum', 'for': 'how oases get their water', 'reached': True}],
                  evidence=[{'id': 'Q1', 'what': 'a long thread asking where oasis water comes from', 'by': 'a forum',
                             'relation': 'question', 'read': 'page', 'points': 'for',
                             'shows': 'people ask this in their own words and get poor answers'}])
        ac['rests_on'] = ['Q1']
        self.assertEqual(self.check(s), ([], []))
        # nothing at all could be read: the director says what was tried and sets the subject aside or reads other
        # evidence. The gap is named; no issue sends the question to the owner.
        ap.update(standing='unread', evidence=[], tried='the browser would not open the platform, tried twice')
        ac['rests_on'] = []
        iss = self.check(s)[0]
        self.assertEqual(iss, ['subject_selection_audience_case_rests_on_nothing:name_what_was_read_that_it_rests_on(rests_on)'])
        self.assertFalse([x for x in iss if 'user' in x or 'owner' in x or 'decision' in x])
        ap.pop('tried')
        self.assertTrue(any('appetite_unread_needs_what_was_tried' in x for x in self.check(s)[0]))
        ap['tried'] = 'the browser would not open the platform, tried twice'
        ac['rests_on'] = ['V001']                                 # what this audience chose elsewhere still carries it
        self.assertEqual(self.check(s)[0], [])
        # the owner's own exact topic is developed, never refused: there the same gap is advice
        ac['rests_on'] = []
        s['scope'].update(kind='topic', user_words='rivers under the desert',
                          understood_as='a video about the water that moves under a desert and where it surfaces',
                          boundary='a video about deserts in general or about one oasis town would be another topic')
        s['selection'].update(keeps_user_scope=True,
                              how_scope_kept='every beat stays on the water under the sand and where it comes up')
        iss, warn = self.check(s)
        self.assertEqual(iss, [])
        self.assertIn('subject_selection_audience_case_rests_on_nothing:name_what_was_read_that_it_rests_on(rests_on)', warn)

    def test_an_alternative_is_compared_as_a_video_too(self):
        s = self.desert(); s['candidates'][1].pop('appetite'); s['candidates'][1].pop('promise')
        iss, warn = self.check(s)
        self.assertEqual(iss, [])                                 # said for the alternative, refused no longer (2026-12-08)
        self.assertTrue(any(w.startswith('subject_candidate_T2_needs_its_appetite_read') for w in warn), warn)
        self.assertTrue(any(w.startswith('subject_candidate_T2_needs_its_promise') for w in warn), warn)
        # one alternative weighed is a comparison; another's gap is said, never hidden
        s = self.subj([self.desert()['candidates'][0], self.alt('T2', 0), self.alt('T3', 1)])
        s['candidates'][2].pop('appetite')
        iss, warn = self.check(s)
        self.assertEqual(iss, [])
        self.assertTrue(any(w.startswith('subject_candidate_T3_needs_its_appetite_read') for w in warn), warn)
        # A lead turned down at the first look is read for presence, not held to the chosen subject's standard: a
        # results page summed up in one row, the nearest standing word, a short plain reason to pass (the exercises
        # of 2026-12-05 wrote exactly these, honestly, and were refused).
        s = self.desert(); ap = s['candidates'][1]['appetite']
        ap.update(standing='against', why_pass='They agree already.',
                  evidence=[{'id': 'L1', 'what': 'the results page for the plain title', 'by': 'YouTube search',
                             'relation': 'same_promise', 'views': "'What Is It?' 22 at 3mo; the same title 3 at 7d",
                             'read': 'listing', 'read_on': '2026-12-05', 'points': 'against',
                             'shows': 'the offer as written was made twice lately and shown to nobody'}])
        self.assertEqual(self.check(s), ([], []))
        s['selection']['candidate'] = 'T2'                        # chosen, the same record is held to what it claims
        self.assertTrue(any('appetite_against_needs' in x for x in self.check(s)[0]))
        s = self.desert(); ap = s['candidates'][1]['appetite']
        ap.update(standing='unread', evidence=[], reading='Nothing read.', tried='no look was taken: the reads went to the finalists')
        self.assertEqual(self.check(s), ([], []))                 # set aside before any look, and said so
        # a reading that would fit either candidate explains neither
        s = self.desert()
        for c in s['candidates']:
            c['appetite']['reading'] = 'people have clicked on this kind of thing before, so they will again'
        self.assertFalse(any('share_the_same' in x for x in sum(self.check(s), [])))   # the director's to catch (02)

    def test_no_kind_of_subject_is_asked_for_a_twist_a_hit_a_gap_or_a_lookalike(self):
        # A familiar skill with a long steady life, a calm process nobody has offered this audience, a what-if resting
        # on its neighbours, an idea nobody has made that rests on what people ask: each is weighed in its own terms,
        # and none is asked for a belief to overturn, a view count to reach, an empty field or a comparable hit.
        asked = {'id': 'Q1', 'what': 'people asking how a city would feed itself', 'by': 'a forum and search suggestions',
                 'relation': 'question', 'read': 'page', 'read_on': '2026-12-05', 'points': 'for',
                 'shows': 'the question is asked again and again and never answered at length'}
        long_life = {'id': 'Y1', 'what': 'How to sharpen a kitchen knife', 'by': 'a cooking channel',
                     'relation': 'same_subject', 'views': '10M', 'age': '9y ago',
                     'measured_against': 'most of that channel sits far below it, and it is still found every day',
                     'read': 'listing', 'read_on': '2026-12-05', 'points': 'for',
                     'shows': 'people keep looking for this skill years after it was posted'}
        for niche, subject, form, what, why, reward, standing, rows, rests in (
                ('how-to', 'a kitchen knife sharpened so that it stays sharp', 'a skill gained',
                 'the viewer sharpens one knife on one stone and tests it on paper',
                 'a dull knife is the most common kitchen frustration there is',
                 'a knife the viewer sharpened and can keep sharp', 'direct', [long_life], ['Y1']),
                ('craft', 'a mechanical watch assembled, watched through', 'a process watched',
                 'a watchmaker builds one movement part by part with no hurry',
                 'the viewer finally sees inside a thing they have worn for years',
                 'eleven calm minutes inside a machine they own', 'untested', [], ['V001']),
                ('what if', 'a year without the Moon, worked out honestly', 'a what-if followed',
                 'the tides fall to a third and the nights go dark in the first week',
                 'each consequence follows from known physics, and the film says where knowledge stops',
                 'the consequences in the order they would really come', 'indirect', None, ['Y1']),
                ('cities', 'one city fed from its own rooftops, worked out', 'an idea followed through',
                 'the film counts the roofs, the crops and the mouths of one real city',
                 'nobody has made it, and people keep asking whether it could work',
                 'a plain answer with the sums shown, city block by city block', 'indirect', [asked], ['Q1'])):
            c = self.cand('T1', subject, form, what, why, reward)
            if rows is not None:
                c['appetite'].update(standing=standing, evidence=rows)
            s = self.subj([c, self.alt()], user_words=niche, niche=niche)
            s['selection']['audience_case'].update(rests_on=rests)
            iss, _warn = self.check(s, niche=niche)
            self.assertEqual(iss, [], (niche, iss))

    def test_public_figures_are_arithmetic_and_never_a_verdict(self):
        core = self.core
        self.assertEqual([core.as_count(x) for x in ('1.1M', '95K', '4,700,000', 1106882, '4.7 million', 'many', None)],
                         [1100000.0, 95000.0, 4700000.0, 1106882.0, 4700000.0, None, None])
        # figures and days as a director really wrote them down in the exercises of 2026-12-05
        self.assertEqual([core.as_count(x) for x in ('about 170K', '~35K', '35K (the middle of its 12 latest)',
                                                     "'The Crossover Point' 895K at 11mo")],
                         [170000.0, 35000.0, 35000.0, None])
        self.assertEqual([str(core._day(x)) for x in ('2026-10-10', 'Oct 10, 2026', '10 October 2026', 'Sept 3, 2026',
                                                      'last autumn')],
                         ['2026-10-10', '2026-10-10', '2026-10-10', '2026-09-03', 'None'])
        self.assertEqual(core.figure_sums({'views': '2,112,584', 'published': 'Oct 10, 2026', 'channel_usual': 'about 2.6K'},
                                          read_on='2026-12-05')['times_channel_usual'], 812.5)
        self.assertEqual([core.age_days(x) and round(core.age_days(x)) for x in
                          ('3mo ago', '2 weeks ago', '5y ago', '6h ago', 'last spring')], [91, 14, 1826, 1, None])
        sums = core.figure_sums({'views': '1.1M', 'age': '3mo ago', 'channel_usual': '170K'})
        self.assertEqual((sums['days'], sums['views_a_day'], sums['times_channel_usual']), (91, 12061, 6.5))
        sums = core.figure_sums({'views': 3258611, 'published': '2025-04-18'}, read_on='2026-11-27 (about 03:45 local)')
        self.assertEqual((sums['days'], sums['views_a_day'], sums['times_channel_usual']), (588, 5542, None))
        self.assertEqual(core.figure_sums({}), {'views': None, 'days': None, 'views_a_day': None,
                                                'times_channel_usual': None})
        self.assertTrue(core.figure_row_read({'views': '95K', 'age': '3w ago'}))
        self.assertTrue(core.figure_row_read({'unread': 'the video was private when we looked'}))
        self.assertFalse(core.figure_row_read({'views': '95K'}))                  # a count with no date
        facts = core.appetite_facts(self.desert(), {'V001': {'views': '1.1M', 'age': '3mo ago', 'channel_usual': '170K'}},
                                    ['V001', 'V002'])
        self.assertEqual([(r['ref'], r.get('times_channel_usual'), r.get('not_on_record')) for r in facts['references']],
                         [('V001', 6.5, None), ('V002', None, True)])
        row = facts['candidates'][0]['rows'][0]
        self.assertEqual((facts['candidates'][0]['standing'], row['views_a_day'], row['times_channel_usual']),
                         ('indirect', 3372, 6.8))
        self.assertNotIn('score', json.dumps(facts)); self.assertNotIn('rank', json.dumps(facts))

    def test_a_direction_locked_before_these_rules_hears_them_as_advice(self):
        core = self.core
        new = ['subject_candidate_T1_needs_its_appetite_read:x', 'subject_candidate_T1_appetite_standing_must_be:y',
               'subject_selection_needs_its_audience_case:x', 'subject_selection_audience_case_missing_who',
               'subject_alternatives_were_compared_as_subjects_never_as_videos:x',
               'subject_selection_says_none_found_but_no_look_reached:x',
               'subject_selection_audience_case_rests_on_nothing:x', 'subject_needs_the_references_public_figures:V001:x',
               'subject_candidates_T1_and_T2_share_the_same_why_pass:x']
        old = ['subject_selection_missing_why', 'subject_selection_coverage_missing_what_this_film_adds',
               'subject_selection_needs_its_promise:x', 'subject_candidate_T1_needs_its_payoff_assessed',
               'subject_selection_decisive_material_not_in_the_chosen_subject:M9',
               'subject_candidates_T1_and_T2_share_the_same_reward:x']
        self.assertTrue(all(core.PLANNING_RULES_V8.match(x) for x in new))
        self.assertFalse([x for x in old if core.PLANNING_RULES_V8.match(x)])
        self.assertFalse([x for x in new if core.PLANNING_RULES_V5.match(x) or core.NEW_PLANNING_RULES.match(x)])
        self.assertEqual(core.PLANNING_RULES, 10)
        with tempfile.TemporaryDirectory() as t:
            rd = Path(t); vd = core.video_dir(rd, 1); vd.mkdir(parents=True, exist_ok=True)
            save(vd / 'direction-lock.json', {'planning_rules': 7})                # approved before the rules
            iss, warn = new + old[:1], []
            self.assertEqual(core.older_plan_advisory(rd, 1, iss, warn), new)
            self.assertEqual(iss, old[:1]); self.assertEqual(len(warn), len(new))
            self.assertTrue(all(w.startswith('advisory') for w in warn))
            save(vd / 'direction-lock.json', {'planning_rules': 8})                # approved under them: they hold
            iss = list(new)
            self.assertEqual(core.older_plan_advisory(rd, 1, iss, []), []); self.assertEqual(iss, new)
            # an older direction whose subject is chosen again is held to them where that reaches
            save(vd / 'direction-lock.json', {'planning_rules': 7, 'planning_migration': {
                'to': 8, 'sections': ['subject.selection.candidate'], 'artifacts': []}})
            save(vd / 'direction.json', {})
            iss = list(new)
            self.assertEqual(core.older_plan_advisory(rd, 1, iss, []), []); self.assertEqual(iss, new)


class TopicPathTests(unittest.TestCase):
    """The whole path with real research (2026-11-24). Each recorded exercise in tests/fixtures/topic-research/<scope>
    is a fresh agent's topic discovery by the manual alone, with live web searches, for one user scope: its ledger,
    claims, subject block and a first sketch of beats and shots. The real commands carry it from the locked length and
    the references through the subject check and the direction lock, the beat map and script, the plan check, the shot
    plan and its check, to what the image and music workers would be given; then one researched value is revised and
    must reach only the beats that carry it. The references are the test run's own fixtures (none were processed for
    these niches), the script is placeholder lines carrying the sketch's own hedge sentences, the claims are tied to the
    lines of the beats that carry them as the writer would, and nothing is generated or paid for."""

    FIX = ROOT / 'tests' / 'fixtures' / 'topic-research'
    FORMS = {'history': 'historical narrative', 'geography': 'explainer', 'biology': 'explainer', 'how-to': 'tutorial',
             'what if': 'hypothetical'}
    WORDS = ('careful planning and real consequences shaped every difficult choice and practical tradeoff through time '
             'and constrained people with different information under meaningful pressure at each stage')
    report = {}

    @classmethod
    def tearDownClass(cls):
        out = os.environ.get('TOPIC_PATH_REPORT')
        if out and cls.report:
            Path(out).write_text(json.dumps(cls.report, indent=1, ensure_ascii=False), encoding='utf-8')

    @staticmethod
    def add_payoff(subject, sketch):
        """The recorded exercises predate the payoff assessment (2026-11-24): when the chosen candidate has none, the
        one its own sketch implies is added, never invented: the value a key-moment beat carries is a payoff the film
        builds to; otherwise the value most beats carry is delivered progressively."""
        cands = {str(c['id']): c for c in subject['candidates']}
        ch = cands[str(subject['selection']['candidate'])]
        if isinstance(ch.get('payoff'), dict):
            return
        keyed = [str(r) for b in sketch['beats'] if b.get('key_moment') for r in b.get('carries') or []]
        counts = {}
        for b in sketch['beats']:
            for r in b.get('carries') or []:
                counts[str(r)] = counts.get(str(r), 0) + 1
        vals = {str(v['id']): v for v in subject['value_to_carry']}
        pid = next((r for r in keyed if r in vals), None)
        shape = 'builds_to' if pid else 'progressive'
        if not pid:
            pid = max((r for r in counts if r in vals), key=lambda r: counts[r])
        mids = {str(m.get('id')) for m in ch.get('strongest_material') or [] if isinstance(m, dict)}
        rests = [m for m in vals[pid].get('rests_on') or [] if m in mids]
        ch['payoff'] = {'shape': shape, 'rests_on': rests or sorted(mids)[:1],
                        'why_substantial': str(ch.get('reward') or ch.get('why_it_matters')),
                        'needs_first': 'what the first beats establish about the subject',
                        'worth_the_buildup': str((ch.get('runtime') or {}).get('why') or ch.get('why_it_matters'))}
        vals[pid]['payoff'] = True

    def run_path(self, name):
        fx = self.FIX / name
        if not (fx / 'subject.json').is_file():
            self.skipTest(f'no recorded exercise {name}')
        subject = json.loads((fx / 'subject.json').read_text(encoding='utf-8'))
        subject = subject.get('subject', subject)
        sketch = json.loads((fx / 'plan-sketch.json').read_text(encoding='utf-8'))
        # what a director decides for this recorded plan under planning rules 9 (2026-12-06), where it was worked out
        # on paper (rules-9.json): a beat's delivery plan, and for the pictures that asked the image model to paint an
        # arrow or a chart, the picture without it and the real drawing that carries it
        nine = json.loads((fx / 'rules-9.json').read_text(encoding='utf-8')) if (fx / 'rules-9.json').is_file() else {}
        for b in sketch['beats']:
            b.update((nine.get('beats') or {}).get(b['id']) or {})
        claims = json.loads((fx / 'claims.json').read_text(encoding='utf-8'))
        niche = subject['scope']['niche']
        form = self.FORMS.get(str(niche).lower(), 'explainer')
        h = StaticStudioTests('test_prepare_index_and_images_dry_run')
        h.setUp()
        self.addCleanup(h.doCleanups)
        run, rep = h.run, {'scope': subject['scope'], 'chosen': subject['selection']['candidate']}
        for i in (1, 2):      # the fixture references, labelled for this niche (none were processed for it)
            cp = run / f'20-analysis/cards/V{i:03}.json'
            card = json.loads(cp.read_text(encoding='utf-8'))
            card.update(niches=[niche], story_form=form)
            save(cp, card)
        rp = run / '30-research/video-01'
        shutil.copyfile(fx / 'sources.md', rp / 'sources.md')
        save(rp / 'claims.json', claims)
        h.lock_niche(name=niche)
        cli('length', '--run', run, '--video', 1, '--mode', 'standard', '--niche', niche, '--story-form', form,
            '--refs', 'V001,V002', '--pace-wpm', 145, '--pace-why', 'the test narrator reads at this pace')
        vd = run / '40-plans/video-01'
        blue = {'audience_promise': subject.get('audience_value'), 'central_question': 'What does the research show?',
                'narrative_approach': 'one subject followed through its researched progression',
                'why_this_length': 'the progression of the chosen material', 'original_angle': 'the chosen angle',
                'human_lens': 'the people or the viewer inside it', 'visual_grammar': 'maps, drawings, illustrated stills',
                'factuality': 'factual', 'research_sources': ['S1'], 'title': 'A test title',
                'audience_knows': 'the everyday basics of the subject, none of its research'}
        blue.update(sketch.get('blueprint') or {})
        save(vd / 'blueprint.json', blue)
        h.measure_refs()
        if not subject.get('from_references'):
            # the fixture references' own moment (no real reference was processed for this niche)
            subject['from_references'] = [{'ref': 'V001', 'at': '00:10-00:30',
                                           'observed': 'the narrator names the cost before the decision',
                                           'interpretation': 'the stakes come before the turn, so the turn lands'}]
        self.add_payoff(subject, sketch)
        sc_ = subject['scope']
        if str(sc_.get('kind')).lower() == 'niche':
            # the recorded exercises predate the niche's line (2026-11-24): their own words stand in for it
            sc_.setdefault('understood_as', f'{sc_.get("niche")} as the user asked for it: {sc_.get("user_words")}')
            sc_.setdefault('boundary', f'a subject outside {sc_.get("niche")}, told only with its techniques')
        sel = subject['selection']
        ch0 = next(c for c in subject['candidates'] if str(c['id']) == str(sel['candidate']))
        if isinstance(ch0.get('runtime'), dict) and 'natural_minutes' not in ch0['runtime']:
            # the recorded exercises predate the story's own size (planning rules 6, 2026-11-26): a stand-in around this
            # test's ten-minute lock lets the path go on; nobody judged the size of these subjects
            ch0['runtime']['natural_minutes'] = [8, 12]
            rep['predates_planning_rules_6'] = True
        if 'coverage' not in sel and 'promise' not in sel:
            # the recorded exercises predate the outward look and the working promise (planning rules 5, 2026-11-26):
            # as recorded they miss exactly those two and nothing else. A stand-in that says what it is lets the path
            # go on; no coverage is invented for research that never looked.
            before = h.load_core().subject_issues(subject, (rp / 'sources.md').read_text(encoding='utf-8'), 600,
                                                  ('V001', 'V002'), niche, claims)[0]
            # (what planning rules 8 ask of them is counted further down, on its own)
            before = [x for x in before if not h.load_core().PLANNING_RULES_V8.match(x)]
            self.assertEqual(before, [
                'subject_selection_needs_coverage:what_already_exists_on_this_subject_where_you_looked_and_what_this_film_adds',
                'subject_selection_needs_its_promise:working_title_thumbnail_idea_and_what_the_viewer_expects'], (name, before))
            ch = next(c for c in subject['candidates'] if str(c['id']) == str(sel['candidate']))
            sel['coverage'] = {
                'looked': [{'where': 'nowhere', 'for': 'existing videos on this subject'}],
                'none_found': 'this exercise was recorded before the outward look existed, so nothing was searched for',
                'this_film_adds': str(sel.get('why'))}
            sel['promise'] = {'working_title': f'A film about {ch["subject"]}',
                              'thumbnail_idea': f'one picture of {ch["subject"]}, as a stand-in',
                              'viewer_expects': str(ch.get('reward') or ch.get('why_it_matters'))}
            rep['predates_planning_rules_5'] = True
        if not isinstance(ch0.get('appetite'), dict) and 'audience_case' not in sel:
            # the recorded exercises predate the appetite reading and the audience case (planning rules 8, 2026-12-05):
            # as recorded they miss exactly those and nothing else. Stand-ins that say what they are let the path go on;
            # no appetite is invented for research that never looked for one.
            core8 = h.load_core()
            before8 = core8.subject_issues(subject, (rp / 'sources.md').read_text(encoding='utf-8'), 600,
                                           ('V001', 'V002'), niche, claims)[0]
            self.assertTrue(before8 and all(core8.PLANNING_RULES_V8.match(x) for x in before8), (name, before8))
            for c in subject['candidates']:
                c['appetite'] = {
                    'standing': 'indirect',
                    'looked': [{'where': 'nowhere (a stand-in)', 'for': 'this exercise predates the look', 'reached': True}],
                    'evidence': [{'id': 'Y0', 'what': 'a stand-in row', 'by': 'nobody', 'relation': 'reference',
                                  'read': 'listing', 'read_on': '2026-12-05', 'points': 'for',
                                  'shows': 'a stand-in: nobody read this audience for this exercise'}],
                    'reading': f'a stand-in for candidate {c["id"]}: this exercise was recorded before the appetite reading',
                    'why_pass': f'a stand-in for candidate {c["id"]}: nobody asked why a viewer would pass on it'}
                c.setdefault('promise', {'working_title': f'A film about {c["subject"]}',
                                         'thumbnail_idea': f'one picture of {c["subject"]}, as a stand-in',
                                         'viewer_expects': str(c.get('reward') or c.get('why_it_matters'))})
            sel['audience_case'] = {
                'who': 'a stand-in: this exercise was recorded before the audience case existed',
                'why_they_click': 'a stand-in: nobody weighed the click for this recorded exercise',
                'rests_on': ['Y0'],
                'assumes': 'a stand-in: nothing about its audience was ever assumed or tested',
                'would_fail_if': 'a stand-in: nobody asked how this one could fail with viewers'}
            rep['predates_planning_rules_8'] = True
        iss, warn = h.load_core().subject_issues(subject, (rp / 'sources.md').read_text(encoding='utf-8'), 600,
                                                 ('V001', 'V002'), niche, claims)
        rep['subject_issues'], rep['subject_warnings'] = iss, warn
        self.assertEqual(iss, [], (name, iss))
        d = h.direction_doc()
        d['subject'] = subject
        payv = [str(v['id']) for v in subject['value_to_carry'] if v.get('payoff') is True]
        for t in d['treatments']:
            t['carries_values'] = [{'value': p, 'how': f'treatment {t["id"]} lets the researched progression deliver it'}
                                   for p in payv]
        save(vd / 'direction.json', d)
        packet = cli('review-packet', '--run', run, '--video', 1, '--kind', 'treatment')
        meta = json.loads((vd / 'reviews' / 'packet-treatment-r1.json').read_text(encoding='utf-8'))
        doc = {'reviewer': 'test reader', 'findings': []}
        if meta.get('scope_request'):
            doc['on_request'] = {lab: 'yes: it stays on what was asked' for lab in meta['labels']}
            rep['treatment_reader_asked'] = meta['scope_request']
        save(Path(packet['findings_file']), doc)
        cli('review-record', '--run', run, '--video', 1, '--kind', 'treatment')
        lock = cli('direction-lock', '--run', run, '--video', 1, expected=None)
        self.assertTrue(lock.get('ok'), (name, lock))
        # the beat map and a placeholder script from the sketch; each hedge sentence becomes a line of its beat
        vals = {str(v['id']): v for v in subject['value_to_carry']}
        cands = {str(c['id']): c for c in subject['candidates']}
        mats = {str(m.get('id')): m for m in cands[str(subject['selection']['candidate'])].get('strongest_material') or []}
        sb = sketch['beats']
        per = [52 // len(sb) + (1 if i < 52 % len(sb) else 0) for i in range(len(sb))]
        lines, beats, k, t = [], [], 0, 0.0
        hedge_text = {}                      # line id -> the exercise's own hedge sentence placed on it
        cl = {c['id']: c for c in claims['claims']}
        for b, cnt in zip(sb, per):
            first = k + 1
            for _ in range(cnt):
                k += 1
                lines.append({'id': f'L{k:03}', 'text': self.WORDS + ' changed.', 'pause_after_s': 0})
            carried = [str(r) for r in b.get('carries') or []]
            beat = {'id': b['id'], 'start_s': round(t, 1), 'end_s': round(t + 600 * cnt / 52, 1), 'line_start': first,
                    'line_end': k, 'carries': carried}
            t += 600 * cnt / 52
            for key, default in (('narrative_job', 'deliver what the research found here'),
                                 ('experience', 'the viewer understands something new'),
                                 ('narration_direction', 'plain and curious'), ('visual_intent', 'a purposeful picture'),
                                 ('delivery_plan', 'the sentences carry it and the voice is left alone, because the lines are plain'),
                                 ('sound_direction', 'room tone and a light bed'), ('pace', 'unhurried')):
                beat[key] = b.get(key) or default
            for key in ('pace_relative', 'level_relative', 'energy_relative'):
                if b.get(key):
                    beat[key] = b[key]
            hedges, slot = {}, first
            for r, sentence in (b.get('hedges') or {}).items():
                if r not in carried or slot > k:
                    continue
                words = str(sentence).split()
                lines[slot - 1]['text'] = ' '.join(words + self.WORDS.split()[:max(0, 26 - len(words))]) + '.'
                hedges[r] = f'L{slot:03}'
                hedge_text[f'L{slot:03}'] = str(sentence)
                slot += 1
            if b.get('key_moment'):
                sig = dict(b.get('significance') or {})
                dep = sig.pop('depends_on', None) or b.get('depends_on')
                if isinstance(dep, list) and all(isinstance(x, dict) and x.get('from') for x in dep):
                    beat['depends_on'] = dep
                elif dep and beats:
                    beat['depends_on'] = [{'what': str(dep), 'from': beats[-1]['id']}]
                elif not sig.get('self_contained'):
                    sig['self_contained'] = 'everything it needs is given inside this beat'
                if str(sig.get('certainty') or '').lower() in ('contested', 'speculative'):
                    sig['hedge'] = next(iter(hedges.values()), f'L{first:03}')
                beat.update(key_moment=b['key_moment'], significance=sig)
            elif hedges:
                beat['hedges'] = hedges
            for r in carried:          # the writer ties each carried value's claims to a line of its beat
                ms = list(vals.get(r, {}).get('rests_on') or [])
                ms += [f for m in list(ms) for f in (mats.get(m) or {}).get('from') or []]
                for c in {c for m in ms for c in (mats.get(m) or {}).get('claims') or []}:
                    if c in cl and f'L{first:03}' not in cl[c].setdefault('line_refs', []):
                        cl[c]['line_refs'].append(f'L{first:03}')
            beats.append(beat)
        save(rp / 'claims.json', claims)
        save(vd / 'script.json', {'language': 'en', 'pace_wpm': 145, 'lines': lines, 'tags_exception': TAG_EXCEPTION})
        save(vd / 'opening.json', {'single_opening_why': 'a test fixture whose every line is the same plain sentence: no other way into it can be written'})      # placeholder lines: one opening only
        save(vd / 'craft-choices.json', {'choices':[{'measure':m,'why':'a test fixture of a few placeholder shots and tones: it plans no real picture rhythm and no real mix'} for m in ('pictures_per_min','seen_again_share','sound_under_voice_db','sound_moves_db')]})
        save(vd / 'beat-map.json', {'target_length_s': 600, 'beats': beats})
        # the placeholder script's comprehension signals (the exercise's own hedge sentences, placed one per line by this
        # harness) classified as the editorial stage would: kept, since the harness, not a writer, put them there
        sig = h.load_core().comprehension_signals(lines, beats, 145, 'en')
        comp = ''.join(f'- {x.split(":")[0].split("-")[0]}: necessary_complexity: the recorded sentences placed here by '
                       'the test harness, kept as written\n' for x in sig)
        (vd / 'editorial-review.md').write_text('## Self-audit\nNotes.\n' + ('## Comprehension\n' + comp if comp else ''),
                                                encoding='utf-8')
        h.review_script()
        pc = cli('plan-check', '--run', run, '--video', 1, expected=None)
        # The wording asked of key lines on unconfirmed claims (planning rules 5) went with the owner's decision of
        # 2026-12-10: real research with disputed and single-source claims now passes without it.
        self.assertFalse((vd / 'claim-wording.json').is_file(), name)
        self.assertNotIn('claim_wording', pc['creative'])
        self.assertFalse([x for x in pc['issues'] if 'claim' in x or 'hedge' in x or 'sources' in x], (name, pc['issues']))
        rep['plan_check_issues'] = pc['issues']
        self.assertTrue(pc['ready'], (name, pc['issues']))
        # the shot plan from the sketch: each beat's lines shared among its shots
        shots, comps, notes, recorded_as = [], ['wide', 'close', 'detail', 'medium'], {}, {}
        for b in beats:
            mine = [s for s in sketch['shots'] if str(s.get('beat_id')) == b['id']] or [{}]
            span = list(range(b['line_start'], b['line_end'] + 1))
            cut = [span[i * len(span) // len(mine):(i + 1) * len(span) // len(mine)] for i in range(len(mine))]
            for s, part in zip(mine, cut):
                if not part:
                    continue
                sid = f'S{len(shots) + 1}'
                shots.append({'id': sid, 'beat_id': b['id'], 'line_start': f'L{part[0]:03}', 'line_end': f'L{part[-1]:03}',
                              'composition': comps[len(shots) % 4], 'new_thing': s.get('new_thing') or 'what this beat adds',
                              'frame_prompt': s.get('frame_prompt') or f'an illustrated still for {b["id"]}, one clear subject',
                              **({'carries_significance': s['carries_significance']} if s.get('carries_significance') else {})})
                notes[sid] = s.get('content_note')
                recorded_as[sid] = str(s.get('id'))
        save(run / '60-visuals/video-01/shot-plan.json', {'video': 1, 'shots': shots})
        sc = cli('shot-check', '--run', run, '--video', 1, expected=None)
        flagged = sorted({x.split('_prompt_content_flag_unanswered')[0][len('shot_'):] for x in sc['issues']
                          if '_prompt_content_flag_unanswered:' in x})
        if flagged:
            # the house content gate fired on a picture prompt: it stays refused until the director answers it, and
            # the answer is recorded with the sketch (content_note), never invented here
            rep['content_gate_fired'] = {f: next(x for x in sc['issues'] if x.startswith(f'shot_{f}_')) for f in flagged}
            self.assertTrue(all(notes.get(f) for f in flagged), (name, 'unanswered content flags', flagged))
            for x in shots:
                if notes.get(x['id']):
                    x['content_note'] = notes[x['id']]
            save(run / '60-visuals/video-01/shot-plan.json', {'video': 1, 'shots': shots})
            sc = cli('shot-check', '--run', run, '--video', 1, expected=None)
        # no picture is asked how it shows what the research leaves open (the owner, 2026-12-10): contested and
        # speculative beats pass the shot check as they are
        self.assertFalse([x for x in sc['issues'] if 'uncertainty' in x], (name, sc['issues']))
        nines = [x for x in sc['issues'] if h.load_core().PLANNING_RULES_V9.match(x)]
        if nines:
            # the recorded exercises predate planning rules 9 (2026-12-06). As recorded, every one of them asks the image
            # model to paint an arrow, a chart or a time line, and none says which real things it shows: the habit the
            # rules name, seen in six plans of six niches by a fresh agent. Where a director's answers are recorded with
            # the exercise (rules-9.json) they are applied: the picture without the mark and the real drawing that
            # carries it, or a scene that is only drawn, on its own ground. Elsewhere a stand-in that says what it is
            # lets the path go on. No drawing is made and nobody looked at a real thing for these exercises.
            self.assertEqual([x for x in sc['issues'] if x not in nines], [], (name, sc['issues']))
            painted = {x.split('_asks_the_image_model_to_draw:')[0][len('shot_'):]: x.split(':')[1]
                       for x in nines if '_asks_the_image_model_to_draw:' in x}
            self.assertTrue(painted, (name, nines))
            self.assertTrue(any(x.startswith('real_things_not_considered:') for x in nines), (name, nines))
            self.assertEqual([x for x in nines if '_asks_the_image_model_to_draw:' not in x
                              and not x.startswith('real_things_not_considered:')], [], (name, nines))
            answers, drawn = nine.get('shots') or {}, []
            for x in shots:
                if x['id'] not in painted:
                    continue
                a = answers.get(recorded_as[x['id']])
                if not a:
                    x['painted_graphic'] = ('a stand-in: this exercise was recorded before the rule, and nobody weighed '
                                            'a real drawing for this picture')
                    continue
                if a.get('ground') is not None:
                    x.pop('frame_prompt', None)
                    x['ground'] = a['ground']
                else:
                    x['frame_prompt'] = a['frame_prompt']
                x['diagram_or_overlay'] = a['diagram_or_overlay']
                drawn.append(x['id'])
            save(rp / 'real-things.json', nine.get('real_things') or {
                'things': [], 'none_because': 'a stand-in: this exercise was recorded before real things were asked '
                                              'about, so nobody listed or looked at the ones it shows'})
            rep.update(predates_planning_rules_9=True, asked_the_image_model_to_paint=painted,
                       given_to_a_real_drawing=drawn, kept_painted_by_a_stand_in=sorted(set(painted) - set(drawn)),
                       real_things_answer='the exercise\'s own' if nine.get('real_things') else 'a stand-in')
            save(run / '60-visuals/video-01/shot-plan.json', {'video': 1, 'shots': shots})
            sc = cli('shot-check', '--run', run, '--video', 1, expected=None)
            rep['drawn'] = sc.get('drawn')
            self.assertEqual([x for x in sc['issues'] if h.load_core().PLANNING_RULES_V9.match(x)], [], (name, sc['issues']))
            self.assertEqual(sorted(sum((sc.get('drawn') or {}).get('by_beat', {}).values(), [])), sorted(drawn), (name, sc.get('drawn')))
        rep['shot_check_issues'] = sc['issues']
        self.assertTrue(sc['ready'], (name, sc['issues']))
        # what the image and music workers would be given
        jobp = h.home / 'job.json'
        cli('style-lock', '--run', run, '--video', 1, '--style-prompt', 'illustrated, muted palette', '--departs-when', 'photorealistic, flat vector')   # the locked look
        save(jobp, {'op': 'generate', 'run': str(run), 'video': 1,
                    'images': [{'shot_id': s['id'], 'prompt': s['frame_prompt'] + ', illustrated, muted palette',
                                'out': str(h.home / f'{s["id"]}.png')} for s in shots if s.get('frame_prompt')]})
        mg = cli('media-check', '--job', jobp, '--kind', 'stills', expected=None)
        self.assertTrue(mg['ok'], (name, mg['issues']))
        by_beat = {b['id']: b for b in beats}
        for item in mg['direction']['items']:
            b = by_beat[item['beat_id']]
            self.assertEqual([v['id'] for v in item.get('carries_values') or []], b['carries'])
            for v in item.get('carries_values') or []:
                # whatever the plan wrote of a value's certainty and framing reaches the picture as data, never a rule
                self.assertEqual(v['certainty'], vals[v['id']].get('certainty'))
                own = vals[v['id']].get('hedge') or vals[v['id']].get('framed_as')
                self.assertEqual(v.get('framing'), own or None, (name, v))
            if b.get('key_moment'):
                self.assertTrue(item.get('matters_because'), (name, item))      # what the moment means, on every shot
        keys = [b['id'] for b in beats if b.get('key_moment')]
        for k in keys:                       # and at least one shot of each key moment says how its picture carries it
            self.assertTrue(any(i.get('carries_significance') for i in mg['direction']['items'] if i['beat_id'] == k)
                            or any(s.get('carries_significance') for s in shots      # a drawn scene carries it itself
                                   if s['beat_id'] == k and s.get('ground') is not None), (name, k))
        if keys:
            save(jobp, {'run': str(run), 'video': 1, 'tracks': [{'beats': keys, 'caption': 'a bed under these moments',
                                                                 'serves': 'a quiet bed that leaves these moments their weight'}]})
            mu = cli('media-check', '--job', jobp, '--kind', 'music', expected=None)
            self.assertTrue(mu['ok'] and all(mu['direction']['items'][0]['beats'][k].get('key_moment') for k in keys),
                            (name, mu))
        # one researched value revised: only the beats that carry it, their lines and their shots
        r = next(r for b in beats for r in b['carries'])
        d = json.loads((vd / 'direction.json').read_text(encoding='utf-8'))
        for v in d['subject']['value_to_carry']:
            if str(v['id']) == r:
                v['what'] = str(v['what']) + ' (said more exactly)'
        save(vd / 'direction.json', d)
        rev = cli('direction-lock', '--run', run, '--video', 1, '--revise', f'{r} said more exactly', expected=None)
        self.assertTrue(rev.get('ok'), (name, rev))
        req = json.loads((vd / 'direction-lock.json').read_text(encoding='utf-8'))['required']
        want = sorted(b['id'] for b in beats if r in b['carries'])
        self.assertEqual(sorted(req['beat-map']['parts']), want)
        self.assertEqual(sorted(req['shot-plan']['parts']), sorted(s['id'] for s in shots if s['beat_id'] in want))
        self.assertFalse({'stills', 'narration', 'music', 'edit', 'voice', 'style-bible'} & set(rev['affects']))
        rep.update(beats=len(beats), key_moments=keys, values=sorted(vals), shots=len(shots),
                   carried={b['id']: b['carries'] for b in beats if b['carries']},
                   hedged={b['id']: b.get('hedges') for b in beats if b.get('hedges')},
                   image_inputs_example=mg['direction']['items'][0],
                   revision_reached={'value': r, 'beats': want, 'affects': rev['affects']})
        type(self).report[name] = rep

    def test_history(self):
        self.run_path('history')

    def test_geography(self):
        self.run_path('geography')

    def test_human_body(self):
        self.run_path('human-body')

    def test_knife_sharpening(self):
        self.run_path('knife-sharpening')

    def test_moon_vanishes(self):
        self.run_path('moon-vanishes')

    def test_history_after_the_fixes(self):
        # the same history brief, run again once the manual asked for a wide survey first, read finalists, an ending
        # from the subject's own material and single-source key moments attributed or corroborated (rules dropped on
        # 2026-12-10; the recorded exercise stays as data and still runs the whole path)
        self.run_path('history-r2')


class SubjectSelectionExerciseTests(unittest.TestCase):
    """Choosing a subject on evidence that was really read (2026-12-05, the owner's brief on who wants a video). Each
    folder of tests/fixtures/subject-selection is one fresh reader's work at one step, discovery to selection, from
    the manuals alone and the browser: the packet it was given and the record it returned, kept exactly as returned
    (README.md there says how each was made). Five niches on the manuals of that day, and one pool also on the
    manuals as they stood before. What is pinned here is what the mechanism decided and that the checks accept an
    honest record as a person wrote it: figures as the page showed them, a lightly read lead, a pool turned down.
    Nothing here scores a subject: the checks ask that the evidence was read and that the choice rests on it."""

    FIX = ROOT / 'tests' / 'fixtures' / 'subject-selection'
    # slate -> the lead chosen (None: the whole pool was turned down)
    CHOSEN = {'survival': 'T1', 'money': None, 'origins': 'T1', 'climates': 'C3', 'training': 'H3'}

    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location('static_core_exercises', TOOL)
        cls.core = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.core)

    def load(self, slate):
        """(record, subject, {ref: public figures row}). Two shapes were returned: every record under the file name
        the manual gives it (`records`), or the same fields flat."""
        rec = json.loads((self.FIX / slate / 'record.json').read_text(encoding='utf-8'))
        recs = rec['records'] if isinstance(rec.get('records'), dict) else rec
        subj = refs = None
        for k, v in recs.items():
            if isinstance(v, dict) and isinstance(v.get('subject'), dict):
                subj = v['subject']
            elif k == 'subject' and isinstance(v, dict):
                subj = v
            elif 'public-figures' in k and isinstance(v, dict):
                refs = v
        subj = recs if subj is None else subj
        if refs is None and isinstance(recs.get('references'), list):
            refs = {'read_at': rec.get('read_on'), 'references': recs['references']}
        figs = {str(r.get('ref')).upper(): {**r, 'read_on': r.get('read_on') or r.get('read_at') or refs.get('read_at')}
                for r in (refs or {}).get('references') or [] if isinstance(r, dict)}
        return rec, subj, figs

    def rules8(self, subj, figs):
        iss = self.core.subject_issues(subj, sources_text='', refs=list(figs), figures=figs or None)[0]
        return [x for x in iss if self.core.PLANNING_RULES_V8.match(x)]

    def test_every_record_written_from_the_manuals_passes_as_it_was_returned(self):
        c = self.core
        for slate, want in self.CHOSEN.items():
            with self.subTest(slate=slate):
                rec, subj, figs = self.load(slate)
                # the references were read against their own channels, or the row says why it could not be
                self.assertGreaterEqual(len(figs), 4)
                self.assertEqual([k for k, r in figs.items() if not c.figure_row_read(r)], [])
                self.assertTrue([k for k, r in figs.items() if c.figure_sums(r)['times_channel_usual']], slate)
                # the whole subject check finds nothing to say about who wants it
                self.assertEqual(self.rules8(subj, figs), [])
                sel = subj.get('selection') if isinstance(subj.get('selection'), dict) else {}
                self.assertEqual(sel.get('candidate'), want)
                cands = {str(x.get('id')): x for x in subj['candidates']}
                self.assertGreaterEqual(len(cands), 5)
                for cid, cand in cands.items():           # every lead was weighed as a video, the chosen one strictly
                    self.assertEqual(c.appetite_issues(cid, cand, cid == want), [], (slate, cid))
                    self.assertIn(cand['appetite']['standing'], c.APPETITE_STANDINGS)
                if want is None:
                    continue
                ch = cands[want]
                self.assertEqual(c.audience_case_issues(sel, ch, list(figs), figs), ([], []))
                self.assertEqual(c.selection_promise_issues(sel.get('promise')), [])
                self.assertEqual(c.coverage_issues({**sel['coverage'], 'looked': ch['appetite']['looked']}), [])
                # the case rests on something read that points to wanting, and says what it does not know
                rows = {str(r.get('id')): r for r in c.appetite_rows(ch)}
                rests = [str(x) for x in sel['audience_case']['rests_on']]
                self.assertTrue([x for x in rests if x in figs or (rows.get(x) or {}).get('points') == 'for'], rests)
                self.assertGreaterEqual(len(sel['audience_case']['assumes'].split()), 8)
                # each lead set aside has its own reason
                whys = [x.get('why_not') for x in sel['over_alternatives']]
                self.assertEqual(len(set(whys)), len(cands) - 1)

    def test_what_decided_each_pool(self):
        c = self.core
        # Scouts agreeing is not evidence: the heat-wave lead came back from three of four scouts and was set aside,
        # because its answer has been told already; the chosen lead is the one real viewers were read choosing.
        rec, subj, figs = self.load('survival')
        cands = {x['id']: x for x in subj['candidates']}
        self.assertEqual((cands['T1']['appetite']['standing'], cands['T2']['appetite']['standing']), ('direct', 'direct'))
        self.assertIn('three scouts', json.dumps(rec['turned_down'][0]).lower())
        self.assertEqual(len(list((self.FIX / 'survival' / 'scouts').glob('scout-*.json'))), 4)
        # The richest material does not decide: the lead with the fullest research was read as offered and passed
        # over, and the choice went to the one whose own viewers asked for the film.
        rec, subj, figs = self.load('climates')
        cands = {x['id']: x for x in subj['candidates']}
        self.assertEqual(cands['C1']['appetite']['standing'], 'against')
        self.assertIn('question', [r['relation'] for r in c.appetite_rows(cands['C3'])])
        # A choice can stand on what is near it, and says so: no video of the chosen story had travelled.
        rec, subj, figs = self.load('origins')
        ch = next(x for x in subj['candidates'] if x['id'] == 'T1')
        self.assertEqual(ch['appetite']['standing'], 'indirect')
        self.assertFalse([r for r in c.appetite_rows(ch) if r['relation'] == 'same_subject' and r['points'] == 'for'])
        # A plain how-to nobody could find a twist in was weighed as a video like the others, with its own evidence.
        rec, subj, figs = self.load('training')
        h1 = next(x for x in subj['candidates'] if x['id'] == 'H1')
        self.assertEqual((h1['appetite']['standing'], c.appetite_issues('H1', h1, True)), ('direct', []))
        # A weak pool is turned down, each lead for its own reason, with the look kept and the next search named.
        rec, subj, figs = self.load('money')
        self.assertIsNone(subj['selection'])
        self.assertEqual(len({x['why'] for x in rec['turned_down']}), len(subj['candidates']))
        self.assertTrue(rec['next_search'])
        self.assertTrue(all(c.appetite_rows(x) for x in subj['candidates']))

    def test_the_same_weak_pool_on_the_earlier_manuals_was_chosen_from(self):
        # The contrast the work was for. Given the same five money leads and a neutral brief, a reader on the manuals
        # as they stood before chose "the strongest of a weak pool" (its own words), with nothing read about who
        # wants it. The checks name that: no appetite reading and no audience case. (That the alternatives were
        # compared as subjects, never as videos, was a check until 2026-12-08 and is the director's reasoning now.)
        rec, subj, figs = self.load('money-earlier-manuals')
        self.assertEqual(subj['selection']['candidate'], 'W5')
        self.assertIn('strongest of a weak pool', subj['selection']['why'])
        got = self.rules8(subj, figs)
        for name in ('subject_selection_needs_its_audience_case', 'subject_candidate_W5_needs_its_appetite_read'):
            self.assertTrue([x for x in got if x.startswith(name)], (name, got))

    def test_a_plain_how_to_can_win_on_the_same_evidence(self):
        # The training pool again, after manual 02 stopped saying that "better made" is no reason to click (read
        # strictly, that turns down most plain how-tos and favours a surprising finding: the first reader said so).
        # The same rows with the first reader's conclusions removed, and no browsing. The first reader chose the
        # finding with a routine (H3); this one chose the plain how-to (H1), turned into a week-by-week plan for
        # the person still at zero, with no surprise in it, and wrote down what the film cannot answer. Both called
        # it close. What is pinned is that the plain subject is weighed as a want that comes back, never excluded.
        c = self.core
        rec = json.loads((self.FIX / 'training-retest' / 'record.json').read_text(encoding='utf-8'))
        leads = {x['id']: x for x in rec['leads']}
        self.assertEqual(rec['selection']['candidate'], 'H1')
        self.assertEqual({k: v['standing'] for k, v in leads.items()},
                         {'H1': 'ordinary', 'H2': 'indirect', 'H3': 'ordinary', 'H4': 'indirect', 'H5': 'untested'})
        self.assertTrue(all(v['standing'] in c.APPETITE_STANDINGS for v in leads.values()))
        self.assertEqual([k for k, v in leads.items() if c.selection_promise_issues(v['promise'])], [])
        case = rec['selection']['audience_case']
        self.assertEqual([k for k in c.AUDIENCE_CASE_KEYS if len(str(case.get(k) or '').split()) < 6], [])
        self.assertTrue(set(case['rests_on']) & {'P3', 'V012'})          # a newcomer lifted, and the niche's own model
        self.assertIn('comes back', rec['selection']['why'])
        self.assertEqual(self.load('training')[1]['selection']['candidate'], 'H3')    # the first reading

    def test_no_record_scores_ranks_or_thresholds_a_subject(self):
        def keys(x):
            if isinstance(x, dict):
                for k, v in x.items():
                    yield str(k).lower()
                    yield from keys(v)
            elif isinstance(x, list):
                for v in x:
                    yield from keys(v)
        for slate in self.CHOSEN:
            rec, subj, figs = self.load(slate)
            bad = [k for k in keys(subj) if re.search(r'score|rank|rating|weight|threshold|percent', k)]
            self.assertEqual(bad, [], slate)


class NicheDiscoveryTests(unittest.TestCase):
    """2026-11-24, the user's brief on dynamic niche discovery: the analysis work is split by reading work alone, the
    niches are discovered from the finished analyses (any number of them, overlapping, with outliers), and the user's
    pick is locked for the length, the direction's evidence family and the subject's scope."""
    # id: (duration_s, watch sheets, shots, words, card niches, story form). Made-up subjects, unrelated to any run.
    REFS = {'V001': (1800., 30, 600, 5200, ['lighthouses'], 'single-night investigation'),
            'V002': (600., 10, 180, 1700, ['lighthouses'], 'single-night investigation'),
            'V003': (660., 11, 200, 1800, ['lighthouses', 'sourdough'], 'second-person life story'),
            'V004': (540., 9, 300, 1500, ['sourdough'], 'recipe tutorial'),
            'V005': (900., 15, 260, 2600, ['sourdough', 'food chemistry'], 'myth-busting explainer'),
            'V006': (720., 12, 150, 2000, ['tide pools'], 'nature documentary'),
            'V007': (200., 4, 90, 600, ['sourdough'], 'quick tip')}

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.home = Path(self.tmp.name)
        refs = self.home/'references'
        refs.mkdir()
        colours = ('red', 'blue', 'green', 'yellow', 'cyan', 'magenta', 'white')      # distinct clips, no duplicates
        for i, _vid in enumerate(self.REFS, 1):
            subprocess.run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', '-f', 'lavfi', '-i',
                            f'color=c={colours[i - 1]}:s=64x36:r=5', '-t', '0.6', '-pix_fmt', 'yuv420p',
                            str(refs/f'clip_{i}.mp4')], check=True)
        self.run = Path(cli('init', '--references', refs, '--workspace', self.home/'runs', '--slug', 'discovery')['run'])
        cli('scan', '--run', self.run)
        invp = self.run/'00-inventory/references.json'
        inv = json.loads(invp.read_text(encoding='utf-8'))
        for row in inv['items']:
            if row['id'] in self.REFS:
                row['duration_s'] = self.REFS[row['id']][0]
        save(invp, inv)
        for vid in self.REFS:
            self.analyse(vid)

    def analyse(self, vid, niches=None):
        """A finished analysis: measurements, shot sheets index, card, notes, content review."""
        dur, watch, shots, words, nn, form = self.REFS[vid]
        av = self.run/'20-analysis/av'
        save(av/f'{vid}.json', {'sheets': [str(av/vid/f'sheet-{k:03d}.jpg') for k in range(1, watch + 1)],
                                'shots': [{'start_s': k} for k in range(shots)],
                                'inspect_candidates': [{} for _ in range(shots // 50)],
                                'summary': {'narration': {'words': words, 'speech_rate_wpm': 150 + int(vid[1:]) * 5,
                                                          'pitch_range_st': {'median': 9.0},
                                                          'pause_profile': {'longest_pause_s': 0.8}},
                                            'picture': {'cuts_per_min': round(shots / (dur / 60), 1)}}})
        save(self.run/'20-analysis/content'/f'{vid}-shots'/'index.json', {'reference_id': vid, 'sheets': -(-shots // 36)})
        save(self.run/'20-analysis/cards'/f'{vid}.json', {
            'reference_id': vid, 'niches': niches or nn, 'story_form': form, 'language': 'en',
            'editorial_summary': 'a video about ' + ', '.join(niches or nn), 'visual_medium': 'drawn stills',
            'narrator_character': 'a calm guide', 'delight': [{'what': 'a concrete surprise every minute'}],
            'viewer_experience': [{'start_s': 0, 'end_s': 30, 'question': 'what', 'evidence': '[O] 00:10'}]})
        (self.run/'20-analysis'/f'{vid}-notes.md').write_text('notes', encoding='utf-8')
        save(self.run/'20-analysis/content'/f'{vid}.json', {'reference_id': vid, 'segments': [],
                                                           'story_without_exclusions': {'status': 'coherent'}})

    def plan(self, *extra, expected=0):
        return cli('analysis-plan', '--run', self.run, *extra, expected=expected)

    @staticmethod
    def niche(nid, name, core, overlap=(), cohorts=(), forms=None):
        refs = list(core) + list(overlap)
        return {'id': nid, 'name': name, 'identity': f'videos about {name}: what it is and why people care about it',
                'boundary': f'stops being this niche when the video is no longer about {name} at all',
                'viewer_reward': f'the satisfaction of understanding {name} from the inside, step by step',
                'members': [{'ref': r, 'role': 'core', 'why': f'its card says it is about {name}'} for r in core]
                + [{'ref': r, 'role': 'overlap', 'why': f'it is partly about {name} too'} for r in overlap],
                'formats': forms or [{'form': 'how they tell it', 'refs': refs}],
                'comparable_cohorts': [{'id': c, 'refs': list(r), 'why_comparable': 'the same kind of telling at one '
                                        'runtime family'} for c, r in cohorts],
                'evidence': [{'ref': core[0], 'at': '00:10', 'observed': f'the opening shows {name} at work'}]}

    def check_map(self, m, expected=0):
        cli('niche-evidence', '--run', self.run)
        save(self.run/'20-analysis/niche-map.json', m)
        return cli('niche-check', '--run', self.run, expected=expected)

    def three_niches(self, extra_n2=()):
        return {'niches': [self.niche('N1', 'lighthouses', ['V001', 'V002'], overlap=['V003'],
                                      cohorts=[('keeper-nights', ['V002', 'V003'])]),
                           self.niche('N2', 'sourdough', ['V004', 'V005', 'V007'], overlap=['V003', *extra_n2],
                                      cohorts=[('bread-explainers', ['V004', 'V005'])],
                                      forms=[{'form': 'recipe tutorial', 'refs': ['V004', 'V007']},
                                             {'form': 'myth-busting explainer', 'refs': ['V005']},
                                             {'form': 'second-person life story', 'refs': ['V003', *extra_n2]}]),
                           self.niche('N3', 'tide pools', ['V006'])]}

    def test_the_analysis_is_split_by_reading_work_alone(self):
        for n in (2, 3, 5):
            out = self.plan('--all', '--dry-run', '--agents', n)
            refs = [r for b in out['batches'] for r in b['refs']]
            self.assertEqual(sorted(refs), sorted(self.REFS))                     # every reference, once
            self.assertEqual(len(out['batches']), n)
            loads = [b['load'] for b in out['batches']]
            self.assertLessEqual(max(loads) - min(loads), out['balance']['largest_single_reference_load'])
            self.assertEqual(out, self.plan('--all', '--dry-run', '--agents', n))   # the same work, the same split
        # what the videos are about never moves a reference between batches
        before = self.plan('--all', '--dry-run', '--agents', 3)['batches']
        for vid in self.REFS:
            self.analyse(vid, niches=['something else entirely'])
        self.assertEqual(before, self.plan('--all', '--dry-run', '--agents', 3)['batches'])
        # without --agents: the work over the per-agent budget, at most the configured maximum
        out = self.plan('--all', '--dry-run')
        self.assertEqual(out['agents'], max(1, min(5, -(-out['total_load'] // 260))))
        # the written plan: rows of work only; one brief per agent naming its own references and no others
        out = self.plan('--all', '--agents', 2)
        plan = json.loads(Path(out['plan']).read_text(encoding='utf-8'))
        self.assertEqual(set(plan['batches'][0]['refs'][0]), {'ref', 'duration_s', 'watch_sheets', 'shot_sheets',
                                                              'transcript_words', 'inspect_candidates', 'load'})
        for b in plan['batches']:
            brief = Path(b['brief']).read_text(encoding='utf-8')
            self.assertNotIn('{{', brief)
            mine = {r['ref'] for r in b['refs']}
            for vid in self.REFS:
                self.assertEqual(f'- {vid} ·' in brief, vid in mine, (vid, b['agent']))
            self.assertIn('by reading work alone', brief)
            self.assertIn('Never compare a reference with the others on your list', brief)
            self.assertIn('Leave `cohort_id` out', brief)
            self.assertTrue(Path(b['todo']).is_file())
        # by default only what is not analysed yet; a plan still at work is replaced only with a reason
        (self.run/'20-analysis'/'V004-notes.md').unlink()
        self.assertEqual([r for b in self.plan('--dry-run')['batches'] for r in b['refs']], ['V004'])
        self.assertIn('still has these references in analysis', self.plan(expected=2)['error'])
        self.assertEqual(self.plan('--replace-why', 'the agent of V004 stopped before its notes')['round'], 2)

    def test_the_evidence_is_the_same_whatever_the_batches(self):
        cli('niche-evidence', '--run', self.run)
        ev, md = self.run/'20-analysis/niche-evidence.json', self.run/'20-analysis/niche-evidence.md'
        first = (ev.read_bytes(), md.read_bytes())
        for n in (2, 4):
            self.plan('--all', '--agents', n)
            cli('niche-evidence', '--run', self.run)
            self.assertEqual(first, (ev.read_bytes(), md.read_bytes()))
        data = json.loads(first[0])
        self.assertEqual([r['ref'] for r in data['references']], sorted(self.REFS))
        self.assertNotIn('r1-a', first[1].decode('utf-8'))
        self.assertEqual(set(data['references'][0]) - {'ref', 'file', 'card', 'language', 'measured'},
                         {'subject', 'format', 'viewer_reward', 'visual_style', 'narration', 'runtime_and_pacing',
                          'content', 'sound'})                                 # each dimension apart

    def test_any_evidence_supported_number_of_niches(self):
        one = {'niches': [self.niche('N1', 'lighthouses', ['V001', 'V002', 'V003'])],
               'outliers': [{'ref': r, 'why': 'no audience in common with the others'}
                            for r in ('V004', 'V005', 'V006', 'V007')]}
        three = self.three_niches()
        for agents in (2, 5):                    # however the analysis was split, the map alone says how many
            self.plan('--all', '--agents', agents)
            self.assertEqual(self.check_map(one)['facts']['niches'], 1)
            out = self.check_map(three)
            self.assertEqual(out['facts']['niches'], 3)
        self.assertEqual(out['facts']['in_several_niches'], {'V003': ['N1:overlap', 'N2:overlap']})
        self.assertEqual(out['facts']['members']['N2'], {'core': ['V004', 'V005', 'V007'], 'overlap': ['V003']})
        c = out['facts']['cohorts']['keeper-nights']
        self.assertEqual((c['standard_s'], c['length_would_refuse']), (630, []))
        b = out['facts']['cohorts']['bread-explainers']
        self.assertEqual((b['standard_s'], b['story_forms'], b['niche']), (720, 2, 'N2'))

    def test_the_check_holds_the_map_to_its_evidence(self):
        m = {'niches': [self.niche('N1', 'lighthouses', ['V001', 'V002'], cohorts=[('c1', ['V002', 'V006'])])],
             'outliers': [{'ref': 'V004', 'why': ''}]}
        m['niches'][0]['members'].append({'ref': 'V009', 'role': 'core', 'why': 'a reference that is not in this run'})
        m['niches'][0]['members'][1]['why'] = ''
        iss = self.check_map(m, expected=2)['issues']
        for want in ('references_not_in_any_niche_or_outliers:V003,V005,V006,V007',
                     'niche_N1_member_is_not_a_reference_of_this_run:V009',
                     'niche_N1_member_V002_needs_why_from_its_own_evidence',
                     'niche_N1_cohort_c1_names_non_members:V006', 'outlier_V004_needs_why'):
            self.assertIn(want, iss)
        only_overlap = self.niche('N2', 'tide pools', ['V006'])
        only_overlap['members'][0]['role'] = 'overlap'
        iss = self.check_map({'niches': [only_overlap, self.niche('N1', 'all the rest', ['V001', 'V002', 'V003', 'V004',
                                                                                           'V005', 'V007'])]},
                             expected=2)['issues']
        self.assertIn('niche_N2_needs_a_core_member', iss)
        # a card changed after the evidence was laid out: the map would rest on evidence that is no longer there
        good = self.three_niches()
        self.check_map(good)
        cp = self.run/'20-analysis/cards/V001.json'
        card = json.loads(cp.read_text(encoding='utf-8')); card['niches'] = ['weather']; save(cp, card)
        self.assertIn('niche_evidence_outdated:run_niche-evidence_again:V001',
                      cli('niche-check', '--run', self.run, expected=2)['issues'])
        self.assertIn('needs_a_name', ' '.join(self.check_map({'niches': [{**good['niches'][0], 'name': ''}]
                                                                + good['niches'][1:]}, expected=2)['issues']))
        # a cohort that cannot give a Standard length is said plainly (a warning, never a refusal of the map)
        short = self.three_niches()
        short['niches'][1]['comparable_cohorts'] = [{'id': 'quick-and-long', 'refs': ['V004', 'V007'],
                                                    'why_comparable': 'both teach one bread at home, start to finish'}]
        res = self.check_map(short)
        self.assertTrue(any('quick-and-long' in w and 'gives no Standard' in w and 'long-form floor' in w
                            for w in res['warnings']), res['warnings'])

    def test_a_niche_that_is_one_batch_is_reported(self):
        out = self.plan('--all', '--agents', 2)
        b1, b2 = out['batches'][0]['refs'], out['batches'][1]['refs']
        res = self.check_map({'niches': [self.niche('N1', 'first share', b1), self.niche('N2', 'second share', b2)]})
        self.assertTrue(any('exactly the references of analysis batch r1-a1' in w for w in res['warnings']),
                        res['warnings'])
        self.assertEqual(res['facts']['batches_per_niche']['N1'], {'r1-a1': len(b1)})
        # the warning names exactly the niches whose members are one batch's references, whichever they are
        m = self.three_niches()
        res = self.check_map(m)
        batches = [set(b['refs']) for b in out['batches']]
        want = sorted(n['id'] for n in m['niches']
                      if len(n['members']) > 1 and {x['ref'] for x in n['members']} in batches)
        self.assertEqual(sorted(w.split()[1] for w in res['warnings'] if 'exactly the references' in w), want)

    def test_the_users_pick_is_locked_and_carried_downstream(self):
        pace = ('--pace-wpm', 150, '--pace-why', 'the test narrator reads at this pace')
        out = cli('length', '--run', self.run, '--video', 1, '--mode', 'own', '--minutes', 11, *pace, expected=2)
        self.assertIn('niche-lock', out['error'])                               # a new run picks its niche first
        self.check_map(self.three_niches())
        self.assertIn('--user-words', cli('niche-lock', '--run', self.run, '--niche', 'N2', expected=2)['error'])
        out = cli('niche-lock', '--run', self.run, '--niche', 'sourdough', '--user-words', 'the bread one')
        self.assertEqual((out['niche'], out['niche_id']), ('sourdough', 'N2'))
        st = json.loads((self.run/'state.json').read_text(encoding='utf-8'))
        self.assertEqual((st['selected_niche'], st['selected_niche_id']), ('sourdough', 'N2'))
        self.assertIn('one niche only', cli('niche-lock', '--run', self.run, '--niche', 'N1', '--user-words', 'x',
                                            expected=2)['error'])
        self.assertTrue(cli('niche-lock', '--run', self.run, '--niche', 'N2', '--user-words', 'again')['unchanged'])
        spec = importlib.util.spec_from_file_location('static_studio_core', TOOL)
        core = importlib.util.module_from_spec(spec); spec.loader.exec_module(core)
        self.assertEqual(core.locked_niche_names(self.run, {}), {'sourdough', 'n2'})
        # the overlap member told in another format is part of the niche's evidence family
        self.assertEqual(core.niche_family_refs(self.run, {}), {'V003', 'V004', 'V005', 'V007'})
        # Standard from the niche's own cohort: two forms, and the map's reason why their lengths compare
        out = cli('length', '--run', self.run, '--video', 1, '--mode', 'standard', '--cohort-id', 'bread-explainers',
                  '--refs', 'V004,V005', *pace)
        self.assertEqual(out['locked_target_s'], 720)
        ll = json.loads((self.run/'40-plans/video-01/length-lock.json').read_text(encoding='utf-8'))
        self.assertEqual((ll['niche'], ll['niche_id'], ll['cohort_id']), ('sourdough', 'N2', 'bread-explainers'))
        self.assertEqual(ll['forms_why'], 'the same kind of telling at one runtime family')
        self.assertEqual(ll['story_forms'], ['myth-busting explainer', 'recipe tutorial'])
        # a reference outside the niche cannot set a length, and another niche cannot be asked for
        self.assertIn('must still match the selected group', cli(
            'length', '--run', self.run, '--video', 2, '--mode', 'own', '--minutes', 12, '--refs', 'V001', *pace,
            expected=2)['error'])
        self.assertIn('one niche only', cli('length', '--run', self.run, '--video', 2, '--mode', 'own', '--niche',
                                            'lighthouses', '--minutes', 12, *pace, expected=2)['error'])
        cli('length', '--run', self.run, '--video', 2, '--mode', 'own', '--minutes', 12, *pace)   # the whole niche
        # 'more': a revised map gains a member; the same niche's lock is refreshed, with why
        self.check_map(self.three_niches(extra_n2=('V006',)))
        self.assertIn('--why', cli('niche-lock', '--run', self.run, '--niche', 'N2', '--refresh', expected=2)['error'])
        cli('niche-lock', '--run', self.run, '--niche', 'N2', '--refresh', '--why', 'a new reference joined the map')
        lock = json.loads((self.run/'20-analysis/niche-lock.json').read_text(encoding='utf-8'))
        self.assertIn('V006', {m['ref'] for m in lock['members']})
        self.assertEqual((lock['user_words'], len(lock['refreshed'])), ('the bread one', 1))
        # a member a locked length rests on cannot leave the niche
        gone = self.three_niches()
        n2 = gone['niches'][1]
        n2['members'] = [m for m in n2['members'] if m['ref'] != 'V005']
        n2['formats'] = [f for f in n2['formats'] if f['refs'] != ['V005']]
        n2['comparable_cohorts'] = []
        gone['outliers'] = [{'ref': 'V005', 'why': 'moved out in a revised reading of its card'}]
        self.check_map(gone)
        self.assertIn('locked length rests on', cli('niche-lock', '--run', self.run, '--niche', 'N2', '--refresh',
                                                    '--why', 'the map was read again', expected=2)['error'])

    def test_a_clone_keeps_the_map_and_picks_again(self):
        self.plan('--all', '--agents', 2)
        self.check_map(self.three_niches())
        cli('niche-lock', '--run', self.run, '--niche', 'N1', '--user-words', 'lighthouses please')
        clone = Path(cli('clone', '--from-run', self.run, '--workspace', self.home/'runs')['run'])
        st = json.loads((clone/'state.json').read_text(encoding='utf-8'))
        self.assertEqual((st['selected_niche'], st.get('selected_niche_id'), st['niche_discovery']),
                         (None, None, 'niche-map-v1'))
        self.assertTrue((clone/'20-analysis/niche-map.json').is_file())
        self.assertTrue((clone/'20-analysis/agents/plan-r1.json').is_file())
        self.assertFalse((clone/'20-analysis/niche-lock.json').exists())


class NichePathTests(unittest.TestCase):
    """Real niche discoveries replayed (2026-11-24): two mixed collections of the 38-reference run's real analyses, each
    mapped by a fresh agent from niche-evidence and the cards alone (tests/fixtures/niche-discovery). The structure
    each one found stands whatever the split of the analysis work, and the pick carries through lock and length."""
    FIX = ROOT/'tests'/'fixtures'/'niche-discovery'

    def build(self, name):
        fx = self.FIX/name
        if not (fx/'niche-map.json').is_file():
            self.skipTest(f'no recorded discovery {name}')
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        home = Path(tmp.name); (home/'refs').mkdir()
        run = Path(cli('init', '--references', home/'refs', '--workspace', home/'runs', '--slug', 'replay')['run'])
        refs = json.loads((fx/'references.json').read_text(encoding='utf-8'))
        save(run/'00-inventory/references.json', {'items': [
            {'id': r['id'], 'relative_path': r['relative_path'], 'kind': 'video', 'duration_s': r['duration_s'],
             'has_audio': r['has_audio'], 'fingerprint': r['id'] + '-replay'} for r in refs]})
        for r in refs:
            v, av = r['id'], dict(r['av'])
            save(run/'20-analysis/cards'/f'{v}.json', r['card'])
            save(run/'20-analysis/av'/f'{v}.json', {'sheets': [f'sheet-{k:03d}.jpg' for k in range(av['sheets_n'])],
                                                   'shots': [{} for _ in range(av['shots_n'])],
                                                   'inspect_candidates': [{} for _ in range(av['inspect_candidates_n'])],
                                                   'summary': av['summary']})
            save(run/'20-analysis/content'/f'{v}.json', {'reference_id': v, **r['content']})
            save(run/'20-analysis/content'/f'{v}-shots'/'index.json', {'reference_id': v, 'sheets': r['shot_sheets']})
            (run/'20-analysis'/f'{v}-notes.md').write_text('notes', encoding='utf-8')
        return run, fx, refs, json.loads((fx/'expected.json').read_text(encoding='utf-8'))

    def replay(self, name):
        run, fx, refs, exp = self.build(name)
        ids = sorted(r['id'] for r in refs)
        cli('niche-evidence', '--run', run)
        ev = (run/'20-analysis/niche-evidence.json').read_bytes()
        shutil.copyfile(fx/'niche-map.json', run/'20-analysis/niche-map.json')
        first = cli('niche-check', '--run', run)
        for n in (2, 3, 4):
            out = cli('analysis-plan', '--run', run, '--all', '--agents', n)
            self.assertEqual(len(out['batches']), n)
            self.assertEqual(sorted(r for b in out['batches'] for r in b['refs']), ids)
            cli('niche-evidence', '--run', run)
            self.assertEqual(ev, (run/'20-analysis/niche-evidence.json').read_bytes())   # the split changes nothing
            res = cli('niche-check', '--run', run)
            self.assertEqual((res['facts']['niches'], res['facts']['members'], res['facts']['outliers']),
                             (exp['niches'], exp['members'], exp['outliers']))
        self.assertEqual(first['facts']['members'], exp['members'])
        cli('niche-lock', '--run', run, '--niche', exp['lock_niche'], '--user-words', 'the replayed pick')
        lock = cli('length', '--run', run, '--video', 1, '--mode', 'standard', '--cohort-id', exp['cohort'],
                   '--refs', ','.join(exp['cohort_refs']), '--pace-wpm', 180, '--pace-why',
                   'the replay carries no transcripts, so the pace is given')
        self.assertEqual(lock['locked_target_s'], exp['standard_s'])
        return exp

    def test_collection_x(self):
        self.replay('collection-x')

    def test_collection_y(self):
        self.replay('collection-y')

    def test_different_collections_give_different_niche_structures(self):
        maps = {}
        for name in ('collection-x', 'collection-y'):
            fx = self.FIX/name
            if not (fx/'niche-map.json').is_file():
                self.skipTest(f'no recorded discovery {name}')
            maps[name] = json.loads((fx/'niche-map.json').read_text(encoding='utf-8'))
        names = {k: {n['name'] for n in m['niches']} for k, m in maps.items()}
        self.assertFalse(names['collection-x'] & names['collection-y'])
        self.assertNotEqual(len(maps['collection-x']['niches']), len(maps['collection-y']['niches']))

class StorytellingTests(unittest.TestCase):
    """The storytelling brief (2026-11-24): promise and delivery, waits that build or only delay, a problem two readers
    find, a key moment's dependency, harmless format slips, how the whole video unfolds, and the same logic across
    niches. The code gathers facts and enforces the process; whether a wait builds or delays is the reader's account,
    and what to do about it is the director's call."""

    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location('static_core_storytelling', TOOL)
        cls.core = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.core)

    order = [f'L{i:03}' for i in range(1, 41)]

    def test_harmless_format_slips_are_put_right_without_touching_the_judgement(self):
        # Case J: two ranges joined in one string; one treatment finding naming two labels.
        c = self.core
        raw = {'findings': [{'id': 'F1', 'severity': 'major', 'lines': 'L001-L004, L010', 'problem': 'a long wait'},
                            {'id': 'F2', 'severity': 'minor', 'lines': ['L003; L099'], 'problem': 'not a line'}],
               'developments': [{'lines': 'L005-L006, L011-L012', 'what_happened': 'x y z'}],
               'promise': {'waiting': [{'lines': 'L001-L002 and L004', 'felt': 'delay', 'why': 'a b c'}]}}
        notes = c.normalize_reader_format('script', raw, self.order, {})
        self.assertEqual(raw['findings'][0]['lines'], ['L001-L004', 'L010'])
        self.assertEqual(raw['findings'][1]['lines'], ['L003; L099'])             # a part that is no line stays as written
        self.assertEqual(raw['developments'][0]['lines'], ['L005-L006', 'L011-L012'])
        self.assertEqual(raw['promise']['waiting'][0]['lines'], ['L001-L002', 'L004'])
        self.assertEqual(raw['findings'][0]['problem'], 'a long wait')
        self.assertEqual({n['where'] for n in notes},
                         {'findings.F1.lines', 'developments.1.lines', 'promise.waiting.1.lines'})
        # a line id with the reader's own comment after it (the round-3 read of 2026-11-25): the id is the answer
        said = {'promise': {'promised': 'to read the letters', 'waiting': [],
                            'first_delivered': "L019 (the letters' own words begin; the teasers come earlier)"}}
        note = c.normalize_reader_format('script', said, self.order, {})
        self.assertEqual(said['promise']['first_delivered'], 'L019')
        self.assertEqual(said['promise']['first_delivered_as_written'],
                         "L019 (the letters' own words begin; the teasers come earlier)")
        self.assertEqual(note[0]['where'], 'promise.first_delivered')
        self.assertEqual(c.promise_problems(said['promise'], self.order), [])
        vague = {'promise': {'promised': 'x', 'waiting': [], 'first_delivered': 'around the middle, maybe L019'}}
        self.assertEqual(c.normalize_reader_format('script', vague, self.order, {}), [])   # not a slip: refused
        self.assertTrue(c.promise_problems(vague['promise'], self.order))
        tr = {'findings': [{'id': 'F7', 'treatment': 'B, C', 'problem': 'omens could slip in'},
                           {'id': 'F8', 'treatment': 'B, Z', 'problem': 'an unknown label'}]}
        c.normalize_reader_format('treatment', tr, [], {'A': 'T1', 'B': 'T2', 'C': 'T3'})
        self.assertEqual([(f['id'], f['treatment']) for f in tr['findings']], [('F7', 'B'), ('F7C', 'C'), ('F8', 'B, Z')])
        self.assertEqual(tr['findings'][1]['problem'], 'omens could slip in')

    def test_a_derived_finding_quotes_the_words_it_rests_on(self):
        # The real case (round 2, 2026-11-24): labels clear, clear, landed; "I could not tell whether the family sent
        # the money" in what would be different. The derived finding must show that sentence, not only the clear part.
        c = self.core
        d = {'lines': 'L001-L010', 'what_happened': 'the brothers write home', 'why_it_matters': 'the human centre',
             'would_be_different': 'I could not tell whether the family sent the money', 'learned_when': 'at the moment',
             'why_from': 'the video', 'event': 'clear', 'significance': 'clear', 'reward': 'landed'}
        f = c.development_findings('script', [d], set())
        self.assertEqual(f[0]['severity'], 'minor')
        self.assertIn('I could not tell whether the family sent the money', f[0]['problem'])
        self.assertIn('the human centre', f[0]['problem'])

    def test_a_wait_that_builds_is_not_a_wait_that_delays(self):
        # Case A (delayed promise) against case B (a mystery that rewards the wait): the reader's own account decides.
        c = self.core
        promise = {'promised': 'to read the soldiers letters', 'first_delivered': 'L020',
                   'waiting': [{'lines': 'L001-L008', 'felt': 'anticipation', 'why': 'each clue made me want the next'},
                               {'lines': 'L009-L019', 'felt': 'delay', 'why': 'background I did not need yet'}]}
        self.assertEqual(c.promise_problems(promise, self.order), [])
        found = c.waiting_findings(promise, set())
        self.assertEqual([(f['id'], f['severity'], f['lines']) for f in found], [('W1', 'minor', ['L009-L019'])])
        self.assertIn('background I did not need yet', found[0]['problem'])     # quoted, never rewritten
        built = dict(promise, waiting=[promise['waiting'][0]])
        self.assertEqual(c.waiting_findings(built, set()), [])                  # a rewarding build is not a finding
        never = dict(promise, first_delivered='never', waiting=[])
        self.assertEqual([f['severity'] for f in c.waiting_findings(never, set())], ['major'])
        bad = c.promise_problems({'promised': 'x', 'first_delivered': 'L099', 'waiting': [{'lines': 'L001', 'felt': 'meh'}]},
                                 self.order)
        self.assertTrue(any('promised' in x for x in bad) and any('first_delivered' in x for x in bad)
                        and any('felt' in x for x in bad) and any('why' in x for x in bad))

    def test_a_recurring_major_problem_needs_its_cause_not_new_words(self):
        # Case C, at the level of one answer: rewording does not answer a problem two readers found.
        c = self.core
        f = {'id': 'F1', 'severity': 'major', 'needs_recurrence': True, 'problem': 'the letters arrive late'}
        base = {'action': 'revised', 'lines': ['L001'], 'note': 'the opening was changed again'}
        self.assertIn('recurs', c.answer_problem('script', f, base))
        self.assertIsNone(c.answer_problem('script', f, dict(base, recurrence={'recurs_of': 'none'})))
        wording = dict(base, recurrence={'recurs_of': 'r1:F1', 'root_cause': 'the background still comes first here',
                                         'scope': 'wording'})
        self.assertIn('rewording', c.answer_problem('script', f, wording))
        disputed = dict(wording, action='disputed', note='the reader wanted a different video, and says so')
        self.assertIsNone(c.answer_problem('script', f, disputed, 3))            # as rounds before 2026-11-26 were answered
        # since then a disputed recurring major is closed by a decision, not by the word alone (test_audit_impl)
        self.assertIn('decision.options', c.answer_problem('script', f, disputed))
        structure = dict(base, recurrence={'recurs_of': 'r1:F1', 'root_cause': 'the treatment puts background first',
                                           'scope': 'structure'})
        self.assertIsNone(c.answer_problem('script', f, structure))
        self.assertIsNone(c.answer_problem('script', f, base, 2))                # rounds recorded before keep their rules
        # the facts behind the director's call: the same problem shares far more words than an unrelated one
        prior = [({'_round': 1, 'subject_snapshot': {'L001': 'the clerk is born at cockcrow', 'L002': 'the clerk works'},
                   'findings': [{'id': 'F1', 'severity': 'major', 'lines': ['L001-L002'],
                                 'problem': 'the letters arrive late after the clerk biography',
                                 'likely_cause': 'waiting too long for the payoff'},
                                {'id': 'F2', 'severity': 'major', 'lines': ['L002'],
                                 'problem': 'the ending names two rivers nobody remembers',
                                 'likely_cause': 'a name nobody introduced'}]}, {})]
        new = [{'id': 'F1', 'severity': 'major', 'lines': ['L001'], 'problem': 'the letters still arrive late, after '
                'the clerk biography', 'likely_cause': 'waiting too long for the payoff'}]
        cands = c.recurrence_candidates(prior, new, {'L001': 'the clerk is born at cockcrow'}, ['L001'])
        self.assertEqual(cands['F1'][0]['id'], 'F1')
        self.assertGreater(cands['F1'][0]['shared_words'], cands['F1'][1]['shared_words'])

    def test_a_key_moment_cannot_lean_on_a_forgotten_name_by_calling_it_a_mystery(self):
        # Case D (a dependency introduced long before) and case E (necessary complexity kept when it is explained).
        c = self.core
        sig = ['L030: "Chen" returns after about 14.3 min, heard only once or twice before. Does the viewer still know '
               'who or what it is?']
        beats = [{'id': 'B01', 'line_start': 1, 'line_end': 25},
                 {'id': 'B02', 'line_start': 26, 'line_end': 40, 'key_moment': 'the click',
                  'depends_on': [{'what': 'where the king fled', 'from': 'B01'}]}]
        mystery = '- L030: intentional_mystery: the return of the name is the reveal itself\n'
        self.assertTrue(c.key_moment_dependency_issues(sig, mystery, beats, self.order))
        complexity = '- L030: necessary_complexity: the line itself says again where the city is and why it matters\n'
        self.assertEqual(c.key_moment_dependency_issues(sig, complexity, beats, self.order), [])
        beats[1]['depends_on'].append({'what': 'who the stranger is', 'withheld': 'the answer is the turn',
                                       'revealed_in': 'L030'})
        self.assertEqual(c.key_moment_dependency_issues(sig, mystery, beats, self.order), [])   # held back on purpose
        outside = ['L010: "Chen" returns after about 4.0 min, heard only once or twice before.']
        self.assertEqual(c.key_moment_dependency_issues(outside, '- L010: intentional_mystery: kept for later\n',
                                                        beats, self.order), [])

    def test_how_a_treatment_unfolds_is_facts_not_a_verdict(self):
        # Cases A, B, F and G at the treatment stage: the minutes before the promise are reported, never judged.
        c = self.core
        late = {'movements': [{'what': 'background on the county and the clerk', 'minutes': 7},
                              {'what': 'the letters read in full', 'minutes': 5, 'promise': True},
                              {'what': 'the law and the revolt', 'minutes': 7}]}
        t = c.promise_timing(late)
        self.assertEqual((t['minutes_before'], t['share_before'], t['total_minutes']), (7.0, 0.37, 19.0))
        self.assertEqual(t['before'], ['background on the county and the clerk'])
        never = c.promise_timing({'movements': [{'what': 'a b c', 'minutes': 3}]})
        self.assertIsNone(never['minutes_before'])
        self.assertEqual(c.treatment_movements({'movements': ['not a movement', {'what': 'x', 'minutes': 'two'}]}),
                         [{'what': 'x', 'minutes': 0.0, 'promise': False}])

    def test_older_directions_see_the_storytelling_rules_as_advisories(self):
        c = self.core
        with tempfile.TemporaryDirectory() as td:
            rd = Path(td)
            vd = rd / '40-plans' / 'video-01'
            save(vd / 'direction-lock.json', {'locked_at': '2026-11-24T10:00:00+00:00', 'planning_rules': 2})
            issues = ['treatment_T1_needs_movements:how_the_whole_video_unfolds', 'decision_missing_length_fit',
                      'chosen_approach_missing_exploration']
            warnings = []
            c.older_plan_advisory(rd, 1, issues, warnings)
            self.assertEqual(issues, ['chosen_approach_missing_exploration'])   # rules it was approved under still hold
            self.assertEqual(len(warnings), 2)
            save(vd / 'direction-lock.json', {'locked_at': '2026-11-24T10:00:00+00:00', 'planning_rules': 3})
            issues = ['decision_missing_length_fit']
            c.older_plan_advisory(rd, 1, issues, [])
            self.assertEqual(issues, ['decision_missing_length_fit'])
            # an older direction revised in its treatment: the new rules reach what the revision touched
            save(vd / 'direction-lock.json', {'planning_rules': 2, 'planning_migration': {
                'to': 3, 'sections': ['treatment.movements', 'decision.reasons'], 'artifacts': ['script']}})
            save(vd / 'direction.json', {'decision': {'treatment': 'T1'}, 'subject': {}})
            issues = ['treatment_T1_needs_movements:x', 'treatment_T2_needs_movements:x', 'decision_missing_length_fit']
            c.older_plan_advisory(rd, 1, issues, [])
            self.assertEqual(issues, ['treatment_T1_needs_movements:x', 'decision_missing_length_fit'])

    def test_the_same_reasoning_across_niches(self):
        # Case K: nothing here knows history. A how-to whose result arrives step by step, a biology mechanism, a
        # what-if chain: the same facts, the same findings, in their own words.
        c = self.core
        tutorial = {'movements': [{'what': 'the first fix and the hinge that stops sticking', 'minutes': 2, 'promise': True},
                                  {'what': 'the second cause and its fix', 'minutes': 3, 'promise': True},
                                  {'what': 'the door that closes by itself', 'minutes': 2, 'promise': True}]}
        self.assertEqual(c.promise_timing(tutorial)['minutes_before'], 0.0)     # cumulative value: no climax asked for
        biology = {'promised': 'to see how a cell makes its energy', 'first_delivered': 'L012',
                   'waiting': [{'lines': 'L001-L011', 'felt': 'anticipation', 'why': 'each step of the pump was a reveal'}]}
        self.assertEqual(c.waiting_findings(biology, set()), [])
        whatif = {'promised': 'to learn what happens if the moon disappears', 'first_delivered': 'L015',
                  'waiting': [{'lines': 'L001-L014', 'felt': 'delay', 'why': 'a long lecture on orbits first'}]}
        self.assertEqual(len(c.waiting_findings(whatif, set())), 1)
        sig = ['L033: "mitochondria" returns after about 9.0 min, heard only once or twice before.']
        beats = [{'id': 'B05', 'line_start': 30, 'line_end': 40, 'key_moment': 'the energy click',
                  'depends_on': [{'what': 'what the membrane does', 'from': 'B02'}]}]
        self.assertTrue(c.key_moment_dependency_issues(sig, '- L033: intentional_mystery: kept\n', beats, self.order))

    def test_lines_are_matched_by_their_words_not_their_numbers(self):
        # 2026-11-25: a line added, removed or moved; a line reworded in place; identical lines, where the numbers decide
        c = self.core
        A = lambda xs: {f'L{i + 1:03}': t for i, t in enumerate(xs)}
        old = A(['the find', 'the legend', 'the first letter', 'the second letter', 'the turn'])
        al = c.align_script_lines(old, A(['the find', 'a new line', 'the legend', 'the first letter', 'the second letter',
                                          'the turn']))
        self.assertEqual((al['by'], al['changed'], al['removed'], al['map']['L005']), ('words', {'L002': 'added'}, [], 'L006'))
        al = c.align_script_lines(old, A(['the find', 'the first letter', 'the second letter', 'the turn']))
        self.assertEqual((al['changed'], al['removed'], al['map']['L003']), ({}, ['L002'], 'L002'))
        al = c.align_script_lines(old, A(['the find', 'the first letter', 'the second letter', 'the legend', 'the turn']))
        self.assertEqual((al['changed'], al['map']['L002']), ({'L004': 'moved'}, 'L004'))
        al = c.align_script_lines(old, A(['the find', 'the legend retold', 'the first letter', 'the second letter',
                                          'the turn']))
        self.assertEqual((al['by'], al['changed']), ('id', {'L002': 'reworded'}))
        al = c.align_script_lines(A(['a line'] * 6), A(['another'] * 3 + ['a line'] * 3))
        self.assertEqual((al['by'], sorted(al['changed'])), ('id', ['L001', 'L002', 'L003']))
        self.assertEqual(c.align_script_lines(old, A(['x'] + list(old.values())), by='id')['by'], 'id')

    def test_a_part_is_its_content_not_its_place(self):
        # 2026-11-25: a beat shifted by a line added before it is the same beat; a record made before is read as made
        c = self.core
        b = {'id': 'B06', 'line_start': 51, 'line_end': 60, 'experience': 'the cost lands', 'start_s': 10}
        shifted = dict(b, line_start=52, line_end=61, start_s=12)
        self.assertEqual(c.part_sha(b), c.part_sha(shifted))
        self.assertNotEqual(c.part_sha_v1(b), c.part_sha_v1(shifted))
        self.assertTrue(c.part_unchanged(c.part_sha_v1(b), b))
        self.assertFalse(c.part_unchanged(c.part_sha_v1(b), shifted))
        self.assertTrue(c.part_unchanged(c.part_sha(b), shifted))
        self.assertFalse(c.part_unchanged(c.part_sha(b), dict(shifted, experience='another beat')))
        lines = [{'id': f'L{i:03}', 'text': f'line {i}'} for i in range(1, 70)]
        self.assertEqual(c.beat_content_sha(b, lines), c.beat_content_sha(shifted, [{'id': 'L000', 'text': 'new'}] + lines))
        self.assertNotEqual(c.beat_content_sha(b, lines), c.beat_content_sha(shifted, lines))


class PacingTests(unittest.TestCase):
    """The narrators a narration follows (the user, 2026-11-25): weighed with reasons, several where several match, one
    alone only with its uncertainty, never an average or a score; their range and the forecast across it as facts; the
    same logic in every niche, and no niche word in the code."""

    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location('static_core_pacing', TOOL)
        cls.core = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.core)

    DOC = ['The clerk Xi kept the list for forty years in Anlu.', 'In 278 BC the Qin army took the city of Ying.',
           'Three days late meant a reprimand, ten days a shield.', 'Hei Fu asked his mother for six hundred coins.']
    STORY = ['You wake before dawn.', 'The rain has not stopped.', 'Your boots are wet again.', 'Nobody speaks.']
    WHY = 'its narrator, format, density and pauses match this film, as its measured profile shows'

    def narrator(self, rd, vid, sentences, wpm, pause_every=0, pause_s=0.0, repeat=12, form='a story',
                 narrator='a narrator'):
        """A reference narrator speaking these sentences at `wpm` while speaking, with a held silence of `pause_s` after
        every `pause_every` sentences and 0.3 s between the others. Returns its duration in seconds."""
        segs, raw, t = [], [], 0.0
        for i, sent in enumerate(sentences * repeat):
            words = sent.split()
            dur = len(words) * 60 / wpm
            segs.append({'start_s': round(t, 3), 'end_s': round(t + dur, 3), 'text': sent,
                         'words': [{'start_s': round(t + j * dur / len(words), 3),
                                    'end_s': round(t + (j + 1) * dur / len(words), 3), 'text': ' ' + w}
                                   for j, w in enumerate(words)]})
            raw.append(f'[{t:.2f}-{t + dur:.2f}] {sent}')
            t += dur + (pause_s if pause_every and (i + 1) % pause_every == 0 else 0.3)
        media = rd / '10-media' / vid
        media.mkdir(parents=True, exist_ok=True)
        save(media / 'transcript.json', {'language': 'en', 'segments': segs})
        (media / 'transcript.txt').write_text('\n'.join(raw), encoding='utf-8')
        save(rd / '20-analysis' / 'cards' / f'{vid}.json', {'reference_id': vid, 'story_form': form,
                                                            'narrator_character': narrator})
        return round(t, 1)

    def run_with(self, rd, narrators, members=None, lock=None):
        """A run holding these narrators (id -> (sentences, wpm, pause_every, pause_s)), its niche and its lock."""
        items = []
        for vid, (sents, wpm, every, pause) in narrators.items():
            items.append({'id': vid, 'kind': 'video', 'duration_s': self.narrator(rd, vid, sents, wpm, every, pause)})
        save(rd / '00-inventory' / 'references.json', {'items': items})
        save(rd / '20-analysis' / 'niche-lock.json', {'members': [{'ref': v} for v in (members or narrators)]})
        save(rd / '40-plans' / 'video-01' / 'length-lock.json', lock or {'target_length_s': 600, 'pace_wpm': 160})
        return rd

    @staticmethod
    def pacing(*refs, rng='this narration sits at the measured end, slower for the most personal passages',
               uncertainty=''):
        return {'pacing': {'references': [{'ref': r, 'relevant': rel, 'why': why} for r, rel, why in refs],
                           'range': rng, 'uncertainty': uncertainty}}

    def test_the_pace_is_weighed_from_the_narrators_who_match_never_one_by_default(self):
        c = self.core
        with tempfile.TemporaryDirectory() as td:
            rd = self.run_with(Path(td), {'V001': (self.DOC, 160, 0, 0), 'V002': (self.DOC, 195, 3, 3.0),
                                          'V003': (self.STORY, 205, 0, 0)})

            def issues(dec, lock=None):
                return c.pacing_decision_issues(rd, 1, dec, lock or {})
            self.assertTrue(issues({})[0].startswith('decision_missing_pacing'))
            # one convenient reference of three measured narrators, said as certain: the others go unweighed
            one = issues(self.pacing(('V001', True, self.WHY)))
            self.assertIn('decision_pacing_rests_on_one_reference_without_its_uncertainty:V001', one)
            self.assertIn('decision_pacing_weighs_one_reference_of_several:weigh_the_other_measured_narrators_too', one)
            # the others weighed (one relevant, one not, each with its reason) and the uncertainty said: nothing to add
            ok = self.pacing(('V001', True, self.WHY),
                             ('V003', False, 'second person and light words, read fast; its pace suits short familiar '
                                             'sentences, not this'),
                             uncertainty='only one narrator matches this narrator and density, so the voice decides more')
            self.assertEqual(issues(ok), [])
            self.assertEqual(issues(self.pacing(('V001', True, self.WHY), ('V002', True, self.WHY))), [])
            # every reason given, every reference analysed, the range said
            thin = self.pacing(('V001', True, self.WHY), ('V003', False, 'too fast'))
            self.assertTrue(any(x.startswith('decision_pacing_reference_needs_why:V003') for x in issues(thin)))
            self.assertIn('decision_pacing_reference_not_analysed:V009',
                          issues(self.pacing(('V001', True, self.WHY), ('V009', True, self.WHY))))
            self.assertTrue(any(x.startswith('decision_pacing_missing_range') for x in
                                issues(self.pacing(('V001', True, self.WHY), ('V002', True, self.WHY), rng=''))))
            # the references the locked pace came from are weighed too
            lock = {'reference_ids': ['V003'], 'pace_wpm_source': 'computed_from_refs'}
            self.assertIn('decision_pacing_does_not_weigh_the_locked_pace_references:V003',
                          issues(self.pacing(('V001', True, self.WHY), ('V002', True, self.WHY)), lock))
            self.assertEqual(issues(ok, lock), [])

    def test_a_single_comparable_narrator_may_stand_alone_with_its_uncertainty(self):
        c = self.core
        with tempfile.TemporaryDirectory() as td:
            rd = self.run_with(Path(td), {'V001': (self.DOC, 160, 0, 0), 'V002': (self.STORY, 205, 0, 0)},
                               members=['V001'])          # the niche has one measured narrator: no second is invented
            dec = self.pacing(('V001', True, self.WHY))
            self.assertEqual(c.pacing_decision_issues(rd, 1, dec, {}),
                             ['decision_pacing_rests_on_one_reference_without_its_uncertainty:V001'])
            dec['pacing']['uncertainty'] = 'the only narrator of this kind: how far a new voice strays from it is unknown'
            self.assertEqual(c.pacing_decision_issues(rd, 1, dec, {}), [])

    def test_the_range_and_its_sensitivity_are_facts_never_an_average(self):
        c = self.core
        with tempfile.TemporaryDirectory() as td:
            rd = self.run_with(Path(td), {'V001': (self.DOC, 160, 0, 0), 'V002': (self.DOC, 195, 3, 3.0),
                                          'V003': (self.STORY, 205, 0, 0)})
            save(rd / '40-plans' / 'video-01' / 'direction.json',
                 {'decision': self.pacing(('V001', True, self.WHY), ('V002', True, self.WHY),
                                          ('V003', False, 'second person and light words, read fast for a companion'))})
            lines = [{'id': f'L{i:03}', 'text': self.DOC[i % 4]} for i in range(1, 101)]
            words = sum(c.count_words(l['text']) for l in lines)
            f = c.pacing_facts(rd, 1, lines, words, 50.0, 600, 15, 160)
            prof = {p['ref']: p for p in f['references']}
            self.assertTrue(abs(prof['V001']['active_wpm'] - 160) <= 3 and abs(prof['V002']['active_wpm'] - 195) <= 3,
                            prof)
            # a narrator who speaks fast between held silences is slow overall: both are kept, neither replaces the other
            self.assertLess(prof['V002']['overall_wpm'], prof['V002']['active_wpm'] - 20)
            self.assertFalse(prof['V003']['relevant'])
            self.assertEqual(f['range']['relevant'], ['V001', 'V002'])
            lo, hi = f['range']['active_wpm']
            self.assertTrue(abs(lo - 160) <= 3 and abs(hi - 195) <= 3, f['range'])
            # the forecast across the range, one point per relevant narrator and the planning pace: slower reads longer
            pts = [s['wpm'] for s in f['sensitivity']]
            self.assertEqual(pts, sorted(pts))
            self.assertEqual([s['forecast_s'] for s in f['sensitivity']],
                             sorted((s['forecast_s'] for s in f['sensitivity']), reverse=True))
            self.assertEqual(f['planning_wpm'], 160)                     # passed through as locked, never recomputed
            self.assertNotIn('mean', json.dumps(f))
            fit = f['voice_pace_that_fits_the_lock_wpm']
            for pace, edge in ((fit[0], 615), (fit[1], 585)):            # the fitting band lands on the window's edges
                self.assertAlmostEqual(words * 60 / pace + 50.0, edge, delta=1.0)
            self.assertEqual(f['script_density']['sentence_words_median'], 10.5)

    def test_the_same_pacing_logic_in_every_niche(self):
        # Nothing here knows a niche: a cooking how-to, a science explainer and a quiet story are measured the same way,
        # and the same rules decide what has to be weighed.
        c = self.core
        cooking = c.text_density('Add two cups of flour and 3 eggs. Whisk for five minutes. Bake at 180 degrees.')
        science = c.text_density('Peter Mitchell proposed chemiosmosis. The Krebs cycle feeds the ATP synthase in '
                                 'mitochondria, as Hans Krebs showed.')
        story = c.text_density('She waited by the window. The letter never came. Nobody said a word.')
        self.assertGreater(cooking['numbers_per_100_words'], science['numbers_per_100_words'])
        self.assertGreater(science['names_per_100_words'], story['names_per_100_words'])
        self.assertEqual((story['numbers_per_100_words'], story['names_per_100_words']), (0.0, 0.0))
        self.assertIsNone(c.text_density('Der Brief kam nie an. Sie wartete am Fenster.', 'de')['names_per_100_words'])
        with tempfile.TemporaryDirectory() as td:
            rd = self.run_with(Path(td), {'V001': (['Add two cups of flour.', 'Whisk it now.'], 210, 0, 0),
                                          'V002': (['Stir slowly.', 'Taste and season it.'], 180, 0, 0)})
            # two measured narrators in a cooking niche: weighing one alone is refused here as anywhere else
            self.assertIn('decision_pacing_weighs_one_reference_of_several:weigh_the_other_measured_narrators_too',
                          c.pacing_decision_issues(rd, 1, self.pacing(('V001', True, self.WHY),
                                                                      uncertainty='a quick kitchen voice only'), {}))

    def test_a_run_without_an_inventory_still_gets_its_facts(self):
        # the pacing facts and checks never stop a command: without the reference inventory (a check run on a bare
        # folder) nothing counts as analysed, and the command that asked goes on
        c = self.core
        with tempfile.TemporaryDirectory() as td:
            rd = Path(td)
            save(rd / '40-plans' / 'video-01' / 'direction.json',
                 {'decision': self.pacing(('V001', True, self.WHY), ('V002', True, self.WHY))})
            f = c.pacing_facts(rd, 1, [{'id': 'L001', 'text': self.DOC[0]}], 11, 0.4, 600, 15, 160)
            self.assertEqual(f['references'], [])
            self.assertNotIn('range', f)
            issues = c.pacing_decision_issues(rd, 1, self.pacing(('V001', True, self.WHY), ('V002', True, self.WHY)), {})
            self.assertTrue(any(x.startswith('decision_pacing_reference_not_analysed:V001') for x in issues), issues)

    def test_what_the_comparison_leaves_out_is_shown_never_required(self):
        # The niche's measured narrators the decision never names are listed as measured, with the forecast at their
        # pace; a relevant one without a measurement is named, since the range cannot include it. Neither is an issue,
        # and nothing outside the niche or without a transcript is listed (the user, 2026-11-25: advisory, evidence,
        # no count and no score).
        c = self.core
        with tempfile.TemporaryDirectory() as td:
            rd = self.run_with(Path(td), {'V001': (self.DOC, 160, 0, 0), 'V002': (self.DOC, 195, 3, 3.0),
                                          'V003': (self.STORY, 205, 0, 0), 'V004': (self.DOC, 170, 0, 0)},
                               members=['V001', 'V002', 'V003', 'V005'])    # V004 is outside the niche
            inv = json.loads((rd / '00-inventory' / 'references.json').read_text(encoding='utf-8'))
            inv['items'].append({'id': 'V005', 'kind': 'video', 'duration_s': 600})   # in the niche, never transcribed
            save(rd / '00-inventory' / 'references.json', inv)
            dec = self.pacing(('V001', True, self.WHY), ('V005', True, self.WHY))
            left = c.pacing_left_out(rd, dec)
            self.assertEqual([x['ref'] for x in left['not_weighed']], ['V002', 'V003'])
            self.assertTrue(all(x.get('active_wpm') and x.get('language') == 'en' for x in left['not_weighed']), left)
            self.assertEqual(left['relevant_unmeasured'], ['V005'])
            lines = [{'id': f'L{i:03}', 'text': self.DOC[i % 4]} for i in range(1, 41)]
            words = sum(c.count_words(l['text']) for l in lines)
            save(rd / '40-plans' / 'video-01' / 'direction.json', {'decision': dec})
            f = c.pacing_facts(rd, 1, lines, words, 20.0, 600, 15, 160)
            self.assertEqual([x['ref'] for x in f['not_weighed']], ['V002', 'V003'])
            slow, fast = (next(x for x in f['not_weighed'] if x['ref'] == v)['forecast_at_its_pace']['forecast_s']
                          for v in ('V002', 'V003'))
            self.assertGreater(slow, fast)                                  # the forecast at each one's own pace
            self.assertEqual(f['relevant_unmeasured'], ['V005'])
            self.assertEqual(f['range']['relevant'], ['V001'])             # an unmeasured narrator is not in the range
            self.assertFalse([x for x in c.pacing_decision_issues(rd, 1, dec, {}) if 'V002' in x or 'V003' in x])
            # the direction shows the same, as warnings beside the decision
            df = c.direction_facts(rd, 1)
            self.assertEqual([x['ref'] for x in df['pacing_left_out']['not_weighed']], ['V002', 'V003'])
            w = [x for x in df['warnings'] if x.startswith('pacing: measured narrators')]
            self.assertTrue(w and 'V002 (a story; ' in w[0] and 'no count is asked for' in w[0], df['warnings'])
            self.assertTrue(any(x.startswith('pacing: named relevant but with no measured narration') and 'V005' in x
                                for x in df['warnings']), df['warnings'])
            # every measured narrator of the niche weighed: nothing left out, nothing said
            full = self.pacing(('V001', True, self.WHY), ('V002', True, self.WHY),
                               ('V003', False, 'second person and light words, read fast for a companion'))
            self.assertEqual(c.pacing_left_out(rd, full), {'not_weighed': [], 'relevant_unmeasured': []})
            save(rd / '40-plans' / 'video-01' / 'direction.json', {'decision': full})
            self.assertFalse([x for x in c.direction_facts(rd, 1)['warnings'] if x.startswith('pacing:')])
            # a direction without a pacing decision gets its issue, not a list of every narrator
            save(rd / '40-plans' / 'video-01' / 'direction.json', {'decision': {'treatment': 'T1'}})
            self.assertFalse([x for x in c.direction_facts(rd, 1)['warnings'] if x.startswith('pacing:')])

    def test_a_representative_calibration_is_one_narrator_on_several_moments(self):
        # The first recording of a new narrator shows its whole performance (the user, 2026-11-25): the voice lock as
        # the one set-up, passages of the script that differ, each question comparing two of them; the listening guide
        # then says which moment each take is, since nothing about the set-up is hidden.
        c = self.core
        lines = [{'id': f'L{i:03d}', 'text': t} for i, t in enumerate([
            'In 278 BC the Qin army took the city of Ying, and the clerk Xi wrote it down.',
            'Three days late meant a reprimand; ten days, a shield.',
            '[warmly] Mother, send the summer clothes, and six hundred coins if you can.',
            'Tell Jing I am well.'], 1)]
        vf = {'voice_id': 'VOICE1', 'model_id': 'eleven_v4', 'settings': {'stability': 0.5, 'similarity_boost': 0.8},
              'lock': {'voice_id': 'VOICE1'}}
        plan = {'id': 'calib-01', 'budget': {'id': 'calib-2026-11', 'max_credits': 400},
                'passages': [{'id': 'P1', 'moment': 'explanation', 'lines': 'L001-L002',
                              'intended_delivery': 'dry and level, the entries read as entries'},
                             {'id': 'P2', 'moment': 'letter', 'lines': 'L003-L004',
                              'intended_delivery': 'warmer, a son writing home'}],
                'variants': [{'id': 'A', 'context': 'neighbours'}],
                'runs': [['P1', 'A'], ['P2', 'A']],
                'questions': [{'id': 'Q1', 'asks': 'does the narrator keep the entries dry and warm on the letter',
                               'compare': [['P1', 'A'], ['P2', 'A']]}]}
        issues, passages, variants, runs, questions, joins = c.trial_plan_facts(plan, vf, lines, {'terms': []})
        self.assertEqual(issues, [])
        self.assertEqual(questions[0]['varies'], ['passage'])
        with tempfile.TemporaryDirectory() as td:
            out = Path(td)
            report = {'runs': {}}
            for pk in ('P1', 'P2'):
                f = out / f'{pk}.mp3'
                f.write_bytes(b'ID3')
                report['runs'][f'{pk}|A'] = {'file': str(f), 'measured': True, 'active_wpm': 170}
            res = c.trial_listening_set(out, plan, questions, report, passages, variants)
            guide = (out / 'listening' / 'listening-guide.md').read_text(encoding='utf-8')
            self.assertIn('## Q1: one narrator, explanation / letter', guide)
            self.assertIn('meant to feel: warmer, a son writing home', guide)
            self.assertIn('Mother, send the summer clothes', guide)
            self.assertNotIn('[warmly]', guide)
            self.assertEqual(res['questions_ready'], ['Q1'])


class ListeningRelayInTheCoreTests(unittest.TestCase):
    """The owner, 2026-12-10: the director re-reads the owner's words and what earlier reads said before answering; a
    finding another read also made is not disputed; nothing is recorded before the listening relay heard it clean."""

    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location('static_studio_core_relay', TOOL)
        cls.c = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.c)

    def test_a_finding_another_read_also_made_is_revised_or_put_to_the_owner(self):
        c = self.c
        major = {'id': 'F1', 'severity': 'major', 'lines': ['L040-L048']}
        seen = [{'read': 'script r2', 'id': 'S3', 'severity': 'major', 'said': 'hard to follow by ear'}]
        dispute = {'action': 'disputed', 'lines': [], 'note': 'the reader retold the stretch correctly, so it follows'}
        self.assertIn('another read already found trouble', c.answer_problem('final', major, {**dispute, 'earlier': seen}))
        self.assertIsNone(c.answer_problem('final', major, dispute))      # a reader alone may still be wrong
        self.assertIsNone(c.answer_problem('final', major, {**dispute, 'earlier': seen}, rules=6))   # older rounds
        kept = {'action': 'kept', 'kept_because': 'owner_decision', 'note': 'the owner: "leave the 1203 chain as it is"'}
        self.assertIsNone(c.answer_problem('script', major, kept))         # the owner may keep even a major one
        self.assertIn('never simply kept', c.answer_problem('script', major, {**kept, 'kept_because': 'marginal'}))
        self.assertIn('never simply kept', c.answer_problem('script', major, kept, rules=6))
        self.assertEqual(c.ANSWER_RULES, 7)

    def test_the_owners_words_head_every_answers_file(self):
        c = self.c
        with tempfile.TemporaryDirectory() as td:
            self.assertEqual(c.owner_words_first(td), {})
            (Path(td) / 'owner-words.md').write_text('# The owner\n- "make it easy to follow"\n', encoding='utf-8')
            got = c.owner_words_first(td)['read_first']
            self.assertIn('make it easy to follow', got['owner_words'])
            self.assertTrue(got['owner_words_file'].endswith('owner-words.md'))

    def test_nothing_is_recorded_before_the_relay_heard_the_script_clean(self):
        c = self.c
        with tempfile.TemporaryDirectory() as td:
            rd = Path(td)
            vd = rd / '40-plans' / 'video-01'
            save(vd / 'script.json', {'pace_wpm': 150, 'lines': [{'id': 'L001', 'text': 'The ground never thaws.'}]})
            save(vd / 'beat-map.json', {'beats': [{'id': 'B01', 'line_start': 'L001', 'line_end': 'L001'}]})
            save(vd / 'direction-lock.json', {'locked_at': '2026-12-09T21:04:48+00:00'})
            old = c.relay_gate(rd, 1)                                       # an older direction with no relay: advice
            self.assertEqual((old['refuses'], old['state']['strict']), (False, False))
            self.assertIn('advice only', old['state']['advisory'])
            save(vd / 'direction-lock.json', {'locked_at': '2026-12-10T08:00:00+00:00'})
            self.assertTrue(c.relay_gate(rd, 1)['refuses'])                 # locked since: it holds the recording back
            save(vd / 'direction-lock.json', {'locked_at': '2026-12-09T21:04:48+00:00'})
            save(rd / 'workbench/paper-cut/video-01/relay-1/key.json', {'kind': 'relay', 'made_at': '2026-12-10T09:00:00',
                                                                         'stop_sha': {}})
            gate = c.relay_gate(rd, 1)                                      # once a relay was run, it holds too
            self.assertEqual((gate['refuses'], gate['state']['latest']), (True, 'relay-1'))
            self.assertTrue(any('changed since relay relay-1' in w for w in gate['state']['why']))

    def test_the_narrators_own_i_is_no_name_to_hold(self):
        c = self.c
        got = c.script_names([{'id': 'L001', 'text': "And now the part I left out, as I'll tell you, about Aleaume."}])
        self.assertEqual(got, [('L001', ['Aleaume'])])


if __name__=='__main__':
    unittest.main()
