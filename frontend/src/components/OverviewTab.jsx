import React from "react";
import { Activity, Globe, Layers, ShieldAlert } from "lucide-react";

function StatCard({ title, value, subtitle, icon: Icon, accent = "emerald" }) {
  const accentMap = {
    emerald: "text-emerald-400 bg-emerald-500/10 border-emerald-500/20",
    sky: "text-sky-400 bg-sky-500/10 border-sky-500/20",
    amber: "text-amber-400 bg-amber-500/10 border-amber-500/20",
    rose: "text-rose-400 bg-rose-500/10 border-rose-500/20",
  };
  return (
    <div className="bg-slate-900 border border-slate-800 rounded-2xl p-5">
      <div className="flex items-start justify-between">
        <div>
          <p className="text-xs font-medium uppercase tracking-wider text-slate-400">
            {title}
          </p>
          <p className="text-3xl font-bold text-white mt-2">{value}</p>
          <p className="text-xs text-slate-400 mt-1">{subtitle}</p>
        </div>
        <div className={`p-2.5 rounded-xl border ${accentMap[accent]}`}>
          <Icon className="w-5 h-5" />
        </div>
      </div>
    </div>
  );
}

export default function OverviewTab({ summary, analytics, onRefresh }) {
  if (!summary || !analytics) {
    return (
      <div className="text-slate-400 text-sm py-12 text-center">
        Loading analytics...
      </div>
    );
  }

  const maxDaily = Math.max(
    1,
    ...analytics.submissions_over_time.map((d) => d.count)
  );
  const maxGeo = Math.max(1, ...analytics.geo_breakdown.map((g) => g.count));

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-xl font-bold text-white">Platform Overview</h2>
          <p className="text-sm text-slate-400">
            Real-time multi-tenant lead capture, geo enrichment, and abuse protection metrics.
          </p>
        </div>
        <button
          type="button"
          onClick={onRefresh}
          className="px-3.5 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-xs font-medium text-slate-200 transition"
        >
          Refresh Metrics
        </button>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard
          title="Total Leads"
          value={summary.total_submissions}
          subtitle={`${summary.submissions_last_24h} in last 24h · ${summary.submissions_last_7d} in 7d`}
          icon={Activity}
          accent="emerald"
        />
        <StatCard
          title="Active Widgets"
          value={`${summary.active_widgets} / ${summary.total_widgets}`}
          subtitle="Embeddable forms & popovers"
          icon={Layers}
          accent="sky"
        />
        <StatCard
          title="Geo Enrichment"
          value={`${summary.geo_enrichment_rate}%`}
          subtitle={`${summary.geo_enriched_count} enriched submissions`}
          icon={Globe}
          accent="emerald"
        />
        <StatCard
          title="Spam & Alerts"
          value={summary.spam_blocked_total}
          subtitle={`${summary.failed_jobs_count} permanent job failure(s)`}
          icon={ShieldAlert}
          accent={summary.failed_jobs_count > 0 ? "rose" : "amber"}
        />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 bg-slate-900 border border-slate-800 rounded-2xl p-5">
          <h3 className="text-sm font-semibold text-white mb-4">
            Submissions Over Last 14 Days
          </h3>
          <div className="h-48 flex items-end gap-2 pt-4">
            {analytics.submissions_over_time.map((point) => {
              const pct = Math.max(4, Math.round((point.count / maxDaily) * 100));
              return (
                <div
                  key={point.date}
                  className="flex-1 flex flex-col items-center gap-1.5 group"
                >
                  <span className="text-[10px] text-slate-400 opacity-0 group-hover:opacity-100 transition">
                    {point.count}
                  </span>
                  <div className="w-full bg-slate-950 rounded-t-md h-36 flex items-end overflow-hidden border border-slate-800/60">
                    <div
                      style={{ height: `${point.count === 0 ? 0 : pct}%` }}
                      className="w-full bg-emerald-500/80 group-hover:bg-emerald-400 transition-all rounded-t-md"
                    />
                  </div>
                  <span className="text-[10px] text-slate-500">
                    {point.date.slice(5)}
                  </span>
                </div>
              );
            })}
          </div>
        </div>

        <div className="bg-slate-900 border border-slate-800 rounded-2xl p-5">
          <h3 className="text-sm font-semibold text-white mb-4">
            Geo Breakdown
          </h3>
          {analytics.geo_breakdown.length === 0 ? (
            <p className="text-xs text-slate-500">No submissions recorded yet.</p>
          ) : (
            <div className="space-y-3">
              {analytics.geo_breakdown.map((item) => (
                <div key={item.country}>
                  <div className="flex justify-between text-xs mb-1">
                    <span className="text-slate-200 font-medium">
                      {item.country}{" "}
                      {item.country_code ? `(${item.country_code})` : ""}
                    </span>
                    <span className="text-slate-400">{item.count}</span>
                  </div>
                  <div className="h-2 bg-slate-950 rounded-full overflow-hidden">
                    <div
                      className="h-full bg-sky-500 rounded-full"
                      style={{
                        width: `${Math.round((item.count / maxGeo) * 100)}%`,
                      }}
                    />
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      <div className="bg-slate-900 border border-slate-800 rounded-2xl p-5">
        <h3 className="text-sm font-semibold text-white mb-4">
          Per-Widget Performance
        </h3>
        {analytics.per_widget_stats.length === 0 ? (
          <p className="text-xs text-slate-500">Create a widget to view stats.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="text-xs text-slate-400 border-b border-slate-800">
                <tr>
                  <th className="pb-2.5 font-medium">Widget</th>
                  <th className="pb-2.5 font-medium">Public ID</th>
                  <th className="pb-2.5 font-medium">Type</th>
                  <th className="pb-2.5 font-medium text-right">Leads</th>
                  <th className="pb-2.5 font-medium text-right">Spam Blocked</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/60">
                {analytics.per_widget_stats.map((w) => (
                  <tr key={w.widget_id}>
                    <td className="py-3 font-medium text-white">{w.name}</td>
                    <td className="py-3 font-mono text-xs text-emerald-400">
                      {w.public_id}
                    </td>
                    <td className="py-3 text-slate-300">{w.widget_type}</td>
                    <td className="py-3 text-right font-semibold text-white">
                      {w.submissions_count}
                    </td>
                    <td className="py-3 text-right text-amber-400">
                      {w.spam_blocked_count}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
