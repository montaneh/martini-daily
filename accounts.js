(function () {
  "use strict";

  function readApiOrigin() {
    try {
      const url = new URL(document.currentScript.dataset.accountApi?.trim());
      const loopback = ["localhost", "127.0.0.1", "[::1]"].includes(url.hostname);
      const localPage = ["localhost", "127.0.0.1", "[::1]"].includes(window.location.hostname);
      const browserPage = window.location.origin === "https://montaneh.github.io" ||
        (localPage && (window.location.protocol === "http:" || window.location.protocol === "https:"));
      const secure = url.protocol === "https:" || (url.protocol === "http:" && loopback && localPage);
      if (browserPage && secure && url.pathname === "/" && !url.search && !url.hash && !url.username && !url.password) {
        return url.origin;
      }
    } catch {
      // A missing or invalid deployment address leaves account services disabled.
    }
    return null;
  }

  const apiOrigin = readApiOrigin();
  const sessionKey = `martini.account.session.v1:${apiOrigin}`;
  const handoffKey = `martini.account.handoff.v1:${apiOrigin}`;
  const browserStorage = "localStorage";
  const tabStorage = "sessionStorage";
  const opaqueValue = /^[A-Za-z0-9_-]{43}$/;
  const favoriteId = /^[A-Za-z0-9][A-Za-z0-9._-]{0,119}$/;
  const accountListeners = new Set();
  const favoriteListeners = new Set();
  const handoffLifetime = 10 * 60 * 1000;
  let activeSession = null;
  let errorMessage = "";
  let signedInThisLoad = false;
  let revision = 0;

  function notify(listeners, argument) {
    for (const listener of listeners) {
      try {
        listener(argument);
      } catch {
        // A view listener must not interrupt an account or database operation.
      }
    }
  }

  function subscribe(listeners, listener) {
    listeners.add(listener);
    return () => listeners.delete(listener);
  }

  function readStorage(key, area = tabStorage) {
    try {
      return JSON.parse(window[area].getItem(key));
    } catch {
      return null;
    }
  }

  function writeStorage(key, value, area = tabStorage) {
    try {
      window[area].setItem(key, JSON.stringify(value));
      return true;
    } catch {
      return false;
    }
  }

  function clearStorage(key, area = tabStorage) {
    try {
      window[area].removeItem(key);
    } catch {
      // The current page can still discard its in-memory session.
    }
  }

  function saveSession(credential) {
    if (writeStorage(sessionKey, credential, browserStorage)) {
      clearStorage(sessionKey);
      return true;
    }
    return writeStorage(sessionKey, credential);
  }

  function clearSavedSession(credential) {
    if (!credential) return;
    for (const area of [browserStorage, tabStorage]) {
      // A late expiry or logout from another tab must not erase a newer login.
      if (readStorage(sessionKey, area)?.token === credential.token) clearStorage(sessionKey, area);
    }
  }

  function setSession(next, message = "") {
    const changed = activeSession !== next;
    activeSession = next;
    errorMessage = message;
    notify(accountListeners, next?.profile ?? null);
    if (changed) notify(favoriteListeners);
  }

  function expireSession() {
    revision += 1;
    signedInThisLoad = false;
    clearSavedSession(activeSession);
    setSession(null, "登录已过期，请重新登录。");
  }

  function getSession() {
    if (activeSession && activeSession.expiresAt <= Date.now()) expireSession();
    return activeSession;
  }

  function getProfile() {
    return getSession()?.profile ?? null;
  }

  function accountError(message, status) {
    const error = new Error(message);
    error.name = "MartiniAccountError";
    error.status = status;
    return error;
  }

  function isSessionCredential(value) {
    return typeof value?.token === "string" && opaqueValue.test(value.token) &&
      Number.isSafeInteger(value.expiresAt) && value.expiresAt > Date.now();
  }

  function normalizeProfile(value) {
    const id = String(value?.id ?? "");
    const login = value?.login;
    if (!/^[1-9][0-9]{0,19}$/.test(id) || typeof login !== "string" ||
        !/^[A-Za-z0-9][A-Za-z0-9-]{0,38}$/.test(login)) {
      throw accountError("返回的账号资料无法验证，请重新登录。");
    }
    let avatarUrl = null;
    if (typeof value.avatarUrl === "string") {
      try {
        const avatar = new URL(value.avatarUrl);
        if (avatar.origin === "https://avatars.githubusercontent.com" && !avatar.username && !avatar.password) {
          avatarUrl = avatar.href;
        }
      } catch {
        // The profile view will show its normal avatar placeholder.
      }
    }
    const name = typeof value.name === "string" ? value.name.trim().slice(0, 100) : "";
    return Object.freeze({ id, login, name: name || login, avatarUrl });
  }

  async function request(path, { method = "GET", token, body } = {}) {
    const headers = { Accept: "application/json" };
    if (token) headers.Authorization = `Bearer ${token}`;
    if (body !== undefined) headers["Content-Type"] = "application/json";
    const controller = new AbortController();
    const deadline = window.setTimeout(() => controller.abort(), 15000);
    try {
      const response = await window.fetch(new URL(path, apiOrigin), {
        method,
        headers,
        body: body === undefined ? undefined : JSON.stringify(body),
        credentials: "omit",
        referrerPolicy: "no-referrer",
        redirect: "error",
        cache: "no-store",
        signal: controller.signal
      });
      if (!response.ok) throw accountError("账号服务暂时无法完成请求。", response.status);
      return response.status === 204 ? null : await response.json();
    } finally {
      window.clearTimeout(deadline);
    }
  }

  function takeCallback() {
    const parameters = new URLSearchParams(window.location.hash.slice(1));
    if (!parameters.has("auth_ticket") && !parameters.has("auth_error")) return null;
    const callback = { ticket: parameters.get("auth_ticket"), error: parameters.get("auth_error") };
    // Remove the one-time ticket before retrieving remote assets or doing an exchange.
    window.history.replaceState(window.history.state, "", window.location.pathname + window.location.search);
    return callback;
  }

  async function restoreSession(started, message, sharedOnly = false) {
    const shared = readStorage(sessionKey, browserStorage);
    const fromTab = shared === null && !sharedOnly;
    const saved = fromTab ? readStorage(sessionKey) : shared;
    if (!isSessionCredential(saved)) {
      clearSavedSession(saved);
      if (started === revision && message) setSession(null, message);
      return;
    }
    try {
      const response = await request("/api/session", { token: saved.token });
      if (started !== revision) return;
      const profile = normalizeProfile(response?.profile);
      const currentShared = readStorage(sessionKey, browserStorage);
      if (fromTab) {
        // Migrate an older per-tab login after the API confirms it is still valid.
        if (currentShared) return restoreSession(started, message, true);
        if (readStorage(sessionKey)?.token !== saved.token) return;
        saveSession({ token: saved.token, expiresAt: saved.expiresAt });
      } else if (currentShared?.token !== saved.token) {
        return;
      } else {
        clearStorage(sessionKey);
      }
      setSession({ token: saved.token, expiresAt: saved.expiresAt, profile }, message);
    } catch (error) {
      if (started !== revision) return;
      if (error.status === 401) {
        clearSavedSession(saved);
        setSession(null, message || "登录已过期，请重新登录。");
      } else {
        setSession(null, message || "暂时无法确认登录状态，请刷新后重试。");
      }
    }
  }

  async function initialize() {
    if (!apiOrigin) return null;
    const started = revision;
    let message = "";
    let callback;
    try {
      callback = takeCallback();
    } catch {
      message = "暂时无法完成登录回跳，请重新打开日报后登录。";
    }

    if (callback) {
      const pending = readStorage(handoffKey);
      clearStorage(handoffKey);
      const age = Date.now() - pending?.createdAt;
      if (callback.error) {
        message = callback.error === "cancelled" ? "已取消登录。" : "GitHub 登录未完成，请重试。";
      } else if (typeof callback.ticket !== "string" || !opaqueValue.test(callback.ticket) ||
                 typeof pending?.verifier !== "string" || !opaqueValue.test(pending.verifier) ||
                 !Number.isFinite(age) || age < 0 || age > handoffLifetime) {
        message = "登录请求已失效，请在原来的标签页重新登录。";
      } else {
        try {
          const response = await request("/api/exchange", {
            method: "POST", body: { ticket: callback.ticket, verifier: pending.verifier }
          });
          if (!isSessionCredential(response)) throw accountError("登录已过期，请重新登录。");
          if (started !== revision) {
            await request("/api/logout", { method: "POST", token: response.token }).catch(() => {});
            return getProfile();
          }
          const { token, expiresAt } = response;
          const profile = normalizeProfile(response.profile);
          if (!saveSession({ token, expiresAt })) {
            await request("/api/logout", { method: "POST", token }).catch(() => {});
            message = "当前浏览器无法保存登录状态，请允许会话存储后重试。";
          } else {
            signedInThisLoad = true;
            setSession({ token, expiresAt, profile });
            return profile;
          }
        } catch {
          message = "暂时无法完成 GitHub 登录，请重试。";
        }
      }
    }

    await restoreSession(started, message);
    return getProfile();
  }

  function base64Url(bytes) {
    return window.btoa(String.fromCharCode(...bytes)).replaceAll("+", "-").replaceAll("/", "_").replace(/=+$/, "");
  }

  async function signIn({ source } = {}) {
    try {
      if (!apiOrigin) throw accountError("GitHub 登录尚未配置。");
      if (!window.crypto?.subtle || !window.crypto.getRandomValues) {
        throw accountError("请通过公开网站地址使用安全登录。");
      }
      const started = ++revision;
      const verifier = base64Url(window.crypto.getRandomValues(new Uint8Array(32)));
      const digest = await window.crypto.subtle.digest("SHA-256", new TextEncoder().encode(verifier));
      if (started !== revision) return;
      if (!writeStorage(handoffKey, { verifier, createdAt: Date.now() })) {
        throw accountError("当前浏览器无法保存登录状态，请允许会话存储后重试。");
      }
      const returnTo = new URL(window.location.href);
      const issue = /^\/daily\/issues\/(\d{4}-\d{2}-\d{2})(?:\/index\.html|\/)?$/.exec(returnTo.pathname)?.[1];
      const category = /^\/daily\/(?:categories\/)?([a-z][a-z0-9-]*)(?:\/index\.html|\/)?$/.exec(returnTo.pathname)?.[1];
      const fromCategory = window.MARTINI_DAILY_DATA?.categories?.some(({ id }) => id === category);
      if (issue) {
        returnTo.pathname = "/daily/";
        returnTo.searchParams.set("date", issue);
      } else if (/^\/daily\/archive\/?$/.test(returnTo.pathname)) {
        returnTo.pathname = "/martini-daily/archive.html";
        returnTo.searchParams.set("from", "daily");
      } else if (fromCategory) {
        returnTo.pathname = "/daily/";
        returnTo.searchParams.set("category", category);
      }
      if (returnTo.pathname === "/daily/" && !returnTo.searchParams.has("date") &&
          (fromCategory || window.history.state?.martiniAggregate) &&
          returnTo.searchParams.get("view") !== "favorites") {
        returnTo.searchParams.set("view", "all");
      }
      returnTo.hash = "";
      const authorization = new URL("/auth/start", apiOrigin);
      authorization.searchParams.set("return_to", returnTo.href);
      authorization.searchParams.set("challenge", base64Url(new Uint8Array(digest)));
      if (source === "favorite") authorization.searchParams.set("source", source);
      window.location.assign(authorization.href);
    } catch (error) {
      const message = error?.name === "MartiniAccountError" ? error.message : "暂时无法发起 GitHub 登录，请重试。";
      setSession(getSession(), message);
      throw accountError(message);
    }
  }

  async function signOut() {
    const started = ++revision;
    const current = activeSession ?? readStorage(sessionKey, browserStorage) ?? readStorage(sessionKey);
    signedInThisLoad = false;
    clearStorage(handoffKey);
    clearSavedSession(current);
    clearStorage(sessionKey);
    setSession(null);
    if (!apiOrigin || !isSessionCredential(current)) return;
    try {
      await request("/api/logout", { method: "POST", token: current.token });
    } catch (error) {
      if (error.status !== 401 && started === revision) {
        setSession(null, "本浏览器已退出。服务器暂时无法确认会话撤销。");
      }
    }
  }

  function normalizeFavorite(value) {
    if (typeof value?.id !== "string" || !favoriteId.test(value.id) ||
        typeof value.issueDate !== "string" || !/^\d{4}-\d{2}-\d{2}$/.test(value.issueDate)) {
      throw accountError("收藏资料不完整。");
    }
    const date = new Date(`${value.issueDate}T00:00:00Z`);
    if (!Number.isFinite(date.getTime()) || date.toISOString().slice(0, 10) !== value.issueDate) {
      throw accountError("收藏期次无效。");
    }
    return { id: value.id, issueDate: value.issueDate };
  }

  async function authenticated(path, current, options) {
    try {
      return await request(path, { ...options, token: current.token });
    } catch (error) {
      if (activeSession === current && error.status === 401) expireSession();
      throw error;
    }
  }

  async function listFavorites() {
    await readiness;
    const current = getSession();
    if (!current) return [];
    try {
      const data = await authenticated("/api/favorites", current);
      if (activeSession !== current) return [];
      if (!Array.isArray(data?.favorites)) throw accountError("收藏列表暂时无法读取。");
      return data.favorites.map((record) => {
        if (!Number.isSafeInteger(record?.savedAt) || record.savedAt <= 0) throw accountError("收藏列表暂时无法读取。");
        return { ...normalizeFavorite(record), savedAt: record.savedAt };
      });
    } catch (error) {
      if (activeSession !== current) return [];
      throw error;
    }
  }

  async function mutateFavorites(path, options) {
    await readiness;
    const current = getSession();
    if (!current) throw accountError("请登录后收藏。", 401);
    const result = await authenticated(path, current, options);
    if (activeSession !== current) throw accountError("登录状态已更改，请重试。", 401);
    notify(favoriteListeners);
    return result;
  }

  async function setFavorite(article, saved) {
    return mutateFavorites("/api/favorites", {
      method: "PUT", body: { ...normalizeFavorite(article), saved: Boolean(saved) }
    });
  }

  async function importFavorites(records) {
    if (!Array.isArray(records)) throw accountError("本机收藏资料无法读取。");
    const favorites = records.map(normalizeFavorite);
    const batchSize = 100;
    let imported = 0;
    for (let index = 0; index < favorites.length; index += batchSize) {
      const result = await mutateFavorites("/api/favorites/import", {
        method: "POST", body: { favorites: favorites.slice(index, index + batchSize) }
      });
      if (Number.isSafeInteger(result?.imported)) imported += result.imported;
    }
    return { imported };
  }

  let readiness = initialize().catch(() => {
    setSession(null, "暂时无法确认登录状态，请刷新后重试。");
    return null;
  });

  window.addEventListener("storage", (event) => {
    if (!apiOrigin || (event.key !== sessionKey && event.key !== null) ||
        event.storageArea !== window[browserStorage]) return;
    const started = ++revision;
    signedInThisLoad = false;
    clearStorage(sessionKey);
    readiness = restoreSession(started, "", true).then(getProfile);
    setSession(null);
  });

  window.MartiniAccount = Object.freeze({
    ready: () => readiness,
    getProfile,
    getError: () => errorMessage,
    signedInThisLoad: () => signedInThisLoad,
    isConfigured: () => apiOrigin !== null,
    signIn,
    signOut,
    subscribe: (listener) => subscribe(accountListeners, listener)
  });

  window.MartiniAccountFavorites = Object.freeze({
    list: listFavorites,
    metadata: listFavorites,
    set: setFavorite,
    import: importFavorites,
    subscribe: (listener) => subscribe(favoriteListeners, listener)
  });
})();
