const $ = id => document.getElementById(id)
const metrics = {
  f1: "Balances precision and recall. A match must begin and end at the exact annotated boundaries.",
  precision: "Of all spans the tool flagged, the share that exactly matched an annotation.",
  recall: "Of all annotated spans, the share the tool found with both boundaries exactly right.",
  full_recall: "The share of annotated values fully masked, including spaces. Multiple detections can cover one value.",
  extra_rate: "The share of characters outside annotated spans that the tool also masked.",
  median_ms: "Half the documents took this long or less to process after warm-up.",
  p95_ms: "95% of documents took this long or less to process after warm-up."
}
const names = {gretel:"Gretel", nemotron:"Nemotron"}
const labels = {ipv4:"IPv4", ipv6:"IPv6", ssn:"Social Security number", api_key:"API key", url:"URL", iban:"IBAN", ip_address:"IP address"}
function describe(key) {
  return labels[key] || (key[0].toUpperCase() + key.slice(1)).replaceAll("_", " ")
}

let masked = true
$("restore").onclick = () => {
  masked = !masked
  const marks = $("example").querySelectorAll("mark")
  marks[0].textContent = masked ? "[GIVEN_NAME_1]" : "Anna"
  marks[1].textContent = masked ? "[EMAIL_1]" : "anna@example.org"
  $("state").textContent = masked ? "2 values masked" : "2 values restored"
  $("restore").textContent = masked ? "Restore originals" : "Mask details"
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

const category = $("category")
const metric = $("metric")
const report = $("report")
const dataset = () => document.querySelector('input[name="dataset"]:checked').value
const node = (tag, text) => {
  const element = document.createElement(tag)
  element.textContent = text
  return element
}
function setup({results, documents_per_dataset: size}) {
  function categories() {
    const selected = category.value
    const keys = Object.keys(results[dataset()].Veilspan.by_type)
    category.replaceChildren(new Option("All categories", ""), ...keys.map(k => new Option(describe(k),k)))
    if (keys.includes(selected)) category.value = selected
  }

  function render() {
    const key = metric.value
    const type = category.value
    const data = Object.entries(results[dataset()])
    const ms = key.endsWith("_ms")
    const lower = ms || key === "extra_rate"
    const values = data.map(([,row]) => {
      if (!type) return row[key]
      const counts = row.by_type[type]
      return counts.covered / counts.gold
    })
    const max = ms ? Math.ceil(Math.max(...values)) : 1
    const count = type ? data[0][1].by_type[type].gold : data[0][1].gold
    const title = metric.selectedOptions[0].text + (type ? " · " + describe(type) : "")
    const table = document.createElement("table")
    table.setAttribute("aria-label", names[dataset()] + " " + title)
    data.forEach(([name], i) => {
      const row = table.insertRow()
      const head = node("th", name)
      head.scope = "row"
      row.append(head)
      const track = document.createElement("span")
      track.className = "track"
      track.setAttribute("aria-hidden","true")
      const bar = document.createElement("span")
      bar.className = "bar"
      bar.style.width = (values[i] / max * 100) + "%"
      track.append(bar)
      row.insertCell().append(track)
      row.insertCell().textContent = ms ? values[i].toFixed(2) + " ms" : (100*values[i]).toFixed(key === "extra_rate" ? 2 : 1) + "%"
    })
    const direction = lower ? "Lower is better." : "Higher is better."
    const sample = names[dataset()] + " · " + size + " documents · " + count.toLocaleString("en-US") + " annotated " + (count === 1 ? "value" : "values")
    const foot = node("p", sample + (type && count < 30 ? " · Small sample" : ""))
    report.replaceChildren(node("h3",title),node("p",metrics[key]+" "+direction),table,foot)
  }
  categories()
  $("controls").addEventListener("change", e => {
    if (e.target.name === "dataset") categories()
    if (e.target === category && category.value) metric.value = "full_recall"
    if (e.target === metric && metric.value !== "full_recall") category.value = ""
    render()
  })
  $("controls").hidden = false
  render()
}
fetch("benchmarks/results.json").then(r => {
  if (!r.ok) throw Error()
  return r.json()
}).then(setup).catch(() => {
  $("controls").hidden = true
  report.textContent = "Couldn’t load the benchmark data. Open the full report below or reload this page."
})
