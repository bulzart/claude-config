"""The director's notes on the script (editorial-review.md), with every line reference made current.

Write the notes in TEXT. Name a line as {{a few words of it}}: it becomes that line's id each time this file is run,
so the notes stay right when the script's numbering shifts. __HOLDS__ becomes the list of the script's planned
silences. A passage kept in a file of its own in this folder (what was taken from a doctor's pass, from the reads)
is put in at its mark: PARTS = {"__READS__": "reads-taken.md"}.
"""
import sys
from pathlib import Path

STUDIO_SCRIPTS = r""    # filled in when the kit copies this file into a run (director_kit.py workbench)
RUN = next(p for p in Path(__file__).resolve().parents if (p / "state.json").is_file())
sys.path.insert(0, STUDIO_SCRIPTS or str(next(p for p in RUN.parents if (p / "scripts" / "director_kit.py").is_file()) / "scripts"))
from director_kit import write_notes  # noqa: E402

VIDEO = 1

TEXT = r"""# Editorial review

__HOLDS__
"""

PARTS = {
}

if __name__ == "__main__":
    print(write_notes(RUN, VIDEO, TEXT, PARTS))
