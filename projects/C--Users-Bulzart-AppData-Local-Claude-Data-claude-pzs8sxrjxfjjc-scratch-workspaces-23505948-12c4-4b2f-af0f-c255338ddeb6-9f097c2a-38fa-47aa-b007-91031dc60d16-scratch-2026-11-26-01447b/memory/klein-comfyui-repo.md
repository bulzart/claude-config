---
name: klein-comfyui-repo
description: "What the owner means by the ComfyUI repo under their account: the folder Documents\\klein-comfyui (GitHub bulzart/klein-comfyui, branch main), a standalone copy of the picture worker; when to check and push it"
metadata:
  node_type: memory
  type: reference
  originSessionId: 4d079efa-65b5-4db3-ab36-f9ce5136a283
  modified: 2026-11-28T18:04:50.110Z
---

When the owner says "the ComfyUI repo under my bulzart account" they mean `C:\Users\Bulzart\Documents\klein-comfyui`
(remote `github.com/bulzart/klein-comfyui`, branch `main`). It is not ComfyUI itself: ComfyUI lives in
`C:\Users\Bulzart\Documents\AI\ComfyUI_windows_portable\ComfyUI`, a plain checkout of Comfy-Org's own repository
(v0.44.0 on 28 Nov 2026), which is never pushed anywhere.

The repository holds eight files, a standalone edition of the FLUX 3 Klein picture worker:
`image_worker.py` and `flux3_upsampler_prompts.json` (originals in `C:\Users\Bulzart\.claude\static-studio\scripts\`),
`tools\flux3_python.cmd` and `tools\memguard.py` (originals in `C:\Users\Bulzart\Documents\AI\tools\`), a README and
two example jobs. Its copies of `image_worker.py` and `flux3_python.cmd` differ from the originals in a few lines on
purpose (generic paths, the GPU lease made optional, the production gate only for a job that names a run): never
overwrite them with the originals; carry a change across by hand.

**How to apply:** after any change to one of those four originals, compare with the repository and bring the change
over; push only on the owner's word. Checked on 28 Nov 2026 after the owner's "if we did update comfyui push it too":
none of the four had changed since the repository's last sync (24 Nov 2026, commit `9b0f305`) and it was level with
GitHub. The same evening, on the owner's "Yes, add it", the README got a section on what to do when the memory guard
stops a job (close programs, then enlarge the page file) and was pushed: commit `6dd9132`. See [[create-video-audit-implementation]] and
[[improvements-live-in-the-installed-system]].
