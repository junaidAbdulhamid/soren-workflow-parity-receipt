# Workflow Parity Receipt

A standalone, offline portfolio prototype inspired by Soren's work putting custom workflows around existing business tools. This is not affiliated with Soren or a Soren integration. It does not assert a gap in Soren's current product.

Imagine replacing a library's room-booking form while keeping the existing calendar. The old and replacement systems already produced fixture outputs. This tool matches these outputs by fixture ID, converts legacy minutes to seconds, and reports changes to duration and reminder settings. It reads local JSON only. It does not run bookings, send reminders, access any production system, or establish overall workflow equivalence.

## Run

Requires Python 3.9+ and no dependencies.

```sh
python check.py demo.json
python -m unittest -v
```

The demo intentionally exits with status **1** and prints a **hold** receipt: one match, two drifts, one review.

| Fixture | Result | Why |
| --- | --- | --- |
| book-explicit | Match | 30 minutes and 1,800 seconds represent the same duration; both send a reminder. |
| book-default | Drift | Duration matches, but the observed reminder changed from off to on. |
| book-unit | Drift | The old output means 2,700 seconds; the replacement reports 45 seconds. |
| book-weekend | Review | There is no replacement output for this fixture. |

The fixture records outcomes only. In the synthetic example the changed reminder was scripted as a new default; the receipt can show the change, not prove its cause.

## Input contract and exit codes

The root contains separate `legacy` and `replacement` lists. Each record needs a unique, unpadded, nonblank string `fixture_id` within its side. Legacy records use integer `duration_minutes`; replacement records use integer `duration_seconds`. Duration must be positive and at most one day. Both records need an explicit JSON boolean `send_reminder`. Extra record fields are out of scope and ignored. No missing value is assumed. IDs are exact and case-sensitive.

- **0**: non-empty comparison, all matched and equal on the two in-scope fields.
- **1**: hold, including any unmatched, invalid, or drifting fixture, or zero fixtures.
- **2**: unreadable or invalid fixture structure, including duplicate IDs or JSON keys.

A receipt is scoped to supplied fixture coverage. Use it alongside acceptance tests; equal outputs do not validate timing, delivery, permissions, or unseen cases.
