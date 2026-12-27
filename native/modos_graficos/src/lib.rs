// The C ABI dispatch of the graphics-mode scan kernels in Rust.
mod analysis;
mod ini;
mod objects;
mod objrefs;
mod paths;
mod slk;

use std::panic::{catch_unwind, AssertUnwindSafe};

pub const VERSAO: u32 = 1;

const OP_NORM: u32 = 1;
const OP_FORMS: u32 = 2;
const OP_MODEL_PATHS: u32 = 3;
const OP_OBJECTS: u32 = 4;
const OP_SLK_ROWS: u32 = 5;
const OP_ANALYSE: u32 = 6;
const OP_OBJECT_REFS: u32 = 7;
const OP_INI_FILES: u32 = 8;

struct R<'a> {
    b: &'a [u8],
    p: usize,
}

impl<'a> R<'a> {
    fn new(b: &'a [u8]) -> R<'a> {
        R { b, p: 0 }
    }
    fn take(&mut self, n: usize) -> Result<&'a [u8], ()> {
        if self.p.checked_add(n).map_or(true, |e| e > self.b.len()) {
            return Err(());
        }
        let s = &self.b[self.p..self.p + n];
        self.p += n;
        Ok(s)
    }
    fn u8(&mut self) -> Result<u8, ()> {
        Ok(self.take(1)?[0])
    }
    fn u32(&mut self) -> Result<u32, ()> {
        let b = self.take(4)?;
        Ok(u32::from_le_bytes([b[0], b[1], b[2], b[3]]))
    }
    fn u64(&mut self) -> Result<u64, ()> {
        let b = self.take(8)?;
        Ok(u64::from_le_bytes([b[0], b[1], b[2], b[3], b[4], b[5], b[6], b[7]]))
    }
    fn i64(&mut self) -> Result<i64, ()> {
        Ok(self.u64()? as i64)
    }
    fn bytes(&mut self) -> Result<&'a [u8], ()> {
        let n = self.u32()? as usize;
        self.take(n)
    }
}

fn put_bytes(out: &mut Vec<u8>, b: &[u8]) {
    out.extend_from_slice(&(b.len() as u32).to_le_bytes());
    out.extend_from_slice(b);
}

fn put_u32(out: &mut Vec<u8>, v: u32) {
    out.extend_from_slice(&v.to_le_bytes());
}

fn dispatch(op: u32, req: &[u8]) -> Result<Vec<u8>, ()> {
    let mut r = R::new(req);
    let mut out = Vec::new();
    match op {
        OP_NORM => {
            let p = r.bytes()?;
            put_bytes(&mut out, &paths::norm(p));
        }
        OP_FORMS => {
            let win = r.u8()? != 0;
            let p = r.bytes()?;
            let fs = paths::forms(p, win);
            put_u32(&mut out, fs.len() as u32);
            for f in fs {
                put_bytes(&mut out, &f);
            }
        }
        OP_MODEL_PATHS => {
            let win = r.u8()? != 0;
            let n = r.u32()? as usize;
            let mut res: Vec<Option<Vec<Vec<u8>>>> = Vec::with_capacity(n);
            for _ in 0..n {
                let field = r.bytes()?;
                let value = r.bytes()?;
                let has = r.u8()? != 0;
                let nvar = if has { Some(r.i64()?) } else { None };
                if !field.is_ascii() || !value.is_ascii() {
                    res.push(None);
                } else {
                    res.push(Some(paths::model_paths(field, value, nvar, win)));
                }
            }
            put_u32(&mut out, res.len() as u32);
            for item in res {
                match item {
                    None => out.push(1),
                    Some(list) => {
                        out.push(0);
                        put_u32(&mut out, list.len() as u32);
                        for p in list {
                            put_bytes(&mut out, &p);
                        }
                    }
                }
            }
        }
        OP_OBJECTS => {
            let levels = r.u8()? != 0;
            let data = r.bytes()?;
            let objs = objects::objects(data, levels)?;
            put_u32(&mut out, objs.len() as u32);
            for o in objs {
                put_u32(&mut out, o.table);
                put_bytes(&mut out, &o.parent);
                put_bytes(&mut out, &o.new);
                put_u32(&mut out, o.vals.len() as u32);
                for (f, v) in o.vals {
                    put_bytes(&mut out, &f);
                    put_bytes(&mut out, &v);
                }
            }
        }
        OP_SLK_ROWS => {
            let key_col = r.bytes()?;
            let n = r.u32()? as usize;
            let mut cols = Vec::with_capacity(n);
            for _ in 0..n {
                cols.push(r.bytes()?.to_vec());
            }
            let data = r.bytes()?;
            let rows = slk::rows(data, key_col, &cols)?;
            put_u32(&mut out, rows.len() as u32);
            for (rid, cells) in rows {
                put_bytes(&mut out, &rid);
                put_u32(&mut out, cells.len() as u32);
                for (c, v) in cells {
                    put_bytes(&mut out, &c);
                    match v {
                        Some(v) => {
                            out.push(1);
                            put_bytes(&mut out, &v);
                        }
                        None => out.push(0),
                    }
                }
            }
        }
        OP_ANALYSE => {
            let win = r.u8()? != 0;
            let ni = r.u32()? as usize;
            let mut in_map = Vec::with_capacity(ni);
            for _ in 0..ni {
                in_map.push(r.bytes()?.to_vec());
            }
            let nb = r.u32()? as usize;
            let mut base = Vec::with_capacity(nb);
            for _ in 0..nb {
                let p = r.bytes()?.to_vec();
                let ns = r.u32()? as usize;
                let mut srcs = Vec::with_capacity(ns);
                for _ in 0..ns {
                    srcs.push(r.bytes()?.to_vec());
                }
                base.push((p, srcs));
            }
            let nc = r.u32()? as usize;
            let mut cache: std::collections::HashMap<Vec<u8>, Vec<Vec<u8>>> = std::collections::HashMap::new();
            for _ in 0..nc {
                let k = r.bytes()?.to_vec();
                let nr = r.u32()? as usize;
                let mut refs = Vec::with_capacity(nr);
                for _ in 0..nr {
                    refs.push(r.bytes()?.to_vec());
                }
                cache.insert(k, refs);
            }
            let nr = r.u32()? as usize;
            let mut resolve: std::collections::HashMap<Vec<u8>, [Option<Vec<u8>>; 3]> =
                std::collections::HashMap::with_capacity(nr);
            for _ in 0..nr {
                let p = r.bytes()?.to_vec();
                let mut keys: [Option<Vec<u8>>; 3] = [None, None, None];
                for m in 0..3 {
                    if r.u8()? != 0 {
                        keys[m] = Some(r.bytes()?.to_vec());
                    }
                }
                resolve.insert(p, keys);
            }
            let got = analysis::analyse(win, &in_map, &base, &cache, &resolve)?;
            for mode in got.missing {
                put_u32(&mut out, mode.len() as u32);
                for (p, srcs) in mode {
                    put_bytes(&mut out, &p);
                    put_u32(&mut out, srcs.len() as u32);
                    for s in srcs {
                        put_bytes(&mut out, &s);
                    }
                }
            }
            put_u32(&mut out, got.where_.len() as u32);
            for (k, modes) in got.where_ {
                put_bytes(&mut out, &k);
                put_u32(&mut out, modes.len() as u32);
                for (m, ck) in modes {
                    out.push(m as u8);
                    put_bytes(&mut out, &ck);
                }
            }
            put_u32(&mut out, got.nowhere.len() as u32);
            for x in got.nowhere {
                put_bytes(&mut out, &x);
            }
            put_u32(&mut out, got.examined.len() as u32);
            for x in got.examined {
                put_bytes(&mut out, &x);
            }
        }
        OP_OBJECT_REFS => {
            let win = r.u8()? != 0;
            let nf = r.u32()? as usize;
            let mut files: Vec<(bool, &[u8])> = Vec::with_capacity(nf);
            for _ in 0..nf {
                let lv = r.u8()? != 0;
                let d = r.bytes()?;
                files.push((lv, d));
            }
            let got = objrefs::object_refs(win, &files)?;
            put_u32(&mut out, got.len() as u32);
            for o in got {
                put_bytes(&mut out, &o.oid);
                put_bytes(&mut out, &o.parent);
                out.push(o.flags);
                match o.nvar {
                    objrefs::Nvar::None => out.push(0),
                    objrefs::Nvar::Value(v) => {
                        out.push(1);
                        out.extend_from_slice(&v.to_le_bytes());
                    }
                    objrefs::Nvar::Events(ev) => {
                        out.push(2);
                        put_u32(&mut out, ev.len() as u32);
                        for e in ev {
                            put_bytes(&mut out, &e);
                        }
                    }
                }
                put_u32(&mut out, o.pieces.len() as u32);
                for piece in o.pieces {
                    match piece {
                        objrefs::Piece::Paths(ps) => {
                            out.push(0);
                            put_u32(&mut out, ps.len() as u32);
                            for p in ps {
                                put_bytes(&mut out, &p);
                            }
                        }
                        objrefs::Piece::Field(f, v) => {
                            out.push(1);
                            put_bytes(&mut out, &f);
                            put_bytes(&mut out, &v);
                        }
                    }
                }
            }
        }
        OP_INI_FILES => {
            let data = r.bytes()?;
            let rows = ini::ini_files(data)?;
            put_u32(&mut out, rows.len() as u32);
            for (sec, mode, val) in rows {
                put_bytes(&mut out, &sec);
                put_bytes(&mut out, &mode);
                put_bytes(&mut out, &val);
            }
        }
        _ => return Err(()),
    }
    Ok(out)
}

#[no_mangle]
pub extern "C" fn mg_versao() -> u32 {
    VERSAO
}

#[no_mangle]
pub unsafe extern "C" fn mg_call(op: u32, req: *const u8, req_len: usize, out: *mut u8, cap: usize) -> i64 {
    let req_slice: &[u8] = if req_len == 0 {
        &[]
    } else if req.is_null() {
        return -2;
    } else {
        std::slice::from_raw_parts(req, req_len)
    };
    let got = catch_unwind(AssertUnwindSafe(|| dispatch(op, req_slice)));
    let res = match got {
        Ok(Ok(v)) => v,
        _ => return -2,
    };
    if res.len() > cap || (res.is_empty() && cap > 0 && out.is_null()) {
        return -1;
    }
    if !res.is_empty() {
        if out.is_null() {
            return -2;
        }
        std::ptr::copy_nonoverlapping(res.as_ptr(), out, res.len());
    }
    res.len() as i64
}
