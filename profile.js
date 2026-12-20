(function () {
  const account = window.MartiniAccount;
  const profileIcon = `<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" aria-hidden="true" focusable="false"><circle cx="12" cy="7.5" r="3.2"/><path d="M5 20v-1a7 7 0 0 1 14 0v1"/></svg>`;
  const avatar = `<span class="profile-avatar" aria-hidden="true"><span class="profile-fallback">${profileIcon}</span><img width="36" height="36" alt="" referrerpolicy="no-referrer" decoding="async" hidden /></span>`;
  const triggers = [...document.querySelectorAll("[data-profile-trigger]")];
  const pressLanguage = document.documentElement.lang.startsWith("en") ? "en" : "zh";
  const pressLink = `
    <a class="press-link" href="https://montaneh.github.io/curiosity-press/${pressLanguage}/" target="_blank" rel="noopener noreferrer">
      <svg class="press-paper" viewBox="0 0 36 32" width="36" height="32" fill="none" stroke="currentColor" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
        <g transform="rotate(-10 17 17)">
          <path fill="var(--theme-surface, white)" d="M5 5h21v7h5v13a3 3 0 0 1-3 3H8a3 3 0 0 1-3-3Z"/>
          <path d="M26 12v13a3 3 0 0 0 3 3M9 9h13M9 12h7m3 0h3"/>
          <path stroke-width="2.4" d="M11 17v2m9-2v2"/>
          <path d="M13 22q2.5 3 5 0"/>
        </g>
        <path d="m29 2 1 3 3 1-3 1-1 3-1-3-3-1 3-1Z" fill="currentColor" stroke-width=".9"/>
      </svg>
      <span>一键制作自己的好奇心日刊</span>
      <svg class="press-arrow" viewBox="0 0 16 16" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
        <path d="M3 13 13 3M4 3h9v9"/>
      </svg>
    </a>`;
  for (const trigger of triggers) {
    trigger.innerHTML = `${avatar}<span class="profile-label">登录</span>`;
    trigger.setAttribute("aria-haspopup", "dialog");
    trigger.setAttribute("aria-controls", "profile-dialog");
  }

  let stickerTimer;
  function dismissStickers() {
    clearTimeout(stickerTimer);
    document.removeEventListener("visibilitychange", showPressSticker);
    document.querySelectorAll(".profile-spot .press-link").forEach(link => link.remove());
  }

  function showPressSticker() {
    dismissStickers();
    if (dialog.open) return;
    if (document.hidden) {
      // A page opened in a background tab gets its full five seconds when first seen.
      document.addEventListener("visibilitychange", showPressSticker, { once: true });
      return;
    }
    for (const spot of document.querySelectorAll(".profile-spot")) {
      spot.insertAdjacentHTML("beforeend", pressLink);
    }
    stickerTimer = setTimeout(() => {
      const focused = document.querySelector(".profile-spot .press-link:focus-visible");
      if (focused) focused.addEventListener("blur", dismissStickers, { once: true });
      else dismissStickers();
    }, 5000);
  }

  const dialog = document.createElement("dialog");
  dialog.id = "profile-dialog";
  dialog.className = "profile-dialog";
  dialog.setAttribute("aria-labelledby", "profile-title");
  dialog.setAttribute("aria-describedby", "profile-detail");
  dialog.innerHTML = `
    <div class="profile-dialog-body">
      <header class="profile-dialog-header">
        <span class="brand-mark profile-dialog-brand" role="img" aria-label="马天尼DAILY">
          <span class="brand-glass"><img src="./images/wine-glass-oil.png?v=20261208-green" width="24" height="24" alt="" /></span>
          <span class="brand-wordmark"><span class="brand-name">马天尼</span><span class="brand-daily" lang="en">DAILY</span></span>
        </span>
        <button class="profile-close" type="button" aria-label="关闭账号窗口">
          <svg viewBox="0 0 20 20" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" aria-hidden="true" focusable="false"><path d="m5 5 10 10M15 5 5 15"/></svg>
        </button>
      </header>
      <div class="profile-dialog-identity">
        ${avatar}
        <div>
          <h2 id="profile-title">登录账号</h2>
          <p id="profile-detail">登录后可跨设备同步收藏。</p>
        </div>
      </div>
      <p id="profile-status" class="profile-status" role="status"></p>
      <button id="profile-action" class="button profile-dialog-action" type="button">
        <span class="profile-action-label">使用 GitHub 登录</span>
      </button>
      <div class="profile-press">${pressLink}</div>
    </div>`;
  document.body.append(dialog);

  const close = dialog.querySelector(".profile-close");
  const action = dialog.querySelector("#profile-action");
  const status = dialog.querySelector("#profile-status");
  const dialogAvatar = dialog.querySelector(".profile-avatar");
  const actionLabel = action.querySelector(".profile-action-label");
  let initiator = null;
  const defaultLoginReason = "登录后可跨设备同步收藏。";
  let checkingSession = Boolean(account?.isConfigured());
  let loginReason = defaultLoginReason;
  let busy = false;
  let pendingStar = null;
  const pendingStarKey = "martini-daily-pending-star";

  function safeAvatar(value) {
    if (typeof value !== "string") return "";
    try {
      const url = new URL(value);
      if (url.origin === "https://avatars.githubusercontent.com" && !url.username && !url.password) return url.href;
    } catch {
      return "";
    }
    return "";
  }

  function updateAvatar(container, url) {
    const image = container.querySelector(".profile-avatar img");
    const fallback = container.querySelector(".profile-fallback");
    if (image.getAttribute("src") === url) return;
    image.hidden = true;
    fallback.hidden = false;
    if (!url) image.removeAttribute("src");
    else image.src = url;
  }

  for (const container of [...triggers, dialog]) {
    const image = container.querySelector(".profile-avatar img");
    const fallback = container.querySelector(".profile-fallback");
    image.addEventListener("load", () => {
      if (!image.hasAttribute("src")) return;
      image.hidden = false;
      fallback.hidden = true;
    });
    image.addEventListener("error", () => {
      image.hidden = true;
      fallback.hidden = false;
    });
  }

  function render() {
    const profile = account?.getProfile();
    const configured = account?.isConfigured();
    const name = profile?.name || profile?.login || "我的账号";
    const url = safeAvatar(profile?.avatarUrl);
    for (const trigger of triggers) {
      trigger.querySelector(".profile-label").textContent = profile ? name : checkingSession ? "正在确认" : "登录";
      const label = profile ? `账号：${name}` : checkingSession ? "正在确认登录状态" : "登录账号";
      trigger.setAttribute("aria-label", label);
      trigger.title = label;
      updateAvatar(trigger, url);
    }
    updateAvatar(dialog, url);
    dialogAvatar.hidden = !profile;
    dialog.toggleAttribute("data-authenticated", Boolean(profile));
    dialog.querySelector("#profile-title").textContent = profile ? name : checkingSession ? "正在确认登录状态" : "登录账号";
    dialog.querySelector("#profile-detail").textContent = profile ? `GitHub · @${profile.login}` : loginReason;
    status.textContent = !configured ? "当前版本尚未接入登录服务。" : account.getError?.() || "";
    actionLabel.textContent = profile ? "退出登录" : "使用 GitHub 登录";
    action.disabled = busy || checkingSession || !configured;
  }

  function open(opener, reason = defaultLoginReason, favorite) {
    dismissStickers();
    initiator = opener;
    loginReason = reason;
    pendingStar = favorite ? { id: favorite.id, issueDate: favorite.issueDate } : null;
    render();
    if (!dialog.open) dialog.showModal();
    (action.disabled ? close : action).focus();
  }

  for (const trigger of triggers) trigger.addEventListener("click", () => open(trigger));
  close.addEventListener("click", () => dialog.close());
  dialog.addEventListener("close", () => {
    if (initiator?.isConnected) initiator.focus({ preventScroll: true });
    initiator = null;
  });
  action.addEventListener("click", async () => {
    if (busy || checkingSession || !account?.isConfigured()) return;
    const leaving = Boolean(account.getProfile());
    let failure = "";
    busy = true;
    render();
    try {
      await account.ready();
      if (leaving !== Boolean(account.getProfile())) return;
      if (leaving) {
        await account.signOut();
        dialog.close();
      } else {
        try {
          if (pendingStar) {
            window.sessionStorage.setItem(pendingStarKey, JSON.stringify({
              ...pendingStar,
              pathname: window.location.pathname,
              expiresAt: Date.now() + 10 * 60 * 1000
            }));
          } else {
            window.sessionStorage.removeItem(pendingStarKey);
          }
        } catch {
          // OAuth can report unavailable storage in its own status message.
        }
        await account.signIn({ source: pendingStar ? "favorite" : undefined });
      }
    } catch {
      failure = account.getError?.() || "账号操作未完成，请稍后重试。";
    } finally {
      busy = false;
      render();
      if (failure) status.textContent = failure;
    }
  });

  window.MartiniProfile = { requestLogin: open, showPressSticker };
  showPressSticker();
  window.addEventListener("pageshow", event => {
    if (event.persisted) showPressSticker();
  });
  account?.subscribe(render);
  void account?.ready().then(() => {
    checkingSession = false;
    render();
  });
  render();
})();
