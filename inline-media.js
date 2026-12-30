// One timeline for the publisher's ordered audio files. No media request until play.
(() => {
  const time = t => [Math.floor(t / 60), Math.floor(t % 60)].map(n => String(n).padStart(2, "0")).join(":");
  const label = (zh, en) => document.documentElement.lang === "en" ? en : zh;

  const sourceImage = ".card-visual > img, .public-detail-image > img, .source-visual img";
  function showImageFallback(image) {
    if (!(image instanceof HTMLImageElement) || !image.matches(sourceImage)
        || image.classList.contains("daily-visual-placeholder")) return;
    if (image.complete && image.naturalWidth === 0) {
      const placeholder = document.createElement("img");
      placeholder.className = "daily-visual-placeholder";
      placeholder.alt = "";
      placeholder.width = 640;
      placeholder.height = 360;
      placeholder.src = "/martini-daily/images/daily-visual-placeholder.png";
      const figure = image.closest("figure");
      figure?.querySelector("figcaption")?.remove();
      const wrapper = image.parentElement;
      if (wrapper instanceof HTMLAnchorElement) {
        wrapper.removeAttribute("href");
        wrapper.removeAttribute("aria-label");
        wrapper.removeAttribute("title");
      }
      image.replaceWith(placeholder);
    }
  }
  document.addEventListener("error", event => showImageFallback(event.target), true);
  document.querySelectorAll(sourceImage).forEach(showImageFallback);

  class Narration extends HTMLElement {
    connectedCallback() {
      if (this.audio) return;
      const audio = this.audio = this.querySelector("audio");
      const toggle = this.querySelector(".narration-toggle");
      const rate = this.querySelector(".narration-rate");
      const slider = this.querySelector("input");
      const elapsed = this.querySelector(".narration-time span");
      const status = this.querySelector(".narration-status");
      const parts = JSON.parse(this.dataset.parts);
      let total = 0;
      const tracks = parts.map(([length, url]) => {
        const start = total;
        total += length;
        return { start, length, url };
      });
      let index = -1, position = 0, speed = 1, dragging = false;
      const display = t => {
        elapsed.textContent = time(t);
        slider.value = String(t);
        slider.setAttribute("aria-valuetext", time(t) + " / " + time(total));
      };
      const playing = value => {
        this.classList.toggle("playing", value);
        toggle.setAttribute("aria-label", value ? label("暂停", "Pause") : label("播放", "Play"));
      };
      const fail = () => {
        playing(false);
        status.textContent = label("音频暂时无法加载，可重试或阅读原文。", "Audio unavailable. Retry or open the article.");
      };
      const start = (i, offset) => {
        status.textContent = "";
        if (index !== i || audio.error) {
          index = i;
          audio.src = tracks[i].url;
        }
        audio.currentTime = offset;
        audio.playbackRate = speed;
        playing(true);
        audio.play().catch(error => {
          if (error.name !== "AbortError" && this.isConnected) fail();
        });
      };
      const resume = () => {
        if (position >= Math.floor(total)) position = 0;
        const i = tracks.findLastIndex(track => track.start <= position);
        start(i, position - tracks[i].start);
      };
      toggle.disabled = false;
      toggle.addEventListener("click", () => {
        if (audio.paused) resume();
        else { audio.pause(); playing(false); }
      });
      rate.addEventListener("click", () => {
        const rates = [1, 1.25, 1.5, 2, .75];
        speed = rates[(rates.indexOf(speed) + 1) % rates.length];
        audio.playbackRate = speed;
        rate.textContent = speed + "×";
      });
      slider.addEventListener("input", () => { dragging = true; display(slider.valueAsNumber); });
      slider.addEventListener("change", () => {
        dragging = false;
        position = slider.valueAsNumber;
        if (!audio.paused) resume();
      });
      audio.addEventListener("timeupdate", () => {
        if (dragging || index < 0 || audio.paused) return;
        const track = tracks[index];
        position = track.start + Math.min(audio.currentTime, track.length);
        display(position);
      });
      audio.addEventListener("pause", () => { if (audio.paused) playing(false); });
      audio.addEventListener("play", () => playing(true));
      audio.addEventListener("ended", () => {
        if (!this.isConnected || dragging) return;
        if (index + 1 < tracks.length) start(index + 1, 0);
        else { position = total; display(total); playing(false); }
      });
      audio.addEventListener("error", fail);
      display(0);
    }
    disconnectedCallback() { this.audio?.pause(); }
  }
  customElements.define("daily-narration", Narration);

  // A publisher may withdraw a file. Keep the article readable without a broken frame.
  document.addEventListener("error", event => {
    const figure = event.target.closest?.(".source-visual figure");
    if (!figure) return;
    const visual = figure.parentElement;
    const card = visual.closest(".article-card");
    figure.remove();
    if (!visual.childElementCount) {
      visual.remove();
      card?.classList.replace("has-image", "is-text-only");
    }
  }, true);
})();
