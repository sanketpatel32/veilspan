const test = require("node:test")
const assert = require("node:assert/strict")
const { readFileSync } = require("node:fs")
const path = require("node:path")
const { poolResults } = require("../site/leaderboard.js")
const data = require("./results-v0.2.0.json")

function pool(panels, id) {
  const samples = panels.map((panel) => ({
    documents: panel.documents,
    results: panel.results[id],
  }))
  return poolResults(samples, data.systems[id].resident_mib)
}

test("single dataset rankings reproduce the original measurements", () => {
  for (const panel of Object.values(data.sets)) {
    for (const [id, result] of Object.entries(panel.results)) {
      const scores = pool([panel], id)
      for (const metric of ["f1", "precision", "recall", "leak_rate", "docs_s"]) {
        assert.ok(Math.abs(result[metric] - scores[metric]) < 1e-9, id + " " + metric)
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

test("the report and website agree on ranks, measurements and winners", () => {
  const rows = Object.keys(data.systems).map((id) =>
    pool([data.sets.gretel_heldout, data.sets.nemotron_heldout], id),
  )
  rows.sort((a, b) => b.f1 - a.f1)
  const report = readFileSync(path.join(__dirname, "README.md"), "utf8")
  const published = report
    .split("## Leaderboard")[1]
    .split("## What changed")[0]
    .split("\n")
    .filter((line) => /^\| \d+ \|/.test(line))
  assert.equal(published.length, rows.length)
  rows.forEach((scores, index) => {
    const values = Object.entries(scores).map(([metric, value]) => {
      const best = ["resident_mib", "leak_rate"].includes(metric) ? Math.min : Math.max
      const text = ["docs_s", "resident_mib"].includes(metric)
        ? value.toLocaleString("en-US", { minimumFractionDigits: 1, maximumFractionDigits: 1 })
        : (100 * value).toFixed(2) + "%"
      return value === best(...rows.map((row) => row[metric])) ? "**" + text + "**" : text
    })
    const cells = published[index].split("|").map((cell) => cell.trim())
    assert.equal(cells[1], String(index + 1))
    assert.deepEqual(cells.slice(3, -1), values)
  })
})
