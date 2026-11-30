# Week 3 — Insurance Decision Assistant

The deployed web app prepares a human-review brief from published BAG
premiums and Week 2’s official-source guidance. [Live app](https://insurance-week-3.vercel.app/assistant) · [Assignment handout](HANDOUT.md)

## How it works

LangGraph checks the intake fields, resolves the municipality, looks up
published premiums, retrieves cited guidance, and prepares the result for
review. If the first comparison misses the monthly budget and the resident
allows other insurance models, the pricing step runs again with a wider
model filter. The three read-only tools cover the task and fit the course brief’s
suggested range of three to six tools. The current run holds the validated
inputs and results. The form retains its inputs for clarification until
the resident starts over or leaves the page.

With a model configured, the Python backend runs a ReAct loop. The model
requests a tool, observes its result and selects the next action. The server
retains the exact prices and profile and enforces whether the model may widen
the search. The public evaluator uses the standard workflow. [Run the ReAct agent locally](../../README.md#run-the-react-agent-locally)

Locations and ranking use the packaged municipality data and the [official
2027 premium snapshot](../../data/SOURCES.md). Guidance reuses [Week 2’s
11 chunks](https://github.com/dommalapatikk/insurance-week-2-project/blob/main/assignment/week-2/HANDOUT.md#how-ask-uses-rag).

## Design choices from the Week 3 sessions

- **Session 1.** The comparison has a known order, so LangGraph enforces it
  with explicit steps. A resident intervenes to resolve missing or ambiguous
  information and reviews the final brief. Working state is limited to the
  current task. The optional persistent-memory example solves a different
  problem, where a later task needs information from a previous one.
- **Session 2.** The course explicitly allows extending Week 2. The three
  tools are direct calls to the existing capabilities in the same service.
  MCP applies when clients need a standard way to discover and use external
  tools. A2A and Deep Agents apply to coordination among separate agents.
  Here, one bounded workflow and one retry per temporary failure keep the
  call sequence easy to see and test.

## Evaluation and recovery

The ten release scenarios exercise pricing parity, clarification, source links,
abstention, empty results, transient and persistent failures, the published-year
boundary, and human review. Two regression cases also cover an unmatched
municipality and simultaneous pricing and guidance failure. Five additional
checks cover the budget loop, and three cover model tool selection and recovery.
In the browser, **How this comparison was made** shows the tool outcomes and,
for ReAct runs, the actions the model selected.

I asked Codex to reuse the existing comparison and RAG, make tool outcomes
visible, and test what happens when a tool fails. Testing led to a clearer
distinction between an unmatched municipality and an unavailable location tool,
and between a partial brief and a run with no verified results. [Release tests](../../backend/tests/test_release_assistant.py)

With the backend development dependencies installed, run the acceptance and
recovery scenarios from the backend directory.

```sh
python -m pytest -q tests/test_release_assistant.py
```

## Demo walkthrough

1. Open the guided app and use the Zürich example. The preferred price misses
   CHF 600, and searching other models finds a CHF 535.10 HMO offer with the
   same deductible and accident cover.
2. Clear permission to check other models and compare again. Expand
   **How this comparison was made** to see the shorter tool sequence. Enter
   postcode **80** to demonstrate clarification before pricing.
3. Show the locally simulated pricing failure with
   `python -m pytest -q tests/test_release_assistant.py -k persistent_failure`.
   The test checks that the resident still gets cited guidance and a clear
   indication that pricing is unavailable.
