# Week 3 — Insurance Decision Assistant

Week 3 is the active project track. Week 2 is paused at its provider-neutral
core; this Week 3 foundation uses typed ports so its policies can be developed
and tested before live services are connected.

## Implemented

- DDD-style request, location, comparison, citation, guidance, and task-result
  types.
- Framework-independent application workflow for required-field
  clarification, municipality disambiguation, and fixed read-only tool calls.
- Comparison response checks for requested year and selected model/deductible.
- Citation-required guidance answers, with abstention represented explicitly.
- One retry for transient capability errors; invalid responses, persistent
  failures, and valid empty results are not retried.
- Explicit partial/failure outcomes and a read-only human-review boundary.
- A LangGraph state graph with explicit validation, location, comparison,
  guidance, and review-preparation nodes. It has no persistent checkpointer.

## Not yet a submission

Live end-to-end validation of the location/comparison adapters, Week 2
retrieval integration, a user-facing browser UI, the ten-scenario evaluation
report, and separate deployment remain outstanding. No production service or
Compare Insurance deployment is changed by the current core.

From the repository root, run:

```sh
make check-week-3 PYTHON=/path/to/python
```
