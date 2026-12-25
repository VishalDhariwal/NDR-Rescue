import { formatDuration } from "../formatters";
import type { OpsMetrics } from "../types";

interface MetricsStripProps {
  metrics: OpsMetrics | null;
}

export function MetricsStrip({ metrics }: MetricsStripProps) {
  const contacted = metrics?.contacted ?? 0;
  const total = metrics?.total_shipments ?? 0;
  const resolved = metrics?.resolved ?? 0;
  const scheduled = metrics?.scheduled_reattempts ?? 0;
  const rescuedPct = metrics?.rescued_pct ?? 0;
  const medianMin = metrics?.median_time_to_resolve_min ?? 0;
  const costPerRescue = metrics?.cost_per_rescued_inr ?? 0;

  return (
    <div className="flex shrink-0 flex-wrap items-center justify-between gap-4 border-b border-neutral-200 bg-white px-5 py-2.5 text-xs">
      <div className="flex flex-wrap items-center gap-6">
        <MetricItem label="Contacted" value={`${contacted} / ${total.toLocaleString()}`} />
        <Divider />
        <MetricItem label="Resolved" value={String(resolved)} />
        <Divider />
        <MetricItem
          label="Rescued"
          value={`${rescuedPct}%`}
          hint={`${scheduled} scheduled`}
          accent
        />
        <Divider />
        <MetricItem label="Median Resolve" value={formatDuration(medianMin)} />
      </div>

      <div className="tabular-nums text-[11px] text-neutral-500">
        Cost / rescue:{" "}
        <span className="font-medium text-neutral-800">₹{costPerRescue.toFixed(2)}</span>
      </div>
    </div>
  );
}

function MetricItem({
  label,
  value,
  hint,
  accent,
}: {
  label: string;
  value: string;
  hint?: string;
  accent?: boolean;
}) {
  return (
    <div className="flex items-baseline gap-2">
      <span className="text-neutral-500">{label}</span>
      <span
        className={`tabular-nums text-sm font-semibold ${
          accent ? "text-emerald-700" : "text-neutral-900"
        }`}
      >
        {value}
      </span>
      {hint && <span className="text-[11px] text-neutral-400">({hint})</span>}
    </div>
  );
}

function Divider() {
  return <span className="hidden h-4 w-px bg-neutral-200 sm:inline-block" />;
}
