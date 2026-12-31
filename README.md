# kvidi

[![check](https://github.com/karsawave/kvidi/actions/workflows/check.yml/badge.svg)](https://github.com/karsawave/kvidi/actions/workflows/check.yml)
[![release](https://github.com/karsawave/kvidi/actions/workflows/release.yml/badge.svg)](https://github.com/karsawave/kvidi/releases)
[![license: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

**English** · [Bahasa Indonesia](README.id.md)

kvidi (Karsa Wave Video) is an Agent Skill that helps you make videos from work you actually did. It plans the video, writes the script, renders Shorts, prepares a production package for long videos, and records demos and tutorials of web apps. Gates stop the process when a claim has no evidence, a screenshot still shows sensitive data, or you have not approved the script.

It fits any channel or topic. The skill's instructions, commands, and reports are in Indonesian. Scripts can be written in another language, but the profanity and cliche filters only cover Indonesian and English.

## Contents

- [What it makes](#what-it-makes)
- [What a gate report looks like](#what-a-gate-report-looks-like)
- [Install](#install)
- [Requirements](#requirements)
- [Usage](#usage)
- [Documentation](#documentation)
- [Limits](#limits)
- [Related skills](#related-skills)
- [Contributing](#contributing)

## What it makes

| Mode | Result |
|---|---|
| `shorts` | A finished 1080x1920 video for YouTube Shorts, TikTok, Reels, and Facebook |
| `shorts` with `simulasi-2d` | 2D simulations and charts inside a Shorts: motion from formulas, many moving points, or your own CSV. Formulas are tested against known values and labelled as a simulation |
| `longform` | A production package: two-column script, shot list, intro, chapter cards, end card, thumbnail, and metadata. You record and edit |
| `demo` | A recording of your web app in 1920x1080 and 1080x1920, with sensitive fields covered |
| `tutorial` | A how-to video of your web app in 1920x1080, up to 5 minutes, with numbered steps, section titles, and an outline around the element to click |

## What a gate report looks like

From a Shorts project where the first scene has no source:

```
| Gerbang | Hasil |
|---|---|
| G0 Nilai | LOLOS |
| G1 Niche | LOLOS |
| G2 Bukti | LOLOS |
| G3 Naskah | LOLOS |
| G4 Keaslian | GAGAL |
| G5 Redaksi | belum dicek |

- G4: s01: tidak menunjuk berkas di bukti/ (isi assets atau sumber)
- G4: s01: ada angka tanpa sumber (berkas bukti atau URL)
```

`LOLOS` is passed and `GAGAL` is failed. G4 says that scene `s01` points to no evidence file and mentions a number without a source.

## Install

### Claude Code (plugin)

```
/plugin marketplace add karsawave/kvidi
/plugin install kvidi@kvidi
```

### Other agents

Copy `skills/kvidi` into the folder your agent reads, for example `~/.agents/skills/`, or `~/.claude/skills/` for Claude Code without the plugin:

```bash
git clone https://github.com/karsawave/kvidi.git
mkdir -p ~/.agents/skills
cp -r kvidi/skills/kvidi ~/.agents/skills/
```

If you installed the earlier `karsawave-video` skill, remove that folder first.

## Requirements

| For | You need |
|---|---|
| Everything | [uv](https://docs.astral.sh/uv/) and Python 3.11+ |
| Rendering and technical checks | ffmpeg and ffprobe 6+ on `PATH` |
| Shorts, cards, demos, and tutorials | Node.js 22.19+, then `npm ci --ignore-scripts --prefix <skill-folder>/engine` once |
| Demos and tutorials | Chromium: `uv run --with playwright==1.66.1 playwright install chromium` |
| Generated narration | `GEMINI_API_KEY` from a paid account. The script and your voice sample are sent to Google |
| Pictures or sounds on a spoken word (`pada`) | About 464 MB for a speech recognition model, downloaded on first use. Your audio stays on your computer |
| 3D scenes | Blender 4.2+ |

Made for Windows and Linux.

## Usage

Open the folder where you keep your videos and ask your agent, for example:

- "Make a Shorts from the Traefik setup in this folder"
- "Prepare a long video about our Nextcloud migration"
- "Record a demo of the app running at localhost:8080"
- "Make a tutorial that shows staff how to send the monthly report in this app"

The skill asks for what it cannot find, then stops for your approval of the script, the audio, and the preview. It never uploads anything.

### From kwav, in a subagent

The plugin includes the `kvidi-runner` subagent ([agents/kvidi-runner.md](agents/kvidi-runner.md)). [kwav](https://github.com/karsawave/kwav) uses it for `/kwav video`: render output stays out of your conversation, and kwav asks you for each approval. If you copied the skill folder instead, also copy the files in `agents/` to `~/.claude/agents/`.

A second subagent, `kvidi-editor` ([agents/kvidi-editor.md](agents/kvidi-editor.md)), checks each script against your evidence before you are asked to approve it. It can only read files.

Facts from the web need a source that was opened: the publisher, date, and exact quote go into `referensi.md`, and the URL goes into the video description. The gates check that the record is complete, not that the page is right, so open each URL yourself before you approve the script.

### Sensitive data in app recordings

While it records a demo or tutorial, kvidi covers email addresses, phone numbers, Indonesian ID (NIK) and tax (NPWP) numbers, card numbers, tokens, and public IP addresses with a blur. The blur is imitation: it comes from a random pattern, not from the real text, so there is nothing to recover from it. If one is still visible, the recording is cancelled. It cannot recognize names or read text inside images: list name columns in `sensor_kolom` in `demo.yaml`, and record with dummy data. The same patterns are rejected in scripts, descriptions, and captions, unless you allow a value in `data_diizinkan` in `brief.yaml`.

## Documentation

1. [Your first Shorts](docs/getting-started/first-short.md)
2. [Channel profile and purpose](docs/channels/channel-profile.md)
3. [Specification](docs/specification.md), for people who change the skill

Changes per version: [CHANGELOG.md](CHANGELOG.md).

## Limits

- No AI avatars, AI footage, music generation, or automatic uploads.
- Long videos are not rendered in full.
- Passing the gates does not guarantee monetization. YouTube decides, and its rules change. The rules in the skill were checked on 20 December 2026.

## Related skills

kvidi works on its own. These skills from the same family are optional, and each has its own repo:

| Skill | Use it for |
|---|---|
| [kwav](https://github.com/karsawave/kwav) | Audit a whole project or one area, and save a report |
| [kvgate](https://github.com/karsawave/kvgate) | Verdict on a change before a merge or deploy |
| [kvemo](https://github.com/karsawave/kvemo) | History of audit findings: open, fixed, back again |
| [kvmap](https://github.com/karsawave/kvmap) | What a change to a function or file can touch |
| [GuShot](https://github.com/karsawave/gushot) | Screenshots for user guides |
| [kvarti](https://github.com/karsawave/kvarti) | Articles for a blog or website, with SEO and GEO metadata |

## Contributing

Read [AGENTS.md](AGENTS.md) for the working rules and test commands.

## License

[MIT](LICENSE). The bundled Inter and JetBrains Mono fonts use the SIL Open Font License. HyperFrames and GSAP are installed from npm under their own licenses.
