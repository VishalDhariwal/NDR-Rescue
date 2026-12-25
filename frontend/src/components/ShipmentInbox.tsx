import { Search } from "lucide-react";
import { formatReason, formatState, formatTmsStatus } from "../formatters";
import type { ShipmentListItem } from "../types";

const REASON_OPTIONS = [
  { value: "", label: "All Reasons" },
  { value: "CUSTOMER_NOT_REACHABLE", label: "Unreachable" },
  { value: "ADDRESS_ISSUE", label: "Address Issue" },
  { value: "FUTURE_DELIVERY_REQUESTED", label: "Reschedule Req." },
  { value: "CUSTOMER_REFUSED", label: "Refused" },
  { value: "COD_NOT_READY", label: "Cash Not Ready" },
];

const STATE_OPTIONS = [
  { value: "", label: "All States" },
  { value: "awaiting_customer", label: "Awaiting Reply" },
  { value: "collecting_details", label: "Collecting Info" },
  { value: "awaiting_confirmation", label: "Confirming" },
  { value: "resolved", label: "Resolved" },
  { value: "opted_out", label: "Opted Out" },
  { value: "closed_abusive", label: "Closed" },
];

interface ShipmentInboxProps {
  shipments: ShipmentListItem[];
  selectedAwb: string | null;
  onSelect: (awb: string) => void;
  search: string;
  onSearchChange: (val: string) => void;
  reasonFilter: string;
  onReasonChange: (val: string) => void;
  stateFilter: string;
  onStateChange: (val: string) => void;
  ownerFilter: string;
  onOwnerChange: (val: string) => void;
}

export function ShipmentInbox({
  shipments,
  selectedAwb,
  onSelect,
  search,
  onSearchChange,
  reasonFilter,
  onReasonChange,
  stateFilter,
  onStateChange,
  ownerFilter,
  onOwnerChange,
}: ShipmentInboxProps) {
  return (
    <aside className="flex w-full flex-col border-r border-neutral-200 bg-white lg:w-[360px] lg:shrink-0">
      {/* Compact Filters */}
      <div className="space-y-2 border-b border-neutral-200 p-3">
        <div className="relative">
          <Search className="pointer-events-none absolute left-2.5 top-2 h-3.5 w-3.5 text-neutral-400" />
          <input
            type="text"
            value={search}
            onChange={(e) => onSearchChange(e.target.value)}
            placeholder="Search AWB..."
            className="w-full rounded-lg border border-neutral-200 bg-neutral-50 py-1.5 pl-8 pr-3 text-xs text-neutral-900 placeholder:text-neutral-400 focus:border-neutral-400 focus:bg-white focus:outline-none"
          />
        </div>

        <div className="grid grid-cols-2 gap-2">
          <select
            value={reasonFilter}
            onChange={(e) => onReasonChange(e.target.value)}
            className="rounded-lg border border-neutral-200 bg-white px-2 py-1 text-[11px] text-neutral-700 focus:border-neutral-400 focus:outline-none"
          >
            {REASON_OPTIONS.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </select>

          <select
            value={stateFilter}
            onChange={(e) => onStateChange(e.target.value)}
            className="rounded-lg border border-neutral-200 bg-white px-2 py-1 text-[11px] text-neutral-700 focus:border-neutral-400 focus:outline-none"
          >
            {STATE_OPTIONS.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </select>
        </div>

        <div className="flex items-center justify-between pt-0.5">
          <div className="flex gap-1">
            {[
              { value: "", label: "All" },
              { value: "agent", label: "AI" },
              { value: "human", label: "Human" },
            ].map((pill) => (
              <button
                key={pill.label}
                onClick={() => onOwnerChange(pill.value)}
                className={`rounded-md px-2.5 py-0.5 text-[11px] font-medium transition ${
                  ownerFilter === pill.value
                    ? "bg-neutral-900 text-white"
                    : "text-neutral-500 hover:bg-neutral-100 hover:text-neutral-800"
                }`}
              >
                {pill.label}
              </button>
            ))}
          </div>
          <span className="tabular-nums text-[11px] text-neutral-400">
            {shipments.length} shown
          </span>
        </div>
      </div>

      {/* Two-line Minimalist List */}
      <div className="flex-1 divide-y divide-neutral-100 overflow-y-auto">
        {shipments.length === 0 ? (
          <div className="px-4 py-12 text-center text-xs text-neutral-400">
            No shipments match these filters. Click &ldquo;Sync TMS&rdquo; to load NDRs.
          </div>
        ) : (
          shipments.map((s) => {
            const isSelected = selectedAwb === s.awb;
            const conv = s.conversation;
            const isRescued =
              conv?.outcome === "reattempt" ||
              conv?.outcome === "address_update" ||
              conv?.outcome === "prepaid";

            return (
              <button
                key={s.awb}
                onClick={() => onSelect(s.awb)}
                className={`w-full px-4 py-3 text-left transition ${
                  isSelected ? "bg-neutral-100/80" : "hover:bg-neutral-50"
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span
                      className={`h-1.5 w-1.5 rounded-full ${
                        isRescued
                          ? "bg-emerald-500"
                          : conv?.owner === "human"
                            ? "bg-neutral-900"
                            : conv
                              ? "bg-amber-400"
                              : "bg-neutral-300"
                      }`}
                    />
                    <span className="tabular-nums font-mono text-xs font-medium text-neutral-900">
                      {s.awb}
                    </span>
                  </div>

                  <span
                    className={`rounded-full px-2 py-0.5 text-[10px] font-medium ${
                      isRescued
                        ? "bg-emerald-50 text-emerald-700"
                        : "bg-neutral-100 text-neutral-600"
                    }`}
                  >
                    {conv ? formatState(conv.state) : formatTmsStatus(s.tms_status)}
                  </span>
                </div>

                <div className="mt-1 flex items-center justify-between gap-2 pl-3.5 text-[11px] text-neutral-500">
                  <span className="truncate">
                    {s.brand} · ₹{s.cod_amount}
                  </span>
                  <span className="shrink-0 text-neutral-400">{formatReason(s.reason_code)}</span>
                </div>
              </button>
            );
          })
        )}
      </div>
    </aside>
  );
}
