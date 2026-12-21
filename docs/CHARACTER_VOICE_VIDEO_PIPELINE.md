# Character, voice, lip-sync and episode pipeline

## Goal

Keep every upstream repository untouched. VideoDirector owns the orchestration, project manifest, adapters, job tracking and validation. Each external project stays in its own folder and is called through its documented API or CLI. Never patch upstream files to make an integration work.

## Recommended components

| Stage | Component | Role | Integration state |
|---|---|---|---|
| Director | Qwen through Ollama | Understand request, plan scenes, call tools | Existing |
| Character memory | VideoDirector character bible | Fixed identity, reference media IDs, voice notes | Existing |
| Character-conditioned generation | ComfyUI + IPAdapter Plus custom node | Feed one or more approved reference images into a ComfyUI graph | Candidate adapter; workflow must be supplied and tested |
| Identity-preserving video research | PKU-YuanGroup/ConsisID | Research option for identity-preserving text-to-video | Experimental standalone option; not wired in |
| Voice generation | OHF-Voice/Piper | Local TTS, including Norwegian voice models | CLI adapter implemented; runtime and voice model must be configured |
| Lip-sync | TMElyralab/MuseTalk | Drive mouth movement from a rendered clip and generated speech | v1.5 inference adapter implemented; separate environment and weights must be configured |
| Editing/export | FFmpeg | Assemble shots, audio, subtitles and export MP4 | Ordered clip assembly and dialogue audio muxing implemented; richer timeline/mix controls remain |

## External repositories

- ComfyUI: https://github.com/Comfy-Org/ComfyUI
- IPAdapter Plus: https://github.com/cubiq/ComfyUI_IPAdapter_plus
- ConsisID: https://github.com/PKU-YuanGroup/ConsisID
- Piper: https://github.com/OHF-Voice/piper1-gpl
- MuseTalk: https://github.com/TMElyralab/MuseTalk
- FFmpeg: https://github.com/FFmpeg/FFmpeg

IPAdapter Plus is marked maintenance-only by its maintainer and is GPL-3.0. Treat it as an optional ComfyUI extension, not as code to merge into VideoDirector. ConsisID is Apache-2.0 but is a separate research/model stack, not a drop-in ComfyUI node. Piper is GPL-3.0; voice model files have their own licenses. MuseTalk's code is MIT, but verify the licenses/terms for every model and dependency used. Do not assume that a repository license automatically covers model weights, datasets or bundled dependencies.

## Data contract between stages

Each scene should be represented in VideoDirector-owned project data:

- scene_id and scene_number
- character_ids (never names alone)
- fixed_identity copied from the character bible (read-only during scene generation)
- reference_media_ids for each character
- outfit_override, location, action, camera_notes
- dialogue lines, speaker_character_id and language
- generation_workflow_id and generation_job_id
- generated_video_media_id, generated_audio_media_id
- lip_sync_job_id and final_scene_media_id
- validation state and error details

The adapter must resolve character IDs to project-owned reference files, upload those references to ComfyUI, then map the returned ComfyUI image names to the actual reference-image node inputs in the selected API workflow. Never guess node IDs or input names: inspect the workflow graph and require an explicit mapping where it is ambiguous.

## Intended automatic sequence

1. Qwen reads the project character bible and the user's episode request.
2. Qwen writes a structured episode plan and shot list. Fixed identity fields are locked; only outfit/event/location/action fields may vary.
3. The orchestrator validates that every referenced character exists and has at least one usable reference image.
4. For each shot, it uploads the relevant character references and submits the matching ComfyUI API workflow with scene prompt, outfit, camera direction, seed and reference-node overrides.
5. It polls the generation job and imports each finished clip into project media.
6. Piper creates one dialogue audio file per speaker line using the selected installed Norwegian (or other language) voice model. Store voice/model IDs in the project so the same voice is reused.
7. MuseTalk receives the generated clip plus its corresponding dialogue audio, and returns a lip-synced clip.
8. FFmpeg assembles the approved scenes in order, mixes dialogue and background audio, creates subtitles and exports an MP4.
9. The current adapters can generate a voice line, lip-sync a video/audio pair and assemble ordered clips. A full resumable orchestrator that automatically executes every scene from the shot list is still a separate implementation task. Original media is never overwritten.

## Important limitations

- Reference conditioning improves identity consistency but cannot guarantee pixel-identical characters across all shots. For stylized/animated characters, face-only identity models may not preserve the full body, costume or art style.
- ConsisID is not yet integrated and should not be advertised as a working feature until a compatible, tested adapter and model setup exist.
- Piper and MuseTalk are now callable through VideoDirector's tool registry when their runtimes, paths and model files are configured. Downloading source alone does not make them operational.
- A ComfyUI workflow is not universal. It must match the installed base model, node versions, model weights and reference-conditioning method.
- A single RTX 4060-class computer may need lower resolutions, shorter shots, quantized models or CPU fallback. A workflow can be technically integrated but still too slow or memory-heavy for a particular machine.

## Acceptance tests before marking a row "Yes"

1. Generate at least 5 shots with the same two fictional characters and changed outfits/locations; manually review face, hair, body, colors and style.
2. Generate two dialogue lines per character with the same selected voice model and verify audio files and language.
3. Lip-sync each dialogue clip and check duration, face visibility and synchronization.
4. Assemble the clips in the requested order with dialogue, subtitles and audio mix.
5. Restart VideoDirector and confirm the project can resume/retry without losing job IDs or overwriting originals.
6. Run the same test from a clean Windows installation using the documented setup instructions.

Only after these tests pass should the corresponding status become "Yes". A repository being present, cloned or visible in the UI is not proof of a working integration.
