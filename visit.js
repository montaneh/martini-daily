(() => {
  const origin = "https://montaneh.github.io";
  const publicPaths = new Set(["/daily/", "/daily/index.html", "/daily/archive/", "/daily/archive/index.html"]);
  const modules = {
    "emerging-tech": "tech",
    "brain-cognition": "brain",
    "yoga-science": "yoga",
    "music-tech": "music",
    "fashion-art": "fashion",
    "ai-thinker-watch": "ai-thinker-watch"
  };
  const pathname = window.location.pathname;
  const canonicalEdition = /^\/daily\/issues\/\d{4}-\d{2}-\d{2}(?:\/index\.html|\/)?$/.test(pathname);
  const categorySlug = /^\/daily\/(?:categories\/)?([a-z][a-z0-9-]*)(?:\/index\.html|\/)?$/.exec(pathname)?.[1];
  const isCategory = Object.hasOwn(modules, categorySlug);
  const visitPage = publicPaths.has(pathname) || canonicalEdition || isCategory;
  if (window.location.origin !== origin ||
      (!visitPage && categorySlug !== "daily-books") ||
      navigator.webdriver === true || /\b(?:headless\w*|crawler|spider|[a-z]*bot)\b/i.test(navigator.userAgent ?? "") ||
      !window.crypto?.randomUUID) return;

  const disabledKey = "martini.daily.analytics.disabled.v1";
  const diagnosticOptOut = new URLSearchParams(window.location.search).get("analytics") === "off";
  try {
    if (diagnosticOptOut) window.sessionStorage.setItem(disabledKey, "1");
    if (window.sessionStorage.getItem(disabledKey) === "1") return;
  } catch {
    // A blocked session store still permits an opt-out for this load.
  }
  if (diagnosticOptOut) return;

  const endpoint = "https://martini-daily-analytics.sedanhmt.workers.dev/collect";
  const browserKey = "martini.daily.analytics.browser.v1";
  const preferenceKey = "martini.daily.analytics.preferences.v1";
  const browserIdAge = 30 * 24 * 60 * 60 * 1000;
  const readingTime = 8000;
  const validDate = /^\d{4}-\d{2}-\d{2}$/;
  const validUuid = /^[a-f\d]{8}-[a-f\d]{4}-4[a-f\d]{3}-[89ab][a-f\d]{3}-[a-f\d]{12}$/i;
  const seen = new Set();
  let engaged = false;
  let readingTimer;
  let currentView;
  let observer;

  function canReport() {
    const requestsPrivacy = [navigator.doNotTrack, window.doNotTrack]
      .some((value) => value === "1" || value === "yes");
    if (navigator.globalPrivacyControl === true || requestsPrivacy ||
        document.visibilityState !== "visible" || document.prerendering) return false;
    try {
      return JSON.parse(window.localStorage.getItem(preferenceKey))?.decision !== "declined";
    } catch {
      return false;
    }
  }

  function storedBrowserId(now) {
    const raw = window.localStorage.getItem(browserKey);
    let saved;
    try {
      saved = JSON.parse(raw);
    } catch {
      return;
    }
    if (validUuid.test(saved?.id) && Number.isSafeInteger(saved.createdAt) &&
        saved.createdAt <= now && now - saved.createdAt < browserIdAge) {
      return saved.id;
    }
  }

  function browserId() {
    try {
      const now = Date.now();
      const saved = storedBrowserId(now);
      if (saved) return saved;
      window.localStorage.setItem(browserKey, JSON.stringify({ id: window.crypto.randomUUID(), createdAt: now }));
      return storedBrowserId(now);
    } catch {
      // An unpersisted ID would count each visit as a different browser.
    }
  }

  function send(module, issueDate) {
    if (seen.has(module)) return;
    const visitorId = browserId();
    if (!visitorId) return;
    seen.add(module);
    const payload = { event_id: window.crypto.randomUUID(), visitor_id: visitorId, module, measurement: "browser" };
    if (issueDate) payload.issue_date = issueDate;
    post(payload);
  }

  function post(payload) {
    window.fetch(endpoint, {
      method: "POST",
      headers: { "Content-Type": "text/plain;charset=UTF-8" },
      body: JSON.stringify(payload),
      credentials: "omit",
      referrerPolicy: "no-referrer",
      redirect: "error",
      keepalive: true
    }).catch(() => {});
  }

  // Count activations, not impressions. Never attach a reader ID to outbound clicks.
  function trackPress(event) {
    if (!event.isTrusted || event.defaultPrevented ||
        event.button !== (event.type === "auxclick" ? 1 : 0)) return;
    const link = event.target.closest?.("a.press-link");
    if (!link || !canReport()) return;
    const entry = link.closest("#profile-dialog") ? "dialog" : link.closest(".profile-spot") ? "bubble" : null;
    const language = document.documentElement.lang.startsWith("en") ? "en" : "zh";
    if (!entry || link.href !== `${origin}/curiosity-press/${language}/`) return;
    post({ event_id: window.crypto.randomUUID(), measurement: "press_click", language, entry });
  }

  document.addEventListener("click", trackPress, { passive: true });
  document.addEventListener("auxclick", trackPress, { passive: true });
  if (!visitPage) return;

  function reportView() {
    if (!currentView) return;

    const view = currentView;
    send(view.module, view.issueDate);
    if (view.module !== "home") return;
    if (view.category) send(view.category, view.issueDate);
    if (!("IntersectionObserver" in window)) return;

    observer = new window.IntersectionObserver((entries) => {
      if (currentView !== view || !document.hasFocus() || !canReport()) return;
      for (const entry of entries) {
        const id = entry.target.id.slice("section-".length);
        if (Object.hasOwn(modules, id) && entry.isIntersecting && entry.intersectionRatio >= .5) {
          send(modules[id], view.issueDate);
        }
      }
    }, { threshold: .5 });

    for (const heading of document.querySelectorAll("#section-stack .section-heading h2[id^='section-']")) {
      const id = heading.id.slice("section-".length);
      if (Object.hasOwn(modules, id) && !seen.has(modules[id])) observer.observe(heading);
    }
  }

  function stopReadingTimer() {
    if (readingTimer === undefined) return;
    window.clearTimeout(readingTimer);
    readingTimer = undefined;
  }

  function refreshView() {
    observer?.disconnect();
    if (!currentView || !document.hasFocus() || !canReport()) {
      stopReadingTimer();
      return;
    }
    if (engaged) {
      reportView();
    } else if (readingTimer === undefined) {
      readingTimer = window.setTimeout(() => {
        readingTimer = undefined;
        if (!document.hasFocus() || !canReport()) return;
        engaged = true;
        reportView();
      }, readingTime);
    }
  }

  function onReaderInput(event) {
    if (engaged || !event.isTrusted || !canReport()) return;
    engaged = true;
    stopReadingTimer();
    refreshView();
  }

  function setView(view) {
    if (currentView?.module !== view.module || currentView?.issueDate !== view.issueDate) seen.clear();
    currentView = view;
    refreshView();
  }

  window.MartiniVisits = {
    showEdition({ issueDate, category, favorites }) {
      if (favorites) {
        setView({ module: "favorites" });
      } else if (issueDate === null || issueDate === undefined || validDate.test(issueDate)) {
        setView({ module: "home", issueDate, category: Object.hasOwn(modules, category) ? modules[category] : undefined });
      }
    },
    showArchive() {
      setView({ module: "archive" });
    }
  };

  window.addEventListener("storage", ({ key }) => {
    if (key === preferenceKey || key === null) refreshView();
  });
  window.addEventListener("focus", refreshView);
  window.addEventListener("blur", refreshView);
  document.addEventListener("visibilitychange", refreshView);
  document.addEventListener("prerenderingchange", refreshView);
  for (const name of ["pointerdown", "touchstart", "keydown", "wheel"]) {
    document.addEventListener(name, onReaderInput, { capture: true, passive: true });
  }
})();
