# Week 3 Insurance Decision Assistant

[Public comparison](https://insurance-week-3.vercel.app/assistant) · [Run ReAct locally](../../README.md#run-the-react-agent-locally) · [GitHub repository](https://github.com/dommalapatikk/insurance-week-3-project)

## One line description

My agent helps Swiss residents compare 2027 basic insurance against a monthly budget in a web app, using three read-only tools to replace manual price and guidance searches, asking the resident to resolve missing details and review the offers, with a target of a usable comparison in under two minutes and at least eight of ten end-to-end checks passing.

## Use case

I brought my own use case and extended my Week 2 project. At renewal, a lower monthly premium can change which doctor or practice a resident can visit first. The app shows the published premium and one care rule to check before switching.

### The Zürich budget example

The resident sets a **CHF 600 monthly budget**, a CHF 300 deductible, and accident cover. Their preferred model, free choice of doctor, starts at **CHF 633.00**. With permission to try other models, the agent finds an **Atupri HMO offer at CHF 535.10**, a difference of **CHF 97.90 per month**.

With permission off, the result stays at CHF 633.00 and shows the budget miss. With a CHF 633.00 budget, the preferred model already fits, so the agent can finish without widening the search.

## Architecture

![LangGraph validates the form and confirms the municipality. The local ReAct agent chooses tools, observes their results, and returns a brief for the resident. The public workflow applies the same pricing and permission rules.](assets/week-3-flow.png)

### The three tools

1. **Find the premium region.** Look up the postcode or municipality in the swisstopo and BAG tables. For the example, postcode 8001 resolves to Zürich, premium region 1.
2. **Find and rank published premiums.** Filter the official BAG 2027 catalogue using the resident’s choices and sort by monthly premium. The server calculates the CHF 97.90 difference.
3. **Look up a care rule.** Ask uses the question you type. Guided comparison chooses a question for you and uses the same Week 2 evidence search. For the cheaper HMO offer, it asks how a PRAXIS model works.

The result explains that a designated practice or medical centre is the first point of contact. The resident still needs to check with Atupri whether their practice is accepted and how referrals work for this plan. [BAG care rules](https://www.bag.admin.ch/de/krankenversicherung-versicherungsmodelle-mit-eingeschraenkter-wahl-der-leistungserbringer) · [Premium data](../../data/SOURCES.md) · [Week 2 evidence sources](https://github.com/dommalapatikk/insurance-week-2-project/blob/main/assignment/week-2/HANDOUT.md#how-ask-uses-rag)

### Why I chose single-agent ReAct

I chose ReAct so one model could choose its next tool based on the previous result. LangGraph checks the required inputs and runs the location lookup first. In Zürich, the model sees that the preferred model missed the budget and that the resident allowed a wider search. It requests that search. Server code checks permission and keeps the deductible and accident cover. The model then requests the care-rule lookup and finishes the review. [ReAct code](../../backend/src/insurance_agent/orchestration/react.py)

### State and human review

LangGraph holds the request and tool results for one run. The form keeps the inputs while the resident clarifies and resubmits. The resident chooses the municipality when it is ambiguous and reviews the final offer. The tools are read-only.

A temporary tool failure gets one retry. If a wider search remains unavailable, the app keeps the verified starting price and marks the comparison incomplete. If model selection fails, the standard workflow finishes from the verified results already gathered. [Technical walkthrough](SOLUTION.md)

## Evaluation and demo

**10 of 10 golden cases passed** locally with Qwen ReAct and **10 of 10** on the public workflow. The cases check tool choices, prices, permission, and whether guidance covers the expected topic and has a citation. **21 release checks passed**, including failure and recovery. The two-minute target still needs a timed resident test. [Cases and results](evals/README.md) · [Release checks](../../backend/tests/test_release_assistant.py)

I asked Copilot to sketch the flow and Codex to reuse the Week 2 tools, test failures, and show the agent’s choices under **How this comparison was made**.

Choose **Use Zürich example** and **Compare plans**. Try with permission on and off. The ReAct demo runs locally and shows the actions the model selected. Vercel account verification is pending, so the public demo shows standard workflow outcomes. [Local setup](../../README.md#run-the-react-agent-locally) · [Public demo](https://insurance-week-3.vercel.app/assistant)

[Week 3 course brief](https://docs.google.com/document/d/1ixizY2Bd-FUkT6nhYPNRVbtP-LFGqUWHP9tB9HgcH6Q/edit) · [Submission form](https://forms.gle/waBYFkkf5xxmcouV9)
