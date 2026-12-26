// Fixed examples only. No model runs in the browser or receives visitor input.
;(() => {
  const el = (id) => document.getElementById(id)
  const cases = {
    support: {
      file: "support.py",
      input:
        "Hi, I'm Maya Chen. My order arrived damaged. Please email a return label to maya@example.org.",
      draft: "Hi [GIVEN_NAME_1], I'll send a return label to [EMAIL_1].",
      values: { GIVEN_NAME_1: "Maya", SURNAME_1: "Chen", EMAIL_1: "maya@example.org" },
    },
    notes: {
      file: "meeting.py",
      input: "Noah Patel will send the revised proposal to maya@example.org by Friday.",
      draft: "[GIVEN_NAME_1] [SURNAME_1] will email the proposal to [EMAIL_1] by Friday.",
      values: { GIVEN_NAME_1: "Noah", SURNAME_1: "Patel", EMAIL_1: "maya@example.org" },
    },
    log: {
      file: "bug_report.py",
      input: "Upload failed for lee@example.net from 192.0.2.18. The server returned HTTP 403.",
      draft:
        "Please check upload permissions for [EMAIL_1] and the access rules for [IP_ADDRESS_1].",
      values: { EMAIL_1: "lee@example.net", IP_ADDRESS_1: "192.0.2.18" },
    },
  }
  let item = cases.support
  let reply = false
  let python = false
  const codeButton = el("show-code")
  const restore = el("restore")
  const paneLabels = ["Original message", "Masked message", "Example AI draft", "Restored locally"]
  const tokens = /\[([A-Z_]+_\d+)\]/g
  function paint(target, masked, reveal) {
    let offset = 0
    target.replaceChildren()
    const matches = [...masked.matchAll(tokens)]
    for (const match of matches) {
      const mark = document.createElement("mark")
      mark.textContent = reveal ? item.values[match[1]] : match[0]
      target.append(masked.slice(offset, match.index), mark)
      offset = match.index + match[0].length
    }
    target.append(masked.slice(offset))
    target.classList.toggle("tokens", !reveal)
    return matches.length
  }
  function showExample() {
    const masked = Object.entries(item.values).reduce(
      (text, [k, v]) => text.replaceAll(v, "[" + k + "]"),
      item.input,
    )
    const message = reply ? item.draft : masked
    el("left-label").textContent = paneLabels[reply ? 2 : 0]
    el("right-label").querySelector("span").textContent = paneLabels[reply ? 3 : 1]
    paint(el("left-text"), message, !reply)
    const count = paint(el("right-text"), message, reply)
    el("state").textContent = count + " values " + (reply ? "restored" : "masked")
    restore.querySelector("span").textContent = reply ? "Back to message" : "Restore a reply"
    restore.classList.toggle("back", reply)
    el("file-label").textContent = item.file
    el("sample-code").textContent = [
      "from veilspan import Redact",
      "",
      "message = " + JSON.stringify(item.input),
      "with Redact() as client:",
      "    result = client.redaction(message)",
      "    print(result.redacted_text)",
      "",
      "    # Check the masked text before sharing it.",
      "    # This example uses a fixed reply.",
      "    draft = " + JSON.stringify(item.draft),
      "    print(result.restore(draft))",
    ].join("\n")
  }
  document.querySelector(".demo-bar").hidden = false
  restore.hidden = false
  for (const radio of document.querySelectorAll('input[name="example"]')) {
    radio.onchange = () => {
      item = cases[radio.value]
      reply = false
      showExample()
    }
  }
  restore.onclick = () => {
    reply = !reply
    showExample()
  }
  codeButton.onclick = () => {
    python = !python
    codeButton.setAttribute("aria-pressed", String(python))
    el("demo-code").hidden = !python
    el("compare").hidden = document.querySelector(".demo-foot").hidden = python
  }
  showExample()

  const ageToggle = el("age-toggle")
  function showAgeSetting() {
    const enabled = ageToggle.checked
    const value = document.createElement(enabled ? "mark" : "span")
    const source = value.cloneNode()
    source.textContent = "34"
    el("age-source").replaceChildren(source)
    value.textContent = enabled ? "[AGE_1]" : "34"
    el("age-mean").replaceChildren(value)
    el("age-flag").textContent = enabled ? "True" : "False"
  }
  ageToggle.onchange = showAgeSetting
  el("age-control").hidden = false
  showAgeSetting()

  const theme = el("theme")
  theme.hidden = false
  theme.onclick = () => {
    const root = document.documentElement
    const value = getComputedStyle(root).colorScheme === "dark" ? "light" : "dark"
    root.dataset.theme = value
    try {
      localStorage.setItem("veilspan-theme", value)
    } catch {}
  }
  const menu = el("menu")
  document.documentElement.classList.add("js")
  menu.hidden = false
  function setMenu(expanded) {
    menu.setAttribute("aria-expanded", String(expanded))
    el("navigation").classList.toggle("expanded", expanded)
    if (expanded) el("navigation").querySelector("a").focus()
  }
  menu.onclick = () => setMenu(menu.getAttribute("aria-expanded") !== "true")
  el("navigation").onclick = () => setMenu(false)
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && menu.getAttribute("aria-expanded") === "true") {
      setMenu(false)
      menu.focus()
    }
  })
  document.querySelector(".mast").addEventListener("focusout", (e) => {
    if (e.relatedTarget && !e.currentTarget.contains(e.relatedTarget)) setMenu(false)
  })
  function openTarget() {
    if (location.hash === "#preview" || location.hash === "#python-only") {
      el(location.hash.slice(1)).open = true
    }
  }
  window.addEventListener("hashchange", openTarget)
  openTarget()
  let reset
  const status = el("status")
  function notify(message) {
    clearTimeout(reset)
    status.textContent = message
    reset = setTimeout(() => {
      status.textContent = ""
      for (const done of document.querySelectorAll(".copy.done")) done.classList.remove("done")
    }, 2500)
  }
  for (const link of document.querySelectorAll("[data-share]")) {
    link.onclick = async (event) => {
      if (!navigator.clipboard || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey)
        return
      event.preventDefault()
      try {
        await navigator.clipboard.writeText(link.href)
        notify("Link to this comparison copied")
      } catch {
        location.assign(link.href)
      }
    }
  }
  for (const button of document.querySelectorAll("[data-copy]")) {
    button.hidden = false
    button.onclick = async () => {
      const source = el(button.dataset.copy)
      try {
        await navigator.clipboard.writeText(source.textContent)
        button.classList.add("done")
        notify(source.id === "pip" ? "Install command copied" : "Python code copied")
      } catch {
        window.getSelection().selectAllChildren(source)
        notify("Text selected. Use your device’s Copy command.")
      }
    }
  }
})()
