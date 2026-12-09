---
name: improvements-live-in-the-installed-system
description: "The owner's rule of 28 Nov 2026 for /create-video: every reusable improvement goes into the permanent installation, never only into a development folder or a run"
metadata:
  node_type: memory
  type: feedback
  originSessionId: 4d079efa-65b5-4db3-ab36-f9ce5136a283
  modified: 2026-11-28T05:43:56.019Z
---

On 2026-11-28, after the first full film, the owner ordered a "Final Integration Audit" in these words: "I do not want
the latest video's improvements to be a one-time achievement. I want the permanent `/create-video` workflow to retain
ALL valid reusable improvements so every future production benefits automatically." The permanent system is
`C:\Users\Bulzart\.claude\static-studio` with its entry point `C:\Users\Bulzart\.claude\commands\create-video.md`;
`C:\Users\Bulzart\Documents\create-video-dev` is a development and evidence folder only.

**Why:** the audit found they were right to worry. The checks and manuals were installed, but the film's plan files
had been written by helper scripts that lived only in the development folder, and about fifteen lessons were only in a
tracker there. (My reading: I had treated "the film got made" as proof the system held everything.)

**How to apply:**
- A working script for a production lives in `RUN\workbench\` and is built on `STUDIO\scripts\director_kit.py`
  (manual 04, "The director's kit"). Never keep one in `create-video-dev` or a temp folder.
- A helper that a second film would need again is installed in `STUDIO\scripts` with a test and a manual entry, in
  the same piece of work that needed it.
- A lesson goes into the manual or the check it belongs to before a production is called finished; a tracker note
  ("for stage G") does not count as installed.
- Before saying the system is in sync, verify it: `git status` of the installation, a search for outside paths, and
  a run of the tools with the opened files logged. Do not infer it from a finished film or passing tests.
- Never push; commit locally in `C:\Users\Bulzart\.claude`.

See [[create-video-audit-implementation]] for where the trackers, reports and tags are.
