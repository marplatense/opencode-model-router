---
description: Month-to-date AI spend per provider vs budget and pace
agent: general
model: anthropic/claude-haiku-5-5
subagent: true
---

!`python3 ~/.local/share/opencode-v2/tools/spend.py`

The output above is the month-to-date spend estimate from the local OpenCode logs.

1. Also call the ShipHero gateway spend tool (`gateway_spend` in the `shiphero` tools). Use its figure as the
   authoritative Google number, and say so when it differs from the estimate above.
2. Present one short table: provider, month-to-date $, % of budget, average $/day, projected month-end $, status.
3. For any provider marked `ahead`, name the fallback preset for the strategy in use:
   `/preset <strategy>-no-openai`, `/preset <strategy>-no-anthropic` or `/preset <strategy>-no-google`.

Do nothing else. Change nothing: no edits, no preset switches, no other tool calls.
