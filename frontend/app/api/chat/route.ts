import { NextResponse } from "next/server";

import type { ChatCitation, ChatResponse } from "../../../features/comparison/types";

const DEFAULT_RAG_URL = "https://insurance-evidence-explorer.vercel.app";
const ACCESS_CODE_HEADER = "X-Demo-Access-Code";
const unavailable = "The evidence guide is temporarily unavailable. Try again shortly.";
const followUpQuestions = ["What does Swiss basic insurance cover?", "How do I switch basic insurers?"];

function codeRequired() {
  return process.env.WEEK2_RAG_DEMO_GATE !== "0";
}

function record(value: unknown): Record<string, unknown> | null {
  if (value === null || typeof value !== "object" || Array.isArray(value)) return null;
  return value as Record<string, unknown>;
}

function sourceLink(value: unknown): ChatCitation | null {
  const source = record(value);
  if (typeof source?.title !== "string" || !source.title.trim() || typeof source.url !== "string") return null;
  try {
    const url = new URL(source.url);
    if (url.protocol !== "https:" || url.username || url.password) return null;
    const publisher = typeof source.publisher === "string" ? source.publisher.trim() : "";
    return { title: publisher ? `${publisher}: ${source.title}` : source.title, url: url.href };
  } catch {
    return null;
  }
}

function toChatResponse(value: unknown, threadId: string, question: string): ChatResponse | null {
  const payload = record(value);
  if (payload?.status === "abstained") {
    return {
      thread_id: threadId,
      message: /\b(?:exact|my) (?:monthly )?premiums?\b/i.test(question)
        ? "Sorry, I couldn’t verify that premium in my sources. The comparison shows published 2027 premiums for your details."
        : "Sorry, I couldn’t find an answer to that in my sources. I can help explain what Swiss basic health insurance covers, how deductibles work, or how to change insurers.",
      suggested_questions: followUpQuestions,
    };
  }
  if (typeof payload?.answer !== "string" || !payload.answer.trim()) return null;
  const reply = { thread_id: threadId, message: payload.answer.trim() };
  if (payload.status === "conversational") return reply;
  if (payload.status !== "answered" || !Array.isArray(payload.citation_ids) || !payload.citation_ids.length || !Array.isArray(payload.evidence)) return null;

  const citations = new Map<string, ChatCitation>();
  for (const id of payload.citation_ids) {
    if (typeof id !== "string" || !id) return null;
    const evidence = payload.evidence.find((item: unknown) => record(item)?.chunk_id === id);
    const citation = sourceLink(record(evidence)?.source);
    if (!citation) return null;
    citations.set(citation.url, citation);
  }
  return { ...reply, citations: [...citations.values()] };
}

export async function GET() {
  return NextResponse.json({ available: true, requires_demo_access_code: codeRequired() });
}

export async function POST(request: Request) {
  let payload: unknown;
  try {
    payload = await request.json();
  } catch {
    return NextResponse.json({ detail: "Invalid JSON request." }, { status: 400 });
  }

  const body = record(payload);
  const question = typeof body?.message === "string" ? body.message.trim() : "";
  const threadId = body?.thread_id;
  if (!question || question.length > 500 || typeof threadId !== "string" || !/^[\w-]{1,100}$/.test(threadId)) {
    return NextResponse.json(
      { detail: "Enter a question of up to 500 characters." },
      { status: 422 },
    );
  }

  const accessCode = request.headers.get(ACCESS_CODE_HEADER);
  if ((codeRequired() && !accessCode) || (accessCode && !/^[ -~]{1,512}$/.test(accessCode))) {
    return NextResponse.json({ detail: "Enter a valid demo access code." }, { status: 401 });
  }

  const ragUrl = (process.env.WEEK2_RAG_URL || DEFAULT_RAG_URL).replace(/\/+$/, "");
  const headers: Record<string, string> = { "Content-Type": "application/json" };
  if (accessCode) headers[ACCESS_CODE_HEADER] = accessCode;
  try {
    const upstream = await fetch(`${ragUrl}/v1/questions`, {
      method: "POST",
      headers,
      body: JSON.stringify({ question }),
      cache: "no-store",
      redirect: "error",
      signal: AbortSignal.timeout(20_000),
    });
    if (upstream.status === 401) {
      return NextResponse.json({ detail: "Enter a valid demo access code." }, { status: 401 });
    }
    if (upstream.ok) {
      const reply = toChatResponse(await upstream.json(), threadId, question);
      if (reply) return NextResponse.json(reply, {
        headers: { "Cache-Control": "private, no-store" },
      });
    }
  } catch {
    // A transport or malformed-response failure is separate from abstention.
  }

  return NextResponse.json({ detail: unavailable }, { status: 502 });
}
