// Aggregate counts, never percentages. Timings come from the runner's pooled
// samples so a slow document influences P95 exactly once per pass.
function poolResults(results, timing) {
  const sum = (key) => results.reduce((n, r) => n + r[key], 0)
  const gold = sum("gold")
  const exact = sum("exact")
  const predicted = sum("predicted")
  const by_type = {}
  for (const result of results) {
    for (const [type, counts] of Object.entries(result.by_type)) {
      const bucket = (by_type[type] ??= { gold: 0, covered: 0, partial: 0 })
      for (const key of Object.keys(bucket)) bucket[key] += counts[key]
    }
  }
  return {
    gold,
    exact,
    predicted,
    by_type,
    f1: (2 * exact) / (gold + predicted),
    precision: predicted ? exact / predicted : 0,
    recall: exact / gold,
    fully_covered: sum("fully_covered"),
    partial: sum("partial"),
    missed: sum("missed"),
    full_recall: sum("fully_covered") / gold,
    direct_gold: sum("direct_gold"),
    direct_covered: sum("direct_covered"),
    direct_recall: sum("direct_covered") / sum("direct_gold"),
    positive_docs: sum("positive_docs"),
    leak_rate: sum("leak_docs") / sum("positive_docs"),
    exposed_rate: sum("exposed_chars") / sum("sensitive_chars"),
    extra_rate: sum("extra_chars") / sum("other_chars"),
    unlabeled_changed:
      results[0].unlabeled_changed === undefined ? undefined : sum("unlabeled_changed"),
    ...timing,
  }
}

function selectedPanel(data, sample, dataset) {
  if (sample === "short") return data
  if (dataset !== "all") return data.sets[dataset + "_" + sample]
  const panels = Object.keys(data.datasets).map((id) => data.sets[id + "_" + sample])
  const total = (key) => panels.reduce((n, panel) => n + panel[key], 0)
  const timing = sample === "expanded" ? data.pooled_timing : data.pooled_timing?.[sample]
  const results = {}
  for (const id of Object.keys(data.systems)) {
    results[id] = poolResults(
      panels.map((p) => p.results[id]),
      timing?.[id],
    )
  }
  return {
    documents: total("documents"),
    characters: total("characters"),
    gold: total("gold"),
    results,
  }
}

// Equal distances represent tenfold changes. Include the entire run range.
function speedScale(rows) {
  const rates = rows.flatMap((r) => r.scores.docs_s_by_run)
  const start = Math.floor(Math.log10(Math.min(...rates)))
  const end = Math.max(start + 1, Math.ceil(Math.log10(Math.max(...rates))))
  return {
    ticks: Array.from({ length: end - start + 1 }, (_, i) => 10 ** (start + i)),
    position: (value) => (100 * (Math.log10(value) - start)) / (end - start),
  }
}

function rankedRows(rows, key, higherIsBetter, reverse) {
  const sign = higherIsBetter ? -1 : 1
  const ordered = [...rows].sort((a, b) => sign * (a.scores[key] - b.scores[key]))
  const ranked = ordered.map((row) => ({
    ...row,
    rank: 1 + ordered.findIndex((r) => r.scores[key] === row.scores[key]),
  }))
  return reverse ? ranked.reverse() : ranked
}

if (typeof module !== "undefined")
  module.exports = { poolResults, selectedPanel, speedScale, rankedRows }

// The ranking and both plots share one filtered sample and one row order.
function createRanking() {
  const rateLimit = (n) => (n < 100 ? rate(n) : Math.round(n))
  const overview = { f1: "Exact F1", full_recall: "Fully masked", docs_s: "Docs/s" }
  const columns = {
    ...overview,
    precision: "Precision",
    recall: "Recall",
    leak_rate: "Docs with misses",
    exposed_rate: "Exposed",
    extra_rate: "Extra masking",
    median_ms: "Median",
    p95_ms: "P95",
    resident_mib: "Memory",
  }
  const main = $("rankings")
  const detail = $("details-table")
  const tableFor = (k) => (Object.hasOwn(overview, k) ? main : detail)
  const heads = {}
  const query = new URL(location.href).searchParams
  let key = query.get("sort") || (split.value === "short" ? "docs_s" : "f1")
  let reverse = query.get("reverse") === "1"
  let rows, panel, activeKeys
  const items = Object.keys(systems).map((id) => {
    const row = main.tBodies[0].insertRow()
    const more = detail.tBodies[0].insertRow()
    const label = node("th", names[id])
    label.scope = "row"
    more.append(label)
    row.dataset.system = id
    const heading = node("th", "")
    heading.scope = "row"
    const name = node(modes.has(id) ? "a" : "span", names[id])
    if (modes.has(id)) name.href = "#mode-" + id
    const version = node("small", "")
    heading.append(name, version)
    row.append(heading)
    const cells = {}
    for (const k of Object.keys(columns)) {
      const cell = (tableFor(k) === main ? row : more).insertCell()
      cell.dataset.key = k
      cells[k] = cell
    }
    return { id, row, more, version, cells }
  })

  const choose = $("rank-metric")
  choose.onchange = () => {
    key = choose.value
    reverse = false
    sortRows()
  }
  $("sort-direction").onclick = () => {
    reverse = !reverse
    sortRows()
  }
  for (const [k, label] of Object.entries(columns)) {
    choose.add(new Option(label, k))
    const th = node("th", "")
    th.scope = "col"
    th.dataset.key = k
    const button = node("button", label)
    button.type = "button"
    button.setAttribute("aria-description", "Sortable. " + metrics[k])
    button.setAttribute("aria-label", label)
    button.title = metrics[k]
    const indicator = node("span", "")
    indicator.setAttribute("aria-hidden", "true")
    button.append(indicator)
    button.onclick = () => {
      reverse = k === key ? !reverse : false
      key = k
      sortRows()
    }
    th.append(button)
    if (k === "f1") th.append(node("small", "Precision and recall"))
    if (k === "full_recall") {
      const legend = node("small", "")
      legend.className = "legend"
      for (const text of ["Full", "Partial", "Missed"]) legend.append(node("span", text))
      th.append(legend)
    }
    if (k === "docs_s") {
      const axis = node("small", "")
      axis.className = "axis"
      th.append(axis)
    }
    heads[k] = th
    tableFor(k).tHead.rows[0].append(th)
  }

  function scoreText(k, value) {
    if (k === "docs_s") return rate(value)
    if (k.endsWith("_ms") || k === "resident_mib") return formatted(k, value)
    return (100 * value).toFixed(2) + "%"
  }

  function sortRows() {
    const descending = higher.has(key) !== reverse
    const direction = descending ? "descending" : "ascending"
    const order = rankedRows(rows, key, higher.has(key), reverse)
    for (const th of Object.values(heads)) {
      if (th.dataset.key === key) th.setAttribute("aria-sort", direction)
      else th.removeAttribute("aria-sort")
    }
    choose.value = key
    $("sort-direction").textContent = descending ? "↓" : "↑"
    $("sort-direction").setAttribute(
      "aria-label",
      descending ? "Sort ascending" : "Sort descending",
    )
    const timing = activeKeys.includes("docs_s")
    const matrix = [
      [
        "rank",
        "configuration",
        "version",
        "dataset",
        "sample",
        ...activeKeys,
        ...(timing ? ["min_docs_s", "max_docs_s"] : []),
      ],
    ]
    for (const { id, rank, row, more, scores, cells } of order) {
      for (const k of activeKeys) cells[k].classList.toggle("sorted", k === key)
      for (const tr of [row, more]) {
        const body = tr.parentNode
        if (body.moveBefore) body.moveBefore(tr, null)
        else body.append(tr)
      }
      const rates = scores.docs_s_by_run
      matrix.push([
        rank,
        ...systemLabel(id),
        dataset(),
        split.value,
        ...activeKeys.map((k) => scores[k]),
        ...(timing ? [Math.min(...rates), Math.max(...rates)] : []),
      ])
    }
    const leaders = order.filter((r) => r.rank === 1)
    const best = leaders[0].scores[key]
    const label = columns[key]
    const text = scoreText(key, best)
    const description =
      key === "docs_s"
        ? text + " docs/s"
        : key === "f1"
          ? text + " exact F1"
          : key.endsWith("_ms") || key === "resident_mib"
            ? label + " " + text
            : text + " " + label.toLowerCase()
    const bestNames = leaders.map(({ id }) => names[id]).join(" & ")
    $("leader").replaceChildren(
      node("strong", bestNames),
      (leaders.length === 1 ? " leads" : " tie") + " at " + description + ".",
      Object.assign(node("span", " Sorted by " + label + ", " + direction + "."), {
        className: "sr-only",
      }),
    )
    const bounds =
      dataset() === "all" &&
      key === "f1" &&
      leaders.length === 1 &&
      reports[split.value].pooled_uncertainty?.[leaders[0].id]?.f1_ci
    $("definition").textContent =
      (workloads[dataset()] ? workloads[dataset()] + " " : "") +
      metrics[key] +
      (bounds
        ? " The leading F1 has a 95% bootstrap interval of " +
          bounds.map((v) => scoreText(key, v)).join(" to ") +
          "."
        : "")
    $("rank-share").href = shareLink({ sort: key, ...(reverse && { reverse: "1" }) }, "benchmarks")
    const other = $("other-release")
    if (other) {
      const url = new URL($("rank-share").href)
      url.searchParams.set("version", otherRelease)
      other.href = url.href
    }
    csvLink($("rank-csv"), matrix, ["leaderboard", dataset(), split.value, key])
    $("rank-json").href = studyPath(split.value)
  }

  return function update(selected, changedStudy) {
    panel = selected
    rows = items.filter(({ id, row, more }) => {
      row.hidden = more.hidden = !visibleSystem(id)
      return !row.hidden
    })
    for (const entry of rows) {
      entry.scores = {
        ...panel.results[entry.id],
        resident_mib: reports[split.value].systems?.[entry.id].resident_mib,
      }
    }
    activeKeys = Object.keys(columns).filter((k) => rows.every((r) => Number.isFinite(r.scores[k])))
    if (changedStudy || !activeKeys.includes(key)) {
      key = split.value === "short" ? "docs_s" : "f1"
      reverse = false
    }
    for (const option of choose.options)
      option.hidden = option.disabled = !activeKeys.includes(option.value)
    for (const th of Object.values(heads)) {
      if (th.dataset.key) th.hidden = !activeKeys.includes(th.dataset.key)
    }
    for (const entry of rows) {
      entry.version.textContent = modes.has(entry.id)
        ? "Veilspan " + systemLabel(entry.id)[1]
        : entry.id === "stable"
          ? "Earlier release"
          : systems[entry.id][1]
      for (const k of Object.keys(columns)) entry.cells[k].hidden = !activeKeys.includes(k)
    }
    const scale = activeKeys.includes("docs_s") && speedScale(rows)
    $("scale-note").hidden = !scale
    $("measures").querySelector("h2").textContent = scale ? "Accuracy and latency" : "Accuracy"
    $("tradeoff").hidden = !scale
    if (scale) {
      explainModes(panel)
      const axis = heads.docs_s.querySelector(".axis")
      const ticks = scale.ticks.map((tick) => (tick < 1000 ? String(tick) : tick / 1000 + "k"))
      axis.replaceChildren(...ticks.map((tick) => node("span", tick)))
      $("scale-note").textContent =
        "Median and range · " + ticks[0] + "–" + ticks.at(-1) + " docs/s · 10× per step"
      main.style.setProperty("--steps", scale.ticks.length - 1)
    }
    for (const k of activeKeys) {
      const best = (higher.has(k) ? Math.max : Math.min)(...rows.map(({ scores }) => scores[k]))
      for (const { cells, scores } of rows) {
        const cell = cells[k]
        const value = node("span", scoreText(k, scores[k]))
        const mobileLabel = node("span", columns[k])
        mobileLabel.className = "cell-label"
        cell.replaceChildren(mobileLabel, value)
        if (tableFor(k) === main) {
          const track = node("span", "")
          track.className = "plot"
          track.setAttribute("aria-hidden", "true")
          cell.replaceChildren(mobileLabel, track, value)
          if (k === "f1") {
            const bar = node("span", "")
            bar.style.inlineSize = scores.f1 * 100 + "%"
            track.append(bar)
          } else if (k === "full_recall") {
            for (const field of ["fully_covered", "partial", "missed"]) {
              const part = node("span", "")
              part.style.inlineSize = (100 * scores[field]) / scores.gold + "%"
              track.append(part)
            }
            describeCell(
              cell,
              value,
              number(scores.fully_covered) +
                " fully masked, " +
                number(scores.partial) +
                " partial, " +
                number(scores.missed) +
                " missed",
            )
          } else {
            const low = Math.min(...scores.docs_s_by_run)
            const high = Math.max(...scores.docs_s_by_run)
            const range = node("span", "")
            range.className = "range"
            range.style.insetInlineStart = scale.position(low) + "%"
            range.style.inlineSize = scale.position(high) - scale.position(low) + "%"
            const dot = node("span", "")
            dot.className = "dot"
            dot.style.insetInlineStart = scale.position(scores.docs_s) + "%"
            track.append(range, dot)
            describeCell(cell, value, "Range " + rate(low) + " to " + rate(high) + " docs/s")
            const limits = node("small", rateLimit(low) + "–" + rateLimit(high))
            limits.className = "pass-range"
            limits.setAttribute("aria-hidden", "true")
            value.append(limits)
          }
        }
        cell.classList.toggle("best", scores[k] === best)
        if (scores[k] === best) {
          const bestLabel = node("span", " · best in column")
          bestLabel.className = "sr-only"
          value.append(bestLabel)
        }
      }
    }
    sortRows()
  }
}

function describeCell(cell, value, text) {
  const detail = node("span", " · " + text)
  detail.className = "sr-only"
  value.append(detail)
  cell.title = text
}

function explainModes(panel) {
  const { structured, balanced } = panel.results
  const delta = balanced.exact - structured.exact
  const faster = structured.docs_s / balanced.docs_s
  const comparison = delta
    ? "Balanced matched " +
      number(Math.abs(delta)) +
      (delta > 0 ? " more" : " fewer") +
      " values exactly."
    : "Both matched the same number of values exactly."
  const note = $("tradeoff")
  note.replaceChildren(
    node("strong", "Why the speed gap? "),
    "Structured uses rules alone and processed " +
      rate(faster) +
      "× as many documents per second here. Balanced also checks context with a local model. " +
      comparison +
      " ",
  )
  const field = balanced.by_type.first_name ? "first_name" : "name"
  const counts = balanced.by_type[field]
  if (counts) {
    const names = node("a", field === "first_name" ? "first names" : "names")
    names.href = shareLink({ metric: "full_recall", type: field }, "charts")
    note.append(
      "It fully masked " + number(counts.covered) + " of " + number(counts.gold) + " labeled ",
      names,
      ", compared with " + number(structured.by_type[field].covered) + " for Structured. ",
    )
  }
  const link = node("a", "Speed up Balanced batches")
  link.href = "../guide/#fast-batches"
  note.append(link, ".")
}
