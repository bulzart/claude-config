"""The director's answers for the key lines that rest on a claim the research could not fully confirm.

plan-check lists those lines and lays out their entries (claim-wording.json). Answer each here, found by a few of the
line's own words, and run this file after build_script.py, build_plan.py and one plan-check. An entry whose line has
since changed is dropped, and plan-check asks again for the line as it now stands.
"""
import sys
from pathlib import Path

STUDIO_SCRIPTS = r""    # filled in when the kit copies this file into a run (director_kit.py workbench)
RUN = next(p for p in Path(__file__).resolve().parents if (p / "state.json").is_file())
sys.path.insert(0, STUDIO_SCRIPTS or str(next(p for p in RUN.parents if (p / "scripts" / "director_kit.py").is_file()) / "scripts"))
from director_kit import fill_wording  # noqa: E402

VIDEO = 1

# ("a few words of the line", dict(how="hedged", words="the hedge, as the line says it")),
# ("a few words of another line", dict(how="plain", why="what supports the plain wording: which claims, how sure")),
ANSWERS = [
]

if __name__ == "__main__":
    print(fill_wording(RUN, VIDEO, ANSWERS))
