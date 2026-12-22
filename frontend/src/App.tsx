import { useCallback, useEffect, useRef, useState } from "react";
import { AlertTriangle, X } from "lucide-react";
import {
  acknowledgeIncident,
  bootstrapSession,
  controlRun,
  createRun,
  fetchCatalog,
  fetchCoverage,
  fetchEvents,
  fetchIncidentEvidence,
  fetchIncidents,
  fetchNotifications,
  fetchRuns,
  fetchSnapshot,
  fetchVisits,
  markNotificationsRead,
  stepRun,
} from "./api";
import { AnalystPanel } from "./components/AnalystPanel";
import { EvidenceView } from "./components/EvidenceView";
import { Header, type TabId } from "./components/Header";
import { IncidentDrawer } from "./components/IncidentDrawer";
import { KpiStrip } from "./components/KpiStrip";
import { MonitorView, IncidentList } from "./components/MonitorView";
import { ReportsView } from "./components/ReportsView";
import { ScenarioLabView } from "./components/ScenarioLabView";
import { VisitsPoliciesView } from "./components/VisitsPoliciesView";
import type {
  AnalystAnswer,
  Catalog,
  CoverageInfo,
  EventItem,
  IncidentBundle,
  IncidentItem,
  NotificationItem,
  RunListItem,
  RunSnapshot,
  VisitItem,
} from "./types";

type IncidentFilter = "all" | "active" | "new" | "unobserved";

export default function App() {
  const [catalog, setCatalog] = useState<Catalog | null>(null);
  const [runs, setRuns] = useState<RunListItem[]>([]);
  const [runId, setRunId] = useState<string | null>(null);
  const [snapshot, setSnapshot] = useState<RunSnapshot | null>(null);
  const [incidents, setIncidents] = useState<IncidentItem[]>([]);
  const [events, setEvents] = useState<EventItem[]>([]);
  const [visits, setVisits] = useState<VisitItem[]>([]);
  const [coverage, setCoverage] = useState<CoverageInfo | null>(null);
  const [tab, setTab] = useState<TabId>("monitor");
  const [incidentFilter, setIncidentFilter] = useState<IncidentFilter>("all");
  const [evidenceMode, setEvidenceMode] = useState<"frames" | "events" | "entries" | "tracks">("frames");
  const [evidenceZone, setEvidenceZone] = useState<string>("");
  const [inspectFrameId, setInspectFrameId] = useState<string | null>(null);

  const [sseConnected, setSseConnected] = useState(false);
  const [busy, setBusy] = useState(false);
  const [bootError, setBootError] = useState<string | null>(null);
  const [analystDrawerOpen, setAnalystDrawerOpen] = useState(false);
  const [notifications, setNotifications] = useState<NotificationItem[]>([]);
  const [unreadNotifs, setUnreadNotifs] = useState(0);
  const [notifOpen, setNotifOpen] = useState(false);
  const [toast, setToast] = useState<NotificationItem | null>(null);
  const shownToasts = useRef(new Set<number>());
  const activeRun = useRef<string | null>(null);
  const revision = useRef(-1);
  const detailRequest = useRef(0);
  const [actionError, setActionError] = useState<string | null>(null);
  const [analystMemory, setAnalystMemory] = useState<
    Record<string, { summary: AnalystAnswer | null; messages: AnalystAnswer[]; priorId?: string }>
  >({});

  const [incBundle, setIncBundle] = useState<IncidentBundle | null>(null);
  const [incLoading, setIncLoading] = useState(false);
  const [incAcking, setIncAcking] = useState(false);
  const [incError, setIncError] = useState<string | null>(null);

  const selectRun = useCallback((id: string) => {
    if (activeRun.current === id) return;
    activeRun.current = id;
    revision.current = -1;
    detailRequest.current++;
    setRunId(id);
    setSnapshot(null);
    setIncBundle(null);
    setIncLoading(false);
    setIncError(null);
    setInspectFrameId(null);
    setEvidenceZone("");
    setEvidenceMode("frames");
    setIncidentFilter("all");
    setToast(null);
    setNotifOpen(false);
    setAnalystDrawerOpen(false);
    setActionError(null);
  }, []);

  const refreshRunData = useCallback(async (id: string) => {
    const [snap, incRes, evRes, visRes, covRes, runRes, notifRes] = await Promise.all([
      fetchSnapshot(id),
      fetchIncidents(id),
      fetchEvents(id, { limit: 40 }),
      fetchVisits(id),
      fetchCoverage(id),
      fetchRuns(),
      fetchNotifications(id),
    ]);
    if (activeRun.current !== id || snap.revision < revision.current) return;
    revision.current = snap.revision;
    setSnapshot(snap);
    setIncidents(incRes.items);
    setEvents(evRes.items);
    setVisits(visRes.items);
    setCoverage(covRes);
    setRuns(runRes.items);
    setNotifications(notifRes.items);
    setUnreadNotifs(notifRes.unread);
    const newest = notifRes.items.find((n) => n.channel === "dashboard_toast" && !n.read_flag);
    if (newest && !shownToasts.current.has(newest.id)) {
      shownToasts.current.add(newest.id);
      setToast(newest);
    }
  }, []);

  useEffect(() => {
    if (!toast) return;
    const timer = window.setTimeout(() => setToast(null), 6000);
    return () => window.clearTimeout(timer);
  }, [toast]);

  // Bootstrap anonymous guest session & default run
  useEffect(() => {
    let cancelled = false;
    async function init() {
      try {
        await bootstrapSession();
        const [cat, runRes] = await Promise.all([fetchCatalog(), fetchRuns()]);
        if (cancelled) return;
        setCatalog(cat);
        if (runRes.items.length > 0) {
          setRuns(runRes.items);
          selectRun(runRes.items[0].run_id);
        } else {
          const created = await createRun({ template_id: "warehouse_day", seed: 17 });
          if (cancelled) return;
          selectRun(created.run_id);
        }
      } catch (e) {
        if (!cancelled) setBootError(e instanceof Error ? e.message : "Failed to initialize SkyeWatch.");
      }
    }
    init();
    return () => {
      cancelled = true;
    };
  }, [selectRun]);

  // One in-flight refresh per subscription. Coalesce bursts and always fetch
  // after a reconnect, since missed SSE messages are not replayed by the API.
  useEffect(() => {
    if (!runId) return;
    let stopped = false;
    let fetching = false;
    let pending = false;
    let timer: number | undefined;
    const stream = new EventSource(`/api/v1/runs/${runId}/updates`);
    async function sync() {
      if (stopped || !runId) return;
      if (fetching) {
        pending = true;
        return;
      }
      fetching = true;
      try {
        await refreshRunData(runId);
      } catch (e) {
        if (!stopped && revision.current === -1)
          setBootError(e instanceof Error ? e.message : "Failed to load run");
        else if (!stopped)
          setActionError("Could not refresh this run. Displaying the last available records.");
      } finally {
        fetching = false;
        if (pending && !stopped) {
          pending = false;
          schedule();
        }
      }
    }
    function schedule() {
      if (timer == null)
        timer = window.setTimeout(() => {
          timer = undefined;
          sync();
        }, 250);
    }
    stream.onopen = () => {
      setSseConnected(true);
      sync();
    };
    stream.onerror = () => setSseConnected(false);
    stream.addEventListener("changed", (event) => {
      if (Number(event.lastEventId) > revision.current) schedule();
    });
    const poll = window.setInterval(() => {
      if (!document.hidden && stream.readyState !== EventSource.OPEN) sync();
    }, 2000);
    window.addEventListener("focus", sync);
    sync();
    return () => {
      stopped = true;
      stream.close();
      window.clearInterval(poll);
      window.clearTimeout(timer);
      window.removeEventListener("focus", sync);
      setSseConnected(false);
    };
  }, [runId, refreshRunData]);

  async function command(fn: () => Promise<unknown>) {
    if (!runId || busy) return;
    setBusy(true);
    setActionError(null);
    try {
      await fn();
      if (activeRun.current === runId) await refreshRunData(runId);
    } catch (e) {
      setActionError(e instanceof Error ? e.message : "Unable to complete the action.");
    } finally {
      setBusy(false);
    }
  }

  async function advance(steps: number) {
    if (!runId) return;
    while (steps > 0) {
      const { processed } = await stepRun(runId, Math.min(steps, 100));
      if (!processed) break;
      steps -= processed;
    }
  }

  async function handleLaunch(templateId: string, params: Record<string, unknown>, autoPlay: boolean) {
    await command(async () => {
      const mode = catalog?.templates.find((t) => t.template_id === templateId)?.mode ?? "simulation";
      const res = await createRun({ template_id: templateId, parameters: params, mode, seed: 17 });
      selectRun(res.run_id);
      setTab("monitor");
      if (autoPlay) await controlRun(res.run_id, "play");
    });
  }

  function closeIncident() {
    detailRequest.current++;
    setIncBundle(null);
    setIncError(null);
    setIncLoading(false);
  }

  async function openIncident(incidentId: string) {
    if (!runId) return;
    const request = ++detailRequest.current;
    setIncLoading(true);
    setIncError(null);
    setIncBundle(null);
    try {
      const b = await fetchIncidentEvidence(runId, incidentId);
      if (request === detailRequest.current) setIncBundle(b);
    } catch (e) {
      if (request === detailRequest.current)
        setIncError(e instanceof Error ? e.message : "Failed to load evidence");
    } finally {
      if (request === detailRequest.current) setIncLoading(false);
    }
  }

  async function handleAck(incidentId: string, changeId: string) {
    if (!runId) return;
    const request = detailRequest.current;
    setIncAcking(true);
    setIncError(null);
    try {
      await acknowledgeIncident(runId, incidentId, changeId);
      const b = await fetchIncidentEvidence(runId, incidentId);
      if (request === detailRequest.current) setIncBundle(b);
      await refreshRunData(runId);
    } catch (e) {
      if (request === detailRequest.current)
        setIncError(e instanceof Error ? e.message : "Acknowledgement failed");
    } finally {
      setIncAcking(false);
    }
  }

  function handleOpenFrame(frameId: string) {
    closeIncident();
    setAnalystDrawerOpen(false);
    setEvidenceMode("frames");
    setInspectFrameId(frameId);
    setTab("evidence");
  }

  const curAnalyst = (runId && analystMemory[runId]) || { summary: null, messages: [], priorId: undefined };
  const updateAnalyst = (
    updater: (prev: { summary: AnalystAnswer | null; messages: AnalystAnswer[]; priorId?: string }) => {
      summary: AnalystAnswer | null;
      messages: AnalystAnswer[];
      priorId?: string;
    },
  ) => {
    if (!runId) return;
    setAnalystMemory((all) => {
      const prev = all[runId] || { summary: null, messages: [], priorId: undefined };
      return { ...all, [runId]: updater(prev) };
    });
  };

  if (bootError) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-navy-950 p-6">
        <div className="sentinel-card max-w-md space-y-3 p-6 text-center">
          <AlertTriangle className="mx-auto h-8 w-8 text-amber-400" />
          <h1 className="text-base font-semibold text-slate-100">SkyeWatch connection issue</h1>
          <p className="text-xs text-slate-400">{bootError}</p>
          <button type="button" onClick={() => window.location.reload()} className="sentinel-btn-primary">
            Reload console
          </button>
        </div>
      </div>
    );
  }

  if (!catalog || !snapshot || !runId) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-navy-950 text-sm text-slate-400">
        Initializing Atlas Logistics Hub workspace…
      </div>
    );
  }

  function navigate(next: TabId) {
    setNotifOpen(false);
    if (next === "incidents") setIncidentFilter("all");
    if (next === "evidence") {
      setEvidenceMode("frames");
      setEvidenceZone("");
    }
    setTab(next);
  }

  const filtered = incidents.filter(
    (i) =>
      incidentFilter === "all" ||
      (incidentFilter === "new" ? i.review_state === "new" : i.observation_state === incidentFilter),
  );

  return (
    <div className="min-h-screen bg-navy-950 pb-8 text-slate-100">
      <Header
        snapshot={snapshot}
        runs={runs}
        templates={catalog.templates}
        tab={tab}
        onNavigate={navigate}
        sseConnected={sseConnected}
        busy={busy}
        onSelectRun={selectRun}
        onPlay={() => command(() => controlRun(runId, "play"))}
        onPause={() => command(() => controlRun(runId, "pause"))}
        onReplay={() => handleLaunch(snapshot.template_id, snapshot.parameters, true)}
        onStep={(n) => command(() => advance(n))}
        onSpeed={(speed) => command(() => controlRun(runId, "set_speed", speed))}
        onOpenAnalyst={() => setAnalystDrawerOpen(true)}
        unread={unreadNotifs}
        outboxOpen={notifOpen}
        onOutbox={() => {
          setNotifOpen(!notifOpen);
          if (!notifOpen) {
            setToast(null);
            if (unreadNotifs)
              markNotificationsRead(runId)
                .then(() => {
                  if (activeRun.current === runId) setUnreadNotifs(0);
                })
                .catch(() => setActionError("Could not mark notifications as read."));
          }
        }}
      />
      <main id="main-content" className="shell space-y-4 xl:space-y-5">
        {actionError && (
          <div
            role="alert"
            className="flex items-center justify-between gap-2 rounded-lg border border-amber-500/30 bg-amber-500/10 px-4 py-2 text-sm text-amber-200"
          >
            {actionError}
            <button className="icon-button" onClick={() => setActionError(null)} aria-label="Dismiss error">
              <X size={16} />
            </button>
          </div>
        )}
        {tab === "monitor" && (
          <KpiStrip
            snapshot={snapshot}
            onJump={(metric) => {
              if (metric === "frames" || metric === "tracks") {
                setEvidenceZone("");
                setEvidenceMode(metric);
                setTab("evidence");
              } else {
                setIncidentFilter(metric);
                setTab("incidents");
              }
            }}
          />
        )}

        {notifOpen && (
          <div className="sentinel-card space-y-2 p-3.5">
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold uppercase tracking-wider text-slate-300">
                Simulated Alert Outbox (Toast / Email / SMS)
              </span>
              <button
                type="button"
                onClick={() => setNotifOpen(false)}
                className="text-xs text-slate-400 hover:text-slate-100"
              >
                Close
              </button>
            </div>
            <p className="text-[11px] text-slate-400">
              Simulated delivery channels only — no real SMS or emails are sent in this prototype.
            </p>
            {notifications.length === 0 ? (
              <p className="text-xs text-slate-400">No alert notifications queued yet.</p>
            ) : (
              <ul className="max-h-48 space-y-1.5 overflow-y-auto text-xs">
                {notifications.slice(0, 20).map((n) => (
                  <li
                    key={n.id}
                    className="flex items-start justify-between gap-2 rounded border border-navy-700 bg-navy-950 px-3 py-2"
                  >
                    <div>
                      <span className="mr-1.5 rounded bg-navy-800 px-1.5 py-0.5 font-mono text-[10px] uppercase text-cyan-300">
                        {n.channel}
                      </span>
                      <span className="font-semibold text-slate-100">{n.title}</span>
                      <span className="ml-1.5 text-slate-400">— {n.message}</span>
                    </div>
                    <button
                      type="button"
                      onClick={() => openIncident(n.incident_id)}
                      className="shrink-0 text-cyan-300 hover:underline"
                    >
                      Open
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </div>
        )}

        {tab === "monitor" && (
          <MonitorView
            snapshot={snapshot}
            key={runId}
            coverage={coverage}
            onViewIncidents={() => navigate("incidents")}
            onViewEvents={() => {
              setEvidenceMode("events");
              setEvidenceZone("");
              setTab("evidence");
            }}
            zones={catalog.zones}
            incidents={incidents}
            events={events}
            onOpenIncident={openIncident}
            onOpenFrame={handleOpenFrame}
            onSelectZone={(z) => {
              setEvidenceZone(z);
              setEvidenceMode("frames");
              setTab("evidence");
            }}
          />
        )}

        {tab === "incidents" && (
          <section className="sentinel-card">
            <div className="panel-title">
              <h2>
                <AlertTriangle /> Incident queue · {filtered.length}
              </h2>
              <div className="segments flex-wrap" role="group" aria-label="Filter incidents">
                {(["all", "active", "new", "unobserved"] as const).map((filter) => (
                  <button
                    key={filter}
                    aria-pressed={incidentFilter === filter}
                    onClick={() => setIncidentFilter(filter)}
                  >
                    {filter === "new" ? "New reviews" : filter}
                  </button>
                ))}
              </div>
            </div>
            {filtered.length ? (
              <IncidentList items={filtered} onOpen={openIncident} />
            ) : (
              <p className="p-10 text-center text-sm text-slate-400">
                {incidents.length ? "No incidents match this filter." : "No incidents recorded in this run."}
              </p>
            )}
          </section>
        )}

        {tab === "evidence" && (
          <EvidenceView
            runId={runId}
            revision={snapshot.revision}
            zones={catalog.zones}
            initialMode={evidenceMode}
            initialZone={evidenceZone}
            inspectFrameId={inspectFrameId}
            onClearInspect={() => setInspectFrameId(null)}
          />
        )}

        {tab === "visits" && (
          <VisitsPoliciesView
            visits={visits}
            policies={catalog.policies}
            policyVersion={catalog.policy_version}
          />
        )}

        {tab === "reports" && (
          <ReportsView
            runId={runId}
            revision={snapshot.revision}
            onOpenIncident={openIncident}
            onOpenFrame={handleOpenFrame}
          />
        )}

        {tab === "lab" && (
          <ScenarioLabView templates={catalog.templates} busy={busy} onLaunch={handleLaunch} />
        )}

        {tab === "analyst" && (
          <AnalystPanel
            runId={runId}
            analystMode={catalog.features.analyst_mode}
            analystModel={catalog.features.analyst_model}
            summary={curAnalyst.summary}
            messages={curAnalyst.messages}
            priorId={curAnalyst.priorId}
            onSummaryChange={(s) => updateAnalyst((p) => ({ ...p, summary: s }))}
            onMessagesChange={(fn) => updateAnalyst((p) => ({ ...p, messages: fn(p.messages) }))}
            onPriorIdChange={(id) => updateAnalyst((p) => ({ ...p, priorId: id }))}
            onOpenIncident={openIncident}
            onOpenFrame={handleOpenFrame}
          />
        )}
      </main>

      <IncidentDrawer
        bundle={incBundle}
        loading={incLoading}
        acking={incAcking}
        error={incError}
        onClose={closeIncident}
        onAcknowledge={handleAck}
        onOpenFrame={handleOpenFrame}
      />

      {analystDrawerOpen && (
        <AnalystPanel
          runId={runId}
          analystMode={catalog.features.analyst_mode}
          analystModel={catalog.features.analyst_model}
          summary={curAnalyst.summary}
          messages={curAnalyst.messages}
          priorId={curAnalyst.priorId}
          onSummaryChange={(s) => updateAnalyst((p) => ({ ...p, summary: s }))}
          onMessagesChange={(fn) => updateAnalyst((p) => ({ ...p, messages: fn(p.messages) }))}
          onPriorIdChange={(id) => updateAnalyst((p) => ({ ...p, priorId: id }))}
          isDrawer
          onClose={() => setAnalystDrawerOpen(false)}
          onOpenIncident={(id) => {
            setAnalystDrawerOpen(false);
            openIncident(id);
          }}
          onOpenFrame={handleOpenFrame}
        />
      )}
      {toast && !notifOpen && !analystDrawerOpen && !incBundle && !incLoading && !inspectFrameId && (
        <div
          role="alert"
          className="fixed bottom-4 left-4 right-4 z-40 max-w-sm rounded-xl border border-rose-500/60 bg-navy-900 p-3.5 shadow-2xl"
        >
          <div className="flex items-start justify-between gap-2">
            <div>
              <div className="text-[10px] font-bold uppercase tracking-wider text-rose-300">
                Simulated alert · {toast.severity}
              </div>
              <div className="text-sm font-semibold text-slate-50">{toast.title}</div>
              <p className="mt-0.5 text-xs text-slate-300">{toast.message}</p>
            </div>
            <button
              type="button"
              onClick={() => {
                setToast(null);
              }}
              className="rounded p-0.5 text-slate-400 hover:bg-navy-800 hover:text-slate-100"
              aria-label="Dismiss toast"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
