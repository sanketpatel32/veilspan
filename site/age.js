// Saved example from the separate age study.
;(() => {
  const el = (id) => document.getElementById(id)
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
})()
