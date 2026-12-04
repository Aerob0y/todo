# My list

A personal to-do homepage: tasks, reminders, lists (movies, books…) and thoughts, with tags, filters, grouping and recurring tasks.

- **App:** this repo, served by GitHub Pages at https://aerob0y.github.io/todo/. It contains no personal data.
- **Data:** `tasks.json` in the private repo `Aerob0y/todo-data`, read and written through the GitHub API with a fine-grained token stored only in each browser.

## Quick add shorthand

| Type | Meaning |
| --- | --- |
| `!high` `!med` `!low` | Priority |
| `&Pricing` | Existing Area (use underscores for spaces) |
| `@ZQN` | Company (new names are added automatically) |
| `^today` `^tomorrow` `^fri` `^12/1` `^3jan` `^2027-01-03` | Due date (day/month, UK style) |
| `^14:00` | Time |
| `^week` `^soon` `^someday` | Rough time |
| `~S` `~M` `~L` | Size |
| `#ski-trip` | Tag (as many as you like) |
| `+Movies` | Add to a list (makes it a list item) |
| `*daily` `*weekly` `*monthly` `*yearly` `*2w` `*3m` `*mon,thu` | Repeat |

Press `/` to jump to the add box.

## For developers and agents

See `AGENTS.md` for how the code works, preferences and the roadmap. Run `python tests/smoke.py` before pushing.


Tasks choose one highest scoring action with two alternatives. Skip for now reduces its nudge and resets neglect without moving it towards Let go; Not today parks it until tomorrow. Company balance adds 1–3 points after 3–9 days without task attention (Personal includes items without a company).

Quick ones is a daily batch of up to three tasks of size 1–3; estimates use 5, 10 and 30 minutes. Completing the batch celebrates and records a reward for the future fishbowl. Kind icons are guessed from titles and can be overridden, or hidden with None, in Add/Edit. Manage Areas in Settings, assign them in Add/Edit, and select Group → Area for coloured sections with a next action and stalled status.
