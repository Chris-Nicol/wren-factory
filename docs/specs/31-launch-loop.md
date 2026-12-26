# A launch loop for public apps

Issue: #31 · Size: medium · Status: defining

## Problem

When an app has users besides the director, nobody tells them what changed. The factory ships several times a day, and its own release message is written for the director, not for them.

## Outcome

An app with outside users gets one short draft a week in its users' words, ready to post. An app without them gets nothing, and nothing about its releases changes.

## Shape

- **The switch** is a `## Launch` section in the app's `CLAUDE.md`, the same way a Signals section turns on the signal agent. No section, no loop. Adding it is a PR the director merges.
- **The facts** come from `release-notes.py`: every PR that went live since the last notes, the issue each closed, and that issue's spec. It only reads.
- **The words** come from the `launch-notes` skill: it drops what users can't see, writes the notes, and adds an announcement only when something earns one.
- **When** is the Sunday programme note. Daily releases would mean daily notes, so a week's releases become one draft. The director can ask for one at any time.
- **Posting is the director's.** The skill drafts in the project thread and stops.
- **The first time** an app turns the loop on, the draft introduces the app instead, with a short list of what a public app needs and doesn't have.

## Acceptance criteria

- [ ] Given an app with no Launch section, when the Sunday note runs, then nothing is drafted or said about launches.
- [ ] Given a release, when `release-notes.py` runs with no range, then it reads the newest push to `main` and lists each PR once, with the issue it closed and that issue's outcome from the spec.
- [ ] Given `--since`, then it covers everything from that commit to `main`, across several releases.
- [ ] Given a PR that closes no issue, such as a kit bump or a spec, then it is listed apart from the shipped work.
- [ ] Given a PR from someone the factory doesn't trust, then only its number is given, never its words.
- [ ] Given a fix to work that first went live in the same range, then the two are marked as related, so the fix isn't announced as news.
- [ ] Given a range that isn't a straight line from the first commit to the second, or a GitHub error, then it fails and says why, and never prints a partial list.

## Out of scope

- Posting anywhere, email, social accounts, a changelog page in an app.
- Per-app voices beyond one line in the Launch section.
- Notes for agent or API users.

## Test plan

- `tests/release_notes.py`, with GitHub stubbed.
- The skill, by hand, on a real release.

## Decisions

| Question | Answer | Date |
|---|---|---|

## Open questions

Each is built with the default given.

- How often? Default: weekly, with the Sunday note, and on request.
- Where do notes live once an app is public? Default: nowhere yet. The director copies the draft; the first public app decides.
- Does every week with a visible change get an announcement? Default: no, only a new thing users can do that they'd tell someone about.
