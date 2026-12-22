





do
local G = _G
local type, tostring, pairs, ipairs, rawget, rawset, setmetatable, select, pcall, xpcall, error, load =
      type, tostring, pairs, ipairs, rawget, rawset, setmetatable, select, pcall, xpcall, error, load
local unpack = table.unpack
local sfind, ssub, sgsub, sgmatch = string.find, string.sub, string.gsub, string.gmatch


local schar, sbyte = string.char, string.byte
local function slower(s) return (sgsub(s, "[A-Z]", function(c) return schar(sbyte(c) + 32) end)) end
__ydwe_minusculas = slower







do
  local M = 0xFFFFFFFF
  local memo = {}
  local function mix(a, b, c)
    a = (a - b - c) & M; a = a ~ (c >> 13)
    b = (b - c - a) & M; b = b ~ ((a << 8) & M)
    c = (c - a - b) & M; c = c ~ (b >> 13)
    a = (a - b - c) & M; a = a ~ (c >> 12)
    b = (b - c - a) & M; b = b ~ ((a << 16) & M)
    c = (c - a - b) & M; c = c ~ (b >> 5)
    a = (a - b - c) & M; a = a ~ (c >> 3)
    b = (b - c - a) & M; b = b ~ ((a << 10) & M)
    c = (c - a - b) & M; c = c ~ (b >> 15)
    return a, b, c
  end
  local function sh128(s)
    if s == nil then s = "" end
    local v = memo[s]
    if v then return v end
    local k = {}
    for i = 1, #s do
      local x = sbyte(s, i)
      if x >= 0x61 and x <= 0x7A then x = x - 0x20 elseif x == 0x2F then x = 0x5C end
      k[i] = x
    end
    local n = #s
    local a, b, c = 0x9E3779B9, 0x9E3779B9, 0
    local i = 1
    while n - i + 1 >= 12 do
      a = (a + (k[i] | (k[i + 1] << 8) | (k[i + 2] << 16) | (k[i + 3] << 24))) & M
      b = (b + (k[i + 4] | (k[i + 5] << 8) | (k[i + 6] << 16) | (k[i + 7] << 24))) & M
      c = (c + (k[i + 8] | (k[i + 9] << 8) | (k[i + 10] << 16) | (k[i + 11] << 24))) & M
      a, b, c = mix(a, b, c)
      i = i + 12
    end
    c = (c + n) & M
    local desloc = { 0, 8, 16, 24, 0, 8, 16, 24, 8, 16, 24 }
    for j = 0, n - i do
      local x = k[i + j] << desloc[j + 1]
      if j < 4 then a = (a + x) & M elseif j < 8 then b = (b + x) & M else c = (c + x) & M end
    end
    a, b, c = mix(a, b, c)
    if c >= 0x80000000 then c = c - 0x100000000 end
    memo[s] = c
    return c
  end
  __ydwe_sh128 = sh128
  rawset(G, "StringHash", sh128)
  if __rawnat then __rawnat["StringHash"] = sh128 end
  if __orig then __orig["StringHash"] = sh128 end
end





do
  local fog = rawget(G, "SetTerrainFogEx")
  if type(fog) == "function" then
    local function fog_ex(style, zstart, zend, density, r, g, b)
      if type(zstart) == "number" and type(zend) == "number" and zend <= zstart then
        zstart, zend = 1000000.0, 1000001.0
      end
      return fog(style, zstart, zend, density, r, g, b)
    end
    __ydwe_fog_ex = fog_ex
    rawset(G, "SetTerrainFogEx", fog_ex)
    if __rawnat and __rawnat["SetTerrainFogEx"] then __rawnat["SetTerrainFogEx"] = fog_ex end
    if __orig and __orig["SetTerrainFogEx"] then __orig["SetTerrainFogEx"] = fog_ex end
  end
end

__ydwe_fonte = __ydwe_fonte or {}
__ydwe_forma = __ydwe_forma or {}
__ydwe_dados = __ydwe_dados or {}
__ydwe_moldes = __ydwe_moldes or {}
__ydwe_falta = {}
__ydwe_carregados = {}

local function chave(n)
  n = sgsub(n, "/", "\\")
  return slower(n)
end

local function errh(e)
  if debug and debug.traceback then return tostring(debug.traceback(e, 2)) end
  return tostring(e)
end




local LENV = {}
for _, k in ipairs({ "assert", "error", "ipairs", "next", "pairs", "pcall", "print", "rawequal", "rawget", "rawlen",
    "rawset", "select", "setmetatable", "getmetatable", "tonumber", "tostring", "type", "xpcall", "string", "table",
    "math", "coroutine", "utf8", "os", "debug", "collectgarbage" }) do
  LENV[k] = rawget(G, k)
end



for _, k in ipairs({ "math", "table", "os", "coroutine", "utf8" }) do
  local orig = rawget(G, k)
  if type(orig) == "table" then
    local copia = {}
    for nome, v in pairs(orig) do copia[nome] = v end
    LENV[k] = copia
  end
end

do
  local m = LENV.math
  local semente = 0
  local rs = m.randomseed
  m.randomseed = function(s, ...)
    semente = tonumber(s) or 0
    if rs then return rs(s, ...) end
  end
  m.getrandomseed = function() return semente end





  local rnd = m.random
  local function por_float(a, b, erro)
    if type(a) ~= "number" or type(b) ~= "number" then error(erro, 3) end
    a, b = math.ceil(a), math.floor(b)
    if a > b then error(erro, 3) end
    local x = math.floor(a + rnd() * ((b + 0.0) - a + 1.0))
    if x < a then x = a elseif x > b then x = b end
    return math.tointeger(x) or x
  end
  m.random = function(...)
    local n = select("#", ...)
    if n == 0 then return rnd() end
    local ok, r = pcall(rnd, ...)
    if ok then return r end
    if n == 1 then return por_float(1, (...), r) end
    local a, b = ...
    return por_float(a, b, r)
  end
end





if math.maxinteger < 2^40 then
  local s0 = rawget(G, "string")
  local function fmt(f) return type(f) == "string" and (sgsub(f, "([iI])8", "%14")) or f end
  local proprio = {
    pack = function(f, ...) return s0.pack(fmt(f), ...) end,
    unpack = function(f, ...) return s0.unpack(fmt(f), ...) end,
    packsize = function(f) return s0.packsize(fmt(f)) end,
  }
  LENV.string = setmetatable(proprio, { __index = s0, __newindex = function(_, k, v) s0[k] = v end })
end


do
  local d = rawget(G, "debug")
  if type(d) == "table" then
    local copia = {}
    for nome, v in pairs(d) do copia[nome] = v end
    copia.sethook = function() end
    copia.gethook = function() return nil end
    LENV.debug = copia
  end
end
LENV._G = LENV
LENV._VERSION = "Lua 5.3"
LENV.print = function(...) end
LENV.collectgarbage = function(op) if op == "count" then return 0, 0 end return 0 end


do
  local tonumber0 = tonumber
  LENV.tonumber = function(v, base)
    if base == nil then return tonumber0(v) end
    return tonumber0(v, base)
  end
end
__LENV = LENV

local function lload(chunk, nome, modo, ...)
  local env = LENV
  if select("#", ...) > 0 then env = ... end
  if type(chunk) == "string" and ssub(chunk, 1, 4) == "\27Lua" then return nil, "binary chunk not supported" end
  return load(chunk, nome, "t", env)
end
LENV.load = lload
LENV.loadstring = nil
LENV.dofile = function(n) error("dofile: no file system", 2) end
LENV.loadfile = function(n) return nil, "no file system" end


local function arquivo_lido(d)
  local pos = 1
  local f = {}
  function f:read(fmt)
    fmt = fmt or "l"
    if type(fmt) == "string" then fmt = sgsub(fmt, "^%*", "") end
    if pos > #d then return nil end
    if fmt == "a" then local r = ssub(d, pos) pos = #d + 1 return r end
    if type(fmt) == "number" then local r = ssub(d, pos, pos + fmt - 1) pos = pos + fmt return r end
    local fim = sfind(d, "\n", pos, true)
    local r = ssub(d, pos, (fim or #d + 1) - 1)
    pos = (fim or #d) + 1
    if fmt == "L" and fim then r = r .. "\n" end
    if fmt ~= "L" then r = sgsub(r, "\r$", "") end
    return r
  end
  function f:lines(fmt) return function() return f:read(fmt) end end
  function f:seek(base, off)
    off = off or 0
    if base == "set" then pos = off + 1 elseif base == "end" then pos = #d + off + 1 elseif base == "cur" then pos = pos + off end
    return pos - 1
  end
  function f:close() return true end
  function f:write() return nil, "read only" end
  return f
end
LENV.io = { open = function(nome, modo)
              if type(nome) ~= "string" or (type(modo) == "string" and sfind(modo, "[wa+]")) then return nil, "no file system" end
              local d = __ydwe_dado_lido and __ydwe_dado_lido(nome)
              if type(d) ~= "string" then return nil, nome .. ": No such file or directory" end
              return arquivo_lido(d)
            end,
            lines = function() return function() return nil end end,
            write = function() end, read = function() return nil end, close = function() end,
            stdout = { write = function() end }, stderr = { write = function() end } }







local package = { loaded = {}, preload = {}, path = "?.lua;?\\init.lua", cpath = "", config = "\\\n;\n?\n!\n-\n",
                  searchers = {
                    function(n) return "\n\tno file '" .. tostring(n) .. "'" end,
                    function(n) return "\n\tno file '" .. tostring(n) .. "'" end,
                    function(n) return "\n\tno file '" .. tostring(n) .. "'" end,
                    function(n) return "\n\tno file '" .. tostring(n) .. "'" end } }
LENV.package = package

local function acha(nome)
  local base = sgsub(nome, "%.", "\\")
  local function tenta(molde)
    local k = chave((sgsub(molde, "%?", (sgsub(base, "%%", "%%%%")))))
    if __ydwe_forma[k] then return k end
    k = chave((sgsub(molde, "%?", (sgsub(nome, "%%", "%%%%")))))
    if __ydwe_forma[k] then return k end
  end
  local p = package.path
  if type(p) == "string" then
    for molde in sgmatch(p, "[^;]+") do
      local k = tenta(molde)
      if k then return k end
    end
  end
  for i = 1, #__ydwe_moldes do
    local k = tenta(__ydwe_moldes[i])
    if k then return k end
  end
  local k = chave(nome)
  if __ydwe_forma[k] then return k end
  return nil
end
__ydwe_acha = acha

local compilado = {}
local function compila(k)
  local f = compilado[k]
  if f then return f end
  local src = __ydwe_fonte[k]
  if src == nil then return nil, "no source" end
  local g, e
  if __ydwe_forma[k] == "t" then
    g, e = load(src, "@" .. k, "t", LENV)
    if not g then return nil, e end
    f = function(_, ...) return g(...) end
  else
    g, e = load(src, "@" .. k, "t", G)
    if not g then return nil, e end
    f = g()
  end
  compilado[k] = f
  __ydwe_fonte[k] = nil
  return f
end

local ja_logado = {}
local function require(nome)
  if type(nome) ~= "string" then error("bad argument #1 to 'require' (string expected)", 2) end
  local m = package.loaded[nome]
  if m ~= nil then return m end
  local pre = package.preload[nome]
  if pre ~= nil then
    local r = pre(nome)
    if r == nil then r = package.loaded[nome] end
    if r == nil then r = true end
    package.loaded[nome] = r
    return r
  end
  local k = acha(nome)
  if k == nil then
    __ydwe_falta[nome] = (__ydwe_falta[nome] or 0) + 1
    error("module '" .. nome .. "' not found", 2)
  end
  local f, e = compila(k)
  if not f then error("module '" .. nome .. "': " .. tostring(e), 2) end
  __ydwe_carregados[#__ydwe_carregados + 1] = nome

  local ok, r = xpcall(f, errh, LENV, nome, k)
  if not ok then
    local linha = string.match(tostring(r), "^[^\n]*")
    if not ja_logado[linha] then
      ja_logado[linha] = true
      __logerr("require " .. nome .. ": " .. tostring(r))
    end
    error(r, 0)
  end
  if r == nil then r = package.loaded[nome] end
  if r == nil then r = true end
  package.loaded[nome] = r
  return r
end
LENV.require = require
__ydwe_require = require


local function stub_do_modulo(k)
  return "return __ydwe_roda(" .. string.format("%q", k) .. ", ...)"
end
function __ydwe_roda(k, ...)
  local f, e = compila(k)
  if not f then error(e, 2) end
  return f(LENV, ...)
end
LENV.__ydwe_roda = __ydwe_roda




local h2i, i2h = __h2i, __i2hf
local parse_sig = __parse_sig





local gid_nativo = (__rawnat and __rawnat["GetHandleId"]) or rawget(G, "GetHandleId")
local function enum_id(v)
  if v == nil then return 0 end
  if type(v) == "number" then return v end
  return gid_nativo(v) or 0
end
__ydwe_enum_id = enum_id

local vazio_de = { I = 0, R = 0.0, B = false, S = "", H = 0 }
local function para_lua(nome, f)
  local sg = parse_sig(nome)
  if not sg then
    return function(...)
      local r = f(...)
      if type(r) == "userdata" then return h2i(r) end
      return r
    end
  end
  local params, n, retH = sg.params, sg.n, (sg.ret == "H")


  local enums = __sig_enum and __sig_enum[nome]
  local conv_cache = {}
  local function enum_de(cv, v)
    local c = conv_cache[cv]
    if c == nil then c = {} conv_cache[cv] = c end
    local h = c[v]
    if h == nil then
      local f = rawget(G, cv)
      if type(f) ~= "function" then return v end
      h = f(math.tointeger(v) or v)
      c[v] = h
    end
    return h
  end



  local algum = false
  for i = 1, n do
    local p = params[i]
    if p == "H" or p == "I" or p == "R" or p == "B" then algum = true end
  end
  if not algum then
    if retH and enums and enums.ret then return function(...) return enum_id(f(...)) end end
    if retH then return function(...) return h2i(f(...)) end end
    return f
  end
  return function(...)
    local a = { ... }
    for i = 1, n do
      local p, v = params[i], a[i]
      if p == "H" then
        if enums and enums[i] and type(v) == "number" then a[i] = enum_de(enums[i], v) else a[i] = i2h(v) end
      elseif p == "I" then
        if type(v) == "string" then a[i] = string2id(v) elseif v == nil then a[i] = 0
        elseif math.type(v) == "float" then



          local t = v >= 0 and math.floor(v) or math.ceil(v)
          a[i] = math.tointeger(t) or 0
        end
      elseif p == "R" then
        if v == nil then a[i] = 0.0 end
      elseif p == "B" then
        a[i] = v and true or false
      end
    end



    local ok, r = pcall(f, unpack(a, 1, n))
    if not ok then
      if type(r) == "string" and sfind(r, "bad argument", 1, true) and sfind(r, " expected", 1, true) then
        local k = "wrong handle type." .. tostring(nome)
        __ydwe_ausente[k] = (__ydwe_ausente[k] or 0) + 1
        return vazio_de[sg.ret]
      end
      error(r, 0)
    end
    if retH and enums and enums.ret then return enum_id(r) end
    if retH then return h2i(r) end
    return r
  end
end

local function para_jass(nome, f)
  local sg = parse_sig(nome)
  if not sg then return f end
  local params, n, retH = sg.params, sg.n, (sg.ret == "H")
  return function(...)
    local a = { ... }
    for i = 1, n do if params[i] == "H" then a[i] = h2i(a[i]) end end
    local r = f(unpack(a, 1, n))
    if retH then return i2h(r) end
    return r
  end
end
__ydwe_para_lua, __ydwe_para_jass = para_lua, para_jass




local i32_conv = {}
do
  local F = __ydwe_i32 or {}
  local C, A, T = F.combat or 1, F.armor or 1, F.attribute or 1
  local function vital(s)
    return s == UNIT_STATE_LIFE or s == UNIT_STATE_MAX_LIFE or s == UNIT_STATE_MANA or s == UNIT_STATE_MAX_MANA
  end
  local function baixa(v, f, vida)
    v = (tonumber(v) or 0) / f
    if vida and v > 0 and v < 1 then v = 1 end
    return v
  end
  local function int(x) return math.tointeger(math.floor(x + 0.5)) or 0 end
  local function def(nome, fazer) local f = rawget(G, nome) if type(f) == "function" then i32_conv[nome] = fazer(f) end end
  if C ~= 1 then
    def("GetUnitState", function(f) return function(u, s) local v = f(u, s) if vital(s) then return v * C end return v end end)
    def("SetUnitState", function(f) return function(u, s, v)
      if vital(s) then v = baixa(v, C, s == UNIT_STATE_LIFE) end
      return f(u, s, v)
    end end)
    def("GetWidgetLife", function(f) return function(w) return f(w) * C end end)
    def("SetWidgetLife", function(f) return function(w, v) return f(w, baixa(v, C, true)) end end)
    def("GetDestructableLife", function(f) return function(d) return f(d) * C end end)
    def("SetDestructableLife", function(f) return function(d, v) return f(d, baixa(v, C, true)) end end)
    def("GetDestructableMaxLife", function(f) return function(d) return f(d) * C end end)
    def("SetDestructableMaxLife", function(f) return function(d, v) return f(d, baixa(v, C, true)) end end)
    def("GetEventDamage", function(f) return function() return f() * C end end)
    def("BlzSetEventDamage", function(f) return function(v) return f((tonumber(v) or 0) / C) end end)
    def("UnitDamageTarget", function(f) return function(u, t, v, ...) return f(u, t, (tonumber(v) or 0) / C, ...) end end)
    def("UnitDamagePoint", function(f) return function(u, d, r, x, y, v, ...)
      return f(u, d, r, x, y, (tonumber(v) or 0) / C, ...)
    end end)
    def("BlzGetUnitMaxHP", function(f) return function(u) return int(f(u) * C) end end)
    def("BlzSetUnitMaxHP", function(f) return function(u, v) return f(u, int(baixa(v, C, true))) end end)
    def("BlzGetUnitMaxMana", function(f) return function(u) return int(f(u) * C) end end)
    def("BlzSetUnitMaxMana", function(f) return function(u, v) return f(u, int((tonumber(v) or 0) / C)) end end)
    def("BlzGetUnitBaseDamage", function(f) return function(u, i) return int(f(u, i) * C) end end)
    def("BlzSetUnitBaseDamage", function(f) return function(u, v, i) return f(u, int((tonumber(v) or 0) / C), i) end end)
  end
  if A ~= 1 then
    def("BlzGetUnitArmor", function(f) return function(u) return f(u) * A end end)
    def("BlzSetUnitArmor", function(f) return function(u, v) return f(u, (tonumber(v) or 0) / A) end end)
  end
  if T ~= 1 then
    for _, n in ipairs({ "GetHeroStr", "GetHeroAgi", "GetHeroInt" }) do
      def(n, function(f) return function(u, b) return int(f(u, b) * T) end end)
    end
    for _, n in ipairs({ "SetHeroStr", "SetHeroAgi", "SetHeroInt" }) do
      def(n, function(f) return function(u, v, p) return f(u, int((tonumber(v) or 0) / T), p) end end)
    end
  end





  local id_nativo = (__rawnat and __rawnat.GetHandleId) or GetHandleId
  local function id_estado(s)
    if type(s) == "number" then return s end
    local ok, i = pcall(id_nativo, s)
    return ok and i or -1
  end
  local function da_camada(n)
    local f = __JENV and rawget(__JENV, n)
    if type(f) == "function" then return f end
    return nil
  end
  local g0 = i32_conv.GetUnitState or rawget(G, "GetUnitState")
  local s0 = i32_conv.SetUnitState or rawget(G, "SetUnitState")
  if type(g0) == "function" and type(s0) == "function" then
    i32_conv.GetUnitState = function(u, s)
      local id = id_estado(s)
      local f = id >= 0x10 and da_camada("DB_estado_le")
      if f then return f(u, id) end
      return g0(u, s)
    end
    i32_conv.SetUnitState = function(u, s, v)
      local id = id_estado(s)
      if id >= 0x10 then
        local f = da_camada("DB_estado_set")
        if f then return f(u, id, tonumber(v) or 0.0) end
      elseif id == 1 or id == 3 then
        local f = da_camada(id == 1 and "DB_estado_max_vida" or "DB_estado_max_mana")
        if f then return f(u, baixa(v, C, false)) end
      end
      return s0(u, s, v)
    end
  end
end
__ydwe_i32_conv = i32_conv

local function do_jass(nome)
  local c = i32_conv[nome]
  if c then return c end
  local env = __JENV
  local v = env and rawget(env, nome)
  if v == nil then v = rawget(G, nome) end
  return v
end


__ydwe_ausente = {}
local function ausente(lib, nome)
  local k = lib .. "." .. tostring(nome)
  __ydwe_ausente[k] = (__ydwe_ausente[k] or 0) + 1
end
local function tabela_de_funcoes(achar, lib)
  return setmetatable({}, { __index = function(t, nome)
    local v, assina = achar(nome)
    if v == nil then ausente(lib, nome) return nil end
    if type(v) ~= "function" then
      if __enum_globais and __enum_globais[nome] then return enum_id(v) end
      return v
    end
    local w = para_lua(assina or nome, v)
    rawset(t, nome, w)
    return w
  end })
end



local smatch_ = string.match
local inertes = {}

local japi_registrada = {}
__ydwe_japi_registrada = japi_registrada





local VERBO_JAPI = {}
for v in ([[Get Set Create Destroy Is Has Add Remove Clear Show Hide Enable Disable Load Save Send Register Unregister
  Find Bind UnBind Unbind Cage Click Reset Display Blend Dclare Declare Mat Sync Request Open Close Play Stop Start Pause
  Resume Exec Execute Call Run Check Can Trigger Post Hook Unhook Lock Unlock Copy Write Read Print Log Draw Release Flush
  Store Restore Select Issue Apply Toggle Convert Begin End Refresh Sort Insert Delete Modify Replace Update]]):gmatch("%a+") do
  VERBO_JAPI[v] = true
end
local PREFIXO_JAPI = { "DzAPI_Map_", "DzAPI_", "KKApi", "KKAPI", "YDWE", "YD", "EX", "Ex", "Dz", "KK", "MH", "Japi",
  "JAPI" }
local FAMILIA_JAPI = { "SimpleFontString", "SimpleTexture", "SimpleFrame", "Simple", "Frame", "Effect", "Ability",
  "Mouse", "Game", "Map", "Player", "Window" }
local function tem_cara_de_japi(nome)
  if type(nome) ~= "string" or not smatch_(nome, "^%u") then return false end
  local function verbo(resto)
    local v = smatch_(resto, "^(%u%l+)")
    return v ~= nil and VERBO_JAPI[v] == true
  end
  local function sem(lista, s)
    for _, p in ipairs(lista) do
      if #s > #p and s:sub(1, #p) == p then return s:sub(#p + 1) end
    end
    return nil
  end
  local s1 = sem(PREFIXO_JAPI, nome) or nome
  if verbo(s1) then return true end
  local s2 = sem(FAMILIA_JAPI, s1)
  return s2 ~= nil and verbo(s2)
end
__ydwe_cara_de_japi = tem_cara_de_japi
local function inerte_japi(nome)
  local f = inertes[nome]
  if f == nil then
    local k = "inerte." .. tostring(nome)
    f = function()
      __ydwe_ausente[k] = (__ydwe_ausente[k] or 0) + 1
      return 0
    end
    inertes[nome] = f
  end
  return f
end




local CRIA_QUADRO = { DzCreateFrameByTagName = 3, DzCreateFrame = 2, DzCreateSimpleFrame = 2, CreateFrameByTagName = 3 }


__ydwe_sprites = __ydwe_sprites or {}
local function pai_padrao(nome, f)
  local pos = CRIA_QUADRO[nome]
  if not pos or type(f) ~= "function" then return f end
  return function(...)
    local a = table.pack(...)
    if a[pos] == nil or a[pos] == 0 then
      local ui = do_jass("DzGetGameUI")
      if type(ui) == "function" then a[pos] = ui() end
    end
    local r = f(table.unpack(a, 1, math.max(a.n, pos)))
    if (nome == "DzCreateFrameByTagName" or nome == "CreateFrameByTagName") and a[1] == "SPRITE" and r and r ~= 0 then
      __ydwe_sprites[r] = true
    end
    return r
  end
end

local SOBREPOE = { FrameSetAlpha = true, FrameShow = true, GetTriggerKey = true }





local HORA_REDE_BASE = 20454 * 86400
local function hora_da_rede()
  local clk = rawget(G, "__clock")
  local s = HORA_REDE_BASE + math.floor(type(clk) == "function" and (clk() or 0) or 0)
  local dias, resto = s // 86400, s % 86400

  local z = dias + 719468
  local era = (z >= 0 and z or z - 146096) // 146097
  local doe = z - era * 146097
  local yoe = (doe - doe // 1460 + doe // 36524 - doe // 146096) // 365
  local doy = doe - (365 * yoe + yoe // 4 - yoe // 100)
  local mp = (5 * doy + 2) // 153
  local d = doy - (153 * mp + 2) // 5 + 1
  local m = mp < 10 and mp + 3 or mp - 9
  local y = yoe + era * 400 + (m <= 2 and 1 or 0)
  return string.format("%04d-%02d-%02d %02d:%02d:%02d", y, m, d, resto // 3600, resto % 3600 // 60, resto % 60)
end
__ydwe_hora_da_rede = hora_da_rede
local function do_japi(nome)
  if SOBREPOE[nome] and __ydwe_japi_extra and __ydwe_japi_extra[nome] then return __ydwe_japi_extra[nome], nome end
  local v = do_jass(nome)


  if v ~= nil and __ydwe_stubs and __ydwe_stubs[nome] and type(nome) == "string" then
    local dz = do_jass("Dz" .. nome)
    if dz ~= nil and not __ydwe_stubs["Dz" .. nome] then return pai_padrao("Dz" .. nome, dz), "Dz" .. nome end
    local extra = __ydwe_japi_extra and __ydwe_japi_extra[nome]
    if extra ~= nil then return extra, nome end
  end
  if v ~= nil then
    if CRIA_QUADRO[nome] then return pai_padrao(nome, v), nome end
    if type(nome) == "string" and CRIA_QUADRO["Dz" .. nome] and v == do_jass("Dz" .. nome) then
      return pai_padrao("Dz" .. nome, v), nome
    end
    return v, nome
  end
  if type(nome) == "string" then
    v = do_jass("Dz" .. nome)
    if v ~= nil then return pai_padrao("Dz" .. nome, v), "Dz" .. nome end
    v = __ydwe_japi_extra and __ydwe_japi_extra[nome]
    if v ~= nil then return v, nome end



    if japi_registrada[nome] then return nil end


    if nome == "EXNetGetTime" then return hora_da_rede, nome end


    if not tem_cara_de_japi(nome) then return nil end
    return inerte_japi(nome), nome
  end
  return nil
end
__ydwe_do_japi = do_japi

local japi = tabela_de_funcoes(do_japi, "japi")
local dzapi = tabela_de_funcoes(do_japi, "dzapi")
local ai = tabela_de_funcoes(function(n) return rawget(G, n) end, "ai")

__ydwe_plataforma = __ydwe_plataforma or {}

local function nativa_comum(n)



  if __hook and __orig and __hook[n] ~= nil and __orig[n] ~= nil then return __orig[n] end
  local v = i32_conv[n] or rawget(G, n)
  if v == nil and __ydwe_plataforma[n] and __JENV then v = rawget(__JENV, n) end
  return v
end



local globais_jass
local function comum_ou_global(n)
  local v = nativa_comum(n)
  if v == nil and __JENV and type(n) == "string" then
    local g = rawget(__JENV, n)
    if g ~= nil and type(g) ~= "function" then return globais_jass[n] end
  end
  return v
end
local comum = tabela_de_funcoes(comum_ou_global, "common")


getmetatable(comum).__pairs = function(t)
  local nomes, i = {}, 0
  for n in pairs(__sig or {}) do
    if type(rawget(G, n)) == "function" or (__ydwe_plataforma[n] and type(nativa_comum(n)) == "function") then
      nomes[#nomes + 1] = n
    end
  end
  table.sort(nomes)
  return function()
    i = i + 1
    local n = nomes[i]
    if n == nil then return nil end
    return n, t[n]
  end, t, nil
end


local code = setmetatable({}, {
  __index = function(t, nome)
    local v = do_jass(nome)
    if type(v) ~= "function" then return v end
    return para_lua(nome, v)
  end,
  __newindex = function(t, nome, f)
    local env = __JENV or G
    if type(f) == "function" then
      rawset(env, nome, __wrap(para_jass(nome, f)))
    else
      rawset(env, nome, f)
    end
  end,
})


local gl_arr_cache = {}







local MARCA_NUM = {}
local function para_handle(v, de_handle)
  if type(v) ~= "number" then return v end
  if v == 0 then return nil end
  local h = de_handle and i2h(v) or nil
  if h == nil and (not de_handle or (v > 0 and v < 0x100000)) then h = setmetatable({ n = v }, MARCA_NUM) end
  return h
end
local function marcado(v)
  if type(v) == "table" and getmetatable(v) == MARCA_NUM then return v.n end
  return nil
end


local runtime_ref
local function nulo_handle()
  if runtime_ref and (tonumber(runtime_ref.handle_level) or 0) >= 1 then return nil end
  return 0
end
local function arr_handle(nome, arr)
  local c = gl_arr_cache[nome]
  if c and c.arr == arr then return c.proxy end
  local proxy = setmetatable({}, {
    __index = function(_, i)
      local x = arr[i]
      if x == nil then return nulo_handle() end
      return marcado(x) or h2i(x)
    end,
    __newindex = function(_, i, v) arr[i] = para_handle(v, true) end,
  })
  gl_arr_cache[nome] = { arr = arr, proxy = proxy }
  return proxy
end
local globals = setmetatable({}, {
  __index = function(t, k)
    local env = __JENV
    if env == nil then return nil end
    local v = env[k]
    local n = marcado(v)
    if n then return n end
    if __enum_globais and __enum_globais[k] then return enum_id(v) end
    if __handle_globals[k] then

      if v ~= nil and type(v) ~= "number" then return h2i(v) end
      if v == nil then return nulo_handle() end
      return v
    end
    if __code_globals and __code_globals[k] then return v or 0 end
    if __handle_arrays and __handle_arrays[k] and type(v) == "table" then return arr_handle(k, v) end
    return v
  end,
  __newindex = function(t, k, v)
    local env = __JENV
    if env == nil then return end
    if __handle_globals[k] then
      v = para_handle(v, true)
    elseif __code_globals and __code_globals[k] then
      v = para_handle(v, false)
    end
    env[k] = v
  end,


  __pairs = function(t)


    local nomes, vistos, i = { }, { _G = true, _ENV = true, _VERSION = true }, 0
    local function junta(env, so_do_mapa)
      if type(env) ~= "table" then return end
      for k, v in next, env do
        local tv = type(v)
        if type(k) == "string" and not vistos[k] and tv ~= "function" and smatch_(k, "^[%a_][%w_]*$")
            and string.sub(k, 1, 2) ~= "__" and (tv ~= "table" or (so_do_mapa and rawget(G, k) == nil))
            and (not so_do_mapa or rawget(G, k) == nil) then
          vistos[k] = true
          nomes[#nomes + 1] = k
        end
      end
    end
    junta(__JENV, true)
    junta(G, false)

    for k in pairs(__code_globals or {}) do
      if not vistos[k] and (__JENV == nil or rawget(__JENV, k) == nil) then
        vistos[k] = true
        nomes[#nomes + 1] = k
      end
    end
    table.sort(nomes)
    return function()
      i = i + 1
      local n = nomes[i]
      if n == nil then return nil end
      return n, t[n]
    end, t, nil
  end,
})
globais_jass = globals


local function slk_view(raw)
  local cache = {}


  local recmt = { __index = function(t, k)
    local rec = rawget(t, "__rec")
    local v
    if type(k) == "string" then v = rec[slower(k)] else v = rec[k] end
    if v == "-" then return "0" end
    return v
  end, __pairs = function(t) return next, rawget(t, "__rec"), nil end }
  local function reg(sid)
    local c = cache[sid]
    if c ~= nil then return c or nil end
    local rec = raw[sid]
    if rec == nil then cache[sid] = false return nil end
    c = setmetatable({ __rec = rec }, recmt)
    cache[sid] = c
    return c
  end
  return setmetatable({}, {
    __index = function(t, id) return reg(__id2s(id)) end,
    __pairs = function(t)
      local k = nil
      return function()
        k = next(raw, k)
        if k == nil then return nil end
        return k, reg(k)
      end, t, nil
    end,
  })
end
local slkraw = __slk_raw or {}
local slk = {}
for _, tipo in ipairs({ "unit", "ability", "item", "buff", "upgrade", "doodad", "destructable", "misc" }) do
  slkraw[tipo] = slkraw[tipo] or {}
  slk[tipo] = slk_view(slkraw[tipo])
end


local salvos = {}
__ydwe_salvos_hist = __ydwe_salvos_hist or {}

__ydwe_original = __ydwe_original or {}
local MARCA_ORIGINAL = "--ydwe-original:"

function __ydwe_original_de(s, qual)
  if type(s) ~= "string" or ssub(s, 1, #MARCA_ORIGINAL) ~= MARCA_ORIGINAL then return nil end
  local fim = sfind(s, "\n", #MARCA_ORIGINAL + 1, true)
  local e = fim and __ydwe_original[ssub(s, #MARCA_ORIGINAL + 1, fim - 1)]
  if not e then return nil end
  if qual == 2 then return e[2] end
  return (sgsub(e[1], "%x%x", function(h) return string.char(tonumber(h, 16)) end))
end
local storm = {
  load = function(nome)
    if type(nome) ~= "string" then return nil end
    local k = chave(nome)
    if salvos[k] ~= nil then return salvos[k] end
    local d = __ydwe_dados[k]
    if d ~= nil then return d end



    local marca = __ydwe_original[k] ~= nil and (MARCA_ORIGINAL .. k .. "\n") or ""
    if __ydwe_forma[k] ~= nil then return marca .. stub_do_modulo(k) end
    if marca ~= "" then return marca end
    return nil
  end,
  save = function(nome, dado)
    if type(nome) ~= "string" then return false end
    local k = chave(nome)
    salvos[k] = dado



    local lk = string.lower(k)




    local ext = ssub(lk, -4)
    if type(dado) == "string" and (ext == ".fdf" or ext == ".toc") then
      local h = __ydwe_salvos_hist[k]
      if h == nil then h = {} __ydwe_salvos_hist[k] = h end
      h[#h + 1] = dado
    end
    return true
  end,
  remove = function(nome) if type(nome) == "string" then salvos[chave(nome)] = nil end return true end,
}
storm.has = function(nome) return storm.load(nome) ~= nil end

__ydwe_dado_lido = function(nome)
  local k = chave(nome)
  if salvos[k] ~= nil then return salvos[k] end
  return __ydwe_dados[k]
end
storm.import = storm.load
storm.extract = function() return false end


local teclas = { BACKSPACE = 8, TAB = 9, ENTER = 13, RETURN = 13, SHIFT = 16, CTRL = 17, ALT = 18, PAUSE = 19,
  CAPSLOCK = 20, ESC = 27, ESCAPE = 27, SPACE = 32, PAGEUP = 33, PAGEDOWN = 34, END = 35, HOME = 36, LEFT = 37,
  UP = 38, RIGHT = 39, DOWN = 40, INSERT = 45, DELETE = 46 }
for i = 0, 9 do teclas[tostring(i)] = 48 + i end
for i = 65, 90 do teclas[string.char(i)] = i end
for i = 1, 12 do teclas["F" .. i] = 111 + i end
local message = {}
message.keyboard = message.keyboard or teclas
message.mouse = message.mouse or { LEFT = 1, RIGHT = 2, MIDDLE = 4 }







function __ydwe_sel_evento(lider)
  if not (GetTriggerEventId and GetTriggerPlayer and GetTriggerUnit) then return nil end
  local ok, ev = pcall(GetTriggerEventId)
  if not ok or ev == nil then return nil end
  local e = GetHandleId(ev)
  local sel = rawget(G, "EVENT_PLAYER_UNIT_SELECTED")
  local des = rawget(G, "EVENT_PLAYER_UNIT_DESELECTED")
  local eh_sel = sel ~= nil and e == GetHandleId(sel)
  local eh_des = des ~= nil and e == GetHandleId(des)
  if not (eh_sel or eh_des) or GetTriggerPlayer() ~= GetLocalPlayer() then return nil end
  local u = GetTriggerUnit()
  if eh_sel then return u or false end
  if u ~= nil and (lider == nil or lider == 0 or lider == u or lider == GetHandleId(u)) then return false end
  return nil
end
function __ydwe_selecao_local()
  local ev = __ydwe_sel_evento and __ydwe_sel_evento(nil)
  if ev == false then return nil end
  if ev then return ev end
  local u = __sel_first and __sel_first(GetLocalPlayer())
  if u == nil then
    local f = __JENV and rawget(__JENV, "DzGetSelectedLeaderUnit")
    if type(f) == "function" then u = f() end
  end
  if u == 0 then return nil end
  if type(u) == "number" then u = __i2hf and __i2hf(u) or nil end
  return u
end
message.selection = message.selection or function()
  local u = __ydwe_selecao_local()
  if u == nil then return 0 end
  return GetHandleId(u)
end






do
local COMANDOS = {}
for _, s in ipairs({ "Amov", "Aatk", "Astp", "Ahol", "Apat", "AHer", "Aloc", "Abdt", "Aneu", "Ane2", "Asel", "Adtg",
    "Aawa", "Ahar", "Arep", "Argd", "Aphx" }) do
  COMANDOS[(sbyte(s, 1) << 24) | (sbyte(s, 2) << 16) | (sbyte(s, 3) << 8) | sbyte(s, 4)] = true
end
local botoes_u, botoes_t, botoes_n = nil, nil, 0
local function cartao(u)
  local t = {}
  local px, py = rawget(G, "ABILITY_IF_BUTTON_POSITION_NORMAL_X"), rawget(G, "ABILITY_IF_BUTTON_POSITION_NORMAL_Y")
  local por_indice, id_de, campo = rawget(G, "BlzGetUnitAbilityByIndex"), rawget(G, "BlzGetAbilityId"),
                                   rawget(G, "BlzGetAbilityIntegerField")
  if not (px and py and por_indice and id_de and campo) then return t end
  for i = 0, 255 do
    local ok, a = pcall(por_indice, u, i)
    if not ok or a == nil then break end
    local id = id_de(a)
    if id and id ~= 0 and not COMANDOS[id] then
      local x, y = campo(a, px), campo(a, py)
      if x and y and x >= 0 and x <= 3 and y >= 0 and y <= 2 then
        t[x * 4 + y] = id
      end
    end
  end
  return t
end
message.button = message.button or function(x, y)
  local u = __ydwe_selecao_local()
  if u == nil or type(x) ~= "number" or type(y) ~= "number" then return 0, 0 end
  botoes_n = botoes_n + 1
  if u ~= botoes_u or botoes_t == nil or botoes_n > 24 then
    local ok, t = pcall(cartao, u)
    botoes_u, botoes_t, botoes_n = u, ok and t or {}, 0
  end
  local id = botoes_t[x * 4 + y]
  if id == nil then return 0, 0 end
  return id, 0
end
end
message.order_immediate = message.order_immediate or function(order, flag)
  if __local_order then __local_order("immediate", order, 0, 0, nil, flag) end
end
message.order_point = message.order_point or function(order, x, y, flag)
  if __local_order then __local_order("point", order, x, y, nil, flag) end
end
message.order_target = message.order_target or function(order, x, y, target, flag)
  if __local_order then __local_order("target", order, x, y, target, flag) end
end
message.order_enable_debug = function() end

message.load_window_infos = function() return {} end

message.origin_load = function(nome) return storm.load(nome) end

message.get_select_list = function()
  local u = message.selection()
  if u and u ~= 0 then return { u } end
  return {}
end




local function camera_local()
  if GetCameraEyePositionX == nil or GetCameraField == nil or CAMERA_FIELD_FIELD_OF_VIEW == nil then return nil end
  local ex, ey, ez = GetCameraEyePositionX(), GetCameraEyePositionY(), GetCameraEyePositionZ()
  local fx, fy, fz = GetCameraTargetPositionX() - ex, GetCameraTargetPositionY() - ey, GetCameraTargetPositionZ() - ez
  local nf = math.sqrt(fx * fx + fy * fy + fz * fz)
  if not nf or nf < 1e-6 then return nil end
  fx, fy, fz = fx / nf, fy / nf, fz / nf

  local rx, ry = fy, -fx
  local nr = math.sqrt(rx * rx + ry * ry)
  if nr < 1e-6 then return nil end
  rx, ry = rx / nr, ry / nr
  local ux, uy, uz = ry * fz, -rx * fz, rx * fy - ry * fx
  local t = math.tan((GetCameraField(CAMERA_FIELD_FIELD_OF_VIEW) or 1.22) / 2)
  if not t or t <= 0 then return nil end
  return { ex = ex, ey = ey, ez = ez, fx = fx, fy = fy, fz = fz, rx = rx, ry = ry, ux = ux, uy = uy, uz = uz, t = t,
           dist = nf }
end



VISTA_CY = 0.25
message.world_to_screen = function(x, y, z)
  local c = camera_local()
  if c == nil then return -1.0, -1.0, 0.0 end
  local vx, vy, vz = (x or 0) - c.ex, (y or 0) - c.ey, (z or 0) - c.ez
  local d = vx * c.fx + vy * c.fy + vz * c.fz
  if d <= 1e-3 then return -1.0, -1.0, 0.0 end
  local sx = (vx * c.rx + vy * c.ry) / (d * c.t)
  local sy = (vx * c.ux + vy * c.uy + vz * c.uz) / (d * c.t)






  return 0.4 + sx * 0.4, VISTA_CY - sy * 0.4, c.dist / d
end



message.unit_overhead = message.unit_overhead or function(h)
  local u = h
  if type(h) == "number" then u = __i2hf and __i2hf(h) or nil end
  if u == nil or u == 0 then return 0.0 end
  local ok, esc = pcall(BlzGetUnitRealField, u, UNIT_RF_SCALING_VALUE)
  if not ok or type(esc) ~= "number" or esc <= 0 then esc = 1.0 end
  local ok2, voo = pcall(GetUnitFlyHeight, u)
  if not ok2 or type(voo) ~= "number" then voo = 0.0 end
  return 200.0 * esc + voo
end

message.screen_to_world = function(sx, sy)
  local c = camera_local()
  if c == nil then return nil end
  local a, b = ((sx or 0.4) - 0.4) / 0.4 * c.t, (VISTA_CY - (sy or VISTA_CY)) / 0.4 * c.t
  local dx, dy, dz = c.fx + a * c.rx + b * c.ux, c.fy + a * c.ry + b * c.uy, c.fz + b * c.uz
  if dz >= -1e-6 then return nil end
  local k = -c.ez / dz
  return c.ex + k * dx, c.ey + k * dy, 0.0
end


local dbg = __dbg or {}
dbg.handle_ref = dbg.handle_ref or function() end
dbg.handle_unref = dbg.handle_unref or function() end
dbg.gchash = dbg.gchash or function() end
dbg.currentpos = dbg.currentpos or function() return "" end
dbg.handledef = function(h) return nil end
dbg.handlemax = function() return 0 end
dbg.handlecount = function() return 0 end
dbg.h2i = function(h) return h2i(h) end
dbg.i2h = function(i) return i end
dbg.functiondef = function() return nil end
dbg.globaldef = function() return nil end
dbg.handle_type = function() return nil end


local runtime = __rt_runtime or { handle_level = 0, sleep = false, console = false, version = 2 }
runtime.handle_level = runtime.handle_level or 0
runtime_ref = runtime
local console = { write = function(...) end, read = function() return nil end, enable = false }
local log = { path = "log\\ydwe.log", level = "error" }
for _, n in ipairs({ "trace", "debug", "info", "warn", "error", "fatal" }) do
  log[n] = function(...) end
end
setmetatable(log, { __call = function() end })






local lni = {}
do
  local sbyte, smatch = string.byte, string.match
  local ESC = { n = "\n", t = "\t", r = "\r", a = "\a", b = "\b", f = "\f", v = "\v", ["\\"] = "\\", ['"'] = '"',
                ["'"] = "'", ["\n"] = "\n" }
  local function apara(s) return (sgsub(sgsub(s, "^[ \t\r\n]+", ""), "[ \t\r\n]+$", "")) end
  local function analisa(buf, nome, main)
    local i, n = 1, #buf
    if ssub(buf, 1, 3) == "\239\187\191" then i = 4 end
    local function erro(msg) error(string.format("lni %s: %s (byte %d)", tostring(nome), msg, i), 0) end
    local function pula()
      while i <= n do
        local c = sbyte(buf, i)
        if c == 32 or c == 9 or c == 13 or c == 10 then
          i = i + 1
        elseif c == 45 and sbyte(buf, i + 1) == 45 then
          local e = sfind(buf, "\n", i, true)
          i = e and e + 1 or n + 1
        else
          break
        end
      end
    end
    local function longa()
      local _, e, eq = sfind(buf, "^%[(=*)%[", i)
      if not e then return nil end
      local fecha = "]" .. eq .. "]"
      local a = e + 1
      if sbyte(buf, a) == 13 then a = a + 1 end
      if sbyte(buf, a) == 10 then a = a + 1 end
      local f = sfind(buf, fecha, a, true)
      if not f then erro("unfinished long string") end
      i = f + #fecha
      return ssub(buf, a, f - 1)
    end
    local function curta(q)
      local out = {}
      i = i + 1
      while true do
        local c = ssub(buf, i, i)
        if c == "" then erro("unfinished string") end
        if c == q then i = i + 1 break end
        if c == "\\" then
          local d = ssub(buf, i + 1, i + 1)
          local num = smatch(buf, "^%d%d?%d?", i + 1)
          if num then
            out[#out + 1] = schar(tonumber(num))
            i = i + 1 + #num
          else
            out[#out + 1] = ESC[d] or d
            i = i + 2
          end
        else
          out[#out + 1] = c
          i = i + 1
        end
      end
      return table.concat(out)
    end
    local function chave()
      local q = ssub(buf, i, i)
      local salvo = i
      if q == "'" or q == '"' then
        local k = curta(q)
        local _, e = sfind(buf, "^[ \t\r\n]*=", i)
        if e and ssub(buf, e + 1, e + 1) ~= "=" then i = e + 1 return k end
        i = salvo
        return nil
      end
      local k, e = smatch(buf, "^([^ \t\r\n=,{}%[%]'\"]+)[ \t\r\n]*=()", i)
      if k and ssub(buf, e, e) ~= "=" then
        i = e
        return tonumber(k) or k
      end
      return nil
    end
    local valor
    local function tabela()
      i = i + 1
      local t, idx = {}, 0
      while true do
        pula()
        local c = ssub(buf, i, i)
        if c == "" then erro("unfinished table") end
        if c == "}" then i = i + 1 break end
        if c == "," or c == ";" then
          i = i + 1
        else
          local k = chave()
          if k ~= nil then
            t[k] = valor(true)
          else
            idx = idx + 1
            t[idx] = valor(true)
          end
        end
      end
      return t
    end
    valor = function(em_tabela)
      pula()
      local c = ssub(buf, i, i)
      if c == "{" then return tabela() end
      if c == "'" or c == '"' then return curta(c) end
      if c == "[" then
        local s = longa()
        if s then return s end
      end
      local cru = smatch(buf, em_tabela and "^[^,;}\r\n]*" or "^[^\r\n]*", i) or ""
      i = i + #cru
      local corte = sfind(cru, "--", 1, true)
      if corte then cru = ssub(cru, 1, corte - 1) end
      cru = apara(cru)
      if cru == "true" then return true end
      if cru == "false" then return false end
      if cru == "nil" then return nil end
      local num = tonumber(cru)
      if num ~= nil then return num end
      return cru
    end
    local cur = nil
    while true do
      pula()
      if i > n then break end
      local c = ssub(buf, i, i)
      if c == "[" then
        local q = ssub(buf, i + 1, i + 1)
        local sec
        if q == "'" or q == '"' then
          i = i + 1
          sec = curta(q)
          local _, e = sfind(buf, "^[ \t\r\n]*%]", i)
          if not e then erro("unfinished section name") end
          i = e + 1
        else
          local s = smatch(buf, "^%[([^%]\r\n]*)%]", i)
          if not s then erro("bad section") end
          i = i + #s + 2
          sec = apara(s)
        end
        cur = main[sec]
        if type(cur) ~= "table" then cur = {} main[sec] = cur end
      else
        local k = chave()
        if k == nil then
          local fim = sfind(buf, "\n", i, true)
          i = fim and fim + 1 or n + 1
        else
          local v = valor(false)
          if cur then cur[k] = v else main[k] = v end
        end
      end
    end
    return main
  end
  function lni.load(conteudo, nome, envs, ...)
    local main, default, enum
    if type(envs) == "table" and (envs[1] ~= nil or envs[2] ~= nil or envs[3] ~= nil) then
      main, default, enum = envs[1], envs[2], envs[3]
    elseif type(envs) == "table" and select("#", ...) == 0 and next(envs) ~= nil then
      main = envs
    end
    main = main or {}
    if type(conteudo) == "string" then analisa(conteudo, nome, main) end
    return main, default or {}, enum or {}
  end
  lni.loader = lni.load
  lni.searcher = function() return nil end
  lni.packager = function(_, ...) return ... end
  lni.set_marco = function() end
  lni.init = function() end
  setmetatable(lni, { __call = function(_, ...) return lni.load(...) end })
end

local bignum = __ydwe_bignum or {}


local function inerte(nome)
  local mt = {}
  mt.__index = function(t, k) return inerte(nome .. "." .. tostring(k)) end
  mt.__call = function() return 0 end
  return setmetatable({}, mt)
end


local function nulo(nome)
  local mt = {}
  mt.__index = function(t, k) return nulo(nome .. "." .. tostring(k)) end
  mt.__call = function()
    __ydwe_ausente[nome] = (__ydwe_ausente[nome] or 0) + 1
    return nulo(nome)
  end
  return setmetatable({}, mt)
end

local function memoria()

  return setmetatable({}, { __index = function() return 0 end, __newindex = function() end,
                            __call = function() return 0 end })
end
local ffi = { cdef = function() end, C = inerte("ffi.C"), load = function(n) return inerte("ffi." .. tostring(n)) end,
              new = function() return memoria() end, cast = function() return memoria() end,
              string = function() return "" end,
              typeof = function() return function() return {} end end, sizeof = function() return 4 end,
              copy = function() end, fill = function() end, gc = function(v) return v end, os = "Windows",
              arch = "x86", abi = function() return false end, istype = function() return false end }


local LUA_ANTIGO = { unpack = true, loadstring = true, setfenv = true, getfenv = true, module = true, bit32 = true,
                     newproxy = true, gcinfo = true, jit = true, bit = true, table = true, string = true, math = true }
local function anota_ausente(t, lib, funcao)


  local idx = function(_, k)
    ausente(lib, k)



    if funcao and k ~= "hook" and type(k) == "string" and smatch_(k, "^%l") and not LUA_ANTIGO[k] then
      return inerte_japi(lib .. "." .. k)
    end
    return nil
  end
  local mt = getmetatable(t)
  if mt == nil then
    setmetatable(t, { __index = idx })
  elseif mt.__index == nil then
    mt.__index = idx
  end
end
anota_ausente(message, "message", true)





do
  local instalado = false
  local TECLAS = { 8, 9, 13, 27, 32, 33, 34, 35, 36, 37, 38, 39, 40, 45, 46 }
  for c = 48, 57 do TECLAS[#TECLAS + 1] = c end
  for c = 65, 90 do TECLAS[#TECLAS + 1] = c end
  for c = 96, 105 do TECLAS[#TECLAS + 1] = c end
  for c = 112, 123 do TECLAS[#TECLAS + 1] = c end
  local METAS = { 0, 1, 2, 4 }
  local function chama(msg)
    local h = rawget(message, "hook")
    if type(h) ~= "function" then return end
    local ok, e = xpcall(h, errh, msg)
    if not ok then __logerr("message.hook: " .. tostring(e)) end
  end
  local function instala()
    if instalado then return end
    instalado = true
    local ok_api = pcall(function()
      local tk, tm = CreateTrigger(), CreateTrigger()
      __fixa_raiz(tk)
      __fixa_raiz(tm)
      local tipos = {}
      for _, c in ipairs(TECLAS) do tipos[#tipos + 1] = { c, ConvertOsKeyType(c) } end
      for i = 0, bj_MAX_PLAYER_SLOTS - 1 do
        local p = Player(i)
        if GetPlayerController(p) == MAP_CONTROL_USER and GetPlayerSlotState(p) == PLAYER_SLOT_STATE_PLAYING then
          for _, t in ipairs(tipos) do
            for _, m in ipairs(METAS) do
              BlzTriggerRegisterPlayerKeyEvent(tk, p, t[2], m, true)
              BlzTriggerRegisterPlayerKeyEvent(tk, p, t[2], m, false)
            end
          end
          TriggerRegisterPlayerEvent(tm, p, EVENT_PLAYER_MOUSE_DOWN)
          TriggerRegisterPlayerEvent(tm, p, EVENT_PLAYER_MOUSE_UP)
        end
      end
      TriggerAddAction(tk, function()
        if GetTriggerPlayer() ~= GetLocalPlayer() then return end
        local k, code = BlzGetTriggerPlayerKey(), 0
        for _, t in ipairs(tipos) do if t[2] == k then code = t[1] break end end
        chama({ type = BlzGetTriggerPlayerIsKeyDown() and "key_down" or "key_up", code = code,
                state = BlzGetTriggerPlayerMetaKey() })
      end)
      TriggerAddAction(tm, function()
        if GetTriggerPlayer() ~= GetLocalPlayer() then return end
        local b, code = BlzGetTriggerPlayerMouseButton(), 1
        if b == MOUSE_BUTTON_TYPE_RIGHT then code = 2 elseif b == MOUSE_BUTTON_TYPE_MIDDLE then code = 4 end
        chama({ type = GetTriggerEventId() == EVENT_PLAYER_MOUSE_DOWN and "mouse_down" or "mouse_up", code = code,
                state = 0, x = BlzGetTriggerPlayerMouseX(), y = BlzGetTriggerPlayerMouseY() })
      end)
    end)
    if not ok_api then __logerr("message.hook: the key events could not be registered") end
  end
  local mt = getmetatable(message)
  mt.__newindex = function(t, k, v)
    rawset(t, k, v)
    if k == "hook" and type(v) == "function" then instala() end
  end
end



anota_ausente(dbg, "debug")
anota_ausente(runtime, "runtime")
anota_ausente(console, "console")
anota_ausente(storm, "storm")

setmetatable(LENV, { __index = function(_, k) ausente("_G", k) return nil end })
do
  local jc = __jass
  local mt = getmetatable(jc)
  local idx = mt and mt.__index
  if type(idx) == "function" then
    mt.__index = function(t, k)
      local v = idx(t, k)
      if v == nil then ausente("common", k) end
      return v
    end
  end
end
package.loaded["jass.common"] = comum


package.preload["_require"] = function() return true end
package.preload["_curpath"] = function() return true end


if __ydwe_forma["plugin_main.lua"] == nil then package.preload["plugin_main"] = function() return true end end
package.loaded["jass.japi"] = japi
package.loaded["jass.dzapi"] = dzapi
package.loaded["jass.ai"] = ai
package.loaded["jass.code"] = code
package.loaded["jass.hook"] = __hook
package.loaded["jass.globals"] = globals
package.loaded["jass.slk"] = slk
package.loaded["jass.debug"] = dbg
package.loaded["jass.runtime"] = runtime
package.loaded["jass.console"] = console
package.loaded["jass.storm"] = storm
package.loaded["jass.message"] = message

__ydwe_message = message
package.loaded["jass.bignum"] = bignum
package.loaded["jass.lni"] = lni
package.loaded["jass.log"] = log


if rawget(LENV, "log") == nil then rawset(LENV, "log", log) end


if rawget(LENV, "error_handle") == nil then
  rawset(LENV, "error_handle", function(msg)
    if __logerr then __logerr(debug.traceback(tostring(msg), 2)) end
    return msg
  end)
end
package.loaded["jass.dll"] = inerte("jass.dll")
package.loaded["yasio"] = nulo("yasio")


package.loaded["jass.aegis"] = nulo("jass.aegis")
package.loaded["ffi"] = ffi
package.loaded["io"] = LENV.io
package.loaded["string"] = string
package.loaded["table"] = LENV.table
package.loaded["math"] = LENV.math
package.loaded["coroutine"] = LENV.coroutine
package.loaded["os"] = LENV.os
package.loaded["debug"] = LENV.debug
package.loaded["utf8"] = LENV.utf8
package.loaded["_G"] = LENV
__ydwe_libs = package.loaded



__ydwe_japi_extra = {}
do
  local X = __ydwe_japi_extra
  local function fh(id)
    local f = __JENV and rawget(__JENV, "DB_fh")
    if f == nil or id == nil or id == 0 then return nil end
    return f(id)
  end
  X.FrameSetLevel = function(f, l) local h = fh(f) if h then BlzFrameSetLevel(h, l) end end





  __ydwe_tamanho = {}
  do
    local function poe_tamanho(f, h, w, v)
      __ydwe_tamanho[f] = { w, v }
      local d = __JENV and rawget(__JENV, "DzFrameSetSize")
      if type(d) == "function" then d(f, w, v) else BlzFrameSetSize(h, w, v) end
    end
    X.FrameSetWidth = function(f, w)
      local h = fh(f)
      if not h then return end
      local t = __ydwe_tamanho[f]
      poe_tamanho(f, h, w, t and t[2] or BlzFrameGetHeight(h))
    end
    X.FrameSetHeight = function(f, v)
      local h = fh(f)
      if not h then return end
      local t = __ydwe_tamanho[f]
      poe_tamanho(f, h, t and t[1] or BlzFrameGetWidth(h), v)
    end
  end
  X.FrameGetWidth = function(f) local h = fh(f) if h then return BlzFrameGetWidth(h) end return 0.0 end
  X.FrameGetHeight = function(f) local h = fh(f) if h then return BlzFrameGetHeight(h) end return 0.0 end




  X.FrameSimpleBindFrame = function(simples, f)
    local hs, hf = fh(simples), fh(f)
    if hs == nil or hf == nil then return 0 end
    local pai = BlzFrameGetParent(hs) or hs
    BlzFrameSetParent(hf, pai)
    BlzFrameSetVisible(hf, true)
    return f
  end
  X.FrameSimpleUnBindFrame = function(f)
    local hf = fh(f)
    if hf then BlzFrameSetParent(hf, BlzGetOriginFrame(ORIGIN_FRAME_GAME_UI, 0)) end
  end


  X.FrameGetUnitButton = function()
    local o = __JENV and rawget(__JENV, "DB_origin")
    if o and ORIGIN_FRAME_PORTRAIT then return o(ORIGIN_FRAME_PORTRAIT, 0) end
    return 0
  end








  do
    local partes, n_parte = {}, 0
    local function parte(tipo, chave, texto)
      if chave == nil then return 0 end
      local k = tipo .. ":" .. tostring(chave)
      local f = partes[k]
      if f ~= nil then return f end
      local por_tipo = __JENV and rawget(__JENV, "DzCreateFrameByTagName")
      local do_fdf = __JENV and rawget(__JENV, "DzCreateFrame")
      local ui = __JENV and rawget(__JENV, "DzGetGameUI")
      if not ui or not (por_tipo or do_fdf) then return 0 end
      n_parte = n_parte + 1
      f = do_fdf and do_fdf("DevosModeloMoldura", ui(), 9000 + n_parte) or 0
      if (not f or f == 0) and por_tipo then f = por_tipo("FRAME", "ydwe_parte_" .. n_parte, ui(), "", 0) end
      if texto and f and f ~= 0 and por_tipo then

        local t = por_tipo("TEXT", "ydwe_parte_t" .. n_parte, f, "", 0)
        if t and t ~= 0 then
          local h = fh(t)
          if h then BlzFrameSetEnable(h, false) end
          f = t
        end
      end
      f = f or 0
      if f ~= 0 then partes[k] = f end
      return f
    end
    X.FrameGetButtonSimpleFrame = function(b) if not b or b == 0 then return 0 end return parte("quadro", b) end
    X.FrameGetButtonSimpleString = function(b) if not b or b == 0 then return 0 end return parte("texto", b, true) end
    X.FrameGetButtonCooldownModel = function(b) if not b or b == 0 then return 0 end return parte("recarga", b) end
    X.FrameGetInfoSelectButton = function(i) return parte("selecao", i) end
  end

  X.GetRealSelectItem = function() return 0 end


  X.SetUnitPressUIVisible = function() end
  X.UnlockFPS = function() end
  X.ReleaseAllModel = function() end

  X.GetUsedMemory2 = function() return math.floor(collectgarbage("count") * 1024) end
  X.FrameSetModelScale = function(f, a, b, c) local h = fh(f) if h then BlzFrameSetScale(h, a or 1.0) end end
  X.FrameSetModelSize = function(f, s) local h = fh(f) if h then BlzFrameSetScale(h, s or 1.0) end end

  local altura_fonte = {}
  X.FrameSetTextFont = function(f, font, altura, flags)
    local h = fh(f)
    if h then
      BlzFrameSetFont(h, font, altura, flags or 0)
      if type(altura) == "number" and altura > 0 then altura_fonte[f] = altura end
    end
  end
  X.FrameSetEditFocus = function(f, v) local h = fh(f) if h and BlzFrameSetFocus then BlzFrameSetFocus(h, v) end end


  X.DestroySimpleFrame = function(f)
    local d = __JENV and rawget(__JENV, "DzDestroyFrame")
    if type(d) == "function" and f ~= nil and f ~= 0 then d(f) return end
    local h = fh(f) if h then BlzDestroyFrame(h) end
  end
  X.GetTargetObject = function() return BlzGetMouseFocusUnit() end





  local function selecionada()
    local u = __sel_first and __sel_first(GetLocalPlayer())
    if u == nil then
      local f = __JENV and rawget(__JENV, "DzGetSelectedLeaderUnit")
      if type(f) == "function" then u = f() end
    end

    local ev = __ydwe_sel_evento and __ydwe_sel_evento(u)
    if ev == false then return 0 end
    if ev then return GetHandleId(ev) end
    if u == nil or u == 0 then return 0 end
    if type(u) == "number" then return u end
    return GetHandleId(u)
  end
  X.GetRealSelectUnit = selecionada
  X.GetPlayerSelectedUnit = function(p)
    if p == nil or p == GetLocalPlayer() then return selecionada() end
    return nil
  end
  X.SetOwner = function() end
  X.RegisterMessageEvent = function() end
  X.GetGameVersion = function() return 7000 end
  X.GetPluginVersion = function() return 0 end
  X.GetFps = function() return 60.0 end
  X.ShowFpsText = function() end
  X.GetMapName = function() return "" end
  X.GetMapPath = function() return "" end
  X.GetWar3Path = function() return "" end
  X.GetChatState = function() return false end

  X.GetTriggerKey = function()
    if __ydwe_tecla_wcb then return __ydwe_tecla_wcb end
    local d = __JENV and rawget(__JENV, "DzGetTriggerKey")
    if type(d) == "function" then return d() end
    return 0
  end
  X.SetHeroLevels = function() end
  X.EnableWideScreen = function() end
  X.VirtualMpqRegisterPath = function() end
  X.UnlockFps = function() end
  X.UnlockBlpSize = function() end
  X.EXSetItemColor = function() end



  X.EXBlendButtonIcon = function(base, icone, saida)
    if type(saida) ~= "string" then return false end
    local origem = (type(icone) == "string" and icone ~= "") and icone or base
    if type(origem) ~= "string" then return false end
    __ydwe_textura_apelido[saida] = __ydwe_textura_apelido[origem] or origem
    __ydwe_textura_apelido[string.lower(saida)] = __ydwe_textura_apelido[saida]
    return true
  end
  X.FrameGetModelAnimationName = function() return "" end















  __ydwe_modelos_quadro = __ydwe_modelos_quadro or {}
  __ydwe_modelo_ui = __ydwe_modelo_ui or {}
  local interno, multiplica, cam_o, cam_a, pedido, aplicado = {}, {}, {}, {}, {}, {}

  __ydwe_quadro_modelo = { interno = interno, pedido = pedido, aplicado = aplicado, cam_o = cam_o, cam_a = cam_a,
                           ancora = {}, solto = {}, vivo = {} }
  local ALTURA_UNIDADE = 240.0
  local VISTA_POR_DISTANCIA = 1.2
  local function modelo_de(f) return interno[f] or f end
  local function chave_modelo(m)
    local k = string.lower(m)
    k = (string.gsub(k, "/", "\\"))
    k = (string.gsub(k, "\\+", "\\"))
    k = (string.gsub(k, "%.mdl$", ".mdx"))
    return k
  end
  local function copia_ui(m)
    local t = __ydwe_modelo_ui
    if type(t) ~= "table" or type(m) ~= "string" or m == "" then return nil end
    return t[chave_modelo(m)]
  end
  local function refaz(f)
    local i = interno[f]
    local hf, hi = fh(f), i and fh(i)
    if not (hf and hi) then return end
    local alt = BlzFrameGetHeight(hf)
    if alt <= 0.005 then alt = 0.15 end
    local o, a = cam_o[f], cam_a[f]
    local esc, dx, dy, ponto = alt / ALTURA_UNIDADE, 0.0, 0.0, FRAMEPOINT_BOTTOM
    local p = pedido[f]
    local usa = p and p[1]
    if o and a then
      local vx, vy, vz = o[1] - a[1], o[2] - a[2], o[3] - a[3]
      local d = math.sqrt(vx * vx + vy * vy + vz * vz)
      if d > 1 then
        local m = multiplica[i] or 1.0
        esc = alt / (d * VISTA_POR_DISTANCIA)
        ponto = FRAMEPOINT_CENTER
        local copia = p and copia_ui(p[1])
        if copia and math.abs(vz) < math.sqrt(vx * vx + vy * vy) then
          usa = copia
          dx, dy = -(a[2] or 0) * esc * m, -(a[3] or 0) * esc * m
        else
          dx, dy = -(a[1] or 0) * esc * m, -(a[2] or 0) * esc * m
        end
      end
    end
    if p and usa ~= aplicado[f] then
      local set = __JENV and rawget(__JENV, "DzFrameSetModel")



      if type(set) == "function" then set(i, usa, 0, p[3] or 0) end


      if type(BlzFrameSetSpriteAnimate) == "function" then pcall(BlzFrameSetSpriteAnimate, hi, 2, 0) end
      aplicado[f] = usa
    end
    esc = esc * (multiplica[i] or 1.0)


    local med = usa and __ydwe_modelo_ui_medida and __ydwe_modelo_ui_medida[usa]




    local ha = fh(__ydwe_quadro_modelo.ancora[f])
    local alvo, pa = hf, ponto
    if med then
      esc = med[1] * alt * (multiplica[i] or 1.0)
      pa, dx, dy = FRAMEPOINT_BOTTOMLEFT, -med[2] * esc, -med[3] * esc
      ponto = FRAMEPOINT_CENTER
    end
    if ha then
      BlzFrameClearAllPoints(ha)
      BlzFrameSetPoint(ha, pa, hf, ponto, dx, dy)
      alvo, ponto, dx, dy = ha, pa, 0.0, 0.0
    end
    BlzFrameClearAllPoints(hi)
    BlzFrameSetPoint(hi, pa, alvo, ponto, dx, dy)
    BlzFrameSetScale(hi, esc)
  end
  X.FrameSetModel2 = function(f, m, t, fl)
    local d = __JENV and rawget(__JENV, "DzFrameSetModel")
    if type(d) ~= "function" then return end
    if type(m) == "string" and m ~= "" then __ydwe_modelos_quadro[m] = true end
    if not interno[f] then d(f, m, t or 0, fl or 0) return end
    pedido[f] = { m, t or 0, fl or 0 }
    aplicado[f] = nil
    refaz(f)
  end



  __ydwe_quadro_modelo_refaz = function(f) if interno[f] then refaz(f) end end
  X.FrameSetModelSize = function(f, s)
    local i = modelo_de(f)
    local h = fh(i)
    if not h then return end
    if i == f then BlzFrameSetScale(h, s or 1.0) return end
    multiplica[i] = s or 1.0
    refaz(f)
  end
  X.FrameSetModelScale = function(f, a) X.FrameSetModelSize(f, a) end
  X.FrameSetModelCameraSource = function(f, x, y, z) if interno[f] then cam_o[f] = { x or 0, y or 0, z or 0 } refaz(f) end end
  X.FrameSetModelCameraTarget = function(f, x, y, z) if interno[f] then cam_a[f] = { x or 0, y or 0, z or 0 } refaz(f) end end



  local apagado = {}
  local function sprite_de(f)
    if interno[f] then return interno[f] end
    if __ydwe_sprites[f] then return f end
    return nil
  end
  X.FrameSetAlpha = function(f, a)

    a = math.tointeger(math.floor(tonumber(a) or 255)) or 255
    local d = __JENV and rawget(__JENV, "DzFrameSetAlpha")
    if type(d) == "function" then d(f, a) end
    local s = sprite_de(f)
    local h = s and fh(s)
    if not h then return end
    if (tonumber(a) or 255) < 26 then
      apagado[s] = true
      BlzFrameSetVisible(h, false)
    elseif apagado[s] then
      apagado[s] = nil
      BlzFrameSetVisible(h, true)
    end
  end
  X.FrameShow = function(f, v)
    local d = __JENV and rawget(__JENV, "DzFrameShow")
    if type(d) == "function" then d(f, v) end
    local s = sprite_de(f)
    local h = s and apagado[s] and fh(s)
    if h then BlzFrameSetVisible(h, false) end
  end



  __ydwe_quadro_modelo.sincroniza = function()
    local raiz = BlzGetOriginFrame(ORIGIN_FRAME_GAME_UI, 0)
    local vivo = __ydwe_quadro_modelo.vivo
    local fid = __JENV and rawget(__JENV, "DB_fid")


    for f, i in pairs(interno) do
      if __ydwe_quadro_modelo.solto[f] and not vivo[f] and raiz and type(fid) == "function" then
        vivo[f] = true
        local hg = BlzCreateFrameByType("SPRITE", "ydwe_model_g", raiz, "", 0)
        local gid = hg and fid(hg)
        if gid and gid ~= 0 then
          local velho = fh(i)
          if velho then BlzFrameSetVisible(velho, false) end
          BlzFrameSetSize(hg, 0.001, 0.001)
          BlzFrameSetLevel(hg, 101)
          interno[f] = gid
          multiplica[gid], apagado[gid] = multiplica[i], apagado[i]
          aplicado[f] = nil
          if pedido[f] then refaz(f) end
        end
      end
    end
    for f, i in pairs(interno) do
      local hs = __ydwe_quadro_modelo.solto[f] and fh(i)
      if hs then
        local v = not apagado[i]
        local h, k = fh(f), 0
        while v and h ~= nil and h ~= raiz and k < 24 do
          if not BlzFrameIsVisible(h) then v = false end
          h = BlzFrameGetParent(h)
          k = k + 1
        end
        if v ~= BlzFrameIsVisible(hs) then BlzFrameSetVisible(hs, v) end
      end
    end
  end
  for _, n in ipairs({ "FrameSetModelZ", "FramePlayAnimation" }) do
    X[n] = function() end
  end



  local capas, capa_textura = {}, {}
  X.FrameSetOriginButtonTexture = function(f, path)
    local h = fh(f)
    if not h then return end
    local c = capas[f]
    if c == nil then
      c = BlzCreateFrameByType("BACKDROP", "ydwe_capa", BlzGetOriginFrame(ORIGIN_FRAME_GAME_UI, 0), "", 0)
      if c == nil then return end
      BlzFrameSetAllPoints(c, h)
      capas[f] = c
    end
    capa_textura[f] = path
    if type(path) == "string" and path ~= "" then
      BlzFrameSetTexture(c, path, 0, true)
      BlzFrameSetVisible(c, true)
    else
      BlzFrameSetVisible(c, false)
    end
  end
  X.FrameGetOriginButtonTexture = function(f) return capa_textura[f] or "" end
  for _, n in ipairs({ "FrameSetModelRotateX", "FrameSetModelRotateY", "FrameSetModelRotateZ", "FrameSetModelXY",
      "FrameSetModelColor", "FrameSetModelTexture", "FrameSetModelSpeed", "FrameSetAnimationByIndex",
      "FrameSetButtonCooldownModelSize", "FrameSetTextFontSpacing", "FrameSetSimpleFrameParent" }) do
    X[n] = function() end
  end
  X.RegisterFrameEvent = function() end

  local n_modelo = 0
  X.FrameAddModel = function(pai)
    local criar = __JENV and rawget(__JENV, "DzCreateFrameByTagName")
    if not criar then return 0 end
    n_modelo = n_modelo + 1


    local do_fdf = __JENV and rawget(__JENV, "DzCreateFrame")
    local moldura, spr
    if do_fdf then
      moldura = do_fdf("DevosModeloMoldura", pai or 0, n_modelo)
      if moldura and moldura ~= 0 then



        spr = criar("SPRITE", "ydwe_model_s" .. n_modelo, moldura, "", 0)
        if not spr or spr == 0 then spr = do_fdf("DevosModeloSprite", moldura, n_modelo) end
      end
    end
    if not moldura or moldura == 0 then
      moldura = criar("FRAME", "ydwe_model_" .. n_modelo, pai or 0, "", 0)
      if not moldura or moldura == 0 then return 0 end
      spr = criar("SPRITE", "ydwe_model_s" .. n_modelo, moldura, "", 0)
    end
    local hm, hs = fh(moldura), fh(spr)
    if hm and hs then



      BlzFrameSetVisible(hm, true)
      BlzFrameSetVisible(hs, true)
      BlzFrameSetSize(hs, 0.001, 0.001)
      BlzFrameSetPoint(hs, FRAMEPOINT_BOTTOM, hm, FRAMEPOINT_BOTTOM, 0.0, 0.0)
      interno[moldura] = spr

      local anc = criar("FRAME", "ydwe_model_a" .. n_modelo, moldura, "", 0)
      local ha = anc and anc ~= 0 and fh(anc)
      if ha then
        BlzFrameSetSize(ha, 0.001, 0.001)
        BlzFrameSetPoint(ha, FRAMEPOINT_BOTTOM, hm, FRAMEPOINT_BOTTOM, 0.0, 0.0)
        __ydwe_quadro_modelo.ancora[moldura] = anc
      end


      __ydwe_quadro_modelo.solto[moldura] = true
    end
    return moldura
  end

  X.GetUnitAddress = function(u) if type(u) == "number" then return u end return u and GetHandleId(u) or 0 end




  local function trechos_do_texto(f)
    local h = fh(f)
    local t = h and BlzFrameGetText(h) or ""
    t = sgsub(sgsub(t or "", "|[cC]%x%x%x%x%x%x%x%x", ""), "|[rR]", "")
    t = sgsub(t, "\r?\n", "|n")

    local alt = altura_fonte[f] or 0.011
    if alt < 0.006 or alt > 0.03 then alt = 0.011 end
    local larguras = {}
    for trecho in sgmatch(t .. "|n", "(.-)|[nN]") do
      local w = 0.0
      local ok = pcall(function()


        for _, c in utf8.codes(trecho) do w = w + (c < 128 and alt * 0.45 or alt) end
      end)
      if not ok then w = #trecho * alt * 0.45 end
      larguras[#larguras + 1] = w
    end
    return h, alt, larguras
  end
  __ydwe_altura_fonte = altura_fonte
  __ydwe_trechos_do_texto = trechos_do_texto
  X.FrameGetTextWidth = function(f)
    local _, _, larguras = trechos_do_texto(f)
    local m = 0.0
    for _, w in ipairs(larguras) do if w > m then m = w end end
    return m
  end
  X.FrameGetTextHeight = function(f)
    local h, alt, larguras = trechos_do_texto(f)

    local t = __ydwe_tamanho and __ydwe_tamanho[f]
    local caixa = (t and t[1] and t[1] > 0.01) and t[1] or (h and BlzFrameGetWidth(h) or 0.0)
    local linhas = 0
    for _, w in ipairs(larguras) do
      if caixa > 0.01 and w > 0 then
        linhas = linhas + math.max(1, math.ceil(w * 1.08 / caixa))
      else
        linhas = linhas + 1
      end
    end
    return math.max(1, linhas) * alt * 1.15
  end

  X.EXSetEffectVisible = function(e, v)
    local h = __i2hf(e)
    if h then BlzSetSpecialEffectAlpha(h, v and 255 or 0) end
  end
  X.FrameGetModelX = function() return 0.0 end
  X.FrameGetModelY = function() return 0.0 end
  X.FrameGetModelSize = function() return 1.0 end
  X.FrameGetModelSpeed = function() return 1.0 end
  X.GetTriggerMessage = function() return "" end
  X.SendCustomMessage = function() end



  X.GetUserId = function()
    local ok, nome = pcall(GetPlayerName, GetLocalPlayer())
    local h = (ok and type(nome) == "string") and StringHash(nome) or 0
    return 10000000 + ((h & 0x3FFFFFFF) % 89999999)
  end


  X.GetUserIdEx = function() return tostring(X.GetUserId()) end



  X.DzAPI_Map_GetMallItemCount = function() return 1 end
  X.DzAPI_Map_ConsumeMallItem = function() return true end
  X.DzAPI_Map_GetPlayerUserName = function(p)
    local ok, n = pcall(GetPlayerName, p or GetLocalPlayer())
    return ok and n or ""
  end


  X.EXGetPlayerRealName = X.DzAPI_Map_GetPlayerUserName


  X.GetUserIdEx2 = function(p)
    local ok, nome = pcall(GetPlayerName, p or GetLocalPlayer())
    local h = (ok and type(nome) == "string") and StringHash(nome) or 0
    return tostring(10000000 + ((h & 0x3FFFFFFF) % 89999999))
  end


  local cronometros, n_cronometros = {}, 0
  X.timer_start = function()
    n_cronometros = n_cronometros + 1
    cronometros[n_cronometros] = os.clock()
    return n_cronometros
  end
  X.timer_end = function(id) return os.clock() - (cronometros[id] or os.clock()) end
  X.timer_destroy = function(id) cronometros[id] = nil end

  X.NetGetGameSpeed = function() return 1 end


  X.GetKeyState = function() return false end

  X.set_copy_str = function() end
  X.UnBindEffect = function() end





  local function em_todos(t, ev)
    if t == nil or ev == nil then return end
    for i = 0, bj_MAX_PLAYER_SLOTS - 1 do TriggerRegisterPlayerUnitEvent(t, Player(i), ev, nil) end
  end
  X.MHGameStartEvent_Register = function(t) if t then TriggerRegisterTimerEvent(t, 0.0, false) end end
  X.MHUITickEvent_Register = function(t) if t then TriggerRegisterTimerEvent(t, 0.03, true) end end
  X.MHGameTickEvent_Register = X.MHUITickEvent_Register
  X.MHDamagingEvent_Register = function(t) em_todos(t, EVENT_PLAYER_UNIT_DAMAGING) end
  X.MHDamageEvent_Register = function(t) em_todos(t, EVENT_PLAYER_UNIT_DAMAGED) end
  X.MHUnitAttackLaunchEvent_Register = function(t) em_todos(t, EVENT_PLAYER_UNIT_ATTACKED) end
  for _, p in ipairs({ "MHDamagingEvent_", "MHDamageEvent_", "MHNativeDamageEvent_" }) do
    X[p .. "GetDamage"] = function() return GetEventDamage() end
    X[p .. "SetDamage"] = function(v) BlzSetEventDamage(v or 0.0) end
    X[p .. "GetSource"] = function() return GetEventDamageSource() end
    X[p .. "IsPhysical"] = function() return BlzGetEventIsAttack() end
    X[p .. "GetAtkType"] = function() return BlzGetEventAttackType() end
    X[p .. "GetDmgType"] = function() return BlzGetEventDamageType() end
    X[p .. "GetWeapType"] = function() return BlzGetEventWeaponType() end
    X[p .. "GetAtkTypeInt"] = function() return GetHandleId(BlzGetEventAttackType()) end
    X[p .. "GetDmgTypeInt"] = function() return GetHandleId(BlzGetEventDamageType()) end
    X[p .. "GetWeapTypeInt"] = function() return GetHandleId(BlzGetEventWeaponType()) end
    X[p .. "SetAtkType"] = function(h) if h then BlzSetEventAttackType(h) end end
    X[p .. "SetDmgType"] = function(h) if h then BlzSetEventDamageType(h) end end
    X[p .. "SetWeapType"] = function(h) if h then BlzSetEventWeaponType(h) end end
  end
  X.MHUnitAttackLaunchEvent_GetTargetUnit = function() return GetTriggerUnit() end
  X.MHEvent_GetUnit = function()
    local ev = GetTriggerEventId()
    if ev == EVENT_PLAYER_UNIT_DAMAGING or ev == EVENT_PLAYER_UNIT_DAMAGED then return BlzGetEventDamageTarget() end
    if ev == EVENT_PLAYER_UNIT_ATTACKED then return GetAttacker() end
    return GetTriggerUnit()
  end
  X.MHEvent_GetPlayer = function() return GetTriggerPlayer() end
  X.MHEvent_GetItem = function() return GetManipulatedItem() end





  local function campo_real(n)
    return ({ [2] = ABILITY_RLF_CASTING_TIME, [3] = ABILITY_RLF_DURATION_NORMAL, [4] = ABILITY_RLF_DURATION_HERO,
      [6] = ABILITY_RLF_COOLDOWN, [7] = ABILITY_RLF_AREA_OF_EFFECT, [8] = ABILITY_RLF_CAST_RANGE })[n]
  end
  local function campo_int(n) return ({ [5] = ABILITY_ILF_MANA_COST })[n] end
  local function hab(u, aid) return u and aid and aid ~= 0 and BlzGetUnitAbility(u, aid) or nil end


  local pendentes, relogio_p = {}, nil
  local aplica_real
  local function pendura(u, aid, nivel, campo, v)
    pendentes[#pendentes + 1] = { u = u, aid = aid, nivel = nivel, campo = campo, v = v }
    if relogio_p == nil and CreateTimer then
      relogio_p = CreateTimer()
      TimerStart(relogio_p, 1.0, true, function()
        local resto = {}
        for _, p in ipairs(pendentes) do
          if GetUnitTypeId(p.u) ~= 0 then
            if GetUnitAbilityLevel(p.u, p.aid) > 0 then aplica_real(p.u, p.aid, p.nivel, p.campo, p.v)
            else resto[#resto + 1] = p end
          end
        end
        pendentes = resto
        if #pendentes == 0 then DestroyTimer(relogio_p) relogio_p = nil end
      end)
    end
  end
  aplica_real = function(u, aid, nivel, campo, v)
    local n0 = math.max((nivel or 1) - 1, 0)

    if campo == 6 then BlzSetUnitAbilityCooldown(u, aid, n0, v or 0.0) return end
    local a, c = hab(u, aid), campo_real(campo)
    if a and c then BlzSetAbilityRealLevelField(a, c, n0, v or 0.0) end
  end
  X.MHAbility_SetCustomLevelDataReal = function(u, aid, nivel, campo, v)
    if not (u and aid and campo_real(campo)) then return end
    if GetUnitAbilityLevel(u, aid) > 0 then aplica_real(u, aid, nivel, campo, v)
    else pendura(u, aid, nivel, campo, v) end
  end
  X.MHAbility_GetCustomLevelDataReal = function(u, aid, nivel, campo)
    if campo == 6 and u and aid then return BlzGetUnitAbilityCooldown(u, aid, math.max((nivel or 1) - 1, 0)) end
    local a, c = hab(u, aid), campo_real(campo)
    if a and c then return BlzGetAbilityRealLevelField(a, c, math.max((nivel or 1) - 1, 0)) end
    return 0.0
  end
  X.MHAbility_SetCustomLevelDataInt = function(u, aid, nivel, campo, v)
    if campo == 5 and u and aid then BlzSetUnitAbilityManaCost(u, aid, math.max((nivel or 1) - 1, 0), v or 0) return end
    local a, c = hab(u, aid), campo_int(campo)
    if a and c then BlzSetAbilityIntegerLevelField(a, c, math.max((nivel or 1) - 1, 0), v or 0) end
  end
  X.MHAbility_GetCustomLevelDataInt = function(u, aid, nivel, campo)
    local a, c = hab(u, aid), campo_int(campo)
    if a and c then return BlzGetAbilityIntegerLevelField(a, c, math.max((nivel or 1) - 1, 0)) end
    return 0
  end
  X.MHAbility_GetCooldown = function(u, aid)
    if u and aid then return BlzGetUnitAbilityCooldownRemaining(u, aid) end
    return 0.0
  end
  X.MHAbility_SetCooldown = function(u, aid, s)
    if not (u and aid) then return end
    if (s or 0) <= 0 then BlzEndUnitAbilityCooldown(u, aid) else BlzStartUnitAbilityCooldown(u, aid, s) end
  end
  X.MHAbility_IsOnCooldown = function(u, aid)
    return u ~= nil and aid ~= nil and BlzGetUnitAbilityCooldownRemaining(u, aid) > 0
  end




  do
    local function unidade_de(u)
      if type(u) == "number" then return __i2hf and __i2hf(u) or nil end
      return u
    end
    X.GetUnitAbilityCool = function(u, aid)
      u = unidade_de(u)
      if u and aid then return BlzGetUnitAbilityCooldownRemaining(u, aid) end
      return 0.0
    end
    X.GetUnitAbilityMaxCool = function(u, aid)
      u = unidade_de(u)
      if not (u and aid) then return 0.0 end
      return BlzGetUnitAbilityCooldown(u, aid, math.max(GetUnitAbilityLevel(u, aid) - 1, 0))
    end
    X.SetUnitAbilityCool = function(u, aid, atual, max)
      u = unidade_de(u)
      if not (u and aid) or GetUnitAbilityLevel(u, aid) <= 0 then return end
      if max and max > 0 then BlzSetUnitAbilityCooldown(u, aid, GetUnitAbilityLevel(u, aid) - 1, max) end
      if (atual or 0) <= 0 then BlzEndUnitAbilityCooldown(u, aid) else BlzStartUnitAbilityCooldown(u, aid, atual) end
    end





    X.DzSetUnitAbilityArt = function(u, aid, arte)
      u = unidade_de(u)
      if not (u and aid and type(arte) == "string") then return false end
      local a = BlzGetUnitAbility(u, aid)
      if a == nil then return false end
      local n = math.max(BlzGetAbilityIntegerField(a, ABILITY_IF_LEVELS) or 1, GetUnitAbilityLevel(u, aid), 1)
      for nivel = 0, n - 1 do BlzSetAbilityStringLevelField(a, ABILITY_SLF_ICON_NORMAL, nivel, arte) end
      return true
    end
    X.DzSetUnitAbilityUpdate = function(u, aid)
      u = unidade_de(u)
      if not (u and aid) or GetUnitAbilityLevel(u, aid) <= 0 then return false end
      BlzUnitHideAbility(u, aid, true)
      BlzUnitHideAbility(u, aid, false)
      return true
    end
  end







  X.GetMouseVectorX = function()
    local fx = BlzPixelToFrameX(BlzGetMouseScreenPosX())
    if __JENV and rawget(__JENV, "DB_larga_ok") then
      local sx = rawget(__JENV, "DB_larga_sx") or 1.0
      if sx > 0 then fx = (fx + (rawget(__JENV, "DB_larga_dx") or 0.0)) / sx end
    end
    return fx / 0.8 * 1024.0
  end
  X.GetMouseVectorY = function() return BlzPixelToFrameY(BlzGetMouseScreenPosY()) / 0.6 * 768.0 end


  for _, n in ipairs({ "EXDclareButtonIcon", "EXBlpRect", "EXBlpSector", "EXPolygon", "EXClear",
      "png2tga_file" }) do
    X[n] = function() return false end
  end
  X.md5 = function(s) return __ydwe_original_de(s, 2) or __ydwe_md5(tostring(s or "")) end
  X.MD5 = X.md5
end





do
  local tab = rawget(G, "__ydwe_traducao")
  if type(tab) == "table" and next(tab) ~= nil then
    local maior = 0
    for k in pairs(tab) do if #k > maior then maior = #k end end
    local function largo(s, i)
      local b = sbyte(s, i)
      if b and b >= 226 and b <= 239 then return 3 end
      if b == 194 and sbyte(s, i + 1) == 183 then return 2 end
      return 0
    end

    local PONTUACAO = { ["，"] = ", ", ["。"] = ".", ["："] = ": ", ["；"] = "; ", ["！"] = "!", ["？"] = "?",
      ["、"] = ", ", ["（"] = " (", ["）"] = ") ", ["【"] = "[", ["】"] = "]", ["《"] = "'", ["》"] = "'",
      ["“"] = "'", ["”"] = "'", ["‘"] = "'", ["’"] = "'", ["～"] = "~", ["…"] = "...", ["—"] = "-", ["·"] = " " }
    for k, v in pairs(PONTUACAO) do if tab[k] == nil then tab[k] = v end end
    local function troca_trecho(t)
      local r = tab[t]
      if r then return r end
      local out, i, n = {}, 1, #t
      while i <= n do
        local achou = nil
        local j = math.min(n, i + maior - 1)


        local um = largo(t, i)
        local minimo = (PONTUACAO[ssub(t, i, i + um - 1)] and i + um - 1) or (i + um)
        while j > i and j >= minimo do
          local v = tab[ssub(t, i, j)]
          if v then achou = j break end
          j = j - 1
        end
        if achou then
          local v = tab[ssub(t, i, achou)]

          local ant = out[#out]
          if ant and sfind(ant, "[%w%)%]]$") and sfind(v, "^[%w%(%[]") then out[#out + 1] = " " end
          out[#out + 1] = v
          i = achou + 1
        else
          local l = largo(t, i)
          if l == 0 then l = 1 end
          out[#out + 1] = ssub(t, i, i + l - 1)
          i = i + l
        end
      end
      return table.concat(out)
    end
    local function traduz(s)
      if type(s) ~= "string" or not sfind(s, "[\194\226-\239]") then return s end
      local out, i, n, ini = {}, 1, #s, nil
      while i <= n do
        local l = largo(s, i)
        if l > 0 then
          if not ini then ini = i end
          i = i + l
        else
          if ini then out[#out + 1] = troca_trecho(ssub(s, ini, i - 1)) ini = nil end
          out[#out + 1] = ssub(s, i, i)
          i = i + 1
        end
      end
      if ini then out[#out + 1] = troca_trecho(ssub(s, ini, n)) end
      return table.concat(out)
    end
    __ydwe_traduz = traduz


    rawset(LENV, "__ydwe_traduz", traduz)

    local onde = { BlzFrameSetText = 2, BlzFrameAddText = 2, DisplayTextToPlayer = 4, DisplayTimedTextToPlayer = 5,
      DisplayTimedTextFromPlayer = 5, SetTextTagText = 2, DialogSetMessage = 2, DialogAddButton = 2,
      DialogAddQuitButton = 3, MultiboardSetTitleText = 2, MultiboardSetItemValue = 2, LeaderboardSetLabel = 2,
      QuestSetTitle = 2, QuestSetDescription = 2, QuestItemSetDescription = 2, BlzSetUnitName = 2,
      BlzSetHeroProperName = 2, BlzSetItemName = 2, BlzSetItemTooltip = 2, BlzSetItemExtendedTooltip = 2,
      BlzSetItemDescription = 2, BlzSetAbilityTooltip = 2, BlzSetAbilityExtendedTooltip = 2,
      BlzSetAbilityResearchTooltip = 2, BlzSetAbilityResearchExtendedTooltip = 2, BlzSetUnitWeaponStringField = 3 }




    local encolhidos = setmetatable({}, { __mode = "k" })
    local function largura(s)
      s = sgsub(sgsub(s, "|[cC]%x%x%x%x%x%x%x%x", ""), "|[rR]", "")
      local w, i, n = 0.0, 1, #s
      while i <= n do
        local l = largo(s, i)
        if l == 3 then w = w + 1.0 i = i + 3
        elseif l == 2 then w = w + 0.5 i = i + 2
        else
          local b = sbyte(s, i)
          if b == 32 then w = w + 0.28 elseif b >= 65 and b <= 90 then w = w + 0.62 else w = w + 0.52 end
          i = i + 1
        end
      end
      return w
    end
    local larg_en = rawget(G, "__ydwe_largura_en") or {}


    local function largura_original(s)
      local limpo = sgsub(sgsub(s, "|[cC]%x%x%x%x%x%x%x%x", ""), "|[rR]", "")
      local w = larg_en[limpo]
      if w then return w end
      local pre, resto = string.match(limpo, "^([%p%d%s]*Lv%.?%d*[%p%s]*)(.+)$")
      if not resto then pre, resto = string.match(limpo, "^([%p%d%s]*)(.+)$") end
      local meio, suf = string.match(resto or "", "^(.-)([%p%d%s]*)$")
      w = meio and larg_en[meio]
      if w then return w + largura(pre or "") + largura(suf or "") end
      return nil
    end
    local function cabe(frame, original, traduzido)
      if frame == nil or type(original) ~= "string" or type(traduzido) ~= "string" then return end



      if sfind(original, "|[nN]") or sfind(original, "\n") then
        if encolhidos[frame] then BlzFrameSetScale(frame, 1.0) encolhidos[frame] = nil end
        return
      end




      if rawget(LENV, "__ydwe_cabe_pela_largura") and BlzFrameGetWidth then
        local fw = BlzFrameGetWidth(frame) or 0.0
        if fw <= 0.005 and BlzFrameGetParent then
          local p = BlzFrameGetParent(frame)
          fw = p and BlzFrameGetWidth(p) or 0.0
        end
        if fw > 0.005 then
          local fid = __JENV and rawget(__JENV, "DB_fid")
          local id = type(fid) == "function" and fid(frame) or nil
          local af = rawget(G, "__ydwe_altura_fonte")
          local alt = (id and type(af) == "table" and af[id]) or 0.011
          if alt < 0.006 or alt > 0.03 then alt = 0.011 end
          local limpo = sgsub(sgsub(traduzido, "|[cC]%x%x%x%x%x%x%x%x", ""), "|[rR]", "")
          local w, i, n = 0.0, 1, #limpo
          while i <= n do
            local l = largo(limpo, i)
            if l > 0 then w = w + alt i = i + l else w = w + alt * 0.45 i = i + 1 end
          end
          local r = (w > 0) and (fw / (w * 1.05)) or 1.0
          if r >= 0.98 then
            if encolhidos[frame] then BlzFrameSetScale(frame, 1.0) encolhidos[frame] = nil end
            return
          end
          if r < 0.6 then r = 0.6 end
          BlzFrameSetScale(frame, r)
          encolhidos[frame] = true
          return
        end
      end
      local wo
      if original == traduzido then
        wo = largura_original(traduzido)
        if wo == nil then
          if encolhidos[frame] then BlzFrameSetScale(frame, 1.0) encolhidos[frame] = nil end
          return
        end
      else
        wo = largura(original)
      end
      local wt = largura(traduzido)
      local r = (wt > 0) and (wo / wt) or 1.0
      if r < 0.92 and wo <= 14 then
        if r < 0.6 then r = 0.6 end
        BlzFrameSetScale(frame, r)
        encolhidos[frame] = true
      elseif encolhidos[frame] then
        BlzFrameSetScale(frame, 1.0)
        encolhidos[frame] = nil
      end
    end
    for nome, pos in pairs(onde) do
      local f = rawget(G, nome)
      if type(f) == "function" then
        local e_quadro = (nome == "BlzFrameSetText")
        rawset(G, nome, function(...)
          local a = table.pack(...)
          local original = a[pos]
          a[pos] = traduz(original)
          local r = f(table.unpack(a, 1, a.n))
          if e_quadro and BlzFrameSetScale then cabe(a[1], original, a[pos]) end
          return r
        end)
      end
    end
  end
end
















do
  local function tem(f) return f ~= nil and f ~= 0 end
  local feito = false
  function __ydwe_console_do_mapa()
    if feito or type(BlzGetFrameByName) ~= "function" then return end
    feito = true
    local ui = BlzGetFrameByName("ConsoleUI", 0)
    if not tem(ui) then return end
    local barra = BlzGetFrameByName("ConsoleBottomBar", 0)
    local topo = BlzGetFrameByName("ConsoleTopBar", 0)
    local inv = BlzGetFrameByName("SimpleInventoryBar", 0)
    local capa = BlzGetFrameByName("SimpleInventoryCover", 0)
    local leva = { BlzGetFrameByName("CommandBarFrame", 0), inv, BlzGetOriginFrame(ORIGIN_FRAME_UBERTOOLTIP, 0),
                   BlzGetOriginFrame(ORIGIN_FRAME_TOOLTIP, 0) }
    BlzEnableUIAutoPosition(false)
    if BlzFrameGetChildrenCount(ui) > 5 then
      local dz = BlzFrameGetChild(ui, 5)
      if tem(dz) and BlzFrameGetChildrenCount(dz) == 0 and BlzFrameGetWidth(dz) > 0.15 and BlzFrameGetWidth(dz) < 0.2 then
        BlzFrameSetVisible(dz, false)
        BlzFrameClearAllPoints(dz)
        BlzFrameSetSize(dz, 0.0001, 0.0001)
        BlzFrameSetAbsPoint(dz, FRAMEPOINT_TOPRIGHT, -0.5, -0.5)
      end
    end
    for i = 1, 4 do
      if tem(leva[i]) then BlzFrameSetParent(leva[i], ui) end
    end
    if tem(inv) then BlzFrameSetVisible(inv, true) end
    if tem(barra) then BlzFrameSetVisible(barra, false) end
    if tem(topo) then BlzFrameSetVisible(topo, false) end
    if tem(capa) then
      BlzFrameClearAllPoints(capa)
      BlzFrameSetAbsPoint(capa, FRAMEPOINT_BOTTOMLEFT, 0.0, -6.0)
      BlzFrameSetAbsPoint(capa, FRAMEPOINT_BOTTOMRIGHT, 0.1, -6.0)
    end
    local fundo = BlzGetFrameByName("ConsoleUIBackdrop", 0)
    if tem(fundo) then
      local faixa = BlzCreateFrameByType("BACKDROP", "YDWEFaixaPreta", fundo, "", 0)
      if tem(faixa) then
        BlzFrameSetTexture(faixa, "ui\\base\\black.tga", 0, true)
        BlzFrameClearAllPoints(faixa)
        BlzFrameSetAbsPoint(faixa, FRAMEPOINT_BOTTOMLEFT, 0.0, 0.0)
        BlzFrameSetAbsPoint(faixa, FRAMEPOINT_TOPRIGHT, 0.8, 0.13)
        BlzFrameSetLevel(faixa, 0)
      end
      BlzFrameSetSize(fundo, 0.0, 0.0001)
    end
    local t = CreateTimer()
    TimerStart(t, 1.0, false, function()
      DestroyTimer(t)
      local sui = BlzGetOriginFrame(ORIGIN_FRAME_SIMPLE_UI_PARENT, 0)
      local d = BlzGetFrameByName("SimpleInfoPanelUnitDetail", 0)
      local esc = BlzCreateFrameByType("SIMPLEFRAME", "YDWEPainelEscondido", sui, "", 0)
      BlzEnableUIAutoPosition(false)
      BlzFrameSetVisible(esc, false)
      if tem(d) then
        local p = BlzFrameGetParent(d)
        if tem(p) and p ~= sui and tem(inv) then
          BlzFrameSetParent(inv, sui)
          BlzFrameSetParent(p, esc)
        else
          BlzFrameSetParent(d, esc)
        end
      end
    end)
  end
  function __ydwe_esconde_barras_heroi()
    if type(BlzGetOriginFrame) ~= "function" then return end
    for i = 0, 6 do
      for _, tipo in ipairs({ ORIGIN_FRAME_HERO_HP_BAR, ORIGIN_FRAME_HERO_MANA_BAR }) do
        local f = tipo and BlzGetOriginFrame(tipo, i)
        if tem(f) then
          BlzFrameClearAllPoints(f)
          BlzFrameSetAbsPoint(f, FRAMEPOINT_CENTER, -1.0, -1.0)
          BlzFrameSetVisible(f, false)
        end
      end
    end
  end
  rawset(LENV, "__ydwe_console_do_mapa", __ydwe_console_do_mapa)
  rawset(LENV, "__ydwe_esconde_barras_heroi", __ydwe_esconde_barras_heroi)
end








do
  local CLICAVEIS = { GLUETEXTBUTTON = true, GLUEBUTTON = true, BUTTON = true, TEXTBUTTON = true, CHECKBOX = true,
    GLUECHECKBOX = true, POPUPMENU = true, GLUEPOPUPMENU = true, SLIDER = true, MENU = true, EDITBOX = true,
    GLUEEDITBOX = true }
  local trig_q = nil



  local habilita0 = rawget(G, "BlzFrameSetEnable")
  local mundo_em = -1
  local n_erro_wcb = 0
  local function wcb(codigo)
    local f = rawget(LENV, "WindowEventCallBack")
    if type(f) ~= "function" then return end
    local ok, e = pcall(f, codigo)

    if not ok and n_erro_wcb < 30 and type(__logerr) == "function" then
      n_erro_wcb = n_erro_wcb + 1
      __logerr("WindowEventCallBack(" .. tostring(codigo) .. "): " .. tostring(e))
    end
  end
  local id_do





  local function foco_do_framework()



    local cls = rawget(LENV, "class")
    if type(cls) ~= "table" or type(cls.button) ~= "table" then cls = rawget(LENV, "FRAME_CLASS") end
    local mapa = type(cls) == "table" and type(cls.button) == "table" and cls.button.button_map
    if type(mapa) ~= "table" then return nil end
    local melhor, area = nil, nil
    for id, b in pairs(mapa) do
      if type(b) == "table" and b.is_enter then
        local ok, vis = pcall(function() return b:get_is_show() end)
        if not ok or vis ~= false then
          local a = (tonumber(b.w) or 0) * (tonumber(b.h) or 0)
          if area == nil or a < area then melhor, area = id, a end
        end
      end
    end
    return melhor
  end


  local function poe_foco(zera)
    local ok, fid = pcall(foco_do_framework)
    if ok and __JENV and (fid or zera) then rawset(__JENV, "DB_mouse_focus", fid or 0) end
  end
  local function quadro_clicado()
    if GetTriggerPlayer() ~= GetLocalPlayer() then return end
    local f = BlzGetTriggerFrame()

    if __JENV and f then rawset(__JENV, "DB_mouse_focus", id_do(f)) end
    poe_foco()

    if os.clock() - mundo_em >= 0.05 then
      __ydwe_clique_de = "frame"
      wcb(1)
      wcb(2)
    end
    if f and habilita0 then habilita0(f, false) habilita0(f, true) end
  end



  local trig_ent, trig_sai = nil, nil
  id_do = function(f)
    local fid = __JENV and rawget(__JENV, "DB_fid")
    if f == nil or type(fid) ~= "function" then return 0 end
    return fid(f) or 0
  end
  local function entra()
    if GetTriggerPlayer() ~= GetLocalPlayer() or not __JENV then return end
    rawset(__JENV, "DB_mouse_focus", id_do(BlzGetTriggerFrame()))
  end
  local function sai()
    if GetTriggerPlayer() ~= GetLocalPlayer() or not __JENV then return end
    if rawget(__JENV, "DB_mouse_focus") == id_do(BlzGetTriggerFrame()) then rawset(__JENV, "DB_mouse_focus", 0) end
  end
  local function registra(f)
    if f == nil or type(BlzTriggerRegisterFrameEvent) ~= "function" then return end
    if trig_q == nil then
      trig_q = CreateTrigger()
      TriggerAddAction(trig_q, quadro_clicado)
      trig_ent = CreateTrigger()
      TriggerAddAction(trig_ent, entra)
      trig_sai = CreateTrigger()
      TriggerAddAction(trig_sai, sai)
    end
    BlzTriggerRegisterFrameEvent(trig_q, f, FRAMEEVENT_CONTROL_CLICK)
    BlzTriggerRegisterFrameEvent(trig_ent, f, FRAMEEVENT_MOUSE_ENTER)
    BlzTriggerRegisterFrameEvent(trig_sai, f, FRAMEEVENT_MOUSE_LEAVE)
  end




  __ydwe_textura_apelido = __ydwe_textura_apelido or {}
  __ydwe_texturas_usadas = {}
  local n_usadas = 0
  local function caminho(p, modelo)
    if type(p) ~= "string" then return p end
    local q = string.gsub(p, "\\\\+", "\\")
    local a = __ydwe_textura_apelido[q] or __ydwe_textura_apelido[string.lower(q)]
    if a then q = a end
    if n_usadas < 20000 and not __ydwe_texturas_usadas[q] then
      n_usadas = n_usadas + 1
      __ydwe_texturas_usadas[q] = true
    end
    local aus = __ydwe_textura_ausente
    if aus and (aus[q] or aus[string.lower(q)]) then return modelo and "" or (__ydwe_transparente or "") end


    if not modelo and q ~= "" and not string.find(q, "[\\/%.]") then return __ydwe_transparente or "" end
    return q
  end
  for _, nome in ipairs({ "BlzFrameSetTexture", "BlzFrameSetModel" }) do
    local f0 = rawget(G, nome)
    if type(f0) == "function" then
      local modelo = nome == "BlzFrameSetModel"
      rawset(G, nome, function(f, p, ...) return f0(f, caminho(p, modelo), ...) end)
    end
  end
  local por_tipo, por_modelo = rawget(G, "BlzCreateFrameByType"), rawget(G, "BlzCreateFrame")


  __ydwe_modelos_usados = {}
  if type(por_tipo) == "function" then
    rawset(G, "BlzCreateFrameByType", function(tipo, nome, pai, modelo, ...)
      if type(modelo) == "string" and modelo ~= "" then __ydwe_modelos_usados[tostring(tipo) .. "|" .. modelo] = true end
      local f = por_tipo(tipo, nome, pai, modelo, ...)
      if f ~= nil and CLICAVEIS[tostring(tipo)] then registra(f) end
      return f
    end)
  end
  if type(por_modelo) == "function" then
    rawset(G, "BlzCreateFrame", function(...)
      local f = por_modelo(...)
      registra(f)
      return f
    end)
  end

  __ydwe_ponte_mouse = function()
    if type(BlzGetTriggerPlayerMouseButton) ~= "function" then return end
    local t = CreateTrigger()
    for i = 0, bj_MAX_PLAYERS - 1 do
      TriggerRegisterPlayerEvent(t, Player(i), EVENT_PLAYER_MOUSE_DOWN)
      TriggerRegisterPlayerEvent(t, Player(i), EVENT_PLAYER_MOUSE_UP)
    end
    TriggerAddAction(t, function()
      if GetTriggerPlayer() ~= GetLocalPlayer() then return end
      __ydwe_clique_de = "world"
      mundo_em = os.clock()
      local desce = GetTriggerEventId() == EVENT_PLAYER_MOUSE_DOWN
      local dir = BlzGetTriggerPlayerMouseButton() == MOUSE_BUTTON_TYPE_RIGHT
      poe_foco(true)
      wcb(dir and (desce and 3 or 4) or (desce and 1 or 2))
    end)



    if type(BlzTriggerRegisterPlayerKeyEvent) == "function" then
      local codigos = { 8, 9, 13, 27, 32, 33, 34, 35, 36, 37, 38, 39, 40, 45, 46 }
      for c = 48, 57 do codigos[#codigos + 1] = c end
      for c = 65, 90 do codigos[#codigos + 1] = c end
      for c = 96, 105 do codigos[#codigos + 1] = c end
      for c = 112, 123 do codigos[#codigos + 1] = c end
      local tk = CreateTrigger()
      local por_tecla = {}
      for _, c in ipairs(codigos) do
        local k = ConvertOsKeyType(c)
        por_tecla[#por_tecla + 1] = { k, c }
        for i = 0, bj_MAX_PLAYERS - 1 do
          local p = Player(i)
          if GetPlayerController(p) == MAP_CONTROL_USER and GetPlayerSlotState(p) == PLAYER_SLOT_STATE_PLAYING then
            for _, m in ipairs({ 0, 1, 2, 4 }) do
              BlzTriggerRegisterPlayerKeyEvent(tk, p, k, m, true)
              BlzTriggerRegisterPlayerKeyEvent(tk, p, k, m, false)
            end
          end
        end
      end
      TriggerAddAction(tk, function()
        if GetTriggerPlayer() ~= GetLocalPlayer() then return end
        local k, code = BlzGetTriggerPlayerKey(), 0
        for _, t in ipairs(por_tecla) do if t[1] == k then code = t[2] break end end
        if code == 0 then return end
        __ydwe_tecla_wcb = code
        wcb(BlzGetTriggerPlayerIsKeyDown() and 7 or 8)
        __ydwe_tecla_wcb = nil
      end)
    end




    local w0, h0 = -1, -1
    local bate = CreateTimer()
    TimerStart(bate, 0.02, true, function()
      if type(BlzGetLocalClientWidth) == "function" then
        local w, h = BlzGetLocalClientWidth(), BlzGetLocalClientHeight()
        if w ~= w0 or h ~= h0 then
          w0, h0 = w, h



          local larga = __JENV and rawget(__JENV, "DB_larga_ok")
          if not larga and w * 3 > h * 4 + 4 and type(BlzGetOriginFrame) == "function" then
            pcall(function()
              local hb = BlzGetOriginFrame(ORIGIN_FRAME_HERO_BAR, 0)
              if hb then
                BlzFrameClearAllPoints(hb)

                BlzFrameSetAbsPoint(hb, FRAMEPOINT_TOPLEFT, 0.006, 0.575)
              end
            end)
          end
          wcb(9)
        end
      end
      wcb(10)

      __ydwe_bate_n = (__ydwe_bate_n or 0) + 1


      local op = rawget(G, "__ydwe_opcoes")
      if type(op) == "table" and op.console_do_mapa then
        if __ydwe_bate_n == 1 then pcall(__ydwe_console_do_mapa) end
        if __ydwe_bate_n == 50 or __ydwe_bate_n == 150 then pcall(__ydwe_esconde_barras_heroi) end
      end
      if __ydwe_bate_n % 10 == 0 and __ydwe_quadro_modelo and __ydwe_quadro_modelo.sincroniza then
        pcall(__ydwe_quadro_modelo.sincroniza)
      end
    end)
  end
end


do
  local K, R = {}, { 7, 12, 17, 22, 7, 12, 17, 22, 7, 12, 17, 22, 7, 12, 17, 22, 5, 9, 14, 20, 5, 9, 14, 20, 5, 9, 14, 20,
    5, 9, 14, 20, 4, 11, 16, 23, 4, 11, 16, 23, 4, 11, 16, 23, 4, 11, 16, 23, 6, 10, 15, 21, 6, 10, 15, 21, 6, 10, 15, 21,
    6, 10, 15, 21 }



  K = { 0xd76aa478, 0xe8c7b756, 0x242070db, 0xc1bdceee, 0xf57c0faf, 0x4787c62a, 0xa8304613, 0xfd469501, 0x698098d8,
    0x8b44f7af, 0xffff5bb1, 0x895cd7be, 0x6b901122, 0xfd987193, 0xa679438e, 0x49b40821, 0xf61e2562, 0xc040b340,
    0x265e5a51, 0xe9b6c7aa, 0xd62f105d, 0x02441453, 0xd8a1e681, 0xe7d3fbc8, 0x21e1cde6, 0xc33707d6, 0xf4d50d87,
    0x455a14ed, 0xa9e3e905, 0xfcefa3f8, 0x676f02d9, 0x8d2a4c8a, 0xfffa3942, 0x8771f681, 0x6d9d6122, 0xfde5380c,
    0xa4beea44, 0x4bdecfa9, 0xf6bb4b60, 0xbebfbc70, 0x289b7ec6, 0xeaa127fa, 0xd4ef3085, 0x04881d05, 0xd9d4d039,
    0xe6db99e5, 0x1fa27cf8, 0xc4ac5665, 0xf4292244, 0x432aff97, 0xab9423a7, 0xfc93a039, 0x655b59c3, 0x8f0ccc92,
    0xffeff47d, 0x85845dd1, 0x6fa87e4f, 0xfe2ce6e0, 0xa3014314, 0x4e0811a1, 0xf7537e82, 0xbd3af235, 0x2ad7d2bb,
    0xeb86d391 }
  local function rol(x, n) x = x & 0xFFFFFFFF return ((x << n) | (x >> (32 - n))) & 0xFFFFFFFF end
  function __ydwe_md5(msg)
    local len = #msg
    msg = msg .. string.char(128) .. string.rep(string.char(0), (55 - len) % 64) .. string.pack("<I8", (len * 8) & 0xFFFFFFFFFFFFFFFF)
    local a0, b0, c0, d0 = 0x67452301, 0xefcdab89, 0x98badcfe, 0x10325476
    for bloco = 1, #msg, 64 do
      local M = { string.unpack("<I4I4I4I4I4I4I4I4I4I4I4I4I4I4I4I4", msg, bloco) }
      local A, B, C, D = a0, b0, c0, d0
      for i = 0, 63 do
        local F, g
        if i < 16 then F = (B & C) | (~B & D) g = i
        elseif i < 32 then F = (D & B) | (~D & C) g = (5 * i + 1) % 16
        elseif i < 48 then F = B ~ C ~ D g = (3 * i + 5) % 16
        else F = C ~ (B | ~D) g = (7 * i) % 16 end
        F = (F + A + K[i + 1] + M[g + 1]) & 0xFFFFFFFF
        A, D, C = D, C, B
        B = (B + rol(F, R[i + 1])) & 0xFFFFFFFF
      end
      a0, b0, c0, d0 = (a0 + A) & 0xFFFFFFFF, (b0 + B) & 0xFFFFFFFF, (c0 + C) & 0xFFFFFFFF, (d0 + D) & 0xFFFFFFFF
    end
    local out = string.pack("<I4I4I4I4", a0, b0, c0, d0)
    return (string.gsub(out, ".", function(c) return string.format("%02x", string.byte(c)) end))
  end
end



LENV.post_message = function()
  __ydwe_ausente["inerte.post_message"] = (__ydwe_ausente["inerte.post_message"] or 0) + 1
end



do
  local cod = { integer = "I", real = "R", string = "S", boolean = "B", code = "C", nothing = "V" }
  LENV.register_japi = function(texto)
    if type(texto) ~= "string" then return end
    for nome, takes, ret in sgmatch(texto, "native%s+([%w_]+)%s+takes%s+(.-)%s+returns%s+([%w_]+)") do
      __ydwe_japi_registrada[nome] = true
      if __sig[nome] == nil then
        local ps = {}
        if takes ~= "nothing" then
          for tipo in sgmatch(takes, "([%w_]+)%s+[%w_]+") do ps[#ps + 1] = cod[tipo] or "H" end
        end
        __sig[nome] = (cod[ret] or "H") .. "|" .. table.concat(ps, ",")
      end
    end
  end
end




__ydwe_execs = {}
function __ydwe_exec(nome)
  nome = sgsub(nome, "^[ \t\r\n]+", "")
  nome = sgsub(nome, "[ \t\r\n]+$", "")

  nome = sgsub(nome, '^(["\'])(.*)%1$', "%2")
  __ydwe_execs[#__ydwe_execs + 1] = nome
  local ok, e = xpcall(require, errh, nome)
  if not ok then



    if type(e) == "string" and string.find(e, "module '" .. nome .. "' not found", 1, true) then
      ausente("exec-lua", nome)
    else
      __logerr("exec-lua " .. nome .. ": " .. tostring(e))
    end
  end
end
local function gancho_exec(nome_nativa)
  local f = rawget(G, nome_nativa)
  rawset(G, nome_nativa, function(s, ...)
    if type(s) == "string" and ssub(s, 1, 9) == "exec-lua:" then
      __ydwe_exec(ssub(s, 10))
      return 0
    end
    if f then return f(s, ...) end
    return 0
  end)
end
gancho_exec("AbilityId")
gancho_exec("Cheat")



do
  local f = rawget(G, "ExecuteFunc")
  rawset(G, "ExecuteFunc", function(nome, ...)
    if nome == "main" and __ydwe_main_rodou then
      __ydwe_ausente["main again (ExecuteFunc)"] = (__ydwe_ausente["main again (ExecuteFunc)"] or 0) + 1
      return
    end
    if f then return f(nome, ...) end
  end)
end

do
  local f = rawget(G, "StartCampaignAI")
  rawset(G, "StartCampaignAI", function(p, s)
    if type(s) == "string" and ssub(s, 1, 8) == "callback" then return end
    if f then return f(p, s) end
  end)
end



function __exs(n)
  local f = __exs_fn[n]
  if f == nil then return "" end
  local ok, r = xpcall(f, errh)
  if not ok then __logerr("exs " .. n .. ": " .. tostring(r)) return "" end
  if r == nil then return nil end
  return __tostr(r)
end
do
  local visto = {}
  rawset(G, "EXExecuteScript", function(s)
    if type(s) ~= "string" then return "" end
    local f = load("return " .. s, "=exs", "t", LENV) or load(s, "=exs", "t", LENV)
    if not f then
      local k = ssub(s, 1, 60)
      if not visto[k] then visto[k] = true __logerr("exs: does not compile: " .. k) end
      return ""
    end
    local ok, v = xpcall(f, errh)
    if not ok then __logerr("exs: " .. tostring(v)) return "" end
    if v == nil then return nil end
    return __tostr(v)
  end)
end
end
