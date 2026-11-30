"use client";

import { useEffect, useRef, useState, type FormEvent, type ReactNode } from "react";

type RequestFields = {
  municipality_query?: string;
  selected_municipality_id?: string;
  birth_year?: number;
  accident_coverage?: boolean;
  guidance_question?: string;
  deductibles?: number[];
  models?: string[];
};

type Reply = {
  status: "needs_clarification" | "completed" | "partial" | "failed";
  clarification_field: string | null;
  clarification_question: string | null;
  location_candidates: { municipality_id: string; name: string; canton: string }[];
  resolved_location?: { name: string; canton: string; premium_region: string } | null;
  comparison: {
    options: { insurer: string; model: string; deductible: number; monthly_premium: string }[];
    assumptions: string[];
    total_eligible_offers?: number | null;
  } | null;
  guidance: { answer: string | null; abstention_reason: string | null; citations: { citation_id: string; title: string; url: string }[] } | null;
  unavailable_capabilities: string[];
  workflow_steps?: { step: keyof typeof stepNames; status: keyof typeof stepStatuses; retries: number }[];
  action_boundary: string;
};

const startingFields = { guidance_question: "What is the basic-insurance deductible?" };
const models = { standard: "Standard", praxis: "Family doctor", tel_dig: "Telemedicine", flex: "Flexible", pharm: "Pharmacy" };
const stepNames = {
  validate_request: "Check your details",
  resolve_location: "Find your municipality",
  run_comparison: "Compare published premiums",
  retrieve_guidance: "Look up your question",
  prepare_review: "Prepare your review",
};
const stepStatuses = {
  completed: "Complete",
  needs_clarification: "Waiting for your input",
  unavailable: "Unavailable",
  no_offers: "No matching offers",
  no_evidence: "No supported answer found",
  partial: "Partial results ready",
  failed: "No results available for review",
};
const reviewTitles = {
  needs_clarification: "Your input is needed",
  completed: "Review your comparison",
  partial: "Your comparison is incomplete",
  failed: "Your review is unavailable",
};

function WorkflowSteps({ reply }: { reply: Reply }) {
  const location = reply.resolved_location;
  const candidateCount = reply.location_candidates.length;
  const displayedOffers = reply.comparison?.options.length ?? 0;
  const matchingOffers = reply.comparison?.total_eligible_offers;
  const citedPages = new Set(reply.guidance?.citations.map(({ url }) => url)).size;
  const detail: Partial<Record<keyof typeof stepNames, ReactNode>> = {};

  if (location) {
    detail.resolve_location = `${location.name}, ${location.canton} · Premium region ${location.premium_region}`;
  } else if (candidateCount > 0) {
    detail.resolve_location = `Choose from ${candidateCount} matching municipalities to continue.`;
  }
  if (displayedOffers > 0) {
    detail.run_comparison = matchingOffers != null && matchingOffers > displayedOffers
      ? `Showing the ${displayedOffers} lowest monthly premiums out of ${matchingOffers} matching offers.`
      : `${displayedOffers} published ${displayedOffers === 1 ? "offer" : "offers"} shown, lowest premium first.`;
  }
  if (citedPages > 0) {
    detail.retrieve_guidance = (
      <a href="#review-guidance">{citedPages} official source {citedPages === 1 ? "page" : "pages"} cited</a>
    );
  }

  return (
    <div className="guided-review-trace">
      <h3 id="guided-review-steps-title">Workflow steps</h3>
      <ol aria-labelledby="guided-review-steps-title">
        {reply.workflow_steps?.map(({ step, status, retries }) => (
          <li key={step}>
            <div className="guided-review-step">
              <strong>{stepNames[step]}</strong>
              <span data-status={status}>
                {stepStatuses[status]}{retries > 0 && " · Retried once"}
              </span>
            </div>
            {detail[step] && <p>{detail[step]}</p>}
          </li>
        ))}
      </ol>
    </div>
  );
}

export function GuidedReview() {
  const [fields, setFields] = useState<RequestFields>(startingFields);
  const [reply, setReply] = useState<Reply | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const form = useRef<HTMLFormElement>(null);
  const summary = useRef<HTMLElement>(null);

  useEffect(() => {
    if (!reply) return;
    if (reply.status === "needs_clarification" && reply.clarification_field) {
      const target = form.current?.elements.namedItem(reply.clarification_field);
      if (target instanceof HTMLElement) target.focus();
    } else {
      summary.current?.focus({ preventScroll: true });
      summary.current?.scrollIntoView({ block: "start", behavior: "instant" });
    }
  }, [reply]);

  function change(patch: Partial<RequestFields>) {
    setFields((current) => ({ ...current, ...patch }));
    setReply(null);
    setError("");
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    setError("");
    setLoading(true);
    try {
      const response = await fetch("/api/agent", {
        method: "POST", cache: "no-store", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ ...fields, premium_year: 2027 }),
      });
      const payload = await response.json();
      if (!response.ok) throw new Error(typeof payload.detail === "string" ? payload.detail : "Check the comparison details and try again.");
      setReply(payload as Reply);
    } catch (failure) {
      setReply(null);
      setError(failure instanceof Error ? failure.message : "The comparison is temporarily unavailable.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="guided-review-page">
      <a href="/">Week 3 Project home</a>
      <h1>Guided comparison</h1>
      <p>Use your location and insurance details to get ranked 2027 premiums and source-backed guidance in one review.</p>
      <ol className="guided-review-plan" aria-label="What the guided comparison does">
        <li>Find your municipality</li>
        <li>Compare official premiums</li>
        <li>Look up your question</li>
      </ol>
      <form ref={form} onSubmit={submit}>
        <fieldset disabled={loading}>
          <label>Municipality or postcode
            <input name="municipality_query" maxLength={100} placeholder="e.g. 8001" value={fields.municipality_query ?? ""}
              onChange={({ target }) => change({ municipality_query: target.value.trimStart() || undefined, selected_municipality_id: undefined })} />
          </label>
          {reply?.location_candidates.length ? <label>Select the matching municipality
            <select name="municipality" value={fields.selected_municipality_id ?? ""}
              onChange={({ target }) => setFields((current) => ({ ...current, selected_municipality_id: target.value || undefined }))}>
              <option value="">Choose a municipality</option>
              {reply.location_candidates.map((item) => <option key={item.municipality_id} value={item.municipality_id}>{item.name}, {item.canton}</option>)}
            </select>
          </label> : null}
          <label>Birth year
            <input name="birth_year_or_age_category" type="number" min={1900} max={new Date().getFullYear()}
              placeholder="e.g. 1980" value={fields.birth_year ?? ""}
              onChange={({ target }) => change({ birth_year: target.value ? Number(target.value) : undefined })} />
          </label>
          <label>Accident cover
            <select name="accident_coverage" value={fields.accident_coverage?.toString() ?? ""}
              onChange={({ target }) => change({ accident_coverage: target.value ? target.value === "true" : undefined })}>
              <option value="">Select cover</option><option value="true">Include</option><option value="false">Exclude</option>
            </select>
          </label>
          <label>Deductible
            <select value={fields.deductibles?.[0]?.toString() ?? ""} onChange={({ target }) => change({ deductibles: target.value ? [Number(target.value)] : undefined })}>
              <option value="">All available deductibles</option>
              {[0, 100, 200, 300, 400, 500, 600, 1000, 1500, 2000, 2500].map((value) => <option key={value} value={value}>CHF {value}</option>)}
            </select>
          </label>
          <label>Insurance model
            <select value={fields.models?.[0] ?? ""} onChange={({ target }) => change({ models: target.value ? [target.value] : undefined })}>
              <option value="">All available models</option>
              {Object.entries(models).map(([value, title]) => <option key={value} value={value}>{title}</option>)}
            </select>
          </label>
          <label className="guided-review-question">Insurance question
            <input name="guidance_question" maxLength={500} value={fields.guidance_question ?? ""}
              onChange={({ target }) => change({ guidance_question: target.value.trimStart() || undefined })} />
          </label>
        </fieldset>
        <p className="guided-review-notice" role="status">{loading ? "Preparing your review…" : error || reply?.clarification_question}</p>
        <div className="guided-review-actions">
          <button disabled={loading} type="submit">Prepare my review</button>
          <button disabled={loading} type="button" onClick={() => {
            setFields({ ...startingFields, municipality_query: "8001", birth_year: 1980, accident_coverage: true, deductibles: [300], models: ["standard"] });
            setReply(null);
            setError("");
          }}>Use Zürich example</button>
          <button disabled={loading} type="button" onClick={() => change({ ...startingFields, municipality_query: undefined, selected_municipality_id: undefined, birth_year: undefined, accident_coverage: undefined, deductibles: undefined, models: undefined })}>Start over</button>
        </div>
      </form>
      {reply && !loading && <section className="guided-review-results" ref={summary} tabIndex={-1} aria-labelledby="review-title">
        <h2 id="review-title">{reviewTitles[reply.status]}</h2>
        {reply.status !== "needs_clarification" && <p>{reply.action_boundary}</p>}
        {reply.workflow_steps?.length ? <WorkflowSteps reply={reply} /> : null}
        {reply.unavailable_capabilities.includes("location") && <p>The municipality lookup is temporarily unavailable. Try again shortly.</p>}
        {reply.unavailable_capabilities.includes("comparison") && <p>Premiums are temporarily unavailable. Try again shortly.</p>}
        {reply.unavailable_capabilities.includes("guidance") && <p>Source guidance is temporarily unavailable.</p>}
        {reply.comparison && <>
          <h3>Published 2027 premiums</h3>
          <ul>{reply.comparison.assumptions.map((item) => <li key={item}>{item}</li>)}</ul>
          {reply.comparison.options.length ? <div className="guided-review-table">
            <table aria-label="Ranked monthly premiums"><thead><tr><th>Insurer</th><th>Model</th><th>Deductible</th><th>Monthly premium</th></tr></thead>
              <tbody>{reply.comparison.options.map((item, index) => <tr key={`${item.insurer}-${item.model}-${item.deductible}-${index}`}>
                <td>{item.insurer}</td><td>{models[item.model as keyof typeof models] ?? item.model}</td><td>CHF {item.deductible}</td><td>CHF {item.monthly_premium}</td>
              </tr>)}</tbody>
            </table>
          </div> : <p>No published premiums match these selections.</p>}
          <p><a href="https://opendata.swiss/de/dataset/health-insurance-premiums">BAG premium catalogue</a></p>
        </>}
        {reply.guidance && <>
          <h3 id="review-guidance">Evidence and guidance</h3>
          <p>{reply.guidance.answer || reply.guidance.abstention_reason}</p>
          {reply.guidance.citations.length > 0 && <ul>{reply.guidance.citations.map((item) => <li key={item.citation_id}><a href={item.url}>{item.title}</a></li>)}</ul>}
        </>}
      </section>}
    </main>
  );
}
