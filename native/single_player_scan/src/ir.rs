// The expression and statement tree, the string interner and the cached flat and deep lists in Rust.
use std::collections::HashMap as StdHashMap;
use std::collections::HashSet as StdHashSet;
use std::hash::{BuildHasherDefault, Hasher};

#[derive(Default, Clone, Copy)]
pub struct FxHasher(u64);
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
    fn write_u32(&mut self, i: u32) {
        self.add(i as u64);
    }
    #[inline]
    fn write_u64(&mut self, i: u64) {
        self.add(i);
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
pub type HashMap<K, V> = StdHashMap<K, V, BuildHasherDefault<FxHasher>>;
pub type HashSet<K> = StdHashSet<K, BuildHasherDefault<FxHasher>>;

pub type StrId = u32;
pub type ExprId = u32;
pub type StmtId = u32;
pub type UnitId = u32;
pub type BlockId = u32;

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum EOp {
    Call,
    Name,
    Not,
    And,
    Or,
    Eq,
    Ne,
    Lt,
    Le,
    Gt,
    Ge,
    Bool,
    Str,
    Int,
    Ref,
    Func,
    Other,
}

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Val {
    None,
    Bool(bool),
    Int(i64),
    Str(StrId),
}

#[derive(Clone, Debug)]
pub struct Expr {
    pub op: EOp,
    pub kids: Vec<ExprId>,
    pub name: Option<StrId>,
    pub value: Val,
    pub body: Option<BlockId>,
}

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum SOp {
    Set,
    Local,
    Call,
    If,
    Loop,
    ExitWhen,
    Return,
    Other,
    Def,
    Comment,
}

#[derive(Clone, Debug)]
pub struct Stmt {
    pub op: SOp,
    pub exprs: Vec<ExprId>,
    pub branches: Vec<(Option<ExprId>, BlockId)>,
    pub body: Option<BlockId>,
    pub name: Option<StrId>,
    pub line: u32,
    pub flat: Vec<ExprId>,
}

pub struct Unit {
    pub name: StrId,
    pub params: Vec<StrId>,
    pub locals: HashSet<StrId>,
    pub body: BlockId,
    pub boolean: bool,
    pub line: u32,
    pub deep_block: BlockId,
    pub deep_plain: BlockId,
}

pub struct Ir {
    pub strings: Vec<Vec<u8>>,
    pub str_map: HashMap<Vec<u8>, StrId>,
    pub exprs: Vec<Expr>,
    pub stmts: Vec<Stmt>,
    pub blocks: Vec<Vec<StmtId>>,
    pub units: Vec<Unit>,
    pub n_funcs: usize,
    pub func_index: HashMap<StrId, UnitId>,
    pub globals: HashMap<StrId, Option<ExprId>>,
    pub lang_lua: bool,
    pub empty: StrId,
}

impl Ir {
    pub fn new(lang_lua: bool) -> Ir {
        let mut ir = Ir {
            strings: Vec::new(),
            str_map: HashMap::default(),
            exprs: Vec::new(),
            stmts: Vec::new(),
            blocks: Vec::new(),
            units: Vec::new(),
            n_funcs: 0,
            func_index: HashMap::default(),
            globals: HashMap::default(),
            lang_lua,
            empty: 0,
        };
        ir.empty = ir.intern(b"");
        ir.blocks.push(Vec::new());
        ir
    }

    pub fn intern(&mut self, b: &[u8]) -> StrId {
        if let Some(&id) = self.str_map.get(b) {
            return id;
        }
        let id = self.strings.len() as StrId;
        self.strings.push(b.to_vec());
        self.str_map.insert(b.to_vec(), id);
        id
    }

    #[inline]
    pub fn sbytes(&self, id: StrId) -> &[u8] {
        &self.strings[id as usize]
    }

    pub fn add_expr(
        &mut self,
        op: EOp,
        kids: Vec<ExprId>,
        name: Option<StrId>,
        value: Val,
        body: Option<BlockId>,
    ) -> ExprId {
        let id = self.exprs.len() as ExprId;
        self.exprs.push(Expr { op, kids, name, value, body });
        id
    }

    pub fn add_stmt(&mut self, mut s: Stmt) -> StmtId {
        s.flat = Vec::new();
        let id = self.stmts.len() as StmtId;
        self.stmts.push(s);
        id
    }

    pub fn add_block(&mut self, stmts: Vec<StmtId>) -> BlockId {
        let id = self.blocks.len() as BlockId;
        self.blocks.push(stmts);
        id
    }

    pub fn add_unit(&mut self, u: Unit) {
        self.units.push(u);
    }

    pub fn finish(&mut self) {
        let mut flats: Vec<Vec<ExprId>> = Vec::with_capacity(self.stmts.len());
        for s in &self.stmts {
            let mut out = Vec::new();
            let push_expr = |e: ExprId, out: &mut Vec<ExprId>| {
                let mut stack = vec![e];
                while let Some(x) = stack.pop() {
                    out.push(x);
                    let kids = &self.exprs[x as usize].kids;
                    for &k in kids.iter().rev() {
                        stack.push(k);
                    }
                }
            };
            for &e in &s.exprs {
                push_expr(e, &mut out);
            }
            if s.op == SOp::If {
                for (c, _b) in &s.branches {
                    if let Some(c) = *c {
                        push_expr(c, &mut out);
                    }
                }
            }
            flats.push(out);
        }
        for (s, f) in self.stmts.iter_mut().zip(flats.into_iter()) {
            s.flat = f;
        }
        let inline = self.lang_lua;
        if inline {
            let mut deep_block = Vec::with_capacity(self.units.len());
            let mut deep_plain = Vec::with_capacity(self.units.len());
            for u in &self.units {
                deep_block.push(deep_list(self, u.body, 0, true));
                deep_plain.push(deep_list(self, u.body, 0, false));
            }
            for (u, list) in self.units.iter_mut().zip(deep_block.into_iter()) {
                u.deep_block = self.blocks.len() as BlockId;
                self.blocks.push(list);
            }
            for (u, list) in self.units.iter_mut().zip(deep_plain.into_iter()) {
                u.deep_plain = self.blocks.len() as BlockId;
                self.blocks.push(list);
            }
        } else {
            let lists: Vec<Vec<StmtId>> = self.units.iter().map(|u| deep_list(self, u.body, 0, false)).collect();
            for (u, list) in self.units.iter_mut().zip(lists.into_iter()) {
                let id = self.blocks.len() as BlockId;
                self.blocks.push(list);
                u.deep_block = id;
                u.deep_plain = id;
            }
        }
        self.n_funcs = if self.lang_lua {
            self.units.len().saturating_sub(1)
        } else {
            self.units.len()
        };
    }

    pub fn deep_region(&self, block: BlockId, start: usize, inline: bool) -> Vec<StmtId> {
        deep_list(self, block, start, inline)
    }
}

fn deep_list(ir: &Ir, block: BlockId, start: usize, inline: bool) -> Vec<StmtId> {
    let body = &ir.blocks[block as usize];
    let mut out = Vec::new();
    let mut stack: Vec<StmtId> = body[start..].iter().rev().copied().collect();
    while let Some(sid) = stack.pop() {
        out.push(sid);
        let st = &ir.stmts[sid as usize];
        match st.op {
            SOp::If => {
                for (_c, b) in st.branches.iter().rev() {
                    for &x in ir.blocks[*b as usize].iter().rev() {
                        stack.push(x);
                    }
                }
            }
            SOp::Loop => {
                if let Some(b) = st.body {
                    for &x in ir.blocks[b as usize].iter().rev() {
                        stack.push(x);
                    }
                }
            }
            _ => {}
        }
        if inline {
            for &xid in &st.flat {
                let ex = &ir.exprs[xid as usize];
                if ex.op == EOp::Func {
                    if let Some(b) = ex.body {
                        for &x in ir.blocks[b as usize].iter().rev() {
                            stack.push(x);
                        }
                    }
                }
            }
        }
    }
    out
}
