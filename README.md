# VideoDirector AI

A unified workspace that connects established open-source video, dubbing, voice and AI-generation tools while keeping their upstream source code intact.

## Upstream tools

The tools are included as Git submodules, not rewritten copies:

- `tools/opencut` — OpenCut video editor
- `tools/opendub` — OpenDub dubbing workflow
- `tools/voicestudio` — VoiceStudio voice tools
- `tools/ltx-desktop` — LTX Desktop AI video generation

## Clone everything

Use:

```powershell
git clone --recurse-submodules https://github.com/username1232563/VideoDirector-AI.git
```

If you already cloned the repository:

```powershell
git submodule update --init --recursive
```

The root application will coordinate these tools through documented launch/integration adapters. Upstream projects remain independently buildable and retain their own licenses and notices.

## Important

Submodules preserve the upstream repositories and their commit history. This workspace does not claim that all upstream tools already share a common project format or API. Integration is added in the root app without modifying upstream source.

See [UPSTREAM.md](UPSTREAM.md) and [INTEGRATION_PLAN.md](INTEGRATION_PLAN.md).
