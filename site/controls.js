// Shared navigation, theme preference and copy controls. Never store editor text.
;(() => {
  const el = (id) => document.getElementById(id)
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
