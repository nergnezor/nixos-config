(() => {
  const root = document.getElementById('root')
  if (!root || window.medierRecovery) return
  window.medierRecovery = true
  const onSearch = () => /^\/add\/new\/?$/.test(location.pathname)
  let term = new URLSearchParams(location.search).get('term') || ''
  let active = false
  let timer
  function prepare(field) {
    field.autocomplete = 'off'
    field.spellcheck = false
    field.setAttribute('autocorrect','off')
    field.setAttribute('autocapitalize','off')
    field.enterKeyHint = 'search'
  }
  document.addEventListener('input', e => {
    if (onSearch() && e.target.name === 'movieLookup') term = e.target.value
  }, true)
  document.addEventListener('keydown', e => {
    if (onSearch() && e.target.name === 'movieLookup' && e.key === 'Enter' && !e.isComposing) {
      e.preventDefault()
      e.stopPropagation()
      e.target.blur()
    }
  }, true)
  function check() {
    clearTimeout(timer)
    if (!onSearch()) {
      active = false
      term = ''
      return
    }
    const field = root.querySelector('input[name="movieLookup"]')
    if (field) {
      active = true
      term = field.value
      prepare(field)
    }
    if (!active || root.childElementCount) return
    timer = setTimeout(() => {
      if (!onSearch() || root.childElementCount) return
      const now = Date.now()
      const key = 'medier-retry'
      const last = Number(sessionStorage.getItem(key) || 0)
      if (now - last > 20000) {
        sessionStorage.setItem(key, String(now))
        location.replace('/add/new' + (term.trim() ? '?term=' + encodeURIComponent(term.trim()) : ''))
      } else {
        const panel = document.createElement('div')
        panel.style.cssText = 'padding:48px 24px;color:white;text-align:center'
        panel.textContent = 'Radarr kunde inte visa sökningen.'
        const retry = document.createElement('button')
        retry.style.cssText = 'display:block;margin:20px auto;padding:14px;color:#141923;background:#ffc46b;border:0;border-radius:8px'
        retry.textContent = 'Öppna en ny sökning'
        retry.onclick = () => location.replace('/add/new')
        panel.append(retry)
        document.body.append(panel)
      }
    }, 750)
  }
  new MutationObserver(check).observe(root,{childList:true,subtree:true})
  check()
})()
