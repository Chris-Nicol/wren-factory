# Why a watering was skipped

## Problem

Fern skips a watering and by the next week can't remember whether it rained, or the can was broken, or there was no time.

## Outcome

Each skipped watering carries a reason, and Fern can look back at the reasons in later seasons.

## Mock or intent

Tapping Skip shows three quiet buttons in the row: Rained, No time, Other. The row then reads "Skipped, rained".

## Acceptance criteria

- [ ] Given a crop is due, when Skip is tapped, then Rained, No time and Other show in its row.
- [ ] Given a reason is tapped, when Today is opened on another device, then the row shows that reason.
- [ ] Given a season has ended, when Fern looks back, then every skip still has its reason.

## Out of scope

Any change to the database schema. Editing a reason later. Free text.

## Data and security

No schema change.

## Test plan

- App: a test of the Today page.

## Decisions

| Question | Answer | Date |
|---|---|---|
| Which reasons? | Rained, No time, Other | 11 June 2026 |
| How long are they kept? | For good, so seasons can be compared | 11 June 2026 |

## Open questions

None.
