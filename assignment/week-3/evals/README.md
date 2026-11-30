# Week 3 golden evaluation

[The golden set](golden.json) contains ten synthetic requests and their expected results. Expected prices are pinned to the BAG 2027 snapshot. The runner checks price, model, budget, selected filters, and whether guidance covers the expected topic and cites an official source. Those guidance checks cover general information such as model-category rules. Insurer practice lists and specific policy terms require insurer evidence. In ReAct mode it also checks that each search ran at most once, the wider search came after the initial lookup, and the model asked to finish only after it requested guidance. Clarification cases must stop before pricing or a model call.

## Run the checks

Start the [local ReAct agent](../../../README.md#run-the-react-agent-locally), then run this from the repository root.

```sh
python3 assignment/week-3/evals/run.py --label 'Local ReAct' --report /tmp/week3-react-results.json
```

Use `--endpoint` to test a hosted agent. The standard workflow can be checked with `--mode workflow`. A fallback result fails the ReAct check even if its prices are correct.

## Results

- **Local Qwen ReAct** passed 10 of 10 cases, including the two requests that stop for clarification. [Case-by-case results](local-results.json)
- **Public standard workflow** passed 10 of 10 cases. [Case-by-case results](public-workflow-results.json)
- **Failure recovery** remains covered by the [backend release tests](../../../backend/tests/test_release_assistant.py), which inject timeouts and disallowed tool requests. The local golden run tests eight model-led results and two clarification stops. The public run checks the standard workflow. Reported seconds measure the API call, and a timed resident test remains open.

## Hosted ReAct status

The deployed course example attempted two free Vercel AI Gateway models. Both returned HTTP 403. The second response identified the reason as `customer_verification_required`. The app returned the verified prices through the standard workflow, with an empty model tool trace. The public site serves the standard comparison while hosted model access is pending.
