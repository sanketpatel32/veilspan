// Preserve published deep links while keeping messages and drafts out of URLs.
;(() => {
  const oldTry = /\/try\/(?:index\.html)?$/.test(location.pathname)
  const base = new URL(oldTry ? "../" : "./", location.href)
  const report = new Set([
    "benchmarks",
    "ages",
    "age-python",
    "modes",
    "mode-balanced",
    "mode-structured",
    "mode-high_recall",
    "dataset-summary",
  ])
  const guide = new Set(["install", "guide", "python-only", "preview", "modes-code"])
  const filters = ["sample", "version", "dataset", "metric", "type", "sort", "reverse", "released"]
  function follow() {
    const key = location.hash.slice(1)
    const query = new URLSearchParams(location.search)
    if (oldTry) {
      if (["support", "bug", "intake", "notes"].includes(key)) base.hash = key
      location.replace(base)
    } else if (guide.has(key)) {
      location.replace(new URL("guide/#" + key, base))
    } else if (report.has(key) || (!key && filters.some((name) => query.has(name)))) {
      const next = new URL("benchmarks/", base)
      if (key && key !== "benchmarks") next.hash = key
      for (const name of filters) {
        const value = query.get(name)
        if (
          name === "version"
            ? ["0.2.0", "0.3.0"].includes(value)
            : value && /^[a-z0-9_]+$/.test(value)
        )
          next.searchParams.set(name, value)
      }
      location.replace(next)
    }
  }
  follow()
  window.addEventListener("hashchange", follow)
})()
