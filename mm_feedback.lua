-- MIDI Mapper Feedback. Erneut starten = stoppen.
local OSC_LINE = 2  -- Nummer der OSC-Zeile zum Mapper

local function send(msg) Cmd('SendOSC ' .. OSC_LINE .. ' "' .. msg .. '"') end

local function state(no)
  local exec = GetExecutor(no)
  local obj = exec and exec.Object
  if not obj then return "0,0,0,0,0" end
  local r, g, b = 90, 90, 90
  local a = obj.Appearance
  if a then r, g, b = tonumber(a.BackR) or r, tonumber(a.BackG) or g, tonumber(a.BackB) or b end
  local ok, f = pcall(function() return obj:HasActivePlayback() end)
  local ok2, v = pcall(function() return exec:GetFader{} end)
  return string.format("%d,%d,%d,%d,%d", math.floor((ok2 and v or 0) + 0.5),
    (ok and f) and 1 or 0, math.floor(r), math.floor(g), math.floor(b))
end

return function()
  MM_RUN = not MM_RUN
  if not MM_RUN then Printf("MM Feedback gestoppt") return end
  Printf("MM Feedback gestartet")
  local last, tick = {}, 0
  while MM_RUN do
    if tick % 50 == 0 then last = {} end  -- alle ~5 s alles neu senden
    local page = CurrentExecPage()
    local p = page.no or page.index
    if last.page ~= p then send("/mm/page,i," .. p); last.page = p end
    for row = 100, 400, 100 do
      for n = row + 1, row + 15 do
        local s = state(n)
        if last[n] ~= s then send("/mm/exec,iiiiii," .. n .. "," .. s); last[n] = s end
      end
    end
    tick = tick + 1
    coroutine.yield(0.1)
  end
end
