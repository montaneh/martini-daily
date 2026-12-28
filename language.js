// Reading language only. Keep archive IDs, source URLs, identity and saved data intact.
(() => {
  const root = document.documentElement;
  const nativeEnglish = root.lang === "en";
  const preference = "martini.daily.language";
  const requested = new URL(location.href).searchParams.get("lang");
  function remember(lang) {
    try { localStorage.setItem(preference, lang); } catch { /* Use the URL in this tab. */ }
  }
  let preferred;
  try { preferred = localStorage.getItem(preference); } catch {}
  if (requested === "en" || requested === "zh") {
    preferred = requested;
    remember(requested);
  }
  const english = nativeEnglish || preferred === "en";
  if (english) root.lang = "en";
  const script = new URL(document.currentScript.src);
  const packRoot = new URL("data/en/", script);
  const packs = new Map();
  const words = new Map();
  let packStatus = true;
  const labels = {
    "登录已过期，请重新登录。": "Your session expired. Sign in again.",
    "返回的账号资料无法验证，请重新登录。": "Account details could not be verified. Sign in again.",
    "账号服务暂时无法完成请求。": "The account service is temporarily unavailable.",
    "暂时无法确认登录状态，请刷新后重试。": "Couldn’t verify your session. Refresh and try again.",
    "暂时无法完成登录回跳，请重新打开日报后登录。": "Reopen the daily to complete sign-in.",
    "已取消登录。": "Sign-in cancelled.", "GitHub 登录未完成，请重试。": "GitHub sign-in failed. Try again.",
    "登录请求已失效，请在原来的标签页重新登录。": "Sign in again from the original tab.",
    "当前浏览器无法保存登录状态，请允许会话存储后重试。": "Allow session storage and sign in again.",
    "暂时无法完成 GitHub 登录，请重试。": "GitHub sign-in is temporarily unavailable.",
    "GitHub 登录尚未配置。": "GitHub sign-in is not configured.",
    "请通过公开网站地址使用安全登录。": "Sign in on the public site.",
    "已导入此浏览器的收藏。": "Saved stories imported.", "此浏览器的收藏已在账号中。": "All stories are already synced.",
    "已导入部分收藏。可以稍后重试导入剩余内容。": "Some stories were imported. Try again later for the rest.",
    "导入未完成，请稍后重试。": "Import failed. Please try again later.",
    "未能完成收藏，请再点一次收藏。": "Couldn’t save. Try the star again.",
    "马天尼DAILY": "MontaneDAILY", "首页": "Home", "全部内容": "All stories", "全部日期": "All dates",
    "马天尼日报（MontaneDAILY）由 Montane 策展。": "MontaneDAILY is curated by Montane.",
    "关于日报": "About", "人类潜能增强": "Human Enhancement", "往期": "Past issues",
    "科技、脑意识、声音、与身体感知的每日切片": "Technology, mind, sound and movement.",
    "搜索": "Search", "标题 / 来源 / 关键词": "Title, source, topic", "分类": "Sections",
    "联系作者": "Contact", "分类筛选": "Filter by section", "筛选与归档": "Filters and archive",
    "新兴科技": "Emerging Tech", "脑认知科学": "Cognitive Science", "瑜伽": "Yoga",
    "音乐科技与乐器": "Music Tech & Instruments", "时尚与艺术品": "Fashion & Art", "每日书籍推荐": "Book of the Day",
    "离钳近": "Money Grip", "为什么离钱近": "Why it is close to money", "怎么切入": "How to start",
    "策展与整理": "Curated by",
    "订阅 马天尼DAILY · 新兴科技": "Subscribe · MontaneDAILY · Emerging Tech",
    "订阅 马天尼DAILY · 脑认知科学": "Subscribe · MontaneDAILY · Cognitive Science",
    "订阅 马天尼DAILY · 瑜伽": "Subscribe · MontaneDAILY · Yoga",
    "订阅 马天尼DAILY · 音乐科技与乐器": "Subscribe · MontaneDAILY · Music Tech & Instruments",
    "订阅 马天尼DAILY · 时尚与艺术品": "Subscribe · MontaneDAILY · Fashion & Art",
    "订阅 马天尼DAILY · AI Thinker Watch": "Subscribe · MontaneDAILY · AI Thinker Watch",
    "订阅 马天尼DAILY · 每日书籍推荐": "Subscribe · MontaneDAILY · Book of the Day",
    "订阅 马天尼DAILY · 离钳近": "Subscribe · MontaneDAILY · Money Grip",
    "本期来源": "Sources in this issue", "来源": "Sources", "全部主题": "All topics", "栏目主题": "Topics",
    "研究资讯": "Research", "书籍推荐": "Books", "练习": "Practice", "商业": "Business", "哲学": "Philosophy",
    "科学": "Science", "科技": "Tech", "书籍专题": "Book collection", "书籍导航": "Books",
    "已发布": "Published", "，收藏越多颜色越深": " · Darker days have more saved stories", "日期归档": "Archive", "归档日历": "Archive calendar", "返回最新一期": "Latest issue",
    "上个月": "Previous month", "下个月": "Next month", "上一年": "Previous year", "下一年": "Next year",
    "日历视图": "Calendar view", "切换日期范围": "Change period", "月视图": "Month view", "年视图": "Year view",
    "月": "Month", "年": "Year", "暂无归档期次。": "No issues yet.", "归档暂时无法加载，请刷新页面重试。": "Unable to load the archive. Refresh to try again.",
    "ALL，查看完整日期归档": "See the full archive", "上一期": "Prev", "下一期": "Next", "期刊日期切换": "Browse issues",
    "打开菜单": "Open menu", "关闭菜单": "Close menu", "展开侧栏": "Expand sidebar", "收起侧栏": "Collapse sidebar",
    "清除": "Clear", "清除来源筛选": "Clear source filter", "站点导航": "Site navigation", "日报导航": "Daily navigation",
    "精选": "Saved", "收藏": "Save", "已收藏": "Saved", "取消收藏": "Unsave", "我的账号": "My account",
    "登录": "Sign in", "退出登录": "Sign out", "使用 GitHub 登录": "Sign in with GitHub",
    "登录账号": "Sign in", "关闭账号窗口": "Close account", "正在确认": "Checking…", "正在确认登录状态": "Checking sign-in…",
    "当前版本尚未接入登录服务。": "Sign-in is unavailable in this build.",
    "登录后可跨设备同步收藏。": "Sync your saved stories across devices.",
    "完成登录后，会继续收藏这条内容。": "We’ll save this story once you sign in.",
    "登录后可以查看和同步你的收藏。": "Sign in to view and sync your saved stories.",
    "暂时无法读取账号收藏，请稍后重试。": "Couldn’t load your saved stories. Please try again later.",
    "正在加载收藏…": "Loading saved stories…", "还没有收藏。点击推荐内容旁的星标，即可加入精选。": "Use the star on a story to save it here.",
    "导入此浏览器的收藏": "Import saved stories from this browser", "已加入精选": "Story saved", "已取消收藏": "Removed from saved stories",
    "收藏操作未完成，请稍后重试。": "Couldn’t save changes. Please try again.", "正在导入…": "Importing…",
    "一键制作自己的好奇心日刊": "Start your own daily",
    "阅读原文": "Read original", "查看书籍": "View book", "查看练习依据": "Practice sources", "打开出版社试读": "Read a sample",
    "收听本集": "Listen", "单集详情": "Episode details", "关键词": "Keywords", "值得看": "Why it matters",
    "为什么值得读": "Why read it", "建议从哪里开始": "Where to start", "继续追问": "A question to take further",
    "原始发布日期": "Originally published", "← 返回本期": "← Back to the issue", "相关专题": "Related topics",
    "马天尼解读": "Montane’s Analysis", "马天尼速读": "Montane’s Take", "研究笔记": "Research notes",
    "核心问题": "Research question", "主要发现": "Findings", "证据局限": "Limitations", "实际启发": "Implications",
    "用 ChatGPT 解读": "Explore with ChatGPT", "查看或复制提示词": "View or copy prompt", "复制提示词": "Copy prompt",
    "已复制": "Copied", "已复制完整提示词，请在 ChatGPT 中粘贴。": "Prompt copied. Paste it into ChatGPT.",
    "提示词已选中，可手动复制。": "Prompt selected. Copy it manually.", "复制完整提示词并打开 ChatGPT": "Copy prompt and open ChatGPT",
    "自动复制失败，可返回此处复制提示词。": "Copy failed. Return here to copy the prompt.",
    "没有匹配的内容": "No matches", "换一个关键词，或查看本期的全部内容。": "Try a different keyword or browse the full issue.",
    "换一个关键词，或查看全部内容。": "Try another keyword or browse all stories.", "查看全部": "Show all",
    "正在加载历史期次…": "Loading previous issues…", "历史期次暂时无法加载，请稍后重试。": "Unable to load past issues. Try again later."
  };

  const text = value => Object.hasOwn(labels, value) ? labels[value] : words.get(value) ?? value;
  const days = "一二三四五六日";
  const weekdays = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
  const months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  function translate(raw) {
    const s = raw.trim();
    if (!/[\u3400-\u9fff]/.test(s)) return raw;
    let value = text(s);
    if (s.startsWith("马天尼DAILY（MontaneDAILY）也写作")) return "MontaneDAILY";
    if (value === s) {
      value = s
        .replace(/^(\d{4})年(\d+)月(\d+)日(日报)?$/, (_, y, m, d) => months[m-1] + " " + d + ", " + y)
        .replace(/^星期(.) · (\d+) 个栏目 · (\d+) 条内容$/, (_, day, n, count) => weekdays[days.indexOf(day)] + " · " + n + " sections · " + count + " stories")
        .replace(/^(\d+) 期 · (\d+) 条内容$/, "$1 issues · $2 stories")
        .replace(/^马天尼DAILY \/ MontaneDAILY · Money Grip · (\d+) 期 · (\d+) 条商机$/, "MontaneDAILY / Money Grip · $1 issues · $2 opportunities")
        .replace(/^马天尼DAILY \/ MontaneDAILY · Money Grip · (\d+) 条商机$/, "MontaneDAILY / Money Grip · $1 opportunities")
        .replace(/^策展与整理：Montane · (\d{4}-\d\d-\d\d)$/, "Curated by Montane · $1")
        .replace(/^第\s*(\d+)\s*期$/, "Issue $1")
        .replace(/^(\d{4}-\d\d-\d\d) ([一-鿿]+)$/, (_, day, label) => day + " · " + text(label))
        .replace(/^收录于 /, "From ")
        .replace(/^(\d+) 条收藏$/, "$1 saved")
        .replace(/^用 ChatGPT 解读《(.+)》（.+）$/, (_, title) => "Explore with ChatGPT: " + text(title))
        .replace(/^《(.+)》的解读提示词$/, (_, title) => "Prompt for " + text(title))
        .replace(/^(收藏|取消收藏|阅读原文|查看书籍|收听本集|查看练习依据|账号)：(.+)$/, (_, action, title) =>
          (action === "账号" ? "Account: " + title : text(action) + ": " + text(title)));
    }
    return raw.replace(s, () => value);
  }

  // Translate text and accessible labels only. Never rewrite HTML, form values or link destinations.
  const attributes = ["title", "placeholder", "aria-label", "alt"];
  function localize(node) {
    if (node.nodeType === Node.TEXT_NODE) {
      const result = translate(node.data);
      if (result !== node.data) node.data = result;
      return;
    }
    if (node.nodeType !== Node.ELEMENT_NODE || node.matches("script,style,textarea,noscript,svg,[translate=no],.language-choice")) return;
    for (const name of attributes) {
      const value = node.getAttribute(name);
      if (value) {
        const result = translate(value);
        if (result !== value) node.setAttribute(name, result);
      }
    }
    for (const child of node.childNodes) localize(child);
  }

  async function load(key) {
    if (!/^(?:common|topics|\d{4}-\d\d-\d\d)$/.test(key)) return false;
    if (!packs.has(key)) packs.set(key, (async () => {
      try {
        const url = new URL(key + ".json", packRoot);
        url.search = script.search;
        const response = await fetch(url, {
          credentials: "omit", signal: AbortSignal.timeout?.(8000)
        });
        if (!response.ok) throw Error();
        for (const [source, target] of Object.entries(await response.json())) {
          if (typeof target === "string" && target) words.set(source, target);
        }
        return true;
      } catch {
        return false;
      }
    })());
    return packs.get(key);
  }

  function status(ok) {
    const note = document.querySelector(".translation-status");
    if (note) note.textContent = ok ? "Machine translation · Check the Chinese original for details." :
      "Some translations are unavailable. Original Chinese shown.";
  }
  async function prepare(keys) {
    const results = await Promise.all(["common", ...new Set(keys)].map(load));
    if (english && keys.length) {
      packStatus = results.every(Boolean);
      status(packStatus);
    }
  }
  window.MontaneLanguage = { english, prepare, text };

  function pairedPage(href) {
    const url = new URL(href);
    // Both About pages expose the same two destinations.
    if (["/daily/about/", "/daily/en/"].includes(url.pathname)
        && ["#curator", "#consulting"].includes(location.hash)) url.hash = location.hash;
    return url;
  }

  function change(lang) {
    remember(lang);
    const native = document.querySelector('.public-language a[hreflang="' + (lang === "en" ? "en" : "zh-CN") + '"]');
    const url = pairedPage(native?.href || location.href);
    url.searchParams.set("lang", lang);
    if (history.state?.martiniAggregate && !url.searchParams.has("view")) url.searchParams.set("view", "all");
    location.replace(url.href);
  }

  document.addEventListener("DOMContentLoaded", async () => {
    const main = document.querySelector(".profile-spot-desktop");
    const reader = document.querySelector(".public-reading-header .public-reading-frame");
    const calendar = document.querySelector(".calendar-account-actions");
    const mobile = document.querySelector(".mobile-bar-actions");
    for (const slot of [main, reader, calendar, mobile].filter(Boolean)) {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "language-choice";
      button.lang = english ? "zh-CN" : "en";
      button.title = english ? "切换至中文" : "Switch to English";
      button.setAttribute("aria-label", button.title);
      button.textContent = english ? "中文" : "EN";
      button.addEventListener("click", () => change(english ? "zh" : "en"));
      if (slot === mobile || slot === calendar) slot.prepend(button);
      else slot.append(button);
    }
    for (const link of document.querySelectorAll(".public-language a")) {
      link.addEventListener("click", () => {
        link.href = pairedPage(link.href).href;
        remember(link.hreflang.startsWith("zh") ? "zh" : "en");
      });
    }
    if (nativeEnglish) {
      // Keep manually written English pages and point readers back to the bilingual daily.
      await prepare([]);
      const home = document.querySelector(".public-reading-header .brand-mark");
      if (home) home.href = "/daily/?lang=en";
      for (const link of document.querySelectorAll('a[href^="/daily/"]:not([hreflang])')) {
        if (link.textContent.endsWith(" (Chinese)")) link.textContent = text(link.textContent.slice(0,-10));
        if (!link.pathname.startsWith("/daily/en/") && link.textContent !== "中文日报") {
          const url = new URL(link.href);
          url.searchParams.set("lang","en");
          link.href = url.href;
        }
        if (link.textContent === "中文日报") link.addEventListener("click", () => remember("zh"));
      }
      return;
    }
    if (!english) return;
    const edited = document.querySelector('.public-language a[hreflang="en"]');
    if (edited) {
      location.replace(pairedPage(edited.href).href);
      return;
    }
    if (reader || main) {
      const note = document.createElement("p");
      note.className = "translation-status";
      note.setAttribute("role", "status");
      (reader?.parentElement || document.querySelector(".issue-hero")).after(note);
      status(packStatus);
    }
    const date = document.querySelector(".public-detail-return")?.pathname.match(/issues\/(\d{4}-\d\d-\d\d)/)?.[1];
    if (reader) await prepare([date || "topics"]);
    else await prepare([]);

    localize(document.body);
    const title = document.querySelector(".public-detail-header h1, .public-reading-header h1, .calendar-navigation h1");
    document.title = title ? title.textContent + " | MontaneDAILY" : "MontaneDAILY";
    new MutationObserver(events => {
      for (const event of events) {
        if (event.type === "childList") {
          for (const node of event.addedNodes) localize(node);
        } else if (event.type === "attributes") {
          const value = event.target.getAttribute(event.attributeName);
          if (value && value !== translate(value)) event.target.setAttribute(event.attributeName, translate(value));
        } else localize(event.target);
      }
    }).observe(document.body, { childList: true, subtree: true, characterData: true, attributes: true, attributeFilter: attributes });
  });
})();
