"""The director's answers to a read (reviews/<kind>-r<N>-answers.json), with lines named by their words.

A reader's findings use the line numbers of the script they read. After the script is revised those numbers may
belong to other lines, so a line is named here by a few of its words: L("...") is its id as the reader had it,
N("...") its id in the script now. Keep one copy of this file for each read (answer_read_r2.py ...), with ROUND set.
"""
import sys
from pathlib import Path

STUDIO_SCRIPTS = r""    # filled in when the kit copies this file into a run (director_kit.py workbench)
RUN = next(p for p in Path(__file__).resolve().parents if (p / "state.json").is_file())
sys.path.insert(0, STUDIO_SCRIPTS or str(next(p for p in RUN.parents if (p / "scripts" / "director_kit.py").is_file()) / "scripts"))
from director_kit import Answers  # noqa: E402

VIDEO = 1
KIND, ROUND = "script", None    # ROUND None: the last read of this kind on record


def main():
    a = Answers(RUN, VIDEO, KIND, ROUND)
    L, N = a.L, a.N  # noqa: F841
    # a.answer("F1", "revised", [L("words of the line as the reader had it")], "what was changed, and why it answers the finding")
    # a.answer("F2", "kept", [L("words of the line")], "why it stays as it is", kept_because="subjective")
    # (a final read: a.answer("F3", "revised", [], "what was changed", where=["S060", "L043", "05:36-05:45"],
    #                          verified="what the new export shows there, seen on cut-diff's sheet"))
    # (a final read, a change no finding asked for, measured by cut-diff:
    #  a.other_change("sound", ["01:14-01:17"], "why it was made", "what the new export shows there"))
    # (kept_because "marginal": the problem is real, but what a viewer would gain is small beside what another cut risks)
    # a.reconcile("B01", "same", "what the reader took from the beat, beside what was planned")
    # a.notes({"a few words of a changed line as it stands now": "what the change kept, and what it changed"})
    print(a.save())


if __name__ == "__main__":
    main()
