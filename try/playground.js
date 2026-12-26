// Inputs are ephemeral. Only a preset name can enter the URL.
;(() => {
  const el = (id) => document.getElementById(id)
  const input = el("input")
  const draft = el("draft")
  const output = el("masked")
  const presets = document.querySelector(".examples")
  const tryReply = el("try-reply")
  const copy = el("copy")
  const datasetNames = {
    gretel: "Gretel",
    tamarillo: "Tamarillo",
    nemotron: "Nemotron",
    mozilla: "Mozilla",
  }
  const limit = 2000
  let sample, worker, ready, deadline, debounce
  let revision = 0
  let draftId = 0

  function status(text) {
    el("state").textContent = text
  }

  function showReply(show) {
    draftId++
    el("reply").hidden = !show
    tryReply.setAttribute("aria-expanded", String(show))
    tryReply.textContent = show ? "Hide reply" : "Try a reply"
    draft.value = ""
    el("restored").textContent = ""
    if (!show) return

    // A draft can only use tokens actually generated for this input.
    const tokens = Array.from(output.querySelectorAll("mark"), (m) => m.textContent)
    draft.value =
      input.value === originalSample(sample)
        ? sample.draft
        : "Please confirm " + [...new Set(tokens)].slice(0, 4).join(" and ") + "."
    el("restored").textContent = "Choose Restore details to fill in this reply."
    count(draft)
    draft.focus()
  }

  function count(field) {
    const n = field.value.length > limit * 2 ? Infinity : Array.from(field.value).length
    const counter = field === input ? el("counter") : el("draft-counter")
    counter.textContent =
      (Number.isFinite(n) ? n.toLocaleString("en-US") : "Over limit") + " / 2,000"
    field.setAttribute("aria-invalid", String(n > limit))
    return n <= limit
  }

  function invalidate() {
    revision++
    clearTimeout(debounce)
    if (ready) {
      clearTimeout(deadline)
      worker.postMessage({ action: "forget" })
    }
    showReply(false)
    copy.disabled = tryReply.disabled = true
    el("time").textContent = el("types").textContent = output.textContent = ""
  }

  function stop() {
    clearTimeout(deadline)
    worker?.terminate()
    worker = null
    ready = false
  }

  function savedExample() {
    if (input.value !== originalSample(sample)) return false
    const pieces = sample.masked.split(sampleTokens)
    for (let i = 0; i < pieces.length; i++) {
      if (i % 2) token("[" + pieces[i] + "]")
      else output.append(pieces[i])
    }
    return true
  }

  function failed() {
    stop()
    invalidate()
    el("runtime").textContent = "Live demo unavailable"
    el("retry").hidden = false
    const saved = savedExample()
    status(
      saved
        ? "Showing a saved example. Retry to edit it live."
        : "Couldn’t run locally. Your text was not uploaded.",
    )
  }

  function token(text) {
    const mark = document.createElement("mark")
    mark.textContent = text
    output.append(mark)
  }

  function masked(result) {
    output.replaceChildren()
    for (const [text, placeholder] of result.parts) {
      output.append(text)
      token(placeholder)
    }
    output.append(result.tail)
    const n = result.parts.length
    const ms = result.ms < 0.1 ? "< 0.1" : result.ms.toFixed(1)
    el("time").textContent = ms + " ms in Python"
    el("types").textContent = Object.entries(result.counts)
      .map(([label, number]) => label.replaceAll("_", " ") + " × " + number)
      .join("  ·  ")
    tryReply.disabled = copy.disabled = n === 0
    status(
      n
        ? n + (n === 1 ? " match" : " matches") + " · Review before sharing."
        : "No matches. Check for sensitive text manually.",
    )
  }

  function run() {
    if (!ready || input.getAttribute("aria-invalid") === "true" || !input.value.trim()) return
    status("Checking your message…")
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
      el("runtime").textContent = "Live · Structured"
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
    if (data.action === "restore") el("restored").textContent = data.value
  }

  function start() {
    try {
      const instance = new Worker("worker.js?v=1", { type: "module" })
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

  function update(immediate = false, composing = false) {
    invalidate()
    if (!count(input)) {
      status("Shorten the message to 2,000 characters. Nothing was truncated.")
      return
    }
    if (!input.value.trim() || composing) {
      output.textContent = "Your masked text will appear here."
      status(
        composing ? "Finish typing to check your message." : "Enter a message or pick an example.",
      )
      return
    }
    if (!ready) {
      if (!el("retry").hidden) {
        status(
          savedExample()
            ? "Saved example. Retry for live redaction."
            : "Retry to check your message locally.",
        )
        return
      }
      el("runtime").textContent = "Starting Python…"
      status(
        savedExample() ? "Saved example · Loading the live demo…" : "Loading Python in this tab…",
      )
      if (!worker) start()
    } else if (immediate) {
      run()
    } else {
      status("Checking your message…")
      debounce = setTimeout(run, 250)
    }
  }

  function select(key) {
    if (!Object.hasOwn(playgroundSamples, key)) key = "support"
    sample = playgroundSamples[key]
    for (const radio of presets.querySelectorAll("input")) radio.checked = radio.value === key
    input.value = originalSample(sample)
    el("use-case").textContent = sample.goal
    el("evidence").href = "../?sample=retest&dataset=" + sample.evidence + "#benchmarks"
    el("evidence").firstChild.textContent = datasetNames[sample.evidence] + " results "
    el("file-label").textContent = key + ".py · v0.2.0 preview"
    el("sample-code").textContent = sampleCode(sample)
    update(true)
  }

  function clear() {
    stop()
    input.value = ""
    el("retry").hidden = true
    el("runtime").textContent = "Structured preview"
    update()
  }

  // A second click on the active radio should restore its example after an edit.
  presets.onclick = ({ target }) => {
    if (target.name !== "example") return
    if (location.hash !== "#" + target.value) history.replaceState(null, "", "#" + target.value)
    select(target.value)
  }
  input.oninput = (event) => update(false, event.isComposing)
  input.oncompositionend = () => update()
  el("clear").onclick = () => {
    clear()
    input.focus()
  }
  el("retry").onclick = () => {
    el("retry").hidden = true
    update(true)
    input.focus()
  }

  tryReply.onclick = () => showReply(el("reply").hidden)
  draft.oninput = () => {
    draftId++
    clearTimeout(deadline)
    el("restored").textContent = count(draft) ? "" : "Shorten the reply to 2,000 characters."
  }
  el("restore-draft").onclick = () => {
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
      if (id === revision) status("Masked text copied. Review before sharing.")
    } catch {
      if (id !== revision) return
      window.getSelection()?.selectAllChildren(output)
      status("Masked text selected. Use your device’s Copy command.")
    }
  }

  window.addEventListener("pagehide", clear)
  window.addEventListener("pageshow", (event) => {
    if (event.persisted) select(location.hash.slice(1))
  })
  window.addEventListener("hashchange", () => select(location.hash.slice(1)))
  input.readOnly = false
  presets.disabled = false
  el("clear").hidden = el("python").hidden = false
  select(location.hash.slice(1))
})()
