const test = require("node:test")
const assert = require("node:assert/strict")
const { readFileSync } = require("node:fs")
const path = require("node:path")
const { poolResults } = require("../site/leaderboard.js")
const previous = require("./results-v0.2.0.json")
const expanded = require("./results-expanded-v0.2.0.json")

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
      const best = ["resident_mib", "leak_rate"].includes(metric) ? Math.min : Math.max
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

test("mode speed labels match the full evaluation before JavaScript loads", () => {
  const html = readFileSync(path.join(__dirname, "../index.html"), "utf8")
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
  assert.ok(read("llms.txt").includes("results-expanded-v0.2.0.json"))
})
