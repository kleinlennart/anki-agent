# Study insights

Reading is tier 1, so explore freely. Summarize: a few numbers and 2–4 concrete suggestions, not raw data.

## Sources

| Question | Call |
| --- | --- |
| Today so far | `call statistics.getToday` |
| Streak and activity | `call statistics.getReviewDays` |
| Collection or deck overview | `call statistics.getSummary` (optionally per deck; see `help`) |
| Due and new counts per deck | `call decks.getCounts '{"deck":{"name":"X"}}'` (includes subdecks by default) |
| Review history | `call reviews.list` (paged, `afterId`; see `help reviews.list`) |
| What's hard | `count cards -- 'prop:lapses>=4'`, `find 'tag:leech' --stats`, `find 'rated:7:1' --stats` |
| Coverage | `count notes 'deck:X'`, `count cards 'deck:X is:new'` |

## Useful analyses

- **Workload forecast:** due counts plus new cards per day. Warn when reviews are growing faster than the user's daily time from preferences.
- **Weak topics:** group recent lapses by deck or tag and point to the 2–3 worst. Offer to rewrite them (see [improving.md](improving.md)).
- **Backlog:** a large number of overdue cards suggests pausing new cards for a while rather than rescheduling.
- **Gaps:** compare the source material or the user's goals with what's covered. Offer to create the missing cards.

## Tips

- Prefer counts and searches over pulling review logs: `reviews.list` can be large, so page it and aggregate in a script rather than reading it into context.
- Don't change anything from here. Suggestions turn into tier 2 or 3 actions in the other guides.
