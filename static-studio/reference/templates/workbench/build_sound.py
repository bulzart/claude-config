"""The sound of the film: every bed and single sound placed on its spoken word, its level baked into a copy.

    python build_sound.py prep      make the synthesised pieces and the loops (local, ffmpeg; nothing bought)
    python build_sound.py look      what each sound file holds (sound-look): looked at before it is placed
    python build_sound.py plan      write the level plans and print the cue list
    python build_sound.py bake      bed-levels for both plans, then sound-placements.json

The cue sheet (40-plans/video-NN/outline.md) and each beat's sound direction are carried out here: a cue is tied to
a spoken word (W), a shot (S) or a held silence (kit.pause), never to a number read off a clock, so it follows the
edit when the edit is retimed. Run it once the narration is timed; run plan and bake again after every retime.

Music carries most of the film, with purpose (manual 05, "Music carries most of the film"): read each piece's own
moments before placing it (director_kit.py music-look FILE: its notes, bars, phrases and ending), place a moment on
its mark where the moment matters (land=, end_on=), and declare each stretch left without music with what the
silence does there (so.bare). After bake, static_core.py score-map --run RUN --video NN shows every entrance and exit
against the words, cuts and held silences, the strongest notes, the themes and the stretches without music.

Plan the world's sound as if the takes of the shots that move will bring none (manual 05); a take's kept sound is
looked at like any other file before it is placed. Say in each cue's reason what the viewer hears and why there. A
synthesised piece (air, tone, room) is said to be synthesised, in its reason and in music-provenance.json.
Nobody hears anything here: levels come from bed-levels and sound-review, and the report says so.
"""
import json
import sys
from pathlib import Path

STUDIO_SCRIPTS = r""    # filled in when the kit copies this file into a run (director_kit.py workbench)
RUN = next(p for p in Path(__file__).resolve().parents if (p / "state.json").is_file())
sys.path.insert(0, STUDIO_SCRIPTS or str(next(p for p in RUN.parents if (p / "scripts" / "director_kit.py").is_file()) / "scripts"))
from director_kit import Kit, Sound, air, loop, media_seconds, room_tone, sound_look, tone, tone_record  # noqa: E402,F401

VIDEO = 1
kit = Kit(RUN, VIDEO)
SFX, MUS = kit.sfx, kit.edit / "music"


def prep():
    """The pieces made here: a moving air, a held tone the music maker cannot hold, a room, a loop of a short sound."""
    SFX.mkdir(parents=True, exist_ok=True)
    made = {
        # weather that leaves the words their bands is dark: a low wind, its band chosen for the place
        # "wind-low.wav": air(SFX / "wind-low.wav", 36, low_hz=150, high_hz=1000, seed=3),
        # "held-a.wav": tone(MUS / "held-a.wav", 27, partials=((220.0, 0.30, 0), (440.0, 0.16, 0.5)), fade_s=3.0),
        # "room.wav": room_tone(SFX / "room.wav", kit.edit_plan["edit_duration_s"] + 2),
        # "stream-loop.wav": loop(SFX / "stream.mp3", SFX / "stream-loop.wav", 5),
    }
    for k, v in made.items():
        print(f"{k:22s} {v:6.1f} s")
    # a held tone that belongs to the score goes on the music record (synthesised) and is placed as music
    # tone_record(kit, MUS / "held-a.wav", ["B06"], "one long held note under the held silence, no tune, nobody speaking")


def look():
    files = sorted(p for p in SFX.iterdir() if p.suffix in (".wav", ".mp3")) if SFX.is_dir() else []
    files += sorted(MUS.glob("*.wav")) if MUS.is_dir() else []
    for f in files:
        s = sound_look(f)
        if not s["has_sound"]:
            print(f.name, "NO SOUND")
            continue
        print(f"{f.name:24s} {s['seconds']:6.1f} s  level {s['level_db']:6.1f} dB  under 200 Hz "
              f"{s['energy_share']['0-200 Hz']:.2f}  on a phone {s['phone_loss_db']:+.1f} dB  "
              f"pitched frames {s['pitched']['share_of_frames_pitched']}")


def cues():
    so = Sound(kit)
    W, S = so.W, so.S       # W(line, "phrase", end=False, rev=False): when a word is spoken; S("S012", end=False): a shot's cut
    # Levels start at the sound standard (manual 05, "The sound standard"), each read by the bed's body where it plays:
    # music about 20 dB under the voice and whole (19 at an entrance it leads, 22-23 where it thins; closer than 19 only
    # with standard_why); a held tone 19-22; a room about 36; a wind or a breeze 18-20 only when it is dark (the
    # example's weather sat about 38 dB under the voice where the words are carried), a bright air far lower or made
    # dark (air(..., low_hz=, high_hz=)); any other bed 15 or more. A bed that is not music steps its top back under the
    # words where it needs it; a rustle or a scratch under the words asks for it (bands=True), a hit never does. A harsh
    # top or a rumble is the director's EQ (high_cut= / low_cut=, Hz). A bed meant to be heard rises where nobody speaks
    # (lift; moves for several rises and dips). The narration itself is never touched.
    # so.bed("wind", SFX / "wind-low.wav", 0.0, W(7) + 2.0, 20, "what the viewer hears and why here", fade_out=2.5,
    #        kind="ambience")
    # so.bare(0.0, W(7) - 0.3, "the place and the voice alone before the story turns; the music's entrance is the turn")
    # so.bed("walk", MUS / "T1.wav", W(7) - 0.3, W(19, end=True) + 0.3, 20, "what the music does for this stretch",
    #        land=(2.35, W(7)), motif="walk",    # the phrase's first strong note (music-look) on the turn's first word
    #        moves=[{"by_db": 8, "why": "nobody speaks and the picture is watched",
    #                "moments": [[kit.pause(12)["silence_from_s"], kit.pause(12)["silence_to_s"]]]},
    #               {"by_db": -4, "why": "it steps back for the plain explanation and stays there",
    #                "moments": [[W(15) - 1.0, W(15)]], "to_end": True}])
    # so.bed("tune", MUS / "T3.wav", W(21, "now") - 0.05, W(24, end=True) + 0.7, 20, "the whole tune at last, on 'now'",
    #        end_on=(41.8, W(24, end=True)), motif="tune")    # its phrase ends on the punchline's last word
    # so.cross("walk", "tune")    # where two pieces overlap: an equal-power handover across the overlap
    # so.fx("knife", "knife.mp3", W(13, "cut one open") - 0.05, 6, "the action the viewer sees, on its word")
    # so.fx("leaves", "leaves.mp3", W(5, "through the leaves"), 12, "a hand in the leaves, under the words", bands=True)
    # CUES
    return so


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "plan"
    if cmd == "prep":
        prep()
    elif cmd == "look":
        look()
    else:
        so = cues()
        if cmd == "plan":
            so.plans()
            for b in sorted(so.beds, key=lambda x: x["at"]):
                print(f"{b['id']:15s} {b['at']:7.2f}-{b['end']:7.2f} {b['kind']:8s} -{b['under']:2d} dB "
                      f"src {b['src']:6.2f} {kit.beats_of(b['at'], b['end'])}{' LIFT' if b['lift'] else ''}"
                      f"{' MOVES' if b.get('moves') else ''}{' tempo ' + str(b['tempo']) if b.get('tempo', 1) != 1 else ''}")
            for f in sorted(so.sounds, key=lambda x: x["at"]):
                print(f"{f['id']:15s} {f['at']:7.2f} sound    -{f['under']:2d} dB  {f['purpose'][:70]}")
            for x in so.bare_spans:
                print(f"{'(no music)':15s} {x['from_s']:7.2f}-{x['to_s']:7.2f} {x['why'][:70]}")
            print(len(so.beds), "beds,", len(so.sounds), "sounds,", len(so.bare_spans), "stretches without music")
        elif cmd == "bake":
            out = so.bake()
            print("placements written:", len(out["beds"]), "beds,", len(out["sfx"]), "sounds")
            for name in ("bed-levels.json", "sfx-levels.json"):
                d = json.loads((kit.edit / name).read_text(encoding="utf-8"))
                for t in d.get("tracks") or []:
                    print(f"{t['id']:15s} file {t.get('file_lufs')} LUFS, gain {t.get('gain_db')} dB")
