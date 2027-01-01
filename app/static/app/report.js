// The compliance report: its JSON download, rows that links can open, and
// every row open on paper.
(() => {
  const rows = () => document.querySelectorAll("details.report-control");

  document.addEventListener("click", (event) => {
    const button = event.target.closest("[data-download-report]");
    if (!button) return;
    // From the page itself, so the file carries the fingerprint shown on it.
    const data = JSON.parse(document.getElementById("report-json").textContent);
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
    const link = Object.assign(document.createElement("a"), {
      href: URL.createObjectURL(blob), download: button.dataset.filename,
    });
    link.click();
    URL.revokeObjectURL(link.href);
  });

  // A link to one standard (#control-<id>) opens it.
  const openLinked = () => {
    const row = location.hash.startsWith("#control-") && document.getElementById(location.hash.slice(1));
    if (!row) return;
    row.open = true;
    row.scrollIntoView();
  };
  openLinked();
  window.addEventListener("hashchange", openLinked);

  window.addEventListener("beforeprint", () => rows().forEach((row) => {
    if (!row.open) { row.open = true; row.dataset.openedToPrint = ""; }
  }));
  window.addEventListener("afterprint", () => rows().forEach((row) => {
    if ("openedToPrint" in row.dataset) { row.open = false; delete row.dataset.openedToPrint; }
  }));
})();
