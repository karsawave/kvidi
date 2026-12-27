# kvidi specification · Karsa Wave Video

**English** · [Bahasa Indonesia](specification.id.md)

Working document for people who develop the skill. How to use it is in the [README](../README.md). Field names, values, and gate output are Indonesian in the code, so they are quoted as they are.

An Agent Skill for making YouTube, Shorts, TikTok, Reels, and Facebook videos for any channel and topic. It can aim for monetization (`tujuan: monetisasi`) or make general videos such as product promotion and tutorials (`tujuan: umum`). The main material is evidence of real work, and the skill enforces its niche, monetization, and anti-AI-slop rules through gates.

For `monetisasi`, the main source of income is long YouTube videos. Shorts and the other platforms send viewers there.

## Locked decisions

| Topic | Decision |
|---|---|
| Scope | One skill for any channel. Channel profiles belong to the user and are stored outside the skill |
| Purpose | `monetisasi` (default) uses every gate. `umum` does not require `sumber_uang`, G1, or `related_video` |
| Platforms | One vertical render for YouTube Shorts, TikTok, Reels, and Facebook. Captions, hashtags, and checklists differ per platform |
| Shorts | Rendered in full by the skill |
| Long videos | Not rendered in full. The skill makes a production package, then the owner records and edits |
| Voice | TTS with a clone of the owner's voice (candidate: Gemini 3.8 Flash TTS, locked after the owner has judged samples) or a real recording, chosen per scene. No AI avatars |
| Real voice | Required for channels with `gameplay: true`. Recommended for the opening, opinions, and conclusion of long videos |
| No voice | Only for `demo` and `tutorial`, and every step must have explanatory text |
| Music | Only files from the YouTube Audio Library supplied by the owner. Versions for platforms other than YouTube are rendered without music |
| Render engine | The HyperFrames CLI (Apache-2.0) at a pinned version. The skills that come with HyperFrames are not installed |
| 3D | Blender templates run in the background and filled through JSON. No Blender MCP |
| Lorong Sepi test | The owner enters the data by hand, then the skill calculates the result |
| Upload to YouTube | Done by hand by the owner. The skill only prepares the upload package |

## Channel profile

Stored in `channels.json`, in the working folder that contains `videos/`. Copy it from `skills/kvidi/assets/channels.json`. Any names and any number of channels are allowed.

| Field | Rule |
|---|---|
| `nama`, `handle` | Shown on cards and the end card. `handle` takes priority when it is filled in |
| `bahasa` | Language code of the script, for example `id`. The profanity and cliche filters only cover `id` and `en` |
| `niche` | Topic of the channel |
| `warna_dasar`, `warna_aksen` | Format `#RRGGBB`. The base color must be dark because template text is white |
| `suara` | `rekaman`, `tts`, or both (default) |
| `gameplay` | `true` for video game channels: only `rekaman`, and the made-for-kids setting is checked per video |

Fonts bundled in `assets/fonts/` (OFL license): Inter for text, JetBrains Mono for code and terminals.

## Modes

1. **shorts**: a 1080x1920 video, rendered in full from screenshots, recordings, kinetic text, and narration.
2. **longform**: a production package for a long video (AV script, shot list, graphic assets, thumbnail, metadata).
3. **demo**: reads the repo, writes a demo scenario, records the app automatically with Playwright, then produces 1920x1080 and 1080x1920 versions.
4. **tutorial**: how-to video of an app, recorded like a demo. 1920x1080 only, at most 5 minutes, with sections and numbered steps.

## Flow and gates

```
brief.yaml
  -> G0 Value
  -> G1 Niche (Lorong Sepi test)
  -> G2 Real evidence
  -> Claude writes naskah.md
  -> G3 Script approved by the owner
  -> storyboard.json
  -> G4 Originality and monetization
  -> G5 Redaction of sensitive data
  -> audio per scene
  -> P1 Audio approved by the owner
  -> low-resolution preview
  -> P2 Preview approved by the owner
  -> full render or capture
  -> G6 Technical validation
  -> out/ (upload package)
```

A failed gate stops the process and writes the reason to `build/gate-report.md`.

| Gate | Passes if |
|---|---|
| G0 Value | `brief.yaml` fills in `penonton` and `alasan_tonton`, the channel profile is valid, `kendala`, `hasil`, and `pendapat` are filled in (except `demo` and `tutorial`), and for `monetisasi` also `sumber_uang` (ads, affiliate, services, or products) |
| G1 Niche | Skipped for `umum`. `brief.yaml` contains `autocomplete: ya` and `lorong-sepi.csv` has 10 rows. Passes if at least 5 videos are older than 12 months, OR at least 3 videos come from channels under 10,000 subscribers and have more views than the channel has subscribers. Fails if at least 7 videos come from channels above 100,000 subscribers. The fail rule overrides the pass rule |
| G2 Evidence | The `bukti/` folder contains at least one screenshot, configuration, or work result of the owner |
| G3 Script | The frontmatter of `naskah.md` contains `status: approved` and `approved_by: pemilik`. Claude only fills these in after the owner approves in chat. `gate.py setujui` locks the approval with a content fingerprint (`approved_sha256`), so it is void when the script changes |
| P1 Audio | The owner has listened to `build/audio-preview.wav` and approved it |
| P2 Preview | The owner has watched `build/preview.mp4` and approved it |
| G4 Originality | See "Content rules" |
| G5 Redaction | Every image asset in the storyboard has a `redact` list and the flag `aman: true`. Evidence text files with secrets or personal data are rejected. `demo` and `tutorial` use `redact_selectors` and the sensitive data sensor |
| G6 Technical | See "Technical validation" |

## Content rules (G4)

The full sources are `references/monetisasi.md`, `references/niche.md`, `references/anti-slop.md`, and `references/tontonan.md`.

- The main content must be recordings, screenshots, configuration, or work results of the owner. Templates are only for packaging: title, chapter-card, lower-third, end-card.
- The concept must be unique. The similarity of title plus outline to the entries in `published.json` (Jaccard on word tokens) is at most 0.6.
- It may not be only an image slideshow or scrolling text without narration.
- No AI avatars or personas.
- Text (script, captions, title, description, tags) contains no em dash, en dash, ellipsis, words from `references/kata-kasar.txt`, or phrases from `references/anti-slop.md`. Personal data (see "Sensitive data sensor") is rejected too, except values in `data_diizinkan`.
- All channels: no cracks, license bypasses, illegal IPTV, pirated media, or ways into a system without permission.
- Video games: no graphic violence in the thumbnail or the first 15 seconds, and gameplay must have voice commentary.
- Shorts with the purpose `monetisasi` must have `related_video` (URL of the related long video).
- Every scene points to a file in `bukti/`, except packaging cards and 3D scenes that explain an invisible concept.
- Every number in the script has a source: an evidence file or a URL. Every URL is recorded in `referensi.md` with publisher, type, date checked, exact quote, and the claim it supports (G3 and G4). AI answers, search pages, and Wikipedia are rejected as sources.
- On-screen text is at most 6 words (12 for `tutorial` steps) and does not copy the narration. Captions are exempt.
- The opening has no greeting, logo, or small talk. Only `tutorial` may open with a `chapter-card`.
- `kutipan` text comes from `referensi.md`: one URL per scene, at most 160 characters, an exact match, with the publisher and the date checked on screen. The 6-word limit, punctuation rules, and banned phrases do not apply to it, but personal data and profanity are still checked. Shorts only.
- `kinetic-text`, `kutipan`, 3D, and `simulasi-2d` scenes are at most half of all scenes, except in `demo` and `tutorial`.
- A general topic or a list of facts is first turned into something the owner tested, measured, or did. The agent does this; no script checks it.

Warnings (these do not fail the gate): the screen stays still too long, scene durations are uniform, the same template appears 3 times in a row, the template order is identical to one of the last 3 videos in `published.json`, speech is too fast, narration has no pauses, volume is too flat. G3 also warns about the pattern "not X but Y", lists of three, and uniform sentence length.

## Skill structure

```
skills/kvidi/
  SKILL.md
  references/
    niche.md              copy of aturan-pilih-niche.md from the parent project
    monetisasi.md         YouTube monetization rules, the only source
    platform.md           monetization terms and packages for TikTok, Instagram, Facebook
    shorts.md             Shorts script structure and the naskah.md format
    simulasi.md           simulasi-2d fields and the rules that keep it honest
    storyboard.md         storyboard.json fields that the gates check
    longform.md           two-column AV script, chapters, shot list
    demo.md               how to read a repo and write demo.yaml, for demo and tutorial
    suara.md              spoken script, pauses, style, TTS, and recording
    copywriting.md        how the copywriter works: hook, call to action, captions
    editor.md             critical editor in a separate context, before G3
    sumber.md             which sources count and the referensi.md format
    sutradara.md          choosing the picture for each scene and asking for recordings
    tontonan.md           hook, rhythm, visuals, and preview checks
    anti-slop.md          script tests and the list of banned phrases
    kata-kasar.txt        at least 50 ID words and 50 EN words
    metadata.md           rules for title, description, chapters, tags
  assets/
    brief.yaml            brief skeleton to copy
    channels.json         example channel profile to copy
    fonts/
    templates/            shorts.html (Phase 3) and kartu.html (Phase 4), containing:
      title  kinetic-text  screenshot-zoom  code  terminal  kutipan
      chapter-card  lower-third  end-card  demo-clip  thumbnail
    blender/              3D templates (Phase 6)
  engine/                 pinned HyperFrames and GSAP versions (Phase 3)
  scripts/
    gate.py               G0 to G5 (Phase 2)
    validate.py           G6 (Phase 2)
    tts.py                script to audio per scene (Phase 3)
    render.py             storyboard.json to HyperFrames to mp4 (Phase 3)
    waktu_kata.py         the time of every word in the audio, called by render.py
    thumbnail.py          (Phase 4)
    progress.py           what is left to the monetization target (Phase 4)
    demo_capture.py       demo.yaml to an app recording, demo or tutorial (Phase 5)
    sensor.py, sensor.js  sensitive data patterns for text and for recorded pages
    scene3d.py            JSON to a Blender clip (Phase 6)
    simulasi.py           simulasi-2d calculations
    package.py            AV script, shot list, and upload checklist (Phase 4)
  evals/
    evals.json            results with and without the skill (Phase 7)
    eval_queries.json     trigger test for the description
    files/                material for evals.json
```

Tests are in `test/` in the repo root, outside the skill, so they are not installed with it.

## Working folder per video

```
videos/<slug>/
  brief.yaml
  lorong-sepi.csv        judul,umur_bulan,subscriber,views
  bukti/
  naskah.md
  referensi.md           web sources with exact quotes, only when URLs are used
  storyboard.json
  demo.yaml              demo and tutorial only
  audio/s01.wav ...      one file per scene
  music/                 optional
  build/                 temporary files
  out/                   upload package
channels.json            the owner's channel profiles
suara.json               cloned voice id, not in git
statistik.csv            YouTube Studio numbers entered by the owner, for progress.py
published.json           published videos (slug, title, outline, retention drop points)
```

## storyboard.json format

```json
{
  "channel": "homelab",
  "format": "shorts",
  "slug": "traefik-homelab",
  "judul": "Semua App Homelab Pakai Domain Sendiri",
  "outline": ["lupa nomor port", "pasang Traefik", "buka lewat nama"],
  "related_video": "https://youtu.be/XXXXXXXXXXX",
  "music": "music/track.mp3",
  "scenes": [
    {
      "id": "s01",
      "template": "kinetic-text",
      "suara": "rekaman",
      "audio": "audio/s01.wav",
      "jeda_setelah": 0.6,
      "text": "Semua app di homelab bisa punya domain sendiri.",
      "layar": "Tanpa nomor port",
      "sumber": ["bukti/traefik-dashboard.png"],
      "assets": [],
      "redact": [],
      "aman": true
    },
    {
      "id": "s02",
      "template": "screenshot-zoom",
      "suara": "tts",
      "gaya": "lega setelah dua jam buntu",
      "audio": "audio/s02.wav",
      "jeda_setelah": 0.3,
      "text": "Ini dashboard Traefik yang saya pakai.",
      "assets": ["bukti/traefik-dashboard.png"],
      "zoom": { "x": 120, "y": 340, "w": 800, "h": 450 },
      "redact": [{ "x": 40, "y": 60, "w": 300, "h": 28 }],
      "aman": true
    }
  ]
}
```

- `text` is the narration and `layar` is the on-screen text. Both must match the approved `naskah.md`.
- `sumber` lists the evidence files or URLs that support the sentence. They are not shown. URLs must be in `referensi.md`, which is locked together with the script on approval, and in the description (G6).
- `judul` and `outline` are compared with `published.json`, a list of objects with `slug`, `judul`, and `outline`.

## Render engine

1. `render.py` builds a HyperFrames project from the storyboard and templates. Claude fills in data and does not rewrite templates.
2. A scene lasts as long as its audio plus `jeda_setelah`: 0.1 seconds for connected sentences, 0.3 normally, 0.6 to 1.0 before a result or surprise. Scenes without audio in demo mode follow the scenario.
3. `hyperframes check` must report no errors before rendering.
4. Output: H.264 yuv420p at 30 fps. Files are written under a temporary name and renamed after the process ends with code 0.
5. During revisions, only changed scenes are rendered again.
6. Audio: music is 18 dB below the voice, drops during speech, and drops another 20 dB during pauses of at least 0.6 seconds between spoken parts. `efek` adds one real sound from `bukti/` per Shorts scene before P1, quieter than the voice. Two-pass loudness (measure, then linear gain, limiter only for peaks) to I=-14, TP=-1.5. Output is AAC 48 kHz stereo at 192 kbps.
7. Captions are burned in, at most 2 lines, 24 characters per line for Shorts and 42 for 16:9. Their timing follows the spoken parts by detecting pauses in the audio.
8. Before the full render: the 3 densest stills, a contact sheet with one frame per second, and a low-resolution preview with sound. A picture that stays still for more than 4 seconds is reported, measured with `freezedetect` on the area above the captions.
9. `pada` in `zoom` (1 to 3 steps), `sorot`, and `stabilo` starts the movement when that word is spoken. `waktu_kata.py` aligns `text` with the audio (faster-whisper `small`, local on the CPU), and the result is stored in `build/`. When the speech does not match, the scene is longer than 30 seconds, or the model is missing, the time is estimated from the spoken parts and the letter count, with a warning. This works for TTS and recordings.

The text area that is free of buttons on TikTok, Reels, and Shorts at once: y 288 to 1248, x 120 to 888 (to 780 below y 840). The numbers come from the HyperFrames checker.

## Demo mode

Input `demo.yaml`:

```yaml
base_url: http://localhost:8080
viewport: { width: 1920, height: 1080 }
login:
  user_env: DEMO_USER
  pass_env: DEMO_PASS
redact_selectors: [".user-email", "#api-key"]
steps:
  - goto: /login
  - fill: { selector: "#email", env: DEMO_USER }
  - fill: { selector: "#password", env: DEMO_PASS }
  - click: "button[type=submit]"
  - note: "Dashboard menampilkan ringkasan simpanan anggota."
  - click: "a[href='/laporan']"
  - pause: 1.5
```

- Credentials come only from environment variables. They are never written to a file or log.
- Only seed or dummy data is used, never real data.
- `redact_selectors` are covered with an imitation blur before the first page is painted, then checked again after every step. A real blur is not used because its content can sometimes still be guessed.
- Text is typed with an 80 ms delay per character so it is readable in the video.
- Recording uses CDP `Page.startScreencast` (JPEG quality 92) with a timestamp per frame, then rebuilds the frames one by one at a constant 30 fps. Pixel density is set through `--force-device-scale-factor`, because the screencast ignores Playwright's scale setting.
- The action log (timestamp, action type, bounding box, reading point) drives the automatic 1.6x zoom to the action area (0.4 second transition) and the vertical crop.
- It looks like a full-screen macOS recording, without a laptop body: the menu bar (Browser, File, Edit, View, History, Window, Help, wifi and battery icons, date and time of the recording), a maximized browser (one tab with the page title, navigation buttons, padlock, path without the host), then a Dock with silhouettes of developer apps (folder, browser, terminal, code editor, git, database, API), not product logos. No Apple logo or browser brand name. Zoom is a camera movement, so the whole desktop grows with it.
- The cursor is a macOS arrow with a small ripple on click.
- `note` text and captions have their own band (white on solid #14141a), so they never cover the app: below the Dock in 1920x1080, above the app in 1080x1920, because platform buttons and captions cover the bottom there. At most 2 lines of 42 or 26 characters, broken after punctuation or before a conjunction.
- The app is recorded once at 2.4x density (1280 px page). The 1080x1920 version is a crop of the desktop without the Dock, 450 page px wide, that moves smoothly to the action area and keeps it above the platform buttons. When there is no action, the crop stays at its last position.
- For a field wider than the crop, the camera starts at the left edge of the field and follows the end of the typed text. Editors with a hidden textarea, such as CodeMirror, use their visible box. The cursor rests below the text.
- The agent reads the README, routes, and seeders in the repo to draft `demo.yaml`. The owner must approve that draft (equivalent to G3).
- Steps: `goto`, `fill`, `click`, `pilih` (choose an option, also in TomSelect and Select2), `upload` (a file in `bukti/`), `press`, `scroll`, `pause`, `note`, and `bab` (tutorial section).

## Tutorial mode

Same `demo.yaml`, approvals, and look as a demo, with these differences:

- One output, `tutorial.mp4`, 1920x1080, at most 300 seconds. Longer work is split into one video per task.
- `bab` starts a section: a full-screen card with the channel colors, matched to a `chapter-card` scene. `note` matches a `demo-clip` scene.
- Subtitles carry a step number that restarts at 1 in every section.
- An outline in the accent color marks the element for 0.9 seconds before it is used.
- `rekam` returns the start time of every section (`bab`) for the description.

## Sensitive data sensor

- One pattern list in `sensor.py` serves the text checks and the recorded pages: email, phone number, NIK or card number, NPWP, token, and public IP address. Private IP addresses are allowed.
- During a recording, `sensor.js` covers matches with an imitation blur before each frame is painted, also in iframes, open shadow DOM, inputs, SVG text, and data that arrives later. Matches in the tab title and address are replaced with boxes.
- The blur is a random pattern that fills the whole box of the element. Neither the content nor the letter shapes are used, so two different values in the same box give the same picture. Data in the middle of a sentence gets a flat gray box, because a CSS highlight cannot be blurred. The width of the box still hints at the length of the data. `redact` boxes on screenshots use the same kind of pattern.
- The page is checked again after every step. Anything still visible cancels the recording.
- `sensor_kolom` in `demo.yaml` covers a table column or form field by its label, for data without a pattern such as names. A label that is never found cancels the recording. `sensor_kecuali` lists values or types that may be shown.
- Text inside images is not read, so the owner still checks the preview.
- Reports give counts and types only, never the values.

## 3D scenes

- Three templates: `judul-3d`, `alur-3d`, `angka-3d`. The agent only fills in parameters in the storyboard. One Blender script (`assets/blender/adegan.py`) reads the JSON, so no 3D code is written per video.
- Blender 4.5 LTS runs without a window with EEVEE (8 samples), view transform `Standard` so the background color matches the channel hex exactly, one light, matte materials, and no particles or effects. Secrets in the environment are removed before Blender runs.
- The camera ends at a slight angle so the thickness of the objects is visible. Content is placed in the safe area above the captions.
- `layar` text and captions are placed over the Blender frames with Pillow, at the same size and position as in `shorts.html`. The result is encoded the same way as HyperFrames output (H.264 High 4.0, no B-frames, BT.709, timescale 15360), so it can be joined without encoding again.
- At most 6 seconds per scene; longer ones are rejected as early as `render.py audio`. Labels in `alur-3d` and `angka-3d` must be mentioned in the narration or on screen, and `angka-3d` must have a `sumber` (G4).
- Rendering takes about 25 seconds per 2.5 seconds of clip on a CPU. Results are cached like other scenes.

## 2D simulations

- One template, `simulasi-2d`, with three kinds: `gerak` (motion from formulas over time), `sebaran` (many points, models `difusi`, `menular`, `antrean`: diffusion, contagion, queue), and `grafik` (chart from a formula or CSV). Shorts only.
- `simulasi.py` always calculates 300 steps, so results do not depend on the length of the narration. `shorts.html` only draws.
- Formulas are parsed with `ast` and a list of allowed functions, without `eval`.
- G4 requires `sumber`, `penyederhanaan` (the simplification), and `uji` with values that are already known (tolerance about 1%). The screen always shows "Simulasi, <penyederhanaan>" or "Data hasil ukur".
- A simulation does not count as evidence. A chart whose lines all come from the owner's CSV does.
- Random models use a fixed seed (`benih`). `simulasi.py hitung` shows the range of results over 10 seeds.

## Long video package

Contents of `out/`:

- `naskah-av.md`: a two-column table, Visual and Audio, plus chapter markers
- `shot-list.md`: a numbered list of shots, grouped by recording setup
- `intro.mp4` (at most 5 seconds), `chapter-XX.mp4` (3 seconds), `end-card.mp4` (20 seconds): 1920x1080, H.264
- `lower-third.mov`: ProRes 4444 with alpha, 5 seconds
- `thumbnail.jpg`
- `metadata.md`
- `checklist-upload.md`

## Technical validation (G6)

| Item | Requirement |
|---|---|
| Shorts | 1080x1920, 30 fps, H.264 yuv420p, at most 58 seconds |
| 16:9 assets | 1920x1080, 30 fps |
| Tutorial | 1920x1080, 30 fps, at most 300 seconds |
| Audio | AAC 48 kHz, -14 LUFS (tolerance 1), true peak at most -1 dBTP |
| Thumbnail | 1280x720, JPG, under 2 MB, at most 4 words of text |
| Title | At most 70 characters, and the script must deliver what the title promises |
| Description | At most 5,000 characters. The affiliate disclosure is directly above the affiliate link |
| Tags | At most 500 characters in total |
| Captions (`tiktok.md`, `instagram.md`, `facebook.md`) | At most 3 hashtags, no banned phrases. Checked when the file exists |
| Chapters | Start at 00:00, at least 3, each at least 10 seconds. Required for long videos |

`checklist-upload.md` for YouTube contains the settings from section 7 of `references/monetisasi.md`: audience (made for kids), AI use, paid promotion, and the related video for Shorts.

## System requirements

- uv and Python 3.11+. Every script carries its own dependency list (PEP 723) and runs with `uv run`
- Node.js 22.19+ for HyperFrames (Phase 3)
- ffmpeg and ffprobe 6+ (Phase 2)
- `GEMINI_API_KEY` from an environment variable, paid account (Phase 3)
- Chromium from Playwright (Phase 5)
- About 464 MB for the speech recognition model, downloaded once from Hugging Face the first time `pada` is used
- Blender (Phase 6)
- Runs on the owner's computer (Windows or Linux)

## Work phases

| Phase | Content | Done when |
|---|---|---|
| 1 | Skill skeleton, SKILL.md, references, channels.json, fonts | The structure tests and `skills-ref validate` pass |
| 2 | gate.py and validate.py, tests first | All gate and validation tests pass |
| 3 | tts.py, render.py, and the Shorts templates | An example storyboard with 2 scenes produces an mp4 that passes G6 |
| 4 | Long video package, thumbnail.py, and progress.py | `out/` is complete and passes G6 |
| 5 | demo_capture.py | A demo of the example app produces 16:9 and 9:16 versions that pass G6 |
| 6 | scene3d.py and 3 Blender templates | Every template produces a clip from one JSON file |
| 7 | Tests with and without the skill, and `kvidi.skill` (a zip with the `kvidi/` folder) | The .skill file installs and runs from start to finish |

## Required tests

- G0: required fields empty (including `kendala`, `hasil`, `pendapat`), `channels.json` missing or invalid, unknown `tujuan`, `sumber_uang` outside the options
- G1: data that passes, data that fails, fail overriding pass, fewer than 10 rows, autocomplete no
- G2: empty evidence folder
- G3: status not yet approved, script changed after approval, URL not recorded or incomplete in `referensi.md`, `referensi.md` changed after approval
- G4: similarity above 0.6, an em dash, en dash, or ellipsis, a profane word, Shorts without related_video, no voice outside `demo` and `tutorial`, a scene without evidence, a number without a source, on-screen text over 6 words (12 for tutorial steps), personal data in the script, more than half of the scenes only text, 3D, or simulation, `pada` missing from the narration, not unique, or out of order, `sorot` outside the lines, repeated template order, a gameplay channel using TTS, purpose umum without related_video still passes
- G5: an image without `aman: true`, a redaction selector not found on the page, personal data in an evidence text file
- G6: wrong resolution, longer than 58 seconds, loudness outside the tolerance, thumbnail of 2 MB or more, chapters not starting at 00:00, a caption with more than 3 hashtags, a source URL missing from the description
- Simulation: dangerous formulas rejected, results match theory (parabola, free-space loss, diffusion, M/M/c queue), a formula without a test, broken CSV
- Render: missing audio file, broken audio file, missing image asset, ffmpeg failing midway (no partial mp4 left behind), zoom steps too close together, the picture changing only after its word is spoken, a still picture detected, music not rising in a long pause, a sound effect that is broken, silent, or longer than its scene
- Demo: typed text visible in the vertical version (full-width field, long text, hidden textarea), subtitle inside its band, element not found within the time limit, credential environment variable empty
- Tutorial: upload from outside `bukti/`, `bab` without a `chapter-card`, longer than 300 seconds, an option that does not stay selected
- Sensor: every pattern found, ordinary numbers left alone, data that arrives late, iframes and shadow DOM, columns and labels, a page that removes the cover, different data giving the same blur (also in SVG text)

## Out of scope

AI avatars, AI-generated footage, music generation, full renders of long videos, automatic uploads to YouTube, and automatic retrieval of YouTube data.
