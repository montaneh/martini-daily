(function () {
  const data = window.MARTINI_DAILY_DATA;
  const account = window.MartiniAccount;
  const language = window.MontaneLanguage;
  const english = language?.english;

  const favorites = window.MartiniAccountFavorites;
  const localFavorites = window.MartiniFavorites;
  const $ = (selector) => document.querySelector(selector);
  const latestDate = data.issues[0].date;
  const legacyArchive = !Number.isInteger(data.articleCount);
  const archiveArticleCount = data.articleCount ?? data.articles.length;
  const archiveCategoryCounts = data.categoryCounts ?? countCategories(data.articles);

  function countCategories(articles) {
    const counts = Object.create(null);
    for (const { category } of articles) counts[category] = (counts[category] ?? 0) + 1;
    return counts;
  }

  const state = {
    date: null,
    category: "all",
    topic: "",
    query: "",
    source: "",
    archiveExpanded: false,
    showFavorites: false
  };

  const categoryById = Object.fromEntries(data.categories.map((item) => [item.id, item]));
  const issueCache = new Map([[latestDate, { issue: data.issues[0], articles: data.articles, montaneRead: data.montaneRead }]]);
  if (legacyArchive) {
    // The formerly bundled editions remain usable if the data file is still in cache.
    data.issues.forEach((issue, index) => {
      const articles = data.articles.filter((article) => article.issueDate === issue.date);
      issueCache.set(issue.date, {
        issue: {
          ...issue,
          count: articles.length,
          previousDate: data.issues[index + 1]?.date,
          nextDate: data.issues[index - 1]?.date
        },
        articles
      });
    });
  }

  let issueSelection = 0;
  let aggregateEditions = null;
  let aggregateFailures = 0;
  let aggregateWork;
  let archivePending = false;
  let archiveFailed = false;
  const pendingFiles = new Map();
  let favoriteIds = new Set();
  let favoriteRecords = null;
  let renderedFavorites;
  let favoritesStatus = "loading";
  let favoritesRequest = 0;
  let favoriteOwner = null;
  let localImportRequest = 0;
  let legacyAvailable = false;
  let importPending = false;
  const pendingFavorites = new Map();
  const pendingStarKey = "martini-daily-pending-star";

  const isLocalFile = window.location.protocol === "file:";
  const dailyHome = "/daily/";
  const issuePath = (date) => dailyHome + "issues/" + date + "/";
  const categoryPath = (category) => dailyHome + category + "/";
  const normalizedPath = (pathname) => pathname.replace(/\/index\.html$/, "/").replace(/\/?$/, "/");
  const dateInPath = (pathname) => /^\/daily\/issues\/(\d{4}-\d{2}-\d{2})\/$/.exec(normalizedPath(pathname))?.[1];
  function categoryInPath(pathname) {
    const category = /^\/daily\/(?:categories\/)?([a-z][a-z0-9-]*)\/$/.exec(normalizedPath(pathname))?.[1];
    return Object.hasOwn(categoryById, category) ? category : null;
  }
  const onDailySite = !isLocalFile && (normalizedPath(window.location.pathname) === dailyHome ||
    Boolean(dateInPath(window.location.pathname) || categoryInPath(window.location.pathname)));
  const onOpportunities = !isLocalFile && /^\/daily\/opportunities(?:\/\d{4}-\d{2}-\d{2})?\/$/.test(
    normalizedPath(window.location.pathname)
  );
  const sourceVisuals = new Map(Object.entries(window.MARTINI_VISUALS ?? {}));
  const audioPlayers = new Map(Object.entries(window.MARTINI_AUDIO_PLAYERS ?? {}));
  const publicArticles = new Set(window.MARTINI_PUBLIC_ARTICLE_IDS ?? []);
  const isNavigationClick = (event) => event.button === 0 && !event.metaKey && !event.ctrlKey && !event.shiftKey && !event.altKey;
  const archiveRevision = onDailySite && new URL(
    document.querySelector('script[src^="/daily/data.js"]')?.src ?? window.location.href
  ).searchParams.get("v");
  const dateFormatter = new Intl.DateTimeFormat("zh-CN", {
    year: "numeric",
    month: "long",
    day: "numeric",
    timeZone: data.site.timezone
  });
  const shortDateFormatter = new Intl.DateTimeFormat("zh-CN", {
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    timeZone: data.site.timezone
  });
  const weekdayFormatter = new Intl.DateTimeFormat("zh-CN", {
    weekday: "long",
    timeZone: data.site.timezone
  });
  const archiveDateFormatter = new Intl.DateTimeFormat("en-US", {
    year: "numeric",
    month: "numeric",
    day: "numeric",
    timeZone: data.site.timezone
  });
  const { today } = archiveDateRange(false);
  const defaultDate = data.issues.find((issue) => issue.date <= today)?.date ?? latestDate;

  const toDate = (value) => new Date(`${value}T12:00:00+08:00`);
  const formatIssueDate = (value) => dateFormatter.format(toDate(value));
  const formatShortDate = (value) => shortDateFormatter.format(toDate(value)).replaceAll("/", ".");

  function isIsoDate(value) {
    if (typeof value !== "string" || !/^\d{4}-\d{2}-\d{2}$/.test(value)) return false;
    const date = new Date(`${value}T00:00:00Z`);
    return Number.isFinite(date.getTime()) && date.toISOString().slice(0, 10) === value;
  }

  function requestDataScript(path, read) {
    const available = read();
    if (available !== undefined) return Promise.resolve(available);
    if (pendingFiles.has(path)) return pendingFiles.get(path);

    // Classic scripts also load when the local preview is opened via file://.
    const request = new Promise((resolve, reject) => {
      const script = document.createElement("script");
      const finish = (result) => {
        script.remove();
        if (result === undefined) reject(new Error(`无法加载 ${path}`));
        else resolve(result);
      };
      script.addEventListener("load", () => finish(read()), { once: true });
      script.addEventListener("error", () => finish(), { once: true });
      if (onDailySite) {
        const url = new URL(dailyHome + path.replace(/^\.\//, ""), window.location.origin);
        if (archiveRevision) url.searchParams.set("v", archiveRevision);
        script.src = url.href;
      } else {
        script.src = path;
      }
      document.head.append(script);
    }).finally(() => pendingFiles.delete(path));
    pendingFiles.set(path, request);
    return request;
  }

  function readRecentArchive() {
    const issues = window.MARTINI_ARCHIVE_RECENT;
    return Array.isArray(issues) ? issues : undefined;
  }

  function readFullArchive() {
    const issues = window.MARTINI_ARCHIVE_ALL;
    return Array.isArray(issues) && issues.every((issue) => isIsoDate(issue?.date)) ? issues : undefined;
  }

  async function loadIssue(date) {
    if (!isIsoDate(date)) throw new TypeError("无效的期次日期");
    const cached = issueCache.get(date);
    if (cached) return cached;
    const edition = await requestDataScript(`./data/issues/${date}.js`, () => {
      const loaded = window.MARTINI_DAILY_ISSUES?.[date];
      if (loaded?.issue?.date === date && Array.isArray(loaded.articles)) return loaded;
      return undefined;
    });
    issueCache.set(date, edition);
    return edition;
  }

  async function loadAggregate() {
    if (aggregateEditions && !aggregateFailures) return;
    if (aggregateWork) return aggregateWork;
    aggregateWork = (async () => {
      const archived = legacyArchive ? data.issues : await requestDataScript("./data/archive.js", readFullArchive);
      const dates = [...new Set(archived.map((issue) => issue.date))].sort().reverse();
      const editions = new Array(dates.length);
      let next = 0;
      const workers = Array.from({ length: Math.min(4, dates.length) }, async () => {
        while (next < dates.length) {
          const index = next++;
          try {
            editions[index] = await loadIssue(dates[index]);
          } catch {
            // One unavailable edition should not hide the rest of the archive.
          }
        }
      });
      await Promise.all(workers);
      aggregateEditions = editions.filter(Boolean);
      aggregateFailures = dates.length - aggregateEditions.length;
    })().finally(() => { aggregateWork = undefined; });
    return aggregateWork;
  }

  function parseUrlState(pathname = window.location.pathname, search = window.location.search,
      historyState = window.history.state) {
    const params = new URLSearchParams(isLocalFile ? window.location.hash.slice(1) : search);
    const pathDate = dateInPath(pathname);
    const date = [pathDate, params.get("date")].find(isIsoDate);
    const pathCategory = categoryInPath(pathname);
    const categoryParam = params.get("category");
    const category = pathCategory ?? (Object.hasOwn(categoryById, categoryParam) ? categoryParam : "all");
    const query = params.get("q")?.trim() ?? "";
    const home = normalizedPath(pathname) === dailyHome;
    const all = params.get("view") === "all" || params.get("scope") === "all" || Boolean(pathCategory) ||
      (home && (Boolean(query) || historyState?.martiniAggregate === true));
    const topic = params.get("topic");
    return {
      date: date ?? (all ? null : defaultDate),
      category,
      topic: categoryById[category]?.topics?.includes(topic) ? topic : "",
      source: params.get("source") ?? "",
      query,
      showFavorites: params.get("view") === "favorites"
    };
  }

  function pageUrl(route, { explicitAll = false } = {}) {
    const { date, category, topic, query, source, showFavorites } = route;
    const params = new URLSearchParams();
    const pathname = !onDailySite ? window.location.pathname : date ? issuePath(date) :
      category === "all" ? dailyHome : categoryPath(category);
    if (!onDailySite && date && date !== defaultDate) params.set("date", date);
    if (category !== "all" && (!onDailySite || date)) params.set("category", category);
    if (topic) params.set("topic", topic);
    if (query) params.set("q", query);
    if (source) params.set("source", source);
    if (showFavorites) {
      params.set("view", "favorites");
      if (!date && (!onDailySite || category === "all")) params.set("scope", "all");
    } else if (!date && (!onDailySite || (category === "all" && (explicitAll || params.size)))) {
      params.set("view", "all");
    }
    const separator = isLocalFile ? "#" : "?";
    return params.size ? `${pathname}${separator}${params}` : pathname;
  }

  function syncUrl(mode) {
    const anchor = mode === "replace" ? issueArticleHash() : "";
    const current = `${window.location.pathname}${window.location.search}${window.location.hash}`;
    const defaultHome = mode === "replace" && onDailySite && (current === dailyHome || /^\/daily\/\?lang=(en|zh)$/.test(current)) &&
      state.date === defaultDate && state.category === "all" &&
      !state.topic && !state.query && !state.source && !state.showFavorites;
    // Keep the canonical homepage in the address bar while showing the latest edition.
    const href = defaultHome ? dailyHome : pageUrl(state) + anchor;
    const historyState = { ...window.history.state, martiniAggregate: onDailySite && state.date === null && state.category === "all" };
    if (mode === "push" && href !== current) window.history.pushState(historyState, "", href);
    else if (href !== current || window.history.state?.martiniAggregate !== historyState.martiniAggregate) {
      window.history.replaceState(historyState, "", href);
    }
  }

  function viewArticles() {
    return state.date ? issueCache.get(state.date)?.articles ?? [] : (aggregateEditions ?? []).flatMap(({ articles }) => articles);
  }

  function issueArticleHash() {
    const hash = window.location.hash;
    return !isLocalFile && /^#article-[a-z0-9][a-z0-9_-]*$/i.test(hash) ? hash : "";
  }

  function scrollToIssueArticle() {
    const hash = issueArticleHash();
    if (hash) document.getElementById(hash.slice(1))?.scrollIntoView({ behavior: "instant" });
  }

  function getVisibleArticles() {
    const normalizedQuery = state.query.toLocaleLowerCase("zh-CN");
    return viewArticles().filter((article) => {
      if (state.source && article.source !== state.source) return false;
      const categoryMatches = state.category === "all" || article.category === state.category;
      const topicMatches = !state.topic || article.topic === state.topic;
      if (!normalizedQuery) return categoryMatches && topicMatches;
      const fields = [article.title, article.summary, article.source, article.sourceType, article.topic,
        article.book?.title, article.book?.author, article.book?.publisher, article.book?.genre, article.book?.isbn,
        article.podcast?.participants, ...article.tags];
      const haystack = fields.flatMap(value => value && language ? [value, language.text(value)] : [value])
        .join(" ")
        .toLocaleLowerCase("zh-CN");
      const queryMatches = !normalizedQuery || haystack.includes(normalizedQuery);
      return categoryMatches && topicMatches && queryMatches;
    });
  }

  function renderCategoryList() {
    const issue = issueCache.get(state.date);
    const counts = state.date ? issue && countCategories(issue.articles) : archiveCategoryCounts;
    const rows = [
      { id: "all", name: "全部内容", count: state.date ? issue?.articles.length : archiveArticleCount },
      ...data.categories.map((category) => ({ ...category, count: counts && (counts[category.id] ?? 0) }))
    ];
    $("#category-list").innerHTML = rows.map((row) => {
      const active = !state.showFavorites && !state.source && state.category === row.id;
      const attributes = `class="filter-item ${active ? "is-active" : ""}" data-category="${row.id}"`;
      const count = row.count === undefined ? "—" : String(row.count).padStart(2, "0");
      const contents = `<span>${row.name}</span><span>${count}</span>`;
      if (onDailySite) {
        const href = escapeHtml(pageUrl({ ...state, category: row.id, source: "", topic: "", showFavorites: false }, { explicitAll: true }));
        return `<a ${attributes} href="${href}" aria-current="${active ? "true" : "false"}">${contents}</a>`;
      }
      return `<button ${attributes} type="button" aria-pressed="${active}">${contents}</button>`;
    }).join("");
  }

  function renderTopicFilter() {
    const category = categoryById[state.category];
    const topics = category?.topics;
    const filter = $("#topic-filter");
    if (onDailySite && category?.id === "daily-books") {
      filter.hidden = false;
      filter.setAttribute("aria-label", "书籍导航");
      filter.innerHTML = `<a class="button" href="${dailyHome}topics/books/">书籍专题</a>`;
      return;
    }
    filter.hidden = !topics;
    if (topics) filter.setAttribute("aria-label", `${category.name}主题`);
    filter.innerHTML = topics ? ["", ...topics].map((topic) => `
      <button class="topic-button" type="button" data-topic="${topic}" aria-pressed="${state.topic === topic}">
        ${topic || "全部主题"}
      </button>
    `).join("") : "";
  }

  function archiveDateRange(expanded) {
    // Read today's calendar date in the site's timezone, then use UTC for day arithmetic.
    const parts = archiveDateFormatter.formatToParts(new Date());
    const { year, month, day } = Object.fromEntries(parts.map(({ type, value }) => [type, Number(value)]));
    const today = new Date(Date.UTC(year, month - 1, day));
    let first = new Date(Date.UTC(year, month - 1, day - 6));
    if (expanded) {
      const earlierMonth = month - 1 - 3;
      const lastDay = new Date(Date.UTC(year, earlierMonth + 1, 0)).getUTCDate();
      first = new Date(Date.UTC(year, earlierMonth, Math.min(day, lastDay)));
    }
    return { first: first.toISOString().slice(0, 10), today: today.toISOString().slice(0, 10) };
  }

  function renderArchiveList() {
    const expanded = state.archiveExpanded;
    const expandedIndex = expanded ? (legacyArchive ? data.issues : readRecentArchive()) : undefined;
    const { first, today } = archiveDateRange(Boolean(expandedIndex));
    const issues = (expandedIndex ?? data.issues).filter(({ date }) => first <= date && date <= today);
    const rows = issues.map(({ date, count }) => {
      const active = !state.showFavorites && state.date === date;
      const attributes = `class="archive-item ${active ? "is-active" : ""}" data-date="${date}" aria-current="${active ? "date" : "false"}"`;
      const contents = `<span>${formatShortDate(date)}</span><span>${count ?? issueCache.get(date)?.articles.length ?? 0}</span>`;
      return onDailySite
        ? `<a ${attributes} href="${escapeHtml(pageUrl({ ...state, date, showFavorites: false }))}">${contents}</a>`
        : `<button ${attributes} type="button">${contents}</button>`;
    }).join("");
    const allActive = !state.showFavorites && !state.date;
    const allAttributes = `id="archive-all-dates" class="archive-item${allActive ? " is-active" : ""}" data-date="all" data-clear-date aria-current="${allActive ? "true" : "false"}"`;
    const allContents = `<span>全部日期</span><span>${archiveArticleCount}</span>`;
    const all = onDailySite
      ? `<a ${allAttributes} href="${escapeHtml(pageUrl({ ...state, date: null, showFavorites: false }, { explicitAll: true }))}">${allContents}</a>`
      : `<button ${allAttributes} type="button">${allContents}</button>`;
    $("#archive-list").innerHTML = all + (rows || `<p class="archive-empty">近 ${expandedIndex ? "3 个月" : "7 天"}暂无新一期</p>`);
    const toggle = $("#archive-toggle");
    toggle.textContent = expanded ? "show less" : "show more";
    toggle.setAttribute("aria-expanded", String(expanded));
    const fullArchive = $("#archive-all");
    fullArchive.hidden = !expanded;
    if (onDailySite) {
      const params = new URLSearchParams();
      if (state.category !== "all") params.set("category", state.category);
      fullArchive.href = `${dailyHome}archive/${params.size ? `?${params}` : ""}`;
    }
    const status = $("#archive-load-status");
    if (status) {
      status.textContent = expanded && archivePending ? "正在加载近 3 个月的归档…" :
        expanded && archiveFailed ? "归档暂时无法加载，收起后可重试。" : "";
    }
  }

  async function toggleArchive() {
    if (onOpportunities) return;
    state.archiveExpanded = !state.archiveExpanded;
    if (!state.archiveExpanded || legacyArchive || readRecentArchive()) {
      renderArchiveList();
      return;
    }
    archivePending = true;
    archiveFailed = false;
    renderArchiveList();
    try {
      await requestDataScript("./data/three-months.js", readRecentArchive);
    } catch {
      archiveFailed = true;
    } finally {
      archivePending = false;
      renderArchiveList();
    }
  }

  function renderSources() {
    const counts = new Map();
    for (const { source, category } of viewArticles()) {
      if (!state.date && state.category !== "all" && category !== state.category) continue;
      counts.set(source, (counts.get(source) ?? 0) + 1);
    }
    $("#source-list").innerHTML = [...counts]
      .sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]))
      .map(([source, count]) => `
        <button class="source-item" type="button" data-source="${escapeHtml(source)}"
          aria-pressed="${source === state.source}" aria-controls="section-stack">
          <span>${escapeHtml(source)}</span><span>${count}</span>
        </button>
      `).join("");
    $("#selected-source").textContent = state.source;
  }

  const aggregateTitle = () => categoryById[state.category]?.name ?? "全部内容";

  function renderColumnSubscribe() {
    const box = $("#column-subscribe");
    if (!box || onOpportunities) return;
    const category = !state.showFavorites && state.category !== "all" ? categoryById[state.category] : null;
    box.hidden = !category;
    if (!category) {
      box.replaceChildren();
      return;
    }
    const link = document.createElement("a");
    link.className = "button";
    link.id = "column-subscribe-link";
    link.href = `${dailyHome}${category.id}/rss.xml`;
    link.textContent = `订阅 马天尼DAILY · ${category.name}`;
    box.replaceChildren(link);
  }

  function renderHero(available) {
    const title = $("#issue-title");
    const navigation = $(".issue-nav");
    const topline = $(".hero-topline > span:first-child");
    navigation.hidden = !state.date;
    $("#source-title").textContent = state.date ? "本期来源" : "来源";
    topline.textContent = state.date ? "DAILY ISSUE" : "DAILY INDEX";
    if (!state.date) {
      $("#issue-index").textContent = "ALL DATES";
      title.textContent = aggregateTitle();
      const cards = viewArticles().filter(({ category }) => state.category === "all" || category === state.category);
      const dates = new Set(cards.map(({ issueDate }) => issueDate));
      $("#issue-summary").textContent = available ? `${dates.size} 期 · ${cards.length} 条内容` : "";
      return;
    }

    const edition = issueCache.get(state.date);
    const issue = edition?.issue;
    const articles = edition?.articles ?? [];
    const sections = new Set(articles.map((article) => article.category)).size;
    $("#issue-index").textContent = issue ? `ISSUE ${issue.number}` : "";
    const time = document.createElement("time");
    time.dateTime = state.date;
    time.textContent = formatIssueDate(state.date);
    title.replaceChildren(time);
    $("#issue-summary").textContent = available ? `${weekdayFormatter.format(toDate(state.date))} · ${sections} 个栏目 · ${articles.length} 条内容` : "";
    for (const [id, date] of [["#prev-issue", issue?.previousDate], ["#next-issue", issue?.nextDate]]) {
      const control = $(id);
      if (control.tagName === "A") {
        if (date) control.href = pageUrl({ ...state, date, showFavorites: false });
        else control.removeAttribute("href");
        control.setAttribute("aria-disabled", String(!date));
      } else {
        control.disabled = !date;
      }
    }
  }

  function bookAnalysisPrompt(article) {
    const book = article.book;
    return [
      `请用中文解读《${book.title || article.title}》。作者：${book.author}。版本：${book.edition}${book.isbn ? `，ISBN ${book.isbn}` : ""}。`,
      `出版方页面：${article.url}`,
      ...(book.preview ? [`出版社试读：${book.preview}`] : []),
      ...(book.startHere ? [`本期阅读入口：${book.startHere}`] : []),
      ...(article.supportingSource ? [`补充书目：${article.supportingSource.url}`] : []),
      "",
      "先给三句话结论，再按以下问题展开。请联网核对可查资料，并在相关段落附上来源链接。",
      "1. 为什么值得读，适合谁？举例说明它写得好的原因，以及与同主题作品相比的独特之处。",
      "2. 豆瓣评分是多少？核对书名、作者和对应版本。给出豆瓣链接、分数、评分人数和查询日期。如果只能找到另一版本，标明版本差异。无法核验时直说。",
      "3. 哪些内容有道理、有价值？选出最重要的观点，说明背后的推理或证据、适用范围和有代表性的反例。区分作者主张、外部研究和你的解读。",
      "4. 选一到两处有价值的片段，解释为何重要。短引文须经原文或正式试读核对，全篇英文至多 25 词，中文至多 40 字。标注原文语言和可确认的章节或页码。找不到原文时，只做标明的转述。",
      "5. 与书相关的人有什么见解？找作者访谈、研究者、书评人或书中相关人物的公开观点。说明是谁、在哪里说的，比较分歧，分清直接引语和转述。",
      "6. 作者是谁，为什么写这本书？用一两个可核实的生平故事说明写作动机、成书的历史或学术背景，以及作者与书中人物、事件或观点的关系。有资料就说清，推断请标明。若不适用可略过。",
      "7. 有哪些能启发我的思考和做法？如果已有我的兴趣或目标，可结合它们。否则给出几种适用场景。最后给三个可继续追问的问题和一个我能尝试的小实践。",
      "遇到缺失或矛盾的资料，请指出不确定之处。优先用出版社、可核验的试读、作者访谈、学术来源及可靠书评。"
    ].join("\n");
  }

  function podcastAnalysisPrompt(article) {
    const podcast = article.podcast;
    return [
      `请用中文解读这集播客《${article.title}》。节目：${article.source}。主持人与嘉宾：${podcast.participants}。${article.publishedAt ? `首发：${article.publishedAt}。` : ""}时长：${podcast.duration}。`,
      `官方单集页：${article.url}`,
      ...(podcast.listenUrl && podcast.listenUrl !== article.url ? [`收听：${podcast.listenUrl}`] : []),
      ...(article.supportingSource ? [`${article.supportingSource.label}：${article.supportingSource.url}`] : []),
      "",
      "先说明你查阅了哪些材料，再用三句话概括本集。优先用官方音频、逐字稿或节目笔记，并在具体内容后附来源链接。",
      "1. 为什么值得听，适合谁？说清这集的独特之处，以及它回答了什么具体问题。",
      "2. 选出最有价值的三个观点，说明是谁提出的、用了什么证据、有哪些分歧或局限。区分节目观点、独立证据和你的分析。",
      "3. 推荐一两段值得跳听的片段，解释其价值。只有在音频或带时间标记的逐字稿中核实后才标时间点；引用须逐字核对，且只摘录必要的短句。",
      "4. 介绍与本集有关的主持人或嘉宾经历，以及选题背景。若有可核实的赞助、投资或其他利益关系，解释它可能如何影响节目视角。",
      "5. 提出我能带走的启发、一个可尝试的做法，以及两个值得继续追问的问题。",
      "若只能查看节目简介，请标明解读范围；无法核验的引文、时间戳和节目内容请略过。需要逐段解读时，请我提供逐字稿或片段。"
    ].join("\n");
  }

  function isResearchPaper(article) {
    return article.paper === true || article.peerReviewed === true ||
      /^预印本(?:$|[\s·／/（(：:])/.test(article.evidence ?? "");
  }

  function paperAnalysisPrompt(article) {
    const template = window.MARTINI_PAPER_PROMPT;
    if (typeof template !== "string") return "";
    return template.replace("【论文材料】", () => "【论文材料】\n本期收录的论文链接：" + article.url);
  }

  function escapeHtml(value) {
    return value.replaceAll("&", "&amp;").replaceAll("<", "&lt;").replaceAll(">", "&gt;").replaceAll('"', "&quot;");
  }

  function analysisActions(article, prompt, { copyOnOpen } = {}) {
    const chat = new URL("https://chatgpt.com/");
    if (!copyOnOpen) chat.searchParams.set("q", prompt);
    const title = escapeHtml(article.title);
    const copyAction = copyOnOpen ? ' data-copy-paper-prompt title="复制完整提示词并打开 ChatGPT"' : "";
    const linkDescription = copyOnOpen ? "复制提示词并在新标签页打开" : "新标签页";

    return {
      link: `<a class="original-link button analysis-link" href="${chat.href}" target="_blank" rel="noopener noreferrer"${copyAction} aria-label="用 ChatGPT 解读《${title}》（${linkDescription}）">用 ChatGPT 解读</a>`,
      disclosure: `
        <details class="analysis-prompt">
          <summary>查看或复制提示词</summary>
          <label>
            <span class="sr-only">《${title}》的解读提示词</span>
            <textarea rows="7" readonly>${escapeHtml(prompt)}</textarea>
          </label>
          <button class="button" type="button" data-copy-prompt>复制提示词</button>
          <span class="prompt-status" role="status"></span>
        </details>`
    };
  }

  function favoriteButton(article) {
    const saved = favoriteIds.has(article.id);
    return `
      <button class="button favorite-toggle" type="button" data-favorite aria-pressed="${saved}" aria-label="收藏：${escapeHtml(article.title)}">
        <span class="favorite-star" aria-hidden="true">${saved ? "★" : "☆"}</span><span>收藏</span>
      </button>
      <span class="favorite-feedback" role="status"></span>
    `;
  }

  function englishPrompt(article) {
    const book = article.book;
    const episode = article.podcast;
    const task = book
      ? "Check the author, edition and publisher. Explain why this book is distinctive, the author’s life and motivation, historical context, key passages with citations, informed criticism and questions for applying its ideas. Give a Douban rating only for the verified edition, with the date checked."
      : episode
        ? "Identify the hosts, guests and episode. Distinguish the speakers’ claims from independent evidence. Explain the strongest arguments, counterpoints, practical implications and open questions. Use verified timestamps; tell me if you could only read the show notes."
        : "Read this paper closely for a scientifically literate non-specialist. Identify the version, authors, publication status and DOI. State what you could access. Give a one-minute overview, context, hypotheses, design, methods, effect sizes and uncertainties, then walk through the key figures. Map claims to evidence, assumptions and alternative explanations. Assess causality, limitations and reproducibility. Distinguish the authors’ conclusions from your interpretation. End with what is supported, what remains uncertain and 3–5 locations to revisit. Quote only short, verifiable phrases with precise locations.";
    return ["Write in English. Check primary sources and link them. Do not invent missing details.", task,
      language.text(article.title), article.url, book?.isbn, book?.preview, episode?.listenUrl].filter(Boolean).join("\n");
  }

  function articleCard(article, inFavorites = false, inAggregate = false) {
    const book = article.book;
    const bookDetails = book ? [book.author, book.edition, book.publisher, book.genre, book.isbn && `ISBN ${book.isbn}`]
      .filter(Boolean).map(escapeHtml).join(" · ") : "";
    const bookGuide = book?.whyRead ? `<dl class="book-reading-guide">
      <div><dt>为什么值得读</dt><dd class="reading-reason">${escapeHtml(book.whyRead)}</dd></div>
      <div><dt>建议从哪里开始</dt><dd>${escapeHtml(book.startHere)}</dd></div>
    </dl>` : "";
    const isPractice = article.somaFlow?.kind === "practice";
    const reflection = isPractice ? article.somaFlow.reflection : "";
    const readingGuide = isPractice
      ? (reflection ? `<p class="practice-reflection"><strong lang="en">Reflection</strong> ${escapeHtml(reflection)}</p>` : "")
      : (article.whyRead && !bookGuide
        ? `<p class="reading-reason"><strong>值得看</strong> ${escapeHtml(article.whyRead)}</p>` : "");
    const podcast = article.podcast;
    const paper = !book && !podcast && isResearchPaper(article);
    const prompt = english && (book || podcast || paper) ? englishPrompt(article)
      : book ? bookAnalysisPrompt(article)
      : podcast ? podcastAnalysisPrompt(article)
      : paper ? paperAnalysisPrompt(article) : "";
    const analysis = prompt ? analysisActions(article, prompt, { copyOnOpen: paper }) : null;
    const audioPlayer = audioPlayers.get(article.id) || "";
    const visual = sourceVisuals.get(article.id) || "";
    const primaryLabel = podcast && !audioPlayer ? "收听本集" : book ? "查看书籍"
      : isPractice ? "查看练习依据" : "阅读原文";
    const primaryUrl = audioPlayer ? article.url : podcast?.listenUrl || article.url;
    const detailHref = publicArticles.has(article.id) ? `${dailyHome}articles/${encodeURIComponent(article.id)}/` : "";
    const episodeLink = audioPlayer && podcast?.listenUrl && podcast.listenUrl !== article.url
      ? `<a class="supporting-link" href="${escapeHtml(podcast.listenUrl)}" target="_blank" rel="noopener noreferrer">${english ? "External player" : "站外播放"} ↗</a>`
      : podcast && primaryUrl !== article.url ? `
      <a class="supporting-link" href="${article.url}" target="_blank" rel="noopener noreferrer">单集详情</a>
    ` : "";
    const tagMarkup = article.tags.map((tag) => `<span>${tag}</span>`).join("");
    const supportingLink = !detailHref && article.supportingSource ? `
      <a class="supporting-link" href="${article.supportingSource.url}" target="_blank" rel="noopener noreferrer">${article.supportingSource.label}</a>
    ` : "";
    const editionHref = onDailySite ? issuePath(article.issueDate)
      : `${escapeHtml(window.location.pathname)}${isLocalFile ? "#" : "?"}date=${article.issueDate}`;
    const issueLink = inFavorites ? `
      <a class="favorite-issue-link" href="${editionHref}">收录于 ${formatShortDate(article.issueDate)}</a>
    ` : "";
    const articleId = escapeHtml(article.id);
    const somaFlow = article.somaFlow ? ` data-somaflow="${escapeHtml(article.somaFlow.kind)}"` : "";
    const articleTitle = escapeHtml(article.title);
    const titleMarkup = detailHref
      ? `<a class="public-card-title article-title-link" href="${detailHref}">${articleTitle}</a>` : articleTitle;
    const category = categoryById[article.category];
    const categoryBadge = inAggregate && category ? (onDailySite
      ? `<a class="card-category" data-category="${category.id}" href="${escapeHtml(pageUrl({ ...state, category: category.id, topic: "", source: "" }))}">${escapeHtml(category.name)}</a>`
      : `<button class="card-category" data-category="${category.id}" type="button">${escapeHtml(category.name)}</button>`)
      : "";
    return `
      <article class="article-card${visual ? " has-image" : article.textOnly && !audioPlayer ? " is-text-only" : ""}${book ? " is-book" : ""}" data-article-id="${articleId}"${somaFlow}${inFavorites ? "" : ` id="article-${articleId}"`}>
        <div class="card-body">
          <div class="card-meta">
            <span class="source-name">${article.source}</span>
            ${article.publishedAt ? `<time datetime="${article.publishedAt}">${article.publishedAt}${article.dateLabel ? ` ${escapeHtml(english ? language.text(article.dateLabel) : article.dateLabel)}` : ""}</time>` : ""}
            ${article.topic ? `<span class="card-topic">${article.topic}</span>` : ""}
            <span class="evidence ${article.peerReviewed ? "is-reviewed" : ""}">${article.evidence ?? article.sourceType ?? ""}</span>
            ${categoryBadge}
            ${issueLink}
          </div>
          <h3>${titleMarkup}</h3>
          ${bookDetails ? `<p class="book-details">${bookDetails}</p>` : ""}
          ${podcast ? `<p class="podcast-details">${podcast.participants} · ${podcast.duration}</p>` : ""}
          <p class="card-summary">${article.summary}</p>${readingGuide}${bookGuide}
          <div class="card-footer">
            <div class="tag-list" aria-label="关键词">${tagMarkup}</div>
            <div class="card-links">
              <a class="original-link button" href="${primaryUrl}" target="_blank" rel="noopener noreferrer" aria-label="${primaryLabel}：${article.title}">${primaryLabel}</a>
              ${analysis?.link || ""}
              ${episodeLink}
              ${supportingLink}
              ${favoriteButton(article)}
            </div>
            ${analysis?.disclosure || ""}
          </div>
        </div>
        ${audioPlayer}${visual}
      </article>
    `;
  }

  function addCardVisuals(container, articles) {
    const byId = new Map(articles.map((article) => [article.id, article]));
    for (const card of container.querySelectorAll(".article-card")) {
      const article = byId.get(card.dataset.articleId);
      if (article) addSourceVisual(card, article);
    }
  }

  function syncFavoriteControls() {
    $("#favorites-count").textContent = favoriteIds.size;
    $("#favorites-count").hidden = !account?.getProfile();
    $("#favorites-open").setAttribute("aria-pressed", String(state.showFavorites));
    const container = $(state.showFavorites ? "#favorite-list" : "#section-stack");
    for (const button of container.querySelectorAll("[data-favorite]")) {
      const { articleId } = button.closest(".article-card").dataset;
      const saved = favoriteIds.has(articleId);
      button.setAttribute("aria-pressed", String(saved));
      if (pendingFavorites.has(articleId)) button.setAttribute("aria-busy", "true");
      else button.removeAttribute("aria-busy");
      button.querySelector(".favorite-star").textContent = saved ? "★" : "☆";
    }
  }

  function renderFavoritesPanel() {
    const message = $("#favorites-empty");
    message.textContent = favoritesStatus === "signed-out" ? "登录后可以查看和同步你的收藏。" :
      favoritesStatus === "unavailable" ? "暂时无法读取账号收藏，请稍后重试。" :
      favoriteRecords === null ? "正在加载收藏…" :
      favoriteRecords.length ? "" : "还没有收藏。点击推荐内容旁的星标，即可加入精选。";
    message.hidden = !message.textContent;
    renderFavoritesActions();
    if (renderedFavorites === favoriteRecords) return;
    renderedFavorites = favoriteRecords;

    const list = $("#favorite-list");
    const focusedCard = document.activeElement?.closest(".article-card");
    const focusIndex = Array.from(list.children).indexOf(focusedCard);
    const records = favoriteRecords ?? [];
    list.innerHTML = records.map((record) => record.article ? articleCard(record.article, true) : `
      <article class="article-card favorite-unavailable" data-article-id="${escapeHtml(record.id)}">
        <div class="card-body">
          <p>${formatShortDate(record.issueDate)}的这条收藏暂时无法读取。</p>
          ${favoriteButton({ id: record.id, title: "这条暂时无法读取的内容" })}
        </div>
      </article>`).join("");
    addCardVisuals(list, records.flatMap(({ article }) => article ? [article] : []));
    if (focusIndex >= 0) {
      const sameCard = Array.from(list.children).find((card) => card.dataset.articleId === focusedCard.dataset.articleId);
      const card = sameCard ?? list.children[Math.min(focusIndex, list.children.length - 1)];
      (card?.querySelector("[data-favorite]") ?? $("#favorites-title")).focus({ preventScroll: true });
    }
  }

  function renderFavoritesActions() {
    const login = $("#favorites-login");
    const importButton = $("#favorites-import");
    const signedIn = Boolean(account?.getProfile());
    login.hidden = favoritesStatus !== "signed-out";
    importButton.hidden = !signedIn || !legacyAvailable;
    importButton.disabled = importPending;
    $("#favorites-account-actions").hidden = login.hidden && importButton.hidden && !$("#favorites-import-status").textContent;
  }

  async function loadLegacyAvailability() {
    const request = ++localImportRequest;
    if (!state.showFavorites || !account?.getProfile() || !localFavorites) return;
    try {
      const local = await localFavorites.metadata();
      if (request !== localImportRequest || !account.getProfile()) return;
      legacyAvailable = local.some(({ id }) => !favoriteIds.has(id));
      renderFavoritesActions();
    } catch {
      // An unavailable browser store does not affect account favorites.
    }
  }

  function validFavorite(record) {
    return typeof record?.id === "string" && record.id.length > 0 && record.id.length <= 160 && isIsoDate(record.issueDate);
  }

  async function refreshFavorites() {
    const request = ++favoritesRequest;
    const withArticles = state.showFavorites;
    await account?.ready();
    const profile = account?.getProfile();
    if (request !== favoritesRequest) return;
    if (!profile || !favorites) {
      favoriteIds = new Set();
      favoriteRecords = null;
      favoritesStatus = "signed-out";
      if (state.showFavorites) renderFavoritesPanel();
      syncFavoriteControls();
      return;
    }

    try {
      const records = (await (withArticles ? favorites.list() : favorites.metadata())).filter(validFavorite);
      if (request !== favoritesRequest || account.getProfile()?.id !== profile.id) return;
      favoriteIds = new Set(records.map(({ id }) => id));
      if (withArticles && state.showFavorites) {
        const dates = [...new Set(records.map(({ issueDate }) => issueDate))];
        await Promise.allSettled(dates.map(loadIssue));
        if (english) await language.prepare(dates);
        if (request !== favoritesRequest || account.getProfile()?.id !== profile.id) return;
        const hydrated = records.map((record) => ({
          ...record,
          article: issueCache.get(record.issueDate)?.articles.find(({ id }) => id === record.id)
        }));
        const unchanged = favoriteRecords?.length === hydrated.length && hydrated.every((record, index) => {
          const previous = favoriteRecords[index];
          return previous.id === record.id && previous.issueDate === record.issueDate && previous.savedAt === record.savedAt && previous.article === record.article;
        });
        if (!unchanged) favoriteRecords = hydrated;
      } else {
        favoriteRecords = null;
      }
      favoritesStatus = "ready";
    } catch {
      if (request !== favoritesRequest) return;
      favoritesStatus = "unavailable";
    }
    if (state.showFavorites) renderFavoritesPanel();
    syncFavoriteControls();
    if (state.showFavorites) void loadLegacyAvailability();
  }

  async function toggleFavorite(button) {
    const card = button.closest(".article-card");
    const { articleId } = card.dataset;
    if (pendingFavorites.has(articleId)) return;
    let record = state.showFavorites ? favoriteRecords?.find(({ id }) => id === articleId) :
      viewArticles().find(({ id }) => id === articleId);
    if (!record && !state.showFavorites) {
      const date = card.closest(".issue-date-group")?.dataset.issueDate ?? state.date;
      if (!isIsoDate(date)) return;
      const edition = await loadIssue(date).catch(() => null);
      record = edition?.articles.find(({ id }) => id === articleId);
    }
    if (!record || pendingFavorites.has(articleId)) return;

    const feedback = button.nextElementSibling;
    feedback.textContent = "";
    const marker = Symbol();
    pendingFavorites.set(articleId, marker);
    syncFavoriteControls();
    try {
      await account?.ready();
      const profile = account?.getProfile();
      if (!profile || !favorites) {
        window.MartiniProfile?.requestLogin(button, "完成登录后，会继续收藏这条内容。", record);
        return;
      }
      if (favoritesStatus !== "ready") await refreshFavorites();
      if (favoritesStatus !== "ready") throw new Error("收藏数据库不可用");
      if (account.getProfile()?.id !== profile.id) return;
      const save = !favoriteIds.has(articleId);
      await favorites.set(record, save);
      if (account.getProfile()?.id !== profile.id) return;
      if (save) favoriteIds.add(articleId);
      else favoriteIds.delete(articleId);
      $("#favorites-status").textContent = save ? "已加入精选" : "已取消收藏";
    } catch {
      feedback.textContent = "收藏操作未完成，请稍后重试。";
      $("#favorites-status").textContent = feedback.textContent;
    } finally {
      if (pendingFavorites.get(articleId) === marker) pendingFavorites.delete(articleId);
      syncFavoriteControls();
    }
  }

  function renderAccountFavorites() {
    const profileId = account?.getProfile()?.id ?? null;
    if (profileId !== favoriteOwner) {
      favoriteOwner = profileId;
      favoritesRequest += 1;
      localImportRequest += 1;
      favoriteIds = new Set();
      favoriteRecords = null;
      legacyAvailable = false;
      pendingFavorites.clear();
      favoritesStatus = profileId === null ? "signed-out" : "loading";
      $("#favorites-import-status").textContent = "";
      renderFavoritesPanel();
      syncFavoriteControls();
    }
    void refreshFavorites();
  }

  async function importBrowserFavorites() {
    const profile = account?.getProfile();
    if (!profile || !favorites || !localFavorites || importPending) return;
    importPending = true;
    let attempted = 0;
    const status = $("#favorites-import-status");
    status.textContent = "正在导入…";
    renderFavoritesActions();
    try {
      const records = (await localFavorites.metadata()).filter((record) => validFavorite(record) && !favoriteIds.has(record.id));
      if (account.getProfile()?.id !== profile.id) return;
      for (let start = 0; start < records.length; start += 100) {
        if (account.getProfile()?.id !== profile.id) return;
        await favorites.import(records.slice(start, start + 100));
        attempted += 1;
      }
      if (account.getProfile()?.id !== profile.id) return;
      status.textContent = records.length ? "已导入此浏览器的收藏。" : "此浏览器的收藏已在账号中。";
      await refreshFavorites();
    } catch {
      if (account.getProfile()?.id === profile.id) {
        status.textContent = attempted ? "已导入部分收藏。可以稍后重试导入剩余内容。" : "导入未完成，请稍后重试。";
        await refreshFavorites();
      }
    } finally {
      importPending = false;
      renderFavoritesActions();
    }
  }

  async function restorePendingStar() {
    await account?.ready();
    const profile = account?.getProfile();
    let record;
    try {
      const pending = window.sessionStorage.getItem(pendingStarKey);
      if (!pending) return;
      window.sessionStorage.removeItem(pendingStarKey);
      record = JSON.parse(pending);
    } catch {
      return;
    }
    if (!profile || !account.signedInThisLoad?.() || !validFavorite(record) || typeof record.pathname !== "string" ||
        !Number.isFinite(record.expiresAt) || record.expiresAt < Date.now()) return;
    const pendingDate = dateInPath(record.pathname);
    const pendingCategory = categoryInPath(record.pathname);
    const previousRoot = normalizedPath(record.pathname) === dailyHome;
    const matches = onDailySite
      ? (pendingDate && pendingDate === state.date && pendingDate === record.issueDate) ||
        (pendingCategory && !state.date && pendingCategory === state.category) ||
        (previousRoot && (!state.date && state.category === "all" || state.date === record.issueDate))
      : record.pathname === window.location.pathname;
    if (!matches) return;
    try {
      const edition = await loadIssue(record.issueDate);
      const article = edition.articles.find(({ id }) => id === record.id);
      if (!article || account.getProfile()?.id !== profile.id) return;
      await favorites.set(article, true);
      if (account.getProfile()?.id === profile.id) $("#favorites-status").textContent = "已加入精选";
    } catch {
      if (account.getProfile()?.id === profile.id) $("#favorites-status").textContent = "未能完成收藏，请再点一次收藏。";
    }
  }

  function addSourceVisual(card, article) {
    if (sourceVisuals.has(article.id)) return;
    const image = article.image;
    if (!image) return;

    const linkOnly = image.display === "link" || (article.issueDate === "2026-12-24" && [
      "addac322", "assisttext", "exquis", "gendy", "glayden", "glover", "jam",
      "jambot", "lab-tian", "meetup", "mimu", "muro", "virtualkeys"
    ].includes(article.id));
    if (linkOnly && !image.src) {
      if (!audioPlayers.has(article.id)) card.classList.add("is-text-only");
      const actions = card.querySelector(".card-links");
      if (actions && image.page && image.page !== article.url) {
        const source = document.createElement("a");
        source.className = "original-link supporting-link";
        source.href = image.page;
        source.target = "_blank";
        source.rel = "noopener noreferrer";
        source.textContent = image.alt || (english ? "Open source media" : "查看原站媒体");
        actions.append(source);
      }
      return;
    }

    let credit;
    if (!card.querySelector(".article-title-link") && image.credit) {
      credit = document.createElement("a");
      credit.className = "image-credit";
      credit.href = image.license || image.page || article.url;
      credit.target = "_blank";
      credit.rel = "noopener noreferrer";
      credit.textContent = image.credit;
      card.querySelector(".card-meta").append(credit);
    }
    card.classList.add("has-image");

    if (image.embed && !linkOnly) {
      const player = document.createElement("iframe");
      player.title = image.alt;
      player.loading = "lazy";
      player.referrerPolicy = "strict-origin-when-cross-origin";
      player.allow = "encrypted-media; picture-in-picture";
      player.allowFullscreen = true;
      player.src = image.embed;
      const panel = document.createElement("div");
      panel.className = "card-visual media-embed";
      if (image.display === "square") panel.classList.add("media-embed-square");
      panel.append(player);
      card.append(panel);
      return;
    }

    const link = document.createElement("a");
    link.className = "card-visual";
    link.href = image.page || article.url;
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    link.title = image.credit;
    link.setAttribute("aria-label", `查看图片来源：${image.alt}（${image.credit}）`);

    const picture = document.createElement("img");
    picture.alt = image.alt;
    picture.loading = "lazy";
    picture.decoding = "async";
    picture.referrerPolicy = "no-referrer";
    if (image.display === "contain" || linkOnly) link.classList.add("preserve-image");

    if (!onDailySite) {
      picture.addEventListener("error", () => {
        link.remove();
        credit?.remove();
        card.classList.replace("has-image", "is-text-only");
      }, { once: true });
    }

    link.append(picture);
    card.append(link);
    picture.src = image.src;
  }

  function renderSections() {
    const visible = getVisibleArticles();
    const stack = $("#section-stack");
    if (state.date) {
      stack.innerHTML = data.categories.map((category) => ({
        category,
        articles: visible.filter((article) => article.category === category.id)
      })).filter((group) => group.articles.length).map(({ category, articles }) => `
        <section class="content-section" aria-labelledby="section-${category.id}">
          <div class="section-heading">
            <div>
              <span>${category.short}</span>
              <h2 id="section-${category.id}">${category.name}</h2>
            </div>
            <span class="section-count">${String(articles.length).padStart(2, "0")}</span>
          </div>
          <div class="article-list">${articles.map((article) => articleCard(article)).join("")}</div>
        </section>
      `).join("");
    } else {
      const dates = new Map();
      for (const article of visible) {
        if (!dates.has(article.issueDate)) dates.set(article.issueDate, []);
        dates.get(article.issueDate).push(article);
      }
      stack.innerHTML = [...dates].map(([date, articles]) => {
        const issue = issueCache.get(date)?.issue;
        const href = escapeHtml(pageUrl({ ...state, date, showFavorites: false }));
        return `
          <section class="content-section issue-date-group" data-issue-date="${date}" aria-labelledby="issue-${date}">
            <div class="section-heading">
              <div>
                ${issue?.number ? `<span>第 ${escapeHtml(String(issue.number))} 期</span>` : ""}
                <h2 id="issue-${date}"><a class="public-card-title" href="${href}" data-date="${date}"><time datetime="${date}">${formatIssueDate(date)}</time></a></h2>
              </div>
              <span class="section-count">${String(articles.length).padStart(2, "0")}</span>
            </div>
            <div class="article-list">${articles.map((article) => articleCard(article, false, true)).join("")}</div>
          </section>
        `;
      }).join("");
    }
    addCardVisuals(stack, visible);
    // One dated supplement, regardless of how many book cards match the filter.
    const shown = new Set();
    for (const { category, issueDate, id } of visible) {
      if (category !== "daily-books" || shown.has(issueDate)) continue;
      const entries = issueCache.get(issueDate)?.montaneRead;
      const card = stack.querySelector("#article-" + CSS.escape(id));
      if (!entries?.length || !card) continue;
      shown.add(issueDate);
      const anchor = state.date || state.category === "daily-books" ? card.parentElement : card;
      window.mountMontaneRead?.(anchor, entries, english);
    }

    $("#empty-state").hidden = visible.length > 0;
    $("#empty-state p").textContent = state.date ? "换一个关键词，或查看本期的全部内容。" : "换一个关键词，或查看全部内容。";
    const details = [
      state.category !== "all" ? categoryById[state.category].name : null,
      state.topic || null,
      state.source ? `来源 ${state.source}` : null,
      state.query ? `“${state.query}”` : null
    ].filter(Boolean).join(" · ");
    $("#result-label").textContent = english ? `${visible.length} stories` : details
      ? `${details}，找到 ${visible.length} 条内容`
      : `显示全部 ${visible.length} 条内容`;
  }

  function render({ preserveStatic = false } = {}) {
    const available = state.date ? issueCache.has(state.date) : aggregateEditions !== null;
    if (!preserveStatic || available) renderCategoryList();
    renderArchiveList();
    $(".issue-hero").hidden = state.showFavorites;
    const home = normalizedPath(location.pathname) === dailyHome && !state.showFavorites;
    const intro = $(".home-intro");
    const past = $(".home-editions");
    if (intro) intro.hidden = !home;
    if (past) past.hidden = !home || !state.date;
    $(".sources-section").hidden = state.showFavorites;
    $("#source-filter-bar").hidden = state.showFavorites || !state.source;
    $("#section-stack").hidden = state.showFavorites;
    $("#favorites-panel").hidden = !state.showFavorites;
    if (state.showFavorites) {
      $("#topic-filter").hidden = true;
      $("#empty-state").hidden = true;
      $("#result-label").textContent = "";
      renderFavoritesPanel();
    } else {
      renderTopicFilter();
      if (available || !preserveStatic) {
        renderHero(available);
        renderSources();
        if (available) renderSections();
        else {
          $("#section-stack").replaceChildren();
          $("#empty-state").hidden = true;
          $("#result-label").textContent = "";
        }
      }
    }
    renderColumnSubscribe();
    syncFavoriteControls();
    $("#site-search").value = state.query;
    if (available || state.showFavorites) {
      window.MartiniVisits?.showEdition({
        issueDate: state.date,
        category: state.category,
        favorites: state.showFavorites
      });
    }
  }

  async function navigate(route, { historyMode = "push", preserveStatic = false, scroll = false } = {}) {
    if (onOpportunities) return;
    const selection = ++issueSelection;
    const pageChanged = route.date !== state.date || route.category !== state.category ||
      route.showFavorites !== state.showFavorites;
    Object.assign(state, route);
    syncUrl(historyMode);
    if (selection > 1 && pageChanged) window.MartiniProfile?.showPressSticker?.();
    const status = $("#issue-load-status");
    const { date } = state;
    const needsData = !state.showFavorites && (date ? !issueCache.has(date) : !aggregateEditions || aggregateFailures > 0);
    status.textContent = needsData ? (date ? `正在加载 ${formatIssueDate(date)}的日报…` : "正在加载历史期次…") : "";
    const usePacks = !state.showFavorites && language && (english || state.query);
    if (usePacks && (date || !needsData)) {
      await language.prepare(date ? [date] : aggregateEditions.map(row => row.issue.date));
      if (selection !== issueSelection) return;
    }
    render({ preserveStatic });
    if (scroll) window.scrollTo({ top: 0, behavior: "smooth" });
    if (needsData) {
      try {
        if (date) await loadIssue(date);
        else {
          await loadAggregate();
          if (usePacks) await language.prepare(aggregateEditions.map(row => row.issue.date));
        }
      } catch {
        if (selection !== issueSelection) return;
        status.textContent = date ? `${formatIssueDate(date)}的日报暂时无法加载，请稍后重试。` : "历史期次暂时无法加载，请稍后重试。";
        return;
      }
      if (selection !== issueSelection) return;
      status.textContent = !date && aggregateFailures ? `有 ${aggregateFailures} 期暂时无法加载，刷新页面可重试。` : "";
      render();
    }
    if (state.showFavorites) void refreshFavorites();
  }

  function resetFilters() {
    void navigate({ ...state, showFavorites: false, category: "all", topic: "", query: "", source: "" });
  }

  function focusResults() {
    const heading = $("#section-stack .section-heading h2");
    if (heading) {
      heading.tabIndex = -1;
      heading.focus({ preventScroll: true });
    }
  }

  function setSidebar(open) {
    document.body.classList.toggle("sidebar-open", open);
    $("#menu-button").setAttribute("aria-expanded", String(open));
    if (open) window.setTimeout(() => $("#sidebar-close").focus(), 40);
  }

  document.addEventListener("click", async (event) => {
    if (onOpportunities) return;
    const favorite = event.target.closest("[data-favorite]");
    if (favorite) {
      await toggleFavorite(favorite);
      return;
    }
    const copyButton = event.target.closest("[data-copy-prompt]");
    const paperLink = event.target.closest("[data-copy-paper-prompt]");
    if (copyButton || paperLink) {
      const panel = paperLink
        ? paperLink.closest(".article-card").querySelector(".analysis-prompt")
        : copyButton.closest(".analysis-prompt");
      if (paperLink) panel.open = true;
      const prompt = panel.querySelector("textarea");
      const status = panel.querySelector(".prompt-status");
      try {
        await navigator.clipboard.writeText(prompt.value);
        status.textContent = paperLink ? "已复制完整提示词，请在 ChatGPT 中粘贴。" : "已复制";
      } catch {
        if (paperLink) {
          status.textContent = "自动复制失败，可返回此处复制提示词。";
        } else {
          prompt.focus();
          prompt.select();
          status.textContent = "提示词已选中，可手动复制。";
        }
      }
      return;
    }

    const sourceButton = event.target.closest("#source-list [data-source]");
    if (sourceButton) {
      const { source } = sourceButton.dataset;
      const inMenu = document.body.classList.contains("sidebar-open");
      void navigate({ ...state, source: state.source === source ? "" : source, showFavorites: false });
      setSidebar(false);
      if (inMenu) {
        focusResults();
      } else {
        [...$("#source-list").children].find((button) => button.dataset.source === source)?.focus({ preventScroll: true });
      }
      window.scrollTo({ top: 0, behavior: "smooth" });
      return;
    }

    const categoryButton = event.target.closest("[data-category]");
    const dateButton = event.target.closest("[data-date]");
    const topicButton = event.target.closest("[data-topic]");
    if (categoryButton) {
      if (categoryButton.tagName === "A") {
        if (!isNavigationClick(event)) return;
        event.preventDefault();
      }
      const category = categoryButton.dataset.category;
      if (category !== "all" && !Object.hasOwn(categoryById, category)) return;
      void navigate({ ...state, category, source: "", topic: "", showFavorites: false });
      setSidebar(false);
      return;
    }
    if (topicButton) {
      void navigate({ ...state, topic: topicButton.dataset.topic });
      Array.from($("#topic-filter").children).find((button) => button.dataset.topic === state.topic)?.focus();
      return;
    }
    if (dateButton) {
      if (dateButton.tagName === "A") {
        if (!isNavigationClick(event)) return;
        event.preventDefault();
      }
      const date = dateButton.dataset.date === "all" ? null : dateButton.dataset.date;
      if (date !== null && !isIsoDate(date)) return;
      setSidebar(false);
      void navigate({ ...state, date, showFavorites: false }, { scroll: true });
    }
  });

  $("#search-form").addEventListener("submit", (event) => {
    event.preventDefault();
    const query = $("#site-search").value.trim();
    const searchFromHome = onDailySite && normalizedPath(window.location.pathname) === dailyHome;
    const date = searchFromHome && query ? null : state.date;
    void navigate({ ...state, date, showFavorites: false, query, source: "" });
    setSidebar(false);
  });
  $("#site-search").addEventListener("input", (event) => {
    if (!event.target.value && state.query) {
      void navigate({ ...state, query: "" });
    }
  });
  $("#favorites-open").addEventListener("click", async () => {
    void navigate({ ...state, showFavorites: !state.showFavorites });
    setSidebar(false);
    if (state.showFavorites) {
      $("#favorites-title").focus();
      await account?.ready();
      if (state.showFavorites && !account?.getProfile()) window.MartiniProfile?.requestLogin($("#favorites-login"));
    }
    window.scrollTo({ top: 0 });
  });
  $("#favorites-login").addEventListener("click", (event) => window.MartiniProfile?.requestLogin(event.currentTarget));
  $("#favorites-import").addEventListener("click", importBrowserFavorites);
  $("#archive-toggle").addEventListener("click", toggleArchive);
  $("#source-filter-clear").addEventListener("click", () => {
    void navigate({ ...state, source: "" });
    focusResults();
  });
  $("#empty-reset").addEventListener("click", resetFilters);
  for (const [id, direction] of [["#prev-issue", "previousDate"], ["#next-issue", "nextDate"]]) {
    $(id).addEventListener("click", (event) => {
      if (event.currentTarget.tagName === "A") {
        if (!isNavigationClick(event)) return;
        event.preventDefault();
      }
      const date = issueCache.get(state.date)?.issue[direction];
      if (isIsoDate(date)) void navigate({ ...state, date, showFavorites: false }, { scroll: true });
    });
  }
  const desktopSidebarToggle = $("#desktop-sidebar-toggle");
  if (desktopSidebarToggle) {
    const shell = desktopSidebarToggle.closest(".site-shell");
    desktopSidebarToggle.addEventListener("click", () => {
      const collapsed = shell.toggleAttribute("data-sidebar-collapsed");
      const label = collapsed ? "展开侧栏" : "收起侧栏";
      desktopSidebarToggle.setAttribute("aria-expanded", String(!collapsed));
      desktopSidebarToggle.setAttribute("aria-label", label);
      desktopSidebarToggle.title = label;
    });
    desktopSidebarToggle.hidden = false;
  }
  $("#menu-button").addEventListener("click", () => setSidebar(true));
  $("#sidebar-close").addEventListener("click", () => setSidebar(false));
  $("#scrim").addEventListener("click", () => setSidebar(false));
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") setSidebar(false);
  });

  if (onOpportunities) {
    $("#search-form")?.addEventListener("submit", (event) => event.preventDefault());
  } else {
    if (!onDailySite) document.title = data.site.title;
    else for (const link of document.querySelectorAll(".brand-lockup .brand, .mobile-brand")) link.href = issuePath(defaultDate);
    const initialRoute = parseUrlState();
    const staticTitle = $("#issue-title");
    const preserveStatic = !initialRoute.showFavorites && !initialRoute.topic && !initialRoute.query && !initialRoute.source &&
      (initialRoute.date ? initialRoute.category === "all" && staticTitle.querySelector("time")?.dateTime === initialRoute.date :
        Boolean($("#section-stack .issue-date-group")) &&
        $('#category-list a[aria-current="page"]')?.dataset.category === initialRoute.category);
    void navigate(initialRoute, { historyMode: "replace", preserveStatic }).then(scrollToIssueArticle);
    window.addEventListener("popstate", () => {
      setSidebar(false);
      void navigate(parseUrlState(), { historyMode: "replace" });
    });
    favorites?.subscribe(refreshFavorites);
    account?.subscribe(renderAccountFavorites);
    renderAccountFavorites();
    void restorePendingStar();
  }

  if ("ResizeObserver" in window) {
    const issueHero = $(".issue-hero");
    const sidebar = $("#sidebar");
    new ResizeObserver(() => {
      const height = issueHero.getBoundingClientRect().height;
      if (height) sidebar.style.setProperty("--issue-hero-height", `${height}px`);
    }).observe(issueHero, { box: "border-box" });
  }
})();
