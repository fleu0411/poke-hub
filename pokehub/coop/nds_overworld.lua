-- PokeHub DS live co-op (DeSmuME Lua). Load it in DeSmuME: Tools > Lua Scripting > New Lua Script Window > Browse > Run.
-- Shares your map + position with PokeHub (file bridge) and draws your partner (marker + name tag) on the top screen
-- when you are on the same map. It only READS game memory.
local BRIDGE = "%BRIDGE%"
-- Position addresses: EXPERIMENTAL / unverified. Values that fail the sanity check are ignored (radar shows "position unavailable").
local GAMES = {
  CPUE = { ptr = 0x02101D2C, map = 0x1294, x = 0x129A, y = 0x129E, name = "Platinum" },
}
local SUPPORTED = { ADAE = "Diamond", APAE = "Pearl", CPUE = "Platinum", IPKE = "HeartGold", IPGE = "SoulSilver",
                    IRBO = "Black", IRAO = "White", IREO = "Black 2", IRDO = "White 2" }
local code, game, frame, last, partner = nil, nil, 0, "", nil

local function gamecode()
  local s = ""
  for i = 0, 3 do s = s .. string.char(memory.readbyte(0x023FFE0C + i)) end
  return s
end

local function position()
  if not game then return nil end
  local p = memory.readdword(game.ptr)
  if p < 0x02000000 or p > 0x023FFFFF then return nil end
  local m, x, y = memory.readword(p + game.map), memory.readword(p + game.x), memory.readword(p + game.y)
  if m > 2000 or x > 4096 or y > 4096 then return nil end
  return m, x, y
end

local function read_partner()
  local f = io.open(BRIDGE .. "/partner.txt", "r")
  if not f then partner = nil; return end
  local l = f:read("*l"); f:close()
  if not l then partner = nil; return end
  local name, m, x, y = string.match(l, "^(%S+) (%-?%d+) (%-?%d+) (%-?%d+)")
  partner = name and { name = name, m = tonumber(m), x = tonumber(x), y = tonumber(y) } or nil
end

emu.registerafter(function()
  frame = frame + 1
  if frame % 3 ~= 0 then return end
  if not code then code = gamecode(); game = GAMES[code] end
  local m, x, y = position()
  local line = string.format("%s %d %d %d %d 0", code, m or -1, 0, x or -1, y or -1)
  if line ~= last or frame % 60 == 0 then
    last = line
    local f = io.open(BRIDGE .. "/me.txt", "w")
    if f then f:write(line .. " " .. frame .. "\n\n"); f:close() end
  end
  if frame % 15 == 0 then read_partner() end
end)

gui.register(function()
  local m, x, y = position()
  if not (partner and m and partner.m == m) then return end
  local dx, dy = partner.x - x, partner.y - y
  if math.abs(dx) > 8 or math.abs(dy) > 6 then return end
  local sx, sy = 120 + dx * 16, 88 + dy * 16
  gui.box(sx, sy, sx + 15, sy + 15, "#e6394680", "#ffffff")
  gui.text(sx - 4, sy - 10, partner.name)
end)
