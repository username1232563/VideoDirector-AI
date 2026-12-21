# Optional AI tools and local production pipeline

VideoDirector AI keeps upstream projects separate. The installer downloads source code only; it does not silently download multi-gigabyte model weights or install incompatible CUDA/PyTorch builds.

## Tool integrations

| Tool | Purpose | Current integration |
|---|---|---|
| [OpenCut](https://github.com/OpenCut-app/OpenCut) + OpenCut Classic | Timeline editing | Existing source submodules; launch handoff |
| [OpenDub](https://github.com/estebanstifli/OpenDub) | Dubbing | Existing source submodule; launch handoff |
| [VoiceStudio](https://github.com/debpalash/VoiceStudio) | Voice tools | Existing source submodule; launch handoff |
| [LTX Desktop](https://github.com/Lightricks/LTX-Desktop) | AI video generation | Existing source submodule; launch handoff |
| [ComfyUI](https://github.com/Comfy-Org/ComfyUI) | Local image, video, audio and model workflows | Local API status, API-workflow import, workflow submission, job status and output import |
| [MuseTalk](https://github.com/TMElyralab/MuseTalk) | Audio-driven lip-sync | Optional source download; separate environment and weights required |
| [faster-whisper](https://github.com/SYSTRAN/faster-whisper) | Local speech transcription | Agent can transcribe media and save SRT subtitles |
| [PySceneDetect](https://github.com/Breakthrough/PySceneDetect) | Scene-boundary detection | Agent can detect cuts and save reports |
| Ollama + Qwen | Local reasoning and tool selection | Local chat, tool calling, persistent chat history and project context |

Qwen chooses relevant allowlisted tools automatically; it does not run every tool for every message. The agent never receives an arbitrary shell-command tool.

## Install optional tools

Run scripts/install-ai-tools.bat, or click **Install extra AI tools** in the app. The script clones ComfyUI and MuseTalk into tools/optional and installs faster-whisper and PySceneDetect into the Python environment.

Then follow each upstream project's own Windows installation instructions:
- ComfyUI: create its own Python environment, install the PyTorch build matching your GPU, install its requirements and download the models needed by your chosen workflow.
- MuseTalk: use its documented environment and download its model weights separately.
- Ollama: start the local Ollama service and pull a Qwen model that supports tool calling. Select that model in VideoDirector Settings.
- FFmpeg: install FFmpeg and make sure ffmpeg and ffprobe are on PATH.

## Use ComfyUI generation from chat

1. Start ComfyUI with its local API enabled (default address http://127.0.0.1:8188).
2. In ComfyUI, export a workflow using its API-format JSON export, not the regular canvas workflow export.
3. Open a VideoDirector project and import the JSON file alongside your media.
4. Import reference images into the same project. Ask the AI Director to create or read a character profile and preserve the character's fixed identity.
5. Ask it to list the project's ComfyUI workflows and generate the requested scene. It can upload an image reference, fill workflow placeholders ({{PROMPT}}, {{NEGATIVE_PROMPT}}, {{SEED}}), apply node input overrides, submit the job and import the generated outputs.
6. If a workflow requires custom nodes or models that are missing in ComfyUI, install those in ComfyUI first.

A workflow must be designed for the model and task you want. The app cannot guess the right node graph or install every model weight automatically.

## Character continuity and lip-sync

Project character profiles store visual descriptions, fixed identity details, default outfits, voice notes and reference image IDs. Shot lists can vary event, outfit, location, action and dialogue while keeping the fixed identity details attached to each character. ComfyUI reference workflows can help reduce identity drift, but cannot guarantee identical characters in every frame.

MuseTalk can be used for audio-driven lip-sync after its separate environment and models are installed. It is not yet an automatic end-to-end adapter in VideoDirector; open its installed source and follow its upstream run instructions. OpenDub and VoiceStudio remain separate tools.

## Current limitations

- The app has local Qwen tool calling, chat history, project context, character bibles, shot lists, media inspection, frame extraction, contact sheets, proxy creation, clip trimming, audio normalization, transcription, scene detection and ComfyUI API workflow execution.
- MuseTalk is downloaded and listed, but the app does not yet drive its full inference pipeline automatically.
- OpenCut, OpenDub, VoiceStudio and LTX Desktop are launched through their own documented build/install commands; the app does not pretend their project formats are already interchangeable.
- Model weights are not included in the EXE or ZIP. Model selection, GPU memory use, and speed depend on the workflow and model.

## Safety, privacy and licensing

- Only use a real person's face or voice when you own it or have their explicit permission.
- Keep original footage unchanged; processing creates new project outputs.
- Local tools remain local unless you explicitly configure a remote provider.
- Check each upstream LICENSE, model card, model-weight terms and dependency licenses before commercial use. Code licenses do not automatically cover model weights or training data.
- MuseTalk source code is MIT according to its upstream repository; review current upstream model terms before distributing weights.
- ComfyUI is GPL-3.0; account for its license obligations if redistributing or modifying it.
- faster-whisper is MIT and PySceneDetect is BSD-3-Clause; verify current upstream files before shipping a combined installer.
