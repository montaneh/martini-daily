(function () {
  const isLocalFile = window.location.protocol === "file:";
  const fromDaily = new URLSearchParams(window.location.search).get("from") === "daily";
  const home = !isLocalFile && fromDaily ? "/daily/" : "./index.html";
  const separator = isLocalFile ? "#" : "?";

  for (const link of document.querySelectorAll("[data-archive-home]")) link.href = home;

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

  const issuesByMonth = new Map();
  for (const { date } of issues) {
    const month = date.slice(0, 7);
    if (!issuesByMonth.has(month)) issuesByMonth.set(month, new Set());
    issuesByMonth.get(month).add(date);
  }

  const weekdayHeadings = Array.from("一二三四五六日", (day) =>
    `<th scope="col" abbr="星期${day}">${day}</th>`
  ).join("");

  function renderMonth(month, dates) {
    const [year, number] = month.split("-").map(Number);
    const firstDay = new Date(`${month}-01T00:00:00Z`);
    const lastDay = new Date(firstDay);
    lastDay.setUTCMonth(firstDay.getUTCMonth() + 1, 0);
    const days = lastDay.getUTCDate();
    const offset = (firstDay.getUTCDay() + 6) % 7;
    const weeks = Math.ceil((offset + days) / 7);
    const rows = Array.from({ length: weeks }, (_, week) => {
      const cells = Array.from({ length: 7 }, (_, column) => {
        const day = week * 7 + column - offset + 1;
        if (day < 1 || day > days) return '<td class="calendar-padding"></td>';

        const date = `${month}-${String(day).padStart(2, "0")}`;
        if (!dates.has(date)) return `<td><span>${day}</span></td>`;

        const label = `阅读${year}年${number}月${day}日的日报`;
        return `<td><a href="${home}${separator}date=${date}" aria-label="${label}"><time datetime="${date}">${day}</time></a></td>`;
      }).join("");
      return `<tr>${cells}</tr>`;
    }).join("");

    return `
      <table class="calendar-month">
        <caption>${year}年${number}月</caption>
        <thead><tr>${weekdayHeadings}</tr></thead>
        <tbody>${rows}</tbody>
      </table>
    `;
  }

  const months = [...issuesByMonth.keys()].sort().reverse();
  document.querySelector("#calendar-months").innerHTML = months.map((month) =>
    renderMonth(month, issuesByMonth.get(month))
  ).join("");
  document.querySelector("#calendar-empty").hidden = months.length > 0;
})();
