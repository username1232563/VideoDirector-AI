# Optional AI tools and local production pipeline

VideoDirector keeps upstream projects separate. Its own adapters call their documented CLI/API interfaces. Use the in-app **Setup center** for local Piper and MuseTalk setup. It shows progress and errors inside the app; no account or external setup page is required.

## What is integrated

| Tool | Purpose | Integration |
|---|---|---|
| Ollama + Qwen | Local director and tool selection | Chat, project context, chat history and allowlisted tool calls |
| ComfyUI | Local generation | API workflow import, submit, queue/history polling, reference upload and output import |
| Piper TTS | Local dialogue generation | Calls the installed `piper-tts` CLI using a user-selected ONNX voice model |
| MuseTalk 1.5 | Audio-driven lip-sync | Calls its documented inference module in a separately configured Python environment |
| FFmpeg | Editing and export | Basic media tools plus ordered MP4 episode assembly and dialogue audio muxing |
| faster-whisper / PySceneDetect | Transcription and scene detection | Local agent tools |
| OpenCut / OpenDub / VoiceStudio / LTX Desktop | Editing, dubbing, voice and video generation | Original source submodules and documented launch/import handoffs; not one shared project format |

## In-app local setup

Open **Setup center** from the left navigation or the Toolbox panel.

### Piper TTS

The setup center creates an isolated Piper virtual environment, installs `piper-tts`, downloads the Norwegian Bokmål `nb_NO-vox-medium` ONNX voice and its matching JSON config, saves the executable/model paths in local settings, and runs a real WAV synthesis smoke test. The model is about 63.5 MB and its published model card lists CC0-1.0; verify the model card again before redistribution.

The app stores the voice under the local VideoDirector data directory. Dialogue generation uses that exact virtual environment, so it does not depend on whichever Python happens to be the Windows default.

### MuseTalk 1.5

The setup center creates an isolated Python 3.10 environment, installs the MuseTalk requirements and the CUDA 11.8 PyTorch / OpenMIM / MMEngine / MMCV / MMDetection / MMPose dependencies, then runs MuseTalk's upstream Windows weight-download script. It verifies the main v1.5 UNet, config, Whisper, DWPose and VAE paths and saves them in local settings.

MuseTalk is a large and compatibility-sensitive install. The upstream project documents a CUDA 11.7-era environment; this app setup attempts a CUDA 11.8 PyTorch build for RTX 40-series systems, but Windows package compatibility is not guaranteed. If a package cannot be installed, the in-app log reports the failing command and the tool is not marked ready. The installer does not claim that inference works until a real GPU test has been completed.

The source and model files are stored under the local VideoDirector data directory, not inside the EXE bundle or the repository. The setup center never edits upstream source files.

## Manual settings

Settings still allow advanced users to override the Piper and MuseTalk paths. The automatic setup writes these same settings for you.

# Optional AI tools and local production pipeline

VideoDirector keeps upstream projects separate. Its own adapters call their documented CLI/API interfaces. Use the in-app **Setup center** for local Piper and MuseTalk setup. It shows progress and errors inside the app; no account or external setup page is required.

## What is integrated

| Tool | Purpose | Integration |
|---|---|---|
| Ollama + Qwen | Local director and tool selection | Chat, project context, chat history and allowlisted tool calls |
| ComfyUI | Local generation | API workflow import, submit, queue/history polling, reference upload and output import |
| Piper TTS | Local dialogue generation | Calls the installed `piper-tts` CLI using a user-selected ONNX voice model |
| MuseTalk 1.5 | Audio-driven lip-sync | Calls its documented inference module in a separately configured Python environment |
| FFmpeg | Editing and export | Basic media tools plus ordered MP4 episode assembly and dialogue audio muxing |
| faster-whisper / PySceneDetect | Transcription and scene detection | Local agent tools |
| OpenCut / OpenDub / VoiceStudio / LTX Desktop | Editing, dubbing, voice and video generation | Original source submodules and documented launch/import handoffs; not one shared project format |

## Install

Run `scripts/install-ai-tools.bat`. It downloads ComfyUI, MuseTalk, IPAdapter Plus and Piper source into separate folders, and installs `piper-tts`, faster-whisper and PySceneDetect for the Python launcher environment.

The installer does not download model weights. Follow the upstream instructions for ComfyUI and MuseTalk, and download only voice/model files whose licenses you have checked.

## Configure Piper

1. Install `piper-tts` in the Python environment used by the app (the installer uses `py -3` on Windows).
2. Download a suitable Piper voice model and its matching JSON config.
3. In Settings, set **Piper voice model (.onnx)** to the full path of the ONNX file.
4. Ask the AI Director to generate a dialogue line.

The adapter invokes `python -m piper -m <model.onnx> -f <output.wav> -- <text>`. This is ordinary text-to-speech, not voice cloning. Voice models have separate licenses; review their model cards. See the [official Piper CLI documentation](https://github.com/OHF-Voice/piper1-gpl/blob/main/docs/CLI.md) and [voice licensing notes](https://github.com/OHF-Voice/piper1-gpl/blob/main/docs/VOICES.md).

## Configure MuseTalk 1.5

MuseTalk requires its own compatible Python environment, dependencies and model weights. Do not install its dependency set into VideoDirector's Python environment.

In Settings, provide:
- MuseTalk source folder (the downloaded `tools/optional/MuseTalk` directory)
- Python executable from the MuseTalk environment
- MuseTalk v1.5 UNet weights (`models/musetalkV15/unet.pth`)
- Matching UNet config (`models/musetalkV15/musetalk.json`)
- Whisper model folder (`models/whisper`)

The adapter creates a temporary inference YAML and temporary input copies, then calls the upstream `python -m scripts.inference` interface with v1.5, batch size 2 and float16. It copies the result into the project and removes its temporary job folder. It does not edit upstream source files. FFmpeg must be available on PATH. On an 8 GB GPU, processing can still be slow or fail for long/high-resolution clips; use short clips and test with a small sample first.

See the [official MuseTalk inference instructions](https://github.com/TMElyralab/MuseTalk).

## ComfyUI generation and character references

1. Start ComfyUI at `http://127.0.0.1:8188`.
2. Export a workflow in ComfyUI API format, not the normal canvas JSON.
3. Import it into the active VideoDirector project together with reference images.
4. Ask Qwen to read/create character profiles and preserve their fixed identity.
5. Have Qwen inspect the workflow nodes, upload reference images, map the returned image names to the correct image input nodes, submit the prompt and poll the job.

IPAdapter Plus is an optional ComfyUI custom node, not an automatic character-consistency guarantee. The workflow must explicitly connect its reference image nodes to the relevant conditioning nodes. For multi-character scenes, use a workflow designed for multiple separate reference inputs. Identity consistency must be visually tested; it cannot be guaranteed.

## Finish an episode

For a complete episode, save a shot list, import a video-output ComfyUI API workflow, ensure each character has one reference image and configure a Piper voice model. Ask Qwen to render the episode and name the workflow file. It calls the `render_episode` tool, which submits each scene, uploads character references to the workflow's `LoadImage` nodes, waits for ComfyUI, generates dialogue with Piper, runs MuseTalk when configured (or attaches dialogue audio when MuseTalk is not configured), and exports the ordered clips with FFmpeg. A `production.json` manifest records scene results and errors. The tool requires exactly one `LoadImage` node per character in the scene, connected to the workflow's reference-conditioning graph. It currently uses the project's configured Piper voice for dialogue; per-character voice selection and resumable job recovery are not implemented yet.

## Important limitations

- ComfyUI requires a task-appropriate API workflow, custom nodes and model weights. There is no universal workflow.
- Piper's installed voice and model file must match; voice quality and Norwegian language support depend on the selected model.
- MuseTalk requires a face-visible input video and compatible weights. It does not guarantee perfect lip-sync for every face, language or clip.
- Character reference conditioning reduces drift but does not guarantee identical characters.
- OpenCut, OpenDub, VoiceStudio and LTX Desktop remain independent upstream applications. They are not yet one fully interchangeable editor pipeline.
- Model downloads can be large. Nothing downloads weights silently.
- The EXE is the VideoDirector dashboard/orchestrator, not a bundled copy of every upstream model or application.

## Licensing and permissions

Keep upstream license files and attribution intact. Piper and IPAdapter Plus are GPL-3.0; MuseTalk code is MIT. Check model cards, voice model terms and third-party dependencies separately. Only use real people's faces or voices with their permission.
## ComfyUI generation and character references

1. Start ComfyUI at `http://127.0.0.1:8188`.
2. Export a workflow in ComfyUI API format, not the normal canvas JSON.
3. Import it into the active VideoDirector project together with reference images.
4. Ask Qwen to read/create character profiles and preserve their fixed identity.
5. Have Qwen inspect the workflow nodes, upload reference images, map the returned image names to the correct image input nodes, submit the prompt and poll the job.

IPAdapter Plus is an optional ComfyUI custom node, not an automatic character-consistency guarantee. The workflow must explicitly connect its reference image nodes to the relevant conditioning nodes. For multi-character scenes, use a workflow designed for multiple separate reference inputs. Identity consistency must be visually tested; it cannot be guaranteed.

## Finish an episode

For a complete episode, save a shot list, import a video-output ComfyUI API workflow, ensure each character has one reference image and configure a Piper voice model. Ask Qwen to render the episode and name the workflow file. It calls the `render_episode` tool, which submits each scene, uploads character references to the workflow's `LoadImage` nodes, waits for ComfyUI, generates dialogue with Piper, runs MuseTalk when configured (or attaches dialogue audio when MuseTalk is not configured), and exports the ordered clips with FFmpeg. A `production.json` manifest records scene results and errors. The tool requires exactly one `LoadImage` node per character in the scene, connected to the workflow's reference-conditioning graph. It currently uses the project's configured Piper voice for dialogue; per-character voice selection and resumable job recovery are not implemented yet.

## Important limitations

- ComfyUI requires a task-appropriate API workflow, custom nodes and model weights. There is no universal workflow.
- Piper's installed voice and model file must match; voice quality and Norwegian language support depend on the selected model.
- MuseTalk requires a face-visible input video and compatible weights. It does not guarantee perfect lip-sync for every face, language or clip.
- Character reference conditioning reduces drift but does not guarantee identical characters.
- OpenCut, OpenDub, VoiceStudio and LTX Desktop remain independent upstream applications. They are not yet one fully interchangeable editor pipeline.
- Model downloads can be large. Nothing downloads weights silently.
- The EXE is the VideoDirector dashboard/orchestrator, not a bundled copy of every upstream model or application.

## Licensing and permissions

Keep upstream license files and attribution intact. Piper and IPAdapter Plus are GPL-3.0; MuseTalk code is MIT. Check model cards, voice model terms and third-party dependencies separately. Only use real people's faces or voices with their permission.
