# Week 3 Project

[Open the public Week 3 comparison](https://insurance-week-3.vercel.app/assistant) · [Read the Week 3 Assignment Handout](assignment/week-3/HANDOUT.md)

The Week 3 Insurance Decision Assistant uses LangGraph and a single ReAct agent to compare published basic insurance premiums against a resident’s budget. It reuses the Week 2 guidance corpus and prepares a cited brief for the resident to review. The public comparison runs the standard workflow. The local demo uses Qwen to select tools. [Project documentation](assignment/week-3/README.md)

## Test it

Open **Start a guided comparison**, choose **Use Zürich example**, and select **Compare plans**. Free choice of doctor starts at CHF 633.00, so the app uses the example’s permission to search other models and finds a CHF 535.10 HMO plan under the CHF 600 budget. Clear **Check other insurance models if needed** to see the result for the preferred model alone. Expand **How this comparison was made** to inspect the tools that ran.

The public Week 3 comparison shows workflow outcomes. The local demo also shows the actions the ReAct model selected. The separate Ask feature uses Week 2’s source-grounded retrieval in provider-free mode.

## Run the ReAct agent locally

The model-led path uses the same comparison screen and vetted tools. LangGraph validates the inputs and resolves the municipality. Then the model requests a tool, receives its result and selects the next action. The server enforces the budget and permissions, and its results provide the prices and citations. Open **How this comparison was made** to see the actions the model selected, in order.

Start a local tool-capable model in a separate terminal. The verified setup uses [Qwen 2.5 1.5B Instruct](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF) with [llama.cpp](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md).

```sh
llama-server -m /path/to/qwen2.5-1.5b-instruct-q4_k_m.gguf --alias week3-qwen --jinja --host 127.0.0.1 --port 8179
```

Start the backend from `backend` with the model endpoint, then start the frontend as shown below.

```sh
ASSIGNMENT_PUBLIC_DEMO=1 WEEK3_REACT_MODEL=week3-qwen WEEK3_REACT_BASE_URL=http://127.0.0.1:8179/v1 PYTHONPATH=src python -m uvicorn index:app --host 127.0.0.1 --port 8103
```

The model receives tool outcomes such as whether the budget was met and which actions are allowed. The resident’s exact budget, postcode, birth year and prices stay in the comparison service. A model error returns the verified results using the standard workflow and labels the fallback. A remote OpenAI-compatible endpoint uses `WEEK3_REACT_BASE_URL`, `WEEK3_REACT_MODEL` and a server-side `WEEK3_REACT_API_KEY`. Vercel returned `customer_verification_required` for hosted model access. The public evaluator runs the standard workflow. [Deployment details](assignment/week-3/SOLUTION.md#evaluation-and-deployment)

[Golden evaluation cases, runner and results](assignment/week-3/evals/README.md) cover both the local ReAct path and the public workflow.

## Source and results

Prices use a read-only snapshot of the [BAG 2027 premium catalogue](https://opendata.swiss/de/dataset/health-insurance-premiums), with provenance and pinned input checksums in [data/SOURCES.md](data/SOURCES.md). The same ranking code serves both releases. Results are gross monthly premiums, without subsidies or estimated medical costs.

The [release checks](backend/tests/test_release_assistant.py) cover pricing parity, clarification, cited guidance, retries and the budget loop. The transient and persistent failure tests inject faults locally.

## Local development

With Python 3.12+ and Node.js installed, start the backend and frontend from separate terminals.

```sh
cd backend
python -m pip install -e '.[dev]'
ASSIGNMENT_PUBLIC_DEMO=1 PYTHONPATH=src python -m uvicorn index:app --host 127.0.0.1 --port 8103
```

```sh
cd frontend
npm ci
COMPARE_API_URL=http://127.0.0.1:8103 WEEK2_RAG_URL=http://127.0.0.1:8103 WEEK2_RAG_DEMO_GATE=0 npm run dev
```

Run `python -m pytest` in `backend` and `npm test` in `frontend`. To regenerate the catalogue into a new file, install the backend `data` extra and run `PYTHONPATH=src python scripts/build_assignment_catalogue.py <official-source-directory> <new-snapshot-path>`.

## Evaluator deployment

Set `ASSIGNMENT_PUBLIC_DEMO=1` on the assignment API. Set
`COMPARE_API_URL` and `WEEK2_RAG_URL` on the web app to
`https://insurance-course-api.vercel.app`, and set `WEEK2_RAG_DEMO_GATE=0`
for public Ask access. These are public evaluator settings.

