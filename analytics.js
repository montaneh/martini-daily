(() => {
  const { analyticsEndpoint = "https://martini-daily-analytics.sedanhmt.workers.dev/collect", analyticsIpMode = "masked" } = document.currentScript.dataset;
  if (!analyticsEndpoint || !["masked", "full"].includes(analyticsIpMode) || !window.crypto?.randomUUID) return;

  let endpoint;
  try {
    endpoint = new URL(analyticsEndpoint);
    const local = ["localhost", "127.0.0.1", "[::1]"].includes(endpoint.hostname);
    if (endpoint.protocol !== "https:" && !(local && endpoint.protocol === "http:")) return;
    if (endpoint.pathname !== "/collect" || endpoint.search || endpoint.hash || endpoint.username || endpoint.password) return;
  } catch {
    return;
  }

  const storageKey = "martini.daily.analytics.preferences.v1";
  const scope = `${endpoint.origin}:${analyticsIpMode}`;
  const modules = {
    "emerging-tech": "tech",
    "brain-cognition": "brain",
    "yoga-science": "yoga",
    "music-tech": "music",
    "fashion-art": "fashion"
  };
  const validDate = /^\d{4}-\d{2}-\d{2}$/;
  const validUuid = /^[a-f\d]{8}-[a-f\d]{4}-4[a-f\d]{3}-[89ab][a-f\d]{3}-[a-f\d]{12}$/i;
  const preference = document.querySelector("[data-analytics-preferences]");
  if (!preference) return;

  let currentView;
  let preferenceOpen = false;
  let observed;
  const seen = new Set();

  const panel = document.createElement("section");
  panel.className = "martini-analytics-panel";
  panel.id = "analytics-preferences-panel";
  panel.setAttribute("aria-labelledby", "analytics-preferences-title");
  panel.innerHTML = `
    <h2 id="analytics-preferences-title">访问统计偏好</h2>
    <p id="analytics-preferences-details"></p>
    <p id="analytics-preferences-status" role="status"></p>
    <div class="analytics-consent-actions">
      <button class="button" type="button" data-analytics-decline>不参与统计</button>
      <button class="button" type="button" data-analytics-accept>同意统计</button>
    </div>
  `;
  const details = panel.querySelector("#analytics-preferences-details");
  const status = panel.querySelector("#analytics-preferences-status");
  const allow = panel.querySelector("[data-analytics-accept]");
  const decline = panel.querySelector("[data-analytics-decline]");
  const ipNotice = analyticsIpMode === "full"
    ? "网络 IP，完整 IP 最多保留 7 天"
    : "网络 IP（写入统计前会遮盖）";
  details.textContent = `同意后，日报会记录随机浏览器编号、到访栏目、期次、访问时间和${ipNotice}，用于统计阅读情况。你可以随时在「访问统计偏好」中撤回。`;

  function readPreference() {
    try {
      const saved = JSON.parse(window.localStorage.getItem(storageKey));
      if (saved?.scope !== scope) return {};
      if (saved.decision === "declined") return saved;
      if (saved.decision === "accepted" && validUuid.test(saved.visitorId)) return saved;
    } catch {
      // Missing or unavailable storage never grants consent.
    }
    return {};
  }

  function updatePreference() {
    const saved = readPreference();
    const gpc = navigator.globalPrivacyControl === true;
    panel.hidden = !preferenceOpen && (Boolean(saved.decision) || gpc);
    preference.setAttribute("aria-expanded", String(!panel.hidden));
    allow.disabled = gpc;
    allow.textContent = saved.decision === "accepted" ? "继续参与" : "同意统计";
    decline.textContent = saved.decision === "accepted" ? "撤回同意" : "不参与统计";
    status.textContent = gpc ? "浏览器的全局隐私控制已开启，访问统计已暂停。" : "";
  }

  function savePreference(decision) {
    const accepted = decision === "accepted";
    if (accepted && navigator.globalPrivacyControl === true) return;
    const saved = readPreference();
    try {
      const next = { scope, decision };
      if (accepted) next.visitorId = saved.visitorId || window.crypto.randomUUID();
      window.localStorage.setItem(storageKey, JSON.stringify(next));
    } catch {
      status.textContent = "浏览器未能保存这项设置。";
      return;
    }
    if (saved.decision !== decision) seen.clear();
    preferenceOpen = false;
    updatePreference();
    reportView();
    preference.focus({ preventScroll: true });
  }

  function currentVisitor() {
    if (navigator.globalPrivacyControl === true || document.visibilityState === "hidden" || document.prerendering) return;
    const { decision, visitorId } = readPreference();
    if (decision === "accepted") return visitorId;
  }

  function send(module, visitorId) {
    if (seen.has(module)) return;
    seen.add(module);
    const payload = { event_id: window.crypto.randomUUID(), visitor_id: visitorId, module, consented: true };
    if (currentView.issueDate) payload.issue_date = currentView.issueDate;
    window.fetch(endpoint.href, {
      method: "POST",
      headers: { "Content-Type": "text/plain;charset=UTF-8" },
      body: JSON.stringify(payload),
      credentials: "omit",
      referrerPolicy: "no-referrer",
      redirect: "error",
      keepalive: true
    }).catch(() => {});
  }

  function reportView() {
    observed?.disconnect();
    const visitorId = currentVisitor();
    if (!currentView || !visitorId) return;

    send(currentView.module, visitorId);
    if (currentView.module !== "home") return;
    if (currentView.category) send(currentView.category, visitorId);
    if (!("IntersectionObserver" in window)) return;

    const observedEdition = currentView;
    observed = new IntersectionObserver((items) => {
      const activeVisitor = currentVisitor();
      if (!activeVisitor || currentView !== observedEdition) return;
      for (const item of items) {
        const module = modules[item.target.id.slice("section-".length)];
        if (module && item.isIntersecting && item.intersectionRatio >= .5) send(module, activeVisitor);
      }
    }, { threshold: .5 });

    for (const heading of document.querySelectorAll("#section-stack .section-heading h2[id^='section-']")) {
      const module = modules[heading.id.slice("section-".length)];
      if (module && !seen.has(module)) observed.observe(heading);
    }
  }

  function setView(view) {
    if (currentView?.module !== view.module || currentView?.issueDate !== view.issueDate) seen.clear();
    currentView = view;
    reportView();
  }

  window.MartiniAnalytics = {
    showEdition({ issueDate, category, favorites }) {
      if (favorites) {
        setView({ module: "favorites" });
      } else if (validDate.test(issueDate)) {
        setView({ module: "home", issueDate, category: Object.hasOwn(modules, category) ? modules[category] : undefined });
      }
    },
    showArchive() {
      setView({ module: "archive" });
    }
  };

  preference.hidden = false;
  preference.setAttribute("aria-controls", panel.id);
  document.body.append(panel);

  preference.addEventListener("click", () => {
    preferenceOpen = panel.hidden;
    updatePreference();
    if (!panel.hidden) (allow.disabled ? decline : allow).focus();
  });
  allow.addEventListener("click", () => savePreference("accepted"));
  decline.addEventListener("click", () => savePreference("declined"));
  window.addEventListener("storage", ({ key }) => {
    if (key === storageKey || key === null) {
      seen.clear();
      updatePreference();
      reportView();
    }
  });
  document.addEventListener("visibilitychange", reportView);
  document.addEventListener("prerenderingchange", reportView);
  updatePreference();
})();
