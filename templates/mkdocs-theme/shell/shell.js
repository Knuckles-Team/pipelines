/* Progressive enhancement for the site shell. Everything works without it: the header and
   footer are plain HTML. With it: the Projects menu closes on outside click and Escape, the
   phone menu opens, the colour theme is remembered, and the ecosystem registry (same origin,
   /ecosystem.json) refreshes the project list and reveals the Videos link. A registry that is
   missing or slow changes nothing. PIPE-PAGES-R090. */
(function () {
  "use strict";
  var root = document.documentElement;
  root.classList.add("sx-js");
  var header = document.querySelector("[data-sx-header]");
  if (!header) return;

  /* colour theme for static pages; MkDocs pages keep Material's own toggle */
  var stored = null;
  try { stored = localStorage.getItem("sx-theme"); } catch (e) { /* storage may be blocked */ }
  var isDocs = !!document.querySelector("[data-md-component=palette]");
  if (!isDocs && (stored === "dark" || stored === "light")) root.setAttribute("data-theme", stored);
  var themeBtn = header.querySelector("[data-sx-theme]");
  if (themeBtn) {
    themeBtn.addEventListener("click", function () {
      var dark = root.getAttribute("data-theme") === "dark" ||
        (!root.getAttribute("data-theme") && window.matchMedia("(prefers-color-scheme: dark)").matches);
      var next = dark ? "light" : "dark";
      root.setAttribute("data-theme", next);
      try { localStorage.setItem("sx-theme", next); } catch (e) { /* ignore */ }
    });
  }

  /* the single Projects menu */
  var menu = header.querySelector(".sx-projects");
  if (menu) {
    document.addEventListener("click", function (ev) { if (menu.open && !menu.contains(ev.target)) menu.open = false; });
    document.addEventListener("keydown", function (ev) {
      if (ev.key === "Escape" && menu.open) { menu.open = false; menu.querySelector("summary").focus(); }
    });
  }

  /* the phone menu of static pages */
  var button = header.querySelector("button[data-sx-menu]");
  var panel = header.querySelector("[data-sx-mobile]");
  if (button && panel) {
    button.addEventListener("click", function () {
      var open = panel.hasAttribute("hidden");
      if (open) panel.removeAttribute("hidden"); else panel.setAttribute("hidden", "");
      button.setAttribute("aria-expanded", String(open));
    });
  }

  /* the registry: optional, never blocking */
  var registryUrl = "/ecosystem.json";
  var ctl = typeof AbortController === "function" ? new AbortController() : null;
  var timer = ctl ? setTimeout(function () { ctl.abort(); }, 3000) : null;
  fetch(registryUrl, { credentials: "omit", signal: ctl ? ctl.signal : undefined })
    .then(function (r) { if (!r.ok) throw new Error("registry " + r.status); return r.json(); })
    .then(apply)
    .catch(function () { /* the static links stay */ })
    .then(function () { if (timer) clearTimeout(timer); });

  function esc(s) { var d = document.createElement("div"); d.textContent = String(s == null ? "" : s); return d.innerHTML; }
  function safeUrl(u) { try { var x = new URL(u, location.href); return /^https?:$/.test(x.protocol) ? x.href : "#"; } catch (e) { return "#"; } }

  function apply(reg) {
    if (!reg || !Array.isArray(reg.projects) || !reg.projects.length) return;
    var groups = reg.groups || [];
    var html = groups.map(function (g) {
      var items = reg.projects.filter(function (p) { return p.group === g.id; });
      if (!items.length) return "";
      return '<div class="sx-group"><p class="sx-group__title">' + esc(g.title) + "</p><ul>" + items.map(function (p) {
        var cur = location.pathname.indexOf(new URL(p.page_url, location.href).pathname) === 0 && p.page_url ? ' aria-current="page"' : "";
        return '<li><a href="' + esc(safeUrl(p.page_url || p.repo_url)) + '"' + cur + '><img src="' + esc(safeUrl(p.icon)) +
          '" alt="" width="28" height="28" loading="lazy"><span><b>' + esc(p.name) + "</b><small>" + esc(p.purpose) + "</small></span></a></li>";
      }).join("") + "</ul></div>";
    }).join("");
    if (html) document.querySelectorAll("[data-sx-projects]").forEach(function (el) { el.innerHTML = html; });
    var anyVideo = reg.projects.concat(reg.connectors || []).some(function (p) { return !!p.video_url; });
    if (anyVideo) document.querySelectorAll("[data-sx-needs=video]").forEach(function (el) { el.hidden = false; });
    var here = header.querySelector(".sx-project[data-sx-slug=connector]");
    if (here && Array.isArray(reg.connectors)) {
      var match = reg.connectors.filter(function (c) { return c.page_url && location.href.indexOf(c.page_url) === 0; })[0];
      if (match && match.icon) here.querySelector("img").src = safeUrl(match.icon);
    }
  }
})();
