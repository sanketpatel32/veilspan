// Read only the shared theme preference before first paint.
;(() => {
  let theme
  try {
    theme = localStorage.getItem("veilspan-theme")
  } catch {}
  if (theme !== "light" && theme !== "dark") {
    theme = matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light"
  }
  document.documentElement.dataset.theme = theme
})()
