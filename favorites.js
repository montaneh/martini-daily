(function () {
  const databaseName = "martini-daily-favorites";
  const storeName = "favorites";
  const subscribers = new Set();
  let connection;
  let channel;

  function notify() {
    for (const callback of subscribers) queueMicrotask(callback);
  }

  try {
    channel = new BroadcastChannel(databaseName);
    channel.addEventListener("message", (event) => {
      if (event.data === "changed") notify();
    });
  } catch {
    // Page resume still refreshes saved items when the browser has no channel.
  }

  window.addEventListener("pageshow", (event) => {
    if (event.persisted) notify();
  });
  document.addEventListener("visibilitychange", () => {
    if (!document.hidden) notify();
  });

  function openDatabase() {
    if (!connection) {
      connection = new Promise((resolve, reject) => {
        const request = window.indexedDB.open(databaseName, 1);
        request.onupgradeneeded = () => {
          const store = request.result.createObjectStore(storeName, { keyPath: "id" });
          store.createIndex("issueDate", "issueDate");
        };
        request.onerror = () => reject(request.error);
        let blocked = false;
        request.onblocked = () => {
          blocked = true;
          reject(new Error("收藏数据库正在另一个页面升级。"));
        };
        request.onsuccess = () => {
          const database = request.result;
          if (blocked) {
            database.close();
            return;
          }
          database.onversionchange = () => { database.close(); connection = undefined; };
          database.onclose = () => { connection = undefined; };
          resolve(database);
        };
      }).catch((error) => {
        connection = undefined;
        throw error;
      });
    }
    return connection;
  }

  async function inStore(mode, operation) {
    const database = await openDatabase();
    return new Promise((resolve, reject) => {
      const transaction = database.transaction(storeName, mode);
      let result;
      transaction.oncomplete = () => resolve(result);
      transaction.onabort = () => reject(transaction.error ?? new Error("收藏数据库操作未完成。"));
      try {
        operation(transaction.objectStore(storeName), (value) => { result = value; });
      } catch (error) {
        transaction.abort();
        reject(error);
      }
    });
  }

  async function list() {
    const rows = await inStore("readonly", (store, setResult) => {
      const request = store.getAll();
      request.onsuccess = () => setResult(request.result);
    });
    return rows.sort((a, b) => b.savedAt - a.savedAt || a.id.localeCompare(b.id));
  }

  function metadata() {
    return inStore("readonly", (store, setResult) => {
      const rows = [];
      const request = store.index("issueDate").openKeyCursor();
      request.onsuccess = () => {
        const cursor = request.result;
        if (cursor) {
          rows.push({ id: cursor.primaryKey, issueDate: cursor.key });
          cursor.continue();
        } else {
          setResult(rows);
        }
      };
    });
  }

  async function set(article, saved) {
    if (typeof article?.id !== "string" || !article.id || typeof article.issueDate !== "string" ||
        !/^\d{4}-\d{2}-\d{2}$/.test(article.issueDate) || typeof saved !== "boolean") {
      throw new TypeError("收藏需要有效的推荐内容和日期。");
    }
    const { id, issueDate } = article;
    await inStore("readwrite", (store) => {
      if (saved) store.put({ id, issueDate, savedAt: Date.now(), article });
      else store.delete(id);
    });
    notify();
    try {
      channel?.postMessage("changed");
    } catch {
      // The saved record is already committed; other pages can refresh on resume.
    }
  }

  function subscribe(callback) {
    subscribers.add(callback);
    return () => subscribers.delete(callback);
  }

  window.MartiniFavorites = { list, metadata, set, subscribe };
})();
