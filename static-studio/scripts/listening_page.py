"""A listening page for recorded narration trials: one file to open, every take a player, nothing on it that says which
take is which.

    python listening_page.py --trial TRIAL_DIR [--trial TRIAL_DIR ...] --out PAGE.html [--title "..."]

TRIAL_DIR is a folder `narration-trial` wrote (RUN/60-voice/video-NN/trials/<id>): its `report.json`, its `plan.json`
and its blind `listening/` folder (`<question>-<letter>.mp3`). The page carries the audio inside itself, so it can be
moved, sent or opened anywhere; it reads nothing from the network and writes nothing but PAGE.html. The answer key is
never read, and like the trial's own guide the page does not say what was varied in a question (the experimenter's
question stays in the answer key) or which pairs are one request sent twice. A file `listening/<question>-<some-name>.mp3` (a name longer than one letter) is shown under its question as
an extra with its name in words, and `listening/<question>-<some-name>.txt` beside it as its one-line note.

What the listener picks is collected at the foot of the page as plain lines to copy; those lines are then put on the
narrator's record, whole, with `static_core.py voice-cues --run RUN --video NN --answers`. Standard library only."""
from __future__ import annotations

import argparse
import base64
import html
import json
import re
import sys
from pathlib import Path

TAG = re.compile(r'\[[^\]\n]{1,60}\]')


def plain_words(text):
    """The words of a take as a listener may read them without learning how it was directed: cues taken out, and the
    marks that are themselves a way of pausing (an ellipsis, a dash) set back to plain ones."""
    t = TAG.sub('', str(text or ''))
    t = t.replace('...', '.').replace('…', '.')
    t = re.sub(r'\s+[—–-]\s+', ', ', t)
    t = re.sub(r'\s+', ' ', t).strip()
    return re.sub(r'\s+([.,;:!?])', r'\1', t)


def _letters(text):
    return re.sub(r'[^a-z0-9]+', '', plain_words(text).lower())


def _run_of(runs, compare):
    passage, _, variant = str(compare).partition('-')
    r = runs.get(f'{passage}|{variant}')
    return r if isinstance(r, dict) else {}


def trial_questions(tdir):
    """The questions of one recorded trial that have takes to listen to, each with what the page shows."""
    tdir = Path(tdir)
    try:
        report = json.loads((tdir / 'report.json').read_text(encoding='utf-8'))
    except (OSError, ValueError) as exc:
        raise ValueError(f'{tdir}: its report.json cannot be read ({type(exc).__name__}); is this a recorded trial?')
    try:
        plan = json.loads((tdir / 'plan.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        plan = {}
    listen_for = {str(q.get('id')): q.get('listen_for') for q in plan.get('questions') or [] if isinstance(q, dict)}
    # the words as the script writes them (what was sent may carry a respelling made for the voice's pronunciation)
    written = {str(p.get('id')): p['text'] for p in plan.get('passages') or []
               if isinstance(p, dict) and isinstance(p.get('text'), str) and p['text'].strip()}
    runs = report.get('runs') if isinstance(report.get('runs'), dict) else {}
    out = []
    for q in report.get('questions') or []:
        if not isinstance(q, dict):
            continue
        qid = str(q.get('id'))
        files = sorted((tdir / 'listening').glob(f'{qid}-*.mp3'))
        blind = [f for f in files if re.fullmatch(r'[A-Z]', f.stem[len(qid) + 1:])]
        if not blind:
            continue
        took = [_run_of(runs, c) for c in q.get('compares') or []]
        texts = [written.get(str(c).partition('-')[0]) or str((r.get('sent') or {}).get('text') or '')
                 for c, r in zip(q.get('compares') or [], took)]
        texts = [t for t in texts if t.strip()]
        moments = list(dict.fromkeys(str(r.get('moment')) for r in took if r.get('moment')))
        meant = list(dict.fromkeys(str(r.get('intended_delivery')) for r in took if r.get('intended_delivery')))
        extras = []
        for f in files:
            if f in blind:
                continue
            note = f.with_suffix('.txt')
            extras.append({'name': f.stem[len(qid) + 1:].replace('-', ' ').replace('_', ' '), 'file': f,
                           'note': note.read_text(encoding='utf-8').strip() if note.is_file() else None})
        out.append({'id': qid, 'listen_for': listen_for.get(qid),
                    # the words are shown only where every take says the same ones: otherwise they would tell them apart
                    'words': plain_words(texts[0]) if texts and len({_letters(t) for t in texts}) == 1 else None,
                    'moment': ' / '.join(moments) or None, 'meant': ' / '.join(meant) or None,
                    'takes': [{'letter': f.stem[len(qid) + 1:], 'file': f} for f in blind], 'extras': extras})
    return {'trial': str(report.get('trial') or tdir.name), 'questions': out}


CSS = """
:root{color-scheme:light dark;--bg:#f6f4ef;--card:#fff;--ink:#1e1e22;--soft:#5d5d66;--line:#dcd8cf;--mark:#6f8f7a}
@media (prefers-color-scheme:dark){:root{--bg:#17181b;--card:#202226;--ink:#ecebe7;--soft:#a3a3ad;--line:#34363c;--mark:#8fb39c}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.5 system-ui,Segoe UI,Roboto,sans-serif}
main{max-width:860px;margin:0 auto;padding:28px 20px 80px}h1{font-size:26px;margin:0 0 6px}h2{font-size:20px;margin:40px 0 4px}
h3{font-size:17px;margin:0 0 6px}p{margin:6px 0}.how{color:var(--soft)}
.q{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:16px 18px;margin:14px 0}
.for{font-weight:600}.meant{color:var(--soft)}blockquote{margin:10px 0;padding:8px 14px;border-left:3px solid var(--mark);background:transparent}
.takes{display:grid;grid-template-columns:repeat(auto-fit,minmax(250px,1fr));gap:10px;margin:12px 0}
figure{margin:0;border:1px solid var(--line);border-radius:8px;padding:8px 10px}figcaption{font-weight:700;margin-bottom:4px}
figure.extra figcaption{font-weight:600}figure small{display:block;color:var(--soft);margin-top:4px}audio{width:100%;height:36px}
.answer{display:flex;flex-wrap:wrap;gap:10px 16px;align-items:center;margin-top:8px}.answer input[type=text]{flex:1 1 260px;padding:7px 9px;
border:1px solid var(--line);border-radius:6px;background:transparent;color:inherit;font:inherit}
footer{margin-top:36px}button{font:inherit;padding:9px 16px;border-radius:8px;border:1px solid var(--mark);background:var(--mark);color:#fff;cursor:pointer}
textarea{width:100%;min-height:150px;margin-top:10px;padding:10px;border:1px solid var(--line);border-radius:8px;background:var(--card);color:inherit;font:14px/1.45 ui-monospace,Consolas,monospace}
"""

JS = """
document.getElementById('collect').addEventListener('click', function () {
  var lines = [];
  document.querySelectorAll('.q').forEach(function (q) {
    var pick = q.querySelector('input[type=radio]:checked');
    var why = q.querySelector('input[type=text]').value.trim();
    if (pick || why) lines.push(q.dataset.q + ': keep ' + (pick ? pick.value : '(no pick)') + (why ? '. Why: ' + why : ''));
  });
  var box = document.getElementById('answers');
  box.value = lines.length ? lines.join('\\n') : 'Nothing picked yet.';
  box.focus(); box.select();
  if (navigator.clipboard && lines.length) navigator.clipboard.writeText(box.value).catch(function () {});
});
"""


def _audio(path):
    return ('<audio controls preload="metadata" src="data:audio/mpeg;base64,'
            + base64.b64encode(Path(path).read_bytes()).decode('ascii') + '"></audio>')


def page_html(trials, title):
    e = html.escape
    parts = ['<!doctype html><html lang="en"><head><meta charset="utf-8">'
             '<meta name="viewport" content="width=device-width,initial-scale=1">'
             f'<title>{e(title)}</title><style>{CSS}</style></head><body><main>',
             f'<h1>{e(title)}</h1>',
             '<p class="how">Headphones or good speakers, at the volume you would watch a video. In each question play '
             'every take, then again in another order. In each question one thing differs between the takes, and in '
             'some the very same request was sent twice, to hear how much two takes differ by themselves; nothing on '
             'this page says which take is which, or which questions those are. Pick the one you would keep, or say they '
             'sound the same, and add a few words on why when you can. What matters most: does it sound like a person '
             'telling you this story?</p>']
    for t in trials:
        parts.append(f'<h2>{e(t["trial"].replace("-", " "))}</h2>')
        for q in t['questions']:
            key = f'{t["trial"]} {q["id"]}'
            parts.append(f'<section class="q" data-q="{e(key)}"><h3>{e(q["id"])}'
                         + (f' &middot; {e(q["moment"])}' if q.get('moment') else '') + '</h3>')
            if q.get('meant'):
                parts.append(f'<p class="meant">Meant to feel: {e(q["meant"])}</p>')
            if q.get('listen_for'):
                parts.append(f'<p class="for">Listen for: {e(str(q["listen_for"]))}</p>')
            if q.get('words'):
                parts.append(f'<blockquote>{e(q["words"])}</blockquote>')
            parts.append('<div class="takes">')
            for k in q['takes']:
                parts.append(f'<figure><figcaption>{e(k["letter"])}</figcaption>{_audio(k["file"])}</figure>')
            for x in q['extras']:
                parts.append(f'<figure class="extra"><figcaption>{e(x["name"])}</figcaption>{_audio(x["file"])}'
                             + (f'<small>{e(x["note"])}</small>' if x.get('note') else '') + '</figure>')
            parts.append('</div><div class="answer"><span>Keep:</span>')
            name = e(re.sub(r'[^A-Za-z0-9]+', '_', key))
            for v in [k['letter'] for k in q['takes']] + [x['name'] for x in q['extras']] + ['same', 'none of them']:
                parts.append(f'<label><input type="radio" name="{name}" value="{e(v)}"> {e(v)}</label>')
            parts.append('<input type="text" placeholder="why, in a few words"></div></section>')
    parts.append('<footer><button id="collect" type="button">Collect my answers</button>'
                 '<textarea id="answers" readonly placeholder="Your picks appear here as plain lines to copy."></textarea>'
                 '<p class="how">Copy those lines and give them to whoever runs the production: each is put on the '
                 'narrator\'s record, where it outranks every measured figure.</p></footer>'
                 f'</main><script>{JS}</script></body></html>')
    return '\n'.join(parts)


def build(trial_dirs, out, title=None):
    trials = [trial_questions(d) for d in trial_dirs]
    trials = [t for t in trials if t['questions']]
    if not trials:
        raise ValueError('no question of these trials has takes in a listening folder (was the trial recorded?)')
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    text = page_html(trials, title or 'Listening: ' + ', '.join(t['trial'].replace('-', ' ') for t in trials))
    out.write_text(text, encoding='utf-8', newline='\n')
    return {'ok': True, 'file': str(out.resolve()), 'bytes': out.stat().st_size,
            'trials': [{'trial': t['trial'], 'questions': len(t['questions']),
                        'takes': sum(len(q['takes']) for q in t['questions']),
                        'extras': sum(len(q['extras']) for q in t['questions'])} for t in trials],
            'reading': 'The page carries its audio and names no take. What the listener picks is recorded with '
                       'static_core.py voice-cues --run RUN --video NN --answers "<the lines it collects>".'}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('--trial', action='append', required=True, help='a recorded trial folder (repeat for several)')
    ap.add_argument('--out', required=True, help='the page to write (.html)')
    ap.add_argument('--title', default=None)
    args = ap.parse_args(argv)
    try:
        res = build(args.trial, args.out, args.title)
    except (ValueError, OSError) as exc:
        print(json.dumps({'ok': False, 'error': str(exc)[:500]}, ensure_ascii=False, indent=2))
        return 2
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    sys.exit(main())
