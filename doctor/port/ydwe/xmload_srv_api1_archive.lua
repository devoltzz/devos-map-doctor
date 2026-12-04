



do
  local SRV = __xm_srv
  if not SRV then return end
  local B = '/api/v1/client'




  local CFG = {}
  local function cfg_list(name)
    if CFG[name] == nil then
      local ok, t = pcall(require, 'game.config.AllTables.' .. name)
      CFG[name] = (ok and type(t) == 'table') and t or false
    end
    return CFG[name] or nil
  end
  local IDX = {}
  local function cfg_by(name, key)
    local k = name .. '.' .. key
    if IDX[k] == nil then
      local m = {}
      local t = cfg_list(name)
      if t then for _, r in ipairs(t) do local kv = type(r) == 'table' and r[key] or nil; if kv ~= nil then m[kv] = r end end end
      IDX[k] = m
    end
    return IDX[k]
  end
  local function item_cfg(itemId) return cfg_by('save_items', 'itemId')[itemId] end
  local function equip_cfg(itemId) return cfg_by('save_equipment', 'itemId')[itemId] end
  local function pet_cfg(petId) return cfg_by('pet_config', 'petId')[petId] end




  local function num(v) return tonumber(v) end
  local function int(v)
    v = tonumber(v)
    if v == nil then return nil end
    return math.tointeger(v) or math.floor(v)
  end
  local function R(n)
    local v = SRV.rand(n)
    return math.tointeger(v) or math.floor(v)
  end
  local function rand_int(a, b)
    if b < a then a, b = b, a end
    return a + R(b - a + 1) - 1
  end
  local function chance(p) return SRV.random() < p end
  local function weighted(list, wkey)
    local total = 0
    for _, r in ipairs(list) do total = total + (num(r[wkey]) or 1) end
    if total <= 0 then return nil end
    local x = SRV.random() * total
    for _, r in ipairs(list) do
      x = x - (num(r[wkey]) or 1)
      if x < 0 then return r end
    end
    return list[#list]
  end
  local function fail(msg, code) return nil, code or 400, msg end

  local BAG_UNLOCKED, BAG_HARDMAX = 60, 90
  local PET_UNLOCKED, PET_HARDMAX = 8, 24
  local BOOK_UNLOCKED, BOOK_HARDMAX = 20, 45
  local PET_MAX_LEVEL = 65
  local PET_POINTS_PER_LEVEL = 5
  local DURABILITY_MAX = 500

  local function ensure(doc)
    if type(doc.bag) ~= 'table' then doc.bag = {} end
    if type(doc.equipped) ~= 'table' then doc.equipped = {} end
    if type(doc.pets) ~= 'table' then doc.pets = {} end
    if type(doc.pet_skill_books) ~= 'table' then doc.pet_skill_books = {} end
    return doc
  end
  local function bag_cap(doc) return int(doc.bag_unlocked) or BAG_UNLOCKED end
  local function pet_cap(doc) return int(doc.pet_unlocked) or PET_UNLOCKED end
  local function book_cap(doc) return int(doc.book_unlocked) or BOOK_UNLOCKED end

  local function find_by_id(list, id)
    if id == nil then return nil end
    id = tostring(id)
    for i, r in ipairs(list) do if tostring(r.id) == id then return i, r end end
    return nil
  end
  local function count_of(list, itemId)
    local n = 0
    for _, r in ipairs(list) do if int(r.itemId) == itemId then n = n + (int(r.count) or 1) end end
    return n
  end

  local function take(list, itemId, n)
    if count_of(list, itemId) < n then return false end
    for i = #list, 1, -1 do
      if n <= 0 then break end
      local r = list[i]
      if int(r.itemId) == itemId then
        local c = int(r.count) or 1
        local k = math.min(c, n)
        n = n - k
        if c - k <= 0 then table.remove(list, i) else r.count = c - k end
      end
    end
    return true
  end
  local function snapshot(list)
    local s = {}
    for i, r in ipairs(list) do s[i] = { r, r.count } end
    return s
  end
  local function restore(list, s)
    for i = #list, 1, -1 do list[i] = nil end
    for i, e in ipairs(s) do e[1].count = e[2]; list[i] = e[1] end
  end
  local function item_name(itemId)
    local c = item_cfg(itemId) or equip_cfg(itemId)
    return c and c.name or tostring(itemId)
  end
  local function is_equipment_id(itemId) return equip_cfg(itemId) ~= nil or (itemId >= 1 and itemId < 10000) end


  local function date_text(t)
    t = int(t) or 0
    local days, s = t // 86400, t % 86400
    local z = days + 719468
    local era = z // 146097
    local doe = z - era * 146097
    local yoe = (doe - doe // 1460 + doe // 36524 - doe // 146096) // 365
    local y = yoe + era * 400
    local doy = doe - (365 * yoe + yoe // 4 - yoe // 100)
    local mp = (5 * doy + 2) // 153
    local d = doy - (153 * mp + 2) // 5 + 1
    local m = mp < 10 and mp + 3 or mp - 9
    if m <= 2 then y = y + 1 end
    return string.format('%04d-%02d-%02d %02d:%02d:%02d', y, m, d, s // 3600, (s % 3600) // 60, s % 60)
  end





  local function make_equipment(itemId, extra)
    local c = equip_cfg(itemId) or {}
    local id = SRV.id('eq')
    local r = {
      id = id, instanceId = id, itemId = itemId, count = 1,
      name = c.name or tostring(itemId), level = int(c.level) or 0, buwei = int(c.buwei) or 0,
      durability = DURABILITY_MAX, repair_fail_count = 0, jianding = false,
    }
    if type(extra) == 'table' then
      for k, v in pairs(extra) do if k ~= 'identified' and k ~= 'now' then r[k] = v end end
    end
    return r
  end

  local function effect_pool(kind)
    local t, out = cfg_list('effect_skills'), {}
    if t then for _, e in ipairs(t) do if int(e.type) == kind then out[#out + 1] = e end end end
    return out
  end


  local TEXIAO_CHANCE, TEJI_CHANCE = 0.10, 0.10
  local function identify(rec, now)
    local c = equip_cfg(int(rec.itemId)) or {}
    local attr, fujia = {}, {}
    for k, rg in pairs(type(c.attr_range) == 'table' and c.attr_range or {}) do
      local a, b = int(rg[1]), int(rg[2])
      if a and b and not (a == -1 and b == -1) then attr[k] = rand_int(a, b) + 2 end
    end
    for k, rg in pairs(type(c.fujia_attr_range) == 'table' and c.fujia_attr_range or {}) do
      local a, b = int(rg[1]), int(rg[2])
      if a and b and not (a == -1 and b == -1) then fujia[k] = rand_int(a, b) + rand_int(0, 2) end
    end
    if next(attr) == nil then attr.hp_max = 0 end
    rec.attr, rec.fujia_attr = attr, fujia

    local tx = {}
    for _, v in ipairs(type(c.texiao) == 'table' and c.texiao or {}) do if (int(v) or -1) > 0 then tx[#tx + 1] = int(v) end end
    if #tx == 0 and chance(TEXIAO_CHANCE) then
      local e = weighted(effect_pool(1), 'weight'); if e then tx[1] = int(e.id) end
    end
    if #tx > 0 then rec.texiao = tx end
    local tj = int(c.tejiId) or -1
    if tj <= 0 and chance(TEJI_CHANCE) then
      local e = weighted(effect_pool(2), 'weight'); if e then tj = int(e.id) end
    end
    if tj > 0 then rec.teji = tj end
    rec.jianding = true
    rec.jiandingAt = date_text(now)
    return rec
  end



  local function give_item(doc, itemId, count, extra)
    ensure(doc)
    itemId = int(itemId)
    count = int(count) or 1
    local added, skipped = {}, {}
    if not itemId or count <= 0 then return added, skipped end
    if is_equipment_id(itemId) and not item_cfg(itemId) then
      for _ = 1, count do
        if #doc.bag >= bag_cap(doc) then
          skipped[#skipped + 1] = { itemId = itemId, name = item_name(itemId), count = 1 }
        else
          local r = make_equipment(itemId, extra)
          if type(extra) == 'table' and extra.identified then identify(r, extra.now or 0) end
          doc.bag[#doc.bag + 1] = r
          added[#added + 1] = r
        end
      end
      return added, skipped
    end
    local c = item_cfg(itemId) or {}
    local list, cap = doc.bag, bag_cap(doc)
    if int(c.type) == 1 then list, cap = doc.pet_skill_books, book_cap(doc) end
    local function new_rec(n)
      local r = { id = SRV.id('it'), itemId = itemId, count = n, name = c.name or tostring(itemId) }
      if type(extra) == 'table' then for k, v in pairs(extra) do if r[k] == nil then r[k] = v end end end
      return r
    end
    if c.canStack ~= false then
      for _, r in ipairs(list) do
        if int(r.itemId) == itemId then
          r.count = (int(r.count) or 1) + count
          added[#added + 1] = r
          return added, skipped
        end
      end
      if #list >= cap then
        skipped[#skipped + 1] = { itemId = itemId, name = c.name or tostring(itemId), count = count }
      else
        local r = new_rec(count); list[#list + 1] = r; added[#added + 1] = r
      end
    else
      for _ = 1, count do
        if #list >= cap then
          skipped[#skipped + 1] = { itemId = itemId, name = c.name or tostring(itemId), count = 1 }
        else
          local r = new_rec(1); list[#list + 1] = r; added[#added + 1] = r
        end
      end
    end
    return added, skipped
  end
  SRV.give_item = give_item

  local function skipped_or_nil(s)
    if s and #s > 0 then
      local out = {}
      for i, e in ipairs(s) do out[i] = { name = e.name, count = e.count, itemId = e.itemId } end
      return out
    end
    return nil
  end


  local function find_equipment(doc, id)
    local i, r = find_by_id(doc.bag, id)
    if r then return r, 'bag', i end
    i, r = find_by_id(doc.equipped, id)
    if r then return r, 'equipped', i end
    return nil
  end




  SRV.route('GET', B .. '/inventory/bag', function(req)
    local doc = ensure(req.doc)
    return doc.bag, 200, 'ok', { bagCapacity = { used = #doc.bag, unlocked = bag_cap(doc), hardMax = BAG_HARDMAX, bonus = 0 } }
  end)

  SRV.route('GET', B .. '/inventory/pet-skill-books', function(req)
    local doc = ensure(req.doc)
    return doc.pet_skill_books, 200, 'ok', { petSkillBookCapacity = { unlocked = book_cap(doc), hardMax = BOOK_HARDMAX } }
  end)

  SRV.route('GET', B .. '/inventory/equipped', function(req)
    return ensure(req.doc).equipped
  end)




  local IDENTIFIER = 10000
  SRV.route('GET', B .. '/equip/jianding', function(req)
    local doc = ensure(req.doc)
    local rec = find_equipment(doc, req.query.id)
    if not rec then return fail('Equipment not found') end
    if rec.jianding == true and type(rec.attr) == 'table' then return fail('This equipment is already identified') end
    if not take(doc.bag, IDENTIFIER, 1) then return fail('You need an Identify Scroll') end
    identify(rec, req.now)
    return rec
  end)

  local DECOMPOSE_REWARD = 10010
  SRV.route('GET', B .. '/equip/fenjie', function(req)
    local doc = ensure(req.doc)
    local i, rec = find_by_id(doc.bag, req.query.id)
    if not rec or rec.buwei == nil then return fail('Equipment not found in the bag') end
    table.remove(doc.bag, i)
    local c = equip_cfg(int(rec.itemId)) or {}
    local n = int(c.fenjie_huode_shuliang) or 1
    if rec.qianghua_dazao == true then n = n + math.max(1, math.floor((int(rec.level) or 0) / 4 + 0.5)) end
    local _, skipped = give_item(doc, DECOMPOSE_REWARD, n)
    return { deletedEquip = rec, rewardItemId = DECOMPOSE_REWARD, rewardCount = n, skippedDrops = skipped_or_nil(skipped) }
  end)

  SRV.route('GET', B .. '/equip/chuandai', function(req)
    local doc = ensure(req.doc)
    local i, rec = find_by_id(doc.bag, req.query.id)
    if not rec or rec.buwei == nil then return fail('Equipment not found in the bag') end
    if type(rec.attr) ~= 'table' then return fail('Identify this equipment first') end
    local buwei = int(rec.buwei)
    local wi, old = nil, nil
    for k, e in ipairs(doc.equipped) do if int(e.buwei) == buwei then wi, old = k, e end end
    if old then
      doc.equipped[wi] = rec
      doc.bag[i] = old
    else
      table.remove(doc.bag, i)
      doc.equipped[#doc.equipped + 1] = rec
    end
    return { equippedItems = doc.equipped, replacedEquip = old }
  end)

  SRV.route('GET', B .. '/equip/xiexia', function(req)
    local doc = ensure(req.doc)
    local i, rec = find_by_id(doc.equipped, req.query.id)
    if not rec then return fail('Equipment is not worn') end
    if #doc.bag >= bag_cap(doc) then return fail('Your bag is full') end
    table.remove(doc.equipped, i)
    doc.bag[#doc.bag + 1] = rec
    return { equippedItems = doc.equipped, unequippedEquip = rec }
  end)




  local STRENGTH_STONE, PEARL = 10010, 10003
  local function is_book(itemId)
    local c = item_cfg(itemId)
    return c ~= nil and int(c.buwei) ~= nil and int(c.buwei) >= 0 and tostring(c.name or ''):find('\229\136\182\233\128\160\228\185\166', 1, true) ~= nil
      or (itemId >= 40000 and itemId <= 40999)
  end
  local function is_iron(itemId) return itemId >= 45000 and itemId <= 45999 end

  local function forge(req, strengthened)
    local doc = ensure(req.doc)
    local body = req.body or {}
    local bookId, ironId = int(body.bookItemId), int(body.ironItemId)
    if not bookId or not ironId or not is_book(bookId) or not is_iron(ironId) then return fail('Put a recipe book and refined iron') end
    local bc, ic = item_cfg(bookId) or {}, item_cfg(ironId) or {}
    local level = int(bc.flag2) or 0
    if (int(ic.flag2) or level) ~= level then return fail('The iron level does not match the recipe book') end
    local buwei = int(bc.buwei) or 0

    local cands, all = {}, cfg_list('save_equipment') or {}
    for _, e in ipairs(all) do if int(e.level) == level and int(e.buwei) == buwei then cands[#cands + 1] = e end end
    if #cands == 0 then return fail('Nothing can be forged from this recipe') end
    local kind = tostring(bc.name or ''):gsub('\229\136\182\233\128\160\228\185\166', '')
    local pick
    if kind ~= '' then for _, e in ipairs(cands) do if tostring(e.name or ''):find(kind, 1, true) then pick = e end end end
    pick = pick or cands[R(#cands)]
    local stones = math.max(1, math.floor(level / 4 + 0.5))
    local snap = snapshot(doc.bag)
    if not take(doc.bag, bookId, 1) then restore(doc.bag, snap); return fail('Recipe book missing') end
    if not take(doc.bag, ironId, 1) then restore(doc.bag, snap); return fail('Refined iron missing') end
    if strengthened and not take(doc.bag, STRENGTH_STONE, stones) then
      restore(doc.bag, snap); return fail(string.format('You need %d forging strengthening stones', stones))
    end
    local who = type(doc.player) == 'table' and (doc.player.roleName or doc.player.name) or nil
    local extra = { dazao_playerName = who and tostring(who) or '' }
    if strengthened then extra.qianghua_dazao = true end
    local added, skipped = give_item(doc, int(pick.itemId), 1, extra)
    if #added == 0 then restore(doc.bag, snap); return { skipped = skipped_or_nil(skipped) }, 400, 'Your bag is full' end
    return { equip = added[1], consumed = { { itemId = bookId, count = 1 }, { itemId = ironId, count = 1 },
      strengthened and { itemId = STRENGTH_STONE, count = stones } or nil } }
  end
  SRV.route('POST', B .. '/equip/dazao', function(req) return forge(req, false) end)
  SRV.route('POST', B .. '/equip/qianghua_dazao', function(req) return forge(req, true) end)


  local GEM_SLOTS = { [1] = { 0, 1 }, [2] = { 1, 2 }, [3] = { 0, 3 }, [4] = { 3, 4 }, [5] = { 4, 5 }, [6] = { 2, 5 } }
  local function gem_info(itemId)
    local c = item_cfg(itemId)
    if c then
      local kind, lv = int(c.flag3) or -1, int(c.flag2) or 0
      if kind >= 1 and kind <= 6 and lv >= 1 then return kind, lv, c end
      return nil
    end
    if itemId >= 46000 and itemId <= 46089 then
      local k = itemId - 46000
      return k % 6 + 1, k // 6 + 1, nil
    end
    return nil
  end
  local function combine_rate(c, level)
    local d = c and tostring(c.desc or ''):gsub('|c%x%x%x%x%x%x%x%x', ''):gsub('|r', '') or ''
    local p = d:match('\230\136\144\229\138\159\231\142\135[^%d]*(%d+)%%')
    if p then return tonumber(p) / 100 end
    if level <= 8 then return 1 end
    return math.max(0.4, 1 - (level - 8) * 0.1)
  end

  SRV.route('POST', B .. '/equip/hecheng', function(req)
    local doc = ensure(req.doc)
    local gemId = int((req.body or {}).gemItemId)
    local kind, lv, c = gem_info(gemId or -1)
    if not kind then return fail('This is not a gem') end
    if lv >= 15 then return fail('This gem is already at level 15') end
    if count_of(doc.bag, gemId) < 3 then return fail('You need 3 gems of the same level') end
    local rate = combine_rate(c, lv)
    if chance(rate) then
      take(doc.bag, gemId, 3)
      local nextId = gemId + 6
      local added, skipped = give_item(doc, nextId, 1)
      return { success = true, gem = added[1], gemItemId = nextId, rate = rate, skipped = skipped_or_nil(skipped) }
    end
    take(doc.bag, gemId, 1)
    return { success = false, lost = { itemId = gemId, count = 1 }, rate = rate }, 400, 'Gem combine failed: one gem broke'
  end)

  SRV.route('POST', B .. '/equip/xiangqian', function(req)
    local doc = ensure(req.doc)
    local body = req.body or {}
    local rec = find_equipment(doc, body.id)
    if not rec then return fail('Equipment not found') end
    local gemId = int(body.gemItemId)
    local kind, lv = gem_info(gemId or -1)
    if not kind then return fail('This is not a gem') end
    local okSlot = false
    for _, b in ipairs(GEM_SLOTS[kind]) do if b == int(rec.buwei) then okSlot = true end end
    if not okSlot then return fail('This gem cannot be set in this slot') end
    if not take(doc.bag, gemId, 1) then return fail('Gem missing') end
    local old = rec.baoshi
    rec.baoshi = { type = kind, level = lv, itemId = gemId }
    local back
    if type(old) == 'table' then
      local oid = int(old.itemId) or (46000 + ((int(old.level) or 1) - 1) * 6 + (int(old.type) or 1) - 1)
      back = (give_item(doc, oid, 1))[1]
    end
    return { equip = rec, returnedGem = back }
  end)

  SRV.route('POST', B .. '/equip/xiuli', function(req)
    local doc = ensure(req.doc)
    local rec = find_equipment(doc, (req.body or {}).id)
    if not rec then return fail('Equipment not found') end
    local d = int(rec.durability) or 0
    if d >= DURABILITY_MAX then return fail('Durability is already full') end
    if not take(doc.bag, PEARL, 1) then return fail('You need a Pearl') end
    rec.durability = math.min(DURABILITY_MAX, d + 100)
    return { success = true, equip = rec, consume = { itemId = PEARL, count = 1 } }
  end)




  local function need_exp(level)
    local r = cfg_by('pet_level_exp', 'level')[level]
    return r and int(r.exp) or (1000 + level * 300)
  end
  local function points_total(p)
    local t = int(p.freeAttrPoints) or 0
    for _, k in ipairs({ 'liliang', 'zhili', 'minjie', 'tizhi' }) do t = t + (int((p.attrPoints or {})[k]) or 0) end
    return t
  end

  local function roll_tier(super)
    local x = R(100)
    if super then return x <= 50 and 100 or (x <= 75 and 50 or 25) end
    return x <= 4 and 100 or (x <= 52 and 50 or 25)
  end
  local function roll_skills(c)
    local s = {}
    for _, v in ipairs(type(c.mustSkill) == 'table' and c.mustSkill or {}) do s[#s + 1] = int(v) end
    for _, v in ipairs(type(c.expandSkill) == 'table' and c.expandSkill or {}) do if chance(0.5) then s[#s + 1] = int(v) end end
    return s
  end
  local function roll_body(p, c, tier)
    local zz = {}
    for _, k in ipairs({ 'zz_gongji', 'zz_fali', 'zz_sudu', 'zz_tili' }) do
      local rg = type(c.zizhi_range) == 'table' and c.zizhi_range[k] or nil
      zz[k] = rg and rand_int(int(rg[1]) or 0, int(rg[2]) or 0) or 800
    end
    p.zizhi = zz
    local g = type(c.growRange) == 'table' and c.growRange or { 1.15, 1.28 }
    local lo, hi = math.floor((num(g[1]) or 1.15) * 100 + 0.5), math.floor((num(g[2]) or 1.28) * 100 + 0.5)
    p.grow = rand_int(lo, hi) / 100
    p.level = math.max(1, int(c.level) or 1)
    p.exp = 0
    p.needExp = need_exp(p.level)
    p.maxLevel = PET_MAX_LEVEL
    p.attrPoints = { liliang = 0, zhili = 0, minjie = 0, tizhi = 0 }
    p.freeAttrPoints = p.level * PET_POINTS_PER_LEVEL + tier
    p.mustSkill = {}
    for _, v in ipairs(type(c.mustSkill) == 'table' and c.mustSkill or {}) do p.mustSkill[#p.mustSkill + 1] = int(v) end
    p.skillPool = roll_skills(c)
    return p
  end
  local function new_pet(c)
    local p = { id = SRV.id('pet'), petId = int(c.petId), name = c.name or ('Pet ' .. tostring(c.petId)), defaultDeploy = false }
    return roll_body(p, c, roll_tier(false))
  end
  local function find_pet(doc, id) return find_by_id(doc.pets, id) end
  local function refresh_pet(p)
    p.maxLevel = PET_MAX_LEVEL
    p.needExp = need_exp(int(p.level) or 1)
    return p
  end

  SRV.route('GET', B .. '/pet/getAllPets', function(req)
    local doc = ensure(req.doc)
    for _, p in ipairs(doc.pets) do refresh_pet(p) end
    return doc.pets, 200, 'ok', { petCapacity = { unlocked = pet_cap(doc), hardMax = PET_HARDMAX } }
  end)

  local EGG0 = 30000
  SRV.route('GET', B .. '/pet/fuhua', function(req)
    local doc = ensure(req.doc)
    local diff = int(req.query.difficulty) or 1
    local egg = EGG0 + diff - 1
    if #doc.pets >= pet_cap(doc) then return fail('Your pet slots are full') end
    local pool = {}
    for _, c in ipairs(cfg_list('pet_config') or {}) do if int(c.difficulty) == diff then pool[#pool + 1] = c end end
    if #pool == 0 then return fail('No pet hatches from this egg') end
    if not take(doc.bag, egg, 1) then return fail('You have no such pet egg') end
    local p = new_pet(pool[R(#pool)])
    if #doc.pets == 0 then p.defaultDeploy = true end
    doc.pets[#doc.pets + 1] = p
    return { pet = p, drops = { { type = 'pet', itemId = p.petId, count = 1, name = p.name } },
      consume = { itemId = egg, count = 1, name = item_name(egg) } }
  end)

  local GOLD_DEW, SUPER_GOLD_DEW, MOON_DEW = 10002, 10004, 10011
  SRV.route('GET', B .. '/pet/xilian', function(req)
    local doc = ensure(req.doc)
    local _, p = find_pet(doc, req.query.id)
    if not p then return fail('Pet not found') end
    local itemId = int(req.query.itemId) or GOLD_DEW
    if itemId ~= GOLD_DEW and itemId ~= SUPER_GOLD_DEW then return fail('This item cannot reroll a pet') end
    if not take(doc.bag, itemId, 1) then return fail('You have no ' .. item_name(itemId)) end
    local c = pet_cfg(int(p.petId)) or {}
    roll_body(p, c, roll_tier(itemId == SUPER_GOLD_DEW))
    return { pet = p, consume = { itemId = itemId, count = 1, name = item_name(itemId) } }
  end)

  SRV.route('GET', B .. '/pet/yuehua', function(req)
    local doc = ensure(req.doc)
    local _, p = find_pet(doc, req.query.id)
    if not p then return fail('Pet not found') end
    local lv = int(p.level) or 1
    if lv >= PET_MAX_LEVEL then return fail('This pet is already at the maximum level') end
    if not take(doc.bag, MOON_DEW, 1) then return fail('You have no ' .. item_name(MOON_DEW)) end
    local exp, ups = (int(p.exp) or 0) + 1000, 0
    while lv < PET_MAX_LEVEL and exp >= need_exp(lv) do
      exp = exp - need_exp(lv); lv = lv + 1; ups = ups + 1
      p.freeAttrPoints = (int(p.freeAttrPoints) or 0) + PET_POINTS_PER_LEVEL
    end
    if lv >= PET_MAX_LEVEL then exp = 0 end
    p.level, p.exp = lv, exp
    refresh_pet(p)
    return { pet = p, consume = { itemId = MOON_DEW, count = 1, name = item_name(MOON_DEW) },
      result = { levelUps = ups, expAdded = 1000 } }
  end)

  SRV.route('POST', B .. '/pet/dashu', function(req)
    local doc = ensure(req.doc)
    local body = req.body or {}
    local _, p = find_pet(doc, body.petId)
    if not p then return fail('Pet not found') end
    local book = int(body.skillBookItemId)
    if not book then return fail('Choose a skill book') end
    if count_of(doc.pet_skill_books, book) < 1 then return fail('You have no such skill book') end
    p.skillPool = type(p.skillPool) == 'table' and p.skillPool or {}
    for _, s in ipairs(p.skillPool) do if int(s) == book then return fail('The pet already knows this skill') end end
    local c = pet_cfg(int(p.petId)) or {}
    local maxCnt = int(c.maxSkillCnt) or 36
    local must = {}
    for _, v in ipairs(type(c.mustSkill) == 'table' and c.mustSkill or {}) do must[int(v)] = true end
    take(doc.pet_skill_books, book, 1)
    local removed

    for i, s in ipairs(p.skillPool) do if int(s) == book - 5000 then removed = int(s); p.skillPool[i] = book end end
    if not removed then
      local n = #p.skillPool
      local replaceable = {}
      for i, s in ipairs(p.skillPool) do if not must[int(s)] then replaceable[#replaceable + 1] = i end end
      if #replaceable > 0 and (n >= maxCnt or chance(n / (n + 4))) then
        local i = replaceable[R(#replaceable)]
        removed = int(p.skillPool[i]); p.skillPool[i] = book
      else
        p.skillPool[#p.skillPool + 1] = book
      end
    end
    return { pet = p, removedSkillId = removed, addedSkillId = book,
      consume = { itemId = book, count = 1, name = item_name(book) } }
  end)

  SRV.route('POST', B .. '/pet/hechong', function(req)
    local doc = ensure(req.doc)
    local body = req.body or {}
    local mi, main = find_pet(doc, body.mainId)
    local si, sub = find_pet(doc, body.subId)
    if not main or not sub or mi == si then return fail('Choose two different pets') end
    local base = chance(0.5) and main or sub
    local c = pet_cfg(int(base.petId)) or {}
    local np = { id = SRV.id('pet'), petId = int(base.petId), name = base.name or c.name,
      defaultDeploy = (main.defaultDeploy == true or sub.defaultDeploy == true) }
    local zz = {}
    for _, k in ipairs({ 'zz_gongji', 'zz_fali', 'zz_sudu', 'zz_tili' }) do
      local a, b = int((main.zizhi or {})[k]) or 800, int((sub.zizhi or {})[k]) or 800
      zz[k] = rand_int(math.min(a, b), math.max(a, b))
    end
    np.zizhi = zz
    local ga, gb = math.floor((num(main.grow) or 1.15) * 100 + 0.5), math.floor((num(sub.grow) or 1.15) * 100 + 0.5)
    np.grow = rand_int(math.min(ga, gb), math.max(ga, gb)) / 100
    np.level = math.max(1, math.min(int(main.level) or 1, int(sub.level) or 1))
    np.exp = 0
    np.attrPoints = { liliang = 0, zhili = 0, minjie = 0, tizhi = 0 }
    np.freeAttrPoints = np.level * PET_POINTS_PER_LEVEL + roll_tier(false)
    np.mustSkill = {}
    local seen, skills = {}, {}
    for _, v in ipairs(type(c.mustSkill) == 'table' and c.mustSkill or {}) do
      np.mustSkill[#np.mustSkill + 1] = int(v); seen[int(v)] = true; skills[#skills + 1] = int(v)
    end
    for _, src in ipairs({ main.skillPool or {}, sub.skillPool or {} }) do
      for _, s in ipairs(src) do
        s = int(s)
        if s and not seen[s] then seen[s] = true; if chance(0.5) then skills[#skills + 1] = s end end
      end
    end
    np.skillPool = skills
    refresh_pet(np)
    if mi > si then table.remove(doc.pets, mi); table.remove(doc.pets, si); table.insert(doc.pets, si, np)
    else table.remove(doc.pets, si); table.remove(doc.pets, mi); table.insert(doc.pets, mi, np) end
    return { pet = np, mainPet = { id = main.id, petId = main.petId, name = main.name },
      subPet = { id = sub.id, petId = sub.petId, name = sub.name },
      mergeInfo = { fromPetId = base.petId, skillCount = #skills } }
  end)

  SRV.route('POST', B .. '/pet/rename', function(req)
    local doc = ensure(req.doc)
    local body = req.body or {}
    local _, p = find_pet(doc, body.petId)
    if not p then return fail('Pet not found') end
    local name = tostring(body.name or '')
    if name == '' then return fail('Enter a name') end
    if #name > 48 then return fail('This name is too long') end
    p.name = name
    return { pet = p }
  end)

  SRV.route('POST', B .. '/pet/setDefaultDeploy', function(req)
    local doc = ensure(req.doc)
    local _, p = find_pet(doc, (req.body or {}).petId)
    if not p then return fail('Pet not found') end
    for _, o in ipairs(doc.pets) do o.defaultDeploy = (o == p) end
    return { pet = p }
  end)

  SRV.route('POST', B .. '/pet/fangsheng', function(req)
    local doc = ensure(req.doc)
    local i, p = find_pet(doc, (req.body or {}).petId)
    if not p then return fail('Pet not found') end
    table.remove(doc.pets, i)
    return { pet = p }
  end)

  SRV.route('POST', B .. '/pet/resetAttr', function(req)
    local doc = ensure(req.doc)
    local _, p = find_pet(doc, (req.body or {}).petId)
    if not p then return fail('Pet not found') end
    local total = points_total(p)
    p.attrPoints = { liliang = 0, zhili = 0, minjie = 0, tizhi = 0 }
    p.freeAttrPoints = total
    return { pet = p }
  end)

  SRV.route('POST', B .. '/pet/updateAttr', function(req)
    local doc = ensure(req.doc)
    local body = req.body or {}
    local _, p = find_pet(doc, body.petId)
    if not p then return fail('Pet not found') end
    local ap = type(body.attrPoints) == 'table' and body.attrPoints or {}
    local new, sum = {}, 0
    for _, k in ipairs({ 'liliang', 'zhili', 'minjie', 'tizhi' }) do
      local v = int(ap[k]) or 0
      if v < 0 then return fail('Invalid attribute points') end
      new[k] = v; sum = sum + v
    end
    local free = int(body.freeAttrPoints) or 0
    if free < 0 or sum + free ~= points_total(p) then return fail('Attribute points do not add up') end
    p.attrPoints, p.freeAttrPoints = new, free
    return { pet = p }
  end)
end
