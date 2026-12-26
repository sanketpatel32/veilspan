const $ = (id) => document.getElementById(id)
const metrics = {
  full_recall:
    "A value counts only when every character is masked, including spaces. Multiple matches can cover one value.",
  direct_recall:
    "Full coverage for a fixed set of names, contact details, birth dates and personal, medical or financial IDs. See the report for the exact list.",
  leak_rate:
    "Documents with at least one exposed character in an annotated value, among documents containing sensitive values.",
  exposed_rate:
    "The share of sensitive characters left visible. An exposed character counts even when the rest of the value was masked.",
  extra_rate:
    "The share of characters outside annotated values that were also masked. Some unannotated text can still be sensitive.",
  unlabeled_rate:
    "Share of documents without target labels where the detector marked something. Incomplete labels can make a valid detection look like a false alarm.",
  f1: "The harmonic mean of exact precision and recall. Only matches with both boundaries correct count.",
  precision: "Of all spans the tool flagged, the share matching an annotation exactly.",
  recall: "Of all annotated spans, the share detected with both boundaries correct.",
  median_ms: "Half the documents took this long or less to process after warm-up.",
  p95_ms: "95% of documents took this long or less to process after warm-up.",
  p99_ms: "99% of documents took this long or less to process after warm-up.",
  docs_s:
    "Documents processed per second, one at a time. Median throughput across three warm runs.",
  chars_s: "Input characters processed per second. This accounts for different document lengths.",
  first_ms:
    "From importing each detector to processing the first example in a fresh process, with models cached.",
  resident_mib:
    "Memory resident after warm-up, including child processes. Shared pages can count twice. This is a snapshot.",
  clean_changed:
    "How many of 100 synthetic messages without personal information triggered masking. This separate test uses 20 templates.",
}
const systems = {
  stable: ["Veilspan", "v0.1.0 stable"],
  balanced: ["Veilspan Balanced", "v0.2.0 preview"],
  high_recall: ["Veilspan High Recall", "v0.2.0 preview"],
  structured: ["Veilspan Structured", "v0.2.0 preview"],
  presidio: ["Microsoft Presidio", "2.2.366 · spaCy small"],
  scrubadub: ["scrubadub", "2.0.1 · Default"],
}
const previews = new Set(["balanced", "high_recall", "structured"])
const releasedOnly = $("released-only")
const visibleSystem = (id) => !releasedOnly.checked || !previews.has(id)
const globals = new Set(["first_ms", "resident_mib", "clean_changed"])
const higher = new Set([
  "full_recall",
  "direct_recall",
  "precision",
  "f1",
  "recall",
  "docs_s",
  "chars_s",
])
const datasets = {
  all: "All 6 datasets",
  gretel: "Gretel",
  nemotron: "Nemotron",
  finance: "Gretel Finance",
  ylemis: "Ylemis India",
  mozilla: "Mozilla Chat",
  tamarillo: "Tamarillo Agent",
}
const workloads = {
  gretel: "Short English messages and forms with personal and medical identifiers.",
  nemotron: "Longer forms and prose from a range of industries.",
  finance: "Financial documents, including company names and overlapping labels.",
  ylemis: "Indian English business text with local addresses and identity numbers.",
  mozilla: "Short chat messages, including examples where public names should remain visible.",
  tamarillo:
    "Agent inputs, logs, synthetic credentials and clinical referrals. Use a dedicated scanner for secrets.",
}
const studyNames = {
  retest: "Accuracy retest",
  expanded: "Earlier speed",
  heldout: "Earlier holdout",
  original: "Original sample",
}
const reports = {}
function studyPath(sample) {
  if (sample === "short") return "short-text.json"
  if (sample === "expanded" || sample === "retest") return "results-" + sample + "-v0.2.0.json"
  return "results-v0.2.0.json"
}
// The retest has accuracy by workload, but no per-dataset timings or memory.
const originalMetrics = new Set([
  "first_ms",
  "median_ms",
  "p95_ms",
  "p99_ms",
  "docs_s",
  "chars_s",
  "resident_mib",
  "unlabeled_rate",
])
function describeStudy(sample, selected, short) {
  const context = $("study-context")
  $("accuracy-note").hidden = sample === "short"
  $("speed-note").hidden = sample !== "short"
  if (sample === "short") {
    context.textContent =
      "Time to return masked text in Python. Three warm passes on " +
      number(short.documents) +
      " short messages from six datasets."
    return
  }
  if (sample !== "retest") {
    context.textContent =
      sample === "expanded"
        ? "Earlier builds on one Windows PC. Presidio and scrubadub returned detection positions only."
        : "This earlier study used two datasets and older builds."
    return
  }
  context.textContent = releasedOnly.checked
    ? "Released tools show their original scores."
    : "Only preview modes were retested on development data."
  if (short || reports.expanded) {
    const params = short
      ? new URLSearchParams({ sample: "short" })
      : new URLSearchParams({ sample: "expanded", dataset: selected, sort: "docs_s" })
    if (releasedOnly.checked) params.set("released", "1")
    const link = node("a", short ? "Compare redaction speed" : "Earlier speed and memory study")
    link.href = "?" + params + "#benchmarks"
    context.append(" ", link, ".")
  }
}
const combined = (value) => value === "all" || value === "both"
function chooseValue(input, value) {
  if ([...input.options].some((o) => o.value === value)) input.value = value
}

function datasetOptions(field, sample, selected, includeCombined = false) {
  if (sample === "short") {
    field.replaceChildren(new Option(datasets.all, "all"))
    return
  }
  const names = Object.keys(reports[sample].datasets)
  const options = names.map((id) => new Option(datasets[id], id))
  if (includeCombined) {
    options.unshift(
      names.length > 2
        ? new Option("All " + names.length + " datasets", "all")
        : new Option("Both datasets", "both"),
    )
  }
  field.replaceChildren(...options)
  chooseValue(field, selected)
}
const labels = {
  ipv4: "IPv4",
  ipv6: "IPv6",
  ssn: "Social Security number",
  api_key: "API key",
  url: "URL",
  cvv: "Card verification code",
  pin: "PIN",
  swift_bic: "SWIFT / BIC",
  tax_id: "Tax ID",
  employee_id: "Employee ID",
  customer_id: "Customer ID",
  unique_id: "Unique ID",
  national_id: "National ID",
  mac_address: "MAC address",
  http_cookie: "HTTP cookie",
  credit_debit_card: "Credit or debit card",
  date_time: "Date and time",
  iban: "IBAN",
  bban: "BBAN",
  ip: "IP address",
  ip_address: "IP address",
  pan: "PAN",
  ifsc: "IFSC",
  gstin: "GSTIN",
  upi_id: "UPI ID",
  account_id: "Account ID",
  url_token: "URL token",
  database_uri: "Database URI",
  id_in_context: "ID in context",
}
function describe(key) {
  return labels[key] || key[0].toUpperCase() + key.slice(1).replaceAll("_", " ")
}

const controls = $("controls")
const category = $("category")
const split = $("split")
const metric = $("metric")
const report = $("report")
const dataset = () => $("dataset").value
const number = (value) => value.toLocaleString("en-US")
const node = (tag, text) => {
  const element = document.createElement(tag)
  element.textContent = text
  return element
}
function formatted(key, value) {
  if (key.endsWith("_ms"))
    return value >= 1000
      ? (value / 1000).toFixed(2) + " s"
      : value.toLocaleString("en-US", { maximumFractionDigits: 3 }) + " ms"
  if (key.endsWith("_s")) return value.toLocaleString("en-US", { maximumFractionDigits: 1 }) + "/s"
  if (key === "resident_mib") return value.toFixed(1) + " MiB"
  if (key === "clean_changed") return value + " / 100"
  return (100 * value).toFixed(key === "extra_rate" ? 2 : 1) + "%"
}

function chart(title, key, entries) {
  const table = document.createElement("table")
  table.setAttribute("aria-label", title)
  const max = Math.max(...entries.map((e) => e.value))
  let ceiling = 1
  if (key === "extra_rate") ceiling = Math.max(0.01, Math.ceil(max * 100) / 100)
  else if (key === "clean_changed") ceiling = 100
  else if (key.endsWith("_ms") || key.endsWith("_s") || key === "resident_mib") ceiling = max || 1
  const header = table.createTHead().insertRow()
  const compareExtra = entries[0].extra !== undefined
  const breakdown = entries[0].partial !== undefined
  const headers = [
    "Detector",
    "0 – " + formatted(key, ceiling),
    compareExtra || breakdown ? "Coverage" : "Result",
  ]
  if (compareExtra) headers.push("Extra masking")
  if (breakdown) headers.push("Missed values")
  for (const label of headers) {
    const col = node("th", label)
    col.scope = "col"
    header.append(col)
  }
  const body = table.createTBody()
  for (const { id, value, count, extra, partial, missed } of entries) {
    const row = body.insertRow()
    row.className = id
    if (value === entries[0].value) row.classList.add("top-score")
    const head = node("th", systems[id][0])
    head.scope = "row"
    head.append(node("small", systems[id][1]))
    row.append(head)
    const track = document.createElement("span")
    track.className = "track"
    track.setAttribute("aria-hidden", "true")
    const bar = document.createElement("span")
    bar.className = "bar"
    bar.style.width = (value / ceiling) * 100 + "%"
    track.append(bar)
    row.insertCell().append(track)
    const cell = row.insertCell()
    cell.className = "result"
    cell.textContent = formatted(key, value)
    if (count !== undefined)
      cell.append(
        node("small", number(count) + (key === "unlabeled_rate" ? " flagged" : " masked")),
      )
    if (compareExtra) {
      const cost = row.insertCell()
      cost.className = "cost"
      cost.textContent = formatted("extra_rate", extra)
      cost.append(node("small", "extra"))
    } else if (breakdown) {
      const misses = row.insertCell()
      misses.className = "cost split-counts"
      misses.textContent = number(missed) + " whole"
      misses.append(node("small", number(partial) + " partial"))
    }
  }
  return table
}

function exportChart(entries, key, scope, type) {
  const csv = $("csv")
  if (csv.href) URL.revokeObjectURL(csv.href)
  const lines = [
    [
      "detector",
      "configuration",
      "sample",
      "category",
      "metric",
      "value",
      "unit",
      key === "unlabeled_rate" ? "unlabeled_docs_flagged" : "fully_masked",
      "extra_fraction",
      "partly_masked",
      "fully_missed",
    ],
  ]
  const unit = key.endsWith("_ms")
    ? "ms"
    : key.endsWith("_s")
      ? "per_second"
      : key === "resident_mib"
        ? "MiB"
        : key === "clean_changed"
          ? "documents"
          : "fraction"
  for (const { id, value, count, extra, partial, missed } of entries) {
    lines.push([
      ...systems[id],
      scope,
      type || "all",
      key,
      value,
      unit,
      count ?? "",
      extra ?? "",
      partial ?? "",
      missed ?? "",
    ])
  }
  const content = lines.map((row) => row.join(",")).join("\r\n") + "\r\n"
  csv.href = URL.createObjectURL(new Blob([content], { type: "text/csv;charset=utf-8" }))
  csv.download = ["veilspan", scope, key, type].filter(Boolean).join("-") + ".csv"
  csv.hidden = false
}

function showGaps(panel) {
  const missed = Object.entries(panel.results.balanced.by_type)
    .map(([key, counts]) => ({ key, gold: counts.gold, misses: counts.gold - counts.covered }))
    .filter((row) => row.misses > 0)
    .sort((a, b) => b.misses - a.misses)
    .slice(0, 5)
  $("gap-sample").textContent =
    datasets[dataset()] +
    " · " +
    number(panel.documents) +
    " documents. Ranked by the number of values left partly or fully visible. Select a field to compare all six configurations."
  $("gap-list").replaceChildren(
    ...missed.map(({ key, gold, misses }) => {
      const item = document.createElement("li")
      const button = node("button", describe(key))
      button.type = "button"
      button.onclick = () => {
        category.value = key
        category.dispatchEvent(new Event("change", { bubbles: true }))
        category.focus()
        category.scrollIntoView({ block: "center" })
      }
      item.append(button, node("span", number(misses) + " of " + number(gold)))
      return item
    }),
  )
  $("gaps").hidden = missed.length === 0
}

function setup(short) {
  const source = () =>
    split.value === "short" ? short : reports[split.value].sets[dataset() + "_" + split.value]
  const params = new URL(location.href).searchParams
  releasedOnly.checked = params.get("released") === "1"
  const requested =
    params.get("sample") ||
    (params.get("dataset") === "both"
      ? "heldout"
      : originalMetrics.has(params.get("sort") || params.get("metric"))
        ? "expanded"
        : null)
  for (const input of [split, $("rank-split")]) {
    for (const id of Object.keys(studyNames)) {
      if (reports[id]) input.add(new Option(studyNames[id], id))
    }
    if (short && input === split) input.add(new Option("Redaction speed", "short"))
    chooseValue(input, requested)
  }
  datasetOptions($("dataset"), split.value, params.get("dataset"))
  chooseValue(metric, params.get("metric") || (split.value === "short" ? "docs_s" : ""))

  function categories(selected) {
    const keys = Object.keys(source().results.balanced.by_type ?? {})
    category.replaceChildren(
      new Option("All categories", ""),
      ...keys.map((k) => new Option(describe(k), k)),
    )
    chooseValue(category, selected)
  }

  function render() {
    const panel = source()
    const isShort = split.value === "short"
    if (!$("charts").hidden) describeStudy(split.value, dataset(), short)
    for (const option of metric.options) {
      option.disabled = option.hidden = isShort
        ? !Number.isFinite(panel.results.stable[option.value])
        : split.value === "retest" && originalMetrics.has(option.value)
    }
    for (const group of metric.querySelectorAll("optgroup")) {
      group.hidden = !group.querySelector("option:not([hidden])")
    }
    const withoutTargets = isShort ? 0 : panel.documents - panel.results.stable.positive_docs
    const measured = split.value === "expanded" && withoutTargets > 0
    $("unlabeled-option").disabled = !measured
    if (metric.selectedOptions[0]?.disabled) metric.value = "f1"
    const key = metric.value
    const global = globals.has(key)
    const unlabeled = key === "unlabeled_rate"
    const type = category.value
    const count = type
      ? panel.results.balanced.by_type[type].gold
      : key === "direct_recall"
        ? panel.results.balanced.direct_gold
        : (panel.gold ?? panel.labels)
    $("dataset").disabled = global || isShort
    category.disabled = global || unlabeled || isShort
    $("dataset").parentElement.hidden = category.parentElement.hidden = isShort
    $("chart-json").href = studyPath(split.value)
    $("hint").textContent = isShort
      ? "All six sources combined. Downloads and startup are excluded."
      : unlabeled
        ? "Only documents without target labels are included."
        : global
          ? "This check applies across datasets."
          : "Selecting a data type switches to full coverage."
    const entries = Object.keys(systems)
      .filter(visibleSystem)
      .map((id) => {
        const result = panel.results[id]
        if (unlabeled)
          return {
            id,
            value: result.unlabeled_changed / withoutTargets,
            count: result.unlabeled_changed,
          }
        if (type) {
          const bucket = result.by_type[type]
          return {
            id,
            value: bucket.covered / bucket.gold,
            count: bucket.covered,
            partial: bucket.partial,
            missed: bucket.gold - bucket.covered - bucket.partial,
          }
        }
        return {
          id,
          value: global ? reports[split.value].systems[id][key] : result[key],
          extra: key === "full_recall" ? result.extra_rate : undefined,
          count:
            key === "full_recall"
              ? result.fully_covered
              : key === "direct_recall"
                ? result.direct_covered
                : undefined,
        }
      })
    entries.sort((a, b) => (higher.has(key) ? b.value - a.value : a.value - b.value))
    const title = metric.selectedOptions[0].text + (type ? " · " + describe(type) : "")
    const direction = type
      ? "A whole miss leaves the full value visible. A partial miss leaves a portion exposed."
      : key === "full_recall"
        ? "Aim for high coverage and low extra masking of unannotated text."
        : higher.has(key)
          ? "Higher is better."
          : "Lower is better."
    const sample = unlabeled
      ? datasets[dataset()] + " · " + number(withoutTargets) + " documents without target labels"
      : global
        ? "Separate check · " +
          (key === "clean_changed" ? "100 control messages" : "Windows x64 · median of three runs")
        : datasets[dataset()] +
          " · " +
          number(panel.documents) +
          " documents · " +
          number(count) +
          " annotated " +
          (count === 1 ? "value" : "values")
    const note = node(
      "p",
      sample +
        ((type && count < 30) || (unlabeled && withoutTargets < 30) ? " · Small sample" : ""),
    )
    note.className = "sample-info"
    report.replaceChildren(
      note,
      node("h3", title),
      node("p", metrics[key] + " " + direction),
      chart(title, key, entries),
    )
    if (
      key === "full_recall" &&
      !type &&
      !releasedOnly.checked &&
      panel.results.balanced.coverage_delta_ci
    ) {
      const row = panel.results.balanced
      const change = (row.full_recall - panel.results.stable.full_recall) * 100
      const interval = row.coverage_delta_ci.map((n) => (n * 100).toFixed(1)).join(" to ")
      const delta = node(
        "p",
        "Veilspan Balanced vs v0.1.0 · " +
          (change > 0 ? "+" : "") +
          change.toFixed(1) +
          " percentage points in full coverage. Paired 95% bootstrap interval of " +
          interval +
          " points.",
      )
      delta.className = "delta"
      report.append(delta)
    }
    const link = new URL(location.href)
    link.search = new URLSearchParams({ dataset: dataset(), sample: split.value, metric: key })
    if (releasedOnly.checked) link.searchParams.set("released", "1")
    if (type) link.searchParams.set("type", type)
    link.hash = "benchmarks"
    $("share").href = link.href
    $("share").hidden = false
    exportChart(entries, key, (global ? "separate" : dataset()) + "_" + split.value, type)
    if (global || unlabeled || releasedOnly.checked || isShort) $("gaps").hidden = true
    else showGaps(panel)
  }

  categories(params.get("type"))
  if (category.value) metric.value = "full_recall"
  // Switching from Ranking also updates the study, but keeps the chosen metric.
  split.oninput = () => {
    if (split.value === "expanded" || split.value === "short") {
      metric.value = "docs_s"
      category.value = ""
    }
  }
  controls.onchange = (e) => {
    if (e.target === split) datasetOptions($("dataset"), split.value, dataset())
    if (e.target.name === "dataset" || e.target === split) categories(category.value)
    if (e.target === category && category.value) metric.value = "full_recall"
    if (e.target === metric && metric.value !== "full_recall") category.value = ""
    render()
  }
  releasedOnly.addEventListener("change", render)
  render()
  controls.hidden = false
  $("hint").hidden = false
  enableScores(short)
  if (reports.expanded) enableSpeeds(reports.expanded)
}

function enableSpeeds(data) {
  const select = $("mode-dataset")
  const query = new URL(location.href).searchParams
  datasetOptions(
    select,
    "expanded",
    query.get("sample") === "expanded" ? query.get("dataset") : "all",
    true,
  )
  select.options[0].text = "Original · All 6 datasets"
  if (reports.retest) {
    select.add(new Option("Retest · All 6 datasets", "retest"), 0)
    if (query.get("sample") !== "expanded") select.value = "retest"
  }
  function renderSpeeds() {
    const retest = select.value === "retest"
    const all = retest || combined(select.value)
    const study = retest ? reports.retest : data
    const chosen = all ? Object.values(data.sets) : [data.sets[select.value + "_expanded"]]
    const count = chosen.reduce((total, panel) => total + panel.documents, 0)
    const chars = chosen.reduce((total, panel) => total + panel.characters, 0)
    for (const id of previews) {
      const { docs_s, median_ms, p95_ms } = all ? study.pooled_timing[id] : chosen[0].results[id]
      const speed = $("mode-" + id).querySelector(".mode-speed")
      const rate = docs_s.toLocaleString("en-US", { maximumFractionDigits: 1 })
      speed.replaceChildren(
        node("strong", rate + " docs/s"),
        node("small", "Median " + formatted("median_ms", median_ms)),
        node("small", "P95 " + formatted("p95_ms", p95_ms)),
      )
    }
    $("mode-method").textContent =
      (all ? "" : workloads[select.value] + " ") +
      number(count) +
      " documents averaging " +
      number(Math.round(chars / count)) +
      " characters. " +
      (retest
        ? "One warm pass in the preview retest. Individual datasets use the original three-run study. "
        : "Original study, median of three warm runs on one Windows PC. ") +
      "P95 is the time within which 95% of documents finished. "
    const link = node("a", retest ? "See the three-run speed ranking" : "See the speed ranking")
    link.href =
      "?dataset=" + (all ? "all" : select.value) + "&sample=expanded&sort=docs_s#benchmarks"
    $("mode-method").append(link)
  }
  select.onchange = renderSpeeds
  renderSpeeds()
  $("workload").hidden = false
}

async function readStudy(sample) {
  const response = await fetch(studyPath(sample))
  if (!response.ok) throw Error("Study unavailable")
  const data = await response.json()
  if (sample === "short") {
    if (
      !data.documents ||
      !data.labels ||
      !Object.keys(systems).every((id) => {
        const row = data.results?.[id]
        return (
          row?.docs_s_by_run?.length === 3 &&
          ["docs_s", "median_ms", "p95_ms", "f1", "precision", "recall"].every((key) =>
            Number.isFinite(row[key]),
          )
        )
      })
    )
      throw Error("Incomplete speed results")
    return data
  }
  if (!data.sets || !data.datasets || !data.systems || !Object.keys(data.sets).length)
    throw Error("No results")
  return data
}

report.textContent = "Loading benchmark results…"
Promise.allSettled([
  readStudy("expanded"),
  readStudy("heldout"),
  readStudy("retest"),
  readStudy("short"),
])
  .then(([recent, earlier, retest, short]) => {
    if (retest.status === "fulfilled") reports.retest = retest.value
    if (recent.status === "fulfilled") reports.expanded = recent.value
    if (earlier.status === "fulfilled") {
      reports.heldout = earlier.value
      reports.original = earlier.value
    }
    if (!Object.keys(reports).length) throw Error("Missing reports")
    if (!reports.retest || !reports.expanded || !reports.heldout || !short.value) {
      const missing = Object.keys(studyNames)
        .filter((id) => !reports[id])
        .map((id) => studyNames[id])
      const warning = $("study-warning")
      if (!short.value) missing.push("Redaction speed")
      warning.textContent = "Couldn’t load " + missing.join(", ") + "."
      if (!short.value) {
        const fallback = node("a", "Read the speed results on GitHub")
        fallback.href = "https://github.com/sanketpatel32/veilspan/tree/main/benchmarks#short-message-speed"
        warning.append(" ", fallback, ".")
      }
      warning.hidden = false
    }
    setup(short.value)
  })
  .catch(() => {
    controls.hidden = true
    $("study-context").hidden = true
    $("views").hidden = $("leaderboard").hidden = true
    $("charts").hidden = false
    $("hint").hidden = $("csv").hidden = $("share").hidden = $("gaps").hidden = true
    const link = node("a", "view the leaderboard on GitHub")
    const speed = new URLSearchParams(location.search).get("sample") === "short"
    link.href = "https://github.com/sanketpatel32/veilspan/tree/main/benchmarks#" +
      (speed ? "short-message-speed" : "preview-retest")
    report.replaceChildren("Couldn’t load the benchmark data. Reload the page or ", link, ".")
  })
