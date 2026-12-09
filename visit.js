(() => {
  const origin = "https://montaneh.github.io";
  const publicPaths = new Set(["/daily/", "/daily/index.html", "/martini-daily/",
    "/martini-daily/index.html", "/martini-daily/archive.html"]);
  const modules = {
    "emerging-tech": "tech",
    "brain-cognition": "brain",
    "yoga-science": "yoga",
    "music-tech": "music",
    "fashion-art": "fashion"
  };
  const pathname = window.location.pathname;
  const canonicalEdition = /^\/daily\/issues\/\d{4}-\d{2}-\d{2}(?:\/index\.html|\/)?$/.test(pathname);
  const categorySlug = /^\/daily\/(?:categories\/)?([a-z][a-z0-9-]*)(?:\/index\.html|\/)?$/.exec(pathname)?.[1];
  const isCategory = Object.hasOwn(modules, categorySlug) || categorySlug === "ai-thinker-watch";
  if (window.location.origin !== origin ||
      (!publicPaths.has(pathname) && !canonicalEdition && pathname !== "/daily/archive/" && !isCategory) ||
      !window.crypto?.randomUUID) return;

  const endpoint = "https://martini-daily-analytics.sedanhmt.workers.dev/collect";
  const sessionKey = "martini.daily.visit.session.v1";
  const preferenceKey = "martini.daily.analytics.preferences.v1";
  const validDate = /^\d{4}-\d{2}-\d{2}$/;
  const validUuid = /^[a-f\d]{8}-[a-f\d]{4}-4[a-f\d]{3}-[89ab][a-f\d]{3}-[a-f\d]{12}$/i;
  const seen = new Set();
  let visitorId;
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

  function sessionId() {
    if (visitorId) return visitorId;
    try {
      const saved = window.sessionStorage.getItem(sessionKey);
      visitorId = validUuid.test(saved) ? saved : window.crypto.randomUUID();
      if (visitorId !== saved) window.sessionStorage.setItem(sessionKey, visitorId);
    } catch {
      // A tab without session storage can still group activity on the current page.
      visitorId ||= window.crypto.randomUUID();
    }
    return visitorId;
  }

  function send(module, issueDate) {
    if (seen.has(module)) return;
    seen.add(module);
    const payload = { event_id: window.crypto.randomUUID(), visitor_id: sessionId(), module, measurement: "session" };
    if (issueDate) payload.issue_date = issueDate;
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

  function reportView() {
    observer?.disconnect();
    if (!currentView || !canReport()) return;

    const view = currentView;
    send(view.module, view.issueDate);
    if (view.module !== "home") return;
    if (view.category) send(view.category, view.issueDate);
    if (!("IntersectionObserver" in window)) return;

    observer = new window.IntersectionObserver((entries) => {
      if (currentView !== view || !canReport()) return;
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

  function setView(view) {
    if (currentView?.module !== view.module || currentView?.issueDate !== view.issueDate) seen.clear();
    currentView = view;
    reportView();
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
    if (key === preferenceKey || key === null) reportView();
  });
  document.addEventListener("visibilitychange", reportView);
  document.addEventListener("prerenderingchange", reportView);
})();
