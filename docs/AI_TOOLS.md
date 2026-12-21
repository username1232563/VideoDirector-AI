# Optional AI tools and real integration status

VideoDirector AI keeps upstream projects separate. The installer downloads source code only; it does not silently download multi-gigabyte model weights or install incompatible CUDA/PyTorch builds.

## Included optional tools

| Tool | Purpose | How VideoDirector uses it today |
|---|---|---|
| [ComfyUI](https://github.com/Comfy-Org/ComfyUI) | Local image, video, audio and model workflows | Source download + tool detection. Workflow submission adapter is a next step; no fake render button is exposed. |
| [MuseTalk](https://github.com/TMElyralab/MuseTalk) | Audio-driven lip-sync | Source download + tool detection. Install its own environment and weights using upstream instructions. |
| [faster-whisper](https://github.com/SYSTRAN/faster-whisper) | Local speech transcription | Agent can transcribe imported media and save SRT subtitles when the package is installed. |
| [PySceneDetect](https://github.com/Breakthrough/PySceneDetect) | Scene-boundary detection | Agent can detect cuts and save scene reports when installed. |
| Ollama + Qwen | Local reasoning and tool selection | Agent sends relevant local tools to a tool-capable Qwen model and runs approved allowlisted functions. |

Existing submodules remain OpenCut, OpenCut Classic, OpenDub, VoiceStudio and LTX Desktop. They are still independently built applications, not a shared runtime.

## Install optional source and packages

Run scripts/install-ai-tools.bat, or click **Install extra tools** in the app. The script clones ComfyUI and MuseTalk into tools/optional and installs faster-whisper and PySceneDetect into the Python environment used by the app.

Then follow each upstream project's own Windows installation instructions:
- ComfyUI: create its own environment, install the PyTorch build matching the machine, then install its requirements and chosen model workflows.
- MuseTalk: use its documented environment and download only the model weights you need.
- Ollama: start the local Ollama service and pull a Qwen model that supports tool calling. Choose the installed model in VideoDirector Settings.

## Character continuity and lip-sync

The intended workflow is to keep a project-level character reference set and a character bible (fixed identity traits, wardrobe variations, voice notes and scene-specific changes). ComfyUI workflows can use approved reference images and conditioning to reduce identity drift; MuseTalk can animate mouth movement from an audio track. Neither guarantees a perfect identical character across every frame. Review the result and preserve approved reference images between shots.

The current agent can inspect projects/media, extract audio, transcribe speech, detect scenes and open the installed tools. It does not yet automatically construct arbitrary ComfyUI graphs or run MuseTalk end-to-end. Those adapters need versioned workflow templates and verified model setup before they can be claimed as automatic.

## Safety, privacy and licensing

- Only clone or generate a real person's voice or likeness when you own it or have their explicit permission.
- Keep original footage unchanged; processing creates new project outputs.
- Local tools remain local unless you explicitly configure a remote provider.
- Check each upstream LICENSE, model card, model-weight terms and dependency licenses before commercial use. Code licenses do not automatically cover model weights or training data.
- MuseTalk source code is MIT according to its upstream repository; review the current upstream license and model terms before distributing weights.
- ComfyUI is GPL-3.0; account for its license obligations if redistributing or modifying it.
- faster-whisper is MIT and PySceneDetect is BSD-3-Clause; verify the current upstream files before shipping a combined installer.
