import React, { useCallback, useEffect, useState } from "react";
import { Activity, Layers, LogOut, ServerCrash, Sparkles, Users } from "lucide-react";
import { api, getStoredToken, setStoredToken } from "./api/client";
import AuthView from "./components/AuthView";
import OverviewTab from "./components/OverviewTab";
import WidgetsTab from "./components/WidgetsTab";
import LeadsTab from "./components/LeadsTab";
import JobsHealthTab from "./components/JobsHealthTab";

export default function App() {
  const [user, setUser] = useState(null);
  const [booting, setBooting] = useState(true);
  const [tab, setTab] = useState("overview");
  const [toast, setToast] = useState(null);

  const [summary, setSummary] = useState(null);
  const [analytics, setAnalytics] = useState(null);
  const [widgets, setWidgets] = useState([]);
  const [submissionsData, setSubmissionsData] = useState(null);
  const [jobs, setJobs] = useState([]);
  const [providers, setProviders] = useState(null);
  const [leadFilters, setLeadFilters] = useState({});

  const notify = useCallback((message, type = "ok") => {
    setToast({ message, type });
    setTimeout(() => setToast(null), 3200);
  }, []);

  const loadAll = useCallback(
    async (filters = leadFilters) => {
      try {
        const [s, a, w, subs, j, p] = await Promise.all([
          api.getSummary(),
          api.getAnalytics(14),
          api.listWidgets(),
          api.listSubmissions(filters),
          api.listJobs(),
          api.getProviders(),
        ]);
        setSummary(s);
        setAnalytics(a);
        setWidgets(w);
        setSubmissionsData(subs);
        setJobs(j);
        setProviders(p);
      } catch (err) {
        if (err.status === 401) {
          setStoredToken(null);
          setUser(null);
        } else {
          notify(err.message || "Failed to load dashboard data", "error");
        }
      }
    },
    [leadFilters, notify]
  );

  useEffect(() => {
    const token = getStoredToken();
    if (!token) {
      setBooting(false);
      return;
    }
    api
      .me()
      .then((u) => {
        setUser(u);
        return loadAll({});
      })
      .catch(() => {
        setStoredToken(null);
        setUser(null);
      })
      .finally(() => setBooting(false));
  }, []);

  const handleAuthenticated = async (authedUser) => {
    setUser(authedUser);
    await loadAll({});
  };

  const handleLogout = () => {
    setStoredToken(null);
    setUser(null);
  };

  if (booting) {
    return (
      <div className="min-h-screen bg-slate-950 flex items-center justify-center text-slate-400 text-sm">
        Loading FlyRank Platform...
      </div>
    );
  }

  if (!user) {
    return <AuthView onAuthenticated={handleAuthenticated} />;
  }

  const navItems = [
    { id: "overview", label: "Overview", icon: Activity },
    { id: "widgets", label: "Widgets", icon: Layers },
    { id: "leads", label: "Leads", icon: Users },
    { id: "jobs", label: "Jobs & Health", icon: ServerCrash },
  ];

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">
      <header className="border-b border-slate-800 bg-slate-900/80 backdrop-blur sticky top-0 z-20">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="h-9 w-9 rounded-xl bg-emerald-500/20 border border-emerald-500/40 flex items-center justify-center text-emerald-400">
              <Sparkles className="w-4 h-4" />
            </div>
            <div>
              <span className="font-bold text-white tracking-tight">FlyRank</span>
              <span className="ml-2 text-xs text-slate-400 hidden sm:inline">
                Widget & Lead Platform
              </span>
            </div>
          </div>

          <nav className="flex items-center gap-1 overflow-x-auto">
            {navItems.map((item) => {
              const Icon = item.icon;
              const active = tab === item.id;
              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => setTab(item.id)}
                  className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-medium transition whitespace-nowrap ${
                    active
                      ? "bg-emerald-500 text-slate-950 font-semibold"
                      : "text-slate-300 hover:bg-slate-800"
                  }`}
                >
                  <Icon className="w-3.5 h-3.5" />
                  {item.label}
                </button>
              );
            })}
          </nav>

          <div className="flex items-center gap-3">
            <div className="hidden md:block text-right">
              <div className="text-xs font-semibold text-white">{user.full_name}</div>
              <div className="text-[11px] text-slate-400">{user.email}</div>
            </div>
            <button
              type="button"
              onClick={handleLogout}
              className="p-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-300"
              title="Sign out"
            >
              <LogOut className="w-4 h-4" />
            </button>
          </div>
        </div>
      </header>

      {toast && (
        <div
          className={`fixed bottom-5 right-5 z-50 px-4 py-2.5 rounded-xl text-xs font-medium shadow-lg border ${
            toast.type === "error"
              ? "bg-rose-950/95 border-rose-500/40 text-rose-200"
              : "bg-emerald-950/95 border-emerald-500/40 text-emerald-200"
          }`}
        >
          {toast.message}
        </div>
      )}

      <main className="max-w-7xl mx-auto px-4 sm:px-6 py-8">
        {tab === "overview" && (
          <OverviewTab
            summary={summary}
            analytics={analytics}
            onRefresh={() => loadAll(leadFilters)}
          />
        )}
        {tab === "widgets" && (
          <WidgetsTab
            widgets={widgets}
            onChanged={() => loadAll(leadFilters)}
            notify={notify}
          />
        )}
        {tab === "leads" && (
          <LeadsTab
            submissionsData={submissionsData}
            widgets={widgets}
            onFilterChange={(f) => {
              setLeadFilters(f);
              loadAll(f);
            }}
            onDeleted={() => loadAll(leadFilters)}
            notify={notify}
          />
        )}
        {tab === "jobs" && (
          <JobsHealthTab
            jobs={jobs}
            providers={providers}
            onRefresh={() => loadAll(leadFilters)}
            notify={notify}
          />
        )}
      </main>
    </div>
  );
}
