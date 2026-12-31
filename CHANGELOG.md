# Changelog

## Unreleased
- README: "Related skills" lists kvarti, for articles

## kvidi 0.8.1 · 2026-12-31
- Fixed: `gate.py` did not start on Python 3.11, although the skill supports it. CI now tests on 3.11
- `SKILL.md` names the license, author, and repository
- The `kvidi-runner` description puts any caller first, with kwav as an example
- README: "Related skills" lists the other skills of the family

## kvidi 0.8.0 · 2026-12-28
- Pictures can follow the narration: `pada` in `zoom` and `sorot` names the word that starts the movement. It works for TTS and recordings. The time is found in the audio by a local speech recognition model (464 MB, downloaded on first use), with an estimate and a warning when that is not possible
- `zoom` accepts up to 3 steps in one scene, and `sorot` can mark a line as wrong or right (`nada`) with a color and a sign
- The preview reports pictures that stay still for more than 4 seconds, measured from the rendered video
- G4 rejects a `sorot` line outside the lines on screen
- Numbers in simulations no longer shift sideways while counting
- Music now drops during long pauses instead of getting louder right before the result. Videos with music need P2 again
- `efek` plays one real sound from `bukti/` on a chosen word in a Shorts scene. It is part of the audio the owner approves in P1
- `kutipan` template for Shorts: shows the exact quote from `referensi.md` with its publisher and date checked, and `stabilo` highlights one phrase when it is spoken. Quote scenes count toward the limit of half text scenes
- Shorts guide: show the first guess that turned out to be wrong, when it really happened

## kvidi 0.7.0 · 2026-12-23
- kvidi stands for Karsa Wave Video; the full name is in the skill title, description, and docs
- `AGENTS.md` is English, and the specification is available in English (`docs/specification.md`) and Indonesian (`docs/specification.id.md`)
- 2D simulations for Shorts (`simulasi-2d`): motion from formulas, diffusion, contagion, and queue models, and charts from formulas or your CSV. Formulas need a source and a test against known values, and the screen always says it is a simulation
- `tutorial` mode: how-to videos of a web app in 1920x1080, up to 5 minutes, with section cards (`bab`), numbered steps, and an outline around the element to use
- App recordings: subtitles have their own band and no longer cover the app, lines break at natural points, and the vertical version follows the typed text in wide form fields instead of the middle of the field
- `demo.yaml` has two new steps: `pilih` (choose an option, also in TomSelect and Select2) and `upload` (a file from `bukti/`)
- Covered data looks blurred instead of black, in app recordings and in `redact` boxes on screenshots. The blur is a random pattern, not made from the real content
- Fixed: text inside SVG stayed readable when a `redact_selectors` entry pointed to it
- Sensitive data sensor for app recordings: email addresses, phone numbers, NIK, NPWP, card numbers, tokens, and public IP addresses are covered automatically, and the recording is cancelled if one stays visible. `sensor_kolom` covers columns and fields by label, and `sensor_kecuali` lists exceptions
- **Breaking:** the gates reject the same personal data in scripts, metadata, captions, and evidence text files. Allow your own business contact in `data_diizinkan` in `brief.yaml`
- **Breaking:** web sources must be recorded in `referensi.md` with publisher, type, date checked, exact quote, and the claim they support (`references/sumber.md`). G3 and G4 reject unrecorded URLs, AI answers, search pages, and Wikipedia. The record is locked when you approve the script, and G6 requires every source URL in the description
- **Breaking:** G0 requires `kendala`, `hasil`, and the new `pendapat` in `brief.yaml` for `shorts` and `longform`
- G4 rejects videos where more than half of the scenes are text or 3D, and warns when the template order repeats a recent video. G3 warns about common AI sentence patterns. G6 checks captions for TikTok, Instagram, and Facebook
- `kvidi-editor` subagent (`agents/kvidi-editor.md`): a read-only critical editor that compares every claim with the evidence before you approve the script. For videos with steps to copy, it also checks that following them is safe and matches the evidence
- Visual direction guide (`references/sutradara.md`): which picture proves each sentence, and how to ask for recordings
- Copywriting guide (`references/copywriting.md`): the skill writes scripts, titles, and captions as a senior social media copywriter, with one message, one call to action, and captions per platform
- Stricter rules against generic videos: fact lists are turned into something the owner tested or did, three new checks (opinion, repeated recipe, replaceable images), and 27 more banned phrases that the gates reject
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
- README: same title, badges, and section layout as GuShot

## kvidi 0.6.0 · 2026-12-22
- First version: gates G0 to G6, TTS with the owner's cloned voice, Shorts rendering, long-form production packages, app demo recording, and 3D scenes
