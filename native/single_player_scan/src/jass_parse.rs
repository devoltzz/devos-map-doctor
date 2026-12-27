#![allow(dead_code)]
// The JASS parser and tree of single_player._jass_ir in Rust.
use std::cell::Cell;
use std::collections::{HashMap, HashSet};
use std::hash::{BuildHasherDefault, Hasher};
use std::sync::Arc;

#[derive(Default, Clone, Copy)]
pub struct FxHasher(u64);
const SEED: u64 = 0x51_7c_c1_b7_27_22_0a_95;

impl FxHasher {
    #[inline]
    fn add(&mut self, w: u64) {
        self.0 = (self.0.rotate_left(5) ^ w).wrapping_mul(SEED);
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
        self.add(i as u64)
    }
    #[inline]
    fn write_usize(&mut self, i: usize) {
        self.add(i as u64)
    }
    #[inline]
    fn finish(&self) -> u64 {
        self.0
    }
}

type Fx = BuildHasherDefault<FxHasher>;
type FxMap<K, V> = HashMap<K, V, Fx>;
type FxSet<K> = HashSet<K, Fx>;

const DEEP: u32 = 3000;

thread_local! {
    static DEPTH: Cell<u32> = const { Cell::new(0) };
    static REFUSE: Cell<bool> = const { Cell::new(false) };
}

struct Guard;

impl Guard {
    #[inline]
    fn enter() -> Guard {
        DEPTH.with(|d| {
            let v = d.get() + 1;
            d.set(v);
            if v > DEEP {
                REFUSE.with(|r| r.set(true));
            }
        });
        Guard
    }
}

impl Drop for Guard {
    #[inline]
    fn drop(&mut self) {
        DEPTH.with(|d| d.set(d.get() - 1));
    }
}

#[inline]
fn refused() -> bool {
    REFUSE.with(|r| r.get())
}

fn refuse() {
    REFUSE.with(|r| r.set(true));
}

fn reset_refusal() {
    REFUSE.with(|r| r.set(false));
    DEPTH.with(|d| d.set(0));
}

#[derive(Clone)]
pub enum S<'a> {
    B(&'a [u8]),
    O(Arc<[u8]>),
}

impl<'a> std::ops::Deref for S<'a> {
    type Target = [u8];
    #[inline]
    fn deref(&self) -> &[u8] {
        match self {
            S::B(b) => b,
            S::O(o) => o,
        }
    }
}

fn owned(v: Vec<u8>) -> S<'static> {
    S::O(Arc::from(v))
}

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Op {
    And,
    Or,
    Eq,
    Ne,
    Lt,
    Le,
    Gt,
    Ge,
    Add,
    Sub,
    Mul,
    Div,
    Not,
}

impl Op {
    fn prec(self) -> u32 {
        match self {
            Op::And => 1,
            Op::Or => 2,
            Op::Eq | Op::Ne => 3,
            Op::Lt | Op::Le | Op::Gt | Op::Ge => 4,
            Op::Add | Op::Sub => 5,
            Op::Mul | Op::Div => 6,
            Op::Not => 0,
        }
    }
    fn text(self) -> &'static [u8] {
        match self {
            Op::And => b"and",
            Op::Or => b"or",
            Op::Eq => b"==",
            Op::Ne => b"!=",
            Op::Lt => b"<",
            Op::Le => b"<=",
            Op::Gt => b">",
            Op::Ge => b">=",
            Op::Add => b"+",
            Op::Sub => b"-",
            Op::Mul => b"*",
            Op::Div => b"/",
            Op::Not => b"not",
        }
    }
    fn code(self) -> i32 {
        self as i32
    }
}

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum LK {
    Integer,
    Real,
    Str,
    Raw,
    Bool,
    Null,
}

pub type P<'a> = Arc<E<'a>>;

pub enum E<'a> {
    Name(S<'a>, u32),
    Index(P<'a>, P<'a>, u32),
    Call(S<'a>, Vec<P<'a>>, u32),
    FuncRef(S<'a>, u32),
    Lit(LK, S<'a>, u32),
    Unary(Op, P<'a>, u32),
    Binary(Op, P<'a>, P<'a>, u32),
    Paren(P<'a>, u32),
}

impl<'a> E<'a> {
    fn line(&self) -> u32 {
        match self {
            E::Name(_, l)
            | E::Index(_, _, l)
            | E::Call(_, _, l)
            | E::FuncRef(_, l)
            | E::Lit(_, _, l)
            | E::Unary(_, _, l)
            | E::Binary(_, _, _, l)
            | E::Paren(_, l) => *l,
        }
    }
}

pub struct IfS<'a> {
    branches: Vec<(Option<P<'a>>, Vec<St<'a>>)>,
    line: u32,
    comment: Option<S<'a>>,
    branch_lines: Vec<u32>,
    branch_comments: Vec<Option<S<'a>>>,
    end_line: u32,
    end_comment: Option<S<'a>>,
}

pub enum St<'a> {
    Set { target: P<'a>, value: P<'a>, line: u32, comment: Option<S<'a>> },
    Call { call: P<'a>, line: u32, comment: Option<S<'a>> },
    If(Box<IfS<'a>>),
    Loop { body: Vec<St<'a>>, line: u32, comment: Option<S<'a>>, end_line: u32, end_comment: Option<S<'a>> },
    Exit { cond: P<'a>, line: u32, comment: Option<S<'a>> },
    Ret { value: Option<P<'a>>, line: u32, comment: Option<S<'a>> },
    Comment { text: S<'a>, line: u32 },
    Debug { stmt: Box<St<'a>>, line: u32 },
}

pub struct Decl<'a> {
    name: S<'a>,
    ty: S<'a>,
    is_array: bool,
    is_constant: bool,
    init: Option<P<'a>>,
    line: u32,
    comment: Option<S<'a>>,
    leading: Vec<S<'a>>,
}

pub struct Globals<'a> {
    decls: Vec<Decl<'a>>,
    line: u32,
    end_line: u32,
    comment: Option<S<'a>>,
    end_comment: Option<S<'a>>,
    leading: Vec<S<'a>>,
    end_comments: Vec<S<'a>>,
}

pub struct Func<'a> {
    name: S<'a>,
    params: Vec<(S<'a>, S<'a>)>,
    ret: S<'a>,
    locals: Vec<Decl<'a>>,
    body: Vec<St<'a>>,
    line: u32,
    end_line: u32,
    is_native: bool,
    is_constant: bool,
    comment: Option<S<'a>>,
    end_comment: Option<S<'a>>,
    leading: Vec<S<'a>>,
}

pub struct TypeD<'a> {
    name: S<'a>,
    base: S<'a>,
    line: u32,
    comment: Option<S<'a>>,
    leading: Vec<S<'a>>,
}

pub enum Item<'a> {
    Type(TypeD<'a>),
    Globals(Globals<'a>),
    Func(Func<'a>),
}

pub struct Script<'a> {
    items: Vec<Item<'a>>,
    comments: Vec<(S<'a>, u32)>,
    end_comments: Vec<S<'a>>,
}

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
enum Kw {
    Globals,
    Endglobals,
    Native,
    Constant,
    Type,
    Extends,
    Function,
    Endfunction,
    Takes,
    Returns,
    Nothing,
    Local,
    Array,
    Set,
    Call,
    If,
    Then,
    Elseif,
    Else,
    Endif,
    Loop,
    Endloop,
    Exitwhen,
    Return,
    Debug,
    And,
    Or,
    Not,
    True,
    False,
    Null,
}

fn keyword(w: &[u8]) -> Option<Kw> {
    Some(match w {
        b"globals" => Kw::Globals,
        b"endglobals" => Kw::Endglobals,
        b"native" => Kw::Native,
        b"constant" => Kw::Constant,
        b"type" => Kw::Type,
        b"extends" => Kw::Extends,
        b"function" => Kw::Function,
        b"endfunction" => Kw::Endfunction,
        b"takes" => Kw::Takes,
        b"returns" => Kw::Returns,
        b"nothing" => Kw::Nothing,
        b"local" => Kw::Local,
        b"array" => Kw::Array,
        b"set" => Kw::Set,
        b"call" => Kw::Call,
        b"if" => Kw::If,
        b"then" => Kw::Then,
        b"elseif" => Kw::Elseif,
        b"else" => Kw::Else,
        b"endif" => Kw::Endif,
        b"loop" => Kw::Loop,
        b"endloop" => Kw::Endloop,
        b"exitwhen" => Kw::Exitwhen,
        b"return" => Kw::Return,
        b"debug" => Kw::Debug,
        b"and" => Kw::And,
        b"or" => Kw::Or,
        b"not" => Kw::Not,
        b"true" => Kw::True,
        b"false" => Kw::False,
        b"null" => Kw::Null,
        _ => return None,
    })
}

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
enum K {
    Ident,
    Kw(Kw),
    Nl,
    Comment,
    LP,
    RP,
    Comma,
    LB,
    RB,
    Assign,
    Op(Op),
    Num,
    Str,
    Raw,
    Other,
    Eof,
}

#[derive(Clone, Copy)]
struct Tok {
    k: K,
    s: u32,
    e: u32,
}

#[inline]
fn is_word(c: u8) -> bool {
    c.is_ascii_alphanumeric() || c == b'_'
}

fn char_len(src: &[u8], i: usize) -> usize {
    let c = src[i];
    let n = if c < 0x80 {
        return 1;
    } else if c & 0xE0 == 0xC0 {
        2
    } else if c & 0xF0 == 0xE0 {
        3
    } else if c & 0xF8 == 0xF0 {
        4
    } else {
        return 1;
    };
    if i + n <= src.len() && std::str::from_utf8(&src[i..i + n]).is_ok() {
        n
    } else {
        1
    }
}

fn py_chars(b: &[u8]) -> usize {
    let mut n = 0;
    let mut rest = b;
    loop {
        match std::str::from_utf8(rest) {
            Ok(s) => return n + s.chars().count(),
            Err(e) => {
                let good = e.valid_up_to();
                n += unsafe { std::str::from_utf8_unchecked(&rest[..good]) }.chars().count();
                let bad = e.error_len().unwrap_or(rest.len() - good);
                n += bad;
                rest = &rest[good + bad..];
            }
        }
    }
}

const BOM: &[u8] = b"\xEF\xBB\xBF";

fn tokenize(src: &[u8]) -> Vec<Tok> {
    let n = src.len();
    let mut out: Vec<Tok> = Vec::with_capacity(n / 3 + 1);
    let mut i = 0usize;
    let at = |j: usize| -> u8 {
        if j < n {
            src[j]
        } else {
            0
        }
    };
    loop {
        loop {
            if i < n && (src[i] == b' ' || src[i] == b'\t') {
                i += 1;
            } else if i + 3 <= n && &src[i..i + 3] == BOM {
                i += 3;
            } else {
                break;
            }
        }
        if i >= n {
            break;
        }
        let st = i;
        let c = src[i];
        let k = match c {
            b'A'..=b'Z' | b'a'..=b'z' | b'_' => {
                i += 1;
                while i < n && is_word(src[i]) {
                    i += 1;
                }
                match keyword(&src[st..i]) {
                    Some(kw) => K::Kw(kw),
                    None => K::Ident,
                }
            }
            b'(' => {
                i += 1;
                K::LP
            }
            b')' => {
                i += 1;
                K::RP
            }
            b',' => {
                i += 1;
                K::Comma
            }
            b'\r' => {
                i += 1;
                if at(i) == b'\n' {
                    i += 1;
                }
                K::Nl
            }
            b'\n' => {
                i += 1;
                K::Nl
            }
            b'=' | b'!' | b'<' | b'>' if at(i + 1) == b'=' => {
                i += 2;
                K::Op(match c {
                    b'=' => Op::Eq,
                    b'!' => Op::Ne,
                    b'<' => Op::Le,
                    _ => Op::Ge,
                })
            }
            b'/' if at(i + 1) == b'/' => {
                i += 2;
                while i < n && src[i] != b'\n' && !(src[i] == b'\r' && i + 1 < n && src[i + 1] == b'\n') {
                    i += 1;
                }
                K::Comment
            }
            b'-' | b'+' | b'*' | b'/' | b'<' | b'>' | b'=' | b'[' | b']' => {
                i += 1;
                match c {
                    b'-' => K::Op(Op::Sub),
                    b'+' => K::Op(Op::Add),
                    b'*' => K::Op(Op::Mul),
                    b'/' => K::Op(Op::Div),
                    b'<' => K::Op(Op::Lt),
                    b'>' => K::Op(Op::Gt),
                    b'=' => K::Assign,
                    b'[' => K::LB,
                    _ => K::RB,
                }
            }
            b'0' if (at(i + 1) == b'x' || at(i + 1) == b'X') && at(i + 2).is_ascii_hexdigit() => {
                i += 3;
                while i < n && src[i].is_ascii_hexdigit() {
                    i += 1;
                }
                K::Num
            }
            b'$' if at(i + 1).is_ascii_hexdigit() => {
                i += 2;
                while i < n && src[i].is_ascii_hexdigit() {
                    i += 1;
                }
                K::Num
            }
            b'0'..=b'9' => {
                while i < n && src[i].is_ascii_digit() {
                    i += 1;
                }
                if at(i) == b'.' {
                    i += 1;
                    while i < n && src[i].is_ascii_digit() {
                        i += 1;
                    }
                }
                K::Num
            }
            b'.' if at(i + 1).is_ascii_digit() => {
                i += 2;
                while i < n && src[i].is_ascii_digit() {
                    i += 1;
                }
                K::Num
            }
            b'"' | b'\'' => {
                let mut j = i + 1;
                let mut closed = false;
                while j < n {
                    let d = src[j];
                    if d == c {
                        closed = true;
                        break;
                    }
                    if d == b'\\' {
                        if j + 1 >= n {
                            break;
                        }
                        j += 2;
                    } else {
                        j += 1;
                    }
                }
                if closed {
                    i = j + 1;
                    if c == b'"' {
                        K::Str
                    } else {
                        K::Raw
                    }
                } else {
                    i += 1;
                    K::Other
                }
            }
            _ => {
                i += char_len(src, i);
                K::Other
            }
        };
        out.push(Tok { k, s: st as u32, e: i as u32 });
    }
    out.push(Tok { k: K::Eof, s: n as u32, e: n as u32 });
    out
}

fn line_breaks(t: &[u8]) -> u32 {
    let mut n = 0;
    let mut i = 0;
    while i < t.len() {
        if t[i] == b'\r' {
            n += 1;
            if i + 1 < t.len() && t[i + 1] == b'\n' {
                i += 1;
            }
        } else if t[i] == b'\n' {
            n += 1;
        }
        i += 1;
    }
    n
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Fail {
    Syntax,
    Deep,
}

type R<T> = Result<T, Fail>;

#[derive(Clone, Copy, PartialEq, Eq)]
enum Enders {
    Function,
    If,
    Else,
    Loop,
}

impl Enders {
    fn has(self, k: K) -> bool {
        match self {
            Enders::Function => k == K::Kw(Kw::Endfunction),
            Enders::If => matches!(k, K::Kw(Kw::Elseif) | K::Kw(Kw::Else) | K::Kw(Kw::Endif)),
            Enders::Else => k == K::Kw(Kw::Endif),
            Enders::Loop => k == K::Kw(Kw::Endloop),
        }
    }
}

struct Parser<'a> {
    src: &'a [u8],
    toks: Vec<Tok>,
    i: usize,
    line: u32,
    depth: u32,
}

fn is_handler(k: K) -> bool {
    matches!(
        k,
        K::Kw(Kw::Set) | K::Kw(Kw::Call) | K::Kw(Kw::If) | K::Kw(Kw::Loop) | K::Kw(Kw::Exitwhen) | K::Kw(Kw::Return)
            | K::Kw(Kw::Debug)
    )
}

fn binop(k: K) -> Option<Op> {
    match k {
        K::Kw(Kw::And) => Some(Op::And),
        K::Kw(Kw::Or) => Some(Op::Or),
        K::Op(op) => Some(op),
        _ => None,
    }
}

impl<'a> Parser<'a> {
    #[inline]
    fn cur(&self) -> Tok {
        self.toks[self.i]
    }
    #[inline]
    fn text(&self, t: Tok) -> S<'a> {
        S::B(&self.src[t.s as usize..t.e as usize])
    }
    fn enter(&mut self) -> R<()> {
        self.depth += 1;
        if self.depth > DEEP {
            Err(Fail::Deep)
        } else {
            Ok(())
        }
    }
    fn expect(&mut self, k: K) -> R<()> {
        if self.cur().k != k {
            return Err(Fail::Syntax);
        }
        self.i += 1;
        Ok(())
    }
    fn identifier(&mut self) -> R<S<'a>> {
        let t = self.cur();
        if t.k == K::Ident {
            self.i += 1;
            Ok(self.text(t))
        } else {
            Err(Fail::Syntax)
        }
    }
    fn end_of_line(&mut self) -> R<Option<S<'a>>> {
        let mut t = self.cur();
        let mut comment = None;
        if t.k == K::Comment {
            comment = Some(self.text(t));
            self.i += 1;
            t = self.cur();
        }
        if t.k == K::Nl {
            self.i += 1;
            self.line += 1;
        } else if t.k != K::Eof {
            return Err(Fail::Syntax);
        }
        Ok(comment)
    }

    fn script(&mut self) -> R<Script<'a>> {
        let mut s = Script { items: Vec::new(), comments: Vec::new(), end_comments: Vec::new() };
        let mut pending: Vec<S<'a>> = Vec::new();
        loop {
            let mut t = self.cur();
            match t.k {
                K::Nl => {
                    self.i += 1;
                    self.line += 1;
                    continue;
                }
                K::Eof => break,
                K::Comment => {
                    s.comments.push((self.text(t), self.line));
                    pending.push(self.text(t));
                    self.i += 1;
                    self.end_of_line()?;
                    continue;
                }
                _ => {}
            }
            let line = self.line;
            let is_constant = t.k == K::Kw(Kw::Constant);
            if is_constant {
                self.i += 1;
                t = self.cur();
            }
            let leading = std::mem::take(&mut pending);
            let item = match t.k {
                K::Kw(Kw::Function) => {
                    let mut f = self.function(line, is_constant)?;
                    f.leading = leading;
                    Item::Func(f)
                }
                K::Kw(Kw::Native) => {
                    let mut f = self.native(line, is_constant)?;
                    f.leading = leading;
                    Item::Func(f)
                }
                K::Kw(Kw::Globals) if !is_constant => {
                    let mut g = self.globals_block()?;
                    g.leading = leading;
                    Item::Globals(g)
                }
                K::Kw(Kw::Type) if !is_constant => {
                    let mut d = self.type_decl()?;
                    d.leading = leading;
                    Item::Type(d)
                }
                _ => return Err(Fail::Syntax),
            };
            s.items.push(item);
        }
        s.end_comments = pending;
        Ok(s)
    }

    fn type_decl(&mut self) -> R<TypeD<'a>> {
        let line = self.line;
        self.i += 1;
        let name = self.identifier()?;
        self.expect(K::Kw(Kw::Extends))?;
        let base = self.identifier()?;
        let comment = self.end_of_line()?;
        Ok(TypeD { name, base, line, comment, leading: Vec::new() })
    }

    fn globals_block(&mut self) -> R<Globals<'a>> {
        let mut g = Globals {
            decls: Vec::new(),
            line: self.line,
            end_line: self.line,
            comment: None,
            end_comment: None,
            leading: Vec::new(),
            end_comments: Vec::new(),
        };
        self.i += 1;
        g.comment = self.end_of_line()?;
        let mut pending: Vec<S<'a>> = Vec::new();
        loop {
            let t = self.cur();
            match t.k {
                K::Nl => {
                    self.i += 1;
                    self.line += 1;
                    continue;
                }
                K::Comment => {
                    pending.push(self.text(t));
                    self.i += 1;
                    self.end_of_line()?;
                    continue;
                }
                K::Kw(Kw::Endglobals) => {
                    g.end_line = self.line;
                    g.end_comments = pending;
                    self.i += 1;
                    g.end_comment = self.end_of_line()?;
                    return Ok(g);
                }
                K::Eof => return Err(Fail::Syntax),
                _ => {}
            }
            let line = self.line;
            let is_constant = t.k == K::Kw(Kw::Constant);
            if is_constant {
                self.i += 1;
            }
            let ty = self.identifier()?;
            let is_array = self.cur().k == K::Kw(Kw::Array);
            if is_array {
                self.i += 1;
            }
            let name = self.identifier()?;
            let mut init = None;
            if self.cur().k == K::Assign {
                self.i += 1;
                init = Some(self.expression(0)?);
            }
            let leading = std::mem::take(&mut pending);
            let comment = self.end_of_line()?;
            g.decls.push(Decl { name, ty, is_array, is_constant, init, line, comment, leading });
        }
    }

    fn signature(&mut self, f: &mut Func<'a>) -> R<()> {
        f.name = self.identifier()?;
        self.expect(K::Kw(Kw::Takes))?;
        if self.cur().k == K::Kw(Kw::Nothing) {
            self.i += 1;
        } else {
            loop {
                let ptype = self.identifier()?;
                let pname = self.identifier()?;
                f.params.push((ptype, pname));
                if self.cur().k != K::Comma {
                    break;
                }
                self.i += 1;
            }
        }
        self.expect(K::Kw(Kw::Returns))?;
        if self.cur().k == K::Kw(Kw::Nothing) {
            self.i += 1;
        } else {
            f.ret = self.identifier()?;
        }
        f.comment = self.end_of_line()?;
        Ok(())
    }

    fn new_func(line: u32, is_native: bool, is_constant: bool) -> Func<'a> {
        Func {
            name: S::B(b""),
            params: Vec::new(),
            ret: S::B(b"nothing"),
            locals: Vec::new(),
            body: Vec::new(),
            line,
            end_line: line,
            is_native,
            is_constant,
            comment: None,
            end_comment: None,
            leading: Vec::new(),
        }
    }

    fn native(&mut self, line: u32, is_constant: bool) -> R<Func<'a>> {
        self.i += 1;
        let mut f = Self::new_func(line, true, is_constant);
        self.signature(&mut f)?;
        Ok(f)
    }

    fn function(&mut self, line: u32, is_constant: bool) -> R<Func<'a>> {
        self.i += 1;
        let mut f = Self::new_func(line, false, is_constant);
        self.signature(&mut f)?;
        let mut pending: Vec<St<'a>> = Vec::new();
        loop {
            let t = self.cur();
            match t.k {
                K::Nl => {
                    self.i += 1;
                    self.line += 1;
                }
                K::Comment => {
                    pending.push(St::Comment { text: self.text(t), line: self.line });
                    self.i += 1;
                    self.end_of_line()?;
                }
                K::Kw(Kw::Local) => {
                    let mut d = self.local_decl()?;
                    d.leading = pending
                        .iter()
                        .map(|c| match c {
                            St::Comment { text, .. } => text.clone(),
                            _ => unreachable!(),
                        })
                        .collect();
                    pending.clear();
                    f.locals.push(d);
                }
                _ => break,
            }
        }
        f.body = self.block(pending, Enders::Function)?;
        f.end_line = self.line;
        self.i += 1;
        f.end_comment = self.end_of_line()?;
        Ok(f)
    }

    fn local_decl(&mut self) -> R<Decl<'a>> {
        let line = self.line;
        self.i += 1;
        let ty = self.identifier()?;
        let is_array = self.cur().k == K::Kw(Kw::Array);
        if is_array {
            self.i += 1;
        }
        let name = self.identifier()?;
        let mut init = None;
        if self.cur().k == K::Assign {
            self.i += 1;
            init = Some(self.expression(0)?);
        }
        let comment = self.end_of_line()?;
        Ok(Decl { name, ty, is_array, is_constant: false, init, line, comment, leading: Vec::new() })
    }

    fn block(&mut self, mut body: Vec<St<'a>>, enders: Enders) -> R<Vec<St<'a>>> {
        self.enter()?;
        loop {
            let t = self.cur();
            if t.k == K::Nl {
                self.i += 1;
                self.line += 1;
                continue;
            }
            if is_handler(t.k) {
                let s = self.statement(t.k)?;
                body.push(s);
            } else if enders.has(t.k) {
                self.depth -= 1;
                return Ok(body);
            } else if t.k == K::Comment {
                body.push(St::Comment { text: self.text(t), line: self.line });
                self.i += 1;
                self.end_of_line()?;
            } else {
                return Err(Fail::Syntax);
            }
        }
    }

    fn statement(&mut self, k: K) -> R<St<'a>> {
        match k {
            K::Kw(Kw::Set) => self.set_stmt(),
            K::Kw(Kw::Call) => self.call_stmt(),
            K::Kw(Kw::If) => self.if_stmt(),
            K::Kw(Kw::Loop) => self.loop_stmt(),
            K::Kw(Kw::Exitwhen) => self.exitwhen_stmt(),
            K::Kw(Kw::Return) => self.return_stmt(),
            K::Kw(Kw::Debug) => self.debug_stmt(),
            _ => Err(Fail::Syntax),
        }
    }

    fn set_stmt(&mut self) -> R<St<'a>> {
        let line = self.line;
        self.i += 1;
        let mut target: P<'a> = Arc::new(E::Name(self.identifier()?, line));
        if self.cur().k == K::LB {
            self.i += 1;
            let index = self.expression(0)?;
            target = Arc::new(E::Index(target, index, line));
            self.expect(K::RB)?;
        }
        self.expect(K::Assign)?;
        let value = self.expression(0)?;
        let comment = self.end_of_line()?;
        Ok(St::Set { target, value, line, comment })
    }

    fn call_stmt(&mut self) -> R<St<'a>> {
        let line = self.line;
        self.i += 1;
        let name = self.identifier()?;
        self.expect(K::LP)?;
        let args = self.arguments()?;
        let call = Arc::new(E::Call(name, args, line));
        let comment = self.end_of_line()?;
        Ok(St::Call { call, line, comment })
    }

    fn if_stmt(&mut self) -> R<St<'a>> {
        let line = self.line;
        self.i += 1;
        let cond = self.expression(0)?;
        self.expect(K::Kw(Kw::Then))?;
        let comment = self.end_of_line()?;
        let mut s = IfS {
            branches: Vec::new(),
            line,
            comment: comment.clone(),
            branch_lines: vec![line],
            branch_comments: vec![comment],
            end_line: line,
            end_comment: None,
        };
        let body = self.block(Vec::new(), Enders::If)?;
        s.branches.push((Some(cond), body));
        loop {
            let t = self.cur();
            let branch_line = self.line;
            self.i += 1;
            if t.k == K::Kw(Kw::Elseif) {
                let cond = self.expression(0)?;
                self.expect(K::Kw(Kw::Then))?;
                let c = self.end_of_line()?;
                s.branch_comments.push(c);
                s.branch_lines.push(branch_line);
                let body = self.block(Vec::new(), Enders::If)?;
                s.branches.push((Some(cond), body));
            } else if t.k == K::Kw(Kw::Else) {
                let c = self.end_of_line()?;
                s.branch_comments.push(c);
                s.branch_lines.push(branch_line);
                let body = self.block(Vec::new(), Enders::Else)?;
                s.branches.push((None, body));
            } else {
                s.end_line = branch_line;
                s.end_comment = self.end_of_line()?;
                return Ok(St::If(Box::new(s)));
            }
        }
    }

    fn loop_stmt(&mut self) -> R<St<'a>> {
        let line = self.line;
        self.i += 1;
        let comment = self.end_of_line()?;
        let body = self.block(Vec::new(), Enders::Loop)?;
        let end_line = self.line;
        self.i += 1;
        let end_comment = self.end_of_line()?;
        Ok(St::Loop { body, line, comment, end_line, end_comment })
    }

    fn exitwhen_stmt(&mut self) -> R<St<'a>> {
        let line = self.line;
        self.i += 1;
        let cond = self.expression(0)?;
        let comment = self.end_of_line()?;
        Ok(St::Exit { cond, line, comment })
    }

    fn return_stmt(&mut self) -> R<St<'a>> {
        let line = self.line;
        self.i += 1;
        let k = self.cur().k;
        let mut value = None;
        if k != K::Nl && k != K::Eof && k != K::Comment {
            value = Some(self.expression(0)?);
        }
        let comment = self.end_of_line()?;
        Ok(St::Ret { value, line, comment })
    }

    fn debug_stmt(&mut self) -> R<St<'a>> {
        let line = self.line;
        self.i += 1;
        let k = self.cur().k;
        if !is_handler(k) || k == K::Kw(Kw::Debug) {
            return Err(Fail::Syntax);
        }
        let stmt = self.statement(k)?;
        Ok(St::Debug { stmt: Box::new(stmt), line })
    }

    fn expression(&mut self, min_precedence: u32) -> R<P<'a>> {
        self.enter()?;
        let mut left = self.unary()?;
        loop {
            match binop(self.cur().k) {
                Some(op) if op.prec() >= min_precedence => {
                    self.i += 1;
                    let right = self.expression(op.prec() + 1)?;
                    let line = left.line();
                    left = Arc::new(E::Binary(op, left, right, line));
                }
                _ => break,
            }
        }
        self.depth -= 1;
        Ok(left)
    }

    fn unary(&mut self) -> R<P<'a>> {
        self.enter()?;
        let r = self.unary_inner();
        self.depth -= 1;
        r
    }

    fn unary_inner(&mut self) -> R<P<'a>> {
        let i = self.i;
        let t = self.toks[i];
        let line = self.line;
        match t.k {
            K::Ident => {
                let nxt = self.toks[i + 1].k;
                if nxt == K::LP {
                    self.i = i + 2;
                    let args = self.arguments()?;
                    return Ok(Arc::new(E::Call(self.text(t), args, line)));
                }
                if nxt == K::LB {
                    self.i = i + 2;
                    let index = self.expression(0)?;
                    let e = Arc::new(E::Index(Arc::new(E::Name(self.text(t), line)), index, line));
                    self.expect(K::RB)?;
                    return Ok(e);
                }
                self.i = i + 1;
                Ok(Arc::new(E::Name(self.text(t), line)))
            }
            K::LP => {
                self.i = i + 1;
                let inner = self.expression(0)?;
                self.expect(K::RP)?;
                Ok(Arc::new(E::Paren(inner, line)))
            }
            K::Num => {
                self.i = i + 1;
                let text = self.text(t);
                let kind = if text.contains(&b'.') { LK::Real } else { LK::Integer };
                Ok(Arc::new(E::Lit(kind, text, line)))
            }
            K::Str | K::Raw => {
                self.i = i + 1;
                let text = self.text(t);
                self.line += line_breaks(&text);
                Ok(Arc::new(E::Lit(if t.k == K::Str { LK::Str } else { LK::Raw }, text, line)))
            }
            K::Kw(Kw::Not) => {
                self.i = i + 1;
                let operand = self.expression(5)?;
                Ok(Arc::new(E::Unary(Op::Not, operand, line)))
            }
            K::Op(op @ (Op::Sub | Op::Add)) => {
                self.i = i + 1;
                let operand = self.unary()?;
                Ok(Arc::new(E::Unary(op, operand, line)))
            }
            K::Kw(Kw::True) | K::Kw(Kw::False) => {
                self.i = i + 1;
                Ok(Arc::new(E::Lit(LK::Bool, self.text(t), line)))
            }
            K::Kw(Kw::Null) => {
                self.i = i + 1;
                Ok(Arc::new(E::Lit(LK::Null, self.text(t), line)))
            }
            K::Kw(Kw::Function) => {
                self.i = i + 1;
                let name = self.identifier()?;
                Ok(Arc::new(E::FuncRef(name, line)))
            }
            _ => Err(Fail::Syntax),
        }
    }

    fn arguments(&mut self) -> R<Vec<P<'a>>> {
        if self.cur().k == K::RP {
            self.i += 1;
            return Ok(Vec::new());
        }
        let mut args = vec![self.expression(0)?];
        loop {
            match self.cur().k {
                K::Comma => {
                    self.i += 1;
                    args.push(self.expression(0)?);
                }
                K::RP => {
                    self.i += 1;
                    return Ok(args);
                }
                _ => return Err(Fail::Syntax),
            }
        }
    }
}

pub fn parse(src: &[u8]) -> R<Script<'_>> {
    let mut p = Parser { src, toks: tokenize(src), i: 0, line: 1, depth: 0 };
    p.script()
}

fn wrap32(v: u32) -> i64 {
    v as i32 as i64
}

pub(crate) fn int_value(text: &[u8]) -> Option<i64> {
    let hex = |d: &[u8]| -> u32 {
        let mut v: u32 = 0;
        for &c in d {
            v = v.wrapping_mul(16).wrapping_add((c as char).to_digit(16).unwrap_or(0));
        }
        v
    };
    if text.first() == Some(&b'$') {
        return Some(wrap32(hex(&text[1..])));
    }
    if text.len() >= 2 && (&text[..2] == b"0x" || &text[..2] == b"0X") {
        return Some(wrap32(hex(&text[2..])));
    }
    if text.len() > 1 && text[0] == b'0' && text.iter().all(|c| (b'0'..=b'7').contains(c)) {
        let mut v: u32 = 0;
        for &c in text {
            v = v.wrapping_mul(8).wrapping_add((c - b'0') as u32);
        }
        return Some(wrap32(v));
    }
    if text.len() > 4300 || !text.iter().all(|c| c.is_ascii_digit()) || text.is_empty() {
        return None;
    }
    let mut v: u32 = 0;
    for &c in text {
        v = v.wrapping_mul(10).wrapping_add((c - b'0') as u32);
    }
    Some(wrap32(v))
}

pub(crate) fn unescape(body: &[u8]) -> Vec<u8> {
    let mut out = Vec::with_capacity(body.len());
    let mut i = 0;
    while i < body.len() {
        let c = body[i];
        if c == b'\\' && i + 1 < body.len() {
            let d = body[i + 1];
            out.push(match d {
                b'n' => b'\n',
                b't' => b'\t',
                b'r' => b'\r',
                b'b' => 8,
                b'f' => 12,
                _ => d,
            });
            i += 2;
        } else {
            out.push(c);
            i += 1;
        }
    }
    out
}


use crate::ir::{BlockId, EOp, ExprId, SOp, Stmt, StmtId, StrId, Unit, Val};
use crate::ir::Ir;
use std::ops::Deref;

fn jx(ir: &mut Ir, e: &P<'_>) -> Result<ExprId, ()> {
    match &**e {
        E::Name(n, _) => {
            let s = ir.intern(n.deref());
            Ok(ir.add_expr(EOp::Name, Vec::new(), Some(s), Val::None, None))
        }
        E::Index(_base, index, _) => {
            let k = jx(ir, index)?;
            Ok(ir.add_expr(EOp::Other, vec![k], None, Val::None, None))
        }
        E::Call(n, args, _) => {
            let mut kids = Vec::with_capacity(args.len());
            for a in args {
                kids.push(jx(ir, a)?);
            }
            let s = ir.intern(n.deref());
            Ok(ir.add_expr(EOp::Call, kids, Some(s), Val::None, None))
        }
        E::FuncRef(n, _) => {
            let s = ir.intern(n.deref());
            Ok(ir.add_expr(EOp::Ref, Vec::new(), Some(s), Val::None, None))
        }
        E::Lit(kind, text, _) => match kind {
            LK::Bool => {
                let b = text.deref();
                let v = b == b"true";
                Ok(ir.add_expr(EOp::Bool, Vec::new(), None, Val::Bool(v), None))
            }
            LK::Str => {
                let b = text.deref();
                let body = if b.len() >= 2 { &b[1..b.len() - 1] } else { &b[..0] };
                let val = unescape(body);
                let s = ir.intern(&val);
                Ok(ir.add_expr(EOp::Str, Vec::new(), None, Val::Str(s), None))
            }
            LK::Integer => match int_value(text.deref()) {
                Some(v) => Ok(ir.add_expr(EOp::Int, Vec::new(), None, Val::Int(v), None)),
                None => Err(()),
            },
            _ => Ok(ir.add_expr(EOp::Other, Vec::new(), None, Val::None, None)),
        },
        E::Unary(op, operand, _) => {
            let k = jx(ir, operand)?;
            match op {
                Op::Not => {
                    let n = ir.intern(b"not");
                    Ok(ir.add_expr(EOp::Not, vec![k], Some(n), Val::None, None))
                }
                _ => {
                    let n = ir.intern(op.text());
                    Ok(ir.add_expr(EOp::Other, vec![k], Some(n), Val::None, None))
                }
            }
        }
        E::Binary(op, left, right, _) => {
            let l = jx(ir, left)?;
            let r = jx(ir, right)?;
            let (eop, txt): (EOp, &'static [u8]) = match op {
                Op::And => (EOp::And, b"and"),
                Op::Or => (EOp::Or, b"or"),
                Op::Eq => (EOp::Eq, b"=="),
                Op::Ne => (EOp::Ne, b"!="),
                Op::Lt => (EOp::Lt, b"<"),
                Op::Le => (EOp::Le, b"<="),
                Op::Gt => (EOp::Gt, b">"),
                Op::Ge => (EOp::Ge, b">="),
                _ => (EOp::Other, op.text()),
            };
            let n = ir.intern(txt);
            Ok(ir.add_expr(eop, vec![l, r], Some(n), Val::None, None))
        }
        E::Paren(inner, _) => jx(ir, inner),
    }
}

fn js(ir: &mut Ir, s: &St<'_>) -> Result<StmtId, ()> {
    match s {
        St::Set { target, value, line, .. } => {
            if let E::Name(n, _) = &**target {
                let v = jx(ir, value)?;
                let name = ir.intern(n.deref());
                Ok(ir.add_stmt(Stmt {
                    op: SOp::Set,
                    exprs: vec![v],
                    branches: Vec::new(),
                    body: None,
                    name: Some(name),
                    line: *line,
                    flat: Vec::new(),
                }))
            } else {
                let t = jx(ir, target)?;
                let v = jx(ir, value)?;
                Ok(ir.add_stmt(Stmt {
                    op: SOp::Other,
                    exprs: vec![t, v],
                    branches: Vec::new(),
                    body: None,
                    name: None,
                    line: *line,
                    flat: Vec::new(),
                }))
            }
        }
        St::Call { call, line, .. } => {
            let c = jx(ir, call)?;
            Ok(ir.add_stmt(Stmt {
                op: SOp::Call,
                exprs: vec![c],
                branches: Vec::new(),
                body: None,
                name: None,
                line: *line,
                flat: Vec::new(),
            }))
        }
        St::If(if_s) => {
            let mut branches = Vec::with_capacity(if_s.branches.len());
            for (cond, body) in &if_s.branches {
                let c = match cond {
                    Some(x) => Some(jx(ir, x)?),
                    None => None,
                };
                let b = js_block(ir, body)?;
                branches.push((c, b));
            }
            Ok(ir.add_stmt(Stmt {
                op: SOp::If,
                exprs: Vec::new(),
                branches,
                body: None,
                name: None,
                line: if_s.line,
                flat: Vec::new(),
            }))
        }
        St::Loop { body, line, .. } => {
            let b = js_block(ir, body)?;
            Ok(ir.add_stmt(Stmt {
                op: SOp::Loop,
                exprs: Vec::new(),
                branches: Vec::new(),
                body: Some(b),
                name: None,
                line: *line,
                flat: Vec::new(),
            }))
        }
        St::Exit { cond, line, .. } => {
            let c = jx(ir, cond)?;
            Ok(ir.add_stmt(Stmt {
                op: SOp::ExitWhen,
                exprs: vec![c],
                branches: Vec::new(),
                body: None,
                name: None,
                line: *line,
                flat: Vec::new(),
            }))
        }
        St::Ret { value, line, .. } => {
            let exprs = match value {
                Some(v) => vec![jx(ir, v)?],
                None => Vec::new(),
            };
            Ok(ir.add_stmt(Stmt {
                op: SOp::Return,
                exprs,
                branches: Vec::new(),
                body: None,
                name: None,
                line: *line,
                flat: Vec::new(),
            }))
        }
        St::Comment { line, .. } => Ok(ir.add_stmt(Stmt {
            op: SOp::Comment,
            exprs: Vec::new(),
            branches: Vec::new(),
            body: None,
            name: None,
            line: *line,
            flat: Vec::new(),
        })),
        St::Debug { stmt, .. } => js(ir, stmt),
    }
}

fn js_block(ir: &mut Ir, body: &[St<'_>]) -> Result<BlockId, ()> {
    let mut ids = Vec::with_capacity(body.len());
    for x in body {
        ids.push(js(ir, x)?);
    }
    Ok(ir.add_block(ids))
}

pub(crate) fn to_ir(src: &[u8], ir: &mut Ir) -> Result<(), ()> {
    let script = match parse(src) {
        Ok(s) => s,
        Err(_) => return Err(()),
    };
    for item in &script.items {
        if let Item::Func(f) = item {
            if f.is_native {
                continue;
            }
            let name = ir.intern(f.name.deref());
            if ir.func_index.contains_key(&name) {
                continue;
            }
            let mut params = Vec::with_capacity(f.params.len());
            for (_ty, p) in &f.params {
                params.push(ir.intern(p.deref()));
            }
            let mut locals: crate::ir::HashSet<StrId> = crate::ir::HashSet::default();
            for p in &params {
                locals.insert(*p);
            }
            for d in &f.locals {
                locals.insert(ir.intern(d.name.deref()));
            }
            let mut body_ids = Vec::with_capacity(f.locals.len() + f.body.len());
            for d in &f.locals {
                let exprs = match &d.init {
                    Some(e) => vec![jx(ir, e)?],
                    None => Vec::new(),
                };
                let dn = ir.intern(d.name.deref());
                let sid = ir.add_stmt(Stmt {
                    op: SOp::Local,
                    exprs,
                    branches: Vec::new(),
                    body: None,
                    name: Some(dn),
                    line: d.line,
                    flat: Vec::new(),
                });
                body_ids.push(sid);
            }
            for st in &f.body {
                body_ids.push(js(ir, st)?);
            }
            let body = ir.add_block(body_ids);
            let ret: &[u8] = &f.ret;
            let boolean = ret == b"boolean";
            let uid = ir.units.len() as u32;
            ir.func_index.insert(name, uid);
            ir.add_unit(Unit {
                name,
                params,
                locals,
                body,
                boolean,
                line: f.line,
                deep_block: 0,
                deep_plain: 0,
            });
        }
    }
    for item in &script.items {
        if let Item::Globals(g) = item {
            for d in &g.decls {
                let ty: &[u8] = &d.ty;
                if ty == b"boolean" && !d.is_array && !d.is_constant {
                    let name = ir.intern(d.name.deref());
                    let init = match &d.init {
                        Some(e) => Some(jx(ir, e)?),
                        None => None,
                    };
                    ir.globals.insert(name, init);
                }
            }
        }
    }
    Ok(())
}
