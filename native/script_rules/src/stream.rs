// The JASS tree stream decoder of jass_parse_tree in Rust.
pub const T_NAME: u8 = 1;
pub const T_CALL: u8 = 2;
pub const T_LITERAL: u8 = 3;
pub const T_BINARY: u8 = 4;
pub const T_UNARY: u8 = 5;
pub const T_PAREN: u8 = 6;
pub const T_INDEX: u8 = 7;
pub const T_FUNCREF: u8 = 8;
pub const T_SET: u8 = 10;
pub const T_CALLSTMT: u8 = 11;
pub const T_EXITWHEN: u8 = 12;
pub const T_RETURN: u8 = 13;
pub const T_COMMENT: u8 = 14;
pub const T_DEBUG: u8 = 15;
pub const T_LOOP: u8 = 16;
pub const T_IF: u8 = 17;
pub const T_LOCAL: u8 = 20;
pub const T_GLOBAL: u8 = 21;
pub const T_FUNCTION: u8 = 22;
pub const T_GLOBALS: u8 = 23;
pub const T_TYPE: u8 = 24;

pub const LIT_INTEGER: u8 = 0;
pub const LIT_REAL: u8 = 1;
pub const LIT_STRING: u8 = 2;
pub const LIT_NULL: u8 = 5;

pub const OP_AND: u8 = 0;
pub const OP_OR: u8 = 1;
pub const OP_EQ: u8 = 2;
pub const OP_NE: u8 = 3;
pub const OP_LT: u8 = 4;
pub const OP_LE: u8 = 5;
pub const OP_GT: u8 = 6;
pub const OP_GE: u8 = 7;
pub const OP_ADD: u8 = 8;
pub const OP_SUB: u8 = 9;
pub const OP_MUL: u8 = 10;
pub const OP_DIV: u8 = 11;
pub const OP_NOT: u8 = 12;

#[derive(Clone, Copy)]
pub struct Node {
    pub ty: u8,
    pub flags: u8,
    pub line: i32,
    pub end_line: i32,
    pub s1: u32,
    pub s2: u32,
    pub kstart: u32,
    pub klen: u32,
    pub e1: u32,
    pub e2: u32,
    pub e3: u32,
}

#[derive(Clone, Copy)]
pub struct Branch {
    pub cond: i32,
    pub body_start: u32,
    pub body_len: u32,
}

pub struct Arena {
    pub blob: Vec<u8>,
    pub ranges: Vec<(u32, u32)>,
    pub nodes: Vec<Node>,
    pub kids: Vec<i32>,
    pub branches: Vec<Branch>,
    pub params: Vec<u32>,
    pub items: Vec<i32>,
    pub functions: Vec<i32>,
    pub natives: Vec<i32>,
    pub globals: Vec<i32>,
}

fn gv(v: &[u8], idx: usize) -> Result<i32, ()> {
    let p = idx.checked_mul(4).ok_or(())?;
    if p + 4 > v.len() {
        return Err(());
    }
    Ok(i32::from_le_bytes([v[p], v[p + 1], v[p + 2], v[p + 3]]))
}

impl Arena {
    fn s(&self, idx: u32) -> &[u8] {
        if idx == 0 {
            return b"";
        }
        let r = self.ranges[(idx - 1) as usize];
        &self.blob[r.0 as usize..r.1 as usize]
    }
    pub fn string(&self, idx: u32) -> &[u8] {
        self.s(idx)
    }
    pub fn node(&self, h: i32) -> &Node {
        &self.nodes[(h - 1) as usize]
    }
    pub fn kids_of(&self, h: i32) -> &[i32] {
        if h <= 0 {
            return &[];
        }
        let n = &self.nodes[(h - 1) as usize];
        &self.kids[n.kstart as usize..(n.kstart + n.klen) as usize]
    }
    pub fn func_name(&self, h: i32) -> &[u8] {
        self.s(self.node(h).s1)
    }
    pub fn func_nlocals(&self, h: i32) -> usize {
        self.node(h).e1 as usize
    }
    pub fn func_body(&self, h: i32) -> &[i32] {
        let n = self.node(h);
        let start = (n.kstart + n.e1) as usize;
        let len = n.klen as usize - n.e1 as usize;
        &self.kids[start..start + len]
    }
    pub fn func_param_names(&self, h: i32) -> &[u32] {
        let n = self.node(h);
        let start = n.e2 as usize;
        let len = n.e3 as usize;
        &self.params[start..start + len]
    }
    pub fn local_name(&self, h: i32) -> &[u8] {
        let n = self.node(h);
        self.s(n.s1)
    }
    pub fn local_type(&self, h: i32) -> &[u8] {
        let n = self.node(h);
        self.s(n.s2)
    }
    pub fn branch_list(&self, h: i32) -> &[Branch] {
        let n = self.node(h);
        &self.branches[n.e1 as usize..(n.e1 + n.e2) as usize]
    }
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

pub fn decode(buf: &[u8]) -> Result<Arena, ()> {
    if buf.len() < 8 {
        return Err(());
    }
    let count = u32::from_le_bytes([buf[0], buf[1], buf[2], buf[3]]) as usize;
    let need = 4usize.checked_add(count.checked_add(1).ok_or(())?.checked_mul(4).ok_or(())?).ok_or(())?;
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
    let blob = buf[blob_start..blob_end].to_vec();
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
        functions: Vec::new(),
        natives: Vec::new(),
        globals: Vec::new(),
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
                end_line: 0,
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
                    node.end_line = sc!();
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
                    node.end_line = sc!();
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
                            (check_kid(c, base_handles)?, { off += 1; off })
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
                    node.e3 = 0;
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
                    node.end_line = sc!();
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
                    node.end_line = sc!();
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
        sp_check(sp, ns)?;
        if kp != nk {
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
            T_FUNCTION => {
                if n.flags & 1 != 0 {
                    arena.natives.push(it);
                } else {
                    arena.functions.push(it);
                }
            }
            T_GLOBALS => {
                let ks = arena.kids_of(it).to_vec();
                for h in ks {
                    if arena.node(h).ty != T_GLOBAL {
                        return Err(());
                    }
                    arena.globals.push(h);
                }
            }
            T_TYPE => {}
            _ => return Err(()),
        }
    }
    Ok(arena)
}

fn sp_check(sp: usize, ns: usize) -> Result<(), ()> {
    if sp == ns {
        Ok(())
    } else {
        Err(())
    }
}
