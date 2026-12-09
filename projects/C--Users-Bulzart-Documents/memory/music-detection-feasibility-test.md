---
name: music-detection-feasibility-test
description: "2026-12-04 measured: which local model can tell where music plays in a reference video (AST tagger yes, SAM Audio no for detection); nothing built yet"
metadata:
  node_type: memory
  type: project
  originSessionId: 11d06f87-bc5d-44d7-9e45-e7c8b75496f3
  modified: 2026-12-04T15:38:44.643Z
---

The user asked (2026-12-04, during a /create-video run) whether the installed SAM Audio can tell if songs play in the background of the reference
videos, how much of each video has music, and similar details. Tested on a planted mix (a dry ElevenLabs narration + three ACE-Step beds at known times,
20, 20 and 28 dB under the voice) and on eight complete references. NOTHING was built into any pipeline: the user had not yet said yes.

**Measured:**
- **MIT AST AudioSet tagger** (`MIT/ast-finetuned-audioset-10-10-0.4593`, already in the HF cache; runs in the SAM venv's Python, 5 s windows, 1 s hop,
  class "Music"): music windows scored 0.25-0.75, no-music windows 0.011 at most; threshold 0.13 missed 2 of 71 and gave 0 of 43 false. About 19x real
  time, about 1 GB of GPU. This is the detector to use. Limit: a documentary with footage sound and drones (V010) reads soft scores (0.02-0.3) where a
  bed is clearly there: report "other sound, not classified as music" apart from "music" and "dry".
- **SAM Audio Base** ([[sam-audio-base-install]]): prompt "music" as the target is unusable for detection (it returns the voice as music in many 10 s
  windows). "man speaking" -> residual: silent where no music, and the bed's level right within 1-2 dB (-21.4, -21.0, -30.2 for planted -20, -20, -28),
  but one whole 10 s window missed. 33 s per audio minute, 8.3 GB GPU, 12 GB commit: about 5 hours for 38 references. Use: measuring how loud a bed sits
  under the voice on chosen stretches, never the detector. Its own span predictor (PE-A-Frame, Apache-2.0, 2.0/2.5/6.1 GB) is not downloaded, not tested.
- **Hybrid Demucs** (torchaudio, 50x real time, 1.2 GB GPU): voice leak floor about -41 dB under the voice; reads beds 4-9 dB too low; a -28 dB bed is
  only 4 dB over the floor.
- No model needed: the level in the pauses (or each 10 s window's 5th-percentile level) against the speaking level: about -60 dB = dry, -15 to -30 = a bed.

**Finding on the references:** V004, V007, V017, V022, V027 have NO music (voice + sound effects; pauses fall to -43...-62 dB); V034 music 100 %, V015
97 % (17 stretches, mean 58 s), V010 about 60 % (25 stretches, mean 14 s, uncertain). So "music carries most of the film" is not what every
reference does.

**How to apply:** naming a song stays impossible locally ([[local-neural-fingerprint]]: empty index, hosted recognition off). The user asked on 2026-12-04
to save the report: `C:\Users\Bulzart\.claude\static-studio\runs\20261204-130024-youtube\notes\sam-audio-music-detection-report.md`, with the scripts
(`ast_tag.py` is the working tagger) and small results in `...\notes\music-test\`. Build the feature into the pipeline only on the user's yes.
