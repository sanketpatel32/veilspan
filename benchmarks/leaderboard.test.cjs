const test = require("node:test")
const assert = require("node:assert/strict")
const { readFileSync } = require("node:fs")
const path = require("node:path")
const { poolResults, shortScores } = require("../site/leaderboard.js")
const previous = require("./results-v0.2.0.json")
const expanded = require("./results-expanded-v0.2.0.json")
const retest = require("./results-retest-v0.2.0.json")
const ageReview = require("./age-review-v0.2.0.json")
const short = require("./short-text.json")

test("short-message speed and latency stay separate from the six-dataset detector study", () => {
  const { results } = short
  const bySpeed = Object.keys(results).sort((a, b) => results[b].docs_s - results[a].docs_s)
  const released = bySpeed.filter((id) => ["stable", "presidio", "scrubadub"].includes(id))
  assert.equal(bySpeed[0], "structured")
  assert.equal(released[0], "scrubadub")
  for (const id of bySpeed) {
    const { scores, range } = shortScores(results[id])
    const rates = results[id].docs_s_by_run.toSorted((a, b) => a - b)
    assert.equal(scores.docs_s, rates[1])
    assert.deepEqual(range, [rates[0], rates[2]])
    assert.equal(scores.median_ms, results[id].median_ms)
    assert.equal(scores.p95_ms, results[id].p95_ms)
    assert.equal(scores.recall, results[id].exact / short.labels)
    assert.ok(!("resident_mib" in scores))
  }
})

test("homepage and README figures agree with the short-message measurements", () => {
  const read = (file) => readFileSync(path.join(__dirname, "..", file), "utf8")
  const home = read("index.html")
  const table = home.split('id="speed-title"')[1].split("</table>")[0]
  const rows = [...table.matchAll(/<tr data-tool="(\w+)">([\s\S]+?)<\/tr>/g)]
  const readme = read("README.md").split("## How fast is redaction?")[1].split("\n##")[0]
  const ratio = (short.results.structured.docs_s / short.results.scrubadub.docs_s).toFixed(2)
  assert.ok(table.includes(ratio + "×"))
  assert.deepEqual(rows.map(([, id]) => id), ["structured", "scrubadub", "presidio", "stable"])
  for (const [id, result] of Object.entries(short.results)) {
    const rate = result.docs_s.toLocaleString("en-US", { maximumFractionDigits: 1 })
    const median = result.median_ms.toFixed(3) + " ms"
    const p95 = result.p95_ms.toFixed(3) + " ms"
    const recall = (100 * result.recall).toFixed(2) + "%"
    const f1 = (100 * result.f1).toFixed(2) + "%"
    const values = [rate, median, p95, recall, f1].join(" | ")
    assert.ok(readme.replaceAll("**", "").includes(values), id)
    const row = rows.find(([, key]) => key === id)
    if (!row) continue
    for (const entry of [rate, median, recall]) assert.ok(row[2].includes(entry), id + " " + entry)
    assert.ok(row[2].includes('value="' + rate.replaceAll(",", "") + '"'))
  }
  for (const file of ["index.html", "guide/index.html", "index.md", "llms.txt", "README.md"]) {
    assert.ok(read(file).includes("benchmarks/?sample=short"), file)
  }
})

function pool(data, panels, id) {
  const samples = panels.map((panel) => ({
    documents: panel.documents,
    results: panel.results[id],
  }))
  return poolResults(samples, data.systems[id].resident_mib)
}

test("single dataset rankings reproduce all three samples", () => {
  for (const data of [previous, expanded]) {
    for (const panel of Object.values(data.sets)) {
      for (const [id, result] of Object.entries(panel.results)) {
        const scores = pool(data, [panel], id)
        for (const metric of ["f1", "precision", "recall", "leak_rate", "docs_s"]) {
          assert.ok(Math.abs(result[metric] - scores[metric]) < 1e-9, id + " " + metric)
        }
      }
    }
  }
})

test("combined rates use total counts and elapsed time for each pass", () => {
  const score = poolResults(
    [
      {
        documents: 10,
        results: {
          exact: 2,
          predicted: 5,
          gold: 4,
          leak_docs: 1,
          positive_docs: 3,
          docs_s_by_run: [10, 20, 5],
        },
      },
      {
        documents: 90,
        results: {
          exact: 10,
          predicted: 15,
          gold: 26,
          leak_docs: 5,
          positive_docs: 21,
          docs_s_by_run: [90, 30, 90],
        },
      },
    ],
    23,
  )
  assert.deepEqual(score, {
    f1: 24 / 50,
    precision: 12 / 20,
    recall: 12 / 30,
    leak_rate: 6 / 24,
    docs_s: 100 / 3,
    resident_mib: 23,
  })
})

function checkPublishedTable(data, panels, title) {
  const rows = Object.keys(data.systems).map((id) => ({ id, scores: pool(data, panels, id) }))
  rows.sort((a, b) => b.scores.f1 - a.scores.f1)
  const report = readFileSync(path.join(__dirname, "README.md"), "utf8")
  const published = report
    .split(title)[1]
    .split("\n##")[0]
    .split("\n")
    .filter((line) => /^\| \d+ \|/.test(line))
  assert.equal(published.length, rows.length)
  rows.forEach(({ id, scores }, index) => {
    const values = Object.entries(scores).map(([metric, value]) => {
      const best = ["f1", "precision", "recall", "docs_s"].includes(metric) ? Math.max : Math.min
      const text = ["docs_s", "resident_mib"].includes(metric)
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
  checkPublishedTable(
    previous,
    [previous.sets.gretel_heldout, previous.sets.nemotron_heldout],
    "## Earlier leaderboard",
  )
})

test("the expanded leaderboard agrees on ranks, measurements and winners", () => {
  checkPublishedTable(expanded, Object.values(expanded.sets), "## Leaderboard")
})

test("retest scores are pooled by character and span counts on the same documents", () => {
  checkPublishedTable(retest, Object.values(retest.sets), "## Preview retest")
  assert.deepEqual(retest.datasets, expanded.datasets)
  const csv = readFileSync(path.join(__dirname, "results-retest-v0.2.0.csv"), "utf8")
    .trim().split(/\r?\n/).slice(1)
  assert.equal(csv.length, 42)
  for (const line of csv) {
    const [ds, id, source, docs, gold, , , precision, recall, f1, , , leak, , , exposed, , , extra] = line.split(",")
    const panels = ds === "all" ? Object.values(retest.sets) : [retest.sets[ds + "_retest"]]
    const scores = pool(retest, panels, id)
    assert.equal(source, retest.systems[id].source)
    assert.equal(+docs, panels.reduce((n, p) => n + p.documents, 0))
    assert.equal(+gold, panels.reduce((n, p) => n + p.gold, 0))
    assert.deepEqual(scores, {
      f1: +f1, precision: +precision, recall: +recall,
      leak_rate: +leak, exposed_rate: +exposed, extra_rate: +extra,
    })
    assert.ok(Object.values(scores).every(Number.isFinite))
    if (ds === "all") continue
    const old = expanded.sets[ds + "_expanded"].results[id]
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
      for (const k of Object.keys(scores)) assert.equal(current[k], old[k])
    }
  }
})

test("the age follow-up stays separate from the full-sample scores", () => {
  const { runs, original_miss_review: initial, targeted_check: followUp } = ageReview
  const read = (name) => readFileSync(path.join(__dirname, name), "utf8")
  const html = read("index.html")
  const csv = read("age-review-v0.2.0.csv").trim().split(/\r?\n/).slice(1)
  assert.equal(csv.length, 4)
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
  assert.equal(followUp.labels, followUp.recovered_group_statistics + followUp.money +
    followUp.durations_and_payment_terms + followUp.percentages +
    followUp.other_measurements_and_counts + followUp.unclear)
  assert.ok(html.includes(updated.fully_hidden + " of " + updated.age_annotations))
  assert.ok(html.includes((updated.age_f1 * 100).toFixed(2) + "%"))
  assert.ok(html.includes("What about the " + updated.missed + " misses?"))
})

test("mode speed labels match the full evaluation before JavaScript loads", () => {
  const html = readFileSync(path.join(__dirname, "index.html"), "utf8")
  for (const id of ["balanced", "high_recall", "structured"]) {
    const row = html.split('id="mode-' + id + '"')[1].split("</tr>")[0]
    const timing = retest.pooled_timing[id]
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
  assert.ok(read("llms.txt").includes("results-expanded-v0.2.0.json"))
  assert.ok(read("llms.txt").includes("results-retest-v0.2.0.json"))
  assert.ok(read("llms.txt").includes("age-review-v0.2.0.json"))
})
