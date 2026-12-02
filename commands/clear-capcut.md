---
description: Clear CapCut's projects off the disk (every project folder and the files inside it, CapCut's recycle bin, their lines in CapCut's project list, and the proxies and caches made from them), keeping the template every project is cloned from and every exported video.
disable-model-invocation: true
---

# /clear-capcut

Deletes CapCut's projects for good, to free the space they take. The owner asked for this command on 2026-12-01 and
said there is no need to confirm: running it is the go-ahead, so do not ask again.

1. Run it:

   ```bash
   python -X utf8 "$HOME/.claude/static-studio/scripts/capcut_clean.py" --delete
   ```

   Without `--delete` it only lists what would go.
2. If it refuses because CapCut is running (or it cannot tell), ask the owner to close CapCut and run `/clear-capcut`
   again. Never close CapCut yourself: a project open in it may hold unsaved work.
3. Tell the owner in plain words: how many projects went and how much space was freed (`freed`), what was kept and
   why (the template; any project holding a video the size of an export, by name; the exported videos), and anything
   it could not delete (`errors`).

What it deletes:
- every project folder in CapCut's projects folder, with everything inside it, and the projects in CapCut's recycle bin;
- their lines in CapCut's project list, so CapCut lists nothing that is gone, and old copies of that list;
- the proxies CapCut made for the projects' media, and its waveforms, frame thumbnails, import cache and preview renders.

What it never touches:
- the template every new project is cloned from (`capcut.template_draft` in each pipeline's config): without it no
  pipeline can make a project;
- exported videos: the runs' deliverables, CapCut's own Videos folder, and CapCut's smart-crop renders
  (`Cache/SmartCrop`, named like exports). A project holding a video over 100 MB is kept and named;
- CapCut itself (the app, its effects, fonts, images, settings and logs), and the runs' own records.

A run whose CapCut project is gone keeps its records and its exports, and a released film stays released. To edit
one again, build its project afresh from the run's files, as its pipeline does (for `/create-video`: `capcut-name`,
the clone, `capcut-prep`, then `capcut-build`).
