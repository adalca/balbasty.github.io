/* Publications page: filters, search, abstract/BibTeX toggles, .bib download.
 * Runs on every page load, including instant navigation (document$). */

function setupPublications() {
  const root = document.querySelector(".md-content");
  if (!root) return;

  // Abstract / BibTeX toggles and "+N authors" buttons (all pages)
  root.querySelectorAll(".pub").forEach((pub) => {
    pub.querySelectorAll(".pub-toggle").forEach((btn) => {
      btn.setAttribute("aria-expanded", "false");
      btn.addEventListener("click", () => {
        const panel = pub.querySelector(`[data-panel="${btn.dataset.target}"]`);
        if (!panel) return;
        panel.hidden = !panel.hidden;
        btn.setAttribute("aria-expanded", String(!panel.hidden));
      });
    });
    pub.querySelectorAll(".pub-more").forEach((btn) => {
      btn.addEventListener("click", () => {
        pub.querySelectorAll(".pub-author[hidden]").forEach((a) => (a.hidden = false));
        pub.querySelectorAll(".pub-more").forEach((b) => b.remove());
      });
    });
  });

  const toolbar = root.querySelector(".pub-toolbar");
  if (!toolbar) return;
  const pubs = Array.from(root.querySelectorAll(".pub-list .pub"));
  const years = Array.from(root.querySelectorAll("h2.pub-year"));
  const filters = Array.from(toolbar.querySelectorAll(".pub-filter"));
  const search = toolbar.querySelector(".pub-search input");
  const empty = root.querySelector(".pub-empty");
  let current = "all";

  const fold = (s) =>
    s.normalize("NFKD").replace(/[̀-ͯ]/g, "").toLowerCase();

  function apply() {
    const terms = fold(search.value).split(/\s+/).filter(Boolean);
    let shown = 0;
    pubs.forEach((pub) => {
      const okFilter =
        current === "all" ||
        (current === "selected"
          ? pub.dataset.selected === "true"
          : pub.dataset.category === current);
      const text = pub.dataset.search;
      const okSearch = terms.every((t) => text.includes(t));
      pub.hidden = !(okFilter && okSearch);
      if (!pub.hidden) shown++;
    });
    // hide year headings (and their TOC entries) without visible entries
    years.forEach((h) => {
      const list = h.nextElementSibling;
      const any = list && list.querySelector(".pub:not([hidden])");
      h.hidden = !any;
      const toc = document.querySelector(`.md-nav--secondary a[href="#${h.id}"]`);
      if (toc) toc.parentElement.hidden = !any;
    });
    if (empty) empty.hidden = shown > 0;
  }

  filters.forEach((btn) =>
    btn.addEventListener("click", () => {
      current = btn.dataset.filter;
      filters.forEach((b) => b.setAttribute("aria-pressed", String(b === btn)));
      apply();
    })
  );
  search.addEventListener("input", apply);

  // Download the BibTeX of the publications currently shown
  toolbar.querySelector(".pub-download").addEventListener("click", () => {
    const entries = pubs
      .filter((p) => !p.hidden)
      .map((p) => p.querySelector('[data-panel="bibtex"] code').textContent.trim());
    const blob = new Blob([entries.join("\n\n") + "\n"], { type: "text/x-bibtex" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = "balbastre.bib";
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(a.href);
  });
}

if (typeof document$ !== "undefined") {
  document$.subscribe(setupPublications);
} else {
  document.addEventListener("DOMContentLoaded", setupPublications);
}
