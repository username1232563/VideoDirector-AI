# Autonomous episode director

## What a plain-language episode request is intended to do

For a request such as "Make a new episode with the same characters, but at a party with different outfits", the Qwen director should:

1. Read the active project's character bible, reference-image IDs, previous shot list and media.
2. Inspect local tool availability and the project's saved ComfyUI API workflows.
3. Reuse the existing character profiles. Fixed identity and reference-image assignments are not rewritten; only episode-specific clothing, setting, action, camera direction and dialogue change.
4. Plan a coherent episode (3-8 scenes by default) and save it as `scripts/shotlist.json`.
5. Select a suitable existing video-output workflow and submit each scene to ComfyUI.
6. Generate dialogue with the configured Piper model.
7. Use MuseTalk when its complete local environment and weights are configured. Otherwise attach the dialogue audio without lip-sync.
8. Assemble the scene clips into a new MP4 with FFmpeg and save a `production.json` run manifest.

The chat agent has an eight-round tool-call budget so it can inspect, plan, save and launch a complete episode without running out of turns as quickly.

## What must already be configured

- A project with saved character profiles.
- At least one valid reference image for every character used in the episode.
- A ComfyUI server running locally.
- An imported ComfyUI **API-format** workflow that produces video.
- The workflow must expose one `LoadImage` node per character in each scene, and those nodes must actually feed a suitable reference-conditioning path. Merely having a `LoadImage` node does not guarantee identity conditioning.
- Piper installed in the Python environment used by VideoDirector and a valid `.onnx` voice model.
- FFmpeg available on PATH.
- MuseTalk source, its separate compatible Python environment, model weights and configuration only if lip-sync is required.

## Honest capability boundaries

- The current episode renderer uses one configured Piper voice model for all dialogue. Character-specific voice routing is not implemented.
- If MuseTalk is not fully configured, the app muxes audio into the clip; it does not animate mouth movement.
- Reference conditioning improves continuity but cannot guarantee identical faces, bodies, clothing details or art style across generated shots.
- The renderer runs scenes sequentially and writes a manifest, but it does not yet resume a failed run from the last completed scene.
- A workflow's compatibility is determined by its installed ComfyUI nodes, model weights and graph wiring. The app cannot make an arbitrary workflow into a video generator automatically.
- OpenCut, OpenDub, VoiceStudio and LTX Desktop remain separate upstream applications. They are not all automatically chained into this episode renderer.
- CI tests validate the orchestration logic with mocked ComfyUI/Piper/MuseTalk calls. They do not prove that inference succeeds on a particular PC or GPU.

## First real-world acceptance test

Use two fictional characters with clear reference images. Ask Qwen for a new party episode with different outfits. Confirm that the existing character profiles remain unchanged, the new shot list is saved, each scene is generated, dialogue is created, lip-sync status is reported accurately, the export plays with audio, and the manifest lists every scene and output. Repeat after restarting the app. Do not mark the full workflow as production-verified until this test succeeds on a clean Windows setup.
