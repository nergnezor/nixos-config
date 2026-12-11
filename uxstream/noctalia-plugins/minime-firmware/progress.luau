local function render(job)
  if not job or not job.active then return end
  local progress = job.progress or 0
  panel.render(ui.column({ gap = 10 }, {
    ui.label({ text = "MiniMe · " .. math.floor(progress * 100) .. " %", fontSize = 20, fontWeight = "bold" }),
    ui.progress({ progress = progress, height = 10, fill = "primary", track = "on_surface/0.10" }),
    ui.label({ text = job.message, fontSize = 12 }),
  }))
end

noctalia.state.watch("minime_fw_job", render)
function onOpen()
  render(noctalia.state.get("minime_fw_job"))
end
