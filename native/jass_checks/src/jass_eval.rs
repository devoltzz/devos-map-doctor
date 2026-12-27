// The first threads of a JASS script, their cost and the file names it builds, in Rust over the cached parsed trees, the same steps and operations as jass_eval.py.
use super::{give, input, on_big_stack, parse, parse_cached, CachedTree, Func, FxMap, Item, Op, Script, St, E, LK, P};
use std::cell::{Cell, RefCell};
use std::rc::Rc;
use std::sync::Arc;
use std::time::{Duration, Instant};

const MAX_ARRAY: i32 = 32768;
const MAX_STRING: usize = 1 << 20;
const MAX_KEPT: i64 = 512 << 20;

#[derive(Clone, Copy, PartialEq, Debug)]
enum X {
    Crash,
    Budget,
    Odd,
}
type R<T> = Result<T, X>;

type Text = Rc<Box<[u8]>>;

#[derive(Clone)]
enum V {
    Absent,
    Unset,
    Null,
    Int(i32),
    Real(f64),
    Bool(bool),
    Str(Text),
    Code(u32),
    H(Rc<Handle>),
    Arr(Box<Arr>),
    Whole(u32),
}

struct Handle {
    id: Cell<i32>,
    data: Data,
}

enum Data {
    Player(i32),
    Force(RefCell<Vec<Rc<Handle>>>),
    Table(RefCell<FxMap<i32, FxMap<(u8, i32), V>>>),
    Trigger { conditions: RefCell<Vec<u32>>, actions: RefCell<Vec<u32>> },
    Boolexpr(u32),
    Other,
}

fn handle(data: Data) -> V {
    V::H(Rc::new(Handle { id: Cell::new(0), data }))
}

fn text(b: Vec<u8>) -> Text {
    Rc::new(b.into_boxed_slice())
}

fn string(b: Vec<u8>) -> V {
    V::Str(text(b))
}

#[derive(Clone, Default)]
struct Arr {
    dense: Vec<V>,
    sparse: FxMap<i32, V>,
}

impl Arr {
    #[inline]
    fn get(&self, i: i32) -> Option<&V> {
        match self.dense.get(i as usize) {
            Some(V::Absent) => None,
            Some(v) => Some(v),
            None if self.sparse.is_empty() => None,
            None => self.sparse.get(&i),
        }
    }
    fn set(&mut self, i: i32, v: V) {
        let k = i as usize;
        if k >= self.dense.len() {
            if k > self.dense.len() + 64 {
                self.sparse.insert(i, v);
                return;
            }
            for j in self.dense.len()..=k {
                let old = if self.sparse.is_empty() { None } else { self.sparse.remove(&(j as i32)) };
                self.dense.push(old.unwrap_or(V::Absent));
            }
        }
        self.dense[k] = v;
    }
    fn chars(&self) -> i64 {
        self.dense.iter().chain(self.sparse.values()).map(chars).sum()
    }
}

#[inline]
fn chars(v: &V) -> i64 {
    match v {
        V::Str(s) => s.len() as i64,
        _ => 0,
    }
}

#[derive(Clone, Copy, PartialEq)]
enum Ty {
    Int,
    Real,
    Bool,
    Other,
}

fn type_of(name: &[u8]) -> Ty {
    match name {
        b"integer" => Ty::Int,
        b"real" => Ty::Real,
        b"boolean" => Ty::Bool,
        _ => Ty::Other,
    }
}

fn default(t: Ty) -> V {
    match t {
        Ty::Int => V::Int(0),
        Ty::Real => V::Real(0.0),
        Ty::Bool => V::Bool(false),
        Ty::Other => V::Null,
    }
}

#[inline]
fn coerce(t: Ty, v: V) -> V {
    match (t, &v) {
        (Ty::Other, _) => v,
        (_, V::Null) => default(t),
        (Ty::Real, V::Int(i)) => V::Real(*i as f64),
        _ => v,
    }
}

enum Node {
    Const(V),
    Local(u32),
    Global(u32),
    LocalIndex(u32, V, Box<Node>),
    GlobalIndex(u32, Box<Node>),
    Call(u32, Box<[Node]>, u32),
    Not(Box<Node>),
    Neg(Box<Node>),
    And(Box<Node>, Box<Node>),
    Or(Box<Node>, Box<Node>),
    Binary(Op, Box<Node>, Box<Node>),
}

type Block = Vec<(Step, i64)>;

enum Step {
    SetLocal(u32, Ty, Node),
    SetGlobal(u32, Node),
    SetLocalIndex(u32, Ty, Node, Node),
    SetGlobalIndex(u32, Ty, Node, Node),
    Call(Node),
    If(Vec<(Option<Node>, Block, i64)>),
    Loop(Block),
    Exit(Node),
    Return(Option<Node>),
}

#[derive(PartialEq, Clone, Copy)]
enum Flow {
    Next,
    Exit,
    Return,
}

struct Compiled {
    params: Vec<Ty>,
    inits: Vec<(u32, bool, Ty, Option<Node>)>,
    slots: usize,
    has_arrays: bool,
    body: Block,
    ret: Ty,
    frames: u32,
}

struct Global {
    value: V,
    array: Option<Arr>,
    ty: Ty,
}

#[derive(Clone, Copy)]
enum Target {
    Function(u32),
    Builtin(B, usize),
    Inert(Ty),
    File(u32, Ty),
    Missing,
}

struct Frame {
    start: i64,
    children: i64,
    name: u32,
}

struct Interp<'t> {
    names: FxMap<&'t [u8], u32>,
    name_of: Vec<&'t [u8]>,
    targets: Vec<Option<Target>>,
    functions: FxMap<&'t [u8], u32>,
    funcs: Vec<&'t Func<'t>>,
    compiled: Vec<Option<Rc<Compiled>>>,
    native_types: FxMap<&'t [u8], Ty>,
    handle_names: FxMap<Vec<u8>, B>,
    global_ids: FxMap<&'t [u8], u32>,
    globals: Vec<Global>,
    stack: Vec<V>,
    base: usize,
    ret: V,
    budget: i64,
    deadline: Instant,
    steps: i64,
    ops: i64,
    kept: i64,
    frames: Vec<Frame>,
    cost_order: Vec<u32>,
    costs: FxMap<u32, i64>,
    stopped: Vec<u32>,
    crashes: u32,
    early: f64,
    early_timers: Vec<(f64, V)>,
    timers: Vec<V>,
    handle_ids: i32,
    players: Vec<Option<Rc<Handle>>>,
    enum_player: V,
    random: Twister,
    limit: u32,
    why: u8,
    unset: Option<u32>,
    inert: u64,
    unknown: FxMap<u32, ()>,
    files: FxMap<&'t [u8], (u32, Vec<usize>)>,
    records: Vec<Record>,
    recorded: FxMap<(u32, u32, Text), ()>,
}

struct Record {
    file: u32,
    argument: u32,
    name: Text,
    thread: Option<u32>,
}

struct Twister {
    mt: [u32; 624],
    i: usize,
}

impl Twister {
    fn zero() -> Twister {
        let mut mt = [0u32; 624];
        mt[0] = 19650218;
        for i in 1..624 {
            mt[i] = 1812433253u32.wrapping_mul(mt[i - 1] ^ (mt[i - 1] >> 30)).wrapping_add(i as u32);
        }
        let mut i = 1;
        for _ in 0..624 {
            mt[i] ^= (mt[i - 1] ^ (mt[i - 1] >> 30)).wrapping_mul(1664525);
            i += 1;
            if i >= 624 {
                mt[0] = mt[623];
                i = 1;
            }
        }
        for _ in 0..623 {
            mt[i] = (mt[i] ^ (mt[i - 1] ^ (mt[i - 1] >> 30)).wrapping_mul(1566083941)).wrapping_sub(i as u32);
            i += 1;
            if i >= 624 {
                mt[0] = mt[623];
                i = 1;
            }
        }
        mt[0] = 0x8000_0000;
        Twister { mt, i: 624 }
    }
    fn next(&mut self) -> u32 {
        if self.i >= 624 {
            for k in 0..624 {
                let y = (self.mt[k] & 0x8000_0000) | (self.mt[(k + 1) % 624] & 0x7fff_ffff);
                self.mt[k] = self.mt[(k + 397) % 624] ^ (y >> 1) ^ if y & 1 != 0 { 0x9908_b0df } else { 0 };
            }
            self.i = 0;
        }
        let mut y = self.mt[self.i];
        self.i += 1;
        y ^= y >> 11;
        y ^= (y << 7) & 0x9d2c_5680;
        y ^= (y << 15) & 0xefc6_0000;
        y ^ (y >> 18)
    }
    fn real(&mut self) -> f64 {
        let a = (self.next() >> 5) as f64;
        let b = (self.next() >> 6) as f64;
        (a * 67108864.0 + b) * (1.0 / 9007199254740992.0)
    }
    fn int(&mut self, lo: i32, hi: i32) -> i32 {
        let n = (hi as i64 - lo as i64 + 1) as u64;
        let k = 64 - n.leading_zeros();
        loop {
            let r = if k <= 32 {
                (self.next() >> (32 - k)) as u64
            } else {
                let low = self.next() as u64;
                low | (((self.next() >> (64 - k)) as u64) << 32)
            };
            if r < n {
                return (lo as i64 + r as i64) as i32;
            }
        }
    }
}

#[derive(Clone, Copy, PartialEq)]
enum B {
    StringLength,
    SubString,
    StringCase,
    S2I,
    S2R,
    I2S,
    R2S,
    R2SW,
    I2R,
    R2I,
    StringHash,
    GetHandleId,
    Player,
    GetLocalPlayer,
    GetPlayerId,
    GetEnumPlayer,
    GetTriggerPlayer,
    CreateForce,
    ForceAddPlayer,
    ForceRemovePlayer,
    ForceClear,
    IsPlayerInForce,
    ForForce,
    Count(i32),
    Sleep,
    InitHashtable,
    FlushChild,
    FlushParent,
    CreateTrigger,
    Condition,
    AddCondition,
    AddAction,
    Evaluate,
    Execute,
    ExecuteFunc,
    ChatEvent,
    TimerStart,
    TimerEvent,
    RandomInt,
    RandomReal,
    Sqrt,
    Pow,
    Sin,
    Cos,
    Tan,
    Asin,
    Acos,
    Atan,
    Atan2,
    Deg2Rad,
    Rad2Deg,
    BitAnd,
    BitOr,
    BitXor,
    Save(u8),
    Load(u8),
    Have(u8),
    Remove(u8),
}

fn builtin(name: &[u8]) -> Option<(B, usize)> {
    Some(match name {
        b"StringLength" => (B::StringLength, 1),
        b"SubString" => (B::SubString, 3),
        b"StringCase" => (B::StringCase, 2),
        b"S2I" => (B::S2I, 1),
        b"S2R" => (B::S2R, 1),
        b"I2S" => (B::I2S, 1),
        b"R2S" => (B::R2S, 1),
        b"R2SW" => (B::R2SW, 3),
        b"I2R" => (B::I2R, 1),
        b"R2I" => (B::R2I, 1),
        b"StringHash" => (B::StringHash, 1),
        b"GetHandleId" => (B::GetHandleId, 1),
        b"Player" => (B::Player, 1),
        b"GetLocalPlayer" => (B::GetLocalPlayer, 0),
        b"GetPlayerId" => (B::GetPlayerId, 1),
        b"GetEnumPlayer" => (B::GetEnumPlayer, 0),
        b"GetTriggerPlayer" => (B::GetTriggerPlayer, 0),
        b"CreateForce" => (B::CreateForce, 0),
        b"ForceAddPlayer" => (B::ForceAddPlayer, 2),
        b"ForceRemovePlayer" => (B::ForceRemovePlayer, 2),
        b"ForceClear" => (B::ForceClear, 1),
        b"IsPlayerInForce" => (B::IsPlayerInForce, 2),
        b"ForForce" => (B::ForForce, 2),
        b"GetBJMaxPlayers" => (B::Count(24), 0),
        b"GetBJPlayerNeutralVictim" => (B::Count(25), 0),
        b"GetBJPlayerNeutralExtra" => (B::Count(26), 0),
        b"GetBJMaxPlayerSlots" => (B::Count(28), 0),
        b"GetPlayerNeutralPassive" => (B::Count(27), 0),
        b"GetPlayerNeutralAggressive" => (B::Count(24), 0),
        b"TriggerSleepAction" => (B::Sleep, 1),
        b"InitHashtable" => (B::InitHashtable, 0),
        b"FlushChildHashtable" => (B::FlushChild, 2),
        b"FlushParentHashtable" => (B::FlushParent, 1),
        b"CreateTrigger" => (B::CreateTrigger, 0),
        b"Condition" | b"Filter" => (B::Condition, 1),
        b"TriggerAddCondition" => (B::AddCondition, 2),
        b"TriggerAddAction" => (B::AddAction, 2),
        b"TriggerEvaluate" => (B::Evaluate, 1),
        b"TriggerExecute" | b"TriggerExecuteWait" => (B::Execute, 1),
        b"ExecuteFunc" => (B::ExecuteFunc, 1),
        b"TriggerRegisterPlayerChatEvent" => (B::ChatEvent, 4),
        b"TimerStart" => (B::TimerStart, 4),
        b"TriggerRegisterTimerEvent" => (B::TimerEvent, 3),
        b"GetRandomInt" => (B::RandomInt, 2),
        b"GetRandomReal" => (B::RandomReal, 2),
        b"SquareRoot" => (B::Sqrt, 1),
        b"Pow" => (B::Pow, 2),
        b"Sin" => (B::Sin, 1),
        b"Cos" => (B::Cos, 1),
        b"Tan" => (B::Tan, 1),
        b"Asin" => (B::Asin, 1),
        b"Acos" => (B::Acos, 1),
        b"Atan" => (B::Atan, 1),
        b"Atan2" => (B::Atan2, 2),
        b"Deg2Rad" => (B::Deg2Rad, 1),
        b"Rad2Deg" => (B::Rad2Deg, 1),
        b"BlzBitAnd" => (B::BitAnd, 2),
        b"BlzBitOr" => (B::BitOr, 2),
        b"BlzBitXor" => (B::BitXor, 2),
        b"SaveInteger" => (B::Save(0), 4),
        b"LoadInteger" => (B::Load(0), 3),
        b"HaveSavedInteger" => (B::Have(0), 3),
        b"RemoveSavedInteger" => (B::Remove(0), 3),
        b"SaveReal" => (B::Save(1), 4),
        b"LoadReal" => (B::Load(1), 3),
        b"HaveSavedReal" => (B::Have(1), 3),
        b"RemoveSavedReal" => (B::Remove(1), 3),
        b"SaveBoolean" => (B::Save(2), 4),
        b"LoadBoolean" => (B::Load(2), 3),
        b"HaveSavedBoolean" => (B::Have(2), 3),
        b"RemoveSavedBoolean" => (B::Remove(2), 3),
        b"SaveStr" => (B::Save(3), 4),
        b"LoadStr" => (B::Load(3), 3),
        b"HaveSavedString" => (B::Have(3), 3),
        b"RemoveSavedString" => (B::Remove(3), 3),
        b"HaveSavedHandle" => (B::Have(4), 3),
        b"RemoveSavedHandle" => (B::Remove(4), 3),
        _ => return None,
    })
}

fn string_hash(s: &[u8]) -> i32 {
    let norm = |b: u8| -> u32 {
        (match b {
            b'a'..=b'z' => b - 32,
            b'/' => b'\\',
            _ => b,
        }) as u32
    };
    fn mix(a: &mut u32, b: &mut u32, c: &mut u32) {
        *a = a.wrapping_sub(*b).wrapping_sub(*c) ^ (*c >> 13);
        *b = b.wrapping_sub(*c).wrapping_sub(*a) ^ (*a << 8);
        *c = c.wrapping_sub(*a).wrapping_sub(*b) ^ (*b >> 13);
        *a = a.wrapping_sub(*b).wrapping_sub(*c) ^ (*c >> 12);
        *b = b.wrapping_sub(*c).wrapping_sub(*a) ^ (*a << 16);
        *c = c.wrapping_sub(*a).wrapping_sub(*b) ^ (*b >> 5);
        *a = a.wrapping_sub(*b).wrapping_sub(*c) ^ (*c >> 3);
        *b = b.wrapping_sub(*c).wrapping_sub(*a) ^ (*a << 10);
        *c = c.wrapping_sub(*a).wrapping_sub(*b) ^ (*b >> 15);
    }
    let (mut a, mut b, mut c) = (0x9E37_79B9u32, 0x9E37_79B9u32, 0u32);
    let word = |w: &[u8]| -> u32 { norm(w[0]) | norm(w[1]) << 8 | norm(w[2]) << 16 | norm(w[3]) << 24 };
    let mut k = s;
    while k.len() >= 12 {
        a = a.wrapping_add(word(&k[0..4]));
        b = b.wrapping_add(word(&k[4..8]));
        c = c.wrapping_add(word(&k[8..12]));
        mix(&mut a, &mut b, &mut c);
        k = &k[12..];
    }
    c = c.wrapping_add(s.len() as u32);
    const SHIFTS: [u32; 11] = [0, 8, 16, 24, 0, 8, 16, 24, 8, 16, 24];
    for (j, &x) in k.iter().enumerate() {
        let w = norm(x) << SHIFTS[j];
        match j {
            0..=3 => a = a.wrapping_add(w),
            4..=7 => b = b.wrapping_add(w),
            _ => c = c.wrapping_add(w),
        }
    }
    mix(&mut a, &mut b, &mut c);
    c as i32
}

fn is_space(c: u8) -> bool {
    matches!(c, 9..=13 | 28..=31 | 32 | 0x85 | 0xA0)
}

fn skip_space(s: &[u8]) -> &[u8] {
    &s[s.iter().position(|&c| !is_space(c)).unwrap_or(s.len())..]
}

fn digits(s: &[u8]) -> usize {
    s.iter().position(|c| !c.is_ascii_digit()).unwrap_or(s.len())
}

fn wrapped(digits: &[u8], radix: u32) -> i32 {
    digits.iter().fold(0u32, |n, &c| n.wrapping_mul(radix).wrapping_add((c as char).to_digit(radix).unwrap_or(0))) as i32
}

fn to_int(s: &[u8]) -> R<i32> {
    let s = skip_space(s);
    let (neg, t) = match s.first() {
        Some(b'-') => (true, &s[1..]),
        Some(b'+') => (false, &s[1..]),
        _ => (false, s),
    };
    let n = digits(t);
    if n > 4300 {
        return Err(X::Crash);
    }
    let v = wrapped(&t[..n], 10);
    Ok(if neg { v.wrapping_neg() } else { v })
}

fn to_real(s: &[u8]) -> R<f64> {
    let s = skip_space(s);
    let sign = matches!(s.first(), Some(b'-' | b'+')) as usize;
    let mut n = sign + digits(&s[sign..]);
    if n > sign {
        if s.get(n) == Some(&b'.') {
            n += 1;
            n += digits(&s[n..]);
        }
    } else if s.get(n) == Some(&b'.') && digits(&s[n + 1..]) > 0 {
        n += 1;
        n += digits(&s[n..]);
    } else {
        return Ok(0.0);
    }
    if matches!(s.get(n), Some(b'e' | b'E')) {
        let m = n + 1 + matches!(s.get(n + 1), Some(b'-' | b'+')) as usize;
        let d = if m <= s.len() { digits(&s[m..]) } else { 0 };
        if d > 0 {
            n = m + d;
        }
    }
    std::str::from_utf8(&s[..n]).ok().and_then(|t| t.parse().ok()).ok_or(X::Odd)
}

fn fixed(r: f64, precision: usize) -> String {
    if r.is_nan() {
        "nan".to_string()
    } else {
        format!("{:.*}", precision, r)
    }
}

fn real_of(v: &V) -> R<f64> {
    match v {
        V::Int(i) => Ok(*i as f64),
        V::Real(r) => Ok(*r),
        V::Bool(_) => Err(X::Odd),
        _ => Err(X::Crash),
    }
}

fn int_of(v: &V) -> R<i32> {
    match v {
        V::Int(i) => Ok(*i),
        V::Bool(_) | V::Real(_) => Err(X::Odd),
        _ => Err(X::Crash),
    }
}

fn math(v: &V, f: fn(f64) -> f64) -> R<V> {
    let r = real_of(v)?;
    if r.is_infinite() {
        return Err(X::Crash);
    }
    Ok(V::Real(f(r)))
}

fn truthy(v: &V) -> R<bool> {
    Ok(match v {
        V::Null => false,
        V::Int(i) => *i != 0,
        V::Real(r) => *r != 0.0,
        V::Bool(b) => *b,
        V::Str(s) => !s.is_empty(),
        V::Code(_) | V::H(_) => true,
        V::Unset => return Err(X::Crash),
        V::Absent | V::Arr(_) | V::Whole(_) => return Err(X::Odd),
    })
}

fn num(v: &V) -> R<f64> {
    match v {
        V::Int(i) => Ok(*i as f64),
        V::Real(r) => Ok(*r),
        _ => Err(X::Crash),
    }
}

fn equal(a: &V, b: &V, exact: bool) -> bool {
    let as_number = |v: &V, other: &V| -> Option<f64> {
        match v {
            V::Int(i) => Some(*i as f64),
            V::Real(r) => Some(*r),
            V::Bool(b) => Some(*b as i32 as f64),
            V::Null if matches!(other, V::Int(_) | V::Real(_) | V::Bool(_)) => Some(0.0),
            _ => None,
        }
    };
    if let (Some(x), Some(y)) = (as_number(a, b), as_number(b, a)) {
        let real = (matches!(a, V::Real(_)) || matches!(b, V::Real(_)))
            && !matches!(a, V::Bool(_))
            && !matches!(b, V::Bool(_));
        return if real && !exact { (x - y).abs() < 0.001 } else { x == y };
    }
    match (a, b) {
        (V::Null, V::Null) => true,
        (V::Str(x), V::Str(y)) => x == y,
        (V::Code(x), V::Code(y)) => x == y,
        (V::H(x), V::H(y)) => Rc::ptr_eq(x, y),
        (V::Whole(x), V::Whole(y)) => x == y,
        _ => false,
    }
}

fn binary(op: Op, a: V, b: V) -> R<V> {
    if let (V::Int(x), V::Int(y)) = (&a, &b) {
        let (x, y) = (*x, *y);
        return Ok(match op {
            Op::Add => V::Int(x.wrapping_add(y)),
            Op::Sub => V::Int(x.wrapping_sub(y)),
            Op::Mul => V::Int(x.wrapping_mul(y)),
            Op::Div if y == 0 => return Err(X::Crash),
            Op::Div => V::Int(x.wrapping_div(y)),
            Op::Eq => V::Bool(x == y),
            Op::Ne => V::Bool(x != y),
            Op::Lt => V::Bool(x < y),
            Op::Le => V::Bool(x <= y),
            Op::Gt => V::Bool(x > y),
            Op::Ge => V::Bool(x >= y),
            _ => return Err(X::Odd),
        });
    }
    if let (V::Whole(x), V::Whole(y)) = (&a, &b) {
        if x != y {
            return Err(X::Odd);
        }
    }
    match op {
        Op::Eq => Ok(V::Bool(equal(&a, &b, false))),
        Op::Ne => Ok(V::Bool(!equal(&a, &b, true))),
        Op::Lt | Op::Le | Op::Gt | Op::Ge => {
            let order = |v: &V, other: &V| match (v, other) {
                (V::Null, V::Int(_) | V::Real(_)) => Ok(0.0),
                _ => num(v),
            };
            let (x, y) = (order(&a, &b)?, order(&b, &a)?);
            Ok(V::Bool(match op {
                Op::Lt => x < y,
                Op::Le => x <= y,
                Op::Gt => x > y,
                _ => x >= y,
            }))
        }
        Op::Add => {
            if matches!(a, V::Str(_)) || matches!(b, V::Str(_)) {
                let part = |v: &V| -> R<Option<Text>> {
                    match v {
                        V::Str(s) => Ok(Some(s.clone())),
                        v if !truthy(v)? => Ok(None),
                        _ => Err(X::Crash),
                    }
                };
                let (x, y) = (part(&a)?, part(&b)?);
                let x: &[u8] = x.as_ref().map_or(b"", |t| &t[..]);
                let y: &[u8] = y.as_ref().map_or(b"", |t| &t[..]);
                if x.len() + y.len() > MAX_STRING {
                    return Err(X::Crash);
                }
                return Ok(string([x, y].concat()));
            }
            if matches!((&a, &b), (V::Null, V::Null)) {
                return Ok(V::Null);
            }
            Ok(V::Real(num(&a)? + num(&b)?))
        }
        Op::Sub => Ok(V::Real(num(&a)? - num(&b)?)),
        Op::Mul => Ok(V::Real(num(&a)? * num(&b)?)),
        Op::Div => {
            let (x, y) = (num(&a)?, num(&b)?);
            if y == 0.0 {
                return Err(X::Crash);
            }
            Ok(V::Real(x / y))
        }
        _ => Err(X::Odd),
    }
}

fn unescape(body: &[u8]) -> Vec<u8> {
    let mut out = Vec::with_capacity(body.len());
    let mut i = 0;
    while i < body.len() {
        if body[i] == b'\\' && i + 1 < body.len() {
            out.push(match body[i + 1] {
                b'n' => b'\n',
                b't' => b'\t',
                b'r' => b'\r',
                b'b' => 8,
                b'f' => 12,
                c => c,
            });
            i += 2;
        } else {
            out.push(body[i]);
            i += 1;
        }
    }
    out
}

fn literal(kind: LK, t: &[u8]) -> R<V> {
    Ok(match kind {
        LK::Str => string(unescape(&t[1..t.len() - 1])),
        LK::Raw => V::Int(
            unescape(&t[1..t.len() - 1])
                .iter()
                .fold(0u32, |v, &b| v.wrapping_mul(256).wrapping_add(b as i8 as i32 as u32)) as i32,
        ),
        LK::Integer => V::Int(if t[0] == b'$' {
            wrapped(&t[1..], 16)
        } else if t.starts_with(b"0x") || t.starts_with(b"0X") {
            wrapped(&t[2..], 16)
        } else if t.len() > 1 && t[0] == b'0' && t.iter().all(|c| (b'0'..=b'7').contains(c)) {
            wrapped(t, 8)
        } else {
            wrapped(t, 10)
        }),
        LK::Real => {
            let s = std::str::from_utf8(t).map_err(|_| X::Odd)?;
            let r: Result<f64, _> = if t[0] == b'.' { format!("0{}", s).parse() } else { s.parse() };
            V::Real(r.map_err(|_| X::Odd)?)
        }
        LK::Bool => V::Bool(t == b"true"),
        LK::Null => V::Null,
    })
}

fn expr_ops(e: &E) -> i64 {
    match e {
        E::Name(..) | E::FuncRef(..) | E::Lit(..) => 1,
        E::Index(_, i, _) => 1 + expr_ops(i),
        E::Call(_, args, _) => args.iter().map(|a| expr_ops(a)).sum(),
        E::Paren(i, _) => expr_ops(i),
        E::Unary(_, i, _) => 1 + expr_ops(i),
        E::Binary(_, l, r, _) => 1 + expr_ops(l) + expr_ops(r),
    }
}

fn stmt_ops(s: &St) -> i64 {
    match s {
        St::Set { target, value, .. } => {
            let index = match &**target {
                E::Index(_, i, _) => expr_ops(i),
                _ => 0,
            };
            1 + expr_ops(value) + index
        }
        St::Call { call, .. } => expr_ops(call),
        St::Exit { cond, .. } => 1 + expr_ops(cond),
        St::Ret { value, .. } => 1 + value.as_ref().map_or(0, |v| expr_ops(v)),
        _ => 0,
    }
}

struct Scope<'t> {
    locals: FxMap<&'t [u8], (u32, Ty)>,
    deep: u32,
}

impl<'t> Interp<'t> {
    fn name(&mut self, n: &'t [u8]) -> u32 {
        if let Some(&k) = self.names.get(n) {
            return k;
        }
        let k = self.name_of.len() as u32;
        self.names.insert(n, k);
        self.name_of.push(n);
        self.targets.push(None);
        k
    }

    fn global(&mut self, n: &'t [u8]) -> u32 {
        if let Some(&k) = self.global_ids.get(n) {
            return k;
        }
        let k = self.globals.len() as u32;
        self.global_ids.insert(n, k);
        self.globals.push(Global { value: V::Unset, array: None, ty: Ty::Other });
        k
    }

    fn target(&mut self, name: u32) -> Target {
        if let Some(t) = self.targets[name as usize] {
            return t;
        }
        let n = self.name_of[name as usize];
        let t = if let Some(&f) = self.functions.get(n) {
            Target::Function(f)
        } else if let Some((k, _)) = self.files.get(n) {
            Target::File(*k, self.native_types.get(n).copied().unwrap_or(Ty::Other))
        } else if let Some((b, arity)) = builtin(n) {
            Target::Builtin(b, arity)
        } else if let Some(&b) = self.handle_names.get(n) {
            Target::Builtin(b, if matches!(b, B::Save(_)) { 4 } else { 3 })
        } else if let Some(&t) = self.native_types.get(n) {
            Target::Inert(t)
        } else {
            Target::Missing
        };
        self.targets[name as usize] = Some(t);
        t
    }

    fn expr(&mut self, e: &'t P<'t>, sc: &mut Scope<'t>, d: u32) -> R<Node> {
        sc.deep = sc.deep.max(d);
        Ok(match &**e {
            E::Lit(k, t, _) => Node::Const(literal(*k, t)?),
            E::Name(n, _) => match sc.locals.get(&n[..]) {
                Some(&(slot, _)) => Node::Local(slot),
                None => Node::Global(self.global(n)),
            },
            E::Index(base, i, _) => {
                let E::Name(n, _) = &**base else { return Err(X::Odd) };
                let i = Box::new(self.expr(i, sc, d + 1)?);
                match sc.locals.get(&n[..]) {
                    Some(&(slot, t)) => Node::LocalIndex(slot, default(t), i),
                    None => Node::GlobalIndex(self.global(n), i),
                }
            }
            E::Call(n, args, _) => {
                let mut a = Vec::with_capacity(args.len());
                for x in args {
                    a.push(self.expr(x, sc, d + 1)?);
                }
                Node::Call(self.name(n), a.into_boxed_slice(), d + 1)
            }
            E::FuncRef(n, _) => Node::Const(V::Code(self.name(n))),
            E::Paren(i, _) => self.expr(i, sc, d)?,
            E::Unary(op, i, _) => {
                let i = self.expr(i, sc, d + 1)?;
                match op {
                    Op::Not => Node::Not(Box::new(i)),
                    Op::Sub => Node::Neg(Box::new(i)),
                    _ => i,
                }
            }
            E::Binary(op, l, r, _) => {
                let l = Box::new(self.expr(l, sc, d + 1)?);
                let r = Box::new(self.expr(r, sc, d + 1)?);
                match op {
                    Op::And => Node::And(l, r),
                    Op::Or => Node::Or(l, r),
                    op => Node::Binary(*op, l, r),
                }
            }
        })
    }

    fn block(&mut self, body: &'t [St<'t>], sc: &mut Scope<'t>, d: u32) -> R<Block> {
        let mut out = Vec::with_capacity(body.len());
        for s in body {
            let step = match s {
                St::Comment { .. } | St::Debug { .. } => continue,
                St::Set { target, value, .. } => match &**target {
                    E::Name(n, _) => {
                        let v = self.expr(value, sc, d + 2)?;
                        match sc.locals.get(&n[..]) {
                            Some(&(slot, t)) => Step::SetLocal(slot, t, v),
                            None => Step::SetGlobal(self.global(n), v),
                        }
                    }
                    E::Index(base, i, _) => {
                        let E::Name(n, _) = &**base else { return Err(X::Odd) };
                        let v = self.expr(value, sc, d + 2)?;
                        let i = self.expr(i, sc, d + 2)?;
                        match sc.locals.get(&n[..]) {
                            Some(&(slot, t)) => Step::SetLocalIndex(slot, t, i, v),
                            None => {
                                let g = self.global(n);
                                Step::SetGlobalIndex(g, self.globals[g as usize].ty, i, v)
                            }
                        }
                    }
                    _ => return Err(X::Odd),
                },
                St::Call { call, .. } => Step::Call(self.expr(call, sc, d + 2)?),
                St::If(f) => {
                    let mut branches = Vec::with_capacity(f.branches.len());
                    for (c, b) in &f.branches {
                        let cond = match c {
                            Some(c) => Some(self.expr(c, sc, d + 2)?),
                            None => None,
                        };
                        let w = c.as_ref().map_or(0, |c| expr_ops(c) + 1);
                        branches.push((cond, self.block(b, sc, d + 2)?, w));
                    }
                    Step::If(branches)
                }
                St::Loop { body, .. } => Step::Loop(self.block(body, sc, d + 2)?),
                St::Exit { cond, .. } => Step::Exit(self.expr(cond, sc, d + 2)?),
                St::Ret { value, .. } => Step::Return(match value {
                    Some(v) => Some(self.expr(v, sc, d + 2)?),
                    None => None,
                }),
            };
            out.push((step, stmt_ops(s)));
        }
        Ok(out)
    }

    fn compile(&mut self, f: &'t Func<'t>) -> R<Compiled> {
        let mut sc = Scope { locals: FxMap::default(), deep: 0 };
        let mut params = Vec::new();
        for (t, n) in &f.params {
            let t = type_of(t);
            if sc.locals.insert(n, (params.len() as u32, t)).is_some() {
                return Err(X::Odd);
            }
            params.push(t);
        }
        let mut slots = params.len();
        for l in &f.locals {
            let slot = sc.locals.get(&l.name[..]).map_or(slots as u32, |x| x.0);
            slots = slots.max(slot as usize + 1);
            sc.locals.insert(&l.name, (slot, type_of(&l.ty)));
        }
        let mut inits = Vec::new();
        for l in &f.locals {
            let slot = sc.locals[&l.name[..]].0;
            let init = match &l.init {
                Some(i) if !l.is_array => Some(self.expr(i, &mut sc, 2)?),
                _ => None,
            };
            inits.push((slot, l.is_array, type_of(&l.ty), init));
        }
        let body = self.block(&f.body, &mut sc, 3)?;
        let has_arrays = f.locals.iter().any(|l| l.is_array);
        Ok(Compiled { params, inits, slots, has_arrays, body, ret: type_of(&f.ret), frames: sc.deep + 8 })
    }

    #[inline]
    fn tick(&mut self) -> R<()> {
        self.steps += 1;
        if self.steps > self.budget {
            self.why = 1;
            return Err(X::Budget);
        }
        if self.steps & 0x3FFF == 0 && Instant::now() > self.deadline {
            self.why = 2;
            return Err(X::Budget);
        }
        Ok(())
    }

    #[inline]
    fn hold(&mut self, old: i64, new: i64) -> R<()> {
        if new != old {
            self.kept += new - old;
            if self.kept > MAX_KEPT {
                self.why = 3;
                return Err(X::Budget);
            }
        }
        Ok(())
    }

    fn call(&mut self, name: u32, base: usize, depth: u32) -> R<V> {
        let r = match self.target(name) {
            Target::Function(f) => self.run(f, base, depth),
            Target::Builtin(b, arity) if self.stack.len() - base == arity => self.native(b, base, depth),
            Target::Builtin(..) | Target::Missing => Err(X::Crash),
            Target::Inert(t) => {
                self.inert += 1;
                self.unknown.insert(name, ());
                Ok(default(t))
            }
            Target::File(k, t) => {
                self.record(name, k, base);
                Ok(default(t))
            }
        };
        self.stack.truncate(base);
        r
    }

    fn record(&mut self, name: u32, file: u32, base: usize) {
        let thread = self.frames.last().map(|f| f.name);
        let Some((_, arguments)) = self.files.get(self.name_of[name as usize]) else { return };
        for &k in arguments {
            let Some(V::Str(s)) = self.stack.get(base + k) else { continue };
            if !s.is_empty() && self.recorded.insert((file, k as u32, s.clone()), ()).is_none() {
                self.records.push(Record { file, argument: k as u32, name: s.clone(), thread });
            }
        }
    }

    fn run(&mut self, f: u32, base: usize, depth: u32) -> R<V> {
        let body = match &self.compiled[f as usize] {
            Some(c) => c.clone(),
            None => {
                let c = Rc::new(self.compile(self.funcs[f as usize])?);
                if depth + 4 * c.frames > self.limit {
                    return Err(X::Odd);
                }
                self.compiled[f as usize] = Some(c.clone());
                c
            }
        };
        if depth + body.frames > self.limit {
            return Err(X::Odd);
        }
        self.tick()?;
        let given = self.stack.len() - base;
        self.ops += 2 + given as i64;
        if given < body.params.len() {
            return Err(X::Crash);
        }
        self.stack.truncate(base + body.params.len());
        for (k, &t) in body.params.iter().enumerate() {
            if t != Ty::Other {
                let v = std::mem::replace(&mut self.stack[base + k], V::Null);
                self.stack[base + k] = coerce(t, v);
            }
        }
        self.stack.resize(base + body.slots, V::Absent);
        let caller = std::mem::replace(&mut self.base, base);
        let r = self.run_body(&body, depth);
        if body.has_arrays {
            for k in base..base + body.slots {
                if let V::Arr(a) = &self.stack[k] {
                    self.kept -= a.chars();
                }
            }
        }
        self.base = caller;
        r
    }

    fn run_body(&mut self, c: &Compiled, depth: u32) -> R<V> {
        for (slot, is_array, t, init) in &c.inits {
            let v = match init {
                _ if *is_array => V::Arr(Box::default()),
                None => V::Unset,
                Some(e) => coerce(*t, self.eval(e, depth)?),
            };
            let k = self.base + *slot as usize;
            self.stack[k] = v;
        }
        if self.exec(&c.body, depth)? == Flow::Return {
            let v = std::mem::replace(&mut self.ret, V::Null);
            return Ok(coerce(c.ret, v));
        }
        Ok(V::Null)
    }

    fn exec(&mut self, block: &Block, depth: u32) -> R<Flow> {
        for (step, w) in block {
            self.ops += w;
            match step {
                Step::SetLocal(slot, t, e) => {
                    let v = coerce(*t, self.eval(e, depth)?);
                    let k = self.base + *slot as usize;
                    if matches!(self.stack[k], V::Arr(_)) {
                        return Err(X::Odd);
                    }
                    self.stack[k] = v;
                }
                Step::SetGlobal(g, e) => {
                    let v = self.eval(e, depth)?;
                    let g = *g as usize;
                    if self.globals[g].array.is_some() || matches!(v, V::Whole(_)) {
                        return Err(X::Odd);
                    }
                    let v = coerce(self.globals[g].ty, v);
                    self.hold(chars(&self.globals[g].value), chars(&v))?;
                    self.globals[g].value = v;
                }
                Step::SetLocalIndex(slot, t, i, e) => {
                    let i = self.index(i, depth)?;
                    let k = self.base + *slot as usize;
                    match &self.stack[k] {
                        V::Arr(_) => {}
                        V::Absent | V::Whole(_) => return Err(X::Odd),
                        _ => return Err(X::Crash),
                    }
                    let v = coerce(*t, self.eval(e, depth)?);
                    let V::Arr(a) = &self.stack[k] else { return Err(X::Odd) };
                    self.hold(a.get(i).map_or(0, chars), chars(&v))?;
                    if let V::Arr(a) = &mut self.stack[k] {
                        a.set(i, v);
                    }
                }
                Step::SetGlobalIndex(g, t, i, e) => {
                    let i = self.index(i, depth)?;
                    let g = *g as usize;
                    if self.globals[g].array.is_none() {
                        return Err(X::Crash);
                    }
                    let v = coerce(*t, self.eval(e, depth)?);
                    let old = self.globals[g].array.as_ref().and_then(|a| a.get(i)).map_or(0, chars);
                    self.hold(old, chars(&v))?;
                    if let Some(a) = &mut self.globals[g].array {
                        a.set(i, v);
                    }
                }
                Step::Call(e) => {
                    self.eval(e, depth)?;
                }
                Step::If(branches) => {
                    for (cond, body, w) in branches {
                        self.ops += w;
                        let go = match cond {
                            None => true,
                            Some(c) => self.test(c, depth)?,
                        };
                        if go {
                            let r = self.exec(body, depth)?;
                            if r != Flow::Next {
                                return Ok(r);
                            }
                            break;
                        }
                    }
                }
                Step::Loop(body) => loop {
                    self.tick()?;
                    self.ops += 1;
                    match self.exec(body, depth)? {
                        Flow::Next => {}
                        Flow::Exit => break,
                        Flow::Return => return Ok(Flow::Return),
                    }
                },
                Step::Exit(c) => {
                    if self.test(c, depth)? {
                        return Ok(Flow::Exit);
                    }
                }
                Step::Return(e) => {
                    self.ret = match e {
                        None => V::Null,
                        Some(e) => self.eval(e, depth)?,
                    };
                    return Ok(Flow::Return);
                }
            }
        }
        Ok(Flow::Next)
    }

    fn test(&mut self, e: &Node, depth: u32) -> R<bool> {
        match self.eval(e, depth)? {
            V::Bool(b) => Ok(b),
            v => truthy(&v),
        }
    }

    fn index(&mut self, e: &Node, depth: u32) -> R<i32> {
        match self.eval(e, depth)? {
            V::Int(i) if (0..MAX_ARRAY).contains(&i) => Ok(i),
            V::Bool(_) => Err(X::Odd),
            _ => Err(X::Crash),
        }
    }

    fn eval(&mut self, e: &Node, depth: u32) -> R<V> {
        match e {
            Node::Const(v) => Ok(v.clone()),
            Node::Local(slot) => match &self.stack[self.base + *slot as usize] {
                V::Unset => Err(X::Crash),
                V::Absent | V::Arr(_) => Err(X::Odd),
                v => Ok(v.clone()),
            },
            Node::Global(k) => {
                let g = &self.globals[*k as usize];
                match &g.value {
                    _ if g.array.is_some() => Ok(V::Whole(*k)),
                    V::Unset => {
                        self.unset = Some(*k);
                        Err(X::Crash)
                    }
                    v => Ok(v.clone()),
                }
            }
            Node::LocalIndex(slot, d, i) => {
                let i = self.index(i, depth)?;
                match &self.stack[self.base + *slot as usize] {
                    V::Arr(a) => Ok(a.get(i).unwrap_or(d).clone()),
                    _ => Err(X::Odd),
                }
            }
            Node::GlobalIndex(g, i) => {
                let i = self.index(i, depth)?;
                let g = &self.globals[*g as usize];
                match &g.array {
                    Some(a) => Ok(a.get(i).cloned().unwrap_or_else(|| default(g.ty))),
                    None => Err(X::Crash),
                }
            }
            Node::Call(name, args, frames) => {
                let base = self.stack.len();
                for a in args.iter() {
                    match self.eval(a, depth) {
                        Ok(v) => self.stack.push(v),
                        Err(x) => {
                            self.stack.truncate(base);
                            return Err(x);
                        }
                    }
                }
                self.call(*name, base, depth + frames)
            }
            Node::Not(i) => Ok(V::Bool(!self.test(i, depth)?)),
            Node::Neg(i) => match self.eval(i, depth)? {
                V::Int(v) => Ok(V::Int(v.wrapping_neg())),
                V::Real(v) => Ok(V::Real(-v)),
                _ => Err(X::Crash),
            },
            Node::And(l, r) => Ok(V::Bool(self.test(l, depth)? && self.test(r, depth)?)),
            Node::Or(l, r) => Ok(V::Bool(self.test(l, depth)? || self.test(r, depth)?)),
            Node::Binary(op, l, r) => {
                let a = self.eval(l, depth)?;
                let b = self.eval(r, depth)?;
                binary(*op, a, b)
            }
        }
    }

    fn close(&mut self, start: i64, children: i64, name: u32) {
        let own = self.ops - start - children;
        match self.costs.get_mut(&name) {
            Some(c) => *c = own.max(*c),
            None if own > -1 => {
                self.costs.insert(name, own);
                self.cost_order.push(name);
            }
            None => {}
        }
    }

    fn thread(&mut self, name: u32, depth: u32) -> R<V> {
        self.frames.push(Frame { start: self.ops, children: 0, name });
        let base = self.stack.len();
        let r = self.call(name, base, depth + 4);
        let f = self.frames.pop().ok_or(X::Odd)?;
        let r = match r {
            Err(X::Crash) => {
                self.unset = None;
                if self.crashes < 200 {
                    self.crashes += 1;
                }
                Ok(V::Null)
            }
            Err(X::Budget) => {
                if !self.stopped.contains(&name) {
                    self.stopped.push(name);
                }
                Err(X::Budget)
            }
            r => r,
        };
        if !self.stopped.contains(&name) {
            self.close(f.start, f.children, name);
        }
        let spent = self.ops - f.start;
        if let Some(p) = self.frames.last_mut() {
            p.children += spent;
        }
        r
    }

    fn evaluate(&mut self, t: &Handle, depth: u32) -> R<bool> {
        let Data::Trigger { conditions, .. } = &t.data else { return Err(X::Odd) };
        let list = conditions.borrow().clone();
        let mut ok = true;
        for c in list {
            let v = self.thread(c, depth)?;
            ok = truthy(&v)? && ok;
        }
        Ok(ok)
    }

    fn execute(&mut self, t: &Handle, depth: u32) -> R<()> {
        let Data::Trigger { actions, .. } = &t.data else { return Err(X::Odd) };
        let list = actions.borrow().clone();
        for c in list {
            self.thread(c, depth)?;
        }
        Ok(())
    }

    fn fire(&mut self, x: V) -> R<()> {
        match x {
            V::Code(c) => {
                self.thread(c, 4)?;
            }
            V::H(t) => {
                if self.evaluate(&t, 4)? {
                    self.execute(&t, 4)?;
                }
            }
            _ => return Err(X::Odd),
        }
        Ok(())
    }

    fn rounds(&mut self) -> R<()> {
        for _ in 0..4 {
            let pending = std::mem::take(&mut self.timers);
            if pending.is_empty() {
                break;
            }
            for x in pending {
                self.fire(x)?;
            }
        }
        Ok(())
    }

    fn init_globals(&mut self, trees: &'t [&'t Script<'static>]) -> R<()> {
        for t in trees {
            for item in &t.items {
                let Item::Globals(b) = item else { continue };
                for d in &b.decls {
                    let g = self.global(&d.name) as usize;
                    let ty = type_of(&d.ty);
                    self.globals[g].ty = ty;
                    if d.is_array {
                        self.globals[g].array = Some(Arr::default());
                        self.globals[g].value = V::Unset;
                        continue;
                    }
                    let v = match &d.init {
                        None => V::Unset,
                        Some(e) => {
                            let mut sc = Scope { locals: FxMap::default(), deep: 0 };
                            let n = self.expr(e, &mut sc, 4)?;
                            if 4 * sc.deep + 40 > self.limit {
                                return Err(X::Odd);
                            }
                            match self.eval(&n, 4) {
                                Ok(v) => coerce(ty, v),
                                Err(X::Crash) => {
                                    self.unset = None;
                                    self.crashes += 1;
                                    V::Unset
                                }
                                Err(x) => return Err(x),
                            }
                        }
                    };
                    self.globals[g].array = None;
                    self.globals[g].value = v;
                }
            }
        }
        Ok(())
    }

    fn whole(&mut self, trees: &'t [&'t Script<'static>]) -> R<()> {
        self.init_globals(trees)?;
        for n in [&b"config"[..], b"main"] {
            if self.functions.contains_key(n) {
                let k = self.name(n);
                self.thread(k, 4)?;
            }
        }
        self.rounds()?;
        let mut pending = std::mem::take(&mut self.early_timers);
        pending.sort_by(|a, b| a.0.total_cmp(&b.0));
        for (_t, x) in pending {
            self.fire(x)?;
        }
        self.rounds()
    }

    fn evaluate_alone(&mut self, e: &Node, seconds: f64) -> R<V> {
        let saved = (self.budget, self.steps);
        self.deadline = Instant::now() + Duration::from_secs_f64(seconds.min(10.0));
        (self.budget, self.steps, self.unset) = (500000, 0, None);
        let base = self.stack.len();
        let r = self.eval(e, 8);
        self.stack.truncate(base);
        (self.budget, self.steps) = saved;
        match r {
            Ok(V::Unset) => Err(X::Crash),
            r => r,
        }
    }

    fn text_of(&mut self, e: &Node, seconds: f64, trees: &'t [&'t Script<'static>]) -> R<Option<Text>> {
        let mut tried = Vec::new();
        for round in 0..4 {
            let before = self.inert;
            match self.evaluate_alone(e, seconds) {
                Ok(v) => {
                    return Ok(match v {
                        V::Str(s) if self.inert == before => Some(s),
                        _ => None,
                    })
                }
                Err(X::Odd) => return Err(X::Odd),
                Err(X::Budget) => return Ok(None),
                Err(X::Crash) => {}
            }
            let Some(g) = self.unset else { return Ok(None) };
            if round == 3 || tried.contains(&g) {
                return Ok(None);
            }
            tried.push(g);
            let writers = self.writers(g, trees);
            if writers.is_empty() {
                return Ok(None);
            }
            let saved = (self.budget, self.steps);
            (self.budget, self.steps) = (300000, 0);
            self.deadline = Instant::now() + Duration::from_secs_f64(seconds.min(10.0));
            for w in writers {
                match self.thread(w, 8) {
                    Ok(_) => {}
                    Err(X::Budget) => break,
                    Err(x) => return Err(x),
                }
            }
            (self.budget, self.steps) = saved;
        }
        Ok(None)
    }

    fn writers(&mut self, g: u32, trees: &'t [&'t Script<'static>]) -> Vec<u32> {
        fn sets(body: &[St], name: &[u8]) -> bool {
            body.iter().any(|s| stmt_sets(s, name))
        }
        fn stmt_sets(s: &St, name: &[u8]) -> bool {
            match s {
                St::Set { target, .. } => match &**target {
                    E::Name(n, _) => &n[..] == name,
                    E::Index(b, _, _) => matches!(&**b, E::Name(n, _) if &n[..] == name),
                    _ => false,
                },
                St::If(f) => f.branches.iter().any(|(_, b)| sets(b, name)),
                St::Loop { body, .. } => sets(body, name),
                St::Debug { stmt, .. } => stmt_sets(stmt, name),
                _ => false,
            }
        }
        let Some(name) = self.global_ids.iter().find(|(_, &k)| k == g).map(|(n, _)| *n) else { return Vec::new() };
        let mut out = Vec::new();
        for t in trees {
            for item in &t.items {
                let Item::Func(f) = item else { continue };
                if !f.is_native && f.params.is_empty() && sets(&f.body, name) {
                    let k = self.name(&f.name);
                    if !out.contains(&k) {
                        out.push(k);
                    }
                }
            }
        }
        out
    }

    fn player(&mut self, i: i32) -> V {
        if !(0..=27).contains(&i) {
            return V::Null;
        }
        let p = self.players[i as usize]
            .get_or_insert_with(|| Rc::new(Handle { id: Cell::new(0), data: Data::Player(i) }));
        V::H(p.clone())
    }

    fn timer(&mut self, timeout: &V, periodic: &V, x: V) -> R<()> {
        let t = match timeout {
            V::Null => 0.0,
            V::Str(_) | V::Whole(_) => return Err(X::Odd),
            v => real_of(v)?,
        };
        if t.is_nan() {
            return Err(X::Odd);
        }
        if t <= 0.0 && !truthy(periodic)? {
            self.timers.push(x);
        } else if 0.0 < t && t <= self.early {
            self.early_timers.push((t, x));
        }
        Ok(())
    }

    fn native(&mut self, b: B, base: usize, depth: u32) -> R<V> {
        let arg = |it: &Self, k: usize| -> V { it.stack[base + k].clone() };
        let a = if self.stack.len() > base { arg(self, 0) } else { V::Null };
        let table = |v: &V| -> R<Option<Rc<Handle>>> {
            match v {
                V::H(h) if matches!(h.data, Data::Table(_)) => Ok(Some(h.clone())),
                V::H(_) => Err(X::Odd),
                _ => Ok(None),
            }
        };
        let key = |v: V| -> R<i32> {
            match v {
                V::Int(i) => Ok(i),
                _ => Err(X::Odd),
            }
        };
        Ok(match b {
            B::StringLength => match &a {
                V::Null => V::Int(0),
                V::Str(s) => V::Int(s.len() as i32),
                V::Whole(_) => return Err(X::Odd),
                _ => return Err(X::Crash),
            },
            B::SubString => {
                let s = match a {
                    V::Null => return Ok(V::Null),
                    V::Str(s) => s,
                    _ => return Err(X::Odd),
                };
                let from = int_of(&arg(self, 1))?.max(0) as usize;
                let to = (int_of(&arg(self, 2))? as i64).min(s.len() as i64);
                if to > from as i64 {
                    string(s[from..to as usize].to_vec())
                } else {
                    string(Vec::new())
                }
            }
            B::StringCase => match &a {
                V::Null => V::Null,
                V::Str(s) => {
                    string(if truthy(&arg(self, 1))? { s.to_ascii_uppercase() } else { s.to_ascii_lowercase() })
                }
                _ => return Err(X::Odd),
            },
            B::S2I => match &a {
                V::Null => V::Int(0),
                V::Str(s) => V::Int(to_int(s)?),
                _ => return Err(X::Crash),
            },
            B::S2R => match &a {
                V::Null => V::Real(0.0),
                V::Str(s) => V::Real(to_real(s)?),
                _ => return Err(X::Crash),
            },
            B::I2S => match &a {
                V::Int(i) => string(i.to_string().into_bytes()),
                V::Null => string(b"None".to_vec()),
                V::Str(_) => a,
                V::Bool(b) => string(if *b { b"True".to_vec() } else { b"False".to_vec() }),
                V::Real(r) if *r == 0.0 || (1e-3..1e15).contains(&r.abs()) => string(format!("{:?}", r).into_bytes()),
                _ => return Err(X::Odd),
            },
            B::R2S => string(fixed(real_of(&a)?, 3).into_bytes()),
            B::R2SW => {
                let (w, p) = (int_of(&arg(self, 1))?, int_of(&arg(self, 2))?);
                if w > MAX_STRING as i32 || p > 4096 {
                    return Err(X::Crash);
                }
                let s = fixed(real_of(&a)?, p.max(0) as usize);
                let w = w.max(0) as usize;
                let mut out = vec![b' '; w.saturating_sub(s.len())];
                out.extend_from_slice(s.as_bytes());
                string(out)
            }
            B::I2R => match &a {
                V::Str(_) => return Err(X::Odd),
                _ => V::Real(real_of(&a)?),
            },
            B::R2I => {
                let r = real_of(&a)?;
                V::Int(if r.is_finite() { (r.trunc() % 4294967296.0) as i64 as i32 } else { 0 })
            }
            B::StringHash => match &a {
                V::Null => V::Int(string_hash(b"")),
                V::Str(s) => V::Int(string_hash(s)),
                _ => return Err(X::Odd),
            },
            B::GetHandleId => match &a {
                V::Null => V::Int(0),
                V::H(h) => {
                    if h.id.get() == 0 {
                        h.id.set(0x100000 + self.handle_ids);
                        self.handle_ids += 1;
                    }
                    V::Int(h.id.get())
                }
                _ => return Err(X::Odd),
            },
            B::Player => match a {
                V::Int(i) => self.player(i),
                V::Bool(_) => return Err(X::Odd),
                _ => V::Null,
            },
            B::GetLocalPlayer => self.player(0),
            B::GetPlayerId => match &a {
                V::H(h) => V::Int(if let Data::Player(i) = h.data { i } else { -1 }),
                _ => V::Int(-1),
            },
            B::GetEnumPlayer => self.enum_player.clone(),
            B::GetTriggerPlayer => V::Null,
            B::CreateForce => handle(Data::Force(RefCell::default())),
            B::ForceAddPlayer | B::ForceRemovePlayer | B::IsPlayerInForce => {
                let asks = b == B::IsPlayerInForce;
                let (force, p) = if asks { (arg(self, 1), a) } else { (a, arg(self, 1)) };
                let (force, p) = match (force, p) {
                    (V::Null, _) => return Ok(if asks { V::Bool(false) } else { V::Null }),
                    (V::H(f), V::Null) if matches!(f.data, Data::Force(_)) => {
                        return Ok(if asks { V::Bool(false) } else { V::Null })
                    }
                    (V::H(f), V::H(p)) => (f, p),
                    _ => return Err(X::Odd),
                };
                let Data::Force(list) = &force.data else { return Err(X::Odd) };
                let mut list = list.borrow_mut();
                let at = list.iter().position(|x| Rc::ptr_eq(x, &p));
                match (b, at) {
                    (B::IsPlayerInForce, at) => return Ok(V::Bool(at.is_some())),
                    (B::ForceAddPlayer, None) => list.push(p),
                    (B::ForceRemovePlayer, Some(k)) => {
                        list.remove(k);
                    }
                    _ => {}
                }
                V::Null
            }
            B::ForceClear => {
                match &a {
                    V::Null => {}
                    V::H(f) => match &f.data {
                        Data::Force(l) => l.borrow_mut().clear(),
                        _ => return Err(X::Odd),
                    },
                    _ => return Err(X::Odd),
                }
                V::Null
            }
            B::ForForce => {
                let V::Code(code) = arg(self, 1) else { return Ok(V::Null) };
                let force = match a {
                    V::Null => return Ok(V::Null),
                    V::H(f) => f,
                    _ => return Err(X::Odd),
                };
                let Data::Force(list) = &force.data else { return Err(X::Odd) };
                let list = list.borrow().clone();
                let saved = self.enum_player.clone();
                for p in list {
                    self.enum_player = V::H(p);
                    self.thread(code, depth + 1)?;
                }
                self.enum_player = saved;
                V::Null
            }
            B::Count(n) => V::Int(n),
            B::Sleep => {
                if let Some(f) = self.frames.last() {
                    let (start, children, name) = (f.start, f.children, f.name);
                    self.close(start, children, name);
                    let ops = self.ops;
                    if let Some(f) = self.frames.last_mut() {
                        f.start = ops;
                        f.children = 0;
                    }
                }
                V::Null
            }
            B::InitHashtable => handle(Data::Table(RefCell::default())),
            B::FlushChild => {
                if let Some(h) = table(&a)? {
                    let p = key(arg(self, 1))?;
                    if let Data::Table(t) = &h.data {
                        if let Some(child) = t.borrow_mut().remove(&p) {
                            self.kept -= child.values().map(chars).sum::<i64>();
                        }
                    }
                }
                V::Null
            }
            B::FlushParent => {
                if let Some(h) = table(&a)? {
                    if let Data::Table(t) = &h.data {
                        let all = std::mem::take(&mut *t.borrow_mut());
                        self.kept -= all.values().flat_map(|c| c.values()).map(chars).sum::<i64>();
                    }
                }
                V::Null
            }
            B::Save(k) => {
                if let Some(h) = table(&a)? {
                    let (p, c, v) = (key(arg(self, 1))?, key(arg(self, 2))?, arg(self, 3));
                    if let Data::Table(t) = &h.data {
                        let new = chars(&v);
                        let old = t.borrow_mut().entry(p).or_default().insert((k, c), v);
                        if k == 3 {
                            self.hold(old.as_ref().map_or(0, chars), new)?;
                        }
                    }
                }
                V::Null
            }
            B::Load(k) => {
                let none = match k {
                    0 => V::Int(0),
                    1 => V::Real(0.0),
                    2 => V::Bool(false),
                    _ => V::Null,
                };
                let Some(h) = table(&a)? else { return Ok(none) };
                let (p, c) = (key(arg(self, 1))?, key(arg(self, 2))?);
                let Data::Table(t) = &h.data else { return Err(X::Odd) };
                let v = t.borrow().get(&p).and_then(|m| m.get(&(k, c))).cloned();
                v.unwrap_or(none)
            }
            B::Have(k) => {
                let Some(h) = table(&a)? else { return Ok(V::Bool(false)) };
                let (p, c) = (key(arg(self, 1))?, key(arg(self, 2))?);
                let Data::Table(t) = &h.data else { return Err(X::Odd) };
                let have = t.borrow().get(&p).map_or(false, |m| m.contains_key(&(k, c)));
                V::Bool(have)
            }
            B::Remove(k) => {
                let Some(h) = table(&a)? else { return Ok(V::Null) };
                let (p, c) = (key(arg(self, 1))?, key(arg(self, 2))?);
                let Data::Table(t) = &h.data else { return Err(X::Odd) };
                let old = t.borrow_mut().get_mut(&p).and_then(|m| m.remove(&(k, c)));
                self.hold(old.as_ref().map_or(0, chars), 0)?;
                V::Null
            }
            B::CreateTrigger => handle(Data::Trigger { conditions: RefCell::default(), actions: RefCell::default() }),
            B::Condition => match a {
                V::Code(c) => handle(Data::Boolexpr(c)),
                _ => V::Null,
            },
            B::AddCondition => match (&a, &arg(self, 1)) {
                (V::Null, _) | (_, V::Null) => V::Null,
                (V::H(t), V::H(be)) => {
                    let (Data::Trigger { conditions, .. }, Data::Boolexpr(c)) = (&t.data, &be.data) else {
                        return Err(X::Odd);
                    };
                    conditions.borrow_mut().push(*c);
                    handle(Data::Other)
                }
                _ => return Err(X::Odd),
            },
            B::AddAction => {
                match (&a, arg(self, 1)) {
                    (V::Null, _) => {}
                    (V::H(t), V::Code(c)) => {
                        let Data::Trigger { actions, .. } = &t.data else { return Err(X::Odd) };
                        actions.borrow_mut().push(c);
                    }
                    (_, V::Code(_)) => return Err(X::Odd),
                    _ => {}
                }
                V::Null
            }
            B::Evaluate => match a {
                V::Null => V::Bool(false),
                V::H(t) => V::Bool(self.evaluate(&t, depth + 1)?),
                _ => return Err(X::Odd),
            },
            B::Execute => {
                match a {
                    V::Null => {}
                    V::H(t) => self.execute(&t, depth + 1)?,
                    _ => return Err(X::Odd),
                }
                V::Null
            }
            B::ExecuteFunc => {
                if matches!(a, V::Whole(_)) {
                    return Err(X::Odd);
                }
                if let V::Str(s) = &a {
                    if let Some((&n, &f)) = self.functions.get_key_value(&s[..]) {
                        if self.funcs[f as usize].params.is_empty() {
                            let k = self.name(n);
                            self.thread(k, depth + 1)?;
                        }
                    }
                }
                V::Null
            }
            B::ChatEvent => {
                if !matches!(arg(self, 1), V::Null | V::H(_)) || !matches!(arg(self, 2), V::Null | V::Str(_)) {
                    return Err(X::Odd);
                }
                handle(Data::Other)
            }
            B::TimerStart => {
                if let c @ V::Code(_) = arg(self, 3) {
                    self.timer(&arg(self, 1), &arg(self, 2), c)?;
                }
                V::Null
            }
            B::TimerEvent => {
                match &a {
                    V::Null => {}
                    V::H(h) if matches!(h.data, Data::Trigger { .. }) => {
                        self.timer(&arg(self, 1), &arg(self, 2), a.clone())?
                    }
                    _ => return Err(X::Odd),
                }
                handle(Data::Other)
            }
            B::RandomInt => {
                let (x, y) = (int_of(&a)?, int_of(&arg(self, 1))?);
                V::Int(self.random.int(x.min(y), x.max(y)))
            }
            B::RandomReal => {
                let (x, y) = (real_of(&a)?, real_of(&arg(self, 1))?);
                if x.is_nan() || y.is_nan() {
                    return Err(X::Odd);
                }
                let (lo, hi) = (x.min(y), x.max(y));
                V::Real(lo + (hi - lo) * self.random.real())
            }
            B::Sqrt => {
                let r = real_of(&a)?;
                V::Real(if r > 0.0 { r.sqrt() } else { 0.0 })
            }
            B::Pow => {
                let y = arg(self, 1);
                if matches!(a, V::Str(_)) || matches!(y, V::Str(_)) {
                    return Err(X::Odd);
                }
                let (x, y) = (real_of(&a)?, real_of(&y)?);
                let whole = y.is_finite() && y.fract() == 0.0;
                if (x == 0.0 && y < 0.0) || (x < 0.0 && !whole) {
                    return Ok(V::Real(0.0));
                }
                let r = x.powf(y);
                V::Real(if r.is_infinite() && x.is_finite() && y.is_finite() { 0.0 } else { r })
            }
            B::Sin => math(&a, f64::sin)?,
            B::Cos => math(&a, f64::cos)?,
            B::Tan => math(&a, f64::tan)?,
            B::Asin | B::Acos => {
                let r = real_of(&a)?;
                let r = if r < 1.0 { r } else { 1.0 };
                let r = if r > -1.0 { r } else { -1.0 };
                V::Real(if b == B::Asin { r.asin() } else { r.acos() })
            }
            B::Atan => V::Real(real_of(&a)?.atan()),
            B::Atan2 => V::Real(real_of(&a)?.atan2(real_of(&arg(self, 1))?)),
            B::Deg2Rad => V::Real(real_of(&a)? * (std::f64::consts::PI / 180.0)),
            B::Rad2Deg => V::Real(real_of(&a)? * (180.0 / std::f64::consts::PI)),
            B::BitAnd => V::Int(int_of(&a)? & int_of(&arg(self, 1))?),
            B::BitOr => V::Int(int_of(&a)? | int_of(&arg(self, 1))?),
            B::BitXor => V::Int(int_of(&a)? ^ int_of(&arg(self, 1))?),
        })
    }
}

fn texts(data: &[u8]) -> Option<Vec<&[u8]>> {
    let mut out = Vec::new();
    let mut rest = data;
    while !rest.is_empty() {
        let n = u32::from_le_bytes(rest.get(..4)?.try_into().ok()?) as usize;
        out.push(rest.get(4..4 + n)?);
        rest = &rest[4 + n..];
    }
    Some(out)
}

fn interpreter<'t>(
    handles: &[u8],
    trees: &'t [&'t Script<'static>],
    budget: i64,
    seconds: f64,
    early: f64,
    limit: u32,
) -> Interp<'t> {
    let mut it = Interp {
        names: FxMap::default(),
        name_of: Vec::new(),
        targets: Vec::new(),
        functions: FxMap::default(),
        funcs: Vec::new(),
        compiled: Vec::new(),
        native_types: FxMap::default(),
        handle_names: FxMap::default(),
        global_ids: FxMap::default(),
        globals: Vec::new(),
        stack: Vec::with_capacity(4096),
        base: 0,
        ret: V::Null,
        budget,
        deadline: Instant::now() + Duration::from_secs_f64(seconds.min(1e6)),
        steps: 0,
        ops: 0,
        kept: 0,
        frames: Vec::new(),
        cost_order: Vec::new(),
        costs: FxMap::default(),
        stopped: Vec::new(),
        crashes: 0,
        early,
        early_timers: Vec::new(),
        timers: Vec::new(),
        handle_ids: 0,
        players: vec![None; 28],
        enum_player: V::Null,
        random: Twister::zero(),
        limit,
        why: 0,
        unset: None,
        inert: 0,
        unknown: FxMap::default(),
        files: FxMap::default(),
        records: Vec::new(),
        recorded: FxMap::default(),
    };
    for n in handles.split(|&c| c == b'\n').filter(|n| !n.is_empty()) {
        it.handle_names.insert(n.to_vec(), if n.starts_with(b"Save") { B::Save(4) } else { B::Load(4) });
    }
    for t in trees {
        for item in &t.items {
            let Item::Func(f) = item else { continue };
            if f.is_native {
                it.native_types.insert(&f.name, type_of(&f.ret));
            } else {
                it.functions.insert(&f.name, it.funcs.len() as u32);
                it.funcs.push(f);
                it.compiled.push(None);
            }
        }
    }
    it
}

fn limits(data: &[u8], budget: i64, seconds: f64, early: f64, limit: u32) -> Result<Vec<u8>, i32> {
    let parts = texts(data).ok_or(3)?;
    if parts.len() < 2 || !seconds.is_finite() || seconds < 0.0 {
        return Err(3);
    }
    let mut cached: Vec<Arc<CachedTree>> = Vec::new();
    for t in &parts[1..] {
        cached.push(parse_cached(t).map_err(|_| 1)?);
    }
    let trees: Vec<&Script<'static>> = cached.iter().map(|c| c.script()).collect();
    let mut it = interpreter(parts[0], &trees, budget, seconds, early, limit);
    let complete = match it.whole(&trees) {
        Ok(()) => true,
        Err(X::Budget) => false,
        Err(_) => return Err(1),
    };
    let mut out = format!("r\t{}\t{}\t{}\t{}\n", complete as i32, it.steps, it.ops, it.crashes).into_bytes();
    for n in &it.cost_order {
        out.extend_from_slice(format!("c\t{}\t", it.costs[n]).as_bytes());
        out.extend_from_slice(it.name_of[*n as usize]);
        out.push(b'\n');
    }
    for n in &it.stopped {
        out.extend_from_slice(b"s\t0\t");
        out.extend_from_slice(it.name_of[*n as usize]);
        out.push(b'\n');
    }
    Ok(out)
}

#[no_mangle]
pub extern "C" fn jass_thread_costs(
    data: *const u8,
    len: usize,
    budget: i64,
    seconds: f64,
    early: f64,
    limit: u32,
    out: *mut *mut u8,
    out_len: *mut usize,
) -> i32 {
    if (data.is_null() && len > 0) || out.is_null() || out_len.is_null() {
        return 3;
    }
    let d = input(data, len);
    match on_big_stack(move || limits(&d, budget, seconds, early, limit)) {
        Ok(b) => {
            give(b, out, out_len);
            0
        }
        Err(c) => c,
    }
}

fn put(out: &mut Vec<u8>, b: &[u8]) {
    out.extend_from_slice(&(b.len() as u32).to_le_bytes());
    out.extend_from_slice(b);
}

fn as_functions(expressions: &[&[u8]]) -> Vec<u8> {
    let mut out = Vec::new();
    for (k, e) in expressions.iter().enumerate() {
        out.extend_from_slice(format!("function e{} takes nothing returns string\nreturn ", k).as_bytes());
        out.extend_from_slice(e);
        out.extend_from_slice(b"\nendfunction\n");
    }
    out
}

struct Limits {
    budget: i64,
    seconds: f64,
    early: f64,
    limit: u32,
    total: f64,
}

fn file_names(data: &[u8], l: &Limits) -> Result<Vec<u8>, i32> {
    let begun = Instant::now();
    let parts = texts(data).ok_or(3)?;
    let finite = |x: f64| x.is_finite() && x >= 0.0;
    if parts.len() < 4 || !finite(l.seconds) || !finite(l.total) {
        return Err(3);
    }
    let expressions = texts(parts[2]).ok_or(3)?;
    let asked = as_functions(&expressions);
    let asked = parse(&asked).map_err(|_| 1)?;
    let returned: Vec<&P> = asked
        .items
        .iter()
        .filter_map(|i| match i {
            Item::Func(f) => match &f.body[..] {
                [St::Ret { value: Some(v), .. }] if f.locals.is_empty() => Some(v),
                _ => None,
            },
            _ => None,
        })
        .collect();
    if returned.len() != expressions.len() || asked.items.len() != expressions.len() {
        return Err(1);
    }
    let mut cached: Vec<Arc<CachedTree>> = Vec::new();
    for t in &parts[3..] {
        cached.push(parse_cached(t).map_err(|_| 1)?);
    }
    let trees: Vec<&Script<'static>> = cached.iter().map(|c| c.script()).collect();
    let mut it = interpreter(parts[0], &trees, l.budget, l.seconds, l.early, l.limit);
    let mut kept = Vec::new();
    for n in it.native_types.keys().copied() {
        let what = match n {
            n if !n.ends_with(b"Handle") || builtin(n).is_some() || it.handle_names.contains_key(n) => continue,
            n if n.starts_with(b"Save") => B::Save(4),
            n if n.starts_with(b"Load") => B::Load(4),
            _ => continue,
        };
        kept.push((n.to_vec(), what));
    }
    kept.sort_by(|a, b| a.0.cmp(&b.0));
    let mut file_names = Vec::new();
    for line in parts[1].split(|&c| c == b'\n').filter(|x| !x.is_empty()) {
        let tab = line.iter().position(|&c| c == b'\t').ok_or(3)?;
        let arguments = line[tab + 1..]
            .split(|&c| c == b',')
            .map(|x| std::str::from_utf8(x).ok().and_then(|x| x.parse().ok()))
            .collect::<Option<Vec<usize>>>()
            .ok_or(3)?;
        it.files.insert(&line[..tab], (file_names.len() as u32, arguments));
        file_names.push(&line[..tab]);
    }
    it.handle_names.extend(kept.iter().cloned());
    let stopped = match it.whole(&trees) {
        Ok(()) => 0,
        Err(X::Budget) if it.why != 3 => it.why,
        Err(_) => return Err(1),
    };
    let mut out = Vec::new();
    put(
        &mut out,
        format!("{}\t{}\t{}\t{}\t{}", stopped, it.steps, it.crashes, it.unknown.len(), it.records.len()).as_bytes(),
    );
    put(&mut out, &kept.iter().map(|x| &x.0[..]).collect::<Vec<_>>().join(&b'\n'));
    for r in std::mem::take(&mut it.records) {
        let thread = r.thread.map_or(&b""[..], |k| it.name_of[k as usize]);
        put(&mut out, &[file_names[r.file as usize], b"\t", r.argument.to_string().as_bytes(), b"\t", thread].concat());
        put(&mut out, &r.name);
    }
    it.files.clear();
    it.targets.iter_mut().for_each(|t| *t = None);
    for e in returned {
        if begun.elapsed().as_secs_f64() > l.total {
            put(&mut out, b"-");
            continue;
        }
        let mut sc = Scope { locals: FxMap::default(), deep: 0 };
        let node = it.expr(e, &mut sc, 8).map_err(|_| 1)?;
        if 4 * sc.deep + 40 > it.limit {
            return Err(1);
        }
        let v = it.text_of(&node, l.seconds, &trees).map_err(|_| 1)?;
        if it.kept > MAX_KEPT {
            return Err(1);
        }
        put(&mut out, &v.map_or(Vec::new(), |s| [b"=", &s[..]].concat()));
    }
    Ok(out)
}

#[no_mangle]
pub extern "C" fn jass_file_names(
    data: *const u8,
    len: usize,
    budget: i64,
    seconds: f64,
    early: f64,
    total: f64,
    limit: u32,
    out: *mut *mut u8,
    out_len: *mut usize,
) -> i32 {
    if (data.is_null() && len > 0) || out.is_null() || out_len.is_null() {
        return 3;
    }
    let d = input(data, len);
    match on_big_stack(move || file_names(&d, &Limits { budget, seconds, early, limit, total })) {
        Ok(b) => {
            give(b, out, out_len);
            0
        }
        Err(c) => c,
    }
}
