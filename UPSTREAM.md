# Upstream projects

These projects are included as Git submodules. Their source code is fetched directly from the upstream repositories at pinned commits. We do not copy-paste, rename, or rewrite their source files.

| Component | Upstream | Pinned commit | Role |
|---|---|---|---|
| OpenCut | https://github.com/OpenCut-app/OpenCut | e668010778568641babef2cc40be4703ae6916d6 | Current editor project; upstream describes it as being rewritten |
| OpenCut Classic | https://github.com/OpenCut-app/opencut-classic | cf5e79e919144200294fb9fed22a222592a0aeea | Archived legacy editor; retained as a separate option |
| OpenDub | https://github.com/estebanstifli/OpenDub | 31f2330b769ea78518c6ac1af307dcbff166728f | Local dubbing workflow |
| VoiceStudio | https://github.com/debpalash/VoiceStudio | 9a4bdeb85c02bdc60c7f1378c03da728a2177d3e | Voice and speech tools |
| LTX Desktop | https://github.com/Lightricks/LTX-Desktop | 3755938babe6c98ec6a5d175690f18d691acbe26 | AI video generation and video retakes |

## License notes

- OpenCut and OpenCut Classic: MIT (retain upstream copyright and license notices).
- OpenDub: MIT (retain upstream copyright and license notices). Its bundled models and dependencies have separate terms.
- VoiceStudio: GNU AGPL-3.0 (source and distribution obligations apply; do not remove its license).
- LTX Desktop: Apache-2.0. Model weights and third-party components have separate terms.

This list is not a substitute for checking each project's current LICENSE, NOTICE, model card, and dependency licenses before distributing a packaged installer.

## Why submodules?

A submodule pins an exact upstream commit and keeps the original project history. It avoids silently mixing unrelated build systems and lets each project keep its own dependencies and release process.

| ComfyUI | https://github.com/Comfy-Org/ComfyUI | Downloaded separately by install-ai-tools.bat | Local workflow engine |
| MuseTalk | https://github.com/TMElyralab/MuseTalk | Downloaded separately by install-ai-tools.bat | Audio-driven lip-sync |
