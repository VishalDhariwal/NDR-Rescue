import { useCallback, useEffect, useState } from "react";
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
import { BrandsView } from "./components/BrandsView";
import { ChatWorkspace } from "./components/ChatWorkspace";
import { Header } from "./components/Header";
import { MetricsStrip } from "./components/MetricsStrip";
import { ShipmentInbox } from "./components/ShipmentInbox";
import { TimelineDrawer } from "./components/TimelineDrawer";
import type { BrandConfigItem, OpsMetrics, ShipmentDetail, ShipmentListItem } from "./types";

export default function App() {
  const [tab, setTab] = useState<"inbox" | "brands">("inbox");
  const [metrics, setMetrics] = useState<OpsMetrics | null>(null);
  const PAGE_SIZE = 100;
  const [shipments, setShipments] = useState<ShipmentListItem[]>([]);
  const [bucket, setBucket] = useState<"open" | "resolved">("open");
  const [openTotal, setOpenTotal] = useState(0);
  const [resolvedTotal, setResolvedTotal] = useState(0);
  const [loadingList, setLoadingList] = useState(true);
  const [totalShipments, setTotalShipments] = useState(0);
  const [offset, setOffset] = useState(0);
  const [hasMore, setHasMore] = useState(false);
  const [selectedAwb, setSelectedAwb] = useState<string | null>(null);
  const [detail, setDetail] = useState<ShipmentDetail | null>(null);
  const [brands, setBrands] = useState<BrandConfigItem[]>([]);
  const [timelineOpen, setTimelineOpen] = useState(false);

  const [reasonFilter, setReasonFilter] = useState("");
  const [stateFilter, setStateFilter] = useState("");
  const [ownerFilter, setOwnerFilter] = useState("");
  const [search, setSearch] = useState("");

  const [busy, setBusy] = useState(false);
  const [botTyping, setBotTyping] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    setLoadingList(true);
    try {
      const [m, s] = await Promise.all([
        fetchMetrics(),
        fetchShipments({
          bucket,
          reason_code: reasonFilter || undefined,
          conv_state: stateFilter || undefined,
          owner: ownerFilter || undefined,
          search: search || undefined,
          limit: PAGE_SIZE,
          offset,
        }),
      ]);
      setMetrics(m);
      setShipments(s.items);
      setTotalShipments(s.total);
      setOpenTotal(s.open_total);
      setResolvedTotal(s.resolved_total);
      setHasMore(s.has_more);
      if (selectedAwb) {
        const d = await fetchShipmentDetail(selectedAwb);
        setDetail(d);
      }
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load data");
    } finally {
      setLoadingList(false);
    }
  }, [bucket, reasonFilter, stateFilter, ownerFilter, search, selectedAwb, offset]);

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

  const handleSync = async () => {
    setBusy(true);
    try {
      await pollNdrs();
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Sync failed");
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

  const handleSendCustomer = async (text: string) => {
    if (!detail?.conversation) return;
    const optimisticMsg = {
      id: `temp-${Date.now()}`,
      direction: "inbound" as const,
      sender: "customer" as const,
      text,
      created_at: new Date().toISOString(),
    };
    setDetail((prev) =>
      prev ? { ...prev, messages: [...prev.messages, optimisticMsg] } : prev
    );
    setBusy(true);
    setBotTyping(true);
    try {
      await sendCustomerMessage(detail.conversation.id, text);
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Send failed");
    } finally {
      setBotTyping(false);
      setBusy(false);
    }
  };

  const handleSendHuman = async (text: string) => {
    if (!detail?.conversation) return;
    const optimisticMsg = {
      id: `temp-${Date.now()}`,
      direction: "outbound" as const,
      sender: "human" as const,
      text,
      created_at: new Date().toISOString(),
    };
    setDetail((prev) =>
      prev ? { ...prev, messages: [...prev.messages, optimisticMsg] } : prev
    );
    setBusy(true);
    try {
      await sendHumanMessage(detail.conversation.id, text);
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
    <div className="flex h-screen flex-col overflow-hidden bg-neutral-50 text-neutral-900">
      <Header tab={tab} onTabChange={setTab} onSync={handleSync} busy={busy} />
      <MetricsStrip metrics={metrics} />

      {error && (
        <div className="flex shrink-0 items-center justify-between border-b border-red-200 bg-red-50 px-5 py-2 text-xs text-red-700">
          <span>{error}</span>
          <button onClick={() => setError(null)} className="font-medium underline">
            Dismiss
          </button>
        </div>
      )}

      {tab === "brands" ? (
        <BrandsView brands={brands} />
      ) : (
        <div className="flex min-h-0 flex-1 flex-col lg:flex-row">
          <ShipmentInbox
            shipments={shipments}
            loading={loadingList}
            bucket={bucket}
            openTotal={openTotal}
            resolvedTotal={resolvedTotal}
            onBucketChange={(b) => {
              setOffset(0);
              setBucket(b);
            }}
            total={totalShipments}
            offset={offset}
            pageSize={PAGE_SIZE}
            hasMore={hasMore}
            onPrevPage={() => setOffset((o) => Math.max(0, o - PAGE_SIZE))}
            onNextPage={() => setOffset((o) => o + PAGE_SIZE)}
            selectedAwb={selectedAwb}
            onSelect={handleSelectAwb}
            search={search}
            onSearchChange={(v) => {
              setOffset(0);
              setSearch(v);
            }}
            reasonFilter={reasonFilter}
            onReasonChange={(v) => {
              setOffset(0);
              setReasonFilter(v);
            }}
            stateFilter={stateFilter}
            onStateChange={(v) => {
              setOffset(0);
              setStateFilter(v);
            }}
            ownerFilter={ownerFilter}
            onOwnerChange={(v) => {
              setOffset(0);
              setOwnerFilter(v);
            }}
          />

          <ChatWorkspace
            detail={detail}
            busy={busy}
            botTyping={botTyping}
            timelineOpen={timelineOpen}
            onToggleTimeline={() => setTimelineOpen((v) => !v)}
            onStartChat={handleStartChat}
            onToggleOwner={handleToggleOwner}
            onSendCustomer={handleSendCustomer}
            onSendHuman={handleSendHuman}
          />

          {detail && timelineOpen && (
            <TimelineDrawer
              timeline={detail.timeline}
              operations={detail.operations}
              contextSummary={detail.conversation?.context_summary}
              onClose={() => setTimelineOpen(false)}
            />
          )}
        </div>
      )}
    </div>
  );
}
