# VideoDirector AI architecture

## Product boundary

The root application is the project manager and orchestration layer. The folders under `tools/` are upstream Git submodules and must not be edited by the root app.

## Current working features

- Local browser dashboard served by the Python standard library (no pip dependencies).
- Create and persist project manifests.
- Import/copy source video, audio and subtitle files into a project without altering originals.
- Optional FFprobe metadata inspection.
- Tool presence detection and safe launch handoff.
- Per-machine launch commands via environment variables, for example `VD_LAUNCH_OPENDUB`.

## Configure installed applications

Set a launch command only after installing the corresponding upstream application. Example in PowerShell:

```powershell
[Environment]::SetEnvironmentVariable("VD_LAUNCH_OPENDUB", '"C:\\Apps\\OpenDub\\OpenDub.exe"', "User")
```

Restart VideoDirector AI after setting it. Supported keys: `VD_LAUNCH_OPENCUT`, `VD_LAUNCH_OPENCUT_CLASSIC`, `VD_LAUNCH_OPENDUB`, `VD_LAUNCH_VOICESTUDIO`, `VD_LAUNCH_LTX_DESKTOP`.

## Why no fake one-click integration?

The upstream projects use different stacks and project formats. OpenCut's current repository is a rewrite and describes the classic repository as the currently usable version. OpenDub is a standalone dubbing studio. LTX Desktop has its own model and generation queue. We only add direct API/CLI adapters after confirming the exact upstream contract. Until then, the app provides explicit handoff instead of corrupting projects or inventing API calls.

## Next engineering milestones

1. Add verified adapters for each upstream app and their supported import/export formats.
2. Implement a job queue with progress, cancellation, retries and persistent logs.
3. Add transcription/scene-analysis adapter and review UI.
4. Add script + shot-list generation with human approval gates.
5. Add export validation and end-to-end tests using redistributable sample media.
6. Package Windows installer and sign releases.

## Safety and privacy

- Voice likeness cloning must only be used with the speaker's permission.
- Never send media to hosted services unless the user explicitly configures that provider.
- API keys belong in server-side environment variables, never browser code.
- Original media is copied into projects and never overwritten.
