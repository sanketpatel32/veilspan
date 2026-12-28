const test = require("node:test")
const assert = require("node:assert/strict")
const { readFileSync } = require("node:fs")
const path = require("node:path")
const { poolResults, rankedRows, selectedPanel, speedScale } = require("../site/leaderboard.js")
const previous = require("./results-v0.3.0.json")
const expanded = require("./results-expanded-v0.3.0.json")
const archived = require("./results-expanded-v0.2.0.json")
const retest = require("./results-retest-v0.2.0.json")
const ageReview = require("./age-review-v0.3.0.json")
const short = require("./short-text-v0.3.0.json")
const clients = require("./parallel-v0.3.0.json")

test("both release views use their own wheel and the same records", () => {
  const app = readFileSync(path.join(__dirname, "../site/app.js"), "utf8")
  const oldShort = require("./short-text.json")
  const oldPair = require("./results-v0.2.0.json")
  assert.deepEqual(short.sources, oldShort.sources)
  assert.deepEqual(previous.datasets, oldPair.datasets)
  assert.deepEqual(expanded.datasets, archived.datasets)
  assert.notEqual(short.release_wheel_sha256, oldShort.release_wheel_sha256)
  for (const [version, messages, full, pair] of [
    ["0.3.0", short, expanded, previous],
    ["0.2.0", oldShort, archived, oldPair],
  ]) {
    assert.ok(app.includes(messages.release_wheel_sha256))
    for (const report of [messages, full, pair]) {
      assert.equal(report.release_wheel_sha256, messages.release_wheel_sha256)
      const systems = report.systems ?? report.results
      for (const id of ["balanced", "high_recall", "structured"]) {
        assert.equal(systems[id].versions.veilspan, version)
      }
    }
  }
})

function median(values) {
  const sorted = values.toSorted((a, b) => a - b)
  return (sorted[Math.floor((sorted.length - 1) / 2)] + sorted[Math.floor(sorted.length / 2)]) / 2
}

test("released short messages include complete masks, exact scores and run ranges", () => {
  const { results } = short
  const rows = Object.entries(results).map(([id, scores]) => ({ id, scores }))
  assert.equal(rankedRows(rows, "docs_s", true, false)[0].id, "structured")
  for (const { id, scores } of rows) {
    const rates = scores.docs_s_by_run.toSorted((a, b) => a - b)
    assert.equal(scores.docs_s, rates[1])
    assert.equal(scores.recall, scores.exact / short.labels)
    assert.equal(scores.fully_covered + scores.partial + scores.missed, short.labels)
    assert.ok(!("resident_mib" in scores))
    if (scores.versions.veilspan) {
      assert.equal(scores.versions.veilspan, id === "stable" ? "0.1.0" : "0.3.0")
    }
  }
})

test("reversing the table keeps winners, including ties, on each shared row", () => {
  const rows = [1, 2, 1, 4].map((n, id) => ({ id, scores: { median_ms: n } }))
  const order = rankedRows(rows, "median_ms", false, false)
  assert.deepEqual(
    order.map((r) => r.rank),
    [1, 1, 3, 4],
  )
  assert.deepEqual(rankedRows(rows, "median_ms", false, true), order.toReversed())
})

test("speed axis includes even the slowest pass, with equal steps for factors of ten", () => {
  const scale = speedScale([{ scores: { docs_s_by_run: [15, 120, 7500] } }])
  assert.deepEqual(scale.ticks, [10, 100, 1000, 10000])
  assert.equal(scale.position(10), 0)
  assert.equal(scale.position(10000), 100)
  assert.ok(Math.abs(scale.position(1000) - 2 * scale.position(100)) < 1e-10)
  const same = speedScale([{ scores: { docs_s_by_run: [100, 100, 100] } }])
  assert.ok(Number.isFinite(same.position(100)))
})

test("homepage and README figures agree with the short-message measurements", () => {
  const read = (file) => readFileSync(path.join(__dirname, "..", file), "utf8")
  const home = read("index.html")
  const table = home.split('id="speed-title"')[1].split("</section>")[0]
  const rows = [...table.matchAll(/<tr data-tool="(\w+)">([\s\S]+?)<\/tr>/g)]
  const readme = read("README.md").split("## How fast is redaction?")[1].split("\n##")[0]
  const { structured, balanced } = short.results
  assert.ok(table.includes(balanced.exact - structured.exact + " more exact matches"))
  for (const measure of [Math.min, Math.max]) {
    assert.ok(
      table.includes(
        measure(...structured.docs_s_by_run).toLocaleString("en-US", { maximumFractionDigits: 0 }),
      ),
    )
  }
  assert.deepEqual(
    rows.map(([, id]) => id),
    Object.keys(short.results).sort((a, b) => short.results[b].docs_s - short.results[a].docs_s),
  )
  for (const [id, result] of Object.entries(short.results)) {
    const rate = result.docs_s.toLocaleString("en-US", { maximumFractionDigits: 1 })
    const median = result.median_ms.toFixed(3) + " ms"
    const p95 = result.p95_ms.toFixed(3) + " ms"
    const recall = (100 * result.recall).toFixed(2) + "%"
    const f1 = (100 * result.f1).toFixed(2) + "%"
    const values = [rate, median, p95, recall, f1].join(" | ")
    assert.ok(readme.replaceAll("**", "").includes(values), id)
    const row = rows.find(([, key]) => key === id)
    assert.ok(row, id)
    for (const entry of [rate, median, recall]) assert.ok(row[2].includes(entry), id + " " + entry)
    assert.ok(row[2].includes('value="' + recall.slice(0, -1) + '"'))
  }
  for (const file of ["index.html", "guide/index.html", "index.md", "llms.txt", "README.md"]) {
    assert.ok(read(file).includes("benchmarks/?sample=short"), file)
  }
})

test("the batch guide and README report measured times and model calls", () => {
  const read = (file) => readFileSync(path.join(__dirname, "..", file), "utf8")
  const guide = read("guide/index.html")
  const readme = read("README.md")
  const { csv_elapsed: csv, fields, separate_wait_probe: wait } = clients
  const calls = fields.model_calls.balanced - fields.model_calls.whole_field
  const seconds = (times) => (median(times) / 1000).toFixed(2) + " seconds"
  for (const doc of [guide, readme]) {
    assert.ok(doc.includes(seconds(csv.per_row_ms)))
    assert.ok(doc.includes(seconds(csv.per_file_ms)))
    assert.ok(doc.includes(calls + " model calls"))
    assert.ok(doc.includes("blob/main/examples/batch_csv.py"))
  }
  const elapsed = fields.elapsed_ms
  assert.ok(
    readme.includes((median(elapsed.balanced) / median(elapsed.whole_field)).toFixed(2) + "×"),
  )
  assert.ok(guide.includes(((100 * wait.blocked_ms) / wait.elapsed_ms).toFixed(1) + "%"))
  assert.ok(guide.includes("python examples/batch_csv.py --balanced examples/tickets.csv"))
})

test("aggregate charts share the same denominator, timings and version as each report", () => {
  for (const [study, data] of [
    ["original", previous],
    ["heldout", previous],
    ["expanded", expanded],
  ]) {
    assert.equal(data.release_wheel_sha256, short.release_wheel_sha256)
    const all = selectedPanel(data, study, "all")
    const panels = Object.keys(data.datasets).map((id) => {
      const single = selectedPanel(data, study, id)
      assert.equal(single, data.sets[id + "_" + study])
      return single
    })
    for (const id of Object.keys(data.systems)) {
      const row = all.results[id]
      const sum = (key) => panels.reduce((n, p) => n + p.results[id][key], 0)
      assert.equal(row.f1, (2 * sum("exact")) / (sum("gold") + sum("predicted")))
      assert.equal(row.full_recall, sum("fully_covered") / sum("gold"))
      assert.equal(row.leak_rate, sum("leak_docs") / sum("positive_docs"))
      assert.equal(row.exposed_rate, sum("exposed_chars") / sum("sensitive_chars"))
      assert.equal(row.extra_rate, sum("extra_chars") / sum("other_chars"))
      assert.equal(
        Object.values(row.by_type).reduce((n, c) => n + c.gold, 0),
        all.gold,
      )
      assert.equal(
        Object.values(row.by_type).reduce((n, c) => n + c.covered, 0),
        row.fully_covered,
      )
      assert.equal(row.partial + row.missed + row.fully_covered, all.gold)
      const times = study === "expanded" ? data.pooled_timing : data.pooled_timing[study]
      assert.equal(row.p95_ms, times[id].p95_ms)
      const rates = times[id].docs_s_by_run
      assert.equal(rates.length, data.passes)
      assert.equal(row.docs_s, median(rates))
    }
  }
  assert.equal(selectedPanel(short, "short", "all"), short)
})

function checkPublishedTable(data, sample, title) {
  const panel = selectedPanel(data, sample, "all")
  const rows = Object.keys(data.systems).map((id) => ({ id, scores: panel.results[id] }))
  const fields = [
    "f1",
    "precision",
    "recall",
    "full_recall",
    "exposed_rate",
    "extra_rate",
    "docs_s",
  ]
  rows.sort((a, b) => b.scores.f1 - a.scores.f1)
  const report = readFileSync(path.join(__dirname, "README.md"), "utf8")
  const published = report
    .split(title)[1]
    .split("\n##")[0]
    .split("\n")
    .filter((line) => /^\| \d+ \|/.test(line))
  assert.equal(published.length, rows.length)
  rows.forEach(({ id, scores }, index) => {
    const values = fields.map((metric) => {
      const value = scores[metric]
      const best = ["f1", "precision", "recall", "full_recall", "docs_s"].includes(metric)
        ? Math.max
        : Math.min
      const text =
        metric === "docs_s"
          ? value.toLocaleString("en-US", { minimumFractionDigits: 1, maximumFractionDigits: 1 })
          : (100 * value).toFixed(2) + "%"
      return value === best(...rows.map((row) => row.scores[metric])) ? "**" + text + "**" : text
    })
    const cells = published[index].split("|").map((cell) => cell.trim())
    assert.equal(cells[1], String(index + 1))
    const name = id === "stable" ? "veilspan 0.1.0" : id.replace("_", " ")
    assert.ok(cells[2].toLowerCase().includes(name))
    assert.deepEqual(cells.slice(3, -1), values)
  })
}

test("the earlier leaderboard remains reproducible", () => {
  checkPublishedTable(previous, "heldout", "## Earlier leaderboard")
})

test("the expanded leaderboard agrees on ranks, measurements and winners", () => {
  checkPublishedTable(expanded, "expanded", "## Leaderboard")
})

test("retest scores are pooled by character and span counts on the same documents", () => {
  assert.equal(selectedPanel(retest, "retest", "all").results.balanced.docs_s, undefined)
  assert.deepEqual(retest.datasets, expanded.datasets)
  const csv = readFileSync(path.join(__dirname, "results-retest-v0.2.0.csv"), "utf8")
    .trim()
    .split(/\r?\n/)
    .slice(1)
  assert.equal(csv.length, 42)
  for (const line of csv) {
    const [
      ds,
      id,
      source,
      docs,
      gold,
      ,
      ,
      precision,
      recall,
      f1,
      ,
      ,
      leak,
      ,
      ,
      exposed,
      ,
      ,
      extra,
    ] = line.split(",")
    const panels = ds === "all" ? Object.values(retest.sets) : [retest.sets[ds + "_retest"]]
    const scores = poolResults(panels.map((p) => p.results[id]))
    assert.equal(source, retest.systems[id].source)
    assert.equal(
      +docs,
      panels.reduce((n, p) => n + p.documents, 0),
    )
    assert.equal(
      +gold,
      panels.reduce((n, p) => n + p.gold, 0),
    )
    const expected = {
      f1: +f1,
      precision: +precision,
      recall: +recall,
      leak_rate: +leak,
      exposed_rate: +exposed,
      extra_rate: +extra,
    }
    for (const [key, value] of Object.entries(expected)) assert.equal(scores[key], value)
    if (ds === "all") continue
    const old = archived.sets[ds + "_expanded"].results[id]
    const current = panels[0].results[id]
    for (const field of ["gold", "positive_docs", "sensitive_chars", "other_chars"]) {
      assert.equal(current[field], old[field])
    }
    assert.equal(current.docs_s_by_run, undefined)
    assert.equal(current.fully_covered + current.missed + current.partial, current.gold)
    for (const [type, counts] of Object.entries(current.by_type)) {
      assert.equal(counts.gold, old.by_type[type].gold)
    }
    if (source === "expanded") {
      for (const k of Object.keys(expected)) assert.equal(current[k], old[k])
    }
  }
})

test("the age follow-up stays separate from the full-sample scores", () => {
  const { runs, original_miss_review: initial, targeted_check: followUp } = ageReview
  const read = (name) => readFileSync(path.join(__dirname, name), "utf8")
  const html = read("index.html")
  const csv = read("age-review-v0.3.0.csv").trim().split(/\r?\n/).slice(1)
  assert.equal(csv.length, 8)
  assert.equal(ageReview.wheel_sha256.release, short.release_wheel_sha256)
  assert.equal(ageReview.wheel_sha256.before, retest.preview_wheel_sha256)
  assert.notEqual(ageReview.wheel_sha256.updated, ageReview.wheel_sha256.statistics)
  for (const row of csv) {
    const [mode, build, ...values] = row.split(",")
    const s = runs[mode][build]
    assert.deepEqual(Object.values(s), values.map(Number))
    assert.equal(s.exact_age + s.unmatched_age_predictions, s.age_predictions)
    assert.equal(s.fully_hidden + s.missed, s.age_annotations)
    assert.equal(s.age_f1, (2 * s.exact_age) / (s.age_predictions + s.age_annotations))
    assert.equal(s.age_recall, s.exact_age / s.age_annotations)
    assert.equal(s.age_precision, s.exact_age / s.age_predictions)
    assert.ok(read("age-review.md").includes((s.age_f1 * 100).toFixed(2) + "%"))
  }
  const { before, updated } = runs.balanced
  assert.equal(before.missed, initial.labels)
  assert.equal(initial.labels - initial.recovered_exact.balanced, updated.missed)
  assert.equal(updated.missed, followUp.labels)
  assert.equal(
    followUp.labels,
    followUp.recovered_group_statistics +
      followUp.money +
      followUp.durations_and_payment_terms +
      followUp.percentages +
      followUp.other_measurements_and_counts +
      followUp.unclear,
  )
  const { release } = runs.balanced
  assert.ok(html.includes(release.fully_hidden + " of " + release.age_annotations))
  assert.ok(html.includes((release.age_f1 * 100).toFixed(2) + "%"))
  assert.ok(html.includes("What about the " + updated.missed + " misses?"))
})

test("mode speed labels match the full evaluation before JavaScript loads", () => {
  const html = readFileSync(path.join(__dirname, "index.html"), "utf8")
  for (const id of ["balanced", "high_recall", "structured"]) {
    const row = html.split('id="mode-' + id + '"')[1].split("</tr>")[0]
    const timing = expanded.pooled_timing[id]
    const formatted = timing.docs_s.toLocaleString("en-US", {
      minimumFractionDigits: 1,
      maximumFractionDigits: 1,
    })
    assert.ok(row.includes(formatted + " docs/s"))
    for (const [key, label] of [
      ["median_ms", "Median"],
      ["p95_ms", "P95"],
    ]) {
      const duration = timing[key].toLocaleString("en-US", { maximumFractionDigits: 3 })
      assert.ok(row.includes(label + " " + duration + " ms"))
    }
  }
})

test("the assistant guides stay in sync", () => {
  const read = (file) => readFileSync(path.join(__dirname, "..", file), "utf8")
  assert.equal(read("llms.txt"), read("llm.txt"))
  assert.ok(read("llms.txt").includes("results-expanded-v0.3.0.json"))
  assert.ok(read("llms.txt").includes("results-retest-v0.2.0.json"))
  assert.ok(read("llms.txt").includes("age-review-v0.3.0.json"))
})

test("the overview renders accuracy, coverage and speed without switching tabs", () => {
  const html = readFileSync(path.join(__dirname, "index.html"), "utf8")
  assert.ok(!html.includes('name="view"'))
  assert.ok(html.includes('id="rankings"'))
  assert.ok(html.includes('id="details-table"'))
  assert.ok(!html.includes("Hide previews</label>") || html.includes('for="released-only" hidden'))
})
