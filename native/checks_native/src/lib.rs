// The C ABI dispatch of the small Reforged check kernels in Rust.
mod aicalls;
mod blp;
mod citations;
mod jpegflat;
mod literals;
mod objects;
mod spelled;

use std::panic::{catch_unwind, AssertUnwindSafe};

pub const VERSAO: u32 = 1;

const OP_SPELLED_TEXTS: u32 = 1;
const OP_SOF_SIZE: u32 = 2;
const OP_BLP_CHECK: u32 = 3;
const OP_OBJECT_ICON: u32 = 4;
const OP_SCRIPT_LITERALS: u32 = 5;
const OP_CITED_ANY: u32 = 6;
const OP_AI_CALLS: u32 = 7;
const OP_JPEG_ALPHA_FLAT: u32 = 8;

pub struct R<'a> {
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
    fn rest(&self) -> &'a [u8] {
        &self.b[self.p..]
    }
}

pub fn put_bytes(out: &mut Vec<u8>, b: &[u8]) {
    out.extend_from_slice(&(b.len() as u32).to_le_bytes());
    out.extend_from_slice(b);
}

pub fn put_u32(out: &mut Vec<u8>, v: u32) {
    out.extend_from_slice(&v.to_le_bytes());
}

fn dispatch(op: u32, req: &[u8]) -> Option<Vec<u8>> {
    let mut r = R::new(req);
    match op {
        OP_SPELLED_TEXTS => {
            let text = r.rest();
            let textos = spelled::spelled_texts(text);
            let mut out = Vec::new();
            put_u32(&mut out, textos.len() as u32);
            for t in &textos {
                put_bytes(&mut out, t);
            }
            Some(out)
        }
        OP_SOF_SIZE => {
            let flag = r.u8().ok()?;
            let max = r.u64().ok()?;
            let jpg = r.rest();
            let top = if flag == 0 { None } else { Some(max) };
            let r0 = blp::sof_size(jpg, top);
            let mut out = Vec::new();
            match r0 {
                Some((w, h)) => {
                    out.push(0);
                    put_u32(&mut out, w);
                    put_u32(&mut out, h);
                }
                None => out.push(1),
            }
            Some(out)
        }
        OP_BLP_CHECK => {
            let has = r.u8().ok()?;
            let game = if has != 0 {
                Some((r.u32().ok()?, r.u32().ok()?, r.u32().ok()?))
            } else {
                None
            };
            let has_top = r.u8().ok()?;
            let topv = r.u64().ok()?;
            let max_pixels = if has_top != 0 { Some(topv) } else { None };
            let data = r.rest();
            match blp::check(data, game, max_pixels) {
                blp::BlpResult::Fallback => Some(vec![1]),
                blp::BlpResult::Issues(issues, alpha_last) => {
                    let mut json = String::from("[");
                    for (i, it) in issues.iter().enumerate() {
                        if i > 0 {
                            json.push(',');
                        }
                        json.push_str(&it.to_json());
                    }
                    json.push(']');
                    let mut out = Vec::new();
                    out.push(0);
                    put_bytes(&mut out, json.as_bytes());
                    out.extend_from_slice(&(alpha_last as i64).to_le_bytes());
                    Some(out)
                }
            }
        }
        OP_OBJECT_ICON => {
            let levelled = r.u8().ok()? != 0;
            let nf = r.u32().ok()? as usize;
            if nf > 1024 {
                return None;
            }
            let mut fields = Vec::with_capacity(nf);
            for _ in 0..nf {
                let f = r.take(4).ok()?;
                fields.push([f[0], f[1], f[2], f[3]]);
            }
            let data = r.rest();
            match objects::icon_strings(data, levelled, &fields) {
                None => Some(vec![1]),
                Some(items) => {
                    let mut out = Vec::new();
                    out.push(0);
                    put_u32(&mut out, items.len() as u32);
                    for (ident, field, value) in &items {
                        out.extend_from_slice(ident);
                        out.extend_from_slice(field);
                        put_bytes(&mut out, value);
                    }
                    Some(out)
                }
            }
        }
        OP_SCRIPT_LITERALS => {
            let lua = r.u8().ok()? != 0;
            let script = r.rest();
            let lits = literals::script_literals(script, lua);
            let mut out = Vec::new();
            put_u32(&mut out, lits.len() as u32);
            for s in &lits {
                put_bytes(&mut out, s);
            }
            Some(out)
        }
        OP_CITED_ANY => {
            let high = r.u8().ok()? != 0;
            let data = r.rest();
            let ms = citations::cited_any_matches(data, high);
            let mut out = Vec::new();
            put_u32(&mut out, ms.len() as u32);
            for m in &ms {
                put_bytes(&mut out, m);
            }
            Some(out)
        }
        OP_AI_CALLS => {
            let text = r.rest();
            let calls = aicalls::ai_calls(text);
            let mut out = Vec::new();
            put_u32(&mut out, calls.len() as u32);
            for c in &calls {
                put_bytes(&mut out, c);
            }
            Some(out)
        }
        OP_JPEG_ALPHA_FLAT => {
            let jpg = r.rest();
            let mut out = Vec::new();
            out.push(if jpegflat::alpha_flat(jpg) == Some(true) { 0 } else { 1 });
            Some(out)
        }
        _ => None,
    }
}

#[no_mangle]
pub extern "C" fn checks_native_versao() -> u32 {
    VERSAO
}

#[no_mangle]
pub extern "C" fn checks_native_call(
    op: u32,
    req: *const u8,
    req_len: usize,
    out: *mut u8,
    cap: usize,
) -> i64 {
    let req_slice: &[u8] = if req_len == 0 {
        &[]
    } else {
        if req.is_null() {
            return -2;
        }
        unsafe { std::slice::from_raw_parts(req, req_len) }
    };
    let res = catch_unwind(AssertUnwindSafe(|| dispatch(op, req_slice)));
    let bytes = match res {
        Ok(Some(v)) => v,
        _ => return -2,
    };
    if bytes.len() > cap {
        return -1;
    }
    if !bytes.is_empty() {
        if out.is_null() {
            return -2;
        }
        unsafe {
            std::ptr::copy_nonoverlapping(bytes.as_ptr(), out, bytes.len());
        }
    }
    bytes.len() as i64
}

#[cfg(test)]
mod tests {
    #[test]
    fn version() {
        assert_eq!(super::VERSAO, 1);
    }
}
