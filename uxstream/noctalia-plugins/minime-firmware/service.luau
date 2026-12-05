local stateFile = noctalia.pluginDataDir() .. "/job.json"
local previous = nil

function update()
  local raw = noctalia.readFile(stateFile)
  if raw == previous or not raw then return end
  local job = noctalia.json.decode(raw)
  if type(job) ~= "table" then return end
  previous = raw
  noctalia.state.set("minime_fw_job", job)
end

noctalia.setUpdateInterval(1000)
update()
