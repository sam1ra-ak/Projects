// Draws the two dashboard charts from /dashboard/data/ and refreshes every 30 s.
(function () {
  const url = document.getElementById("dash-script").dataset.url;
  const css = getComputedStyle(document.documentElement);
  const v = (name) => css.getPropertyValue(name).trim();

  // One fixed colour per event type, so a type looks the same in both charts.
  const COLORS = {
    "Concurrent login blocked": v("--c-amber"),
    "Possible session hijack": v("--c-red"),
    "Left exam tab": v("--c-blue"),
    "Wrong username or password": v("--c-grey"),
    "Successful login": v("--c-green"),
    "Logout": v("--c-slate"),
    "Older session terminated": v("--c-purple"),
    "Idle session replaced": v("--c-teal"),
    "Session no longer valid": v("--c-orange"),
    "Terminated by staff": v("--c-pink"),
  };
  const color = (label) => COLORS[label] || v("--c-grey");

  Chart.defaults.font.family = v("--font");
  Chart.defaults.color = v("--text-2");
  Chart.defaults.borderColor = v("--line");

  let trend, kinds;

  async function load() {
    const res = await fetch(url, { credentials: "same-origin" });
    if (!res.ok) return;
    const d = await res.json();

    const trendData = {
      labels: d.labels,
      datasets: d.series.map((s) => ({
        label: s.label,
        data: s.data,
        backgroundColor: color(s.label),
        borderRadius: 3,
        maxBarThickness: 22,
      })),
    };
    const kindData = {
      labels: d.by_kind.map((k) => k.label),
      datasets: [{
        data: d.by_kind.map((k) => k.n),
        backgroundColor: d.by_kind.map((k) => color(k.label)),
        borderRadius: 3,
      }],
    };

    if (!trend) {
      trend = new Chart(document.getElementById("trendChart"), {
        type: "bar",
        data: trendData,
        options: {
          maintainAspectRatio: false,
          scales: {
            x: { stacked: true, grid: { display: false } },
            y: { stacked: true, beginAtZero: true, ticks: { precision: 0 } },
          },
          plugins: { legend: { position: "bottom", labels: { boxWidth: 10, boxHeight: 10 } } },
        },
      });
      kinds = new Chart(document.getElementById("kindChart"), {
        type: "bar",
        data: kindData,
        options: {
          indexAxis: "y",
          maintainAspectRatio: false,
          scales: {
            x: { beginAtZero: true, ticks: { precision: 0 } },
            y: { grid: { display: false } },
          },
          plugins: { legend: { display: false } },
        },
      });
    } else {
      trend.data = trendData; trend.update();
      kinds.data = kindData; kinds.update();
    }
  }

  load();
  setInterval(load, 30000);
})();
