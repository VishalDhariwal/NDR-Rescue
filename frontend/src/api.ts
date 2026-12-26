import type { BrandConfigItem, OpsMetrics, ShipmentDetail, ShipmentListItem } from "./types";

const BASE = (import.meta.env.VITE_API_BASE_URL as string | undefined)?.replace(/\/$/, "") ?? "";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
    ...init,
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(text || `HTTP ${res.status}`);
  }
  return res.json() as Promise<T>;
}

export function fetchMetrics(): Promise<OpsMetrics> {
  return request<OpsMetrics>("/api/ops/metrics");
}

export function fetchShipments(params: {
  bucket?: "open" | "resolved";
  reason_code?: string;
  brand?: string;
  conv_state?: string;
  owner?: string;
  search?: string;
  limit?: number;
  offset?: number;
}): Promise<{
  items: ShipmentListItem[];
  count: number;
  total: number;
  open_total: number;
  resolved_total: number;
  offset: number;
  limit: number;
  has_more: boolean;
}> {
  const qs = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== "") qs.set(k, String(v));
  });
  const suffix = qs.toString() ? `?${qs.toString()}` : "";
  return request(`/api/ops/shipments${suffix}`);
}

export function fetchShipmentDetail(awb: string): Promise<ShipmentDetail> {
  return request<ShipmentDetail>(`/api/ops/shipments/${encodeURIComponent(awb)}`);
}

export function pollNdrs(): Promise<{ fetched: number; inserted: number; skipped: number }> {
  return request("/api/ops/poll-ndr", { method: "POST" });
}

export function startShipmentChat(awb: string): Promise<{ conversation_id: string; state: string }> {
  return request(`/api/ops/shipments/${encodeURIComponent(awb)}/start-chat`, {
    method: "POST",
    body: JSON.stringify({}),
  });
}

export function sendCustomerMessage(
  conversationId: string,
  text: string
): Promise<{ replies: string[] }> {
  return request(`/api/ops/conversations/${encodeURIComponent(conversationId)}/customer-message`, {
    method: "POST",
    body: JSON.stringify({ text }),
  });
}

export function sendHumanMessage(conversationId: string, text: string): Promise<{ status: string }> {
  return request(`/api/ops/conversations/${encodeURIComponent(conversationId)}/human-message`, {
    method: "POST",
    body: JSON.stringify({ text }),
  });
}

export function takeoverConversation(conversationId: string): Promise<{ owner: string }> {
  return request(`/api/ops/conversations/${encodeURIComponent(conversationId)}/takeover`, {
    method: "POST",
  });
}

export function handbackConversation(conversationId: string): Promise<{ owner: string }> {
  return request(`/api/ops/conversations/${encodeURIComponent(conversationId)}/handback`, {
    method: "POST",
  });
}

export function fetchBrands(): Promise<{ items: BrandConfigItem[] }> {
  return request("/api/ops/brands");
}
