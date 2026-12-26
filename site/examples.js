// The homepage renders saved examples without loading Python.
;(() => {
  const el = (id) => document.getElementById(id)
  let key = "support"
  let reply = false
  let python = false
  const codeButton = el("show-code")
  const restore = el("restore")
  const paneLabels = ["Original message", "Masked message", "Sample reply", "Restored locally"]
  function paint(target, masked, reveal) {
    let offset = 0
    target.replaceChildren()
    const matches = [...masked.matchAll(sampleTokens)]
    for (const match of matches) {
      const mark = document.createElement("mark")
      mark.textContent = reveal ? playgroundSamples[key].values[match[1]] : match[0]
      target.append(masked.slice(offset, match.index), mark)
      offset = match.index + match[0].length
    }
    target.append(masked.slice(offset))
    target.classList.toggle("tokens", !reveal)
    return matches.length
  }
  function showExample() {
    const item = playgroundSamples[key]
    const message = reply ? item.draft : item.masked
    el("use-case").textContent = item.goal
    el("edit-sample").href = "try/#" + key
    el("left-label").textContent = paneLabels[reply ? 2 : 0]
    el("right-label").querySelector("span").textContent = paneLabels[reply ? 3 : 1]
    paint(el("left-text"), message, !reply)
    const count = paint(el("right-text"), message, reply)
    el("state").textContent = count + " values " + (reply ? "restored" : "masked")
    restore.querySelector("span").textContent = reply ? "Back to message" : "Restore a reply"
    restore.classList.toggle("back", reply)
    el("file-label").textContent = key + ".py · v0.2.0 preview"
    el("sample-code").textContent = sampleCode(item)
  }
  document.querySelector(".demo-bar").hidden = false
  restore.hidden = false
  for (const radio of document.querySelectorAll('input[name="example"]')) {
    radio.onchange = () => {
      key = radio.value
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

  function openTarget() {
    if (location.hash === "#preview" || location.hash === "#python-only") {
      el(location.hash.slice(1)).open = true
    }
  }
  window.addEventListener("hashchange", openTarget)
  openTarget()
})()
