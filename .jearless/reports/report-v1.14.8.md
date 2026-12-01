# Report v1.14.8

## Velocity (release — points merged since v1.13.3)
- tooling: 10 pt

## Cycle time (client clocks — commit dates are self-reported)
- median 0.1h, p85 0.2h over 7 task(s)

## Fix share (fix/-prefix merges / all merges in the range)
- 5 fix / 14 merges (36%)

## Return rate (same-ID re-merges — a retake is rework; the cause is retro business)
- 2 return(s) across 9 merged task(s) (22%)
  - tooling/77  the join does not credit bookkeeping rides as delivery  [81a9352]
  - tooling/75  the ride race loser gets honest directions — push-rejected vs push-failed  [88ade6d]

## Backlog growth (tasks born after the plan's birth, 2026-12-01T09:01:08)
- none — nothing born after the plan
- unplanned work that actually merged is the retro's actual-only (`jear retro`) — not duplicated here

## Attribution (derived: most commits per task branch)
- tooling/76 — Andrei Zakhrebetkov
- tooling/78 — Andrei Zakhrebetkov
- tooling/79 — Andrei Zakhrebetkov
- tooling/80 — Andrei Zakhrebetkov
- tooling/81 — Andrei Zakhrebetkov
- tooling/82 — Andrei Zakhrebetkov
- tooling/83 — Andrei Zakhrebetkov

## Points-in-time (lead time by size — wall clock, client commit dates)
- 1 pt: median 0.1h, p85 0.2h (n=4)
- 2 pt: median 0.1h, p85 0.8h (n=3)

## Review latency (server clocks — the forge PR created/merged)
- median 0.1h, p85 0.2h over 7 PR(s)

## Authorship (lines by author — volume, not value)

```mermaid
xychart-beta
    title "lines by author (v1.13.3)"
    x-axis ["Andrei Zakhrebetkov"]
    y-axis "lines" 0 --> 1886
    bar [1886]
    line [199]
```

- Andrei Zakhrebetkov: +1886 / -199

