# Channel profile and purpose

**English** · [Bahasa Indonesia](channel-profile.id.md)

## channels.json

Lives next to `videos/`, outside the skill. Copy [the example](../../skills/kvidi/assets/channels.json), or let the agent fill it from your answers. Add as many channels as you like. The key of each profile is what you write as `channel` in `brief.yaml`.

| Field | Meaning |
|---|---|
| `nama`, `handle` | Shown on cards. `handle` wins when it is filled |
| `bahasa` | Script language code, such as `id` or `en` |
| `niche` | The channel's topic |
| `warna_dasar` | Background, `#RRGGBB`. It must be dark because template text is white |
| `warna_aksen` | Accent color, `#RRGGBB` |
| `suara` | `rekaman` (your recording), `tts`, or both. Default: both |
| `gameplay` | `true` for video game channels. Narration must then be your own recording |

## Purpose

Set `tujuan` in `brief.yaml`:

| Value | Use it for | Rules |
|---|---|---|
| `monetisasi` (default) | channels aiming for YouTube ad revenue | every gate applies |
| `umum` | product promotion, internal tutorials, portfolios | no niche test, `sumber_uang`, or `related_video` |

Evidence, your approval, covering sensitive data, and technical checks apply to both.
