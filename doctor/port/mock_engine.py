# The natives of the simulated game engine: units, timers, triggers, frames and files in Lua.
import os

from doctor.port import sim_project

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = sim_project.finds() or HERE
COMMON = os.path.join(HERE, 'ref', 'mock', 'common.j')
BLIZZ = os.path.join(HERE, 'ref', 'mock', 'Blizzard.j')

PRIM = {'integer', 'real', 'string', 'boolean', 'code', 'nothing'}

MOCK_PRELUDE = r'''

__mock = { files = {}, tooltips = {}, timers = {}, triggers = {}, units = {}, now = 0.0, nextid = 1048576, chat = {},
           texttags = {} }
local M = __mock
__ds_trace = nil






M.pres = { prox = 1, livres = {}, hash = 0 }
M.PRES_TIPOS = { unit = true, item = true, destructable = true, timer = true, trigger = true, group = true,
  force = true, location = true, rect = true, region = true, effect = true, texttag = true, lightning = true,
  image = true, ubersplat = true, sound = true, dialog = true, button = true, fogmodifier = true,
  hashtable = true, multiboard = true, leaderboard = true, quest = true, questitem = true, timerdialog = true,
  trackable = true, unitpool = true, itempool = true, boolexpr = true, triggeraction = true,
  triggercondition = true, event = true }
local function pres_tira(marca)
  local p = M.pres
  local n = #p.livres
  local tag
  if n > 0 then tag = p.livres[n] p.livres[n] = nil else tag = p.prox p.prox = p.prox + 1 end
  p.hash = (p.hash * 31 + tag * 7 + (marca or 0)) % 4294967296
  return tag
end
local function pres_devolve(tag)
  if tag == nil then return end
  local p = M.pres
  p.livres[#p.livres + 1] = tag
  p.hash = (p.hash * 31 + tag) % 4294967296
end
__pres_tira, __pres_devolve = pres_tira, pres_devolve
function __pres_proximo() local p = M.pres local n = #p.livres if n > 0 then return p.livres[n] end return p.prox end
function __pres_hash() return M.pres.hash end

M.hlivres = {}







M.livres = {}
M.gc_handles = false
local TIPOS_DO_LUA = {
  location = true, rect = true, region = true, timer = true, trigger = true, group = true,
  force = true, boolexpr = true, texttag = true, quest = true, questitem = true,
  defeatcondition = true, timerdialog = true, leaderboard = true, multiboard = true,
  multiboarditem = true, fogmodifier = true, effect = true, lightning = true, image = true,
  ubersplat = true, sound = true, dialog = true, button = true, unitpool = true, itempool = true,
  trackable = true, camerasetup = true, hashtable = true, gamecache = true, weathereffect = true,
  minimapicon = true,
}
M.livres_tipo = {}
M.gc_tipo = {}
local function devolve_numero(h, tab)
  local l = M.livres
  l[#l + 1] = h.__h
  local k = h.__kind or "?"
  tab[k] = (tab[k] or 0) + 1
end



M.gc_rastro = {}
local traceback_real = debug and debug.traceback
local META_GC = { __gc = function(h)
  if h.__morto then return end
  devolve_numero(h, M.gc_tipo)
  if h.__nasceu_em and #M.gc_rastro < 8 then M.gc_rastro[#M.gc_rastro + 1] = h.__kind .. " " .. h.__nasceu_em end
end }
function __mock_destroy_devolve_numero()
  local nomes = { "DestroyTimer", "DestroyTrigger", "DestroyGroup", "DestroyForce", "RemoveLocation",
    "RemoveRect", "RemoveRegion", "DestroyBoolExpr", "DestroyCondition", "DestroyFilter",
    "DestroyTextTag", "DestroyEffect", "DestroyLightning", "DestroyImage", "DestroyUbersplat",
    "DestroyFogModifier", "DestroyQuest", "DestroyQuestItem", "DestroyDefeatCondition",
    "DestroyTimerDialog", "DestroyLeaderboard", "DestroyMultiboard", "MultiboardReleaseItem",
    "DestroySound", "DialogDestroy", "RemoveWeatherEffect", "DestroyCameraSetup",
    "DestroyUnitPool", "DestroyItemPool", "DestroyTrackable", "DestroyMinimapIcon" }
  for _, n in ipairs(nomes) do
    local f = rawget(_G, n)
    if type(f) == "function" then
      rawset(_G, n, function(h, ...)
        if type(h) == "table" and h.__h and not h.__morto then
          h.__morto = true
          devolve_numero(h, M.livres_tipo)
        end
        return f(h, ...)
      end)


      if type(__JENV) == "table" and rawget(__JENV, n) ~= nil then rawset(__JENV, n, rawget(_G, n)) end
    end
  end
end

M.byid = {}
local function newh(kind, extra)



  local seq = M.nextid
  M.nextid = M.nextid + 1
  local hid = seq
  local livres = M.hlivres
  if #livres > 0 then hid = livres[#livres] livres[#livres] = nil end

  if hid == seq and #M.livres > 0 then hid = table.remove(M.livres, 1) end
  local h = { __h = hid, __seq = seq, __kind = kind }
  if M.gc_handles and TIPOS_DO_LUA[kind] then
    setmetatable(h, META_GC)
    if M.rastro_gc and traceback_real then h.__nasceu_em = (traceback_real("", 2) or ""):gsub("%s+", " ") end
  end
  M.byid[h.__h] = h
  if M.PRES_TIPOS[kind] then h.__pres = pres_tira(seq) end

  if __ds_trace then
    local linha = "+" .. kind .. " " .. h.__seq







    if (kind == "player" or (__DS_ORIGEM and __DS_ORIGEM[kind])) and traceback_real then
      linha = linha .. " origem=" .. (traceback_real("", 2) or ""):gsub("%s+", " ")
    end
    __ds_trace[#__ds_trace + 1] = linha
  end
  if extra then for k, v in pairs(extra) do h[k] = v end end
  return h
end
__newh = newh




function ConvertFogState(i)
  if type(i) == "number" and M.byid[i] ~= nil then return M.byid[i] end
  return newh("fogstate")
end
function GetHandleId(h) if h == nil then return 0 end if type(h) == "table" then return h.__h or 0 end return 0 end




M.conv = {}
function __conv(kind, i)
  local key = kind .. ":" .. tostring(i)
  local h = M.conv[key]
  if h == nil then h = { __h = i, __kind = kind } M.conv[key] = h end
  return h
end

local players = {}






function Player(i) if i > 15 then i = i - 12 end
  if not players.prontos then
    for k = 0, 15 do
      if not players[k] then
        players[k] = newh("player", { id = k, team = ((k == 8 or k == 9) and -1 or ((k >= 10) and 1 or 0)) })
      end
    end
    players.prontos = true
  end
  return players[i] end
__MOCK_LOCAL = __MOCK_LOCAL or 0
function GetLocalPlayer() return Player(__MOCK_LOCAL) end
function GetPlayerId(p) return p and p.id or -1 end
function GetPlayerName(p) return "Player" .. tostring(p and p.id or 0) .. "#1234" end
function GetPlayerController(p) if p and p.id < 8 then return MAP_CONTROL_USER end return MAP_CONTROL_COMPUTER end
function GetPlayerSlotState(p) if p and p.id < 2 then return PLAYER_SLOT_STATE_PLAYING end return PLAYER_SLOT_STATE_EMPTY end
function GetPlayerRace(p) return RACE_HUMAN end





M.inicio = {}
function DefineStartLocation(i, x, y) if i ~= nil then M.inicio[i] = { x or 0.0, y or 0.0 } end end
function DefineStartLocationLoc(i, l) if i ~= nil and l ~= nil then M.inicio[i] = { l.x or 0.0, l.y or 0.0 } end end
function SetPlayerStartLocation(p, i) if p ~= nil then p.inicio = i end end
function ForcePlayerStartLocation(p, i) if p ~= nil then p.inicio = i end end
function GetPlayerStartLocation(p) if p == nil then return 0 end return p.inicio or p.id or 0 end
function GetStartLocationX(i) local s = M.inicio[i] return s and s[1] or 0.0 end
function GetStartLocationY(i) local s = M.inicio[i] return s and s[2] or 0.0 end
function GetStartLocationLoc(i) return Location(GetStartLocationX(i), GetStartLocationY(i)) end
function GetPlayerColor(p) return PLAYER_COLOR_RED end
function IsPlayerAlly(a, b) return a == b end
function IsPlayerEnemy(a, b) return a ~= b end







M.alianca = {}
function SetPlayerAlliance(a, b, tipo, v)
  if a == nil or b == nil or tipo == nil then return end
  local t = M.alianca
  t[a.id] = t[a.id] or {}
  t[a.id][b.id] = t[a.id][b.id] or {}
  t[a.id][b.id][tipo.__h or 0] = (v == true)
end
function GetPlayerAlliance(a, b, tipo)
  if a == nil or b == nil or tipo == nil then return false end
  local x = M.alianca[a.id]
  x = x and x[b.id]
  return x ~= nil and x[tipo.__h or 0] == true
end
function __mock_aliado(p, dono) return p == dono or GetPlayerAlliance(p, dono, ALLIANCE_PASSIVE) end
function IsUnitAlly(u, p) return u ~= nil and p ~= nil and u.owner ~= nil and __mock_aliado(p, u.owner) end
function IsUnitEnemy(u, p) return u ~= nil and p ~= nil and u.owner ~= nil and not __mock_aliado(p, u.owner) end


function IsPlayerInForce(p, f)
  if not f or not f.list then return false end
  for _, q in ipairs(f.list) do if q == p then return true end end
  return false
end








function GetPlayerState(p, s)
  if p == nil then return 0 end
  p.state = p.state or {}
  return p.state[s] or 0
end
function SetPlayerState(p, s, v)
  if p == nil then return end
  p.state = p.state or {}
  p.state[s] = math.floor(tonumber(v) or 0)
end
function __mock_recurso(p, s, delta)
  if p == nil then return end
  p.state = p.state or {}
  p.state[s] = (p.state[s] or 0) + math.floor(tonumber(delta) or 0)
end

function GetPlayerStructureCount(p, inc) return 0 end
function GetPlayerUnitCount(p, inc) return 0 end
function GetPlayerTypedUnitCount(p, n, a, b) return 0 end
function GetPlayerTechCount(p, id, r) return 0 end
function GetPlayerTechMaxAllowed(p, id) return -1 end
function GetPlayerTechResearched(p, id, r) return false end


function GetBJMaxPlayers() return 12 end
function GetBJPlayerNeutralVictim() return 13 end
function GetBJPlayerNeutralExtra() return 14 end
function GetBJMaxPlayerSlots() return 16 end
function GetPlayerNeutralPassive() return 15 end
function GetPlayerNeutralAggressive() return 12 end
function GetCameraTargetPositionLoc() return __newh("location", { x = 0, y = 0 }) end
function VersionGet() return VERSION_FROZEN_THRONE end
function VersionCompatible(v) return true end
function VersionSupported(v) return true end

local hts = {}
function InitHashtable() local h = newh("hashtable") hts[h] = {} return h end





local function hget(ht, a, b, tp) local t = hts[ht] if not t then return nil end local r = t[a] if not r then return nil end local s = r[tp] if not s then return nil end return s[b] end
local function hset(ht, a, b, v, tp) local t = hts[ht] if not t then return end local r = t[a] if not r then r = {} t[a] = r end local s = r[tp] if not s then if v == nil then return end s = {} r[tp] = s end s[b] = v end
function SaveInteger(ht, a, b, v) hset(ht, a, b, v, 1) end



if __MOCK_REAL64 then
function SaveReal(ht, a, b, v) hset(ht, a, b, v, 2) end
else
function SaveReal(ht, a, b, v) if math.type(v) then v = (string.unpack("<f", string.pack("<f", v))) end hset(ht, a, b, v, 2) end
end

function SaveBoolean(ht, a, b, v) hset(ht, a, b, v, 3) end
function SaveStr(ht, a, b, v) hset(ht, a, b, v, 4) return true end
function LoadInteger(ht, a, b) return hget(ht, a, b, 1) or 0 end
function LoadReal(ht, a, b) return hget(ht, a, b, 2) or 0.0 end
function LoadBoolean(ht, a, b) return hget(ht, a, b, 3) or false end
function LoadStr(ht, a, b) local v = hget(ht, a, b, 4) if v == nil then return nil end return v end
function HaveSavedInteger(ht, a, b) return hget(ht, a, b, 1) ~= nil end
function HaveSavedReal(ht, a, b) return hget(ht, a, b, 2) ~= nil end
function HaveSavedBoolean(ht, a, b) return hget(ht, a, b, 3) ~= nil end
function HaveSavedString(ht, a, b) return hget(ht, a, b, 4) ~= nil end
function HaveSavedHandle(ht, a, b) return hget(ht, a, b, 5) ~= nil end
function RemoveSavedInteger(ht, a, b) hset(ht, a, b, nil, 1) end
function RemoveSavedReal(ht, a, b) hset(ht, a, b, nil, 2) end
function RemoveSavedBoolean(ht, a, b) hset(ht, a, b, nil, 3) end
function RemoveSavedString(ht, a, b) hset(ht, a, b, nil, 4) end
function RemoveSavedHandle(ht, a, b) hset(ht, a, b, nil, 5) end

function FlushParentHashtable(ht) hts[ht] = {} end
function FlushChildHashtable(ht, a) local t = hts[ht] if t then t[a] = nil end end

function __mock_ht_stats()
  local out = {}
  for h, t in pairs(hts) do
    local pais, filhos = 0, 0
    for _, r in pairs(t) do pais = pais + 1 for _, gav in pairs(r) do for _ in pairs(gav) do filhos = filhos + 1 end end end
    out[#out + 1] = { h.__h, pais, filhos }
  end
  table.sort(out, function(a, b) return a[3] > b[3] end)
  return out
end
function __mock_ht_pais(ht)
  local t = hts[ht]
  local out = {}
  if t then for k in pairs(t) do out[#out + 1] = k end end
  return out
end
function __mock_ht_filhos(ht, pai)
  local t = hts[ht]
  local out = {}
  if t and t[pai] then for _, gav in pairs(t[pai]) do for k in pairs(gav) do out[#out + 1] = k end end end
  table.sort(out, function(a, b) return tostring(a) < tostring(b) end)
  return out
end

for _, k in ipairs({"Player","Widget","Destructable","Item","Unit","Ability","Timer","Trigger","TriggerCondition","TriggerAction",
  "TriggerEvent","Force","Group","Location","Rect","BooleanExpr","Sound","Effect","UnitPool","ItemPool","Quest","QuestItem",
  "DefeatCondition","TimerDialog","Leaderboard","Multiboard","MultiboardItem","Trackable","Dialog","Button","TextTag","Lightning",




  "Image","Ubersplat","Region","FogState","FogModifier","Hashtable","Frame"}) do

  _G["Save" .. k .. "Handle"] = function(ht, a, b, v) hset(ht, a, b, v, 5) return true end
  _G["Load" .. k .. "Handle"] = function(ht, a, b) return hget(ht, a, b, 5) end
end
function SaveAgentHandle(ht, a, b, v) hset(ht, a, b, v, 5) return true end





do
  local lef = LoadEffectHandle
  function LoadEffectHandle(ht, a, b)
    local v = lef(ht, a, b)
    if type(v) == "table" and v.__kind ~= nil and v.__kind ~= "effect" then return nil end
    return v
  end
end


function I2S(i) return string.format("%d", math.tointeger(i) or math.floor(i)) end
function R2S(r) return string.format("%.3f", r) end
function R2SW(r, w, p) return string.format("%" .. w .. "." .. p .. "f", r) end
function S2I(s) if s == nil then return 0 end local n = tonumber(s:match("^%s*(-?%d+)")) return n or 0 end
function S2R(s) if s == nil then return 0.0 end local n = tonumber(s:match("^%s*(-?[%d%.]+)")) return n or 0.0 end
function R2I(r) if r >= 0 then return math.floor(r) else return math.ceil(r) end end
function I2R(i) return i * 1.0 end
function StringLength(s) return s and #s or 0 end
function SubString(s, a, b) if s == nil then return nil end return s:sub(a + 1, b) end
function StringCase(s, up) if s == nil then return nil end if up then return s:upper() end return s:lower() end
function StringHash(s)
  s = s or ""
  local h = 0
  for i = 1, #s do h = (h * 31 + s:byte(i)) & 0xFFFFFFFF end
  if h >= 0x80000000 then h = h - 0x100000000 end
  return h
end
function GetLocalizedString(s) return s end
function GetLocalizedHotkey(s) return 0 end
function UnitId(s) if s == nil or #s ~= 4 then return 0 end return string.unpack(">I4", s) end
function UnitId2String(i) if i == 0 then return "" end return string.pack(">I4", i & 0xFFFFFFFF) end
function AbilityId(s) return 0 end
function AbilityId2String(i) return "" end
function GetObjectName(id) return "obj" end
function GetAbilityName(id) local rec = __slk_raw.ability[string.pack(">I4", id & 0xFFFFFFFF)] return rec and rec.name or "" end
function GetUnitName(u) return u and "unit" or nil end
function GetItemName(i) return "item" end
function GetItemTypeId(i) return i and i.typeid or 0 end
math.randomseed(12345)


local _sorteio = math.random
function GetRandomInt(a, b) if b < a then return a end return _sorteio(a, b) end
function GetRandomReal(a, b) return a + (b - a) * _sorteio() end
function SetRandomSeed(s) end





function __jarray(default)
  return setmetatable({}, { __index = function() return default end })
end





function FourCC(id)
  local n = 0x1000000 * string.byte(id:sub(1, 1)) + 0x10000 * string.byte(id:sub(2, 2))
            + 0x100 * string.byte(id:sub(3, 3)) + string.byte(id:sub(4, 4))
  if n > 0x7FFFFFFF then n = n - 4294967296 end
  return n
end





__MOCK_EPOCA = 1700000000
if type(os) == "table" then
  local _os_time, _os_date = os.time, os.date
  os.time = function(t) if t ~= nil then return _os_time(t) end return __MOCK_EPOCA + math.floor(M.now) end
  os.date = function(f, t) return _os_date(f, t or os.time()) end
end

local WATCHDOG = 20000000
local wd_depth = 0
local function wd_hook()
  error("watchdog: loop longo demais em " .. tostring(debug.traceback("", 2)):sub(1, 1200), 0)
end
function __wd_on()
  debug.sethook(wd_hook, "", WATCHDOG)
end
function __wd_off() debug.sethook() end
function __wd_call(f, ...)
  wd_depth = wd_depth + 1
  __wd_on()
  local ok, e = pcall(f, ...)
  wd_depth = wd_depth - 1
  if wd_depth > 0 then __wd_on() else __wd_off() end
  return ok, e
end
function Sin(x) return math.sin(x) end
function Cos(x) return math.cos(x) end
function Tan(x) return math.tan(x) end
function Atan(x) return math.atan(x) end
function Atan2(y, x) return math.atan(y, x) end
function SquareRoot(x) return math.sqrt(math.max(0, x)) end
function Pow(a, b) return a ^ b end
function Deg2Rad(d) return math.rad(d) end
function Rad2Deg(r) return math.deg(r) end
function MathRound(r) return math.floor(r + 0.5) end
function ModuloInteger(a, b) return math.fmod(a, b) end
function ModuloReal(a, b) return math.fmod(a, b) end





M.nasc = 0
function CreateTimer() local t = newh("timer", { elapsed = 0.0 }) return t end
function TimerStart(t, timeout, periodic, func) if t == nil then return end t.timeout = timeout t.periodic = periodic t.func = func t.due = M.now + timeout t.start = M.now M.timers[t] = true end
function PauseTimer(t) if t then M.timers[t] = nil end end
function ResumeTimer(t) if t and t.func then M.timers[t] = true end end





M.retornos_nulos = 0
function DestroyTimer(t) if t then t.destruido = true end end
function TimerGetElapsed(t) if not t or not t.start then return 0.0 end return M.now - t.start end
function TimerGetRemaining(t) if not t or not t.due then return 0.0 end return math.max(0, t.due - M.now) end
function TimerGetTimeout(t) return t and t.timeout or 0.0 end
__expired = nil










__ctx = nil
M.expirado_fora = 0
M.expirado_fora_sitios = {}
function GetExpiredTimer()
  if __ctx ~= "relogio" then
    M.expirado_fora = M.expirado_fora + 1
    local tb = debug.traceback("", 2)
    local fns = {}
    for nome in tb:gmatch("function '([%w_]+)'") do
      fns[#fns + 1] = nome
      if #fns >= 4 then break end
    end
    local sitio = #fns > 0 and table.concat(fns, " <- ") or tb:sub(1, 300)
    if not M.expirado_fora_sitios[sitio] then
      M.expirado_fora_sitios[sitio] = true
      __logerr("MOTOR_FIEL: GetExpiredTimer() fora do retorno de um relogio (contexto: " .. tostring(__ctx or "carga/cena")
               .. "; o jogo FECHA, jassdoc @bug) em " .. sitio)
    end
    return nil
  end
  return __expired
end







__PERF_ON = false
__PERF_ACC = {}
__PERF_PICOS = {}
__PERF_SEG = {}
__PERF_NPASSO, __PERF_MS = 0, 0
__PERF_PICOS_MAX = 60
__PERF_MIN_ITEM = 0.05
local perf_chave = setmetatable({}, { __mode = "k" })





local function perf_desembrulha(f)
  for _ = 1, 3 do
    local cand, tem_nome = nil, false
    for i = 1, 6 do
      local n, v = debug.getupvalue(f, i)
      if n == nil then break end
      if n == "f" and type(v) == "function" then cand = v end
      if n == "nome" then tem_nome = true end
    end
    if cand == nil or not tem_nome then return f end
    f = cand
  end
  return f
end


local perf_nomes = nil
local function perf_nome(f)
  if perf_nomes == nil then
    perf_nomes = setmetatable({}, { __mode = "k" })
    for k, v in pairs(_G) do if type(v) == "function" and perf_nomes[v] == nil then perf_nomes[v] = k end end
    if __JENV ~= nil then
      for k, v in pairs(__JENV) do if type(v) == "function" then perf_nomes[v] = k end end
    end
  end
  return perf_nomes[f]
end



local function perf_acao_do_gatilho(f)
  for i = 1, 6 do
    local n, v = debug.getupvalue(f, i)
    if n == nil then break end
    if n == "t" and type(v) == "table" and type(v.actions) == "table" and v.actions[1] ~= nil then
      return v.actions[1]
    end
  end
  return nil
end
function __perf_chave_de(f0)
  local k = perf_chave[f0]
  if k ~= nil then return k end
  k = "?"
  if type(f0) == "function" and type(debug) == "table" then
    local ok, f = pcall(perf_desembrulha, f0)
    if not ok then f = f0 end
    local oka, acao = pcall(perf_acao_do_gatilho, f)
    if oka and type(acao) == "function" then
      local okd, f2 = pcall(perf_desembrulha, acao)
      if okd then f = f2 else f = acao end
    end
    local ok2, d = pcall(debug.getinfo, f, "S")
    if ok2 and type(d) == "table" then


      k = tostring(d.short_src) .. ":" .. tostring(d.linedefined)
    end
    local okn, nome = pcall(perf_nome, f)
    if okn and nome ~= nil then k = k .. " <" .. tostring(nome) .. ">" end
  end
  perf_chave[f0] = k
  return k
end
function __perf_conta(chave, dt, t)
  local a = __PERF_ACC[chave]
  if a == nil then a = { ms = 0, n = 0, max = 0, tmax = 0 } __PERF_ACC[chave] = a end
  a.ms = a.ms + dt
  a.n = a.n + 1
  if dt > a.max then a.max = dt a.tmax = t end
end
local function perf_fecha(t0, itens, agora)
  local ms = (__wall() - t0) * 1000
  __PERF_NPASSO = __PERF_NPASSO + 1
  __PERF_MS = __PERF_MS + ms
  local s = math.floor(agora)
  __PERF_SEG[s] = (__PERF_SEG[s] or 0) + ms
  local n = #__PERF_PICOS
  local pior = (n >= __PERF_PICOS_MAX) and __PERF_PICOS[n].ms or -1
  if ms > pior then
    local finos = {}
    for i = 1, #itens, 2 do
      if itens[i + 1] >= __PERF_MIN_ITEM then finos[#finos + 1] = { itens[i], itens[i + 1] } end
    end
    table.sort(finos, function(a, b) return a[2] > b[2] end)
    __PERF_PICOS[n + 1] = { t = agora, ms = ms, itens = finos }
    table.sort(__PERF_PICOS, function(a, b) return a.ms > b.ms end)
    if #__PERF_PICOS > __PERF_PICOS_MAX then __PERF_PICOS[#__PERF_PICOS] = nil end
  end
end



function __mock_entrada_entrega()
  local fila = M.entrada_fila
  M.entrada_fila = {}
  M.entrada_ativa = M.entrada_ativa or {}
  for _, e in ipairs(fila) do
    if e[2] and e[2].typeid ~= 0 then
      local antes = M.entrada_ativa[e[1]]
      M.entrada_ativa[e[1]] = true
      __mock_fire(e[1], e[2], e[3])
      M.entrada_ativa[e[1]] = antes
    end
  end
end
function __mock_advance(seconds, step)
  local target = M.now + seconds
  while M.now < target do
    M.now = M.now + step
    M.passo = (M.passo or 0) + 1
    local perf_t0, perf_itens
    if __PERF_ON then perf_t0 = __wall() perf_itens = {} end
    __mock_deliver_sync()
    if M.entrada_fila and #M.entrada_fila > 0 then __mock_entrada_entrega() end
    if __mock_decay_tick then __mock_decay_tick() end
    local fired = {}
    for t in pairs(M.timers) do if t.due and t.due <= M.now then fired[#fired + 1] = t end end
    table.sort(fired, function(a, b) return a.__seq < b.__seq end)
    for _, t in ipairs(fired) do
      if M.timers[t] then
        if t.periodic then t.due = t.due + t.timeout else M.timers[t] = nil end


        if t.destruido and t.func then M.retornos_nulos = M.retornos_nulos + 1 end
        local pctx = __ctx __ctx = "relogio"
        if t.func and __PERF_ON then
          M.nasc = M.nasc + 1 __expired = (not t.destruido) and t or nil
          local w0 = __wall()
          local ok, e = __wd_call(t.func)
          local dt = (__wall() - w0) * 1000
          local ch = __perf_chave_de(t.func) .. " @" .. string.format("%.2f", t.timeout or -1) .. "s"
          __perf_conta(ch, dt, M.now)
          perf_itens[#perf_itens + 1] = ch
          perf_itens[#perf_itens + 1] = dt
          __expired = nil if not ok then __logerr("timer: " .. tostring(e)) end
        elseif t.func then M.nasc = M.nasc + 1 __expired = (not t.destruido) and t or nil local ok, e = __wd_call(t.func) __expired = nil if not ok then __logerr("timer: " .. tostring(e)) end end

        if t.expira then
          local pe = __trigger_event
          __expired = t __trigger_event = EVENT_GAME_TIMER_EXPIRED
          for _, tg in ipairs(t.expira) do __mock_fire(tg) end
          __trigger_event = pe __expired = nil
        end
        __ctx = pctx
      end
    end
    if __mock_vida_tick then __mock_vida_tick() end
    if __mock_tt_tick then __mock_tt_tick() end
    if __mock_cheat_tick then __mock_cheat_tick() end
    if __mock_chaos_tick then __mock_chaos_tick() end
    if __PERF_ON then perf_fecha(perf_t0, perf_itens, M.now) end
  end
end





__DS_NATIVAS = {
  "CreateUnit", "CreateUnitAtLoc", "CreateUnitByName", "RemoveUnit", "KillUnit", "SetUnitX", "SetUnitY",
  "SetUnitPosition", "SetUnitState", "SetUnitScale", "SetUnitFlyHeight", "SetUnitMoveSpeed", "SetUnitOwner",
  "UnitAddAbility", "UnitRemoveAbility", "SetUnitAbilityLevel", "UnitMakeAbilityPermanent", "SetHeroLevel",
  "AddHeroXP", "SetHeroXP", "ModifyHeroSkillPoints", "SetPlayerState", "SetPlayerHandicapXP", "SetPlayerHandicap",
  "CreateItem", "UnitAddItem", "UnitAddItemToSlotById", "UnitRemoveItem", "RemoveItem", "SetItemCharges",
  "IssueImmediateOrder", "IssueTargetOrder", "IssuePointOrder", "IssueImmediateOrderById", "IssueTargetOrderById",
  "IssuePointOrderById", "PauseUnit", "ShowUnit", "SetUnitInvulnerable", "UnitDamageTarget", "ForceAddPlayer",
  "ForceRemovePlayer", "GetRandomInt", "GetRandomReal", "SetUnitPathing", "SetUnitAnimation", "SelectUnit",
  "CreateFogModifierRect", "FogModifierStart", "CustomDefeatBJ", "RemovePlayer", "SetPlayerAbilityAvailable",
  "TimerStart", "PauseTimer", "ResumeTimer", "DestroyTimer", "EnableTrigger", "DisableTrigger",
  "DestroyTrigger", "TriggerRegisterTimerEvent", "TriggerRegisterTimerEventSingle", "SetPlayerTechResearched",
}

local function ds_arg(v)
  local tv = type(v)
  if tv == "number" then
    if math.type(v) == "integer" then return tostring(v) end
    return string.format("%.4f", v)
  elseif tv == "string" then return v
  elseif tv == "boolean" then return tostring(v)
  elseif tv == "table" then return (v.__kind or "h") .. "#" .. tostring(v.__seq or v.__h)
  elseif tv == "nil" then return "nil"
  end
  return "<" .. tv .. ">"
end

function __ds_wrap()
  for _, n in ipairs(__DS_NATIVAS) do
    local f = rawget(_G, n)
    if type(f) == "function" then
      rawset(_G, n, function(...)
        local a = table.pack(...)
        local r = f(...)
        if __ds_trace then
          local parts = {}
          for i = 1, a.n do parts[i] = ds_arg(a[i]) end
          local linha = n .. "(" .. table.concat(parts, ",") .. ")"
          local d = debug.getinfo(2, "Sl")
          if d and (d.short_src or ""):find("rt_c") then d = debug.getinfo(3, "Sl") end
          if d then linha = linha .. " @" .. tostring(d.currentline) end
          if r ~= nil then linha = linha .. " -> " .. ds_arg(r) end
          __ds_trace[#__ds_trace + 1] = linha
        end
        return r
      end)
    end
  end
end

function __ds_dump()
  if not __ds_trace then return "" end

  local vivos = {}
  for t in pairs(__mock.timers) do vivos[#vivos + 1] = t end
  table.sort(vivos, function(x, y) return x.__seq < y.__seq end)
  __ds_trace[#__ds_trace + 1] = "== temporizadores vivos: " .. #vivos
  for _, t in ipairs(vivos) do
    __ds_trace[#__ds_trace + 1] = string.format("   timer#%d periodico=%s intervalo=%.3f vence=%.3f",
      t.__seq, tostring(t.periodic), t.timeout or -1, t.due or -1)
  end
  return table.concat(__ds_trace, "\n")
end


__trigger = nil
__trigger_unit = nil
__trigger_player = nil
function CreateTrigger() return newh("trigger", { actions = {}, conds = {}, enabled = true, events = {} }) end

function DestroyTrigger(t) if t then t.actions = {} t.conds = {} if M.trig_events then M.trig_events[t] = nil end for _, s in pairs(M.dmg_trigs or {}) do s[t] = nil end end end

function EnableTrigger(t) if t then t.enabled = true end end
function DisableTrigger(t) if t then t.enabled = false end end
function IsTriggerEnabled(t) return t and t.enabled or false end
function TriggerAddAction(t, f) if t then t.actions[#t.actions + 1] = f return newh("triggeraction") end end
function TriggerAddCondition(t, b) if t and b then t.conds[#t.conds + 1] = b return newh("triggercondition") end end
function TriggerRemoveAction(t, a) end
function TriggerRemoveCondition(t, c) end
function TriggerClearActions(t) if t then t.actions = {} end end
function TriggerClearConditions(t) if t then t.conds = {} end end

function Condition(f) return newh("conditionfunc", { fn = f }) end
function Filter(f) return newh("filterfunc", { fn = f }) end
function DestroyBoolExpr(b) end
DestroyCondition, DestroyFilter = DestroyBoolExpr, DestroyBoolExpr
function And(a, b) return newh("boolexpr", { fn = function() return (a.fn == nil or a.fn()) and (b.fn == nil or b.fn()) end }) end
function Or(a, b) return newh("boolexpr", { fn = function() return (a.fn and a.fn()) or (b.fn and b.fn()) end }) end
function Not(a) return newh("boolexpr", { fn = function() return not (a.fn and a.fn()) end }) end
function GetTriggeringTrigger() return __trigger end
function GetTriggerUnit() return __trigger_unit end
__killing_unit = nil
function GetKillingUnit() return __killing_unit end
function GetDyingUnit() return __trigger_unit end



function GetEnteringUnit() return __trigger_unit end
function GetLeavingUnit() return __trigger_unit end
function IsSuspendedXP(u) return u and u.suspended or false end
function SuspendHeroXP(u, f) if u then u.suspended = f end end
function GetHeroXP(u) return u and u.xp or 0 end



function __mock_xp_nivel(n) return (100 * (n - 1) * n) // 2 end
function AddHeroXP(u, xp, show)
  if u == nil then return end
  if u.suspended then return end
  u.xp = (u.xp or 0) + (xp or 0)
  local voltas = 0
  while (u.level or 1) < 400 and u.xp >= __mock_xp_nivel((u.level or 1) + 1) do
    u.level = (u.level or 1) + 1
    u.points = (u.points or 0) + 1
    voltas = voltas + 1
    __mock_unit_event(u, EVENT_PLAYER_HERO_LEVEL)
    if voltas > 500 then break end
  end
end

function SetHeroXP(u, xp, show) if u then u.xp = xp end end
function GetPlayerHandicapXP(p) return p and p.handicapxp or 1.0 end
function SetPlayerHandicapXP(p, v) if p then p.handicapxp = v end end
function GetPlayerTeam(p) if p == nil then return -1 end return p.team or 0 end

function SetPlayerTeam(p, t) if p and p.id < 12 then p.team = t end end
function __mock_kill(u, killer)
  local fired = 0
  local pu, pk, pp = __trigger_unit, __killing_unit, __trigger_player
  __trigger_unit, __killing_unit, __trigger_player = u, killer, u.owner
  local gat = {} for t in pairs(M.trig_events or {}) do gat[#gat + 1] = t end
  table.sort(gat, function(x, y) return x.__seq < y.__seq end)



  local pe = __trigger_event
  u.life = 0

  for _, t in ipairs(gat) do
    for _, ev in ipairs(t.events) do
      if (ev[1] == "playerunit" or ev[1] == "unit") and ev[2] == EVENT_PLAYER_UNIT_DEATH or ev[2] == EVENT_UNIT_DEATH then
        __trigger_event = ev[2]
        if t.enabled and TriggerEvaluate(t) then TriggerExecute(t) end
        fired = fired + 1
        break
      end
    end
  end




  if __MOCK_MORTE_WIDGET then
    for _, t in ipairs(gat) do
      for _, ev in ipairs(t.events) do
        if ev[1] == "death" and ev[2] == u then
          __trigger_event = EVENT_WIDGET_DEATH
          if t.enabled and TriggerEvaluate(t) then TriggerExecute(t) end
          fired = fired + 1
          break
        end
      end
    end
  end
  __trigger_event = pe
  __mock_decay_add(u)
  __trigger_unit, __killing_unit, __trigger_player = pu, pk, pp
  return fired
end





function ReviveHero(u, x, y, eyecandy)
  if type(u) ~= "table" or (u.typeid or 0) == 0 then return false end
  if UnitAlive(u) then return false end
  u.x, u.y = x or u.x, y or u.y
  __mock_unit_event(u, EVENT_PLAYER_HERO_REVIVE_START)
  u.life = u.maxlife or 1.0
  u.__decay = nil
  __mock_unit_event(u, EVENT_PLAYER_HERO_REVIVE_FINISH)
  return true
end
function ReviveHeroLoc(u, l, eyecandy)
  return ReviveHero(u, l and l.x or 0.0, l and l.y or 0.0, eyecandy)
end

function GetTriggerPlayer() return __trigger_player or Player(0) end



function TriggerEvaluate(t)
  if not t then return false end
  local prev = __trigger __trigger = t
  local r = true
  for _, c in ipairs(t.conds) do
    if c.fn then M.nasc = M.nasc + 1 local ok, v = pcall(c.fn) if not ok then __logerr("cond: " .. tostring(v)) v = false end if not v then r = false end end
  end
  __trigger = prev
  return r
end
function TriggerExecute(t)
  if not t then return end


  t.execs = (t.execs or 0) + 1
  local prev = __trigger __trigger = t
  for _, a in ipairs(t.actions) do M.nasc = M.nasc + 1 local ok, e = __wd_call(a) if not ok then __logerr("action: " .. tostring(e)) end end
  __trigger = prev
end
function TriggerExecuteWait(t) TriggerExecute(t) end
function GetTriggerExecCount(t) return t and t.execs or 0 end
function TriggerSyncStart() end
function TriggerSyncReady() end
function TriggerWaitForSound(s, o) end
function TriggerSleepAction(s) end
function PolledWait(s) end
function __mock_fire(t, unit, player)
  if not t then return end
  local pu, pp = __trigger_unit, __trigger_player
  __trigger_unit, __trigger_player = unit, player
  if t.enabled and TriggerEvaluate(t) then TriggerExecute(t) end
  __trigger_unit, __trigger_player = pu, pp
end
local function reg(t, kind, arg, filtro)
  if t then
    t.events[#t.events + 1] = { kind, arg, filtro } M.trig_events = M.trig_events or {} M.trig_events[t] = true

    if (kind == "unit" or kind == "playerunit") and (arg == EVENT_UNIT_DAMAGING or arg == EVENT_UNIT_DAMAGED
        or arg == EVENT_PLAYER_UNIT_DAMAGING or arg == EVENT_PLAYER_UNIT_DAMAGED) then
      local k = (arg == EVENT_UNIT_DAMAGING or arg == EVENT_PLAYER_UNIT_DAMAGING) and EVENT_UNIT_DAMAGING or EVENT_UNIT_DAMAGED
      M.dmg_trigs[k] = M.dmg_trigs[k] or {}
      M.dmg_trigs[k][t] = true
    end

  end
  return newh("event")
end



__mock_order_id = 0
function __mock_unit_removed(u)
  if not u or not M.trig_events then return end
  local gat = {} for t in pairs(M.trig_events) do gat[#gat + 1] = t end
  table.sort(gat, function(x, y) return x.__seq < y.__seq end)

  local pu, pf, po, pp, po2, pe = __trigger_unit, __filter_unit, __mock_order_id, __trigger_player, __ordem_id, __trigger_event
  __trigger_unit, __filter_unit, __mock_order_id, __trigger_player, __ordem_id = u, u, 852056, u.owner, 852056
  __trigger_event = EVENT_PLAYER_UNIT_ISSUED_ORDER
  for _, t in ipairs(gat) do
    for _, ev in ipairs(t.events) do
      if ev[1] == "playerunit" and ev[2] == EVENT_PLAYER_UNIT_ISSUED_ORDER then
        local passa = true
        local f = ev[3]
        if f and f.fn then M.nasc = M.nasc + 1 local ok, v = pcall(f.fn) if not ok then __logerr("order filter: " .. tostring(v)) end passa = (v ~= false and v ~= nil) end
        if passa and t.enabled and TriggerEvaluate(t) then TriggerExecute(t) end
        break
      end
    end
  end
  __trigger_unit, __filter_unit, __mock_order_id, __trigger_player, __ordem_id, __trigger_event = pu, pf, po, pp, po2, pe
end

M.decay = {}
function __mock_decay_tick()
  local q = M.decay
  if #q == 0 or q[1][2] > M.now then return end
  local i = 1
  while i <= #q and q[i][2] <= M.now do
    local u = q[i][1]
    if u.typeid ~= 0 and (u.life or 0) <= 0 then RemoveUnit(u) end
    i = i + 1
  end
  local resto = {}
  for k = i, #q do resto[#resto + 1] = q[k] end
  M.decay = resto
end
function __mock_decay_add(u) if u and not u.hero then M.decay[#M.decay + 1] = { u, M.now + 88.0 } end end


function __mock_unit_event(u, evid, extra)
  if u == nil or evid == nil then return 0 end
  local fired = 0
  local pu, pp, pe = __trigger_unit, __trigger_player, __trigger_event
  local ps, psl = __learned_skill, __learned_skill_level
  __trigger_unit, __trigger_player, __trigger_event = u, u.owner, evid
  if extra then
    __learned_skill = extra.skill or 0
    __learned_skill_level = extra.skilllevel or 0
  end
  local gat = {} for t in pairs(M.trig_events or {}) do gat[#gat + 1] = t end
  table.sort(gat, function(x, y) return x.__seq < y.__seq end)
  for _, t in ipairs(gat) do
    for _, ev in ipairs(t.events) do
      if (ev[1] == "playerunit" or ev[1] == "unit") and ev[2] == evid then
        if t.enabled and TriggerEvaluate(t) then TriggerExecute(t) end
        fired = fired + 1
        break
      end
    end
  end
  __trigger_unit, __trigger_player, __trigger_event = pu, pp, pe
  __learned_skill, __learned_skill_level = ps, psl
  return fired
end

__trigger_event = nil



__attacker = nil
function GetAttacker() return __attacker end
function GetTriggerEventId() return __trigger_event end
function TriggerRegisterTimerEvent(t, timeout, periodic)
  local tm = CreateTimer() TimerStart(tm, timeout, periodic, function() local pe = __trigger_event __trigger_event = EVENT_GAME_TIMER_EXPIRED __mock_fire(t) __trigger_event = pe end) return reg(t, "timer", tm)
end





function TriggerRegisterTimerExpireEvent(t, tm)
  if tm then tm.expira = tm.expira or {} tm.expira[#tm.expira + 1] = t end
  return reg(t, "timerexpire", tm)
end
function TriggerRegisterPlayerUnitEvent(t, p, ev, f) return reg(t, "playerunit", ev, f) end
function TriggerRegisterUnitEvent(t, u, ev) return reg(t, "unit", ev) end
function TriggerRegisterPlayerEvent(t, p, ev) return reg(t, "player", ev) end


function TriggerRegisterPlayerChatEvent(t, p, s, e)
  local h = reg(t, "chat", s, e == true)

  if t then t.events[#t.events][4] = p end
  return h
end
function TriggerRegisterEnterRegion(t, r, f) M.enter_triggers = M.enter_triggers or {} M.enter_triggers[#M.enter_triggers + 1] = { t, f, r } return reg(t, "enter", r) end
function TriggerRegisterLeaveRegion(t, r, f) return reg(t, "leave", r) end
function TriggerRegisterGameEvent(t, e) return reg(t, "game", e) end


function TriggerRegisterVariableEvent(t, v, o, l)
  if t and type(v) == "string" then
    M.var_ev = M.var_ev or {}
    local lista = M.var_ev[v] or {}
    M.var_ev[v] = lista
    lista[#lista + 1] = { t = t, op = type(o) == "table" and o.__h or o, lim = l }
  end
  return reg(t, "var", v)
end







local function var_compara(op, v, lim)
  if op == 0 then return v < lim elseif op == 1 then return v <= lim elseif op == 2 then return v == lim
  elseif op == 3 then return v >= lim elseif op == 4 then return v > lim elseif op == 5 then return v ~= lim end
  return false
end
function __mock_var_escreve(nome, v)
  _G[nome] = v
  local lista = M.var_ev and M.var_ev[nome]
  if lista == nil or type(v) ~= "number" then return end
  for _, e in ipairs(lista) do
    if type(e.lim) == "number" and var_compara(e.op, v, e.lim) then
      local pe = __trigger_event
      __trigger_event = EVENT_GAME_VARIABLE_LIMIT
      __mock_fire(e.t)
      __trigger_event = pe
    end
  end
end
globals = setmetatable({}, {
  __index = function(_, k) return _G[k] end,
  __newindex = function(_, k, v) __mock_var_escreve(k, v) end,
  __call = function(self, f) return f(self) end })
function TriggerRegisterDialogEvent(t, d) return reg(t, "dialog", d) end
function TriggerRegisterDialogButtonEvent(t, b) return reg(t, "button", b) end
function TriggerRegisterPlayerAllianceChange(t, p, a) return reg(t, "ally", a) end
function TriggerRegisterPlayerStateEvent(t, p, s, o, l) return reg(t, "pstate", s) end
function TriggerRegisterUnitStateEvent(t, u, s, o, l) return reg(t, "ustate", s) end
function TriggerRegisterUnitInRange(t, u, r, f) return reg(t, "range", r) end
function TriggerRegisterDeathEvent(t, w) return reg(t, "death", w) end
function TriggerRegisterFilterUnitEvent(t, u, e, f) return reg(t, "filterunit", e) end
function TriggerRegisterTrackableHitEvent(t, tr) return reg(t, "hit", tr) end
function TriggerRegisterTrackableTrackEvent(t, tr) return reg(t, "track", tr) end
function TriggerRegisterGameStateEvent(t, s, o, l) return reg(t, "gstate", s) end
function TriggerRegisterUpgradeCommandEvent(t, id) return reg(t, "upg", id) end
function TriggerRegisterCommandEvent(t, id, o) return reg(t, "cmd", id) end

function BlzTriggerRegisterFrameEvent(t, f, e) local r = reg(t, "frame", e) if t and t.events[#t.events] then t.events[#t.events][3] = f end return r end
function BlzTriggerRegisterPlayerSyncEvent(t, p, prefix, s) M.sync_triggers = M.sync_triggers or {} M.sync_triggers[prefix] = M.sync_triggers[prefix] or {} local lst = M.sync_triggers[prefix] for _, x in ipairs(lst) do if x == t then return reg(t, "sync", prefix) end end table.insert(lst, t) return reg(t, "sync", prefix) end
function BlzTriggerRegisterPlayerKeyEvent(t, p, k, m, d) return reg(t, "key", k) end




__oskey = {}
function ConvertOsKeyType(i)
  local k = math.tointeger(i) or i
  local h = __oskey[k]
  if h == nil then h = newh("oskeytype") h.oskey = k __oskey[k] = h end
  return h
end



function BlzIsLocalClientActive() return true end
__tecla_atual = nil
function BlzGetTriggerPlayerKey() return __tecla_atual end
function BlzGetTriggerPlayerKeyModifiers() return 0 end
function BlzGetTriggerPlayerIsKeyDown() return true end

function __mock_key(key, p)
  local alvo = ConvertOsKeyType(key)
  local pp, pe, pk = __trigger_player, __trigger_event, __tecla_atual
  __trigger_player = p or Player(0)
  __tecla_atual = alvo
  local gat = {} for t in pairs(M.trig_events or {}) do gat[#gat + 1] = t end
  table.sort(gat, function(x, y) return x.__h < y.__h end)
  local n = 0
  for _, t in ipairs(gat) do
    for _, ev in ipairs(t.events) do
      if ev[1] == "key" and ev[2] == alvo then
        __mock_fire(t, nil, __trigger_player)
        n = n + 1
        break
      end
    end
  end
  __trigger_player, __trigger_event, __tecla_atual = pp, pe, pk
  if __ds_trace then __ds_trace[#__ds_trace + 1] = "@tecla " .. tostring(key) .. " por " .. tostring(p and p.id) end
  return n
end

M.pings = {}
function PingMinimapEx(x, y, dur, r, g, b, extra)
  M.pings[#M.pings + 1] = { x = x, y = y, dur = dur, r = r, g = g, b = b }
end
function PingMinimap(x, y, dur) PingMinimapEx(x, y, dur, 255, 0, 0, false) end

__sync_data, __sync_prefix = "", ""
M.sync_queue = {}
function BlzSendSyncData(prefix, data)
  if #data > 255 then __logerr("BlzSendSyncData: dados com " .. #data .. " bytes (" .. prefix .. ")") end
  M.sync_queue[#M.sync_queue + 1] = { prefix, data }
  return true
end
function __mock_deliver_sync()
  local q = M.sync_queue
  if #q == 0 then return end
  M.sync_queue = {}
  for _, item in ipairs(q) do
    local prefix, data = item[1], item[2]
    local ts = M.sync_triggers and M.sync_triggers[prefix]
    if ts then
      local pd, pp = __sync_data, __sync_prefix
      __sync_data, __sync_prefix = data, prefix


      for _, t in ipairs(ts) do __mock_fire(t, nil, Player(__MOCK_LOCAL or 0)) end
      __sync_data, __sync_prefix = pd, pp
    end
  end
end
function BlzGetTriggerSyncData() return __sync_data end
function BlzGetTriggerSyncPrefix() return __sync_prefix end


function ExecuteFunc(name) local f = _G[name] if type(f) == "function" then M.nasc = M.nasc + 1 local ok, e = __wd_call(f) if not ok then __logerr("ExecuteFunc " .. name .. ": " .. tostring(e)) end end end


local NEUTRAL = 24
function CreateUnit(p, id, x, y, face)
  local sid = string.pack(">I4", (id or 0) & 0xFFFFFFFF)

  local u = newh("unit", { owner = p, typeid = id, x = x, y = y, face = face, abil = {}, life = 100.0, mana = 100.0, level = 1, str = 10, agi = 10, int = 10, hero = (sid:sub(1, 1):match("%u") ~= nil), xp = 0, points = ((sid:sub(1, 1):match("%u") ~= nil) and 1 or 0) })

  do
    local rec = __slk_raw and __slk_raw.unit and __slk_raw.unit[sid]
    u.cool = rec and tonumber(rec.cool1) or 1.5
    u.aspd_bonus = 0.0
  end







  do
    local rec = __slk_raw and __slk_raw.unit and __slk_raw.unit[sid]
    if rec and rec.abillist and string.find(rec.abillist, "Aloc", 1, true) then u.abil[1097625443] = 1 end
  end



  if __slk_get then
    local d = tonumber(__slk_get("unit", sid, "def") or "")
    if d then u.armor = d + 0.0 end




    u.classif = __slk_get("unit", sid, "type") or ""
  end
  M.units[u] = true
  if M.enter_triggers then
    for _, e in ipairs(M.enter_triggers) do
      local t, f = e[1], e[2]
      local pu = __filter_unit __filter_unit = u
      local pass = true
      local rg = e[3]
      if rg and rg.rects then
        pass = false
        for _, rc in ipairs(rg.rects) do
          if (u.x or 0) >= rc.minx and (u.x or 0) <= rc.maxx and (u.y or 0) >= rc.miny and (u.y or 0) <= rc.maxy then pass = true end
        end
      end
      if pass and f and f.fn then local ok, v = pcall(f.fn) if not ok then __logerr("enter filter: " .. tostring(v)) end pass = v ~= false end
      __filter_unit = pu







      if pass and __MOCK_ENTRADA_ADIADA then
        M.entrada_ativa = M.entrada_ativa or {}
        if M.entrada_ativa[t] then
          M.entrada_fila = M.entrada_fila or {}
          M.entrada_fila[#M.entrada_fila + 1] = { t, u, p }
        else
          M.entrada_ativa[t] = true
          __mock_fire(t, u, p)
          M.entrada_ativa[t] = nil
        end
      elseif pass then __mock_fire(t, u, p) end
    end
  end
  return u
end
CreateUnitByName = function(p, name, x, y, face) return CreateUnit(p, 1748908148, x, y, face) end
function CreateUnitAtLoc(p, id, l, f) return CreateUnit(p, id, l and l.x or 0, l and l.y or 0, f) end
function RemoveUnit(u) if u and u.typeid ~= 0 then M.units[u] = nil u.typeid = 0 u.abil = {} __mock_unit_removed(u) end end
function KillUnit(u) if u then u.life = 0 __mock_decay_add(u) end end
function ShowUnit(u, f) end
function GetUnitTypeId(u) return u and u.typeid or 0 end


function SetUnitUserData(u, v) if u then u.userdata = v end end
function GetUnitUserData(u) return u and u.userdata or 0 end
function GetOwningPlayer(u) return u and u.owner or nil end
function GetUnitX(u) return u and u.x or 0.0 end
function GetUnitY(u) return u and u.y or 0.0 end
function SetUnitX(u, x) if u then u.x = x end end
function SetUnitY(u, y) if u then u.y = y end end
function SetUnitPosition(u, x, y) if u then u.x = x u.y = y end end
function SetUnitPositionLoc(u, l) if u and l then u.x = l.x u.y = l.y end end


function GetUnitLoc(u) return newh("location", { x = GetUnitX(u), y = GetUnitY(u) }) end
function GetUnitState(u, s)
  if not u then return 0.0 end
  if s == UNIT_STATE_LIFE then return u.life or 0.0 end
  if s == UNIT_STATE_MAX_LIFE then return u.maxlife or u.life or 0.0 end
  if s == UNIT_STATE_MANA then return u.mana or 0.0 end
  return u.maxmana or u.mana or 0.0
end

function SetUnitState(u, s, v)
  if not u then return end
  if s == UNIT_STATE_LIFE then u.life = v
  elseif s == UNIT_STATE_MANA then u.mana = v end
end
function BlzSetUnitMaxHP(u, v) if u then u.maxlife = v + 0.0 if (u.life or 0) > v then u.life = v + 0.0 end end end
function BlzGetUnitMaxHP(u) return u and math.floor(u.maxlife or u.life or 0) or 0 end
function BlzSetUnitMaxMana(u, v) if u then u.maxmana = v + 0.0 if (u.mana or 0) > v then u.mana = v + 0.0 end end end
function BlzGetUnitMaxMana(u) return u and math.floor(u.maxmana or u.mana or 0) or 0 end
function GetWidgetLife(w) return w and w.life or 0.0 end

function UnitAlive(u) return u ~= nil and (u.typeid or 0) ~= 0 and (u.life or 0.0) > 0.405 end

function SetWidgetLife(w, v) if w then w.life = v end end
function GetUnitFlyHeight(u) return 0.0 end
function GetUnitDefaultFlyHeight(u) return 0.0 end
function SetUnitFlyHeight(u, h, r) end
function GetUnitFacing(u) return u and u.face or 0.0 end
function SetUnitFacing(u, f) if u then u.face = f end end
function GetUnitMoveSpeed(u) return 270.0 end
function GetUnitDefaultMoveSpeed(u) return 270.0 end
function SetUnitMoveSpeed(u, s) end


function GetUnitLevel(u)
  if not u then return 0 end
  if u.hero then return u.level or 1 end
  local rec = __slk_raw.unit[string.pack(">I4", (u.typeid or 0) & 0xFFFFFFFF)]
  return rec and tonumber(rec.level) or (u.level or 1)
end

function GetHeroLevel(u) return u and u.level or 0 end
function SetHeroLevel(u, l, s) if u then u.level = l end end




function __mock_verde(u, campo)
  local t = 0
  if not u or not u.abilh or not campo then return 0 end
  for id, a in pairs(u.abilh) do
    if u.abil[id] and a.fields and type(a.fields[campo]) == "number" then t = t + a.fields[campo] end
  end
  return t
end
function GetHeroStr(u, b) if not u then return 0 end return (u.str or 0) + (b and __mock_verde(u, ABILITY_ILF_STRENGTH_BONUS_ISTR) or 0) end
function GetHeroAgi(u, b) if not u then return 0 end return (u.agi or 0) + (b and __mock_verde(u, ABILITY_ILF_AGILITY_BONUS) or 0) end
function GetHeroInt(u, b) if not u then return 0 end return (u.int or 0) + (b and __mock_verde(u, ABILITY_ILF_INTELLIGENCE_BONUS) or 0) end
function SetHeroStr(u, v, p) if u then u.str = v end end
function SetHeroAgi(u, v, p) if u then u.agi = v end end
function SetHeroInt(u, v, p) if u then u.int = v end end






__abil_niveis = {}
__abil_bloqueada = {}
__learned_skill = 0
__learned_skill_level = 0
function __mock_niveis_abil(id)
  local n = __abil_niveis[id]
  if n == nil then
    local rec = __slk_raw.ability and __slk_raw.ability[string.pack(">I4", (id or 0) & 0xFFFFFFFF)]
    n = (rec and tonumber(rec.levels)) or 1
    __abil_niveis[id] = n
  end
  return n
end
function __mock_abil_bloqueada(p, id)
  local t = __abil_bloqueada[p]
  return t ~= nil and t[id] == true
end
function GetLearnedSkill() return __learned_skill end
function GetLearnedSkillLevel() return __learned_skill_level end
function GetHeroSkillPoints(u) return (u and u.points) or 0 end
function UnitModifySkillPoints(u, n)
  if u == nil then return false end
  u.points = math.max(0, (u.points or 0) + (n or 0))
  return true
end
function ModifyHeroSkillPoints(u, method, n)
  if u == nil then return false end
  n = n or 0
  if method == bj_MODIFYMETHOD_SUB then n = -n
  elseif method == bj_MODIFYMETHOD_SET then u.points = math.max(0, n) return true end
  u.points = math.max(0, (u.points or 0) + n)
  return true
end
function SelectHeroSkill(u, id)
  if u == nil or id == nil then return end
  if (u.points or 0) <= 0 then return end
  if __mock_abil_bloqueada(u.owner, id) then return end
  local nivel = u.abil[id] or 0
  if nivel >= __mock_niveis_abil(id) then return end
  u.abil[id] = nivel + 1
  u.points = u.points - 1
  __mock_unit_event(u, EVENT_PLAYER_HERO_SKILL, { skill = id, skilllevel = nivel + 1 })
end


function IsUnitType(u, t) if not u then return false end if t == UNIT_TYPE_DEAD then return u.life <= 0 end if t == UNIT_TYPE_HERO then return u.hero == true end if t == UNIT_TYPE_GIANT then return u.classif ~= nil and string.find(u.classif, "giant", 1, true) ~= nil end return false end
function IsUnitIllusion(u) return false end
function IsUnitVisible(u, p) return true end





__MOCK_VISAO = 1800.0
function IsVisibleToPlayer(x, y, p)
  if p == nil then return true end
  if __mock_cheat_on and __mock_cheat_on(p, "vision") then return true end
  local pid = p.id or 0
  for u in pairs(M.units) do
    if u.typeid ~= 0 and u.owner ~= nil then
      local oid = u.owner.id or 0
      if oid == pid or (pid < 8 and oid < 8) then
        local dx, dy = (u.x or 0) - x, (u.y or 0) - y
        if dx * dx + dy * dy <= __MOCK_VISAO * __MOCK_VISAO then return true end
      end
    end
  end
  return false
end









function IsUnitInRangeXY(u, x, y, r)
  if u == nil or x == nil or y == nil or r == nil then return false end
  local dx, dy = u.x - x, u.y - y
  return (dx * dx + dy * dy) <= (r * r)
end

function IsUnitInGroup(u, g) return g and g.set and g.set[u] == true end
function IsUnitSelected(u, p) return false end


function IsUnitHidden(u) return false end




function IsUnitPaused(u) return u ~= nil and u.pausado == true end
function BlzIsUnitInvulnerable(u) return u ~= nil and u.invul == true end
function SetUnitInvulnerable(u, b)
  if not u then return end
  u.invul = (b == true)
  if u.invul then u.abil[1098282348] = 1 else u.abil[1098282348] = nil end
end

function IsUnitInvisible(u, p) return false end
function IsUnitFogged(u, p) return false end
function IsUnitMasked(u, p) return false end
function IsUnitDetected(u, p) return false end
function IsUnitIdType(id, t) return false end
function IsUnitRace(u, r) return false end







__mock_abil_rejeitadas = {}
local function __mock_abil_rec(id)
  local tab = __slk_raw and __slk_raw.ability
  if tab == nil or next(tab) == nil then return nil, true end
  return tab[string.pack(">I4", (id or 0) & 0xFFFFFFFF)], false
end






local function __mock_abil_lista(sid)
  local rec = __slk_raw and __slk_raw.unit and __slk_raw.unit[sid]
  local s = rec and rec.abillist or ""
  local l = {}
  for c in string.gmatch(s or "", "[^,]+") do
    if #c == 4 then l[#l + 1] = string.unpack(">I4", c) end
  end
  return l
end




function __mock_chaos(u, alvo)
  if u == nil or alvo == nil or #alvo ~= 4 then return false end
  local novo = string.unpack(">I4", alvo)
  local velho = string.pack(">I4", (u.typeid or 0) & 0xFFFFFFFF)
  local rec = __slk_raw and __slk_raw.unit and __slk_raw.unit[alvo]
  if rec == nil then return false end
  local rv = __slk_raw.unit[velho]
  local tira = {}
  for a in pairs(u.abil) do if not (u.__perm and u.__perm[a]) then tira[#tira + 1] = a end end
  table.sort(tira)
  for _, a in ipairs(tira) do UnitRemoveAbility(u, a) end
  u.invul = false
  u.typeid = novo
  for _, a in ipairs(__mock_abil_lista(alvo)) do UnitAddAbility(u, a) end
  local hn, hv = tonumber(rec.hp or ""), tonumber(rv and rv.hp or "")
  if hn and hv then
    local m0 = u.maxlife or u.life or 0.0
    u.maxlife = m0 + (hn - hv)
    u.life = (u.life or 0.0) + (u.maxlife - m0)
  elseif hn and hn > 0 then
    u.maxlife = hn + 0.0
    if (u.life or 0) > u.maxlife then u.life = u.maxlife end
  end
  local mnn, mnv = tonumber(rec.manan or ""), tonumber(rv and rv.manan or "")
  if mnn and mnv then
    local m0 = u.maxmana or 0.0
    u.maxmana = m0 + (mnn - mnv)
    u.mana = (u.mana or 0.0) + (u.maxmana - m0)
  elseif mnn and mnn > 0 then
    u.maxmana = mnn + 0.0
    if (u.mana or 0) > u.maxmana then u.mana = u.maxmana end
  end
  u.cool = tonumber(rec.cool1) or u.cool
  local d = tonumber(rec.def or "")
  if d then u.armor = d + 0.0 end
  return true
end




__mock_chaos_fila = {}
function __mock_chaos_tick()
  if #__mock_chaos_fila == 0 then return end
  local fica = {}
  local fila = __mock_chaos_fila
  __mock_chaos_fila = fica
  for _, u in ipairs(fila) do
    local c = u.__chaos
    if c == nil or (u.typeid or 0) == 0 then

    elseif c.passo >= (M.passo or 0) or u.pausado or (u.life or 0.0) <= 0.405 then
      fica[#fica + 1] = u
    else
      u.__chaos = nil
      __mock_chaos(u, c.alvo)
    end
  end
end

function UnitAddAbility(u, id)
  if not u then return false end
  if u.abil[id] then return false end
  local rec, semtabela = __mock_abil_rec(id)
  if rec == nil and not semtabela then
    local sid = string.pack(">I4", (id or 0) & 0xFFFFFFFF)
    __mock_abil_rejeitadas[sid] = (__mock_abil_rejeitadas[sid] or 0) + 1
    return false
  end
  u.abil[id] = 1
  u.aspd_own_tick = nil


  if rec and rec.code == "Acha" and rec.unitid1 then
    if u.__chaos == nil then __mock_chaos_fila[#__mock_chaos_fila + 1] = u end
    u.__chaos = { id = id, alvo = rec.unitid1, passo = M.passo or 0 }
  end
  return true
end
function UnitRemoveAbility(u, id)
  if not u or not u.abil[id] then return false end
  if u.__chaos and u.__chaos.id == id then u.__chaos = nil end
  u.abil[id] = nil
  u.aspd_own_tick = nil
  return true
end
function BlzGetUnitAttackCooldown(u, w) if not u then return 0.0 end return (u.cool or 0.0) + 0.0 end
function BlzSetUnitAttackCooldown(u, v, w) if u then u.cool = (tonumber(v) or 0.0) + 0.0 end end
















__MOCK_ASPD_MOTOR = nil
__MOCK_ASPD_BUFFS = nil
__mock_aura_fontes = nil
__mock_aura_tick = nil

function __mock_aspd_tab()
  if __MOCK_ASPD_MOTOR ~= nil then return __MOCK_ASPD_MOTOR, __MOCK_ASPD_BUFFS end
  local t, b = {}, {}
  local raw = __slk_raw and __slk_raw.ability
  if raw == nil or next(raw) == nil then return t, b end
  for sid, rec in pairs(raw) do
    local code = tostring(rec.code or "")
    local letra = nil
    if code == "AIas" or code == "AOae" then letra = "a" elseif code == "Absk" then letra = "b" end
    if letra ~= nil and #sid == 4 then
      local val, maior = {}, 0.0
      for lv = 1, 6 do
        local v = tonumber(rec["data" .. letra .. lv])
        if v ~= nil and v > 0 then val[lv] = v if v > maior then maior = v end end
      end
      if maior > 0 then
        local id = string.unpack(">I4", sid)
        local bid = rec.buffid1
        local chave = -id
        if bid ~= nil and #tostring(bid) == 4 then chave = string.unpack(">I4", tostring(bid)) end
        local alvos = tostring(rec.targs1 or "")
        local area = tonumber(rec.area1) or 0
        local aura = nil
        if code == "AOae" and area > 0
           and (string.find(alvos, "friend", 1, true) or string.find(alvos, "ally", 1, true)) then
          aura = area
          if (b[chave] or 0) < maior then b[chave] = maior end
        end
        t[id] = { chave = chave, val = val, maior = maior, aura = aura,
                  buff = (chave > 0) and chave or nil }
      end
    end
  end
  __MOCK_ASPD_MOTOR, __MOCK_ASPD_BUFFS = t, b
  return t, b
end



function __mock_aspd_proprias(u)
  local tab = __mock_aspd_tab()
  if u.aspd_own ~= nil and u.aspd_own_tick == M.now then return u.aspd_own end
  local saida = {}
  for id, lv in pairs(u.abil or {}) do if tab[id] then saida[id] = lv or 1 end end
  local rec = __slk_raw and __slk_raw.unit and __slk_raw.unit[string.pack(">I4", (u.typeid or 0) & 0xFFFFFFFF)]
  local listas = rec and ((rec.abillist or "") .. "," .. (rec.heroabillist or "")) or ""
  for s = 0, 5 do
    local it = u.inv and u.inv[s]
    if it ~= nil and it.typeid ~= 0 and it.dono == u then
      local ir = __slk_raw and __slk_raw.item and __slk_raw.item[string.pack(">I4", it.typeid & 0xFFFFFFFF)]
      listas = listas .. "," .. tostring(ir and ir.abillist or "")
    end
  end
  for cod in string.gmatch(listas, "[^,]+") do
    cod = cod:match("^%s*(.-)%s*$")
    if #cod == 4 then
      local id = string.unpack(">I4", cod)
      if tab[id] and saida[id] == nil then saida[id] = 1 end
    end
  end
  u.aspd_own, u.aspd_own_tick = saida, M.now
  return saida
end


function __mock_aura_fontes_lista()
  if __mock_aura_tick == M.now and __mock_aura_fontes ~= nil then return __mock_aura_fontes end
  local tab = __mock_aspd_tab()
  local out = {}
  if next(tab) ~= nil then
    for s in pairs(M.units) do
      if s.typeid ~= 0 then
        for id in pairs(__mock_aspd_proprias(s)) do
          local e = tab[id]
          if e ~= nil and e.aura ~= nil and e.buff ~= nil then
            out[#out + 1] = { u = s, alcance = e.aura, buff = e.buff, val = e.maior }
          end
        end
      end
    end
  end
  __mock_aura_fontes, __mock_aura_tick = out, M.now
  return out
end



function __mock_aura_buffs(u)
  if u.aura_tick == M.now and u.aura_buffs ~= nil then return u.aura_buffs end
  local out = {}
  for _, f in ipairs(__mock_aura_fontes_lista()) do
    local s = f.u
    local amigo = (s == u) or (s.owner == u.owner)
    if not amigo and s.owner ~= nil and u.owner ~= nil then
      amigo = (GetPlayerController(s.owner) == GetPlayerController(u.owner))
    end
    if amigo then
      local dx, dy = (s.x or 0) - (u.x or 0), (s.y or 0) - (u.y or 0)
      if dx * dx + dy * dy <= f.alcance * f.alcance and (out[f.buff] or 0) < f.val then
        out[f.buff] = f.val
      end
    end
  end
  u.aura_buffs, u.aura_tick = out, M.now
  return out
end


function __mock_aspd_engine(u)
  if u == nil or u.typeid == 0 then return 0.0 end
  local tab = __mock_aspd_tab()
  local melhor = {}
  for id, lv in pairs(__mock_aspd_proprias(u)) do
    local e = tab[id]
    local v = e.val[lv] or e.maior
    if (melhor[e.chave] or 0) < v then melhor[e.chave] = v end
  end
  for b, v in pairs(__mock_aura_buffs(u)) do
    if (melhor[b] or 0) < v then melhor[b] = v end
  end
  local soma = (u.aspd_bonus or 0.0)
  for _, v in pairs(melhor) do soma = soma + v end
  return soma
end

function __mock_attack_interval(u)
  if not u then return 0.0 end
  local f = 1.0 + __mock_aspd_engine(u)
  if f < 0.2 then f = 0.2 elseif f > 5.0 then f = 5.0 end
  return (u.cool or 0.0) / f
end




function __mock_auto_ataca(u, alvo, n)
  local t = {}
  for _ = 1, (n or 10) do
    local iv = __mock_attack_interval(u)
    if iv <= 0 then break end
    __mock_advance(iv, iv)
    local pa = __attacker
    __attacker = u
    __mock_unit_event(alvo, EVENT_PLAYER_UNIT_ATTACKED)
    __attacker = pa
    __mock_damage(u, alvo, 1.0, true)
    t[#t + 1] = iv
  end
  return t
end

function GetUnitAbilityLevel(u, id)
  if not u then return 0 end
  local lv = u.abil[id]
  if lv then return lv end



  local tab, buffs = __mock_aspd_tab()
  if tab[id] ~= nil then
    if __mock_aspd_proprias(u)[id] ~= nil then return 1 end
  elseif buffs[id] ~= nil then
    if __mock_aura_buffs(u)[id] ~= nil then return 1 end
  end
  return 0
end
function SetUnitAbilityLevel(u, id, l) if u and u.abil[id] then u.abil[id] = l u.aspd_own_tick = nil end return l end
function IncUnitAbilityLevel(u, id) if u and u.abil[id] then u.abil[id] = u.abil[id] + 1 u.aspd_own_tick = nil return u.abil[id] end return 0 end
function DecUnitAbilityLevel(u, id) if u and u.abil[id] then u.abil[id] = u.abil[id] - 1 u.aspd_own_tick = nil return u.abil[id] end return 0 end

function UnitMakeAbilityPermanent(u, p, id)
  if u then u.__perm = u.__perm or {} u.__perm[id] = (p == true) or nil end
  return true
end

function SetPlayerAbilityAvailable(p, id, a)
  if p == nil or id == nil then return end
  local t = __abil_bloqueada[p]
  if t == nil then t = {} __abil_bloqueada[p] = t end
  t[id] = (a == false) or nil
end


function BlzGetUnitAbility(u, id) if not u or not u.abil[id] then return nil end u.abilh = u.abilh or {} local a = u.abilh[id] if not a then a = newh("ability", { id = id, fields = {} }) u.abilh[id] = a end return a end
function BlzSetAbilityIntegerLevelField(a, f, l, v) if a then a.fields[f] = v end return true end
function BlzSetAbilityRealLevelField(a, f, l, v) if a then a.fields[f] = v end return true end









__ABIL_CAMPO_SLK = {
  [1633903726] = "cool",
  [1633902963] = "cast",
  [1633973618] = "dur",
  [1634231413] = "herodur",
  [1633776229] = "area",
  [1634885998] = "rng",
  [1634558835] = "cost",
}
function __abil_campo_slk(a, f, l)
  if a == nil or a.id == nil then return nil end
  local nome = __ABIL_CAMPO_SLK[(type(f) == "table" and f.__h) or f]
  if nome == nil or __slk_get == nil then return nil end
  local n = (l or 0) + 1
  while n >= 1 do
    local v = __slk_get("ability", a.id, nome .. tostring(n))
    if v ~= nil and v ~= "" then return tonumber(v) end
    n = n - 1
  end
  return nil
end
function BlzGetAbilityIntegerLevelField(a, f, l)
  if a == nil then return 0 end
  if a.fields[f] ~= nil then return a.fields[f] end
  local v = __abil_campo_slk(a, f, l)
  return v and math.floor(v) or 0
end
function BlzGetAbilityRealLevelField(a, f, l)
  if a == nil then return 0.0 end
  if a.fields[f] ~= nil then return a.fields[f] end
  return __abil_campo_slk(a, f, l) or 0.0
end











__dmg_log = {}
__dmg_pipeline = false
__dmg_ev = nil
__dmg_depth = 0
M.dmg_trigs = {}
local function dmg_fire(evkind, ev)
  local gat = {}
  for t in pairs(M.dmg_trigs[evkind] or {}) do if t.enabled ~= false then gat[#gat + 1] = t end end
  table.sort(gat, function(x, y) return x.__h < y.__h end)
  local pe = __trigger_event
  __trigger_event = evkind
  for _, t in ipairs(gat) do __mock_fire(t, ev.tgt, ev.tgt.owner) end
  __trigger_event = pe
end
function UnitDamageTarget(u, t, d, a, r, at, dt, wt)
  if t == nil or t.typeid == 0 then return false end
  local rec = { src = u, tgt = t, amount = d, at = at, dt = dt, wt = wt, attack = (a and true or false),
                t = M.now, depth = __dmg_depth }
  __dmg_log[#__dmg_log + 1] = rec




  if t.invul or (__mock_cheat_on and __mock_cheat_on(t.owner, "god")) then
    rec.final, rec.liquido, rec.fator = 0.0, 0.0, 0.0
    return true
  end
  if u ~= nil and __mock_cheat_on and __mock_cheat_on(u.owner, "god") then
    rec.final, rec.liquido, rec.fator = d, t.life or 0.0, 1.0
    t.life = 0.0
    __mock_decay_add(t)
    return true
  end



  if not __dmg_pipeline and t.abil and t.abil[1097625443] then
    local fator = __mock_mitigacao(t, at, dt)
    rec.fator, rec.final, rec.liquido = fator, d, d * fator
    rec.vida_antes = t.life
    t.life = (t.life or 0) - d * fator
    rec.vida_depois = t.life
    return true
  end

  if not __dmg_pipeline then return true end
  local ev = { src = u, tgt = t, amount = d, at = at, dt = dt, wt = wt, attack = rec.attack }
  local pev = __dmg_ev
  __dmg_ev = ev
  __dmg_depth = __dmg_depth + 1
  dmg_fire(EVENT_UNIT_DAMAGING, ev)
  rec.final = ev.amount


  local fator = __mock_mitigacao(t, at, dt)
  rec.fator = fator
  ev.amount = ev.amount * fator
  dmg_fire(EVENT_UNIT_DAMAGED, ev)
  rec.liquido = ev.amount
  rec.vida_antes = t.life
  if ev.amount > 0 then t.life = (t.life or 0) - ev.amount end
  rec.vida_depois = t.life
  __dmg_depth = __dmg_depth - 1
  __dmg_ev = pev
  return true
end









__MOCK_DEFESA = 0.02
__MOCK_NORMAL_IGNORA_ARMADURA = false
function __mock_mitigacao(t, at, dt)
  if t == nil then return 1.0 end
  if dt == DAMAGE_TYPE_UNIVERSAL then return 1.0 end
  if at == ATTACK_TYPE_NORMAL and __MOCK_NORMAL_IGNORA_ARMADURA then return 1.0 end
  local a = t.armor or 0.0
  if a >= 0.0 then return 1.0 / (1.0 + __MOCK_DEFESA * a) end
  return 2.0 - (1.0 - __MOCK_DEFESA) ^ (-a)
end
function BlzGetUnitArmor(u) if u == nil then return 0.0 end return u.armor or 0.0 end
function BlzSetUnitArmor(u, v) if u then u.armor = v + 0.0 end end










__mock_cheats = {}
function __mock_cheat_on(p, qual)
  if p == nil then return false end
  local t = __mock_cheats[p.id or -1]
  return t ~= nil and t[qual] == true
end

function __mock_cheat(codigo, pid, n)
  local c = string.lower(tostring(codigo))
  local p = Player(pid or 0)
  local t = __mock_cheats[pid or 0]
  if t == nil then t = {} __mock_cheats[pid or 0] = t end
  n = tonumber(n) or 500
  if c == "whosyourdaddy" then
    t.god = true

    for u in pairs(M.units) do if u.owner == p then u.invul = true end end
    return "whosyourdaddy ligado para o slot " .. tostring(pid)
  elseif c == "thereisnospoon" then
    t.mana = true
    return "thereisnospoon ligado para o slot " .. tostring(pid)
  elseif c == "thedudeabides" then
    t.cooldown = true
    return "thedudeabides ligado para o slot " .. tostring(pid)
  elseif c == "iseedeadpeople" then
    t.vision = true
    return "iseedeadpeople ligado para o slot " .. tostring(pid)
  elseif c == "greedisgood" then
    __mock_recurso(p, PLAYER_STATE_RESOURCE_GOLD, n)
    __mock_recurso(p, PLAYER_STATE_RESOURCE_LUMBER, n)
    return "greedisgood " .. n .. " no slot " .. tostring(pid)
  elseif c == "keysersoze" then
    __mock_recurso(p, PLAYER_STATE_RESOURCE_GOLD, n)
    return "keysersoze " .. n .. " no slot " .. tostring(pid)
  elseif c == "leafittome" then
    __mock_recurso(p, PLAYER_STATE_RESOURCE_LUMBER, n)
    return "leafittome " .. n .. " no slot " .. tostring(pid)
  end
  return "codigo desconhecido: " .. tostring(codigo)
end

function __mock_cheat_tick()
  if next(__mock_cheats) == nil then return end
  for pid, t in pairs(__mock_cheats) do
    if t.mana or t.god then
      local p = Player(pid)
      for u in pairs(M.units) do
        if u.owner == p and u.typeid ~= 0 then
          if t.mana then u.mana = u.maxmana or u.mana or 0.0 end
          if t.god then u.invul = true end
        end
      end
    end
  end
end

function GetEventDamage() return __dmg_ev and __dmg_ev.amount or 0.0 end
function BlzSetEventDamage(v) if __dmg_ev then __dmg_ev.amount = v end end
function GetEventDamageSource() return __dmg_ev and __dmg_ev.src or nil end
function BlzGetEventDamageTarget() return __dmg_ev and __dmg_ev.tgt or nil end
function BlzGetEventIsAttack() return __dmg_ev and __dmg_ev.attack or false end
function BlzGetEventAttackType() return __dmg_ev and __dmg_ev.at or ATTACK_TYPE_NORMAL end
function BlzGetEventDamageType() return __dmg_ev and __dmg_ev.dt or DAMAGE_TYPE_NORMAL end
function BlzGetEventWeaponType() return __dmg_ev and __dmg_ev.wt or WEAPON_TYPE_WHOKNOWS end
function BlzSetEventAttackType(v) if __dmg_ev then __dmg_ev.at = v end return true end
function BlzSetEventDamageType(v) if __dmg_ev then __dmg_ev.dt = v end return true end
function BlzSetEventWeaponType(v) if __dmg_ev then __dmg_ev.wt = v end return true end

function UnitDamagePoint(u, d, r, x, y, dmg, a, ra, at, dt, wt) return true end
function CreateGroup() return newh("group", { set = {}, list = {} }) end
function DestroyGroup(g) end
function GroupClear(g) if g then g.set = {} g.list = {} end end
function GroupAddUnit(g, u) if g and u and not g.set[u] then g.set[u] = true g.list[#g.list + 1] = u return true end return false end
function GroupRemoveUnit(g, u) if g and u and g.set[u] then g.set[u] = nil for i, x in ipairs(g.list) do if x == u then table.remove(g.list, i) break end end return true end return false end
function FirstOfGroup(g) return g and g.list[1] or nil end
__filter_unit = nil
__enum_unit = nil
function GetFilterUnit() return __filter_unit end
function GetEnumUnit() return __enum_unit end

function ForGroup(g, f) if not g then return end for _, u in ipairs(g.list) do if u.typeid ~= 0 then M.nasc = M.nasc + 1 local p = __enum_unit __enum_unit = u local ok, e = pcall(f) __enum_unit = p if not ok then __logerr("ForGroup: " .. tostring(e)) end end end end
function BlzGroupAddGroupFast(s, d) local n = 0 if s and d then for _, u in ipairs(s.list) do if u.typeid ~= 0 then GroupAddUnit(d, u) n = n + 1 end end end return n end
local function enum_units(g, pred, f)
  if not g then return end
  g.set = {} g.list = {}


  local todas = {}
  for u in pairs(M.units) do todas[#todas + 1] = u end
  table.sort(todas, function(x, y) return x.__seq < y.__seq end)
  for _, u in ipairs(todas) do
    if u.typeid ~= 0 and pred(u) and not (M.vida_temporizada and u.abil[1097625443]) then
      local pass = true
      if f and f.fn then M.nasc = M.nasc + 1 local pu = __filter_unit __filter_unit = u local ok, v = pcall(f.fn) __filter_unit = pu if not ok then __logerr("enum filter: " .. tostring(v)) end pass = (v ~= false) end
      if pass then g.set[u] = true g.list[#g.list + 1] = u end
    end
  end
end
function GroupEnumUnitsInRange(g, x, y, r, f) enum_units(g, function(u) return (u.x - x) ^ 2 + (u.y - y) ^ 2 <= r * r end, f) end



function GroupEnumUnitsInRect(g, r, f)
  if r == nil or r.minx == nil then enum_units(g, function(u) return true end, f) return end
  enum_units(g, function(u) return (u.x or 0) >= r.minx and (u.x or 0) <= r.maxx and (u.y or 0) >= r.miny and (u.y or 0) <= r.maxy end, f)
end
function GroupEnumUnitsOfPlayer(g, p, f) enum_units(g, function(u) return u.owner == p end, f) end
function GroupEnumUnitsOfType(g, n, f) end
function GroupEnumUnitsSelected(g, p, f) end
function GroupEnumUnitsInRangeOfLoc(g, l, r, f) end
function BlzGroupGetSize(g) return g and #g.list or 0 end
function BlzGroupUnitAt(g, i) return g and g.list[i + 1] or nil end
function CreateForce() return newh("force", { list = {} }) end
function DestroyForce(f) end

function ForceAddPlayer(f, p)
  if not f then return end
  for _, q in ipairs(f.list) do if q == p then return end end
  f.list[#f.list + 1] = p
end
function ForceRemovePlayer(f, p)
  if not f then return end
  for i = 1, #f.list do if f.list[i] == p then table.remove(f.list, i) return end end
end

function ForceClear(f) if f then f.list = {} end end
function ForceEnumPlayers(f, b) if f then f.list = {} for i = 0, 27 do f.list[#f.list + 1] = Player(i) end end end
__enum_player = nil
function GetEnumPlayer() return __enum_player end
function ForForce(f, fn) if not f then return end for _, p in ipairs(f.list) do M.nasc = M.nasc + 1 local q = __enum_player __enum_player = p local ok, e = pcall(fn) __enum_player = q if not ok then __logerr("ForForce: " .. tostring(e)) end end end
function Location(x, y) return newh("location", { x = x, y = y }) end
function RemoveLocation(l) end
function MoveLocation(l, x, y) if l then l.x = x l.y = y end end
function GetLocationX(l) return l and l.x or 0.0 end
function GetLocationY(l) return l and l.y or 0.0 end








__TERRENO = nil
__MOCK_TERRENO_PLANO = false
function __terreno_z(x, y)
  local t = __TERRENO
  if t == nil or __MOCK_TERRENO_PLANO then return 0.0 end
  local passo = t.passo * 128.0
  local fx = ((x or 0.0) - t.offx) / passo
  local fy = ((y or 0.0) - t.offy) / passo
  local i, j = math.floor(fx), math.floor(fy)
  local dx, dy = fx - i, fy - j
  if i < 0 then i, dx = 0, 0.0 elseif i >= t.largura - 1 then i, dx = t.largura - 2, 1.0 end
  if j < 0 then j, dy = 0, 0.0 elseif j >= t.altura - 1 then j, dy = t.altura - 2, 1.0 end
  local a = t.z[j + 1][i + 1]
  local b = t.z[j + 1][i + 2]
  local c = t.z[j + 2][i + 1]
  local d = t.z[j + 2][i + 2]
  return (a * (1 - dx) + b * dx) * (1 - dy) + (c * (1 - dx) + d * dx) * dy
end
function GetLocationZ(l) if l == nil then return 0.0 end return __terreno_z(l.x or 0.0, l.y or 0.0) end







local TERRENOS = { 1281190228, 1148216148, 1147564116, 1281190996, 1147564372, 1282239572 }
local function __mock_tile(x, y)
  local i = math.floor((tonumber(x) or 0) / 128.0)
  local j = math.floor((tonumber(y) or 0) / 128.0)
  return ((i * 73 + j * 151) % 1000003 + 1000003) % 1000003
end
function GetTerrainType(x, y) return TERRENOS[(__mock_tile(x, y) % 6) + 1] end
function GetTerrainCliffLevel(x, y) return 2 + (__mock_tile(x, y) % 5) end
function SetTerrainType(x, y, t, v, a, s) end

function Rect(a, b, c, d) return newh("rect", { minx = a, miny = b, maxx = c, maxy = d }) end
function RemoveRect(r) end
function SetRect(r, a, b, c, d) if r then r.minx, r.miny, r.maxx, r.maxy = a, b, c, d end end
function GetRectMinX(r) return r and r.minx or 0 end
function GetRectMinY(r) return r and r.miny or 0 end
function GetRectMaxX(r) return r and r.maxx or 0 end
function GetRectMaxY(r) return r and r.maxy or 0 end


function GetRectCenterX(r) if r and r.minx then return (r.minx + r.maxx) / 2.0 end return 0.0 end
function GetRectCenterY(r) if r and r.miny then return (r.miny + r.maxy) / 2.0 end return 0.0 end

function GetWorldBounds() return newh("rect", { minx = -32000, miny = -32000, maxx = 32000, maxy = 32000 }) end
function GetPlayableMapRect() return Rect(-32000, -32000, 32000, 32000) end
function GetEntireMapRect() return Rect(-32000, -32000, 32000, 32000) end
function CreateRegion() return newh("region") end



function RegionAddRect(r, rc) if r and rc and rc.minx then r.rects = r.rects or {} r.rects[#r.rects + 1] = rc end end

M.items = {}



function CreateItem(id, x, y)
  if type(id) == "string" then id = (#id == 4) and string.unpack(">I4", id) or 0 end
  local it = newh("item", { typeid = id, x = x, y = y, visible = true }) M.items[it] = true return it
end




local function inv_tira(i)
  local u = i and i.dono
  if u and u.inv then for s = 0, 5 do if u.inv[s] == i then u.inv[s] = nil end end end
  if u then u.aspd_own_tick = nil end
  if i then i.dono = nil end
end
function __mock_tira_da_casa(i) inv_tira(i) end
function UnitInventorySize(u) return (u and u.invsize) or 6 end

function __mock_slot_livre(u) if u == nil then return nil end u.inv = u.inv or {} for s = 0, UnitInventorySize(u) - 1 do local it = u.inv[s] if it == nil or it.typeid == 0 or it.dono ~= u then return s + 1 end end return nil end

function UnitItemInSlot(u, s) if u == nil or u.inv == nil then return nil end local it = u.inv[s] if it and it.typeid ~= 0 and it.dono == u then return it end return nil end


function UnitHasItem(u, i) if u == nil or i == nil or u.inv == nil then return false end for s = 0, UnitInventorySize(u) - 1 do if u.inv[s] == i and i.dono == u and i.typeid ~= 0 then return true end end return false end



function __mock_falha_additem(n) M.falha_additem = n end
function UnitAddItem(u, i)
  if u == nil or i == nil then return false end
  if (M.falha_additem or 0) > 0 then M.falha_additem = M.falha_additem - 1 return false end
  u.inv = u.inv or {}
  for s = 0, UnitInventorySize(u) - 1 do
    local it = u.inv[s]
    if it == nil or it.typeid == 0 or it.dono ~= u then
      inv_tira(i)
      u.inv[s] = i i.dono = u i.visible = false
      u.aspd_own_tick = nil
      return true
    end
  end
  return false
end
function UnitAddItemById(u, id) local it = CreateItem(id, u and u.x or 0.0, u and u.y or 0.0) UnitAddItem(u, it) return it end



function CreateItemLoc(id, l) return CreateItem(id, l and l.x or 0.0, l and l.y or 0.0) end
function BlzCreateItemWithSkin(id, x, y, skin) return CreateItem(id, x, y) end
function UnitAddItemToSlotById(u, id, s)
  if u == nil then return false end
  u.inv = u.inv or {}
  local atual = u.inv[s]
  if atual ~= nil and atual.typeid ~= 0 and atual.dono == u then return false end
  local it = CreateItem(id, u.x or 0.0, u.y or 0.0)
  u.inv[s] = it it.dono = u it.visible = false
  return true
end

function UnitRemoveItem(u, i) inv_tira(i) if i then i.visible = true end end
function UnitRemoveItemFromSlot(u, s)
  if u == nil or u.inv == nil then return nil end
  local i = u.inv[s] if i then u.inv[s] = nil i.dono = nil i.visible = true u.aspd_own_tick = nil end
  return i
end
function UnitDropItemPoint(u, i, x, y) inv_tira(i) if i then i.x = x i.y = y i.visible = true end return true end
function UnitDropItemSlot(u, i, s) inv_tira(i) return true end
function RemoveItem(i) if i then inv_tira(i) M.items[i] = nil i.typeid = 0 i.cargas = 0 end end
function GetItemCharges(i) return (i and i.cargas) or 0 end
function SetItemCharges(i, v) if i then i.cargas = v end end
function GetItemPlayer(i) return (i and i.dono_p) or Player(15) end
function SetItemPlayer(i, p, b) if i then i.dono_p = p end end






__sold_item, __buying_unit, __selling_unit = nil, nil, nil
function GetSoldItem() return __sold_item end
function GetBuyingUnit() return __buying_unit end
function GetSellingUnit() return __selling_unit end
local CLASSE_ITEM = { permanent = 0, charged = 1, powerup = 2, artifact = 3, purchasable = 4,
                      campaign = 5, miscellaneous = 6, unknown = 7 }
function GetItemType(i)
  local n = 7
  if i ~= nil and (i.typeid or 0) ~= 0 and __slk_raw and __slk_raw.item then
    local rec = __slk_raw.item[string.pack(">I4", i.typeid & 0xFFFFFFFF)]
    local c = rec and rec.class
    if c then n = CLASSE_ITEM[tostring(c):lower()] or 7 end
  end
  return ConvertItemType(n)
end




function __mock_vender(comprador, codigo, loja)
  if comprador == nil then return "sem comprador" end
  local id = codigo
  if type(id) == "string" then id = (#id == 4) and string.unpack(">I4", id) or 0 end
  local it = CreateItem(id, comprador.x or 0.0, comprador.y or 0.0)
  UnitAddItem(comprador, it)
  local ps, pb, pv = __sold_item, __buying_unit, __selling_unit
  __sold_item, __buying_unit, __selling_unit = it, comprador, loja
  local n = __mock_unit_event(loja or comprador, EVENT_PLAYER_UNIT_SELL_ITEM)
  __sold_item, __buying_unit, __selling_unit = ps, pb, pv
  return tostring(n) .. " gatilho(s)"
end

function GetItemX(i) return i and i.x or 0.0 end
function GetItemY(i) return i and i.y or 0.0 end
function SetItemPosition(i, x, y) if i then i.x = x i.y = y inv_tira(i) i.visible = true end end
function SetItemVisible(i, v) if i then i.visible = v and true or false end end
function IsItemVisible(i) return i ~= nil and i.visible == true end
function IsItemOwned(i) return i ~= nil and i.dono ~= nil end
__enum_item = nil
function GetEnumItem() return __enum_item end
function GetFilterItem() return __enum_item end


function EnumItemsInRect(r, filtro, f)
  if not r then return end
  local lista = {}
  for it in pairs(M.items) do
    if it.typeid ~= 0 and it.dono == nil and it.x >= (r.minx or 0) and it.x <= (r.maxx or 0) and
       it.y >= (r.miny or 0) and it.y <= (r.maxy or 0) then lista[#lista + 1] = it end
  end
  table.sort(lista, function(a, b) return a.__seq < b.__seq end)
  for _, it in ipairs(lista) do
    local p = __enum_item
    __enum_item = it
    local passa = true
    if filtro and filtro.fn then M.nasc = M.nasc + 1 local ok, v = pcall(filtro.fn) passa = ok and v ~= false end
    if passa and f then M.nasc = M.nasc + 1 local ok, e = pcall(f) if not ok then __logerr("EnumItemsInRect: " .. tostring(e)) end end
    __enum_item = p
  end
end








M.efeitos = {}
__efeito_lido_morto = 0
__efeito_ultimo_morto = nil
function AddSpecialEffect(m, x, y)
  local e = newh("effect")


  e.template, e.x, e.y, e.z, e.vivo = m, x or 0.0, y or 0.0, __terreno_z(x, y), true
  M.efeitos[e] = true
  return e
end
function AddSpecialEffectLoc(m, l) return AddSpecialEffect(m, l and l.x or 0.0, l and l.y or 0.0) end
function AddSpecialEffectTarget(m, u, a)
  local e = AddSpecialEffect(m, u and u.x or 0.0, u and u.y or 0.0)
  e.preso = u
  return e
end
function DestroyEffect(e) if e ~= nil then e.vivo = false M.efeitos[e] = nil end end


__mock_efeito_morto_zera = false
local function efe_pos(e, campo)
  if e == nil then return 0.0 end
  if not e.vivo then
    __efeito_lido_morto = __efeito_lido_morto + 1
    __efeito_ultimo_morto = e.template
    if __mock_efeito_morto_zera then return 0.0 end
  end
  if e.preso ~= nil and campo ~= "z" then return e.preso[campo] or 0.0 end
  return e[campo] or 0.0
end
function BlzGetLocalSpecialEffectX(e) return efe_pos(e, "x") end
function BlzGetLocalSpecialEffectY(e) return efe_pos(e, "y") end
function BlzGetLocalSpecialEffectZ(e) return efe_pos(e, "z") end
function BlzSetSpecialEffectX(e, v) if e ~= nil then e.x = v end end
function BlzSetSpecialEffectY(e, v) if e ~= nil then e.y = v end end
function BlzSetSpecialEffectZ(e, v) if e ~= nil then e.z = v end end
function BlzSetSpecialEffectPosition(e, x, y, z) if e ~= nil then e.x, e.y, e.z = x, y, z end end
function BlzSetSpecialEffectAlpha(e, a) if e ~= nil then e.alpha = a end end
function BlzSetSpecialEffectColor(e, r, g, b) if e ~= nil then e.cor = { r, g, b } end end





function CreateTextTag()
  local h = newh("texttag")
  h.texto, h.perm, h.vivo = "", false, true
  h.nasceu = M.now
  M.texttags[h] = true
  return h
end
function DestroyTextTag(t)
  if t == nil then return end
  t.vivo = false
  M.texttags[t] = nil
end
function SetTextTagText(t, s, h) if t then t.texto = s t.tam = h end end
function SetTextTagPos(t, x, y, z) if t then t.x, t.y, t.z = x, y, z end end
function SetTextTagPosUnit(t, u, z) if t and u then t.x, t.y, t.z = u.x, u.y, z end end



local function __inteiro(nome, i, v)
  if type(v) == "number" and v % 1 ~= 0 then
    error(string.format("bad argument #%d to '%s' (number has no integer representation)", i, nome), 3)
  end
  return v
end
__inteiro_arg = __inteiro
function SetTextTagColor(t, r, g, b, a)
  __inteiro("SetTextTagColor", 2, r) __inteiro("SetTextTagColor", 3, g)
  __inteiro("SetTextTagColor", 4, b) __inteiro("SetTextTagColor", 5, a)
  if t then t.cor = { r, g, b, a } end
end
function SetTextTagPermanent(t, f) if t then t.perm = f end end
function SetTextTagLifespan(t, s) if t then t.vida = s end end


function __mock_tt_tick()
  for tt in pairs(M.texttags) do
    if not tt.perm and tt.vida and tt.vida > 0 and M.now - (tt.nasceu or M.now) >= tt.vida then
      tt.vivo = false
      M.texttags[tt] = nil
    end
  end
end
function SetTextTagVisibility(t, f) if t then t.visivel = f end end

function __mock_texttags()
  local total, perm, amostra = 0, 0, {}
  local lista = {}
  for t in pairs(M.texttags) do lista[#lista + 1] = t end
  table.sort(lista, function(a, b) return a.__h < b.__h end)
  for _, t in ipairs(lista) do
    total = total + 1
    if t.perm then perm = perm + 1 end
    if #amostra < 8 then
      amostra[#amostra + 1] = string.format("#%d t=%.1fs perm=%s texto=%s", t.__h, t.nasceu or -1,
        tostring(t.perm), tostring(t.texto))
    end
  end
  return total, perm, table.concat(amostra, "\n  ")
end

function CreateDestructable(id, x, y, f, s, v) return newh("destructable", { typeid = id }) end
function CreateDestructableZ(id, x, y, z, f, s, v) return newh("destructable", { typeid = id }) end
function CreateDeadDestructable(id, x, y, f, s, v) return newh("destructable", { typeid = id }) end
function CreateDeadDestructableZ(id, x, y, z, f, s, v) return newh("destructable", { typeid = id }) end





do
  local cria = { u = CreateUnit, d = CreateDestructable, dz = CreateDestructableZ,
                 m = CreateDeadDestructable, mz = CreateDeadDestructableZ }
  local function pele(h, skin) if type(h) == "table" then h.skin = skin end return h end
  function BlzCreateUnitWithSkin(p, id, x, y, face, skin) return pele(cria.u(p, id, x, y, face), skin) end
  function BlzCreateDestructableWithSkin(id, x, y, f, s, v, skin) return pele(cria.d(id, x, y, f, s, v), skin) end
  function BlzCreateDestructableZWithSkin(id, x, y, z, f, s, v, skin) return pele(cria.dz(id, x, y, z, f, s, v), skin) end
  function BlzCreateDeadDestructableWithSkin(id, x, y, f, s, v, skin) return pele(cria.m(id, x, y, f, s, v), skin) end
  function BlzCreateDeadDestructableZWithSkin(id, x, y, z, f, s, v, skin)
    return pele(cria.mz(id, x, y, z, f, s, v), skin)
  end
end
function CreateFogModifierRect(p, s, r, a, b) return newh("fogmodifier") end
function CreateFogModifierRadius(p, s, x, y, r, a, b) return newh("fogmodifier") end
function CreateFogModifierRadiusLoc(p, s, l, r, a, b) return newh("fogmodifier") end
function CreateSound(a, b, c, d, e, f) return newh("sound") end
function CreateMIDISound(a, b, c) return newh("sound") end
function CreateMultiboard() return newh("multiboard") end
function MultiboardGetItem(m, r, c) return newh("multiboarditem") end
function CreateLeaderboard() return newh("leaderboard") end
function CreateTimerDialog(t) return newh("timerdialog") end
function DialogCreate() return newh("dialog") end

function __mock_click(d, b) M.dialogo = d M.botao = b end

function CreateQuest() return newh("quest") end
function QuestCreateItem(q) return newh("questitem") end
function CreateDefeatCondition() return newh("defeatcondition") end
function CreateTrackable(m, x, y, f) return newh("trackable") end
function CreateImage(a, b, c, d, e, f, g, h, i, j, k) return newh("image") end
function CreateUbersplat(a, b, c, d, e, f, g, h, i, j) return newh("ubersplat") end
function AddLightning(a, b, c, d, e, f) return newh("lightning") end
function AddLightningEx(a, b, c, d, e, f, g, h) return newh("lightning") end
function CreateUnitPool() return newh("unitpool") end
function CreateItemPool() return newh("itempool") end
function InitGameCache(n) return newh("gamecache", { store = {} }) end
function StoreString(c, m, k, v) if c then c.store[m .. "\0" .. k] = v end return true end
function GetStoredString(c, m, k) if not c then return "" end return c.store[m .. "\0" .. k] or "" end
function SyncStoredString(c, m, k) end
function FlushGameCache(c) end
function SaveGameCache(c) return true end
function GetCameraMargin(m) return 0.0 end






function GetCameraBoundMinX() return -30720.0 end
function GetCameraBoundMinY() return -27904.0 end
function GetCameraBoundMaxX() return 27648.0 end
function GetCameraBoundMaxY() return 30848.0 end

function GetCameraEyePositionX() return 0.0 end
function GetCameraEyePositionY() return -1000.0 end
function GetCameraEyePositionZ() return 1500.0 end
function GetCameraTargetPositionX() return 0.0 end
function GetCameraTargetPositionY() return 0.0 end
function GetCameraTargetPositionZ() return 0.0 end
function GetCameraField(f) return 1.22 end
function CreateCameraSetup() return newh("camerasetup") end
function BlzGetLocalClientWidth() return 1920 end
function BlzGetLocalClientHeight() return 1080 end


__sim_mouse = { x = 960, y = 540 }
function BlzGetMouseScreenPosX() return __sim_mouse.x end
function BlzGetMouseScreenPosY() return __sim_mouse.y end
function BlzPixelToFrameX(px) return 0.4 + (px - 960) * 0.6 / 1080 end
function BlzPixelToFrameY(py) return (1080 - py) * 0.6 / 1080 end
function BlzSetMousePos(x, y) __sim_mouse.x, __sim_mouse.y = x, y end
function BlzGetTriggerPlayerMouseButton() return MOUSE_BUTTON_TYPE_LEFT end
function BlzIsMouseButtonPressed(b) return false end


local origins = {}
function BlzGetOriginFrame(k, i) local key = tostring(k) .. ":" .. tostring(i) local f = origins[key] if not f then f = newh("frame", { name = "origin" }) origins[key] = f end return f end
function BlzCreateFrameByType(t, n, p, tpl, id) return newh("frame", { ftype = t, name = n, parent = p, tpl = tpl, visible = true, text = "" }) end
function BlzCreateFrame(n, p, pr, id) return newh("frame", { name = n, parent = p, visible = true, text = "" }) end
function BlzCreateSimpleFrame(n, p, id) return newh("frame", { name = n, parent = p, visible = true, text = "" }) end
function BlzDestroyFrame(f) end
function BlzGetFrameByName(n, id) return nil end
function BlzLoadTOCFile(p) return true end
function BlzFrameSetVisible(f, v) if f then f.visible = v end end
function BlzFrameIsVisible(f) return f and f.visible or false end
function BlzFrameSetText(f, t) if f then f.text = t end end
function BlzFrameGetText(f) return f and f.text or "" end
function BlzFrameAddText(f, t) end
function BlzFrameSetEnable(f, e) end
function BlzFrameGetEnable(f) return true end
function BlzFrameGetParent(f) return f and f.parent or nil end
function BlzFrameGetName(f) return f and f.name or "" end
function BlzFrameGetHeight(f) return 0.1 end
function BlzFrameGetAlpha(f) return 255 end
function BlzFrameGetValue(f) return 0.0 end
function BlzFrameGetTextSizeLimit(f) return 0 end




function BlzFrameSetSize(f, w, h) if f then f.w = w f.h = h end end
function BlzFrameSetPoint(f, p, rel, rp, x, y)
  if not f then return end
  f.points = f.points or {}
  f.points[#f.points + 1] = { p = p, rel = rel, rp = rp, x = x, y = y }
end
function BlzFrameSetAbsPoint(f, p, x, y)
  if not f then return end
  f.points = f.points or {}
  f.points[#f.points + 1] = { p = p, abs = true, x = x, y = y }
end
function BlzFrameClearAllPoints(f) if f then f.points = {} end end
function BlzFrameSetAllPoints(f, rel) if f then f.allpoints = rel end end
function BlzFrameSetFont(f, file, h, flag) if f then f.font = file f.fonth = h f.fontflag = flag end end
function BlzFrameSetTextAlignment(f, v, h) if f then f.alinv = v f.alinh = h end end



function BlzGetTriggerFrame() return nil end
function BlzGetTriggerFrameEvent() return nil end
function BlzGetTriggerFrameValue() return 0.0 end
function BlzGetTriggerFrameText() return "" end


local gen = {}
function PreloadGenClear() gen = {} end
function PreloadGenStart() gen = {} end
function Preload(s) gen[#gen + 1] = s end




__PRELOAD_LOG = nil
function PreloadGenEnd(path)
  if __PRELOAD_LOG ~= nil then
    local n, bytes = #gen, 0
    for i = 1, n do bytes = bytes + #tostring(gen[i]) + 1 end
    __PRELOAD_LOG[#__PRELOAD_LOG + 1] = string.format("%.3f\t%s\t%d\t%d", M.now, tostring(path), n, bytes)
  end
  M.files[path] = { table.unpack(gen) } gen = {}
end
function PreloadStart() end
function PreloadEnd(t) end
function PreloadEndEx() end














local function pld_nat(nome)
  local rn = __rawnat
  local f = rn and rn[nome]
  if type(f) == "function" then return f end
  return _G[nome]
end
local function pld_num(s)
  if s == nil then return nil end
  s = s:gsub("^%s+", ""):gsub("%s+$", "")
  local r = s:match("^'(....)'$")
  if r then return string.unpack(">I4", r) end
  return tonumber(s)
end
local function pld_unidade(arg)

  local pid = tonumber(arg and arg:match("Player%s*%(%s*(%d+)%s*%)") or nil)
  local env = __JENV
  local herois = env and env.udg_Hero
  if herois ~= nil then
    if pid ~= nil then
      local u = herois[pid + 1]
      if u ~= nil and GetUnitTypeId(u) ~= 0 then return u end
    end
    for i = 1, 16 do
      local u = herois[i]
      if u ~= nil and GetUnitTypeId(u) ~= 0 then return u end
    end
  end
  return nil
end
local function pld_estado(nome)
  if nome:find("LUMBER") then return PLAYER_STATE_RESOURCE_LUMBER end
  if nome:find("FOOD") then return PLAYER_STATE_RESOURCE_FOOD_USED end
  return PLAYER_STATE_RESOURCE_GOLD
end
local function pld_executa(s)
  local fez = 0
  for fn, args in s:gmatch("call%s+([%w_]+)%s*%((.-)%)%s*$") do
    local a = {}
    for campo in (args .. ","):gmatch("(.-),%s*") do a[#a + 1] = campo end
    local ok, e = pcall(function()
      if fn == "CreateItem" then
        pld_nat("CreateItem")(pld_num(a[1]), tonumber(a[2]) or 0.0, tonumber(a[3]) or 0.0)
        fez = fez + 1
      elseif fn == "UnitAddItemById" then
        local u = pld_unidade(a[1])
        if u ~= nil then


          local it = pld_nat("CreateItem")(pld_num(a[2]), GetUnitX(u), GetUnitY(u))
          UnitAddItem(u, it)
          fez = fez + 1
        end
      elseif fn == "SetPlayerState" then
        local pid = tonumber(a[1]:match("Player%s*%(%s*(%d+)%s*%)") or "0") or 0
        pld_nat("SetPlayerState")(Player(pid), pld_estado(a[2] or ""), tonumber(a[3]) or 0)
        fez = fez + 1
      elseif fn == "SetHeroLevel" then
        local u = pld_unidade(a[1])
        if u ~= nil then pld_nat("SetHeroLevel")(u, tonumber(a[2]) or 1, false) fez = fez + 1 end
      elseif fn == "CreateUnit" then
        local pid = tonumber(a[1]:match("Player%s*%(%s*(%d+)%s*%)") or "0") or 0
        pld_nat("CreateUnit")(Player(pid), pld_num(a[2]), tonumber(a[3]) or 0.0,
                              tonumber(a[4]) or 0.0, tonumber(a[5]) or 0.0)
        fez = fez + 1
      end
    end)
    if not ok then __logerr("pld injetado: " .. tostring(e)) end
  end
  return fez
end
function Preloader(path)
  local lines = M.files[path]
  if not lines then return end
  local corpo = {}
  local atual = nil
  for _, s in ipairs(lines) do


    local achados = {}
    for fn, id, val in s:gmatch("call (BlzSetAbility%a*Tooltip)%('(....)',\"(.-)\",0%)") do
      achados[#achados + 1] = { fn, string.unpack(">I4", id), val }
    end
    for fn, id, val in s:gmatch("call (BlzSetAbility%a*Tooltip)%((%-?%d+),\"(.-)\",0%)") do
      achados[#achados + 1] = { fn, math.tointeger(tonumber(id)), val }
    end
    for _, a in ipairs(achados) do
      local fn, code, val = a[1], a[2], a[3]
      val = val:gsub("\\(.)", "%1")


      local set = _G[fn]
      if fn == "BlzSetAbilityTooltip" then BlzSetAbilityTooltip(code, val, 0)
      elseif type(set) == "function" then set(code, val, 0)
      else BlzSetAbilityExtendedTooltip(code, val, 0) end
    end

    for linha in (tostring(s) .. "\n"):gmatch("(.-)\n") do
      local nome = linha:match("^%s*function%s+([%w_]+)%s+takes")
      if nome then atual = {} corpo[nome] = atual
      elseif linha:match("^%s*endfunction") then atual = nil
      elseif linha:match("^%s*call%s+") and not linha:match("BlzSetAbility%a*Tooltip") then
        if atual then atual[#atual + 1] = linha
        else
          local dur, alvo = linha:match("call%s+TimerStart%s*%(.-,%s*([%d%.]+)%s*,.-function%s+([%w_]+)")
          if dur and alvo then
            local tt = CreateTimer()
            TimerStart(tt, tonumber(dur) or 1.0, false, function()
              PauseTimer(tt)
              local ls = corpo[alvo]
              if ls then for k = 1, #ls do pld_executa(ls[k]) end end
            end)
          else
            pld_executa(linha)
          end
        end
      end
    end
  end
end







local function tt_default(code, field, l)
  local rec = __slk_raw.ability[string.pack(">I4", code & 0xFFFFFFFF)]
  if rec == nil then return "Tool tip missing!" end
  local lista = rec[field .. "_lv"]
  if type(lista) == "table" then
    local i = (tonumber(l) or 0) + 1
    if i < 1 then i = 1 end
    if i > #lista then i = #lista end
    return lista[i]
  end
  if rec[field] then return rec[field] end
  return "Tool tip missing!"
end
function BlzSetAbilityTooltip(code, s, l) M.tooltips[code .. ":t:" .. tostring(tonumber(l) or 0)] = s return true end
function BlzGetAbilityTooltip(code, l)
  return M.tooltips[code .. ":t:" .. tostring(tonumber(l) or 0)] or tt_default(code, "tip", l)
end
function BlzSetAbilityExtendedTooltip(code, s, l) M.tooltips[code .. ":u:" .. tostring(tonumber(l) or 0)] = s return true end
function BlzGetAbilityExtendedTooltip(code, l)
  return M.tooltips[code .. ":u:" .. tostring(tonumber(l) or 0)] or tt_default(code, "ubertip", l)
end

function BlzSetAbilityIcon(c, s) end
function BlzGetAbilityIcon(c) return "" end



function BlzSetAbilityActivatedTooltip(c, s, l) M.tooltips[c .. ":a:" .. tostring(tonumber(l) or 0)] = s return true end
function BlzGetAbilityActivatedTooltip(c, l)
  return M.tooltips[c .. ":a:" .. tostring(tonumber(l) or 0)] or tt_default(c, "untip", l)
end
function BlzSetAbilityActivatedExtendedTooltip(c, s, l) M.tooltips[c .. ":ae:" .. tostring(tonumber(l) or 0)] = s return true end
function BlzGetAbilityActivatedExtendedTooltip(c, l)
  return M.tooltips[c .. ":ae:" .. tostring(tonumber(l) or 0)] or tt_default(c, "unubertip", l)
end
function BlzSetAbilityResearchTooltip(c, s, l) M.tooltips[c .. ":r:" .. tostring(tonumber(l) or 0)] = s return true end
function BlzGetAbilityResearchTooltip(c, l)
  return M.tooltips[c .. ":r:" .. tostring(tonumber(l) or 0)] or tt_default(c, "researchtip", l)
end
function BlzSetAbilityResearchExtendedTooltip(c, s, l) M.tooltips[c .. ":re:" .. tostring(tonumber(l) or 0)] = s return true end
function BlzGetAbilityResearchExtendedTooltip(c, l)
  return M.tooltips[c .. ":re:" .. tostring(tonumber(l) or 0)] or tt_default(c, "researchubertip", l)
end

function DisplayTextToPlayer(p, x, y, s) M.chat[#M.chat + 1] = tostring(s) end
function DisplayTimedTextToPlayer(p, x, y, d, s) M.chat[#M.chat + 1] = tostring(s) end
__mock_chat_string = nil
__mock_chat_matched = nil
function GetEventPlayerChatString() return __mock_chat_string or "" end

function GetEventPlayerChatStringMatched() return __mock_chat_matched or "" end




__mock_chat_por_evento = false
function __mock_say(p, msg)
  local fired = 0
  local pp = __trigger_player
  __trigger_player = p or Player(0)
  __mock_chat_string = msg
  local gat = {} for t in pairs(M.trig_events or {}) do gat[#gat + 1] = t end
  table.sort(gat, function(x, y) return x.__seq < y.__seq end)
  for _, t in ipairs(gat) do
    for _, ev in ipairs(t.events) do


      local casa
      if __mock_chat_por_evento then
        casa = ev[1] == "chat" and (ev[4] == nil or ev[4] == __trigger_player)
          and (ev[2] == "" or (ev[3] and msg:lower() == ev[2]:lower())
          or ((not ev[3]) and msg:lower():find(ev[2]:lower(), 1, true) ~= nil))
      else
        casa = ev[1] == "chat" and (ev[2] == "" or (ev[3] and msg:lower() == ev[2]:lower())
          or ((not ev[3]) and msg:sub(1, #ev[2]):lower() == ev[2]:lower()))
      end
      if casa then
        __mock_chat_matched = ev[2]
        if t.enabled and TriggerEvaluate(t) then TriggerExecute(t) end
        fired = fired + 1
        if not __mock_chat_por_evento then break end
      end
    end
  end
  __trigger_player = pp
  __mock_chat_string = nil
  __mock_chat_matched = nil
  return fired
end








function __mock_damage(fonte, alvo, quanto, eh_ataque)
  local pp = __dmg_pipeline
  __dmg_pipeline = true
  local antes = (alvo and alvo.life) or 0
  local n = 0
  for _ in pairs(M.dmg_trigs[EVENT_UNIT_DAMAGING] or {}) do n = n + 1 end
  UnitDamageTarget(fonte, alvo, quanto, eh_ataque ~= false, false, ATTACK_TYPE_HERO, DAMAGE_TYPE_NORMAL, WEAPON_TYPE_METAL_HEAVY_BASH)
  __dmg_pipeline = pp
  return n, antes - ((alvo and alvo.life) or 0)
end

function ClearTextMessages() end







function PauseUnit(u, f) if u then u.pausado = (f == true) end end





__mock_stun_log = nil
function BlzPauseUnitEx(u, f)
  if not u then return end
  u.stun_n = (u.stun_n or 0) + ((f == true) and 1 or -1)
  u.stun_ex = u.stun_n > 0
  if __mock_stun_log then __mock_stun_log[#__mock_stun_log + 1] = { M.now, u, u.stun_n } end
end
function SetUnitPropWindow(u, r) if u then u.prop = r + 0.0 end end
function GetUnitPropWindow(u) return u and (u.prop or 1.0472) or 0.0 end

function __castui_barra_preta(u) return u ~= nil and u.pausado == true end
function __castui_anim(u) return u and u.anim or nil end
function __castui_anim_n(u) return u and (u.anim_n or 0) or 0 end
local function anima(u, a)
  if not u then return end
  if u.stun_ex then u.anim_perdida = (u.anim_perdida or 0) + 1 return end
  u.anim = a u.anim_n = (u.anim_n or 0) + 1
end
function SetUnitAnimation(u, a) anima(u, a) end
function SetUnitAnimationByIndex(u, i) anima(u, i) end
function QueueUnitAnimation(u, a) anima(u, a) end
function AddUnitAnimationProperties(u, a, b) end
function ResetUnitAnimation(u) anima(u, "stand") end











__MOCK_ORDENS, __MOCK_ORDEM_NOME = {}, {}
function OrderId(s) return (s ~= nil and __MOCK_ORDENS[s]) or 0 end
function OrderId2String(i) return __MOCK_ORDEM_NOME[i] or "" end
__ordem_id, __ordem_alvo, __ordem_x, __ordem_y = 0, nil, 0.0, 0.0
function GetIssuedOrderId() return __ordem_id or __mock_order_id or 0 end
function GetOrderedUnit() return __trigger_unit end
function GetOrderTargetUnit() return __ordem_alvo end
function GetOrderTarget() return __ordem_alvo end
function GetOrderTargetItem() local a = __ordem_alvo if a and a.__kind == "item" then return a end return nil end
function GetOrderTargetDestructable() local a = __ordem_alvo if a and a.__kind == "destructable" then return a end return nil end
function GetOrderPointX() return __ordem_x end
function GetOrderPointY() return __ordem_y end
function GetUnitCurrentOrder(u)
  local o = (u and u.ordem) or 0
  if o == 851972 then return 0 end
  return o
end
local function dispara_ordem(u, oid, ev, ponto, alvo)
  if not u then return false end
  M.ordens = (M.ordens or 0) + 1
  if u.pausado then M.ordens_ignoradas = (M.ordens_ignoradas or 0) + 1 return false end
  u.ordem, u.ponto, u.alvo_o, u.fila = oid, ponto, alvo, nil
  local po, pu, pe = __ordem_id, __trigger_unit, __trigger_event
  __ordem_id, __trigger_event = oid, ev
  local gat = {} for t in pairs(M.trig_events or {}) do gat[#gat + 1] = t end
  table.sort(gat, function(x, y) return x.__h < y.__h end)
  for _, t in ipairs(gat) do
    for _, e in ipairs(t.events) do
      if e[1] == "playerunit" and e[2] == ev then __mock_fire(t, u, u.owner) break end
    end
  end
  __ordem_id, __trigger_unit, __trigger_event = po, pu, pe
  if ev == EVENT_PLAYER_UNIT_ISSUED_ORDER and u.ordem == oid and oid ~= 851993 and oid ~= 851972 then u.ordem = 0 end
  return true
end
function IssueImmediateOrderById(u, oid)
  local pa, px, py = __ordem_alvo, __ordem_x, __ordem_y
  __ordem_alvo, __ordem_x, __ordem_y = nil, 0.0, 0.0
  local r = dispara_ordem(u, oid, EVENT_PLAYER_UNIT_ISSUED_ORDER)
  __ordem_alvo, __ordem_x, __ordem_y = pa, px, py return r
end
function IssueTargetOrderById(u, oid, alvo)
  local pa = __ordem_alvo __ordem_alvo = alvo
  local r = dispara_ordem(u, oid, EVENT_PLAYER_UNIT_ISSUED_TARGET_ORDER, nil, alvo)
  __ordem_alvo = pa return r
end
function IssuePointOrderById(u, oid, x, y)
  local px, py = __ordem_x, __ordem_y __ordem_x, __ordem_y = x, y
  local r = dispara_ordem(u, oid, EVENT_PLAYER_UNIT_ISSUED_POINT_ORDER, { x, y })
  __ordem_x, __ordem_y = px, py return r
end


local function enfileira(u, e)
  if not u then return false end
  if u.pausado then M.ordens_ignoradas = (M.ordens_ignoradas or 0) + 1 return false end
  u.fila = u.fila or {}
  u.fila[#u.fila + 1] = e
  return true
end
function BlzQueueImmediateOrderById(u, oid) return enfileira(u, { oid }) end
function BlzQueuePointOrderById(u, oid, x, y) return enfileira(u, { oid, x, y }) end
function BlzQueueTargetOrderById(u, oid, alvo) return enfileira(u, { oid, nil, nil, alvo }) end
function BlzQueueInstantPointOrderById(u, oid, x, y, inst) return enfileira(u, { oid, x, y, nil, inst }) end
function BlzQueueInstantTargetOrderById(u, oid, alvo, inst) return enfileira(u, { oid, nil, nil, alvo, inst }) end

function __mock_ordem_cumpre(u)
  if not u then return end
  local e = u.fila and table.remove(u.fila, 1)
  if u.fila and #u.fila == 0 then u.fila = nil end
  if e then u.ordem, u.ponto, u.alvo_o = e[1], (e[2] ~= nil) and { e[2], e[3] } or nil, e[4]
  else u.ordem, u.ponto, u.alvo_o = 0, nil, nil end
end
function IssueImmediateOrder(u, s) return IssueImmediateOrderById(u, OrderId(s)) end
function IssueTargetOrder(u, s, alvo) return IssueTargetOrderById(u, OrderId(s), alvo) end
function IssuePointOrder(u, s, x, y) return IssuePointOrderById(u, OrderId(s), x, y) end

function print(...) local t = {} for i = 1, select("#", ...) do t[i] = tostring((select(i, ...))) end M.chat[#M.chat + 1] = "print: " .. table.concat(t, "\t") end








__MOCK_SKIN_RENOMEIA = __MOCK_SKIN_RENOMEIA or false
__mock_nomes_log = nil
do
  local function tipo_rec(id)
    if id == nil or id == 0 or __slk_raw == nil then return nil end
    local sid = string.pack(">I4", id & 0xFFFFFFFF)
    return (__slk_raw.unit and __slk_raw.unit[sid]) or (__slk_raw.ability and __slk_raw.ability[sid])
      or (__slk_raw.item and __slk_raw.item[sid])
  end
  local function tipo_nome(id) local r = tipo_rec(id) return r and r.name or "" end
  local function tipo_proprio(id)
    local r = tipo_rec(id)
    local s = r and r.propernames
    if s == nil or s == "" then return "" end
    return s:match("^%s*([^,]-)%s*,") or s:match("^%s*(.-)%s*$")
  end
  local function pilha()
    local t = {}
    for nivel = 3, 14 do
      local d = debug.getinfo(nivel, "n")
      if d == nil then break end
      if d.name then t[#t + 1] = d.name end
    end
    return table.concat(t, "<")
  end
  local function anota(nat, u, v)
    if __mock_nomes_log then
      __mock_nomes_log[#__mock_nomes_log + 1] = string.format("t=%.3f %s(u#%s, %s) <- %s", M.now, nat,
        tostring(u and u.__h), tostring(v), pilha())
    end
  end
  function GetObjectName(id) return tipo_nome(id) end
  function GetUnitName(u)
    if u == nil then return nil end
    if u.nome ~= nil then return u.nome end
    return tipo_nome(u.typeid)
  end
  function GetHeroProperName(u)
    if u == nil then return nil end
    if u.nomeproprio ~= nil then return u.nomeproprio end
    return tipo_proprio(u.typeid)
  end
  function BlzSetUnitName(u, s) if u then u.nome = s anota("BlzSetUnitName", u, s) end end
  function BlzSetHeroProperName(u, s) if u then u.nomeproprio = s anota("BlzSetHeroProperName", u, s) end end
  function BlzGetUnitSkin(u) return u and (u.skin or u.typeid) or 0 end
  function BlzSetUnitSkin(u, id)
    if u == nil then return end
    u.skin = id
    anota("BlzSetUnitSkin", u, string.pack(">I4", (id or 0) & 0xFFFFFFFF))
    if __MOCK_SKIN_RENOMEIA then
      u.nome = tipo_nome(id)
      u.nomeproprio = tipo_proprio(id)
    end
  end
end








M.mortos = setmetatable({}, { __mode = "v" })
M.mortos_ids = {}
function __mock_morre(h)
  if type(h) ~= "table" or h.__morto then return end
  h.__morto = true
  if h.__abpres then
    local ids = {}
    for id in pairs(h.__abpres) do ids[#ids + 1] = id end
    table.sort(ids)
    for _, id in ipairs(ids) do pres_devolve(h.__abpres[id]) end
    h.__abpres = nil
  end
  pres_devolve(h.__pres)
  h.__pres = nil
  M.mortos[h.__h] = h
  M.mortos_ids[#M.mortos_ids + 1] = h.__h
end
do
  local DESTROI = { "DestroyTimer", "RemoveUnit", "RemoveItem", "DestroyTrigger", "DestroyGroup", "DestroyForce",
    "RemoveLocation", "RemoveRect", "RemoveRegion", "DestroyEffect", "DestroyTextTag", "DestroyLightning",
    "DestroyImage", "DestroyUbersplat", "DestroyBoolExpr", "DestroyCondition", "DestroyFilter", "DialogDestroy",
    "DestroyFogModifier", "DestroyMultiboard", "DestroyLeaderboard", "DestroyQuest", "DestroyTimerDialog",
    "RemoveDestructable", "DestroyUnitPool", "DestroyItemPool" }
  for _, nome in ipairs(DESTROI) do
    local f = rawget(_G, nome) or function() end
    rawset(_G, nome, function(h, ...) local r = f(h, ...) __mock_morre(h) return r end)
  end
  for _, nome in ipairs({ "TriggerRemoveAction", "TriggerRemoveCondition" }) do
    local f = rawget(_G, nome) or function() end
    rawset(_G, nome, function(t, x, ...) local r = f(t, x, ...) __mock_morre(x) return r end)
  end
  local add, rem = UnitAddAbility, UnitRemoveAbility
  function UnitAddAbility(u, id)
    local r = add(u, id)
    if r and type(u) == "table" then
      u.__abpres = u.__abpres or {}
      u.__abpres[id] = pres_tira(u.__seq)
    end
    return r
  end
  function UnitRemoveAbility(u, id)
    local r = rem(u, id)
    if r and type(u) == "table" and u.__abpres then
      pres_devolve(u.__abpres[id])
      u.__abpres[id] = nil
    end
    return r
  end
end
function __gc_simulado()
  collectgarbage("collect")
  collectgarbage("collect")
  local livres, resto = 0, {}
  for _, hid in ipairs(M.mortos_ids) do
    if M.mortos[hid] == nil then
      M.hlivres[#M.hlivres + 1] = hid
      livres = livres + 1
    else
      resto[#resto + 1] = hid
    end
  end
  M.mortos_ids = resto

  table.sort(M.hlivres, function(a, b) return a > b end)
  return livres
end









function __mock_recicla_liga(politica, passo)
  if M.recicla_ligada then return function() return M.reciclados or 0 end end
  M.recicla_ligada = true
  M.reciclados = 0

  setmetatable(M.byid, { __mode = "v" })
  local pilha = politica == "pilha"
  passo = passo or 5.0
  local adv0 = __mock_advance
  local acum = 0.0
  function __mock_advance(s, p)
    local resto = s
    while resto > 1e-9 do
      local c = math.min(resto, 1.0)
      adv0(c, p)
      resto = resto - c
      acum = acum + c
      if acum >= passo then
        acum = 0.0
        if pilha then
          collectgarbage("collect") collectgarbage("collect")
          local fica = {}
          for _, hid in ipairs(M.mortos_ids) do
            if M.mortos[hid] == nil then M.hlivres[#M.hlivres + 1] = hid M.reciclados = M.reciclados + 1
            else fica[#fica + 1] = hid end
          end
          M.mortos_ids = fica
        else
          M.reciclados = M.reciclados + (__gc_simulado() or 0)
        end
      end
    end
  end
  return function() return M.reciclados end
end


M.vida_temporizada = false
M.vida_fila = {}
function UnitApplyTimedLife(u, buff, dur)
  if not M.vida_temporizada or type(u) ~= "table" then return end
  M.vida_fila[#M.vida_fila + 1] = { u, M.now + (dur or 0.0) }
end
function __mock_vida_tick()
  if not M.vida_temporizada or #M.vida_fila == 0 then return end
  local resto, vence = {}, {}
  for _, e in ipairs(M.vida_fila) do
    if e[2] <= M.now then vence[#vence + 1] = e[1] else resto[#resto + 1] = e end
  end
  M.vida_fila = resto
  for _, u in ipairs(vence) do
    if u.typeid ~= 0 and (u.life or 0) > 0 then __mock_kill(u, nil) end
  end
end
















__spell_abil, __spell_alvo, __spell_x, __spell_y = 0, nil, 0.0, 0.0
function GetSpellAbilityId() return __spell_abil end
function GetSpellAbilityUnit() return __trigger_unit end
function GetSpellAbility() return __conv("ability", __spell_abil) end
function GetSpellTargetUnit() return __spell_alvo end
function GetSpellTargetX() return __spell_x end
function GetSpellTargetY() return __spell_y end
function GetSpellTargetLoc() return newh("location", { x = __spell_x, y = __spell_y }) end





function BlzGetUnitAbilityManaCost(u, id, nivel)

  if u ~= nil and u.custo_mana ~= nil and u.custo_mana[(id or 0) * 100 + (nivel or 0)] ~= nil then
    return u.custo_mana[(id or 0) * 100 + (nivel or 0)]
  end
  local tab = __slk_raw and __slk_raw.ability
  local rec = tab and tab[string.pack(">I4", (id or 0) & 0xFFFFFFFF)]
  if rec == nil then return 0 end
  local n = (nivel or 0) + 1
  while n >= 1 do
    local v = rec["cost" .. n]
    if v ~= nil then return math.floor(tonumber(v) or 0) end
    n = n - 1
  end
  return 0
end
function BlzGetAbilityManaCost(id, nivel) return BlzGetUnitAbilityManaCost(nil, id, nivel) end
function BlzSetUnitAbilityManaCost(u, id, nivel, v)
  if u == nil then return end
  u.custo_mana = u.custo_mana or {}
  u.custo_mana[(id or 0) * 100 + (nivel or 0)] = math.floor(v or 0)
end


__MOCK_RECARGA_SKILL = true
function __mock_lanca(u, abil, alvo, x, y)
  if u == nil then return false, false, "sem unidade" end
  local id = (type(abil) == "string") and UnitId(abil) or abil
  local ordem = 852000 + (id % 1000)
  u.ordem = nil
  local aceita
  if alvo ~= nil then aceita = IssueTargetOrderById(u, ordem, alvo)
  elseif x ~= nil then aceita = IssuePointOrderById(u, ordem, x, y)
  else aceita = IssueImmediateOrderById(u, ordem) end
  if not aceita then return false, false, "pausada no motor: a ordem nao chega na unidade" end

  local niv = GetUnitAbilityLevel(u, id)
  if niv < 1 then niv = 1 end
  u.mana = (u.mana or 0.0) - BlzGetUnitAbilityManaCost(u, id, niv - 1)
  local nome = "Trig_" .. __id2s(id) .. "Actions"
  local antes = (__exec_por_nome and __exec_por_nome[nome]) or 0
  local pa, pal, px, py = __spell_abil, __spell_alvo, __spell_x, __spell_y
  __spell_abil, __spell_alvo = id, alvo
  __spell_x, __spell_y = x or GetUnitX(u), y or GetUnitY(u)





  if __MOCK_RECARGA_SKILL then
    local cheio = BlzGetUnitAbilityCooldown(u, id, niv - 1)
    if cheio and cheio > 0.0 then BlzStartUnitAbilityCooldown(u, id, cheio) end
  end





  __mock_unit_event(u, EVENT_PLAYER_UNIT_SPELL_CHANNEL)
  __mock_unit_event(u, EVENT_PLAYER_UNIT_SPELL_CAST)
  __mock_unit_event(u, EVENT_PLAYER_UNIT_SPELL_EFFECT)
  __spell_abil, __spell_alvo, __spell_x, __spell_y = pa, pal, px, py
  local depois = (__exec_por_nome and __exec_por_nome[nome]) or 0
  if depois > antes then return true, true, "conjurou" end
  return true, false, "o mapa recusou a conjuracao"
end






do
  local add, rem = UnitAddAbility, UnitRemoveAbility
  function UnitAddAbility(u, id)
    local r = add(u, id)
    if r and type(u) == "table" then
      u.__abordem = u.__abordem or {}
      u.__abordem[#u.__abordem + 1] = id
    end
    return r
  end
  function UnitRemoveAbility(u, id)
    local r = rem(u, id)
    if r and type(u) == "table" and u.__abordem then
      for i = 1, #u.__abordem do
        if u.__abordem[i] == id then table.remove(u.__abordem, i) break end
      end
      if u.__abil_off then u.__abil_off[id] = nil end
    end
    return r
  end
end
function BlzGetUnitAbilityByIndex(u, i)
  if type(u) ~= "table" or u.__abordem == nil then return nil end
  local id = u.__abordem[(i or 0) + 1]
  if id == nil then return nil end
  return __conv("ability", id)
end
function BlzGetAbilityId(ab) return (type(ab) == "table" and (ab.id or ab.__h)) or 0 end
function BlzUnitDisableAbility(u, id, desabilita, esconde)
  if type(u) ~= "table" then return end
  u.__abil_off = u.__abil_off or {}
  if desabilita or esconde then
    u.__abil_off[id] = { desabilita and true or false, esconde and true or false }
  else
    u.__abil_off[id] = nil
  end
end
function BlzUnitHideAbility(u, id, esconde)
  if type(u) ~= "table" then return end
  u.__abil_off = u.__abil_off or {}
  local e = u.__abil_off[id]
  if esconde then u.__abil_off[id] = { e and e[1] or false, true }
  elseif e then u.__abil_off[id] = { e[1], false } if not e[1] then u.__abil_off[id] = nil end end
end




__MOCK_AINV = 1095331446
function __mock_usa_item(u, abil, alvo, x, y)
  if u == nil then return false, false, "sem unidade", 0 end
  u.itens_gastos = u.itens_gastos or 0
  if u.pausado then return false, false, "pausada no motor: a ordem nao chega", u.itens_gastos end
  local off = u.__abil_off and u.__abil_off[__MOCK_AINV]
  if off ~= nil and off[1] then
    return false, false, "inventario desabilitado: o item nem chega a ser usado", u.itens_gastos
  end
  u.itens_gastos = u.itens_gastos + 1
  local ok, cast = __mock_lanca(u, abil, alvo, x, y)
  return ok, cast, "o motor aceitou a ordem e gastou a carga", u.itens_gastos
end



function __invul_casa(u, id)
  if type(u) ~= "table" or not u.abil[id] then return "-" end
  local e = u.__abil_off and u.__abil_off[id]
  if e and e[2] then return "PRETA" end
  if e and e[1] then return "icone(off)" end
  return "icone"
end


































__ITEMCAST_STOP = 851972
__MOCK_AINV_BARRA_ITEM = false
__MOCK_ITEM_USEITEM_SEM_COMMIT = false


function __mock_cool_tab(u) u.__cool = u.__cool or {} return u.__cool end
function BlzGetAbilityCooldown(id, nivel)
  local tab = __slk_raw and __slk_raw.ability
  local rec = tab and tab[string.pack(">I4", (id or 0) & 0xFFFFFFFF)]
  if rec == nil then return 0.0 end
  local n = (nivel or 0) + 1
  while n >= 1 do
    local v = rec["cool" .. n]
    if v ~= nil then return (tonumber(v) or 0.0) + 0.0 end
    n = n - 1
  end
  return 0.0
end
function BlzGetUnitAbilityCooldown(u, id, nivel) return BlzGetAbilityCooldown(id, nivel) end
function BlzGetUnitAbilityCooldownRemaining(u, id)
  if type(u) ~= "table" then return 0.0 end

  if __mock_cheat_on ~= nil and __mock_cheat_on(u.owner, "cooldown") then return 0.0 end
  local ate = __mock_cool_tab(u)[id]
  if ate == nil then return 0.0 end
  if ate <= M.now then __mock_cool_tab(u)[id] = nil return 0.0 end
  return ate - M.now
end
function BlzGetUnitAbilityCooldownPercent(u, id)
  local cheio = BlzGetUnitAbilityCooldown(u, id, 0)
  if cheio <= 0.0 then return 0.0 end
  return 100.0 * BlzGetUnitAbilityCooldownRemaining(u, id) / cheio
end
function BlzStartUnitAbilityCooldown(u, id, cd)
  if type(u) ~= "table" then return end
  cd = tonumber(cd) or 0.0
  if cd <= 0.0 then __mock_cool_tab(u)[id] = nil return end
  __mock_cool_tab(u)[id] = M.now + cd
end
function BlzEndUnitAbilityCooldown(u, id) if type(u) == "table" then __mock_cool_tab(u)[id] = nil end end
function BlzSetUnitAbilityCooldownRemaining(u, id, d) BlzStartUnitAbilityCooldown(u, id, d) end
function BlzAdjustUnitAbilityCooldownRemaining(u, id, d)
  BlzStartUnitAbilityCooldown(u, id, BlzGetUnitAbilityCooldownRemaining(u, id) + (tonumber(d) or 0.0))
end


__manip_item, __manip_unit = nil, nil
function GetManipulatedItem() return __manip_item end
function GetManipulatingUnit() return __manip_unit end







function __mock_item_abil(it)
  if type(it) ~= "table" or __slk_get == nil then return 0 end
  local sid = string.pack(">I4", (it.typeid or 0) & 0xFFFFFFFF)
  local s = tostring(__slk_get("item", sid, "cooldownid")
    or __slk_get("item", sid, "abillist") or "")
  s = string.sub(s, 1, 4)
  if #s < 4 then return 0 end
  return (string.unpack(">I4", s))
end



function __mock_usa_item_real(u, it)
  local r = { ordem = false, efeito = false, useitem = 0, interrompido = false,
              recarga = 0.0, abil = 0, carga_antes = 0, carga_depois = 0, motivo = "" }
  if u == nil or it == nil then r.motivo = "sem unidade ou sem item" return r end
  local abil = __mock_item_abil(it)
  r.abil = abil
  r.carga_antes = GetItemCharges(it)
  if u.pausado then r.motivo = "pausada no motor: a ordem nao chega" r.carga_depois = r.carga_antes return r end
  local off = u.__abil_off and u.__abil_off[__MOCK_AINV]
  if __MOCK_AINV_BARRA_ITEM and off ~= nil and off[1] then
    r.motivo = "inventario desabilitado: o item nem chega a ser usado"
    r.carga_depois = r.carga_antes
    return r
  end
  local offi = u.__abil_off and u.__abil_off[abil]
  if offi ~= nil and offi[1] then
    r.motivo = "habilidade do item desabilitada: o item nem chega a ser usado"
    r.carga_depois = r.carga_antes
    return r
  end
  if BlzGetUnitAbilityCooldownRemaining(u, abil) > 0.0 then
    r.motivo = "item em recarga: o motor recusa a ordem"
    r.carga_depois = r.carga_antes
    return r
  end

  u.ordem = nil
  r.ordem = IssueImmediateOrderById(u, 852000 + (abil % 1000))
  if not r.ordem then r.motivo = "pausada no motor: a ordem nao chega" r.carga_depois = r.carga_antes return r end
  r.interrompido = (u.ordem == __ITEMCAST_STOP)

  local nome = "Trig_" .. tostring(GetAbilityName(abil)) .. "Actions"
  local antes = (__exec_por_nome and __exec_por_nome[nome]) or 0
  local pa, pal, px, py = __spell_abil, __spell_alvo, __spell_x, __spell_y
  __spell_abil, __spell_alvo = abil, nil
  __spell_x, __spell_y = GetUnitX(u), GetUnitY(u)
  __mock_unit_event(u, EVENT_PLAYER_UNIT_SPELL_EFFECT)
  __spell_abil, __spell_alvo, __spell_x, __spell_y = pa, pal, px, py
  r.efeito = ((__exec_por_nome and __exec_por_nome[nome]) or 0) > antes

  if not (r.interrompido and __MOCK_ITEM_USEITEM_SEM_COMMIT) then
    local pi, pu = __manip_item, __manip_unit
    __manip_item, __manip_unit = it, u
    r.useitem = __mock_unit_event(u, EVENT_PLAYER_UNIT_USE_ITEM)
    __manip_item, __manip_unit = pi, pu
  end

  if not r.interrompido then
    BlzStartUnitAbilityCooldown(u, abil, BlzGetUnitAbilityCooldown(u, abil, 0))
  end
  r.recarga = BlzGetUnitAbilityCooldownRemaining(u, abil)
  r.carga_depois = GetItemCharges(it)
  r.motivo = r.interrompido and "conjuracao interrompida pelo stop da trava" or "uso completo"
  return r
end




function UnitUseItem(u, it) return __mock_usa_item_real(u, it).ordem end
function UnitUseItemPoint(u, it, x, y) return UnitUseItem(u, it) end
function UnitUseItemPointLoc(u, it, l) return UnitUseItem(u, it) end
function UnitUseItemTarget(u, it, alvo) return UnitUseItem(u, it) end
function UnitUseItemDestructable(u, it, d) return UnitUseItem(u, it) end







do
  local function no_contexto(nome, qual)
    local f = _G[nome]
    if type(f) ~= "function" then return end
    _G[nome] = function(...)
      local pc = __ctx
      __ctx = qual and qual() or "evento"
      local r = table.pack(pcall(f, ...))
      __ctx = pc
      if not r[1] then error(r[2], 0) end
      return table.unpack(r, 2, r.n)
    end
  end
  no_contexto("__mock_fire", function()
    return (__trigger_event ~= nil and __trigger_event == EVENT_GAME_TIMER_EXPIRED) and "relogio" or "evento"
  end)
  for _, n in ipairs({ "__mock_kill", "__mock_unit_event", "__mock_unit_removed", "__mock_say" }) do no_contexto(n) end
end
'''


def orders_lua():
    import ast
    file_ = os.path.join(HERE, '..', '..', 'scripts', 'jass_normal.py')
    if not os.path.isfile(file_):
        from doctor.script import jass_normal
        orders = dict(jass_normal.ORDER_IDS)
    else:
        for no in ast.parse(open(file_, encoding='utf-8').read()).body:
            if isinstance(no, ast.Assign) and [getattr(t, 'id', None) for t in no.targets] == ['ORDER_IDS']:
                orders = ast.literal_eval(no.value)
                break
        else:
            raise SystemExit('mock_test: ORDER_IDS is gone from %s' % file_)
    name_list = dict((v, k) for k, v in orders.items())
    if len(name_list) != len(orders):
        raise SystemExit('mock_test: two names with the same id in ORDER_IDS of %s' % file_)
    return '__MOCK_ORDENS, __MOCK_ORDEM_NOME = {%s}, {%s}' % (
        ', '.join('["%s"] = %d' % (k, orders[k]) for k in sorted(orders)),
        ', '.join('[%d] = "%s"' % (v, name_list[v]) for v in sorted(name_list)))


_EMPTY_ORDERS = '__MOCK_ORDENS, __MOCK_ORDEM_NOME = {}, {}'
assert MOCK_PRELUDE.count(_EMPTY_ORDERS) == 1
MOCK_PRELUDE = MOCK_PRELUDE.replace(_EMPTY_ORDERS, orders_lua())

