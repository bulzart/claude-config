#!/usr/bin/env python3
"""The director's kit: the parts a director's own working scripts are built from (manual 04, "The director's kit").

A film's plan files (the shot plan, each still's job, each still's framing, the drawings, the sound cues) are written
by the director. On a full film that is 80 stills, 80 drawings and 40 sounds, each placed on a spoken word, so it is
done with a few short scripts of the director's own, kept in RUN/workbench/ (never outside the run). This module gives
those scripts what is the same for every film: where a spoken phrase falls on the edit's clock, the drawn parts as
draw_tool elements, one job and one worker run per still, a still's framing, and the sound plan that bed-levels bakes.

Nothing here decides anything creative. It holds no palette, no position, no motion rule and no cue: each film brings
its own (a different look, another way of moving, another sound), and a film that needs none of this uses none of it.

    import sys; sys.path.insert(0, r"<STUDIO>/scripts")
    from director_kit import Kit, Overlay, Drawings, Stills, Clips, Framing, Sound
    from director_kit import Lines, hold, write_script, write_scene_plan, write_notes, fill_wording, Answers, ShotPlan

    python director_kit.py workbench --run RUN --video 1        (the builder templates, copied into RUN/workbench/)

    python director_kit.py word-time --run RUN --video 1 --line L051 --phrase "Lift the pipes" [--shot S036b]
    python director_kit.py still-jobs --run RUN --video 1
    python director_kit.py stills --run RUN --video 1 status | run S001 S004 | run --todo [N]   [--wait-commit-gb 15]
    python director_kit.py clip-jobs --run RUN --video 1
    python director_kit.py clips --run RUN --video 1 status | run S012 | run --todo [N] | cut | sheets [--per-s 6]   [--wait-commit-gb 18]
    python director_kit.py look-trials --run RUN --video 1 --items TRIALS.json
    python director_kit.py motion-pilot --run RUN --video 1 --name fire --image PIC.png --prompt "..." [--seconds 4]
    python director_kit.py animatic --run RUN --video 1 [--seconds 75] [--from 0] [--bed BED.wav]
    python director_kit.py picture-read --run RUN --video 1 [--file FILM.mp4]
    python director_kit.py shelf --run RUN --video 1 --items SHELF.json [--name shelf]      then:  ... shelf --run RUN --video 1 --collect
    python director_kit.py paper-cut --run RUN --video 1 [--stances STANCES.json] [--name draft]      then:  ... paper-cut ... --collect
    python director_kit.py paper-cut --run RUN --video 1 --relay --name relay-1 [--from-stop N]  then:  ... --name relay-1 --collect
    python director_kit.py paper-cut --run RUN --video 1 --relay-state
    python director_kit.py ledger --run RUN --video 1          then, the row finished:  ... ledger --run RUN --video 1 --add ROW.json
    python director_kit.py margins --run RUN --video 1
    python director_kit.py frames --run RUN --video 1 --file FILM.mp4 --out PREFIX S001:0.5 @12.3 ...
    python director_kit.py edges --run RUN --video 1 --file FILM.mp4
    python director_kit.py tone --out tone.wav --seconds 96        python director_kit.py loop --src a.mp3 --out a-loop.wav --times 6

First made for one film (2026-11-28) in a folder outside the system; installed here so the next film starts with it."""
import argparse
import ctypes
import hashlib
import json
import math
import ntpath
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
STUDIO = SCRIPTS.parent
# The picture engine of this PC (manual 04): the .cmd that runs ComfyUI's own Python inside the memory guard, and the
# ComfyUI portable folder. The environment names are the image worker's own.
IMAGE_PYTHON = os.environ.get("AWL_IMAGE_PYTHON") or r"C:\Users\Bulzart\Documents\AI\tools\flux3_python.cmd"
IMAGE_ROOT = os.environ.get("AWL_IMAGE_ROOT") or r"C:\Users\Bulzart\Documents\AI\ComfyUI_windows_portable"
# The video engine of this PC (manual 04, "A shot that moves"): the same ComfyUI, run inside the memory guard at the
# cap LTX 2.5 was measured under.
VIDEO_PYTHON = os.environ.get("AWL_VIDEO_PYTHON") or r"C:\Users\Bulzart\Documents\AI\tools\ltx_python.cmd"


def _film_size(run):
    """(width, height) of the run's film, as static_core.film_size reads it (1920x1080 for a run that names none)."""
    fmt = read_json(Path(run) / "state.json", {}).get("format") or {}
    try:
        w, h = int(fmt.get("width") or 0), int(fmt.get("height") or 0)
    except (TypeError, ValueError):
        w = h = 0
    return (w, h) if w > 0 and h > 0 else (1920, 1080)


def _stills_size(run):
    """The size the run's stills are made at: the film's size, each edge rounded up to the picture maker's 16 pixels."""
    w, h = _film_size(run)
    return -(-w // 16) * 16, -(-h // 16) * 16


class KitError(ValueError):
    """Something the plan files do not hold (a phrase that is not in its line, a shot that is not in the edit)."""


def read_json(path, default=None):
    p = Path(path)
    if not p.is_file():
        if default is not None:
            return default
        raise KitError(f"missing: {p}")
    return json.loads(p.read_text(encoding="utf-8"))


def write_json(path, doc):
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8", newline="")
    return p


def norm(word):
    """A word as it is compared: letters and digits only, lower case (any script)."""
    return re.sub(r"[\W_]", "", word.lower())


# ------------------------------------------------------------------------------------------------ the run's own files
class Kit:
    """One video of one run: its timed words, its shots on the edit's clock, its stills."""

    def __init__(self, run, video=1, canvas=None, fps=30):
        # absolute: the jobs written from it are opened by workers that run in another folder (a run named as
        # "runs/..." gave a take job whose stills the worker's gate could not match, and it was refused, 2026-11-30)
        self.run, self.video, self.fps = Path(run).absolute(), int(video), fps
        # the canvas is the film's own size (state.json "format"; `static_core.py film-size`): 1920x1080 or 2560x1440
        self.canvas = tuple(canvas) if canvas else _film_size(self.run)
        v = f"video-{self.video:02d}"
        self.plans, self.audio = self.run / "40-plans" / v, self.run / "50-audio" / v
        self.vis, self.edit = self.run / "60-visuals" / v, self.run / "70-edit" / v
        self.sfx = self.run / "50-audio" / "sfx" / v
        self._c = {}

    def _get(self, key, make):
        if key not in self._c:
            self._c[key] = make()
        return self._c[key]

    @property
    def edit_plan(self):
        """edit-plan.json (retime-shots): empty before the shots are timed to the real narration."""
        return self._get("ep", lambda: read_json(self.edit / "edit-plan.json", {}))

    @property
    def shots(self):
        return self._get("shots", lambda: {s["id"]: s for s in self.edit_plan.get("shots") or []})

    @property
    def plan(self):
        return self._get("plan", lambda: {s["id"]: s for s in read_json(self.vis / "shot-plan.json")["shots"]})

    @property
    def lines(self):
        return self._get("lines", lambda: {x["id"]: x for x in read_json(self.audio / "line-times.json")["lines"]})

    @property
    def text(self):
        """Each line's spoken words, its delivery tags left out."""
        return self._get("text", lambda: {x["id"]: re.sub(r"\[[^\]]*\]", "", x["text"]).split()
                                           for x in read_json(self.plans / "script.json")["lines"]})

    @property
    def holds(self):
        return self._get("holds", lambda: [(h["at_audio_s"], h["hold_s"]) for h in self.edit_plan.get("holds") or []])

    def pause(self, line):
        """A held silence's times on the edit's clock ({silence_from_s, silence_to_s, next_line_s})."""
        line = line if isinstance(line, str) else f"L{line:03d}"
        for p in self.edit_plan.get("pauses") or []:
            if p.get("after_line") == line:
                return p["times_in_edit"]
        raise KitError(f"no decided pause after {line}")

    def beats_of(self, a, b):
        """The beats a stretch of the edit lies in (what a sound's record names)."""
        return [x["id"] for x in self.edit_plan.get("beats") or [] if a < x["end_s"] - 0.05 and b > x["start_s"] + 0.05]

    def edit_t(self, a):
        """A time in the narration's own file, moved onto the edit's clock (every hold before it added)."""
        return a + sum(h for at, h in self.holds if at <= a + 1e-6)

    def word_time(self, line, phrase=None, end=False, rev=False, clock="edit"):
        """The second a phrase of a line starts (or ends) at; with no phrase, the line's first (or last) word.

        The timed words come from the narration's own transcript, which writes a spoken number as one word
        ("thirty-five" is "35"): in a line with a figure the timed words are fewer than the script's, so a phrase
        that comes after the figure is counted from the line's end (rev=True)."""
        line = line if isinstance(line, str) else f"L{line:03d}"
        if line not in self.lines or line not in self.text:
            raise KitError(f"{line}: not a recorded line of this video")
        words, wt = [norm(w) for w in self.text[line]], self.lines[line]["word_times"]
        if not wt or not any(wt):
            raise KitError(f"{line}: no timed words (narration-measure)")
        to = self.edit_t if clock == "edit" else (lambda t: t)
        if phrase is None:
            return to(self._word_s(wt, len(wt) - 1 if end else 0, end))
        ph = [norm(w) for w in phrase.split()]
        hits = [i for i in range(len(words) - len(ph) + 1) if words[i:i + len(ph)] == ph]
        if not hits:
            raise KitError(f"{line}: phrase not in the line: {phrase!r}")
        i = hits[-1] if rev else hits[0]
        j = i + len(ph) - 1 if end else i
        k = j - (len(words) - len(wt)) if rev else j
        k = max(0, min(len(wt) - 1, k))
        return to(self._word_s(wt, k, end))

    @staticmethod
    def _word_s(wt, k, end=False):
        """Word k's start (or end). A word the transcript did not match has no time of its own (its place holds
        None): it takes its share of the stretch between the timed words on either side of it, so a mark set on
        it still lands inside its phrase."""
        if wt[k]:
            return wt[k][1] if end else wt[k][0]
        i0 = next((i for i in range(k - 1, -1, -1) if wt[i]), None)
        i1 = next((i for i in range(k + 1, len(wt)) if wt[i]), None)
        if i0 is None:
            return wt[i1][0]
        if i1 is None:
            return wt[i0][1]
        a, b, n, j = wt[i0][1], wt[i1][0], i1 - i0 - 1, k - i0 - 1
        return a + (b - a) * ((j + 1) if end else j) / n

    # ---- stills
    def still_of(self, sid):
        """The still a shot shows: its own, or the earlier one it returns to (`reuses`)."""
        return self.plan[sid].get("reuses") or sid

    def root_of(self, still):
        """The first still of a family: a still made from another by reference belongs to that one's frame, and so
        does a still made from that one in turn (a tip, the tip with a potato on it, the tip grown into a shoot)."""
        seen = set()
        while still not in seen:
            seen.add(still)
            refs = (self.plan.get(still) or {}).get("refs") or []
            if not refs:
                break
            still = Path(refs[0]).stem
        return still

    def still_path(self, sid):
        return self.vis / "stills" / f"{self.still_of(sid)}.png"

    def frame_of(self, sid, default_scale=1.0):
        """The still's own move in the edit (capcut-images.json), or a held default before that file exists."""
        f = self.edit / "capcut-images.json"
        if f.is_file():
            for r in read_json(f)["images"]:
                if r.get("shot_id") == sid:
                    return {"scale": r["scale"], "x": r["x"], "y": r["y"]}
        return {"scale": [default_scale, default_scale], "x": [0.0, 0.0], "y": [0.0, 0.0]}


# ------------------------------------------------------------------------------------------------ the drawn layer
class Overlay:
    """One drawing: the elements drawn over one shot's still, as a draw_tool spec.

    Positions are fractions of the still (x to the right, y down); sizes are fractions of the short side. Times are
    seconds from the clip's start; at() gives the time of a spoken word. The palette is the film's own: `paper` and
    `ink` for plates and lines, and three roles a film may name (`main`, `alert`, `light`); with none given every
    mark is ink. Read every position off the finished still (draw_tool preview --grid), never from the prompt."""

    def __init__(self, kit, sid, palette=None, value_color=None, default_scale=1.0):
        if sid not in kit.shots:
            raise KitError(f"{sid}: not a shot of the edit plan (retime-shots first)")
        p = {"paper": "#F2EDE2", "ink": "#141414"}
        p.update(palette or {})
        self.kit, self.sid, self.s = kit, sid, kit.shots[sid]
        self.paper, self.ink = p["paper"], p["ink"]
        self.main, self.alert, self.light = p.get("main", self.ink), p.get("alert", self.ink), p.get("light", self.ink)
        self.value_color = value_color or (lambda value: self.ink)
        self.default_scale = default_scale
        self.t0, self.dur = self.s["start_s"], round(self.s["end_s"] - self.s["start_s"], 3)
        self.el, self.n = [], 0

    # ---- time
    def at(self, line, phrase=None, end=False, rev=False, lead=0.0):
        """Seconds from this clip's start to a spoken word (lead: that much earlier), kept inside the clip. A mark
        timed on a line's last words lands on the cut: time it on the start of its phrase."""
        t = self.kit.word_time(line, phrase, end, rev) - self.t0 - lead
        return round(max(0.05, min(self.dur - 0.25, t)), 2)

    def add(self, typ, **kw):
        self.n += 1
        e = {"id": kw.pop("id", f"{typ}{self.n}"), "type": typ}
        e.update({k: v for k, v in kw.items() if v is not None})
        self.el.append(e)
        return e

    @staticmethod
    def IN(kind, t, d, **kw):
        return dict({"kind": kind, "start_s": round(t, 2), "dur_s": d}, **kw)

    @staticmethod
    def OUT(t, d=0.3, kind="fade"):
        return None if t is None else {"kind": kind, "start_s": round(t, 2), "dur_s": d}

    def _c(self, color, role="ink"):
        return color if color is not None else getattr(self, role)

    def _halo(self, halo):
        """A halo laid under thin lettering: a colour, or a palette role ("paper" under dark letters on a busy or dark
        picture, "ink" under pale ones). Thin handwriting with none was lost on a painted still at phone size."""
        if not halo:
            return {}
        c = getattr(self, halo) if halo in ("paper", "ink", "main", "alert", "light") else halo
        return {"stroke_color": c, "stroke_width": 3.0, "glow": {"color": c, "blur": 0.008, "alpha": 0.9}}

    # ---- words
    def tag(self, at, text, t, size=0.044, align="center", until=None, color=None, z=20):
        """A typed tag on a paper plate: a place, a date, one or two words. 4 % of the height or more reads on a
        phone; the caption line sits at 0.85 of the height, so a tag stands above 0.78."""
        return self.add("text", at=list(at), text=text, size=size, font="sans", fill=self._c(color), align=align, z=z,
                        plate={"fill": self.paper, "alpha": 0.96, "stroke": self.ink, "pad": 0.009, "radius": 0.002,
                               "width": 2.2},
                        **{"in": self.IN("type", t, min(0.5, 0.03 * len(text) + 0.12)), "out": self.OUT(until)})

    def word(self, at, text, t, size=0.06, color=None, until=None, align="center", z=20, halo=None):
        """A big typed word with no plate. halo: see _halo (for a word over a busy part of the picture)."""
        return self.add("text", at=list(at), text=text, size=size, font="sans", fill=self._c(color), align=align, z=z,
                        **self._halo(halo), **{"in": self.IN("type", t, 0.25), "out": self.OUT(until)})

    def hand(self, at, text, t, size=0.06, color=None, until=None, rotate=None, z=21, halo=None):
        """Handwriting: a doubt, an aside, an estimate. halo: see _halo; thin handwriting over a painted picture
        usually needs one."""
        return self.add("text", at=list(at), text=text, size=size, font="hand", fill=self._c(color), align="center",
                        z=z, rotate=rotate, **self._halo(halo),
                        **{"in": self.IN("write", t, min(0.6, 0.05 * len(text) + 0.2)), "out": self.OUT(until)})

    def q(self, at, t, size=0.11, color=None, until=None):
        return self.hand(at, "?", t, size=size, color=color, until=until, rotate=-6)

    # ---- the read-out
    def readout(self, at, seq, w=0.27, h=0.115, size=0.064, pin=None, until=None):
        """A flip-number card. seq: [(t, "-4 °C"), ...]; each value flips in over the one before, in the colour
        value_color gives it. pin: the point it reads (a thin leader and a dot). A value at t = 0 stands from the
        cut with no entrance: a drawing belongs to one shot, so a read-out that stays across a cut is drawn again,
        already in place, in the next shot. The drawing typeface has no true minus sign: a hyphen is drawn as an
        en dash."""
        if pin:
            t0 = seq[0][0]
            self.add("line", points=[list(pin), [at[0] - (w * 0.28 if pin[0] < at[0] else -w * 0.28), at[1]]],
                     stroke=self.ink, width=2.4, z=14,
                     **{"in": self.IN("draw", max(0.0, t0 - 0.25), 0.03 if t0 <= 0.02 else 0.25),
                        "out": self.OUT(until)})
            self.add("ellipse", center=list(pin), w=0.016, h=0.016, fill=self.ink, fill_alpha=1.0, z=14,
                     **{"in": self.IN("fade", max(0.0, t0 - 0.3), 0.03 if t0 <= 0.02 else 0.15),
                        "out": self.OUT(until)})
        for i, (t, val) in enumerate(seq):
            self.add("card", center=list(at), w=w, h=h, lines=[val.replace("-", "\u2013") if val.strip() else " "],
                     text_size=size, font="sans", fill=self.paper, stroke=self.ink, width=3.0, radius=0.006,
                     text_color=self.value_color(val), type_text=False, z=15 + i,
                     **{"in": self.IN("fade", 0, 0.03) if t <= 0.02 else self.IN("flip", t, 0.22),
                        "out": self.OUT(until)})

    # ---- marks
    def tick(self, at, t, size=0.04, color=None, until=None):
        return self.add("mark", kind="tick", center=list(at), size=size, stroke=self._c(color), width=5.5, z=22,
                        **{"in": self.IN("draw", t, 0.22), "out": self.OUT(until)})

    def cross(self, at, t, size=0.04, color=None, until=None):
        return self.add("mark", kind="cross", center=list(at), size=size, stroke=self._c(color, "alert"), width=5.5,
                        z=22, **{"in": self.IN("draw", t, 0.25), "out": self.OUT(until)})

    def ring(self, at, w, h, t, color=None, until=None, width=4.5):
        return self.add("ring", center=list(at), w=w, h=h, stroke=self._c(color), width=width, style="brush", z=18,
                        **{"in": self.IN("draw", t, 0.45), "out": self.OUT(until)})

    def arrow(self, pts, t, d=0.5, color=None, width=4.0, smooth=True, dash=None, until=None, head="filled"):
        return self.add("arrow", points=[list(p) for p in pts], smooth=smooth, stroke=self._c(color), width=width,
                        head=head, style="ink", dash=dash, z=18,
                        **{"in": self.IN("draw", t, d, ease="out"), "out": self.OUT(until)})

    def line(self, pts, t, d=0.4, color=None, width=3.0, dash=None, smooth=False, until=None, z=16, alpha=None):
        return self.add("path", points=[list(p) for p in pts], smooth=smooth, stroke=self._c(color), width=width,
                        dash=dash, alpha=alpha, style="plain", z=z,
                        **{"in": self.IN("draw", t, d), "out": self.OUT(until)})

    def bracket(self, x, y0, y1, t, label=None, side="right", lip=0.012, size=0.04, until=None):
        """A square bracket down a length, with its figure beside it."""
        sx = lip if side == "right" else -lip
        self.line([[x - sx, y0], [x, y0], [x, y1], [x - sx, y1]], t, 0.45, width=3.2, until=until)
        if label:
            self.tag([x + (0.012 if side == "right" else -0.012), (y0 + y1) / 2], label, t + 0.3, size=size,
                     align="left" if side == "right" else "right", until=until)

    def grip(self, x, y0, y1, close, open_=None, half=0.03, color=None, until=None, n=5):
        """n short bold marks closing on an upright thing at x (half: its half-width) between y0 and y1, from the
        left and the right in turn: a count the viewer can watch lose its members.
        close: one time for all, or n times; open_: {mark index: time} (the mark is undrawn: it lets go).
        A film's central measure is drawn bold enough to count on a phone: thin marks 10 px wide were seen as
        "a few thin white dashes"; a 17 px mark on a dark edge counts."""
        color = self._c(color)
        ts = close if isinstance(close, (list, tuple)) else [close + (0.12 * i if close > 0.02 else 0) for i in range(n)]
        for i in range(n):
            y = y0 + (y1 - y0) * (i + 0.5) / n
            sgn = -1 if i % 2 == 0 else 1
            out = (open_ or {}).get(i)
            pts = [[x + sgn * (half + 0.075), y], [x + sgn * (half + 0.004), y]]
            for k, (col, wd) in enumerate(((self.ink, 26.0), (color, 17.0)) if color != self.ink
                                          else ((self.ink, 20.0),)):
                self.add("line", id=f"grip{i}_{k}", points=pts, stroke=col, width=wd, style="plain", z=16 + k,
                         **{"in": self.IN("fade", 0, 0.03) if ts[i] <= 0.02 else self.IN("draw", ts[i], 0.2, ease="out"),
                            "out": self.OUT(out, 0.3, "undraw") if out is not None else self.OUT(until)})

    def panel(self, center, w, h, t, until=None, z=13, alpha=0.96):
        """A paper panel (w, h: fractions of the short side) for figures that would vanish on the picture's own
        colour (a blue mark on blue ground is not seen)."""
        return self.add("rect", center=list(center), w=w, h=h, fill=self.paper, fill_alpha=alpha, stroke=self.ink,
                        width=2.6, radius=0.006, z=z, **{"in": self.IN("fade", t, 0.2), "out": self.OUT(until)})

    def bar(self, x, base, unit, n, t, color=None, w=0.05, label=None, lose=None, extra=0.0, size=0.036,
            label_dy=0.035, until=None):
        """A bar of n stacked blocks standing on `base` (y), each `unit` high; `extra` a thin block on top.
        lose: {block index from the bottom: time} blocks that are taken away."""
        hs = [unit] * n + ([extra] if extra else [])
        y = base
        for i, hh in enumerate(hs):
            out = (lose or {}).get(i)
            self.add("rect", id=f"bar{self.n}_{i}", center=[x, y - hh / 2], w=w, h=hh - 0.004,
                     fill=self._c(color, "main"), fill_alpha=1.0, stroke=self.ink, width=2.2, z=16,
                     **{"in": self.IN("grow", t + 0.05 * i, 0.18),
                        "out": self.OUT(out, 0.35) if out is not None else self.OUT(until)})
            y -= hh
        if label:
            self.tag([x, base + label_dy], label, t, size=size, until=until)

    def strip(self, x0, x1, y, t0, t1, n=30, color=None, width=14.0, until=None):
        """A row of n small square marks appearing from left to right between t0 and t1 (a month or a year each)."""
        px = width * min(self.kit.canvas) / 1080.0
        on = 0.62
        off = max(0.25, (x1 - x0) * self.kit.canvas[0] / (n * px) - on)
        return self.add("path", points=[[x0, y], [x1, y]], stroke=self._c(color, "main"), width=width,
                        dash=[on, off], style="plain", z=16,
                        **{"in": self.IN("draw", t0, max(0.3, t1 - t0)), "out": self.OUT(until)})

    def scale(self, x, y_top, y_bottom, t, marks=(), d=1.0, until=None, size=0.044):
        """A scale down an edge. marks: [(y, "10 m", t)]."""
        self.line([[x, y_top], [x, y_bottom]], t, d, width=3.0, until=until)
        for y, lab, tm in marks:
            self.line([[x - 0.006, y], [x + 0.012, y]], tm, 0.15, width=3.0, until=until)
            if lab:
                self.add("text", at=[x + 0.02, y], text=lab, size=size, font="sans", fill=self.ink, align="left", z=20,
                         plate={"fill": self.paper, "alpha": 0.9, "pad": 0.005},
                         **{"in": self.IN("fade", tm, 0.2), "out": self.OUT(until)})

    def wind(self, x0, x1, y0, y1, t, n=3, color=None, until=None, d=1.2):
        """Flow through a gap: n long dashed strokes from left to right whose dashes keep running."""
        for i in range(n):
            y = y0 + (y1 - y0) * (i + 0.5) / n
            wob = 0.006 * (1 if i % 2 else -1)
            self.add("path", id=f"wind{i}", points=[[x0, y], [x0 + (x1 - x0) * 0.33, y + wob],
                                                     [x0 + (x1 - x0) * 0.66, y - wob], [x1, y]],
                     smooth=True, stroke=self._c(color, "light"), width=4.0, dash=[3.0, 2.2], march=True,
                     style="plain", z=12, **{"in": self.IN("draw", t + 0.18 * i, d, ease="out"),
                                             "out": self.OUT(until)})

    def stamp(self, at, text, t, size=0.075, color=None, rotate=-7, until=None):
        return self.add("stamp", at=list(at), text=text, size=size, color=self._c(color, "paper"), rotate=rotate, z=25,
                        **{"in": self.IN("slam", t, 0.22), "out": self.OUT(until)})

    def dots(self, pts, t, d, r=0.009, color=None, until=None, batches=10, z=15, alpha=1.0):
        """Many small points lighting up over d seconds, in batches (one group a batch keeps the render light)."""
        k = max(1, len(pts) // batches)
        for b in range(0, len(pts), k):
            kids = [{"type": "ellipse", "center": [x, y], "w": r, "h": r, "fill": self._c(color, "main"),
                     "fill_alpha": alpha} for x, y in pts[b:b + k]]
            self.add("group", children=kids, z=z, **{"in": self.IN("fade", t + d * b / max(1, len(pts)), 0.25),
                                                    "out": self.OUT(until)})

    # ---- pictures, vector shapes and reveals: a thing constructed in front of the viewer (2026-12-06)
    @staticmethod
    def reveal(t, d=1.0, kind="wipe", **kw):
        """An entrance that uncovers a finished thing: kind "wipe" (from="left", "right", "top", "bottom" or "center";
        soft feathers the edge; box={"center", "w", "h"} for a group whose parts move) or "paint" (a brush uncovers
        it: path=[[x, y], ...] in shares of the frame, brush a share of the short side, or passes rows across it).
        Given as enter= to picture(), shape() or group(), or as an element's "in"."""
        return dict({"kind": kind, "start_s": round(t, 2), "dur_s": d}, **kw)

    def _run_file(self, file):
        """A file of this run as a drawing may use it: a shot's still by its id, or a path inside the run."""
        if isinstance(file, str) and file in self.kit.plan:
            p = self.kit.still_path(file)
        else:
            p = Path(file)
            p = p if p.is_absolute() else self.kit.run / p
        root = Path(self.kit.run).resolve()
        try:
            p.resolve().relative_to(root)
        except ValueError:
            raise KitError(f"{file}: a drawing uses only files of its own run (a still, a crop, a rendered reference "
                           "drawing); nothing from elsewhere on the machine or from the web is placed in a film")
        return str(p.resolve())

    def picture(self, file, at, t, w=None, h=None, crop=None, enter=None, d=0.5, until=None, radius=None, border=None,
                alpha=None, z=14, keys=None, out=None):
        """A picture of the film placed in the drawing: a shot's still (its id, "S012"), a crop of one, or a rendered
        reference drawing of the run. w or h: shares of the short side (the other follows the picture's shape); crop
        [x0, y0, x1, y1] in shares of the picture; enter: a reveal() (the picture is uncovered by a wipe or a brush),
        else it fades in over d; keys: keyframes ({"t", "dx", "dy", "scale", "rot", "alpha"}) to move it afterwards."""
        return self.add("image", file=self._run_file(file), center=list(at), w=w, h=h, crop=crop, radius=radius,
                        border=border, alpha=alpha, keys=keys, z=z,
                        **{"in": enter or self.IN("fade", t, d), "out": out or self.OUT(until)})

    def shape(self, at, t, d=1.2, svg=None, path=None, paths=None, viewbox=None, w=None, h=None, color=None, fill=None,
              width=3.0, order=None, fill_at=None, fill_d=0.4, style="ink", until=None, z=17, enter=None, alpha=None,
              skip_unsupported=None):
        """A vector shape drawn stroke by stroke and then filled: an accurate outline of a real thing, a mechanism, a
        symbol, a map's border. svg: a simple SVG file of the run (or a name from the studio's shapes folder); path:
        SVG path data; paths: several ([{"d", "fill", "stroke", "width", "id"}]) in one space (viewbox [x, y, w, h]).
        The outlines are drawn one after another over d (order: as_written, left_to_right, top_to_bottom, long_first)
        and the fills arrive at fill_at (left out: over the last third). enter: a reveal() in place of the drawing.
        `draw_tool.py check --spec` says what of an SVG file it cannot draw; nothing is skipped silently."""
        if sum(x is not None for x in (svg, path, paths)) != 1:
            raise KitError("a shape is one of: svg (a file), path (SVG path data) or paths (several)")
        if svg is not None:
            local = Path(svg) if Path(svg).is_absolute() else self.kit.run / svg
            svg = self._run_file(svg) if local.is_file() else str(svg)   # else: a name in the studio's shapes folder
        return self.add("shape", svg=svg, d=path, paths=paths, viewbox=list(viewbox) if viewbox else None,
                        center=list(at), w=w, h=h, stroke=color if color is not None else (None if svg else self.ink),
                        fill=fill, width=width, order=order, style=style, alpha=alpha, z=z,
                        skip_unsupported=skip_unsupported,
                        fill_in=None if fill_at is None else {"start_s": round(fill_at, 2), "dur_s": fill_d},
                        **{"in": enter or self.IN("draw", t, d, ease="inout"), "out": self.OUT(until)})

    def morph(self, at, a, b, t, d=1.0, viewbox=None, w=None, h=None, color=None, fill=None, fill_alpha=None,
              width=3.0, until=None, z=17, ease="inout"):
        """One outline changing into another over d from t: a and b are SVG path data or lists of points, in one
        coordinate space (viewbox). A thing becoming another thing: a shape that grows, a border that moves."""
        side = lambda o: {"d": o} if isinstance(o, str) else {"points": [list(p) for p in o], "closed": True}
        return self.add("morph", center=list(at), viewbox=list(viewbox) if viewbox else None, w=w, h=h,
                        stroke=self._c(color), fill=fill, fill_alpha=fill_alpha, width=width, z=z,
                        over={"start_s": round(t, 2), "dur_s": d, "ease": ease},
                        **{"from": side(a), "to": side(b), "out": self.OUT(until)})

    def group(self, make, enter=None, until=None, z=None, keys=None):
        """Several parts as one element, so one reveal (or one move) takes them together: make(d) adds the parts with
        this overlay's own helpers; enter is a reveal() or an IN(); keys move the whole group."""
        mark = len(self.el)
        make(self)
        kids, self.el = self.el[mark:], self.el[:mark]
        if not kids:
            raise KitError("a group needs at least one part")
        return self.add("group", children=kids, keys=keys, z=z, **{"in": enter, "out": self.OUT(until)})

    # ---- explanations built on the words
    def counter(self, at, start, to, t, d, size=0.07, prefix=None, suffix=None, decimals=None, color=None, until=None,
                plate=True, z=21):
        """A figure that grows before the viewer, landing on `to` as the count's window ends (end it on the spoken
        number). For something that really grows from `start`; a figure that is only stated appears whole (tag)."""
        return self.add("counter", at=list(at), to=to, size=size, font="sans", fill=self._c(color), prefix=prefix,
                        suffix=suffix, decimals=decimals, z=z,
                        plate={"fill": self.paper, "alpha": 0.96, "stroke": self.ink, "pad": 0.012, "width": 2.2}
                        if plate else None,
                        **{"from": start, "in": self.IN("count", t, d), "out": self.OUT(until)})

    def flow(self, steps, y=0.5, x0=0.14, x1=0.86, size=0.04, color=None, until=None, vertical=False, lead=0.4):
        """A chain assembled as it is told: steps = [(label, t), ...]. Each step's plate arrives at its time and an
        arrow is drawn to it from the step before, so a cause and its effect, a process or a relay is built in the
        order the narration gives it. Left to right at height y (vertical=True: top to bottom at x = y, x0 and x1
        then being the first and last heights). lead: how long before a step its arrow starts."""
        n = len(steps)
        if n < 2:
            raise KitError("a flow has two steps or more")
        cw, ch = self.kit.canvas
        short = min(cw, ch)
        pos = [x0 + (x1 - x0) * i / (n - 1) for i in range(n)]
        half = [(len(str(lab)) * size * 0.56 * short / cw) / 2 + 0.014 for lab, _t in steps]
        for i, (lab, t) in enumerate(steps):
            at = [y, pos[i]] if vertical else [pos[i], y]
            if i:
                t_prev = steps[i - 1][1]
                ta = max(t_prev + 0.1, t - lead)
                if vertical:
                    gap = size * short / ch * 0.95
                    pts = [[y, pos[i - 1] + gap], [y, pos[i] - gap]]
                else:
                    pts = [[pos[i - 1] + half[i - 1], y], [pos[i] - half[i], y]]
                self.arrow(pts, ta, d=max(0.15, min(0.45, t - ta)), color=color, smooth=False, until=until)
            self.tag(at, str(lab), t, size=size, until=until)

    def timeline(self, marks, y=0.72, x0=0.1, x1=0.9, t=0.3, d=1.0, span=None, size=0.036, color=None, until=None,
                 stagger=True):
        """A time line drawn left to right, its dates arriving as they are said: marks = [(value, label, t), ...],
        the value placing the mark to scale (a year, a day, any number). span=(first, last) sets the ends when they
        are not the first and last marks; stagger sets neighbouring labels above and below the line in turn."""
        if not marks:
            raise KitError("a time line needs its marks")
        vals = [float(m[0]) for m in marks]
        lo, hi = (float(span[0]), float(span[1])) if span else (min(vals), max(vals))
        if hi <= lo:
            raise KitError("a time line runs from an earlier value to a later one")
        self.line([[x0, y], [x1, y]], t, d, color=color, width=3.4, until=until)
        for k, (v, lab, tm) in enumerate(sorted(marks, key=lambda m: float(m[0]))):
            x = x0 + (x1 - x0) * (float(v) - lo) / (hi - lo)
            up = (k % 2 == 0) or not stagger
            self.line([[x, y - 0.014], [x, y + 0.014]], tm, 0.15, color=color, width=3.4, until=until)
            if lab:
                self.tag([x, y - 0.06 if up else y + 0.06], str(lab), tm, size=size, until=until)

    def compare(self, items, base=0.74, top=0.26, x0=0.22, x1=0.78, w=0.09, d=0.7, size=0.036, unit="", color=None,
                until=None, figures=True, rule=None):
        """Quantities side by side to one scale: items = [(label, value, t), ...] (a fourth entry: its colour). Each
        bar rises from the base line at its time to a height in proportion to its value (the largest reaches `top`),
        its label under it and its figure above it once it has risen. One scale for all of them: a bar is never drawn
        larger than its number. rule: the time the base line is drawn (left out: just before the first bar)."""
        if not items:
            raise KitError("a comparison needs its quantities")
        top_v = max(float(it[1]) for it in items)
        if top_v <= 0:
            raise KitError("a comparison is drawn from quantities above nothing")
        cw, ch = self.kit.canvas
        short = min(cw, ch)
        n = len(items)
        xs = [(x0 + x1) / 2] if n == 1 else [x0 + (x1 - x0) * i / (n - 1) for i in range(n)]
        first = min(float(it[2]) for it in items)
        half = w * short / cw / 2 + 0.03
        self.line([[xs[0] - half, base], [xs[-1] + half, base]], max(0.0, first - 0.3) if rule is None else rule, 0.3,
                  width=3.2, until=until)
        for x, it in zip(xs, items):
            lab, v, t = it[0], float(it[1]), float(it[2])
            col = it[3] if len(it) > 3 else self._c(color, "main")
            hh = (base - top) * v / top_v
            self.add("rect", center=[x, base - hh / 2], w=w, h=hh * ch / short, fill=col, fill_alpha=1.0,
                     stroke=self.ink, width=2.4, z=16,
                     **{"in": self.IN("wipe", t, d, ease="out", **{"from": "bottom"}), "out": self.OUT(until)})
            if lab:
                self.tag([x, base + 0.05], str(lab), t, size=size, until=until)
            if figures:
                fig = f"{v:g}{unit}" if not isinstance(figures, dict) else str(figures.get(lab, f"{v:g}{unit}"))
                self.tag([x, base - hh - 0.045], fig, t + d, size=size, until=until)

    def spec(self, base=None):
        """The draw_tool spec. It carries the still's own move (still_motion), so the drawing rides with its picture:
        write the images file (Framing) before the drawings, or the drawing slides against its still. A file the
        drawing uses (a picture, an SVG) is named from the folder the spec is written in (base: the drawings folder
        when left out), so the spec means the same in a copy of the run."""
        w, h = self.kit.canvas
        base = Path(base or self.kit.vis / "drawings").resolve()

        def named(els):
            out = []
            for e in els:
                e = dict(e)
                for k in ("file", "svg"):
                    if e.get(k) and Path(str(e[k])).is_absolute():
                        e[k] = os.path.relpath(str(e[k]), str(base)).replace("\\", "/")
                if e.get("children"):
                    e["children"] = named(e["children"])
                out.append(e)
            return out
        return {"canvas": f"{w}x{h}", "fps": self.kit.fps, "dur_s": self.dur, "shot": self.sid,
                "still_motion": self.kit.frame_of(self.sid, self.default_scale), "elements": named(self.el)}


class Drawings:
    """The film's drawings: one maker per shot that has one, written as DNN.json in shot order and rendered.

        dr = Drawings(kit, palette={...})
        @dr.draw("S008")
        def _(d): d.tag([0.24, 0.15], "January", d.at(3, "minus thirty-seven"))
        dr.write(); dr.sheet(["S008"]); dr.render()

    A name follows the shot order, so a maker added in the middle renames the drawings after it: write and render
    them again. A render takes ten seconds to a minute, but only a drawing that changed is drawn again: one whose spec and
    renderer are exactly those of a clip already rendered (the overlay never reads its still) gets that clip under its
    new name, with a record of its own. For many changed drawings, run two or three processes on separate lists."""

    def __init__(self, kit, overlay=Overlay, **overlay_kw):
        self.kit, self.overlay, self.kw, self.makers = kit, overlay, overlay_kw, {}
        self.dir, self.tool = kit.vis / "drawings", SCRIPTS / "draw_tool.py"

    def draw(self, sid):
        def reg(fn):
            self.makers[sid] = fn
            return fn
        return reg

    def build(self):
        out = []
        for n, sid in enumerate([s["id"] for s in self.kit.edit_plan.get("shots") or [] if s["id"] in self.makers], 1):
            d = self.overlay(self.kit, sid, **self.kw)
            self.makers[sid](d)
            out.append((f"D{n:02d}", sid, d))
        return out

    def write(self):
        built = self.build()
        for name, _sid, d in built:
            write_json(self.dir / f"{name}.json", d.spec(self.dir))
        return len(built)

    def _run(self, *args):
        return subprocess.run([sys.executable, "-X", "utf8", str(self.tool), *[str(a) for a in args]],
                              capture_output=True, text=True, encoding="utf-8", errors="replace")

    def sheet(self, ids=None, out_dir=None, grid=True):
        """Preview sheets over the real stills, with the still's own tenths drawn on them: where positions are read."""
        out_dir = Path(out_dir or self.kit.run / "workbench" / "sheets")
        out_dir.mkdir(parents=True, exist_ok=True)
        made = {}
        for _name, sid, d in self.build():
            if ids and sid not in ids:
                continue
            bg = self.kit.still_path(sid)
            if not bg.is_file():
                made[sid] = "no still yet"
                continue
            spec = write_json(out_dir / f"{sid}.json", d.spec(out_dir))
            ts = sorted({round(min(d.dur - 0.1, e["in"]["start_s"] + e["in"]["dur_s"] + 0.15), 2) for e in d.el
                         if e.get("in")} | {round(min(d.dur - 0.1, e["over"]["start_s"] + e["over"]["dur_s"] + 0.15), 2)
                                            for e in d.el if e.get("over")} or {round(d.dur / 2, 2)})
            ts = ts[:: max(1, len(ts) // 3)][:3] + [round(d.dur - 0.1, 2)]
            r = self._run("preview", "--spec", spec, "--bg", bg, "--times", ",".join(str(t) for t in ts),
                          "--out", out_dir / f"{sid}.jpg", *(["--grid"] if grid else []))
            made[sid] = str(out_dir / f"{sid}.jpg") if r.returncode == 0 else (r.stdout + r.stderr)[-300:]
        return made

    def _rendered(self, dt, keep):
        """The clips already rendered here that are what their records say, by what they were drawn from: {(spec hash,
        renderer hash): (a copy of the clip, its record)}. Copied aside first, since the names are about to move."""
        pool = {}
        for rp in sorted(self.dir.glob("*" + dt.RECORD_SUFFIX)):
            try:
                rec = json.loads(rp.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            key = (rec.get("spec_sha256"), rec.get("tool_sha256"))
            mov = self.dir / str(rec.get("out_rel") or "-")
            if None in key or key in pool or not mov.is_file() or dt._sha_or_none(mov) != rec.get("out_sha256"):
                continue
            if any(dt._sha_or_none(Path(str(f.get("path") or "-"))) != f.get("sha256") for f in rec.get("files") or []):
                continue                                # a picture or a shape it shows has changed since: draw it again
            pool[key] = (Path(shutil.copy2(mov, keep / f"{len(pool)}{mov.suffix}")), rec)
        return pool

    def render(self, ids=None, say=print, reuse=True):
        """Render the drawings (all, or the named shots). reuse=False draws every one again."""
        ok, dt = True, _draw_tool()
        with tempfile.TemporaryDirectory() as tmp:
            pool = self._rendered(dt, Path(tmp)) if reuse else {}
            for name, sid, _d in self.build():
                if ids and sid not in ids:
                    continue
                spec_p, out = self.dir / f"{name}.json", self.dir / f"{name}.mov"
                spec = json.loads(spec_p.read_text(encoding="utf-8"))
                got = pool.get((dt.spec_sha256(spec), dt.tool_sha256()))
                if got:
                    src, rec = got
                    still, still_from = dt.spec_still(spec, spec_p)
                    dt.drop_record(out)
                    shutil.copy2(src, out)
                    dt.write_record(spec, spec_p, out, rec["spec_sha256"], rec["tool_sha256"], still, still_from,
                                    dt._sha_or_none(still), rec["size"], rec["fps"], rec["frames"], rec.get("spec_dur_s"),
                                    rec.get("supersample"))
                    say(name, sid, "ok (already rendered: the same drawing, reused)", flush=True)
                    continue
                r = self._run("render", "--spec", spec_p, "--out", out)
                ok = ok and r.returncode == 0
                say(name, sid, "ok" if r.returncode == 0 else (r.stdout + r.stderr)[-300:], flush=True)
        return ok


# ------------------------------------------------------------------------------------------------ the stills
def free_memory_gb():
    """(free RAM, free commit) in GB as Windows reports them, or None where that cannot be read."""
    if not hasattr(ctypes, "windll"):
        return None

    class Stat(ctypes.Structure):
        _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
    m = Stat()
    m.dwLength = ctypes.sizeof(m)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    return m.ullAvailPhys / 2 ** 30, m.ullAvailPageFile / 2 ** 30


def wait_for_memory(need_commit_gb=15.0, min_ram_gb=2.5, hours=8.0, say=print, every_s=60):
    """Wait until the PC has the memory a picture or music maker needs, and say what is short while waiting.

    The picture maker here takes 13 to 15 GB of free commit; started with less it is stopped by the memory guard half
    a minute in. This only reads Windows' own figures: it closes no program, changes no setting and leaves the guard
    as it is. When it gives up it says how much is free: the user decides what to close or whether the page file
    grows. True when the memory is there."""
    t0 = last = 0.0
    t0 = time.time()
    while True:
        got = free_memory_gb()
        if got is None:
            return True
        ram, commit = got
        if commit >= need_commit_gb and ram >= min_ram_gb:
            say(f"memory is there (free RAM {ram:.1f} GB, free commit {commit:.1f} GB): starting", flush=True)
            return True
        if time.time() - last > 1800:
            say(f"waiting: free RAM {ram:.1f} GB, free commit {commit:.1f} GB (needs about {need_commit_gb:.0f} GB "
                "of free commit): close programs or enlarge the page file", flush=True)
            last = time.time()
        if time.time() - t0 > hours * 3600:
            say(f"gave up after {hours:g} h: free commit {commit:.1f} GB", flush=True)
            return False
        time.sleep(every_s)


class Stills:
    """One job file and one worker run per still (the user's rule: a failure costs one picture, never a batch).

    write_jobs() makes jobs/still-SNNN.json from the shot plan and the locked look; run_one() draws one, keeps a small
    preview to look at and adds a line to jobs/runs.jsonl. jobs/overrides.json holds changes for single stills
    ({"S003": {"seed": 11}}) and, under "_job", keys for every job. Every still is looked at before the next batch."""

    def __init__(self, kit, python_cmd=None, root=None):
        self.kit = kit
        self.jobs, self.stills, self.prev = kit.vis / "jobs", kit.vis / "stills", kit.vis / "previews"
        self.python_cmd, self.root = python_cmd or IMAGE_PYTHON, root or IMAGE_ROOT
        self.worker = SCRIPTS / "image_worker.py"

    def shots(self):
        return [s for s in read_json(self.kit.vis / "shot-plan.json")["shots"] if s.get("frame_prompt")]

    def overrides(self):
        return read_json(self.jobs / "overrides.json", {})

    def write_jobs(self, seed0=4100, seed_step=7, steps=16, width=None, height=None, alpha=16,
                   direct=("section", "map", "diagram", "chart"), out_dir=None):
        """direct: compositions drawn straight from their prompt ("upsample": false). The caption writer adds
        colours, people and objects to a diagram; places and scenes gain from it. A shot may say `upsample` itself.
        The stills are made at the film's own size (1920x1088 for a 1920x1080 film, 2560x1440 for a 2560x1440 one)."""
        if not (width and height):
            width, height = _stills_size(self.kit.run)
        style = read_json(self.kit.vis / "style-lock.json")["style_prompt"]
        jobs = Path(out_dir or self.jobs)
        for d in (jobs, self.stills, self.prev):
            d.mkdir(parents=True, exist_ok=True)
        ov = self.overrides()
        for n, s in enumerate(self.shots()):
            sid = s["id"]
            item = {"shot_id": sid, "prompt": s["frame_prompt"] + " " + style, "out": str(self.stills / f"{sid}.png"),
                    "width": width, "height": height, "seed": seed0 + n * seed_step, "steps": steps,
                    "upsample": s.get("upsample", not str(s.get("composition") or "").startswith(tuple(direct))),
                    "refs": s.get("refs") or []}
            if s.get("content_note"):
                item["content_note"] = s["content_note"]
            item.update(ov.get(sid) or {})
            job = {"op": "generate", "run": str(self.kit.run), "video": self.kit.video, "purpose": "shots",
                   "alpha": alpha, "log_out": str(self.kit.run / "logs" / f"still-{sid}-comfy.log"), "images": [item]}
            job.update(ov.get("_job") or {})
            write_json(jobs / f"still-{sid}.json", job)
        return len(self.shots())

    def state(self):
        """{shot: 'made' | 'no picture' | 'older prompt' | 'older reference'}, from the files and stills-provenance.json.
        A still is drawn again when its shot's words changed after it was drawn, or when a still it is drawn from was
        drawn again since (or it is now drawn from another one): a picture on disk is not yet the picture the plan
        asks for. A picture with no record (supplied, or drawn before records were kept) counts as made."""
        sc = _core()
        recs = sc.latest_stills(self.kit.run, self.kit.video)
        key = lambda p: os.path.normcase(os.path.abspath(str(p)))
        shas, out = {}, {}

        def sha(p):
            if p not in shas:
                shas[p] = _file_sha(p) if Path(p).is_file() else None
            return shas[p]

        for s in self.shots():
            sid = s["id"]
            rec = (recs.get(sid) or (None, {}))[1]
            if not (self.stills / f"{sid}.png").exists():
                out[sid] = "no picture"
            elif not rec:
                out[sid] = "made"
            elif rec.get("frame_prompt_sha256") and rec["frame_prompt_sha256"] != hashlib.sha256(
                    sc._norm(s.get("frame_prompt") or s.get("prompt")).encode("utf-8")).hexdigest():
                out[sid] = "older prompt"
            else:
                had = {key(r.get("file") or ""): r.get("sha256") for r in rec.get("refs") or []}
                want = {key(r) for r in s.get("refs") or []}
                stale = want != set(had) or any(h and sha(f) not in (None, h) for f, h in had.items())
                out[sid] = "older reference" if stale else "made"
        # a still drawn from one that is to be drawn again is to be drawn again after it
        changed = True
        while changed:
            changed = False
            for s in self.shots():
                if out.get(s["id"]) == "made" and any(out.get(Path(r).stem, "made") != "made" for r in s.get("refs") or []):
                    out[s["id"]], changed = "older reference", True
        return out

    def todo(self, n=999):
        """The next stills to draw, in shot order, each after the stills its picture is drawn from: none yet, or one
        drawn for older words or from an older reference (state). A picture may be drawn from a later shot's (a change
        built from its end): it then waits for that one."""
        st = self.state()
        left = [s for s in self.shots() if st.get(s["id"]) != "made"]
        waiting = {s["id"] for s in left}
        ids = []
        while left and len(ids) < n:
            # a still touched up from its own picture (kept under still-bases/) waits for nothing but that copy
            k = next((k for k, s in enumerate(left)
                      if all((Path(r).exists() and (Path(r).stem not in waiting or Path(r).stem == s["id"]))
                             or Path(r).stem in ids for r in s.get("refs") or [])), None)
            if k is None:
                break
            ids.append(left.pop(k)["id"])
        return ids

    def status(self):
        st = self.state()
        return [sid for sid, v in st.items() if v == "made"], {sid: v for sid, v in st.items() if v != "made"}

    def run_one(self, sid, say=print):
        job = self.jobs / f"still-{sid}.json"
        if not job.is_file():
            raise KitError(f"no job file for {sid}: write the jobs first (still-jobs)")
        env = dict(os.environ, AWL_IMAGE_ROOT=self.root, AWL_IMAGE_PYTHON=self.python_cmd, PYTHONIOENCODING="utf-8")
        t0 = time.time()
        p = subprocess.run(["cmd", "/c", self.python_cmd, str(self.worker), str(job)], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", env=env)
        last = next((ln for ln in reversed((p.stdout or "").strip().splitlines()) if ln.strip().startswith("{")), "{}")
        try:
            res = json.loads(last)
        except ValueError:
            res = {"ok": False, "error": "no JSON answer", "tail": (p.stdout or "")[-400:]}
        got = res.get("images") or res.get("results")
        item = got[0] if isinstance(got, list) and got else {}
        rec = {"shot": sid, "exit": p.returncode, "seconds": round(time.time() - t0, 1), "ok": bool(res.get("ok")),
               "error": res.get("error"), "issues": res.get("issues") or item.get("issues"),
               "item_error": item.get("error"), "caption_notes": item.get("caption_notes"),
               "people_question": item.get("people_question"), "drew_from": item.get("drew_from"),
               "caption_sha256": item.get("caption_sha256"),
               # a stopped caption is kept whole, with the words that stopped it: the director reads it before
               # accepting it, rewording the prompt or drawing the prompt itself
               "caption_stopped_on": item.get("caption_stopped_on"), "caption_refused": item.get("caption_refused"),
               "stderr_tail": (p.stderr or "")[-300:] if p.returncode else None}
        out = self.stills / f"{sid}.png"
        if out.exists() and rec["ok"]:
            self.prev.mkdir(parents=True, exist_ok=True)
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(out), "-vf", "scale=960:-1", "-q:v", "4",
                            str(self.prev / f"{sid}.jpg")])
            rec["preview"] = str(self.prev / f"{sid}.jpg")
        with open(self.jobs / "runs.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        say(json.dumps({k: v for k, v in rec.items() if v not in (None, [], "") and k != "caption_refused"},
                       ensure_ascii=False)[:900], flush=True)
        return rec["ok"]


# ------------------------------------------------------------------------------------------------ the shots that move
def _core():
    """static_core.py beside this file, loaded when a clip command needs what it knows of a shot's motion."""
    if str(SCRIPTS) not in sys.path:
        sys.path.insert(0, str(SCRIPTS))
    import static_core
    return static_core


def _draw_tool():
    """draw_tool.py beside this file, loaded for what its render records say (the renders themselves run it apart)."""
    if str(SCRIPTS) not in sys.path:
        sys.path.insert(0, str(SCRIPTS))
    import draw_tool
    return draw_tool


def _file_sha(path):
    import hashlib
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _last_json(text):
    last = next((ln for ln in reversed((text or "").strip().splitlines()) if ln.strip().startswith("{")), "{}")
    try:
        return json.loads(last)
    except ValueError:
        return {"ok": False, "error": "no JSON answer", "tail": (text or "")[-400:]}


CLIP_START = "Use the provided start image as the first frame."
CLIP_BOTH = "Use the provided start image as the first frame and the provided end image as the last frame."


class Clips:
    """One job file and one worker run per shot that moves (a failure costs one take, never a batch).

    Which shots move is the shot plan's ("medium": "clip" with its "motion", manual 04); nothing here chooses one.
    write_jobs() makes jobs/clip-SNNN.json for each: the take from the shot's own still (and, first-and-last-frame, the
    end still), saying what the shot's motion says, with the look's own motion words before it when the style lock has
    them ("motion_style"). With the edit timed, the job also cuts the clip for its shot; before that the take is made
    alone and cut() cuts it later (no GPU). run_one() makes one take, draws its motion sheet and adds a line to
    jobs/clip-runs.jsonl. jobs/clip-overrides.json holds changes for single shots ({"S012": {"seed": 11}}) and, under
    "_job", keys for every job. Every take is looked at on its motion sheet before the next (See the motion, manual 00)."""

    def __init__(self, kit, python_cmd=None, root=None):
        self.kit = kit
        self.jobs, self.clips = kit.vis / "jobs", kit.vis / "clips"
        self.raw, self.sheets = self.clips / "raw", self.clips / "sheets"
        self.python_cmd, self.root = python_cmd or VIDEO_PYTHON, root or IMAGE_ROOT
        self.worker = SCRIPTS / "video_worker.py"

    def shots(self):
        return [s for s in read_json(self.kit.vis / "shot-plan.json")["shots"]
                if str(s.get("medium") or "").strip().lower() == "clip" and isinstance(s.get("motion"), dict)]

    def overrides(self):
        return read_json(self.jobs / "clip-overrides.json", {})

    def shot_s(self, sid):
        """The shot's length in the edit plan (None before the edit is timed)."""
        s = self.kit.shots.get(sid)
        if not s:
            return None
        return float(s["duration_s"]) if s.get("duration_s") is not None else round(float(s["end_s"]) - float(s["start_s"]), 3)

    def records(self):
        sc = _core()
        recs = read_json(self.kit.vis / "clips-provenance.json", {}).get("clips") or {}
        return {s["id"]: recs.get(sc._pkey(sc.clip_path(self.kit.run, self.kit.video, s["id"]))) for s in self.shots()}

    def prompt(self, shot, style=None):
        """What the video maker is told: the start picture named, the look's motion words, then the shot's motion."""
        m = shot["motion"]
        head = CLIP_BOTH if str(m.get("mode") or "i2v") == "flf" else CLIP_START
        return " ".join(x for x in (head, str(style or "").strip(), str(m["prompt"]).strip()) if x)

    def write_jobs(self, seed0=7100, seed_step=7, out_dir=None):
        sc = _core()
        vs = sc.video_settings()
        style = read_json(self.kit.vis / "style-lock.json", {}).get("motion_style")
        jobs = Path(out_dir or self.jobs)
        for d in (jobs, self.raw, self.sheets):
            d.mkdir(parents=True, exist_ok=True)
        ov = self.overrides()
        made = []
        for n, s in enumerate(self.shots()):
            sid, m = s["id"], s["motion"]
            mode = str(m.get("mode") or "i2v")
            # the size this PC carries for this take's length (the larger one for a 2560 film's short takes: take_size)
            tw, th = sc.take_size(self.kit.canvas[0], sc.take_frames(float(m["seconds"]), int(m.get("fps") or 30)), vs)
            item = {"shot_id": sid, "mode": mode, "image": str(self.kit.still_path(sid)), "prompt": self.prompt(s, style),
                    "seconds": float(m["seconds"]), "fps": int(m.get("fps") or 30), "width": tw,
                    "height": th, "seed": seed0 + n * seed_step}
            if mode == "flf":
                item["end_image"] = str(self.kit.still_path(sc.end_still_id(s)))
            if sc.motion_start_from(s):     # a take that continues another starts on its last frame (cut out when it is run)
                item["image"] = str(sc.clip_start_frame_path(self.kit.run, self.kit.video, sid))
            if m.get("content_note") or s.get("content_note"):
                item["content_note"] = m.get("content_note") or s.get("content_note")
            item.update(ov.get(sid) or {})
            # the take is kept under its own name: another seed or other words is another take, never an overwrite
            tag = sc.canonical_sha({"motion": sc.motion_sha(s), "seed": item["seed"], "prompt": item["prompt"]})[:8]
            item["raw_out"] = str(self.raw / f"{sid}.{tag}.mp4")
            if sid in self.kit.shots:
                item["conform"] = {"out": str(self.clips / f"{sid}.mp4"), "shot_s": self.shot_s(sid),
                                   "lead_hold_s": float(m.get("lead_hold_s") or 0),
                                   **({"blend_steps": True} if m.get("blend_steps") else {}),
                                   **({"fill": str(m["fill"])} if m.get("fill") else {})}
            if str(m.get("sound") or "drop") == "keep":
                item["sound_out"] = str(self.kit.sfx / f"clip-{sid}.wav")
            job = {"op": "generate", "run": str(self.kit.run), "video": self.kit.video, "purpose": "shots",
                   "max_megapixel_frames": vs["max_megapixel_frames"],
                   "log_out": str(self.kit.run / "logs" / f"clip-{sid}-comfy.log"), "clips": [item]}
            job.update(ov.get("_job") or {})
            write_json(jobs / f"clip-{sid}.json", job)
            made.append(sid)
        return made

    def state(self):
        """{shot: 'no take' | 'older motion' | 'older still' | 'not cut' | 'made'}, from the records and the files."""
        sc = _core()
        out = {}
        for s in self.shots():
            sid, rec = s["id"], self.records().get(s["id"])
            still = self.kit.still_path(sid)
            if not rec or not Path(str(rec.get("raw") or "")).is_file():
                out[sid] = "no take"
            elif rec.get("motion_sha256") != sc.motion_sha(s):
                out[sid] = "older motion"
            elif sc.motion_start_from(s) and not self.start_is_current(s, rec):
                out[sid] = "older start"
            elif still.is_file() and rec.get("still_sha256") and _file_sha(still) != rec["still_sha256"]:
                out[sid] = "older still"
            else:
                cf, want = rec.get("conform") or {}, self.shot_s(sid)
                fits = cf and (self.clips / f"{sid}.mp4").is_file() and want is not None and \
                    abs(float(cf.get("shot_s") or 0) - sc.shot_len_frames(want) / sc.FILM_FPS) < 0.002 and \
                    abs(float(cf.get("lead_hold_s") or 0) - float(s["motion"].get("lead_hold_s") or 0)) < 0.02 and \
                    bool(cf.get("blend")) == bool(s["motion"].get("blend_steps")) and \
                    str(cf.get("fill") or "hold") == str(s["motion"].get("fill") or "hold")
                out[sid] = "made" if fits else "not cut"
        return out

    def start_is_current(self, shot, rec):
        """A take that continues another was cut from the take its source shot has now."""
        sc = _core()
        src = (self.records().get(sc.motion_start_from(shot)) or {}).get("raw")
        return bool(src) and Path(str(src)).is_file() and bool(rec.get("start_take_sha256"))             and _file_sha(Path(str(src))) == rec["start_take_sha256"]

    def start_frame(self, sid):
        """The first frame of a take that continues another (the owner's rule, manual 04): the last frame of the source
        shot's take as it is now, cut out beside the clips (clips/start/<shot>.png, with its record). Cut again only when
        that take changed. The take must be made before the one that continues it."""
        sc = _core()
        s = self.kit.plan[sid]
        src = sc.motion_start_from(s)
        raw = Path(str((self.records().get(src) or {}).get("raw") or ""))
        if not raw.is_file():
            raise KitError(f"{sid} continues the take of {src}, which is not made yet: make {src} first")
        out = sc.clip_start_frame_path(self.kit.run, self.kit.video, sid)
        doc = read_json(out.with_suffix(".json"), {})
        raw_sha = _file_sha(raw)
        if out.is_file() and doc.get("source_raw_sha256") == raw_sha and doc.get("frame_sha256") == _file_sha(out):
            return out
        out.parent.mkdir(parents=True, exist_ok=True)
        out.unlink(missing_ok=True)
        # no -frames:v: ffmpeg writes every frame of the last 0.1 s over the same file, so the file ends as the take's last frame
        p = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-y", "-sseof", "-0.1", "-i", str(raw),
                            "-update", "1", "-q:v", "1", str(out)], capture_output=True, text=True)
        if p.returncode or not out.is_file():
            raise KitError(f"{sid}: the last frame of {src}'s take could not be cut out: {(p.stderr or '')[-200:]}")
        write_json(out.with_suffix(".json"), {"source_shot": src, "source_raw": str(raw), "source_raw_sha256": raw_sha,
                                              "frame_sha256": _file_sha(out), "frame": "last frame of the take"})
        return out

    def todo(self, n=999):
        """The next shots that need a take: none yet, or one made for other motion words or another still (or, for a take
        that continues another, another take before it). Their stills must exist (a take is made from its still). A take
        waits while the one it continues is itself still to be made."""
        sc = _core()
        need = [sid for sid, st in self.state().items() if st in ("no take", "older motion", "older still", "older start")
                and self.kit.still_path(sid).is_file()]
        need = [sid for sid in need if sc.motion_start_from(self.kit.plan[sid]) not in need]
        return need[:n]

    def _worker(self, job, guarded=True):
        env = dict(os.environ, AWL_IMAGE_ROOT=self.root, AWL_VIDEO_PYTHON=self.python_cmd, PYTHONIOENCODING="utf-8")
        cmd = ["cmd", "/c", self.python_cmd, str(self.worker), str(job)] if guarded else [sys.executable, str(self.worker), str(job)]
        p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
        return p, _last_json(p.stdout)

    def sheet(self, sid, raw=None, out=None, title=None):
        """The motion sheet of a shot's take (or of any take: raw, out): its frames in order, twice a second, with what
        was measured on it; the measurements go in the .json beside it with the take's sha256."""
        sc = _core()
        av = sc._av()
        rec = (self.records().get(sid) or {}) if raw is None else {}
        raw = Path(raw or rec.get("raw") or "")
        if not raw.is_file():
            raise KitError(f"{sid}: no take to draw a sheet of ({raw})")
        shot = self.kit.plan.get(sid) or {}
        m = shot.get("motion") or {}
        still = self.kit.still_path(sid) if sid in self.kit.plan else None
        if still and sc.motion_start_from(shot):      # a take that continues another is measured against its start frame
            still = sc.clip_start_frame_path(self.kit.run, self.kit.video, sid)
        eid = sc.end_still_id(shot) if shot else ""
        end = self.kit.still_path(eid) if eid else None
        facts = av.clip_motion(raw, still if still and still.is_file() else None, end if end and end.is_file() else None)
        out = Path(out or sc.clip_sheet_path(self.kit.run, self.kit.video, sid))
        out.parent.mkdir(parents=True, exist_ok=True)
        cf = rec.get("conform") or {}
        slowed = cf.get("fill") == "slow" and float(cf.get("speed") or 1) < 1
        notes = [f"in its shot: {cf.get('lead_hold_s', 0):g} s held, {cf.get('motion_s')} s of motion"
                 + (f" (the take slowed to {float(cf['speed']):g} of its speed to fill it)" if slowed else "")
                 + f", {cf.get('tail_hold_s')} s held on the last frame"] if cf else []
        sheet = av.motion_sheet(raw, facts, out, title or f"{sid}: {str(m.get('prompt') or '')[:110]}", notes=notes)
        doc = {**av.motion_facts(facts), "sheet": str(sheet), "shot": sid, "raw": str(raw), "raw_sha256": _file_sha(raw),
               # the cut its "in its shot" line describes: a sheet is drawn again whenever its take is cut again (cut())
               "cut": {k: cf.get(k) for k in ("shot_s", "lead_hold_s", "motion_s", "tail_hold_s", "fill", "speed")} if cf else None}
        write_json(out.with_suffix(".json"), doc)
        return doc

    def close_sheet(self, sid, per_s=6.0, raw=None, out=None):
        """The same take seen closer in time (six frames a second by default) for what two a second can miss: a hand, a
        face, a quick action. An extra beside the motion sheet (the look is made from that one): <shot>.close.jpg."""
        sc = _core()
        av = sc._av()
        raw = Path(raw or (self.records().get(sid) or {}).get("raw") or "")
        if not raw.is_file():
            raise KitError(f"{sid}: no take to draw a sheet of ({raw})")
        still = self.kit.still_path(sid) if sid in self.kit.plan else None
        facts = av.clip_motion(raw, still if still and still.is_file() else None, None)
        out = Path(out or sc.clip_sheet_path(self.kit.run, self.kit.video, sid).with_name(f"{sid}.close.jpg"))
        out.parent.mkdir(parents=True, exist_ok=True)
        return str(av.motion_sheet(raw, facts, out, f"{sid}, {per_s:g} frames a second", per_s=float(per_s), cols=6, tile_w=320))

    def run_one(self, sid, say=print):
        job = self.jobs / f"clip-{sid}.json"
        if not job.is_file():
            raise KitError(f"no job file for {sid}: write the jobs first (clip-jobs)")
        if _core().motion_start_from(self.kit.plan[sid]):
            self.start_frame(sid)
        t0 = time.time()
        p, res = self._worker(job)
        got = res.get("clips")
        item = got[0] if isinstance(got, list) and got else {}
        rec = {"shot": sid, "exit": p.returncode, "seconds": round(time.time() - t0, 1), "ok": bool(res.get("ok")),
               "error": res.get("error"), "issues": res.get("issues"), "item_error": item.get("error"),
               "take": item.get("raw_out"), "megapixel_frames": item.get("megapixel_frames"),
               "generate_s": item.get("generate_s"), "gpu_peak_mb": item.get("gpu_peak_mb"),
               "cut": {k: (item.get("conform") or {}).get(k) for k in ("motion_s", "tail_hold_s", "motion_cut_s")}
               if item.get("conform") else None, "sound": item.get("sound_out"),
               "stderr_tail": (p.stderr or "")[-300:] if p.returncode else None}
        if any("_differ_from_shot_" in str(i) for i in rec["issues"] or []):
            rec["fix"] = "the take's job was written before the shot plan changed: write the jobs again (clip-jobs), then run"
        elif "[memguard] STOPPED" in (p.stderr or ""):
            rec["fix"] = ("the memory guard stopped the take before Windows ran short: close other large programs, or ask "
                          "less of the take (fewer seconds, or 15 frames a second), then run it again")
        if rec["ok"]:
            try:
                d = self.sheet(sid)
                rec["sheet"] = d["sheet"]
                rec["measured"] = {"moving_share": d["change"]["moving_share"], "ends_moving": d["change"]["ends_moving"],
                                   "drift_at_end": d["drift_from_first"]["at_end"], "detail_kept": d["look"]["detail_kept"],
                                   "frame_scale_at_end": (d.get("frame_travel_at_end") or {}).get("scale")}
            except (KitError, RuntimeError, OSError, ValueError, KeyError) as e:
                rec["sheet_error"] = f"{type(e).__name__}: {e}"
        with open(self.jobs / "clip-runs.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        say(json.dumps({k: v for k, v in rec.items() if v not in (None, [], "")}, ensure_ascii=False)[:1100], flush=True)
        return rec["ok"]

    def cut(self, ids=None, say=print):
        """Cut kept takes for their shots as the edit plan now times them (after retime-shots, a changed lead hold, blend
        or fill): no GPU, the take and its look stand, and a motion sheet already drawn is drawn again for the new cut.
        {shot: True | False | 'no take'}."""
        sc = _core()
        out, state, recs = {}, self.state(), self.records()
        for s in self.shots():
            sid = s["id"]
            if ids and sid not in ids or not ids and state.get(sid) != "not cut":
                continue
            rec = recs.get(sid)
            if not rec or sid not in self.kit.shots or not Path(str(rec.get("raw") or "")).is_file():
                out[sid] = "no take"
                continue
            from PIL import Image
            with Image.open(self.kit.still_path(sid)) as im:      # a clip is the size of its still
                w, h = im.size
            job = {"op": "conform", "run": str(self.kit.run), "video": self.kit.video, "shot_id": sid, "raw": rec["raw"],
                   "out": str(self.clips / f"{sid}.mp4"), "width": w, "height": h, "mode": rec.get("mode") or "i2v",
                   "shot_s": self.shot_s(sid), "lead_hold_s": float(s["motion"].get("lead_hold_s") or 0),
                   "blend_steps": bool(s["motion"].get("blend_steps")), "fill": str(s["motion"].get("fill") or "hold")}
            jf = write_json(self.jobs / f"clip-{sid}.cut.json", job)
            p, res = self._worker(jf, guarded=False)
            out[sid] = bool(res.get("ok"))
            said = {"shot": sid, "ok": out[sid], "error": res.get("error"), "issues": res.get("issues"),
                    "cut": res.get("conform")}
            # the motion sheet says how its take is cut ("in its shot"), and readers are given it: a sheet left from the
            # earlier cut told a final reader a shot froze at its end when the cut in the film held its start (2026-11-30)
            if out[sid] and sc.clip_sheet_path(self.kit.run, self.kit.video, sid).with_suffix(".json").is_file():
                try:
                    said["sheet"] = self.sheet(sid)["sheet"]
                except (KitError, RuntimeError, OSError, ValueError, KeyError, ImportError) as e:
                    said["sheet_error"] = f"the cut stands; its motion sheet was not drawn again ({type(e).__name__}: {e})"
            say(json.dumps(said, ensure_ascii=False)[:800], flush=True)
        return out

    def pilot(self, name, image, prompt, end_image=None, seconds=4.0, fps=30, seed=7001, say=print):
        """A trial of a motion in the film's look before any shot asks for it (manual 04): a take from a picture of this
        run, kept under 60-visuals/video-NN/pilots/ with its motion sheet. Never a shot of the film."""
        sc = _core()
        vs = sc.video_settings()
        pdir = self.kit.vis / "pilots"
        pdir.mkdir(parents=True, exist_ok=True)
        mode = "flf" if end_image else "i2v"
        tw, th = sc.take_size(self.kit.canvas[0], sc.take_frames(float(seconds), int(fps)), vs)
        item = {"shot_id": name, "mode": mode, "image": str(image), "seconds": float(seconds), "fps": int(fps), "seed": int(seed),
                "prompt": " ".join((CLIP_BOTH if end_image else CLIP_START, prompt.strip())),
                "width": tw, "height": th, "raw_out": str(pdir / f"{name}.mp4")}
        if end_image:
            item["end_image"] = str(end_image)
        job = write_json(pdir / f"{name}.json", {"op": "generate", "run": str(self.kit.run), "video": self.kit.video,
                                                "purpose": "motion_pilot", "max_megapixel_frames": vs["max_megapixel_frames"],
                                                "log_out": str(self.kit.run / "logs" / f"pilot-{name}-comfy.log"), "clips": [item]})
        p, res = self._worker(job)
        got = (res.get("clips") or [{}])[0]
        out = {"ok": bool(res.get("ok")), "error": res.get("error") or got.get("error"), "issues": res.get("issues"),
               "take": got.get("raw_out"), "generate_s": got.get("generate_s")}
        if not out["ok"]:     # a worker that died without its answer (memory guard, a crash) still says why
            out.update(exit=p.returncode, stderr_tail=(p.stderr or "")[-400:] or None,
                       stdout_tail=None if res.get("clips") else (p.stdout or "")[-400:] or None)
        if out["ok"]:
            av = sc._av()
            facts = av.clip_motion(got["raw_out"], image, end_image)
            out["sheet"] = av.motion_sheet(got["raw_out"], facts, pdir / f"{name}.motion.jpg", f"pilot {name}: {prompt[:110]}")
            write_json(pdir / f"{name}.motion.json", {**av.motion_facts(facts), "sheet": out["sheet"]})
        say(json.dumps({k: v for k, v in out.items() if v not in (None, [], "")}, ensure_ascii=False)[:900], flush=True)
        return out


# ------------------------------------------------------------------------------------------------ framing
def paperish(px):
    """A pale paper colour: what an "illustration on paper" look leaves round its picture."""
    r, g, b = px[:3]
    return r > 205 and g > 200 and b > 185 and max(r, g, b) - min(r, g, b) < 34


def margin(im, side, is_border=paperish, picture_px=70):
    """How many pixels of border (and a drawn frame line just inside it) a still has on one side.

    A pale edge deeper than picture_px is the picture itself (snow, a white floor, a pale sky), not a margin. Any
    such measure is fooled both ways, so the framing is checked on the export (edges)."""
    w, h = im.size
    n_lines = h if side in ("top", "bottom") else w
    px = im.load()

    def line(i):
        if side == "top":
            return [px[x, i] for x in range(0, w, 6)]
        if side == "bottom":
            return [px[x, h - 1 - i] for x in range(0, w, 6)]
        if side == "left":
            return [px[i, y] for y in range(0, h, 6)]
        return [px[w - 1 - i, y] for y in range(0, h, 6)]

    m = 0
    for i in range(min(n_lines // 6, 160)):
        row = line(i)
        if sum(is_border(p) for p in row) / len(row) >= 0.9:
            m = i + 1
        else:
            break
    if m > picture_px:
        return 0
    if m:                                             # a frame line drawn just inside the border
        for i in range(m, min(m + 16, n_lines // 6)):
            row = line(i)
            if sum(1 for p in row if sum(p[:3]) < 200) / len(row) >= 0.5:
                m = i + 3
    return m


def hide_band_y(band_top, scale):
    """The `y` that puts a band whose top is at still-height `band_top` (0 = top, 1 = bottom) just under the frame,
    at this scale: y = 2((band_top - 0.5) * scale - 0.5), never past the picture's own top edge (y >= 1 - scale)."""
    return round(max(1.0 - scale, 2.0 * ((band_top - 0.5) * scale - 0.5)), 3)


class Framing:
    """Each still's framing and move in the edit: frame-crop.json (what each still needs to hide its own border) and
    capcut-images.json (what capcut-build reads; rows: scale, x, y as [start, end], x and y in half-canvas units,
    y up; scale 1 covers the frame).

    The kit keeps what is true of every film: the stills of one family (a still and those made from it by reference,
    or a return to it) share one framing so the frame never jumps between them; a variant dissolves in over its
    family; a framing set by hand wins. HOW a still moves is the film's own decision, given as `motion(info)`: it
    gets {shot, still, scale, dur, composition, chained, has_drawing} and returns the row's scale/x/y/kind. A still
    that carries a drawing holds still or moves very little, because the drawing rides on it."""

    def __init__(self, kit, min_scale=1.0, max_scale=1.14, mins=None, overrides=None, is_border=paperish):
        self.kit, self.min_scale, self.max_scale = kit, min_scale, max_scale
        self.mins, self.overrides, self.is_border = mins or {}, overrides or {}, is_border

    def measure(self):
        from PIL import Image
        crop = {}
        for f in sorted((self.kit.vis / "stills").glob("S*.png")):
            im = Image.open(f).convert("RGB")
            ms = {s: margin(im, s, self.is_border) for s in ("top", "bottom", "left", "right")}
            frac = max(ms["top"] / im.size[1], ms["bottom"] / im.size[1], ms["left"] / im.size[0],
                       ms["right"] / im.size[0])
            need = 1.0 / (1.0 - 2.0 * frac) if frac < 0.45 else self.max_scale
            crop[f.stem] = {"still": f.name, "margins_px": ms,
                            "min_scale": round(max(self.min_scale, need + 0.004, self.mins.get(f.stem, 0)), 3)}
        return crop

    def chained(self, i):
        """True when the shot before or after shows another member of the same family."""
        shots = self.kit.edit_plan["shots"]
        me = self.kit.root_of(self.kit.still_of(shots[i]["id"]))
        return any(0 <= j < len(shots) and self.kit.root_of(self.kit.still_of(shots[j]["id"])) == me
                   for j in (i - 1, i + 1))

    def rows(self, crop, motion, drawn=(), dissolve_s=0.5):
        k, out, prev = self.kit, [], None
        for i, s in enumerate(k.edit_plan["shots"]):
            sid, st = s["id"], k.still_of(s["id"])
            sc = min(self.max_scale, crop.get(st, {}).get("min_scale", self.min_scale))
            fam = [x for x in crop if x in k.plan and k.root_of(x) == k.root_of(st)]
            sc = min(self.max_scale, max([sc] + [crop[x]["min_scale"] for x in fam]))
            row = {"image": i + 1, "start": s["start_s"], "motion": "custom", "shot_id": sid}
            if sid in self.overrides:
                row.update(self.overrides[sid])
                row["kind"] = "set by hand"
            else:
                row.update(motion({"shot": sid, "still": st, "scale": sc, "dur": s["end_s"] - s["start_s"],
                                   "composition": str(k.plan[sid].get("composition") or ""),
                                   "chained": self.chained(i), "has_drawing": sid in drawn}))
            if dissolve_s and prev and k.root_of(prev) == k.root_of(st) and prev != st:
                row.update(transition="mix", trans_s=dissolve_s)
            out.append(row)
            prev = st
        return out

    def write(self, crop, rows):
        write_json(self.kit.edit / "frame-crop.json", crop)
        write_json(self.kit.edit / "capcut-images.json", {"fps": self.kit.fps, "images": rows})


def held(info):
    """A locked-off picture."""
    return {"scale": [info["scale"], info["scale"]], "x": [0.0, 0.0], "y": [0.0, 0.0], "kind": "held"}


def breathe(info, by, push_in=True):
    """A slow, small push in (or pull back) by `by` of scale over the shot."""
    a, b = info["scale"], round(info["scale"] + by, 3)
    return {"scale": [a, b] if push_in else [b, a], "x": [0.0, 0.0], "y": [0.0, 0.0],
            "kind": "slow push in" if push_in else "slow pull back"}


# ------------------------------------------------------------------------------------------------ sound
def media_seconds(path):
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                 str(path)], capture_output=True, text=True).stdout.strip())


def loop(src, out, times):
    """A sound played `times` in a row as one file (an ambience long enough for its scene)."""
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-af", f"aloop=loop={int(times) - 1}:size=2147483647",
                    "-ar", "48000", "-ac", "2", str(out)], check=True)
    return media_seconds(out)


# A held low tone a small speaker can still play: the fundamental and its octave carry the weight on large speakers,
# the partials from 220 Hz up are what a phone gives (a tone on 55 and 110 Hz alone was silence there, 2026-11-28).
TONE_PARTIALS = ((55, 0.30, 0), (110.2, 0.21, 0), (165, 0.12, 0.5), (220.3, 0.105, 0), (330, 0.065, 1), (439.6, 0.04, 0),
                 (660, 0.018, 0))


def tone(out, seconds, partials=TONE_PARTIALS, sway_hz=0.07, sway=0.14, fade_s=3.0, volume=0.62, lowpass_hz=1200):
    """A synthesised sustained tone (the local music maker turns "one held note" into struck notes). Say in the
    music record that it is synthesised. partials: (Hz, amplitude, phase)."""
    seconds = float(seconds)
    body = "+".join(f"{a:g}*sin(2*PI*{hz:g}*t{'+' + format(ph, 'g') if ph else ''})" for hz, a, ph in partials)
    expr = f"({body})*({1 - sway:g}+{sway:g}*sin(2*PI*{sway_hz:g}*t))"
    af = (f"lowpass=f={lowpass_hz:g},afade=t=in:d={fade_s:g},afade=t=out:st={max(0.0, seconds - fade_s):g}:d={fade_s:g},"
          f"volume={volume:g}")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"aevalsrc='{expr}':s=48000:d={seconds:g}",
                    "-af", af, "-ac", "2", str(out)], check=True)
    return media_seconds(out)


def room_tone(out, seconds, volume=0.5):
    """A faint room tone: a voice over digital silence sounds like a recording booth."""
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i",
                    f"anoisesrc=color=brown:duration={float(seconds):.1f}:seed=7", "-af",
                    f"highpass=f=60,lowpass=f=900,volume={volume:g}", "-ar", "48000", "-ac", "2", str(out)], check=True)
    return media_seconds(out)


def air(out, seconds, low_hz=400, high_hz=5000, gusts=((0.13, 0.6), (0.31, 0.4)), color="pink", volume=0.4, seed=3,
        fade_s=1.5):
    """A synthesised moving air: a breeze in leaves (the default), or with low_hz=700, high_hz=3000 a thin wind
    outside a window, or with low_hz=150, high_hz=1000 a low wind, weather that leaves the words their bands (manual 05,
    "The sound standard": a bright air under the words has its top stepped back there). Noise between two frequencies,
    rising and falling with slow gusts (Hz, depth) that never line up, so no loop is heard. Say in the sound's record
    that it is synthesised; a real recording of the place is better where there is one."""
    seconds = float(seconds)
    af = [f"highpass=f={low_hz:g}", f"lowpass=f={high_hz:g}"]
    af += [f"tremolo=f={hz:g}:d={depth:g}" for hz, depth in gusts]
    af += [f"afade=t=in:d={fade_s:g}", f"afade=t=out:st={max(0.0, seconds - fade_s):g}:d={fade_s:g}", f"volume={volume:g}"]
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i",
                    f"anoisesrc=color={color}:duration={seconds:.1f}:seed={int(seed)}", "-af", ",".join(af),
                    "-ar", "48000", "-ac", "2", str(out)], check=True)
    return media_seconds(out)


LOOK_BANDS = ((0, 200), (200, 1000), (1000, 4000), (4000, 8000))
PITCHED_BINS = 6             # a frame's strongest bins: what a pitched sound puts nearly all its energy into
PITCHED_FRAME = 0.3          # a frame with this share in them is pitched (noise has about 0.06, a held note 0.9)


def sound_look(path):
    """What a sound file holds, before it is placed (manual 05: a bought or generated sound, and a take's own sound,
    are looked at first): its length, its level second by second, where its energy lies, and how much of it is
    pitched. A wind or a stream is noise all through; music, a voice or a bird is pitched. Signals for the director,
    never a verdict: no one hears the file here, and a take's sound can hold music or a voice nobody asked for."""
    if str(SCRIPTS) not in sys.path:
        sys.path.insert(0, str(SCRIPTS))
    import numpy as np
    import audio_review as ar
    y, sr = ar.load_mono(path), ar.SR
    if len(y) < sr // 10:
        return {"file": str(path), "has_sound": False}
    spec = np.abs(np.fft.rfft(y)) ** 2
    f = np.fft.rfftfreq(len(y), 1.0 / sr)
    total = float(spec.sum()) or 1.0
    n = len(y) // sr
    per_s = [round(float(10 * np.log10((y[k * sr:(k + 1) * sr] ** 2).mean() + 1e-14)), 1) for k in range(n)]
    win, hop = 2048, 1024
    shares = []
    if len(y) >= win:
        idx = np.arange(0, len(y) - win + 1, hop)
        fr = np.abs(np.fft.rfft(np.stack([y[i:i + win] for i in idx]) * np.hanning(win), axis=1)) ** 2
        ff = np.fft.rfftfreq(win, 1.0 / sr)
        fr = fr[:, (ff >= 150) & (ff <= 5000)]
        power = fr.sum(1)
        heard = power > power.max() * 1e-3                       # frames within 30 dB of the loudest
        top = np.sort(fr[heard], axis=1)[:, -PITCHED_BINS:].sum(1)
        shares = top / np.maximum(power[heard], 1e-20)
    above = float(spec[f >= 200].sum()) / total
    return {"file": str(path), "has_sound": True, "seconds": round(len(y) / sr, 2),
            "peak_db": round(float(20 * np.log10(np.abs(y).max() + 1e-9)), 1),
            # what a phone or a laptop, which gives almost nothing under 200 Hz, plays of it against its level (a voice
            # loses about 0.2 dB; music from the local maker lost 3.6 to 7.9, manual 05)
            "phone_loss_db": round(float(10 * np.log10(max(above, 1e-6))), 1),
            "level_db": round(float(10 * np.log10((y ** 2).mean() + 1e-14)), 1), "level_db_each_second": per_s,
            "energy_share": {f"{a}-{b} Hz": round(float(spec[(f >= a) & (f < b)].sum()) / total, 3) for a, b in LOOK_BANDS},
            "pitched": {"typical_share_in_strongest_bins": round(float(np.median(shares)), 2) if len(shares) else None,
                        "share_of_frames_pitched": round(float((shares >= PITCHED_FRAME).mean()), 2) if len(shares) else None,
                        "note": "noise (wind, water, soil) reads near 0.06 and few pitched frames; music, a voice or "
                                "birdsong reads high. A sound meant as plain atmosphere that reads pitched may hold "
                                "music or a voice: place it only where that would do no harm, or leave it out."}}


def _audio_review():
    if str(SCRIPTS) not in sys.path:
        sys.path.insert(0, str(SCRIPTS))
    import audio_review
    return audio_review


def asked_bpm(run, video, file):
    """The tempo a generated piece was asked for, from the run's music jobs (None when no job made this file)."""
    return _core().music_asked_bpm(Path(run), video, file) if run else None


LOOK_LIST_MAX = 24           # how many notes, beats or bars a music look prints of each (all are kept in the cache)


def music_look(files, run=None, video=1, bpm=None, meter=4, narration=None, refresh=False, full=False, cache=True):
    """A piece's own moments and how each take fits its job (audio_review.music_landmarks, take_fit), cached in the
    landmarks.json beside each file. With a run: the tempo each piece was asked for comes from its music job, and the
    brightness where the words are carried is set against the run's narration. Signals for placing a piece and
    choosing a take, never a verdict."""
    ar = _audio_review()
    if narration is None and run:
        try:
            narration = (Kit(run, video).edit_plan.get("narration_for_edit") or {}).get("file")
        except (KitError, OSError, ValueError, KeyError, TypeError):
            narration = None
    voice = ar.voice_bright_share(narration) if narration and Path(narration).is_file() else None
    out = []
    for f in files:
        b = bpm if bpm is not None else asked_bpm(run, video, f)
        lm = ar.landmarks_cached(f, bpm=b, meter=meter, refresh=refresh, write=cache)
        row = dict(lm)
        row["fit"] = ar.fit_against_voice(row.get("fit"), voice)
        if not full:
            for k in ("notes", "beats", "bars", "busy"):
                v = row.get(k) or []
                if len(v) > LOOK_LIST_MAX:
                    row[k] = v[:LOOK_LIST_MAX] + [f"... {len(v) - LOOK_LIST_MAX} more (--full, or {ar.LANDMARKS_FILE})"]
            row["counts"] = {k: len(lm.get(k) or []) for k in ("notes", "strong_notes", "beats", "bars", "air",
                                                                 "breaths", "phrases")}
        out.append(row)
    return {"ok": True, "pieces": out, "narration_compared": narration if voice else None,
            "reading": ar.TAKE_FIT_READING}


def choose_take(kit, take, why):
    """The take of a track that is placed, and why, in the music record: the chosen take's record gets "chosen" (the
    reason, the takes it was chosen over, when), each other take of the track "not_chosen" (which was). The takes are
    all kept; a later cut may choose again."""
    core = _core()
    if core.n_words(why) < core.MIN_NOTE_WORDS:
        raise KitError("music-choose: why says what this take does for its job that the others do not (a few words)")
    path = core.artifact_path(kit.run, kit.video, "music")
    data = read_json(path, {}) or {}
    tracks = data.get("tracks") or {}
    key = core._pkey(take)
    rec = tracks.get(key)
    if not rec or not rec.get("take_of"):
        raise KitError(f"music-choose: {Path(str(take)).name} is not a recorded take of a track (music_worker takes)")
    sibs = sorted(k for k, v in tracks.items() if isinstance(v, dict) and v.get("take_of") == rec["take_of"] and k != key)
    rec["chosen"] = {"why": str(why).strip(), "over": sibs, "at": core.now()}
    rec.pop("not_chosen", None)
    for k in sibs:
        tracks[k].pop("chosen", None)
        tracks[k]["not_chosen"] = {"chosen": key, "at": rec["chosen"]["at"]}
    write_json(path, data)
    return {"ok": True, "chosen": key, "over": sibs, "record": str(path)}


def tone_record(kit, file, beats, serves):
    """A synthesised tone (tone()) that belongs to the score, on the music record like any piece: its beats, the
    direction revision it was made under, how it serves them, engine "synthesised". The local music maker turns a held
    note into struck ones, so a held note is made here; with this record it is placed as music (kind "music"), and the
    score map, the sound review and the timeline check read it as part of the score. Without it a held tone can only be
    placed as ambience and is read as no music at all, which is how the example's held tone, one of its score's two
    characters, was placed: its tools had no record for a synthesised piece."""
    core = _core()
    if core.n_words(serves) < core.MIN_NOTE_WORDS:
        raise KitError("tone-record: serves says how the tone carries out its beats' sound direction (a few words)")
    f = Path(str(file))
    if not f.is_file():
        raise KitError(f"tone-record: no file {f}")
    bs = [str(b) for b in (beats or [])]
    known = {str(b.get("id")) for b in kit.edit_plan.get("beats") or []}
    bad = [b for b in bs if known and b not in known]
    if not bs or bad:
        raise KitError(f"tone-record: beats name beats of the beat map ({', '.join(bad) or 'none given'})")
    lock = read_json(core.video_dir(Path(kit.run), kit.video) / "direction-lock.json", {}) or {}
    rec = {"out": str(f), "beats": bs, "production_rev": lock.get("production_rev", 1),
           "treatment": lock.get("treatment"), "serves": str(serves).strip(), "engine": "synthesised",
           "made_by": "director_kit.tone"}
    return {"ok": True, "record": core.record_media(kit.run, kit.video, "music", [rec]), "file": str(f), "beats": bs}


def sfx_record(kit, file, prompt, credits_before, credits_after, why, seconds=None, loop=False, sid=None,
               tool="elevenlabs text_to_sound_effects"):
    """A bought sound effect on record (manual 05: buy only what nothing local can make): one row in the run's paid
    ledger (kind "sfx": the prompt, the balance before and after and what it cost, the file and its sha256, why it was
    bought), the money record every other paid request keeps."""
    core = _core()
    if core.n_words(why) < core.MIN_NOTE_WORDS:
        raise KitError("sfx-record: why says what this sound does that nothing local could make (a few words)")
    f = Path(str(file))
    if not f.is_file():
        raise KitError(f"sfx-record: no file {f}")
    before, after = int(credits_before), int(credits_after)
    row = {"at": core.now(), "kind": "sfx", "video": kit.video, "id": sid or f.stem, "text": str(prompt),
           "duration_seconds": seconds, "loop": bool(loop), "tool": tool, "balance_before": before,
           "balance_after": after, "delta": before - after, "file": str(f), "file_sha256": core.file_sha256(f),
           "why": str(why).strip(), "ok": True, "phase": "done"}
    core.ledger_add(Path(kit.run), row)
    return {"ok": True, "ledger": str(core.ledger_path(Path(kit.run))), "row": row}


def extend(kit, src, out, a_s, b_s, times=1, why=None, snap=True):
    """A generated piece made longer for a cue that needs more of it (audio_review.extend_piece): its stretch [a_s,
    b_s] played again right after itself, `times` times. With snap, both ends move to the nearest bar start
    (music_look) within half a bar, so the repeat keeps the piece's own bars. The new file is recorded as derived from
    the piece (its music record, why and how), so a placement of it is traced like the piece itself."""
    ar, core = _audio_review(), _core()
    if core.n_words(why) < core.MIN_NOTE_WORDS:
        raise KitError("extend: why says what the longer piece is for (a few words at least)")
    snapped = {}
    if snap:
        lm = ar.landmarks_cached(src, bpm=asked_bpm(kit.run, kit.video, src))
        bars = lm.get("bars") or []
        if len(bars) >= 2:
            half = (bars[-1] - bars[0]) / (len(bars) - 1) / 2
            for name, v in (("from", a_s), ("to", b_s)):
                near = min(bars, key=lambda t: abs(t - float(v)))
                if abs(near - float(v)) <= half:
                    snapped[name] = (float(v), near)
            a_s = snapped.get("from", (a_s, a_s))[1]
            b_s = snapped.get("to", (b_s, b_s))[1]
    res = ar.extend_piece(src, out, a_s, b_s, times)
    rec = (read_json(core.artifact_path(kit.run, kit.video, "music"), {}) or {}).get("tracks", {}).get(core._pkey(src))
    if rec:
        core.record_media(kit.run, kit.video, "music", [{**{k: v for k, v in rec.items() if k not in ("made_at", "file_sha256")},
                                                         "out": str(out), "derived_from": str(src),
                                                         "derivation": {"extended": {k: res[k] for k in (
                                                             "repeat_s", "times", "repeats_start_s", "added_s",
                                                             "cross_s")}, "why": why}}])
    return {"ok": True, **res, **({"snapped_to_bars": snapped} if snapped else {}), "recorded": bool(rec),
            **({} if rec else {"note": "the piece has no music record: the longer one has none either"})}


class Sound:
    """The film's beds and single sounds, each placed on a spoken word, then levelled and baked by bed-levels.

        so = Sound(kit)
        so.bed("wind", wind_file, 0.0, kit.shots["S004"]["start_s"] + 1.0, 20, "the wind the block is open to",
               kind="ambience")
        so.fx("winch", "winch.mp3", kit.pause(31)["silence_from_s"] - 3.4, 9, "the windlass lowering the bucket")
        so.plans(); so.bake()

    under: dB under the voice it is baked to sit at, read by its basis: a bed by its body (its loudness over the stretch
    it plays), a single sound by its loudest moment (fx: basis "loudest"), so a sharp hit lands where it is asked.
    words: how far under the words said over it the sound may come at the closest (bed-levels holds the copy down there
    and nowhere else); False, with words_why, for a sound meant to lead over the words; left out, it follows from
    under (manual 05). lift: bed-levels' own (rises where nobody speaks). kind: "music" (the default) or what else the
    bed is ("ambience": an air, a held tone, a room); it goes into the plan, and the sound standard (manual 05) starts
    music at least 19 dB under the voice and whole, any other bed at least 15. high_cut / low_cut: an EQ in Hz the copy
    is read and baked through (a director's choice: a harsh top, a rumble; music goes in whole). bands: the speech-band
    step-back under the words. A bed that is not music gets it where it needs it; True asks for it on a single sound
    that is a continuous noise under the words (a rustle, a scratch; never a hit); False keeps a bed whose brightness is
    the point; a number or [1-4 kHz, 4-8 kHz] sets its own targets. standard_why: why a plan departs from the standard.
    Each placement of a single sound is its own copy, held down under its own words. A bought or generated sound is
    looked at before it is placed, and sound-review then measures what really plays."""

    def __init__(self, kit, music_dir=None, sfx_dir=None):
        self.kit, self.beds, self.sounds, self.bare_spans = kit, [], [], []
        self.music, self.sfx = Path(music_dir or kit.edit / "music"), Path(sfx_dir or kit.sfx)

    def bare(self, a, b, why):
        """A stretch the film plays without music on purpose (a dry line, a punchline left alone, the narration-only
        passage before a reveal), with what the silence does there. Music carries most of a film (manual 05); the score
        map and the sound review show each long stretch without music with this reason, or with none."""
        core = _core()
        a, b = round(float(a), 2), round(float(b), 2)
        if b <= a:
            raise KitError(f"bare: {a} s to {b} s is not a stretch")
        if core.n_words(why) < core.MIN_NOTE_WORDS:
            raise KitError("bare: why says what the silence does there that music would not (a few words)")
        self.bare_spans.append({"from_s": a, "to_s": b, "why": str(why).strip()})

    def W(self, line, phrase=None, end=False, rev=False):
        return round(self.kit.word_time(line, phrase, end, rev), 2)

    def S(self, sid, end=False):
        return self.kit.shots[sid]["end_s" if end else "start_s"]

    def bed(self, i, file, at, end, under, why, src=0.0, fade_in=0.6, fade_out=1.2, kind="music", lift=None,
            words=None, words_why=None, basis=None, high_cut=None, low_cut=None, bands=None, standard_why=None,
            land=None, end_on=None, stretch_why=None, pitch=None, curve=None, motif=None, moves=None):
        """A bed from `at` to `end` on the film's clock, from `src` seconds into its file; or placed by its own
        moments (music_look): land=(piece_s, film_s) plays the piece's moment piece_s at film_s (a phrase's first note
        on a word); end_on=(piece_s, film_s) puts a later moment on its mark (a phrase's end on a punchline). With
        both, the piece is stretched between them (Rubber Band, its pitch kept), by at most 6 % unless stretch_why
        says why. pitch: semitones up or down. curve: "equal_power" for both fades (cross sets it on a handover).
        motif: the theme it carries (a name the score map follows). moves: rises and dips (bed-levels' own)."""
        tempo = 1.0
        if land is not None or end_on is not None:
            src, tempo = self.placement(i, file, at, end, land, end_on, stretch_why)
        self.beds.append({"id": i, "file": str(file), "at": round(at, 2), "end": round(end, 2), "under": under,
                          "why": why, "src": round(float(src), 3), "fade_in": fade_in, "fade_out": fade_out,
                          "kind": kind, "lift": lift, "words": words, "words_why": words_why, "basis": basis,
                          "high_cut": high_cut, "low_cut": low_cut, "bands": bands, "standard_why": standard_why,
                          "tempo": tempo, "stretch_why": stretch_why, "pitch": pitch, "curve_in": curve,
                          "curve_out": curve, "motif": motif, "moves": moves,
                          "land": list(land) if land is not None else None,
                          "end_on": list(end_on) if end_on is not None else None})

    @staticmethod
    def placement(i, file, at, end, land=None, end_on=None, stretch_why=None):
        """(src, tempo) for a bed placed by its own moments: land and/or end_on, each (piece_s, film_s). Refused, with
        how far the file reaches, when the file cannot cover the cue from `at` to `end`."""
        core = _core()
        at, end = float(at), float(end)
        if land is not None and end_on is not None:
            (u0, f0), (u1, f1) = (float(x) for x in land), (float(x) for x in end_on)
            if f1 <= f0 or u1 <= u0:
                raise KitError(f"{i}: end_on comes after land, in the piece and in the film")
            tempo = (u1 - u0) / (f1 - f0)
            why = core.n_words(stretch_why) >= core.MIN_NOTE_WORDS
            if abs(tempo - 1) > core.STRETCH_LIMIT or (abs(tempo - 1) > core.STRETCH_MAX and not why):
                raise KitError(f"{i}: landing {u0:g} s on {f0:g} s and {u1:g} s on {f1:g} s stretches the piece by "
                               f"{abs(tempo - 1) * 100:.1f} % (it plays {u1 - u0:.2f} s of itself in {f1 - f0:.2f} s): "
                               f"more than {core.STRETCH_MAX * 100:.0f} % needs stretch_why, more than "
                               f"{core.STRETCH_LIMIT * 100:.0f} % never. Land one point and let the other fall, or "
                               "use another stretch of the piece")
            u, f = u0, f0
        else:
            tempo = 1.0
            u, f = (float(x) for x in (land if land is not None else end_on))
        src = u - (f - at) * tempo
        secs = media_seconds(file)
        name = Path(str(file)).name
        if src < -0.005:
            raise KitError(f"{i}: playing {name}'s {u:g} s at {f:g} s of the film starts it {-src:.2f} s before the file "
                           f"begins: the cue can enter at {at - src / tempo:.2f} s at the earliest, or land another "
                           "moment")
        reach = src + (end - at) * tempo
        if reach > secs + 0.005:
            raise KitError(f"{i}: {name} ends at {secs:.2f} s of its own clock, which plays at "
                           f"{at + (secs - src) / tempo:.2f} s of the film; the cue asks to end at {end:.2f} s (end "
                           "it there, land another moment, or extend the piece)")
        return max(0.0, src), round(tempo, 5)

    def cross(self, a, b):
        """A handover between two beds that overlap: the first fades out and the second fades in over the whole
        overlap, both on an equal-power curve, so the sum keeps its level while one piece gives way to the other.
        Returns the overlap in seconds."""
        A = next((x for x in self.beds if x["id"] == a), None)
        B = next((x for x in self.beds if x["id"] == b), None)
        if A is None or B is None:
            raise KitError(f"cross: no bed {a if A is None else b}")
        over = round(A["end"] - B["at"], 2)
        if over <= 0 or B["at"] < A["at"]:
            raise KitError(f"cross: {a} ends at {A['end']} s and {b} starts at {B['at']} s: a cross needs the second "
                           "to start while the first still plays")
        A["fade_out"], A["curve_out"] = over, "equal_power"
        B["fade_in"], B["curve_in"] = over, "equal_power"
        return over

    def fx(self, i, name, at, under, purpose, dur=None, fade_out=0.0, words=None, words_why=None, basis="loudest",
           high_cut=None, low_cut=None, bands=None, standard_why=None, src=0.0, fade_in=0.0, motif=None):
        """A single sound at `at`: a bought or made effect, or (src, dur) a short stretch of a piece of music used as
        punctuation (a note caught on a word), its motif named."""
        f = Path(name)
        file = f if f.is_absolute() else (self.sfx / name)
        if src and dur and float(src) + float(dur) > media_seconds(file) + 0.005:
            raise KitError(f"{i}: {file.name} holds {media_seconds(file):.2f} s; {src:g} s on for {dur:g} s is past its end")
        self.sounds.append({"id": i, "file": str(file), "at": round(at, 2),
                            "under": under, "purpose": purpose, "dur": dur, "fade_out": fade_out, "words": words,
                            "words_why": words_why, "basis": basis, "high_cut": high_cut, "low_cut": low_cut,
                            "bands": bands, "standard_why": standard_why, "src": float(src or 0.0),
                            "fade_in": fade_in, "motif": motif})

    @staticmethod
    def _levels_of(x, tr):
        """A placement's basis, how it sits under the words, its EQ, its step-back and any departure from the sound
        standard, as bed-levels reads them."""
        if x.get("basis"):
            tr["basis"] = x["basis"]
        if x.get("words") is False:
            tr["under_words_db"], tr["under_words_why"] = False, x.get("words_why")
        elif x.get("words") is not None:
            tr["under_words_db"] = x["words"]
        for key, field in (("high_cut", "high_cut_hz"), ("low_cut", "low_cut_hz"), ("bands", "bands"),
                           ("standard_why", "standard_why")):
            if x.get(key) is not None:
                tr[field] = x[key]
        return tr

    def plan_docs(self):
        narr = (self.kit.edit_plan.get("narration_for_edit") or {}).get("file")
        beds = {"narration": narr, "tracks": []}
        for b in self.beds:
            tr = {"id": b["id"], "file": b["file"], "under_speech_db": b["under"], "why": b["why"],
                  "src_start": b["src"], "dur": round(b["end"] - b["at"], 2), "fade_in": b["fade_in"],
                  "fade_out": b["fade_out"], "at": b["at"], "kind": b["kind"]}
            if b["lift"]:
                tr["lift"] = b["lift"]
            if b.get("moves"):
                tr["moves"] = b["moves"]
            if abs(float(b.get("tempo") or 1.0) - 1.0) >= 1e-4:
                tr["tempo"] = b["tempo"]
            for key, field in (("stretch_why", "stretch_why"), ("pitch", "pitch_semitones"), ("motif", "motif"),
                               ("land", "land"), ("end_on", "end_on")):
                if b.get(key):
                    tr[field] = b[key]
            for key, field in (("curve_in", "fade_in_curve"), ("curve_out", "fade_out_curve")):
                if b.get(key) not in (None, "linear"):
                    tr[field] = b[key]
            beds["tracks"].append(self._levels_of(b, tr))
        # One copy per placement: a copy is held down under the words said over it, and those are another placement's
        # words wherever else the same sound is placed (2026-11-30).
        sfx = {"narration": narr, "tracks": []}
        for f in self.sounds:
            tr = {"id": f["id"], "file": f["file"], "under_speech_db": f["under"], "why": f["purpose"], "at": f["at"]}
            if f["dur"] or f.get("src"):
                tr.update(src_start=f.get("src") or 0.0, fade_out=f["fade_out"])
                if f["dur"]:
                    tr["dur"] = f["dur"]
            if f.get("fade_in"):
                tr["fade_in"] = f["fade_in"]
            if f.get("motif"):
                tr["motif"] = f["motif"]
            sfx["tracks"].append(self._levels_of(f, tr))
            f["baked_as"] = f["id"]
        return beds, sfx

    def plans(self):
        beds, sfx = self.plan_docs()
        write_json(self.kit.edit / "bed-plan.json", beds)
        write_json(self.kit.edit / "sfx-plan.json", sfx)
        return beds, sfx

    def _levels(self, plan, bake, out):
        r = subprocess.run([sys.executable, "-X", "utf8", str(SCRIPTS / "static_core.py"), "bed-levels", "--plan",
                            str(plan), "--bake", str(bake), "--out", str(out), "--run", str(self.kit.run), "--video",
                            str(self.kit.video)], capture_output=True, text=True, encoding="utf-8", errors="replace")
        try:
            return json.loads(r.stdout[r.stdout.index("{"):])
        except ValueError:
            raise KitError("bed-levels: " + (r.stdout + r.stderr)[-1500:])

    def bake(self, say=print):
        """bed-levels for both plans, then sound-placements.json (what the project is built from)."""
        self.plans()
        e = self.kit.edit
        a = self._levels(e / "bed-plan.json", self.music / "baked", e / "bed-levels.json")
        b = self._levels(e / "sfx-plan.json", self.sfx / "baked", e / "sfx-levels.json")
        for ans in (a, b):
            if ans.get("issues") or ans.get("error"):
                say("ISSUES", json.dumps(ans.get("issues") or ans.get("error"), ensure_ascii=False)[:1500])
        baked = {t["id"]: t for t in (a.get("tracks") or []) + (b.get("tracks") or [])}
        # the edit's clock these seconds were read from: capcut-build refuses them once a hold or a shot has moved
        ep = self.kit.edit_plan or {}
        out = {"placed_on_edit": {"timing_sha256": _core().edit_timing_sha(ep), "edit_duration_s": ep.get("edit_duration_s"),
                                  "edit_plan_made_at": ep.get("made_at")}, "beds": [], "sfx": []}
        for x in self.beds:
            out["beds"].append({"id": x["id"], "file": baked[x["id"]]["baked"]["file"], "at": x["at"], "end": x["end"],
                                "beats": self.kit.beats_of(x["at"], x["end"]), "kind": x["kind"], "why": x["why"],
                                "score": self._score_of(x, baked[x["id"]])})
        for f in self.sounds:
            file = baked[f["baked_as"]]["baked"]["file"]
            out["sfx"].append({"id": f["id"], "file": file, "at": f["at"],
                               "beats": self.kit.beats_of(f["at"], f["at"] + media_seconds(file)),
                               "purpose": f["purpose"], "score": self._score_of(f, baked[f["baked_as"]])})
        if self.bare_spans:
            out["bare"] = sorted(self.bare_spans, key=lambda x: x["from_s"])
        write_json(e / "sound-placements.json", out)
        return out

    @staticmethod
    def _score_of(x, row):
        """What the score map needs of a placement beside its baked copy: its source, where in it the copy starts,
        how fast it plays, its pitch, its fades and their curves, its moves and the theme it carries. Kept apart from
        the keys the project is built from (a copy's own src_start and fades are CapCut's, and stay 0)."""
        b = row.get("baked") or {}
        moves = [{"by_db": m["by_db"], "windows": m["windows"], **({"why": m["why"]} if m.get("why") else {})}
                 for m in ((row.get("moves") or {}).get("moves") or [])]
        lift = {k: row["lift"][k] for k in ("by_db", "windows") if k in row["lift"]} if row.get("lift") else None
        return {k: v for k, v in {
            "source": x["file"], "source_start_s": float(x.get("src") or 0.0),
            "tempo": float(x.get("tempo") or 1.0), "pitch_semitones": x.get("pitch") or 0,
            "fade_in_s": b.get("fade_in_s"), "fade_out_s": b.get("fade_out_s"),
            "fade_in_curve": b.get("fade_in_curve"), "fade_out_curve": b.get("fade_out_curve"),
            "moves": moves or None, "lift": lift, "motif": x.get("motif"), "land": x.get("land"),
            "end_on": x.get("end_on")}.items() if v is not None}


# ------------------------------------------------------------------------------------------------ looking at the export
def frames(kit, film, out_prefix, items):
    """Contact sheets of frames from the exported film: items are "S001" (near the shot's end), "S001:0.5" (that
    far through it) or "@12.3" (a second). Nine frames a sheet. For looking at what changed after a revision."""
    from PIL import Image, ImageDraw, ImageFont
    out_prefix = Path(out_prefix)
    tmp = out_prefix.parent / "frames-tmp"
    tmp.mkdir(parents=True, exist_ok=True)
    try:
        font = ImageFont.truetype("arialbd.ttf", 18)
    except OSError:
        font = ImageFont.load_default()
    cells = []
    for it in items:
        sid, _, fr = it.partition(":")
        if sid.startswith("@"):
            t = float(sid[1:])
            lab = f"{t:.1f}s"
        else:
            if sid not in kit.shots:
                raise KitError(f"{sid}: not a shot of the edit plan")
            s = kit.shots[sid]
            t = s["start_s"] + (s["end_s"] - s["start_s"]) * float(fr or 0.88)
            lab = f"{sid} {t:.1f}s"
        f = tmp / f"{lab.replace(' ', '_')}.jpg"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.3f}", "-i", str(film), "-frames:v", "1", "-vf",
                        "scale=640:360", "-q:v", "3", str(f)], check=True)
        im = Image.open(f).convert("RGB")
        d = ImageDraw.Draw(im)
        d.rectangle([0, 0, 150, 22], fill=(0, 0, 0))
        d.text((4, 1), lab, fill=(255, 235, 60), font=font)
        cells.append(im)
    made = []
    for n in range(0, len(cells), 9):
        part = cells[n:n + 9]
        sheet = Image.new("RGB", (1920, 360 * ((len(part) + 2) // 3)), (20, 20, 20))
        for i, im in enumerate(part):
            sheet.paste(im, ((i % 3) * 640, (i // 3) * 360))
        p = f"{out_prefix}-{n // 9 + 1:02d}.jpg"
        sheet.save(p, quality=84)
        made.append(p)
    return made


def edges(kit, film):
    """Shots whose still shows its own border in the exported frame: a pale band at an edge that stops, or a drawn
    line along it. {shot: ["bottom:paper12", "left:line@2"]}. Places to look, never a verdict: snow, a white floor
    or a dark thing at the edge read the same, and each one named is looked at (frames)."""
    import numpy as np
    from PIL import Image
    tmp = kit.edit / "edges-tmp.png"

    def side_rows(a, side, n=18):
        if side == "top":
            return [a[i, ::4] for i in range(n)]
        if side == "bottom":
            return [a[-1 - i, ::4] for i in range(n)]
        if side == "left":
            return [a[::4, i] for i in range(n)]
        return [a[::4, -1 - i] for i in range(n)]

    found = {}
    try:
        for s in kit.edit_plan["shots"]:
            for fr in (0.08, 0.92):
                t = s["start_s"] + (s["end_s"] - s["start_s"]) * fr
                subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.3f}", "-i", str(film), "-frames:v", "1",
                                str(tmp)], check=True)
                a = np.asarray(Image.open(tmp).convert("RGB")).astype(int)
                for side in ("top", "bottom", "left", "right"):
                    rows = side_rows(a, side)
                    dark = [float((r.sum(axis=1) < 160).mean()) for r in rows]
                    pale = [float(((r[:, 0] > 205) & (r[:, 1] > 198) & (r[:, 2] > 180)
                                   & (r.max(axis=1) - r.min(axis=1) < 40)).mean()) for r in rows]
                    line = next((i for i, d in enumerate(dark[:12]) if d >= 0.6), None)
                    # a drawn line is thin: the dark stops within a few rows. A dark picture at the edge (a night
                    # street, a shaft) goes on being dark and is not a line.
                    thin = line is not None and any(d < 0.3 for d in dark[line + 1:line + 7])
                    if thin and (line == 0 or max(pale[:line]) >= 0.8 or line <= 3):
                        found.setdefault(s["id"], set()).add(f"{side}:line@{line}")
                    elif pale[0] >= 0.9 and min(pale[8:]) < 0.35:
                        k = next(i for i, p in enumerate(pale) if p < 0.5)
                        found.setdefault(s["id"], set()).add(f"{side}:paper{k}")
    finally:
        if tmp.exists():
            tmp.unlink()
    return {k: sorted(v) for k, v in found.items()}


# ------------------------------------------------------------------------------------------------ proving a stretch
ANIMATIC_NOT_SHOWN = ("the camera moves on the stills", "the drawn overlays", "captions", "single sounds and ambience",
                      "the joins CapCut makes between pictures")


def _video_worker():
    if str(SCRIPTS) not in sys.path:
        sys.path.insert(0, str(SCRIPTS))
    import video_worker
    return video_worker


def opening_rows(kit, seconds, tmpdir, start_s=0.0):
    """A stretch of the film as shots on one clock, with the sound that clock belongs to: `seconds` of it, from the cut
    at or before start_s (the opening when start_s is 0).

    Once the edit is timed (retime-shots) the times are the edit plan's and the sound is the narration the project
    carries, holds included. Before that, each cut sits in the gap the measured voice leaves between two shots' lines
    (line-times.json: the first recorded part is enough), on the recorded parts joined in order, and no hold is
    inserted. -> (rows [{id, start_s, end_s}], basis, {line: (start, end)} on that clock, the sound file)."""
    sc = _core()
    seconds, start_s = float(seconds), max(0.0, float(start_s))
    until = start_s + seconds
    if kit.shots:
        basis = "the edit plan (retime-shots): the film's own times, its held silences included"
        rows = [{"id": s["id"], "start_s": float(s["start_s"]), "end_s": float(s["end_s"])}
                for s in sorted(kit.shots.values(), key=lambda x: float(x["start_s"]))]
        named = str((kit.edit_plan.get("narration_for_edit") or {}).get("file") or "narration.wav")
        # a run that was copied or moved still names the narration where it was made: the file of that name here first
        nar = kit.audio / Path(named).name
        nar = nar if nar.is_file() else Path(named)
        lines = kit.lines if (kit.audio / "line-times.json").is_file() else {}
        clock = {lid: (kit.edit_t(float(r["start_s"])), kit.edit_t(float(r["end_s"])))
                 for lid, r in lines.items() if r.get("start_s") is not None and r.get("end_s") is not None}
    else:
        basis = ("the measured lines of the recorded parts (narration-measure): each cut in the gap the voice leaves; "
                 "no held silence is inserted before the edit is timed")
        if not (kit.audio / "line-times.json").is_file() or not (kit.vis / "shot-plan.json").is_file():
            return [], basis, {}, None
        script = read_json(kit.plans / "script.json")
        text = {str(ln.get("id") or f"L{i + 1:03d}"): str(ln.get("text") or "") for i, ln in enumerate(script.get("lines") or [])}
        order, lang = list(text), str(script.get("language") or "en")

        def row(lid):
            r = kit.lines.get(str(lid))
            return r if r and r.get("start_s") is not None and r.get("end_s") is not None else None
        plan = read_json(kit.vis / "shot-plan.json")["shots"]
        rows, start = [], 0.0
        for k, s in enumerate(plan):
            last = row(s.get("line_end"))
            if last is None or start >= until:
                break
            nxt, end = (plan[k + 1] if k + 1 < len(plan) else None), None
            if nxt is not None and nxt.get("start_word") is not None and row(nxt.get("line_start")):
                # the next shot cuts in on a word inside a line (manual 04)
                c = sc.word_cut_s(row(nxt["line_start"]), text.get(str(nxt["line_start"]), ""), nxt["start_word"], lang)
                end = c["cut_s"] if c else None
            if end is None:
                i = order.index(str(s["line_end"])) if str(s["line_end"]) in order else -1
                after = row(order[i + 1]) if 0 <= i < len(order) - 1 else None
                span = last.get("gap_span_s") if last.get("gap_basis") == "audio" else None
                if span and last.get("gap_insert_at_s") is not None:
                    end = float(last["gap_insert_at_s"])
                elif span:
                    end = (float(span[0]) + float(span[1])) / 2
                elif after:
                    end = (float(last["end_s"]) + float(after["start_s"])) / 2
                else:
                    end = float(last["end_s"]) + 0.3        # the last recorded line: a breath after it
            if end - start >= 2 / kit.fps:
                rows.append({"id": s["id"], "start_s": round(start, 3), "end_s": round(end, 3)})
            start = end
        clock = {lid: (float(r["start_s"]), float(r["end_s"])) for lid, r in kit.lines.items()
                 if r.get("start_s") is not None and r.get("end_s") is not None}
        nar = _recorded_narration(kit, tmpdir) if rows else None
    rows = [r for r in rows if r["end_s"] > start_s + 1e-6]
    if rows:
        t0 = rows[0]["start_s"]
        rows = [dict(r, end_s=min(r["end_s"], t0 + seconds)) for r in rows if r["start_s"] < t0 + seconds - 1e-6]
    return rows, basis, clock, nar


def _recorded_narration(kit, tmpdir):
    """The recorded narration on line-times' clock at full quality: narration.wav once it is complete, else the
    recorded parts joined in order (as narration-measure joins them). None when nothing is recorded."""
    if (kit.audio / "narration.wav").is_file() and read_json(kit.audio / "line-times.json", {}).get("complete"):
        return kit.audio / "narration.wav"
    chunks = sorted(read_json(kit.audio / "manifest.json", {}).get("chunks") or [], key=lambda c: c.get("id") or 0)
    files = [kit.audio / str(c.get("file")) for c in chunks if c.get("file") and (kit.audio / str(c["file"])).is_file()]
    if not files:
        return None
    out = Path(tmpdir) / "narration-parts.wav"
    cmd = ["ffmpeg", "-v", "error", "-y"]
    for f in files:
        cmd += ["-i", str(f)]
    cmd += ["-filter_complex", "".join(f"[{i}:a]" for i in range(len(files))) + f"concat=n={len(files)}:v=0:a=1[a]",
            "-map", "[a]", "-ac", "1", "-ar", "48000", "-c:a", "pcm_s16le", str(out)]
    subprocess.run(cmd, check=True)
    return out


def _said_between(kit, clock, a, b, on_edit_clock):
    """The script's words spoken from a to b on the animatic's clock (placed by the narration's timed words)."""
    out = []
    for lid in sorted(clock, key=lambda x: clock[x][0]):
        la, lb = clock[lid]
        if lb <= a or la >= b:
            continue
        words = kit.text.get(lid) or []
        # a word the transcript could not time has no entry of its own: the timed ones place the line's words
        wt = [x for x in (kit.lines.get(lid) or {}).get("word_times") or [] if x and x[0] is not None]
        for j, w in enumerate(words):
            if wt:
                t = float(wt[min(len(wt) - 1, round(j * (len(wt) - 1) / max(1, len(words) - 1)))][0])
                t = kit.edit_t(t) if on_edit_clock else t
            else:
                t = la + (lb - la) * j / max(1, len(words))
            if a <= t < b:
                out.append(w)
    return " ".join(out)


def _animatic_sheets(kit, av, film, rows, clock, t0, total, out_dir, step_s, on_edit_clock, tmpdir):
    """Watch sheets of the animatic: a frame from the middle of every step_s seconds, the shot it belongs to (and
    whether it is a still, a clip or a picture not made yet) and the words said in those seconds. Twelve a sheet."""
    from PIL import Image, ImageDraw
    tw, th, cap, cols, per = 480, 270, 62, 4, 12
    f_lab, f_txt = av._font(15), av._font(13)
    tiles, t = [], 0.0
    while t < total - 0.05:
        mid = min(t + step_s / 2, total - 0.05)
        jpg = Path(tmpdir) / f"w{len(tiles):04d}.jpg"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{mid:.3f}", "-i", str(film), "-frames:v", "1", "-vf",
                        f"scale={tw}:{th}", "-q:v", "4", str(jpg)], check=True)
        r = next((x for x in rows if x["start_s"] <= t0 + mid < x["end_s"]), rows[-1])
        tiles.append((t, jpg, f'{av._mmss(t0 + t)}  {r["id"]}  {r["medium"]}',
                      _said_between(kit, clock, t0 + t, t0 + t + step_s, on_edit_clock),
                      any(t0 + t <= x["start_s"] < t0 + t + step_s for x in rows[1:])))
        t += step_s
    made = []
    for n in range(0, len(tiles), per):
        part = tiles[n:n + per]
        sheet = Image.new("RGB", (cols * tw, 30 + math.ceil(len(part) / cols) * (th + cap)), (18, 18, 18))
        d = ImageDraw.Draw(sheet)
        d.text((8, 6), f"animatic, {av._mmss(t0 + part[0][0])} to {av._mmss(t0 + min(total, part[-1][0] + step_s))}: a frame "
                       f"every {step_s:g} s (a proof, not the film; a bar on top marks a cut in those seconds)",
               fill=(235, 235, 235), font=f_lab)
        for j, (_, jpg, lab, said, cut) in enumerate(part):
            x, y = (j % cols) * tw, 30 + (j // cols) * (th + cap)
            with Image.open(jpg) as im:
                sheet.paste(im.convert("RGB"), (x, y))
            if cut:
                d.rectangle([x, y, x + tw - 1, y + 3], fill=(255, 210, 90))
            d.text((x + 4, y + th + 2), lab, fill=(255, 210, 90), font=f_lab)
            for i, ln in enumerate(av._wrap(said, 66, 2)):
                d.text((x + 4, y + th + 22 + i * 17), ln, fill=(205, 205, 205), font=f_txt)
        p = Path(out_dir) / f"animatic-{n // per + 1:02d}.jpg"
        sheet.save(p, quality=85)
        made.append(str(p))
    return made


def animatic(kit, seconds=75.0, out_dir=None, bed=None, bed_under_db=18.0, size=(960, 540), step_s=3.0, start_s=0.0):
    """A stretch of the film (the opening, unless start_s names another) as a small local preview for the director: the
    real narration over each shot's real picture (its still, or its take when the shot moves and has one) on the
    measured times, with a bed when one is named, and its watch sheets. Written under RUN/workbench/animatic/video-NN/.
    It proves look, rhythm and motion while a change still costs a few pictures; it is never a deliverable and never
    shown as the film."""
    import tempfile
    from PIL import Image, ImageDraw
    sc = _core()
    av = sc._av()
    out_dir = Path(out_dir or kit.run / "workbench" / "animatic" / f"video-{kit.video:02d}")
    out_dir.mkdir(parents=True, exist_ok=True)
    w, h = int(size[0]), int(size[1])
    fps = kit.fps
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        rows, basis, clock, nar = opening_rows(kit, seconds, td, start_s)
        if not rows or nar is None or not Path(nar).is_file():
            raise KitError("nothing to show yet: an animatic needs the shot plan and the first narration part recorded "
                           "and measured (narration-measure)")
        if len(rows) > 200:
            raise KitError(f"{len(rows)} pictures are more than one preview holds: prove a shorter stretch (--seconds, --from)")
        on_edit = bool(kit.shots)
        t0 = rows[0]["start_s"]
        clips = Clips(kit)
        recs = clips.records() if clips.shots() else {}
        vw = _video_worker() if any(recs.values()) else None
        ins, filt, f0 = [], [], 0
        for i, r in enumerate(rows):
            sid = r["id"]
            f1 = max(f0 + 2, int(round((r["end_s"] - t0) * fps)))
            nf, d = f1 - f0, (f1 - f0) / fps
            r["start_s"], r["end_s"] = round(t0 + f0 / fps, 3), round(t0 + f1 / fps, 3)
            f0 = f1
            shot, rec = kit.plan.get(sid) or {}, recs.get(sid)
            still = kit.still_path(sid) if sid in kit.plan else None
            if rec and Path(str(rec.get("raw") or "")).is_file():
                m = shot.get("motion") or {}
                lead = min(float(m.get("lead_hold_s") or 0), max(0.0, d - 2 / fps))
                cf = vw.conform(rec["raw"], td / f"{sid}.mp4", w, h, d, lead_hold_s=lead, handle_s=0.0, crf=20, finish=0,
                                skip_frames=vw.settle_frames(str(rec.get("mode") or "i2v")))
                r.update({"medium": "clip", "motion_s": cf["motion_s"], "tail_hold_s": cf["tail_hold_s"]})
                ins += ["-i", str(td / f"{sid}.mp4")]
            else:
                if still is not None and still.is_file():
                    r["medium"], pic = "still", still
                    if sid in recs:
                        r["note"] = "a shot that moves whose take is not made yet: its still is shown"
                else:
                    r["medium"], pic = "not made yet", td / f"{sid}.png"
                    card = Image.new("RGB", (w, h), (46, 46, 50))
                    dr = ImageDraw.Draw(card)
                    dr.text((40, h // 2 - 60), f"{sid}: picture not made yet", fill=(235, 235, 235), font=av._font(34))
                    for j, ln in enumerate(av._wrap(str(shot.get("new_thing") or ""), 70, 3)):
                        dr.text((40, h // 2 + j * 30), ln, fill=(190, 190, 190), font=av._font(22))
                    card.save(pic)
                ins += ["-loop", "1", "-framerate", str(fps), "-t", f"{d + 0.2:.3f}", "-i", str(pic)]
            filt.append(f"[{i}:v]scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},setsar=1,fps={fps},"
                        f"format=yuv420p,trim=end_frame={nf},setpts=PTS-STARTPTS[v{i}]")
        total, n = f0 / fps, len(rows)
        ins += ["-i", str(nar)]
        af = (f"[{n}:a]aresample=48000,atrim=start={t0:.3f}:end={t0 + total:.3f},asetpts=PTS-STARTPTS,"
              f"apad=whole_dur={total:.3f}[nar]")
        bed_doc = None
        if bed:
            bed = Path(bed)
            if not bed.is_file():
                raise KitError(f"the bed is not a file: {bed}")
            import statistics
            a0, a1 = int(t0 * av.SR), int((t0 + total) * av.SR)
            lv_n = av.level_frames(av._load_mono(av.extract_audio(nar, td / "nar16.wav"))[a0:a1])
            lv_b = av.level_frames(av._load_mono(av.extract_audio(bed, td / "bed16.wav"))[:int(total * av.SR)])
            speech, typical = av.speech_level(lv_n), statistics.median(float(x) for x in lv_b)
            gain = round((speech - float(bed_under_db)) - typical, 1)
            ins += ["-i", str(bed)]
            af += (f";[{n + 1}:a]aresample=48000,atrim=0:{total:.3f},asetpts=PTS-STARTPTS,volume={gain}dB,"
                   f"afade=t=out:st={max(0.0, total - 1.5):.2f}:d=1.5[bed];[nar][bed]amix=inputs=2:normalize=0:duration=first[a]")
            bed_doc = {"file": str(bed), "gain_db": gain, "under_the_voice_db": float(bed_under_db),
                       "how": "the bed's median level set that many dB under the voice's speech level; from the bed's start"}
        else:
            af += ";[nar]anull[a]"
        film = out_dir / "animatic.mp4"
        graph = td / "graph.txt"            # in a file: a long stretch has more pictures than a command line holds
        graph.write_text(";".join(filt) + ";" + "".join(f"[v{i}]" for i in range(n)) + f"concat=n={n}:v=1:a=0[v];" + af,
                         encoding="utf-8")
        p = subprocess.run(["ffmpeg", "-v", "error", "-y", *ins, "-/filter_complex", str(graph), "-map", "[v]", "-map", "[a]",
                            "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p", "-r", str(fps),
                            "-c:a", "aac", "-b:a", "128k", "-t", f"{total:.3f}", "-movflags", "+faststart", str(film)],
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        if p.returncode or not film.is_file():
            raise KitError("the animatic was not rendered: " + (p.stderr or "")[-400:])
        sheets = _animatic_sheets(kit, av, film, rows, clock, t0, total, out_dir, float(step_s), on_edit, td)
    lens = [r["end_s"] - r["start_s"] for r in rows]
    moving = sum(float(r.get("motion_s") or 0) for r in rows)
    doc = {"ok": True, "film": str(film), "sheets": sheets, "from_s": round(t0, 2), "seconds": round(total, 2), "basis": basis,
           "pictures": n, "cuts_per_minute": round((n - 1) / (total / 60), 1) if total > 0 else None,
           "longest_picture_s": round(max(lens), 1), "shortest_picture_s": round(min(lens), 1),
           "moving_s": round(moving, 1), "moving_share": round(moving / total, 2) if total > 0 else None,
           "not_made_yet": [r["id"] for r in rows if r["medium"] == "not made yet"], "bed": bed_doc, "shots": rows,
           "not_shown": list(ANIMATIC_NOT_SHOWN) + ([] if on_edit else ["held silences (decided after the whole narration)"]),
           "reading": "Read the sheets as the stretch a stranger gets. Does the first picture earn the click? Does "
                      "something new arrive when the words turn? Does each shot that moves show what it was chosen for, "
                      "and does a still beside it hold its own? What fails here is changed now, for the cost of a few "
                      "pictures. Nobody has watched or heard this file: the sheets show frames, not playback.",
           "made_at": time.strftime("%Y-%m-%dT%H:%M:%S")}
    write_json(out_dir / "animatic.json", doc)
    return doc


# ------------------------------------------------------------------------------------------------ the pictures alone
def picture_read(kit, film=None, out_dir=None):
    """A packet for ONE fresh reader who sees only the film's pictures, in order, with the second each appears: no words,
    no sound, no plan. What they understand, where they lose the thread and which pictures they would not miss is
    evidence of what the pictures carry by themselves (manual 06). Before the export the pictures are the stills (a shot
    that moves: the middle frame of its take); with `film`, the frame the export shows in the middle of each shot. The
    packet goes in a new folder outside the run, like every reader's; its answers are the director's to weigh."""
    import tempfile
    import uuid
    from PIL import Image, ImageDraw
    sc = _core()
    av = sc._av()
    plan = read_json(kit.vis / "shot-plan.json")["shots"]
    timed = kit.shots
    rows = []
    for s in plan:
        sid = s["id"]
        t = timed.get(sid) or {}
        a, b = t.get("start_s", s.get("start_s")), t.get("end_s", s.get("end_s"))
        if a is None or b is None:
            continue
        rows.append({"id": sid, "start_s": float(a), "end_s": float(b),
                     "moves": str(s.get("medium") or "").strip().lower() == "clip"})
    if not rows:
        raise KitError("no shot has its times yet: the shot plan gives them, and retime-shots the real ones")
    if film and not Path(film).is_file():
        raise KitError(f"not a file: {film}")
    out_dir = Path(out_dir) if out_dir else Path(tempfile.gettempdir()) / "static-studio-reads" / uuid.uuid4().hex[:16]
    out_dir.mkdir(parents=True, exist_ok=True)
    tw, th, cap, cols, per = 480, 270, 26, 4, 12
    font = av._font(15)
    recs = Clips(kit).records() if any(r["moves"] for r in rows) else {}
    tiles, missing = [], []
    with tempfile.TemporaryDirectory() as td:
        for k, r in enumerate(rows, 1):
            jpg, src, at = Path(td) / f"p{k:04d}.jpg", None, None
            if film:
                src, at = Path(film), (r["start_s"] + r["end_s"]) / 2
            else:
                rec = recs.get(r["id"]) or {}
                raw = Path(str(rec.get("raw") or ""))
                if r["moves"] and rec.get("raw") and raw.is_file():
                    src, at = raw, max(0.0, media_seconds(raw) / 2)
                elif kit.still_path(r["id"]).is_file():
                    src = kit.still_path(r["id"])
            if src is None:
                missing.append(r["id"])
                im = Image.new("RGB", (tw, th), (46, 46, 50))
                ImageDraw.Draw(im).text((16, th // 2 - 10), "picture not made yet", fill=(200, 200, 200), font=font)
            else:
                subprocess.run(["ffmpeg", "-v", "error", "-y", *(["-ss", f"{at:.3f}"] if at is not None else []), "-i", str(src),
                                "-frames:v", "1", "-vf", f"scale={tw}:{th}:force_original_aspect_ratio=increase,crop={tw}:{th}",
                                "-q:v", "4", str(jpg)], check=True)
                with Image.open(jpg) as f:
                    im = f.convert("RGB")
            tiles.append((k, r, im))
        sheets = []
        for n in range(0, len(tiles), per):
            part = tiles[n:n + per]
            sheet = Image.new("RGB", (cols * tw, math.ceil(len(part) / cols) * (th + cap)), (18, 18, 18))
            d = ImageDraw.Draw(sheet)
            for j, (k, r, im) in enumerate(part):
                x, y = (j % cols) * tw, (j // cols) * (th + cap)
                sheet.paste(im, (x, y))
                d.text((x + 4, y + th + 4), f"{k}   {av._mmss(r['start_s'])}   on screen {r['end_s'] - r['start_s']:.0f} s"
                       + ("   (this picture moves)" if r["moves"] else ""), fill=(255, 210, 90), font=font)
            p = out_dir / f"pictures-{n // per + 1:02d}.jpg"
            sheet.save(p, quality=86)
            sheets.append(str(p))
    brief = (STUDIO / "reference" / "templates" / "picture-read-brief.md").read_text(encoding="utf-8")
    answers = out_dir / "answers.json"
    packet = out_dir / "packet.md"
    packet.write_text(brief.replace("{{SHEETS}}", "\n".join(f"- `{s}`" for s in sheets))
                      .replace("{{COUNT}}", str(len(rows))).replace("{{OUT}}", str(answers))
                      .replace("{{LENGTH}}", av._mmss(rows[-1]["end_s"]))
                      .replace("{{VIEWER}}", _core().viewer_block(kit.run)), encoding="utf-8", newline="")
    return {"ok": True, "packet": str(packet), "answers": str(answers), "sheets": sheets, "pictures": len(rows),
            "viewer": str(_core().niche_viewer(kit.run)[1] or "none written (02: the viewer paragraph of the niche)"),
            "from": "the exported film" if film else "the stills and the takes (before the export)", "not_made_yet": missing,
            "spawn": f'one fresh agent of type static-cold-reader whose whole prompt is: Read only {packet} and follow it exactly.',
            "note": "The reader sees pictures and times only. What they say is evidence for the picture plan, never a "
                    "verdict and never a gate; keep a copy of the answers in RUN/workbench/ when you use them."}


# ------------------------------------------------------------------------------------------------ the shelf
SHELF_TILES = {"list": (168, 94), "feed": (336, 189)}   # a phone's suggested-list tile and its home-feed tile, in CSS px
SHELF_STANCE = ("**Your stance.** You watch YouTube out of general curiosity, and you have never gone looking for any "
                "of the subjects below.")
SHELF_BOLD = ("arialbd.ttf", "segoeuib.ttf", "DejaVuSans-Bold.ttf", "LiberationSans-Bold.ttf", "arial.ttf")


def _shelf_font(size, bold=False):
    from PIL import ImageFont
    for name in (SHELF_BOLD if bold else ("arial.ttf", "segoeui.ttf", "DejaVuSans.ttf", "LiberationSans-Regular.ttf")):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def _shelf_thumb(item, base):
    """One item's thumbnail as a 16:9 picture: its file, cropped to the frame. `words`, when the item gives them, are
    drawn on it: a mock of our own thumbnail's lettering, so that it meets its neighbours as it would be published (the
    real thumbnail is made at the end, manual 03)."""
    from PIL import Image, ImageDraw, ImageOps
    p = Path(str(item.get("image") or ""))
    p = p if p.is_absolute() else Path(base) / p
    if not p.is_file():
        raise KitError(f"shelf item {item.get('id')}: no picture at {p}")
    with Image.open(p) as f:
        im = ImageOps.fit(f.convert("RGB"), (1280, 720), Image.LANCZOS)
    words = [w.strip() for w in re.split(r"[|\n]", str(item.get("words") or "")) if w.strip()]
    if words:
        size = int(720 * float(item.get("words_size") or 0.16))
        font = _shelf_font(size, bold=True)
        x, y = (list(item.get("words_at") or []) + [0.04, 0.05])[:2] if item.get("words_at") else (0.04, 0.05)
        d = ImageDraw.Draw(im)
        for k, w in enumerate(words):
            d.text((int(1280 * float(x)), int(720 * float(y)) + int(k * size * 1.08)), w, font=font,
                   fill=str(item.get("words_color") or "#FFFFFF"), stroke_width=max(2, size // 11),
                   stroke_fill=str(item.get("words_edge") or "#000000"))
    return im


def _shelf_wrap(text, font, width, lines):
    rows, cur = [], ""
    for w in str(text).split():
        t = (cur + " " + w).strip()
        if font.getlength(t) <= width or not cur:
            cur = t
        else:
            rows.append(cur)
            cur = w
    rows.append(cur)
    if len(rows) > lines:
        rows = rows[:lines]
        while rows[-1] and font.getlength(rows[-1] + "…") > width:
            rows[-1] = rows[-1][:-1]
        rows[-1] = rows[-1].rstrip() + "…"
    return rows


def _shelf_sheet(entries, kind, out):
    """A sheet of thumbnails at the size a phone shows them: `list` (the small tile beside its title, as in a list of
    suggestions) or `feed` (the tile with its title under it, as on the home page). entries: [(label, title, picture)]."""
    from PIL import Image, ImageDraw
    tw, th = SHELF_TILES[kind]
    bg, ink, dim = (15, 15, 15), (241, 241, 241), (170, 170, 170)
    if kind == "list":
        cols, textw, gap, rowh = 2, 250, 14, th + 14
        cellw = tw + 10 + textw + gap
        font, lab = _shelf_font(15, bold=True), _shelf_font(13)
        rows = math.ceil(len(entries) / cols)
        sheet = Image.new("RGB", (cols * cellw + gap, rows * rowh + gap), bg)
        d = ImageDraw.Draw(sheet)
        for j, (label, title, im) in enumerate(entries):
            x, y = gap + (j % cols) * cellw, gap + (j // cols) * rowh
            sheet.paste(im.resize((tw, th), Image.LANCZOS), (x, y))
            d.text((x + tw + 10, y), str(label), fill=dim, font=lab)
            for k, row in enumerate(_shelf_wrap(title, font, textw, 3)):
                d.text((x + tw + 10, y + 18 + k * 19), row, fill=ink, font=font)
    else:
        cols, gap, cap = 3, 16, 76
        font, lab = _shelf_font(17, bold=True), _shelf_font(13)
        rows = math.ceil(len(entries) / cols)
        sheet = Image.new("RGB", (cols * (tw + gap) + gap, rows * (th + cap) + gap), bg)
        d = ImageDraw.Draw(sheet)
        for j, (label, title, im) in enumerate(entries):
            x, y = gap + (j % cols) * (tw + gap), gap + (j // cols) * (th + cap)
            sheet.paste(im.resize((tw, th), Image.LANCZOS), (x, y))
            d.text((x, y + th + 4), str(label), fill=dim, font=lab)
            off = max(26, int(lab.getlength(str(label))) + 8)   # a long label never runs into the title
            for k, row in enumerate(_shelf_wrap(title, font, tw - off, 3)):
                d.text((x + off, y + th + 4 + k * 21), row, fill=ink, font=font)
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out, quality=92)
    return str(out)


def shelf_make(kit, items_file, say=print, python_cmd=None, root=None):
    """Our own promise pictures for the shelf, drawn before any direction exists. Every item of ours that carries a
    `prompt` and has no picture yet is made by the image worker (purpose "promise": words checked, kept in the run,
    never the film's thumbnail), one picture per worker run inside the memory guard, at 1280x720. The lettering is not
    drawn by the image model: the shelf mocks it on from the item's `words`."""
    doc = read_json(items_file)
    base = Path(items_file).resolve().parent
    jobs = kit.run / "workbench" / "shelf" / "jobs"
    python_cmd, root = python_cmd or IMAGE_PYTHON, root or IMAGE_ROOT
    made, failed, there = [], [], []
    for x in doc.get("items") or []:
        if not (isinstance(x, dict) and x.get("ours") and str(x.get("prompt") or "").strip()):
            continue
        out = Path(str(x.get("image") or f"{x.get('id')}.png"))
        out = out if out.is_absolute() else base / out
        if out.is_file():
            there.append(str(x.get("id")))
            continue
        if kit.run.resolve() not in out.resolve().parents:
            raise KitError(f"shelf item {x.get('id')}: a promise picture is kept inside the run, not at {out}")
        jobs.mkdir(parents=True, exist_ok=True)
        out.parent.mkdir(parents=True, exist_ok=True)
        jf = jobs / f"promise-{x.get('id')}.json"
        write_json(jf, {"op": "generate", "run": str(kit.run), "video": kit.video, "purpose": "promise", "alpha": 16,
                        "images": [{"prompt": str(x["prompt"]).strip(), "out": str(out), "width": 1280, "height": 720,
                                    "seed": int(x.get("seed") or 7), "steps": 16, "upsample": bool(x.get("upsample", True)),
                                    "on_caption_refused": "draw_request", "refs": []}]})
        env = dict(os.environ, AWL_IMAGE_ROOT=root, AWL_IMAGE_PYTHON=python_cmd, PYTHONIOENCODING="utf-8")
        t0 = time.time()
        pr = subprocess.run(["cmd", "/c", python_cmd, str(SCRIPTS / "image_worker.py"), str(jf)], capture_output=True,
                            text=True, encoding="utf-8", errors="replace", env=env)
        res = _last_json(pr.stdout or "") or {}
        ok = bool(res.get("ok")) and out.is_file()
        rec = {"id": str(x.get("id")), "ok": ok, "seconds": round(time.time() - t0, 1), "picture": str(out)}
        if not ok:
            got = res.get("images") or res.get("results") or [{}]
            rec.update(error=res.get("error") or (got[0] or {}).get("error"), issues=res.get("issues") or (got[0] or {}).get("issues"),
                       stderr_tail=(pr.stderr or "")[-300:])
        (made if ok else failed).append(rec)
        say(json.dumps(rec, ensure_ascii=False)[:600], flush=True)
    return {"ok": not failed, "made": made, "failed": failed, "already_there": there}


THUMB_MAX_BYTES = 2_000_000   # YouTube's limit for a thumbnail file


def thumbnail(kit, image, words=None, name="thumbnail", words_at=None, words_size=None, words_color=None,
              words_edge=None):
    """The finished thumbnail (manual 03): a picture of this run, lettered the way the shelf mocked it, so the picture
    looked at among its neighbours at phone size is the one that is published. Written to RUN/80-deliverables/
    video-NN/thumbnail/ as NAME.jpg (1280x720, under YouTube's 2 MB) and NAME.png, with NAME.json: the picture it was
    made from (its sha256) and the words. The lettering is drawn here, never by the image model; a picture that says it
    alone has none. Another NAME makes an alternative (for YouTube's own thumbnail test, where the channel has it). Like
    every picture, it is looked at (static_core content-review --pictures) before release-check --thumbnail names it."""
    src = Path(str(image)).resolve()
    if not src.is_file():
        raise KitError(f"thumbnail: no picture at {src}")
    if kit.run.resolve() not in src.parents:
        raise KitError(f"thumbnail: the picture is one of this run's (made with the image worker, purpose "
                       f"thumbnail), not {src}")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", str(name)) or str(name).lower().endswith((".jpg", ".png")):
        raise KitError(f"thumbnail: --name is a plain file name without its extension, not {name!r}")
    item = {"id": name, "image": str(src), "words": words or None}
    for key, val in (("words_at", words_at), ("words_size", words_size), ("words_color", words_color),
                     ("words_edge", words_edge)):
        if val is not None:
            item[key] = val
    im = _shelf_thumb(item, src.parent)
    home = kit.run / "80-deliverables" / f"video-{kit.video:02d}" / "thumbnail"
    home.mkdir(parents=True, exist_ok=True)
    jpg, png = home / f"{name}.jpg", home / f"{name}.png"
    im.save(png)
    for q in (92, 88, 84, 80, 75, 70, 60):
        im.save(jpg, quality=q, optimize=True)
        if jpg.stat().st_size < THUMB_MAX_BYTES:
            break
    if jpg.stat().st_size >= THUMB_MAX_BYTES:
        raise KitError(f"thumbnail: {jpg.name} stays over 2 MB even at quality 60")
    rec = {"picture": str(src), "picture_sha256": _file_sha(src),
           "words": [w.strip() for w in re.split(r"[|\n]", str(words or "")) if w.strip()],
           "words_at": item.get("words_at"), "words_size": item.get("words_size"), "size": list(im.size),
           "jpg": str(jpg), "jpg_bytes": jpg.stat().st_size, "jpg_sha256": _file_sha(jpg), "png": str(png),
           "made_at": time.strftime("%Y-%m-%dT%H:%M:%S")}
    write_json(home / f"{name}.json", rec)
    return {"ok": True, **rec,
            "next": f"look at {jpg.name} whole and record it with the pictures (static_core.py content-review "
                    f"--pictures), put it back on the shelf beside the finished film, then name it to release-check "
                    f"--thumbnail"}


def look_trials(kit, items_file, say=print, python_cmd=None, root=None, width=None, height=None):
    """Candidate looks tried on real pictures before the look is locked (manual 04). The file holds
    {"items": [{id, prompt, look?, upsample?, seed?, refs?}]}: one picture each, in the director's own words (a place, a
    diagram drawn straight from its prompt with "upsample": false, a hand). Each is made by the image worker (purpose
    "look_trial": words checked, kept in the run, never a shot of the film), one picture per worker run inside the
    memory guard, at the film's still size, under RUN/60-visuals/video-NN/look-trials/. A picture already there is not
    drawn again. The director then gets them all on one sheet, a row for each `look` the items name, so the same
    subject is seen across the looks at a glance. Which look serves the film is the director's call."""
    doc = read_json(items_file)
    if not (width and height):
        width, height = _stills_size(kit.run)
    home = kit.vis / "look-trials"
    python_cmd, root = python_cmd or IMAGE_PYTHON, root or IMAGE_ROOT
    items = [x for x in doc.get("items") or [] if isinstance(x, dict) and str(x.get("id") or "").strip()]
    if not items or len({str(x["id"]) for x in items}) != len(items):
        raise KitError("look trials: items [{id, prompt, look?}], each with an id of its own")
    made, failed, there = [], [], []
    for x in items:
        out = home / f"{x['id']}.png"
        if out.is_file():
            there.append(str(x["id"]))
            continue
        if not str(x.get("prompt") or "").strip():
            raise KitError(f"look trial {x['id']}: no prompt")
        (home / "jobs").mkdir(parents=True, exist_ok=True)
        jf = write_json(home / "jobs" / f"{x['id']}.json",
                        {"op": "generate", "run": str(kit.run), "video": kit.video, "purpose": "look_trial", "alpha": 16,
                         "images": [{"prompt": str(x["prompt"]).strip(), "out": str(out), "width": int(width),
                                     "height": int(height), "seed": int(x.get("seed") or 7), "steps": 16,
                                     "upsample": bool(x.get("upsample", True)), "on_caption_refused": "draw_request",
                                     "refs": [str(r) for r in x.get("refs") or []]}]})
        env = dict(os.environ, AWL_IMAGE_ROOT=root, AWL_IMAGE_PYTHON=python_cmd, PYTHONIOENCODING="utf-8")
        t0 = time.time()
        pr = subprocess.run(["cmd", "/c", python_cmd, str(SCRIPTS / "image_worker.py"), str(jf)], capture_output=True,
                            text=True, encoding="utf-8", errors="replace", env=env)
        res = _last_json(pr.stdout or "") or {}
        ok = bool(res.get("ok")) and out.is_file()
        rec = {"id": str(x["id"]), "ok": ok, "seconds": round(time.time() - t0, 1), "picture": str(out)}
        if not ok:
            got = res.get("images") or res.get("results") or [{}]
            rec.update(error=res.get("error") or (got[0] or {}).get("error"), issues=res.get("issues") or (got[0] or {}).get("issues"),
                       stderr_tail=(pr.stderr or "")[-300:])
        (made if ok else failed).append(rec)
        say(json.dumps(rec, ensure_ascii=False)[:600], flush=True)
    # one sheet: a row for each look, in the order the items give them
    from PIL import Image, ImageDraw
    rows = {}
    for x in items:
        if (home / f"{x['id']}.png").is_file():
            rows.setdefault(str(x.get("look") or ""), []).append(x)
    sheet = None
    if rows:
        tw = 640
        th = round(tw * height / width)
        cols, lab = max(len(v) for v in rows.values()), 26
        im = Image.new("RGB", (cols * tw, len(rows) * (th + lab)), (24, 24, 24))
        dr, font = ImageDraw.Draw(im), _shelf_font(16, bold=True)
        for r, (look, xs) in enumerate(rows.items()):
            for c, x in enumerate(xs):
                with Image.open(home / f"{x['id']}.png") as pic:
                    im.paste(pic.convert("RGB").resize((tw, th)), (c * tw, r * (th + lab) + lab))
                dr.text((c * tw + 8, r * (th + lab) + 4), " ".join(s for s in (look, str(x["id"])) if s), font=font,
                        fill=(235, 235, 235))
        sheet = home / "look-trials.jpg"
        im.save(sheet, quality=90)
    return {"ok": not failed, "made": made, "failed": failed, "already_there": there, "sheet": str(sheet) if sheet else None,
            "folder": str(home)}


def shelf(kit, items_file, name="shelf", seed=11, out_dir=None):
    """Titles and thumbnails as a viewer meets them: ours among real neighbours, as pictures, at the sizes a phone shows.

    The items file is the director's: {"items": [{"id", "title", "image", "ours": true|false, "words"?}], "stances":
    [{"id", "text"}]}. `image` is a real thumbnail on disk (a reference's own, beside its video) or a picture made for
    this film; `words` are lettering to mock onto ours. The director gets two sheets in the run (RUN/workbench/shelf/
    NAME): look at them first, because a thumbnail that does not read at this size is known before anyone is asked.
    Each stance gets a packet of its own outside the run, with the items in an order of its own and no word of which
    are ours. Readers here are agents, never an audience: what they say is evidence for the director, never a vote."""
    import random
    import tempfile
    import uuid
    doc = read_json(items_file)
    items = [dict(x) for x in (doc.get("items") or []) if isinstance(x, dict)]
    ids = [str(x.get("id") or "").strip() for x in items]
    if len(items) < 2 or "" in ids or len(set(ids)) != len(ids):
        raise KitError("a shelf holds two or more items, each with an id of its own")
    for x in items:
        if not str(x.get("title") or "").strip():
            raise KitError(f"shelf item {x.get('id')}: no title")
    base = Path(items_file).resolve().parent
    thumbs = {str(x["id"]): _shelf_thumb(x, base) for x in items}
    home = kit.run / "workbench" / "shelf" / name
    home.mkdir(parents=True, exist_ok=True)
    own = [(f"{x['id']}{'  (ours)' if x.get('ours') else ''}", x["title"], thumbs[str(x["id"])]) for x in items]
    sheets = {k: _shelf_sheet(own, k, home / f"shelf-{k}.jpg") for k in SHELF_TILES}
    for x in items:
        if x.get("ours"):
            thumbs[str(x["id"])].save(home / f"ours-{x['id']}.jpg", quality=92)
    stances = [s for s in (doc.get("stances") or []) if isinstance(s, dict) and str(s.get("text") or "").strip()] \
        or [{"id": "viewer", "text": SHELF_STANCE}]
    root = Path(out_dir) if out_dir else Path(tempfile.gettempdir()) / "static-studio-reads" / uuid.uuid4().hex[:16]
    brief = (STUDIO / "reference" / "templates" / "shelf-packet.md").read_text(encoding="utf-8")
    readers = []
    for k, st in enumerate(stances, 1):
        order = items[:]
        random.Random(int(seed) * 1000 + k).shuffle(order)
        rdir = root / f"reader-{k}"
        entries = [(f"{n}.", x["title"], thumbs[str(x["id"])]) for n, x in enumerate(order, 1)]
        small = _shelf_sheet(entries, "list", rdir / "shelf-list.jpg")
        feed = _shelf_sheet(entries, "feed", rdir / "shelf-feed.jpg")
        shown = (f"Look first at this sheet, where the pictures have the size they have in a list while you scroll: "
                 f"`{small}`\nThen at this one, the size they have on a phone's home page: `{feed}`\n\n"
                 "The titles, by number (the same numbers as on the sheets):\n\n"
                 + "\n".join(f"{n}. **{x['title']}**" for n, x in enumerate(order, 1)))
        answer = rdir / "answer.json"
        packet = rdir / "packet.md"
        packet.write_text(brief.replace("{{STANCE}}", str(st["text"]).strip()).replace("{{SHELF}}", shown)
                          .replace("{{OUT}}", str(answer)).replace("{{VIEWER}}", _core().viewer_block(kit.run)),
                          encoding="utf-8", newline="")
        readers.append({"n": k, "stance": str(st.get("id") or k), "order": [str(x["id"]) for x in order],
                        "packet": str(packet), "answer": str(answer)})
    write_json(home / "key.json", {"name": name, "video": kit.video,
                                   "items": [{"id": str(x["id"]), "title": x["title"], "ours": bool(x.get("ours")),
                                                           "image": str(x.get("image")), "words": x.get("words")}
                                                          for x in items], "readers": readers,
                                   "made_at": time.strftime("%Y-%m-%dT%H:%M:%S")})
    return {"ok": True, "look_first": sheets, "key": str(home / "key.json"),
            "readers": [{"stance": r["stance"], "packet": r["packet"]} for r in readers],
            "neighbours": sum(1 for x in items if not x.get("ours")),
            "viewer": str(_core().niche_viewer(kit.run)[1] or "none written (02: the viewer paragraph of the niche)"),
            "spawn": "for each packet, one fresh agent of type static-cold-reader whose whole prompt is: "
                     "Read only <packet> and follow it exactly.",
            "then": f"director_kit.py shelf --run RUN --video {kit.video} --name {name} --collect",
            "note": "Look at the two sheets yourself before any reader does. The readers are agents, not an audience: "
                    "what they say is evidence, never a vote, and nothing here says how a real viewer clicks."}


def shelf_collect(kit, name="shelf"):
    """The readers' answers, turned back from each reader's numbers into the items' ids and kept in the run."""
    home = kit.run / "workbench" / "shelf" / name
    key = read_json(home / "key.json")
    rows = {x["id"]: {"title": x["title"], "ours": x["ours"], "clicked": {}, "scrolled_past": [], "strongest_for": [],
                      "weakest_for": [], "said": {}} for x in key["items"]}
    missing = []
    for r in key["readers"]:
        p = Path(r["answer"])
        kept = home / f"answer-reader-{r['n']}.json"
        if p.is_file():
            kept.write_text(p.read_text(encoding="utf-8"), encoding="utf-8", newline="")
        if not kept.is_file():
            missing.append(r["stance"])
            continue
        ans, order = read_json(kept), r["order"]

        def item(n):
            try:
                return rows[order[int(n) - 1]] if 1 <= int(n) <= len(order) else None
            except (TypeError, ValueError):
                return None
        for rank, n in enumerate(ans.get("would_click") or [], 1):
            if item(n):
                item(n)["clicked"][r["stance"]] = rank
        for n in ans.get("would_scroll_past") or []:
            if item(n):
                item(n)["scrolled_past"].append(r["stance"])
        for field, to in (("strongest_promise", "strongest_for"), ("weakest_promise", "weakest_for")):
            if item(ans.get(field)):
                item(ans.get(field))[to].append(r["stance"])
        for it in ans.get("per_item") or []:
            if isinstance(it, dict) and item(it.get("n")):
                item(it.get("n"))["said"][r["stance"]] = {k: it.get(k) for k in ("picture", "expects", "pull", "regret")
                                                           if it.get(k)}
        for field, of in (("why", "strongest_promise"), ("why_weakest", "weakest_promise")):
            if ans.get(field) and item(ans.get(of)):
                item(ans.get(of))["said"].setdefault(r["stance"], {})[field] = ans[field]
    out = write_json(home / "result.json", {"name": name, "readers": [r["stance"] for r in key["readers"]],
                                            "not_answered": missing, "items": rows,
                                            "what_this_is": "what agents given a stance said; not an audience, not a vote"})
    return {"ok": True, "result": str(out), "not_answered": missing,
            "ours": {k: {"title": v["title"], "clicked": v["clicked"], "scrolled_past": v["scrolled_past"],
                         "strongest_for": v["strongest_for"], "weakest_for": v["weakest_for"]}
                     for k, v in rows.items() if v["ours"]},
            "note": "Read what each one expected and what would make them regret the click: that is what the title and "
                    "the picture must be rewritten from, and what the film must then deliver."}


# ------------------------------------------------------------------------------------------------ the paper cut
PAPER_STANCE = ("**Your stance.** You clicked on this video out of curiosity. You know nothing special about its subject, "
                "you owe it nothing, and you can leave whenever you like.")


def _paper_rows(kit):
    """The draft as a viewer would get it, stretch by stretch: each beat with the clock it starts at (from the words
    at the script's pace, planned silences added), the words heard, what is on screen and what is heard under them."""
    script = read_json(kit.plans / "script.json")
    beats = read_json(kit.plans / "beat-map.json").get("beats") or []
    lines = [x for x in script.get("lines") or [] if isinstance(x, dict) and x.get("id")]
    if not lines or not beats:
        raise KitError("the paper cut is made from a written draft: script.json with its lines and beat-map.json with its beats")
    wpm = float(script.get("pace_wpm") or 160.0)
    order = {x["id"]: k for k, x in enumerate(lines)}

    def place(v):
        # a beat names its first and last line by position (1-based, as the beat map is checked) or by line id
        if isinstance(v, int) or str(v).strip().isdigit():
            k = int(v) - 1
            return k if 0 <= k < len(lines) else None
        return order.get(str(v))

    rows, t = [], 0.0
    for n, b in enumerate(beats, 1):
        a, z = place(b.get("line_start")), place(b.get("line_end"))
        if a is None or z is None or z < a:
            raise KitError(f"beat {b.get('id')}: its line_start and line_end are not lines of the script")
        said, words, start = [], 0, t
        for x in lines[a:z + 1]:
            spoken = _spoken(x.get("text"))
            w = len(spoken.split())
            words += w
            t += w / wpm * 60.0
            hold = float(x.get("pause_total_s") or x.get("pause_after_s") or 0)
            said.append({"id": x["id"], "text": spoken,
                         **({"silence_s": hold, "silence_shows": str(x.get("pause_picture") or "").strip()} if hold else {})})
            t += hold
        rows.append({"stop": n, "beat": str(b.get("id") or n), "start_s": round(start, 1), "seconds": round(t - start, 1),
                     "words": words, "said": said, "seen": str(b.get("visual_intent") or "").strip(),
                     "sounds": str(b.get("sound_direction") or "").strip(), "key_moment": b.get("key_moment") or None,
                     "viewer_question": str(b.get("viewer_question") or "").strip() or None,
                     "experience": str(b.get("experience") or "").strip() or None})
    return rows, round(t, 1), wpm


def _paper_text(rows, title, picture, total, for_director=False, notes=None):
    def mmss(s):
        s = int(round(s))
        return f"{s // 60:02d}:{s % 60:02d}"
    out = [f"# {title}", ""]
    if picture:
        out += [f"The small picture you clicked on: {picture}", ""]
    out += [f"About {max(1, round(total / 60))} minutes. What follows is the whole video as you would get it, stretch by "
            "stretch: what is on the screen, what is heard under the voice, and the words the narrator says.", ""]
    for r in rows:
        head = f"## Stop {r['stop']}  ·  {mmss(r['start_s'])}"
        if for_director:
            head += f"  ·  {r['beat']}  ·  {r['seconds']:.0f} s, {r['words']} words" + (f"  ·  KEY: {r['key_moment']}" if r["key_moment"] else "")
        out += [head, ""]
        if for_director and (r["viewer_question"] or r["experience"]):
            out += [f"_planned: the viewer is asking \"{r['viewer_question'] or '-'}\"; by its end: {r['experience'] or '-'}_", ""]
        if for_director and (notes or {}).get(r["stop"]):
            out += [f"_names to hold: {x}_" for x in notes[r["stop"]]] + [""]
        out += [f"**On screen:** {r['seen'] or '(not decided yet)'}", ""]
        if r["sounds"]:
            out += [f"**Under the voice:** {r['sounds']}", ""]
        for x in r["said"]:
            out.append((f"`{x['id']}` " if for_director else "") + x["text"])
            if x.get("silence_s"):
                out.append(f"*(the voice stops for about {x['silence_s']:.0f} s"
                           + (f"; on screen: {x['silence_shows']}" if x.get("silence_shows") else "") + ")*")
            out.append("")
    return "\n".join(out).rstrip() + "\n"


def paper_cut(kit, stances_file=None, name="draft", out_dir=None):
    """The whole draft laid out as the viewer would get it, while every change is still free: the director's copy in
    the run (with beats, line ids, seconds and what each stretch was planned to do), and, where fresh eyes would help,
    a packet outside the run for each stance. A reader stops after each stretch and says what they are wondering and
    what it gave them; at the end, what they would tell a friend, the moment they would keep, where they would have
    left and what they wished for. The answers are about the experience, not a list of faults. Readers are agents,
    never an audience."""
    import tempfile
    import uuid
    rows, total, wpm = _paper_rows(kit)
    direction = read_json(kit.plans / "direction.json", {})
    promise = (((direction.get("subject") or {}).get("selection") or {}).get("promise") or {})
    blueprint = read_json(kit.plans / "blueprint.json", {})
    title = str(promise.get("working_title") or (blueprint.get("title_options") or [""])[0] or "Untitled").strip()
    picture = str(promise.get("thumbnail_idea") or "").strip()
    home = kit.run / "workbench" / "paper-cut" / f"video-{kit.video:02d}" / name
    home.mkdir(parents=True, exist_ok=True)
    own = home / "paper-cut.md"
    # read at the desk as the listeners will hear it (the owner, 2026-12-10: the story is made followable and compelling
    # before it reaches the relay): the names to hold on the same forecast clock, under the stretch they fall in, and
    # aim.md, what the listeners judge against
    script = read_json(kit.plans / "script.json")
    starts, where = {}, {}
    for r in rows:
        t = float(r["start_s"])
        for x in r["said"]:
            starts[x["id"]], where[x["id"]] = round(t, 1), r["stop"]
            t += len(str(x["text"]).split()) / wpm * 60.0 + float(x.get("silence_s") or 0)
    notes = {}
    for s in _core().comprehension_signals([x for x in script.get("lines") or [] if isinstance(x, dict) and x.get("id")],
                                           pace_wpm=wpm, language=script.get("language") or "en", starts=starts):
        lid = re.match(r"[^\s:-]+", s)
        notes.setdefault(where.get(lid.group() if lid else "", 0), []).append(s)
    text = _paper_text(rows, title, picture, total, for_director=True, notes=notes)
    head, _, rest = text.partition("\n## Stop 1")
    own.write_text(head.rstrip() + "\n\n" + _film_shape(kit, rows, total) + ("\n## Stop 1" + rest if rest else ""),
                   encoding="utf-8", newline="")
    aim = home / "aim.md"
    aim.write_text(_relay_aim(kit, rows, total, title)["for_director"], encoding="utf-8", newline="")
    longest = max(rows, key=lambda r: r["seconds"])
    doc = {"ok": True, "paper_cut": str(own), "aim": str(aim), "stops": len(rows), "about_s": total, "pace_wpm": wpm,
           "names_to_hold": sum(len(v) for v in notes.values()),
           "longest_stretch": {"stop": longest["stop"], "beat": longest["beat"], "seconds": longest["seconds"]},
           "key_moments": [{"stop": r["stop"], "at_s": r["start_s"], "what": r["key_moment"]} for r in rows if r["key_moment"]],
           "note": "Read it yourself first, as a stranger who owes the film nothing, and as it is heard: each stretch "
                   "once, holding only what the stretches before it leave a viewer (10 §5, \"Heard once\"), against "
                   "aim.md, what the listeners will judge it by. Stop where a viewer would: what are you wondering "
                   "here, what did this stretch give, would you miss it? Make the small touches there (a name told "
                   "again with who they are, a year said, a number given something to weigh it against, a list cut "
                   "to the one that matters, a setup planted again) before anyone else reads it. A clock made from "
                   "words and pace is a forecast, never a measurement."}
    stances = []
    if stances_file:
        stances = [s for s in (read_json(stances_file).get("stances") or []) if isinstance(s, dict) and str(s.get("text") or "").strip()]
        if not stances:
            raise KitError("the stances file names no stance: {\"stances\": [{\"id\": \"new\", \"text\": \"...\"}]}")
    if stances:
        root = Path(out_dir) if out_dir else Path(tempfile.gettempdir()) / "static-studio-reads" / uuid.uuid4().hex[:16]
        brief = (STUDIO / "reference" / "templates" / "paper-cut-brief.md").read_text(encoding="utf-8")
        text = _paper_text(rows, title, picture, total)
        readers = []
        for k, st in enumerate(stances, 1):
            rdir = root / f"reader-{k}"
            rdir.mkdir(parents=True, exist_ok=True)
            paper, answer, packet = rdir / "video.md", rdir / "answer.json", rdir / "packet.md"
            paper.write_text(text, encoding="utf-8", newline="")
            packet.write_text(brief.replace("{{STANCE}}", str(st["text"]).strip()).replace("{{PAPER}}", str(paper))
                              .replace("{{STOPS}}", str(len(rows))).replace("{{OUT}}", str(answer))
                              .replace("{{VIEWER}}", _core().viewer_block(kit.run)), encoding="utf-8", newline="")
            readers.append({"n": k, "stance": str(st.get("id") or k), "packet": str(packet), "answer": str(answer)})
        write_json(home / "key.json", {"name": name, "stops": [{"stop": r["stop"], "beat": r["beat"], "start_s": r["start_s"],
                                                               "lines": [x["id"] for x in r["said"]]} for r in rows],
                                       "readers": readers, "made_at": time.strftime("%Y-%m-%dT%H:%M:%S")})
        doc.update({"readers": [{"stance": r["stance"], "packet": r["packet"]} for r in readers],
                    "viewer": str(_core().niche_viewer(kit.run)[1] or "none written (02: the viewer paragraph of the niche)"),
                    "spawn": "for each packet, one fresh agent of type static-cold-reader whose whole prompt is: "
                             "Read only <packet> and follow it exactly.",
                    "then": f"director_kit.py paper-cut --run RUN --video {kit.video} --name {name} --collect"})
    return doc


def paper_cut_collect(kit, name="draft"):
    """The readers' traces brought back into the run and set side by side, stretch by stretch (trace.md)."""
    home = kit.run / "workbench" / "paper-cut" / f"video-{kit.video:02d}" / name
    key = read_json(home / "key.json")
    stops = {int(s["stop"]): {"beat": s["beat"], "start_s": s["start_s"], "lines": s["lines"], "readers": {}} for s in key["stops"]}
    whole, missing = {}, []
    for r in key["readers"]:
        p, kept = Path(r["answer"]), home / f"answer-reader-{r['n']}.json"
        if p.is_file():
            kept.write_text(p.read_text(encoding="utf-8"), encoding="utf-8", newline="")
        if not kept.is_file():
            missing.append(r["stance"])
            continue
        ans = read_json(kept)
        for s in ans.get("stops") or []:
            try:
                n = int(s.get("stop"))
            except (TypeError, ValueError, AttributeError):
                continue
            if n in stops:
                stops[n]["readers"][r["stance"]] = {k: s.get(k) for k in ("wondering", "got", "drift", "lost") if s.get(k)}
        whole[r["stance"]] = {k: ans.get(k) for k in ("title_delivered", "title_why", "one_video", "to_a_friend",
                                                       "best_moment", "would_skip", "left_at", "why", "wished_for")
                              if ans.get(k) is not None}
    out = write_json(home / "result.json", {"name": name, "not_answered": missing, "whole": whole, "stops": stops,
                                            "what_this_is": "what agents given a stance said of a written draft; not an "
                                                            "audience, and nobody heard or saw anything"})
    # The whole comes first, and in it what the title led each reader to expect: a draft that is another video than
    # the one its title promises is the first thing to know, before any stretch is tuned (a film's two readers both
    # answered "partly" at the foot of a long page, and the draft went on as it was).
    md = [f"# The paper cut, as its readers lived it ({name})", "",
          "Agents given a stance, reading a written draft: evidence for the director, never an audience and never a vote.", "",
          "## The whole, first", ""]
    for stance, v in whole.items():
        md += [f"**{stance}**", ""] + [f"- {k}: {json.dumps(val, ensure_ascii=False) if not isinstance(val, str) else val}"
                                       for k, val in v.items()] + [""]
    for n in sorted(stops):
        s = stops[n]
        md += [f"## Stop {n}  ·  {int(s['start_s']) // 60:02d}:{int(s['start_s']) % 60:02d}  ·  {s['beat']}  ·  "
               f"{s['lines'][0]}-{s['lines'][-1]}", ""]
        for stance, v in s["readers"].items():
            md.append(f"- **{stance}** " + "  ".join(f"*{k}:* {v[k]}" for k in ("wondering", "got", "drift", "lost") if v.get(k)))
        md.append("")
    (home / "trace.md").write_text("\n".join(md), encoding="utf-8", newline="")
    left = {st: v.get("left_at") for st, v in whole.items()}
    return {"ok": True, "trace": str(home / "trace.md"), "result": str(out), "not_answered": missing,
            "title_delivered": {st: v.get("title_delivered") for st, v in whole.items()},
            "one_video": {st: v.get("one_video") for st, v in whole.items()}, "left_at": left,
            "note": "Start with the whole: what the title led each reader to expect and whether they got that video, and "
                    "whether it stayed one video to its end. A reader who got another video than the one promised has "
                    "found a question about the promise or the premise, not a line to mend. Then read the trace down the "
                    "page: where nobody was wondering anything, where two of them drifted at the same sentence, what they "
                    "wished for. What they wished for is material to write; cure a sag at its cause (10 §4), and keep "
                    "what they enjoyed."}


# ------------------------------------------------------------------------------------------------ the listening relay
# The owner, 2026-12-10, after getting lost in a finished film: "make the system smart enough to be able to judge and
# evaluate on its own and also able relook the context of the conversation so it won't get lost, also we need to make
# sure the script is 100% easily followable and compelling and the whole story is delivered without any missings or
# left in half or non understandable pieces or boring pieces". Every reader before this read text at its own pace,
# could look back and forgot nothing; a viewer hears each line once and keeps only what sticks. So each stretch is
# heard by a fresh agent given only what the listener before it says a viewer would still hold (memory.json), and it
# writes what it holds for the next. Where a line leans on something that memory no longer carries, the viewer is
# lost, and the relay says where and why. The judgement is the listeners' and the director's: this code lays out the
# stops, writes the packets and gathers the answers, every hand-off an md or json file.

RELAY_ACTIONS = ("revised", "owner_decision")
RELAY_STRIKES = 3          # a spot marked in this many relays goes to the owner, with its options (the owner's choice)
RELAY_STRETCH_MARKS = ("aim_missed", "would_leave")   # marks on a whole stretch, not on one line


def _paper_base(kit):
    return kit.run / "workbench" / "paper-cut" / f"video-{kit.video:02d}"


def _words_of(text):
    return " ".join(re.findall(r"[a-z0-9']+", _spoken(text).lower()))


def _relay_clock(kit, lines, pace_wpm):
    """({line id: (start_s, span_s)}, what the times are, every line measured). A line's span runs from its first word
    to the next line's first word, so the silence after it (a hold, the voice's own gap) is in it. A part still recorded
    as the script now says it gives its lines the recorded narration's own times in the edit; any other line is a
    forecast: its words at the recorded voice's pace (the script's pace before anything is recorded) and its planned
    silence, else the voice's usual gap."""
    lt = read_json(kit.audio / "line-times.json", {})
    man = read_json(kit.audio / "manifest.json", {})
    heard = set()
    for c in man.get("chunks") or []:
        try:
            lo, hi = int(c["line_start"]), int(c["line_end"])
        except (KeyError, TypeError, ValueError):
            continue
        text = "\n".join(str(x.get("text") or "").strip() for x in lines[lo - 1:hi])
        if hi <= len(lines) and hashlib.sha256(text.encode("utf-8")).hexdigest() == c.get("text_sha256"):
            heard |= {x["id"] for x in lines[lo - 1:hi]}
    marks = {}
    if heard and lt.get("lines"):
        try:
            marks = _core().edit_landmarks(kit.run, kit.video)
        except Exception:      # the edit is not laid out yet: the parts' own times are not on the film's clock
            marks = {}
    heard = {i for i in heard if (marks.get(i) or {}).get("start") is not None}
    wpm = float(lt.get("wpm") or pace_wpm) if heard else float(pace_wpm)
    gap = float(lt.get("natural_line_gap_median_s") or 0.6) if heard else 0.0
    out, t = {}, None
    for k, x in enumerate(lines):
        i = x["id"]
        nxt = lines[k + 1]["id"] if k + 1 < len(lines) else None
        if i in heard:
            m = marks[i]
            start = float(m["start"])
            end = float(marks[nxt]["start"]) if nxt in heard else float(m.get("silence_end") or m.get("end") or start)
            t = start if t is None else t
            span = max(0.0, end - start)
        else:
            t = 0.0 if t is None else t
            span = len(_spoken(x.get("text")).split()) * 60.0 / wpm + float(x.get("pause_total_s") or x.get("pause_after_s") or gap)
        out[i] = (round(t, 2), round(span, 2))
        t += span
    n = len(heard)
    basis = ("the recorded narration in the edit, its silences included" if n == len(lines) else
             f"the recorded narration for {n} of {len(lines)} lines, a forecast at {wpm:g} words a minute for the rest"
             if n else f"a forecast at the script's pace ({wpm:g} words a minute) with the planned silences")
    return out, basis, n == len(lines)


def _as_seen(text, cap=150):
    """A picture as a viewer takes it in: the thing shown, without the prompt's camera words or colour codes."""
    t = re.sub(r"\s*\(#[0-9A-Fa-f]{6}\)", "", str(text or "")).strip()
    # a drawing named by its file ("the reference drawing R05-city-plan (the city plan, placed with ...)") is what it shows
    t = re.sub(r"the reference drawing [A-Z]\d+-[\w-]+\s*\(([^,)]+)[^)]*\)", r"the drawing (\1)", t)
    # a beat named by its id ("the cross-section of B01") is one the viewer has already seen
    t = re.sub(r"\s+(?:of|from) B\d{2}\b", " from before", t)
    head, sep, rest = t.partition(":")
    if sep and len(head) < 160 and re.match(r"(seen|a view|view|close|wide|from|looking|high|low)\b", head.strip().lower()):
        t = rest.strip()
    t = re.split(r"(?<=[.;])\s", t)[0].rstrip(";")
    return t if len(t) <= cap else t[:cap].rsplit(" ", 1)[0] + "..."


def _relay_stops(kit):
    """The paper cut's stops (one per beat) on the relay's clock, with what is on screen shot by shot once the shots
    are planned, and a fingerprint of everything a stop gives the viewer (its words, silences, pictures, sounds)."""
    rows, _, wpm = _paper_rows(kit)
    lines = [x for x in read_json(kit.plans / "script.json").get("lines") or [] if isinstance(x, dict) and x.get("id")]
    clock, basis, measured = _relay_clock(kit, lines, wpm)
    shots = read_json(kit.vis / "shot-plan.json", {}).get("shots") or []
    for r in rows:
        ids = [x["id"] for x in r["said"]]
        r["start_s"], r["seconds"] = clock[ids[0]][0], round(sum(clock[i][1] for i in ids), 1)
        pics = []
        for s in shots:
            if str(s.get("beat_id")) != r["beat"]:
                continue
            what = _as_seen(s.get("frame_prompt") or s.get("new_thing"))
            over = _as_seen(s.get("diagram_or_overlay"), 120)
            # the words a drawing writes on the screen are what a viewer reads there: a name, a tag, a number
            ov = str(s.get("diagram_or_overlay") or "")
            # a quotation after "on" or "until" is when a mark comes (a cue in the narration), not what it writes
            # (a quotation opens and closes away from a word: the apostrophe of "city's" is neither)
            said_on = list(dict.fromkeys(m.group(1) for m in re.finditer(r"(?<![A-Za-z0-9])'((?:[^']|'(?=[a-z])){1,40}?)'(?![A-Za-z0-9])", ov)
                                         if not re.search(r"\b(on|at|as|until|from|with|after|before)\s*$", ov[:m.start()].lower())
                                         and not re.match(r"\s+(is|are)\s+(said|named|heard)", ov[m.end():])))
            if said_on and over:
                over += "; words on screen: " + ", ".join(f"'{w}'" for w in said_on[:8])
            pics.append({"line": str(s.get("line_start") or ""), "what": what,
                         **({"drawn": over} if over and over.lower() not in ("none", "-", "no") else {})})
        r["pictures"] = pics
        # the fingerprint is the film's own words and plan, never this page's rendering of them
        raw = [[s.get(f) for f in ("line_start", "frame_prompt", "new_thing", "diagram_or_overlay")]
               for s in shots if str(s.get("beat_id")) == r["beat"]]
        finger = json.dumps([[x["text"], x.get("silence_s", 0)] for x in r["said"]] + [r["seen"], r["sounds"], raw],
                            ensure_ascii=False)
        r["sha"] = hashlib.sha256(finger.encode("utf-8")).hexdigest()[:16]
    return rows, basis, measured


def _mmss(s):
    s = int(round(float(s)))
    return f"{s // 60:02d}:{s % 60:02d}"


def _heard_text(r, stops, total, title=None, picture=None):
    """One stop as a first-time viewer gets it: no line ids, the clock at its head, the pictures where they come."""
    wpm = r["words"] / (r["seconds"] / 60.0) if r["seconds"] else 0
    out = [f"# Stretch {r['stop']} of {stops}  ·  starts at {_mmss(r['start_s'])} of about {max(1, round(total / 60))} "
           f"minutes  ·  {r['seconds']:.0f} seconds, {r['words']} words (about {wpm:.0f} words a minute)", ""]
    if title:
        out += [f"The video is called: \"{title}\"", ""] + ([f"The small picture you clicked on: {picture}", ""] if picture else [])
    if r["sounds"]:
        out += [f"*Under the voice:* {r['sounds']}", ""]
    by_line = {}
    for p in r.get("pictures") or []:
        by_line.setdefault(p["line"], []).append(p)
    if not by_line:
        out += [f"*On screen:* {r['seen'] or '(not decided yet)'}", ""]
    for x in r["said"]:
        for p in by_line.get(x["id"], []):
            out.append(f"*[on screen: {p['what']}" + (f"; drawn or written on it: {p['drawn']}" if p.get("drawn") else "") + "]*")
        out.append(x["text"])
        if x.get("silence_s"):
            out.append(f"*(the voice stops for about {x['silence_s']:.0f} s"
                       + (f"; on screen: {x['silence_shows']}" if x.get("silence_shows") else "") + ")*")
        out.append("")
    return "\n".join(out).rstrip() + "\n"


def _relays(kit, collected_only=True):
    """Every relay of this video, oldest first: [(made_at, name, key)]."""
    base, out = _paper_base(kit), []
    if base.is_dir():
        for d in base.iterdir():
            k = read_json(d / "key.json", {}) if d.is_dir() else {}
            if k.get("kind") == "relay" and (not collected_only or (d / "result.json").is_file()):
                out.append((str(k.get("made_at") or ""), d.name, k))
    return sorted(out)


def _relay_brief(part):
    text = (STUDIO / "reference" / "templates" / "listener-brief.md").read_text(encoding="utf-8")
    listener, keeper = text.split("<!-- keeper -->")
    return (listener if part == "listener" else keeper).strip() + "\n"


def _profile_titled(text, title):
    """A profile section found by its title, whatever its number."""
    m = re.search(rf"^##\s+[^\n]*{re.escape(title)}[^\n]*\n(.*?)(?=^##\s|\Z)", str(text or ""), flags=re.M | re.S | re.I)
    return m.group(1).strip() if m else ""


def _niche_shape_doc(kit):
    """The locked niche's counted shape (static_core.py niche-shape), or {}."""
    nid = (read_json(kit.run / "20-analysis" / "niche-lock.json", {}).get("niche_id")
           or read_json(kit.run / "state.json", {}).get("selected_niche_id") or "")
    return read_json(kit.run / "20-analysis" / "niche-shapes" / f"{str(nid).strip()}.json", {}) if nid else {}


def _film_shape(kit, rows, total):
    """This draft on the niche's own measures (niche-shape.json, counted from the members' cards), on the forecast
    clock, beside the members of a similar length and the whole niche: facts set side by side, never a target (the
    owner, 2026-12-10: the system knows how much content to plan from the niche's own data, "not just suppose")."""
    import statistics
    shape = _niche_shape_doc(kit)
    acr = shape.get("across") or {}
    near = sorted((m for m in shape.get("members") or [] if m.get("minutes")),
                  key=lambda m: abs(float(m["minutes"]) - total / 60))[:3]
    secs = [float(r["seconds"]) for r in rows]
    km = [float(r["start_s"]) for r in rows if r.get("key_moment")]
    longest = max(rows, key=lambda r: r["seconds"]) if rows else None

    def niche(path):
        a = acr.get(path)
        return f"{a['low']:g} · {a['middle']:g} · {a['high']:g}" if a else "-"

    def similar(path):
        vals = []
        for m in near:
            v = m
            for k in path.split("."):
                v = v.get(k) if isinstance(v, dict) else None
            vals.append(f"{v:g}" if isinstance(v, (int, float)) else "-")
        return " · ".join(vals) or "-"

    def row(label, mine, path):
        return f"| {label} | {mine} | {similar(path)} | {niche(path)} |"
    out = ["## This draft beside its niche (counted; facts, never a target)", "",
           "| measure | this draft | members of a similar length ("
           + (" · ".join(f"{m['ref']}, {m['minutes']:g} min" for m in near) or "none") + ") | the whole niche (low · "
           "middle · high) |", "|---|---|---|---|",
           row("minutes", f"{total / 60:.1f}", "minutes"),
           row("words", sum(int(r["words"]) for r in rows), "words"),
           row("sections (its beats)", len(rows), "sections.count")]
    if secs:
        out += [row("a section's median seconds", f"{statistics.median(secs):.0f}", "sections.median_s"),
                row("the longest section, seconds", f"{longest['seconds']:.0f} (stop {longest['stop']}, {longest['beat']})",
                    "sections.longest_s")]
    out.append(row("key moments", len(km), "key_moments.count"))
    if km:
        out.append(row("the first key moment, seconds in", f"{km[0]:.0f}", "key_moments.first_at_s"))
    if len(km) > 1:
        out.append(row("the longest stretch between key moments, seconds",
                       f"{max(b - a for a, b in zip(km, km[1:])):.0f}", "key_moments.longest_between_s"))
    out += [row("a new thing about every ... seconds", "(the outline's ladder says)", "new_things.every_s"),
            row("the longest stretch without a new thing, seconds", "(the relay reports it as heard)",
                "new_things.longest_s")]
    if km:
        out.append(row("seconds after the last key moment begins (the niche: after its last payoff)",
                       f"{total - km[-1]:.0f}", "tail_after_last_payoff_s"))
    if not acr:
        out += ["", "The niche has not been counted in this run yet (static_core.py niche-shape): only the draft is "
                    "shown."]
    return "\n".join(out) + "\n"


def _no_refs(text):
    """A profile's prose as a reader takes it: without the reference ids, their times, and the [O]/[I] marks."""
    t = re.sub(r"\s*\([^()]*\bV\d{3}\b[^()]*\)", "", str(text or ""))
    t = re.sub(r"\[(?:O|I)\]\s*", "", t)
    t = re.sub(r"\bV\d{3}(?:\s+\d{1,2}:\d{2}(?:-\d{1,2}:\d{2})?)?(?:,\s*)?", "", t)
    return re.sub(r"\s+([,.;:])", r"\1", re.sub(r"\s+", " ", t)).strip()


def _profile_section(text, number):
    m = re.search(rf"^##\s+{re.escape(str(number))}\.\s[^\n]*\n(.*?)(?=^##\s|\Z)", str(text or ""), flags=re.M | re.S)
    return m.group(1).strip() if m else ""


def _relay_aim(kit, rows, total, title):
    """What the relay judges against (the owner, 2026-12-10: "the relay should have context about our niche length,
    range, preferences, audience and content and know what to ask for and what we're aiming for"), gathered from files
    every run already has; nothing is written for it and a missing source leaves its part out.
    kind: what a viewer knows before pressing play (this kind of video, from the niche's creative profile: its length,
    pace, what it gives its viewer, where it loses them; this video's promise and length), for every reader's first
    step. stops: each stretch's job from the beat map, read by its listener only after hearing it. whole: the film's
    question, ending, people and key moments, numbered, read by the keeper only after its retelling."""
    import statistics
    nid = str(read_json(kit.run / "state.json", {}).get("selected_niche_id") or "").strip().lower()
    hits = sorted((kit.run / "20-analysis" / "creative-profiles").glob(f"{nid}-*.md")) if nid else []
    prof = hits[0].read_text(encoding="utf-8") if hits else ""
    m = re.search(r"Measured minutes:(.*?)(?:\n\s*\n|\n#|\Z)", prof, flags=re.S)
    mins = [float(x) for x in re.findall(r"V\d{3}\s+(\d+(?:\.\d+)?)", m.group(1))] if m else []
    table = [[c.strip() for c in ln.strip().strip("|").split("|")] for ln in _profile_section(prof, 7).splitlines()
             if ln.strip().startswith("|")]
    head = [c.lower() for c in table[0]] if table else []
    wpm = ([float(r_[head.index("wpm")]) for r_ in table[1:] if len(r_) > head.index("wpm")
            and re.fullmatch(r"\d+(?:\.\d+)?", r_[head.index("wpm")])] if "wpm" in head else [])
    loses, on = [], False
    for ln in _profile_section(prof, 13).splitlines():
        if re.search(r"lose the viewer", ln, flags=re.I):
            on = True
            continue
        if on:
            b = re.match(r"\s{2,}-\s+(.*)", ln)
            if b:
                what = _no_refs(re.split(r"\[(?:I|O)\]", b.group(1))[0]).split(":")[0].strip().rstrip(".")
                if what:
                    loses.append(what[0].lower() + what[1:])
            elif re.match(r"-\s", ln):
                break
    gives = " ".join(s for s in re.split(r"(?<=[.!?])\s+", re.sub(r"\s*\([^()]*\bV\d{3}\b[^()]*\)", "",
                                                                  _profile_section(prof, 1)))
                     if s and not re.search(r"\bV\d{3}\b|^Members run", s))
    gives = _no_refs(gives)
    carries = _profile_titled(prof, "How much a video here carries")
    carries = _no_refs(re.split(r"\n\s*\n|\n\|", carries)[0]) if carries else ""
    bp = read_json(kit.plans / "blueprint.json", {})
    lock = read_json(kit.plans / "length-lock.json", {})
    target, rng = lock.get("target_length_s"), lock.get("expected_range_s") or []

    def mn(s):
        return str(int(round(float(s) / 60)))

    def num(x):
        return f"{x:g}"
    kind = ["## What you know before pressing play", ""]
    facts = []
    if mins:
        facts.append(f"They run {num(min(mins))} to {num(max(mins))} minutes, most about "
                     f"{num(statistics.median(mins))}")
    if wpm:
        facts.append(f"their narrators speak at about {int(min(wpm))} to {int(max(wpm))} words a minute")
    lead = "**Videos of this kind.** " + ("; ".join(facts) + ". " if facts else "") + gives
    if carries:
        lead += " How much they carry: " + carries[0].lower() + carries[1:].rstrip(".") + "."
    if loses:
        lead += " Where videos of this kind usually lose their viewer: " + "; ".join(loses) + "."
    if facts or gives or loses or carries:
        kind += [lead.strip(), ""]
    this = f"**This video.** \"{title}\", about {mn(total)} minutes long"
    if target:
        this += f" (planned at about {mn(target)}" + (f", {mn(rng[0])} to {mn(rng[1])}" if len(rng) == 2 else "") + ")"
    this += (". Its length is information, not a limit: a video this long tells what it sets out to tell, not "
             "everything there is.")
    if bp.get("audience_promise"):
        this += f" What it promises: {str(bp['audience_promise']).strip().rstrip('.')}."
    if bp.get("audience_knows"):
        knows = re.sub(r"^(?:the viewer |they |it )?knows\s+", "", str(bp["audience_knows"]).strip(), flags=re.I)
        this += f" What its viewers usually know already: {knows.rstrip('.')}."
    kind += [this, "",
             "**What you are judging.** Whether this video does what it sets out to do for this viewer, at its length: "
             "whether you can follow it by ear, whether it holds you, whether each stretch gives what it set up. Not "
             "whether it tells everything: what you would only like to know more about is curiosity, and you write it "
             "down as curiosity, never as a fault.", ""]
    beats = {str(b.get("id")): b for b in read_json(kit.plans / "beat-map.json", {}).get("beats") or [] if isinstance(b, dict)}

    def why(b):
        sig = b.get("significance") if isinstance(b.get("significance"), dict) else {}
        return str(sig.get("matters_because") or "").strip().rstrip(".")
    stops, items, whole = {}, [], ["## What this video set out to do", "",
                                   "The video's own aim, item by item. Check each against what your memory had when it "
                                   "ended, not against this page.", ""]
    for r in rows:
        b = beats.get(r["beat"]) or {}
        parts = []
        if b.get("narrative_job"):
            parts.append(f"Its job: {str(b['narrative_job']).strip().rstrip('.')}.")
        if b.get("viewer_question"):
            parts.append(f"The question a viewer carries through it: \"{str(b['viewer_question']).strip()}\"")   # 10 §4
        if b.get("experience"):
            parts.append(f"What it means you to feel: {str(b['experience']).strip().rstrip('.')}.")
        if b.get("key_moment"):
            parts.append(f"The moment it builds to: {b['key_moment']}" + (f", which matters because {why(b)}" if why(b) else "") + ".")
        stops[r["beat"]] = ("## What this stretch was there to do\n\n"
                            + (" ".join(parts) if parts else "The plan gives this stretch no job of its own beyond "
                               "carrying the story on to the next.") + "\n")

    def add(k, label, text, **kw):
        items.append({"n": len(items) + 1, "kind": k, "label": label, **kw})
        whole.append(f"{len(items)}. **{label}:** {str(text).strip()}")
    if bp.get("central_question"):
        add("question", "The question it asks", bp["central_question"])
    if bp.get("ending_payoff"):
        add("ending", "Where it means to end", bp["ending_payoff"])
    if bp.get("human_lens"):
        add("people", "The people it follows", bp["human_lens"])
    for r in rows:
        b = beats.get(r["beat"]) or {}
        if b.get("key_moment"):
            add("key_moment", f"A moment to carry out (stretch {r['stop']})",
                str(b["key_moment"]) + (f": {why(b)}" if why(b) else ""), beat=r["beat"], stop=r["stop"])
    if not items:
        whole.append("The plan names no aim beyond its title.")
    kind_md, whole_md = "\n".join(kind).rstrip() + "\n", "\n".join(whole).rstrip() + "\n"
    director = (kind_md + "\n## Each stretch's job (a listener reads its own only after hearing it)\n\n"
                + "\n".join(f"- stop {r['stop']} · {r['beat']}: " + stops[r["beat"]].split("\n\n", 1)[1].strip() for r in rows)
                + "\n\n" + whole_md.replace("## What this video set out to do", "## The film's aim (the keeper checks it after its retelling)"))
    director += "\n" + _film_shape(kit, rows, total)
    return {"kind": kind_md, "stops": stops, "whole": whole_md, "items": items, "for_director": director,
            "length": {"forecast_s": round(float(total), 1), "target_s": target, "range_s": rng or None}}


def paper_relay(kit, name="relay", from_stop=None, stance=None, out_dir=None):
    """The listening relay: one packet per stop for a fresh listener, each handed only the memory the listener before
    it wrote, and a last packet for the keeper, who retells the whole from the final memory alone. Without from_stop it
    starts at the first stop that changed since the latest collected relay, and the memory before that stop is that
    relay's (the stretches before it are the same); a first relay starts at stop 1."""
    import tempfile
    import uuid
    rows, basis, measured = _relay_stops(kit)
    home = _paper_base(kit) / name
    if (home / "key.json").is_file():
        raise KitError(f"a reading called {name} is already there: give this relay its own --name")
    prev = next((x for x in reversed(_relays(kit)) if x[1] != name), None)
    now = {str(r["stop"]): r["sha"] for r in rows}
    if prev is not None:
        pkey, phome = prev[2], _paper_base(kit) / prev[1]
        changed = [r["stop"] for r in rows if (pkey.get("stop_sha") or {}).get(str(r["stop"])) != r["sha"]]
        pans = read_json(phome / "relay-answers.json", {}).get("answers") or {}
        open_marks = [m for m in read_json(phome / "result.json", {}).get("marks") or []
                      if (pans.get(m["id"]) or {}).get("action") != "owner_decision"]
        if not changed:
            raise KitError(f"nothing a listener hears has changed since relay {prev[1]}"
                           + (f": answer its {len(open_marks)} marks with a revision first (or put a spot that failed "
                              f"{RELAY_STRIKES} times to the owner); hearing it again in place of a repair proves nothing"
                              if open_marks else ": it is clean, and the script with it"))
        first = changed[0]
        from_stop = first if from_stop is None else int(from_stop)
        if from_stop > first:
            raise KitError(f"stop {first} changed since relay {prev[1]}: the relay starts there or earlier")
        early = sorted({m["stop"] for m in open_marks if m.get("stop") and m["stop"] < from_stop})
        if early:
            raise KitError(f"stops {early} still carry marks of relay {prev[1]} with no revision: revise them (the relay "
                           "then starts at the first changed stop) or put them to the owner")
    else:
        from_stop = 1 if from_stop is None else int(from_stop)
        if from_stop != 1:
            raise KitError("no relay has been collected yet: the first one starts at stop 1")
    total = sum(r["seconds"] for r in rows)
    direction = read_json(kit.plans / "direction.json", {})
    promise = (((direction.get("subject") or {}).get("selection") or {}).get("promise") or {})
    blueprint = read_json(kit.plans / "blueprint.json", {})
    title = str(promise.get("working_title") or (blueprint.get("title_options") or [""])[0] or "Untitled").strip()
    # the picture as the viewer sees it, never the notes the director kept with it (why it was chosen, what it beat)
    picture = re.split(r"(?<=[.!?])\s+(?=[A-Z])", str(promise.get("thumbnail_idea") or "").strip())[0]
    root = Path(out_dir) if out_dir else Path(tempfile.gettempdir()) / "static-studio-reads" / uuid.uuid4().hex[:16]
    aim = _relay_aim(kit, rows, total, title)
    viewer = _core().viewer_block(kit.run)
    stance_text = str(stance or PAPER_STANCE).strip()
    brief = _relay_brief("listener")
    if from_stop > 1:
        src = _paper_base(kit) / prev[1] / f"memory-stop-{from_stop - 1:02d}.json"
        if not src.is_file():
            raise KitError(f"relay {prev[1]} kept no memory after stop {from_stop - 1}: start at stop 1")
        d = root / f"stop-{from_stop - 1:02d}"
        d.mkdir(parents=True, exist_ok=True)
        (d / "memory.json").write_text(src.read_text(encoding="utf-8"), encoding="utf-8", newline="")
    packets = []
    for r in rows[from_stop - 1:]:
        k = r["stop"]
        d = root / f"stop-{k:02d}"
        d.mkdir(parents=True, exist_ok=True)
        heard, answer, memory = d / "heard.md", d / "answer.json", d / "memory.json"
        heard.write_text(_heard_text(r, len(rows), total, title if k == 1 else None, picture if k == 1 else None),
                         encoding="utf-8", newline="")
        mem_in = ("This is the start of the video: you remember nothing of it yet." if k == 1 else
                  f"Read `{root / f'stop-{k - 1:02d}' / 'memory.json'}` first: it is what you still have in your head "
                  "from the video so far. That, and nothing else, is what you know of it.")
        packet = d / "packet.md"
        (d / "aim.md").write_text(aim["stops"][r["beat"]], encoding="utf-8", newline="")
        packet.write_text(brief.replace("{{VIEWER}}", viewer).replace("{{STANCE}}", stance_text)
                          .replace("{{KIND}}", aim["kind"]).replace("{{AIM}}", str(d / "aim.md"))
                          .replace("{{STOP}}", str(k)).replace("{{STOPS}}", str(len(rows)))
                          .replace("{{MEMORY_IN}}", mem_in).replace("{{HEARD}}", str(heard))
                          .replace("{{OUT}}", str(answer)).replace("{{MEMORY_OUT}}", str(memory)),
                          encoding="utf-8", newline="")
        packets.append({"stop": k, "packet": str(packet), "answer": str(answer), "memory": str(memory)})
    kd = root / "keeper"
    kd.mkdir(parents=True, exist_ok=True)
    kpacket, kanswer = kd / "packet.md", kd / "keeper.json"
    (kd / "aim.md").write_text(aim["whole"], encoding="utf-8", newline="")
    kpacket.write_text(_relay_brief("keeper").replace("{{VIEWER}}", viewer).replace("{{STANCE}}", stance_text)
                       .replace("{{KIND}}", aim["kind"]).replace("{{AIM}}", str(kd / "aim.md"))
                       .replace("{{TITLE}}", title).replace("{{MEMORY}}", packets[-1]["memory"])
                       .replace("{{OUT}}", str(kanswer)), encoding="utf-8", newline="")
    home.mkdir(parents=True, exist_ok=True)
    (home / "paper-cut.md").write_text(_paper_text(rows, title, picture, total, for_director=True), encoding="utf-8", newline="")
    (home / "aim.md").write_text(aim["for_director"], encoding="utf-8", newline="")
    write_json(home / "key.json", {
        "kind": "relay", "name": name, "made_at": time.strftime("%Y-%m-%dT%H:%M:%S"), "clock": basis,
        "measured": measured, "from_stop": from_stop, "memory_from": prev[1] if prev and from_stop > 1 else None,
        "title": title, "stop_sha": now, "aim_items": aim["items"], "length": aim["length"],
        "stops": [{"stop": r["stop"], "beat": r["beat"], "start_s": r["start_s"], "seconds": r["seconds"],
                   "words": r["words"], "lines": [x["id"] for x in r["said"]], "heard": r["stop"] >= from_stop,
                   "key_moment": r["key_moment"]} for r in rows],
        "packets": packets, "keeper": {"packet": str(kpacket), "answer": str(kanswer)}})
    return {"ok": True, "relay": name, "stops": len(rows), "from_stop": from_stop, "clock": basis,
            "memory_from": prev[1] if prev and from_stop > 1 else None,
            "listeners": [p["packet"] for p in packets], "keeper": str(kpacket),
            "spawn": "one after another, in stop order (each needs the memory the one before it writes): for each "
                     "packet, one fresh agent of type static-cold-reader whose whole prompt is: Read only <packet> and "
                     "follow it exactly. Check that its memory.json is written before starting the next. Last, the keeper.",
            "then": f"director_kit.py paper-cut --run RUN --video {kit.video} --name {name} --collect"}


def _line_of(words, ids, by_id):
    """The stop's line a listener named by a few of its words; the whole stop when no line holds them."""
    w = _words_of(words)
    for probe in (w, " ".join(w.split()[:4])):
        hit = [i for i in ids if probe and probe in _words_of(by_id.get(i, ""))]
        if hit:
            return hit[:1]
    return list(ids)


def _earlier_reads(kit, lines):
    """{line id: [what an earlier read said there]}: every finding of the cold reads and the final watch reviews and
    every mark of earlier relays, put on today's lines (a cold read's lines by their words, a final read's times by the
    recorded narration's clock), with the director's answer to it. Read before answering anything (the owner,
    2026-12-10: re-read the context before deciding)."""
    core = _core()
    now = {x["id"]: _words_of(x.get("text")) for x in lines}
    out = {}

    def today(old_text):
        t = _words_of(old_text)
        exact = [i for i, v in now.items() if v == t]
        if exact:
            return exact[0]
        a = set(t.split())
        best = max(now, key=lambda i: len(a & set(now[i].split())) / max(1, len(a | set(now[i].split()))), default=None)
        return best if best and a and len(a & set(now[best].split())) / max(1, len(a | set(now[best].split()))) >= 0.5 else None

    revs = kit.plans / "reviews"
    clock, _, measured = _relay_clock(kit, lines, float(read_json(kit.plans / "script.json").get("pace_wpm") or 160))
    for rp in sorted(revs.glob("*-r*.json")) if revs.is_dir() else []:
        m = re.fullmatch(r"(script|final)-r(\d+)\.json", rp.name)
        if not m:
            continue
        rec = read_json(rp, {})
        ans = read_json(revs / f"{m.group(1)}-r{m.group(2)}-answers.json", {}).get("answers") or {}
        snap = rec.get("subject_snapshot") if isinstance(rec.get("subject_snapshot"), dict) else {}
        order = list(snap)
        for f in rec.get("findings") or []:
            ids = []
            if m.group(1) == "script":
                for old in core.expand_lines(core._line_specs(f.get("lines") or ""), order) or []:
                    i = today(snap.get(old, ""))
                    if i:
                        ids.append(i)
            elif measured:
                ids += _at_lines(clock, f.get("at"))
            a = ans.get(f.get("id")) or {}
            entry = {"read": f"{m.group(1)} r{m.group(2)}", "id": f.get("id"), "severity": f.get("severity"),
                     "said": str(f.get("problem") or "")[:300], "answer": a.get("action") or "",
                     "answer_note": str(a.get("note") or "")[:200]}
            for i in dict.fromkeys(ids):
                out.setdefault(i, []).append(entry)
    for _, rname, _k in _relays(kit):
        res = read_json(_paper_base(kit) / rname / "result.json", {})
        ans = read_json(_paper_base(kit) / rname / "relay-answers.json", {}).get("answers") or {}
        for mk in res.get("marks") or []:
            entry = {"read": f"relay {rname}", "id": mk["id"], "kind": mk["kind"], "said": mk["what"][:300],
                     "answer": (ans.get(mk["id"]) or {}).get("action") or ""}
            for i in mk.get("lines") or []:
                out.setdefault(i, []).append(entry)
    return out


def _at_lines(clock, at):
    """The lines a final read's mm:ss times fall on, by the film's clock {id: (start_s, span_s)}."""
    ids = []
    for a, b in re.findall(r"(\d{1,3}:\d{2})(?:\s*-\s*(\d{1,3}:\d{2}))?", str(at or "")):
        s0 = int(a.split(":")[0]) * 60 + int(a.split(":")[1])
        s1 = int(b.split(":")[0]) * 60 + int(b.split(":")[1]) if b else s0
        ids += [i for i, (st, sp) in clock.items() if st <= s1 and st + sp >= s0]
    return list(dict.fromkeys(ids))


def earlier_for_finding(run, video, kind, rnd, finding):
    """What other reads said on the lines a new finding names (its own read left out): written beside the finding's
    answer so the director reads it before answering, and a finding another read also made is not disputed (answer
    rules 7, the owner, 2026-12-10)."""
    kit = Kit(run, video)
    script = read_json(kit.plans / "script.json", {})
    lines = [x for x in script.get("lines") or [] if isinstance(x, dict) and x.get("id")]
    if not lines:
        return []
    core = _core()
    if kind == "script":
        ids = core.expand_lines(core._line_specs(finding.get("lines") or ""), [x["id"] for x in lines]) or []
    else:
        clock, _, measured = _relay_clock(kit, lines, float(script.get("pace_wpm") or 160))
        ids = _at_lines(clock, finding.get("at")) if measured else []
    hist, own, seen = _earlier_reads(kit, lines), f"{kind} r{rnd}", {}
    for i in ids:
        for e in hist.get(i, []):
            if e.get("read") != own:
                seen[json.dumps(e, sort_keys=True)] = e
    return list(seen.values())[:12]


def _owner_words(kit):
    p = kit.run / "owner-words.md"
    return (str(p), p.read_text(encoding="utf-8").strip()) if p.is_file() else (str(p), "")


def paper_relay_collect(kit, name):
    """The listeners' answers brought into the run: their memories and answers kept, every mark (lost, a reference
    the memory did not hold, too much at once, a drift, a place they would leave, and from the keeper what stayed
    unclear or half told, what they would skip and a title not kept) gathered with the line it fell on, how many relays
    have marked that spot, and what earlier reads said there; relay.md to read, result.json, and relay-answers.json for
    the director to answer. Gathers; decides nothing."""
    home = _paper_base(kit) / name
    key = read_json(home / "key.json")
    if key.get("kind") != "relay":
        raise KitError(f"{name} is not a relay")
    lines = [x for x in read_json(kit.plans / "script.json").get("lines") or [] if isinstance(x, dict) and x.get("id")]
    by_id = {x["id"]: _spoken(x.get("text")) for x in lines}
    stops = {s["stop"]: s for s in key["stops"]}
    missing, marks, chain, snags, curious, heard = [], [], [], 0, 0, []
    for p in key["packets"]:
        k = p["stop"]
        for src, dst in ((p["answer"], f"answer-stop-{k:02d}.json"), (p["memory"], f"memory-stop-{k:02d}.json")):
            if Path(src).is_file():
                (home / dst).write_text(Path(src).read_text(encoding="utf-8"), encoding="utf-8", newline="")
        if not (home / f"answer-stop-{k:02d}.json").is_file() or not (home / f"memory-stop-{k:02d}.json").is_file():
            missing.append(f"stop {k}")
            continue
        ans, mem = read_json(home / f"answer-stop-{k:02d}.json"), read_json(home / f"memory-stop-{k:02d}.json")
        ids, n = stops[k]["lines"], 0

        def mark(kind, what, words=""):
            nonlocal n
            n += 1
            marks.append({"id": f"R{k:02d}.{n}", "stop": k, "beat": stops[k]["beat"], "kind": kind,
                          "lines": _line_of(words, ids, by_id) if words else list(ids), "words": str(words or ""),
                          "what": str(what or "").strip()})
        for x in ans.get("lost") or []:
            mark("lost", f"{x.get('what', '')}: {x.get('why', '')}", x.get("words"))
        for x in ans.get("relook") or []:
            if (re.match(r"\s*(no|wrong)\b", str(x.get("in_memory") or "").lower())
                    and not re.match(r"\s*yes\b", str(x.get("told_again") or "").lower())):
                mark("relook", f"leans on {x.get('leans_on', '')!s}; the memory held: {x.get('what_I_had', '') or 'nothing'} "
                               f"({x.get('in_memory')})", x.get("words"))
        for x in ans.get("too_much") or []:
            mark("too_much", x.get("what"), x.get("words"))
        for x in ans.get("drift") or []:
            mark("drift", x.get("why"), x.get("words"))
        if re.match(r"\s*no\b", str(ans.get("stay") or "").lower()):
            mark("would_leave", ans.get("stay_why"))
        # the film as it was heard, on the niche's own measures: did this stretch give something new, did a question
        # go out of it, would the listener leave
        heard.append({"stop": k, "seconds": float(stops[k].get("seconds") or 0),
                      "new": not re.match(r"\s*(nothing|none)\b", str(ans.get("got") or "nothing").lower()),
                      "question": bool(str(mem.get("question_I_carry") or "").strip()
                                       and not re.match(r"\s*(nothing|none)\b", str(mem.get("question_I_carry")).lower())),
                      "leave": bool(re.match(r"\s*no\b", str(ans.get("stay") or "").lower()))})
        chk = ans.get("aim_check") if isinstance(ans.get("aim_check"), dict) else {}
        if re.match(r"\s*(partly|no)\b", str(chk.get("did_its_job") or "").lower()):
            needs = "; ".join(map(str, chk.get("needs") or []))
            mark("aim_missed", f"did its job: {chk.get('did_its_job')}: {chk.get('why', '')}"
                               + (f" (it needed: {needs})" if needs else ""))
        snags += len(ans.get("snag") or [])
        curious += len(ans.get("curious_about") or [])
        chain.append({"stop": k, "answer": ans, "memory": mem})
    keeper_p, kept = Path(key["keeper"]["answer"]), home / "keeper.json"
    if keeper_p.is_file():
        kept.write_text(keeper_p.read_text(encoding="utf-8"), encoding="utf-8", newline="")
    keeper = read_json(kept, {})
    if not keeper:
        missing.append("keeper")
    kmarks = [("unclear", v) for v in keeper.get("unclear") or []] + [("half_told", v) for v in keeper.get("half_told") or []]
    # the keeper's check of the film's own aim, item by item, from its memory (after its blind retelling)
    items = {int(i["n"]): i for i in key.get("aim_items") or [] if str(i.get("n", "")).isdigit()}
    kcheck = {}
    for x in keeper.get("aim_check") or []:
        hit = re.search(r"\d+", str((x or {}).get("item") or "")) if isinstance(x, dict) else None
        if hit and int(hit.group()) in items:
            kcheck[int(hit.group())] = x
    for n_, it in sorted(items.items()):
        said = (re.match(r"\s*(yes|partly|no)\b", str((kcheck.get(n_) or {}).get("carried") or "").lower()) or [None, ""])[1]
        if said in ("partly", "no"):
            kmarks.append(("aim_missed", f"{it['label']}: carried {said}; the memory had: "
                                         f"{kcheck[n_].get('had') or 'nothing'}"))
        elif "aim_check" in keeper and said != "yes":
            kmarks.append(("aim_missed", f"{it['label']}: not checked by the keeper, so not shown carried"))
    curious += len(keeper.get("curious_about") or [])
    # a part the keeper would skip is a fault when the aim needs it; one it does not need is shown as a part to cut
    # (a keeper from before the aim, 2026-12-10, has no check: every skip is a mark, as it was)
    if not re.match(r"\s*(none|nothing|no)\b", str(keeper.get("would_skip") or "none").lower()) and (
            "aim_check" not in keeper or str(keeper.get("would_skip_needed") or "").strip().lower().startswith("yes")):
        kmarks.append(("would_skip", keeper["would_skip"]))
    if keeper and str(keeper.get("title_delivered") or "").strip().lower() != "yes":
        kmarks.append(("title", f"title {keeper.get('title_delivered')}: {keeper.get('title_why', '')}"))
    for n, (kind, what) in enumerate(kmarks, 1):
        marks.append({"id": f"K.{n}", "stop": None, "beat": None, "kind": kind, "lines": [], "words": "", "what": str(what)})
    # how often this spot has been marked: the same beat and a shared line in an earlier relay. A mark on the whole
    # stretch (its job not done, a listener who would leave) covers every line of it, so it is the same spot only as
    # the same kind of mark on the same stretch: otherwise any earlier mark on any of its lines would count as this
    # failing again (relay 4, 2026-12-10: five stretch marks were sent to the owner on unrelated earlier marks)
    earlier_relays = [(n_, read_json(_paper_base(kit) / n_ / "result.json", {})) for _, n_, _k in _relays(kit) if n_ != name]

    def same_spot(o, mk):
        if not mk["beat"] or o.get("beat") != mk["beat"]:
            return False
        if o.get("kind") in RELAY_STRETCH_MARKS or mk["kind"] in RELAY_STRETCH_MARKS:
            return o.get("kind") == mk["kind"]
        return bool(set(o.get("lines") or []) & set(mk["lines"]))
    for mk in marks:
        hits = [n_ for n_, res in earlier_relays if any(same_spot(o, mk) for o in res.get("marks") or [])]
        mk["strike"] = 1 + len(hits)
        mk["also_in"] = hits
    lang = read_json(kit.plans / "script.json").get("language") or "en"
    wpm = float(read_json(kit.plans / "script.json").get("pace_wpm") or 160)
    clock, basis, _ = _relay_clock(kit, lines, wpm)
    signals = _core().comprehension_signals(lines, pace_wpm=wpm, language=lang, starts={i: v[0] for i, v in clock.items()})
    km = [{"stop": s["stop"], "beat": s["beat"], "key_moment": s["key_moment"]} for s in key["stops"] if s.get("key_moment")]
    result = {"name": name, "clock": key.get("clock"), "from_stop": key.get("from_stop"), "memory_from": key.get("memory_from"),
              "not_answered": missing, "marks": marks, "keeper": keeper, "key_moments": km, "signals": signals,
              "length": key.get("length"), "snags": snags, "curious": curious, "heard": heard,
              "clean": not marks and not missing,
              "what_this_is": "agents, each given one stretch and only the memory the one before handed on: where a "
                              "viewer's memory would not carry the film; not an audience, and nobody heard anything"}
    write_json(home / "result.json", result)
    # the director's answers: earlier answers kept; the owner's words and what earlier reads said put beside each mark
    ap = home / "relay-answers.json"
    old = read_json(ap, {})
    earlier = _earlier_reads(kit, lines)
    opath, otext = _owner_words(kit)
    kept_km = {it["beat"]: kcheck.get(n_) or {} for n_, it in items.items() if it.get("beat")}
    answers = {}
    for mk in marks:
        was = (old.get("answers") or {}).get(mk["id"]) or {}
        seen = [e for i in mk["lines"] for e in earlier.get(i, []) if not str(e.get("read")).endswith(f" {name}")]
        answers[mk["id"]] = {"kind": mk["kind"], "stop": mk["stop"], "lines": mk["lines"], "what": mk["what"],
                             "strike": mk["strike"], **({"to_owner": True} if mk["strike"] >= RELAY_STRIKES else {}),
                             "earlier": list({json.dumps(e, sort_keys=True): e for e in seen}.values())[:12],
                             "action": was.get("action", ""), "cause": was.get("cause", ""), "note": was.get("note", ""),
                             "owner_said": was.get("owner_said", "")}
    write_json(ap, {
        "relay": name, "read_first": {"owner_words_file": opath, "owner_words": otext,
                                      "why": "re-read the owner's own words and what earlier reads said on these lines "
                                             "before answering a mark (the owner, 2026-12-10)"},
        "how": "Every mark is a fault of the film, never of the listener. Answer each: action \"revised\" with its cause "
               "(what made the viewer lose it, in a few words) and a note of what changed (the line, the order, a name "
               "planted again, fewer things at once, a picture or drawing that carries it, a held silence, a cut); or "
               "\"owner_decision\" with owner_said, the owner's own words that settle it, only when the owner has decided "
               f"(a spot marked in {RELAY_STRIKES} relays goes to the owner with its options). There is no disputing a "
               "mark and no keeping it: a listener's memory is the evidence. Then run the relay again (it starts at the "
               "first changed stop) until it comes back with no marks. Read aim.md first: what the readers judged "
               "against (the niche, the promise, each stretch's job, the film's aim). aim_missed: a stretch that did "
               "not do its job, or an item of the film's aim the keeper did not carry out; snags and curiosity are not "
               "marks. The length is information, not a limit (the owner, 2026-12-10). key_moments: the keeper's own "
               "check of each, from its memory; a keeper with no check leaves them to you (\"yes\", or \"no\" with "
               "what you revised for it).",
        "answers": answers,
        "key_moments": {m["beat"]: {"planned": m["key_moment"],
                                    "in_retelling": str(kept_km[m["beat"]].get("carried") or "").strip().lower()
                                    if kept_km.get(m["beat"], {}).get("carried") else
                                    ((old.get("key_moments") or {}).get(m["beat"]) or {}).get("in_retelling", ""),
                                    "note": (f"the keeper's memory had: {kept_km[m['beat']].get('had')}"
                                             if kept_km.get(m["beat"], {}).get("had") else
                                             ((old.get("key_moments") or {}).get(m["beat"]) or {}).get("note", ""))}
                        for m in km}})
    # relay.md: the whole first, then the marks, then the chain of memories stop by stop
    md = [f"# The listening relay `{name}`", "",
          "Agents, each given one stretch and only the memory the listener before handed on: where a viewer's memory "
          "would not carry the film. Evidence for the director, never an audience.", "",
          f"Clock: {key.get('clock')}. Heard from stop {key.get('from_stop')}"
          + (f" (the memory before it is relay {key['memory_from']}'s)." if key.get("memory_from") else "."), ""]
    ln = key.get("length") or {}
    if ln.get("forecast_s"):
        rng = ln.get("range_s") or []
        md += [f"Length: about {_mmss(ln['forecast_s'])} as heard"
               + (f"; the aim was {_mmss(ln['target_s'])}" if ln.get("target_s") else "")
               + (f" ({_mmss(rng[0])} to {_mmss(rng[1])})" if len(rng) == 2 else "")
               + ". Information, not a limit (the owner, 2026-12-10).", ""]
    if (home / "aim.md").is_file():
        md += ["What the readers judged against: `aim.md` beside this file (the niche, the promise, each stretch's job, "
               "the film's aim).", ""]
    md += [f"{len(marks)} marks; {snags} snags and {curious} things a reader was only curious about (below, not marks).", ""]
    if heard:
        worst, cur = (0.0, []), (0.0, [])
        for h in heard:
            cur = (cur[0] + h["seconds"], cur[1] + [h["stop"]]) if not h["new"] else (0.0, [])
            worst = max(worst, cur, key=lambda w: w[0])
        acr = _niche_shape_doc(kit).get("across") or {}
        nl = acr.get("new_things.longest_s")
        ne = acr.get("new_things.every_s")
        md += ["The film as it was heard (from the listeners' own answers; facts, never a target): "
               f"{sum(h['new'] for h in heard)} of {len(heard)} stretches gave something new; the longest heard run "
               "with nothing new: " + (f"{worst[0]:.0f} s (stops {', '.join(map(str, worst[1]))})" if worst[1] else "none")
               + "; a question carried out of every stretch before the last: "
               + ("yes" if all(h["question"] for h in heard[:-1]) else
                  "not out of stop " + ", ".join(str(h["stop"]) for h in heard[:-1] if not h["question"]))
               + "; would leave at: " + (", ".join(f"stop {h['stop']}" for h in heard if h["leave"]) or "none") + "."
               + (f" The niche's videos give a new thing about every {ne['middle']:g} s (low {ne['low']:g}, high "
                  f"{ne['high']:g}); their longest stretch without one runs {nl['low']:g} to {nl['high']:g} s."
                  if ne and nl else ""), ""]
    if missing:
        md += [f"**Not answered:** {', '.join(missing)}", ""]
    md += ["## The whole, from memory (the keeper)", ""]
    for f in ("retelling", "its_question", "its_answer", "unclear", "half_told", "curious_about", "best_moment",
              "would_skip", "would_skip_needed", "title_delivered", "title_why", "kept_you"):
        if keeper.get(f) not in (None, "", []):
            v = keeper[f]
            md.append(f"- **{f}:** " + ("; ".join(map(str, v)) if isinstance(v, list) else str(v)))
    for n_, it in sorted(items.items()):
        c = kcheck.get(n_) or {}
        md.append(f"- **aim {n_}** {it['label']}: {c.get('carried') or 'not checked'}"
                  + (f" (had: {c.get('had')})" if c.get("had") else ""))
    md += ["", "## Key moments the plan holds: is each in the retelling?", ""]
    md += [f"- stop {m['stop']} · {m['beat']}: {m['key_moment']}" for m in km] or ["- none planned"]
    md += ["", f"## Marks to answer ({len(marks)})", ""]
    for mk in marks:
        where = f"stop {mk['stop']} · {mk['beat']} · {mk['lines'][0]}" + (f"-{mk['lines'][-1]}" if len(mk['lines']) > 1 else "") \
            if mk["stop"] else "the whole"
        md.append(f"- **{mk['id']}** · {where} · {mk['kind']}: {mk['what']}"
                  + (f" (\"{mk['words']}\")" if mk["words"] else "")
                  + (f"  **strike {mk['strike']}**, also marked in {', '.join(mk['also_in'])}" if mk["strike"] > 1 else ""))
    if not marks:
        md.append("- none")
    md += ["", "## Stop by stop: what each listener had, and what they handed on", ""]
    for c in chain:
        s, a, mem = stops[c["stop"]], c["answer"], c["memory"]
        md += [f"### Stop {s['stop']} · {_mmss(s['start_s'])} · {s['beat']} · {s['lines'][0]}-{s['lines'][-1]} · "
               f"{s['seconds']:.0f} s, {s['words']} words", ""]
        for f in ("wondering", "got", "stay", "stay_why"):
            if a.get(f):
                md.append(f"- *{f}:* {a[f]}")
        chk = a.get("aim_check") if isinstance(a.get("aim_check"), dict) else {}
        if chk:
            md.append(f"- *its job:* {chk.get('did_its_job', '')}: {chk.get('why', '')}"
                      + (f" · question left: {chk['question_left']}" if chk.get("question_left") else ""))
        for x in a.get("snag") or []:
            md.append(f"- *snag* \"{x.get('words', '')}\": {x.get('what', '')}" if isinstance(x, dict) else f"- *snag* {x}")
        if a.get("curious_about"):
            md.append("- *curious about:* " + "; ".join(map(str, a["curious_about"])))
        for x in a.get("relook") or []:
            md.append(f"- *relook* \"{x.get('words', '')}\" leans on {x.get('leans_on', '')}: {x.get('in_memory', '')}"
                      + (f" (had: {x.get('what_I_had')})" if x.get("what_I_had") else "")
                      + (" (the line told it again)" if str(x.get("told_again") or "").strip().lower() == "yes" else ""))
        th = a.get("threads") or {}
        for f in ("opened", "answered"):
            if th.get(f):
                md.append(f"- *threads {f}:* " + "; ".join(map(str, th[f])))
        md.append(f"- *handed on:* {mem.get('story_so_far', '')}")
        for f in ("question_I_carry", "open_threads", "let_go"):
            if mem.get(f):
                v = mem[f]
                md.append(f"  - *{f}:* " + ("; ".join(map(str, v)) if isinstance(v, list) else str(v)))
        md.append("")
    if signals:
        md += ["## Beside it: comprehension signals on the same clock (facts, never a verdict)", ""] + [f"- {x}" for x in signals]
    (home / "relay.md").write_text("\n".join(md).rstrip() + "\n", encoding="utf-8", newline="")
    return {"ok": True, "relay": str(home / "relay.md"), "answers": str(ap), "marks": len(marks), "clean": result["clean"],
            "not_answered": missing, "to_owner": [m["id"] for m in marks if m["strike"] >= RELAY_STRIKES],
            "note": "Read the owner's words and relay.md first, the whole before the stops. Every mark is the film's to "
                    "mend at its cause, better before shorter; answer them in relay-answers.json, change the script, "
                    "pictures or silences, then run the relay again from the first changed stop until it is clean."}


def relay_state(run, video=1):
    """Whether the script as it stands has been heard clean: the latest relay heard every stop as it is now (its own
    stops, and the ones before it as the relay it took its memory from heard them), was collected, and each of its
    marks was put to the owner and settled by them (a revision changes a stop, which a new relay then hears).
    {clean, latest, why}."""
    kit = Kit(run, video)
    allr = _relays(kit, collected_only=False)
    if not allr:
        return {"clean": False, "latest": None, "why": ["no listening relay has heard this script (06, the listening relay)"]}
    _, name, key = allr[-1]
    home = _paper_base(kit) / name
    rows, _, _ = _relay_stops(kit)
    why = []
    changed = [r["stop"] for r in rows if (key.get("stop_sha") or {}).get(str(r["stop"])) != r["sha"]]
    if changed:
        why.append(f"stops {', '.join(map(str, changed))} changed since relay {name} heard them: run it again "
                   f"(it starts at stop {changed[0]})")
    res = read_json(home / "result.json", {})
    if not res:
        why.append(f"relay {name} is not collected yet (paper-cut --name {name} --collect)")
    else:
        if res.get("not_answered"):
            why.append(f"relay {name} is missing answers from: {', '.join(res['not_answered'])}")
        ans = read_json(home / "relay-answers.json", {})
        for mk in res.get("marks") or []:
            a = (ans.get("answers") or {}).get(mk["id"]) or {}
            if a.get("action") == "owner_decision" and len(str(a.get("owner_said") or "").split()) >= 3:
                continue
            why.append(f"{mk['id']} ({mk['kind']}, stop {mk['stop'] or 'the whole'}) is not heard clean yet: "
                       + ("revised, so the relay hears it again" if a.get("action") == "revised" else "answer it"))
        for b, v in (ans.get("key_moments") or {}).items():
            if str((v or {}).get("in_retelling") or "").strip().lower() != "yes":
                why.append(f"key moment {b}: not yet in the keeper's retelling")
    return {"clean": not why, "latest": name, "why": why}


# ------------------------------------------------------------------------------------------------ the films ledger
LEDGER = STUDIO / "data" / "films-ledger.json"
LEDGER_YOURS = ("subject", "opening.kind", "ending.kind", "structure", "devices", "weakest_stretch.what")
LEDGER_WHAT = ("What our finished films did (manual 00 §6, 07): read when a film is cast, so that nothing is repeated by "
               "habit; a row is added at each release. Facts and readers' findings, never a rule for the next film.")


def _spoken(text):
    return re.sub(r"\s+", " ", re.sub(r"\[[^\]]*\]", "", str(text or ""))).strip()


def _ledger_appetite(direction):
    subj = direction.get("subject") if isinstance(direction, dict) else None
    sel = subj.get("selection") if isinstance(subj, dict) else None
    if not isinstance(sel, dict):
        return None
    ch = next((c for c in subj.get("candidates") or [] if isinstance(c, dict)
               and str(c.get("id")) == str(sel.get("candidate"))), {})
    ap = ch.get("appetite") if isinstance(ch.get("appetite"), dict) else {}
    ac = sel.get("audience_case") if isinstance(sel.get("audience_case"), dict) else {}
    if not ap and not ac:
        return None
    return {"standing": ap.get("standing"), "assumes": ac.get("assumes")}


def ledger_row(kit):
    """A finished film's row for the films ledger (manual 07), as far as its run's files give it: the title, the length,
    the first and last words and pictures, the look, the narrator, how many pictures and how many of them move, the
    sound, and the owner's own words about the film as human-review recorded them (which file, whether they listened
    or watched, what they said). What only its director can say is left empty and named in `yours`: what the film is
    about, what kind of opening and ending these are, the film's shape, its devices, the stretch its readers found
    weakest, and for each of the owner's words what was found and what was done."""
    v = f"video-{kit.video:02d}"
    lines = read_json(kit.plans / "script.json", {}).get("lines") or []
    plan = read_json(kit.vis / "shot-plan.json", {}).get("shots") or []
    lt, ep = read_json(kit.audio / "line-times.json", {}), kit.edit_plan
    bp = read_json(kit.plans / "blueprint.json", {})
    out = kit.run / "80-deliverables" / v
    rel, master = read_json(out / "release.json", {}), read_json(out / "master.json", {})
    voice = read_json(kit.run / "60-voice" / v / "voice-lock.json", {})
    tl, sr = read_json(kit.edit / "timeline.json", {}), read_json(kit.edit / "sound-review.json", {})
    music = [t for t in tl.get("audio_tracks") or [] if isinstance(t, dict) and t.get("kind") == "music"]
    under = sorted((float(p["under_voice_db"]), max(0.0, float(p.get("end_s") or 0) - float(p.get("start_s") or 0)))
                   for p in sr.get("placements") or [] if p.get("kind") == "music" and p.get("under_voice_db") is not None)
    half, run_s, bed_db = sum(d for _, d in under) / 2, 0.0, None
    for db, d in under:                              # the level half of the music's seconds sit under (or over)
        run_s += d
        if run_s >= half:
            bed_db = round(db, 1)
            break
    length = float(ep.get("edit_duration_s") or lt.get("duration_s") or 0)
    first, last = (plan[0], plan[-1]) if plan else ({}, {})
    opts = bp.get("title_options") or []
    title = bp.get("title") or (opts[0] if opts else None)
    if isinstance(title, dict):
        title = title.get("title") or title.get("text")
    drawn = len(tl.get("overlays") or []) if tl else sum(
        1 for s in plan if str(s.get("diagram_or_overlay") or "").strip() and
        not str(s.get("diagram_or_overlay")).strip().lower().startswith("none"))
    owner = [{"on": str(x.get("at") or "")[:10], "file": ntpath.basename(str(x.get("file") or "")),
              "kind": x.get("kind"), "words": str(x.get("user_words")).strip(),
              **({"answers": x["answers"]} if x.get("answers") else {}), "found": "", "done": ""}
             for x in read_json(out / "human-review.json", {}).get("reviews") or []
             if isinstance(x, dict) and str(x.get("user_words") or "").strip()]
    return {
        "run": kit.run.name, "video": kit.video, "title": title,
        "released_on": str(rel.get("released_at") or "")[:10] or None, "length_s": round(length, 1) or None,
        "niche": read_json(kit.run / "state.json", {}).get("selected_niche"), "subject": "",
        "promise": bp.get("audience_promise") or bp.get("central_question"),
        # how the chosen subject stood with viewers when it was chosen, and what the choice assumed (02 "Who wants it"):
        # what was read then, never a forecast; None for a film whose direction predates the record
        "appetite": _ledger_appetite(read_json(kit.plans / "direction.json", {})),
        "opening": {"kind": "", "first_words": _spoken((lines[0] if lines else {}).get("text"))[:240],
                    "first_picture": str(first.get("new_thing") or "")[:240]},
        "ending": {"kind": "", "last_words": _spoken((lines[-1] if lines else {}).get("text"))[:240],
                   "last_picture": str(last.get("new_thing") or "")[:240],
                   "returns_to_opening_picture": len(plan) > 1 and
                   (last.get("reuses") or last.get("id")) == (first.get("reuses") or first.get("id"))},
        "structure": "", "look": str(read_json(kit.vis / "style-lock.json", {}).get("style_prompt") or "")[:300] or None,
        "narrator": {"voice": voice.get("name"), "model": voice.get("model_id"), "wpm": lt.get("wpm")},
        "devices": [],
        "pictures": {"shots": len(plan), "per_minute": round(len(plan) / (length / 60), 1) if length else None,
                     "seen_again": sum(1 for s in plan if s.get("reuses")), "with_drawings": drawn,
                     "moving": sum(1 for s in plan if str(s.get("medium") or "").strip().lower() == "clip")},
        "sound": {"music_pieces": len(music),
                  "music_share": ((sr.get("beds") or {}).get("music") or {}).get("share_of_runtime"),
                  "bed_under_voice_db": bed_db, "held_silences": len(ep.get("pauses") or ep.get("holds") or []),
                  "master_lufs": (master.get("mastered") or {}).get("integrated_lufs")},
        "weakest_stretch": {"where": "", "what": "", "source": ""}, "readers_also_found": [], "owner_feedback": owner,
        "notes": "", "yours": list(LEDGER_YOURS) + (["owner_feedback.found", "owner_feedback.done"] if owner else [])}


def ledger_add(row, path=None):
    """Put a film's finished row in the films ledger (replacing the row of the same run and video). Refused while the
    director's own part is empty: the ledger is read for exactly those lines."""
    path = Path(path or LEDGER)

    def get(key):
        cur = row
        for k in key.split("."):
            cur = cur.get(k) if isinstance(cur, dict) else None
        return cur
    empty = [k for k in LEDGER_YOURS if not get(k)]
    empty += [f"owner_feedback[{i}].{k}" for i, x in enumerate(row.get("owner_feedback") or [])     # their words, answered
              if isinstance(x, dict) and str(x.get("words") or "").strip()
              for k in ("found", "done") if not str(x.get(k) or "").strip()]
    if not row.get("run") or empty:
        raise KitError("the row is not finished: " + ", ".join((["run"] if not row.get("run") else []) + empty))
    doc = read_json(path, {}) or {}
    films = [f for f in doc.get("films") or [] if not (f.get("run") == row["run"] and f.get("video") == row.get("video"))]
    films.append({k: v for k, v in row.items() if k != "yours"})
    films.sort(key=lambda f: (str(f.get("run")), int(f.get("video") or 0)))
    # whatever else the ledger holds (what repeated across the films, written by a director) is kept as it is
    write_json(path, {"what": LEDGER_WHAT, **{k: v for k, v in doc.items() if k not in ("what", "films")}, "films": films})
    return {"ledger": str(path), "films": len(films)}


# ------------------------------------------------------------------------------------------------ writing by the words
# The plan files name a script's lines by number (L037), and the numbers shift every time a line is added or cut. A
# director who keeps the script, the scene plan, the notes and the shot plan as small builders of their own in the
# run's workbench names a line by a few of its own words instead, runs the builders again after every change, and
# every file follows the script. Nothing here judges a line, a beat or a shot: it keeps the paperwork true, so the
# director's time goes to the film. (One film, 2026-11-30: six rounds of script changes, 104 shots and 54
# claims followed this way with no reference renumbered by hand.) The templates are reference/templates/workbench/.
def _plain(word):
    """A word as a phrase is matched inside a line: lower case, one kind of apostrophe, letters and digits only."""
    return re.sub(r"[^\w']|_", "", word.lower().replace("’", "'"))


def bench(run, video=1, part="script"):
    """The director's working folder for a part of the plan: RUN/workbench/<part> (video 2 on: workbench/video-NN/)."""
    base = Path(run) / "workbench"
    return (base if int(video) == 1 else base / f"video-{int(video):02d}") / part


class Lines:
    """A script's lines, found by their own words."""

    def __init__(self, lines):
        rows = sorted(lines.items()) if isinstance(lines, dict) else [(x["id"], x["text"]) for x in lines]
        self.text, self.order = dict(rows), [k for k, _ in rows]

    @classmethod
    def of_script(cls, run, video=1):
        return cls(read_json(Kit(run, video).plans / "script.json")["lines"])

    @classmethod
    def as_read(cls, run, video=1, kind="script", round=None):
        """The lines as a reader had them (the review record's snapshot): a finding's line numbers are these, and
        they may no longer be the script's."""
        folder = Kit(run, video).plans / "reviews"
        snap = read_json(folder / f"{kind}-r{latest_round(folder, kind, round)}.json").get("subject_snapshot")
        if not isinstance(snap, dict) or not snap:
            raise KitError(f"the {kind} read kept no snapshot of what was read")
        return cls({k: v for k, v in snap.items() if isinstance(v, str)})

    def ids(self, fragment):
        return [k for k in self.order if fragment in self.text[k]]

    def has(self, fragment):
        return bool(self.ids(fragment))

    def id(self, fragment):
        """The one line that holds these words."""
        hit = self.ids(fragment)
        if len(hit) != 1:
            raise KitError(f'"{fragment}" is in ' + ("no line" if not hit else "lines " + ", ".join(hit))
                           + ": name a line by words that it alone has")
        return hit[0]

    def number(self, fragment):
        return self.order.index(self.id(fragment)) + 1

    def fill(self, text):
        """The text with every {{a few words of a line}} turned into that line's id."""
        return re.sub(r"\{\{(.+?)\}\}", lambda m: self.id(m.group(1)), text)

    def word_at(self, line, phrase):
        """Where the phrase starts among the line's words as the captions count them (1-based): a shot's start_word."""
        core = _core()
        words = [_plain(w) for w in core._captions().display_words(self.text[line], core.strip_tags)]
        want = [_plain(w) for w in phrase.split()]
        for i in range(len(words) - len(want) + 1):
            if want and words[i:i + len(want)] == want:
                return i + 1
        raise KitError(f'"{phrase}" is not in {line}: {" ".join(words)}')


def latest_round(folder, kind, round=None):
    """The round asked for, or the last round of this kind of read on record."""
    if round is not None:
        return int(round)
    found = [int(m.group(1)) for p in Path(folder).glob(f"{kind}-r*.json")
             for m in [re.fullmatch(rf"{re.escape(kind)}-r(\d+)", p.stem)] if m]
    if not found:
        raise KitError(f"no {kind} read is on record in {folder}")
    return max(found)


def hold(total, via, purpose, picture, sound, landing, resume):
    """A planned silence after a line, as script.json keeps it: how long in all, how it is made ('edit' or 'tag'),
    what it is for, what is seen and heard while it lasts, how the line lands and how the next one starts."""
    return {"pause_total_s": total, "pause_via": via, "pause_purpose": purpose, "pause_picture": picture,
            "pause_sound": sound, "pause_landing": landing, "pause_resume": resume}


def _write_text_as_it_was(path, text):
    """Write a text file with the line endings it already has (a file of the run keeps its own)."""
    path = Path(path)
    nl = "\r\n" if path.is_file() and b"\r\n" in path.read_bytes() else "\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline=nl)


def write_script(run, video=1, beats=(), cue_scope=None, claim_lines=None, target_s=None, overall_wpm=None,
                 pace_wpm=None, language=None, recorded_ok=False):
    """script.json from the director's own draft, and what the other builders need from it.

    beats = [(beat id, [a line, or (a line, hold(...) or any other fields of that line), ...]), ...] in order. Lines
    are numbered here. cue_scope = {the whole text of a line: what its delivery cue covers}. claim_lines = {claim id:
    [a few words of each line that says it]}: every claim's line_refs in claims.json are written from it (a fragment
    may be in several lines; a claim it does not name gets no lines). These ties are the research's own notes, never
    a check (the owner, 2026-12-10: the niche's creative profile decides how a film tells what it knows): an unknown
    claim or words in no line are only reported back in `claims_untied`.

    Also written, in the workbench: sizes.json (each beat's lines, words, held seconds and its place in the film, laid
    out to end on the locked length when there is one) and lines.json (id: text). Once the narration is recorded, a
    script that differs from the one on file is refused unless recorded_ok is given: a changed line is recorded again.
    Returns {lines, words, holds_s, sizes, changed, forecast_s} and, when claim ties did not land, claims_untied."""
    kit, core = Kit(run, video), _core()
    lost = []
    lock = read_json(kit.plans / "length-lock.json", {})
    target_s = lock.get("target_length_s") if target_s is None else target_s
    overall_wpm = overall_wpm or (lock.get("pace_profile") or {}).get("overall_wpm") or lock.get("pace_wpm")
    if not overall_wpm:
        raise KitError("no pace to size the beats by: lock the length first, or give overall_wpm")
    cue_scope = cue_scope or {}
    lines, rows = [], []
    for bid, items in beats:
        if any(r[0] == bid for r in rows):
            raise KitError(f"beat {bid} is written twice")
        first, w, h = len(lines) + 1, 0, 0.0
        for it in items:
            text, extra = (it, {}) if isinstance(it, str) else (it[0], dict(it[1]))
            line = {"id": f"L{len(lines) + 1:03d}", "text": text, **extra}
            if text in cue_scope:
                line["cue_scope"] = cue_scope[text]
            lines.append(line)
            w += core.count_words(text)
            h += float(extra.get("pause_total_s") or 0)
        if len(lines) < first:
            raise KitError(f"beat {bid} has no line")
        rows.append((bid, first, len(lines), w, h))
    if not lines:
        raise KitError("no beat, no script")
    stray = [t for t in cue_scope if t not in {x["text"] for x in lines}]
    if stray:
        raise KitError("cue_scope names a line that is not in the script (give its whole text): " + " | ".join(stray))
    words, holds = sum(r[3] for r in rows), sum(r[4] for r in rows)
    if target_s and float(target_s) <= holds:
        raise KitError("the planned silences are longer than the locked length")
    pace = words / ((float(target_s) - holds) / 60.0) if target_s else float(overall_wpm)
    sizes, t = [], 0.0
    for bid, first, last, w, h in rows:
        dur = w / pace * 60 + h
        sizes.append({"beat": bid, "line_start": first, "line_end": last, "words": w, "holds_s": h,
                      "start_s": round(t, 1), "end_s": round(t + dur, 1)})
        t += dur
    if target_s:
        sizes[-1]["end_s"] = float(target_s)
    # every claim the script says, tied to the lines that say it
    cp, cdoc = kit.run / "30-research" / f"video-{kit.video:02d}" / "claims.json", None
    if claim_lines is not None:
        cdoc = read_json(cp)
        claims = cdoc if isinstance(cdoc, list) else cdoc["claims"]
        unknown = sorted(set(claim_lines) - {c["id"] for c in claims})
        lost = [f"{k}: not in claims.json" for k in unknown]
        for c in claims:
            refs = []
            for frag in claim_lines.get(c["id"], []):
                hit = [x["id"] for x in lines if frag in x["text"]]
                refs += hit
                if not hit:
                    lost.append(f'{c["id"]}: "{frag}"')
            c["line_refs"] = sorted(set(refs))
    sp = kit.plans / "script.json"
    old = read_json(sp, {})
    changed = old.get("lines") != lines
    if changed and old.get("lines") and (kit.audio / "manifest.json").is_file() and not recorded_ok:
        raise KitError("the narration is recorded and these are not the lines on file: a changed line is recorded "
                       "again. Nothing was written; pass recorded_ok=True when a new recording is meant")
    doc = {**{k: v for k, v in old.items() if k not in ("language", "pace_wpm", "lines")},
           "language": language or old.get("language") or lock.get("language") or "en",
           "pace_wpm": pace_wpm or lock.get("pace_wpm") or old.get("pace_wpm") or overall_wpm, "lines": lines}
    _write_text_as_it_was(sp, json.dumps(doc, ensure_ascii=False, indent=2) + "\n")
    if cdoc is not None:
        _write_text_as_it_was(cp, json.dumps(cdoc, ensure_ascii=False, indent=2) + "\n")
    wb = bench(run, video)
    write_json(wb / "sizes.json", sizes)
    write_json(wb / "lines.json", {x["id"]: x["text"] for x in lines})
    return {"lines": len(lines), "words": words, "holds_s": round(holds, 2), "sizes": sizes, "changed": changed,
            "forecast_s": round(words / float(overall_wpm) * 60 + holds, 1), **({"claims_untied": lost} if lost else {})}


def write_scene_plan(run, video=1, beats=None, blueprint=None, target_s=None):
    """beat-map.json (and blueprint.json when given) from the director's own words about each beat.

    beats = {beat id: {narrative_job, experience, visual_intent, ... every field of that beat}}: each beat's lines
    and times come from the sizes write_script kept, so the scene plan follows the script. A beat of the script
    without an entry, or an entry without a beat, is an error."""
    kit = Kit(run, video)
    sizes = read_json(bench(run, video) / "sizes.json")
    beats = beats or {}
    have = [s["beat"] for s in sizes]
    odd = [b for b in beats if b not in have] + [b for b in have if b not in beats]
    if odd:
        raise KitError("the scene plan and the script do not hold the same beats: " + ", ".join(odd))
    target_s = target_s or read_json(kit.plans / "length-lock.json", {}).get("target_length_s") or sizes[-1]["end_s"]
    rows = [{"id": s["beat"], "start_s": s["start_s"], "end_s": s["end_s"], "line_start": s["line_start"],
             "line_end": s["line_end"], **beats[s["beat"]]} for s in sizes]
    _write_text_as_it_was(kit.plans / "beat-map.json",
                          json.dumps({"target_length_s": target_s, "beats": rows}, ensure_ascii=False, indent=2) + "\n")
    if blueprint is not None:
        _write_text_as_it_was(kit.plans / "blueprint.json", json.dumps(blueprint, ensure_ascii=False, indent=2) + "\n")
    return {"beats": len(rows)}


def holds_text(lines):
    """One bullet for every planned silence of the script, for the director's notes."""
    out = []
    for x in lines:
        if x.get("pause_total_s"):
            said = re.sub(r"^(\[[^\]]+\]\s*)+", "", x["text"])
            tail = said if len(said) <= 60 else "..." + said[-52:]
            how = "made in the edit" if x.get("pause_via") == "edit" else "asked of the voice with a pause tag"
            out.append(f'- Hold after {x["id"]} ("{tail}"), {x["pause_total_s"]} s in all, {how}: '
                       f'{x.get("pause_purpose", "")}. Seen: {x.get("pause_picture", "")}. '
                       f'Heard: {x.get("pause_sound", "")}.')
    return "\n".join(out)


def write_notes(run, video=1, text="", parts=None, name="editorial-review.md"):
    """The director's notes written to the plan folder with every reference made current.

    In the text, {{a few words of a line}} becomes that line's id and __HOLDS__ the list of the script's planned
    silences. parts = {"__MARK__": "file.md"}: each mark is replaced by that file of the workbench (nothing when the
    file is not there yet), for passages kept apart, such as what was taken from a doctor's pass or from the reads."""
    kit = Kit(run, video)
    script = read_json(kit.plans / "script.json")["lines"]
    out = text.replace("__HOLDS__", holds_text(script))
    for mark, fname in (parts or {}).items():
        p = bench(run, video) / fname
        out = out.replace(mark, p.read_text(encoding="utf-8").strip() if p.is_file() else "")
    out = Lines(script).fill(re.sub(r"\n{3,}", "\n\n", out))
    (kit.plans / name).write_text(out, encoding="utf-8")
    return {"characters": len(out), "file": str(kit.plans / name)}


def fill_wording(run, video=1, answers=()):
    """Older runs only: the director's answers in claim-wording.json, a file no check asks for since the owner's
    decision of 2026-12-10 (the niche's creative profile decides how sure a line sounds; nothing is hedged by rule).

    answers = [(a few words of the line, {"how": ..., "words": ..., "in_line": ..., "why": ...})]. An entry whose line
    is no longer the script's is dropped. Returns {answered, dropped, left}: left are the entries no answer was given
    for."""
    kit = Kit(run, video)
    p = kit.plans / "claim-wording.json"
    doc = read_json(p)
    script = {x["id"]: x["text"] for x in read_json(kit.plans / "script.json")["lines"]}
    dropped = [k for k, a in doc["answers"].items() if script.get(k) != a.get("text")]
    for k in dropped:
        del doc["answers"][k]
    left = []
    for k, a in doc["answers"].items():
        hit = [x for frag, x in answers if frag in a["text"]]
        if len(hit) != 1:
            left.append(k)
            continue
        for f in ("how", "words", "in_line", "why"):
            a[f] = hit[0].get(f, "")
    _write_text_as_it_was(p, json.dumps(doc, ensure_ascii=False, indent=1) + "\n")
    return {"answered": len(doc["answers"]) - len(left), "dropped": dropped, "left": left}


class Answers:
    """The director's answers to a read (reviews/<kind>-r<N>-answers.json), with lines named by their words.

    L("a few words") is a line's id as the reader had it (their findings use those numbers); N("a few words") is
    its id in the script now. answer() and reconcile() fill the entries review-record laid out; notes() says, for
    each line changed since the read, what the change kept; other_change() names a change of a new export that no
    finding asked for (a final read: cut-diff measured it), and other_changes_afresh() first clears those of an earlier
    export; save() writes the file."""

    def __init__(self, run, video=1, kind="script", round=None):
        folder = Kit(run, video).plans / "reviews"
        self.round = latest_round(folder, kind, round)
        self.path = folder / f"{kind}-r{self.round}-answers.json"
        self.doc = read_json(self.path)
        # a final read watched an export, not lines: its places are named with where= instead
        self.read = Lines.as_read(run, video, kind, self.round) if kind != "final" else None
        self.now = Lines.of_script(run, video)

    def L(self, fragment):
        if self.read is None:
            raise KitError("a final read kept no lines of its own: name the places with where= (shots, lines as the "
                           "script has them now with N(), or mm:ss-mm:ss)")
        return self.read.id(fragment)

    def N(self, fragment):
        return self.now.id(fragment)

    def _entry(self, group, key):
        rows = self.doc.get(group) or {}
        if key not in rows:
            raise KitError(f"{key} is not in this read's {group} ({', '.join(rows) or 'none'})")
        return rows[key]

    def answer(self, fid, action, lines, note, cause=None, recurrence=None, kept_because=None, verified=None,
               where=None):
        """kept_because: why a kept finding is left (static_core KEPT_REASONS); verified: for a revised finding of a
        final read, what the new export shows where the fix was made, written after looking at it; where: for that
        finding, the shots, lines or mm:ss-mm:ss where the film changed for it (cut-diff finds the change there)."""
        a = self._entry("answers", fid)
        a["action"], a["lines"], a["note"] = action, list(lines), note
        if cause is not None:
            a["cause"] = cause
        if recurrence is not None:
            a["recurrence"] = recurrence
        if kept_because is not None:
            a["kept_because"] = kept_because
        if verified is not None:
            a["verified"] = verified
        if where is not None:
            a["where"] = list(where) if isinstance(where, (list, tuple)) else where

    def other_change(self, what, where, why, verified):
        """A change of the new export no finding asked for, measured by cut-diff: what (sound, picture or timing: a
        sound correction never stands for a picture change), where (shots, lines or mm:ss-mm:ss), why it was made, and
        what the new file shows there. The same what and where again replaces the earlier entry."""
        rows = self.doc.setdefault("other_changes", [])
        entry = {"what": what, "where": list(where) if isinstance(where, (list, tuple)) else where, "why": why,
                 "verified": verified}
        for i, r in enumerate(rows):
            if isinstance(r, dict) and r.get("what") == entry["what"] and r.get("where") == entry["where"]:
                rows[i] = entry
                return
        rows.append(entry)

    def other_changes_afresh(self):
        """Start the other changes again. A fill script run again for a newer export names that export's changes;
        other_change replaces only an entry with the same what and where, so the entries written for an earlier export
        would stay, naming places the new export may no longer change (release-check then refuses them)."""
        self.doc["other_changes"] = []

    def reconcile(self, bid, verdict, note, cause="", answered_by="", revision=""):
        r = self._entry("reconcile", bid)
        r["verdict"], r["note"], r["cause"], r["answered_by"], r["revision"] = verdict, note, cause, answered_by, revision

    def notes(self, by_words):
        """{a few words of a line as it stands now: what its change kept}."""
        self.doc["revision_notes"] = {self.N(f): why for f, why in by_words.items()}

    def save(self):
        _write_text_as_it_was(self.path, json.dumps(self.doc, ensure_ascii=False, indent=1) + "\n")
        return {"answered": sum(1 for a in (self.doc.get("answers") or {}).values() if a.get("action")),
                "reconciled": sum(1 for r in (self.doc.get("reconcile") or {}).values() if r.get("verdict")),
                "notes": len(self.doc.get("revision_notes") or {}),
                "other_changes": len(self.doc.get("other_changes") or [])}


class ShotPlan:
    """The shot plan written as named shots in order, each tied to its lines by their words.

    shot(name, beat, start, end, ...) adds a shot: start is a few words of its first line, or (those words, the
    phrase inside that line the shot starts on); end a few words of its last line (the first, when left out). A shot
    is given a picture of its own (prompt), another shot's (reuses=its name), or none at all (ground=True, or
    ground={"color": "#efe7d6", "paper": 0.5}): a drawn scene, the film's paper with a real drawing built on it
    (overlay= says what is drawn; `static_core.py ground-stills` makes the paper); refs name the shots whose stills
    the picture is drawn from; clip=take(...) makes it a shot that moves, and a take's end names the shot whose still
    it ends on. write() numbers the shots S001... in order, so one can be added or cut without renumbering by hand,
    checks that each sits inside its beat and that a picture comes back only after it was shown, and writes
    shot-plan.json. Once pictures are drawn, it refuses a plan that would give a shot with a still another number
    (stills, drawings and hand framings are keyed by number; moved() lists them): change spans, return to an earlier
    picture, or start a shot inside a line instead, or move the files and write(renumber=True).
    After the narration is timed, run retime-shots again: a rewritten plan has the script's times until then.

    A picture is usually drawn from an earlier shot's ("keep the picture; change only this"). It may be drawn from a
    later shot's when a change is built from its end: a thing that grows is drawn whole first, and the picture before
    it is made from that one by taking the growth away, because an edit by reference removes well and grows badly.
    The stills are then drawn in that order (stills run --todo).

    A shot may name itself in its refs: one wrong detail of its picture is then touched up in the picture itself
    ("keep the picture exactly as it is; change only this"), where drawing it again from its words would change the
    whole picture and the drawing laid over it. write() keeps the picture as it stood, once, under still-bases/, and
    the touch-up is drawn from that copy; a reworded touch-up starts again from the same copy, never from a failed
    one, so a second change is said beside the first in the same words."""

    def __init__(self, run, video=1):
        self.kit, self.lines = Kit(run, video), Lines.of_script(run, video)
        self.beats = {b["id"]: (self._n(b["line_start"]), self._n(b["line_end"]))
                      for b in read_json(self.kit.plans / "beat-map.json")["beats"]}
        self.rows, self.names = [], {}

    def _n(self, line):
        return line if isinstance(line, int) else self.lines.order.index(str(line)) + 1

    def shot(self, name, beat, start, end=None, *, comp, fam, new, cont="", overlay="none", prompt=None, reuses=None,
             ground=None, refs=(), upsample=None, carries=None, unsure=None, clip=None, **more):
        if name in self.names:
            raise KitError(f"two shots are named {name}")
        if sum(x is not None and x is not False for x in (prompt, reuses, ground)) != 1:
            raise KitError(f"{name}: a shot has a picture of its own (prompt), another shot's (reuses), or is a drawn "
                           "scene on the film's paper (ground), one of the three")
        if ground and str(overlay or "none").strip().lower() in ("", "none"):
            raise KitError(f"{name}: a drawn scene says what is drawn on its paper (overlay=...): the paper alone "
                           "shows nothing")
        if ground and clip:
            raise KitError(f"{name}: a drawn scene is animated by its drawing, never by a generated take")
        if beat not in self.beats:
            raise KitError(f"{name}: no beat {beat} in the scene plan")
        frag, phrase = (start, None) if isinstance(start, str) else start
        self.names[name] = len(self.rows)
        self.rows.append(dict(name=name, beat=beat, frag=frag, phrase=phrase, end=end or frag, comp=comp, fam=fam,
                              new=new, cont=cont, overlay=overlay, prompt=prompt, reuses=reuses, refs=list(refs),
                              ground=(dict(ground) if isinstance(ground, dict) else {"paper": 0.5}) if ground else None,
                              upsample=upsample, carries=carries, unsure=unsure, clip=clip, more=more))

    @staticmethod
    def take(prompt, seconds, *, mode="i2v", fps=30, lead=0.0, sound="drop", end=None, blend=False, fill=None):
        """A shot that moves: what happens in the take, its length, how it is made (i2v from the shot's still; flf
        from that still to the still of the shot named by end), how long the first frame is held before it starts
        (lead), whether the take's own sound is kept as a candidate, whether its jumps are dissolved when its
        clip is cut (blend: manual 04, "See the motion before deciding anything"), and what a take shorter than its
        shot does after its motion (fill: "hold" its last frame, the default, or "slow", slowed to fill the shot)."""
        return dict(prompt=prompt, seconds=seconds, mode=mode, fps=fps, lead=lead, sound=sound, end=end, blend=blend,
                    fill=fill)

    def sid(self, name):
        if name not in self.names:
            raise KitError(f"no shot is named {name}")
        return f"S{self.names[name] + 1:03d}"

    def still(self, name):
        return str(self.kit.vis / "stills" / f"{self.sid(name)}.png")

    def base(self, name):
        """The picture a shot touched up from its own is drawn from: its still as it stood, kept by write()."""
        return str(self.kit.vis / "still-bases" / f"{self.sid(name)}.png")

    def build(self):
        out = []
        for i, s in enumerate(self.rows):
            a, z = self.lines.id(s["frag"]), self.lines.id(s["end"])
            d = {"id": f"S{i + 1:03d}", "name": s["name"], "beat_id": s["beat"], "line_start": a, "line_end": z}
            if s["phrase"]:
                d["start_word"] = self.lines.word_at(a, s["phrase"])
                if d["start_word"] < 2:
                    raise KitError(f'{s["name"]}: "{s["phrase"]}" opens its line; a shot that starts with a line '
                                   "needs no phrase")
            lo, hi = self.beats[s["beat"]]
            if not lo <= self._n(a) <= self._n(z) <= hi:
                raise KitError(f'{s["name"]}: lines {a} to {z} are not inside beat {s["beat"]} (lines {lo} to {hi})')
            d.update({"composition": s["comp"], "shot_family": s["fam"], "new_thing": s["new"],
                      "continuity": s["cont"], "diagram_or_overlay": s["overlay"]})
            if s["reuses"] and self.names.get(s["reuses"], i) >= i:
                raise KitError(f'{s["name"]}: {s["reuses"]} is not an earlier shot (a picture comes back only after '
                               "it was shown)")
            for other in () if s["reuses"] else s["refs"]:
                if other == s["name"]:                  # its own picture as it stood: a touch-up
                    continue
                j = self.names.get(other)
                if j is None or j == i:
                    raise KitError(f'{s["name"]}: no other shot is named {other}')
                if self.rows[j]["reuses"]:
                    raise KitError(f'{s["name"]}: {other} shows another shot\'s picture; name the shot whose picture it is')
                seen, todo = set(), [j]                 # a picture drawn from a picture drawn from it is never drawn
                while todo:
                    at = todo.pop()
                    if at == i:
                        raise KitError(f'{s["name"]}: its picture is drawn from {other}, whose picture is drawn from it')
                    if at not in seen and not self.rows[at]["reuses"]:
                        seen.add(at)
                        todo += [self.names[r] for r in self.rows[at]["refs"] if r in self.names]
            if s["reuses"]:
                d["reuses"] = self.sid(s["reuses"])
            elif s.get("ground"):
                d["ground"] = s["ground"]               # no generated picture: the film's paper, and a drawing on it
            else:
                d["frame_prompt"] = s["prompt"]
                if s["refs"]:
                    d["refs"] = [self.base(r) if r == s["name"] else self.still(r) for r in s["refs"]]
                if s["upsample"] is not None:
                    d["upsample"] = s["upsample"]
            if s["carries"]:
                d["carries_significance"] = s["carries"]
            if s["unsure"]:
                d["uncertainty_shown"] = s["unsure"]
            d.update(s["more"])
            if s["clip"]:
                c = s["clip"]
                m = {"prompt": c["prompt"], "seconds": c["seconds"], "mode": c["mode"], "fps": c["fps"],
                     "lead_hold_s": c["lead"], "sound": c["sound"]}
                if c["end"]:
                    m["end_still"] = self.sid(c["end"])
                if c.get("blend"):
                    m["blend_steps"] = True
                if c.get("fill"):
                    m["fill"] = str(c["fill"])
                d["medium"], d["motion"] = "clip", m
            out.append(d)
        return out

    def moved(self, shots):
        """[(name, old number, new number)]: shots of the plan on disk that this one gives another number although a
        still was drawn under the old one. The stills, the drawings (@draw("S012")) and framings set by hand are all
        keyed by number, so such a shot would silently take another shot's picture and marks."""
        old = {s.get("name"): s["id"] for s in (read_json(self.kit.vis / "shot-plan.json", {}).get("shots") or [])
               if s.get("name")}
        stills = self.kit.vis / "stills"
        return [(s["name"], old[s["name"]], s["id"]) for s in shots
                if s.get("name") in old and old[s["name"]] != s["id"] and (stills / f"{old[s['name']]}.png").exists()]

    def write(self, note="", style_bible="style-bible.md", renumber=False):
        """renumber=True: the shots that change number have had their stills, drawings and hand framings moved to
        the new numbers first (moved() lists them)."""
        shots = self.build()
        moved = self.moved(shots)
        if moved and not renumber:
            raise KitError(
                "pictures are already drawn under these numbers, and the plan would give the shots new ones: "
                + "; ".join(f"{n} {a} -> {b}" for n, a, b in moved[:6]) + (" ..." if len(moved) > 6 else "")
                + ". Stills, drawings and framings are keyed by number. Keep the shots where they are (change a span, "
                  "let a shot return to an earlier picture with reuses, or start one inside a line), or move their "
                  "files to the new numbers and write with renumber=True.")
        for d in shots:                                 # a touch-up is drawn from the picture as it stood, kept once
            base = self.kit.vis / "still-bases" / f'{d["id"]}.png'
            if str(base) in (d.get("refs") or []) and not base.exists():
                own = self.kit.vis / "stills" / base.name
                if not own.is_file():
                    raise KitError(f'{d["name"]} is touched up from its own picture, and it has none yet: draw it '
                                   "from its words first")
                base.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(own, base)
        lock = read_json(self.kit.plans / "direction-lock.json", {})
        plan = {"video": self.kit.video, "treatment": lock.get("treatment"),
                "production_rev": int(lock.get("production_rev") or 1), "style_bible": style_bible, "note": note,
                "shots": shots}
        _write_text_as_it_was(self.kit.vis / "shot-plan.json", json.dumps(plan, ensure_ascii=False, indent=2) + "\n")
        clips = [d for d in shots if d.get("medium") == "clip"]
        return {"shots": len(shots), "own_pictures": sum(1 for d in shots if d.get("frame_prompt")),
                "drawn_scenes": sum(1 for d in shots if d.get("ground")),
                "drawings": sum(1 for d in shots if str(d.get("diagram_or_overlay") or "none").strip().lower()
                                not in ("", "none")),
                "reuses": sum(1 for d in shots if d.get("reuses")), "takes": len(clips),
                "take_seconds": round(sum(d["motion"]["seconds"] for d in clips), 1)}


WORKBENCH_FILES = {"build_script.py": "script", "build_plan.py": "script", "write_notes.py": "script",
                   "answer_read.py": "script", "build_shots.py": "shots",
                   "build_picture.py": "picture", "build_sound.py": "sound"}


def workbench(run, video=1):
    """Copy the builder templates into the run's workbench (a builder already there is left alone). Each copy is
    told where this kit is, so it runs from the run's folder wherever that folder lives."""
    src, made, kept = STUDIO / "reference" / "templates" / "workbench", [], []
    for name, part in WORKBENCH_FILES.items():
        dst = bench(run, video, part) / name
        if dst.exists():
            kept.append(str(dst))
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        text = (src / name).read_text(encoding="utf-8").replace("VIDEO = 1", f"VIDEO = {int(video)}", 1)
        text = text.replace('STUDIO_SCRIPTS = r""', f'STUDIO_SCRIPTS = r"{SCRIPTS.as_posix()}"', 1)
        dst.write_text(text, encoding="utf-8", newline="\n")
        made.append(str(dst))
    return {"ok": True, "made": made, "left_as_they_were": kept,
            "note": "the director's own builders: write the film in them, run them again after every change"}


# ------------------------------------------------------------------------------------------------ command line
def main(argv=None):
    ap = argparse.ArgumentParser(description="The director's kit (manual 04).")
    sub = ap.add_subparsers(dest="cmd", required=True)

    def runp(name, help_):
        p = sub.add_parser(name, help=help_)
        p.add_argument("--run", required=True)
        p.add_argument("--video", type=int, default=1)
        return p

    p = runp("word-time", "when a spoken phrase falls: in the narration's file, on the edit's clock, inside a shot")
    p.add_argument("--line", required=True)
    p.add_argument("--phrase")
    p.add_argument("--end", action="store_true")
    p.add_argument("--rev", action="store_true", help="count from the line's end (a phrase after a spoken figure)")
    p.add_argument("--shot")
    p = runp("still-jobs", "one job file per still, from the shot plan and the locked look")
    p.add_argument("--direct", default="section,map,diagram,chart")
    p = runp("stills", "status | run S001 S004 ... | run --todo [N]: one worker run per still")
    p.add_argument("--wait-commit-gb", type=float, default=0.0)
    p.add_argument("--hours", type=float, default=8.0)
    p.add_argument("--todo", type=int, nargs="?", const=999, default=None,
                   help="with run: the next N stills that have no picture yet (all of them with no N)")
    p.add_argument("what", nargs="+")
    p = runp("clip-jobs", "one job file per shot that moves, from the shot plan's motion (manual 04)")
    p.add_argument("--seed0", type=int, default=7100)
    p = runp("clips", "status | run S012 ... | run --todo [N] | cut [S012 ...] | sheets [S012 ...]: one worker run per take")
    p.add_argument("--wait-commit-gb", type=float, default=0.0)
    p.add_argument("--hours", type=float, default=8.0)
    p.add_argument("--todo", type=int, nargs="?", const=999, default=None,
                   help="with run: the next N shots that need a take (all of them with no N)")
    p.add_argument("--per-s", type=float, default=0.0,
                   help="with sheets: a closer sheet at this many frames a second (6 for a hand or a face), beside the motion sheet")
    p.add_argument("what", nargs="+")
    p = runp("look-trials", "candidate looks tried on real pictures before the look is locked: one picture per worker run, "
                            "then one sheet of them all (never shots of the film)")
    p.add_argument("--items", required=True, help="the trials (a JSON file): items [{id, prompt, look?, upsample?, seed?, refs?}]")
    p = runp("motion-pilot", "a trial take from a picture of this run, with its motion sheet (never a shot of the film)")
    p.add_argument("--name", required=True)
    p.add_argument("--image", required=True)
    p.add_argument("--end-image")
    p.add_argument("--prompt", required=True, help="what happens, in a sentence or more (or @file with the words)")
    p.add_argument("--seconds", type=float, default=4.0)
    p.add_argument("--fps", type=int, default=30, choices=(30, 15))
    p.add_argument("--seed", type=int, default=7001)
    p.add_argument("--wait-commit-gb", type=float, default=0.0)
    p = runp("animatic", "a stretch of the film as a small preview with watch sheets: the real voice over the real "
                         "pictures and takes (the opening, unless --from names another stretch); a proof, never a deliverable")
    p.add_argument("--seconds", type=float, default=75.0)
    p.add_argument("--from", dest="start", type=float, default=0.0,
                   help="start at the cut at or before this second (a key moment, a shot that moves)")
    p.add_argument("--bed", help="a music or ambience file to hear under the voice in the preview")
    p.add_argument("--bed-under-db", type=float, default=18.0)
    p.add_argument("--step", type=float, default=3.0, help="one frame on the sheets for every this many seconds")
    p.add_argument("--out", help="another folder than RUN/workbench/animatic/video-NN")
    p = runp("picture-read", "a packet for one fresh reader who sees only the pictures, in order (manual 06): offered, never required")
    p.add_argument("--file", help="the exported film: the frame it shows in the middle of each shot")
    p.add_argument("--out", help="another folder than a new one outside the run")
    p = runp("shelf", "titles and thumbnails as a viewer meets them: ours among real neighbours, as pictures at phone "
                      "size, for the director first and for fresh readers (manual 06): offered, never required")
    p.add_argument("--items", help="the shelf (a JSON file): items [{id, title, image, ours, words?}], stances [{id, text}]")
    p.add_argument("--name", default="shelf", help="this shelf's folder under RUN/workbench/shelf/")
    p.add_argument("--seed", type=int, default=11)
    p.add_argument("--out", help="another folder for the readers' packets than a new one outside the run")
    p.add_argument("--collect", action="store_true", help="read the readers' answers back into the run, by item")
    p.add_argument("--make", action="store_true", help="first draw our own items that carry a `prompt` and have no "
                                                       "picture yet (the image worker, one picture per run)")
    p = runp("thumbnail", "the finished thumbnail (manual 03): a picture of this run lettered the way the shelf "
                          "mocked it, as RUN/80-deliverables/video-NN/thumbnail/NAME.jpg (under 2 MB) and .png, 1280x720")
    p.add_argument("--image", required=True, help="the picture: made with the image worker, purpose thumbnail")
    p.add_argument("--words", help="the lettering, | for a line break; none when the picture says it alone")
    p.add_argument("--name", default="thumbnail", help="the file name; another name makes an alternative")
    p.add_argument("--words-at", help="x,y of the lettering's top left as shares of the frame (default 0.04,0.05)")
    p.add_argument("--words-size", type=float, help="the letters' height as a share of the frame's (default 0.16)")
    p = runp("paper-cut", "the whole written draft laid out as a viewer would get it, for the director first and, with "
                          "--stances, for fresh readers who trace the experience (manual 06): offered, never required")
    p.add_argument("--stances", help="a JSON file: stances [{id, text}]; without it only the director's copy is made")
    p.add_argument("--name", default="draft", help="this reading's folder under RUN/workbench/paper-cut/video-NN/")
    p.add_argument("--out", help="another folder for the readers' packets than a new one outside the run")
    p.add_argument("--collect", action="store_true", help="bring the readers' traces back into the run, side by side")
    p.add_argument("--relay", action="store_true",
                   help="the listening relay (manual 06): one fresh listener per stop, each handed only the memory the "
                        "one before wrote, and a keeper who retells the whole from the last memory")
    p.add_argument("--from-stop", type=int, help="with --relay: the first stop heard (default: the first stop that "
                                                 "changed since the latest collected relay)")
    p.add_argument("--relay-state", action="store_true", help="whether the script as it stands has been heard clean")
    p = runp("ledger", "this film's row for the films ledger, drafted from its run for its director to finish; "
                       "--add ROW.json puts the finished row in")
    p.add_argument("--add", help="the finished row (a JSON file)")
    p.add_argument("--out", help="where the drafted row is written (RUN/workbench/films-ledger-row-video-NN.json)")
    p.add_argument("--ledger", help="another ledger file than the studio's")
    runp("margins", "each still's border and the scale that hides it")
    p = runp("frames", "contact sheets of frames from an exported film")
    p.add_argument("--file", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("items", nargs="+")
    p = runp("edges", "shots whose still shows its own border in the exported frame")
    p.add_argument("--file", required=True)
    runp("workbench", "copy the builder templates (script, scene plan, notes, answers, shots) into RUN/workbench/")
    p = sub.add_parser("tone", help="a synthesised sustained tone a small speaker can play")
    p.add_argument("--out", required=True)
    p.add_argument("--seconds", type=float, required=True)
    p = sub.add_parser("loop", help="a sound played several times in a row as one file")
    p.add_argument("--src", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--times", type=int, required=True)
    p = sub.add_parser("air", help="a synthesised moving air: a breeze in leaves, or a thin wind outside")
    p.add_argument("--out", required=True)
    p.add_argument("--seconds", type=float, required=True)
    p.add_argument("--low-hz", type=float, default=400)
    p.add_argument("--high-hz", type=float, default=5000)
    p.add_argument("--volume", type=float, default=0.4)
    p.add_argument("--seed", type=int, default=3)
    p = sub.add_parser("sound-look", help="what a sound file holds before it is placed: length, level over time, "
                                          "where its energy lies, how much of it is pitched")
    p.add_argument("files", nargs="+")
    p = sub.add_parser("music-look", help="a piece's own moments (notes, beats, bars, phrases, its air, its ending, "
                                          "its key) and how each take fits its job, cached beside the file")
    p.add_argument("files", nargs="+")
    p.add_argument("--run", help="the run: each piece's asked tempo from its music job, and the narration to compare")
    p.add_argument("--video", type=int, default=1)
    p.add_argument("--bpm", type=float, help="the tempo the piece was asked for (default: from the run's music job)")
    p.add_argument("--meter", type=int, default=4, help="beats in a bar")
    p.add_argument("--narration", help="another narration to set each take's brightness against")
    p.add_argument("--refresh", action="store_true", help="read the files again even when the cache has them")
    p.add_argument("--full", action="store_true", help="every note, beat and bar (by default the lists are cut short)")
    p.add_argument("--no-cache", action="store_true", help="write nothing beside the files (a folder kept as it is)")
    p = runp("music-extend", "a generated piece made longer: a stretch of it played again right after itself, on its bars")
    p.add_argument("--src", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--repeat", type=float, nargs=2, required=True, metavar=("FROM_S", "TO_S"),
                   help="the stretch played again, on the piece's own clock (moved to the nearest bar starts)")
    p.add_argument("--times", type=int, default=1)
    p.add_argument("--why", required=True, help="what the longer piece is for")
    p.add_argument("--no-snap", action="store_true", help="keep the stretch's ends as given, off the bars")
    p = runp("music-choose", "the take of a track that is placed, and why, in the music record")
    p.add_argument("--take", required=True)
    p.add_argument("--why", required=True, help="what this take does for its job that the others do not")
    p = runp("tone-record", "a synthesised tone that belongs to the score, on the music record (placed as music)")
    p.add_argument("--file", required=True)
    p.add_argument("--beats", nargs="+", required=True, help="the beats of the beat map it plays in")
    p.add_argument("--serves", required=True, help="how it carries out those beats' sound direction")
    p = runp("sfx-record", "a bought sound effect in the paid ledger: its prompt, the credits before and after, why")
    p.add_argument("--file", required=True)
    p.add_argument("--prompt", required=True)
    p.add_argument("--credits-before", type=int, required=True)
    p.add_argument("--credits-after", type=int, required=True)
    p.add_argument("--why", required=True, help="what it does that nothing local could make")
    p.add_argument("--seconds", type=float)
    p.add_argument("--loop", action="store_true")
    p.add_argument("--id")
    a = ap.parse_args(argv)

    def emit(doc):
        print(json.dumps(doc, ensure_ascii=False, indent=1))
        return 0 if doc.get("ok", True) else 1
    try:
        if a.cmd == "tone":
            return emit({"ok": True, "file": a.out, "seconds": tone(a.out, a.seconds), "synthesised": True})
        if a.cmd == "loop":
            return emit({"ok": True, "file": a.out, "seconds": loop(a.src, a.out, a.times)})
        if a.cmd == "air":
            return emit({"ok": True, "file": a.out, "synthesised": True,
                         "seconds": air(a.out, a.seconds, a.low_hz, a.high_hz, volume=a.volume, seed=a.seed)})
        if a.cmd == "sound-look":
            return emit({"ok": True, "sounds": [sound_look(f) for f in a.files],
                         "note": "signals, not verdicts: nobody has heard these files"})
        if a.cmd == "music-look":
            return emit(music_look(a.files, a.run, a.video, a.bpm, a.meter, a.narration, a.refresh, a.full,
                                   cache=not a.no_cache))
        kit = Kit(a.run, a.video)
        if a.cmd == "music-choose":
            return emit(choose_take(kit, a.take, a.why))
        if a.cmd == "tone-record":
            return emit(tone_record(kit, a.file, a.beats, a.serves))
        if a.cmd == "sfx-record":
            return emit(sfx_record(kit, a.file, a.prompt, a.credits_before, a.credits_after, a.why, a.seconds, a.loop,
                                   a.id))
        if a.cmd == "music-extend":
            return emit(extend(kit, a.src, a.out, a.repeat[0], a.repeat[1], a.times, a.why, snap=not a.no_snap))
        if a.cmd == "workbench":
            return emit(workbench(a.run, a.video))
        if a.cmd == "word-time":
            line = a.line if a.line.upper().startswith("L") else f"L{int(a.line):03d}"
            out = {"ok": True, "line": line.upper(), "phrase": a.phrase,
                   "narration_s": round(kit.word_time(line.upper(), a.phrase, a.end, a.rev, clock="narration"), 3),
                   "edit_s": round(kit.word_time(line.upper(), a.phrase, a.end, a.rev), 3)}
            if a.shot:
                if a.shot not in kit.shots:
                    raise KitError(f"{a.shot}: not a shot of the edit plan")
                s = kit.shots[a.shot]
                out["in_shot_s"] = round(out["edit_s"] - s["start_s"], 3)
                out["shot"] = {"id": a.shot, "start_s": s["start_s"], "end_s": s["end_s"],
                               "holds_the_phrase": s["start_s"] <= out["edit_s"] < s["end_s"]}
            return emit(out)
        if a.cmd == "still-jobs":
            n = Stills(kit).write_jobs(direct=tuple(x for x in a.direct.split(",") if x))
            return emit({"ok": True, "jobs": n, "folder": str(kit.vis / "jobs")})
        if a.cmd == "stills":
            st = Stills(kit)
            if a.what[0] == "status":
                have, todo = st.status()
                return emit({"ok": True, "made": len(have), "to_make": todo})
            if a.what[0] != "run":
                raise KitError("stills: status, or run")
            ids = a.what[1:] + (st.todo(a.todo) if a.todo is not None else [])
            if not ids:
                return emit({"ok": True, "results": {}, "note": "nothing to draw: name the stills, or --todo"})
            if a.wait_commit_gb and not wait_for_memory(a.wait_commit_gb, hours=a.hours):
                return emit({"ok": False, "error": "the memory the picture maker needs did not come free"})
            return emit({"ok": True, "results": {sid: st.run_one(sid) for sid in ids}})
        if a.cmd == "clip-jobs":
            made = Clips(kit).write_jobs(seed0=a.seed0)
            return emit({"ok": True, "jobs": len(made), "shots": made, "folder": str(kit.vis / "jobs"),
                         "note": "one job per shot whose shot plan says medium clip; none is no fault: how much of a "
                                 "film moves is the director's choice"})
        if a.cmd == "clips":
            cl = Clips(kit)
            what, ids = a.what[0], a.what[1:]
            if what == "status":
                return emit({"ok": True, "shots": cl.state()})
            if what == "sheets":
                ids = ids or [k for k, v in cl.state().items() if v != "no take"]
                if a.per_s:         # a closer look in time, beside the motion sheet
                    return emit({"ok": True, "close_sheets": {sid: cl.close_sheet(sid, a.per_s) for sid in ids}})
                return emit({"ok": True, "sheets": {sid: cl.sheet(sid)["sheet"] for sid in ids}})
            if what == "cut":
                res = cl.cut(ids)
                return emit({"ok": all(v is True for v in res.values()), "cut": res,
                             **({} if res else {"note": "nothing to cut: every take is cut for its shot as the edit plan has it"})})
            if what != "run":
                raise KitError("clips: status, run, cut or sheets")
            ids = ids + (cl.todo(a.todo) if a.todo is not None else [])
            if not ids:
                return emit({"ok": True, "results": {}, "note": "nothing to make: name the shots, or --todo"})
            if a.wait_commit_gb and not wait_for_memory(a.wait_commit_gb, hours=a.hours):
                return emit({"ok": False, "error": "the memory the video maker needs did not come free"})
            return emit({"ok": True, "results": {sid: cl.run_one(sid) for sid in ids}})
        if a.cmd == "look-trials":
            return emit(look_trials(kit, a.items, say=lambda *x, **k: None))
        if a.cmd == "motion-pilot":
            words =Path(a.prompt[1:]).read_text(encoding="utf-8") if a.prompt.startswith("@") else a.prompt
            if a.wait_commit_gb and not wait_for_memory(a.wait_commit_gb):
                return emit({"ok": False, "error": "the memory the video maker needs did not come free"})
            return emit(Clips(kit).pilot(a.name, a.image, words, a.end_image, a.seconds, a.fps, a.seed, say=lambda *x, **k: None))
        if a.cmd == "animatic":
            return emit(animatic(kit, a.seconds, a.out, a.bed, a.bed_under_db, step_s=a.step, start_s=a.start))
        if a.cmd == "picture-read":
            return emit(picture_read(kit, a.file, a.out))
        if a.cmd == "shelf":
            if a.collect:
                return emit(shelf_collect(kit, a.name))
            if not a.items:
                raise KitError("shelf: --items FILE (or --collect once the readers have answered)")
            if a.make:
                drawn = shelf_make(kit, a.items)
                if not drawn["ok"]:
                    return emit(drawn)
            return emit(shelf(kit, a.items, a.name, a.seed, a.out))
        if a.cmd == "thumbnail":
            at = [float(v) for v in a.words_at.split(",")] if a.words_at else None
            return emit(thumbnail(kit, a.image, a.words, a.name, words_at=at, words_size=a.words_size))
        if a.cmd == "paper-cut":
            if a.relay_state:
                return emit(relay_state(kit.run, kit.video))
            if a.collect and read_json(_paper_base(kit) / a.name / "key.json", {}).get("kind") == "relay":
                return emit(paper_relay_collect(kit, a.name))
            if a.relay:
                return emit(paper_relay(kit, a.name, a.from_stop, out_dir=a.out))
            return emit(paper_cut_collect(kit, a.name) if a.collect else paper_cut(kit, a.stances, a.name, a.out))
        if a.cmd == "ledger":
            if a.add:
                return emit({"ok": True, **ledger_add(read_json(a.add), a.ledger)})
            row = ledger_row(kit)
            out = write_json(a.out or kit.run / "workbench" / f"films-ledger-row-video-{kit.video:02d}.json", row)
            return emit({"ok": True, "file": str(out), "row": row,
                         "note": "Drafted from the run's files. The fields named in `yours` are the director's: fill "
                                 "them (and anything a reader or the owner said that the next film should know), "
                                 "then --add this file."})
        if a.cmd == "margins":
            crop = Framing(kit).measure()
            return emit({"ok": True, "stills": len(crop),
                         "border_to_hide": {k: {"scale": v["min_scale"], "px": v["margins_px"]}
                                            for k, v in crop.items() if any(v["margins_px"].values())},
                         "note": "a measure, fooled both ways by snow or a pale sky at the edge: check the framing "
                                 "on the export (edges)"})
        if a.cmd == "frames":
            return emit({"ok": True, "sheets": frames(kit, a.file, a.out, a.items)})
        if a.cmd == "edges":
            found = edges(kit, a.file)
            return emit({"ok": True, "shots_to_look_at": found, "count": len(found),
                         "note": "places to look, never a verdict: snow or a dark thing at the edge reads the same"})
    except KitError as e:
        return emit({"ok": False, "error": str(e)})
    return 0


if __name__ == "__main__":
    sys.exit(main())
