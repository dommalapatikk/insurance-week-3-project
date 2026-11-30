# Week 3 Project

[Open the evaluator site](https://insurance-week-3.vercel.app/) · [Read the Week 3 Assignment Handout](assignment/week-3/HANDOUT.md)

This release reuses Week 2’s comparison and cited Q&A. **Start a guided comparison** opens a read-only LangGraph workflow. It checks missing inputs, resolves ambiguous municipalities, compares exact published premiums, and prepares a cited brief for the user to review.

## Test it

Open **Start a guided comparison**, choose **Use Zürich example**, and select **Compare plans**. Free choice of doctor starts at CHF 633.00, so the app uses the example’s permission to search other models and finds a CHF 535.10 HMO plan under the CHF 600 budget. Clear **Check other insurance models if needed** to see the result for the preferred model alone. Expand **How this comparison was made** to inspect the tools that ran.

The public evaluator uses the original Week 2 source-grounded retrieval and answer flow in its provider-free mode. Public questions require no access code or paid model call. The existing optional OpenAI and Pinecone provider path is separate.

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

