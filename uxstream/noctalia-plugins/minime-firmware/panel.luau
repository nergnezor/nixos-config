local devices, builds = {}, {}
local deviceIndex, buildIndex = 0, 0
local job = noctalia.state.get("minime_fw_job") or {}
local starting, loading = false, false
local feedback = ""
local function quote(s)
  return "'" .. tostring(s):gsub("'", "'\\''") .. "'"
end
local helper = "python3 " .. quote(noctalia.pluginDir() .. "/update.py")

local function render()
  local busy = starting or job.active == true
  local deviceLabels, buildLabels = {}, {}
  for i, n in ipairs(devices) do deviceLabels[i] = "Companion " .. n end
  for i, build in ipairs(builds) do
    buildLabels[i] = build.branch .. "  ·  " .. build.version .. (i == 1 and "  ·  senaste" or "")
  end
  local details = feedback ~= "" and feedback or (job.message or "")
  panel.render(ui.column({ gap = 10, flexGrow = 1 }, {
    ui.label({ text = "MiniMe-firmware", fontSize = 20, fontWeight = "bold" }),
    ui.label({ text = "Koppla från MiniMe i Databuds före uppdateringen.", fontSize = 12 }),
    ui.label({ text = "Enhet" }),
    #devices > 0 and ui.select({ key = "device", options = deviceLabels, selectedIndex = deviceIndex,
      onChange = "onDevice", width = 300 }) or ui.label({ text = loading and "Söker …" or "Ingen Companion hittades" }),
    ui.label({ text = "Firmware" }),
    #builds > 0 and ui.select({ key = "build", options = buildLabels, selectedIndex = buildIndex,
      onChange = "onBuild", width = 500 }) or ui.label({ text = loading and "Läser byggen …" or "Inga färdiga MiniMe-byggen hittades" }),
    ui.row({ gap = 8 }, {
      ui.button({ text = "Uppdatera", onClick = "onStart", variant = "primary", enabled = not busy and not loading and #devices > 0 and #builds > 0 }),
      ui.button({ text = "Sök igen", onClick = "onScan", enabled = not busy and not loading }),
      ui.button({ text = "Stäng", onClick = "onDismiss" }),
    }),
    ui.progress({ progress = job.progress or 0, height = 6, radius = 3 }),
    ui.label({ text = details, fontSize = 12, maxLines = 3, color = job.error and "error" or "on_surface_variant" }),
  }))
end

function onDevice(index) deviceIndex = tonumber(index) or 0; render() end
function onBuild(index) buildIndex = tonumber(index) or 0; render() end
local function refresh(scan)
  if loading then return end
  loading = true
  render()
  local device = devices[deviceIndex + 1] or job.number
  local selected = scan and builds[buildIndex + 1]
  noctalia.runAsync(helper .. (scan and " choices scan" or " choices"), function(res)
    loading = false
    if res and res.exitCode == 0 then
      local choices = noctalia.json.decode(res.stdout)
      devices, builds = choices.devices, choices.builds
      deviceIndex, buildIndex = 0, 0
      for i, n in ipairs(devices) do if n == device then deviceIndex = i - 1 end end
      for i, build in ipairs(builds) do
        if selected and selected.version == build.version and selected.branch == build.branch then buildIndex = i - 1 end
      end
      feedback = ""
    else
      devices, builds = {}, {}
      feedback = res and res.stderr or "Sökningen misslyckades."
    end
    render()
  end, 20000)
end
function onScan() refresh(true) end
function onStart()
  local number, build = devices[deviceIndex + 1], builds[buildIndex + 1]
  if starting or loading or job.active or not number or not build then return end
  local directory, version = build.path, build.version
  starting = true
  feedback = "Startar …"
  render()
  local stopHook = "ExecStopPost=/run/current-system/sw/bin/env python3 " .. quote(noctalia.pluginDir() .. "/update.py") .. " stopped " .. quote(noctalia.pluginDataDir())
  local command = "systemd-run --user --quiet --collect --unit=minime-firmware-update -p " .. quote(stopHook) .. " " ..
    helper .. " flash " .. quote(number) .. " " .. quote(directory) .. " " ..
    quote(noctalia.pluginDataDir()) .. " " .. quote(version)
  noctalia.runAsync(command, function(res)
    starting = false
    feedback = (res and res.exitCode == 0) and "" or (res and res.stderr or "Starten misslyckades.")
    render()
  end, 10000)
end
noctalia.state.watch("minime_fw_job", function(value)
  if type(value) == "table" then job = value; feedback = ""; render() end
end)
function onOpen()
  job = noctalia.state.get("minime_fw_job") or {}
  render()
  refresh(false)
end
function onDismiss() panel.close() end
