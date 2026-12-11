local stateFile = noctalia.pluginDataDir() .. "/job.json"
local previous = nil
local active = false

function update()
  local raw = noctalia.readFile(stateFile)
  if raw == previous then return end
  local job = if raw then noctalia.json.decode(raw) else { active = false }
  if type(job) ~= "table" then return end
  previous = raw
  noctalia.state.set("minime_fw_job", job)
  if job.active ~= active then
    active = job.active
    local action = active and "panel-open" or "panel-close"
    noctalia.runAsync("noctalia msg " .. action .. " erik/minime-firmware:progress")
  end
end

noctalia.setUpdateInterval(1000)
update()
