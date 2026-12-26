// Shares display helpers with app.js. Only the six measured configurations participate.
function poolResults(samples, memory) {
  const sum = (key) => samples.reduce((n, s) => n + s.results[key], 0)
  const documents = samples.reduce((n, s) => n + s.documents, 0)
  // Reconstruct the elapsed time for each pass before taking the median.
  const speeds = samples[0].results.docs_s_by_run
    .map((_, i) => {
      const seconds = samples.reduce((n, s) => n + s.documents / s.results.docs_s_by_run[i], 0)
      return documents / seconds
    })
    .sort((a, b) => a - b)
  return {
    f1: (2 * sum("exact")) / (sum("gold") + sum("predicted")),
    precision: sum("exact") / sum("predicted"),
    recall: sum("exact") / sum("gold"),
    leak_rate: sum("leak_docs") / sum("positive_docs"),
    docs_s: speeds[Math.floor(speeds.length / 2)],
    resident_mib: memory,
  }
}

function enableScores(data) {
  const columns = {
    f1: ["F1", "Exact F1 balances precision and recall. A match needs both boundaries correct."],
    precision: ["Precision", metrics.precision],
    recall: ["Recall", metrics.recall],
    leak_rate: ["Doc miss rate", metrics.leak_rate],
    docs_s: [
      "Docs/s",
      "Median throughput across three runs after warm-up. The structured mode uses rules alone.",
    ],
    resident_mib: ["Memory", metrics.resident_mib],
  }
  const field = $("rank-dataset")
  const sample = $("rank-split")
  const table = $("rankings")
  const choose = $("rank-metric")
  const tbody = table.tBodies[0]
  const headers = table.tHead.rows[0]
  const query = new URL(location.href).searchParams
  if (["both", "gretel", "nemotron"].includes(query.get("dataset")))
    field.value = query.get("dataset")
  if (query.get("sample") === "original") sample.value = "original"
  let key = Object.hasOwn(columns, query.get("sort")) ? query.get("sort") : "f1"
  let reverse = query.get("reverse") === "1"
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
    if (k === "docs_s") return value.toLocaleString("en-US", { maximumFractionDigits: 1 })
    if (k === "resident_mib") return value.toFixed(1) + " MiB"
    return (value * 100).toFixed(2) + "%"
  }

  let rows, documents
  function sortRows() {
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
      ["rank", "configuration", "version", "dataset", "sample", ...Object.keys(columns)],
    ]
    for (const entry of order) {
      const { id, position, row, scores } = entry
      // Changing sort direction never awards first place to the worst value.
      const rank = bestFirst.findIndex((item) => item.scores[key] === scores[key]) + 1
      position.textContent = String(rank)
      row.classList.toggle("first", rank === 1)
      for (const k of Object.keys(columns)) entry.cells[k].classList.toggle("sorted", k === key)
      tbody.append(row)
      matrix.push([rank, ...systems[id], field.value, sample.value, ...Object.values(scores)])
    }
    const metricName = columns[key][0]
    const leaders = bestFirst.filter((item) => item.scores[key] === winner.scores[key])
    const names = leaders.map(({ id }) =>
      previews.has(id) ? systems[id][0] + " (preview)" : systems[id][0],
    )
    const value = scoreText(key, winner.scores[key])
    const score =
      key === "resident_mib"
        ? value
        : value + " " + (key === "f1" ? "F1" : metricName.toLowerCase())
    const detail = node("span", score + " · " + number(documents) + " documents")
    $("leader").replaceChildren(
      leaders.length === 1 ? "Winner · " : "Tied · ",
      node("strong", names.join(" & ")),
      " ",
      detail,
    )
    $("definition").textContent =
      columns[key][1] + (sign < 0 ? " Higher is better." : " Lower is better.")
    const link = new URL(location.href)
    link.search = new URLSearchParams({ dataset: field.value, sample: sample.value, sort: key })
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
        field.value,
        sample.value,
        key,
      ].join("-") + ".csv"
  }

  function calculate() {
    const selected = field.value === "both" ? Object.keys(datasets) : [field.value]
    const panels = selected.map((ds) => data.sets[ds + "_" + sample.value])
    documents = panels.reduce((sum, panel) => sum + panel.documents, 0)
    rows = allRows.filter((item) => visibleSystem(item.id))
    tbody.replaceChildren()
    for (const item of rows) {
      const samples = panels.map((panel) => {
        return { documents: panel.documents, results: panel.results[item.id] }
      })
      item.scores = poolResults(samples, data.systems[item.id].resident_mib)
    }
    for (const k of Object.keys(columns)) {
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
  field.onchange = sample.onchange = calculate
  releasedOnly.addEventListener("change", calculate)
  let previousDataset = dataset()
  let previousMetric = key
  function view(chart, sync) {
    $("leaderboard").hidden = $("rank-filters").hidden = chart
    $("charts").hidden = !chart
    if (sync && chart) {
      if (field.value !== "both") $(field.value).checked = true
      previousDataset = dataset()
      if (previousMetric !== key || Object.hasOwn(columns, metric.value)) {
        metric.value = key
        category.value = ""
      }
      split.value = sample.value
      split.dispatchEvent(new Event("change", { bubbles: true }))
    } else if (sync) {
      sample.value = split.value
      if (dataset() !== previousDataset || field.value !== "both") field.value = dataset()
      if (Object.hasOwn(columns, metric.value) && key !== metric.value) {
        key = metric.value
        reverse = false
      }
      previousMetric = key
      calculate()
    }
  }
  const initialChart = query.has("metric") || query.has("type")
  if (initialChart) field.value = dataset()
  for (const radio of document.querySelectorAll('input[name="view"]')) {
    radio.checked = (radio.value === "chart") === initialChart
    radio.onchange = () => view(radio.value === "chart", true)
  }
  calculate()
  view(initialChart, false)
  $("views").hidden = false
}

if (typeof module !== "undefined") module.exports = { poolResults }
