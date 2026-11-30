import type {
  ChatResponse,
  LocationSearchResponse,
  PremiumOfferPageResponse,
  PremiumSearchResponse,
} from "./types";

export type PremiumSearchInput = {
  canton: string;
  region: string;
  birthYear: string;
  accidentCoverage: boolean;
  deductibles: number[];
  models: string[];
  currentPremium: string;
};

export type PremiumOfferPageInput = Omit<PremiumSearchInput, "deductibles"> & {
  deductible: number;
  offset: number;
  limit?: number;
};

async function responseJson<T>(response: Response): Promise<T> {
  const payload = await response.json() as T & { detail?: string };
  if (!response.ok) throw new Error(payload.detail || "The service is unavailable.");
  return payload;
}

export async function searchLocations(
  query: string,
  signal: AbortSignal,
): Promise<LocationSearchResponse> {
  const response = await fetch(`/api/locations?q=${encodeURIComponent(query)}`, {
    cache: "no-store",
    signal,
  });
  return responseJson<LocationSearchResponse>(response);
}

export async function requestGuideReply(
  message: string,
  threadId: string,
  demoAccessCode: string,
): Promise<ChatResponse> {
  const headers: Record<string, string> = { "Content-Type": "application/json" };
  if (demoAccessCode) headers["X-Demo-Access-Code"] = demoAccessCode;
  const response = await fetch("/api/chat", {
    method: "POST",
    headers,
    body: JSON.stringify({ message, thread_id: threadId }),
  });
  return responseJson<ChatResponse>(response);
}

export async function requestGuideSettings() {
  try {
    const response = await fetch("/api/chat", { cache: "no-store" });
    if (response.ok) {
      const payload = await response.json() as { available?: unknown; requires_demo_access_code?: unknown };
      return { available: payload.available === true, requiresDemoAccessCode: payload.requires_demo_access_code !== false };
    }
  } catch {
    // Keep the panel available if the settings request fails.
  }
  return { available: true, requiresDemoAccessCode: true };
}

export function buildPremiumSearchParams(input: PremiumSearchInput) {
  const params = new URLSearchParams({
    canton: input.canton,
    region: input.region,
    birth_year: input.birthYear,
    accident_coverage: String(input.accidentCoverage),
    year: "2027",
    top_n: "10",
  });
  input.deductibles.forEach((value) => params.append("deductible", String(value)));
  input.models.forEach((value) => params.append("insurance_model", value));
  if (input.currentPremium) params.set("reference_monthly_premium_chf", input.currentPremium);
  return params;
}

export function buildPremiumOfferPageParams(input: PremiumOfferPageInput) {
  const params = new URLSearchParams({
    canton: input.canton,
    region: input.region,
    birth_year: input.birthYear,
    accident_coverage: String(input.accidentCoverage),
    deductible: String(input.deductible),
    year: "2027",
    offset: String(input.offset),
    limit: String(input.limit ?? 10),
  });
  input.models.forEach((value) => params.append("insurance_model", value));
  if (input.currentPremium) params.set("reference_monthly_premium_chf", input.currentPremium);
  return params;
}

export async function searchPremiums(input: PremiumSearchInput): Promise<PremiumSearchResponse> {
  const params = buildPremiumSearchParams(input);
  const response = await fetch(`/api/premiums?${params.toString()}`, { cache: "no-store" });
  return responseJson<PremiumSearchResponse>(response);
}

export async function searchPremiumOfferPage(input: PremiumOfferPageInput): Promise<PremiumOfferPageResponse> {
  const params = buildPremiumOfferPageParams(input);
  const response = await fetch(`/api/premium-offers?${params.toString()}`, { cache: "no-store" });
  return responseJson<PremiumOfferPageResponse>(response);
}
