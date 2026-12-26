export interface OpsMetrics {
  total_shipments: number;
  contacted: number;
  resolved: number;
  scheduled_reattempts: number;
  confirmed_deliveries: number;
  rescued_pct: number;
  needs_human: number;
  median_time_to_resolve_min: number;
  avg_time_to_resolve_min: number;
  total_cost_inr: number;
  cost_per_rescued_inr: number;
}

export interface ConversationSummary {
  id: string;
  state: string;
  language: string;
  owner: "agent" | "human";
  outcome: string | null;
  escalation_reason?: string | null;
  context_summary?: string | null;
  estimated_cost_inr: number;
}

export interface ShipmentListItem {
  awb: string;
  brand: string;
  payment_mode: string;
  cod_amount: number;
  tms_status: string;
  city: string | null;
  pincode: string | null;
  reason_code: string | null;
  courier_remark: string | null;
  attempt_no: number | null;
  conversation: ConversationSummary | null;
}

export interface ChatMessage {
  id: string;
  direction: "inbound" | "outbound";
  sender: "customer" | "agent" | "human";
  text: string;
  created_at: string;
}

export interface ActionOperationItem {
  id: string;
  action_type: string;
  status: string;
  attempt_count: number;
  tms_reference: string | null;
  created_at: string;
}

export interface TimelineItem {
  id: string;
  event_type: string;
  actor: string;
  summary: string;
  created_at: string;
}

export interface ShipmentDetail {
  shipment: {
    awb: string;
    brand: string;
    payment_mode: string;
    cod_amount: number;
    tms_status: string;
    city: string | null;
    pincode: string | null;
  };
  ndr: {
    ndr_id: string;
    reason_code: string;
    courier_remark: string | null;
    attempt_no: number;
    attempted_at: string | null;
  } | null;
  conversation: (ConversationSummary & { collected_data: Record<string, unknown> | null }) | null;
  messages: ChatMessage[];
  operations: ActionOperationItem[];
  timeline: TimelineItem[];
}

export interface BrandConfigItem {
  brand_name: string;
  tone: string;
  allowed_actions: string[];
  enabled_languages: string[];
}
