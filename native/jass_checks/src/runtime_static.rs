// The static file-name pass of runtime_names.file_names over the parsed JASS tree in Rust, the same result as the Python.
use std::collections::HashMap;
use std::hash::BuildHasherDefault;

use super::{give, input, on_big_stack, parse_cached, ue, CachedTree, Decl, E, IfS, Item, LK, Script, S, St, P};

type FxMap<K, V> = HashMap<K, V, BuildHasherDefault<super::FxHasher>>;
type FxSet<K> = std::collections::HashSet<K, BuildHasherDefault<super::FxHasher>>;

struct Table {
    names: FxMap<Vec<u8>, usize>,
    pairs: Vec<Vec<(u32, u32)>>,
}

fn parse_table(raw: &[u8]) -> Option<Table> {
    let mut p = 0usize;
    let u32_at = |b: &[u8], p: &mut usize| -> Option<u32> {
        if *p + 4 > b.len() {
            return None;
        }
        let v = u32::from_le_bytes([b[*p], b[*p + 1], b[*p + 2], b[*p + 3]]);
        *p += 4;
        Some(v)
    };
    let n = u32_at(raw, &mut p)? as usize;
    let mut names = FxMap::default();
    let mut pairs = Vec::with_capacity(n);
    for j in 0..n {
        let nl = u32_at(raw, &mut p)? as usize;
        if p + nl > raw.len() {
            return None;
        }
        let name = raw[p..p + nl].to_vec();
        p += nl;
        let np = u32_at(raw, &mut p)? as usize;
        if p + np * 8 > raw.len() {
            return None;
        }
        let mut ps = Vec::with_capacity(np);
        for _ in 0..np {
            let idx = u32_at(raw, &mut p)?;
            let kind = u32_at(raw, &mut p)?;
            ps.push((idx, kind));
        }
        names.insert(name, j);
        pairs.push(ps);
    }
    Some(Table { names, pairs })
}

fn unescape(body: &[u8]) -> Vec<u8> {
    let mut out = Vec::with_capacity(body.len());
    let mut i = 0usize;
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

fn unescape_token(raw: &[u8]) -> Vec<u8> {
    if raw.len() < 2 {
        return Vec::new();
    }
    unescape(&raw[1..raw.len() - 1])
}

#[derive(Clone, Copy)]
struct FuncInfo<'a> {
    params: &'a [(S<'static>, S<'static>)],
    locals: &'a [Decl<'static>],
}

struct Template {
    expr: P<'static>,
    native: u32,
    kind: u32,
    line: u32,
}

struct Site<'a> {
    caller: &'a [u8],
    call: P<'static>,
}

struct LitOut {
    name: Vec<u8>,
    native: u32,
    kind: u32,
    fname: Vec<u8>,
    line: u32,
}

struct GroundOut {
    src: Vec<u8>,
    native: u32,
    kind: u32,
    fname: Vec<u8>,
    line: u32,
    how: u32,
}

struct Analyzer<'a> {
    table: &'a Table,
    funcs: FxMap<&'a [u8], FuncInfo<'a>>,
    globals: FxSet<&'a [u8]>,
    templates: FxMap<&'a [u8], Vec<Template>>,
    tpl_order: Vec<&'a [u8]>,
    sites: FxMap<&'a [u8], Vec<Site<'a>>>,
    quoted: FxSet<&'a [u8]>,
    literals: Vec<LitOut>,
    ground: Vec<GroundOut>,
    unresolved: u32,
    done: FxSet<(&'a [u8], usize, usize)>,
    max_depth: u32,
    max_templates: u32,
    refused_deep: bool,
}

impl<'a> Analyzer<'a> {
    fn new(script: &'a Script<'static>, table: &'a Table, max_depth: u32, max_templates: u32) -> Analyzer<'a> {
        let mut funcs: FxMap<&'a [u8], FuncInfo<'a>> = FxMap::default();
        let mut globals: FxSet<&'a [u8]> = FxSet::default();
        for item in &script.items {
            match item {
                Item::Func(f) => {
                    if !f.is_native {
                        funcs.insert(&f.name[..], FuncInfo { params: &f.params, locals: &f.locals });
                    }
                }
                Item::Globals(g) => {
                    for d in &g.decls {
                        globals.insert(&d.name[..]);
                    }
                }
                _ => {}
            }
        }
        Analyzer {
            table,
            funcs,
            globals,
            templates: FxMap::default(),
            tpl_order: Vec::new(),
            sites: FxMap::default(),
            quoted: FxSet::default(),
            literals: Vec::new(),
            ground: Vec::new(),
            unresolved: 0,
            done: FxSet::default(),
            max_depth,
            max_templates,
            refused_deep: false,
        }
    }

    fn walk_expr(&mut self, e: &'a P<'static>, in_func: bool, fname: &'a [u8], fline: u32) {
        match &**e {
            E::Call(name, args, line) => {
                if in_func {
                    let cn: &'a [u8] = &name[..];
                    let table = self.table;
                    if !self.funcs.contains_key(cn) {
                        if let Some(&ni) = table.names.get(cn) {
                            let pairs = &table.pairs[ni];
                            let cline = if *line != 0 { *line } else { fline };
                            for &(idx, kind) in pairs {
                                let i = idx as usize;
                                if i < args.len() {
                                    self.classify(args[i].clone(), fname, ni as u32, kind, cline, 0, 0);
                                }
                            }
                        }
                    }
                    if self.funcs.contains_key(cn) && cn != fname {
                        self.sites.entry(cn).or_default().push(Site { caller: fname, call: e.clone() });
                    }
                }
                for a in args {
                    self.walk_expr(a, in_func, fname, fline);
                }
            }
            E::Lit(LK::Str, text, _) => {
                self.quoted.insert(&text[..]);
            }
            E::Index(b, i, _) => {
                self.walk_expr(b, in_func, fname, fline);
                self.walk_expr(i, in_func, fname, fline);
            }
            E::Unary(_, x, _) => self.walk_expr(x, in_func, fname, fline),
            E::Binary(_, l, r, _) => {
                self.walk_expr(l, in_func, fname, fline);
                self.walk_expr(r, in_func, fname, fline);
            }
            E::Paren(inner, _) => self.walk_expr(inner, in_func, fname, fline),
            E::Name(..) | E::FuncRef(..) | E::Lit(..) => {}
        }
    }

    fn walk_if(&mut self, s: &'a IfS<'static>, fname: &'a [u8], fline: u32) {
        for (cond, body) in &s.branches {
            if let Some(c) = cond {
                self.walk_expr(c, true, fname, fline);
            }
            for x in body {
                self.walk_stmt(x, fname, fline);
            }
        }
    }

    fn walk_stmt(&mut self, s: &'a St<'static>, fname: &'a [u8], fline: u32) {
        match s {
            St::Set { target, value, .. } => {
                self.walk_expr(target, true, fname, fline);
                self.walk_expr(value, true, fname, fline);
            }
            St::Call { call, .. } => self.walk_expr(call, true, fname, fline),
            St::If(ifs) => self.walk_if(ifs, fname, fline),
            St::Loop { body, .. } => {
                for x in body {
                    self.walk_stmt(x, fname, fline);
                }
            }
            St::Exit { cond, .. } => self.walk_expr(cond, true, fname, fline),
            St::Ret { value: Some(v), .. } => self.walk_expr(v, true, fname, fline),
            St::Debug { stmt, .. } => self.walk_stmt(stmt, fname, fline),
            St::Ret { value: None, .. } | St::Comment { .. } => {}
        }
    }

    fn walk_script(&mut self, script: &'a Script<'static>) {
        for item in &script.items {
            match item {
                Item::Globals(g) => {
                    for d in &g.decls {
                        if let Some(init) = &d.init {
                            self.walk_expr(init, false, b"", 0);
                        }
                    }
                }
                Item::Func(f) => {
                    for d in &f.locals {
                        if let Some(init) = &d.init {
                            self.walk_expr(init, true, &f.name[..], f.line);
                        }
                    }
                    for s in &f.body {
                        self.walk_stmt(s, &f.name[..], f.line);
                    }
                }
                Item::Type(_) => {}
            }
        }
    }

    fn classify(
        &mut self,
        expr: P<'static>,
        fname: &'a [u8],
        native: u32,
        kind: u32,
        line: u32,
        how: u32,
        depth: u32,
    ) {
        if self.refused_deep {
            return;
        }
        if let E::Lit(LK::Str, text, _) = &*expr {
            self.literals.push(LitOut {
                name: unescape_token(&text[..]),
                native,
                kind,
                fname: fname.to_vec(),
                line,
            });
            return;
        }
        let info = self.funcs.get(fname).copied();
        let params: &'a [(S<'static>, S<'static>)] = info.map_or(&[], |f| f.params);
        let locals: &'a [Decl<'static>] = info.map_or(&[], |f| f.locals);
        let mut has_param = false;
        let mut has_unknown = false;
        let mut stack: Vec<&E<'static>> = vec![&*expr];
        while let Some(x) = stack.pop() {
            match x {
                E::Name(n, _) => {
                    let nm = &n[..];
                    if nm == b"true" || nm == b"false" || nm == b"null" {
                        continue;
                    }
                    if !fname.is_empty() && info.is_some() {
                        if locals.iter().any(|d| &d.name[..] == nm) {
                            self.unresolved += 1;
                            return;
                        }
                        if params.iter().any(|(_, p)| &p[..] == nm) {
                            has_param = true;
                        }
                    }
                    if !self.globals.contains(nm) {
                        has_unknown = true;
                    }
                }
                E::Call(_, args, _) => {
                    for a in args.iter().rev() {
                        stack.push(&**a);
                    }
                }
                E::Index(b, i, _) => {
                    stack.push(&**i);
                    stack.push(&**b);
                }
                E::Unary(_, y, _) => stack.push(&**y),
                E::Binary(_, l, r, _) => {
                    stack.push(&**r);
                    stack.push(&**l);
                }
                E::Paren(inner, _) => stack.push(&**inner),
                E::Lit(..) | E::FuncRef(..) => {}
            }
        }
        if has_param {
            let cnt = self.templates.get(fname).map_or(0, |v| v.len());
            if depth < self.max_depth && cnt < self.max_templates as usize {
                if let Some(v) = self.templates.get_mut(fname) {
                    v.push(Template { expr, native, kind, line });
                } else {
                    self.tpl_order.push(fname);
                    self.templates.insert(fname, vec![Template { expr, native, kind, line }]);
                }
            } else {
                self.unresolved += 1;
            }
            return;
        }
        if has_unknown {
            self.unresolved += 1;
            return;
        }
        let mut src = Vec::new();
        ue(&expr, &mut src);
        if super::refused() {
            self.refused_deep = true;
            return;
        }
        self.ground.push(GroundOut { src, native, kind, fname: fname.to_vec(), line, how });
    }

    fn subst(e: &P<'static>, params: &[(S<'static>, S<'static>)], args: &[P<'static>]) -> P<'static> {
        match &**e {
            E::Name(n, _) => {
                let nm = &n[..];
                for k in (0..params.len()).rev() {
                    if &params[k].1[..] == nm {
                        return args[k].clone();
                    }
                }
                e.clone()
            }
            E::Call(name, a, line) => std::sync::Arc::new(E::Call(
                name.clone(),
                a.iter().map(|x| Self::subst(x, params, args)).collect(),
                *line,
            )),
            E::Binary(op, l, r, line) => std::sync::Arc::new(E::Binary(
                *op,
                Self::subst(l, params, args),
                Self::subst(r, params, args),
                *line,
            )),
            E::Unary(op, x, line) => std::sync::Arc::new(E::Unary(*op, Self::subst(x, params, args), *line)),
            E::Paren(inner, line) => std::sync::Arc::new(E::Paren(Self::subst(inner, params, args), *line)),
            E::Index(b, i, line) => std::sync::Arc::new(E::Index(
                Self::subst(b, params, args),
                Self::subst(i, params, args),
                *line,
            )),
            E::Lit(..) | E::FuncRef(..) => e.clone(),
        }
    }

    fn expand(&mut self) -> Result<(), ()> {
        if self.tpl_order.is_empty() {
            return Ok(());
        }
        for round in 0..self.max_depth {
            let mut grew = false;
            let nkeys = self.tpl_order.len();
            for li in 0..nkeys {
                let callee = self.tpl_order[li];
                let info = match self.funcs.get(callee).copied() {
                    Some(f) => f,
                    None => continue,
                };
                let nparams = info.params.len();
                let snapshot = self.templates.get(callee).map_or(0, |v| v.len());
                let mut ti = 0usize;
                while ti < snapshot {
                    let (expr, native, kind, tline) = {
                        let v = match self.templates.get(callee) {
                            Some(v) => v,
                            None => break,
                        };
                        let t = &v[ti];
                        (t.expr.clone(), t.native, t.kind, t.line)
                    };
                    let sites_len = self.sites.get(callee).map_or(0, |v| v.len());
                    for si in 0..sites_len {
                        let (caller, call) = {
                            let site = &self.sites.get(callee).unwrap()[si];
                            (site.caller, site.call.clone())
                        };
                        let (args_len, call_line) = match &*call {
                            E::Call(_, a, l) => (a.len(), *l),
                            _ => continue,
                        };
                        let key = (callee, std::sync::Arc::as_ptr(&expr) as usize,
                                   std::sync::Arc::as_ptr(&call) as usize);
                        if self.done.contains(&key) {
                            continue;
                        }
                        if args_len != nparams {
                            continue;
                        }
                        self.done.insert(key);
                        grew = true;
                        let newexpr = match &*call {
                            E::Call(_, args, _) => Self::subst(&expr, info.params, args),
                            _ => expr.clone(),
                        };
                        let cline = if call_line != 0 { call_line } else { tline };
                        self.classify(newexpr, caller, native, kind, cline, 1, round + 1);
                        if self.refused_deep {
                            return Err(());
                        }
                    }
                    ti += 1;
                }
            }
            if !grew {
                break;
            }
        }
        Ok(())
    }

    fn encode(&self) -> Vec<u8> {
        let mut out = Vec::with_capacity(4096);
        let put = |out: &mut Vec<u8>, v: u32| out.extend_from_slice(&v.to_le_bytes());
        put(&mut out, 0);
        put(&mut out, self.unresolved);
        put(&mut out, self.quoted.len() as u32);
        for raw in &self.quoted {
            let b = unescape_token(*raw);
            put(&mut out, b.len() as u32);
            out.extend_from_slice(&b);
        }
        put(&mut out, self.literals.len() as u32);
        for l in &self.literals {
            put(&mut out, l.name.len() as u32);
            out.extend_from_slice(&l.name);
            put(&mut out, l.native);
            put(&mut out, l.kind);
            put(&mut out, l.fname.len() as u32);
            out.extend_from_slice(&l.fname);
            put(&mut out, l.line);
        }
        put(&mut out, self.ground.len() as u32);
        for g in &self.ground {
            put(&mut out, g.src.len() as u32);
            out.extend_from_slice(&g.src);
            put(&mut out, g.native);
            put(&mut out, g.kind);
            put(&mut out, g.fname.len() as u32);
            out.extend_from_slice(&g.fname);
            put(&mut out, g.line);
            put(&mut out, g.how);
        }
        out
    }
}

fn analyze_cached(cached: &CachedTree, table: &Table, max_depth: u32, max_templates: u32) -> Result<Vec<u8>, ()> {
    let script = cached.script();
    let mut an = Analyzer::new(script, table, max_depth, max_templates);
    an.walk_script(script);
    if an.refused_deep {
        return Err(());
    }
    an.expand()?;
    if an.refused_deep {
        return Err(());
    }
    Ok(an.encode())
}

#[no_mangle]
pub extern "C" fn jass_runtime_static(
    text: *const u8,
    len: usize,
    tab: *const u8,
    tab_len: usize,
    max_depth: u32,
    max_templates: u32,
    out: *mut *mut u8,
    out_len: *mut usize,
) -> i32 {
    if (text.is_null() && len > 0) || (tab.is_null() && tab_len > 0) || out.is_null() || out_len.is_null() {
        return 3;
    }
    let src = input(text, len);
    let tabv = input(tab, tab_len);
    match on_big_stack(move || {
        let table = parse_table(&tabv).ok_or(3)?;
        let cached = parse_cached(&src).map_err(|_| 1)?;
        analyze_cached(&cached, &table, max_depth, max_templates).map_err(|_| 1)
    }) {
        Ok(b) => {
            give(b, out, out_len);
            0
        }
        Err(c) => c,
    }
}
