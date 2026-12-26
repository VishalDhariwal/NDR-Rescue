import { X } from "lucide-react";
import { formatTime } from "../formatters";
import type { ActionOperationItem, TimelineItem } from "../types";

interface TimelineDrawerProps {
  timeline: TimelineItem[];
  operations: ActionOperationItem[];
  contextSummary?: string | null;
  onClose: () => void;
}

export function TimelineDrawer({
  timeline,
  operations,
  contextSummary,
  onClose,
}: TimelineDrawerProps) {
  return (
    <aside className="flex w-full flex-col border-l border-neutral-200 bg-neutral-50/60 lg:w-80 lg:shrink-0">
      <div className="flex items-center justify-between border-b border-neutral-200 bg-white px-4 py-3">
        <span className="text-xs font-semibold text-neutral-800">Activity &amp; TMS Sync</span>
        <button
          onClick={onClose}
          aria-label="Close timeline"
          className="rounded-md p-1 text-neutral-400 hover:bg-neutral-100 hover:text-neutral-700"
        >
          <X className="h-3.5 w-3.5" />
        </button>
      </div>

      <div className="flex-1 space-y-5 overflow-y-auto p-4">
        {contextSummary && (
          <div>
            <h3 className="text-[11px] font-medium uppercase tracking-wider text-neutral-400">
              Memory Summary
            </h3>
            <p className="mt-1.5 rounded-lg border border-neutral-200 bg-white p-2.5 text-xs text-neutral-700">
              {contextSummary}
            </p>
          </div>
        )}

        {/* TMS Operations */}
        <div>
          <h3 className="text-[11px] font-medium uppercase tracking-wider text-neutral-400">
            TMS Operations ({operations.length})
          </h3>
          {operations.length === 0 ? (
            <p className="mt-2 text-xs text-neutral-400">No TMS writes yet.</p>
          ) : (
            <div className="mt-2 space-y-2">
              {operations.map((op) => (
                <div
                  key={op.id}
                  className="rounded-lg border border-neutral-200 bg-white p-2.5 text-xs"
                >
                  <div className="flex items-center justify-between">
                    <span className="font-medium text-neutral-800">{op.action_type}</span>
                    <span className="rounded-full bg-emerald-50 px-2 py-0.5 text-[10px] font-medium text-emerald-700">
                      {op.status}
                    </span>
                  </div>
                  <div className="mt-1 text-[11px] text-neutral-400">
                    Attempts: {op.attempt_count} · {op.tms_reference ?? "—"}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Chronological Timeline */}
        <div>
          <h3 className="text-[11px] font-medium uppercase tracking-wider text-neutral-400">
            Timeline ({timeline.length})
          </h3>
          <ol className="mt-2 space-y-3 border-l border-neutral-200 pl-3">
            {timeline.map((t) => (
              <li key={t.id} className="relative">
                <span className="absolute -left-[16.5px] top-1.5 h-2 w-2 rounded-full border border-white bg-neutral-400" />
                <p className="text-xs text-neutral-800">{t.summary}</p>
                <p className="mt-0.5 text-[10px] text-neutral-400">
                  {t.actor} · {formatTime(t.created_at)}
                </p>
              </li>
            ))}
          </ol>
        </div>
      </div>
    </aside>
  );
}
