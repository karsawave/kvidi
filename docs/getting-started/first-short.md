# Your first Shorts

**English** · [Bahasa Indonesia](first-short.id.md)

You need the [requirements](../../README.md#requirements) for Shorts, and something you made: a screenshot, a config file, or a recording.

1. Create a working folder and open your agent there. Ask: "Make a Shorts about how I fixed the 404 in Traefik. The files are in this folder."
2. Answer the questions about your channel. The answers go to `channels.json`, so you only do this once. See [channel profile and purpose](../channels/channel-profile.md).
3. For a monetized channel, fill `lorong-sepi.csv` with the top 10 YouTube results for your keyword. The skill does not guess these numbers.
4. Read `naskah.md`, the script. Ask for changes, or say you approve it. Any later edit needs a new approval.
5. Record the scenes marked `rekaman`, or let the skill generate the ones marked `tts`.
6. Listen to `build/audio-preview.wav`, then watch `build/preview.mp4`. Approve each one.
7. The finished video and the upload checklist are in `out/`. Upload them yourself.

```
my-videos/
  channels.json
  videos/
    traefik-404/
      brief.yaml         purpose, audience, and your story
      bukti/             your evidence: screenshots, configs
      naskah.md          the script you approve
      referensi.md       web sources and quotes, if the script uses any
      storyboard.json    one entry per scene
      audio/
      build/             previews and gate-report.md
      out/               files to upload
```

If a gate fails, `build/gate-report.md` says which scene and why.
