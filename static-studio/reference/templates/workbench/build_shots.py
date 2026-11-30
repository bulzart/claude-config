"""The director's shot plan: every picture of the film and every shot that moves, written to shot-plan.json.

Shots are named here and numbered in order when the plan is written, so one can be added or cut without renumbering.
A shot's lines are found by a few of their words, and a cut inside a line by the phrase it falls on, so the plan
follows the script. Run after build_script.py and build_plan.py, then shot-check; once the narration is timed, run
retime-shots again after every rewrite of the plan.

    shot(name, beat, start, end, comp=, fam=, new=, prompt= | reuses=, refs=, overlay=, cont=, clip=take(...))

start: a few words of the shot's first line, or (those words, the phrase inside that line the shot starts on).
end: a few words of its last line (left out: the first). prompt: the picture, described as what is there.
reuses: the name of an earlier shot whose picture comes back. refs: earlier shots this picture is drawn from.
clip=take(what moves, seconds, mode="i2v" | "flf", lead=seconds the first frame is held, sound="keep" | "drop",
end=the shot whose still an flf take ends on (its own name holds the subject in place), blend=True to dissolve the
jumps its motion sheet shows): only where the viewer gains from watching it happen.
"""
import sys
from pathlib import Path

STUDIO_SCRIPTS = r""    # filled in when the kit copies this file into a run (director_kit.py workbench)
RUN = next(p for p in Path(__file__).resolve().parents if (p / "state.json").is_file())
sys.path.insert(0, STUDIO_SCRIPTS or str(next(p for p in RUN.parents if (p / "scripts" / "director_kit.py").is_file()) / "scripts"))
from director_kit import ShotPlan  # noqa: E402

VIDEO = 1
P = ShotPlan(RUN, VIDEO)
shot, take = P.shot, P.take

# Words every picture of this film shares (its light, a thing that returns), written once and used in the prompts:
# LIGHT = "..."

# shot("first-look", "B01", "a few words of its line", comp="place-wide", fam="establish",
#      new="what the viewer sees here for the first time", prompt=f"{LIGHT} What is in the picture, plainly.",
#      clip=take("What moves and what does not. The camera in one instruction. The sound last.", 5, sound="keep"))
# shot("close", "B01", ("a few words of the line", "the phrase the cut falls on"), comp="object-close", fam="detail",
#      new="...", prompt="...")
# shot("first-look-again", "B05", "a few words", comp="place-wide", fam="callback", reuses="first-look", new="...")
# SHOTS

if __name__ == "__main__":
    print(P.write(note="what every picture of this plan has in common, in a sentence"))
