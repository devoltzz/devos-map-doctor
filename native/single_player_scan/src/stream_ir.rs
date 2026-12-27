// The JASS tree stream to IR and the single-player analysis over it in Rust, the same result as the text path.
use crate::ir::{BlockId, EOp, ExprId, Ir, SOp, Stmt, StmtId, StrId, Unit, Val};
use crate::ir::HashSet;

const T_NAME: u8 = 1;
const T_CALL: u8 = 2;
const T_LITERAL: u8 = 3;
const T_BINARY: u8 = 4;
const T_UNARY: u8 = 5;
const T_PAREN: u8 = 6;
const T_INDEX: u8 = 7;
const T_FUNCREF: u8 = 8;
const T_SET: u8 = 10;
const T_CALLSTMT: u8 = 11;
const T_EXITWHEN: u8 = 12;
const T_RETURN: u8 = 13;
const T_COMMENT: u8 = 14;
const T_DEBUG: u8 = 15;
const T_LOOP: u8 = 16;
const T_IF: u8 = 17;
const T_LOCAL: u8 = 20;
const T_GLOBAL: u8 = 21;
const T_FUNCTION: u8 = 22;
const T_GLOBALS: u8 = 23;
const T_TYPE: u8 = 24;

const LIT_INTEGER: u8 = 0;
const LIT_STRING: u8 = 2;
const LIT_BOOLEAN: u8 = 4;

const OP_AND: u8 = 0;
const OP_OR: u8 = 1;
const OP_EQ: u8 = 2;
const OP_NE: u8 = 3;
const OP_LT: u8 = 4;
const OP_LE: u8 = 5;
const OP_GT: u8 = 6;
const OP_GE: u8 = 7;
const OP_ADD: u8 = 8;
const OP_SUB: u8 = 9;
const OP_MUL: u8 = 10;
const OP_DIV: u8 = 11;
const OP_NOT: u8 = 12;

#[derive(Clone, Copy)]
struct Node {
    ty: u8,
    flags: u8,
    line: i32,
    s1: u32,
    s2: u32,
    kstart: u32,
    klen: u32,
    e1: u32,
    e2: u32,
    e3: u32,
}

#[derive(Clone, Copy)]
struct Branch {
    cond: i32,
    body_start: u32,
    body_len: u32,
}

struct Arena<'a> {
    blob: &'a [u8],
    ranges: Vec<(u32, u32)>,
    nodes: Vec<Node>,
    kids: Vec<i32>,
    branches: Vec<Branch>,
    params: Vec<u32>,
    items: Vec<i32>,
}

impl<'a> Arena<'a> {
    #[inline]
    fn string(&self, idx: u32) -> &'a [u8] {
        if idx == 0 {
            return b"";
        }
        let r = self.ranges[(idx - 1) as usize];
        &self.blob[r.0 as usize..r.1 as usize]
    }
    #[inline]
    fn node(&self, h: i32) -> &Node {
        &self.nodes[(h - 1) as usize]
    }
    #[inline]
    fn kids_of(&self, h: i32) -> &[i32] {
        if h <= 0 {
            return &[];
        }
        let n = self.node(h);
        &self.kids[n.kstart as usize..(n.kstart + n.klen) as usize]
    }
}

fn gv(v: &[u8], idx: usize) -> Result<i32, ()> {
    let p = idx.checked_mul(4).ok_or(())?;
    if p + 4 > v.len() {
        return Err(());
    }
    Ok(i32::from_le_bytes([v[p], v[p + 1], v[p + 2], v[p + 3]]))
}

fn check_str(idx: i32, count: usize) -> Result<u32, ()> {
    if idx < 0 || (idx as usize) > count {
        return Err(());
    }
    Ok(idx as u32)
}

fn check_kid(k: i32, max_handle: usize) -> Result<i32, ()> {
    if k == 0 {
        return Ok(0);
    }
    if k < 0 || (k as usize) > max_handle {
        return Err(());
    }
    Ok(k)
}

fn decode(buf: &[u8]) -> Result<Arena<'_>, ()> {
    if buf.len() < 8 {
        return Err(());
    }
    let count = u32::from_le_bytes([buf[0], buf[1], buf[2], buf[3]]) as usize;
    let need = 4usize
        .checked_add(count.checked_add(1).ok_or(())?.checked_mul(4).ok_or(())?)
        .ok_or(())?;
    if need > buf.len() {
        return Err(());
    }
    let mut offs = Vec::with_capacity(count + 1);
    for k in 0..=count {
        let p = 4 + 4 * k;
        offs.push(u32::from_le_bytes([buf[p], buf[p + 1], buf[p + 2], buf[p + 3]]));
    }
    let last = *offs.last().ok_or(())? as usize;
    let blob_start = need;
    let blob_end = blob_start.checked_add(last).ok_or(())?;
    if blob_end > buf.len() {
        return Err(());
    }
    let blob = &buf[blob_start..blob_end];
    let mut ranges = Vec::with_capacity(count);
    for k in 0..count {
        let a = offs[k] as usize;
        let b = offs[k + 1] as usize;
        if a > b || b > last {
            return Err(());
        }
        ranges.push((a as u32, b as u32));
    }
    let v_start = (blob_end + 3) & !3usize;
    if v_start > buf.len() || (buf.len() - v_start) % 4 != 0 {
        return Err(());
    }
    let v = &buf[v_start..];
    let nint = v.len() / 4;
    if nint < 1 {
        return Err(());
    }
    let mut arena = Arena {
        blob,
        ranges,
        nodes: Vec::with_capacity((buf.len() / 16).max(16)),
        kids: Vec::with_capacity((buf.len() / 16).max(16)),
        branches: Vec::new(),
        params: Vec::new(),
        items: Vec::new(),
    };
    let ngroups = gv(v, 0)?;
    if ngroups < 0 {
        return Err(());
    }
    let mut i: usize = 1;
    for _g in 0..ngroups {
        if i + 4 > nint {
            return Err(());
        }
        let ty = gv(v, i)?;
        let n = gv(v, i + 1)?;
        let ns = gv(v, i + 2)?;
        let nk = gv(v, i + 3)?;
        i += 4;
        if ty < 0 || ty > 255 || n < 0 || ns < 0 || nk < 0 {
            return Err(());
        }
        let ns = ns as usize;
        let nk = nk as usize;
        let n = n as usize;
        let scal_start = i;
        let kids_start = scal_start.checked_add(ns).ok_or(())?;
        let group_end = kids_start.checked_add(nk).ok_or(())?;
        if group_end > nint {
            return Err(());
        }
        let base_handles = arena.nodes.len();
        let mut sp: usize = 0;
        let mut kp: usize = 0;
        let mut made = 0usize;
        while made < n {
            let mut node = Node {
                ty: ty as u8,
                flags: 0,
                line: 0,
                s1: 0,
                s2: 0,
                kstart: 0,
                klen: 0,
                e1: 0,
                e2: 0,
                e3: 0,
            };
            let mut kn: usize = 0;
            macro_rules! sc {
                () => {{
                    if sp >= ns {
                        return Err(());
                    }
                    let z = gv(v, scal_start + sp)?;
                    sp += 1;
                    z
                }};
            }
            match ty as u8 {
                T_NAME => {
                    node.s1 = check_str(sc!(), count)?;
                    node.line = sc!();
                }
                T_CALL => {
                    node.s1 = check_str(sc!(), count)?;
                    node.line = sc!();
                    let nargs = sc!();
                    if nargs < 0 {
                        return Err(());
                    }
                    kn = nargs as usize;
                }
                T_LITERAL => {
                    let kind = sc!();
                    if !(0..=5).contains(&kind) {
                        return Err(());
                    }
                    node.flags = kind as u8;
                    node.s1 = check_str(sc!(), count)?;
                    node.line = sc!();
                }
                T_BINARY => {
                    let op = sc!();
                    if !(0..=12).contains(&op) {
                        return Err(());
                    }
                    node.flags = op as u8;
                    node.line = sc!();
                    kn = 2;
                }
                T_UNARY => {
                    let op = sc!();
                    if !(0..=12).contains(&op) {
                        return Err(());
                    }
                    node.flags = op as u8;
                    node.line = sc!();
                    kn = 1;
                }
                T_PAREN => {
                    node.line = sc!();
                    kn = 1;
                }
                T_INDEX => {
                    node.line = sc!();
                    kn = 2;
                }
                T_FUNCREF => {
                    node.s1 = check_str(sc!(), count)?;
                    node.line = sc!();
                }
                T_SET => {
                    node.line = sc!();
                    let _c = sc!();
                    kn = 2;
                }
                T_CALLSTMT | T_EXITWHEN | T_RETURN => {
                    node.line = sc!();
                    let _c = sc!();
                    kn = 1;
                }
                T_COMMENT => {
                    node.s1 = check_str(sc!(), count)?;
                    node.line = sc!();
                }
                T_DEBUG => {
                    node.line = sc!();
                    kn = 1;
                }
                T_LOOP => {
                    node.line = sc!();
                    let _c = sc!();
                    let _end_line = sc!();
                    let _ec = sc!();
                    let nb = sc!();
                    if nb < 0 {
                        return Err(());
                    }
                    kn = nb as usize;
                }
                T_IF => {
                    node.line = sc!();
                    let _c = sc!();
                    let _end_line = sc!();
                    let _ec = sc!();
                    let nb = sc!();
                    if nb < 0 {
                        return Err(());
                    }
                    let nb = nb as usize;
                    let mut meta = Vec::with_capacity(nb);
                    let mut need_kids = 0usize;
                    for _b in 0..nb {
                        let has = sc!();
                        let nbody = sc!();
                        let _bl = sc!();
                        let _bc = sc!();
                        if nbody < 0 {
                            return Err(());
                        }
                        if has != 0 {
                            need_kids += 1;
                        }
                        need_kids += nbody as usize;
                        meta.push((has != 0, nbody as usize));
                    }
                    let kstart = arena.kids.len();
                    let mut off = 0usize;
                    let bstart = arena.branches.len();
                    for (has, nbody) in meta {
                        let (cond, body_off) = if has {
                            let c = gv(v, kids_start + kp + off)?;
                            (check_kid(c, base_handles)?, {
                                off += 1;
                                off
                            })
                        } else {
                            (0, off)
                        };
                        let body_start = kstart + body_off;
                        off += nbody;
                        arena.branches.push(Branch {
                            cond,
                            body_start: body_start as u32,
                            body_len: nbody as u32,
                        });
                    }
                    if off != need_kids || kp + off > nk {
                        return Err(());
                    }
                    for q in 0..off {
                        let k = gv(v, kids_start + kp + q)?;
                        check_kid(k, base_handles)?;
                        arena.kids.push(k);
                    }
                    kp += off;
                    node.kstart = kstart as u32;
                    node.klen = off as u32;
                    node.e1 = bstart as u32;
                    node.e2 = nb as u32;
                    arena.nodes.push(node);
                    made += 1;
                    continue;
                }
                T_LOCAL => {
                    node.s1 = check_str(sc!(), count)?;
                    node.s2 = check_str(sc!(), count)?;
                    let is_array = sc!();
                    node.flags = if is_array != 0 { 1 } else { 0 };
                    node.line = sc!();
                    let _c = sc!();
                    let m = sc!();
                    if m < 0 {
                        return Err(());
                    }
                    for _ in 0..m {
                        check_str(sc!(), count)?;
                    }
                    kn = 1;
                }
                T_GLOBAL => {
                    node.s1 = check_str(sc!(), count)?;
                    node.s2 = check_str(sc!(), count)?;
                    let is_array = sc!();
                    let is_const = sc!();
                    node.flags = (if is_array != 0 { 1 } else { 0 }) | (if is_const != 0 { 2 } else { 0 });
                    node.line = sc!();
                    let _c = sc!();
                    let m = sc!();
                    if m < 0 {
                        return Err(());
                    }
                    for _ in 0..m {
                        check_str(sc!(), count)?;
                    }
                    kn = 1;
                }
                T_FUNCTION => {
                    node.s1 = check_str(sc!(), count)?;
                    node.line = sc!();
                    let _end_line = sc!();
                    let is_native = sc!();
                    let is_const = sc!();
                    node.flags = (if is_native != 0 { 1 } else { 0 }) | (if is_const != 0 { 2 } else { 0 });
                    let _c = sc!();
                    let _ec = sc!();
                    node.s2 = check_str(sc!(), count)?;
                    let nparams = sc!();
                    if nparams < 0 {
                        return Err(());
                    }
                    let pstart = arena.params.len();
                    for _ in 0..nparams {
                        let _t = check_str(sc!(), count)?;
                        let nm = check_str(sc!(), count)?;
                        arena.params.push(nm);
                    }
                    let m = sc!();
                    if m < 0 {
                        return Err(());
                    }
                    for _ in 0..m {
                        check_str(sc!(), count)?;
                    }
                    let nlocals = sc!();
                    let nbody = sc!();
                    if nlocals < 0 || nbody < 0 {
                        return Err(());
                    }
                    node.e1 = nlocals as u32;
                    node.e2 = pstart as u32;
                    node.e3 = nparams as u32;
                    kn = nlocals as usize + nbody as usize;
                }
                T_GLOBALS => {
                    node.line = sc!();
                    let _end_line = sc!();
                    let _c = sc!();
                    let _ec = sc!();
                    let m = sc!();
                    if m < 0 {
                        return Err(());
                    }
                    for _ in 0..m {
                        check_str(sc!(), count)?;
                    }
                    let m = sc!();
                    if m < 0 {
                        return Err(());
                    }
                    for _ in 0..m {
                        check_str(sc!(), count)?;
                    }
                    let nd = sc!();
                    if nd < 0 {
                        return Err(());
                    }
                    kn = nd as usize;
                }
                T_TYPE => {
                    node.s1 = check_str(sc!(), count)?;
                    node.s2 = check_str(sc!(), count)?;
                    node.line = sc!();
                    let _c = sc!();
                    let m = sc!();
                    if m < 0 {
                        return Err(());
                    }
                    for _ in 0..m {
                        check_str(sc!(), count)?;
                    }
                }
                _ => return Err(()),
            }
            if kp + kn > nk {
                return Err(());
            }
            let kstart = arena.kids.len();
            for q in 0..kn {
                let k = gv(v, kids_start + kp + q)?;
                check_kid(k, base_handles)?;
                arena.kids.push(k);
            }
            kp += kn;
            node.kstart = kstart as u32;
            node.klen = kn as u32;
            arena.nodes.push(node);
            made += 1;
        }
        if sp != ns || kp != nk {
            return Err(());
        }
        i = group_end;
    }
    if i >= nint {
        return Err(());
    }
    let k = gv(v, i)?;
    if k < 0 {
        return Err(());
    }
    let k = k as usize;
    i += 1;
    if i + 2 * k > nint {
        return Err(());
    }
    for q in 0..2 * k {
        if q % 2 == 0 {
            check_str(gv(v, i + q)?, count)?;
        }
    }
    i += 2 * k;
    if i >= nint {
        return Err(());
    }
    let k = gv(v, i)?;
    if k < 0 {
        return Err(());
    }
    let k = k as usize;
    i += 1;
    if i + k > nint {
        return Err(());
    }
    for q in 0..k {
        check_str(gv(v, i + q)?, count)?;
    }
    i += k;
    if i >= nint {
        return Err(());
    }
    let nitems = gv(v, i)?;
    if nitems < 0 {
        return Err(());
    }
    let nitems = nitems as usize;
    i += 1;
    if i + nitems > nint {
        return Err(());
    }
    let nh = arena.nodes.len();
    for q in 0..nitems {
        let h = gv(v, i + q)?;
        check_kid(h, nh)?;
        if h == 0 {
            return Err(());
        }
        arena.items.push(h);
    }
    for &it in &arena.items {
        let n = arena.node(it);
        match n.ty {
            T_FUNCTION | T_TYPE => {}
            T_GLOBALS => {
                for &h in arena.kids_of(it) {
                    if h <= 0 || arena.node(h).ty != T_GLOBAL {
                        return Err(());
                    }
                }
            }
            _ => return Err(()),
        }
    }
    Ok(arena)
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

fn expr(a: &Arena, ir: &mut Ir, h: i32) -> Result<ExprId, ()> {
    if h <= 0 {
        return Err(());
    }
    let n = *a.node(h);
    let ks = a.kids_of(h);
    match n.ty {
        T_NAME => {
            let s = ir.intern(a.string(n.s1));
            Ok(ir.add_expr(EOp::Name, Vec::new(), Some(s), Val::None, None))
        }
        T_CALL => {
            let mut kids = Vec::with_capacity(ks.len());
            for &k in ks {
                kids.push(expr(a, ir, k)?);
            }
            let s = ir.intern(a.string(n.s1));
            Ok(ir.add_expr(EOp::Call, kids, Some(s), Val::None, None))
        }
        T_LITERAL => {
            let text = a.string(n.s1);
            match n.flags {
                LIT_STRING => {
                    let body = if text.len() >= 2 { &text[1..text.len() - 1] } else { &text[..0] };
                    let val = crate::jass_parse::unescape(body);
                    let s = ir.intern(&val);
                    Ok(ir.add_expr(EOp::Str, Vec::new(), None, Val::Str(s), None))
                }
                LIT_INTEGER => match crate::jass_parse::int_value(text) {
                    Some(v) => Ok(ir.add_expr(EOp::Int, Vec::new(), None, Val::Int(v), None)),
                    None => Err(()),
                },
                LIT_BOOLEAN => {
                    let v = text == b"true";
                    Ok(ir.add_expr(EOp::Bool, Vec::new(), None, Val::Bool(v), None))
                }
                _ => Ok(ir.add_expr(EOp::Other, Vec::new(), None, Val::None, None)),
            }
        }
        T_BINARY => {
            if ks.len() != 2 {
                return Err(());
            }
            let l = expr(a, ir, ks[0])?;
            let r = expr(a, ir, ks[1])?;
            let (eop, txt): (EOp, &[u8]) = match n.flags {
                OP_AND => (EOp::And, b"and"),
                OP_OR => (EOp::Or, b"or"),
                OP_EQ => (EOp::Eq, b"=="),
                OP_NE => (EOp::Ne, b"!="),
                OP_LT => (EOp::Lt, b"<"),
                OP_LE => (EOp::Le, b"<="),
                OP_GT => (EOp::Gt, b">"),
                OP_GE => (EOp::Ge, b">="),
                op => (EOp::Other, op_text(op)),
            };
            let nm = ir.intern(txt);
            Ok(ir.add_expr(eop, vec![l, r], Some(nm), Val::None, None))
        }
        T_UNARY => {
            if ks.len() != 1 {
                return Err(());
            }
            let k = expr(a, ir, ks[0])?;
            let txt = op_text(n.flags);
            let nm = ir.intern(txt);
            let eop = if n.flags == OP_NOT { EOp::Not } else { EOp::Other };
            Ok(ir.add_expr(eop, vec![k], Some(nm), Val::None, None))
        }
        T_PAREN => {
            if ks.len() != 1 {
                return Err(());
            }
            expr(a, ir, ks[0])
        }
        T_FUNCREF => {
            let s = ir.intern(a.string(n.s1));
            Ok(ir.add_expr(EOp::Ref, Vec::new(), Some(s), Val::None, None))
        }
        T_INDEX => {
            if ks.len() != 2 {
                return Err(());
            }
            let k = expr(a, ir, ks[1])?;
            Ok(ir.add_expr(EOp::Other, vec![k], None, Val::None, None))
        }
        _ => Err(()),
    }
}

fn block(a: &Arena, ir: &mut Ir, body: &[i32]) -> Result<BlockId, ()> {
    let mut ids = Vec::with_capacity(body.len());
    for &s in body {
        ids.push(stmt(a, ir, s)?);
    }
    Ok(ir.add_block(ids))
}

fn stmt(a: &Arena, ir: &mut Ir, h: i32) -> Result<StmtId, ()> {
    if h <= 0 {
        return Err(());
    }
    let n = *a.node(h);
    if n.line < 0 {
        return Err(());
    }
    let line = n.line as u32;
    let ks = a.kids_of(h);
    let base = |op, exprs, branches, body, name| Stmt {
        op,
        exprs,
        branches,
        body,
        name,
        line,
        flat: Vec::new(),
    };
    match n.ty {
        T_SET => {
            if ks.len() != 2 {
                return Err(());
            }
            let target = ks[0];
            let value = ks[1];
            if target > 0 && a.node(target).ty == T_NAME {
                let v = expr(a, ir, value)?;
                let name = a.string(a.node(target).s1);
                let name = ir.intern(name);
                Ok(ir.add_stmt(base(SOp::Set, vec![v], Vec::new(), None, Some(name))))
            } else {
                let t = expr(a, ir, target)?;
                let v = expr(a, ir, value)?;
                Ok(ir.add_stmt(base(SOp::Other, vec![t, v], Vec::new(), None, None)))
            }
        }
        T_CALLSTMT => {
            if ks.len() != 1 {
                return Err(());
            }
            let c = expr(a, ir, ks[0])?;
            Ok(ir.add_stmt(base(SOp::Call, vec![c], Vec::new(), None, None)))
        }
        T_IF => {
            let bstart = n.e1 as usize;
            let bn = n.e2 as usize;
            if bstart + bn > a.branches.len() {
                return Err(());
            }
            let mut branches = Vec::with_capacity(bn);
            for b in &a.branches[bstart..bstart + bn] {
                let c = if b.cond > 0 { Some(expr(a, ir, b.cond)?) } else { None };
                let bs = b.body_start as usize;
                let bl = b.body_len as usize;
                if bs + bl > a.kids.len() {
                    return Err(());
                }
                let bd = block(a, ir, &a.kids[bs..bs + bl])?;
                branches.push((c, bd));
            }
            Ok(ir.add_stmt(base(SOp::If, Vec::new(), branches, None, None)))
        }
        T_LOOP => {
            let bd = block(a, ir, ks)?;
            Ok(ir.add_stmt(base(SOp::Loop, Vec::new(), Vec::new(), Some(bd), None)))
        }
        T_EXITWHEN => {
            if ks.len() != 1 {
                return Err(());
            }
            let c = expr(a, ir, ks[0])?;
            Ok(ir.add_stmt(base(SOp::ExitWhen, vec![c], Vec::new(), None, None)))
        }
        T_RETURN => {
            if ks.len() != 1 {
                return Err(());
            }
            let exprs = if ks[0] > 0 { vec![expr(a, ir, ks[0])?] } else { Vec::new() };
            Ok(ir.add_stmt(base(SOp::Return, exprs, Vec::new(), None, None)))
        }
        T_COMMENT => Ok(ir.add_stmt(base(SOp::Comment, Vec::new(), Vec::new(), None, None))),
        T_DEBUG => {
            if ks.len() != 1 {
                return Err(());
            }
            stmt(a, ir, ks[0])
        }
        _ => Err(()),
    }
}

pub(crate) fn to_ir(stream: &[u8], ir: &mut Ir) -> Result<(), ()> {
    let a = decode(stream)?;
    ir.exprs.reserve(a.nodes.len());
    ir.stmts.reserve(a.nodes.len() / 4);
    ir.blocks.reserve(a.nodes.len() / 16);
    ir.units.reserve(a.items.len());
    ir.strings.reserve(a.ranges.len());
    ir.str_map.reserve(a.ranges.len());
    for &it in &a.items {
        let n = *a.node(it);
        if n.ty != T_FUNCTION || n.flags & 1 != 0 {
            continue;
        }
        let name = ir.intern(a.string(n.s1));
        if ir.func_index.contains_key(&name) {
            continue;
        }
        let mut params = Vec::with_capacity(n.e3 as usize);
        let pstart = n.e2 as usize;
        let np = n.e3 as usize;
        if pstart + np > a.params.len() {
            return Err(());
        }
        for &p in &a.params[pstart..pstart + np] {
            params.push(ir.intern(a.string(p)));
        }
        let mut locals: HashSet<StrId> = params.iter().copied().collect();
        let ks = a.kids_of(it);
        let nlocals = n.e1 as usize;
        if nlocals > ks.len() {
            return Err(());
        }
        let mut body_ids = Vec::with_capacity(ks.len());
        for &lh in &ks[..nlocals] {
            let ln = *a.node(lh);
            if ln.ty != T_LOCAL || ln.line < 0 {
                return Err(());
            }
            let dname = ir.intern(a.local_name(&ln));
            let init = a.kids_of(lh).first().copied().unwrap_or(0);
            let exprs = if init > 0 { vec![expr(&a, ir, init)?] } else { Vec::new() };
            locals.insert(dname);
            body_ids.push(ir.add_stmt(Stmt {
                op: SOp::Local,
                exprs,
                branches: Vec::new(),
                body: None,
                name: Some(dname),
                line: ln.line as u32,
                flat: Vec::new(),
            }));
        }
        for &sh in &ks[nlocals..] {
            body_ids.push(stmt(&a, ir, sh)?);
        }
        let body = ir.add_block(body_ids);
        let boolean = a.string(n.s2) == b"boolean";
        let uid = ir.units.len() as u32;
        ir.func_index.insert(name, uid);
        ir.add_unit(Unit {
            name,
            params,
            locals,
            body,
            boolean,
            line: n.line as u32,
            deep_block: 0,
            deep_plain: 0,
        });
    }
    for &it in &a.items {
        let n = *a.node(it);
        if n.ty != T_GLOBALS {
            continue;
        }
        for &gh in a.kids_of(it) {
            let gn = *a.node(gh);
            if gn.ty != T_GLOBAL || gn.flags & 1 != 0 || gn.flags & 2 != 0 || a.string(gn.s2) != b"boolean" {
                continue;
            }
            let name = ir.intern(a.local_name(&gn));
            let init = a.kids_of(gh).first().copied().unwrap_or(0);
            let init = if init > 0 { Some(expr(&a, ir, init)?) } else { None };
            ir.globals.insert(name, init);
        }
    }
    Ok(())
}

impl Arena<'_> {
    #[inline]
    fn local_name(&self, n: &Node) -> &[u8] {
        self.string(n.s1)
    }
}
