---
name: create-video-sound-profile
description: "user 2026-12-09 - /create-video measures every reference's sound with Demucs stems (sound-profile): music share/level, silences, mastering of the whole video and of the voice; whole-video loudness by the existing meter first, stems beside it"
metadata:
  node_type: memory
  type: project
  originSessionId: 7fc9d62e-0060-451b-ac57-51ba1b5e07fe
  modified: 2026-12-09T19:09:35.977Z
---

The owner, 2026-12-09: "incorporate and implement Demucs when analysing the references ... how much music and
instrumentals our references use ... other patterns ... sound levels and mastering", then "the whole video and the
narration mastering too", then: "dont dismiss the lufs system we already have though, because the whole videos actual
level of loundness has to be measure by both too, just in case demucs cant do it correctly".

**What exists:**
- `static_core.py sound-profile --run RUN --refs all` runs after `av-profile` (step A of the command).
- `scripts/stems_worker.py` runs in the ACE-Step venv through `Documents\AI\tools\acestep_python.cmd` (env
  `AWL_STEMS_PYTHON`), under the memory guard, holding the GPU lease "stems". The model is torchaudio
  `HDEMUCS_HIGH_MUSDB_PLUS`, cached at `~/.cache/torch/hub/torchaudio/models/hdemucs_high_trained.pt`.
- `scripts/sound_tools.py` holds the numpy measures. Output is `RUN/20-analysis/sound/V###.json`.
- Tests: `tests/test_sound_profile.py` (14 tests).

**The loudness rule:** the whole video's loudness comes from `loudness_stats` on the source file, the same meter
`master-sound` uses. The same meter on the extracted mix and on the stems added back stands beside it
(`mastering.loudness.by_meter`, `difference_lu`). The bed in the pauses is read from the mix alone and by av-profile
beside the music stem (`cross_checks`).

**Measured on this PC:**
- V014, 166 s, took 12.7 s in total, 4.7 s of it separation.
- A full run averages about 1 minute per reference. Most of that is the eight EBU meter passes and the scans, not
  the GPU.
- Stems added back sit about -21 dB from the mix (Demucs's own imperfection; no offset; chunk seams about 4 dB
  rougher than mid-chunk).

**Why:** the cards' `sound_map` had only the gap level from the mixed track, and there was no music share and no
mastering figure for the references.

**How to apply:**
- On a new run, `sound-profile` belongs in step A.
- The numbers are context for the profiles and the sound plan, never targets: see [[scripts-gather-agents-decide]]
  and [[create-video-plain-text-over-python]].
- Related: [[music-detection-feasibility-test]] (Demucs limits: about -41 dB voice leak; beds under talk read
  4-9 dB low).
