import { CalendarCheck, Shield } from "lucide-react";
import type { PolicyRule, VisitItem } from "../types";

interface Props {
  visits: VisitItem[];
  policies: PolicyRule[];
  policyVersion: string;
}

export function VisitsPoliciesView({ visits, policies, policyVersion }: Props) {
  return (
    <div className="space-y-5">
      <section className="sentinel-card overflow-hidden">
        <div className="flex items-center justify-between border-b border-navy-700 bg-navy-850 px-4 py-3">
          <div className="flex items-center gap-2">
            <CalendarCheck className="h-4 w-4 text-cyan-300" aria-hidden="true" />
            <h2 className="text-sm font-semibold text-slate-100">Scheduled Visits & Gate Bindings</h2>
          </div>
          <span className="text-xs text-slate-400">15-minute departure allowance after window end</span>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-navy-700 bg-navy-900 text-[11px] uppercase tracking-wider text-slate-400">
              <tr>
                <th className="px-4 py-2.5">Visit ID</th>
                <th className="px-4 py-2.5">Purpose</th>
                <th className="px-4 py-2.5">Window</th>
                <th className="px-4 py-2.5">Approved Zones</th>
                <th className="px-4 py-2.5">Status</th>
                <th className="px-4 py-2.5">Gate Facts</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-navy-800">
              {visits.map((v) => (
                <tr key={v.visit_id}>
                  <td className="px-4 py-2.5 font-mono font-semibold text-cyan-300">{v.visit_id}</td>
                  <td className="px-4 py-2.5 text-slate-100">{v.purpose} ({v.subject_kind})</td>
                  <td className="px-4 py-2.5 tabular text-slate-300">
                    {v.start_local.slice(11, 16)}–{v.end_local.slice(11, 16)} IST
                    <div className="text-[10px] text-slate-500">Grace until {v.grace_end_local.slice(11, 16)}</div>
                  </td>
                  <td className="px-4 py-2.5 font-mono text-slate-200">{v.approved_zones.join(", ")}</td>
                  <td className="px-4 py-2.5">
                    <span
                      className={`rounded px-2 py-0.5 text-[10px] font-medium capitalize ${
                        v.status === "checked_in"
                          ? "bg-emerald-500/20 text-emerald-300"
                          : "bg-navy-800 text-slate-300"
                      }`}
                    >
                      {v.status.replace("_", " ")}
                    </span>
                  </td>
                  <td className="px-4 py-2.5 text-slate-400">
                    {v.facts.length === 0 ? "No check-in recorded" : v.facts.map((f) => `${f.kind} (${f.at_local.slice(11, 19)})`).join(", ")}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="sentinel-card overflow-hidden">
        <div className="flex items-center justify-between border-b border-navy-700 bg-navy-850 px-4 py-3">
          <div className="flex items-center gap-2">
            <Shield className="h-4 w-4 text-cyan-300" aria-hidden="true" />
            <h2 className="text-sm font-semibold text-slate-100">Deterministic Policy Engine</h2>
          </div>
          <span className="rounded border border-cyan-500/40 bg-cyan-500/10 px-2 py-0.5 font-mono text-xs text-cyan-300">
            {policyVersion} ({policies.length} rules)
          </span>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-navy-700 bg-navy-900 text-[11px] uppercase tracking-wider text-slate-400">
              <tr>
                <th className="px-4 py-2.5">Rule</th>
                <th className="px-4 py-2.5">Category / Severity</th>
                <th className="px-4 py-2.5">Trigger Condition</th>
                <th className="px-4 py-2.5">Minimum Recommendation</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-navy-800">
              {policies.map((p) => (
                <tr key={p.rule_id}>
                  <td className="px-4 py-2.5">
                    <div className="font-mono font-semibold text-cyan-300">{p.rule_id}</div>
                    <div className="text-[11px] text-slate-300">{p.title}</div>
                  </td>
                  <td className="px-4 py-2.5">
                    <span className="capitalize text-slate-200">{p.category}</span>
                    <div className="text-[10px] uppercase text-amber-300">{p.severity}</div>
                  </td>
                  <td className="px-4 py-2.5 text-slate-300">{p.condition}</td>
                  <td className="px-4 py-2.5 text-slate-400">{p.recommendation}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
