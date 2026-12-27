# CLAUDE.md

@AGENTS.md

## Task specs

Every change that needs a plan gets one spec file. Waiting specs are in `_tasks/plan/`, finished ones in `_tasks/done/`.

- **Never in the repo:** `_tasks/` is private and stays on the owner's computer. It is in `.gitignore`. Never commit it, never use `git add -f` on it, and do not link to a spec from a file that is in the repo.
- **Name:** `{000}-spec-{problem}.md`, for example `000-spec-gambar-tidak-ikut-ucapan.md`. The number has three digits and is one higher than the highest number in both folders. Never reuse a number. `{problem}` is a short slug in lowercase with hyphens, and names the problem, not the solution.
- **Content**, in Indonesian: Masalah, Solusi, Alur data, Berkas, Dampak, Kasus tepi, Selesai jika. One phase per spec. Name any spec it depends on.
- **Approval:** write code only after the owner sends `ACC SPEC 000` with the number of that spec. It approves that spec only. A question, praise, or approval of another spec is not approval.
- **During the work:** if the solution, impact, or scope has to change, stop, update the spec, and ask for `ACC SPEC` again.
- **Done:** when every item under "Selesai jika" is met and the tests pass, add a "Hasil" section (what changed, test results, what to check by hand), then move the file to `_tasks/done/` with the same name. If something fails or was not tested, the file stays in `_tasks/plan/` and you say why.
