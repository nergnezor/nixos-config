function updateClock() {
  const now = new Date()
  document.querySelector('time').textContent = now.toLocaleTimeString('sv-SE', { timeStyle: 'short' })
  document.querySelector('#date').textContent = now.toLocaleDateString('sv-SE', {
    weekday: 'long', day: 'numeric', month: 'long'
  })
}

updateClock()
setInterval(updateClock, 1000)

for (const button of document.querySelectorAll('[data-dialog]')) {
  const dialog = document.getElementById(button.dataset.dialog)
  button.onclick = () => dialog.showModal()
  dialog.querySelector('button').onclick = () => dialog.close()
}
