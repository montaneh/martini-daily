(() => {
  const root = document.documentElement;
  const storageKey = "martini.daily.theme";
  const choices = [
    { id: "classic", zh: "经典", en: "Classic", color: "#151515" },
    { id: "newspaper", zh: "复古报纸", en: "Newspaper", color: "#f6efe0" },
    { id: "newspaper-texture", zh: "报纸纹理", en: "Newsprint", color: "#e4e5e2" }
  ];
  const resolve = (value) => choices.find(({ id }) => id === value) ?? choices[0];

  let saved;
  try {
    saved = localStorage.getItem(storageKey);
  } catch {
    // The theme still works for the current page when browser storage is blocked.
  }

  function apply(choice) {
    root.dataset.theme = choice.id;
    document.querySelector('meta[name="theme-color"]')?.setAttribute("content", choice.color);
  }

  // This script runs in the head so saved colors are applied before the first paint.
  apply(resolve(saved));

  function readingPosition() {
    const calendar = document.getElementById("calendar-viewport");
    const scroller = calendar ?? document.scrollingElement;
    if (!scroller || scroller.scrollTop < 1) return null;

    const screen = calendar?.getBoundingClientRect();
    const top = (screen?.top ?? 0) + 24;
    const bottom = screen?.bottom ?? window.innerHeight;
    const atBottom = !calendar && scroller.scrollHeight - scroller.scrollTop - scroller.clientHeight <= 2;
    if (atBottom) {
      const footer = document.querySelector("footer");
      if (footer) return { scroller, anchor: footer, offset: footer.getBoundingClientRect().top };
    }

    const candidates = calendar
      ? calendar.querySelectorAll(".calendar-period, .public-archive-list")
      : document.querySelectorAll(
        "main h1, main .section-heading h2, .article-card .card-body :is(h3, .card-summary, dd), " +
        "main.public-reading-frame :is(h2, h3, p)"
      );
    let closest = null;
    let shortest = Infinity;
    for (const anchor of candidates) {
      const box = anchor.getBoundingClientRect();
      if (box.height === 0 || box.top >= bottom || box.bottom <= top) continue;
      const distance = Math.max(0, box.top - top);
      if (distance >= shortest) continue;
      closest = { scroller, anchor, offset: box.top - (screen?.top ?? 0) };
      shortest = distance;
      if (distance === 0) break;
    }
    return closest;
  }

  function switchTheme(choice) {
    if (root.dataset.theme === choice.id) return;
    const position = readingPosition();
    root.dataset.themeChanging = "";
    apply(choice);
    if (position) {
      const { scroller, anchor, offset } = position;
      const frame = scroller === document.scrollingElement ? 0 : scroller.getBoundingClientRect().top;
      const difference = anchor.getBoundingClientRect().top - frame - offset;
      scroller.scrollBy({ top: difference, behavior: "instant" });
    }
    requestAnimationFrame(() => delete root.dataset.themeChanging);
  }

  document.addEventListener("DOMContentLoaded", () => {
    const mount = document.querySelector("[data-theme-picker]");
    if (!mount) return;
    const english = root.lang.toLowerCase().startsWith("en");
    const label = english ? "Theme" : "主题";
    mount.innerHTML = `
      <details class="theme-picker">
        <summary>${label}</summary>
        <div class="theme-options" role="group" aria-label="${label}">
          ${choices.map((choice) => `<button type="button" data-choice="${choice.id}" aria-pressed="false">
            <span>${english ? choice.en : choice.zh}</span>
          </button>`).join("")}
        </div>
      </details>`;
    const picker = mount.querySelector("details");
    const trigger = picker.querySelector("summary");
    const options = [...picker.querySelectorAll("button")];
    const sync = () => {
      for (const option of options) {
        option.setAttribute("aria-pressed", String(option.dataset.choice === root.dataset.theme));
      }
    };

    sync();
    for (const option of options) {
      option.addEventListener("click", () => {
        const choice = resolve(option.dataset.choice);
        switchTheme(choice);
        sync();
        try {
          localStorage.setItem(storageKey, choice.id);
        } catch {
          // The current theme has already been applied.
        }
      });
    }
    document.addEventListener("click", (event) => {
      if (picker.open && !picker.contains(event.target)) picker.open = false;
    });
    picker.addEventListener("keydown", (event) => {
      if (event.key !== "Escape" || !picker.open) return;
      picker.open = false;
      trigger.focus({ preventScroll: true });
    });
    window.addEventListener("storage", (event) => {
      if (event.key !== storageKey) return;
      switchTheme(resolve(event.newValue));
      sync();
    });
  });
})();
