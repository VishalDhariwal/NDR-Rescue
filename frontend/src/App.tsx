import { useCallback, useEffect, useState } from "react";
import {
  Activity,
  Bot,
  Clock,
  IndianRupee,
  MessageSquare,
  RefreshCw,
  Send,
  ShieldAlert,
  UserCheck,
} from "lucide-react";
import {
  fetchBrands,
  fetchMetrics,
  fetchShipmentDetail,
  fetchShipments,
  handbackConversation,
  pollNdrs,
  sendCustomerMessage,
  sendHumanMessage,
  startShipmentChat,
  takeoverConversation,
} from "./api";
import type { BrandConfigItem, OpsMetrics, ShipmentDetail, ShipmentListItem } from "./types";

const REASON_CODES = [
  "CUSTOMER_NOT_REACHABLE",
  "ADDRESS_ISSUE",
  "FUTURE_DELIVERY_REQUESTED",
  "CUSTOMER_REFUSED",
  "COD_NOT_READY",
];

const CONV_STATES = [
  "awaiting_customer",
  "collecting_details",
  "awaiting_confirmation",
  "resolved",
  "opted_out",
  "closed_abusive",
  "needs_human",
];

export default function App() {
  const [tab, setTab] = useState<"console" | "brands">("console");
  const [metrics, setMetrics] = useState<OpsMetrics | null>(null);
  const [shipments, setShipments] = useState<ShipmentListItem[]>([]);
  const [selectedAwb, setSelectedAwb] = useState<string | null>(null);
  const [detail, setDetail] = useState<ShipmentDetail | null>(null);
  const [brands, setBrands] = useState<BrandConfigItem[]>([]);

  const [reasonFilter, setReasonFilter] = useState("");
  const [brandFilter, setBrandFilter] = useState("");
  const [stateFilter, setStateFilter] = useState("");
  const [ownerFilter, setOwnerFilter] = useState("");
  const [search, setSearch] = useState("");

  const [customerInput, setCustomerInput] = useState("");
  const [humanInput, setHumanInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    try {
      const [m, s] = await Promise.all([
        fetchMetrics(),
        fetchShipments({
          reason_code: reasonFilter || undefined,
          brand: brandFilter || undefined,
          conv_state: stateFilter || undefined,
          owner: ownerFilter || undefined,
          search: search || undefined,
        }),
      ]);
      setMetrics(m);
      setShipments(s.items);
      if (selectedAwb) {
        const d = await fetchShipmentDetail(selectedAwb);
        setDetail(d);
      }
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load data");
    }
  }, [reasonFilter, brandFilter, stateFilter, ownerFilter, search, selectedAwb]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  useEffect(() => {
    if (tab === "brands") {
      void fetchBrands().then((r) => setBrands(r.items));
    }
  }, [tab]);

  const handleSelectAwb = async (awb: string) => {
    setSelectedAwb(awb);
    try {
      const d = await fetchShipmentDetail(awb);
      setDetail(d);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load shipment");
    }
  };

  const handlePoll = async () => {
    setBusy(true);
    try {
      await pollNdrs();
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Poll failed");
    } finally {
      setBusy(false);
    }
  };

  const handleStartChat = async () => {
    if (!selectedAwb) return;
    setBusy(true);
    try {
      await startShipmentChat(selectedAwb);
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Start chat failed");
    } finally {
      setBusy(false);
    }
  };

  const handleCustomerSend = async () => {
    if (!detail?.conversation || !customerInput.trim()) return;
    setBusy(true);
    try {
      await sendCustomerMessage(detail.conversation.id, customerInput.trim());
      setCustomerInput("");
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Send failed");
    } finally {
      setBusy(false);
    }
  };

  const handleHumanSend = async () => {
    if (!detail?.conversation || !humanInput.trim()) return;
    setBusy(true);
    try {
      await sendHumanMessage(detail.conversation.id, humanInput.trim());
      setHumanInput("");
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Send failed");
    } finally {
      setBusy(false);
    }
  };

  const handleToggleOwner = async () => {
    if (!detail?.conversation) return;
    setBusy(true);
    try {
      if (detail.conversation.owner === "agent") {
        await takeoverConversation(detail.conversation.id);
      } else {
        await handbackConversation(detail.conversation.id);
      }
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Toggle owner failed");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      <header className="border-b border-slate-200 bg-white px-6 py-3">
        <div className="mx-auto flex max-w-7xl items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-emerald-600 text-white">
              <MessageSquare className="h-5 w-5" />
            </div>
            <div>
              <h1 className="text-base font-semibold text-slate-900">Dellivery NDR Rescue</h1>
              <p className="text-xs text-slate-500">
                Multilingual AI Delivery Recovery &amp; Operations Console
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <button
              onClick={() => setTab("console")}
              className={`rounded-lg px-3 py-1.5 text-xs font-medium ${
                tab === "console"
                  ? "bg-slate-900 text-white"
                  : "bg-slate-100 text-slate-700 hover:bg-slate-200"
              }`}
            >
              Ops Console
            </button>
            <button
              onClick={() => setTab("brands")}
              className={`rounded-lg px-3 py-1.5 text-xs font-medium ${
                tab === "brands"
                  ? "bg-slate-900 text-white"
                  : "bg-slate-100 text-slate-700 hover:bg-slate-200"
              }`}
            >
              Brand Configs
            </button>
            <button
              onClick={handlePoll}
              disabled={busy}
              className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-emerald-700 disabled:opacity-50"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${busy ? "animate-spin" : ""}`} />
              Poll TMS NDRs
            </button>
          </div>
        </div>
      </header>

      {error && (
        <div className="mx-auto mt-3 max-w-7xl px-6">
          <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-2 text-xs text-red-700">
            {error}
          </div>
        </div>
      )}

      <main className="mx-auto max-w-7xl px-6 py-5">
        {tab === "brands" ? (
          <div className="rounded-xl border border-slate-200 bg-white shadow-sm">
            <div className="border-b border-slate-200 px-5 py-3">
              <h2 className="text-sm font-semibold">Pilot Brand Configurations (G2)</h2>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-50 text-slate-500">
                  <tr>
                    <th className="px-4 py-2.5">Brand</th>
                    <th className="px-4 py-2.5">Tone</th>
                    <th className="px-4 py-2.5">Allowed Actions</th>
                    <th className="px-4 py-2.5">Languages</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {brands.map((b) => (
                    <tr key={b.brand_name}>
                      <td className="px-4 py-2.5 font-medium">{b.brand_name}</td>
                      <td className="px-4 py-2.5">{b.tone}</td>
                      <td className="px-4 py-2.5">{b.allowed_actions.join(", ")}</td>
                      <td className="px-4 py-2.5">{b.enabled_languages.join(", ")}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        ) : (
          <>
            {/* Metrics Row */}
            <div className="grid grid-cols-2 gap-3 md:grid-cols-6">
              <MetricCard
                icon={<Activity className="h-4 w-4 text-slate-600" />}
                label="Contacted / Total"
                value={`${metrics?.contacted ?? 0} / ${metrics?.total_shipments ?? 0}`}
              />
              <MetricCard
                icon={<UserCheck className="h-4 w-4 text-emerald-600" />}
                label="Resolved"
                value={`${metrics?.resolved ?? 0}`}
              />
              <MetricCard
                icon={<Bot className="h-4 w-4 text-blue-600" />}
                label="Scheduled Re-attempts"
                value={`${metrics?.scheduled_reattempts ?? 0} (${metrics?.rescued_pct ?? 0}%)`}
                sub={`Confirmed delivered: ${metrics?.confirmed_deliveries ?? 0}`}
              />
              <MetricCard
                icon={<ShieldAlert className="h-4 w-4 text-amber-600" />}
                label="Human Takeover"
                value={`${metrics?.needs_human ?? 0}`}
              />
              <MetricCard
                icon={<Clock className="h-4 w-4 text-indigo-600" />}
                label="Median Resolve Time"
                value={`${metrics?.median_time_to_resolve_min ?? 0} min`}
              />
              <MetricCard
                icon={<IndianRupee className="h-4 w-4 text-emerald-700" />}
                label="Cost / Rescue"
                value={`₹${metrics?.cost_per_rescued_inr?.toFixed(2) ?? "0.00"}`}
                sub={`Total: ₹${metrics?.total_cost_inr?.toFixed(2) ?? "0.00"}`}
              />
            </div>

            {/* Filters */}
            <div className="mt-4 flex flex-wrap items-center gap-2 rounded-xl border border-slate-200 bg-white p-3 shadow-sm">
              <input
                type="text"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search AWB..."
                className="rounded-lg border border-slate-200 px-3 py-1.5 text-xs focus:border-emerald-500 focus:outline-none"
              />
              <select
                value={reasonFilter}
                onChange={(e) => setReasonFilter(e.target.value)}
                className="rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs"
              >
                <option value="">All NDR Reasons</option>
                {REASON_CODES.map((r) => (
                  <option key={r} value={r}>
                    {r}
                  </option>
                ))}
              </select>
              <select
                value={stateFilter}
                onChange={(e) => setStateFilter(e.target.value)}
                className="rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs"
              >
                <option value="">All States</option>
                {CONV_STATES.map((s) => (
                  <option key={s} value={s}>
                    {s}
                  </option>
                ))}
              </select>
              <select
                value={ownerFilter}
                onChange={(e) => setOwnerFilter(e.target.value)}
                className="rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs"
              >
                <option value="">All Owners</option>
                <option value="agent">AI Agent</option>
                <option value="human">Human Ops</option>
              </select>
              <input
                type="text"
                value={brandFilter}
                onChange={(e) => setBrandFilter(e.target.value)}
                placeholder="Filter brand..."
                className="rounded-lg border border-slate-200 px-3 py-1.5 text-xs focus:border-emerald-500 focus:outline-none"
              />
            </div>

            {/* Split Pane */}
            <div className="mt-4 grid grid-cols-1 gap-4 lg:grid-cols-12">
              {/* Shipment List */}
              <div className="lg:col-span-5 rounded-xl border border-slate-200 bg-white shadow-sm">
                <div className="border-b border-slate-200 px-4 py-2.5 text-xs font-semibold text-slate-700">
                  Shipments ({shipments.length})
                </div>
                <div className="max-h-[620px] divide-y divide-slate-100 overflow-y-auto">
                  {shipments.length === 0 ? (
                    <div className="p-6 text-center text-xs text-slate-500">
                      No NDR shipments loaded yet. Click &ldquo;Poll TMS NDRs&rdquo; or run eval.
                    </div>
                  ) : (
                    shipments.map((s) => (
                      <button
                        key={s.awb}
                        onClick={() => handleSelectAwb(s.awb)}
                        className={`w-full px-4 py-3 text-left transition hover:bg-slate-50 ${
                          selectedAwb === s.awb ? "bg-emerald-50/60" : ""
                        }`}
                      >
                        <div className="flex items-center justify-between">
                          <span className="font-mono text-xs font-semibold text-slate-900">
                            {s.awb}
                          </span>
                          <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[10px] font-medium text-slate-700">
                            {s.tms_status}
                          </span>
                        </div>
                        <div className="mt-1 flex items-center justify-between text-[11px] text-slate-600">
                          <span>
                            {s.brand} · ₹{s.cod_amount} COD
                          </span>
                          <span>{s.city ?? "-"}</span>
                        </div>
                        <div className="mt-1 flex items-center gap-1.5 text-[10px]">
                          {s.reason_code && (
                            <span className="rounded bg-amber-50 px-1.5 py-0.5 text-amber-800">
                              {s.reason_code}
                            </span>
                          )}
                          {s.conversation && (
                            <span
                              className={`rounded px-1.5 py-0.5 ${
                                s.conversation.owner === "human"
                                  ? "bg-purple-100 text-purple-800"
                                  : "bg-emerald-100 text-emerald-800"
                              }`}
                            >
                              {s.conversation.owner === "human" ? "Human" : "AI"} ·{" "}
                              {s.conversation.state}
                            </span>
                          )}
                        </div>
                      </button>
                    ))
                  )}
                </div>
              </div>

              {/* Detail + WhatsApp Chat + Timeline */}
              <div className="lg:col-span-7 space-y-4">
                {!detail ? (
                  <div className="rounded-xl border border-slate-200 bg-white p-10 text-center text-xs text-slate-500 shadow-sm">
                    Select a shipment on the left to view its WhatsApp-style chat, TMS operations,
                    and timeline.
                  </div>
                ) : (
                  <>
                    {/* Header Card */}
                    <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div>
                          <div className="flex items-center gap-2">
                            <span className="font-mono text-sm font-semibold">
                              {detail.shipment.awb}
                            </span>
                            <span className="rounded-full bg-slate-100 px-2 py-0.5 text-xs">
                              {detail.shipment.tms_status}
                            </span>
                          </div>
                          <p className="mt-0.5 text-xs text-slate-500">
                            {detail.shipment.brand} · {detail.shipment.city} (
                            {detail.shipment.pincode}) · {detail.ndr?.reason_code}
                          </p>
                        </div>

                        <div className="flex items-center gap-2">
                          {!detail.conversation ? (
                            <button
                              onClick={handleStartChat}
                              disabled={busy}
                              className="rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-emerald-700"
                            >
                              Start AI Chat
                            </button>
                          ) : (
                            <button
                              onClick={handleToggleOwner}
                              disabled={busy}
                              className={`rounded-lg px-3 py-1.5 text-xs font-medium ${
                                detail.conversation.owner === "agent"
                                  ? "bg-purple-600 text-white hover:bg-purple-700"
                                  : "bg-slate-800 text-white hover:bg-slate-900"
                              }`}
                            >
                              {detail.conversation.owner === "agent"
                                ? "Take Over (Human)"
                                : "Hand Back to AI"}
                            </button>
                          )}
                        </div>
                      </div>
                    </div>

                    {/* WhatsApp-style Chat */}
                    {detail.conversation && (
                      <div className="overflow-hidden rounded-xl border border-slate-200 bg-[#efeae2] shadow-sm">
                        <div className="flex items-center justify-between bg-[#075e54] px-4 py-2.5 text-white">
                          <div className="text-xs font-medium">
                            WhatsApp Chat · Lang: {detail.conversation.language} · State:{" "}
                            {detail.conversation.state}
                          </div>
                          {detail.conversation.outcome && (
                            <span className="rounded bg-white/20 px-2 py-0.5 text-[10px]">
                              Outcome: {detail.conversation.outcome}
                            </span>
                          )}
                        </div>

                        <div className="max-h-72 space-y-2 overflow-y-auto p-4">
                          {detail.messages.map((m) => (
                            <div
                              key={m.id}
                              className={`flex ${
                                m.direction === "inbound" ? "justify-start" : "justify-end"
                              }`}
                            >
                              <div
                                className={`max-w-[80%] rounded-lg px-3 py-2 text-xs shadow-sm ${
                                  m.direction === "inbound"
                                    ? "bg-white text-slate-900"
                                    : m.sender === "human"
                                      ? "bg-purple-100 text-slate-900"
                                      : "bg-[#d9fdd3] text-slate-900"
                                }`}
                              >
                                <div className="mb-0.5 text-[10px] font-semibold uppercase text-slate-500">
                                  {m.sender}
                                </div>
                                <div>{m.text}</div>
                              </div>
                            </div>
                          ))}
                        </div>

                        {/* Interactive test / human reply bars */}
                        <div className="space-y-2 border-t border-slate-200 bg-white p-3">
                          <div className="flex gap-2">
                            <input
                              type="text"
                              value={customerInput}
                              onChange={(e) => setCustomerInput(e.target.value)}
                              onKeyDown={(e) => e.key === "Enter" && handleCustomerSend()}
                              placeholder="Simulate customer reply (EN / Hinglish / HI / TA)..."
                              className="flex-1 rounded-lg border border-slate-200 px-3 py-1.5 text-xs focus:border-emerald-500 focus:outline-none"
                            />
                            <button
                              onClick={handleCustomerSend}
                              disabled={busy || !customerInput.trim()}
                              className="inline-flex items-center gap-1 rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-emerald-700 disabled:opacity-50"
                            >
                              <Send className="h-3 w-3" /> Customer
                            </button>
                          </div>

                          {detail.conversation.owner === "human" && (
                            <div className="flex gap-2">
                              <input
                                type="text"
                                value={humanInput}
                                onChange={(e) => setHumanInput(e.target.value)}
                                onKeyDown={(e) => e.key === "Enter" && handleHumanSend()}
                                placeholder="Reply as Human Ops Agent..."
                                className="flex-1 rounded-lg border border-purple-200 px-3 py-1.5 text-xs focus:border-purple-500 focus:outline-none"
                              />
                              <button
                                onClick={handleHumanSend}
                                disabled={busy || !humanInput.trim()}
                                className="inline-flex items-center gap-1 rounded-lg bg-purple-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-purple-700 disabled:opacity-50"
                              >
                                <Send className="h-3 w-3" /> Ops Reply
                              </button>
                            </div>
                          )}
                        </div>
                      </div>
                    )}

                    {/* Timeline & Operations */}
                    <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                      <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
                        <h3 className="text-xs font-semibold text-slate-700">
                          Shipment Timeline ({detail.timeline.length})
                        </h3>
                        <ul className="mt-2 max-h-48 space-y-2 overflow-y-auto text-xs">
                          {detail.timeline.map((t) => (
                            <li key={t.id} className="border-l-2 border-emerald-500 pl-2.5">
                              <div className="font-medium text-slate-800">{t.summary}</div>
                              <div className="text-[10px] text-slate-400">
                                {t.event_type} · {t.actor}
                              </div>
                            </li>
                          ))}
                        </ul>
                      </div>

                      <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
                        <h3 className="text-xs font-semibold text-slate-700">
                          TMS Write Operations ({detail.operations.length})
                        </h3>
                        <ul className="mt-2 max-h-48 space-y-2 overflow-y-auto text-xs">
                          {detail.operations.length === 0 ? (
                            <li className="text-slate-400">No TMS writes executed yet.</li>
                          ) : (
                            detail.operations.map((op) => (
                              <li
                                key={op.id}
                                className="rounded-lg border border-slate-100 bg-slate-50 p-2"
                              >
                                <div className="flex items-center justify-between font-medium">
                                  <span>{op.action_type}</span>
                                  <span className="rounded bg-emerald-100 px-1.5 py-0.5 text-[10px] text-emerald-800">
                                    {op.status}
                                  </span>
                                </div>
                                <div className="mt-0.5 text-[10px] text-slate-500">
                                  Attempts: {op.attempt_count} · Ref: {op.tms_reference ?? "-"}
                                </div>
                              </li>
                            ))
                          )}
                        </ul>
                      </div>
                    </div>
                  </>
                )}
              </div>
            </div>
          </>
        )}
      </main>
    </div>
  );
}

function MetricCard({
  icon,
  label,
  value,
  sub,
}: {
  icon: React.ReactNode;
  label: string;
  value: string;
  sub?: string;
}) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-3.5 shadow-sm">
      <div className="flex items-center justify-between text-[11px] text-slate-500">
        <span>{label}</span>
        {icon}
      </div>
      <div className="mt-1 text-lg font-semibold text-slate-900">{value}</div>
      {sub && <div className="mt-0.5 text-[10px] text-slate-400">{sub}</div>}
    </div>
  );
}
