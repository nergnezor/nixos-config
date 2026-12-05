local function render(job)
  local text = "MiniMe"
  if job and job.active then
    text = job.progress and ("MiniMe " .. math.floor(job.progress * 100) .. "%") or "MiniMe …"
  end
  local layout = barWidget.isVertical() and ui.column or ui.row
  barWidget.render(layout({ gap = 4, align = "center" }, {
    ui.glyph({ name = "bluetooth", size = 16 }),
    ui.label({ text = text }),
  }))
  barWidget.setTooltip(job and job.message or "Uppdatera MiniMe via Bluetooth")
end
noctalia.state.watch("minime_fw_job", render)
render(noctalia.state.get("minime_fw_job"))
function onClick()
  noctalia.togglePanel("erik/minime-firmware:update")
end
