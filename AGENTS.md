# Hand-off: "My list" to-do homepage

Notes for an AI agent (Codex, Claude) continuing development. Read all of this before changing code.

## What it is

Michael's personal to-do homepage, used as the Edge start page on his laptop and installed on his phone.

- **This repo (`Aerob0y/todo`, public):** the app, served by GitHub Pages at https://aerob0y.github.io/todo/. Pushing to `main` deploys it within a minute or two.
- **Data repo (`Aerob0y/todo-data`, private):** a single `tasks.json`, plus `README.md` (data format) and `AGENTS.md` (rules for agents editing tasks). The page reads and writes that file through the GitHub contents API, using a fine-grained token the user pastes once per device. The token is stored only in the browser's localStorage.

**This repo is public.** Never commit personal tasks, notes, tokens, or anything copied from `todo-data`. Use `tests/fixture.json` for sample data.

## How the code is laid out

Everything is in `index.html`: CSS, then one script of vanilla JS. There's no build step, no framework and no dependencies, apart from two Google Fonts (Press Start 2P, VT323) used by the pixel theme. Keep it that way unless Michael asks otherwise.

The script is split by banner comments (`/* ===== Name ===== */`), in this order:

| Section | What's there |
| --- | --- |
| Config & storage | `LS` localStorage wrapper (keys prefixed `todo.`), connection settings, constants (`TYPES`, `PRIOS`, `SIZE_LBL`, `WHENS`, `BUCKETS`) |
| Date helpers | Local-date strings `YYYY-MM-DD`, `fmtDue`, `bucket` (Overdue/Today/This week/Soon/Later/Someday/No date), `nextDue` for repeats |
| GitHub API | `ghLoad` / `ghSave` (contents API, base64 UTF-8, `sha` for optimistic locking) |
| State | `data` (the file), `sha`, `pending` mutations, `ui` (per-device view state in localStorage), `mutate`, `save`, `load`, `normalise` |
| Item operations | `completeItem` (repeats roll forward instead of completing), `restore`, `deleteItems` (moves to `data.bin`) |
| Score, nudges, park, let go, subtasks | `score` / `whyText`, `nudge` (↑/↓, 3 downs → `letgo`), `parkItem`, `unpark`, `rescue`, `addSubtask`, daily `pickResurface`, `missingDetail` / `needsDetail` |
| Home | The desk: `homeHtml` builds 7 areas and focus mode, plus `notesHtml`, `moveItem` (drag/drop target logic), `openBin`, colours (`coColor`, `secColor`), pixel icons (`PXI`, `pxIcon`) |
| Quick-add parser | `parseQuick`: shorthand `!high @Company ^fri ^14:00 ~1..~10 #tag +List *weekly #ai` |
| Filtering, grouping, sorting | `inTab`, `matchFilters`, `visibleItems`, `cmp` (default sort = score), `groupsOf` |
| Rendering | `render()` rebuilds the whole `#app` innerHTML on every change; `itemHtml` renders one row (collapsed = title + small flags; expanded = details + actions) |
| Drawer (edit) | `openEditor`: the full edit panel |
| Add pop-up | `openAdd`: chips for type/when/priority/company/tags, a size slider and repeat |
| Swipe | Touch swipe between tabs on phones |
| Settings modal | Look (pixel/classic), Home sections, companies (with colour pickers), lists, tags (rename/merge), saved views, connection, backup |
| Events | Delegated listeners on `#app` for click / change / input / keydown / drag |

### Key mechanics, don't break these

- **Every data change goes through `mutate(fn, label)`.** It applies `fn(data)`, queues it, re-renders, and saves after 700 ms. If GitHub returns 409 (someone else saved), `save()` reloads the file and **replays every pending `fn`** on the fresh copy. Mutation functions must therefore look items up by id inside `fn` and be safe to re-run. Never capture item objects from outside.
- **`render()` replaces the DOM.** Focus, caret position and scroll position of each area are saved and restored around it. Anything holding focus needs a stable `id`.
- **Per-device UI state** lives in `ui` (localStorage `todo.ui`): `tab`, `focusArea`, `openAreas`, `notesOpen`, `noteTab`, `theme`, filters and so on. **Shared state** lives in `data.settings` (companies, colours, Home sections, saved views, daily reminder pick).
- **Old data must keep loading.** `normalise()` upgrades old shapes, e.g. sizes `S`/`M`/`L` → 3/6/8, and adds missing `notes` and `bin`. Add migrations there, never by rewriting the file elsewhere.
- **Service worker** (`sw.js`) is network-first for app files. Bump `CACHE` when you change caching behaviour.

## Data model (summary; full detail is in `todo-data/README.md`)

`{ version, settings, notes: {longterm, scratch, daily:{date:text}}, bin: [...], items: [...] }`

Item fields:

- `id`, `type`: `holding`, `task`, `reminder`, `list` or `thought` (thought is legacy, shown with Holding).
- `title`, `notes`, `link`.
- Optional `kind`: email/call/form/pay/read/write/meet; unset guesses from title, `none` hides the icon.
- Optional `area`: a name from `settings.areas` (`{name, color, company?}`).
- `company`, `priority`: `high`, `med` or `low`.
- `size`: 1–10, from minutes to 1 month. See `SIZE_LBL`.
- `due`, `time`, `when` (a rough label, used only when there's no due date), `tags`, `collection`.
- `repeat {freq, interval, weekdays, from}` and `history`.
- `parent`: one level of subtasks only.
- `nudge`, `downs`, `letgo`, `touched` (neglect is measured from this).
- `park {until|null, since, waiting}`: the back burner. Follow-up is due when `until <= today`.
- `ai`, `aiStatus` (`ready`, `doing` or `review`), `aiBrief`, `aiResult`.
- `done`, `doneAt`, `archived`, `created`, `updated`, `order`.

**Score** = importance (High 6, Medium 4, none 3, Low 2) + time (Overdue 8, Today 6, This week 4, Soon 2, Later or none 1, Someday 0) + neglect (+1 per 14 days untouched, max 4) + company balance (+1 per 3 days since company task attention, max 3; no company = Personal) + 3 × nudge + 20 when a follow-up is due. A parent scores as high as its most urgent open subtask.

## The Home desk (current UI)

Desktop mounts Tasks, Reminders and Back burner below the pixel scene, sized to the viewport without page scroll. The scene opens the notebook, lists, holding tray, GitHub, full reminders and Done; its bin is the only desktop bin. The daily reminder is a wall note and Let go is a bin badge.

Tasks has a score-ranked chooser, two alternatives, a daily Quick ones strip and two balanced columns of task sections. Reminders is an agenda grouped Today (including overdue), Tomorrow, This week (next seven days) and Later, with times visible on collapsed rows.

The notebook opens full screen with Scratch, Snippets, My details, Docs and Lists tabs. Scratch saves timestamped entries on double Enter or New entry. Snippets support copy, edit, delete and ordering. Details are tap-to-copy and have a one-off plain-text warning per device. Docs keeps the existing synced note library, local Markdown files and legacy long-term/daily notes. Lists reuses shared collection items, with checkboxes only inside the notebook; the bookshelf is a shortcut to that tab.

Phones start with Note / Holding / Idea for AI capture (Enter saves, Shift+Enter inserts a newline), area launchers, the next three tasks and today's reminders. Stacked headers retain access to all areas. Holding and AI captures both create Holding items; AI sets `ai:true, aiStatus:'ready'`.

Drag/drop onto the notebook copies the item's title and notes into Scratch, preserving the original item. Other scene objects use `moveItem`. Area names or expand buttons open focus mode, with Back/Escape to return.

## Layout mode

Settings → "Layout on this device" sets `ui.layoutMode` (`auto`, `desk` or `phone`, saved per device). `applyLayoutMode()` turns the width-based `@media` rules on or off at runtime. In Desk mode on a narrow screen it also sets the viewport to `width=1280`, so a phone zooms out to the full desk. Always use `isNarrow()` rather than your own width checks, and keep width breakpoints as `max-width:1000px` / `min-width:1001px` / `max-width:700px` so the switch keeps working.

## Michael's preferences (learned the hard way)

- **No helper or explanatory text in the UI:** no empty-state messages, no "drag here to…", no tab descriptions. Short placeholders are fine.
- The **pixel art theme is the default**. Classic stays available in Settings. Check both, in light and dark.
- **Collapsed rows show only the title.** Status is shown as small pixel symbol flags with a hover tooltip, not text pills:
  - flag = follow-up
  - ? = needs detail
  - hourglass = parked
  - robot = AI ticket
  - stack = subtasks
- **Tick boxes are coloured by company.** There are no separate company dots. The priority bar runs down the left edge.
- **Edit and Add panels close only from their buttons.** The buttons are pinned to the bottom.
- **Size is a 1–10 slider:** Minutes, 10 min, 30 min, 1 hour, 2 hours, 4 hours, 1 day, 3 days, 1 week, 1 month.
- He prefers small, quick changes he can try immediately. Push to `main` when a change is tested.

## Testing

```
pip install playwright && playwright install chromium
python tests/smoke.py        # serves locally, fakes the GitHub API with tests/fixture.json, screenshots in tests/out/
```

- Run it before every push.
- Add a check for each behaviour you build. HTML5 drag is simulated with the `drag()` helper.
- **Look at the screenshots.** Most regressions so far were visual: overflowing columns, cramped headers, wrapped buttons. Check desktop at around 1250–1920px wide, and a phone at 390px.
- Never test against the real data repo.

## Current direction (December 2026)

The board is becoming a single **work dashboard**. In priority order:

- **Tasks** is the main focus: it chooses what's next, makes small tasks easy to start, and balances time across companies.
- **Reminders** form an always-visible agenda.
- **GitHub** shows project status and AI tickets.
- **Done** is a reward you want to look at.
- **Notes, Lists and Holding** stay out of the way until needed.
- **Mobile is capture-first.**

The work is in three issues labelled `ai-ready`, to be done in this order:

1. #1 Pixel desk scene, notebook and mobile capture
2. #2 Tasks: "Do this next", company balance, small-task icons, Areas
3. #3 Done: animated pixel fishbowl reward

Don't stack PRs on other PR branches: always branch from and target `main`. A stacked PR merged into its base branch never reaches the live site. Work through them one at a time, each on a branch with its own PR (or push to main if Michael asks). Comment on the issue with what changed and screenshots, then close it.

## Roadmap (agreed plan, not yet built)

1. **Goals and projects:** add two fixed levels above tasks (Goal → Project → Task → checklist). Each project has a status, a next action ("stalled" if it has none), progress and a running note. Plus a **Log** view answering "what did I deliver yesterday?" (completions by day, a "did something" quick entry and a copyable summary).
2. **AI pipeline:** Idea → shaping → ticket as a GitHub issue labelled `ai-ready` in the project's repo → PR. A `PROGRESS.md` handoff note per multi-run job. A manual capacity panel (when each tool is next free). "Resume at reset" via scheduled runs that only open PRs. The GitHub area should show issues and PRs.
3. **Reward garden:** a pixel garden in the Done area, showing the last 14 days. Plants for completions, rarer flowers for long-avoided tasks, weeds for overdue tasks, a "Daily three" of small tasks, and focus-session trees. Things fade gently; nothing dies.
4. **Time tracking link:** Michael's AutoTimesheet (AutoHotkey, with a 15-minute popup and window logs) lives on his PC. The plan is to auto-classify the active window to a project, split "Offline" into Away and Working off-screen, and push only daily minutes per project to `todo-data`. Raw window titles stay local.
5. **Gym:** Hevy API (needs Hevy Pro) feeding a gym card and the garden.

## Known gaps and ideas

- Holding items can't be ticked off; they must be moved first. That's intentional.
- No push notifications; reminders are visual only.
- Mobile can't drag; Move to… covers it.
- Agent instructions for editing tasks are in `todo-data/AGENTS.md`. Keep them in sync when the data model changes.


## Desk layout after review

Desktop mounts Tasks, Reminders and Back burner only. Scene objects open the other areas in focus mode; the scene bin is the only desktop bin (focus mode retains a header bin). The daily reminder opens from a wall note and Let go opens from the bin badge. Neither card occupies Tasks. The desktop layout uses the available viewport height, including at 1250 × 760.

Phones retain stacked area headers alongside capture and launchers. Lists opens the notebook's Lists tab.

## Task chooser and reward handoff

The Tasks area starts with one score-ranked hero and two alternatives. Quick ones uses `settings.quickBatch` (`id`, `date`, `ids`, `completedIds`, optional `completedAt`) for a stable daily batch. Completing it appends `{id, date, ids}` to `settings.quickRewards` once, for the fishbowl in #3. All updates use replay-safe mutations. Area grouping includes empty areas so stalled work streams remain visible.


## Notebook data

All new notebook content lives under `data.notes`: `scratchEntries: [{id, created, text}]`, `snippets: [{id, name, text}]`, and `details: [{id, label, value}]`. `normalise()` imports legacy `notes.scratch` once when `scratchEntries` is absent, retaining the original text; existing `longterm`, `daily` and `library` are preserved. Lists continue to use existing `data.items` with `type:'list'` and `collection` so old devices can read them.

Append Scratch entries with a stable id and ISO timestamp; do not overwrite existing entries. Snippet/detail updates and ordering must survive mutation replay by id. Do not store passwords in My details. `ui.bookTab` remembers the device's notebook tab; `todo.detailsWarning` remembers its warning acknowledgement. Docs edit timers capture content before navigation so switching tabs cannot save an empty editor.
## AI workflow

Follow `AI-WORKFLOW.md` in this repo for planning, picking up issues (labels `ai:inbox`, `ai:current`, `ai:backlog`, `ai:doing`, `ai:review`), progress reports and keeping `STATUS.md` up to date.
