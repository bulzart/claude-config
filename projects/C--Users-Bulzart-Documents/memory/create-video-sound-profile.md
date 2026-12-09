---
name: create-video-sound-profile
description: "user 2026-12-09 - /create-video measures every reference's sound with Demucs stems (sound-profile): music share/level, silences, mastering of the whole video and of the voice; whole-video loudness by the existing meter first, stems beside it; shown in bed-levels and beside-models, never asked"
metadata:
  node_type: memory
  type: project
  originSessionId: 7fc9d62e-0060-451b-ac57-51ba1b5e07fe
  modified: 2026-12-09T19:39:35.562Z
---

The owner, 2026-12-09: "incorporate and implement Demucs when analysing the references ... how much music and
instrumentals our references use ... other patterns ... sound levels and mastering", then "the whole video and the
narration mastering too", then: "dont dismiss the lufs system we already have though, because the whole videos actual
level of loundness has to be measure by both too, just in case demucs cant do it correctly". Later the same day: "yes
connect them but also do comparison to make sure things are accurate".

**What exists:**
- `static_core.py sound-profile --run RUN --refs all` runs after `av-profile` (step A of the command).
- `scripts/stems_worker.py` runs in the ACE-Step venv through `Documents\AI\tools\acestep_python.cmd` (env
  `AWL_STEMS_PYTHON`), under the memory guard, holding the GPU lease "stems". The model is torchaudio
  `HDEMUCS_HIGH_MUSDB_PLUS`, cached at `~/.cache/torch/hub/torchaudio/models/hdemucs_high_trained.pt`.
- `scripts/sound_tools.py` holds the numpy measures (`METHOD_VERSION` sound-profile-2). Output is
  `RUN/20-analysis/sound/V###.json`.
- Connected (display only): `bed-levels` `context.models.music_by_stems` and `models_beside_facts` /
  `beside-models` / `sound-review` `beside_the_models.music_by_stems` show each model's music LU under the voice
  beside this film's music pieces read the same way (`heard_under_voice_db`). No craft-choice issue, no gate.
- Tests: `tests/test_sound_profile.py` (15) and `test_creative_pass.ModelsBesideTests` (the stems row).

**The loudness rule:** the whole video's loudness comes from `loudness_stats` on the source file, the same meter
`master-sound` uses. The same meter on the extracted mix and on the stems added back stands beside it
(`mastering.loudness.by_meter`, `difference_lu`). The bed in the pauses is read from the mix alone and by av-profile
beside the music stem (`cross_checks`).

**Accuracy, checked against the truth 2026-12-09** (scratch scripts `sound_accuracy.py`, `film_accuracy.py` in the
session scratchpad; a real ElevenLabs narration + two real ACE-Step tracks mixed 10-30 LU apart):
- Real film (n5 run's mastered export vs its voice/music/effects rebuilt from project files, corr 0.9985): every
  music piece read 0.9-2.3 LU further under the voice than true (whole film 2.2) -> a model's figure is ~1.5 LU
  low beside our film's; voice LUFS/LRA/tone/evenness exact; music in pauses 1.4 dB; silent and music-under pauses
  counted exactly; moves undercounted (12 vs ~20); ladder share at 20 dB halved (0.14 vs 0.27).
- Test mix: music_lu_under_voice within 1 LU (pulse) / 2 LU (held chord) from 10 to 25 LU under, 1-1.5 too loud at 30.
- Whole-video LUFS, voice LUFS, voice tone, word evenness: within 0.1.
- 50 ms-frame readings (music under words / in pauses) within about 3 dB; floor 30-40 dB under the voice under talk.
- A pulse's frame median reads ~6 dB further under the voice than its LU; a held chord ~1 dB.
- **Fault found and fixed:** Demucs writes -55 to -80 dBFS of its own sound where the mix is quiet or silent (not DC).
  It read as music playing alone and hid every silent pause. Fix: each stem's 50 ms level is capped at the mix's
  + 3 dB (`STEM_OVER_MIX_DB`); the true tracks never exceeded the mix by more than 3.9 dB (99th pct 0.2).
- The voice's pause floor holds leaked music (read -43 to -53 where the room was -60): only
  `in_pauses_with_no_music` reads the room.

**Why:** the cards' `sound_map` had only the gap level from the mixed track, and there was no music share and no
mastering figure for the references.

**How to apply:**
- On a new run, `sound-profile` belongs in step A. A change to sound_tools' measuring bumps `METHOD_VERSION`, which
  re-separates every reference (stems are not kept: about 40 min GPU for 39 refs).
- The numbers are context for the profiles and the sound plan, never targets: see [[scripts-gather-agents-decide]]
  and [[create-video-plain-text-over-python]].
- Related: [[music-detection-feasibility-test]] (the first Demucs limits of 2026-12-04).
