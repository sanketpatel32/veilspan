const $ = (id) => document.getElementById(id)
const archiveVersion = new URL(location.href).searchParams.get("version") === "0.2.0"
const release = archiveVersion ? "0.2.0" : "0.3.0"
const otherRelease = archiveVersion ? "0.3.0" : "0.2.0"
const wheelDigest = archiveVersion
  ? "135027eba7121e106e42543eb74387bc9ae148caf14dda34646874434d57f1e0"
  : "ebe31139a61966973944ba8f9748740598dcf6dca1102a2e65759168a23ba326"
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
  docs_s: "Documents processed per second, one at a time. Median throughput across warm runs.",
  chars_s: "Input characters processed per second. This accounts for different document lengths.",
  first_ms:
    "From importing each detector to processing the first example in a fresh process, with models cached.",
  resident_mib:
    "Memory resident after warm-up, including child processes. Shared pages can count twice. This is a snapshot.",
  clean_changed:
    "How many of 100 synthetic messages without personal information triggered masking. This separate test uses 20 templates.",
}
const systems = {
  stable: ["Veilspan", "v0.1.0"],
  balanced: ["Veilspan Balanced", "v" + release],
  high_recall: ["Veilspan High Recall", "v" + release],
  structured: ["Veilspan Structured", "v" + release],
  presidio: ["Microsoft Presidio", "2.2.366 · spaCy small"],
  scrubadub: ["scrubadub", "2.0.1 · Default"],
}
const names = {
  stable: "Veilspan 0.1.0",
  balanced: "Balanced",
  high_recall: "High Recall",
  structured: "Structured",
  presidio: "Presidio",
  scrubadub: "scrubadub",
}
const modes = new Set(["balanced", "high_recall", "structured"])
const releasedOnly = $("released-only")
const visibleSystem = (id) => split.value !== "retest" || !releasedOnly.checked || !modes.has(id)
const systemLabel = (id) =>
  split.value === "retest" && modes.has(id) ? [systems[id][0], "v0.2.0 preview"] : systems[id]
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
  expanded: "Full study",
  short: "Short messages",
  heldout: "Holdout",
  original: "Original sample",
  retest: "Preview retest",
}
const reports = {}
function studyPath(sample) {
  if (sample === "retest") return "results-retest-v0.2.0.json"
  if (sample === "short") return archiveVersion ? "short-text.json" : "short-text-v0.3.0.json"
  return (sample === "expanded" ? "results-expanded-v" : "results-v") + release + ".json"
}
function chooseValue(input, value) {
  if ([...input.options].some((o) => o.value === value)) input.value = value
}

function datasetOptions(field, sample, selected) {
  const keys = Object.keys(reports[sample].datasets ?? {})
  field.replaceChildren(
    new Option(keys.length === 2 ? "Both datasets" : datasets.all, "all"),
    ...keys.map((id) => new Option(datasets[id], id)),
  )
  chooseValue(field, selected)
}
function shareLink(settings, anchor) {
  const url = new URL(location.href)
  url.search = new URLSearchParams({ sample: split.value, dataset: dataset(), ...settings })
  if (split.value !== "retest") url.searchParams.set("version", release)
  if (split.value === "retest" && releasedOnly.checked) url.searchParams.set("released", "1")
  url.hash = anchor
  return url.href
}

function csvLink(link, lines, filename) {
  if (link.href) URL.revokeObjectURL(link.href)
  const content = lines.map((row) => row.join(",")).join("\r\n") + "\r\n"
  link.href = URL.createObjectURL(new Blob([content], { type: "text/csv;charset=utf-8" }))
  const version = split.value === "retest" ? "preview" : release
  link.download = ["veilspan", version, ...filename].filter(Boolean).join("-") + ".csv"
  link.hidden = false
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
const rate = (value) => value.toLocaleString("en-US", { maximumFractionDigits: 1 })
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
  table.createCaption().textContent = title
  table.caption.className = "sr-only"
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
    head.append(node("small", systemLabel(id)[1]))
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
      ...systemLabel(id),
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
  csvLink(csv, lines, [scope, key, type])
}

function showGaps(panel) {
  const missed = Object.entries(panel.results.balanced.by_type)
    .map(([key, counts]) => ({ key, gold: counts.gold, misses: counts.gold - counts.covered }))
    .filter((row) => row.misses > 0)
    .sort((a, b) => b.misses - a.misses)
    .slice(0, 5)
  $("gap-sample").textContent =
    sampleLabel() +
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

function sampleLabel() {
  if (split.value === "short") return studyNames.short
  return $("dataset").selectedOptions[0].text
}

function showWinners(data) {
  $("dataset-summary").hidden = !data.datasets
  if (!data.datasets) return
  const winners = $("dataset-winners")
  winners.replaceChildren()
  $("winners-info").textContent = "Select a dataset to compare all results on those documents."
  const third = split.value === "retest" ? "exposed_rate" : "docs_s"
  const labels = ["Best F1", "Best recall", third === "docs_s" ? "Fastest" : "Least exposed"]
  $("winner-third").textContent = labels[2]
  for (const ds of Object.keys(data.datasets)) {
    const panel = data.sets[ds + "_" + split.value]
    const row = winners.insertRow()
    const heading = node("th", "")
    heading.scope = "row"
    const button = node("button", datasets[ds])
    button.type = "button"
    button.onclick = () => {
      $("dataset").value = ds
      $("dataset").dispatchEvent(new Event("change"))
      $("dataset").focus()
      $("benchmarks").scrollIntoView()
    }
    heading.append(button, node("small", number(panel.documents) + " documents"))
    row.append(heading)
    const ids = Object.keys(systems).filter(visibleSystem)
    for (const [i, k] of ["f1", "recall", third].entries()) {
      const best = higher.has(k) ? Math.max : Math.min
      const top = best(...ids.map((id) => panel.results[id][k]))
      const leaders = ids.filter((id) => panel.results[id][k] === top).map((id) => names[id])
      const label = node("span", labels[i])
      label.setAttribute("aria-hidden", "true")
      const score = k === "docs_s" ? rate(top) + " docs/s" : (100 * top).toFixed(2) + "%"
      row.insertCell().append(label, node("strong", leaders.join(" & ")), node("small", score))
    }
  }
}

function setup(requested) {
  const params = new URL(location.href).searchParams
  for (const [id, label] of Object.entries(studyNames)) {
    const option = new Option(label, id)
    option.disabled = !reports[id]
    split.add(option)
  }
  split.value = reports[requested] ? requested : Object.keys(studyNames).find((id) => reports[id])
  releasedOnly.checked = params.get("released") === "1"
  const updateRanking = createRanking()
  let panel

  function showDetail() {
    const data = reports[split.value]
    for (const option of metric.options) {
      const k = option.value
      const score = globals.has(k) ? data.systems?.stable[k] : panel.results.stable[k]
      option.disabled = option.hidden = k !== "unlabeled_rate" && !Number.isFinite(score)
    }
    for (const group of metric.querySelectorAll("optgroup")) {
      group.hidden = !group.querySelector("option:not([hidden])")
    }
    const withoutTargets = panel.documents - panel.results.stable.positive_docs
    const measured = panel.results.stable.unlabeled_changed !== undefined && withoutTargets > 0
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
    category.disabled = global || unlabeled
    $("chart-json").href = studyPath(split.value)
    $("hint").textContent = unlabeled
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
      ? sampleLabel() + " · " + number(withoutTargets) + " documents without target labels"
      : global
        ? "Separate check · " +
          (key === "clean_changed"
            ? "100 control messages"
            : "Windows x64 · median of " + data.passes + " runs")
        : sampleLabel() +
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
      visibleSystem("balanced") &&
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
    $("share").href = shareLink({ metric: key, ...(type && { type }) }, "charts")
    $("share").hidden = false
    exportChart(entries, key, (global ? "separate" : dataset()) + "_" + split.value, type)
    if (global || unlabeled || !visibleSystem("balanced")) $("gaps").hidden = true
    else showGaps(panel)
  }

  function refresh(changedStudy = false, initialType = category.value) {
    const data = reports[split.value]
    const archived = split.value === "retest"
    const short = split.value === "short"
    panel = selectedPanel(data, split.value, dataset())
    $("dataset").parentElement.hidden = short
    releasedOnly.parentElement.hidden = !archived
    $("study-version").textContent = archived ? "Preview archive" : "Veilspan " + release
    $("study-context").textContent =
      number(panel.documents) +
      (short ? " messages" : " documents") +
      " · " +
      number(panel.gold ?? panel.labels) +
      " labeled values · " +
      (archived ? "Historical data" : data.passes + " runs")
    if (!archived) {
      const link = node("a", "View " + otherRelease)
      link.id = "other-release"
      $("study-context").append(" · ", link)
    }
    $("timing-method").hidden = archived
    category.replaceChildren(
      new Option("All categories", ""),
      ...Object.keys(panel.results.balanced.by_type)
        .sort()
        .map((k) => new Option(describe(k), k)),
    )
    chooseValue(category, initialType)
    if (category.value) metric.value = "full_recall"
    updateRanking(panel, changedStudy)
    showModeSpeeds(archived ? null : panel)
    showWinners(data)
    showDetail()
  }

  datasetOptions($("dataset"), split.value, params.get("dataset"))
  chooseValue(metric, params.get("metric"))
  split.onchange = () => {
    datasetOptions($("dataset"), split.value, dataset())
    refresh(true)
  }
  $("dataset").onchange = () => refresh()
  releasedOnly.onchange = () => refresh()
  controls.onchange = (e) => {
    if (e.target === category && category.value) metric.value = "full_recall"
    if (e.target === metric && metric.value !== "full_recall") category.value = ""
    showDetail()
  }
  refresh(false, params.get("type"))
  $("comparison").hidden = false
  if (params.has("metric") || params.has("type")) $("charts").open = true
  // Resolve deep links only after the asynchronous comparison has its final height.
  const anchor = $(location.hash.slice(1))
  if ($("charts").open && (!anchor || anchor.id === "benchmarks")) $("charts").scrollIntoView()
  else if (anchor) anchor.scrollIntoView()
}

function showModeSpeeds(panel) {
  if (!panel) {
    for (const cell of document.querySelectorAll(".mode-speed")) cell.textContent = "—"
    $("mode-method").textContent = "Select a release study to see current speeds."
    return
  }
  for (const id of modes) {
    const { docs_s, median_ms, p95_ms } = panel.results[id]
    $("mode-" + id)
      .querySelector(".mode-speed")
      .replaceChildren(
        node("strong", rate(docs_s) + " docs/s"),
        node("small", "Median " + formatted("median_ms", median_ms)),
        node("small", "P95 " + formatted("p95_ms", p95_ms)),
      )
  }
  $("mode-method").textContent =
    sampleLabel() +
    " · " +
    number(panel.documents) +
    " documents averaging " +
    number(Math.round(panel.characters / panel.documents)) +
    " characters. " +
    reports[split.value].passes +
    " warm runs on one Windows PC. P95 is the time within which 95% of calls finished."
}

async function readStudy(sample) {
  const response = await fetch(studyPath(sample))
  if (!response.ok) throw Error("Study unavailable")
  const data = await response.json()
  const archive = sample === "retest"
  if (!archive) {
    if (
      data.release_wheel_sha256 !== wheelDigest ||
      data.passes !== (sample === "expanded" ? 6 : 3)
    )
      throw Error("Outdated results")
    const systems = sample === "short" ? data.results : data.systems
    for (const id of modes) {
      if (systems[id].versions.veilspan !== release) throw Error("Unexpected release")
    }
  }
  const samples = sample === "heldout" ? ["heldout", "original"] : [sample]
  for (const study of samples) {
    const keys = study === "short" ? [] : Object.keys(data.datasets)
    if (study !== "short" && !keys.length) throw Error("No datasets")
    for (const key of ["all", ...keys]) {
      const panel = selectedPanel(data, study, key)
      if (!panel.documents || !(panel.gold ?? panel.labels)) throw Error("Empty results")
      for (const id of Object.keys(systems)) {
        const r = panel.results[id]
        if (
          !r.by_type ||
          ![
            r.f1,
            r.recall,
            r.precision,
            r.exposed_rate,
            r.extra_rate,
            r.full_recall,
            r.fully_covered,
            r.partial,
            r.missed,
          ].every(Number.isFinite)
        )
          throw Error("Incomplete results")
        if (
          !archive &&
          (r.docs_s_by_run?.length !== data.passes ||
            ![...r.docs_s_by_run, r.docs_s, r.median_ms, r.p95_ms].every(
              (n) => Number.isFinite(n) && n > 0,
            ))
        )
          throw Error("Incomplete timings")
      }
    }
  }
  return data
}

const warning = $("study-warning")
function fallbackLink() {
  const requested = new URL(location.href).searchParams.get("sample")
  const section = requested === "short" ? "short-message-speed" : "leaderboard"
  const link = node("a", "Read the results on GitHub")
  link.href = "https://github.com/sanketpatel32/veilspan/tree/main/benchmarks#" + section
  return link
}
async function loadReports() {
  if (archiveVersion) {
    $("full-csv").href = "results-expanded-v0.2.0.csv"
    // This tag predates the post-release benchmark refresh and preserves the 0.2.0 study.
    const report = "https://github.com/sanketpatel32/veilspan/tree/v0.3.0/benchmarks"
    $("method").href = report + "#leaderboard"
    $("reproduce").href = report + "#reproduce"
  }
  const params = new URL(location.href).searchParams
  const sample = params.get("sample") || (params.get("dataset") === "both" ? "heldout" : "expanded")
  const requested = Object.hasOwn(studyNames, sample) ? sample : "expanded"
  const primary = requested === "original" ? "heldout" : requested
  const files = ["expanded", "short", "heldout", "retest"]
  const loads = files.map(async (id) => {
    reports[id] = await readStudy(id)
    if (id === "heldout") reports.original = reports.heldout
  })
  // Show the requested comparison without waiting for unrelated files.
  const all = Promise.allSettled(loads)
  const ready = await loads[files.indexOf(primary)].then(
    () => true,
    () => false,
  )
  if (ready) {
    warning.replaceChildren()
    setup(requested)
  }
  await all
  if (!Object.keys(reports).length) throw Error("Missing reports")
  if (!ready) {
    warning.replaceChildren()
    setup(requested)
  }
  for (const option of [...split.options]) {
    if (reports[option.value]) option.disabled = false
    else option.remove()
  }
  const missing = files.filter((id) => !reports[id]).map((id) => studyNames[id])
  if (missing.length) {
    const studies = new Intl.ListFormat("en", { type: "disjunction" }).format(missing)
    warning.append("Couldn’t load " + studies + ". ", fallbackLink(), ".")
  }
}
warning.textContent = "Loading benchmark results…"
loadReports().catch(() => {
  $("comparison").hidden = true
  warning.replaceChildren("Couldn’t load the comparison. ", fallbackLink(), ".")
})
