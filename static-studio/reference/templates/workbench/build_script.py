"""The director's working draft of the narration, written to script.json.

Write the film here, beat by beat, as it would be said to one person, and run this file again after every change. It
numbers the lines, sizes every beat against the locked length, ties each claim to the lines that say it and keeps
what the other builders need (workbench/script/sizes.json, lines.json). A line is plain text; a line the film stays
silent after is (text, hold(...)). The other builders name a line by a few of its own words, so they follow the
script when its numbering shifts: after a change here, run them again (build_plan.py, write_notes.py, build_shots.py).

A tool, not a rule: a director who would rather write script.json by hand does that.
"""
import sys
from pathlib import Path

STUDIO_SCRIPTS = r""    # filled in when the kit copies this file into a run (director_kit.py workbench)
RUN = next(p for p in Path(__file__).resolve().parents if (p / "state.json").is_file())
sys.path.insert(0, STUDIO_SCRIPTS or str(next(p for p in RUN.parents if (p / "scripts" / "director_kit.py").is_file()) / "scripts"))
from director_kit import hold, write_script  # noqa: E402

VIDEO = 1

# ("B01", [
#     "The first line, as you would say it to one person.",
#     ("A line the film then stays silent after.",
#      hold(1.5, "edit", "what the silence is for", "what is seen while it lasts", "what is heard while it lasts",
#           "how this line lands", "how the next line starts")),
# ]),
BEATS = [
]

# A delivery cue covers the line it is written in. Say here when one covers more or less: {the whole line: its scope}.
CUE_SCOPE = {
}

# Every claim the script says: {claim id: [a few words of each line that says it]}.
CLAIM_LINES = {
}

if __name__ == "__main__":
    r = write_script(RUN, VIDEO, BEATS, cue_scope=CUE_SCOPE, claim_lines=CLAIM_LINES or None)
    for s in r["sizes"]:
        print(s)
    print("lines", r["lines"], "| words", r["words"], "| held", r["holds_s"], "s | at the planned pace", r["forecast_s"],
          "s |", "changed" if r["changed"] else "unchanged")
