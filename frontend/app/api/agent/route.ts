import { NextResponse } from "next/server";

export async function POST(request: Request) {
  const base = (process.env.COMPARE_API_URL || "http://127.0.0.1:8000").replace(/\/+$/, "");
  let payload: unknown;
  try {
    payload = await request.json();
  } catch {
    return NextResponse.json({ detail: "Enter valid comparison details." }, { status: 400 });
  }

  try {
    const response = await fetch(`${base}/agent/v1/agent/run`, {
      method: "POST",
      body: JSON.stringify(payload),
      headers: { "Content-Type": "application/json" },
      cache: "no-store",
      redirect: "error",
      signal: AbortSignal.timeout(15_000),
    });
    if (response.ok || response.status === 422) {
      return NextResponse.json(await response.json(), {
        status: response.status,
        headers: { "Cache-Control": "private, no-store" },
      });
    }
  } catch {
    // Unavailable workflow is separate from a valid partial result.
  }
  return NextResponse.json({ detail: "The guided comparison is temporarily unavailable. Try again shortly." }, { status: 502 });
}
