import React from "react";
import { RefreshCw, ServerCog } from "lucide-react";
import { api } from "../api/client";

export default function JobsHealthTab({ jobs, providers, onRefresh, notify }) {
  const handleRetry = async (jobId) => {
    try {
      await api.retryJob(jobId);
      notify("Job retried");
      await onRefresh();
    } catch (err) {
      notify(err.message || "Retry failed", "error");
    }
  };

  const updateProvider = async (patch) => {
    try {
      await api.updateProviders(patch);
      notify("Provider simulation updated");
      await onRefresh();
    } catch (err) {
      notify(err.message || "Failed to update providers", "error");
    }
  };

  const badgeClass = (status) => {
    if (status === "succeeded") return "bg-emerald-500/15 text-emerald-400 border-emerald-500/30";
    if (status === "failed_permanent") return "bg-rose-500/15 text-rose-400 border-rose-500/30";
    return "bg-amber-500/15 text-amber-300 border-amber-500/30";
  };

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-bold text-white">Background Jobs & Resilience Controls</h2>
        <p className="text-sm text-slate-400">
          Monitor async email/webhook deliveries, retry failed jobs, and test geo fallback or side-effect failures.
        </p>
      </div>

      {providers && providers.test_controls_enabled && (
        <div className="bg-slate-900 border border-slate-800 rounded-2xl p-5 space-y-4">
          <div className="flex items-center gap-2 text-sm font-semibold text-white">
            <ServerCog className="w-4 h-4 text-emerald-400" />
            Runtime Resilience & Fallback Controls (Local Testing)
          </div>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-sm">
            <div>
              <label className="block text-xs text-slate-400 mb-1">
                Geo Provider A (ip-api.com)
              </label>
              <select
                value={providers.geo_provider_a_mode}
                onChange={(e) => updateProvider({ geo_provider_a_mode: e.target.value })}
                className="w-full px-3 py-2 bg-slate-950 border border-slate-800 rounded-xl text-white"
              >
                <option value="live">live (ip-api.com)</option>
                <option value="mock">mock (deterministic)</option>
                <option value="down">down (force fallback)</option>
              </select>
            </div>
            <div>
              <label className="block text-xs text-slate-400 mb-1">
                Geo Provider B (ipapi.co)
              </label>
              <select
                value={providers.geo_provider_b_mode}
                onChange={(e) => updateProvider({ geo_provider_b_mode: e.target.value })}
                className="w-full px-3 py-2 bg-slate-950 border border-slate-800 rounded-xl text-white"
              >
                <option value="live">live (ipapi.co)</option>
                <option value="mock">mock (deterministic)</option>
                <option value="down">down (degrade gracefully)</option>
              </select>
            </div>
            <div>
              <label className="block text-xs text-slate-400 mb-1">
                Email Side Effect
              </label>
              <select
                value={providers.email_mode}
                onChange={(e) => updateProvider({ email_mode: e.target.value })}
                className="w-full px-3 py-2 bg-slate-950 border border-slate-800 rounded-xl text-white"
              >
                <option value="console">console (log only)</option>
                <option value="smtp">smtp (Mailpit / local SMTP)</option>
                <option value="fail">fail (simulate failure)</option>
              </select>
            </div>
          </div>
        </div>
      )}

      <div className="bg-slate-900 border border-slate-800 rounded-2xl overflow-hidden">
        <div className="px-5 py-4 border-b border-slate-800 flex items-center justify-between">
          <h3 className="text-sm font-semibold text-white">Recent Side-Effect Jobs</h3>
          <button
            type="button"
            onClick={onRefresh}
            className="text-xs text-emerald-400 hover:text-emerald-300 font-medium"
          >
            Refresh
          </button>
        </div>

        {jobs.length === 0 ? (
          <div className="p-8 text-center text-sm text-slate-400">
            No background jobs enqueued yet.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="bg-slate-950/60 text-xs text-slate-400 border-b border-slate-800">
                <tr>
                  <th className="px-4 py-3 font-medium">Job Type</th>
                  <th className="px-4 py-3 font-medium">Status</th>
                  <th className="px-4 py-3 font-medium">Attempts</th>
                  <th className="px-4 py-3 font-medium">Last Error</th>
                  <th className="px-4 py-3 font-medium text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {jobs.map((job) => (
                  <tr key={job.id}>
                    <td className="px-4 py-3 font-mono text-xs text-white">{job.job_type}</td>
                    <td className="px-4 py-3">
                      <span
                        className={`text-[11px] px-2 py-0.5 rounded-full border font-medium ${badgeClass(
                          job.status
                        )}`}
                      >
                        {job.status}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-300">
                      {job.attempts} / {job.max_attempts}
                    </td>
                    <td className="px-4 py-3 text-xs text-rose-300 max-w-xs truncate">
                      {job.last_error || "—"}
                    </td>
                    <td className="px-4 py-3 text-right">
                      {job.status !== "succeeded" && (
                        <button
                          type="button"
                          onClick={() => handleRetry(job.id)}
                          className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-slate-800 hover:bg-slate-700 text-xs text-slate-200"
                        >
                          <RefreshCw className="w-3 h-3" /> Retry
                        </button>
                      )}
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
