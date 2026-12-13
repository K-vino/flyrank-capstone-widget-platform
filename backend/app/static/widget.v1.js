(function () {
  "use strict";

  function findScriptElement() {
    if (document.currentScript) {
      return document.currentScript;
    }
    var scripts = document.querySelectorAll('script[src*="widget"]');
    return scripts.length ? scripts[scripts.length - 1] : null;
  }

  function makeIdempotencyKey() {
    if (window.crypto && typeof window.crypto.randomUUID === "function") {
      return window.crypto.randomUUID();
    }
    return "idem-" + Date.now() + "-" + Math.random().toString(36).slice(2, 10);
  }

  function escapeHtml(str) {
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  var scriptEl = findScriptElement();
  if (!scriptEl) {
    return;
  }

  var scriptUrl;
  try {
    scriptUrl = new URL(scriptEl.src, window.location.href);
  } catch (_err) {
    return;
  }

  var widgetId = scriptUrl.searchParams.get("id") || scriptEl.getAttribute("data-widget-id");
  if (!widgetId) {
    console.warn("[FlyRank Widget] Missing widget id in script tag.");
    return;
  }

  var apiOrigin = scriptUrl.origin;

  function renderWidget(config) {
    var display = config.display_options || {};
    var accent = display.accent_color || "#10b981";
    var isDark = display.theme === "dark";
    var isPopover = config.widget_type === "cta_popover" || display.position === "bottom-right";

    var host = document.createElement("div");
    host.className = "flyrank-widget-host";
    host.setAttribute("data-flyrank-widget", config.public_id);

    var explicitTarget = document.getElementById("flyrank-widget-" + config.public_id);
    if (!isPopover && explicitTarget) {
      explicitTarget.appendChild(host);
    } else if (!isPopover && scriptEl.parentNode) {
      scriptEl.parentNode.insertBefore(host, scriptEl.nextSibling);
    } else {
      document.body.appendChild(host);
    }

    var shadow = host.attachShadow({ mode: "open" });

    var bg = isDark ? "#0f172a" : "#ffffff";
    var fg = isDark ? "#f8fafc" : "#0f172a";
    var muted = isDark ? "#94a3b8" : "#475569";
    var border = isDark ? "#334155" : "#e2e8f0";
    var inputBg = isDark ? "#1e293b" : "#f8fafc";

    var fieldsHtml = (config.fields_schema || [])
      .map(function (field) {
        var name = escapeHtml(field.name);
        var label = escapeHtml(field.label || field.name);
        var placeholder = escapeHtml(field.placeholder || "");
        var req = field.required ? "required" : "";
        var star = field.required ? ' <span style="color:#ef4444">*</span>' : "";
        if (field.type === "textarea") {
          return (
            '<div class="fr-field">' +
            '<label for="fr-' + name + '">' + label + star + "</label>" +
            '<textarea id="fr-' + name + '" name="' + name + '" rows="3" placeholder="' + placeholder + '" ' + req + "></textarea>" +
            "</div>"
          );
        }
        var inputType = field.type === "email" || field.type === "tel" ? field.type : "text";
        return (
          '<div class="fr-field">' +
          '<label for="fr-' + name + '">' + label + star + "</label>" +
          '<input id="fr-' + name + '" type="' + inputType + '" name="' + name + '" placeholder="' + placeholder + '" ' + req + " />" +
          "</div>"
        );
      })
      .join("");

    var popoverWrapperStart = isPopover
      ? '<div class="fr-popover-anchor">' +
        '<button type="button" class="fr-launcher" aria-label="Open widget">' +
        escapeHtml(config.button_text || "Get Started") +
        "</button>" +
        '<div class="fr-card fr-popover-card fr-hidden">'
      : '<div class="fr-card">';

    var popoverCloseBtn = isPopover
      ? '<button type="button" class="fr-close" aria-label="Close">&times;</button>'
      : "";

    var popoverWrapperEnd = isPopover ? "</div></div>" : "</div>";

    shadow.innerHTML =
      "<style>" +
      ":host { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; color: " + fg + "; }" +
      ".fr-card { position: relative; max-width: 420px; background: " + bg + "; color: " + fg + "; border: 1px solid " + border + "; border-radius: 14px; padding: 22px; box-shadow: 0 12px 30px rgba(15,23,42,0.12); box-sizing: border-box; }" +
      ".fr-title { margin: 0 0 6px; font-size: 18px; font-weight: 700; line-height: 1.3; padding-right: 22px; }" +
      ".fr-desc { margin: 0 0 16px; font-size: 14px; color: " + muted + "; line-height: 1.5; }" +
      ".fr-field { margin-bottom: 12px; }" +
      ".fr-field label { display: block; font-size: 12px; font-weight: 600; margin-bottom: 5px; color: " + fg + "; }" +
      ".fr-field input, .fr-field textarea { width: 100%; box-sizing: border-box; padding: 9px 11px; border-radius: 8px; border: 1px solid " + border + "; background: " + inputBg + "; color: " + fg + "; font-size: 14px; font-family: inherit; }" +
      ".fr-field input:focus, .fr-field textarea:focus { outline: 2px solid " + accent + "; border-color: transparent; }" +
      ".fr-hp { position: absolute !important; left: -9999px !important; width: 1px !important; height: 1px !important; opacity: 0 !important; pointer-events: none !important; }" +
      ".fr-btn { width: 100%; padding: 10px 14px; border: 0; border-radius: 8px; background: " + accent + "; color: #ffffff; font-size: 14px; font-weight: 600; cursor: pointer; transition: opacity 0.15s ease; }" +
      ".fr-btn:hover { opacity: 0.92; }" +
      ".fr-btn:disabled { opacity: 0.6; cursor: not-allowed; }" +
      ".fr-status { margin-top: 12px; font-size: 13px; padding: 9px 11px; border-radius: 8px; display: none; }" +
      ".fr-status.ok { display: block; background: rgba(16,185,129,0.14); color: #059669; border: 1px solid rgba(16,185,129,0.35); }" +
      ".fr-status.err { display: block; background: rgba(239,68,68,0.12); color: #dc2626; border: 1px solid rgba(239,68,68,0.35); }" +
      ".fr-powered { margin-top: 12px; font-size: 11px; color: " + muted + "; text-align: right; }" +
      ".fr-popover-anchor { position: fixed; right: 20px; bottom: 20px; z-index: 99999; display: flex; flex-direction: column; align-items: flex-end; gap: 10px; }" +
      ".fr-launcher { border: 0; border-radius: 9999px; padding: 12px 18px; background: " + accent + "; color: #fff; font-weight: 600; font-size: 14px; cursor: pointer; box-shadow: 0 8px 24px rgba(0,0,0,0.22); }" +
      ".fr-popover-card { width: 340px; }" +
      ".fr-hidden { display: none; }" +
      ".fr-close { position: absolute; top: 12px; right: 12px; background: transparent; border: 0; color: " + muted + "; font-size: 20px; line-height: 1; cursor: pointer; }" +
      "</style>" +
      popoverWrapperStart +
      popoverCloseBtn +
      '<h3 class="fr-title">' + escapeHtml(config.title) + "</h3>" +
      (config.description ? '<p class="fr-desc">' + escapeHtml(config.description) + "</p>" : "") +
      '<form class="fr-form">' +
      fieldsHtml +
      '<input class="fr-hp" type="text" name="_hp_website" tabindex="-1" autocomplete="off" aria-hidden="true" />' +
      '<button type="submit" class="fr-btn">' + escapeHtml(config.button_text || "Submit") + "</button>" +
      '<div class="fr-status" role="status"></div>' +
      "</form>" +
      '<div class="fr-powered">Powered by FlyRank</div>' +
      popoverWrapperEnd;

    if (isPopover) {
      var launcher = shadow.querySelector(".fr-launcher");
      var card = shadow.querySelector(".fr-popover-card");
      var closeBtn = shadow.querySelector(".fr-close");
      launcher.addEventListener("click", function () {
        card.classList.toggle("fr-hidden");
      });
      closeBtn.addEventListener("click", function () {
        card.classList.add("fr-hidden");
      });
      var delayMs = Number(display.trigger_delay_seconds || 0) * 1000;
      if (delayMs > 0) {
        setTimeout(function () {
          card.classList.remove("fr-hidden");
        }, delayMs);
      }
    }

    var form = shadow.querySelector(".fr-form");
    var submitBtn = shadow.querySelector(".fr-btn");
    var statusBox = shadow.querySelector(".fr-status");
    var currentAttemptKey = makeIdempotencyKey();

    form.addEventListener("input", function () {
      currentAttemptKey = makeIdempotencyKey();
    });

    form.addEventListener("submit", function (event) {
      event.preventDefault();
      statusBox.className = "fr-status";
      statusBox.textContent = "";
      submitBtn.disabled = true;

      var formData = new FormData(form);
      var data = {};
      var honeypot = "";

      formData.forEach(function (val, key) {
        if (key === (config.honeypot_field || "_hp_website")) {
          honeypot = String(val);
        } else {
          data[key] = String(val);
        }
      });

      fetch(apiOrigin + "/api/v1/public/submissions", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "Idempotency-Key": currentAttemptKey,
        },
        body: JSON.stringify({
          widget_id: config.public_id,
          data: data,
          honeypot: honeypot,
          page_url: window.location.href,
        }),
      })
        .then(function (resp) {
          return resp.json().then(function (body) {
            return { status: resp.status, ok: resp.ok, body: body };
          });
        })
        .then(function (res) {
          if (res.ok) {
            statusBox.className = "fr-status ok";
            statusBox.textContent = (res.body && res.body.message) || "Thank you! Submitted.";
            form.reset();
            currentAttemptKey = makeIdempotencyKey();
          } else {
            statusBox.className = "fr-status err";
            statusBox.textContent = (res.body && res.body.detail) || "Submission failed (" + res.status + ").";
          }
        })
        .catch(function () {
          statusBox.className = "fr-status err";
          statusBox.textContent = "Network error while sending submission.";
        })
        .finally(function () {
          submitBtn.disabled = false;
        });
    });
  }

  function boot() {
    fetch(apiOrigin + "/api/v1/public/widgets/" + encodeURIComponent(widgetId) + "/config")
      .then(function (resp) {
        if (!resp.ok) {
          throw new Error("Widget config HTTP " + resp.status);
        }
        return resp.json();
      })
      .then(renderWidget)
      .catch(function (err) {
        console.warn("[FlyRank Widget] Unable to load widget:", err);
      });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }
})();
