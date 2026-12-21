---
opcos_id: agent-finance-team
area: plugins
kind: reference
index: "40"
links: [sample-output.vi.md, ../../GUIDE.md]
cloud: git
title: Synthetic finance demo output
status: active
---

# Synthetic finance and investment output

[Tiếng Việt](sample-output.vi.md)

These results were produced by the three commands in the guide. The fixtures describe a fictional company and assets. Each report or memo carries the draft status `needs_review`. [Reproduce the examples](../../GUIDE.md#run-the-synthetic-examples)

| Output | Selected results | Context and limits |
| --- | --- | --- |
| Budget variance memo | Actual 120.00 VND, budget 100.00 VND, variance 20.00 VND. The calculation is `available`. | Same period and unit for both figures. Evidence `finance-1`, period 2026, as of 2026-11-07. [Synthetic finance input](../../tests/fixtures/valid.json) |
| Fund research report | Return fraction `0.1`, risk `BREACH`, mandate `REVIEW_REQUIRED`, portfolio compliance `UNKNOWN`, forecast `unavailable`. | Deterministic rules on the `synthetic-fixture` snapshot for `SYNTH-01`, as of 2026-11-07 12:00 UTC. The previous close was observed and available at 10:00 UTC, and the latest close at 11:00 UTC, both on 2026-11-07. The report also flags zero volume. [Synthetic fund input](../../tests/fixtures/snapshot.json) |
| Closing-price metrics | Price change 10% from 100 to 110 VND. Maximum drawdown −25% from 120 to 90 VND. | Four closes and three observation gaps. Last close 2026-12-10 08:00 UTC, latest availability 08:05 UTC on the same date. The exchange calendar was not verified. [Synthetic price input](../../tests/fixtures/synthetic-price-metrics.json) |

The outputs describe the supplied figures and rule checks. They provide no buy or sell recommendations and place no trade orders.

