window.addEventListener("keydown", (event) => {
  if (event.key !== "PageUp" && event.key !== "PageDown") return
  if (event.defaultPrevented || event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return

  const direction = event.key === "PageUp" ? -1 : 1
  const root = document.scrollingElement
  for (const element of event.composedPath()) {
    if (!(element instanceof Element)) continue
    if (element.isContentEditable || element.matches("input, textarea, select, [role=slider], [role=listbox]")) return
    if (element !== root && !["auto", "scroll", "overlay"].includes(getComputedStyle(element).overflowY)) continue

    const height = element.clientHeight
    const limit = element.scrollHeight - height
    if (direction < 0 ? element.scrollTop <= 0 : element.scrollTop >= limit - 0.5) continue
    event.preventDefault()
    element.scrollBy({ top: direction * height / 2, behavior: "instant" })
    return
  }
})
