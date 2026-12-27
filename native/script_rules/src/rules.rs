// The handle_nulls, script_lint, script_locks and cheat_signs rules and the jass_items facts over the tree stream in Rust, the same data as the Python.
use std::collections::{HashMap as StdMap, HashSet as StdSet};
use std::hash::{BuildHasherDefault, Hasher};

#[derive(Default, Clone, Copy)]
struct FxHasher(u64);
const FX_SEED: u64 = 0x51_7c_c1_b7_27_22_0a_95;
impl FxHasher {
    #[inline]
    fn add(&mut self, w: u64) {
        self.0 = (self.0.rotate_left(5) ^ w).wrapping_mul(FX_SEED);
    }
}
impl Hasher for FxHasher {
    #[inline]
    fn write(&mut self, bytes: &[u8]) {
        let mut b = bytes;
        while b.len() >= 8 {
            self.add(u64::from_le_bytes([b[0], b[1], b[2], b[3], b[4], b[5], b[6], b[7]]));
            b = &b[8..];
        }
        if b.len() >= 4 {
            self.add(u32::from_le_bytes([b[0], b[1], b[2], b[3]]) as u64);
            b = &b[4..];
        }
        for &x in b {
            self.add(x as u64);
        }
    }
    #[inline]
    fn write_u8(&mut self, i: u8) {
        self.add(i as u64);
    }
    #[inline]
    fn write_usize(&mut self, i: usize) {
        self.add(i as u64);
    }
    #[inline]
    fn finish(&self) -> u64 {
        self.0
    }
}
type Fx = BuildHasherDefault<FxHasher>;
type HashMap<K, V> = StdMap<K, V, Fx>;
type HashSet<K> = StdSet<K, Fx>;

use crate::stream::*;

const RULE_NAMES: [&[u8]; 6] = [
    b"pause_game",
    b"user_control",
    b"cinematic_mode",
    b"pause_all_units",
    b"pause_unit",
    b"unit_time_scale",
];
const BASE_SEVERITY: [&[u8]; 6] = [b"warning", b"warning", b"warning", b"warning", b"info", b"info"];

const V_T: u8 = 0;
const V_F: u8 = 1;
const V_Z: u8 = 2;
const V_NZ: u8 = 3;
const V_X: u8 = 4;

const ACC_T: &[u8] = &[V_T];
const ACC_F: &[u8] = &[V_F];
const ACC_Z: &[u8] = &[V_Z];
const ACC_TX: &[u8] = &[V_T, V_X];
const ACC_FX: &[u8] = &[V_F, V_X];
const ACC_NZX: &[u8] = &[V_NZ, V_X];

type Spec = (&'static [u8], Option<usize>, &'static [u8]);

const LOCKS: [&[Spec]; 6] = [
    &[(b"PauseGame", Some(0), ACC_T), (b"PauseGameOn", None, &[])],
    &[(b"EnableUserControl", Some(0), ACC_F), (b"SetUserControlForceOff", None, &[])],
    &[(b"CinematicModeBJ", Some(0), ACC_T), (b"CinematicModeExBJ", Some(0), ACC_T)],
    &[(b"PauseAllUnitsBJ", Some(0), ACC_T)],
    &[(b"PauseUnit", Some(1), ACC_T), (b"PauseUnitBJ", Some(0), ACC_T)],
    &[(b"SetUnitTimeScale", Some(1), ACC_Z), (b"SetUnitTimeScalePercent", Some(1), ACC_Z)],
];
const RESTORES: [&[Spec]; 6] = [
    &[(b"PauseGame", Some(0), ACC_FX), (b"PauseGameOff", None, &[])],
    &[
        (b"EnableUserControl", Some(0), ACC_TX),
        (b"SetUserControlForceOn", None, &[]),
        (b"CinematicModeBJ", Some(0), ACC_FX),
        (b"CinematicModeExBJ", Some(0), ACC_FX),
    ],
    &[
        (b"CinematicModeBJ", Some(0), ACC_FX),
        (b"CinematicModeExBJ", Some(0), ACC_FX),
        (b"ShowInterface", Some(0), ACC_TX),
        (b"ShowInterfaceForceOn", None, &[]),
        (b"EnableUserControl", Some(0), ACC_TX),
        (b"SetUserControlForceOn", None, &[]),
    ],
    &[(b"PauseAllUnitsBJ", Some(0), ACC_FX)],
    &[
        (b"PauseUnit", Some(1), ACC_FX),
        (b"PauseUnitBJ", Some(0), ACC_FX),
        (b"PauseAllUnitsBJ", Some(0), ACC_FX),
    ],
    &[
        (b"SetUnitTimeScale", Some(1), ACC_NZX),
        (b"SetUnitTimeScalePercent", Some(1), ACC_NZX),
    ],
];
const END_GAME: &[&[u8]] = &[
    b"EndGame",
    b"CustomVictoryBJ",
    b"CustomDefeatBJ",
    b"CustomVictoryDialogBJ",
    b"CustomDefeatDialogBJ",
    b"CustomVictorySkipBJ",
    b"MeleeVictoryDialogBJ",
    b"MeleeDefeatDialogBJ",
    b"RemovePlayer",
    b"EndGameBJ",
    b"RestartGame",
    b"FinishSaveGame_never",
];

const NATIVE_RENAMES: [(&[u8], &[u8]); 10] = [
    (b"SetUnitBaseDamage", b"BlzSetUnitBaseDamage"),
    (b"GetUnitBaseDamage", b"BlzGetUnitBaseDamage"),
    (b"SetUnitDiceNumber", b"BlzSetUnitDiceNumber"),
    (b"GetUnitDiceNumber", b"BlzGetUnitDiceNumber"),
    (b"SetUnitDiceSides", b"BlzSetUnitDiceSides"),
    (b"GetUnitDiceSides", b"BlzGetUnitDiceSides"),
    (b"SetUnitAttackCooldown", b"BlzSetUnitAttackCooldown"),
    (b"GetUnitAttackCooldown", b"BlzGetUnitAttackCooldown"),
    (b"SetUnitArmor", b"BlzSetUnitArmor"),
    (b"GetUnitArmor", b"BlzGetUnitArmor"),
];

const OUTSIDE_FUNCS: [&[u8]; 5] = [
    b"main",
    b"config",
    b"InitGlobals",
    b"InitCustomTriggers",
    b"RunInitializationTriggers",
];
const SIGNATURES: [&[u8]; 6] = [b"hke_", b"efl_", b"_feiba", b"WCDTOF", b"ou99_", b"55you"];
const SKELETON: [&[u8]; 27] = [
    b"InitGlobals",
    b"InitCustomTriggers",
    b"RunInitializationTriggers",
    b"InitBlizzard",
    b"InitSounds",
    b"CreateRegions",
    b"CreateCameras",
    b"InitUpgrades",
    b"InitTechTree",
    b"CreateAllDestructables",
    b"CreateAllItems",
    b"CreateAllUnits",
    b"CreateNeutralHostile",
    b"CreateNeutralPassive",
    b"CreateNeutralVictim",
    b"CreateNeutralExtra",
    b"CreatePlayerBuildings",
    b"CreatePlayerUnits",
    b"InitCustomPlayerSlots",
    b"InitCustomTeams",
    b"InitAllyPriorities",
    b"InitCreeps",
    b"InitDestructables",
    b"InitItems",
    b"InitUnits",
    b"main",
    b"config",
];

const SYNC_CALLBACKS: [&[u8]; 24] = [
    b"ForGroup",
    b"ForGroupBJ",
    b"ForForce",
    b"EnumDestructablesInRect",
    b"EnumItemsInRect",
    b"GroupEnumUnitsInRange",
    b"GroupEnumUnitsInRangeOfLoc",
    b"GroupEnumUnitsInRect",
    b"GroupEnumUnitsOfPlayer",
    b"GroupEnumUnitsOfType",
    b"GroupEnumUnitsSelected",
    b"GroupEnumUnitsInRangeCounted",
    b"GroupEnumUnitsInRectCounted",
    b"ForceEnumPlayers",
    b"ForceEnumAllies",
    b"ForceEnumEnemies",
    b"EnumDestructablesInRectAll",
    b"EnumItemsInRectBJ",
    b"Filter",
    b"Condition",
    b"GetUnitsInRangeOfLocMatching",
    b"GetUnitsInRectMatching",
    b"GetUnitsOfPlayerMatching",
    b"GetPlayersMatching",
];

fn walk<F: FnMut(&Arena, i32)>(a: &Arena, root: i32, f: &mut F) {
    if root <= 0 {
        return;
    }
    let mut stack: Vec<i32> = vec![root];
    while let Some(h) = stack.pop() {
        f(a, h);
        let ks = a.kids_of(h);
        for &k in ks.iter().rev() {
            if k > 0 {
                stack.push(k);
            }
        }
    }
}

fn walk_script<F: FnMut(&Arena, i32)>(a: &Arena, f: &mut F) {
    let mut stack: Vec<i32> = Vec::new();
    for &it in a.items.iter().rev() {
        if it > 0 {
            stack.push(it);
        }
    }
    while let Some(h) = stack.pop() {
        f(a, h);
        let ks = a.kids_of(h);
        for &k in ks.iter().rev() {
            if k > 0 {
                stack.push(k);
            }
        }
    }
}

fn unique_func_names(a: &Arena) -> Vec<Vec<u8>> {
    let mut seen: HashSet<Vec<u8>> = HashSet::default();
    let mut out = Vec::new();
    for &fh in &a.functions {
        let nm = a.func_name(fh).to_vec();
        if seen.insert(nm.clone()) {
            out.push(nm);
        }
    }
    out
}

fn op_prec(op: u8) -> u8 {
    match op {
        OP_AND => 1,
        OP_OR => 2,
        OP_EQ | OP_NE => 3,
        OP_LT | OP_LE | OP_GT | OP_GE => 4,
        OP_ADD | OP_SUB => 5,
        OP_MUL | OP_DIV => 6,
        _ => 0,
    }
}

fn op_text(op: u8) -> &'static [u8] {
    match op {
        OP_AND => b"and",
        OP_OR => b"or",
        OP_EQ => b"==",
        OP_NE => b"!=",
        OP_LT => b"<",
        OP_LE => b"<=",
        OP_GT => b">",
        OP_GE => b">=",
        OP_ADD => b"+",
        OP_SUB => b"-",
        OP_MUL => b"*",
        OP_DIV => b"/",
        OP_NOT => b"not",
        _ => b"",
    }
}

fn needs_parens(child: u8, parent: u8, right: bool) -> bool {
    let p = op_prec(child);
    let q = op_prec(parent);
    p < q || (right && p == q && !(child == parent && matches!(child, OP_ADD | OP_MUL | OP_AND | OP_OR)))
}

fn ue(a: &Arena, h: i32) -> Vec<u8> {
    let n = a.node(h);
    match n.ty {
        T_NAME => a.string(n.s1).to_vec(),
        T_LITERAL => a.string(n.s1).to_vec(),
        T_FUNCREF => {
            let mut v = b"function ".to_vec();
            v.extend_from_slice(a.string(n.s1));
            v
        }
        T_PAREN => {
            let inner = ue(a, a.kids_of(h)[0]);
            let mut v = Vec::with_capacity(inner.len() + 2);
            v.push(b'(');
            v.extend_from_slice(&inner);
            v.push(b')');
            v
        }
        T_INDEX => {
            let mut v = ue(a, a.kids_of(h)[0]);
            v.push(b'[');
            v.extend_from_slice(&ue(a, a.kids_of(h)[1]));
            v.push(b']');
            v
        }
        T_UNARY => {
            let op = n.flags;
            let operand = a.kids_of(h)[0];
            let on = a.node(operand);
            let mut inner = ue(a, operand);
            if on.ty == T_BINARY && (op != OP_NOT || op_prec(on.flags) < 5) {
                let mut w = Vec::with_capacity(inner.len() + 2);
                w.push(b'(');
                w.extend_from_slice(&inner);
                w.push(b')');
                inner = w;
            }
            let mut v = Vec::new();
            if op == OP_NOT {
                v.extend_from_slice(b"not ");
            } else {
                v.extend_from_slice(op_text(op));
            }
            v.extend_from_slice(&inner);
            v
        }
        T_CALL => {
            let mut v = a.string(n.s1).to_vec();
            v.push(b'(');
            let args = a.kids_of(h);
            for (i, &arg) in args.iter().enumerate() {
                if i > 0 {
                    v.extend_from_slice(b", ");
                }
                v.extend_from_slice(&ue(a, arg));
            }
            v.push(b')');
            v
        }
        T_BINARY => {
            let mut chain: Vec<i32> = Vec::new();
            let mut e = h;
            while a.node(e).ty == T_BINARY {
                chain.push(e);
                e = a.kids_of(e)[0];
            }
            chain.reverse();
            let mut parts: Vec<Vec<u8>> = Vec::new();
            let mut text = ue(a, e);
            if a.node(e).ty == T_BINARY && needs_parens(a.node(e).flags, a.node(chain[0]).flags, false) {
                let mut w = Vec::new();
                w.push(b'(');
                w.extend_from_slice(&text);
                w.push(b')');
                text = w;
            }
            parts.push(text);
            for (k, &bh) in chain.iter().enumerate() {
                let b = a.node(bh);
                let rh = a.kids_of(bh)[1];
                let mut right = ue(a, rh);
                if a.node(rh).ty == T_BINARY && needs_parens(a.node(rh).flags, b.flags, true) {
                    let mut w = Vec::new();
                    w.push(b'(');
                    w.extend_from_slice(&right);
                    w.push(b')');
                    right = w;
                }
                parts.push(vec![b' ']);
                parts.push(op_text(b.flags).to_vec());
                parts.push(vec![b' ']);
                parts.push(right);
                if k + 1 < chain.len() && needs_parens(b.flags, a.node(chain[k + 1]).flags, false) {
                    let mut wrapped = Vec::with_capacity(parts.len() + 2);
                    wrapped.push(vec![b'(']);
                    wrapped.extend(parts);
                    wrapped.push(vec![b')']);
                    parts = wrapped;
                }
            }
            let mut v = Vec::new();
            for p in parts {
                v.extend_from_slice(&p);
            }
            v
        }
        _ => Vec::new(),
    }
}

fn is_null(a: &Arena, h: i32) -> bool {
    if h <= 0 {
        return false;
    }
    let n = a.node(h);
    (n.ty == T_LITERAL && n.flags == LIT_NULL) || (n.ty == T_NAME && a.string(n.s1) == b"null")
}

fn is_true(a: &Arena, h: i32) -> bool {
    if h <= 0 {
        return false;
    }
    let n = a.node(h);
    (n.ty == T_LITERAL && a.string(n.s1) == b"true") || (n.ty == T_NAME && a.string(n.s1) == b"true")
}

fn unparen(a: &Arena, mut h: i32) -> i32 {
    while h > 0 && a.node(h).ty == T_PAREN {
        h = a.kids_of(h)[0];
    }
    h
}

fn unescape(body: &[u8]) -> Vec<u8> {
    let mut out = Vec::with_capacity(body.len());
    let mut i = 0usize;
    while i < body.len() {
        let c = body[i];
        if c == b'\\' && i + 1 < body.len() {
            let d = body[i + 1];
            let e = match d {
                b'n' => b'\n',
                b't' => b'\t',
                b'r' => b'\r',
                b'b' => 0x08,
                b'f' => 0x0c,
                b'"' => b'"',
                b'\\' => b'\\',
                b'\'' => b'\'',
                other => other,
            };
            out.push(e);
            i += 2;
        } else {
            out.push(c);
            i += 1;
        }
    }
    out
}

fn string_value(a: &Arena, h: i32) -> Vec<u8> {
    let n = a.node(h);
    let t = a.string(n.s1);
    if t.len() >= 2 {
        unescape(&t[1..t.len() - 1])
    } else {
        Vec::new()
    }
}

fn literal_seq(a: &Arena, h: i32) -> Vec<u8> {
    let n = a.node(h);
    let t = a.string(n.s1);
    if t.len() >= 2 {
        t[1..t.len() - 1].to_vec()
    } else {
        Vec::new()
    }
}

fn int_value(text: &[u8]) -> Result<i64, ()> {
    if text.is_empty() {
        return Err(());
    }
    let mut base: u32 = 10;
    let mut start = 0usize;
    if text[0] == b'$' {
        base = 16;
        start = 1;
    } else if text.len() >= 2 && text[0] == b'0' && (text[1] == b'x' || text[1] == b'X') {
        base = 16;
        start = 2;
    } else if text.len() > 1 && text[0] == b'0' {
        let mut octal = true;
        for &c in &text[1..] {
            if !(b'0'..=b'7').contains(&c) {
                octal = false;
                break;
            }
        }
        if octal {
            base = 8;
        }
    }
    if start >= text.len() {
        return Err(());
    }
    let mut m: u32 = 0;
    for &c in &text[start..] {
        let d = match c {
            b'0'..=b'9' => (c - b'0') as u32,
            b'a'..=b'f' => (c - b'a' + 10) as u32,
            b'A'..=b'F' => (c - b'A' + 10) as u32,
            _ => return Err(()),
        };
        if d >= base {
            return Err(());
        }
        m = m.wrapping_mul(base).wrapping_add(d);
    }
    Ok((m as i32) as i64)
}

fn refs_nodes(a: &Arena, root: i32) -> Vec<Vec<u8>> {
    let mut out = Vec::new();
    walk(a, root, &mut |aa, h| {
        let n = aa.node(h);
        if n.ty == T_FUNCREF {
            out.push(aa.string(n.s1).to_vec());
        }
    });
    out
}

fn refs_via(a: &Arena, root: i32, aliases: &HashMap<Vec<u8>, HashSet<Vec<u8>>>) -> Vec<Vec<u8>> {
    let mut out = refs_nodes(a, root);
    let mut base = root;
    loop {
        let t = if base > 0 { a.node(base).ty } else { 0 };
        if t == T_INDEX || t == T_PAREN {
            base = a.kids_of(base)[0];
        } else {
            break;
        }
    }
    if base > 0 {
        let n = a.node(base);
        if n.ty == T_NAME {
            if let Some(set) = aliases.get(a.string(n.s1)) {
                let mut extra: Vec<Vec<u8>> = set.iter().cloned().collect();
                extra.sort();
                out.extend(extra);
            }
        }
    }
    out
}

#[derive(Clone, PartialEq, Eq, Hash)]
enum TKey {
    Text(Vec<u8>),
    Own(Vec<u8>, Vec<u8>),
}

fn trigger_key(
    a: &Arena,
    e: i32,
    fname: &[u8],
    own: &HashSet<Vec<u8>>,
) -> TKey {
    let mut base = e;
    loop {
        let t = if base > 0 { a.node(base).ty } else { 0 };
        if t == T_INDEX || t == T_PAREN {
            base = a.kids_of(base)[0];
        } else {
            break;
        }
    }
    let text = ue(a, e);
    if base > 0 {
        let n = a.node(base);
        if n.ty == T_NAME && own.contains(a.string(n.s1)) {
            return TKey::Own(fname.to_vec(), text);
        }
    }
    TKey::Text(text)
}

fn is_sync_callback(name: &[u8]) -> bool {
    SYNC_CALLBACKS.iter().any(|x| *x == name)
}

fn build_aliases(a: &Arena) -> HashMap<Vec<u8>, HashSet<Vec<u8>>> {
    let mut out: HashMap<Vec<u8>, HashSet<Vec<u8>>> = HashMap::default();
    for &g in &a.globals {
        let init = a.kids_of(g)[0];
        if init > 0 {
            let n = a.node(init);
            if n.ty == T_FUNCREF {
                let key = a.string(a.node(g).s1).to_vec();
                out.entry(key).or_default().insert(a.string(n.s1).to_vec());
            }
        }
    }
    for &fh in &a.functions {
        walk(a, fh, &mut |aa, h| {
            let n = aa.node(h);
            if n.ty == T_SET {
                let val = aa.kids_of(h)[1];
                let vn = aa.node(val);
                if vn.ty == T_FUNCREF {
                    let mut tgt = aa.kids_of(h)[0];
                    if aa.node(tgt).ty == T_INDEX {
                        tgt = aa.kids_of(tgt)[0];
                    }
                    let tn = aa.node(tgt);
                    if tn.ty == T_NAME {
                        let key = aa.string(tn.s1).to_vec();
                        out.entry(key).or_default().insert(aa.string(vn.s1).to_vec());
                    }
                }
            }
        });
    }
    out
}

fn reach_set(
    roots: &HashSet<Vec<u8>>,
    func_set: &HashSet<Vec<u8>>,
    edges: &HashMap<Vec<u8>, HashSet<Vec<u8>>>,
) -> HashSet<Vec<u8>> {
    let mut seen: HashSet<Vec<u8>> = HashSet::default();
    let mut stack: Vec<Vec<u8>> = roots.iter().filter(|r| func_set.contains(*r)).cloned().collect();
    while let Some(n) = stack.pop() {
        if !seen.insert(n.clone()) {
            continue;
        }
        if let Some(es) = edges.get(&n) {
            for m in es {
                if func_set.contains(m) && !seen.contains(m) {
                    stack.push(m.clone());
                }
            }
        }
    }
    seen
}

const HEAT_HOT: u8 = 0;
const HEAT_REPEAT: u8 = 1;
const HEAT_ONCE: u8 = 2;
const HEAT_UNUSED: u8 = 3;

fn heat_of(a: &Arena, func_names: &[Vec<u8>]) -> HashMap<Vec<u8>, u8> {
    let func_set: HashSet<Vec<u8>> = func_names.iter().cloned().collect();
    let aliases = build_aliases(a);
    let mut edges: HashMap<Vec<u8>, HashSet<Vec<u8>>> = HashMap::default();
    for n in func_names {
        edges.insert(n.clone(), HashSet::default());
    }
    let mut hot_roots: HashSet<Vec<u8>> = HashSet::default();
    let mut cb_roots: HashSet<Vec<u8>> = HashSet::default();
    let mut trig_actions: HashMap<TKey, HashSet<Vec<u8>>> = HashMap::default();
    let mut periodic: HashSet<TKey> = HashSet::default();
    for &fh in &a.functions {
        let fname = a.func_name(fh).to_vec();
        let mut own: HashSet<Vec<u8>> = HashSet::default();
        for &ps in a.func_param_names(fh) {
            own.insert(a.string(ps).to_vec());
        }
        let nlocals = a.func_nlocals(fh);
        for &lh in &a.kids_of(fh)[..nlocals] {
            own.insert(a.local_name(lh).to_vec());
        }
        walk(a, fh, &mut |aa, h| {
            let n = aa.node(h);
            if n.ty == T_CALL {
                let cname_b = aa.string(n.s1);
                let cname = cname_b.to_vec();
                let args = aa.kids_of(h);
                if func_set.contains(&cname) {
                    edges.get_mut(&fname).unwrap().insert(cname.clone());
                } else if cname_b == b"ExecuteFunc" && !args.is_empty() {
                    let a0 = args[0];
                    let an = aa.node(a0);
                    if an.ty == T_LITERAL && an.flags == LIT_STRING {
                        let target = string_value(aa, a0);
                        if func_set.contains(&target) {
                            edges.get_mut(&fname).unwrap().insert(target);
                        }
                    }
                }
                if (cname_b == b"TriggerAddAction" || cname_b == b"TriggerAddCondition") && args.len() == 2 {
                    let key = trigger_key(aa, args[0], &fname, &own);
                    let refs = refs_via(aa, args[1], &aliases);
                    let e = trig_actions.entry(key).or_default();
                    for r in refs {
                        e.insert(r);
                    }
                } else if cname_b == b"TriggerRegisterTimerEvent" && args.len() == 3 && is_true(aa, args[2]) {
                    periodic.insert(trigger_key(aa, args[0], &fname, &own));
                } else if cname_b == b"TriggerRegisterTimerEventPeriodic" && !args.is_empty() {
                    periodic.insert(trigger_key(aa, args[0], &fname, &own));
                } else if cname_b == b"TimerStart" && args.len() == 4 && is_true(aa, args[2]) {
                    for r in refs_via(aa, args[3], &aliases) {
                        hot_roots.insert(r);
                    }
                }
                if is_sync_callback(cname_b) {
                    for &arg in args {
                        for r in refs_nodes(aa, arg) {
                            if func_set.contains(&r) {
                                edges.get_mut(&fname).unwrap().insert(r);
                            }
                        }
                    }
                } else {
                    for &arg in args {
                        let mut a2 = arg;
                        while a2 > 0 && aa.node(a2).ty == T_PAREN {
                            a2 = aa.kids_of(a2)[0];
                        }
                        if a2 <= 0 {
                            continue;
                        }
                        let n2 = aa.node(a2);
                        let cond = n2.ty == T_FUNCREF
                            || (n2.ty == T_CALL
                                && (aa.string(n2.s1) == b"Condition" || aa.string(n2.s1) == b"Filter"))
                            || (n2.ty == T_NAME && aliases.contains_key(aa.string(n2.s1)));
                        if cond {
                            for r in refs_via(aa, a2, &aliases) {
                                if func_set.contains(&r) {
                                    cb_roots.insert(r);
                                }
                            }
                        }
                    }
                }
            } else if n.ty == T_SET {
                let val = aa.kids_of(h)[1];
                for r in refs_nodes(aa, val) {
                    if func_set.contains(&r) {
                        cb_roots.insert(r);
                    }
                }
            }
        });
    }
    for trig in &periodic {
        if let Some(acts) = trig_actions.get(trig) {
            for r in acts {
                hot_roots.insert(r.clone());
            }
        }
    }
    for acts in trig_actions.values() {
        for r in acts {
            cb_roots.insert(r.clone());
        }
    }
    let hot = reach_set(&hot_roots, &func_set, &edges);
    let rep = reach_set(&cb_roots, &func_set, &edges);
    let mut once_roots: HashSet<Vec<u8>> = HashSet::default();
    for r in [b"main".as_slice(), b"config".as_slice()] {
        if func_set.contains(r) {
            once_roots.insert(r.to_vec());
        }
    }
    let once = reach_set(&once_roots, &func_set, &edges);
    let mut out = HashMap::default();
    for n in func_names {
        let h = if hot.contains(n) {
            HEAT_HOT
        } else if rep.contains(n) {
            HEAT_REPEAT
        } else if once.contains(n) {
            HEAT_ONCE
        } else {
            HEAT_UNUSED
        };
        out.insert(n.clone(), h);
    }
    out
}

const HN_NULL: u8 = 0;
const HN_NONNULL: u8 = 1;
const HN_MAYBE: u8 = 2;

struct Flow<'a> {
    a: &'a Arena,
    idx: HashMap<Vec<u8>, usize>,
    names: Vec<Vec<u8>>,
    fname: Vec<u8>,
    leaks_total: &'a mut usize,
    found: bool,
    sets: &'a mut [HashSet<(Vec<u8>, Vec<u8>)>; 4],
    heat: u8,
}

impl<'a> Flow<'a> {
    fn record(&mut self, state: &[u8]) {
        for (i, &v) in state.iter().enumerate() {
            if v != HN_NULL {
                *self.leaks_total += 1;
                self.found = true;
                let key = (self.fname.clone(), self.names[i].clone());
                self.sets[self.heat as usize].insert(key);
            }
        }
    }

    fn guard(&self, cond: i32) -> Option<(usize, bool)> {
        let h = unparen(self.a, cond);
        if h <= 0 {
            return None;
        }
        let n = self.a.node(h);
        if n.ty == T_UNARY && n.flags == OP_NOT {
            let operand = self.a.kids_of(h)[0];
            let g = self.guard(operand);
            return g.map(|(i, isn)| (i, !isn));
        }
        if n.ty == T_BINARY && (n.flags == OP_EQ || n.flags == OP_NE) {
            let kids = self.a.kids_of(h);
            let left = unparen(self.a, kids[0]);
            let right = unparen(self.a, kids[1]);
            let is_eq = n.flags == OP_EQ;
            if is_null(self.a, right) && left > 0 {
                let ln = self.a.node(left);
                if ln.ty == T_NAME {
                    if let Some(&i) = self.idx.get(self.a.string(ln.s1)) {
                        return Some((i, is_eq));
                    }
                }
            }
            if is_null(self.a, left) && right > 0 {
                let rn = self.a.node(right);
                if rn.ty == T_NAME {
                    if let Some(&i) = self.idx.get(self.a.string(rn.s1)) {
                        return Some((i, is_eq));
                    }
                }
            }
        }
        None
    }

    fn refine(&self, state: &[u8], cond: i32, truth: bool) -> Vec<u8> {
        let mut out = state.to_vec();
        if let Some((i, isn)) = self.guard(cond) {
            out[i] = if isn == truth { HN_NULL } else { HN_NONNULL };
        }
        out
    }

    fn join(a: &[u8], b: &[u8]) -> Vec<u8> {
        let mut out = a.to_vec();
        for i in 0..out.len() {
            if out[i] != b[i] {
                out[i] = HN_MAYBE;
            }
        }
        out
    }

    fn join_all(states: Vec<Vec<u8>>) -> Option<Vec<u8>> {
        let mut it = states.into_iter();
        let mut out = it.next()?;
        for s in it {
            out = Self::join(&out, &s);
        }
        Some(out)
    }

    fn block(
        &mut self,
        stmts: &[i32],
        mut state: Vec<u8>,
        loops: &mut Vec<Vec<Vec<u8>>>,
        record: bool,
    ) -> Option<Vec<u8>> {
        for &s in stmts {
            if s <= 0 {
                continue;
            }
            let n = self.a.node(s);
            match n.ty {
                T_SET => {
                    let kids = self.a.kids_of(s);
                    let tgt = kids[0];
                    if tgt > 0 && self.a.node(tgt).ty == T_NAME {
                        if let Some(&i) = self.idx.get(self.a.string(self.a.node(tgt).s1)) {
                            let val = kids[1];
                            state[i] = if is_null(self.a, val) { HN_NULL } else { HN_NONNULL };
                        }
                    }
                }
                T_RETURN => {
                    if record {
                        self.record(&state);
                    }
                    return None;
                }
                T_IF => {
                    match self.branches(s, state, loops, record) {
                        Some(st) => state = st,
                        None => return None,
                    }
                }
                T_LOOP => {
                    match self.loop_stmt(s, state, loops, record) {
                        Some(st) => state = st,
                        None => return None,
                    }
                }
                T_EXITWHEN => {
                    let cond = self.a.kids_of(s)[0];
                    if let Some(last) = loops.last_mut() {
                        let refined = self.refine(&state, cond, true);
                        last.push(refined);
                    }
                    state = self.refine(&state, cond, false);
                }
                T_DEBUG => {
                    let inner = self.a.kids_of(s)[0];
                    if inner > 0 {
                        let it = self.a.node(inner).ty;
                        if it == T_SET || it == T_CALLSTMT {
                            let before = state.clone();
                            let after = self.block(&[inner], state, loops, false);
                            state = match after {
                                Some(after) => Self::join(&before, &after),
                                None => before,
                            };
                        }
                    }
                }
                _ => {}
            }
        }
        Some(state)
    }

    fn branches(
        &mut self,
        s: i32,
        state: Vec<u8>,
        loops: &mut Vec<Vec<Vec<u8>>>,
        record: bool,
    ) -> Option<Vec<u8>> {
        let mut cur = state;
        let mut results: Vec<Vec<u8>> = Vec::new();
        let mut has_else = false;
        let branches = self.a.branch_list(s).to_vec();
        for b in branches {
            let (bstate, cond) = if b.cond == 0 {
                has_else = true;
                (cur.clone(), None)
            } else {
                (self.refine(&cur, b.cond, true), Some(b.cond))
            };
            let body = self.a.kids[b.body_start as usize..(b.body_start + b.body_len) as usize].to_vec();
            let end = self.block(&body, bstate, loops, record);
            if let Some(e) = end {
                results.push(e);
            }
            if let Some(cond) = cond {
                cur = self.refine(&cur, cond, false);
            }
        }
        if !has_else {
            results.push(cur);
        }
        Self::join_all(results)
    }

    fn loop_stmt(
        &mut self,
        s: i32,
        state: Vec<u8>,
        loops: &mut Vec<Vec<Vec<u8>>>,
        record: bool,
    ) -> Option<Vec<u8>> {
        let body = self.a.kids_of(s).to_vec();
        if !record {
            loops.push(Vec::new());
            self.block(&body, state, loops, false);
            let exits = loops.pop().unwrap();
            return Self::join_all(exits);
        }
        loops.push(Vec::new());
        let end = self.block(&body, state.clone(), loops, false);
        loops.pop();
        let start = match end {
            None => state,
            Some(e) => Self::join(&state, &e),
        };
        loops.push(Vec::new());
        self.block(&body, start, loops, true);
        let exits = loops.pop().unwrap();
        Self::join_all(exits)
    }
}

struct HnCounts {
    leaks: usize,
    locals: usize,
    functions: usize,
    locals_leaking: usize,
    hot: usize,
    repeat: usize,
    once: usize,
    unused: usize,
}

fn handle_nulls_counts(a: &Arena, heat: &HashMap<Vec<u8>, u8>, ntypes: &HashSet<Vec<u8>>) -> HnCounts {
    let mut leaks_total = 0usize;
    let mut n_locals = 0usize;
    let mut n_funcs = 0usize;
    let mut sets: [HashSet<(Vec<u8>, Vec<u8>)>; 4] =
        [HashSet::default(), HashSet::default(), HashSet::default(), HashSet::default()];
    for &fh in &a.functions {
        let nlocals = a.func_nlocals(fh);
        let locals = &a.kids_of(fh)[..nlocals];
        let mut idx: HashMap<Vec<u8>, usize> = HashMap::default();
        let mut names: Vec<Vec<u8>> = Vec::new();
        for &lh in locals {
            let ln = a.node(lh);
            if ln.ty != T_LOCAL || (ln.flags & 1) != 0 {
                continue;
            }
            let ty = a.local_type(lh);
            if !ntypes.contains(ty) {
                continue;
            }
            let nm = a.local_name(lh).to_vec();
            if !idx.contains_key(&nm) {
                let k = names.len();
                idx.insert(nm.clone(), k);
                names.push(nm);
            }
        }
        if names.is_empty() {
            continue;
        }
        n_locals += names.len();
        let mut state = vec![HN_NULL; names.len()];
        for &lh in locals {
            let ln = a.node(lh);
            if ln.ty != T_LOCAL || (ln.flags & 1) != 0 {
                continue;
            }
            let nm = a.local_name(lh);
            if let Some(&i) = idx.get(nm) {
                let init = a.kids_of(lh)[0];
                state[i] = if init == 0 || is_null(a, init) { HN_NULL } else { HN_NONNULL };
            }
        }
        let fname = a.func_name(fh).to_vec();
        let h = heat.get(&fname).copied().unwrap_or(HEAT_UNUSED);
        let body = a.func_body(fh).to_vec();
        let end_line = a.node(fh).end_line;
        let _ = end_line;
        let mut flow = Flow {
            a,
            idx,
            names,
            fname,
            leaks_total: &mut leaks_total,
            found: false,
            sets: &mut sets,
            heat: h,
        };
        let mut loops: Vec<Vec<Vec<u8>>> = Vec::new();
        let end = flow.block(&body, state, &mut loops, true);
        if let Some(st) = end {
            flow.record(&st);
        }
        if flow.found {
            n_funcs += 1;
        }
    }
    let locals_leaking = sets.iter().map(|s| s.len()).sum();
    HnCounts {
        leaks: leaks_total,
        locals: n_locals,
        functions: n_funcs,
        locals_leaking,
        hot: sets[HEAT_HOT as usize].len(),
        repeat: sets[HEAT_REPEAT as usize].len(),
        once: sets[HEAT_ONCE as usize].len(),
        unused: sets[HEAT_UNUSED as usize].len(),
    }
}

struct ItemFind {
    line: i32,
    value: i32,
}
struct RenFind {
    line: i32,
    old: Vec<u8>,
    new: Vec<u8>,
    count: u32,
}

fn script_lint_findings(
    a: &Arena,
    mask: &[u8; 10],
) -> Result<(Vec<ItemFind>, usize, Vec<RenFind>, usize), ()> {
    let mut declared: HashSet<Vec<u8>> = HashSet::default();
    for &fh in &a.functions {
        declared.insert(a.func_name(fh).to_vec());
    }
    for &nh in &a.natives {
        declared.insert(a.func_name(nh).to_vec());
    }
    let mut item_finds: Vec<ItemFind> = Vec::new();
    for &fh in &a.functions {
        let fline = a.node(fh).line;
        let mut err = false;
        walk(a, fh, &mut |aa, h| {
            if err {
                return;
            }
            let n = aa.node(h);
            if n.ty == T_CALL {
                if aa.string(n.s1) == b"ConvertItemType" {
                    let args = aa.kids_of(h);
                    if args.len() == 1 {
                        let a0 = args[0];
                        let an = aa.node(a0);
                        if an.ty == T_LITERAL && an.flags == LIT_INTEGER {
                            match int_value(aa.string(an.s1)) {
                                Ok(v) => {
                                    if v == 7 || v == 8 {
                                        let line = if n.line != 0 { n.line } else { fline };
                                        item_finds.push(ItemFind { line, value: v as i32 });
                                    }
                                }
                                Err(()) => err = true,
                            }
                        }
                    }
                }
            }
        });
        if err {
            return Err(());
        }
    }
    let item_total = item_finds.len();
    item_finds.sort_by_key(|x| x.line);
    if item_finds.len() > 40 {
        item_finds.truncate(40);
    }
    let mut wanted: HashMap<Vec<u8>, Vec<u8>> = HashMap::default();
    for (k, (old, new)) in NATIVE_RENAMES.iter().enumerate() {
        if mask[k] != 0 && !declared.contains(*old) {
            wanted.insert(old.to_vec(), new.to_vec());
        }
    }
    let mut ren_entries: Vec<RenFind> = Vec::new();
    let mut ren_idx: HashMap<Vec<u8>, usize> = HashMap::default();
    if !wanted.is_empty() {
        walk_script(a, &mut |aa, h| {
            let n = aa.node(h);
            if n.ty == T_CALL {
                let cname = aa.string(n.s1);
                if let Some(new) = wanted.get(cname) {
                    if let Some(&i) = ren_idx.get(cname) {
                        ren_entries[i].count += 1;
                    } else {
                        let i = ren_entries.len();
                        ren_idx.insert(cname.to_vec(), i);
                        ren_entries.push(RenFind {
                            line: n.line,
                            old: cname.to_vec(),
                            new: new.clone(),
                            count: 1,
                        });
                    }
                }
            }
        });
    }
    let ren_total = ren_entries.len();
    ren_entries.sort_by_key(|x| x.line);
    if ren_entries.len() > 40 {
        ren_entries.truncate(40);
    }
    Ok((item_finds, item_total, ren_entries, ren_total))
}

fn val_zero(text: &[u8]) -> Option<bool> {
    if text.is_empty() {
        return None;
    }
    if text[0] == b'$' {
        return hex_zero(&text[1..]);
    }
    if text.len() >= 2 && text[0] == b'0' && (text[1] == b'x' || text[1] == b'X') {
        return hex_zero(&text[2..]);
    }
    if text[0] == b'\'' {
        return None;
    }
    let mut any_digit = false;
    let mut nonzero = false;
    for &c in text {
        if c.is_ascii_digit() {
            any_digit = true;
            if c != b'0' {
                nonzero = true;
            }
        } else if c == b'.' {
        } else {
            return None;
        }
    }
    if !any_digit {
        return None;
    }
    Some(!nonzero)
}

fn hex_zero(digits: &[u8]) -> Option<bool> {
    if digits.is_empty() {
        return None;
    }
    let mut nonzero = false;
    for &c in digits {
        let ok = c.is_ascii_digit() || (b'a'..=b'f').contains(&c) || (b'A'..=b'F').contains(&c);
        if !ok {
            return None;
        }
        if c != b'0' {
            nonzero = true;
        }
    }
    Some(!nonzero)
}

fn jass_value(a: &Arena, e: i32) -> u8 {
    let h = unparen(a, e);
    if h <= 0 {
        return V_X;
    }
    let n = a.node(h);
    match n.ty {
        T_NAME => {
            let s = a.string(n.s1);
            if s == b"true" {
                V_T
            } else if s == b"false" {
                V_F
            } else {
                V_X
            }
        }
        T_LITERAL => {
            let s = a.string(n.s1);
            if s == b"true" {
                V_T
            } else if s == b"false" {
                V_F
            } else if n.flags == LIT_INTEGER || n.flags == LIT_REAL {
                match val_zero(s) {
                    Some(true) => V_Z,
                    Some(false) => V_NZ,
                    None => V_X,
                }
            } else {
                V_X
            }
        }
        T_UNARY => {
            if n.flags == OP_SUB {
                let v = jass_value(a, a.kids_of(h)[0]);
                if v == V_Z || v == V_NZ {
                    v
                } else {
                    V_X
                }
            } else {
                V_X
            }
        }
        _ => V_X,
    }
}

fn spec_matches(spec: &Spec, name: &[u8], values: &[u8]) -> bool {
    if spec.0 != name {
        return false;
    }
    match spec.1 {
        None => true,
        Some(i) => i < values.len() && spec.2.contains(&values[i]),
    }
}

fn classify(name: &[u8], values: &[u8]) -> (Vec<usize>, Vec<usize>) {
    let mut locks = Vec::new();
    for rule in 0..6 {
        for spec in LOCKS[rule] {
            if spec_matches(spec, name, values) {
                locks.push(rule);
                break;
            }
        }
    }
    let mut restores = Vec::new();
    for rule in 0..6 {
        for spec in RESTORES[rule] {
            if spec_matches(spec, name, values) {
                restores.push(rule);
                break;
            }
        }
    }
    (locks, restores)
}

struct LockFinding {
    rule: usize,
    function: Vec<u8>,
    line: i32,
    severity: &'static [u8],
}

fn is_end_game(name: &[u8]) -> bool {
    END_GAME.iter().any(|x| *x == name)
}

fn is_watched(name: &[u8]) -> bool {
    if is_end_game(name) {
        return true;
    }
    for table in [&LOCKS, &RESTORES] {
        for specs in table {
            for spec in *specs {
                if spec.0 == name {
                    return true;
                }
            }
        }
    }
    false
}

fn unreachable(
    a: &Arena,
    func_order: &[Vec<u8>],
    func_set: &HashSet<Vec<u8>>,
) -> (HashSet<Vec<u8>>, bool) {
    let mut edges: HashMap<Vec<u8>, HashSet<Vec<u8>>> = HashMap::default();
    for n in func_order {
        edges.insert(n.clone(), HashSet::default());
    }
    let mut dynamic = false;
    for &fh in &a.functions {
        let fname = a.func_name(fh).to_vec();
        walk(a, fh, &mut |aa, h| {
            let n = aa.node(h);
            match n.ty {
                T_CALL => {
                    let cname = aa.string(n.s1);
                    if func_set.contains(cname) {
                        edges.get_mut(&fname).unwrap().insert(cname.to_vec());
                    } else if cname == b"ExecuteFunc" {
                        let args = aa.kids_of(h);
                        if !args.is_empty() {
                            let a0 = args[0];
                            let an = aa.node(a0);
                            if an.ty == T_LITERAL && an.flags == LIT_STRING {
                                let target = string_value(aa, a0);
                                edges.get_mut(&fname).unwrap().insert(target);
                            } else {
                                dynamic = true;
                            }
                        } else {
                            dynamic = true;
                        }
                    }
                }
                T_FUNCREF => {
                    edges.get_mut(&fname).unwrap().insert(aa.string(n.s1).to_vec());
                }
                T_LITERAL => {
                    if n.flags == LIT_STRING {
                        let inner = literal_seq(aa, h);
                        if func_set.contains(&inner) {
                            edges.get_mut(&fname).unwrap().insert(inner);
                        }
                    }
                }
                _ => {}
            }
        });
    }
    let mut roots: Vec<Vec<u8>> = Vec::new();
    for r in [b"main".as_slice(), b"config".as_slice()] {
        if func_set.contains(r) {
            roots.push(r.to_vec());
        }
    }
    for &g in &a.globals {
        let init = a.kids_of(g)[0];
        if init > 0 {
            walk(a, init, &mut |aa, h| {
                let n = aa.node(h);
                if n.ty == T_FUNCREF {
                    let nm = aa.string(n.s1);
                    if func_set.contains(nm) {
                        roots.push(nm.to_vec());
                    }
                }
            });
        }
    }
    let mut seen: HashSet<Vec<u8>> = HashSet::default();
    let mut stack = roots;
    while let Some(n) = stack.pop() {
        if seen.contains(&n) || !func_set.contains(&n) {
            continue;
        }
        seen.insert(n.clone());
        if let Some(es) = edges.get(&n) {
            for m in es {
                stack.push(m.clone());
            }
        }
    }
    let unused: HashSet<Vec<u8>> = func_order.iter().filter(|n| !seen.contains(*n)).cloned().collect();
    (unused, dynamic)
}

fn script_locks_findings(a: &Arena) -> Vec<LockFinding> {
    let func_order = unique_func_names(a);
    let func_set: HashSet<Vec<u8>> = func_order.iter().cloned().collect();
    let (unused, dynamic) = unreachable(a, &func_order, &func_set);
    let reachable = |fn_name: &[u8]| -> bool { dynamic || !unused.contains(fn_name) };
    struct CallRec {
        fn_name: Vec<u8>,
        line: i32,
        name: Vec<u8>,
        values: Vec<u8>,
    }
    let mut calls: Vec<CallRec> = Vec::new();
    for &fh in &a.functions {
        let fname = a.func_name(fh).to_vec();
        walk(a, fh, &mut |aa, h| {
            let n = aa.node(h);
            if n.ty == T_CALL {
                let cname = aa.string(n.s1);
                if is_watched(cname) {
                    let args = aa.kids_of(h);
                    let mut values = Vec::with_capacity(args.len());
                    for &arg in args {
                        values.push(jass_value(aa, arg));
                    }
                    calls.push(CallRec {
                        fn_name: fname.clone(),
                        line: n.line,
                        name: cname.to_vec(),
                        values,
                    });
                }
            }
        });
    }
    let mut restore_seen = [false; 6];
    let mut restore_reachable = [false; 6];
    let mut locks: Vec<(usize, Vec<u8>, i32)> = Vec::new();
    let mut ends_any = false;
    for c in &calls {
        let r = reachable(&c.fn_name);
        if is_end_game(&c.name) && r {
            ends_any = true;
        }
        let (lk, rs) = classify(&c.name, &c.values);
        for rule in rs {
            restore_seen[rule] = true;
            if r {
                restore_reachable[rule] = true;
            }
        }
        if !lk.is_empty() && r {
            for rule in lk {
                locks.push((rule, c.fn_name.clone(), c.line));
            }
        }
    }
    let mut out: Vec<LockFinding> = Vec::new();
    for (rule, function, line) in locks {
        if (dynamic && restore_seen[rule]) || restore_reachable[rule] {
            continue;
        }
        let mut sev = BASE_SEVERITY[rule];
        if ends_any && sev == b"warning" {
            sev = b"info";
        }
        out.push(LockFinding { rule, function, line, severity: sev });
    }
    out.sort_by_key(|x| (x.rule, if x.line == 0 { 0 } else { x.line }));
    if out.len() > 240 {
        out.truncate(240);
    }
    out
}

fn all_word(s: &[u8]) -> bool {
    s.iter().all(|c| c.is_ascii_alphanumeric() || *c == b'_')
}

fn all_digits(s: &[u8]) -> bool {
    !s.is_empty() && s.iter().all(|c| c.is_ascii_digit())
}

fn contains_sub(hay: &[u8], needle: &[u8]) -> bool {
    if needle.is_empty() || hay.len() < needle.len() {
        return needle.is_empty();
    }
    hay.windows(needle.len()).any(|w| w == needle)
}

fn is_skeleton(name: &[u8]) -> bool {
    if SKELETON.iter().any(|x| *x == name) {
        return true;
    }
    for pre in [b"CreateBuildingsForPlayer".as_slice(), b"CreateUnitsForPlayer".as_slice()] {
        if let Some(rest) = name.strip_prefix(pre) {
            if all_digits(rest) {
                return true;
            }
        }
    }
    if let Some(rest) = name.strip_prefix(b"InitTrig_") {
        if !rest.is_empty() && all_word(rest) {
            return true;
        }
    }
    if let Some(rest) = name.strip_prefix(b"CreateNeutral") {
        if all_word(rest) {
            return true;
        }
    }
    if let Some(rest) = name.strip_prefix(b"Init") {
        if all_word(rest) {
            if rest.ends_with(b"Sound") || rest.ends_with(b"Sounds") || rest.ends_with(b"Upgrades") {
                return true;
            }
            if contains_sub(rest, b"Tech") {
                return true;
            }
        }
    }
    if let Some(rest) = name.strip_prefix(b"Create") {
        if all_word(rest) && (contains_sub(rest, b"Regions") || contains_sub(rest, b"Cameras")) {
            return true;
        }
    }
    if let Some(rest) = name.strip_prefix(b"gg_") {
        if !rest.is_empty() && all_word(rest) {
            return true;
        }
    }
    false
}

fn lis_outside(seq: &[usize]) -> Vec<usize> {
    let mut tails: Vec<usize> = Vec::new();
    let mut tails_idx: Vec<usize> = Vec::new();
    let mut prev: Vec<i32> = vec![-1; seq.len()];
    for (i, &v) in seq.iter().enumerate() {
        let mut lo = 0usize;
        let mut hi = tails.len();
        while lo < hi {
            let mid = (lo + hi) / 2;
            if tails[mid] < v {
                lo = mid + 1;
            } else {
                hi = mid;
            }
        }
        let k = lo;
        if k == tails.len() {
            tails.push(v);
            tails_idx.push(i);
        } else {
            tails[k] = v;
            tails_idx[k] = i;
        }
        prev[i] = if k > 0 { tails_idx[k - 1] as i32 } else { -1 };
    }
    let mut keep: HashSet<usize> = HashSet::default();
    let mut i: i32 = if tails_idx.is_empty() { -1 } else { *tails_idx.last().unwrap() as i32 };
    while i >= 0 {
        keep.insert(i as usize);
        i = prev[i as usize];
    }
    (0..seq.len()).filter(|x| !keep.contains(x)).collect()
}

fn scan_signatures(text: &[u8]) -> Vec<(Vec<u8>, u32, i32)> {
    let mut counts = [0u32; 6];
    let mut first: [Option<usize>; 6] = [None; 6];
    let mut lines: [i32; 6] = [0; 6];
    let mut next = [0usize; 6];
    let mut line: i32 = 1;
    let n = text.len();
    macro_rules! check_sig {
        ($i:expr, $k:expr) => {{
            let k = $k;
            let sig = SIGNATURES[k];
            if $i >= next[k] && $i + sig.len() <= n && &text[$i..$i + sig.len()] == sig {
                counts[k] += 1;
                if first[k].is_none() {
                    first[k] = Some($i);
                    lines[k] = line;
                }
                next[k] = $i + sig.len();
            }
        }};
    }
    for (i, &c) in text.iter().enumerate() {
        match c {
            b'h' => check_sig!(i, 0),
            b'e' => check_sig!(i, 1),
            b'_' => check_sig!(i, 2),
            b'W' => check_sig!(i, 3),
            b'o' => check_sig!(i, 4),
            b'5' => check_sig!(i, 5),
            _ => {}
        }
        if c == b'\n' {
            line += 1;
        }
    }
    let mut out = Vec::new();
    for k in 0..6 {
        if counts[k] > 0 {
            out.push((SIGNATURES[k].to_vec(), counts[k], lines[k]));
        }
    }
    out
}

struct CheatResult {
    applicable: bool,
    vjass: bool,
    defined: u32,
    called: u32,
    not_called: Vec<Vec<u8>>,
    not_defined: Vec<Vec<u8>>,
    out_of_order: Vec<Vec<u8>>,
    totals: Option<(usize, usize, usize)>,
    outside: Vec<(Vec<u8>, Vec<u8>, i32)>,
    signatures: Vec<(Vec<u8>, u32, i32)>,
    counts: [usize; 5],
}

fn cheat_signs(a: &Arena, text: &[u8]) -> CheatResult {
    let mut funcs_map: HashMap<Vec<u8>, i32> = HashMap::default();
    for &fh in &a.functions {
        funcs_map.insert(a.func_name(fh).to_vec(), fh);
    }
    let vjass = funcs_map.keys().any(|n| contains_sub(n, b"__"));
    let main = funcs_map.get(b"main".as_slice()).copied();
    let mut skeleton_like = false;
    if !vjass && main.is_some()
        && (funcs_map.contains_key(b"InitGlobals".as_slice())
            || funcs_map.contains_key(b"InitCustomTriggers".as_slice()))
    {
        let mh = main.unwrap();
        let mut hit = false;
        walk(a, mh, &mut |aa, h| {
            let n = aa.node(h);
            if n.ty == T_CALL {
                let nm = aa.string(n.s1);
                if nm == b"InitGlobals" || nm == b"InitCustomTriggers" || nm == b"InitBlizzard" {
                    hit = true;
                }
            }
        });
        skeleton_like = hit;
    }
    let mut out = CheatResult {
        applicable: false,
        vjass,
        defined: 0,
        called: 0,
        not_called: Vec::new(),
        not_defined: Vec::new(),
        out_of_order: Vec::new(),
        totals: None,
        outside: Vec::new(),
        signatures: Vec::new(),
        counts: [0; 5],
    };
    if skeleton_like {
        out.applicable = true;
        let mut defined: Vec<Vec<u8>> = Vec::new();
        for &fh in &a.functions {
            let nm = a.func_name(fh);
            if let Some(rest) = nm.strip_prefix(b"InitTrig_") {
                defined.push(rest.to_vec());
            }
        }
        let mut called: Vec<Vec<u8>> = Vec::new();
        for &fh in &a.functions {
            walk(a, fh, &mut |aa, h| {
                let n = aa.node(h);
                match n.ty {
                    T_CALL | T_FUNCREF => {
                        let nm = aa.string(n.s1);
                        if let Some(rest) = nm.strip_prefix(b"InitTrig_") {
                            called.push(rest.to_vec());
                        }
                    }
                    T_LITERAL => {
                        if n.flags == LIT_STRING {
                            let t = aa.string(n.s1);
                            if t.starts_with(b"\"InitTrig_") {
                                if t.len() >= 11 {
                                    called.push(t[10..t.len() - 1].to_vec());
                                } else if t.len() == 10 {
                                    called.push(Vec::new());
                                }
                            }
                        }
                    }
                    _ => {}
                }
            });
        }
        out.defined = defined.len() as u32;
        out.called = called.len() as u32;
        let dset: HashSet<Vec<u8>> = defined.iter().cloned().collect();
        let cset: HashSet<Vec<u8>> = called.iter().cloned().collect();
        let not_called: Vec<Vec<u8>> = defined.iter().filter(|n| !cset.contains(*n)).cloned().collect();
        let mut counted_seen: HashSet<Vec<u8>> = HashSet::default();
        let mut called_unique: Vec<Vec<u8>> = Vec::new();
        for n in &called {
            if counted_seen.insert(n.clone()) {
                called_unique.push(n.clone());
            }
        }
        let not_defined: Vec<Vec<u8>> = called_unique
            .iter()
            .filter(|n| !dset.contains(*n))
            .cloned()
            .collect();
        let mut pos: HashMap<Vec<u8>, usize> = HashMap::default();
        for (i, n) in defined.iter().enumerate() {
            pos.insert(n.clone(), i);
        }
        let shared: Vec<Vec<u8>> = called_unique
            .iter()
            .filter(|n| pos.contains_key(*n))
            .cloned()
            .collect();
        let seq: Vec<usize> = shared.iter().map(|n| pos[n]).collect();
        let outside_lis = lis_outside(&seq);
        let mut out_of_order: Vec<Vec<u8>> = Vec::new();
        for i in outside_lis {
            out_of_order.push(shared[i].clone());
        }
        out.totals = Some((not_called.len(), not_defined.len(), out_of_order.len()));
        let mut nc = not_called;
        let mut nd = not_defined;
        let mut oo = out_of_order;
        if nc.len() > 40 {
            nc.truncate(40);
        }
        if nd.len() > 40 {
            nd.truncate(40);
        }
        if oo.len() > 40 {
            oo.truncate(40);
        }
        out.not_called = nc;
        out.not_defined = nd;
        out.out_of_order = oo;
        for fname in OUTSIDE_FUNCS {
            let fh = match funcs_map.get(fname) {
                Some(&x) => x,
                None => continue,
            };
            let body = a.func_body(fh).to_vec();
            for st in body {
                if st <= 0 {
                    continue;
                }
                let sn = a.node(st);
                if sn.ty == T_CALLSTMT {
                    let callh = a.kids_of(st)[0];
                    if callh <= 0 {
                        continue;
                    }
                    let cn = a.node(callh);
                    if cn.ty == T_CALL {
                        let cname = a.string(cn.s1);
                        if funcs_map.contains_key(cname) && !is_skeleton(cname) {
                            out.outside.push((fname.to_vec(), cname.to_vec(), sn.line));
                        }
                    }
                }
            }
        }
    }
    if !text.is_empty() {
        out.signatures = scan_signatures(text);
    }
    let (nc, nd, oo) = match out.totals {
        Some(x) => x,
        None => (out.not_called.len(), out.not_defined.len(), out.out_of_order.len()),
    };
    out.counts = [nc, nd, oo, out.outside.len(), out.signatures.len()];
    out
}

pub struct JassFacts {
    pub natives: Vec<(Vec<u8>, u32)>,
    pub functions: Vec<(Vec<u8>, u32)>,
    pub globals: Vec<Vec<u8>>,
    pub uses: Vec<(Vec<u8>, u32)>,
    pub calls: Vec<(Vec<u8>, u32, u32)>,
    pub team_zero: u32,
}

fn one_paren(a: &Arena, h: i32) -> i32 {
    if h > 0 && a.node(h).ty == T_PAREN {
        let ks = a.kids_of(h);
        if !ks.is_empty() {
            return ks[0];
        }
    }
    h
}

fn zero_int_literal(a: &Arena, h: i32) -> bool {
    if h <= 0 {
        return false;
    }
    let n = a.node(h);
    n.ty == T_LITERAL && n.flags == LIT_INTEGER && matches!(int_value(a.string(n.s1)), Ok(v) if v == 0)
}

fn is_get_player_team(a: &Arena, h: i32) -> bool {
    if h <= 0 {
        return false;
    }
    let n = a.node(h);
    n.ty == T_CALL && a.string(n.s1) == b"GetPlayerTeam"
}

pub fn jass_facts(a: &Arena) -> JassFacts {
    let mut natives = Vec::new();
    for &h in &a.natives {
        natives.push((a.func_name(h).to_vec(), a.func_param_names(h).len() as u32));
    }
    let mut functions = Vec::new();
    for &h in &a.functions {
        functions.push((a.func_name(h).to_vec(), a.func_param_names(h).len() as u32));
    }
    let mut globals = Vec::new();
    for &h in &a.globals {
        globals.push(a.local_name(h).to_vec());
    }
    let mut use_idx: HashMap<Vec<u8>, usize> = HashMap::default();
    let mut uses: Vec<(Vec<u8>, u32)> = Vec::new();
    let mut call_idx: HashMap<(Vec<u8>, u32), usize> = HashMap::default();
    let mut calls: Vec<(Vec<u8>, u32, u32)> = Vec::new();
    let mut team_zero: u32 = 0;
    let mut stack: Vec<i32> = Vec::new();
    for &it in a.items.iter().rev() {
        if it > 0 {
            stack.push(it);
        }
    }
    while let Some(h) = stack.pop() {
        let n = a.node(h);
        match n.ty {
            T_CALL => {
                let name = a.string(n.s1);
                if let Some(&idx) = use_idx.get(name) {
                    uses[idx].1 += 1;
                } else {
                    let idx = uses.len();
                    use_idx.insert(name.to_vec(), idx);
                    uses.push((name.to_vec(), 1));
                }
                let nargs = a.kids_of(h).len() as u32;
                let key = (name.to_vec(), nargs);
                if let Some(&idx) = call_idx.get(&key) {
                    calls[idx].2 += 1;
                } else {
                    let idx = calls.len();
                    call_idx.insert(key.clone(), idx);
                    calls.push((key.0, nargs, 1));
                }
            }
            T_FUNCREF => {
                let name = a.string(n.s1);
                if let Some(&idx) = use_idx.get(name) {
                    uses[idx].1 += 1;
                } else {
                    let idx = uses.len();
                    use_idx.insert(name.to_vec(), idx);
                    uses.push((name.to_vec(), 1));
                }
            }
            T_BINARY => {
                if (OP_EQ..=OP_GE).contains(&n.flags) {
                    let ks = a.kids_of(h);
                    if ks.len() == 2 {
                        let l = one_paren(a, ks[0]);
                        let r = one_paren(a, ks[1]);
                        if (is_get_player_team(a, l) && zero_int_literal(a, r))
                            || (is_get_player_team(a, r) && zero_int_literal(a, l))
                        {
                            team_zero += 1;
                        }
                    }
                }
            }
            _ => {}
        }
        for &k in a.kids_of(h).iter().rev() {
            if k > 0 {
                stack.push(k);
            }
        }
    }
    JassFacts {
        natives,
        functions,
        globals,
        uses,
        calls,
        team_zero,
    }
}

struct W {
    b: Vec<u8>,
}
impl W {
    fn new() -> W {
        W { b: Vec::new() }
    }
    fn u32(&mut self, v: u32) {
        self.b.extend_from_slice(&v.to_le_bytes());
    }
    fn i32(&mut self, v: i32) {
        self.b.extend_from_slice(&v.to_le_bytes());
    }
    fn bytes(&mut self, s: &[u8]) {
        self.u32(s.len() as u32);
        self.b.extend_from_slice(s);
    }
}

pub fn execute(
    stream: &[u8],
    text: &[u8],
    old: bool,
    mask: &[u8; 10],
    ntypes_list: &[&[u8]],
) -> Result<Vec<u8>, ()> {
    let a = decode(stream)?;
    let func_names = unique_func_names(&a);
    let ntypes: HashSet<Vec<u8>> = ntypes_list.iter().map(|x| x.to_vec()).collect();
    let heat = heat_of(&a, &func_names);
    let hn = handle_nulls_counts(&a, &heat, &ntypes);
    let (item_finds, item_total, ren_entries, ren_total) = script_lint_findings(&a, mask)?;
    let locks = script_locks_findings(&a);
    let cheat = cheat_signs(&a, text);
    let facts = jass_facts(&a);
    let _ = old;
    let mut w = W::new();
    w.u32(hn.leaks as u32);
    w.u32(hn.locals as u32);
    w.u32(hn.functions as u32);
    w.u32(hn.locals_leaking as u32);
    w.u32(hn.hot as u32);
    w.u32(hn.repeat as u32);
    w.u32(hn.once as u32);
    w.u32(hn.unused as u32);
    w.u32(item_finds.len() as u32);
    for f in &item_finds {
        w.i32(f.line);
        w.i32(f.value);
    }
    w.u32(item_total as u32);
    w.u32(ren_entries.len() as u32);
    for f in &ren_entries {
        w.i32(f.line);
        w.bytes(&f.old);
        w.bytes(&f.new);
        w.u32(f.count);
    }
    w.u32(ren_total as u32);
    w.u32(locks.len() as u32);
    for f in &locks {
        w.bytes(RULE_NAMES[f.rule]);
        w.bytes(&f.function);
        w.i32(f.line);
        w.bytes(f.severity);
    }
    w.b.push(if cheat.applicable { 1 } else { 0 });
    w.b.push(if cheat.vjass { 1 } else { 0 });
    w.u32(cheat.defined);
    w.u32(cheat.called);
    w.u32(cheat.not_called.len() as u32);
    for x in &cheat.not_called {
        w.bytes(x);
    }
    w.u32(cheat.not_defined.len() as u32);
    for x in &cheat.not_defined {
        w.bytes(x);
    }
    w.u32(cheat.out_of_order.len() as u32);
    for x in &cheat.out_of_order {
        w.bytes(x);
    }
    match cheat.totals {
        Some((a, b, c)) => {
            w.b.push(1);
            w.u32(a as u32);
            w.u32(b as u32);
            w.u32(c as u32);
        }
        None => w.b.push(0),
    }
    w.u32(cheat.outside.len() as u32);
    for (from, call, line) in &cheat.outside {
        w.bytes(from);
        w.bytes(call);
        w.i32(*line);
    }
    w.u32(cheat.signatures.len() as u32);
    for (sig, count, line) in &cheat.signatures {
        w.bytes(sig);
        w.u32(*count);
        w.i32(*line);
    }
    for c in cheat.counts {
        w.u32(c as u32);
    }
    w.u32(facts.natives.len() as u32);
    for (n, p) in &facts.natives {
        w.bytes(n);
        w.u32(*p);
    }
    w.u32(facts.functions.len() as u32);
    for (n, p) in &facts.functions {
        w.bytes(n);
        w.u32(*p);
    }
    w.u32(facts.globals.len() as u32);
    for n in &facts.globals {
        w.bytes(n);
    }
    w.u32(facts.uses.len() as u32);
    for (n, c) in &facts.uses {
        w.bytes(n);
        w.u32(*c);
    }
    w.u32(facts.calls.len() as u32);
    for (n, nargs, c) in &facts.calls {
        w.bytes(n);
        w.u32(*nargs);
        w.u32(*c);
    }
    w.u32(facts.team_zero);
    Ok(w.b)
}

pub fn encode_tables(t: &crate::refs::Tables) -> Vec<u8> {
    let mut w = W::new();
    w.u32(t.natives.len() as u32);
    for (n, p) in &t.natives {
        w.bytes(n);
        w.u32(*p);
    }
    w.u32(t.natives_globals.len() as u32);
    for n in &t.natives_globals {
        w.bytes(n);
    }
    w.u32(t.ai_natives.len() as u32);
    for (n, p) in &t.ai_natives {
        w.bytes(n);
        w.u32(*p);
    }
    w.u32(t.functions.len() as u32);
    for (n, p) in &t.functions {
        w.bytes(n);
        w.u32(*p);
    }
    w.u32(t.functions_globals.len() as u32);
    for n in &t.functions_globals {
        w.bytes(n);
    }
    w.b
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn integer_literals() {
        assert_eq!(int_value(b"7").unwrap(), 7);
        assert_eq!(int_value(b"$7").unwrap(), 7);
        assert_eq!(int_value(b"0x7").unwrap(), 7);
        assert_eq!(int_value(b"07").unwrap(), 7);
        assert_eq!(int_value(b"08").unwrap(), 8);
        assert_eq!(int_value(b"0x100000007").unwrap(), 7);
        assert_eq!(int_value(b"0xFFFFFFFF").unwrap(), -1);
        assert!(int_value(b"0x").is_err());
    }

    #[test]
    fn number_zero() {
        assert_eq!(val_zero(b"0"), Some(true));
        assert_eq!(val_zero(b"0.0"), Some(true));
        assert_eq!(val_zero(b".0"), Some(true));
        assert_eq!(val_zero(b"0."), Some(true));
        assert_eq!(val_zero(b"1"), Some(false));
        assert_eq!(val_zero(b"0x0"), Some(true));
        assert_eq!(val_zero(b"$F"), Some(false));
        assert_eq!(val_zero(b"'abcd'"), None);
    }

    #[test]
    fn skeleton_names() {
        for n in [
            b"InitGlobals".as_slice(),
            b"CreateUnitsForPlayer12",
            b"InitTrig_A",
            b"CreateNeutralHostile",
            b"InitSounds",
            b"InitSound",
            b"InitUpgrades",
            b"InitTechTree",
            b"CreateStartRegions1",
            b"CreateCamerasX",
            b"gg_trg_A",
        ] {
            assert!(is_skeleton(n), "{}", String::from_utf8_lossy(n));
        }
        for n in [
            b"InitTrig_".as_slice(),
            b"CreateUnitsForPlayer",
            b"InitSoundX",
            b"gg_",
            b"Added",
        ] {
            assert!(!is_skeleton(n), "{}", String::from_utf8_lossy(n));
        }
    }

    #[test]
    fn lis_outside_positions() {
        assert_eq!(lis_outside(&[0, 1, 2]), Vec::<usize>::new());
        assert_eq!(lis_outside(&[2, 0, 1]), vec![0]);
        assert_eq!(lis_outside(&[1, 2, 0]), vec![2]);
        assert_eq!(lis_outside(&[]), Vec::<usize>::new());
    }

    #[test]
    fn signatures_counts() {
        let t = b"line\n// hke_ hke_ efl_ 55you\n";
        let got = scan_signatures(t);
        assert_eq!(got.len(), 3);
        assert_eq!(got[0], (b"hke_".to_vec(), 2, 2));
        assert_eq!(got[1], (b"efl_".to_vec(), 1, 2));
        assert_eq!(got[2], (b"55you".to_vec(), 1, 2));
    }
}
