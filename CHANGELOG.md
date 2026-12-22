# Changelog

## Unreleased
- kvidi stands for Karsa Wave Video; the full name is in the skill title, description, and docs
- `AGENTS.md` is English, and the specification is available in English (`docs/specification.md`) and Indonesian (`docs/specification.id.md`)
- Social preview image for the repository (`.github/social-preview.png`)
- **Breaking:** the skill is now `kvidi` (was `karsawave-video`) and lives in `skills/kvidi/`. Remove the old folder and install again
- **Breaking:** channel profiles are read from `channels.json` next to `videos/`, not from the skill. Copy `skills/kvidi/assets/channels.json` to start
- Works for any channel and topic. `tujuan: umum` in `brief.yaml` drops the niche test, `sumber_uang`, and `related_video`; the default stays `monetisasi`
- `gameplay: true` in a channel profile replaces the rules tied to one channel name
- Cards show the handle or name from the channel profile
- PyYAML and Pillow have an upper version bound
- Evals: four task scenarios and 20 trigger queries in `skills/kvidi/evals/`
- `kvidi-runner` subagent (`agents/kvidi-runner.md`): runs kvidi in its own context and stops for every answer and approval. [kwav](https://github.com/karsawave/kwav) uses it for `/kwav video`
- Claude Code plugin files, CI, release workflow, MIT license, and docs in English and Indonesian

## kvidi 0.6.0 · 2026-12-22
- First version: gates G0 to G6, TTS with the owner's cloned voice, Shorts rendering, long-form production packages, app demo recording, and 3D scenes
