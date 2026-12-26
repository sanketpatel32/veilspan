// Only the four preset names can enter the URL. The worker starts on first use.
;(() => {
  const el = (id) => document.getElementById(id)
  const input = el("input")
  const output = el("masked")
  const draft = el("draft")
  const copy = el("copy")
  const restore = el("restore-draft")
  const reveal = el("try-reply")
  const presets = document.querySelector(".examples")
  const limit = 2000
  let sample, worker, ready, deadline, debounce
  let revision = 0
  let draftId = 0

  function status(message) {
    el("state").textContent = message
  }

  function count(field) {
    const n = field.value.length > limit * 2 ? Infinity : Array.from(field.value).length
    const counter = field === input ? el("counter") : el("draft-counter")
    counter.textContent =
      (Number.isFinite(n) ? n.toLocaleString("en-US") : "Over limit") + " / 2,000"
    field.setAttribute("aria-invalid", String(n > limit))
    return n <= limit
  }

  function showReply(show) {
    if (!show && !restore.disabled) clearTimeout(deadline)
    draftId++
    el("reply").hidden = !show
    reveal.setAttribute("aria-expanded", String(show))
    draft.value = el("restored").textContent = ""
    if (!show) return

    const tokens = Array.from(output.querySelectorAll("mark"), (mark) => mark.textContent)
    draft.value =
      input.value === originalSample(sample)
        ? sample.draft
        : "Please confirm " + [...new Set(tokens)].slice(0, 4).join(" and ") + "."
    count(draft)
    restore.disabled = !ready
    el("restored").textContent = ready
      ? "Select Restore details to see the reply."
      : "Starting Python…"
    if (!ready && !worker) start()
    draft.focus()
    el("reply").scrollIntoView({ block: "nearest" })
  }

  function invalidate() {
    revision++
    clearTimeout(debounce)
    if (ready) {
      clearTimeout(deadline)
      worker.postMessage({ action: "forget" })
    }
    showReply(false)
    copy.disabled = reveal.disabled = restore.disabled = true
    output.textContent = el("time").textContent = ""
  }

  function stop() {
    clearTimeout(deadline)
    worker?.terminate()
    worker = null
    ready = false
  }

  function token(placeholder) {
    const mark = document.createElement("mark")
    mark.textContent = placeholder
    output.append(mark)
  }

  function savedExample() {
    for (const part of sample.masked.split(/(\[[A-Z_]+_\d+\])/g)) {
      if (part.startsWith("[") && part.endsWith("]")) token(part)
      else output.append(part)
    }
  }

  function failed() {
    stop()
    invalidate()
    el("retry").hidden = false
    if (input.value === originalSample(sample)) {
      savedExample()
      status("Saved example. Retry to start live redaction.")
    } else {
      status("Couldn’t load the rules. Check your connection and retry.")
    }
  }

  function masked(result) {
    output.replaceChildren()
    for (const [before, placeholder] of result.parts) {
      output.append(before)
      token(placeholder)
    }
    output.append(result.tail)
    const n = result.parts.length
    const ms = result.ms < 0.1 ? "< 0.1" : result.ms.toFixed(1)
    el("time").textContent = ms + " ms"
    el("time").title = "Python processing time, excluding startup and display"
    copy.disabled = reveal.disabled = n === 0
    if (!el("reply").hidden) {
      restore.disabled = n === 0
      el("restored").textContent = "Select Restore details to see the reply."
    }
    status(n ? (n === 1 ? "1 match" : n + " matches") : "No matches. Check for missed details.")
  }

  function run() {
    if (!ready || input.getAttribute("aria-invalid") === "true" || !input.value.trim()) return
    status("Checking text…")
    deadline = setTimeout(failed, 5000)
    worker.postMessage({
      action: "redact",
      id: revision,
      text: input.value,
      profile: sample.profile || "general",
    })
  }

  function receive({ data }) {
    if (data.action === "ready") {
      clearTimeout(deadline)
      ready = true
      clearTimeout(debounce)
      run()
      return
    }
    if (data.id !== undefined && data.id !== revision) return
    if (data.action === "failure") {
      failed()
      return
    }
    if (data.action === "restore" && data.draftId !== draftId) return
    clearTimeout(deadline)
    if (data.action === "redact") masked(data.value)
    if (data.action === "restore") {
      el("restored").textContent = data.value
      if (document.activeElement === restore) el("restored").scrollIntoView({ block: "nearest" })
    }
  }

  function start() {
    status("Loading Python in your browser…")
    try {
      const instance = new Worker("try/worker.js?v=1", { type: "module" })
      worker = instance
      instance.onmessage = (event) => {
        if (worker === instance) receive(event)
      }
      instance.onerror = (event) => {
        event.preventDefault()
        if (worker === instance) failed()
      }
      deadline = setTimeout(failed, 45000)
    } catch {
      failed()
    }
  }

  function update({ preset = false, composing = false } = {}) {
    invalidate()
    const original = input.value === originalSample(sample)
    el("reply-hint").textContent = original
      ? sample.hint
      : "Put the original details back into a draft."
    if (!count(input)) {
      status("Shorten the message to 2,000 characters. Nothing was truncated.")
    } else if (!input.value.trim() || composing) {
      output.textContent = "Redacted text will appear here."
      status(
        composing ? "Finish typing to check the text." : "Type a message or choose an example.",
      )
    } else if (!ready) {
      if (preset) savedExample()
      if (!el("retry").hidden) {
        status("Live redaction unavailable. Retry to check your text.")
      } else if (preset && !worker) {
        copy.disabled = reveal.disabled = false
        status("Example · " + output.querySelectorAll("mark").length + " matches")
      } else if (!worker) {
        start()
      } else {
        status("Loading Python in your browser…")
      }
    } else if (preset) {
      run()
    } else {
      status("Checking text…")
      debounce = setTimeout(run, 220)
    }
  }

  function select(key) {
    if (!Object.hasOwn(playgroundSamples, key)) key = "support"
    sample = playgroundSamples[key]
    for (const radio of presets.querySelectorAll("input")) radio.checked = radio.value === key
    input.value = originalSample(sample)
    el("profile").hidden = !sample.profile
    el("evidence").href = "benchmarks/?sample=retest&dataset=" + sample.evidence
    el("sample-code").textContent = sampleCode(sample)
    update({ preset: true })
  }

  function clear() {
    stop()
    input.value = ""
    el("retry").hidden = true
    update()
  }

  // Selecting the same preset again resets its text after editing.
  presets.onclick = ({ target }) => {
    if (target.name !== "example") return
    if (location.hash !== "#" + target.value) history.replaceState(null, "", "#" + target.value)
    select(target.value)
  }
  input.oninput = (event) => update({ composing: event.isComposing })
  input.oncompositionend = () => update()
  el("clear").onclick = () => {
    clear()
    input.focus()
  }
  el("retry").onclick = () => {
    el("retry").hidden = true
    update()
    input.focus()
  }
  reveal.onclick = () => showReply(el("reply").hidden)
  draft.oninput = () => {
    draftId++
    if (!restore.disabled) clearTimeout(deadline)
    el("restored").textContent = count(draft) ? "" : "Shorten the reply to 2,000 characters."
  }
  restore.onclick = () => {
    if (!count(draft)) return
    if (!draft.value.trim()) {
      el("restored").textContent = "Write a reply first."
      draft.focus()
      return
    }
    clearTimeout(deadline)
    deadline = setTimeout(failed, 5000)
    worker.postMessage({ action: "restore", id: revision, draftId: ++draftId, text: draft.value })
  }
  copy.onclick = async () => {
    const id = revision
    try {
      await navigator.clipboard.writeText(output.textContent)
      if (id === revision) status("Redacted text copied")
    } catch {
      if (id !== revision) return
      window.getSelection()?.selectAllChildren(output)
      status("Text selected. Use your device’s Copy command.")
    }
  }
  for (const [key, example] of Object.entries(playgroundSamples)) {
    const item = document.createElement("li")
    const button = document.createElement("button")
    button.type = "button"
    button.className = "text-button"
    button.textContent = example.title
    button.onclick = () => {
      history.replaceState(null, "", "#" + key)
      select(key)
      input.focus()
    }
    item.append(button, " — ", example.goal)
    el("use-cases").append(item)
  }

  window.addEventListener("pagehide", clear)
  window.addEventListener("pageshow", (event) => {
    if (event.persisted) select(location.hash.slice(1))
  })
  window.addEventListener("hashchange", () => {
    const key = location.hash.slice(1)
    if (Object.hasOwn(playgroundSamples, key)) select(key)
  })
  input.readOnly = false
  presets.disabled = false
  el("clear").hidden = false
  select(location.hash.slice(1))
})()
