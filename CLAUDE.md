# 3d-print

A Claude plugin for the user's 3D printing workflow: find a model, download it, view it, design or adjust it, slice it, check the printer, print and monitor. The main printer is a **FlashForge AD5X** with the 4-slot IFS. Printer facts, protocol notes and earlier lessons are in `../hello-3d-print/CLAUDE.md`.

## Owning the code: the open-source adoption policy

**The goal: nobody can have grounds to sue us.** This is a hobby project, published on a public GitHub repo. When legal safety and convenience conflict, choose legal safety.

**Our license:** MIT, final (user decision, 2026-12-06). The project is never relicensed to GPL or AGPL, and no GPL/AGPL code enters the repo. The repo holds no 3D models; they live in the projects folder. OrcaSlicer (AGPL) stays only as a separate program the user installs, which does not affect our license.

We own our code. We take ideas, and sometimes code, from open-source projects, but nothing in the plugin depends on a project we don't control without a pinned version and a record of why we use it.

### 1. Check the license before taking anything

| License | What we may do |
| --- | --- |
| **MIT, Apache-2.0** (also BSD-2/3, ISC, Zlib, MPL-2.0 for an unmodified library) | Copy code, vendor it, or depend on it. Keep their copyright notice and license text (Apache-2.0: also keep NOTICE and mark changed files). |
| **LGPL** (e.g. OpenCascade under build123d) | Allowed **only as an unmodified dependency installed from PyPI on the user's machine**. Never copy its code, never modify it, never vendor or ship its files (wheels, binaries) in the repo or a release. List it in `THIRD_PARTY_NOTICES.md`. Our repo stays MIT. (User decision, 2026-11-25.) |
| **GPL, AGPL** | **Never copy code.** We may read the project to learn *what* it does (protocol fields, file formats, behaviour) and write our own version from that understanding. We may call it as a separate program the user installed (for example the OrcaSlicer CLI), never bundle or link it. |
| **No license, NOASSERTION, PolyForm / non-commercial, custom** | Treat as "all rights reserved". Ideas only. No code, no vendoring. |

- Check the `LICENSE` file at the exact commit we take from, not only the GitHub badge. Licenses change (for example, the MCP projects are moving from MIT to Apache-2.0).
- A clean-room rewrite from AGPL code must not be a line-by-line translation. Write down the behaviour first (in the registry entry), then implement from those notes.
- Reverse-engineering our own printer's network traffic or file formats for interoperability is fine. Never ship vendor binaries, keys or firmware.

### 2. Bookmark every source in `UPSTREAMS.md`

Every project we take something from gets an entry in `UPSTREAMS.md`. Record:

- repo URL and license (SPDX id, checked at the pinned commit)
- **pinned version**: release tag **and** commit SHA, plus the date we checked
- **how we use it**: `dependency` (pinned in a lockfile), `vendored` (copied into `third_party/<name>/` with its LICENSE), `ported` (re-written in our code, with a comment `# ported from <repo>@<sha>: <path>` at the top of the file), or `idea` (no code taken)
- **what we took**: the files, functions or ideas, and where they live in our code
- **watch for**: what kind of upstream change would interest us

Vendored and ported code keeps the upstream license header, and `THIRD_PARTY_NOTICES.md` lists it.

### 3. Review upstreams on a schedule

A scheduled review runs **every two weeks**, and it also runs before any release. For each entry in `UPSTREAMS.md`:

1. Compare the pinned SHA with the current default branch and the latest release: `gh api repos/<owner>/<repo>/compare/<pinned_sha>...HEAD`, plus the release notes and CHANGELOG since the pinned tag.
2. **Check the license again.** If it changed to anything outside MIT/Apache-class, flag it at the top of the report and don't adopt anything new from that project.
3. Sort what changed into: **fixes** (bugs in areas we use or ported), **features** (things on our wishlist or "watch for"), **breaking** (API or format changes affecting a `dependency` entry), and **ignore**.
4. Write the report to `docs/upstream-reviews/YYYY-MM-DD.md`: one section per upstream, each with a recommendation (adopt / consider / ignore) and the commit links.
5. **Don't adopt automatically.** The user decides. After an adoption, update the pinned tag, SHA, date and "what we took" in the same change.

The user's machine runs the review with the plugin's `upstream-review` skill. A scheduled cloud routine can run it too, once the repo is on GitHub.

### 4. Model sites, downloaded models, and names

- **Respect each site's Terms of Service.** Use official APIs where they exist (Thingiverse has one). Where a site has no API, or its terms forbid automated downloading, don't scrape behind a login: open the model page for the user, let them click download, then pick the file up from their Downloads folder.
- **Every downloaded model keeps its license and author.** Record the license (for example CC-BY, CC-BY-NC, or the site's standard licence), the author and the source URL in the project folder. Show them to the user. Never put third-party models in our repo or in examples.
- **Trademarks:** "FlashForge", "AD5X", "MakerWorld" and "Bambu" may be used to describe compatibility ("works with the FlashForge AD5X"). Never use their logos, and never name the plugin as if it were theirs.
- **Slicer:** OrcaSlicer is run as a separate program the user installs. Never bundle it, link it or copy its code, so our MIT license stays clean.

## Documentation

- Keep `README.md` and `docs/` **concise, practical and up to date**. Lead with what to do, not how it works. A new user should get to a first print quickly without wading through details. Design internals belong in `docs/superpowers/specs/`, not in user docs.
- Prefer a short video or GIF over long text where it helps (scripted with VHS in `docs/media/*.tape`, so it can be re-recorded). Never show secrets in recordings.
- Every command in the docs must run as written. When a feature changes, update its doc page in the same change.

## Working rules

- **Never cite bare IDs.** When referring to a spec requirement, finding, task, preference or rule, always give its title with the ID: "R6: spec-driven print projects", "F5: estimates miss the warm-up", never "R6" or "F5" alone. The user doesn't remember what the IDs mean and shouldn't have to look them up.

- **Language:** work on this repo (code, specs, plans, reviews, commits) in English. Print projects and every UI (panes, viewer pages) follow the user's local profile `~/.config/3d-print/user.md`; for this user that's Hebrew, right-aligned. **Hebrew first: everything is right-aligned by default**, not only text. A pane is drawn in a left-to-right page, so every column Box that holds pictures, buttons or selects takes `alignItems="flex-end"`, every row takes `flexDirection="row-reverse"`, and SVG drawings put item 1 on the right; a pane test guards it. Chat replies are Hebrew by default (the skills and the CLAUDE.md blocks `3dp env` writes say so), each line starting with a Hebrew word and never with a direction mark (the chat shows `‏` as text); since the chat panels align every paragraph left, `hooks/rtl.tsx` redraws any reply that holds Hebrew right to left. Never write personal or household details (names, children, hobbies) into the repo; it's public.
- **Per-folder install only (user decision, 2026-12-05):** the plugin is never installed or enabled at user scope; no wrapper scripts, `--settings` tricks or install scripts. A folder has it when its own `.claude/settings.json` turns `3d-print@3d-print` on; that alone is enough (Claude resolves it from the known marketplace; tested 2026-12-05), and Claude never reads a parent folder's (tested), so every folder needs its own. `3dp env --projects` and `3dp init` write it for the projects folder and its projects; any other folder gets it from the user-level skill in `user-skills/install-3d-print/` (installed by copying it to `~/.claude/skills/`; it runs `claude plugin install --scope project` there, or `--update`, and checks a fresh session loads it). Claude desktop is set aside until it supports per-folder plugins (it can start a session in a spare folder and only then move). This repo never has it on; test the working copy with `claude --plugin-dir .`. When probing with `claude -p` from inside a Claude session, clear the environment (`env -i HOME="$HOME" PATH="$PATH" USER="$USER" claude …`): inherited `CLAUDE_CODE_*` variables make the child ignore folder settings.
- **Shipping a change to the projects:** Claude Code caches a plugin by version, so every feature commit bumps the patch version in `.claude-plugin/plugin.json`. Then `claude plugin marketplace update 3d-print`, and in each project folder that should get it, `claude plugin update 3d-print@3d-print --scope project` (or the skill's `--update`); `3dp env --projects` refreshes every project's CLAUDE.md block. Restart Claude there to load it.

- The user is new to 3D printing. Do printer actions **for** them over the network whenever the API allows, instead of sending them to the printer's screen. For every other physical action (load or unload filament, heat, home, level, pause, cancel): recommend and explain why, get one clear OK, act, then verify (progress fields, camera snapshot) and report. **Starting a print (upload, clear plate, start) needs no OK** (user decision, 2026-12-07). No reassurance padding: report results and what needs the user, nothing else. The print pane (`hooks/`) never commands the printer: it shows the print's status, and its buttons only send chat messages (**↗ SolidCraft** asks Claude to open the design, **תקן את זה** asks for the recovery). Read-only calls are fine anytime. Confirmation levels are in the design doc, §7.1.
- **Less filament** (user decision, 2026-12-10): every print uses as little filament as its strength allows. The viewer message offers fill options from `3dp fill-options` (grams and time each, Claude's pick from the spec); the user answers size and fill in one reply. Designed parts are made hollow where nothing needs to be solid. Details: `skills/prep-print/references/fill-options.md`.
- **Fast path to a print** (user decisions, 2026-12-02 and 2026-12-07): no filament feed test, no pre-print questions and **no print OK**. After the size and fill choice in the viewer, Claude builds, uploads, clears the plate when needed and starts, then sends one short report. It waits only when the printer is busy, the camera shows something on the plate, or glue must go on first.
- **Hangs on "uploading file" / "unpacking file"** need a power cycle. Two causes: a one-off hang that leaves the stored copy broken (fixed by a new name: every upload gets one, `<name>-MMDD-HHMM`, done by the `upload` tool; `/gcodeList` shows only the 10 newest files, so "not listed" proves nothing), and **slice settings: adaptive cubic infill with `infill_combination`** hung it 5 times in 6 whatever the name, leveling or upload path, and printed once re-sliced with crosshatch (2026-12-07). `3dp build`/`reslice` warn about those settings; never print a file with that warning. Playbook: `skills/print-watch/references/recovery.md`. The read-only `preflight` (file colours match the slots) still runs, silently. Feed a slot (`load_slot`) only to recover a failed feed. Details: `skills/prep-print/references/ready-to-print.md`.
- Secrets (`AD5X_SERIAL`, `AD5X_CHECK_CODE`, site logins) live in env vars or an ignored local file. Never print, commit or log them.
