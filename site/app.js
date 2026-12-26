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
  stable: ["Veilspan 0.1", "Stable release"],
  balanced: ["Balanced", "Veilspan 0.2 preview"],
  high_recall: ["High recall", "0.2 + Presidio"],
  structured: ["Structured", "0.2 rules only"],
  presidio: ["Presidio", "spaCy small"],
  scrubadub: ["scrubadub", "Default settings"],
}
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
const datasets = { gretel: "Gretel", nemotron: "Nemotron" }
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
}
function describe(key) {
  return labels[key] || key[0].toUpperCase() + key.slice(1).replaceAll("_", " ")
}

// Fixed synthetic examples. No visitor text or model is sent to the page.
const examples = {
  message: [
    "Hi ",
    ["[GIVEN_NAME_1]", "Anna"],
    ", please send the invoice to ",
    ["[EMAIL_1]", "anna@example.org"],
    " by Friday.",
  ],
  healthcare: [
    "Patient ID: ",
    ["[PATIENT_ID_1]", "QZ-12901"],
    ". Visit on ",
    ["[DATE_1]", "2024-02-29"],
    ".",
  ],
  finance: [
    "Payment ref: ",
    ["[TRANSACTION_ID_1]", "PAY-72831"],
    ". CVV: ",
    ["[PAYMENT_CODE_1]", "123"],
    ".",
  ],
}
let masked = true
function showExample() {
  const parts = examples[$("scenario").value]
  $("example").replaceChildren(
    ...parts.map((part) => (typeof part === "string" ? part : node("mark", part[masked ? 0 : 1]))),
  )
  $("state").textContent = masked ? "2 values masked" : "2 values restored"
  $("restore").textContent = masked ? "Restore originals" : "Mask details"
}
$("restore").onclick = () => {
  masked = !masked
  showExample()
}
$("scenario").onchange = () => {
  masked = true
  showExample()
}
$("copy").onclick = async () => {
  const command = document.querySelector(".command code")
  try {
    await navigator.clipboard.writeText(command.textContent)
    $("copy").textContent = "Copied"
  } catch {
    window.getSelection().selectAllChildren(command)
    $("copy").textContent = "Selected"
  }
}

const controls = $("controls")
const category = $("category")
const split = $("split")
const metric = $("metric")
const report = $("report")
const dataset = () => controls.elements.namedItem("dataset").value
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
    if (count !== undefined) cell.append(node("small", number(count) + " masked"))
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
      "fully_masked",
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

function setup(data) {
  const source = () => data.sets[dataset() + "_" + split.value]
  const params = new URL(location.href).searchParams
  const select = (input, value) => {
    if ([...input.options].some((o) => o.value === value)) input.value = value
  }
  if (Object.hasOwn(datasets, params.get("dataset"))) $(params.get("dataset")).checked = true
  select(split, params.get("sample"))
  select(metric, params.get("metric"))

  function categories(selected) {
    const keys = Object.keys(source().results.balanced.by_type)
    category.replaceChildren(
      new Option("All categories", ""),
      ...keys.map((k) => new Option(describe(k), k)),
    )
    select(category, selected)
  }

  function render() {
    const key = metric.value
    const global = globals.has(key)
    const panel = source()
    const type = category.value
    const count = type
      ? panel.results.balanced.by_type[type].gold
      : key === "direct_recall"
        ? panel.results.balanced.direct_gold
        : panel.gold
    $("gretel").disabled = $("nemotron").disabled = split.disabled = category.disabled = global
    $("hint").textContent = global
      ? "This check applies across datasets."
      : "Selecting a data type switches to full coverage."
    const entries = Object.keys(systems).map((id) => {
      const result = panel.results[id]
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
        value: global ? data.systems[id][key] : result[key],
        extra: key === "full_recall" ? result.extra_rate : undefined,
        count:
          key === "full_recall"
            ? result.fully_covered
            : key === "direct_recall"
              ? result.direct_covered
              : undefined,
      }
    })
    const title = metric.selectedOptions[0].text + (type ? " · " + describe(type) : "")
    const direction = type
      ? "A whole miss leaves the full value visible. A partial miss leaves a portion exposed."
      : key === "full_recall"
        ? "Aim for high coverage and low extra masking of unannotated text."
        : higher.has(key)
          ? "Higher is better."
          : "Lower is better."
    const sample = global
      ? "Separate check · " +
        (key === "clean_changed" ? "100 control messages" : "Windows x64 · median of three runs")
      : datasets[dataset()] +
        " · " +
        number(panel.documents) +
        " documents · " +
        number(count) +
        " annotated " +
        (count === 1 ? "value" : "values")
    const note = node("p", sample + (type && count < 30 ? " · Small sample" : ""))
    note.className = "sample-info"
    report.replaceChildren(
      note,
      node("h3", title),
      node("p", metrics[key] + " " + direction),
      chart(title, key, entries),
    )
    if (key === "full_recall" && !type) {
      const row = panel.results.balanced
      const change = (row.full_recall - panel.results.stable.full_recall) * 100
      const interval = row.coverage_delta_ci.map((n) => (n * 100).toFixed(1)).join(" to ")
      const delta = node(
        "p",
        "Balanced vs 0.1 · " +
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
    if (type) link.searchParams.set("type", type)
    link.hash = "benchmarks"
    $("share").href = link.href
    $("share").hidden = false
    exportChart(entries, key, global ? "separate" : dataset() + "_" + split.value, type)
    if (global) $("gaps").hidden = true
    else showGaps(panel)
  }

  categories(params.get("type"))
  if (category.value) metric.value = "full_recall"
  controls.onchange = (e) => {
    if (e.target.name === "dataset" || e.target === split) categories(category.value)
    if (e.target === category && category.value) metric.value = "full_recall"
    if (e.target === metric && metric.value !== "full_recall") category.value = ""
    render()
  }
  render()
  controls.hidden = false
}
report.textContent = "Loading benchmark results…"
fetch("benchmarks/results-v0.2.0.json")
  .then((r) => {
    if (!r.ok) throw Error()
    return r.json()
  })
  .then(setup)
  .catch(() => {
    controls.hidden = true
    $("hint").hidden = true
    report.textContent =
      "Couldn’t load the benchmark data. Open the full report below or reload this page."
  })
