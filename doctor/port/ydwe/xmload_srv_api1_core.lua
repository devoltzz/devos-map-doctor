



do
  local SRV = __xm_srv
  if not SRV then return end
  local B = '/api/v1/client'





  local LEVEL_EXP = {0,100,222,367,534,724,936,1170,1427,1706,2008,2332,2679,3048,3439,3853,4289,4748,
    5229,5732,6258,6806,7377,7970,8585,9223,9883,10566,11271,11998,12748,13520,14315,15132,15972,16834,
    17718,18625,19554,20506,21480,22476,23495,24536,25600,26686,27794,28925,30078,31254,32452,33673,
    34916,36181,37469,38779,40112,41467,42844,44244}
  local MAX_LEVEL = 60
  local POINTS_PER_LEVEL = 5
  local ATTR_KEYS = {'liliang', 'zhili', 'minjie', 'tizhi'}
  local DIFFICULTY_MAX = 6
  local SECRET_CODE = '168'
  local SECRET_WELFARE_ID = '1'
  local SKIN_FRAGMENT_COST = 40

  local LOOK_TYPE = {[1]=1,[2]=1,[3]=1,[4]=3,[5]=3,[6]=3,[7]=3,[8]=1,[9]=1,[10]=1,[11]=1}

  local FISH_DURATION = 28800
  local FISH_MAX_TICKS = 240
  local FISH_DAILY_LIMIT = 30
  local FISH_EXP_PER_TICK = 10
  local FISH_ITEM_ODDS = 8
  local FISH_POOL = {10000, 10002, 10003, 10011}
  local PAGODA_REWARDS_PER_GAME = 5
  local DAY_OFFSET = 8 * 3600

  local CHECKIN = {
    {itemId = 10000, count = 5}, {itemId = 10002, count = 2}, {itemId = 10003, count = 5},
    {itemId = 10011, count = 2}, {itemId = 10000, count = 10}, {itemId = 10004, count = 1},
    {itemId = 30000, count = 1},
  }

  local ITEM_NAME = {
    [10000] = 'Identification Charm', [10002] = 'Golden Willow Dew', [10003] = 'Pearl',
    [10004] = 'Super Golden Willow Dew', [10011] = 'Moonlight Dew',
    [30000] = 'Pet Egg N1', [30001] = 'Pet Egg N2', [30002] = 'Pet Egg N3', [30003] = 'Pet Egg N4',
    [30004] = 'Pet Egg N5', [30005] = 'Pet Egg N6',
  }
  for i = 45000, 45005 do ITEM_NAME[i] = 'Refined Iron' end


  local MSG = {
    session   = 'Login data is not ready yet, please re-enter the game',
    attr      = 'The attribute update returned bad data',
    secret    = 'This secret code reward was already claimed',
    secretBad = 'Failed to claim the secret code reward',
    look      = 'Unlock failed',
    title     = 'Not unlocked yet',
    checkin   = 'There is no check-in reward to claim now',
    reward    = 'The settlement was refused',
    param     = 'Invalid parameters',
  }




  local floor = math.floor
  local function num(v, d)
    local n = tonumber(v)
    if n == nil or n ~= n then return d end
    return n
  end
  local function int(v, d)
    local n = num(v, nil)
    if n == nil then return d end
    n = floor(n)
    return math.tointeger(n) or n
  end

  local function today(now) return (int(now, 0) + DAY_OFFSET) // 86400 end


  local function iso(now)
    local t = int(now, 0) + DAY_OFFSET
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
    return string.format('%04d-%02d-%02dT%02d:%02d:%02d', y, m, d, s // 3600, (s % 3600) // 60, s % 60)
  end

  local function level_of(exp)
    for lv = MAX_LEVEL, 1, -1 do
      if LEVEL_EXP[lv] <= exp then return lv end
    end
    return 1
  end


  local function P(doc)
    local p = doc.player
    if type(p) ~= 'table' then p = {}; doc.player = p end
    p.level = int(p.level, 1)
    p.exp = int(p.exp, 0)
    p.freeAttrPoint = int(p.freeAttrPoint, 0)
    if type(p.attr) ~= 'table' then p.attr = {} end
    for _, k in ipairs(ATTR_KEYS) do p.attr[k] = int(p.attr[k], 0) end
    p.totalPassCount = int(p.totalPassCount, 0)
    if type(p.difficulty) ~= 'table' then p.difficulty = {} end
    for d = 1, DIFFICULTY_MAX do
      local k = 'N' .. d
      local e = p.difficulty[k]
      if type(e) ~= 'table' then e = {}; p.difficulty[k] = e end
      e.count = int(e.count, 0)
      e.perfect = e.perfect == true
      e.mvp = e.mvp == true
      e.maxCombatPower = int(e.maxCombatPower, 0)
    end
    if type(p.look) ~= 'table' then p.look = {} end
    p.titleLookId = int(p.titleLookId, 0)
    if type(p.skinFragment) ~= 'table' then p.skinFragment = {} end
    if type(p.welfare) ~= 'table' then p.welfare = {} end
    p.refineryTowerFloor = int(p.refineryTowerFloor, 0)
    p.pagodaRewardFloor = int(p.pagodaRewardFloor, 0)
    p.shenhuaSlotCount = int(p.shenhuaSlotCount, 0)
    if type(p.session) ~= 'table' then p.session = {} end
    if type(p.ranks) ~= 'table' then p.ranks = {} end
    return p
  end

  local function has_look(p, id)
    for _, v in pairs(p.look) do
      if tonumber(v) == id then return true end
    end
    return false
  end




  local function view(doc)
    local p = P(doc)
    local attr = {}
    for _, k in ipairs(ATTR_KEYS) do attr[k] = p.attr[k] end
    local diff = {}
    for d = 1, DIFFICULTY_MAX do
      local e = p.difficulty['N' .. d]
      diff['N' .. d] = {count = e.count, perfect = e.perfect, mvp = e.mvp, maxCombatPower = e.maxCombatPower}
    end
    local look = {}
    for _, v in pairs(p.look) do look[#look + 1] = int(v, 0) end
    table.sort(look)
    local frag = {}
    for k, v in pairs(p.skinFragment) do frag[tostring(k)] = int(v, 0) end
    local welfare = {}
    for k, v in pairs(p.welfare) do welfare[tostring(k)] = v end
    return {
      playerId = p.playerId, roleName = p.roleName, mapName = p.mapName,
      level = p.level, exp = p.exp, freeAttrPoint = p.freeAttrPoint, attr = attr,
      totalPassCount = p.totalPassCount, difficulty = diff,
      look = look, titleLookId = p.titleLookId, skinFragment = frag, welfare = welfare,
      refineryTowerFloor = p.refineryTowerFloor, pagodaRewardFloor = p.pagodaRewardFloor,
      shenhuaSlotCount = p.shenhuaSlotCount, isVip = p.isVip == true,
    }
  end

  local function add_exp(doc, now, gain)
    local p = P(doc)
    gain = int(gain, 0)
    if gain <= 0 then return 0 end
    local before = p.level
    p.exp = math.min(p.exp + gain, LEVEL_EXP[MAX_LEVEL])
    local after = level_of(p.exp)
    if after > before then
      p.level = after
      p.freeAttrPoint = p.freeAttrPoint + (after - before) * POINTS_PER_LEVEL
      p.levelUpAt = iso(now)
    end
    return gain
  end
  SRV.add_player_exp = add_exp



  local function give(doc, itemId, count, granted, skipped, reason)
    local lost = 0
    if SRV.give_item then
      local _, sk = SRV.give_item(doc, itemId, count)
      if type(sk) == 'table' then
        for _, s in ipairs(sk) do lost = lost + int(s.count, 1) end
      end
    end
    if lost > count then lost = count end
    if count - lost > 0 then
      granted[#granted + 1] = {itemId = itemId, count = count - lost, name = ITEM_NAME[itemId]}
    end
    if lost > 0 then
      skipped[#skipped + 1] = {itemId = itemId, count = lost, name = ITEM_NAME[itemId],
                               reason = reason or 'bag_full'}
    end
    return lost == 0
  end


  local function session_ok(p, body)
    local s = p.session
    return type(body) == 'table' and s.gameId ~= nil and tostring(body.gameId) == s.gameId
      and tostring(body.finalToken) == s.token
  end




  SRV.route('POST', B .. '/game/enter', function(req)
    local p = P(req.doc)
    local b = req.body or {}
    p.playerId = b.playerId and tostring(b.playerId) or p.playerId
    p.mapName = b.mapName or p.mapName
    if type(b.roleName) == 'string' and b.roleName ~= '' then p.roleName = b.roleName end
    local s = {gameId = SRV.id('g'), token = SRV.id('t'), verifyItemToken = SRV.id('v'),
               startedAt = int(req.now, 0), difficulty = int(b.difficulty, 1)}
    p.session = s
    p.lastEnterAt = s.startedAt
    if not p.ranks.firstSeenAt then p.ranks.firstSeenAt = iso(req.now) end
    return {gameId = s.gameId, token = s.token, verifyItemToken = s.verifyItemToken}
  end)




  SRV.route('POST', B .. '/player/updateVip', function(req)
    local p = P(req.doc)
    p.isVip = (req.body or {}).isVip == true
    return {vip = p.isVip, isVip = p.isVip}
  end)




  SRV.route('GET', B .. '/player/getPlayerDoc', function(req)
    return view(req.doc)
  end)




  SRV.route('POST', B .. '/player/updateAttr', function(req)
    local p = P(req.doc)
    local b = req.body or {}
    local total = p.freeAttrPoint
    for _, k in ipairs(ATTR_KEYS) do total = total + p.attr[k] end
    local new, sum = {}, 0
    if type(b.attr) ~= 'table' then return nil, 400, MSG.attr end
    for _, k in ipairs(ATTR_KEYS) do
      local v = num(b.attr[k], 0)
      if v < 0 or v ~= floor(v) then return nil, 400, MSG.attr end
      new[k] = int(v, 0); sum = sum + new[k]
    end
    local free = num(b.freeAttrPoint, -1)
    if free < 0 or free ~= floor(free) or sum + free ~= total then return nil, 400, MSG.attr end
    p.attr = new
    p.freeAttrPoint = int(free, 0)
    return view(req.doc)
  end)




  SRV.route('GET', B .. '/player/refreshAttr', function(req)
    local p = P(req.doc)
    local total = p.freeAttrPoint
    for _, k in ipairs(ATTR_KEYS) do total = total + p.attr[k]; p.attr[k] = 0 end
    p.freeAttrPoint = total
    return view(req.doc)
  end)




  SRV.route('POST', B .. '/game/reward', function(req)
    local p = P(req.doc)
    local b = req.body or {}
    if not session_ok(p, b) then return nil, 401, MSG.session end
    if p.session.rewarded then return nil, 400, MSG.reward end
    p.session.rewarded = true
    local d = int(b.difficulty, 1)
    if d < 1 then d = 1 elseif d > DIFFICULTY_MAX then d = DIFFICULTY_MAX end
    local e = p.difficulty['N' .. d]
    local cp = math.max(0, int(b.combatPower, 0))
    e.count = e.count + 1
    e.perfect = e.perfect or b.isPerfect == true
    e.mvp = e.mvp or b.isMvp == true
    if cp > e.maxCombatPower then e.maxCombatPower = cp end
    p.totalPassCount = p.totalPassCount + 1
    local r = p.ranks
    if cp > int(r.combatPower, 0) then r.combatPower = cp; r.combatPowerAt = iso(req.now) end

    local drops, skipped = {}, {}
    give(req.doc, 30000 + d - 1, 1, drops, skipped)
    return {drops = drops, skippedDrops = skipped, totalPassCount = p.totalPassCount,
            difficulty = 'N' .. d}
  end)




  SRV.route('POST', B .. '/game/pagodaAdd', function(req)
    local p = P(req.doc)
    local b = req.body or {}
    if not session_ok(p, b) then return nil, 401, MSG.session end
    local fl = int(b.floor, 0)
    if fl < 1 then return nil, 400, MSG.param end
    if fl > p.refineryTowerFloor then
      p.refineryTowerFloor = fl
      p.ranks.pagodaAt = iso(req.now)
    end
    p.pagodaRewardFloor = (p.refineryTowerFloor // 5) * 5
    local drops, skipped = {}, {}
    local n = int(p.session.pagodaRewards, 0)
    if n < PAGODA_REWARDS_PER_GAME then
      p.session.pagodaRewards = n + 1
      local tier = math.min(5, fl // 10)
      give(req.doc, 45000 + tier, 1, drops, skipped)
    end
    return {refineryTowerFloor = p.refineryTowerFloor, pagodaRewardFloor = p.pagodaRewardFloor,
            drops = drops, skippedDrops = skipped}
  end)




  local function fish_day(p, now)
    local day = today(now)
    if type(p.fishing) ~= 'table' or p.fishing.day ~= day then p.fishing = {day = day, count = 0} end
    return p.fishing
  end

  SRV.route('POST', B .. '/game/fishingStart', function(req)
    local p = P(req.doc)
    local b = req.body or {}
    if not session_ok(p, b) then return nil, 401, MSG.session end
    local fd = fish_day(p, req.now)
    local s = p.session
    if type(s.fishing) ~= 'table' then s.fishing = {settledCursor = 0, startedAt = int(req.now, 0)} end
    return {settledCursor = s.fishing.settledCursor, durationSeconds = FISH_DURATION,
            dailyItemCount = fd.count, dailyItemLimit = FISH_DAILY_LIMIT}
  end)

  SRV.route('POST', B .. '/game/fishingTick', function(req)
    local p = P(req.doc)
    local b = req.body or {}
    if not session_ok(p, b) then return nil, 401, MSG.session end
    local cursor = int(b.cursor, -1)
    if cursor < 0 or cursor > FISH_MAX_TICKS then return nil, 400, MSG.param end
    local s = p.session
    if type(s.fishing) ~= 'table' then s.fishing = {settledCursor = 0, startedAt = int(req.now, 0)} end
    local fd = fish_day(p, req.now)
    local granted, skipped, byId = {}, {}, {}
    local expGain = 0
    for _ = s.fishing.settledCursor + 1, cursor do
      expGain = expGain + FISH_EXP_PER_TICK
      if SRV.rand(FISH_ITEM_ODDS) == 1 then
        local id = FISH_POOL[SRV.rand(#FISH_POOL)]
        if fd.count >= FISH_DAILY_LIMIT then
          skipped[#skipped + 1] = {itemId = id, count = 1, name = ITEM_NAME[id],
                                   reason = 'fishing_daily_item_limit'}
        else
          local g, k = {}, {}
          if give(req.doc, id, 1, g, k) then
            fd.count = fd.count + 1
            if byId[id] then byId[id].count = byId[id].count + 1
            else byId[id] = g[1]; granted[#granted + 1] = g[1] end
          else
            skipped[#skipped + 1] = k[1]
          end
        end
      end
    end
    if cursor > s.fishing.settledCursor then s.fishing.settledCursor = cursor end
    add_exp(req.doc, req.now, expGain)
    return {settledCursor = s.fishing.settledCursor, granted = granted, skippedDrops = skipped,
            expSummary = {expGain = expGain},
            player = {exp = p.exp, level = p.level, freeAttrPoint = p.freeAttrPoint},
            dailyItemCount = fd.count, dailyItemLimit = FISH_DAILY_LIMIT}
  end)




  SRV.route('POST', B .. '/game/chiyouRank', function(req)
    local p = P(req.doc)
    local b = req.body or {}
    if not session_ok(p, b) then return nil, 401, MSG.session end
    local dmg = math.max(0, int(b.damage, 0))
    local r = p.ranks
    if dmg > int(r.chiyou, 0) then r.chiyou = dmg; r.chiyouAt = iso(req.now) end
    return {damage = int(r.chiyou, 0), best = int(r.chiyou, 0)}
  end)





  local function rank_route(path, build)
    SRV.route('GET', B .. path, function(req)
      local p = P(req.doc)
      local q = req.query or {}
      local e = build(p, req.doc)
      if e == nil or int(q.page, 1) > 1 then return {list = {}, total = e and 1 or 0} end
      e.rank = 1
      e.name = p.roleName or ''
      e.playerId = p.playerId
      local self = {}
      for k, v in pairs(e) do self[k] = v end
      return {list = {e}, self = self, total = 1, page = 1, pageSize = int(q.pageSize, 100)}
    end)
  end
  rank_route('/game/chiyouRank', function(p)
    local v = int(p.ranks.chiyou, 0)
    if v <= 0 then return nil end
    return {damage = v, submitTime = p.ranks.chiyouAt}
  end)
  rank_route('/game/pagodaRank', function(p)
    if p.refineryTowerFloor <= 0 then return nil end
    return {floor = p.refineryTowerFloor, updatedAt = p.ranks.pagodaAt}
  end)
  rank_route('/game/levelRank', function(p)
    return {level = p.level, exp = p.exp, levelUpAt = p.levelUpAt or p.ranks.firstSeenAt}
  end)
  rank_route('/game/combatPowerRank', function(p)
    local v = int(p.ranks.combatPower, 0)
    if v <= 0 then return nil end
    return {combatPower = v, updatedAt = p.ranks.combatPowerAt}
  end)
  rank_route('/game/equipmentRank', function(p, doc)

    if not SRV.equipment_score then return nil end
    local score, name = SRV.equipment_score(doc)
    score = int(score, 0)
    if score <= 0 then return nil end
    return {equipScore = score, equipName = name or '', updatedAt = p.ranks.equipAt}
  end)




  SRV.route('POST', B .. '/player/addSkinFragment', function(req)
    local p = P(req.doc)
    local b = req.body or {}
    local lookId, count = int(b.lookId, 0), int(b.count, 0)
    if lookId <= 0 or count <= 0 or LOOK_TYPE[lookId] ~= 3 then return nil, 400, MSG.param end
    local k = tostring(lookId)
    local have = int(p.skinFragment[k], 0) + count
    p.skinFragment[k] = have
    if have >= SKIN_FRAGMENT_COST and not has_look(p, lookId) then
      p.look[#p.look + 1] = lookId
    end
    return view(req.doc)
  end)




  SRV.route('POST', B .. '/player/claimSecretCodeReward', function(req)
    local p = P(req.doc)
    local code = tostring((req.body or {}).secretCode or '')
    if code ~= SECRET_CODE then return nil, 400, MSG.secretBad end
    if p.welfare[SECRET_WELFARE_ID] == true or tonumber(p.welfare[SECRET_WELFARE_ID]) then
      return nil, 400, MSG.secret
    end
    p.welfare[SECRET_WELFARE_ID] = true
    return view(req.doc)
  end)




  SRV.route('POST', B .. '/player/unlockLook', function(req)
    local p = P(req.doc)
    local lookId = int((req.body or {}).lookId, 0)
    if LOOK_TYPE[lookId] ~= 1 then return nil, 400, MSG.look end
    if not has_look(p, lookId) then p.look[#p.look + 1] = lookId end
    return view(req.doc)
  end)




  SRV.route('POST', B .. '/player/updateTitleLook', function(req)
    local p = P(req.doc)
    local lookId = int((req.body or {}).lookId, -1)
    if lookId < 0 then return nil, 400, MSG.param end
    if lookId ~= 0 and (LOOK_TYPE[lookId] ~= 1 or not has_look(p, lookId)) then
      return nil, 400, MSG.title
    end
    p.titleLookId = lookId
    return view(req.doc)
  end)




  local function checkin_state(p, now)
    local c = p.checkin
    if type(c) ~= 'table' then c = {claimedDays = 0, lastDay = -1}; p.checkin = c end
    local claimed = int(c.claimedDays, 0)
    local t = today(now)
    local claimedToday = int(c.lastDay, -1) == t
    local completed = claimed >= #CHECKIN
    local canClaim = not completed and not claimedToday
    local rewards = {}
    for i, r in ipairs(CHECKIN) do
      rewards[i] = {day = i, itemId = r.itemId, count = r.count, name = ITEM_NAME[r.itemId],
                    claimed = i <= claimed}
    end
    local nextDay = completed and 0 or claimed + 1
    local st = {claimedDays = claimed, claimedToday = claimedToday, canClaim = canClaim,
                completed = completed, nextRewardDay = nextDay, rewards = rewards}
    if nextDay > 0 then
      local r = rewards[nextDay]
      st.nextReward = {day = nextDay, itemId = r.itemId, count = r.count, name = r.name}
    end
    return st
  end

  SRV.route('GET', B .. '/player/getCheckInStatus', function(req)
    return checkin_state(P(req.doc), req.now)
  end)

  SRV.route('POST', B .. '/player/claimCheckInReward', function(req)
    local p = P(req.doc)
    local st = checkin_state(p, req.now)
    if not st.canClaim then return {state = st}, 400, MSG.checkin end
    local day = st.nextRewardDay
    local r = CHECKIN[day]
    local granted, skipped = {}, {}
    give(req.doc, r.itemId, r.count, granted, skipped)
    p.checkin.claimedDays = day
    p.checkin.lastDay = today(req.now)
    return {state = checkin_state(p, req.now), day = day,
            reward = {day = day, itemId = r.itemId, count = r.count, name = ITEM_NAME[r.itemId]},
            skippedDrops = skipped}
  end)




  SRV.route('POST', B .. '/security/report', function(req)
    local p = P(req.doc)
    local ev = (req.body or {}).events
    local n = type(ev) == 'table' and #ev or 0
    p.securityEvents = int(p.securityEvents, 0) + n
    return {accepted = n}
  end)
end
