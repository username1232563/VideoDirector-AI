# VideoDirector AI

A local-first video production workspace that brings together established open-source editing, dubbing, voice and AI-video tools.

## Start on Windows

1. Install Git and Python 3.11+.
2. Clone the project with its original upstream repositories:

   ```powershell
   git clone --recurse-submodules https://github.com/username1232563/VideoDirector-AI.git
   cd VideoDirector-AI
   ```

3. Double-click `scripts\\start.bat`.
4. The dashboard opens at `http://127.0.0.1:8765`. Use **Setup center** inside the app to install the Norwegian Piper voice and MuseTalk locally. Setup progress and logs stay inside the app; no external setup page or separate installer window is opened.

The workspace does not require an account or login. The Windows EXE opens its dashboard in one embedded desktop window. On first launch, the app downloads the official NVIDIA ComfyUI portable runtime into its private data folder and starts it as a hidden child process; you do not open or manage ComfyUI separately. This first download needs internet access and substantial free disk space.

## Included upstream source repositories

These are pinned Git submodules, preserving original code and commit history:

- OpenCut and OpenCut Classic
- OpenDub
- VoiceStudio
- LTX Desktop

Run `git submodule update --init --recursive` to populate the folders after a normal clone.

## What the workspace does today

- Creates local projects with persistent manifests and separate folders for originals, references, workflows, scripts, generated media and exports.
- Imports video, audio, images and ComfyUI API-format workflow JSON without changing source files.
- Uses FFprobe to inspect media when FFmpeg is installed.
- Keeps local chat history and sends project context to a Qwen model through Ollama.
- Lets Qwen call an allowlisted set of local tools when relevant: inspect projects/media, extract audio and frames, create contact sheets and proxies, trim clips, normalize audio, transcribe speech, detect scenes, manage character bibles and save shot lists.
- Connects to the local ComfyUI API to submit imported workflows, check jobs and copy generated outputs into the project.
- Runs a saved shot list through ComfyUI scene generation, Piper dialogue, MuseTalk lip-sync when configured (or audio muxing), and FFmpeg export using the `render_episode` tool.
- Shows tool availability and opens installed upstream applications or their source folders.

## In-app local setup

The app-managed runtime installs and starts ComfyUI in the background. The Setup Center also installs Piper TTS and a Norwegian Bokmål voice, runs a real speech-generation smoke test, and can prepare MuseTalk in an isolated Python 3.10 environment with its upstream model downloader. It stores detected paths in local settings and reports progress/errors inside the app. MuseTalk's Windows/PyTorch/MMCV dependency chain is hardware- and Python-sensitive; setup reports a compatibility failure rather than falsely marking it ready. Model downloads can be several gigabytes.

## AI Director and character continuity

Start Ollama and select a Qwen model that supports tool calling in Settings. The AI Director automatically chooses relevant tools for each request; it does not run every tool on every message. Chat history is stored locally.

Project character profiles keep fixed visual identity details, reference image IDs, default outfits and voice notes. Shot lists can change events, locations, outfits and actions while keeping character identity details attached. Import a ComfyUI API workflow and reference images to generate through your local ComfyUI server.

## Integration boundaries

OpenCut, OpenDub, VoiceStudio, LTX Desktop and MuseTalk remain separate upstream applications with their own dependencies and project formats. OpenCut/OpenDub/VoiceStudio/LTX are currently launched through documented handoffs; MuseTalk has a callable inference adapter but requires its own environment and model weights. Piper has a callable TTS adapter but requires a selected voice model. These tools are not silently installed with model weights. ComfyUI itself is now app-managed, but a suitable API-format video workflow, its custom nodes, and the required video model weights still need to be provisioned before video generation can work end to end. The app does not yet provide a universal one-click script-to-video pipeline.

See [docs/AUTONOMOUS_EPISODE_DIRECTOR.md](docs/AUTONOMOUS_EPISODE_DIRECTOR.md) for the plain-language episode workflow, prerequisites and verified limitations. Also see [docs/AI_TOOLS.md](docs/AI_TOOLS.md), [docs/CHARACTER_VOICE_VIDEO_PIPELINE.md](docs/CHARACTER_VOICE_VIDEO_PIPELINE.md), [UPSTREAM.md](UPSTREAM.md), [INTEGRATION_PLAN.md](INTEGRATION_PLAN.md), and [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

See [UPSTREAM.md](UPSTREAM.md), [INTEGRATION_PLAN.md](INTEGRATION_PLAN.md), and [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Licensing

Keep all upstream license and attribution files intact. VoiceStudio is AGPL-3.0; the other listed projects have their own licenses. Model weights and third-party dependencies may have separate terms. Review these before distributing a paid build.
