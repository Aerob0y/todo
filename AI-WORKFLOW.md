# AI workflow (Claude and Codex)

This is how AI work is planned, queued, run and reported in Michael's repos. The same file is in every active repo. The "My list" dashboard (https://aerob0y.github.io/todo/) reads all of this through the GitHub API.

## 1. Plans

- A plan is a Markdown file in `docs/plans/<short-name>.md`. It covers: the goal, the approach, a checklist of milestones, and links to its issues.
- Break each plan into **issues, one job each**, small enough to finish in one run (about 1–2 hours of agent time). Bigger jobs become several issues.
- Each issue body says: what to do, where (files or folders), what "done" looks like, and how to check it. Link the plan.
- New issues get the label **`ai:inbox`**. Michael sorts them into Current or Backlog.

## 2. Trays (labels)

| Label | Meaning |
| --- | --- |
| `ai:inbox` | New, not yet sorted |
| `ai:current` | Do soon. Scheduled runs pick these up |
| `ai:backlog` | Some day. Only when Michael asks |
| `ai:doing` | Claimed by an agent. Others must not start it |
| `ai:review` | Finished; a PR or result is waiting for Michael |
| `agent:claude` / `agent:codex` | Optional: who should do it |

An issue has exactly one `ai:` tray label. Michael closes issues after review; agents never close their own.

## 3. Doing a ticket

1. Pick the highest priority `ai:current` issue: one labelled `priority:high` first, otherwise the oldest. Skip anything labelled `ai:doing`.
2. Swap the label to `ai:doing` and comment "Started by <agent>".
3. Work on a branch `ai/<issue-number>-<slug>` from `main`. Never push to `main` and never merge. Don't stack PRs on other PR branches.
4. Open a PR that links the issue ("Part of #N", or "Closes #N" when it fully finishes it).
5. Post a **progress report** on the issue (section 5).
6. Update **STATUS.md** (section 4), in the same PR.
7. Swap the label to `ai:review`.
8. If blocked or unclear: put the label back to `ai:current`, and explain what's needed in the progress report.

One ticket per scheduled run. On-request runs can do more if asked.

## 4. STATUS.md: the project at a glance

Every repo keeps `STATUS.md` at its root. It's the answer to "where am I with this project?", and the dashboard shows it on the project card. Rewrite it (don't just append) after every run, keeping it short:

```markdown
# <Project> status
_Last updated: YYYY-MM-DD by <agent or Michael>_

## Goal
One or two sentences.

## Plan
- [x] Milestone 1 ([plan](docs/plans/x.md))
- [ ] Milestone 2: in progress, #12
- [ ] Milestone 3

## Done recently
- YYYY-MM-DD: what changed (PR #34)

## Left to do
- Next: the single most useful next step
- Then: …

## Blockers and decisions for Michael
- …

## Screenshots
![Main view](docs/status/main.png)
```

- **Screenshots:** for anything visual (sites, apps, charts, dashboards), save fresh PNGs in `docs/status/` (overwrite with the same names, at most 4 images, each under 300 KB) and reference them as above. For models or spreadsheets, use a small results table instead.
- Keep "Done recently" to the last 10 entries; older detail lives in the PRs.
- **Public repos:** no client data, names, figures or anything confidential in STATUS.md or screenshots.

## 5. Progress reports

A comment on the issue, starting with this exact heading so the dashboard can find it:

```markdown
### Progress report
**Status:** done | partly done | blocked
**What I did:** …
**Result:** PR #N, files, links, screenshots
**Next:** …
**Needs Michael:** … (or "nothing")
```

## 6. Triggers

- **Scheduled (Claude):** a scheduled task works through `ai:current` across the active repos, one ticket per run.
- **On request:** Michael may say "do N from the backlog". Move them to `ai:current` (or straight to `ai:doing`) and work them.
- **Codex:** commenting `@codex` on an issue starts a Codex cloud task in that repo's environment. It follows this same file.
