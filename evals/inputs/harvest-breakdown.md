# Harvest log: breakdown

Parent: #4. No mock: both screens use existing components.

| # | Title | Size and why | Depends on | Delivers | Open |
|---|---|---|---|---|---|
| A | Harvest table | medium: a migration under `supabase/` | nothing | The `picks` table, its policy and their tests | none |
| B | Log a pick from Today | medium: over 5 files with tests | A released | Picking is logged in three taps, with undo | none |
| C | Harvest page | big: a new page | A released, B in `next` | This season's totals for each crop | none |

## A. Harvest table

- Given Fern is signed in, when a pick is saved with a crop, a day and an amount, then it can be read back.
- Given an amount other than handful, bowl or basket, when it is saved, then it is refused.
- Given nobody is signed in, when picks are read, then nothing comes back.

## B. Log a pick from Today

- Given Today is open, when "Picked something" is tapped, then every crop is listed by name.
- Given a crop is chosen, when an amount is tapped, then the pick is saved with today's date and the row reads "Picked: Beans, a bowl".
- Given a pick was saved under ten seconds ago, when Undo is tapped, then the pick is gone.
- Given ten seconds have passed, when Today is still open, then Undo no longer shows.
- Given saving fails, when an amount was tapped, then Today says "Couldn't save that. Try again."

## C. Harvest page

- Given picks this calendar year, when Harvest opens, then each picked crop shows its count of handfuls, bowls and baskets, most picks first.
- Given a crop has no picks this year, when Harvest opens, then it isn't listed.
- Given picks only from last year, when Harvest opens, then it says "Nothing picked yet."
- Given the picks can't be loaded, when Harvest opens, then it says "Couldn't load your harvest. Pull down to try again."

## Decisions (from the grill on #4)

- Amounts are a handful, a bowl or a basket. No weights.
- A season is the calendar year, and only this one is shown.
- Undo lasts ten seconds. No other editing or deleting.
- No export, no photos, no comparison with other years.
