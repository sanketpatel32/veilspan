// Exercises the actual browser wheel and Python bridge without a network or CLI.
const assert = require("node:assert/strict")
const { createHash } = require("node:crypto")
const { readFileSync } = require("node:fs")
const path = require("node:path")
const vm = require("node:vm")
const { test, before, after } = require("node:test")

const root = path.resolve(__dirname, "../try")
const read = (file) => readFileSync(path.join(root, file), "utf8")
const wheel = readFileSync(path.join(root, "vendor/veilspan-0.3.0-py3-none-any.whl"))
const { samples, code, original } = vm.runInNewContext(
  read("../site/samples.js") +
    "\n;({ samples: playgroundSamples, code: sampleCode, original: originalSample })",
)

let py, redact, restore, forget
const run = (text, profile = "general") => JSON.parse(redact(text, profile))
const masked = ({ parts, tail }) => parts.flat().join("") + tail

before(async () => {
  const { loadPyodide } = await import("../try/vendor/pyodide-314.0.8/pyodide.mjs")
  py = await loadPyodide({
    indexURL: path.join(root, "vendor/pyodide-314.0.8/"),
    stdout() {},
    stderr() {},
  })
  py.FS.writeFile("/veilspan.whl", new Uint8Array(wheel))
  py.runPython(read("engine.py"))
  redact = py.globals.get("redact")
  restore = py.globals.get("restore")
  forget = py.globals.get("forget")
})

after(() => {
  for (const fn of [redact, restore, forget]) fn?.destroy()
})

test("the runtime files match the recorded checksums", () => {
  for (const line of read("vendor/SHA256SUMS").trim().split(/\r?\n/)) {
    const [expected, name] = line.split("  ")
    const file = readFileSync(path.join(root, "vendor", name))
    assert.equal(createHash("sha256").update(file).digest("hex"), expected, name)
  }
})

test("the worker pins the wheel and the homepage offers every verified example", () => {
  assert.equal(py.runPython("__import__('veilspan').__version__"), "0.3.0")
  assert.ok(read("worker.js").includes("veilspan-0.3.0-py3-none-any.whl"))
  const digest = createHash("sha256").update(wheel).digest("base64")
  assert.ok(read("worker.js").includes("sha256-" + digest))
  const keys = Array.from(
    read("../index.html").matchAll(/name="example" value="(\w+)"/g),
    (m) => m[1],
  )
  assert.deepEqual(keys, Object.keys(samples))
})

function follow(path) {
  const root = "https://example.org/veilspan/"
  const location = new URL(path, root)
  let destination
  location.replace = (url) => {
    destination = String(url).slice(root.length)
  }
  vm.runInNewContext(read("../site/routes.js"), {
    URL,
    URLSearchParams,
    location,
    window: { addEventListener() {} },
  })
  return destination
}

test("old sample links reach the editor without forwarding arbitrary text", () => {
  for (const key of Object.keys(samples)) {
    assert.equal(follow("try/#" + key), "#" + key)
    assert.equal(follow("try/index.html#" + key), "#" + key)
    assert.equal(follow("#" + key), undefined)
  }
  assert.equal(follow("try/?text=hello#private-content"), "")
  assert.equal(follow("#examples"), undefined)
  assert.equal(follow(""), undefined)
})

test("published installation and study links preserve destinations and filters", () => {
  for (const id of ["install", "guide", "preview", "python-only", "modes-code"]) {
    assert.equal(follow("#" + id), "guide/#" + id)
    assert.ok(read("../guide/index.html").includes('id="' + id + '"'))
  }
  for (const id of [
    "ages",
    "age-python",
    "modes",
    "mode-high_recall",
    "mode-balanced",
    "mode-structured",
    "dataset-summary",
  ]) {
    assert.equal(follow("#" + id), "benchmarks/#" + id)
    assert.ok(read("../benchmarks/index.html").includes('id="' + id + '"'))
  }
  assert.equal(follow("?version=0.2.0&sample=short"), "benchmarks/?sample=short&version=0.2.0")
  assert.equal(follow("?sample=short&version=untrusted"), "benchmarks/?sample=short")
  const filters = "?sample=expanded&dataset=tamarillo&sort=docs_s&reverse=1&released=1"
  assert.equal(follow(filters + "&text=abc#benchmarks"), "benchmarks/" + filters)
  assert.equal(
    follow("?metric=full_recall&type=api_key"),
    "benchmarks/?metric=full_recall&type=api_key",
  )
})

test("all three pages link back to each other under the GitHub project path", () => {
  const root = "https://example.org/veilspan/"
  const paths = ["", "guide/", "benchmarks/"]
  for (const page of paths) {
    const html = read("../" + page + "index.html")
    const nav = html.match(/<nav id="navigation"[^>]*>([\s\S]*?)<\/nav>/)[1]
    const links = Array.from(nav.matchAll(/<a href="([^"]+)"([^>]*)>/g), ([, href, attrs]) => ({
      url: new URL(href, root + page).href,
      current: attrs.includes('aria-current="page"'),
    }))
    assert.deepEqual(
      links,
      paths.map((p) => ({ url: root + p, current: p === page })),
    )
  }
})

for (const [key, sample] of Object.entries(samples)) {
  test(key + " saved message, reply and Python snippet match the live rules", () => {
    const text = original(sample)
    const value = run(text, sample.profile)
    assert.equal(masked(value), sample.masked)
    assert.equal(restore(sample.masked), text)
    const reply = restore(sample.draft)
    assert.equal(
      reply,
      sample.draft.replace(/\[([A-Z_]+_\d+)\]/g, (_, k) => sample.values[k]),
    )
    // The elapsed time can legitimately contain the digits of the sample age.
    const { ms, ...payload } = value
    assert.ok(Number.isFinite(ms) && ms >= 0)
    assert.deepEqual(Object.keys(payload).sort(), ["counts", "parts", "tail"])
    for (const secret of Object.values(sample.values)) {
      assert.ok(!JSON.stringify(payload).includes(secret))
    }
    assert.equal(py.runPython(code(sample) + "\nresult.redacted_text"), sample.masked)
    assert.equal(py.runPython("result.restore(draft)"), reply)
  })
}

test("literal tokens, repeated values, Unicode and markup remain data", () => {
  const text = "🚲 [EMAIL_1] a@example.org <b>a@example.org</b>\n"
  const result = run(text)
  assert.equal(masked(result), "🚲 [EMAIL_1] [EMAIL_2] <b>[EMAIL_2]</b>\n")
  assert.equal(result.parts.length, 2)
  assert.deepEqual(result.counts, { EMAIL: 2 })
  assert.equal(restore(masked(result)), text)
  assert.equal(restore("[EMAIL_2] [EMAIL_1] [PHONE_1]"), "a@example.org [EMAIL_1] [PHONE_1]")
})

test("the shipped wheel masks labeled routing numbers and restores them", () => {
  const message = "Routing number: 021000021."
  const output = masked(run(message))
  assert.equal(output, "Routing number: [ROUTING_NUMBER_1].")
  assert.equal(restore(output), message)
})

test("editing, clearing and invalid inputs cannot reuse a previous mapping", () => {
  run("first@example.org")
  run("next@example.org")
  assert.equal(restore("[EMAIL_1]"), "next@example.org")
  forget()
  assert.throws(() => restore("[EMAIL_1]"), /No current message/)
  assert.deepEqual(run("Maya Chen sent a note.").counts, {})
  assert.equal(restore("[EMAIL_1]"), "[EMAIL_1]")
  assert.equal(masked(run("x".repeat(2000))).length, 2000)
  assert.throws(() => restore("x".repeat(2001)), /invalid draft/)
  run("first@example.org")
  assert.throws(() => run("x".repeat(2001)), /Invalid message length/)
  assert.throws(() => restore("[EMAIL_1]"), /No current message/)
})
