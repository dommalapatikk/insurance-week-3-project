# Week 3 golden evaluation

[The golden set](golden.json) contains ten synthetic requests and their expected results. Expected prices are pinned to the BAG 2027 snapshot. The runner checks the price, model, budget result, selected filters and citations. In ReAct mode it also checks that each search ran at most once, the wider search came after the initial lookup, and the model asked to finish only after it requested guidance. Clarification cases must stop before pricing or a model call.

## Run the checks

Start the [local ReAct agent](../../../README.md#run-the-react-agent-locally), then run this from the repository root.

```sh
python3 assignment/week-3/evals/run.py --label 'Local ReAct' --report /tmp/week3-react-results.json
```

Use `--endpoint` to test a hosted agent. The standard workflow can be checked with `--mode workflow`. A fallback result fails the ReAct check even if its prices are correct.

## Results

- **Local Qwen ReAct** passed 10 of 10 cases, including the two requests that stop for clarification. [Case-by-case results](local-results.json)
- **Failure recovery** remains covered by the [backend release tests](../../../backend/tests/test_release_assistant.py), which inject timeouts and disallowed tool requests. The golden set tests the user-facing results with a live model.
