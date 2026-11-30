"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";

import { adultDeductibles, ageGroupForBirthYear, childDeductibles, modelChoices } from "../config";
import { formatDeductible } from "../formatters";
import { GuidedReviewResults, type GuidedComparisonReply } from "./guided-review-results";

type RequestFields = {
  municipality_query?: string;
  selected_municipality_id?: string;
  birth_year?: number;
  accident_coverage?: boolean;
  deductibles?: number[];
  models?: string[];
};

const premiumYear = 2027;
const zurichExample: RequestFields = {
  municipality_query: "8001", birth_year: 1980, accident_coverage: true, deductibles: [300], models: ["standard"],
};
const modelGuidance: Record<string, { title: string; question: string }> = {
  praxis: { title: "Check your doctor or practice", question: "What is a family doctor model?" },
  tel_dig: { title: "Check how to access care", question: "How does a telemedicine model work?" },
  pharm: { title: "Check the plan’s first point of contact", question: "How does a PHARM pharmacy-first insurance model work?" },
  flex: { title: "Check which services you can contact first", question: "How do FLEX flexible first-contact insurance models work?" },
};

function guidanceFor(fields: RequestFields) {
  if (fields.accident_coverage === false) {
    return { title: "Confirm your accident cover through work", question: "Can I exclude accident cover from basic insurance?" };
  }
  return modelGuidance[fields.models?.[0] ?? ""] ?? {
    title: "Consider the deductible as well as the monthly price",
    question: "What is the basic-insurance deductible?",
  };
}

function deductiblesFor(birthYear?: number) {
  return ageGroupForBirthYear(String(birthYear ?? ""), premiumYear) === "child" ? childDeductibles : adultDeductibles;
}

export function GuidedReview() {
  const [fields, setFields] = useState<RequestFields>({});
  const [reply, setReply] = useState<GuidedComparisonReply | null>(null);
  const [locations, setLocations] = useState<GuidedComparisonReply["location_candidates"]>([]);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const form = useRef<HTMLFormElement>(null);
  const summary = useRef<HTMLElement>(null);
  const guidance = guidanceFor(fields);
  const selectedModel = modelChoices.find(({ value }) => value === fields.models?.[0]);
  const selectedDeductible = fields.deductibles?.[0];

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
    if ("municipality_query" in patch) setLocations([]);
    setFields((current) => ({ ...current, ...patch }));
    setReply(null);
    setError("");
  }

  function replaceDetails(details: RequestFields) {
    setFields(details);
    setLocations([]);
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
        body: JSON.stringify({ ...fields, premium_year: premiumYear, guidance_question: guidance.question }),
      });
      const payload = await response.json();
      if (!response.ok) {
        throw new Error(typeof payload.detail === "string" ? payload.detail : "Check your details and try again.");
      }
      const nextReply = payload as GuidedComparisonReply;
      if (nextReply.location_candidates.length) setLocations(nextReply.location_candidates);
      setReply(nextReply);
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
      <h1>Compare your 2027 health insurance premiums</h1>
      <p>See published monthly prices for the cover you want and what to check before you choose a plan.</p>
      <form id="comparison-details" ref={form} tabIndex={-1} onSubmit={submit}>
        <fieldset disabled={loading}>
          <legend>Your details</legend>
          <label>Postcode or municipality
            <input
              name="municipality_query" maxLength={100} placeholder="e.g. 8001"
              value={fields.municipality_query ?? ""}
              onChange={({ target }) => change({ municipality_query: target.value.trimStart() || undefined, selected_municipality_id: undefined })}
            />
          </label>
          <label>Birth year
            <input
              name="birth_year_or_age_category" type="number" inputMode="numeric" min={1900} max={new Date().getFullYear()}
              placeholder="e.g. 1980" value={fields.birth_year ?? ""}
              onChange={({ target }) => {
                const birthYear = target.value ? Number(target.value) : undefined;
                change({
                  birth_year: birthYear,
                  deductibles: selectedDeductible !== undefined && deductiblesFor(birthYear).includes(selectedDeductible)
                    ? fields.deductibles : undefined,
                });
              }}
            />
          </label>
          {locations.length > 0 && <label>Choose your municipality
            <select name="municipality" value={fields.selected_municipality_id ?? ""}
              onChange={({ target }) => change({ selected_municipality_id: target.value || undefined })}>
              <option value="">Select a municipality</option>
              {locations.map((item) => (
                <option key={item.municipality_id} value={item.municipality_id}>{item.name}, {item.canton}</option>
              ))}
            </select>
          </label>}
          <label>Accident cover
            <select name="accident_coverage" value={fields.accident_coverage?.toString() ?? ""}
              aria-describedby="accident-cover-hint"
              onChange={({ target }) => change({ accident_coverage: target.value ? target.value === "true" : undefined })}>
              <option value="">Select accident cover</option>
              <option value="true">Include in my health insurance</option>
              <option value="false">Exclude from my health insurance</option>
            </select>
            <small id="accident-cover-hint">For a like-for-like comparison, use the setting on your current policy.</small>
          </label>
        </fieldset>
        <fieldset className="guided-review-filters" disabled={loading}>
          <legend>Plan preferences <small>Optional</small></legend>
          <label>Deductible
            <select value={selectedDeductible ?? ""} disabled={!fields.birth_year}
              onChange={({ target }) => change({ deductibles: target.value ? [Number(target.value)] : undefined })}>
              <option value="">Any available deductible</option>
              {deductiblesFor(fields.birth_year).map((value) => (
                <option key={value} value={value}>{formatDeductible(value)}</option>
              ))}
            </select>
            {!fields.birth_year && <small>Enter your birth year to see the choices.</small>}
          </label>
          <label>Insurance model
            <select value={fields.models?.[0] ?? ""}
              onChange={({ target }) => change({ models: target.value ? [target.value] : undefined })}>
              <option value="">Any insurance model</option>
              {modelChoices.map(({ value, label }) => <option key={value} value={value}>{label}</option>)}
            </select>
            {selectedModel?.description && <small>{selectedModel.description}</small>}
          </label>
        </fieldset>
        <p className="guided-review-notice" role="status">
          {loading ? "Finding published premiums…" : error || reply?.clarification_question}
        </p>
        <div className="guided-review-actions">
          <button disabled={loading} type="submit">Compare plans</button>
          <button disabled={loading} type="button" onClick={() => replaceDetails(zurichExample)}>Use Zürich example</button>
          {Object.values(fields).some((value) => value !== undefined) && (
            <button disabled={loading} type="button" onClick={() => replaceDetails({})}>Clear details</button>
          )}
        </div>
      </form>
      {reply && !loading && reply.status !== "needs_clarification" && (
        <GuidedReviewResults
          reply={reply}
          guidanceTitle={guidance.title}
          accidentCoverage={fields.accident_coverage}
          summary={summary}
        />
      )}
    </main>
  );
}
