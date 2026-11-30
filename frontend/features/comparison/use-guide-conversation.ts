"use client";

import { useEffect, useState } from "react";

import { requestGuideReply, requestGuideSettings } from "./comparison-api";
import {
  clearConversationState,
  conversationStateForJourney,
  loadConversationState,
  saveConversationState,
} from "./conversation-storage";
import type { ChatResponse, Message } from "./types";

function makeId() {
  return `${Date.now()}-${Math.random().toString(16).slice(2)}`;
}

export function useGuideConversation(
  journeyId: string | null,
  onResponse: (response: ChatResponse) => void,
) {
  const [hydrated, setHydrated] = useState(false);
  const [threadId, setThreadId] = useState("");
  const [messages, setMessages] = useState<Message[]>([]);
  const [draft, setDraft] = useState("");
  const [isSending, setIsSending] = useState(false);
  const [isAvailable, setIsAvailable] = useState(true);
  const [requiresDemoAccessCode, setRequiresDemoAccessCode] = useState(true);
  const [chatNotice, setChatNotice] = useState("");
  const [currentPremium, setCurrentPremium] = useState("");
  const [currentInsurerId, setCurrentInsurerId] = useState("");

  useEffect(() => {
    const urlJourneyId = new URL(window.location.href).searchParams.get("journeyId");
    const saved = conversationStateForJourney(
      loadConversationState(window.sessionStorage),
      urlJourneyId,
    );
    if (saved) {
      setThreadId(saved.threadId);
      setMessages([]);
      setCurrentPremium(saved.currentPremium);
      setCurrentInsurerId(saved.currentInsurerId ?? "");
    } else {
      setThreadId(crypto.randomUUID().replaceAll("-", ""));
    }
    setHydrated(true);
    void requestGuideSettings().then((settings) => {
      setIsAvailable(settings.available);
      setRequiresDemoAccessCode(settings.requiresDemoAccessCode);
    });
  }, []);

  useEffect(() => {
    if (!hydrated || !threadId || !journeyId) return;
    try {
      saveConversationState(window.sessionStorage, {
        journeyId, threadId, messages: [], currentPremium, currentInsurerId,
      });
    } catch { /* optional */ }
  }, [currentInsurerId, currentPremium, hydrated, journeyId, threadId]);

  async function sendMessage(text: string, demoAccessCode: string) {
    const message = text.trim();
    if (!message || !threadId || isSending) return;
    const messageId = makeId();
    setMessages((current) => [...current, { id: messageId, role: "user", content: message }]);
    setDraft("");
    setChatNotice("");
    setIsSending(true);
    try {
      const response = await requestGuideReply(message, threadId, demoAccessCode);
      if (!response.message) throw new Error(response.detail || "No response.");
      setMessages((current) => [...current, {
        id: makeId(), role: "assistant", content: response.message!, citations: response.citations,
        suggestedQuestions: response.suggested_questions,
      }]);
      onResponse(response);
    } catch (error) {
      setMessages((current) => current.filter(({ id }) => id !== messageId));
      setDraft((current) => current || message);
      setChatNotice(error instanceof Error ? error.message : "The evidence guide is temporarily unavailable.");
    } finally {
      setIsSending(false);
    }
  }

  function resetConversation() {
    try { clearConversationState(window.sessionStorage); } catch { /* optional */ }
    setMessages([]);
    setCurrentPremium("");
    setCurrentInsurerId("");
    setDraft("");
    setChatNotice("");
    setThreadId(crypto.randomUUID().replaceAll("-", ""));
  }

  return {
    chatNotice, currentInsurerId, currentPremium, draft, isAvailable, isSending, messages, requiresDemoAccessCode, resetConversation, sendMessage,
    setCurrentInsurerId, setCurrentPremium, setDraft, threadId,
  };
}
