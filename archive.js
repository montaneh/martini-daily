(function () {
  const english = window.MontaneLanguage?.english;
  const isLocalFile = window.location.protocol === "file:";
  const params = new URLSearchParams(isLocalFile ? window.location.hash.slice(1) : window.location.search);
  const fromDaily = !isLocalFile && (/^\/daily\/archive\/?$/.test(window.location.pathname) || params.get("from") === "daily");
  const home = fromDaily ? "/daily/" : "./index.html";
  const separator = isLocalFile ? "#" : "?";
  const category = params.get("category") ?? "";
  const categoryFilter = /^[a-z][a-z0-9-]{0,39}$/.test(category) ? `category=${category}` : "";
  const account = window.MartiniAccount;
  const favorites = window.MartiniAccountFavorites;

  for (const link of document.querySelectorAll("[data-archive-home]")) link.href = home;

  const viewport = document.querySelector("#calendar-viewport");
  const periods = document.querySelector("#calendar-periods");
  const controls = document.querySelector("#calendar-controls");
  const periodLabel = document.querySelector("#calendar-period-label");
  const previous = document.querySelector("#calendar-prev");
  const next = document.querySelector("#calendar-next");
  const monthButton = document.querySelector("#calendar-view-month");
  const yearButton = document.querySelector("#calendar-view-year");

  function isIssueDate(date) {
    if (typeof date !== "string" || !/^\d{4}-\d{2}-\d{2}$/.test(date)) return false;
    const parsed = new Date(`${date}T00:00:00Z`);
    return !Number.isNaN(parsed.getTime()) && parsed.toISOString().slice(0, 10) === date;
  }

  const issues = window.MARTINI_ARCHIVE_ALL;
  if (!Array.isArray(issues) || issues.some((issue) => !isIssueDate(issue?.date))) {
    document.querySelector("#calendar-error").hidden = false;
    return;
  }
  if (!issues.length) {
    document.querySelector("#calendar-empty").hidden = false;
    return;
  }

  const issuesByMonth = new Map();
  for (const { date } of issues) {
    const month = date.slice(0, 7);
    if (!issuesByMonth.has(month)) issuesByMonth.set(month, new Set());
    issuesByMonth.get(month).add(date);
  }

  const weekdayHeadings = english
    ? ["Mo","Tu","We","Th","Fr","Sa","Su"].map(day => `<th scope="col">${day}</th>`).join("")
    : Array.from("一二三四五六日", (day) =>
    `<th scope="col" abbr="星期${day}">${day}</th>`
  ).join("");

  const publishedMonths = [...issuesByMonth.keys()].sort().reverse();
  const latestMonth = publishedMonths[0];
  const firstYear = Number(publishedMonths.at(-1).slice(0, 4));
  const latestYear = Number(latestMonth.slice(0, 4));
  const years = Array.from({ length: latestYear - firstYear + 1 }, (_, index) =>
    String(latestYear - index).padStart(4, "0")
  );
  const monthsForYear = (year) => Array.from({ length: 12 }, (_, index) =>
    `${year}-${String(index + 1).padStart(2, "0")}`
  );
  const monthPeriods = years.flatMap((year) => monthsForYear(year).reverse());
  const monthNames = ["January","February","March","April","May","June","July","August","September","October","November","December"];
  const periodName = (key) => english ? (key.length === 4 ? key : monthNames[Number(key.slice(5)) - 1] + " " + key.slice(0,4)) : key.length === 4 ? `${Number(key)}年` :
    `${Number(key.slice(0, 4))}年${Number(key.slice(5))}月`;
  const issueLinkLabel = (date) => english ? `Read the ${date} issue` : `阅读${periodName(date.slice(0, 7))}${Number(date.slice(8))}日的日报`;

  let view;
  let periodKeys;
  let panels;
  let activeIndex;
  let rememberedMonth = latestMonth;
  let scrollFrame;
  let favoriteCounts = new Map();
  let favoriteRequest = 0;
  let favoriteOwner = null;

  function renderMonth(month, compact = false) {
    const dates = issuesByMonth.get(month);
    const label = periodName(month);
    const firstDay = new Date(`${month}-01T00:00:00Z`);
    const lastDay = new Date(firstDay);
    lastDay.setUTCMonth(firstDay.getUTCMonth() + 1, 0);
    const days = lastDay.getUTCDate();
    const offset = (firstDay.getUTCDay() + 6) % 7;
    const weeks = compact ? 6 : Math.ceil((offset + days) / 7);
    const rows = Array.from({ length: weeks }, (_, week) => {
      const cells = Array.from({ length: 7 }, (_, column) => {
        const day = week * 7 + column - offset + 1;
        if (day < 1 || day > days) return '<td class="calendar-padding"></td>';

        const date = `${month}-${String(day).padStart(2, "0")}`;
        if (!dates?.has(date)) return `<td><span>${day}</span></td>`;

        const href = fromDaily
          ? `${home}issues/${date}/${categoryFilter ? `?${categoryFilter}` : ""}`
          : `${home}${separator}date=${date}${categoryFilter ? `&amp;${categoryFilter}` : ""}`;
        return `<td><a href="${href}" data-issue-date="${date}" aria-label="${issueLinkLabel(date)}"><time datetime="${date}">${day}</time></a></td>`;
      }).join("");
      return `<tr>${cells}</tr>`;
    }).join("");

    return `
      <table class="calendar-month">
        <caption>${label}</caption>
        <thead><tr>${weekdayHeadings}</tr></thead>
        <tbody>${rows}</tbody>
      </table>
    `;
  }

  function renderYear(year) {
    const months = monthsForYear(year).map((month, index) => `
      <section class="calendar-year-month" data-month="${month}">
        <button class="calendar-month-open" type="button" data-open-month="${month}" aria-label="${english ? periodName(month) : "打开" + periodName(month) + "月历"}">${english ? monthNames[index].slice(0,3) : (index + 1) + "月"}</button>
        ${renderMonth(month, true)}
      </section>
    `).join("");
    return `<div class="calendar-year-grid">${months}</div>`;
  }

  function setActive(index) {
    if (activeIndex === index) return;
    activeIndex = index;
    const key = periodKeys[index];
    if (view === "month") rememberedMonth = key;
    periodLabel.textContent = periodName(key);
    previous.disabled = index === panels.length - 1;
    next.disabled = index === 0;
  }

  function goToPeriod(index, behavior = "auto") {
    const panel = panels[index];
    if (!panel) return;
    const top = panel.getBoundingClientRect().top - viewport.getBoundingClientRect().top;
    viewport.scrollTo({ top: viewport.scrollTop + top - viewport.clientTop, behavior });
  }

  function updateDateFavoriteStyles() {
    for (const link of periods.querySelectorAll("a[data-issue-date]")) {
      const date = link.dataset.issueDate;
      const count = favoriteCounts.get(date) ?? 0;
      if (count === Number(link.dataset.favoriteCount || 0)) continue;
      const baseLabel = issueLinkLabel(date);
      if (count > 0) {
        const note = `${count} 条收藏`;
        link.dataset.favoriteCount = String(count);
        link.toggleAttribute("data-favorite-dark", count >= 6);
        link.style.setProperty("--favorite-depth", `${100 * count / (count + 4)}%`);
        link.setAttribute("aria-label", `${baseLabel}，${note}`);
        link.setAttribute("title", note);
      } else {
        link.removeAttribute("data-favorite-count");
        link.removeAttribute("data-favorite-dark");
        link.removeAttribute("title");
        link.style.removeProperty("--favorite-depth");
        link.setAttribute("aria-label", baseLabel);
      }
    }
  }

  async function refreshFavoriteCounts() {
    const request = ++favoriteRequest;
    await account?.ready();
    const profile = account?.getProfile();
    if (request !== favoriteRequest || !profile || !favorites) return;
    try {
      const records = await favorites.metadata();
      if (request !== favoriteRequest || account.getProfile()?.id !== profile.id) return;
      const counts = new Map();
      for (const { issueDate } of records) counts.set(issueDate, (counts.get(issueDate) ?? 0) + 1);
      if (!counts.size && !favoriteCounts.size) return;
      favoriteCounts = counts;
      updateDateFavoriteStyles();
    } catch {
      // The calendar remains usable if account data cannot be fetched.
    }
  }

  function refreshAccount() {
    const id = account?.getProfile()?.id ?? null;
    if (favoriteOwner !== id) {
      favoriteOwner = id;
      favoriteRequest += 1;
      favoriteCounts = new Map();
      updateDateFavoriteStyles();
    }
    void refreshFavoriteCounts();
  }

  function showView(targetView, month) {
    const focusWasInCalendar = periods.contains(document.activeElement);
    view = targetView;
    rememberedMonth = month;
    viewport.dataset.view = view;
    periodKeys = view === "month" ? monthPeriods : years;
    periods.innerHTML = periodKeys.map((key) => `
      <section class="calendar-period" data-period="${key}" aria-label="${periodName(key)}">
        ${view === "month" ? renderMonth(key) : renderYear(key)}
      </section>
    `).join("");
    panels = Array.from(periods.children);
    if (favoriteCounts.size) updateDateFavoriteStyles();
    activeIndex = undefined;
    const index = periodKeys.indexOf(view === "month" ? month : month.slice(0, 4));
    monthButton.setAttribute("aria-pressed", String(view === "month"));
    yearButton.setAttribute("aria-pressed", String(view === "year"));
    previous.setAttribute("aria-label", view === "month" ? "上个月" : "上一年");
    next.setAttribute("aria-label", view === "month" ? "下个月" : "下一年");
    setActive(index);
    goToPeriod(index);
    if (focusWasInCalendar) viewport.focus({ preventScroll: true });
  }

  function updateVisiblePeriod() {
    scrollFrame = undefined;
    const center = viewport.getBoundingClientRect().top + viewport.clientHeight / 2;
    let first = 0;
    let last = panels.length - 1;
    while (first < last) {
      const middle = Math.ceil((first + last) / 2);
      if (panels[middle].getBoundingClientRect().top <= center) first = middle;
      else last = middle - 1;
    }
    setActive(first);
  }

  function monthInActiveYear() {
    const year = periodKeys[activeIndex];
    if (rememberedMonth.startsWith(`${year}-`)) return rememberedMonth;
    return publishedMonths.find((month) => month.startsWith(`${year}-`)) ?? `${year}-01`;
  }

  controls.hidden = false;
  showView("month", latestMonth);
  window.MartiniVisits?.showArchive();
  favorites?.subscribe(refreshFavoriteCounts);
  account?.subscribe(refreshAccount);
  refreshAccount();
  viewport.addEventListener("scroll", () => {
    if (scrollFrame === undefined) scrollFrame = requestAnimationFrame(updateVisiblePeriod);
  }, { passive: true });
  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
  const movePeriod = (direction) => {
    goToPeriod(activeIndex + direction, reducedMotion.matches ? "auto" : "smooth");
  };
  previous.addEventListener("click", () => movePeriod(1));
  next.addEventListener("click", () => movePeriod(-1));
  monthButton.addEventListener("click", () => {
    if (view === "year") showView("month", monthInActiveYear());
  });
  yearButton.addEventListener("click", () => {
    if (view === "month") showView("year", rememberedMonth);
  });
  periods.addEventListener("click", (event) => {
    const button = event.target.closest("[data-open-month]");
    if (button) showView("month", button.dataset.openMonth);
  });

  window.addArchivePinchZoom?.(viewport, (direction, x, y) => {
    if (direction === "out" && view === "month") showView("year", rememberedMonth);
    if (direction === "in" && view === "year") {
      const monthTile = document.elementFromPoint(x, y)?.closest(".calendar-year-month");
      showView("month", monthTile?.dataset.month ?? monthInActiveYear());
    }
  });
})();
