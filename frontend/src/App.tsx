import { useCallback, useEffect, useState } from "react";
import { AlertTriangle, Bell, Bot, CalendarCheck, Database, FileText, FlaskConical, Monitor, X } from "lucide-react";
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
import { Header } from "./components/Header";
import { IncidentDrawer } from "./components/IncidentDrawer";
import { KpiStrip } from "./components/KpiStrip";
import { MonitorView } from "./components/MonitorView";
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

type TabId = "monitor" | "incidents" | "evidence" | "visits" | "reports" | "lab" | "analyst";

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
  const [evidenceMode, setEvidenceMode] = useState<"frames" | "events" | "entries">("frames");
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
  const [dismissedToastIds, setDismissedToastIds] = useState<Set<number>>(() => new Set());
  const [analystMemory, setAnalystMemory] = useState<
    Record<string, { summary: AnalystAnswer | null; messages: AnalystAnswer[]; priorId?: string }>
  >({});

  const [incBundle, setIncBundle] = useState<IncidentBundle | null>(null);
  const [incLoading, setIncLoading] = useState(false);
  const [incAcking, setIncAcking] = useState(false);
  const [incError, setIncError] = useState<string | null>(null);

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
    setSnapshot(snap);
    setIncidents(incRes.items);
    setEvents(evRes.items);
    setVisits(visRes.items);
    setCoverage(covRes);
    setRuns(runRes.items);
    setNotifications(notifRes.items);
    setUnreadNotifs(notifRes.unread);
    const newestUnread = notifRes.items.find(
      (n) => !n.read_flag && n.channel === "dashboard_toast" && !dismissedToastIds.has(n.id)
    );
    if (newestUnread) {
      setToast(newestUnread);
    } else {
      setToast(null);
    }
  }, [dismissedToastIds]);

  // Auto-dismiss alert toast after 6 seconds
  useEffect(() => {
    if (!toast) return;
    const t = window.setTimeout(() => {
      setDismissedToastIds((prev) => new Set(prev).add(toast.id));
      setToast(null);
    }, 6000);
    return () => window.clearTimeout(t);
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
          setRunId(runRes.items[0].run_id);
        } else {
          const created = await createRun({ template_id: "warehouse_day", seed: 17 });
          if (cancelled) return;
          setRunId(created.run_id);
          await refreshRunData(created.run_id);
        }
      } catch (e) {
        if (!cancelled) setBootError(e instanceof Error ? e.message : "Failed to initialize SkyeWatch.");
      }
    }
    init();
    return () => {
      cancelled = true;
    };
  }, [refreshRunData]);

  // Refresh data when active runId changes
  useEffect(() => {
    if (!runId) return;
    refreshRunData(runId).catch((e) => setBootError(e instanceof Error ? e.message : "Failed to load run"));
  }, [runId, refreshRunData]);

  // SSE subscription with automatic refresh
  useEffect(() => {
    if (!runId) return;
    const es = new EventSource(`/api/v1/runs/${runId}/updates`, { withCredentials: true });
    es.onopen = () => setSseConnected(true);
    es.onerror = () => setSseConnected(false);
    es.addEventListener("changed", () => {
      refreshRunData(runId).catch(() => {});
    });
    return () => {
      es.close();
      setSseConnected(false);
    };
  }, [runId, refreshRunData]);

  async function handlePlay() {
    if (!runId) return;
    setBusy(true);
    try {
      await controlRun(runId, "play");
      await refreshRunData(runId);
    } finally {
      setBusy(false);
    }
  }

  async function handlePause() {
    if (!runId) return;
    setBusy(true);
    try {
      await controlRun(runId, "pause");
      await refreshRunData(runId);
    } finally {
      setBusy(false);
    }
  }

  async function handleReplay() {
    if (!snapshot) return;
    setBusy(true);
    try {
      const res = await createRun({
        template_id: snapshot.template_id,
        parameters: snapshot.parameters || {},
        seed: 17,
      });
      setIncBundle(null);
      setRunId(res.run_id);
      await controlRun(res.run_id, "play");
      await refreshRunData(res.run_id);
    } catch (e) {
      setBootError(e instanceof Error ? e.message : "Failed to replay scenario");
    } finally {
      setBusy(false);
    }
  }

  async function handleStep(n: number) {
    if (!runId) return;
    setBusy(true);
    try {
      await stepRun(runId, n);
      await refreshRunData(runId);
    } finally {
      setBusy(false);
    }
  }

  async function handleSpeed(spd: 1 | 10 | 30) {
    if (!runId) return;
    try {
      await controlRun(runId, "set_speed", spd);
      await refreshRunData(runId);
    } catch {
      // handled on next sync
    }
  }

  async function handleLaunch(templateId: string, params: Record<string, unknown>, autoPlay: boolean) {
    setBusy(true);
    try {
      const res = await createRun({ template_id: templateId, parameters: params, seed: 17 });
      setRunId(res.run_id);
      if (autoPlay) {
        await controlRun(res.run_id, "play");
      }
      await refreshRunData(res.run_id);
      setTab("monitor");
    } catch (e) {
      setBootError(e instanceof Error ? e.message : "Failed to launch scenario");
    } finally {
      setBusy(false);
    }
  }

  async function openIncident(incidentId: string) {
    if (!runId) return;
    setIncLoading(true);
    setIncError(null);
    setIncBundle(null);
    try {
      const b = await fetchIncidentEvidence(runId, incidentId);
      setIncBundle(b);
    } catch (e) {
      setIncError(e instanceof Error ? e.message : "Failed to load evidence");
    } finally {
      setIncLoading(false);
    }
  }

  async function handleAck(incidentId: string, changeId: string) {
    if (!runId) return;
    setIncAcking(true);
    setIncError(null);
    try {
      await acknowledgeIncident(runId, incidentId, changeId);
      const b = await fetchIncidentEvidence(runId, incidentId);
      setIncBundle(b);
      await refreshRunData(runId);
    } catch (e) {
      setIncError(e instanceof Error ? e.message : "Acknowledgement failed");
    } finally {
      setIncAcking(false);
    }
  }

  function handleOpenFrame(frameId: string) {
    setIncBundle(null);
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
    }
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

  const tabs: { id: TabId; label: string; icon: typeof Monitor; badge?: number }[] = [
    { id: "monitor", label: "Monitor", icon: Monitor },
    { id: "incidents", label: "Incident Center", icon: AlertTriangle, badge: snapshot.counts.new_reviews || undefined },
    { id: "evidence", label: "Evidence Explorer", icon: Database },
    { id: "visits", label: "Visits & Policies", icon: CalendarCheck },
    { id: "reports", label: "Daily / Week Report", icon: FileText },
    { id: "lab", label: "Scenario Lab", icon: FlaskConical },
    { id: "analyst", label: "AI Analyst", icon: Bot },
  ];

  return (
    <div className="min-h-screen bg-navy-950 text-slate-100">
      <Header
        snapshot={snapshot}
        runs={runs}
        sseConnected={sseConnected}
        busy={busy}
        onSelectRun={(id) => {
          setRunId(id);
          setIncBundle(null);
        }}
        onPlay={handlePlay}
        onPause={handlePause}
        onReplay={handleReplay}
        onStep={handleStep}
        onSpeed={handleSpeed}
        onOpenAnalyst={() => setAnalystDrawerOpen(true)}
      />

      <main id="main-content" className="mx-auto max-w-[1480px] space-y-4 px-4 py-4">
        <KpiStrip
          snapshot={snapshot}
          onJump={(target, filter) => {
            if (target === "evidence") {
              setEvidenceMode(filter === "entries" ? "entries" : "frames");
              setTab("evidence");
            } else {
              setTab("incidents");
            }
          }}
        />

        {/* Navigation tabs */}
        <nav aria-label="Console views" className="flex flex-wrap items-center gap-1.5 border-b border-navy-700/80 pb-2">
          {tabs.map((t) => {
            const Icon = t.icon;
            const active = tab === t.id;
            return (
              <button
                key={t.id}
                type="button"
                onClick={() => setTab(t.id)}
                className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition focus-visible:outline focus-visible:outline-2 focus-visible:outline-cyan-400 ${
                  active
                    ? "bg-cyan-500/20 text-cyan-200 ring-1 ring-cyan-400/50"
                    : "text-slate-400 hover:bg-navy-900 hover:text-slate-100"
                }`}
              >
                <Icon className="h-3.5 w-3.5" aria-hidden="true" />
                {t.label}
                {t.badge !== undefined && (
                  <span className="ml-0.5 rounded-full bg-amber-500/25 px-1.5 py-0.2 text-[10px] font-bold text-amber-200">
                    {t.badge}
                  </span>
                )}
              </button>
            );
          })}
          {coverage && coverage.gaps.length > 0 && (
            <span className="rounded-md border border-amber-500/40 bg-amber-500/10 px-2 py-1 text-[11px] text-amber-200">
              {coverage.gaps.length} feed gap(s) recorded
            </span>
          )}
          <button
            type="button"
            onClick={() => {
              setNotifOpen((v) => !v);
              if (unreadNotifs > 0 && runId) {
                markNotificationsRead(runId).then(() => setUnreadNotifs(0)).catch(() => {});
              }
            }}
            className="sentinel-btn ml-auto py-1 text-xs"
            aria-label="Simulated alert notifications"
          >
            <Bell className="h-3.5 w-3.5 text-amber-300" aria-hidden="true" />
            Alerts outbox
            {unreadNotifs > 0 && (
              <span className="rounded-full bg-rose-500 px-1.5 text-[10px] font-bold text-white">{unreadNotifs}</span>
            )}
          </button>
        </nav>

        {notifOpen && (
          <div className="sentinel-card space-y-2 p-3.5">
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold uppercase tracking-wider text-slate-300">
                Simulated Alert Outbox (Toast / Email / SMS)
              </span>
              <button type="button" onClick={() => setNotifOpen(false)} className="text-xs text-slate-400 hover:text-slate-100">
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
                  <li key={n.id} className="flex items-start justify-between gap-2 rounded border border-navy-700 bg-navy-950 px-3 py-2">
                    <div>
                      <span className="mr-1.5 rounded bg-navy-800 px-1.5 py-0.5 font-mono text-[10px] uppercase text-cyan-300">
                        {n.channel}
                      </span>
                      <span className="font-semibold text-slate-100">{n.title}</span>
                      <span className="ml-1.5 text-slate-400">— {n.message}</span>
                    </div>
                    <button type="button" onClick={() => openIncident(n.incident_id)} className="shrink-0 text-cyan-300 hover:underline">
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
          <div className="sentinel-card overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-navy-700 bg-navy-850 text-[11px] uppercase tracking-wider text-slate-400">
                <tr>
                  <th className="px-4 py-2.5">Rule</th>
                  <th className="px-4 py-2.5">Severity</th>
                  <th className="px-4 py-2.5">Zone</th>
                  <th className="px-4 py-2.5">Reason</th>
                  <th className="px-4 py-2.5">Obs / Review</th>
                  <th className="px-4 py-2.5">Triggered</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-navy-800">
                {incidents.length === 0 ? (
                  <tr>
                    <td colSpan={6} className="px-4 py-10 text-center text-slate-400">
                      No incidents triggered yet. Run or step the simulation to evaluate policies.
                    </td>
                  </tr>
                ) : (
                  incidents.map((inc) => (
                    <tr
                      key={inc.incident_id}
                      onClick={() => openIncident(inc.incident_id)}
                      className="cursor-pointer transition hover:bg-navy-850"
                    >
                      <td className="px-4 py-3">
                        <div className="font-mono font-semibold text-cyan-300">{inc.rule_id}</div>
                        <div className="text-[11px] text-slate-300">{inc.title}</div>
                      </td>
                      <td className="px-4 py-3 uppercase text-amber-200">{inc.current_severity}</td>
                      <td className="px-4 py-3 text-slate-300">{inc.zone_name || "Device / Link"}</td>
                      <td className="px-4 py-3 text-slate-200">{inc.reason}</td>
                      <td className="px-4 py-3 capitalize">
                        <div className="text-slate-200">{inc.observation_state}</div>
                        <div className={inc.review_state === "acknowledged" ? "text-emerald-300" : "text-amber-300"}>
                          {inc.review_state}
                        </div>
                      </td>
                      <td className="px-4 py-3 tabular text-slate-400">{inc.first_triggered_at_local}</td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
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
          <ScenarioLabView
            templates={catalog.templates}
            busy={busy}
            onLaunch={handleLaunch}
          />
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
        onClose={() => {
          setIncBundle(null);
          setIncError(null);
        }}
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
      {toast && !analystDrawerOpen && !incBundle && (
        <div
          role="alert"
          className="fixed bottom-4 left-4 z-40 max-w-sm rounded-xl border border-rose-500/60 bg-navy-900 p-3.5 shadow-2xl"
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
                setDismissedToastIds((prev) => new Set(prev).add(toast.id));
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
