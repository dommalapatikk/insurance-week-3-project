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

type Budget = {
  monthly_limit_chf: string;
  within_budget: boolean | null;
  searched_other_models: boolean;
  preferred_lowest_monthly_chf: string | null;
  monthly_difference_chf?: string | null;
};

export type GuidedComparisonReply = {
  status: "needs_clarification" | "completed" | "partial" | "failed";
  clarification_field: string | null;
  clarification_question: string | null;
  location_candidates: Location[];
  resolved_location?: (Location & { premium_region: string }) | null;
  comparison: { options: Offer[]; total_eligible_offers?: number | null } | null;
  budget?: Budget | null;
  guidance: { answer: string | null; citations: { citation_id: string; title: string; url: string }[] } | null;
  unavailable_capabilities: string[];
  workflow_steps?: { step: keyof typeof stepNames; status: keyof typeof stepStatuses; retries: number }[];
  execution_mode?: "react" | "workflow_fallback" | "workflow";
  react_tools?: (keyof typeof reactToolLabels)[];
};

const stepNames = {
  validate_request: "Input validation",
  resolve_location: "Municipality lookup",
  run_comparison: "Premium comparison",
  compare_other_models: "Search across insurance models",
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
const reactToolLabels = {
  search_preferred_prices: "Check prices for your selected model",
  search_other_models: "Check prices across insurance models",
  retrieve_official_guidance: "Look up official guidance",
  finish_review: "Prepare your comparison",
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
      {reply.execution_mode === "workflow_fallback" && (
        <p>The standard comparison finished this run after a model error.</p>
      )}
      {Boolean(reply.react_tools?.length) && <>
        <p><strong>Actions the AI selected</strong></p>
        <ol aria-label="Actions the AI selected">
          {reply.react_tools?.map((tool, index) => <li key={index}>{reactToolLabels[tool]}</li>)}
        </ol>
      </>}
    </details>
  );
}

function BudgetSummary({ budget, preferredModel }: { budget: Budget; preferredModel?: string }) {
  const limit = formatCurrency(Number(budget.monthly_limit_chf));
  const preferred = preferredModel ?? "Your preferred model";
  return (
    <div className="guided-review-budget">
      <h3>
        {budget.within_budget === null
          ? `The ${limit} monthly budget check is incomplete`
          : budget.within_budget
            ? `Plans within your ${limit} monthly budget`
            : `No plans found within your ${limit} monthly budget`}
      </h3>
      {budget.searched_other_models && (
        <p>
          {budget.preferred_lowest_monthly_chf === null
            ? `${preferred} had no published offers for these choices.`
            : `${preferred} started at ${formatCurrency(Number(budget.preferred_lowest_monthly_chf))} per month.`}
          {" "}{budget.within_budget === null
            ? "We tried to check other insurance models, keeping your other choices."
            : "We also checked other insurance models, keeping your other choices."}
        </p>
      )}
    </div>
  );
}

export function GuidedReviewResults({
  reply, guidanceTitle, preferredModel, accidentCoverage, summary,
}: {
  reply: GuidedComparisonReply;
  guidanceTitle: string;
  preferredModel?: string;
  accidentCoverage?: boolean;
  summary: Ref<HTMLElement>;
}) {
  const [lowest, ...otherOffers] = reply.comparison?.options ?? [];
  const total = reply.comparison?.total_eligible_offers;
  const shown = reply.comparison?.options.length ?? 0;
  const location = reply.resolved_location;
  const budget = reply.budget;
  const guidanceLinks = [...new Map(
    reply.guidance?.citations.map((citation) => [citation.url, citation]),
  ).values()];

  return (
    <section className="guided-review-results" ref={summary} tabIndex={-1} aria-labelledby="review-title">
      <h2 id="review-title">
        {location ? `2027 premiums for ${location.name}` : "Your 2027 comparison"}
      </h2>
      {budget && <BudgetSummary budget={budget} preferredModel={preferredModel} />}
      {lowest && (
        <p className="guided-review-basis">
          {total != null && total > shown
            ? `Showing the ${shown} lowest monthly premiums from ${total} matching plans.`
                : budget?.within_budget === true
                  ? `${shown} ${shown === 1 ? "plan" : "plans"} shown within budget.`
                  : budget ? "" : `${shown} matching ${shown === 1 ? "plan" : "plans"} shown.`}
          {" "}Accident cover {accidentCoverage ? "included" : "excluded"}.
        </p>
      )}
      {reply.unavailable_capabilities.includes("location") && (
        <p>The municipality lookup is temporarily unavailable. Try again shortly.</p>
      )}
      {reply.unavailable_capabilities.includes("comparison") && (
        <p>Premiums are temporarily unavailable. Try again shortly.</p>
      )}
      {reply.unavailable_capabilities.includes("other_models") && (
        <p>Prices for other insurance models are temporarily unavailable. Any price shown below is from your preferred model.</p>
      )}
      {reply.comparison && !lowest && (
        <p>No published plans match these choices. Try another deductible or insurance model.</p>
      )}
      <div className="guided-review-decision">
        {lowest && <div className="guided-review-lowest">
          <h3>{budget && budget.within_budget !== true ? "Lowest price found" : "Lowest monthly premium"}</h3>
          <p className="guided-review-price">{formatCurrency(Number(lowest.monthly_premium))}</p>
          {budget?.monthly_difference_chf && (
            <p className="guided-review-price-difference">
              {formatCurrency(Number(budget.monthly_difference_chf))} less per month than the lowest price in your preferred model
            </p>
          )}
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
