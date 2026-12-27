// Shares display helpers with app.js. Only the six measured configurations participate.
function passRates(samples) {
  const documents = samples.reduce((n, s) => n + s.documents, 0)
  // Reconstruct the elapsed time for each pass before taking the median.
  return samples[0].results.docs_s_by_run
    .map((_, i) => {
      const seconds = samples.reduce((n, s) => n + s.documents / s.results.docs_s_by_run[i], 0)
      return documents / seconds
    })
    .sort((a, b) => a - b)
}

function poolResults(samples, memory, speeds) {
  const sum = (key) => samples.reduce((n, s) => n + s.results[key], 0)
  const quality = {
    f1: (2 * sum("exact")) / (sum("gold") + sum("predicted")),
    precision: sum("exact") / sum("predicted"),
    recall: sum("exact") / sum("gold"),
    leak_rate: sum("leak_docs") / sum("positive_docs"),
  }
  if (!samples[0].results.docs_s_by_run) {
    return {
      ...quality,
      exposed_rate: sum("exposed_chars") / sum("sensitive_chars"),
      extra_rate: sum("extra_chars") / sum("other_chars"),
    }
  }
  speeds ??= passRates(samples)
  return {
    ...quality,
    docs_s: speeds[Math.floor(speeds.length / 2)],
    resident_mib: memory,
  }
}

// These rates come from completed strings, not the older span-only baselines.
function shortScores(result) {
  const { docs_s, median_ms, p95_ms, f1, precision, recall, docs_s_by_run } = result
  return {
    scores: { docs_s, median_ms, p95_ms, f1, precision, recall },
    range: [Math.min(...docs_s_by_run), Math.max(...docs_s_by_run)],
  }
}

function enableScores(short) {
  const columns = {
    docs_s: [
      "Docs/s",
      "Documents per second, measured one at a time after warm-up. Downloads and setup are excluded.",
    ],
    median_ms: ["Median", metrics.median_ms],
    p95_ms: ["P95", metrics.p95_ms],
    f1: ["F1", "Exact F1 balances precision and recall. A match needs both boundaries correct."],
    precision: ["Precision", metrics.precision],
    recall: ["Recall", metrics.recall],
    leak_rate: ["Docs with misses", metrics.leak_rate],
    resident_mib: ["Memory", metrics.resident_mib],
    exposed_rate: ["Text exposed", metrics.exposed_rate],
    extra_rate: ["Extra masking", metrics.extra_rate],
  }
  const field = $("rank-dataset")
  const sample = $("rank-split")
  const table = $("rankings")
  const choose = $("rank-metric")
  const tbody = table.tBodies[0]
  const headers = table.tHead.rows[0]
  const query = new URL(location.href).searchParams
  datasetOptions(field, sample.value, query.get("dataset"), true)
  const startSpeed = Boolean(short && query.get("sample") === "short")
  const requested = Object.hasOwn(columns, query.get("sort")) ? query.get("sort") : ""
  let key = !startSpeed && requested ? requested : "f1"
  let reverse = !startSpeed && query.get("reverse") === "1"
  const savedSort = {
    rank: { key, reverse },
    speed: {
      key: startSpeed && requested ? requested : "docs_s",
      reverse: startSpeed && query.get("reverse") === "1",
    },
  }
  let speed = false
  const allRows = Object.keys(systems).map((id) => {
    const row = tbody.insertRow()
    row.dataset.system = id
    const name = node("th", "")
    name.scope = "row"
    const position = node("span", "")
    position.className = "position"
    const title = node("span", "")
    if (previews.has(id)) {
      const link = node("a", systems[id][0])
      link.href = "#mode-" + id
      title.append(link)
    } else title.textContent = systems[id][0]
    title.append(node("small", systems[id][1]))
    name.append(position, title)
    row.append(name)
    const cells = {}
    for (const k of Object.keys(columns)) cells[k] = row.insertCell()
    return { id, row, position, cells }
  })

  function scoreText(k, value) {
    if (k.endsWith("_ms")) return formatted(k, value)
    if (k === "docs_s") return value.toLocaleString("en-US", { maximumFractionDigits: 1 })
    if (k === "resident_mib") return value.toFixed(1) + " MiB"
    return (value * 100).toFixed(2) + "%"
  }

  let rows, documents, annotations, characters, activeKeys
  function sortRows() {
    const study = speed ? "short" : sample.value
    const workload = speed ? "all" : field.value
    choose.value = key
    const sign = higher.has(key) ? -1 : 1
    const bestFirst = [...rows].sort((a, b) => sign * (a.scores[key] - b.scores[key]))
    const winner = bestFirst[0]
    const descending = reverse ? sign > 0 : sign < 0
    const direction = descending ? "descending" : "ascending"
    for (const h of headers.cells) {
      if (h.dataset.key === key) h.setAttribute("aria-sort", direction)
      else h.removeAttribute("aria-sort")
    }
    const order = reverse ? [...bestFirst].reverse() : bestFirst
    const matrix = [
      [
        "rank",
        "configuration",
        "version",
        "dataset",
        "sample",
        ...activeKeys,
        ...(activeKeys.includes("docs_s") ? ["min_docs_s", "max_docs_s"] : []),
      ],
    ]
    for (const entry of order) {
      const { id, position, row, scores } = entry
      // Changing sort direction never awards first place to the worst value.
      const rank = bestFirst.findIndex((item) => item.scores[key] === scores[key]) + 1
      position.textContent = String(rank)
      row.classList.toggle("first", rank === 1)
      for (const k of activeKeys) entry.cells[k].classList.toggle("sorted", k === key)
      tbody.append(row)
      matrix.push([
        rank,
        ...systems[id],
        workload,
        study,
        ...activeKeys.map((k) => scores[k]),
        ...entry.range,
      ])
    }
    const metricName = columns[key][0]
    const leaders = bestFirst.filter((item) => item.scores[key] === winner.scores[key])
    const names = leaders.map(({ id }) =>
      previews.has(id) ? systems[id][0] + " (preview)" : systems[id][0],
    )
    const value = scoreText(key, winner.scores[key])
    const unit =
      key === "f1"
        ? "F1"
        : key === "exposed_rate"
          ? "of sensitive characters exposed"
          : metricName.toLowerCase()
    const score = key.endsWith("_ms") ? metricName + " " + value : value + " " + unit
    const detail = node(
      "span",
      key === "resident_mib"
        ? value + " after warm-up"
        : score + " · " + number(documents) + (speed ? " messages" : " documents"),
    )
    $("leader").replaceChildren(
      leaders.length === 1 ? "Winner · " : "Tied · ",
      node("strong", names.join(" & ")),
      " ",
      detail,
    )
    let explanation = columns[key][1] + (sign < 0 ? " Higher is better." : " Lower is better.")
    if (key === "f1") {
      explanation += " Scored on " + number(annotations) + " labeled values."
      if (!speed && field.value === "all") {
        const bounds = reports[sample.value].pooled_uncertainty[winner.id].f1_ci
        explanation +=
          " The winner’s 95% bootstrap interval is " +
          bounds.map((v) => scoreText("f1", v)).join(" to ") +
          "."
      }
    }
    if (key === "docs_s") {
      explanation +=
        " Average input length was " + number(Math.round(characters / documents)) + " characters."
      explanation +=
        " The fastest configuration ranged from " +
        winner.range.map((rate) => scoreText("docs_s", rate)).join(" to ") +
        " docs/s."
    }
    $("definition").textContent =
      (combined(workload) ? "" : workloads[workload] + " ") + explanation
    const link = new URL(location.href)
    link.search = new URLSearchParams({ dataset: workload, sample: study, sort: key })
    if (releasedOnly.checked) link.searchParams.set("released", "1")
    if (reverse) link.searchParams.set("reverse", "1")
    link.hash = "benchmarks"
    $("rank-share").href = link.href
    const csv = $("rank-csv")
    if (csv.href) URL.revokeObjectURL(csv.href)
    csv.href = URL.createObjectURL(
      new Blob([matrix.map((line) => line.join(",")).join("\r\n") + "\r\n"], {
        type: "text/csv;charset=utf-8",
      }),
    )
    csv.download =
      [
        "veilspan",
        "leaderboard",
        releasedOnly.checked ? "released" : "all",
        workload,
        study,
        key,
      ].join("-") + ".csv"
  }

  function showWinners(data) {
    const winners = $("dataset-winners")
    winners.replaceChildren()
    const source = Object.keys(data.datasets)
    $("winners-info").textContent =
      studyNames[sample.value] +
      " · " +
      (releasedOnly.checked ? "Versions released at the time of testing. " : "Includes pre-release measurements for Veilspan 0.2. ") +
      "Select a dataset to see all its scores."
    const third = sample.value === "retest" ? "exposed_rate" : "docs_s"
    const thirdLabel = third === "docs_s" ? "Fastest" : "Least exposed"
    $("winner-third").textContent = thirdLabel
    for (const ds of source) {
      const panel = data.sets[ds + "_" + sample.value]
      const row = winners.insertRow()
      const heading = node("th", "")
      heading.scope = "row"
      const button = node("button", datasets[ds])
      button.type = "button"
      button.onclick = () => {
        field.value = ds
        calculate()
        field.focus()
        field.scrollIntoView({ block: "center" })
      }
      heading.append(button, node("small", number(panel.documents) + " documents"))
      row.append(heading)
      for (const k of ["f1", "recall", third]) {
        const best = higher.has(k) ? Math.max : Math.min
        const top = best(...rows.map(({ id }) => panel.results[id][k]))
        const names = rows
          .filter(({ id }) => panel.results[id][k] === top)
          .map(({ id }) => systems[id][0])
        const cell = row.insertCell()
        const label = node("span", k === third ? thirdLabel : columns[k][0])
        label.setAttribute("aria-hidden", "true")
        const winner = node("strong", names.join(" & "))
        const score = node("small", scoreText(k, top) + (k === "docs_s" ? " docs/s" : ""))
        cell.append(label, winner, score)
      }
    }
  }

  function loadRanking() {
    const data = reports[sample.value]
    const retest = sample.value === "retest"
    if (!$("leaderboard").hidden) describeStudy(sample.value, field.value, short)
    const selected = combined(field.value) ? Object.keys(data.datasets) : [field.value]
    const panels = selected.map((ds) => data.sets[ds + "_" + sample.value])
    documents = panels.reduce((sum, panel) => sum + panel.documents, 0)
    annotations = panels.reduce((sum, panel) => sum + panel.gold, 0)
    characters = panels.reduce((sum, panel) => sum + panel.characters, 0)
    $("rank-json").href = studyPath(sample.value)
    for (const item of rows) {
      const samples = panels.map((panel) => {
        return { documents: panel.documents, results: panel.results[item.id] }
      })
      const rates = retest ? undefined : passRates(samples)
      item.range = rates ? [rates[0], rates[rates.length - 1]] : []
      item.scores = poolResults(samples, data.systems[item.id].resident_mib, rates)
    }
    showWinners(data)
  }

  function calculate() {
    rows = allRows.filter((item) => visibleSystem(item.id))
    tbody.replaceChildren()
    if (speed) {
      documents = short.documents
      characters = short.characters
      annotations = short.labels
      describeStudy("short", "all", short)
      $("rank-json").href = studyPath("short")
      for (const item of rows) Object.assign(item, shortScores(short.results[item.id]))
    } else {
      loadRanking()
    }
    activeKeys = Object.keys(rows[0].scores)
    if (!activeKeys.includes(key)) {
      key = speed ? "docs_s" : "f1"
      reverse = false
    }
    for (const h of headers.cells) {
      if (h.dataset.key) h.hidden = !activeKeys.includes(h.dataset.key)
    }
    for (const option of choose.options) {
      option.disabled = option.hidden = !activeKeys.includes(option.value)
    }
    for (const { cells } of rows) {
      for (const k of Object.keys(columns)) cells[k].hidden = !activeKeys.includes(k)
    }
    for (const k of activeKeys) {
      const best = (higher.has(k) ? Math.max : Math.min)(...rows.map((item) => item.scores[k]))
      for (const { cells, scores } of rows) {
        const cell = cells[k]
        const value = node("span", scoreText(k, scores[k]))
        cell.replaceChildren(value)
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

  for (const [k, [label]] of Object.entries(columns)) {
    choose.add(new Option(label, k))
    const th = node("th", "")
    th.scope = "col"
    th.dataset.key = k
    const button = node("button", label)
    button.type = "button"
    button.setAttribute("aria-label", label)
    button.setAttribute("aria-description", "Sortable")
    button.title = columns[k][1]
    const indicator = node("span", "")
    indicator.setAttribute("aria-hidden", "true")
    button.append(indicator)
    button.onclick = () => {
      reverse = k === key ? !reverse : false
      key = k
      sortRows()
    }
    th.append(button)
    headers.append(th)
  }
  choose.onchange = () => {
    key = choose.value
    reverse = false
    sortRows()
  }
  field.onchange = calculate
  sample.onchange = () => {
    if (sample.value === "expanded") {
      key = "docs_s"
      reverse = false
    }
    datasetOptions(field, sample.value, field.value, true)
    calculate()
  }
  releasedOnly.addEventListener("change", calculate)
  let previousDataset = dataset()
  let previousMetric = key
  let currentView
  function view(name) {
    const previousView = currentView
    currentView = name
    const chart = name === "chart"
    const nextSpeed = name === "speed"
    if (
      previousView === "chart" &&
      split.value === "short" &&
      nextSpeed &&
      Object.hasOwn(columns, metric.value) &&
      savedSort.speed.key !== metric.value
    ) {
      savedSort.speed = { key: metric.value, reverse: false }
    }
    if (speed !== nextSpeed) {
      savedSort[speed ? "speed" : "rank"] = { key, reverse }
      const nextSort = savedSort[nextSpeed ? "speed" : "rank"]
      key = nextSort.key
      reverse = nextSort.reverse
      speed = nextSpeed
    }
    $("leaderboard").hidden = chart
    $("rank-filters").hidden = chart || speed
    $("charts").hidden = !chart
    $("speed-method").hidden = !speed
    $("rank-method").hidden = $("dataset-summary").hidden = speed
    if (speed) {
      calculate()
      return
    }
    if (chart && previousView === "speed") {
      split.value = "short"
      metric.value = savedSort.speed.key
      category.value = ""
      split.dispatchEvent(new Event("change", { bubbles: true }))
    } else if (chart && !previousView) {
      split.dispatchEvent(new Event("change", { bubbles: true }))
    } else if (chart) {
      if (previousMetric !== key || Object.hasOwn(columns, metric.value)) {
        metric.value = key
        category.value = ""
      }
      split.value = sample.value
      datasetOptions($("dataset"), split.value, combined(field.value) ? dataset() : field.value)
      previousDataset = dataset()
      split.dispatchEvent(new Event("change", { bubbles: true }))
    } else if (previousView === "chart" && split.value !== "short") {
      const keepCombined =
        combined(field.value) && dataset() === previousDataset && sample.value === split.value
      sample.value = split.value
      datasetOptions(field, sample.value, keepCombined ? field.value : dataset(), true)
      if (Object.hasOwn(columns, metric.value) && key !== metric.value) {
        key = metric.value
        reverse = false
      }
      previousMetric = key
      calculate()
    } else {
      calculate()
    }
  }
  const initial = query.has("metric") || query.has("type") ? "chart" : startSpeed ? "speed" : "rank"
  if (initial === "chart" && split.value !== "short") field.value = dataset()
  $("speed-choice").hidden = !short
  for (const radio of document.querySelectorAll('input[name="view"]')) {
    radio.checked = radio.value === initial
    radio.onchange = () => view(radio.value)
  }
  view(initial)
  $("views").hidden = false
}

if (typeof module !== "undefined") module.exports = { poolResults, shortScores }
