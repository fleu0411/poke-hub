-- PokeHub GBA live co-op (mGBA 0.10+ scripting). Load it in mGBA: Tools > Scripting... > File > Load script.
-- Reads your map + position + party from RAM and shares them with PokeHub through a small file bridge.
-- It only READS game memory, so it can never corrupt your game or save.
local BRIDGE = "%BRIDGE%"
local GAMES = {   -- addresses from the pokefirered / pokeemerald / pokeruby decompilation symbol maps (US 1.0)
  BPRE = { sb1p = 0x03005008, obj = 0x02036E38, party = 0x02024284 },
  BPGE = { sb1p = 0x03005008, obj = 0x02036E38, party = 0x02024284 },
  BPEE = { sb1p = 0x03005D8C, obj = 0x02037350, party = 0x020244EC },
  AXVE = { sb1 = 0x02025734, party = 0x03004360 },
  AXPE = { sb1 = 0x02025734, party = 0x03004360 },
}
local game, code, frame, last = nil, "", 0, ""

local function gamecode()
  local s = ""
  for i = 0, 3 do s = s .. string.char(emu:read8(0x080000AC + i)) end
  return s
end

local function write(text)
  local f = io.open(BRIDGE .. "/me.tmp", "w")
  if not f then return end
  f:write(text); f:close()
  os.remove(BRIDGE .. "/me.txt"); os.rename(BRIDGE .. "/me.tmp", BRIDGE .. "/me.txt")
end

local function party_hex(addr)
  local t = {}
  for i = 0, 599 do t[#t + 1] = string.format("%02x", emu:read8(addr + i)) end
  return table.concat(t)
end

local partyhex = ""
callbacks:add("frame", function()
  frame = frame + 1
  if frame % 2 ~= 0 then return end
  if game == nil then
    code = gamecode(); game = GAMES[code] or false
    console:log(game and ("PokeHub co-op: connected (" .. code .. ")") or ("PokeHub co-op: game " .. code .. " is not supported"))
  end
  if not game then return end
  local sb = game.sb1 or emu:read32(game.sb1p)
  if sb < 0x02000000 or sb > 0x0203FFFF then return end
  local grp, num = emu:read8(sb + 4), emu:read8(sb + 5)
  local x, y, face
  if game.obj then
    x = emu:read16(game.obj + 0x10) - 7; y = emu:read16(game.obj + 0x12) - 7; face = emu:read8(game.obj + 0x18) & 0x0F
  else
    x = emu:read16(sb); y = emu:read16(sb + 2); face = 0
  end
  if frame % 120 == 0 then partyhex = party_hex(game.party) end
  local line = string.format("%s %d %d %d %d %d", code, grp, num, x, y, face)
  if line ~= last or frame % 120 == 0 then last = line; write(line .. " " .. frame .. "\n" .. partyhex .. "\n") end
end)
