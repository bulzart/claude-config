---
name: create-video-improvements-must-be-permanent
description: "every reusable /create-video improvement must live in static-studio, never only in a run folder or scratchpad; prove it with a fresh run before finishing"
metadata:
  node_type: memory
  type: feedback
  originSessionId: 9fad6529-7aa6-415d-a9ca-f838322c6f37
  modified: 2026-12-01T07:43:43.691Z
---

The user said (30 Nov 2026, during the LTX 2.5 + creative upgrade job, as a pasted note): "Strictly ensure that every
workflow-wide improvement, correction, or optimization is permanently integrated into the reusable `/create-video`
workflow and its `C:\Users\Bulzart\.claude\static-studio` directory". "Do not leave reusable improvements exclusively in
temporary files, development folders, scratchpads, or run-specific implementations." "Before finishing, verify that a
fresh execution actually loads and uses the updated permanent components without depending on temporary or run-specific
files."

**Why:** earlier jobs improved one run (helper scripts in the run's workbench, lessons in notes) and the next run did
not get them. The user wants every future run, in any niche, to benefit automatically.

**How to apply:** while working on a /create-video run, keep a list of anything written for that run that another run
would also want (helper scripts, authoring patterns, lessons, fixes to checks). Before saying the job is done: move each
into `static-studio` (scripts, manuals, templates, tests) or the command file, make the run use the permanent copy, and
run a fresh execution that shows only permanent files are loaded (no run folder, scratchpad or dev folder on the path).
A film's own content (its lines, its shots) is not a workflow improvement and stays in the run. My reading: a lesson
from one film goes in only if it would hold in another niche (the user said this earlier too). See [[local-ai-setup]].

They sent the same note again on 2026-12-01, just before the potato film's commits. Audit every scratch and workbench
script written since the last commit, fix-round analysis scripts included: that audit found a "which placed sounds
sit under this measured change" helper I had written twice for two cuts (now in cut-diff) and the owner's words
filled into the films ledger by hand (now drafted by the kit). A helper written again for the next cut is the
clearest sign it belongs in static-studio. Prove it with a fresh process from a neutral folder (`python -v` shows
which files load) and the real command on a copy of the run's records, never on the released run itself.

On 2026-12-05 (the subject-selection work) the owner added: "Do not leave improvements uncommitted or dependent on
temporary files; create an appropriate recoverable local checkpoint, but don't push remotely without authorization."
So a finished piece of studio work ends with a local commit in `C:\Users\Bulzart\.claude` (the repo's working
branch is `pc`; commit there, only the files of the work, in the log's own style "create-video: ..."), and never a
push unless they ask. Exercise outputs kept as proof go into `static-studio/tests/fixtures`, not a scratchpad.
