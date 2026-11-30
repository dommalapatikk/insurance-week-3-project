import { useRef, useState, type FormEvent } from "react";

import type { ComparisonFlow } from "../use-comparison-flow";

export function AdvisorComposer({
  flow,
  suggestions,
}: {
  flow: ComparisonFlow;
  suggestions: string[];
}) {
  const [demoAccessCode, setDemoAccessCode] = useState("");
  const codeInput = useRef<HTMLInputElement>(null);
  const latest = flow.messages.at(-1);
  const visibleQuestions = latest?.suggestedQuestions ?? suggestions;

  function submit(event: FormEvent) {
    event.preventDefault();
    void flow.sendMessage(flow.draft, demoAccessCode);
  }

  function askSuggestion(question: string) {
    if (flow.requiresDemoAccessCode && !demoAccessCode.trim()) {
      flow.setDraft(question);
      codeInput.current?.focus();
      return;
    }
    void flow.sendMessage(question, demoAccessCode);
  }

  return (
    <div className="advisor-conversation">
      {flow.messages.length > 0 && (
        <div className="advisor-transcript" aria-live="polite" aria-relevant="additions text" role="log">
          {flow.messages.slice(-3).map((message) => (
            <div className={`advisor-message ${message.role}`} key={message.id}>
              <span>{message.role === "assistant" ? "Guide" : "You"}</span>
              <p>{message.content}</p>
              {message.citations?.length ? (
                <div className="message-citations">
                  {message.citations.map((citation) => (
                    <a href={citation.url} key={citation.url} rel="noreferrer" target="_blank">
                      {citation.title} ↗
                    </a>
                  ))}
                </div>
              ) : null}
            </div>
          ))}
        </div>
      )}

      <form className="advisor-composer" onSubmit={submit}>
        {flow.requiresDemoAccessCode && <>
          <label htmlFor="advisor-access-code">Demo access code</label>
          <input autoComplete="off" className="guide-access-code" id="advisor-access-code"
            maxLength={512} onChange={(event) => setDemoAccessCode(event.target.value)}
            ref={codeInput} required type="password" value={demoAccessCode} />
        </>}
        <label htmlFor="advisor-message">Ask a question</label>
        <div>
          <textarea
            id="advisor-message"
            maxLength={500}
            onChange={(event) => flow.setDraft(event.target.value)}
            placeholder="What would you like to know?"
            rows={1}
            value={flow.draft}
          />
          <button
            disabled={!flow.draft.trim() || flow.isSending || !flow.threadId}
            type="submit"
          >
            {flow.isSending ? "Working…" : "Ask"}
          </button>
        </div>
      </form>
      {flow.chatNotice && <p className="guide-notice" role="status">{flow.chatNotice}</p>}

      {visibleQuestions.length > 0 && <div className="advisor-suggestions" aria-label="Suggested questions">
        {visibleQuestions.map((question) => (
          <button disabled={flow.isSending} key={question} onClick={() => askSuggestion(question)} type="button">
            {question}
          </button>
        ))}
      </div>}
      <p className="advisor-privacy">
        Do not share medical details, policy numbers or contact details.
      </p>
    </div>
  );
}
