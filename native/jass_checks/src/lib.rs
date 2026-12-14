// The JASS script checks of script_checks.py in Rust (no dependencies): the same parser, rules and result, as a library the engine loads.
use std::collections::{HashMap, HashSet};
use std::panic;

mod canon;
mod canon_jass;
mod canon_lua;
mod slk;

#[derive(Clone, Copy, PartialEq)]
enum K {
    Word,
    Nl,
    Comment,
    Num,
    Str,
    Raw,
    Other,
    Eof,
}

#[derive(Clone, Copy)]
struct Tok {
    k: K,
    s: usize,
    e: usize,
}

fn char_len(b: u8) -> usize {
    if b < 0x80 {
        1
    } else if b >> 5 == 0b110 {
        2
    } else if b >> 4 == 0b1110 {
        3
    } else if b >> 3 == 0b11110 {
        4
    } else {
        1
    }
}

fn is_word_start(b: u8) -> bool {
    b.is_ascii_alphabetic() || b == b'_'
}
fn is_word(b: u8) -> bool {
    b.is_ascii_alphanumeric() || b == b'_'
}

fn tokenize(t: &[u8]) -> Vec<Tok> {
    let n = t.len();
    let mut out = Vec::with_capacity(n / 3 + 8);
    let mut i = 0;
    loop {
        loop {
            if i < n && (t[i] == b' ' || t[i] == b'\t') {
                i += 1;
            } else if i + 2 < n + 0 && i + 3 <= n && t[i] == 0xEF && t[i + 1] == 0xBB && t[i + 2] == 0xBF {
                i += 3;
            } else {
                break;
            }
        }
        if i >= n {
            break;
        }
        let s = i;
        let c = t[i];
        let (k, e) = if is_word_start(c) {
            let mut j = i + 1;
            while j < n && is_word(t[j]) {
                j += 1;
            }
            (K::Word, j)
        } else if c == b'(' || c == b')' || c == b',' {
            (K::Other, i + 1)
        } else if c == b'\r' {
            (K::Nl, if i + 1 < n && t[i + 1] == b'\n' { i + 2 } else { i + 1 })
        } else if c == b'\n' {
            (K::Nl, i + 1)
        } else if (c == b'=' || c == b'!' || c == b'<' || c == b'>') && i + 1 < n && t[i + 1] == b'=' {
            (K::Other, i + 2)
        } else if c == b'/' && i + 1 < n && t[i + 1] == b'/' {
            let mut j = i + 2;
            while j < n && t[j] != b'\n' && !(t[j] == b'\r' && j + 1 < n && t[j + 1] == b'\n') {
                j += 1;
            }
            (K::Comment, j)
        } else if matches!(c, b'-' | b'+' | b'*' | b'/' | b'<' | b'>' | b'=' | b'[' | b']') {
            (K::Other, i + 1)
        } else if let Some(e) = number(t, i) {
            (K::Num, e)
        } else if c == b'"' || c == b'\'' {
            match quoted(t, i, c) {
                Some(e) => (if c == b'"' { K::Str } else { K::Raw }, e),
                None => (K::Other, i + 1),
            }
        } else {
            (K::Other, i + char_len(c).min(n - i))
        };
        out.push(Tok { k, s, e });
        i = e;
    }
    out.push(Tok { k: K::Eof, s: n, e: n });
    out
}

fn hex_run(t: &[u8], i: usize) -> usize {
    let mut j = i;
    while j < t.len() && t[j].is_ascii_hexdigit() {
        j += 1;
    }
    j
}
fn dec_run(t: &[u8], i: usize) -> usize {
    let mut j = i;
    while j < t.len() && t[j].is_ascii_digit() {
        j += 1;
    }
    j
}

fn number(t: &[u8], i: usize) -> Option<usize> {
    let n = t.len();
    let c = t[i];
    if c == b'0' && i + 1 < n && (t[i + 1] == b'x' || t[i + 1] == b'X') {
        let j = hex_run(t, i + 2);
        if j > i + 2 {
            return Some(j);
        }
    }
    if c == b'$' {
        let j = hex_run(t, i + 1);
        if j > i + 1 {
            return Some(j);
        }
    }
    if c.is_ascii_digit() {
        let j = dec_run(t, i);
        if j < n && t[j] == b'.' {
            return Some(dec_run(t, j + 1));
        }
    }
    if c == b'.' {
        let j = dec_run(t, i + 1);
        if j > i + 1 {
            return Some(j);
        }
    }
    if c.is_ascii_digit() {
        return Some(dec_run(t, i));
    }
    None
}

fn quoted(t: &[u8], i: usize, q: u8) -> Option<usize> {
    let n = t.len();
    let mut j = i + 1;
    while j < n {
        let b = t[j];
        if b == q {
            return Some(j + 1);
        }
        if b == b'\\' {
            if j + 1 >= n {
                return None;
            }
            j += 1 + char_len(t[j + 1]).min(n - j - 1);
            continue;
        }
        j += 1;
    }
    None
}

fn line_breaks(t: &[u8]) -> usize {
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

#[derive(Clone, Copy, PartialEq)]
enum Lit {
    Integer,
    Real,
    Str,
    Raw,
    Boolean,
    Null,
}

enum Expr {
    Name { name: String },
    Index { base: Box<Expr>, index: Box<Expr> },
    Call { name: String, args: Vec<Expr>, line: usize },
    FuncRef { name: String },
    Literal { kind: Lit, text: Vec<u8> },
    Unary { op: &'static str, operand: Box<Expr> },
    Binary { op: &'static str, left: Box<Expr>, right: Box<Expr> },
    Paren { inner: Box<Expr> },
}

enum Stmt {
    Set { target: Expr, value: Expr, line: usize },
    Call { call: Expr, line: usize },
    If { branches: Vec<(Option<Expr>, Vec<Stmt>)> },
    Loop { body: Vec<Stmt> },
    ExitWhen { cond: Expr },
    Return { value: Option<Expr> },
    Comment,
    Debug { stmt: Box<Stmt> },
}

struct LocalDecl {
    name: String,
    init: Option<Expr>,
    line: usize,
}

struct GlobalDecl {
    name: String,
    typ: String,
    is_array: bool,
    is_constant: bool,
    has_init: bool,
    init: Option<Expr>,
}

struct Function {
    name: String,
    params: Vec<String>,
    locals: Vec<LocalDecl>,
    body: Vec<Stmt>,
    line: usize,
    end_line: usize,
}

struct Script {
    functions: Vec<Function>,
    natives: Vec<Function>,
    globals: Vec<GlobalDecl>,
}

const KEYWORDS: [&str; 31] = [
    "globals", "endglobals", "native", "constant", "type", "extends", "function", "endfunction", "takes", "returns",
    "nothing", "local", "array", "set", "call", "if", "then", "elseif", "else", "endif", "loop", "endloop", "exitwhen",
    "return", "debug", "and", "or", "not", "true", "false", "null",
];
const BLOCK_WORDS: [&str; 11] =
    ["endfunction", "endif", "endloop", "else", "elseif", "globals", "endglobals", "function", "native", "type", "constant"];
const MAX_DEPTH: usize = 100_000;

struct Fail;
type R<T> = Result<T, Fail>;

struct P<'a> {
    t: &'a [u8],
    toks: Vec<Tok>,
    i: usize,
    line: usize,
    depth: usize,
}

fn prec(op: &[u8]) -> Option<u32> {
    Some(match op {
        b"and" => 1,
        b"or" => 2,
        b"==" | b"!=" => 3,
        b"<" | b"<=" | b">" | b">=" => 4,
        b"+" | b"-" => 5,
        b"*" | b"/" => 6,
        _ => return None,
    })
}

fn op_static(op: &[u8]) -> &'static str {
    match op {
        b"and" => "and",
        b"or" => "or",
        b"==" => "==",
        b"!=" => "!=",
        b"<" => "<",
        b"<=" => "<=",
        b">" => ">",
        b">=" => ">=",
        b"+" => "+",
        b"-" => "-",
        b"*" => "*",
        _ => "/",
    }
}

impl<'a> P<'a> {
    fn tok(&self, k: usize) -> Tok {
        self.toks[k.min(self.toks.len() - 1)]
    }
    fn txt(&self, k: usize) -> &'a [u8] {
        let t = self.tok(k);
        &self.t[t.s..t.e]
    }
    fn cur(&self) -> &'a [u8] {
        self.txt(self.i)
    }
    fn kind(&self) -> K {
        self.tok(self.i).k
    }
    fn is(&self, w: &str) -> bool {
        self.kind() != K::Eof && self.cur() == w.as_bytes()
    }
    fn is_nl(&self) -> bool {
        self.kind() == K::Nl
    }
    fn is_keyword(w: &[u8]) -> bool {
        KEYWORDS.iter().any(|k| k.as_bytes() == w)
    }
    fn is_ident_tok(&self, k: usize) -> bool {
        let t = self.tok(k);
        t.k == K::Word && !Self::is_keyword(&self.t[t.s..t.e])
    }
    fn expect(&mut self, w: &str) -> R<()> {
        if !self.is(w) {
            return Err(Fail);
        }
        self.i += 1;
        Ok(())
    }
    fn identifier(&mut self) -> R<String> {
        if self.is_ident_tok(self.i) {
            let s = String::from_utf8_lossy(self.cur()).into_owned();
            self.i += 1;
            return Ok(s);
        }
        Err(Fail)
    }
    fn end_of_line(&mut self) -> R<()> {
        if self.kind() == K::Comment {
            self.i += 1;
        }
        if self.is_nl() {
            self.i += 1;
            self.line += 1;
        } else if self.kind() != K::Eof {
            return Err(Fail);
        }
        Ok(())
    }

    fn script(&mut self) -> R<Script> {
        let mut s = Script { functions: vec![], natives: vec![], globals: vec![] };
        loop {
            match self.kind() {
                K::Nl => {
                    self.i += 1;
                    self.line += 1;
                    continue;
                }
                K::Eof => break,
                K::Comment => {
                    self.i += 1;
                    self.end_of_line()?;
                    continue;
                }
                _ => {}
            }
            let is_constant = self.is("constant");
            if is_constant {
                self.i += 1;
            }
            if self.is("function") {
                let f = self.function()?;
                s.functions.push(f);
            } else if self.is("native") {
                let f = self.native()?;
                s.natives.push(f);
            } else if self.is("globals") && !is_constant {
                self.globals_block(&mut s.globals)?;
            } else if self.is("type") && !is_constant {
                self.i += 1;
                self.identifier()?;
                self.expect("extends")?;
                self.identifier()?;
                self.end_of_line()?;
            } else {
                return Err(Fail);
            }
        }
        Ok(s)
    }

    fn globals_block(&mut self, out: &mut Vec<GlobalDecl>) -> R<()> {
        self.i += 1;
        self.end_of_line()?;
        loop {
            match self.kind() {
                K::Nl => {
                    self.i += 1;
                    self.line += 1;
                    continue;
                }
                K::Comment => {
                    self.i += 1;
                    self.end_of_line()?;
                    continue;
                }
                K::Eof => return Err(Fail),
                _ => {}
            }
            if self.is("endglobals") {
                self.i += 1;
                self.end_of_line()?;
                return Ok(());
            }
            let is_constant = self.is("constant");
            if is_constant {
                self.i += 1;
            }
            let typ = self.identifier()?;
            let is_array = self.is("array");
            if is_array {
                self.i += 1;
            }
            let name = self.identifier()?;
            let mut init = None;
            if self.is("=") {
                self.i += 1;
                init = Some(self.expression(0)?);
            }
            let has_init = init.is_some();
            out.push(GlobalDecl { name, typ, is_array, is_constant, has_init, init });
            self.end_of_line()?;
        }
    }

    fn signature(&mut self, f: &mut Function) -> R<()> {
        f.name = self.identifier()?;
        self.expect("takes")?;
        if self.is("nothing") {
            self.i += 1;
        } else {
            loop {
                self.identifier()?;
                let pname = self.identifier()?;
                f.params.push(pname);
                if !self.is(",") {
                    break;
                }
                self.i += 1;
            }
        }
        self.expect("returns")?;
        if self.is("nothing") {
            self.i += 1;
        } else {
            self.identifier()?;
        }
        self.end_of_line()
    }

    fn native(&mut self) -> R<Function> {
        self.i += 1;
        let mut f = Function { name: String::new(), params: vec![], locals: vec![], body: vec![], line: self.line, end_line: self.line };
        self.signature(&mut f)?;
        Ok(f)
    }

    fn function(&mut self) -> R<Function> {
        self.i += 1;
        let mut f = Function { name: String::new(), params: vec![], locals: vec![], body: vec![], line: self.line, end_line: self.line };
        self.signature(&mut f)?;
        let mut pending: Vec<Stmt> = vec![];
        loop {
            match self.kind() {
                K::Nl => {
                    self.i += 1;
                    self.line += 1;
                }
                K::Comment => {
                    pending.push(Stmt::Comment);
                    self.i += 1;
                    self.end_of_line()?;
                }
                _ if self.is("local") => {
                    let d = self.local_decl()?;
                    f.locals.push(d);
                }
                _ => break,
            }
        }
        f.body = self.block(pending, &["endfunction"])?;
        f.end_line = self.line;
        self.i += 1;
        self.end_of_line()?;
        Ok(f)
    }

    fn local_decl(&mut self) -> R<LocalDecl> {
        let line = self.line;
        self.i += 1;
        self.identifier()?;
        if self.is("array") {
            self.i += 1;
        }
        let name = self.identifier()?;
        let mut init = None;
        if self.is("=") {
            self.i += 1;
            init = Some(self.expression(0)?);
        }
        self.end_of_line()?;
        Ok(LocalDecl { name, init, line })
    }

    fn statement_word(&self) -> Option<u8> {
        if self.kind() != K::Word {
            return None;
        }
        Some(match self.cur() {
            b"set" => 1,
            b"call" => 2,
            b"if" => 3,
            b"loop" => 4,
            b"exitwhen" => 5,
            b"return" => 6,
            b"debug" => 7,
            _ => return None,
        })
    }

    fn statement(&mut self, w: u8) -> R<Stmt> {
        self.depth += 1;
        if self.depth > MAX_DEPTH {
            return Err(Fail);
        }
        let r = match w {
            1 => self.set_stmt(),
            2 => self.call_stmt(),
            3 => self.if_stmt(),
            4 => self.loop_stmt(),
            5 => {
                self.i += 1;
                let cond = self.expression(0)?;
                self.end_of_line()?;
                Ok(Stmt::ExitWhen { cond })
            }
            6 => {
                self.i += 1;
                let k = self.kind();
                let value = if k != K::Nl && k != K::Eof && k != K::Comment { Some(self.expression(0)?) } else { None };
                self.end_of_line()?;
                Ok(Stmt::Return { value })
            }
            _ => {
                self.i += 1;
                match self.statement_word() {
                    Some(w2) if w2 != 7 => {
                        let s = self.statement(w2)?;
                        Ok(Stmt::Debug { stmt: Box::new(s) })
                    }
                    _ => Err(Fail),
                }
            }
        };
        self.depth -= 1;
        r
    }

    fn block(&mut self, mut body: Vec<Stmt>, enders: &[&str]) -> R<Vec<Stmt>> {
        loop {
            if self.is_nl() {
                self.i += 1;
                self.line += 1;
                continue;
            }
            if let Some(w) = self.statement_word() {
                let s = self.statement(w)?;
                body.push(s);
                continue;
            }
            if self.kind() == K::Word && enders.iter().any(|e| self.cur() == e.as_bytes()) {
                return Ok(body);
            }
            if self.kind() == K::Comment {
                body.push(Stmt::Comment);
                self.i += 1;
                self.end_of_line()?;
                continue;
            }
            let _ = BLOCK_WORDS;
            return Err(Fail);
        }
    }

    fn set_stmt(&mut self) -> R<Stmt> {
        let line = self.line;
        self.i += 1;
        let name = self.identifier()?;
        let mut target = Expr::Name { name };
        if self.is("[") {
            self.i += 1;
            let index = self.expression(0)?;
            target = Expr::Index { base: Box::new(target), index: Box::new(index) };
            self.expect("]")?;
        }
        self.expect("=")?;
        let value = self.expression(0)?;
        self.end_of_line()?;
        Ok(Stmt::Set { target, value, line })
    }

    fn call_stmt(&mut self) -> R<Stmt> {
        let line = self.line;
        self.i += 1;
        let name = self.identifier()?;
        self.expect("(")?;
        let args = self.arguments()?;
        self.end_of_line()?;
        Ok(Stmt::Call { call: Expr::Call { name, args, line }, line })
    }

    fn if_stmt(&mut self) -> R<Stmt> {
        self.i += 1;
        let cond = self.expression(0)?;
        self.expect("then")?;
        self.end_of_line()?;
        let mut branches = vec![];
        let body = self.block(vec![], &["elseif", "else", "endif"])?;
        branches.push((Some(cond), body));
        loop {
            let t = self.cur();
            self.i += 1;
            if t == b"elseif" {
                let cond = self.expression(0)?;
                self.expect("then")?;
                self.end_of_line()?;
                let body = self.block(vec![], &["elseif", "else", "endif"])?;
                branches.push((Some(cond), body));
            } else if t == b"else" {
                self.end_of_line()?;
                let body = self.block(vec![], &["endif"])?;
                branches.push((None, body));
            } else {
                self.end_of_line()?;
                return Ok(Stmt::If { branches });
            }
        }
    }

    fn loop_stmt(&mut self) -> R<Stmt> {
        self.i += 1;
        self.end_of_line()?;
        let body = self.block(vec![], &["endloop"])?;
        self.i += 1;
        self.end_of_line()?;
        Ok(Stmt::Loop { body })
    }

    fn expression(&mut self, min: u32) -> R<Expr> {
        self.depth += 1;
        if self.depth > MAX_DEPTH {
            return Err(Fail);
        }
        let mut left = self.unary()?;
        loop {
            if self.kind() == K::Eof {
                break;
            }
            let op = self.cur();
            let p = match prec(op) {
                Some(p) if p >= min => p,
                _ => break,
            };
            self.i += 1;
            let right = self.expression(p + 1)?;
            left = Expr::Binary { op: op_static(op), left: Box::new(left), right: Box::new(right) };
        }
        self.depth -= 1;
        Ok(left)
    }

    fn unary(&mut self) -> R<Expr> {
        self.depth += 1;
        if self.depth > MAX_DEPTH {
            return Err(Fail);
        }
        let r = self.unary_inner();
        self.depth -= 1;
        r
    }

    fn unary_inner(&mut self) -> R<Expr> {
        let i = self.i;
        let tk = self.tok(i);
        if tk.k == K::Eof {
            return Err(Fail);
        }
        let t = self.txt(i);
        let c = t[0];
        if self.is_ident_tok(i) {
            let nxt = self.tok(i + 1);
            let nt = &self.t[nxt.s..nxt.e];
            let name = String::from_utf8_lossy(t).into_owned();
            let line = self.line;
            if nxt.k != K::Eof && nt == b"(" {
                self.i = i + 2;
                let args = self.arguments()?;
                return Ok(Expr::Call { name, args, line });
            }
            if nxt.k != K::Eof && nt == b"[" {
                self.i = i + 2;
                let index = self.expression(0)?;
                self.expect("]")?;
                return Ok(Expr::Index { base: Box::new(Expr::Name { name }), index: Box::new(index) });
            }
            self.i = i + 1;
            return Ok(Expr::Name { name });
        }
        if t == b"(" {
            self.i = i + 1;
            let inner = self.expression(0)?;
            self.expect(")")?;
            return Ok(Expr::Paren { inner: Box::new(inner) });
        }
        if c.is_ascii_digit() || ((c == b'.' || c == b'$') && t.len() > 1) {
            self.i = i + 1;
            let kind = if t.contains(&b'.') { Lit::Real } else { Lit::Integer };
            return Ok(Expr::Literal { kind, text: t.to_vec() });
        }
        if c == b'"' || c == b'\'' {
            if t.len() < 2 {
                return Err(Fail);
            }
            self.i = i + 1;
            self.line += line_breaks(t);
            return Ok(Expr::Literal { kind: if c == b'"' { Lit::Str } else { Lit::Raw }, text: t.to_vec() });
        }
        if tk.k == K::Word {
            match t {
                b"not" => {
                    self.i = i + 1;
                    let e = self.expression(5)?;
                    return Ok(Expr::Unary { op: "not", operand: Box::new(e) });
                }
                b"true" | b"false" => {
                    self.i = i + 1;
                    return Ok(Expr::Literal { kind: Lit::Boolean, text: t.to_vec() });
                }
                b"null" => {
                    self.i = i + 1;
                    return Ok(Expr::Literal { kind: Lit::Null, text: t.to_vec() });
                }
                b"function" => {
                    self.i = i + 1;
                    let name = self.identifier()?;
                    return Ok(Expr::FuncRef { name });
                }
                _ => {}
            }
        }
        if t == b"-" || t == b"+" {
            self.i = i + 1;
            let e = self.unary()?;
            return Ok(Expr::Unary { op: if t == b"-" { "-" } else { "+" }, operand: Box::new(e) });
        }
        Err(Fail)
    }

    fn arguments(&mut self) -> R<Vec<Expr>> {
        if self.is(")") {
            self.i += 1;
            return Ok(vec![]);
        }
        let mut args = vec![self.expression(0)?];
        loop {
            if self.is(",") {
                self.i += 1;
                args.push(self.expression(0)?);
            } else if self.is(")") {
                self.i += 1;
                return Ok(args);
            } else {
                return Err(Fail);
            }
        }
    }
}

#[derive(Clone, Copy)]
enum N<'a> {
    L(&'a LocalDecl),
    S(&'a Stmt),
    E(&'a Expr),
}

fn push_children<'a>(n: N<'a>, out: &mut Vec<N<'a>>) {
    match n {
        N::L(d) => {
            if let Some(e) = &d.init {
                out.push(N::E(e));
            }
        }
        N::S(s) => match s {
            Stmt::Set { target, value, .. } => {
                out.push(N::E(target));
                out.push(N::E(value));
            }
            Stmt::Call { call, .. } => out.push(N::E(call)),
            Stmt::If { branches } => {
                for (c, body) in branches {
                    if let Some(c) = c {
                        out.push(N::E(c));
                    }
                    for st in body {
                        out.push(N::S(st));
                    }
                }
            }
            Stmt::Loop { body } => {
                for st in body {
                    out.push(N::S(st));
                }
            }
            Stmt::ExitWhen { cond } => out.push(N::E(cond)),
            Stmt::Return { value } => {
                if let Some(v) = value {
                    out.push(N::E(v));
                }
            }
            Stmt::Comment => {}
            Stmt::Debug { stmt } => out.push(N::S(stmt)),
        },
        N::E(e) => match e {
            Expr::Index { base, index } => {
                out.push(N::E(base));
                out.push(N::E(index));
            }
            Expr::Call { args, .. } => {
                for a in args {
                    out.push(N::E(a));
                }
            }
            Expr::Unary { operand, .. } => out.push(N::E(operand)),
            Expr::Binary { left, right, .. } => {
                out.push(N::E(left));
                out.push(N::E(right));
            }
            Expr::Paren { inner } => out.push(N::E(inner)),
            _ => {}
        },
    }
}

fn walk_from<'a>(start: Vec<N<'a>>, mut visit: impl FnMut(N<'a>)) {
    let mut stack: Vec<N<'a>> = start.into_iter().rev().collect();
    let mut kids: Vec<N<'a>> = Vec::new();
    while let Some(n) = stack.pop() {
        visit(n);
        kids.clear();
        push_children(n, &mut kids);
        for k in kids.iter().rev() {
            stack.push(*k);
        }
    }
}

fn walk_function<'a>(f: &'a Function, visit: impl FnMut(N<'a>)) {
    let mut start: Vec<N<'a>> = f.locals.iter().map(N::L).collect();
    start.extend(f.body.iter().map(N::S));
    walk_from(start, visit);
}

fn walk_expr<'a>(e: &'a Expr, visit: impl FnMut(N<'a>)) {
    walk_from(vec![N::E(e)], visit);
}

fn bprec(op: &str) -> u32 {
    prec(op.as_bytes()).unwrap_or(0)
}

fn needs_parens(child: &str, parent: &str, right: bool) -> bool {
    let (p, q) = (bprec(child), bprec(parent));
    p < q || (right && p == q && !(child == parent && matches!(child, "+" | "*" | "and" | "or")))
}

fn ue(e: &Expr) -> String {
    match e {
        Expr::Name { name, .. } => name.clone(),
        Expr::Call { name, args, .. } => {
            let parts: Vec<String> = args.iter().map(ue).collect();
            format!("{}({})", name, parts.join(", "))
        }
        Expr::Literal { text, .. } => String::from_utf8_lossy(text).into_owned(),
        Expr::Binary { .. } => {
            let mut chain: Vec<&Expr> = vec![];
            let mut cur = e;
            while let Expr::Binary { left, .. } = cur {
                chain.push(cur);
                cur = left;
            }
            chain.reverse();
            let mut text = ue(cur);
            for k in 0..chain.len() {
                if let Expr::Binary { op, right, .. } = chain[k] {
                    let mut r = ue(right);
                    if let Expr::Binary { op: rop, .. } = &**right {
                        if needs_parens(rop, op, true) {
                            r = format!("({})", r);
                        }
                    }
                    text = format!("{} {} {}", text, op, r);
                    if k + 1 < chain.len() {
                        if let Expr::Binary { op: pop, .. } = chain[k + 1] {
                            if needs_parens(op, pop, false) {
                                text = format!("({})", text);
                            }
                        }
                    }
                }
            }
            text
        }
        Expr::Paren { inner } => format!("({})", ue(inner)),
        Expr::Index { base, index } => format!("{}[{}]", ue(base), ue(index)),
        Expr::Unary { op, operand } => {
            let mut inner = ue(operand);
            if let Expr::Binary { op: bop, .. } = &**operand {
                if *op != "not" || bprec(bop) < 5 {
                    inner = format!("({})", inner);
                }
            }
            if *op == "not" {
                format!("not {}", inner)
            } else {
                format!("{}{}", op, inner)
            }
        }
        Expr::FuncRef { name } => format!("function {}", name),
    }
}

fn unescape(body: &[u8]) -> Vec<u8> {
    let mut out = Vec::with_capacity(body.len());
    let mut i = 0;
    while i < body.len() {
        if body[i] == b'\\' && i + 1 < body.len() {
            let c = body[i + 1];
            let mapped = match c {
                b'n' => Some(b'\n'),
                b't' => Some(b'\t'),
                b'r' => Some(b'\r'),
                b'b' => Some(0x08),
                b'f' => Some(0x0C),
                b'"' => Some(b'"'),
                b'\\' => Some(b'\\'),
                b'\'' => Some(b'\''),
                _ => None,
            };
            let l = char_len(c).min(body.len() - i - 1);
            match mapped {
                Some(m) => out.push(m),
                None => out.extend_from_slice(&body[i + 1..i + 1 + l]),
            }
            i += 1 + l;
        } else {
            out.push(body[i]);
            i += 1;
        }
    }
    out
}

fn creator(name: &str) -> Option<(&'static str, &'static str)> {
    const LOC: [&str; 17] = [
        "Location", "GetUnitLoc", "GetSpellTargetLoc", "GetOrderPointLoc", "GetRectCenter", "GetRandomLocInRect",
        "PolarProjectionBJ", "OffsetLocation", "GetUnitRallyPoint", "GetPlayerStartLocationLoc",
        "GetCameraTargetPositionLoc", "GetCameraEyePositionLoc", "CameraSetupGetDestPositionLoc", "GetDestructableLoc",
        "GetItemLoc", "GetLocationOf", "MoveLocation_never",
    ];
    const GRP: [&str; 12] = [
        "CreateGroup", "GetUnitsInRangeOfLocAll", "GetUnitsInRangeOfLocMatching", "GetUnitsInRectAll",
        "GetUnitsInRectMatching", "GetUnitsInRectOfPlayer", "GetUnitsOfPlayerAll", "GetUnitsOfPlayerMatching",
        "GetUnitsOfPlayerAndTypeId", "GetUnitsOfTypeIdAll", "GetUnitsSelectedAll", "GetRandomSubGroup",
    ];
    const FRC: [&str; 6] =
        ["CreateForce", "GetPlayersAllies", "GetPlayersEnemies", "GetPlayersMatching", "GetPlayersByMapControl", "GetForceOfPlayer"];
    const EFX: [&str; 9] = [
        "AddSpecialEffect", "AddSpecialEffectLoc", "AddSpecialEffectTarget", "AddSpellEffect", "AddSpellEffectLoc",
        "AddSpellEffectById", "AddSpellEffectByIdLoc", "AddSpellEffectTarget", "AddSpellEffectTargetById",
    ];
    if LOC.contains(&name) {
        Some(("location", "RemoveLocation"))
    } else if GRP.contains(&name) {
        Some(("group", "DestroyGroup"))
    } else if FRC.contains(&name) {
        Some(("force", "DestroyForce"))
    } else if EFX.contains(&name) {
        Some(("effect", "DestroyEffect"))
    } else {
        None
    }
}

fn is_destroyer(name: &str) -> bool {
    matches!(name, "RemoveLocation" | "DestroyGroup" | "DestroyForce" | "DestroyEffect")
}

fn new_creator(name: &str) -> Option<(&'static str, &'static str)> {
    match name {
        "AddLightning" | "AddLightningEx" => Some(("lightning", "DestroyLightning")),
        "CreateTimer" => Some(("timer", "DestroyTimer")),
        "CreateTextTag" => Some(("texttag", "DestroyTextTag")),
        _ => None,
    }
}

fn new_destroyer(name: &str) -> bool {
    matches!(
        name,
        "DestroyLightning" | "DestroyTimer" | "DestroyTextTag" | "TimerStart" | "SetTextTagLifespan"
            | "SetTextTagPermanent" | "DestroyLightningBJ"
    )
}

#[derive(Clone, Copy, PartialEq)]
enum Kinds {
    Base,
    All,
    New,
}

fn creator_k(name: &str, k: Kinds) -> Option<(&'static str, &'static str)> {
    match k {
        Kinds::Base => creator(name),
        Kinds::All => creator(name).or_else(|| new_creator(name)),
        Kinds::New => new_creator(name),
    }
}

fn destroyer_k(name: &str, k: Kinds) -> bool {
    match k {
        Kinds::Base => is_destroyer(name),
        Kinds::All => is_destroyer(name) || new_destroyer(name),
        Kinds::New => new_destroyer(name),
    }
}

type Aliases = HashMap<String, std::collections::BTreeSet<String>>;

fn code_aliases(s: &Script) -> Aliases {
    let mut out: Aliases = HashMap::new();
    for g in &s.globals {
        if let Some(Expr::FuncRef { name }) = &g.init {
            out.entry(g.name.clone()).or_default().insert(name.clone());
        }
    }
    for f in &s.functions {
        walk_function(f, |n| {
            if let N::S(Stmt::Set { target, value: Expr::FuncRef { name }, .. }) = n {
                let t: &Expr = match target {
                    Expr::Index { base, .. } => base,
                    t => t,
                };
                if let Expr::Name { name: v, .. } = t {
                    out.entry(v.clone()).or_default().insert(name.clone());
                }
            }
        });
    }
    out
}

fn refs_via(e: &Expr, aliases: &Aliases) -> Vec<String> {
    let mut out = refs(e);
    let mut base = e;
    loop {
        match base {
            Expr::Index { base: b, .. } => base = b,
            Expr::Paren { inner } => base = inner,
            _ => break,
        }
    }
    if let Expr::Name { name, .. } = base {
        if let Some(fs) = aliases.get(name) {
            out.extend(fs.iter().cloned());
        }
    }
    out
}

const SYNC: [&str; 25] = [
    "ForGroup", "ForGroupBJ", "ForForce", "EnumDestructablesInRect", "EnumItemsInRect", "GroupEnumUnitsInRange",
    "GroupEnumUnitsInRangeOfLoc", "GroupEnumUnitsInRect", "GroupEnumUnitsOfPlayer", "GroupEnumUnitsOfType",
    "GroupEnumUnitsSelected", "GroupEnumUnitsInRangeCounted", "GroupEnumUnitsInRectCounted", "ForceEnumPlayers",
    "ForceEnumAllies", "ForceEnumEnemies", "EnumDestructablesInRectAll", "EnumItemsInRectBJ", "Filter", "Condition",
    "GetUnitsInRangeOfLocMatching", "GetUnitsInRectMatching", "GetUnitsOfPlayerMatching", "GetPlayersMatching",
    "ForGroupBJ",
];
const HEATS: [&str; 4] = ["hot", "repeat", "once", "unused"];

fn is_true(e: &Expr) -> bool {
    match e {
        Expr::Literal { text, .. } => text == b"true",
        Expr::Name { name, .. } => name == "true",
        _ => false,
    }
}

fn refs(e: &Expr) -> Vec<String> {
    let mut out = vec![];
    walk_expr(e, |n| {
        if let N::E(Expr::FuncRef { name }) = n {
            out.push(name.clone());
        }
    });
    out
}

fn trigger_key(e: &Expr, fname: &str, own: &HashSet<&str>) -> String {
    let mut base = e;
    loop {
        match base {
            Expr::Index { base: b, .. } => base = b,
            Expr::Paren { inner } => base = inner,
            _ => break,
        }
    }
    let text = ue(e);
    if let Expr::Name { name, .. } = base {
        if own.contains(name.as_str()) {
            return format!("\u{1}{}\u{1}{}", fname, text);
        }
    }
    text
}

fn heat_of(s: &Script, aliases: &Aliases) -> HashMap<String, &'static str> {
    let funcs: HashSet<&str> = s.functions.iter().map(|f| f.name.as_str()).collect();
    let mut edges: HashMap<&str, HashSet<String>> = funcs.iter().map(|n| (*n, HashSet::new())).collect();
    let mut hot_roots: HashSet<String> = HashSet::new();
    let mut cb_roots: HashSet<String> = HashSet::new();
    let mut trig_actions: HashMap<String, HashSet<String>> = HashMap::new();
    let mut periodic: HashSet<String> = HashSet::new();
    for f in &s.functions {
        let mut own: HashSet<&str> = f.params.iter().map(|p| p.as_str()).collect();
        own.extend(f.locals.iter().map(|l| l.name.as_str()));
        let mut calls: Vec<&Expr> = vec![];
        let mut sets: Vec<&Expr> = vec![];
        walk_function(f, |n| match n {
            N::E(e @ Expr::Call { .. }) => calls.push(e),
            N::S(Stmt::Set { value, .. }) => sets.push(value),
            _ => {}
        });
        for c in calls {
            if let Expr::Call { name, args, .. } = c {
                let name = name.as_str();
                if funcs.contains(name) {
                    edges.get_mut(f.name.as_str()).unwrap().insert(name.to_string());
                } else if name == "ExecuteFunc" && !args.is_empty() {
                    if let Expr::Literal { kind: Lit::Str, text } = &args[0] {
                        let v = unescape(&text[1..text.len() - 1]);
                        let v = String::from_utf8_lossy(&v).into_owned();
                        if funcs.contains(v.as_str()) {
                            edges.get_mut(f.name.as_str()).unwrap().insert(v);
                        }
                    }
                }
                if (name == "TriggerAddAction" || name == "TriggerAddCondition") && args.len() == 2 {
                    let k = trigger_key(&args[0], &f.name, &own);
                    trig_actions.entry(k).or_default().extend(refs_via(&args[1], aliases));
                } else if name == "TriggerRegisterTimerEvent" && args.len() == 3 && is_true(&args[2]) {
                    periodic.insert(trigger_key(&args[0], &f.name, &own));
                } else if name == "TriggerRegisterTimerEventPeriodic" && !args.is_empty() {
                    periodic.insert(trigger_key(&args[0], &f.name, &own));
                } else if name == "TimerStart" && args.len() == 4 && is_true(&args[2]) {
                    hot_roots.extend(refs_via(&args[3], aliases));
                }
                if SYNC.contains(&name) {
                    for a in args {
                        for r in refs(a) {
                            if funcs.contains(r.as_str()) {
                                edges.get_mut(f.name.as_str()).unwrap().insert(r);
                            }
                        }
                    }
                } else {
                    for a in args {
                        let mut a = a;
                        while let Expr::Paren { inner } = a {
                            a = inner;
                        }
                        let take = match a {
                            Expr::FuncRef { .. } => true,
                            Expr::Call { name: an, .. } => an == "Condition" || an == "Filter",
                            Expr::Name { name: an, .. } => aliases.contains_key(an),
                            _ => false,
                        };
                        if take {
                            for r in refs_via(a, aliases) {
                                if funcs.contains(r.as_str()) {
                                    cb_roots.insert(r);
                                }
                            }
                        }
                    }
                }
            }
        }
        for v in sets {
            for r in refs(v) {
                if funcs.contains(r.as_str()) {
                    cb_roots.insert(r);
                }
            }
        }
    }
    for trig in &periodic {
        if let Some(a) = trig_actions.get(trig) {
            hot_roots.extend(a.iter().cloned());
        }
    }
    for acts in trig_actions.values() {
        cb_roots.extend(acts.iter().cloned());
    }
    let reach = |roots: Vec<&str>| -> HashSet<String> {
        let mut seen: HashSet<String> = HashSet::new();
        let mut stack: Vec<String> = roots.into_iter().filter(|r| funcs.contains(r)).map(|r| r.to_string()).collect();
        while let Some(n) = stack.pop() {
            if seen.contains(&n) {
                continue;
            }
            if let Some(es) = edges.get(n.as_str()) {
                stack.extend(es.iter().cloned());
            }
            seen.insert(n);
        }
        seen
    };
    let hot = reach(hot_roots.iter().map(|s| s.as_str()).collect());
    let rep = reach(cb_roots.iter().map(|s| s.as_str()).collect());
    let once = reach(["main", "config"].iter().copied().filter(|n| funcs.contains(n)).collect());
    funcs
        .iter()
        .map(|n| {
            let h = if hot.contains(*n) {
                "hot"
            } else if rep.contains(*n) {
                "repeat"
            } else if once.contains(*n) {
                "once"
            } else {
                "unused"
            };
            (n.to_string(), h)
        })
        .collect()
}

struct Leak {
    rule: &'static str,
    creator: String,
    line: usize,
    extra: Option<(&'static str, String)>,
    function: String,
    heat: &'static str,
}

fn leaks_of(f: &Function, map_funcs: &HashSet<String>, k: Kinds) -> Vec<Leak> {
    let mut out: Vec<Leak> = vec![];
    let mut want_destroy = false;
    walk_function(f, |n| {
        if let N::S(Stmt::Set { target, value, .. }) = n {
            if ue(target) == "bj_wantDestroyGroup" && is_true(value) {
                want_destroy = true;
            }
        }
    });
    let locals: HashSet<&str> = f.locals.iter().map(|l| l.name.as_str()).collect();
    let mut created_order: Vec<String> = vec![];
    let mut created: HashMap<String, (String, usize)> = HashMap::new();
    let mut escaped: HashSet<String> = HashSet::new();
    walk_function(f, |n| match n {
        N::S(Stmt::Call { call: Expr::Call { name, .. }, line }) => {
            if creator_k(name, k).is_some() {
                out.push(Leak {
                    rule: "discarded",
                    creator: name.clone(),
                    line: *line,
                    extra: None,
                    function: String::new(),
                    heat: "",
                });
            }
        }
        N::L(d) => {
            if let Some(Expr::Call { name, .. }) = &d.init {
                if creator_k(name, k).is_some() {
                    if !created.contains_key(&d.name) {
                        created_order.push(d.name.clone());
                    }
                    created.insert(d.name.clone(), (name.clone(), d.line));
                }
            }
        }
        N::S(Stmt::Set { target, value, line }) => {
            let tgt = ue(target);
            if let Expr::Call { name, .. } = value {
                if creator_k(name, k).is_some() && locals.contains(tgt.as_str()) && !created.contains_key(&tgt) {
                    created_order.push(tgt.clone());
                    created.insert(tgt.clone(), (name.clone(), *line));
                }
            }
            if let Expr::Name { name, .. } = value {
                if locals.contains(name.as_str()) && !locals.contains(tgt.as_str()) {
                    escaped.insert(name.clone());
                }
            }
        }
        N::S(Stmt::Return { value: Some(v) }) => {
            walk_expr(v, |m| {
                if let N::E(Expr::Name { name, .. }) = m {
                    escaped.insert(name.clone());
                }
            });
        }
        N::E(Expr::Call { name, args, line }) => {
            for a in args {
                if let Expr::Call { name: an, line: aline, .. } = a {
                    if let Some((kind, destroyer)) = creator_k(an, k) {
                        if matches!(kind, "location" | "group" | "force")
                            && name != destroyer
                            && creator_k(name, k).is_none()
                            && !(kind == "group" && want_destroy)
                        {
                            out.push(Leak {
                                rule: "inline",
                                creator: an.clone(),
                                line: if *aline != 0 { *aline } else { *line },
                                extra: Some(("into", name.clone())),
                                function: String::new(),
                                heat: "",
                            });
                        }
                    }
                }
            }
            if destroyer_k(name, k) || map_funcs.contains(name) || name.starts_with("Save") || name == "ExecuteFunc" {
                for a in args {
                    if let Expr::Name { name: an, .. } = a {
                        if locals.contains(an.as_str()) {
                            escaped.insert(an.clone());
                        }
                    }
                }
            }
        }
        _ => {}
    });
    for name in created_order {
        if !escaped.contains(&name) {
            let (cr, line) = created[&name].clone();
            out.push(Leak {
                rule: "never_destroyed",
                creator: cr,
                line,
                extra: Some(("local", name)),
                function: String::new(),
                heat: "",
            });
        }
    }
    out
}

fn json_str(s: &str, out: &mut String) {
    out.push('"');
    for ch in s.chars() {
        match ch {
            '"' => out.push_str("\\\""),
            '\\' => out.push_str("\\\\"),
            c if (c as u32) < 0x20 => out.push_str(&format!("\\u{:04x}", c as u32)),
            c => out.push(c),
        }
    }
    out.push('"');
}

fn heat_index(h: &str) -> usize {
    HEATS.iter().position(|x| *x == h).unwrap_or(9)
}

fn supplement(
    s: &Script,
    new_lines: &[u32],
    heat: &mut HashMap<String, &'static str>,
    leaks: &mut Vec<Leak>,
    count: &mut i64,
    per: &mut [i64; 4],
) {
    let aliases = code_aliases(s);
    let old = heat.clone();
    let new = if aliases.is_empty() { old.clone() } else { heat_of(s, &aliases) };
    let changed: HashSet<&str> = new.iter().filter(|(n, h)| old.get(*n) != Some(*h)).map(|(n, _)| n.as_str()).collect();
    let mut starts: Vec<(usize, usize, &str)> = s.functions.iter().map(|f| (f.line, f.end_line, f.name.as_str())).collect();
    starts.sort();
    let mut at: HashSet<&str> = HashSet::new();
    for &l in new_lines {
        let line = l as usize;
        let i = starts.partition_point(|x| x.0 <= line);
        if i > 0 && starts[i - 1].0 <= line && line <= starts[i - 1].1 {
            at.insert(starts[i - 1].2);
        }
    }
    let mut by_name: HashMap<&str, &Function> = HashMap::new();
    for f in &s.functions {
        by_name.insert(f.name.as_str(), f);
    }
    let map_funcs: HashSet<String> = new.keys().cloned().collect();
    let mut kept: Vec<Leak> = std::mem::take(leaks)
        .into_iter()
        .take(200)
        .filter(|x| !changed.contains(x.function.as_str()))
        .collect();
    for name in &changed {
        let f = by_name[name];
        for _x in leaks_of(f, &map_funcs, Kinds::Base) {
            *count -= 1;
            per[heat_index(old[*name])] -= 1;
        }
    }
    let mut names: Vec<&str> = changed.iter().copied().chain(at.iter().copied().filter(|n| !changed.contains(n))).collect();
    names.sort();
    names.dedup();
    for name in names {
        let f = by_name[name];
        let k = if changed.contains(name) { Kinds::All } else { Kinds::New };
        for mut x in leaks_of(f, &map_funcs, k) {
            x.function = name.to_string();
            x.heat = new[name];
            kept.push(x);
            *count += 1;
            per[heat_index(new[name])] += 1;
        }
    }
    kept.sort_by_key(|x| (heat_index(x.heat), x.line));
    *leaks = kept;
    *heat = new;
}

fn check(text: &[u8], ext: Option<&[u32]>) -> Result<String, i32> {
    let toks = tokenize(text);
    let mut p = P { t: text, toks, i: 0, line: 1, depth: 0 };
    let s = match p.script() {
        Ok(s) => s,
        Err(Fail) => return Err(if p.depth > MAX_DEPTH { 2 } else { 1 }),
    };
    let mut heat = heat_of(&s, &HashMap::new());
    let map_funcs: HashSet<String> = heat.keys().cloned().collect();
    let globals_: HashSet<&str> = s.globals.iter().map(|g| g.name.as_str()).collect();
    let mut leaks: Vec<Leak> = vec![];
    for f in &s.functions {
        for mut x in leaks_of(f, &map_funcs, Kinds::Base) {
            x.function = f.name.clone();
            x.heat = heat[&f.name];
            leaks.push(x);
        }
    }
    leaks.sort_by_key(|x| (heat_index(x.heat), x.line));
    let mut count = leaks.len() as i64;
    let mut per = [0i64; 4];
    for x in &leaks {
        per[heat_index(x.heat)] += 1;
    }
    if let Some(lines) = ext {
        supplement(&s, lines, &mut heat, &mut leaks, &mut count, &mut per);
    }
    let mut called: HashSet<String> = HashSet::new();
    let mut note = |n: N| match n {
        N::E(Expr::Call { name, args, .. }) => {
            called.insert(name.clone());
            if name == "ExecuteFunc" && !args.is_empty() {
                if let Expr::Literal { kind: Lit::Str, text } = &args[0] {
                    called.insert(String::from_utf8_lossy(&unescape(&text[1..text.len() - 1])).into_owned());
                }
            }
        }
        N::E(Expr::FuncRef { name }) => {
            called.insert(name.clone());
        }
        _ => {}
    };
    for g in &s.globals {
        if let Some(e) = &g.init {
            walk_expr(e, &mut note);
        }
    }
    for f in s.natives.iter().chain(s.functions.iter()) {
        walk_function(f, &mut note);
    }
    let mut start: Vec<(&str, &str)> = vec![];
    for (name, code) in [("InitGlobals", "init_globals_not_called"), ("RunInitializationTriggers", "init_triggers_not_called")] {
        if map_funcs.contains(name) && !called.contains(name) {
            start.push((code, name));
        }
    }
    let mut assigned: HashSet<String> = HashSet::new();
    let mut reads: HashMap<String, usize> = HashMap::new();
    for f in &s.functions {
        let mut targets: HashSet<*const Expr> = HashSet::new();
        walk_function(f, |n| {
            if let N::S(Stmt::Set { target, .. }) = n {
                let tgt: &Expr = match target {
                    Expr::Index { base, .. } => base,
                    t => t,
                };
                if let Expr::Name { name, .. } = tgt {
                    assigned.insert(name.clone());
                    targets.insert(tgt as *const Expr);
                }
            }
        });
        walk_function(f, |n| {
            if let N::E(e @ Expr::Name { name, .. }) = n {
                if globals_.contains(name.as_str()) && !targets.contains(&(e as *const Expr)) {
                    *reads.entry(name.clone()).or_insert(0) += 1;
                }
            }
        });
    }
    let mut never: Vec<(String, String, usize)> = vec![];
    for g in &s.globals {
        if !g.is_constant && !g.has_init {
            if let Some(r) = reads.get(&g.name) {
                if !assigned.contains(&g.name) {
                    let typ = if g.is_array { format!("{} array", g.typ) } else { g.typ.clone() };
                    never.push((g.name.clone(), typ, *r));
                }
            }
        }
    }
    never.sort_by(|a, b| b.2.cmp(&a.2).then_with(|| a.0.cmp(&b.0)));
    let mut o = String::with_capacity(4096);
    o.push_str("{\"leaks\": [");
    for (i, x) in leaks.iter().take(200).enumerate() {
        if i > 0 {
            o.push_str(", ");
        }
        o.push_str("{\"rule\": ");
        json_str(x.rule, &mut o);
        o.push_str(", \"creator\": ");
        json_str(&x.creator, &mut o);
        o.push_str(&format!(", \"line\": {}", x.line));
        if let Some((k, v)) = &x.extra {
            o.push_str(", ");
            json_str(k, &mut o);
            o.push_str(": ");
            json_str(v, &mut o);
        }
        o.push_str(", \"function\": ");
        json_str(&x.function, &mut o);
        o.push_str(", \"heat\": ");
        json_str(x.heat, &mut o);
        o.push('}');
    }
    o.push_str("], \"start\": [");
    for (i, (code, name)) in start.iter().enumerate() {
        if i > 0 {
            o.push_str(", ");
        }
        o.push_str("{\"code\": ");
        json_str(code, &mut o);
        o.push_str(", \"name\": ");
        json_str(name, &mut o);
        o.push('}');
    }
    o.push_str("], \"never_assigned\": [");
    for (i, (name, typ, r)) in never.iter().take(40).enumerate() {
        if i > 0 {
            o.push_str(", ");
        }
        o.push_str("{\"name\": ");
        json_str(name, &mut o);
        o.push_str(", \"type\": ");
        json_str(typ, &mut o);
        o.push_str(&format!(", \"reads\": {}}}", r));
    }
    o.push_str("], \"heat\": {");
    for (i, h) in HEATS.iter().enumerate() {
        if i > 0 {
            o.push_str(", ");
        }
        o.push_str(&format!("\"{}\": {}", h, heat.values().filter(|v| *v == h).count()));
    }
    o.push_str("}, \"counts\": {");
    o.push_str(&format!("\"leaks\": {}, \"never_assigned\": {}, \"start\": {}", count, never.len(), start.len()));
    for (i, h) in HEATS.iter().enumerate() {
        o.push_str(&format!(", \"leaks_{}\": {}", h, per[i]));
    }
    o.push_str("}}");
    Ok(o)
}

#[no_mangle]
pub extern "C" fn jass_checks(text: *const u8, len: usize, out: *mut *mut u8, out_len: *mut usize) -> i32 {
    checks_run(text, len, None, out, out_len)
}

#[no_mangle]
pub extern "C" fn jass_checks_ext(
    text: *const u8,
    len: usize,
    lines: *const u32,
    nlines: usize,
    out: *mut *mut u8,
    out_len: *mut usize,
) -> i32 {
    if lines.is_null() && nlines > 0 {
        return 3;
    }
    let l: Vec<u32> = if nlines > 0 { unsafe { std::slice::from_raw_parts(lines, nlines) }.to_vec() } else { vec![] };
    checks_run(text, len, Some(l), out, out_len)
}

fn checks_run(text: *const u8, len: usize, ext: Option<Vec<u32>>, out: *mut *mut u8, out_len: *mut usize) -> i32 {
    if text.is_null() || out.is_null() || out_len.is_null() {
        return 3;
    }
    let data: Vec<u8> = unsafe { std::slice::from_raw_parts(text, len) }.to_vec();
    let worker = std::thread::Builder::new().stack_size(512 << 20).spawn(move || {
        panic::catch_unwind(|| {
            let t: &[u8] = if data.starts_with(&[0xEF, 0xBB, 0xBF]) { &data[3..] } else { &data[..] };
            check(t, ext.as_deref())
        })
    });
    let r = match worker {
        Ok(h) => match h.join() {
            Ok(Ok(r)) => r,
            _ => Err(3),
        },
        Err(_) => Err(3),
    };
    match r {
        Ok(json) => {
            let mut b = json.into_bytes().into_boxed_slice();
            unsafe {
                *out_len = b.len();
                *out = b.as_mut_ptr();
            }
            std::mem::forget(b);
            0
        }
        Err(code) => code,
    }
}

fn crypt_table() -> Vec<u32> {
    let mut t = vec![0u32; 0x500];
    let mut seed: u32 = 0x0010_0001;
    for i in 0..0x100usize {
        let mut idx = i;
        while idx < 0x500 {
            seed = (seed * 125 + 3) % 0x2AAAAB;
            let hi = (seed & 0xFFFF) << 16;
            seed = (seed * 125 + 3) % 0x2AAAAB;
            t[idx] = hi | (seed & 0xFFFF);
            idx += 0x100;
        }
    }
    t
}

#[inline]
fn upper_mpq(c: u8) -> u8 {
    if (0x61..=0x7A).contains(&c) {
        c - 32
    } else if c == 0x2F {
        0x5C
    } else {
        c
    }
}

struct Part {
    ascii: bool,
    var: [Option<Vec<u8>>; 3],
}

fn read_parts(buf: &[u8], pos: &mut usize) -> Option<Vec<Part>> {
    let rd_u32 = |b: &[u8], p: &mut usize| -> Option<u32> {
        let v = u32::from_le_bytes(b.get(*p..*p + 4)?.try_into().ok()?);
        *p += 4;
        Some(v)
    };
    let n = rd_u32(buf, pos)? as usize;
    let mut out = Vec::with_capacity(n);
    for _ in 0..n {
        let flags = *buf.get(*pos)?;
        *pos += 1;
        let mut var: [Option<Vec<u8>>; 3] = [None, None, None];
        let ascii = flags & 0x80 != 0;
        let labels: Vec<usize> = if ascii { vec![0] } else { (0..3).filter(|l| flags & (1 << l) != 0).collect() };
        for l in labels {
            let len = rd_u32(buf, pos)? as usize;
            var[l] = Some(buf.get(*pos..*pos + len)?.to_vec());
            *pos += len;
        }
        out.push(Part { ascii, var });
    }
    Some(out)
}

#[inline]
fn spelling(p: &Part, label: usize) -> Option<&Vec<u8>> {
    if p.ascii {
        p.var[0].as_ref()
    } else {
        p.var[label].as_ref()
    }
}

struct PairSet {
    bits: Vec<u64>,
    bits_mask: u32,
    tab: Vec<u64>,
    tab_mask: usize,
    shift: u32,
    zero: bool,
}

impl PairSet {
    fn new(pairs: &[u64]) -> PairSet {
        let mut cap = 16usize;
        while cap < pairs.len() * 2 {
            cap <<= 1;
        }
        let mut nbits = 1usize << 16;
        while nbits < pairs.len() * 16 && nbits < (1 << 30) {
            nbits <<= 1;
        }
        let mut s = PairSet {
            bits: vec![0u64; nbits / 64],
            bits_mask: (nbits - 1) as u32,
            tab: vec![0u64; cap],
            tab_mask: cap - 1,
            shift: 64 - cap.trailing_zeros(),
            zero: false,
        };
        for &k in pairs {
            let h1 = (k >> 32) as u32 & s.bits_mask;
            s.bits[(h1 >> 6) as usize] |= 1u64 << (h1 & 63);
            if k == 0 {
                s.zero = true;
                continue;
            }
            let mut i = s.slot(k);
            loop {
                if s.tab[i] == k {
                    break;
                }
                if s.tab[i] == 0 {
                    s.tab[i] = k;
                    break;
                }
                i = (i + 1) & s.tab_mask;
            }
        }
        s
    }

    #[inline(always)]
    fn slot(&self, k: u64) -> usize {
        (k.wrapping_mul(0x9E37_79B9_7F4A_7C15) >> self.shift) as usize & self.tab_mask
    }

    #[inline(always)]
    fn maybe_h1(&self, h1: u32) -> bool {
        let x = h1 & self.bits_mask;
        self.bits[(x >> 6) as usize] & (1u64 << (x & 63)) != 0
    }

    #[inline]
    fn contains(&self, k: u64) -> bool {
        if k == 0 {
            return self.zero;
        }
        let mut i = self.slot(k);
        loop {
            let v = self.tab[i];
            if v == k {
                return true;
            }
            if v == 0 {
                return false;
            }
            i = (i + 1) & self.tab_mask;
        }
    }
}

struct HalfTab {
    t: [u32; 256],
    up: [u32; 256],
}

impl HalfTab {
    fn new(crypt: &[u32], base: usize) -> HalfTab {
        let mut h = HalfTab { t: [0; 256], up: [0; 256] };
        for c in 0..256usize {
            let u = upper_mpq(c as u8) as usize;
            h.t[c] = crypt[base + u];
            h.up[c] = u as u32;
        }
        h
    }

    #[inline(always)]
    fn step(&self, a: u32, b: u32, c0: u8) -> (u32, u32) {
        let a2 = self.t[c0 as usize] ^ a.wrapping_add(b);
        let b2 = self.up[c0 as usize].wrapping_add(a2).wrapping_add(b).wrapping_add(b << 5).wrapping_add(3);
        (a2, b2)
    }

    #[inline(always)]
    fn one(&self, st: (u32, u32), bytes: &[u8]) -> (u32, u32) {
        let (mut a, mut b) = st;
        for &c in bytes {
            let r = self.step(a, b, c);
            a = r.0;
            b = r.1;
        }
        (a, b)
    }

    #[inline(always)]
    fn four(&self, st: [(u32, u32); 4], s: [&[u8]; 4]) -> [(u32, u32); 4] {
        let m = s[0].len().min(s[1].len()).min(s[2].len()).min(s[3].len());
        let (mut a0, mut b0) = st[0];
        let (mut a1, mut b1) = st[1];
        let (mut a2, mut b2) = st[2];
        let (mut a3, mut b3) = st[3];
        for i in 0..m {
            let r0 = self.step(a0, b0, s[0][i]);
            let r1 = self.step(a1, b1, s[1][i]);
            let r2 = self.step(a2, b2, s[2][i]);
            let r3 = self.step(a3, b3, s[3][i]);
            a0 = r0.0;
            b0 = r0.1;
            a1 = r1.0;
            b1 = r1.1;
            a2 = r2.0;
            b2 = r2.1;
            a3 = r3.0;
            b3 = r3.1;
        }
        [
            self.one((a0, b0), &s[0][m..]),
            self.one((a1, b1), &s[1][m..]),
            self.one((a2, b2), &s[2][m..]),
            self.one((a3, b3), &s[3][m..]),
        ]
    }
}

static SEARCH_THREADS: std::sync::atomic::AtomicUsize = std::sync::atomic::AtomicUsize::new(0);

fn search_threads() -> usize {
    match SEARCH_THREADS.load(std::sync::atomic::Ordering::Relaxed) {
        0 => std::thread::available_parallelism().map(|n| n.get()).unwrap_or(1).clamp(1, 8),
        n => n,
    }
}

#[no_mangle]
pub extern "C" fn mpq_search_threads(n: usize) -> usize {
    SEARCH_THREADS.store(n.min(64), std::sync::atomic::Ordering::Relaxed);
    search_threads()
}

fn name_search(crypt: &[u32], folders: &[Part], names: &[Part], exts: &[Part], keys: &PairSet, threads: usize) -> Vec<u32> {
    const START: (u32, u32) = (0x7FED7FED, 0xEEEEEEEE);
    const PER: usize = 512;
    let mut tasks: Vec<Vec<(usize, usize, usize, usize)>> = Vec::new();
    let mut cur: Vec<(usize, usize, usize, usize)> = Vec::new();
    let mut work = 0usize;
    for (i, f) in folders.iter().enumerate() {
        for label in 0..3usize {
            if spelling(f, label).is_none() {
                continue;
            }
            let mut j = 0;
            while j < names.len() {
                let e = (j + PER).min(names.len());
                cur.push((i, label, j, e));
                work += e - j + 1;
                if work >= PER {
                    tasks.push(std::mem::take(&mut cur));
                    work = 0;
                }
                j = e;
            }
        }
    }
    if !cur.is_empty() {
        tasks.push(cur);
    }
    let t1 = HalfTab::new(crypt, 0x100);
    let t2 = HalfTab::new(crypt, 0x200);
    let unit = |t: &(usize, usize, usize, usize), out: &mut Vec<u32>| {
        let (i, label, j0, j1) = *t;
        let f = &folders[i];
        let fs = spelling(f, label).unwrap();
        let f1 = t1.one(START, fs);
        let f2 = t2.one(START, fs);
        let ex: Vec<(usize, &[u8])> =
            exts.iter().enumerate().filter_map(|(k, e)| spelling(e, label).map(|s| (k, &s[..]))).collect();
        let lanes: Vec<(usize, &[u8])> = names[j0..j1]
            .iter()
            .enumerate()
            .filter(|(_j, n)| !(f.ascii && n.ascii && label > 0))
            .filter_map(|(j, n)| spelling(n, label).map(|s| (j0 + j, &s[..])))
            .collect();
        let check = |ns: &[u8], es: &[u8], h1: u32| -> bool {
            let s2 = t2.one(f2, ns);
            let h2 = t2.one(s2, es).0;
            keys.contains(((h1 as u64) << 32) | h2 as u64)
        };
        let mut g = 0;
        while g + 4 <= lanes.len() {
            let q = [lanes[g], lanes[g + 1], lanes[g + 2], lanes[g + 3]];
            let n1 = t1.four([f1; 4], [q[0].1, q[1].1, q[2].1, q[3].1]);
            let mut found: Vec<(usize, usize)> = Vec::new();
            for &(k, es) in ex.iter() {
                let h = t1.four(n1, [es; 4]);
                for l in 0..4 {
                    if keys.maybe_h1(h[l].0) && check(q[l].1, es, h[l].0) {
                        found.push((l, k));
                    }
                }
            }
            if !found.is_empty() {
                found.sort_unstable();
                for (l, k) in found {
                    out.extend_from_slice(&[i as u32, q[l].0 as u32, k as u32, label as u32]);
                }
            }
            g += 4;
        }
        for &(j, ns) in &lanes[g..] {
            let n1 = t1.one(f1, ns);
            for &(k, es) in &ex {
                let h1 = t1.one(n1, es).0;
                if keys.maybe_h1(h1) && check(ns, es, h1) {
                    out.extend_from_slice(&[i as u32, j as u32, k as u32, label as u32]);
                }
            }
        }
    };
    let run = |t: &Vec<(usize, usize, usize, usize)>, out: &mut Vec<u32>| {
        for u in t {
            unit(u, out);
        }
    };
    let product = folders.len().saturating_mul(names.len()).saturating_mul(exts.len().max(1));
    let threads = if product < 4_000_000 { 1 } else { threads.clamp(1, 64).min(tasks.len().max(1)) };
    if threads <= 1 {
        let mut hits = Vec::new();
        for t in &tasks {
            run(t, &mut hits);
        }
        return hits;
    }
    let next = std::sync::atomic::AtomicUsize::new(0);
    let mut parts: Vec<(usize, Vec<u32>)> = Vec::new();
    std::thread::scope(|sc| {
        let hs: Vec<_> = (0..threads)
            .map(|_| {
                sc.spawn(|| {
                    let mut mine: Vec<(usize, Vec<u32>)> = Vec::new();
                    loop {
                        let k = next.fetch_add(1, std::sync::atomic::Ordering::Relaxed);
                        if k >= tasks.len() {
                            break;
                        }
                        let mut out = Vec::new();
                        run(&tasks[k], &mut out);
                        if !out.is_empty() {
                            mine.push((k, out));
                        }
                    }
                    mine
                })
            })
            .collect();
        for h in hs {
            match h.join() {
                Ok(m) => parts.extend(m),
                Err(e) => panic::resume_unwind(e),
            }
        }
    });
    parts.sort_unstable_by_key(|p| p.0);
    let mut hits = Vec::with_capacity(parts.iter().map(|p| p.1.len()).sum());
    for (_k, v) in parts {
        hits.extend(v);
    }
    hits
}

#[no_mangle]
pub extern "C" fn mpq_name_search(
    buf: *const u8,
    len: usize,
    pairs: *const u64,
    npairs: usize,
    out: *mut *mut u8,
    out_len: *mut usize,
) -> i32 {
    if buf.is_null() || out.is_null() || out_len.is_null() || (pairs.is_null() && npairs > 0) {
        return 1;
    }
    let r = panic::catch_unwind(|| {
        let b = unsafe { std::slice::from_raw_parts(buf, len) };
        let keys = PairSet::new(unsafe { std::slice::from_raw_parts(pairs, npairs) });
        let mut pos = 0usize;
        let folders = read_parts(b, &mut pos)?;
        let names = read_parts(b, &mut pos)?;
        let exts = read_parts(b, &mut pos)?;
        let crypt = crypt_table();
        Some(name_search(&crypt, &folders, &names, &exts, &keys, search_threads()))
    });
    match r {
        Ok(Some(hits)) => {
            let count = hits.len() / 4;
            let mut bytes: Vec<u8> = Vec::with_capacity(hits.len() * 4);
            for h in hits {
                bytes.extend_from_slice(&h.to_le_bytes());
            }
            let mut boxed = bytes.into_boxed_slice();
            unsafe {
                *out_len = count;
                *out = boxed.as_mut_ptr();
            }
            std::mem::forget(boxed);
            0
        }
        _ => 1,
    }
}

#[no_mangle]
pub extern "C" fn jass_free(p: *mut u8, len: usize) {
    if !p.is_null() {
        unsafe {
            drop(Box::from_raw(std::slice::from_raw_parts_mut(p, len)));
        }
    }
}

mod slk_parse;

mod lex;

mod lua_lex;

mod xxtea;

mod mdb3;

mod names;
