import type { Ref } from "react";
import { modelLabels } from "../config";
import { formatCurrency, formatDeductible } from "../formatters";
import { planDisplayName } from "../plan-presentation";

type Location = { municipality_id: string; name: string; canton: string };
type Offer = {
  insurer: string;
  product_name?: string | null;
  model: string;
  deductible: number;
  monthly_premium: string;
};

export type GuidedComparisonReply = {
  status: "needs_clarification" | "completed" | "partial" | "failed";
  clarification_field: string | null;
  clarification_question: string | null;
  location_candidates: Location[];
  resolved_location?: (Location & { premium_region: string }) | null;
  comparison: { options: Offer[]; total_eligible_offers?: number | null } | null;
  guidance: { answer: string | null; citations: { citation_id: string; title: string; url: string }[] } | null;
  unavailable_capabilities: string[];
  workflow_steps?: { step: keyof typeof stepNames; status: keyof typeof stepStatuses; retries: number }[];
};

const stepNames = {
  validate_request: "Input validation",
  resolve_location: "Municipality lookup",
  run_comparison: "Premium comparison",
  retrieve_guidance: "Official guidance",
  prepare_review: "Review",
};
const stepStatuses = {
  completed: "Complete",
  needs_clarification: "Waiting for your input",
  unavailable: "Unavailable",
  no_offers: "No matching offers",
  no_evidence: "No source-backed answer",
  partial: "Partial results",
  failed: "Unavailable",
};

function PlanDetails({ offer }: { offer: Offer }) {
  const plan = planDisplayName({
    insuranceModel: offer.model,
    legalInsurerName: offer.insurer,
    productName: offer.product_name ?? "",
    shortInsurerName: "",
  });

  return (
    <div className="guided-plan-details">
      <strong>{offer.insurer}</strong>
      {plan && <span>{plan}</span>}
      <span>{modelLabels[offer.model] ?? offer.model} · {formatDeductible(offer.deductible)} deductible</span>
    </div>
  );
}

function WorkflowDetails({ reply }: { reply: GuidedComparisonReply }) {
  return (
    <details className="guided-review-trace">
      <summary>How this comparison was made</summary>
      {reply.resolved_location && <p>Premium region {reply.resolved_location.premium_region} in {reply.resolved_location.canton}</p>}
      <ol>
        {reply.workflow_steps?.map(({ step, status, retries }) => (
          <li key={step}>
            {stepNames[step]} · {stepStatuses[status]}{retries > 0 && " · Retried once"}
          </li>
        ))}
      </ol>
    </details>
  );
}

export function GuidedReviewResults({
  reply, guidanceTitle, accidentCoverage, summary,
}: {
  reply: GuidedComparisonReply;
  guidanceTitle: string;
  accidentCoverage?: boolean;
  summary: Ref<HTMLElement>;
}) {
  const [lowest, ...otherOffers] = reply.comparison?.options ?? [];
  const total = reply.comparison?.total_eligible_offers;
  const shown = reply.comparison?.options.length ?? 0;
  const location = reply.resolved_location;
  const guidanceLinks = [...new Map(
    reply.guidance?.citations.map((citation) => [citation.url, citation]),
  ).values()];

  return (
    <section className="guided-review-results" ref={summary} tabIndex={-1} aria-labelledby="review-title">
      <h2 id="review-title">
        {location ? `2027 premiums for ${location.name}` : "Your 2027 comparison"}
      </h2>
      {lowest && (
        <p className="guided-review-basis">
          {total != null && total > shown
            ? `Showing the ${shown} lowest monthly premiums from ${total} matching plans.`
            : `${shown} matching ${shown === 1 ? "plan" : "plans"} shown.`}
          {" "}Accident cover {accidentCoverage ? "included" : "excluded"}.
        </p>
      )}
      {reply.unavailable_capabilities.includes("location") && (
        <p>The municipality lookup is temporarily unavailable. Try again shortly.</p>
      )}
      {reply.unavailable_capabilities.includes("comparison") && (
        <p>Premiums are temporarily unavailable. Try again shortly.</p>
      )}
      {reply.comparison && !lowest && (
        <p>No published plans match these choices. Try another deductible or insurance model.</p>
      )}
      <div className="guided-review-decision">
        {lowest && <div className="guided-review-lowest">
          <h3>Lowest monthly premium</h3>
          <p className="guided-review-price">{formatCurrency(Number(lowest.monthly_premium))}</p>
          <PlanDetails offer={lowest} />
        </div>}
        {reply.guidance?.answer && <aside className="guided-review-guidance" aria-labelledby="guidance-title">
          <h3 id="guidance-title">What to check before choosing</h3>
          <strong>{guidanceTitle}</strong>
          <p>{reply.guidance.answer}</p>
          {guidanceLinks.length === 1
            ? <a href={guidanceLinks[0].url}>Read the official guidance</a>
            : <ul>
              {guidanceLinks.map(({ citation_id, title, url }) => <li key={citation_id}><a href={url}>{title}</a></li>)}
            </ul>}
        </aside>}
      </div>
      {otherOffers.length > 0 && <>
        <h3 id="other-matching-plans">Other matching plans</h3>
        <ul className="guided-review-offers" aria-labelledby="other-matching-plans">
          {otherOffers.map((offer, index) => (
            <li key={`${offer.insurer}-${offer.model}-${offer.deductible}-${index}`}>
              <PlanDetails offer={offer} />
              <p><strong>{formatCurrency(Number(offer.monthly_premium))}</strong><span> per month</span></p>
            </li>
          ))}
        </ul>
      </>}
      {lowest && <p className="guided-review-basis">
        Published premiums before subsidies. Confirm the plan’s terms and availability with the insurer.
        {" "}<a href="https://opendata.swiss/de/dataset/health-insurance-premiums">Official BAG catalogue</a>
      </p>}
      {(reply.unavailable_capabilities.includes("guidance") || (reply.guidance && !reply.guidance.answer)) && (
        <p>Guidance for this choice is unavailable. <a href="https://www.priminfo.admin.ch/">Open Priminfo</a></p>
      )}
      <a className="guided-review-link" href="#comparison-details">Change your comparison details</a>
      {reply.workflow_steps?.length ? <WorkflowDetails reply={reply} /> : null}
    </section>
  );
}
