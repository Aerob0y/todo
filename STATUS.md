# My list status
_Last updated: 2026-12-07 by Claude_

## Goal
A personal to-do homepage that works as a single work dashboard: it picks what to do next, keeps reminders in view, shows project and AI-ticket status, and makes finished work feel rewarding. Desktop start page and phone app, live at https://aerob0y.github.io/todo/.

## Plan
- [x] Pixel desk scene, notebook and mobile capture (#1, PRs #4, #7)
- [x] Tasks: "Do this next", company balance, quick ones, Areas (#2, PR #5)
- [x] Done: animated pixel fishbowl reward (#3, PR #6)
- [x] AI workflow and trays in every repo (`AI-WORKFLOW.md`)
- [ ] First `STATUS.md`: in progress, #8
- [ ] GitHub area: projects with STATUS.md, AI trays and progress reports (#9, in inbox)
- [ ] v2 page: blank page with version links added; what goes on it is not yet planned (check)
- [ ] Roadmap (agreed, not started; see `AGENTS.md`): goals and projects with a Log view, AI pipeline, reward garden, time tracking link, gym card

## Done recently
- 2026-12-07: Time Tracker Day view: ActivityWatch time sorted into client blocks on the PC (todo-data `time/aw_day.py`), unclear blocks first, pick a client, Confirm day; picks teach `time/rules.json`
- 2026-12-07: Time Tracker invoices: newest first, with Draft / Overdue / Paid / All filters (opens on Draft); side panel counts overdue
- 2026-12-07: Notes: Scratch, Snippets, My details and Docs are now one kind of note (same editor, copy, close, delete, hideable list); cursor no longer jumps to the start while typing
- 2026-12-07: Time Tracker Hours check: each day of the month per client against its target (e.g. 4h a weekday) or weekly cap, confirmed vs auto-filled hours, PC and git evidence per day, and a 14-day logging strip (data from todo-data `time/hours.json`)
- 2026-12-07: Add pop-up on phone: one dropdown per field with required/optional markers; buttons on one line; shorthand note removed
- 2026-12-04: Blank v2 page with links between versions
- 2026-12-04: Settings: layout per device (Auto / Desk / Phone)
- 2026-12-04: Animated Done fishbowl (PR #6)
- 2026-12-04: Notebook tabs, reminders agenda and phone capture (PR #7)
- 2026-12-04: AI workflow added (trays, progress reports, STATUS.md)
- 2026-12-04: Task chooser, company balance, quick ones and Areas (PR #5)
- 2026-12-04: Desktop pixel desk scene (PR #4)
- 2026-12-04: Synced rich note library
- 2026-12-03: Home made the single view; filters, lists and bin fixes

## Left to do
- Next (time): feed confirmed days into hours.json; always-visible taskbar widget (live client, colour by category); add Claude project thread titles as evidence
- Next: sort #9 (GitHub area reading STATUS.md, AI trays and progress reports) into Current
- Then: decide what v2 is for (check)
- Then: Goals → Projects layer and a Log view ("what did I deliver yesterday?")

## Blockers and decisions for Michael
- Move #9 from `ai:inbox` to `ai:current` or `ai:backlog`.
- What should the new v2 page become? (check)
- `AGENTS.md` still lists #1–#3 as the current work; they are done. Update the "Current direction" section when the next priorities are set.

## Screenshots
Taken with test data (`tests/fixture.json`) by `python tests/smoke.py`.

![Desk](docs/status/desk.png)
![Phone](docs/status/phone.png)
![Done fishbowl](docs/status/done.png)
![Notebook](docs/status/notebook.png)
