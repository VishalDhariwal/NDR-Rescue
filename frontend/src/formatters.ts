const REASON_LABELS: Record<string, string> = {
  CUSTOMER_NOT_REACHABLE: "Unreachable",
  ADDRESS_ISSUE: "Address Issue",
  FUTURE_DELIVERY_REQUESTED: "Reschedule Req.",
  CUSTOMER_REFUSED: "Refused",
  COD_NOT_READY: "Cash Not Ready",
};

const STATE_LABELS: Record<string, string> = {
  created: "Created",
  awaiting_customer: "Awaiting Reply",
  collecting_details: "Collecting Info",
  awaiting_confirmation: "Confirming",
  executing_action: "Updating TMS",
  resolved: "Resolved",
  opted_out: "Opted Out",
  closed_abusive: "Closed",
  closed_refused: "Closed",
  needs_human: "Needs Human",
};

const TMS_STATUS_LABELS: Record<string, string> = {
  NDR: "Open",
  REATTEMPT_SCHEDULED: "Scheduled",
  ADDRESS_UPDATED: "Addr. Updated",
  PREPAID: "Prepaid",
  RTO_CONFIRMED: "RTO",
  DELIVERED: "Delivered",
};

const LANG_LABELS: Record<string, string> = {
  en: "English",
  hinglish: "Hinglish",
  hi: "Hindi",
  ta: "Tamil",
};

export function formatReason(code: string | null | undefined): string {
  if (!code) return "—";
  return REASON_LABELS[code] ?? code;
}

export function formatState(state: string | null | undefined): string {
  if (!state) return "Not Contacted";
  return STATE_LABELS[state] ?? state;
}

export function formatTmsStatus(status: string | null | undefined): string {
  if (!status) return "Open";
  return TMS_STATUS_LABELS[status.toUpperCase()] ?? status;
}

export function formatLanguage(lang: string | null | undefined): string {
  if (!lang) return "English";
  return LANG_LABELS[lang] ?? lang;
}

export function formatDuration(minutes: number): string {
  if (!minutes || minutes <= 0) return "0m";
  if (minutes < 60) return `${Math.round(minutes)}m`;
  const hrs = Math.floor(minutes / 60);
  const mins = Math.round(minutes % 60);
  return mins > 0 ? `${hrs}h ${mins}m` : `${hrs}h`;
}

export function formatTime(iso: string): string {
  try {
    return new Date(iso).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  } catch {
    return "";
  }
}
