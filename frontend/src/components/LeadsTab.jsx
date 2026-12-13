import React, { useState } from "react";
import { Download, Globe, Search, Trash2 } from "lucide-react";
import { api } from "../api/client";

export default function LeadsTab({ submissionsData, widgets, onFilterChange, onDeleted, notify }) {
  const [search, setSearch] = useState("");
  const [widgetId, setWidgetId] = useState("");

  const items = submissionsData?.items || [];
  const total = submissionsData?.total || 0;

  const applyFilters = (e) => {
    e.preventDefault();
    onFilterChange({ search, widget_id: widgetId, page: 1 });
  };

  const handleDelete = async (id) => {
    try {
      await api.deleteSubmission(id);
      notify("Submission removed");
      await onDeleted();
    } catch (err) {
      notify(err.message || "Delete failed", "error");
    }
  };

  const exportCsv = () => {
    const headers = ["id", "widget_id", "payload", "geo_country", "geo_city", "geo_provider", "created_at"];
    const rows = items.map((s) =>
      [
        s.id,
        s.widget_id,
        JSON.stringify(s.payload).replace(/"/g, '""'),
        s.geo_country || "",
        s.geo_city || "",
        s.geo_provider,
        s.created_at,
      ]
        .map((cell) => `"${cell}"`)
        .join(",")
    );
    const blob = new Blob([[headers.join(","), ...rows].join("\n")], { type: "text/csv" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "flyrank-leads.csv";
    a.click();
    URL.revokeObjectURL(url);
  };

  const widgetNameById = Object.fromEntries(widgets.map((w) => [w.id, w.name]));

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-white">Captured Leads ({total})</h2>
          <p className="text-sm text-slate-400">
            Tenant-isolated submissions with visitor geolocation and enrichment source.
          </p>
        </div>
        <button
          type="button"
          onClick={exportCsv}
          disabled={items.length === 0}
          className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-xs font-medium text-slate-200 disabled:opacity-50"
        >
          <Download className="w-3.5 h-3.5" />
          Export CSV
        </button>
      </div>

      <form onSubmit={applyFilters} className="flex flex-wrap gap-3">
        <div className="relative flex-1 min-w-[220px]">
          <Search className="w-4 h-4 text-slate-500 absolute left-3 top-2.5" />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search lead email, name, or city..."
            className="w-full pl-9 pr-3 py-2 bg-slate-900 border border-slate-800 rounded-xl text-sm text-white"
          />
        </div>
        <select
          value={widgetId}
          onChange={(e) => setWidgetId(e.target.value)}
          className="px-3 py-2 bg-slate-900 border border-slate-800 rounded-xl text-sm text-white"
        >
          <option value="">All Widgets</option>
          {widgets.map((w) => (
            <option key={w.id} value={w.id}>
              {w.name}
            </option>
          ))}
        </select>
        <button
          type="submit"
          className="px-4 py-2 rounded-xl bg-emerald-500 hover:bg-emerald-400 text-slate-950 text-xs font-semibold"
        >
          Filter
        </button>
      </form>

      <div className="bg-slate-900 border border-slate-800 rounded-2xl overflow-hidden">
        {items.length === 0 ? (
          <div className="p-10 text-center text-sm text-slate-400">
            No matching submissions found. Submit a form from the test site (:5500) to see leads arrive!
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="bg-slate-950/60 text-xs text-slate-400 border-b border-slate-800">
                <tr>
                  <th className="px-4 py-3 font-medium">Lead Payload</th>
                  <th className="px-4 py-3 font-medium">Widget</th>
                  <th className="px-4 py-3 font-medium">Location</th>
                  <th className="px-4 py-3 font-medium">Geo Provider</th>
                  <th className="px-4 py-3 font-medium">Captured</th>
                  <th className="px-4 py-3 font-medium text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {items.map((sub) => (
                  <tr key={sub.id} className="hover:bg-slate-800/30">
                    <td className="px-4 py-3">
                      <div className="space-y-0.5">
                        {Object.entries(sub.payload).map(([k, v]) => (
                          <div key={k} className="text-xs">
                            <span className="text-slate-400">{k}:</span>{" "}
                            <span className="text-white font-medium">{String(v)}</span>
                          </div>
                        ))}
                      </div>
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-300">
                      {widgetNameById[sub.widget_id] || sub.widget_id}
                    </td>
                    <td className="px-4 py-3 text-xs">
                      {sub.geo_country ? (
                        <span className="inline-flex items-center gap-1 text-slate-200">
                          <Globe className="w-3.5 h-3.5 text-sky-400" />
                          {sub.geo_city ? `${sub.geo_city}, ` : ""}
                          {sub.geo_country}
                        </span>
                      ) : (
                        <span className="text-slate-500">{sub.geo_status}</span>
                      )}
                    </td>
                    <td className="px-4 py-3">
                      <span className="text-xs font-mono px-2 py-0.5 rounded bg-slate-800 text-slate-300">
                        {sub.geo_provider}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-400">
                      {new Date(sub.created_at).toLocaleString()}
                    </td>
                    <td className="px-4 py-3 text-right">
                      <button
                        type="button"
                        onClick={() => handleDelete(sub.id)}
                        className="p-1.5 rounded-lg text-slate-400 hover:text-rose-400 hover:bg-rose-500/10"
                        title="Delete submission"
                      >
                        <Trash2 className="w-4 h-4" />
                      </button>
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
