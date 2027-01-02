// The single-player lock analysis of single_player._Analysis in Rust, the same result as the Python.
use crate::ir::{BlockId, EOp, Expr, ExprId, Ir, SOp, StmtId, StrId, UnitId, Val};
use crate::regras;
use crate::ir::{HashMap, HashSet};

pub(crate) const D_RELOAD: &str = "ReloadGameCachesFromDisk()";
pub(crate) const D_FLAG: &str = "bj_isSinglePlayer";
pub(crate) const D_COUNT: &str = "the count of human players";
pub(crate) const D_CHEAT: &str = "a cheat code probe (Cheat)";

const L_END: u16 = 1 << 0;
const L_RESTART: u16 = 1 << 1;
const L_CRASH: u16 = 1 << 2;
const L_FREEZE: u16 = 1 << 3;
const L_DEFEAT: u16 = 1 << 4;
const L_REMOVE: u16 = 1 << 5;
const L_CHEAT_GUARD: u16 = 1 << 6;
const L_NO_SAVE: u16 = 1 << 7;
const L_SAVE_FLAG: u16 = 1 << 8;
const L_RENAME: u16 = 1 << 9;
const L_SP_MSG: u16 = 1 << 10;

const PUNISH: u16 = L_END | L_RESTART | L_CRASH | L_FREEZE | L_DEFEAT | L_REMOVE | L_CHEAT_GUARD | L_NO_SAVE | L_SAVE_FLAG;
const ENDS_ALL: u16 = L_END | L_RESTART | L_DEFEAT | L_REMOVE;
const LABEL_ORDER: [u16; 11] = [
    L_END,
    L_RESTART,
    L_CRASH,
    L_FREEZE,
    L_DEFEAT,
    L_REMOVE,
    L_CHEAT_GUARD,
    L_NO_SAVE,
    L_SAVE_FLAG,
    L_RENAME,
    L_SP_MSG,
];
const LABEL_NAMES: [&str; 11] = [
    "ends the game",
    "restarts the game",
    "crashes the game",
    "freezes the game",
    "defeats the players",
    "removes the players",
    "turns on a cheat detection that defeats the players",
    "disables saving",
    "breaks the save code",
    "renames the players",
    "shows a single player message",
];

fn labels_what(labels: u16) -> String {
    let mut out = Vec::new();
    for (k, &bit) in LABEL_ORDER.iter().enumerate() {
        if labels & bit != 0 {
            out.push(LABEL_NAMES[k]);
        }
    }
    out.join(", ")
}

pub(crate) struct Consts {
    r_native: StrId,
    flag: StrId,
    playing: StrId,
    control_user: StrId,
    convert_slot: StrId,
    count_force: StrId,
    force_add_player: StrId,
    force_enum: HashMap<StrId, usize>,
    ends: HashMap<StrId, u16>,
    messages: HashSet<StrId>,
    quiet: HashSet<StrId>,
    trigger_off: HashSet<StrId>,
    trigger_on: StrId,
    rename: StrId,
    executors: HashSet<StrId>,
    waits: HashSet<StrId>,
    player: StrId,
    pause_on: StrId,
    pause_game: StrId,
    execute_func: StrId,
    cheat: StrId,
    substring: StrId,
    get_player_state: StrId,
    trigger_add_action: StrId,
    trigger_add_condition: StrId,
    condition: StrId,
    plus: StrId,
    minus: StrId,
    slash: StrId,
}

impl Consts {
    pub(crate) fn new(ir: &mut Ir) -> Consts {
        let mut ids: HashMap<&'static str, StrId> = HashMap::default();
        let mut list = |ir: &mut Ir, names: &[&'static str], map: &mut HashMap<&'static str, StrId>| {
            for &n in names {
                map.insert(n, ir.intern(n.as_bytes()));
            }
        };
        let mut all: Vec<&'static str> = vec![
            "ReloadGameCachesFromDisk",
            "bj_isSinglePlayer",
            "PLAYER_SLOT_STATE_PLAYING",
            "MAP_CONTROL_USER",
            "ConvertPlayerSlotState",
            "CountPlayersInForceBJ",
            "ForceAddPlayer",
            "ForceEnumPlayers",
            "ForceEnumPlayersCounted",
            "ForceEnumAllies",
            "ForceEnumEnemies",
            "EndGame",
            "EndGameBJ",
            "CustomVictoryBJ",
            "CustomDefeatBJ",
            "CustomDefeatDialogBJ",
            "MeleeDoDefeat",
            "RemovePlayer",
            "RemovePlayerPreserveUnitsBJ",
            "RestartGame",
            "CustomRestartBJ",
            "DisplayTextToPlayer",
            "DisplayTimedTextToPlayer",
            "DisplayTextToForce",
            "DisplayTimedTextToForce",
            "DisplayTimedTextFromPlayer",
            "BJDebugMsg",
            "QuestMessageBJ",
            "SetPlayerName",
            "PlaySoundBJ",
            "StartSound",
            "TriggerSleepAction",
            "PolledWait",
            "DoNothing",
            "ClearTextMessages",
            "ClearTextMessagesBJ",
            "Player",
            "GetPlayersAll",
            "GetLocalPlayer",
            "GetEnumPlayer",
            "GetPlayerId",
            "ConvertedPlayer",
            "I2S",
            "GetPlayerName",
            "DisableTrigger",
            "DestroyTrigger",
            "EnableTrigger",
            "TriggerExecute",
            "ConditionalTriggerExecute",
            "TriggerExecuteWait",
            "TriggerEvaluate",
            "ExecuteFunc",
            "PauseGameOn",
            "PauseGame",
            "TriggerWaitForSound",
            "Cheat",
            "SubString",
            "GetPlayerState",
            "TriggerAddAction",
            "TriggerAddCondition",
            "Condition",
            "+",
            "-",
            "/",
        ];
        all.sort_unstable();
        all.dedup();
        for n in all {
            ids.insert(n, ir.intern(n.as_bytes()));
        }
        let id = |n: &str| -> StrId { ids[n] };
        let mut ends = HashMap::default();
        for (n, bit) in [
            ("EndGame", L_END),
            ("EndGameBJ", L_END),
            ("CustomVictoryBJ", L_END),
            ("CustomDefeatBJ", L_DEFEAT),
            ("CustomDefeatDialogBJ", L_DEFEAT),
            ("MeleeDoDefeat", L_DEFEAT),
            ("RemovePlayer", L_REMOVE),
            ("RemovePlayerPreserveUnitsBJ", L_REMOVE),
            ("RestartGame", L_RESTART),
            ("CustomRestartBJ", L_RESTART),
        ] {
            ends.insert(id(n), bit);
        }
        let messages: HashSet<StrId> = [
            "DisplayTextToPlayer",
            "DisplayTimedTextToPlayer",
            "DisplayTextToForce",
            "DisplayTimedTextToForce",
            "DisplayTimedTextFromPlayer",
            "BJDebugMsg",
            "QuestMessageBJ",
        ]
        .iter()
        .map(|n| id(n))
        .collect();
        let mut quiet = messages.clone();
        for n in [
            "SetPlayerName",
            "PlaySoundBJ",
            "StartSound",
            "TriggerSleepAction",
            "PolledWait",
            "DoNothing",
            "ClearTextMessages",
            "ClearTextMessagesBJ",
            "Player",
            "GetPlayersAll",
            "GetLocalPlayer",
            "GetEnumPlayer",
            "GetPlayerId",
            "ConvertedPlayer",
            "I2S",
            "GetPlayerName",
        ] {
            quiet.insert(id(n));
        }
        let trigger_off: HashSet<StrId> = ["DisableTrigger", "DestroyTrigger"].iter().map(|n| id(n)).collect();
        let executors: HashSet<StrId> = [
            "TriggerExecute",
            "ConditionalTriggerExecute",
            "TriggerExecuteWait",
            "TriggerEvaluate",
        ]
        .iter()
        .map(|n| id(n))
        .collect();
        let waits: HashSet<StrId> = ["TriggerSleepAction", "PolledWait", "TriggerWaitForSound"].iter().map(|n| id(n)).collect();
        let mut force_enum = HashMap::default();
        force_enum.insert(id("ForceEnumPlayers"), 1usize);
        force_enum.insert(id("ForceEnumPlayersCounted"), 1usize);
        force_enum.insert(id("ForceEnumAllies"), 2usize);
        force_enum.insert(id("ForceEnumEnemies"), 2usize);
        let _ = &mut list;
        Consts {
            r_native: id("ReloadGameCachesFromDisk"),
            flag: id("bj_isSinglePlayer"),
            playing: id("PLAYER_SLOT_STATE_PLAYING"),
            control_user: id("MAP_CONTROL_USER"),
            convert_slot: id("ConvertPlayerSlotState"),
            count_force: id("CountPlayersInForceBJ"),
            force_add_player: id("ForceAddPlayer"),
            force_enum,
            ends,
            messages,
            quiet,
            trigger_off,
            trigger_on: id("EnableTrigger"),
            rename: id("SetPlayerName"),
            executors,
            waits,
            player: id("Player"),
            pause_on: id("PauseGameOn"),
            pause_game: id("PauseGame"),
            execute_func: id("ExecuteFunc"),
            cheat: id("Cheat"),
            substring: id("SubString"),
            get_player_state: id("GetPlayerState"),
            trigger_add_action: id("TriggerAddAction"),
            trigger_add_condition: id("TriggerAddCondition"),
            condition: id("Condition"),
            plus: id("+"),
            minus: id("-"),
            slash: id("/"),
        }
    }
}

#[derive(Clone, Copy, PartialEq, Eq, Hash, Debug)]
enum Key {
    Global(StrId),
    Local(StrId, StrId),
}

#[derive(Clone, Copy, PartialEq, Eq)]
enum TermKind {
    Call,
    Flag,
    Count,
    Var,
}

#[derive(Clone, Copy, PartialEq, Eq)]
enum Action {
    FuncName(StrId),
    Inline(ExprId),
}

#[derive(Clone, Copy, PartialEq, Eq)]
enum Reach {
    Yes,
    No,
    Maybe,
}

#[derive(Clone, Copy)]
struct Region {
    block: BlockId,
    start: usize,
}

impl Region {
    fn whole(block: BlockId) -> Region {
        Region { block, start: 0 }
    }
}

#[derive(Clone, Copy)]
struct FnCtx<'a> {
    locals: Option<&'a HashSet<StrId>>,
}

impl<'a> FnCtx<'a> {
    fn is_local(&self, n: StrId) -> bool {
        self.locals.map_or(false, |s| s.contains(&n))
    }
}

struct LocksState {
    labels: u16,
    seen: HashSet<StrId>,
    off: Vec<StrId>,
    on: Vec<StrId>,
    save_text: bool,
    lock_message: bool,
}

impl LocksState {
    fn new() -> LocksState {
        LocksState {
            labels: 0,
            seen: HashSet::default(),
            off: Vec::new(),
            on: Vec::new(),
            save_text: false,
            lock_message: false,
        }
    }
}

pub(crate) struct SiteOut {
    pub function: StrId,
    pub line: u32,
    pub detection: String,
    pub what: String,
    vars: Vec<Key>,
}

pub(crate) struct OtherUse {
    pub function: StrId,
    pub line: u32,
    pub kind: &'static str,
    pub detection: String,
    pub what: Option<String>,
    pub detection_first: bool,
}

pub(crate) struct AnalysisOut {
    pub sites: Vec<SiteOut>,
    pub others: Vec<OtherUse>,
    pub cheat: bool,
}

pub(crate) struct Analysis<'a> {
    ir: &'a Ir,
    c: Consts,
    strings: HashMap<i64, StrId>,
    inline: bool,
    alias_funcs: HashMap<StrId, bool>,
    alias_vars: HashMap<Key, bool>,
    sets: Vec<(Key, Vec<(Option<ExprId>, UnitId)>)>,
    sets_idx: HashMap<Key, usize>,
    set_stmts: Vec<(Key, Vec<(StmtId, UnitId)>)>,
    set_stmts_idx: HashMap<Key, usize>,
    slot_funcs: HashSet<StrId>,
    player_forces: HashSet<StrId>,
    count_vars: HashSet<Key>,
    count_fn_vars: HashSet<(StrId, StrId)>,
    triggers: HashMap<StrId, Vec<Action>>,
    trig_conds: Vec<(StrId, Vec<StrId>)>,
    empty_locals: HashSet<StrId>,
}

fn is_cmp(op: EOp) -> bool {
    matches!(op, EOp::Eq | EOp::Ne | EOp::Lt | EOp::Le | EOp::Gt | EOp::Ge)
}

fn compare(op: EOp, x: i128, y: i128) -> bool {
    match op {
        EOp::Eq => x == y,
        EOp::Ne => x != y,
        EOp::Lt => x < y,
        EOp::Le => x <= y,
        EOp::Gt => x > y,
        EOp::Ge => x >= y,
        _ => false,
    }
}

const KIND_ZERO: u8 = 1;
const KIND_COUNT: u8 = 2;
const KIND_INC: u8 = 4;
const KIND_OTHER: u8 = 8;

impl<'a> Analysis<'a> {
    pub(crate) fn new(ir: &'a Ir, c: Consts, strings: HashMap<i64, StrId>) -> Analysis<'a> {
        let inline = ir.lang_lua;
        let empty_locals: HashSet<StrId> = HashSet::default();
        let mut an = Analysis {
            ir,
            c,
            strings,
            inline,
            alias_funcs: HashMap::default(),
            alias_vars: HashMap::default(),
            sets: Vec::new(),
            sets_idx: HashMap::default(),
            set_stmts: Vec::new(),
            set_stmts_idx: HashMap::default(),
            slot_funcs: HashSet::default(),
            player_forces: HashSet::default(),
            count_vars: HashSet::default(),
            count_fn_vars: HashSet::default(),
            triggers: HashMap::default(),
            trig_conds: Vec::new(),
            empty_locals,
        };
        an.build_sets();
        an.compute_counts();
        an.compute_aliases();
        an.triggers = an.build_trigger_actions();
        an.trig_conds = an.build_trigger_conditions();
        an
    }

    fn key_for_name(&self, name: StrId, f: Option<UnitId>) -> Key {
        if let Some(uid) = f {
            let u = &self.ir.units[uid as usize];
            if u.locals.contains(&name) {
                return Key::Local(u.name, name);
            }
        }
        Key::Global(name)
    }

    fn build_sets(&mut self) {
        let ir = self.ir;
        for uid in 0..ir.units.len() as UnitId {
            let unit = &ir.units[uid as usize];
            let deep = &ir.blocks[unit.deep_block as usize];
            for &sid in deep {
                let s = &ir.stmts[sid as usize];
                if matches!(s.op, SOp::Set | SOp::Local) {
                    let sn = match s.name {
                        Some(n) => n,
                        None => continue,
                    };
                    let key = if unit.locals.contains(&sn) {
                        Key::Local(unit.name, sn)
                    } else {
                        Key::Global(sn)
                    };
                    let keep = match key {
                        Key::Local(_, _) => true,
                        Key::Global(n) => ir.globals.contains_key(&n),
                    };
                    if !keep {
                        continue;
                    }
                    let e = s.exprs.first().copied();
                    if let Some(&idx) = self.sets_idx.get(&key) {
                        self.sets[idx].1.push((e, uid));
                    } else {
                        let idx = self.sets.len();
                        self.sets.push((key, vec![(e, uid)]));
                        self.sets_idx.insert(key, idx);
                    }
                    if let Some(&idx) = self.set_stmts_idx.get(&key) {
                        self.set_stmts[idx].1.push((sid, uid));
                    } else {
                        let idx = self.set_stmts.len();
                        self.set_stmts.push((key, vec![(sid, uid)]));
                        self.set_stmts_idx.insert(key, idx);
                    }
                }
            }
        }
    }

    fn int_val(&self, eid: ExprId) -> Option<i128> {
        let e = &self.ir.exprs[eid as usize];
        match e.op {
            EOp::Int => match e.value {
                Val::Int(v) => Some(v as i128),
                _ => None,
            },
            EOp::Other => {
                if e.name == Some(self.c.minus) && e.kids.len() == 1 {
                    let k = &self.ir.exprs[e.kids[0] as usize];
                    if k.op == EOp::Int {
                        if let Val::Int(v) = k.value {
                            return Some(-(v as i128));
                        }
                    }
                }
                None
            }
            _ => None,
        }
    }

    fn leaves(&self, block: BlockId, inner: bool) -> bool {
        for &sid in &self.ir.blocks[block as usize] {
            let s = &self.ir.stmts[sid as usize];
            if s.op == SOp::Return || (s.op == SOp::ExitWhen && !inner) {
                return true;
            }
            if s.op == SOp::Call && !s.exprs.is_empty() {
                let e = &self.ir.exprs[s.exprs[0] as usize];
                if e.op == EOp::Call && e.name.map_or(false, |n| self.c.waits.contains(&n)) {
                    return true;
                }
            }
            if s.op == SOp::If {
                for &(_c, b) in &s.branches {
                    if self.leaves(b, inner) {
                        return true;
                    }
                }
            }
            if s.op == SOp::Loop {
                if let Some(b) = s.body {
                    if self.leaves(b, true) {
                        return true;
                    }
                }
            }
        }
        false
    }

    fn playing(&self, eid: ExprId, f: Option<UnitId>) -> bool {
        let ir = self.ir;
        let mut stack = vec![eid];
        while let Some(xid) = stack.pop() {
            let x = &ir.exprs[xid as usize];
            match x.op {
                EOp::Name => {
                    if x.name == Some(self.c.playing) || x.name == Some(self.c.control_user) {
                        return true;
                    }
                }
                EOp::Call => {
                    if x.name == Some(self.c.convert_slot) && x.kids.len() == 1 {
                        let k = &ir.exprs[x.kids[0] as usize];
                        if k.op == EOp::Int && k.value == Val::Int(1) {
                            return true;
                        }
                    }
                    if let Some(n) = x.name {
                        if self.slot_funcs.contains(&n)
                            && !f.map_or(false, |uid| ir.units[uid as usize].locals.contains(&n))
                        {
                            return true;
                        }
                    }
                }
                EOp::Ref => {
                    if let Some(n) = x.name {
                        if self.slot_funcs.contains(&n) {
                            return true;
                        }
                    }
                }
                _ => {}
            }
            for &k in x.kids.iter().rev() {
                stack.push(k);
            }
        }
        false
    }

    fn count_call(&self, eid: ExprId, f: Option<UnitId>) -> bool {
        let ir = self.ir;
        let e = &ir.exprs[eid as usize];
        if e.op != EOp::Call || e.name != Some(self.c.count_force) || e.kids.len() != 1 {
            return false;
        }
        let a = e.kids[0];
        let ae = &ir.exprs[a as usize];
        if ae.op == EOp::Name {
            if let Some(n) = ae.name {
                if self.player_forces.contains(&n)
                    && !f.map_or(false, |uid| ir.units[uid as usize].locals.contains(&n))
                {
                    return true;
                }
            }
        }
        self.playing(a, f)
    }

    fn is_count(&self, eid: ExprId, f: Option<UnitId>) -> bool {
        let e = &self.ir.exprs[eid as usize];
        if e.op == EOp::Name {
            let n = match e.name {
                Some(n) => n,
                None => return false,
            };
            let key = self.key_for_name(n, f);
            if self.count_vars.contains(&key) {
                return true;
            }
            if let Some(uid) = f {
                let fnname = self.ir.units[uid as usize].name;
                if self.count_fn_vars.contains(&(fnname, n)) {
                    return true;
                }
            }
            return false;
        }
        self.count_call(eid, f)
    }

    fn count_term(&self, eid: ExprId, f: Option<UnitId>) -> Option<bool> {
        let ir = self.ir;
        let e = &ir.exprs[eid as usize];
        if !is_cmp(e.op) || e.kids.len() != 2 {
            return None;
        }
        let a_id = e.kids[0];
        let b_id = e.kids[1];
        let a = &ir.exprs[a_id as usize];
        let b = &ir.exprs[b_id as usize];
        let (n, count_first) = if b.op == EOp::Int && self.is_count(a_id, f) {
            match b.value {
                Val::Int(v) => (v as i128, true),
                _ => return None,
            }
        } else if a.op == EOp::Int && self.is_count(b_id, f) {
            match a.value {
                Val::Int(v) => (v as i128, false),
                _ => return None,
            }
        } else {
            return None;
        };
        let fval = |c: i128| -> bool {
            if count_first {
                compare(e.op, c, n)
            } else {
                compare(e.op, n, c)
            }
        };
        let mut mp: Option<bool> = None;
        for c in 2..=24 {
            let v = fval(c);
            match mp {
                None => mp = Some(v),
                Some(x) if x != v => return None,
                _ => {}
            }
        }
        let mp = mp?;
        if fval(1) == mp {
            return None;
        }
        Some(mp)
    }

    fn compute_player_forces(&self) -> HashSet<StrId> {
        let ir = self.ir;
        let mut adders: HashMap<StrId, usize> = HashMap::default();
        adders.insert(self.c.force_add_player, 0);
        for _round in 0..6 {
            let n = adders.len();
            for uid in 0..ir.n_funcs {
                let u = &ir.units[uid];
                if adders.contains_key(&u.name) {
                    continue;
                }
                for &sid in &ir.blocks[u.deep_block as usize] {
                    let s = &ir.stmts[sid as usize];
                    for &xid in &s.flat {
                        let x = &ir.exprs[xid as usize];
                        if x.op != EOp::Call {
                            continue;
                        }
                        if let Some(nm) = x.name {
                            if let Some(&i) = adders.get(&nm) {
                                if i < x.kids.len() {
                                    let k = &ir.exprs[x.kids[i] as usize];
                                    if k.op == EOp::Name {
                                        if let Some(kn) = k.name {
                                            if let Some(pos) = u.params.iter().position(|&p| p == kn) {
                                                adders.insert(u.name, pos);
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            }
            if adders.len() == n {
                break;
            }
        }
        let mut ok: HashSet<StrId> = HashSet::default();
        let mut bad: HashSet<StrId> = HashSet::default();
        for uid in 0..ir.units.len() as UnitId {
            let mut conds = Vec::new();
            self.pf_walk(uid, ir.units[uid as usize].body, &mut conds, &adders, &mut ok, &mut bad);
        }
        ok.difference(&bad).copied().collect()
    }

    fn global_name(&self, eid: ExprId, f: UnitId) -> Option<StrId> {
        let e = &self.ir.exprs[eid as usize];
        if e.op == EOp::Name {
            if let Some(n) = e.name {
                if !self.ir.units[f as usize].locals.contains(&n) {
                    return Some(n);
                }
            }
        }
        None
    }

    fn pf_walk(
        &self,
        f: UnitId,
        block: BlockId,
        conds: &mut Vec<ExprId>,
        adders: &HashMap<StrId, usize>,
        ok: &mut HashSet<StrId>,
        bad: &mut HashSet<StrId>,
    ) {
        let ir = self.ir;
        for &sid in &ir.blocks[block as usize] {
            let s = &ir.stmts[sid as usize];
            if s.op == SOp::If {
                for &(c, b) in &s.branches {
                    if let Some(c) = c {
                        conds.push(c);
                        self.pf_walk(f, b, conds, adders, ok, bad);
                        conds.pop();
                    } else {
                        self.pf_walk(f, b, conds, adders, ok, bad);
                    }
                }
                continue;
            }
            if s.op == SOp::Loop {
                if let Some(b) = s.body {
                    self.pf_walk(f, b, conds, adders, ok, bad);
                }
                continue;
            }
            for &xid in &s.flat {
                let x = &ir.exprs[xid as usize];
                if x.op == EOp::Func && self.inline {
                    if let Some(b) = x.body {
                        let mut empty = Vec::new();
                        self.pf_walk(f, b, &mut empty, adders, ok, bad);
                    }
                }
                if x.op != EOp::Call {
                    continue;
                }
                let nm = match x.name {
                    Some(n) => n,
                    None => continue,
                };
                if ir.units[f as usize].locals.contains(&nm) {
                    continue;
                }
                if let Some(&i) = adders.get(&nm) {
                    if i < x.kids.len() {
                        if let Some(gn) = self.global_name(x.kids[i], f) {
                            if conds.iter().any(|&c| self.playing(c, Some(f))) {
                                ok.insert(gn);
                            } else {
                                bad.insert(gn);
                            }
                        }
                    }
                }
                if let Some(&j) = self.c.force_enum.get(&nm) {
                    if x.kids.len() > j {
                        if let Some(gn) = self.global_name(x.kids[0], f) {
                            if self.playing(x.kids[j], Some(f)) {
                                ok.insert(gn);
                            } else {
                                bad.insert(gn);
                            }
                        }
                    }
                }
            }
        }
    }

    fn compute_counts(&mut self) {
        let ir = self.ir;
        let mut slot = HashSet::default();
        for uid in 0..ir.n_funcs {
            let u = &ir.units[uid];
            let mut found = false;
            'outer: for &sid in &ir.blocks[u.deep_plain as usize] {
                for &xid in &ir.stmts[sid as usize].flat {
                    let x = &ir.exprs[xid as usize];
                    if x.op == EOp::Name && x.name == Some(self.c.playing) {
                        found = true;
                        break 'outer;
                    }
                }
            }
            if found {
                slot.insert(u.name);
            }
        }
        self.slot_funcs = slot;
        self.player_forces = self.compute_player_forces();
        let mut kinds: HashMap<Key, u8> = HashMap::default();
        let mut fn_vars: HashSet<(StrId, StrId)> = HashSet::default();
        for uid in 0..ir.units.len() as UnitId {
            let mut conds = Vec::new();
            let mut fn_kinds: HashMap<StrId, u8> = HashMap::default();
            self.counts_walk(uid, ir.units[uid as usize].body, &mut conds, &mut kinds, &mut fn_kinds);
            let fnname = ir.units[uid as usize].name;
            for (sn, m) in fn_kinds {
                if (m & KIND_OTHER) == 0 && (m & (KIND_INC | KIND_COUNT)) != 0 {
                    fn_vars.insert((fnname, sn));
                }
            }
        }
        self.count_vars = kinds
            .into_iter()
            .filter(|(_k, m)| (*m & KIND_OTHER) == 0 && (*m & (KIND_INC | KIND_COUNT)) != 0)
            .map(|(k, _m)| k)
            .collect();
        self.count_fn_vars = fn_vars;
    }

    fn inc_pair(&self, v: ExprId, sname: StrId) -> bool {
        let e = &self.ir.exprs[v as usize];
        if e.kids.len() != 2 {
            return false;
        }
        let a = &self.ir.exprs[e.kids[0] as usize];
        let b = &self.ir.exprs[e.kids[1] as usize];
        let is_name = |x: &Expr| x.op == EOp::Name && x.name == Some(sname);
        let is_one = |x: &Expr| x.op == EOp::Int && x.value == Val::Int(1);
        (is_name(a) && is_one(b)) || (is_one(a) && is_name(b))
    }

    fn counts_walk(
        &self,
        f: UnitId,
        block: BlockId,
        conds: &mut Vec<ExprId>,
        kinds: &mut HashMap<Key, u8>,
        fn_kinds: &mut HashMap<StrId, u8>,
    ) {
        let ir = self.ir;
        let unit = &ir.units[f as usize];
        for &sid in &ir.blocks[block as usize] {
            let s = &ir.stmts[sid as usize];
            if s.op == SOp::If {
                for &(c, b) in &s.branches {
                    if let Some(c) = c {
                        conds.push(c);
                        self.counts_walk(f, b, conds, kinds, fn_kinds);
                        conds.pop();
                    } else {
                        self.counts_walk(f, b, conds, kinds, fn_kinds);
                    }
                }
            } else if s.op == SOp::Loop {
                if let Some(b) = s.body {
                    self.counts_walk(f, b, conds, kinds, fn_kinds);
                }
            } else if matches!(s.op, SOp::Set | SOp::Local) && !s.exprs.is_empty() {
                if let Some(sn) = s.name {
                    let is_local = unit.locals.contains(&sn);
                    let key = if is_local {
                        Key::Local(unit.name, sn)
                    } else {
                        Key::Global(sn)
                    };
                    let v = s.exprs[0];
                    let ve = &ir.exprs[v as usize];
                    let kind = if ve.op == EOp::Int && ve.value == Val::Int(0) {
                        KIND_ZERO
                    } else if self.count_call(v, Some(f)) {
                        KIND_COUNT
                    } else if ve.op == EOp::Other
                        && ve.name == Some(self.c.plus)
                        && self.inc_pair(v, sn)
                    {
                        if conds.iter().any(|&c| self.playing(c, Some(f))) {
                            KIND_INC
                        } else {
                            KIND_OTHER
                        }
                    } else {
                        KIND_OTHER
                    };
                    *kinds.entry(key).or_insert(0) |= kind;
                    if !is_local {
                        *fn_kinds.entry(sn).or_insert(0) |= kind;
                    }
                }
            }
            if self.inline {
                for &xid in &s.flat {
                    let x = &ir.exprs[xid as usize];
                    if x.op == EOp::Func {
                        if let Some(b) = x.body {
                            let mut empty = Vec::new();
                            self.counts_walk(f, b, &mut empty, kinds, fn_kinds);
                        }
                    }
                }
            }
        }
    }

    fn term(&self, eid: ExprId, f: Option<UnitId>) -> Option<(TermKind, bool)> {
        let ir = self.ir;
        let e = &ir.exprs[eid as usize];
        if e.op == EOp::Call && e.kids.is_empty() {
            if e.name == Some(self.c.r_native) {
                return Some((TermKind::Call, false));
            }
            if let Some(n) = e.name {
                if let Some(&v) = self.alias_funcs.get(&n) {
                    if !f.map_or(false, |uid| ir.units[uid as usize].locals.contains(&n)) {
                        return Some((TermKind::Call, v));
                    }
                }
            }
        } else if e.op == EOp::Name {
            if let Some(n) = e.name {
                if n == self.c.flag
                    && !f.map_or(false, |uid| ir.units[uid as usize].locals.contains(&n))
                {
                    return Some((TermKind::Flag, false));
                }
                let key = self.key_for_name(n, f);
                if let Some(&v) = self.alias_vars.get(&key) {
                    return Some((TermKind::Var, v));
                }
            }
        } else if is_cmp(e.op)
            && (!self.count_vars.is_empty()
                || !self.count_fn_vars.is_empty()
                || !self.slot_funcs.is_empty()
                || !self.player_forces.is_empty())
        {
            if let Some(v) = self.count_term(eid, f) {
                return Some((TermKind::Count, v));
            }
        }
        None
    }

    fn terms_in(&self, eid: ExprId, f: UnitId) -> Vec<(ExprId, bool)> {
        let ir = self.ir;
        let mut out = Vec::new();
        let mut stack = vec![eid];
        while let Some(xid) = stack.pop() {
            let x = &ir.exprs[xid as usize];
            if let Some((_k, mp)) = self.term(xid, Some(f)) {
                out.push((xid, mp));
            } else {
                for &k in x.kids.iter().rev() {
                    stack.push(k);
                }
            }
        }
        out
    }

    fn detections(
        &self,
        terms: &[(ExprId, bool)],
        f: UnitId,
        seen: &mut HashSet<Key>,
    ) -> Vec<&'static str> {
        let ir = self.ir;
        let unit = &ir.units[f as usize];
        let mut out: Vec<&'static str> = Vec::new();
        for &(xid, _mp) in terms {
            let x = &ir.exprs[xid as usize];
            let kind = match self.term(xid, Some(f)) {
                Some((k, _)) => k,
                None => TermKind::Call,
            };
            let mut ds: Vec<&'static str> = Vec::new();
            if kind == TermKind::Flag {
                ds.push(D_FLAG);
            } else if kind == TermKind::Count {
                ds.push(D_COUNT);
            } else if x.op == EOp::Call && x.name == Some(self.c.r_native) {
                ds.push(D_RELOAD);
            } else {
                let xname = match x.name {
                    Some(n) => n,
                    None => {
                        ds.push(D_RELOAD);
                        for d in ds {
                            if !out.contains(&d) {
                                out.push(d);
                            }
                        }
                        continue;
                    }
                };
                let key = if kind == TermKind::Call || !unit.locals.contains(&xname) {
                    Key::Global(xname)
                } else {
                    Key::Local(unit.name, xname)
                };
                if seen.insert(key) {
                    if kind == TermKind::Call && ir.func_index.contains_key(&xname) {
                        let gid = ir.func_index[&xname];
                        let g = &ir.units[gid as usize];
                        let mut src: Vec<(ExprId, UnitId)> = Vec::new();
                        for &sid in &ir.blocks[g.deep_plain as usize] {
                            let st = &ir.stmts[sid as usize];
                            if st.op == SOp::Return {
                                for &e in &st.exprs {
                                    src.push((e, gid));
                                }
                            }
                        }
                        for (e, gg) in src {
                            let t = self.terms_in(e, gg);
                            let sub = self.detections(&t, gg, seen);
                            for d in sub {
                                if !ds.contains(&d) {
                                    ds.push(d);
                                }
                            }
                        }
                    } else if let Some(&idx) = self.sets_idx.get(&key) {
                        let vals = &self.sets[idx].1;
                        for &(e_opt, gg) in vals {
                            if let Some(e) = e_opt {
                                let t = self.terms_in(e, gg);
                                let sub = self.detections(&t, gg, seen);
                                for d in sub {
                                    if !ds.contains(&d) {
                                        ds.push(d);
                                    }
                                }
                            }
                        }
                    }
                }
                if ds.is_empty() {
                    ds.push(D_RELOAD);
                }
            }
            for d in ds {
                if !out.contains(&d) {
                    out.push(d);
                }
            }
        }
        out
    }

    fn detection_string(&self, terms: &[(ExprId, bool)], f: UnitId) -> String {
        let mut seen = HashSet::default();
        self.detections(terms, f, &mut seen).join(", ")
    }

    fn value(&self, eid: ExprId, f: Option<UnitId>, sp: bool) -> Option<bool> {
        let ir = self.ir;
        if let Some((kind, mp)) = self.term(eid, f) {
            if !sp {
                return Some(mp);
            }
            return if kind == TermKind::Var { None } else { Some(!mp) };
        }
        let e = &ir.exprs[eid as usize];
        match e.op {
            EOp::Bool => match e.value {
                Val::Bool(b) => Some(b),
                _ => None,
            },
            EOp::Not => {
                let v = self.value(e.kids[0], f, sp);
                v.map(|x| !x)
            }
            EOp::And | EOp::Or | EOp::Eq | EOp::Ne => {
                let a = self.value(e.kids[0], f, sp);
                let b = self.value(e.kids[1], f, sp);
                match e.op {
                    EOp::And => {
                        if a == Some(false) || b == Some(false) {
                            Some(false)
                        } else if a == Some(true) && b == Some(true) {
                            Some(true)
                        } else {
                            None
                        }
                    }
                    EOp::Or => {
                        if a == Some(true) || b == Some(true) {
                            Some(true)
                        } else if a == Some(false) && b == Some(false) {
                            Some(false)
                        } else {
                            None
                        }
                    }
                    EOp::Eq => match (a, b) {
                        (Some(x), Some(y)) => Some(x == y),
                        _ => None,
                    },
                    EOp::Ne => match (a, b) {
                        (Some(x), Some(y)) => Some(x != y),
                        _ => None,
                    },
                    _ => None,
                }
            }
            _ => None,
        }
    }

    fn decided(&self, eid: ExprId, f: Option<UnitId>) -> Option<bool> {
        let sp = self.value(eid, f, true);
        let mp = self.value(eid, f, false);
        if sp.is_some() && mp.is_some() && sp != mp {
            mp
        } else {
            None
        }
    }

    fn returns(&self, body: BlockId, f: UnitId, sp: bool) -> Option<bool> {
        let ir = self.ir;
        for &sid in &ir.blocks[body as usize] {
            let s = &ir.stmts[sid as usize];
            if s.op == SOp::Comment {
                continue;
            }
            if s.op == SOp::Return {
                if s.exprs.len() == 1 {
                    return self.value(s.exprs[0], Some(f), sp);
                }
                return None;
            }
            if s.op != SOp::If {
                return None;
            }
            for &(cond, b) in &s.branches {
                let v = match cond {
                    None => Some(true),
                    Some(c) => self.value(c, Some(f), sp),
                };
                match v {
                    None => return None,
                    Some(true) => {
                        let has_noncomment = ir.blocks[b as usize]
                            .iter()
                            .any(|&x| ir.stmts[x as usize].op != SOp::Comment);
                        if has_noncomment {
                            return self.returns(b, f, sp);
                        }
                        break;
                    }
                    Some(false) => {}
                }
            }
        }
        None
    }

    fn compute_aliases(&mut self) {
        let ir = self.ir;
        for _round in 0..6 {
            let before_f = self.alias_funcs.clone();
            let before_v = self.alias_vars.clone();
            for uid in 0..ir.n_funcs {
                let u = &ir.units[uid];
                let name = u.name;
                if !u.params.is_empty() || !u.boolean {
                    continue;
                }
                let body = u.body;
                let has_local = ir.blocks[body as usize]
                    .iter()
                    .any(|&sid| ir.stmts[sid as usize].op == SOp::Local);
                if has_local {
                    continue;
                }
                let sp = self.returns(body, uid as UnitId, true);
                let mp = self.returns(body, uid as UnitId, false);
                if sp.is_some() && mp.is_some() && sp != mp {
                    self.alias_funcs.insert(name, mp.unwrap());
                }
            }
            let sets = std::mem::take(&mut self.sets);
            for (key, values) in &sets {
                let init: Option<ExprId> = match key {
                    Key::Local(_, _) => None,
                    Key::Global(n) => ir.globals.get(n).copied().flatten(),
                };
                let total = values.len() + if init.is_some() { 1 } else { 0 };
                let get = |idx: usize| -> (Option<ExprId>, Option<UnitId>) {
                    if idx < values.len() {
                        let (e, f) = values[idx];
                        (e, Some(f))
                    } else {
                        (init, None)
                    }
                };
                let mut decs: Vec<bool> = Vec::new();
                for idx in 0..total {
                    let (e_opt, fopt) = get(idx);
                    if let Some(eid) = e_opt {
                        if ir.exprs[eid as usize].op != EOp::Bool {
                            if let Some(d) = self.decided(eid, fopt) {
                                decs.push(d);
                            }
                        }
                    }
                }
                if decs.is_empty() {
                    continue;
                }
                let mp = decs[0];
                if decs.iter().any(|&x| x != mp) {
                    continue;
                }
                if matches!(key, Key::Global(_)) && init.is_none() && mp != false {
                    continue;
                }
                let mut ok = true;
                for idx in 0..total {
                    let (e_opt, fopt) = get(idx);
                    match e_opt {
                        None => ok = ok && (mp == false),
                        Some(eid) => {
                            let e = &ir.exprs[eid as usize];
                            if e.op == EOp::Bool {
                                let b = matches!(e.value, Val::Bool(true));
                                ok = ok && (b == mp);
                            } else {
                                ok = ok && (self.decided(eid, fopt) == Some(mp));
                            }
                        }
                    }
                    if !ok {
                        break;
                    }
                }
                if ok {
                    self.alias_vars.insert(*key, mp);
                }
            }
            self.sets = sets;
            if self.alias_funcs == before_f && self.alias_vars == before_v {
                break;
            }
        }
    }

    fn build_trigger_actions(&self) -> HashMap<StrId, Vec<Action>> {
        let ir = self.ir;
        let mut out: HashMap<StrId, Vec<Action>> = HashMap::default();
        for uid in 0..ir.units.len() as UnitId {
            let u = &ir.units[uid as usize];
            for &sid in &ir.blocks[u.deep_block as usize] {
                for &xid in &ir.stmts[sid as usize].flat {
                    let x = &ir.exprs[xid as usize];
                    if x.op == EOp::Call
                        && x.name == Some(self.c.trigger_add_action)
                        && x.kids.len() == 2
                        && ir.exprs[x.kids[0] as usize].op == EOp::Name
                    {
                        let tname = match ir.exprs[x.kids[0] as usize].name {
                            Some(n) => n,
                            None => continue,
                        };
                        let a = x.kids[1];
                        let ae = &ir.exprs[a as usize];
                        if (ae.op == EOp::Ref || ae.op == EOp::Name)
                            && ae.name.map_or(false, |n| ir.func_index.contains_key(&n))
                        {
                            out.entry(tname).or_default().push(Action::FuncName(ae.name.unwrap()));
                        } else if ae.op == EOp::Func {
                            out.entry(tname).or_default().push(Action::Inline(a));
                        }
                    }
                }
            }
        }
        out
    }

    fn build_trigger_conditions(&self) -> Vec<(StrId, Vec<StrId>)> {
        let ir = self.ir;
        let mut out: Vec<(StrId, Vec<StrId>)> = Vec::new();
        for uid in 0..ir.units.len() as UnitId {
            let u = &ir.units[uid as usize];
            for &sid in &ir.blocks[u.deep_block as usize] {
                for &xid in &ir.stmts[sid as usize].flat {
                    let x = &ir.exprs[xid as usize];
                    if x.op == EOp::Call
                        && x.name == Some(self.c.trigger_add_condition)
                        && x.kids.len() == 2
                        && ir.exprs[x.kids[0] as usize].op == EOp::Name
                    {
                        let mut c = x.kids[1];
                        let mut ce = &ir.exprs[c as usize];
                        if ce.op == EOp::Call
                            && ce.name == Some(self.c.condition)
                            && ce.kids.len() == 1
                        {
                            c = ce.kids[0];
                            ce = &ir.exprs[c as usize];
                        }
                        if (ce.op == EOp::Ref || ce.op == EOp::Name)
                            && ce.name.map_or(false, |n| ir.func_index.contains_key(&n))
                        {
                            let tname = match ir.exprs[x.kids[0] as usize].name {
                                Some(n) => n,
                                None => continue,
                            };
                            let cname = ce.name.unwrap();
                            if let Some(pos) = out.iter().position(|(t, _)| *t == tname) {
                                out[pos].1.push(cname);
                            } else {
                                out.push((tname, vec![cname]));
                            }
                        }
                    }
                }
            }
        }
        out
    }

    fn text(&self, eid: ExprId, ir: &Ir) -> Result<Option<StrId>, ()> {
        let e = &ir.exprs[eid as usize];
        if e.op != EOp::Str {
            return Ok(None);
        }
        let sid = match e.value {
            Val::Str(s) => s,
            _ => return Ok(None),
        };
        let bytes = ir.sbytes(sid);
        match regras::rx_trigstr(bytes)? {
            Some(key) => Ok(Some(self.strings.get(&key).copied().unwrap_or(ir.empty))),
            None => Ok(Some(sid)),
        }
    }

    fn locks(
        &self,
        regions: &[Region],
        fctx: FnCtx,
        texts: Option<&mut Vec<StrId>>,
        arm: bool,
        ir: &Ir,
    ) -> Result<(u16, bool), ()> {
        let mut state = LocksState::new();
        let mut t_opt: Option<&mut Vec<StrId>> = texts;
        for r in regions {
            self.locks_visit_arm(r.block, r.start, 0, fctx, &mut state, &mut t_opt, arm, ir)?;
        }
        for &name in &state.off {
            let mut hit = state.save_text || regras::rx_save_name(ir.sbytes(name));
            if !hit {
                if let Some(acts) = self.triggers.get(&name) {
                    for a in acts {
                        if let Action::FuncName(an) = a {
                            if regras::rx_save_name(ir.sbytes(*an)) {
                                hit = true;
                                break;
                            }
                        }
                    }
                }
            }
            if hit {
                state.labels |= L_NO_SAVE;
            }
        }
        if !state.on.is_empty() {
            if self.cheat_guard(&state.on, ir)? {
                state.labels |= L_CHEAT_GUARD;
            }
        }
        Ok((state.labels, state.lock_message))
    }

    #[allow(clippy::too_many_arguments)]
    fn locks_visit_arm(
        &self,
        block: BlockId,
        start: usize,
        depth: u32,
        fctx: FnCtx,
        state: &mut LocksState,
        texts: &mut Option<&mut Vec<StrId>>,
        arm: bool,
        ir: &Ir,
    ) -> Result<(), ()> {
        let deep = ir.deep_region(block, start, false);
        for sid in deep {
            let st = &ir.stmts[sid as usize];
            if st.op == SOp::Set {
                if let Some(n) = st.name {
                    if !fctx.is_local(n) && regras::rx_save_name(ir.sbytes(n)) {
                        state.labels |= L_SAVE_FLAG;
                    }
                }
            } else if st.op == SOp::Loop && !self.inline {
                if let Some(b) = st.body {
                    if !self.leaves(b, false) {
                        state.labels |= L_FREEZE;
                    }
                }
            }
            for &xid in &st.flat {
                let x = &ir.exprs[xid as usize];
                match x.op {
                    EOp::Call => {
                        let name = match x.name {
                            Some(n) => n,
                            None => continue,
                        };
                        if let Some(v) = texts.as_mut() {
                            for &kid in &x.kids {
                                if let Some(t) = self.text(kid, ir)? {
                                    if !ir.sbytes(t).is_empty() {
                                        v.push(t);
                                    }
                                }
                            }
                        }
                        if let Some(&bit) = self.c.ends.get(&name) {
                            state.labels |= bit;
                            for &kid in &x.kids {
                                if let Some(t) = self.text(kid, ir)? {
                                    if !ir.sbytes(t).is_empty() && regras::rx_single(ir.sbytes(t)) {
                                        state.labels |= L_SP_MSG;
                                        if regras::rx_lock_message(ir.sbytes(t)) {
                                            state.lock_message = true;
                                        }
                                    }
                                }
                            }
                        } else if name == self.c.player
                            && x.kids.len() == 1
                            && matches!(self.int_val(x.kids[0]), Some(v) if v < 0)
                        {
                            state.labels |= L_CRASH;
                        } else if self.c.trigger_off.contains(&name)
                            && x.kids.len() == 1
                            && ir.exprs[x.kids[0] as usize].op == EOp::Name
                        {
                            if let Some(nn) = ir.exprs[x.kids[0] as usize].name {
                                state.off.push(nn);
                            }
                        } else if name == self.c.trigger_on
                            && arm
                            && x.kids.len() == 1
                            && ir.exprs[x.kids[0] as usize].op == EOp::Name
                        {
                            if let Some(nn) = ir.exprs[x.kids[0] as usize].name {
                                state.on.push(nn);
                            }
                        } else if name == self.c.rename {
                            state.labels |= L_RENAME;
                        } else if self.c.messages.contains(&name) {
                            for &kid in &x.kids {
                                if let Some(t) = self.text(kid, ir)? {
                                    if !ir.sbytes(t).is_empty() {
                                        if regras::rx_save_text(ir.sbytes(t)) {
                                            state.save_text = true;
                                        }
                                        if regras::rx_single(ir.sbytes(t)) {
                                            state.labels |= L_SP_MSG;
                                            if regras::rx_lock_message(ir.sbytes(t)) {
                                                state.lock_message = true;
                                            }
                                        }
                                    }
                                }
                            }
                        } else if self.c.executors.contains(&name)
                            && !x.kids.is_empty()
                            && ir.exprs[x.kids[0] as usize].op == EOp::Name
                        {
                            if let Some(tname) = ir.exprs[x.kids[0] as usize].name {
                                let acts = self.triggers.get(&tname).cloned().unwrap_or_default();
                                for a in acts {
                                    match a {
                                        Action::FuncName(fn_name) => {
                                            self.follow_arm(fn_name, depth, state, texts, arm, ir)?;
                                        }
                                        Action::Inline(eid) => {
                                            if let Some(b) = ir.exprs[eid as usize].body {
                                                self.locks_visit_arm(
                                                    b, 0, depth, fctx, state, texts, arm, ir,
                                                )?;
                                            }
                                        }
                                    }
                                }
                            }
                        } else if name == self.c.execute_func && !x.kids.is_empty() {
                            if let Some(t) = self.text(x.kids[0], ir)? {
                                if !ir.sbytes(t).is_empty() {
                                    self.follow_arm(t, depth, state, texts, arm, ir)?;
                                }
                            }
                        } else if name == self.c.pause_on
                            || (name == self.c.pause_game
                                && x.kids.len() == 1
                                && ir.exprs[x.kids[0] as usize].op == EOp::Bool
                                && matches!(ir.exprs[x.kids[0] as usize].value, Val::Bool(true)))
                        {
                            state.labels |= L_FREEZE;
                        } else if ir.func_index.contains_key(&name) && !fctx.is_local(name) {
                            self.follow_arm(name, depth, state, texts, arm, ir)?;
                        }
                    }
                    EOp::Ref => {
                        if let Some(n) = x.name {
                            self.follow_arm(n, depth, state, texts, arm, ir)?;
                        }
                    }
                    EOp::Name => {
                        if !self.inline {
                            continue;
                        }
                        if let Some(n) = x.name {
                            if !fctx.is_local(n) {
                                self.follow_arm(n, depth, state, texts, arm, ir)?;
                            }
                        }
                    }
                    EOp::Func => {
                        if let Some(b) = x.body {
                            self.locks_visit_arm(b, 0, depth, fctx, state, texts, arm, ir)?;
                        }
                    }
                    EOp::Other => {
                        if x.name == Some(self.c.slash)
                            && x.kids.len() == 2
                            && self.int_val(x.kids[1]) == Some(0)
                        {
                            state.labels |= L_CRASH;
                        }
                    }
                    _ => {}
                }
            }
        }
        Ok(())
    }

    fn follow_arm(
        &self,
        name: StrId,
        depth: u32,
        state: &mut LocksState,
        texts: &mut Option<&mut Vec<StrId>>,
        arm: bool,
        ir: &Ir,
    ) -> Result<(), ()> {
        if depth < 2 {
            if let Some(&uid) = ir.func_index.get(&name) {
                if state.seen.insert(name) {
                    let u = &ir.units[uid as usize];
                    let ctx = FnCtx { locals: Some(&u.locals) };
                    self.locks_visit_arm(u.body, 0, depth + 1, ctx, state, texts, arm, ir)?;
                }
            }
        }
        Ok(())
    }

    fn cheat_guard(&self, names: &[StrId], ir: &Ir) -> Result<bool, ()> {
        let mut seen_names: HashSet<StrId> = HashSet::default();
        for &name in names {
            if !seen_names.insert(name) {
                continue;
            }
            let acts = match self.triggers.get(&name) {
                Some(a) => a.clone(),
                None => continue,
            };
            for a in acts {
                let (ctx, body) = match a {
                    Action::FuncName(fn_name) => match ir.func_index.get(&fn_name) {
                        Some(&uid) => {
                            let u = &ir.units[uid as usize];
                            (FnCtx { locals: Some(&u.locals) }, u.body)
                        }
                        None => continue,
                    },
                    Action::Inline(eid) => match ir.exprs[eid as usize].body {
                        Some(b) => (FnCtx { locals: Some(&self.empty_locals) }, b),
                        None => continue,
                    },
                };
                let mut texts: Vec<StrId> = Vec::new();
                let (labels, _lm) = self.locks(&[Region::whole(body)], ctx, Some(&mut texts), false, ir)?;
                if labels & ENDS_ALL != 0
                    && texts.iter().any(|&t| regras::rx_cheat_code(ir.sbytes(t)))
                {
                    return Ok(true);
                }
            }
        }
        Ok(false)
    }

    fn only_message(&self, regions: &[Region], f: FnCtx) -> bool {
        let ir = self.ir;
        for r in regions {
            for sid in ir.deep_region(r.block, r.start, false) {
                let st = &ir.stmts[sid as usize];
                match st.op {
                    SOp::Comment | SOp::Loop | SOp::ExitWhen | SOp::If => {}
                    SOp::Set | SOp::Local => {
                        let ok = match st.name {
                            Some(n) => f.is_local(n),
                            None => false,
                        };
                        if !ok {
                            return false;
                        }
                    }
                    SOp::Call => {}
                    _ => return false,
                }
                for &xid in &st.flat {
                    let x = &ir.exprs[xid as usize];
                    if matches!(x.op, EOp::Call | EOp::Func | EOp::Ref) {
                        let ok = x.op == EOp::Call
                            && x.name.map_or(false, |n| self.c.quiet.contains(&n));
                        if !ok {
                            return false;
                        }
                    }
                }
            }
        }
        true
    }

    fn exits(&self, block: BlockId) -> bool {
        let ir = self.ir;
        let mut last = None;
        for &sid in &ir.blocks[block as usize] {
            let s = &ir.stmts[sid as usize];
            if s.op != SOp::Comment {
                last = Some(s.op);
            }
        }
        last == Some(SOp::Return)
    }

    fn taken(&self, branches: &[(Option<ExprId>, BlockId)], f: UnitId, sp: bool) -> Vec<Reach> {
        let mut out = Vec::with_capacity(branches.len());
        let mut reach = Reach::Yes;
        for &(cond, _b) in branches {
            if reach == Reach::No {
                out.push(Reach::No);
                continue;
            }
            let v = match cond {
                None => Some(true),
                Some(c) => self.value(c, Some(f), sp),
            };
            match v {
                Some(true) => {
                    out.push(reach);
                    reach = Reach::No;
                }
                Some(false) => out.push(Reach::No),
                None => {
                    out.push(Reach::Maybe);
                    reach = Reach::Maybe;
                }
            }
        }
        out
    }

    #[allow(clippy::too_many_arguments)]
    fn decision(
        &self,
        f: UnitId,
        sid: StmtId,
        path: &[(BlockId, usize)],
        terms: &[(usize, Vec<(ExprId, bool)>)],
        sites: &mut Vec<SiteOut>,
        others: &mut Vec<OtherUse>,
        ir: &Ir,
    ) -> Result<(), ()> {
        let st = &ir.stmts[sid as usize];
        let mut branches: Vec<(Option<ExprId>, BlockId)> = st.branches.clone();
        if branches.last().map_or(true, |&(c, _)| c.is_some()) {
            branches.push((None, 0));
        }
        let tsp = self.taken(&branches, f, true);
        let tmp = self.taken(&branches, f, false);
        let mut regions: Vec<Region> = Vec::new();
        for (i, &(_c, b)) in branches.iter().enumerate() {
            if tmp[i] == Reach::No && tsp[i] != Reach::No {
                regions.push(Region::whole(b));
            }
        }
        let mp_live: Vec<BlockId> = branches
            .iter()
            .enumerate()
            .filter(|(i, _)| tmp[*i] != Reach::No)
            .map(|(_, &(_c, b))| b)
            .collect();
        let sp_live: Vec<BlockId> = branches
            .iter()
            .enumerate()
            .filter(|(i, _)| tsp[*i] != Reach::No)
            .map(|(_, &(_c, b))| b)
            .collect();
        if !mp_live.is_empty()
            && mp_live.iter().all(|&b| self.exits(b))
            && sp_live.iter().any(|&b| !self.exits(b))
        {
            if let Some(&(body, k)) = path.last() {
                regions.push(Region { block: body, start: k + 1 });
            }
        }
        let flat_terms: Vec<(ExprId, bool)> = terms
            .iter()
            .flat_map(|(_i, ts)| ts.iter().copied())
            .collect();
        let found = {
            let mut seen = HashSet::default();
            self.detections(&flat_terms, f, &mut seen)
        };
        let det_str = found.join(", ");
        let unit = &ir.units[f as usize];
        if regions.is_empty() {
            let kind = if tsp == tmp { "branch" } else { "unfollowed" };
            others.push(OtherUse {
                function: unit.name,
                line: st.line,
                kind,
                detection: det_str,
                what: None,
                detection_first: true,
            });
            return Ok(());
        }
        let ctx = FnCtx { locals: Some(&unit.locals) };
        let (labels, lock_message) = self.locks(&regions, ctx, None, true, ir)?;
        let what = labels_what(labels);
        let mut lock = labels & PUNISH != 0
            || (self.only_message(&regions, ctx) && lock_message);
        if lock
            && found.len() == 1
            && found[0] == D_COUNT
            && labels & (L_SP_MSG | L_CRASH | L_FREEZE | L_CHEAT_GUARD) == 0
        {
            lock = false;
        }
        if lock {
            let mut vars_: Vec<Key> = Vec::new();
            for (_i, ts) in terms {
                for &(xid, _mp) in ts {
                    if let Some((TermKind::Var, _)) = self.term(xid, Some(f)) {
                        if let Some(xn) = ir.exprs[xid as usize].name {
                            let key = self.key_for_name(xn, Some(f));
                            if self.alias_vars.contains_key(&key) && !vars_.contains(&key) {
                                vars_.push(key);
                            }
                        }
                    }
                }
            }
            sites.push(SiteOut {
                function: unit.name,
                line: st.line,
                detection: det_str,
                what,
                vars: vars_,
            });
        } else {
            others.push(OtherUse {
                function: unit.name,
                line: st.line,
                kind: "branch",
                detection: det_str,
                what: if what.is_empty() { None } else { Some(what) },
                detection_first: true,
            });
        }
        Ok(())
    }

    fn alias_use(&self, f: UnitId, sid: StmtId) -> bool {
        let ir = self.ir;
        let s = &ir.stmts[sid as usize];
        if matches!(s.op, SOp::Set | SOp::Local) {
            let unit = &ir.units[f as usize];
            if let Some(n) = s.name {
                if n == self.c.flag && !unit.locals.contains(&n) {
                    return true;
                }
                let key = if unit.locals.contains(&n) {
                    Key::Local(unit.name, n)
                } else {
                    Key::Global(n)
                };
                return self.alias_vars.contains_key(&key);
            }
        }
        s.op == SOp::Return && self.alias_funcs.contains_key(&ir.units[f as usize].name)
    }

    #[allow(clippy::too_many_arguments)]
    fn scan_body(
        &self,
        f: UnitId,
        block: BlockId,
        path: &mut Vec<(BlockId, usize)>,
        sites: &mut Vec<SiteOut>,
        others: &mut Vec<OtherUse>,
        ir: &Ir,
    ) -> Result<(), ()> {
        let n = ir.blocks[block as usize].len();
        for k in 0..n {
            let sid = ir.blocks[block as usize][k];
            let s = &ir.stmts[sid as usize];
            path.push((block, k));
            if s.op == SOp::If {
                let mut terms: Vec<(usize, Vec<(ExprId, bool)>)> = Vec::new();
                for (i, &(c, _b)) in s.branches.iter().enumerate() {
                    if let Some(c) = c {
                        let t = self.terms_in(c, f);
                        if !t.is_empty() {
                            terms.push((i, t));
                        }
                    }
                }
                if !terms.is_empty() {
                    self.decision(f, sid, path, &terms, sites, others, ir)?;
                }
            } else {
                let mut found: Vec<(ExprId, bool)> = Vec::new();
                for &e in &s.exprs {
                    found.extend(self.terms_in(e, f));
                }
                let mut alias_ref = false;
                for &xid in &s.flat {
                    let x = &ir.exprs[xid as usize];
                    if matches!(x.op, EOp::Ref | EOp::Name) {
                        if let Some(n) = x.name {
                            if self.alias_funcs.contains_key(&n)
                                && !ir.units[f as usize].locals.contains(&n)
                            {
                                alias_ref = true;
                                break;
                            }
                        }
                    }
                }
                if (!found.is_empty() || alias_ref) && !self.alias_use(f, sid) {
                    let bare = s.op == SOp::Call
                        && !s.exprs.is_empty()
                        && ir.exprs[s.exprs[0] as usize].op == EOp::Call
                        && ir.exprs[s.exprs[0] as usize].name == Some(self.c.r_native);
                    let det = if found.is_empty() {
                        D_RELOAD.to_string()
                    } else {
                        let d = self.detection_string(&found, f);
                        if d.is_empty() { D_RELOAD.to_string() } else { d }
                    };
                    others.push(OtherUse {
                        function: ir.units[f as usize].name,
                        line: s.line,
                        kind: if bare { "reload" } else { "unfollowed" },
                        detection: det,
                        what: None,
                        detection_first: false,
                    });
                }
            }
            match s.op {
                SOp::If => {
                    for &(_c, b) in &s.branches {
                        self.scan_body(f, b, path, sites, others, ir)?;
                    }
                }
                SOp::Loop => {
                    if let Some(b) = s.body {
                        self.scan_body(f, b, path, sites, others, ir)?;
                    }
                }
                _ => {}
            }
            path.pop();
            if self.inline {
                let mut funcs: Vec<BlockId> = Vec::new();
                for &xid in &s.flat {
                    let x = &ir.exprs[xid as usize];
                    if x.op == EOp::Func {
                        if let Some(b) = x.body {
                            funcs.push(b);
                        }
                    }
                }
                for b in funcs {
                    let mut empty = Vec::new();
                    self.scan_body(f, b, &mut empty, sites, others, ir)?;
                }
            }
        }
        Ok(())
    }

    fn reads_state(&self, flat: &[StmtId], start: usize, end: usize, ir: &Ir) -> bool {
        for &sid in &flat[start..end] {
            for &xid in &ir.stmts[sid as usize].flat {
                let x = &ir.exprs[xid as usize];
                if x.op == EOp::Call && x.name == Some(self.c.get_player_state) {
                    return true;
                }
            }
        }
        false
    }

    fn probes(
        &self,
        sites: &mut Vec<SiteOut>,
        cheat: &mut bool,
        ir: &Ir,
    ) -> Result<(), ()> {
        for uid in 0..ir.units.len() as UnitId {
            let unit = &ir.units[uid as usize];
            let flat = ir.blocks[unit.deep_block as usize].clone();
            for i in 0..flat.len() {
                let sid = flat[i];
                let s = &ir.stmts[sid as usize];
                let cid = if s.op == SOp::Call && !s.exprs.is_empty() {
                    s.exprs[0]
                } else {
                    continue;
                };
                let ce = &ir.exprs[cid as usize];
                if ce.op != EOp::Call
                    || ce.name != Some(self.c.cheat)
                    || ce.kids.len() != 1
                    || unit.locals.contains(&self.c.cheat)
                {
                    continue;
                }
                let arg = ce.kids[0];
                let ae = &ir.exprs[arg as usize];
                if ae.op == EOp::Call
                    && ae.name == Some(self.c.substring)
                    && ae.kids.len() == 3
                    && self.int_val(ae.kids[1]) == Some(0)
                    && self.int_val(ae.kids[2]) == Some(0)
                {
                    continue;
                }
                if let Some(t) = self.text(arg, ir)? {
                    if regras::starts_exec_lua(ir.sbytes(t)) {
                        continue;
                    }
                }
                if !(self.reads_state(&flat, 0, i, ir)
                    && self.reads_state(&flat, i + 1, flat.len(), ir))
                {
                    continue;
                }
                let ctx = FnCtx { locals: Some(&unit.locals) };
                let region = Region { block: unit.deep_block, start: i + 1 };
                let (labels, _lm) = self.locks(&[region], ctx, None, true, ir)?;
                if labels & PUNISH != 0 {
                    sites.push(SiteOut {
                        function: unit.name,
                        line: s.line,
                        detection: D_CHEAT.to_string(),
                        what: labels_what(labels),
                        vars: Vec::new(),
                    });
                    *cheat = true;
                }
            }
        }
        Ok(())
    }

    fn trigger_locks(
        &self,
        sites: &mut Vec<SiteOut>,
        others: &mut Vec<OtherUse>,
        ir: &Ir,
    ) -> Result<(), ()> {
        let mut added: HashSet<StrId> = HashSet::default();
        for (t, conds) in &self.trig_conds {
            let mut labels: u16 = 0;
            if let Some(acts) = self.triggers.get(t) {
                for a in acts.clone() {
                    match a {
                        Action::FuncName(fn_name) => {
                            if let Some(&uid) = ir.func_index.get(&fn_name) {
                                let u = &ir.units[uid as usize];
                                let ctx = FnCtx { locals: Some(&u.locals) };
                                let (l, _lm) =
                                    self.locks(&[Region::whole(u.body)], ctx, None, true, ir)?;
                                labels |= l;
                            }
                        }
                        Action::Inline(eid) => {
                            if let Some(body) = ir.exprs[eid as usize].body {
                                let ctx = FnCtx { locals: Some(&self.empty_locals) };
                                let (l, _lm) =
                                    self.locks(&[Region::whole(body)], ctx, None, true, ir)?;
                                labels |= l;
                            }
                        }
                    }
                }
            }
            if labels & PUNISH == 0 {
                continue;
            }
            for &cname in conds {
                if self.alias_funcs.get(&cname) != Some(&false) {
                    continue;
                }
                let fc = match ir.func_index.get(&cname) {
                    Some(&u) => u,
                    None => continue,
                };
                let unit = &ir.units[fc as usize];
                let mut rets: Vec<StmtId> = Vec::new();
                for &sid in &ir.blocks[unit.body as usize] {
                    if ir.stmts[sid as usize].op == SOp::Return {
                        rets.push(sid);
                    }
                }
                if rets.len() != 1 || ir.stmts[rets[0] as usize].exprs.is_empty() {
                    others.push(OtherUse {
                        function: cname,
                        line: unit.line,
                        kind: "unfollowed",
                        detection: D_FLAG.to_string(),
                        what: None,
                        detection_first: false,
                    });
                    continue;
                }
                let stid = rets[0];
                let st = &ir.stmts[stid as usize];
                let terms = self.terms_in(st.exprs[0], fc);
                if terms.is_empty() {
                    continue;
                }
                if added.contains(&cname) {
                    continue;
                }
                let what = labels_what(labels);
                let det = {
                    let mut seen = HashSet::default();
                    let ds = self.detections(&terms, fc, &mut seen);
                    ds.join(", ")
                };
                sites.push(SiteOut { function: cname, line: st.line, detection: det, what, vars: Vec::new() });
                added.insert(cname);
            }
        }
        let _ = others;
        Ok(())
    }

    fn flag_sites(&self, sites: &mut Vec<SiteOut>, ir: &Ir) {
        let mut keys: Vec<Key> = Vec::new();
        let n = sites.len();
        for i in 0..n {
            for &key in &sites[i].vars {
                if !keys.contains(&key) {
                    keys.push(key);
                }
            }
        }
        for key in keys {
            if let Some(&idx) = self.set_stmts_idx.get(&key) {
                for &(sid, uid) in &self.set_stmts[idx].1 {
                    let st = &ir.stmts[sid as usize];
                    if matches!(st.op, SOp::Set | SOp::Local) && !st.exprs.is_empty() {
                        sites.push(SiteOut {
                            function: ir.units[uid as usize].name,
                            line: st.line,
                            detection: D_RELOAD.to_string(),
                            what: "keeps the single player flag at its multiplayer value".to_string(),
                            vars: Vec::new(),
                        });
                    }
                }
            }
        }
    }

    pub(crate) fn scan(&self, ir: &Ir) -> Result<AnalysisOut, ()> {
        let mut sites: Vec<SiteOut> = Vec::new();
        let mut others: Vec<OtherUse> = Vec::new();
        let mut cheat = false;
        for uid in 0..ir.units.len() as UnitId {
            let unit = &ir.units[uid as usize];
            if self.alias_funcs.contains_key(&unit.name) {
                continue;
            }
            let mut path = Vec::new();
            self.scan_body(uid, unit.body, &mut path, &mut sites, &mut others, ir)?;
        }
        self.probes(&mut sites, &mut cheat, ir)?;
        self.trigger_locks(&mut sites, &mut others, ir)?;
        self.flag_sites(&mut sites, ir);
        sites.sort_by_key(|s| s.line);
        Ok(AnalysisOut { sites, others, cheat })
    }
}
