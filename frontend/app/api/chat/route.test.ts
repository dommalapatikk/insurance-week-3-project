import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { GET, POST } from "./route";

const question = "What is the basic-insurance deductible?";
const source = "https://www.priminfo.admin.ch/de/versicherungen/grundversicherung";
const fetchUpstream = vi.fn<typeof fetch>();

function ask(message: unknown = question, code = "test-demo-code") {
  return POST(new Request("http://localhost/api/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-Demo-Access-Code": code },
    body: JSON.stringify({
      message,
      thread_id: "test-thread",
      history: [{ role: "user", content: "Previous message" }],
      profile: { birth_year: 1980 },
    }),
  }));
}

beforeEach(() => {
  vi.stubEnv("WEEK2_RAG_URL", "https://rag.example.test/");
  vi.stubEnv("WEEK2_RAG_DEMO_GATE", "1");
  fetchUpstream.mockReset();
  vi.stubGlobal("fetch", fetchUpstream);
});

afterEach(() => {
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
});

describe("Week 2 Ask integration", () => {
  it("sends only the question and renders the retrieved citations attached to the answer", async () => {
    fetchUpstream.mockResolvedValue(Response.json({
      status: "answered",
      answer: "A deductible is the amount you pay each year before insurance contributes.",
      citation_ids: ["cited"],
      evidence: [
        { chunk_id: "unused", source: { title: "Uncited source", url: "https://example.test" } },
        { chunk_id: "cited", source: { title: "Basic insurance", publisher: "Priminfo", url: source } },
      ],
    }));

    const reply = await ask();

    expect(reply.status).toBe(200);
    expect(await reply.json()).toEqual({
      thread_id: "test-thread",
      message: "A deductible is the amount you pay each year before insurance contributes.",
      citations: [{ title: "Priminfo: Basic insurance", url: source }],
    });
    expect(fetchUpstream).toHaveBeenCalledOnce();
    expect(fetchUpstream).toHaveBeenCalledWith("https://rag.example.test/v1/questions", expect.objectContaining({
      method: "POST",
      headers: { "Content-Type": "application/json", "X-Demo-Access-Code": "test-demo-code" },
      body: JSON.stringify({ question }),
      cache: "no-store",
      redirect: "error",
    }));
  });

  it("exposes the passcode requirement and rejects missing or incorrect codes", async () => {
    expect(await (await GET()).json()).toEqual({ available: true, requires_demo_access_code: true });
    expect((await ask(question, "")).status).toBe(401);
    expect(fetchUpstream).not.toHaveBeenCalled();
    fetchUpstream.mockResolvedValue(Response.json({}, { status: 401 }));
    expect((await ask()).status).toBe(401);
  });

  it("allows an ungated local pipeline and a conversational greeting", async () => {
    vi.stubEnv("WEEK2_RAG_DEMO_GATE", "0");
    fetchUpstream.mockResolvedValue(Response.json({ status: "conversational", answer: "Hi!" }));

    expect(await (await GET()).json()).toEqual({ available: true, requires_demo_access_code: false });
    expect(await (await ask("hi", "")).json()).toEqual({ thread_id: "test-thread", message: "Hi!" });
    expect(fetchUpstream.mock.calls[0][1]?.headers).toEqual({ "Content-Type": "application/json" });
  });

  it("explains the fallback and offers two in-scope questions without falsely citing evidence", async () => {
    fetchUpstream.mockResolvedValue(Response.json({
      status: "abstained", reason: "insufficient_evidence", evidence: [{ chunk_id: "weak" }],
    }));

    expect(await (await ask()).json()).toEqual({
      thread_id: "test-thread",
      message: "Sorry, I couldn’t find an answer to that in my sources. I can help explain what Swiss basic health insurance covers, how deductibles work, or how to change insurers.",
      suggested_questions: ["What does Swiss basic insurance cover?", "How do I switch basic insurers?"],
    });
  });

  it("points exact premium questions to the comparison", async () => {
    fetchUpstream.mockResolvedValue(Response.json({ status: "abstained", reason: "no_evidence" }));
    const reply = await ask("What exact premium will my household pay in 2028?");
    expect(await reply.json()).toEqual({
      thread_id: "test-thread",
      message: expect.stringContaining("comparison shows published 2027 premiums"),
      suggested_questions: ["What does Swiss basic insurance cover?", "How do I switch basic insurers?"],
    });
  });

  it("rejects a claimed answer whose citation cannot be verified", async () => {
    fetchUpstream.mockResolvedValue(Response.json({
      status: "answered", answer: "Unverified advice", citation_ids: ["missing"], evidence: [],
    }));
    expect((await ask()).status).toBe(502);
  });

  it("rejects untrusted citation URLs", async () => {
    fetchUpstream.mockResolvedValue(Response.json({
      status: "answered", answer: "Unverified advice", citation_ids: ["cited"],
      evidence: [{ chunk_id: "cited", source: { title: "Fake", url: "javascript:alert(1)" } }],
    }));
    expect((await ask()).status).toBe(502);
  });

  it("reports an unavailable pipeline without falling back to another answer engine", async () => {
    fetchUpstream.mockRejectedValue(new Error("backend unavailable"));
    const reply = await ask();

    expect(reply.status).toBe(502);
    expect(fetchUpstream).toHaveBeenCalledOnce();
    expect(await reply.json()).toEqual({ detail: "The evidence guide is temporarily unavailable. Try again shortly." });
  });

  it("rejects invalid and oversized questions before contacting the pipeline", async () => {
    expect((await ask(null)).status).toBe(422);
    expect((await ask("x".repeat(501))).status).toBe(422);
    expect(fetchUpstream).not.toHaveBeenCalled();
  });
});
