// The report form: rows a picked label or stack already covers show a check
// mark, searching narrows a list, "Every project" hides the project picks.
(() => {
  const form = document.getElementById("report-form");

  const showCovered = () => form.querySelectorAll("[data-picks]").forEach((section) => {
    const picked = new Set([...section.querySelectorAll("[data-pick-by]:checked")].map((box) => box.value));
    section.querySelectorAll("[data-pick-option]").forEach((row) => {
      const by = [...row.querySelectorAll("[data-pick-group]")].filter((badge) => picked.has(badge.dataset.pickGroup));
      // The box keeps its own tick, so unpicking the label brings it back.
      row.querySelector("input").classList.toggle("hidden", by.length > 0);
      row.querySelector("[data-pick-covered]").classList.toggle("hidden", !by.length);
      row.querySelector("label").classList.toggle("pointer-events-none", by.length > 0);
      row.title = by.length ? `Included by ${by.map((badge) => badge.textContent).join(", ")}` : "";
      row.querySelectorAll("[data-pick-group]").forEach((badge) => badge.classList.toggle("badge-success", by.includes(badge)));
    });
  });

  const showProjects = () => form.querySelector("[data-picked-projects]")
    .classList.toggle("hidden", form.elements.projects_from.value !== "picked");

  form.addEventListener("change", () => { showCovered(); showProjects(); });
  form.addEventListener("input", (event) => {
    if (!event.target.matches("[data-pick-search]")) return;
    const list = event.target.closest("[data-pick-list]");
    const words = event.target.value.toLowerCase().split(/\s+/).filter(Boolean);
    let shown = 0;
    const rows = list.querySelectorAll("[data-pick-option]");
    rows.forEach((row) => {
      const match = words.every((word) => row.dataset.search.includes(word));
      row.classList.toggle("hidden", !match);
      shown += match;
    });
    list.querySelector("[data-pick-none]").classList.toggle("hidden", shown > 0 || !rows.length);
  });
  showCovered();
  showProjects();
})();
