"""The director's scene plan: beat-map.json and blueprint.json, written from the script's sizes.

Run build_script.py first. Each beat's lines and times come from the script as it stands, so this plan follows it:
write what each beat is for, what the viewer feels, sees and hears there (the fields manual 03 asks of a beat and of
the blueprint), and run this file again after every change to the script.
"""
import sys
from pathlib import Path

STUDIO_SCRIPTS = r""    # filled in when the kit copies this file into a run (director_kit.py workbench)
RUN = next(p for p in Path(__file__).resolve().parents if (p / "state.json").is_file())
sys.path.insert(0, STUDIO_SCRIPTS or str(next(p for p in RUN.parents if (p / "scripts" / "director_kit.py").is_file()) / "scripts"))
from director_kit import Lines, write_scene_plan  # noqa: E402

VIDEO = 1
L = Lines.of_script(RUN, VIDEO)    # L.id("a few words of a line") is that line's id, where a field names a line

# B["B01"] = dict(
#     narrative_job="what this beat does for the film",
#     experience="what the viewer feels here",
#     visual_intent="what is seen, and why that picture",
#     sound_direction="what is heard",
#     viewer_question="what the viewer is asking as it ends",
# )
B = {}

# "audience_promise": "...", "central_question": "...", and the blueprint's other fields
BLUEPRINT = {
}

if __name__ == "__main__":
    print(write_scene_plan(RUN, VIDEO, B, BLUEPRINT or None))
