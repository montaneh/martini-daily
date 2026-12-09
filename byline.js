document.addEventListener("click", (event) => {
  const byline = document.querySelector(".byline-disclosure[open]");
  if (byline && !byline.contains(event.target)) {
    byline.open = false;
  }
}, { capture: true });
