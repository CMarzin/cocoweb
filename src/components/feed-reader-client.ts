const storageKey = "cocoweb.reader.read.v1";
const normalized = (text: string) => text.normalize("NFD").replace(/\p{Diacritic}/gu, "").toLowerCase();

for (const reader of document.querySelectorAll<HTMLElement>("[data-feed-reader]")) {
  const panel = reader.querySelector<HTMLElement>("[data-reader-controls]")!;
  const search = reader.querySelector<HTMLInputElement>("[data-reader-search]")!;
  const source = reader.querySelector<HTMLSelectElement>("[data-reader-source]")!;
  const unread = reader.querySelector<HTMLInputElement>("[data-reader-unread]")!;
  const count = reader.querySelector<HTMLElement>("[data-reader-count]")!;
  const empty = reader.querySelector<HTMLElement>("[data-reader-empty]")!;
  const rows = [...reader.querySelectorAll<HTMLElement>("[data-entry-id]")].map((row) => ({
    row,
    id: row.dataset.entryId!,
    source: row.dataset.sourceId!,
    text: normalized(row.dataset.search ?? ""),
    button: row.querySelector<HTMLButtonElement>("[data-reader-read]")!,
  }));
  const read = new Set<string>();
  try {
    const saved: unknown = JSON.parse(localStorage.getItem(storageKey) ?? "[]");
    if (Array.isArray(saved)) for (const id of saved) if (typeof id === "string") read.add(id);
  } catch {
    // The reader remains usable when storage is disabled or corrupted.
  }

  function render() {
    const terms = normalized(search.value.trim()).split(/\s+/).filter(Boolean);
    let shown = 0;
    for (const item of rows) {
      const wasRead = read.has(item.id);
      const visible = (!source.value || item.source === source.value) &&
        (!unread.checked || !wasRead) && terms.every((term) => item.text.includes(term));
      item.row.hidden = !visible;
      item.row.dataset.read = String(wasRead);
      item.button.setAttribute("aria-pressed", String(wasRead));
      shown += Number(visible);
    }
    count.textContent = String(shown);
    empty.hidden = shown !== 0;
  }

  for (const item of rows) {
    item.button.hidden = false;
    item.button.addEventListener("click", () => {
      if (read.has(item.id)) read.delete(item.id);
      else read.add(item.id);
      try { localStorage.setItem(storageKey, JSON.stringify([...read].slice(-1500))); } catch {}
      const moveFocus = unread.checked && read.has(item.id);
      render();
      if (moveFocus) unread.focus();
    });
  }
  search.addEventListener("input", render);
  source.addEventListener("change", render);
  unread.addEventListener("change", render);
  panel.hidden = false;
  render();
}
