# Integration plan

## Principle

Keep upstream source untouched. All coordination code belongs in this repository outside `tools/`.

## Target workflow

1. Import a video into a VideoDirector project.
2. Create a source-media record and preserve the original file.
3. Run speech transcription and scene analysis as separate jobs.
4. Let the user edit the script and approve the new dialogue.
5. Send approved voice work to a configured voice tool. Voice cloning is only enabled for voices the user owns or has explicit permission to use.
6. Send generation prompts and approved reference assets to a configured video-generation tool.
7. Assemble approved clips, voice tracks, captions, and music in the editor.
8. Export a new MP4 and keep a project manifest so the edit can be reopened.

## Integration boundaries

- Each upstream project remains independently buildable.
- Root-level adapters launch tools or call documented APIs/CLI interfaces where they exist.
- Do not assume a shared project format or undocumented API.
- If a tool has no stable API, use a documented launch/import/export handoff rather than patching its internals.
- Model weights are installed separately and remain subject to their own terms.

## Hardware profiles

The app must distinguish:
- Local-only: use models that fit the machine.
- Remote worker: send a job to a separate computer/server controlled by the user.
- Optional hosted provider: only when the user explicitly configures one.

LTX Desktop documents substantially higher local generation requirements than an RTX 4060-class PC. That does not prevent the project from supporting remote workers or other configured providers.

## Current limitations

The repositories are now pinned as submodules. This first integration commit does not claim that their user interfaces or project formats already interoperate. The next implementation stage is to inspect each upstream project's actual launch commands and stable interfaces, then add adapters and an end-to-end import/transcribe/dub/edit/export test.
