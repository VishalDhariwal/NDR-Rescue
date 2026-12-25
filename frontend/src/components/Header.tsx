import { RefreshCw } from "lucide-react";

interface HeaderProps {
  tab: "inbox" | "brands";
  onTabChange: (tab: "inbox" | "brands") => void;
  onSync: () => void;
  busy: boolean;
}

export function Header({ tab, onTabChange, onSync, busy }: HeaderProps) {
  return (
    <header className="flex h-13 shrink-0 items-center justify-between border-b border-neutral-200 bg-white px-5">
      <div className="flex items-center gap-5">
        <div className="flex items-center gap-2.5">
          <span className="flex h-6 w-6 items-center justify-center rounded-md bg-neutral-900 text-[11px] font-semibold text-white">
            D
          </span>
          <span className="text-sm font-semibold tracking-tight text-neutral-900">
            Dellivery NDR
          </span>
        </div>

        <nav className="flex items-center rounded-lg bg-neutral-100 p-0.5 text-xs">
          <button
            onClick={() => onTabChange("inbox")}
            className={`rounded-md px-3 py-1 font-medium transition ${
              tab === "inbox"
                ? "bg-white text-neutral-900 shadow-2xs"
                : "text-neutral-500 hover:text-neutral-800"
            }`}
          >
            Inbox
          </button>
          <button
            onClick={() => onTabChange("brands")}
            className={`rounded-md px-3 py-1 font-medium transition ${
              tab === "brands"
                ? "bg-white text-neutral-900 shadow-2xs"
                : "text-neutral-500 hover:text-neutral-800"
            }`}
          >
            Brands
          </button>
        </nav>
      </div>

      <button
        onClick={onSync}
        disabled={busy}
        className="inline-flex items-center gap-1.5 rounded-lg border border-neutral-200 bg-white px-3 py-1.5 text-xs font-medium text-neutral-700 transition hover:bg-neutral-50 disabled:opacity-50"
      >
        <RefreshCw className={`h-3.5 w-3.5 text-neutral-500 ${busy ? "animate-spin" : ""}`} />
        Sync TMS
      </button>
    </header>
  );
}
