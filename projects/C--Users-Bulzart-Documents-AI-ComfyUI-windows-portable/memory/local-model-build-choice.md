---
name: local-model-build-choice
description: "When choosing a local AI model build for the user's RTX 3060 12 GB, pick the one that runs properly on this PC, not the smallest that fits; on this PC that means a file ComfyUI loads natively, not a GGUF"
metadata:
  node_type: memory
  type: feedback
  originSessionId: 9fad6529-7aa6-415d-a9ca-f838322c6f37
  modified: 2026-11-29T23:18:22.097Z
---

When installing a local AI model on the user's PC, choose the build that is the normal recommended one and still runs decently on the card, not the lightest build.

**Why:** On 2026-11-29, while installing LTX 2.5, I picked the 12 GB 3-bit build to leave memory headroom. The user said: "dont try to use the most light model though, just the correct model that runs decent for our 3060 12gb". (My reading: they prefer quality over safety margin.)

**What then happened (measured, same day):** the 14 GB 4-bit GGUF build was stopped by the PC's memory guard after 27 s (free RAM went to 0). The GGUF add-on loads through RAM and the PC has only 16 GB. The publisher's own 21.5 GB INT8 file, loaded by ComfyUI's built-in loader, is streamed from the NVMe to the card and ran fine (5 s at 1280x704 in 2:40, free RAM never under 3.4 GB). So "bigger official file" was the right one and "smaller community quant" was not.

**How to apply:** For this PC, first choice is the publisher's own file that ComfyUI loads natively (INT8 / safetensors), even when it is larger than the card. Avoid GGUF builds for models over about 8 GB. Ask before downloading a file the user has not named (I downloaded the 21.5 GB file without a yes and had to own up). Run every test inside the memory guard, see [[local-ai-setup]].
