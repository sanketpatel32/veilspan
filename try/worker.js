// Only these static files load. No visitor input is used in a URL or Python program.
import { loadPyodide } from "./vendor/pyodide-314.0.8/pyodide.mjs"

const runtime = new URL("./vendor/pyodide-314.0.8/", import.meta.url).href
const wheel = "./vendor/veilspan-0.2.0-py3-none-any.whl?v=135027eb"
const integrity = "sha256-E1An66cSHhBuQlQ+t0OHvJrhSMrxTdo0ZGh0Q01X8eA="

async function asset(path, options) {
  const response = await fetch(new URL(path, import.meta.url), {
    ...options,
    credentials: "omit",
    mode: "same-origin",
    redirect: "error",
  })
  if (!response.ok) throw new Error("Missing playground asset")
  return response
}

async function boot() {
  const [py, bytes, source] = await Promise.all([
    loadPyodide({
      indexURL: runtime,
      packageBaseUrl: runtime,
      stdout() {},
      stderr() {},
    }),
    asset(wheel, { integrity }).then((r) => r.arrayBuffer()),
    asset("./engine.py?v=1").then((r) => r.text()),
  ])
  py.FS.writeFile("/veilspan.whl", new Uint8Array(bytes))
  py.runPython(source)
  const redact = py.globals.get("redact")
  const restore = py.globals.get("restore")
  const forget = py.globals.get("forget")
  let current = null
  self.onmessage = ({ data: { action, id, draftId, text, profile } }) => {
    try {
      if (action === "forget") {
        forget()
        current = null
      } else if (action === "redact") {
        const value = JSON.parse(redact(text, profile))
        current = id
        self.postMessage({ action, id, value })
      } else if (action === "restore" && current === id) {
        self.postMessage({ action, id, draftId, value: restore(text) })
      }
    } catch {
      forget()
      current = null
      self.postMessage({ action: "failure", id })
    }
  }
  self.postMessage({ action: "ready" })
}

// Error details may contain input. Never log or relay them.
boot().catch(() => self.postMessage({ action: "failure" }))
