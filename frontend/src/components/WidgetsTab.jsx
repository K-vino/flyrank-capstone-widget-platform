import React, { useState } from "react";
import { Check, Code2, Copy, ExternalLink, Pencil, Plus, Trash2 } from "lucide-react";
import { api, CUSTOMER_SITE_URL } from "../api/client";

const EMPTY_FORM = {
  name: "",
  widget_type: "signup_form",
  title: "",
  description: "",
  button_text: "Get Started",
  accent_color: "#10b981",
  theme: "light",
  position: "inline",
  notification_email: "",
  webhook_url: "",
  is_active: true,
};

export default function WidgetsTab({ widgets, onChanged, notify }) {
  const [showForm, setShowForm] = useState(false);
  const [editingId, setEditingId] = useState(null);
  const [form, setForm] = useState(EMPTY_FORM);
  const [saving, setSaving] = useState(false);
  const [copiedId, setCopiedId] = useState(null);

  const openCreate = () => {
    setEditingId(null);
    setForm(EMPTY_FORM);
    setShowForm(true);
  };

  const openEdit = (w) => {
    setEditingId(w.id);
    setForm({
      name: w.name,
      widget_type: w.widget_type,
      title: w.title,
      description: w.description || "",
      button_text: w.button_text,
      accent_color: w.display_options?.accent_color || "#10b981",
      theme: w.display_options?.theme || "light",
      position: w.display_options?.position || "inline",
      notification_email: w.notification_email || "",
      webhook_url: w.webhook_url || "",
      is_active: w.is_active,
    });
    setShowForm(true);
  };

  const handleSave = async (e) => {
    e.preventDefault();
    setSaving(true);
    try {
      const payload = {
        name: form.name,
        widget_type: form.widget_type,
        title: form.title,
        description: form.description || null,
        button_text: form.button_text,
        display_options: {
          accent_color: form.accent_color,
          theme: form.theme,
          position: form.widget_type === "cta_popover" ? "bottom-right" : form.position,
          trigger_delay_seconds: form.widget_type === "cta_popover" ? 1 : 0,
        },
        notification_email: form.notification_email || null,
        webhook_url: form.webhook_url || null,
        is_active: form.is_active,
      };
      if (editingId) {
        await api.updateWidget(editingId, payload);
        notify("Widget updated");
      } else {
        await api.createWidget(payload);
        notify("Widget created");
      }
      setShowForm(false);
      await onChanged();
    } catch (err) {
      notify(err.message || "Failed to save widget", "error");
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async (w) => {
    if (!window.confirm(`Delete widget "${w.name}" and its submissions?`)) return;
    try {
      await api.deleteWidget(w.id);
      notify("Widget deleted");
      await onChanged();
    } catch (err) {
      notify(err.message || "Delete failed", "error");
    }
  };

  const copySnippet = async (w) => {
    try {
      await navigator.clipboard.writeText(w.embed_snippet);
      setCopiedId(w.id);
      notify("Embed snippet copied to clipboard");
      setTimeout(() => setCopiedId(null), 2000);
    } catch {
      notify("Copy failed — select and copy manually", "error");
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-white">Embeddable Widgets</h2>
          <p className="text-sm text-slate-400">
            Create widgets, copy their single-line script snippet, and embed them on any external site.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <a
            href={CUSTOMER_SITE_URL}
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-xs font-medium text-slate-200 transition"
          >
            <ExternalLink className="w-3.5 h-3.5" />
            Open Second-Origin Test Site (:5500)
          </a>
          <button
            type="button"
            onClick={openCreate}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-emerald-500 hover:bg-emerald-400 text-slate-950 text-xs font-semibold transition"
          >
            <Plus className="w-4 h-4" />
            New Widget
          </button>
        </div>
      </div>

      {showForm && (
        <form
          onSubmit={handleSave}
          className="bg-slate-900 border border-slate-800 rounded-2xl p-6 space-y-4"
        >
          <div className="flex items-center justify-between">
            <h3 className="text-base font-semibold text-white">
              {editingId ? "Edit Widget" : "Create New Widget"}
            </h3>
            <button
              type="button"
              onClick={() => setShowForm(false)}
              className="text-xs text-slate-400 hover:text-white"
            >
              Cancel
            </button>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs text-slate-300 mb-1">Internal Name</label>
              <input
                required
                value={form.name}
                onChange={(e) => setForm({ ...form, name: e.target.value })}
                placeholder="Pricing Page Lead Bar"
                className="w-full px-3 py-2 bg-slate-950 border border-slate-800 rounded-xl text-sm text-white"
              />
            </div>
            <div>
              <label className="block text-xs text-slate-300 mb-1">Widget Type</label>
              <select
                value={form.widget_type}
                onChange={(e) => setForm({ ...form, widget_type: e.target.value })}
                className="w-full px-3 py-2 bg-slate-950 border border-slate-800 rounded-xl text-sm text-white"
              >
                <option value="signup_form">Signup Form</option>
                <option value="contact_form">Contact Form</option>
                <option value="cta_popover">CTA Popover</option>
              </select>
            </div>
            <div>
              <label className="block text-xs text-slate-300 mb-1">Public Title</label>
              <input
                required
                value={form.title}
                onChange={(e) => setForm({ ...form, title: e.target.value })}
                placeholder="Get Weekly Benchmarks"
                className="w-full px-3 py-2 bg-slate-950 border border-slate-800 rounded-xl text-sm text-white"
              />
            </div>
            <div>
              <label className="block text-xs text-slate-300 mb-1">Button Text</label>
              <input
                required
                value={form.button_text}
                onChange={(e) => setForm({ ...form, button_text: e.target.value })}
                className="w-full px-3 py-2 bg-slate-950 border border-slate-800 rounded-xl text-sm text-white"
              />
            </div>
            <div className="md:col-span-2">
              <label className="block text-xs text-slate-300 mb-1">Description</label>
              <input
                value={form.description}
                onChange={(e) => setForm({ ...form, description: e.target.value })}
                placeholder="Short subtitle displayed inside the widget"
                className="w-full px-3 py-2 bg-slate-950 border border-slate-800 rounded-xl text-sm text-white"
              />
            </div>
            <div>
              <label className="block text-xs text-slate-300 mb-1">Notification Email (optional)</label>
              <input
                type="email"
                value={form.notification_email}
                onChange={(e) => setForm({ ...form, notification_email: e.target.value })}
                placeholder="owner@company.com"
                className="w-full px-3 py-2 bg-slate-950 border border-slate-800 rounded-xl text-sm text-white"
              />
            </div>
            <div>
              <label className="block text-xs text-slate-300 mb-1">Webhook URL (optional)</label>
              <input
                type="url"
                value={form.webhook_url}
                onChange={(e) => setForm({ ...form, webhook_url: e.target.value })}
                placeholder="https://example.com/webhook"
                className="w-full px-3 py-2 bg-slate-950 border border-slate-800 rounded-xl text-sm text-white"
              />
            </div>
            <div className="flex items-center gap-4">
              <div>
                <label className="block text-xs text-slate-300 mb-1">Accent Color</label>
                <input
                  type="color"
                  value={form.accent_color}
                  onChange={(e) => setForm({ ...form, accent_color: e.target.value })}
                  className="h-9 w-16 bg-slate-950 border border-slate-800 rounded-lg cursor-pointer"
                />
              </div>
              <div>
                <label className="block text-xs text-slate-300 mb-1">Theme</label>
                <select
                  value={form.theme}
                  onChange={(e) => setForm({ ...form, theme: e.target.value })}
                  className="px-3 py-2 bg-slate-950 border border-slate-800 rounded-xl text-sm text-white"
                >
                  <option value="light">Light</option>
                  <option value="dark">Dark</option>
                </select>
              </div>
              <label className="flex items-center gap-2 text-xs text-slate-300 mt-5 cursor-pointer">
                <input
                  type="checkbox"
                  checked={form.is_active}
                  onChange={(e) => setForm({ ...form, is_active: e.target.checked })}
                />
                Active
              </label>
            </div>
          </div>

          <div className="flex justify-end">
            <button
              type="submit"
              disabled={saving}
              className="px-5 py-2.5 rounded-xl bg-emerald-500 hover:bg-emerald-400 text-slate-950 text-sm font-semibold transition disabled:opacity-60"
            >
              {saving ? "Saving..." : editingId ? "Save Changes" : "Create Widget"}
            </button>
          </div>
        </form>
      )}

      {widgets.length === 0 ? (
        <div className="bg-slate-900 border border-slate-800 rounded-2xl p-10 text-center text-slate-400 text-sm">
          No widgets yet. Click <strong>New Widget</strong> to create your first embeddable form.
        </div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
          {widgets.map((w) => (
            <div
              key={w.id}
              className="bg-slate-900 border border-slate-800 rounded-2xl p-5 flex flex-col justify-between gap-4"
            >
              <div>
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <div className="flex items-center gap-2">
                      <h3 className="text-base font-bold text-white">{w.name}</h3>
                      <span
                        className={`text-[11px] px-2 py-0.5 rounded-full font-medium ${
                          w.is_active
                            ? "bg-emerald-500/15 text-emerald-400 border border-emerald-500/30"
                            : "bg-slate-800 text-slate-400"
                        }`}
                      >
                        {w.is_active ? "Active" : "Paused"}
                      </span>
                    </div>
                    <p className="text-xs text-slate-400 mt-1">
                      <span className="font-mono text-emerald-400">{w.public_id}</span>{" "}
                      · {w.widget_type} · config v{w.config_version}
                    </p>
                  </div>
                  <div className="flex items-center gap-1.5">
                    <button
                      type="button"
                      onClick={() => openEdit(w)}
                      className="p-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-300"
                      title="Edit widget"
                    >
                      <Pencil className="w-3.5 h-3.5" />
                    </button>
                    <button
                      type="button"
                      onClick={() => handleDelete(w)}
                      className="p-2 rounded-lg bg-slate-800 hover:bg-rose-500/20 text-slate-300 hover:text-rose-400"
                      title="Delete widget"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </div>
                </div>

                <div className="mt-4 bg-slate-950 border border-slate-800 rounded-xl p-3">
                  <div className="flex items-center justify-between mb-1.5">
                    <span className="text-[11px] font-medium text-slate-400 flex items-center gap-1">
                      <Code2 className="w-3.5 h-3.5 text-emerald-400" />
                      One-Line Embed Snippet
                    </span>
                    <button
                      type="button"
                      onClick={() => copySnippet(w)}
                      className="inline-flex items-center gap-1 text-[11px] text-emerald-400 hover:text-emerald-300 font-medium"
                    >
                      {copiedId === w.id ? (
                        <>
                          <Check className="w-3 h-3" /> Copied
                        </>
                      ) : (
                        <>
                          <Copy className="w-3 h-3" /> Copy
                        </>
                      )}
                    </button>
                  </div>
                  <code className="block text-xs text-slate-200 break-all font-mono">
                    {w.embed_snippet}
                  </code>
                </div>
              </div>

              <div className="flex items-center justify-between text-xs text-slate-400 pt-2 border-t border-slate-800/80">
                <span>Title: "{w.title}"</span>
                <span>Spam blocked: {w.spam_blocked_count}</span>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
