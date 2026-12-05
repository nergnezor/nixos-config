local number = "40"
local directory = "~/.local/share/minime-firmware/canary"
local job = noctalia.state.get("minime_fw_job") or {}
local starting = false
local feedback = ""
local version = ""
local function quote(s)
  return "'" .. tostring(s):gsub("'", "'\\''") .. "'"
end
local helper = "python3 " .. quote(noctalia.pluginDir() .. "/update.py")

local function render()
  local busy = starting or job.active == true
  local details = feedback ~= "" and feedback or (job.message or "")
  panel.render(ui.column({ gap = 9, flexGrow = 1 }, {
    ui.label({ text = "MiniMe-firmware", fontSize = 20, fontWeight = "bold" }),
    ui.label({ text = "Koppla från MiniMe i Databuds före uppdateringen.", fontSize = 12 }),
    ui.row({ gap = 8, align = "center" }, {
      ui.label({ text = "Companion" }),
      ui.input({ key = "number", value = number, onChange = "onNumber", flexGrow = 1 }),
    }),
    ui.label({ text = "Firmwaremapp med bank0.bin och bank1.bin" }),
    ui.input({ key = "directory", value = directory, onChange = "onDirectory", onSubmit = "onInspect" }),
    ui.row({ gap = 8, align = "center" }, {
      ui.button({ text = "Kontrollera bygge", onClick = "onInspect", enabled = not busy }),
      ui.label({ text = version, fontSize = 12 }),
    }),
    ui.row({ gap = 8 }, {
      ui.button({ text = "Uppdatera via Bluetooth", onClick = "onStart", variant = "primary", enabled = not busy and version ~= "" }),
      ui.button({ text = "Stäng", onClick = "onDismiss" }),
    }),
    ui.progress({ progress = job.progress or 0, height = 6, radius = 3 }),
    ui.label({ text = details, fontSize = 12, maxLines = 3, color = job.error and "error" or "on_surface_variant" }),
  }))
end

function onNumber(value) number = tostring(value) end
function onDirectory(value)
  directory = tostring(value)
  if version ~= "" then version = ""; render() end
end
function onInspect()
  local path = directory
  noctalia.runAsync(helper .. " inspect " .. quote(path), function(res)
    if path ~= directory then return end
    version = ""
    if res and res.exitCode == 0 then
      version = (res.stdout or ""):match("^%s*(%d+%.%d+%.%d+)") or ""
      feedback = ""
    else
      feedback = res and res.stderr or "Kunde inte läsa firmwaremappen."
    end
    render()
  end, 10000)
end
function onStart()
  if starting or job.active or version == "" then return end
  local n = tonumber(number)
  if not number:match("^%d+$") or not n or n > 65535 then
    feedback = "Ange Companion-numret som ett heltal mellan 0 och 65535."
    render()
    return
  end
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
  onInspect()
end
function onDismiss() panel.close() end
