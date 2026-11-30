"""The picture in the edit: how each still is framed and moves, and the drawn layer, timed on the spoken words.

    python build_picture.py                     list the drawings
    python build_picture.py --frame             write frame-crop.json and capcut-images.json (70-edit/video-NN)
    python build_picture.py --write             write the drawings' specs (60-visuals/video-NN/drawings)
    python build_picture.py --sheet S011 ...    preview sheets with the still's own tenths (workbench/sheets)
    python build_picture.py --render [S011 ..]  render the drawings (all, or the named shots)

Run it once the narration is timed and the stills exist. After any change to the shots: build_shots, shot-check,
retime-shots, still-jobs, clip-jobs, `clips cut`, then --frame, --write, --render. A drawing on a shot that moves is
rendered after its take exists (its render is tied to the clip).

What is this film's alone is written here: how its stills move, the framings set by hand, its colours, its drawings.
Where a thing is in a still is read off the still itself (a --sheet shows its tenths), never guessed; a drawing that
names a thing in a picture is looked at on its sheet before it is rendered. A film with many drawings keeps them in
draw_*.py files beside this one (each imports `draw` from here) and imports those files below.
"""
import sys
from pathlib import Path

STUDIO_SCRIPTS = r""    # filled in when the kit copies this file into a run (director_kit.py workbench)
RUN = next(p for p in Path(__file__).resolve().parents if (p / "state.json").is_file())
sys.path.insert(0, STUDIO_SCRIPTS or str(next(p for p in RUN.parents if (p / "scripts" / "director_kit.py").is_file()) / "scripts"))
from director_kit import Drawings, Framing, Kit, breathe, held, hide_band_y  # noqa: E402,F401

VIDEO = 1
kit = Kit(RUN, VIDEO)

# ------------------------------------------------------------------------------------------------ the drawn layer
# The film's own colours by role; with none given every mark is ink.
PALETTE = {}            # {"paper": "#EFE6D2", "ink": "#2B2520", "main": "#C8452E", "alert": "#5B6FB5", "light": "#FFE89A"}
dr = Drawings(kit, palette=PALETTE)
draw = dr.draw

# One maker per shot that has a drawing; each part is timed on the word it belongs to (d.at(line, "phrase")).
# @draw("S008")
# def _(d):                                    # what the viewer is shown here, in a few words
#     d.tag([0.24, 0.15], "January", d.at(3, "minus thirty-seven", lead=0.1))
# DRAWINGS

# ------------------------------------------------------------------------------------------------ framing
BY_HAND = {}            # a framing set by hand wins: "S009": {"scale": [1.3, 1.3], "x": [0, 0], "y": [-0.3, hide_band_y(0.965, 1.3)]}
MINS = {}               # a still whose painted edge needs more than the measure reads: "S023": 1.06
CLIPS = {s["id"] for s in kit.plan.values() if s.get("medium") == "clip"}


def motion(info):
    """How this film's stills move: the film's own rule, written by its director. A shot that moves, a still made
    from the one before it and a still that carries a drawing are held (a drawing rides on its picture). `breathe`
    is one slow small move; a film may hold everything, or move only its places."""
    if info["shot"] in CLIPS or info["chained"] or info["has_drawing"]:
        return held(info)
    return held(info)   # e.g. breathe(info, round(min(0.05, 0.006 * info["dur"]), 3), push_in=info["composition"] == "place-wide")


def frame(write=False):
    fr = Framing(kit, min_scale=1.0, max_scale=1.14, mins=MINS, overrides=BY_HAND)
    crop = fr.measure()
    rows = fr.rows(crop, motion, drawn=set(dr.makers))
    if write:
        fr.write(crop, rows)
    return crop, rows


if __name__ == "__main__":
    a = sys.argv[1:]
    ids = [x for x in a if x.startswith("S")] or None
    if "--frame" in a:
        crop, rows = frame(write=True)
        kinds = {}
        for r in rows:
            kinds[r["kind"]] = kinds.get(r["kind"], 0) + 1
        print(len(crop), "stills measured;", len(rows), "rows;", kinds, "; dissolves",
              sum(1 for r in rows if r.get("transition")))
    elif "--write" in a:
        print(dr.write(), "drawings written")
    elif "--sheet" in a:
        for k, v in dr.sheet(ids).items():
            print(k, v)
    elif "--render" in a:
        dr.write()
        print("all rendered" if dr.render(ids) else "A RENDER FAILED")
    else:
        for name, sid, d in dr.build():
            print(name, sid, len(d.el), "elements", round(d.dur, 2), "s")
