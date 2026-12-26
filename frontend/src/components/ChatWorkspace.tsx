import { useEffect, useRef, useState } from "react";
import { ArrowUp, Bot, Clock, MessageSquare, UserCheck } from "lucide-react";
import { formatLanguage, formatReason, formatState, formatTime } from "../formatters";
import type { ShipmentDetail } from "../types";

interface ChatWorkspaceProps {
  detail: ShipmentDetail | null;
  busy: boolean;
  botTyping: boolean;
  timelineOpen: boolean;
  onToggleTimeline: () => void;
  onStartChat: () => void;
  onToggleOwner: () => void;
  onSendCustomer: (text: string) => Promise<void>;
  onSendHuman: (text: string) => Promise<void>;
}

export function ChatWorkspace({
  detail,
  busy,
  botTyping,
  timelineOpen,
  onToggleTimeline,
  onStartChat,
  onToggleOwner,
  onSendCustomer,
  onSendHuman,
}: ChatWorkspaceProps) {
  const [input, setInput] = useState("");
  const [composerMode, setComposerMode] = useState<"customer" | "human">("customer");
  const bottomRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [detail?.messages.length, botTyping]);

  if (!detail) {
    return (
      <div className="flex flex-1 flex-col items-center justify-center bg-neutral-50/50 p-8 text-center">
        <div className="flex h-10 w-10 items-center justify-center rounded-full border border-neutral-200 bg-white text-neutral-400">
          <MessageSquare className="h-4 w-4" />
        </div>
        <p className="mt-3 text-sm font-medium text-neutral-700">Select a shipment</p>
        <p className="mt-1 max-w-xs text-xs text-neutral-400">
          Choose an NDR shipment from the inbox to inspect its conversation, take over, or view
          the timeline.
        </p>
      </div>
    );
  }

  const { shipment, ndr, conversation, messages, timeline } = detail;
  const isHuman = conversation?.owner === "human";
  const effectiveMode = isHuman ? composerMode : "customer";

  const handleSubmit = async () => {
    const trimmed = input.trim();
    if (!trimmed || busy) return;
    setInput("");
    if (effectiveMode === "human") {
      await onSendHuman(trimmed);
    } else {
      await onSendCustomer(trimmed);
    }
  };

  return (
    <section className="flex flex-1 flex-col bg-white">
      {/* Slim Context Header */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-neutral-200 px-5 py-3">
        <div>
          <div className="flex items-center gap-2.5">
            <span className="tabular-nums font-mono text-sm font-semibold text-neutral-900">
              {shipment.awb}
            </span>
            <span className="text-xs text-neutral-400">·</span>
            <span className="text-xs font-medium text-neutral-700">{shipment.brand}</span>
            <span className="text-xs text-neutral-400">·</span>
            <span className="tabular-nums text-xs text-neutral-500">₹{shipment.cod_amount} COD</span>
          </div>
          <p className="mt-0.5 text-[11px] text-neutral-500">
            {shipment.city ?? "—"} ({shipment.pincode ?? "—"}) · {formatReason(ndr?.reason_code)}
            {conversation && (
              <>
                {" "}
                · {formatLanguage(conversation.language)} ·{" "}
                <span className="font-medium text-neutral-700">
                  {formatState(conversation.state)}
                </span>
              </>
            )}
          </p>
        </div>

        <div className="flex items-center gap-2">
          {conversation && (
            <button
              onClick={onToggleOwner}
              disabled={busy}
              className={`inline-flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-medium transition ${
                isHuman
                  ? "border-neutral-900 bg-neutral-900 text-white hover:bg-neutral-800"
                  : "border-neutral-200 bg-white text-neutral-700 hover:bg-neutral-50"
              }`}
            >
              <UserCheck className="h-3.5 w-3.5" />
              {isHuman ? "Hand Back to AI" : "Take Over"}
            </button>
          )}

          <button
            onClick={onToggleTimeline}
            className={`inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1.5 text-xs font-medium transition ${
              timelineOpen
                ? "border-neutral-300 bg-neutral-100 text-neutral-900"
                : "border-neutral-200 bg-white text-neutral-600 hover:bg-neutral-50"
            }`}
          >
            <Clock className="h-3.5 w-3.5" />
            Timeline ({timeline.length})
          </button>
        </div>
      </div>

      {/* Escalation Banner */}
      {conversation?.state === "needs_human" && (
        <div className="border-b border-amber-200 bg-amber-50 px-5 py-2 text-xs text-amber-800">
          Escalated to Human Ops
          {conversation.escalation_reason
            ? ` · Reason: ${conversation.escalation_reason.replace(/_/g, " ")}`
            : ""}
        </div>
      )}

      {/* Chat Thread */}
      {!conversation ? (
        <>
          <div className="flex flex-1 flex-col items-center justify-center bg-neutral-50/40 px-6 py-10 text-center">
            <div className="flex h-12 w-12 items-center justify-center rounded-2xl border border-emerald-200/80 bg-emerald-50 text-emerald-700">
              <Bot className="h-6 w-6" />
            </div>
            <h2 className="mt-4 text-base font-semibold text-neutral-900">
              Dellivery NDR Assistant
            </h2>
            <p className="mt-1.5 max-w-sm text-xs leading-relaxed text-neutral-500">
              Ready to reach out regarding{" "}
              <span className="font-medium text-neutral-700">{shipment.brand}</span> order{" "}
              <span className="font-mono text-neutral-700">{shipment.awb}</span> (₹
              {shipment.cod_amount} COD · {formatReason(ndr?.reason_code)}).
            </p>
            <button
              onClick={onStartChat}
              disabled={busy}
              className="mt-5 inline-flex items-center gap-2 rounded-xl bg-neutral-900 px-5 py-2.5 text-xs font-medium text-white shadow-xs transition hover:bg-neutral-800 disabled:opacity-50"
            >
              <MessageSquare className="h-3.5 w-3.5" />
              {busy ? "Starting…" : "Start Conversation"}
            </button>
          </div>

          <div className="border-t border-neutral-200 bg-white px-5 py-3">
            <div className="flex items-center gap-2 opacity-60">
              <input
                type="text"
                disabled
                placeholder="Start conversation to begin chatting…"
                className="flex-1 rounded-xl border border-neutral-200 bg-neutral-50 px-3.5 py-2 text-xs text-neutral-400"
              />
              <button
                disabled
                aria-label="Send message"
                className="flex h-8 w-8 items-center justify-center rounded-xl bg-neutral-300 text-white"
              >
                <ArrowUp className="h-4 w-4" />
              </button>
            </div>
          </div>
        </>
      ) : (
        <>
          <div className="flex-1 space-y-3 overflow-y-auto px-5 py-5">
            {messages.map((m) => {
              const isInbound = m.direction === "inbound";
              const isHumanMsg = m.sender === "human";

              return (
                <div
                  key={m.id}
                  className={`flex flex-col ${isInbound ? "items-start" : "items-end"}`}
                >
                  <div
                    className={`max-w-[75%] rounded-2xl px-3.5 py-2.5 text-[13px] leading-relaxed ${
                      isInbound
                        ? "rounded-tl-sm bg-neutral-100 text-neutral-900"
                        : isHumanMsg
                          ? "rounded-tr-sm bg-neutral-900 text-white"
                          : "rounded-tr-sm border border-emerald-200/70 bg-emerald-50 text-neutral-900"
                    }`}
                  >
                    {m.text}
                  </div>
                  <span className="mt-1 px-1 text-[10px] text-neutral-400">
                    {isInbound ? "Customer" : isHumanMsg ? "Ops" : "AI"} · {formatTime(m.created_at)}
                  </span>
                </div>
              );
            })}

            {botTyping && (
              <div className="flex flex-col items-end">
                <div className="flex items-center gap-1 rounded-2xl rounded-tr-sm border border-emerald-200/70 bg-emerald-50 px-4 py-3">
                  <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-emerald-600 [animation-delay:-0.2s]" />
                  <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-emerald-600 [animation-delay:-0.1s]" />
                  <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-emerald-600" />
                </div>
                <span className="mt-1 px-1 text-[10px] text-neutral-400">AI is typing…</span>
              </div>
            )}
            <div ref={bottomRef} />
          </div>

          {/* Single Unified Composer */}
          <div className="border-t border-neutral-200 bg-white px-5 py-3">
            {isHuman && (
              <div className="mb-2 flex items-center gap-1.5 text-[11px]">
                <span className="text-neutral-400">Send as:</span>
                <button
                  onClick={() => setComposerMode("human")}
                  className={`rounded-md px-2 py-0.5 font-medium ${
                    composerMode === "human"
                      ? "bg-neutral-900 text-white"
                      : "text-neutral-500 hover:bg-neutral-100"
                  }`}
                >
                  Ops Agent
                </button>
                <button
                  onClick={() => setComposerMode("customer")}
                  className={`rounded-md px-2 py-0.5 font-medium ${
                    composerMode === "customer"
                      ? "bg-neutral-900 text-white"
                      : "text-neutral-500 hover:bg-neutral-100"
                  }`}
                >
                  Simulate Customer
                </button>
              </div>
            )}

            <div className="flex items-center gap-2">
              <input
                type="text"
                value={input}
                onChange={(e) => setInput(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter") void handleSubmit();
                }}
                placeholder={
                  effectiveMode === "human"
                    ? "Reply to customer as Ops Agent..."
                    : "Simulate customer reply (EN / Hinglish / HI / TA)..."
                }
                className="flex-1 rounded-xl border border-neutral-200 bg-neutral-50 px-3.5 py-2 text-xs text-neutral-900 placeholder:text-neutral-400 focus:border-neutral-400 focus:bg-white focus:outline-none"
              />
              <button
                onClick={() => void handleSubmit()}
                disabled={busy || !input.trim()}
                aria-label="Send message"
                className="flex h-8 w-8 items-center justify-center rounded-xl bg-neutral-900 text-white transition hover:bg-neutral-800 disabled:opacity-40"
              >
                <ArrowUp className="h-4 w-4" />
              </button>
            </div>
          </div>
        </>
      )}
    </section>
  );
}
