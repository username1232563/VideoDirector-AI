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
4. Optional: run `scripts\\install-ai-tools.bat` to download ComfyUI and MuseTalk source and install local transcription/scene-analysis packages.

The dashboard opens at `http://127.0.0.1:8765`. No pip packages or API keys are required for the project manager. Install FFmpeg separately if you want automatic media metadata.

If the source tools were not downloaded during clone, run `scripts\\setup-tools.bat`. To start the dashboard without repeating submodule setup, use `scripts\\start-workspace.bat`.

## Included upstream source repositories

These are pinned Git submodules, preserving original code and commit history:

- OpenCut and OpenCut Classic
- OpenDub
- VoiceStudio
- LTX Desktop

Run `git submodule update --init --recursive` to populate the folders after a normal clone.

## What the workspace does today

- Creates local projects and manifests.
- Copies source media into a project without modifying the original.
- Supports video, audio and subtitle imports.
- Uses FFprobe when installed to inspect media.
- Detects whether upstream source folders are present.
- Opens upstream source folders, or launches installed apps when configured.

**Important:** Opening a source folder is not the same as launching a built application. Install each upstream tool using its own current instructions, then configure its launch command as described in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Current integration status

This is the first functional orchestration shell, not yet a fully automated one-click AI editor. The upstream tools have different runtimes, models and project formats. Verified adapters, background job management, scene analysis, script generation and final render automation are planned next. No unsupported API calls are faked.

See [UPSTREAM.md](UPSTREAM.md), [INTEGRATION_PLAN.md](INTEGRATION_PLAN.md), and [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Licensing

Keep all upstream license and attribution files intact. VoiceStudio is AGPL-3.0; the other listed projects have their own licenses. Model weights and third-party dependencies may have separate terms. Review these before distributing a paid build.
