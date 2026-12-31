# AGENTS.md

This repo is one Agent Skill: `skills/kvidi/`. To make a video, follow its [SKILL.md](skills/kvidi/SKILL.md). The rules below are for changing the skill itself.

## How to work

1. Read [docs/specification.md](docs/specification.md) before writing code.
2. Write an architecture plan per phase (data flow, file structure, impact, edge cases) as a spec in `_tasks/plan/`, following "Task specs" in [CLAUDE.md](CLAUDE.md). Wait for **ACC SPEC** with its number, for example `ACC SPEC 000`, before writing code.
3. Finish one phase, including its tests, before starting the next.
4. Do not delete or skip a failing test. Fix the root cause.
5. After each phase, give a summary: the technical reasons, then the risks to check by hand.
6. If a specification is ambiguous, ask first. Do not assume.

## Repo rules

- This skill must work on its own and when any agent or skill calls it. kwav is one caller, never a requirement: do not make a step depend on kwav being installed, on its files, or on another skill. Anything from another skill is optional input with a fallback, and the subagent talks about "the caller", not kwav.
- The skill content is Indonesian, and `SKILL.md` stays under 500 lines. The skill is general: do not write the name of a specific channel, brand, or owner in it.
- kwav uses `agents/kvidi-runner.md` for `/kwav video`. If its summary format or statuses change, also update "Video delegation" in kwav's SKILL.md. The runner never approves anything itself.
- `agents/kvidi-editor.md` stays read-only (`Read, Glob, Grep`). A subagent may not be able to start another one, so kwav starts the editor after the runner returns a script.
- Docs come in pairs: `name.md` (English) and `name.id.md` (Indonesian). Change both. `AGENTS.md`, `CLAUDE.md`, and `CHANGELOG.md` are English only.
- No em dash, en dash, ellipsis character, or curly quotes anywhere (CI fails on them).
- User-visible changes go under `## Unreleased` in `CHANGELOG.md`.
- `channels.json` in the root is a private profile and is not in git.

## Tests

```
uv run --no-project --with pytest --with "pyyaml<7" --with "pillow<14" --with playwright==1.66.1 pytest -m "not render"
```

Without `-m "not render"`, the tests also render real videos. That needs `npm ci --ignore-scripts --prefix skills/kvidi/engine`, ffmpeg, and Playwright's Chromium. Run the full version after changing `render.py`, `demo_capture.py`, `scene3d.py`, `simulasi.py`, `sensor.py`, `sensor.js`, or a template, because CI does not render.

## Branches

The same in all seven repos of the family. GitHub keeps two branches: `main` is what users install, `development` is where the work happens.

- Commit on `development`. For a large or risky change, start a short branch from `development`, merge it back, and delete it.
- Changes reach `main` only through a pull request from `development`, merged when `check` is green. CI may not run on a plain push to `development`, so run the tests before you push.
- Merge with a merge commit: `gh pr merge --merge`. Squash and rebase create new commits on `main`, and the two branches drift apart. Leave out `--delete-branch`, because `development` stays.
- Right after the merge, bring `development` up to date:

  ```
  git switch development && git pull --ff-only
  git fetch origin && git merge --ff-only origin/main && git push
  ```

- Never force push `main` or `development`. If `--ff-only` fails, stop and look at the commits that differ.
- An agent commits, pushes, and merges only when asked.

## Code style

Write code that a programmer who has never seen this repo can follow.

- English for everything in code: names of files, functions, variables, and tests, plus comments, docstrings, log lines, and commit messages. Text shown to the user, and the content of a skill, may be Indonesian. Keep that text apart from the logic.
- Names say what a thing is or does: `parse_report`, not `proc` or `data2`. Follow the language's convention (PEP 8 for Python, camelCase for JavaScript).
- One function, one job. Return early instead of nesting deeply. Give a number or string with a special meaning a named constant.
- Comments explain why, not what. Delete dead code instead of commenting it out.
- Use the standard library and helpers that already exist before adding a dependency or an abstraction. Pin the dependencies you do add.
- Validate input from users, files, and the network. Error messages say what went wrong and what to do. Never swallow an error silently.
- No secrets in code, logs, or tests. Never build a shell command or SQL query by joining strings with input.
- Logic that can break gets a test. Run the tests before every commit.
- Older code that is still in Indonesian: do not mix languages in one file. Translate the whole file in its own commit, with no change in behavior, before adding to it. Command flags, config keys, file formats, and status words that users or other skills rely on keep their names, unless the old name keeps working as an alias.

## Releases

Only when asked.

1. Bump the version in `skills/kvidi/SKILL.md` (frontmatter and the "Status alat" section) and `.claude-plugin/plugin.json`.
2. Rename `## Unreleased` in `CHANGELOG.md` to `## kvidi X.Y.Z · YYYY-MM-DD`.
3. Commit `Release X.Y.Z` on `development` and bring it to `main` as described in "Branches". Then tag `vX.Y.Z` on `main` and push the tag. The `release` workflow builds `kvidi.skill` and publishes it.
