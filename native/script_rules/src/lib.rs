// The C ABI dispatch of the script rules, reference tables and script names in Rust.
mod names;
mod refs;
mod rules;
mod stream;

use std::panic::{catch_unwind, AssertUnwindSafe};

pub const VERSAO: u32 = 2;
const OP_REFERENCE: u32 = 1;
const OP_RULES: u32 = 2;
const OP_NAMES: u32 = 3;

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
    fn bytes(&mut self) -> Result<&'a [u8], ()> {
        let n = self.u32()? as usize;
        self.take(n)
    }
}

fn run_big<R: Send, F: FnOnce() -> Result<R, ()> + Send>(f: F) -> Option<R> {
    std::thread::scope(|s| {
        let handle = std::thread::Builder::new()
            .stack_size(128 << 20)
            .spawn_scoped(s, move || catch_unwind(AssertUnwindSafe(f)))
            .ok()?;
        match handle.join() {
            Ok(Ok(Ok(r))) => Some(r),
            _ => None,
        }
    })
}

fn dispatch(op: u32, req: &[u8]) -> Option<Vec<u8>> {
    match op {
        OP_REFERENCE => {
            let mut r = R::new(req);
            let common = r.bytes().ok()?;
            let blizzard = r.bytes().ok()?;
            let ai = r.bytes().ok()?;
            let res = run_big(move || refs::reference(common, blizzard, ai))?;
            Some(rules::encode_tables(&res))
        }
        OP_RULES => {
            let mut r = R::new(req);
            let old = r.u8().ok()? != 0;
            let mask_bytes = r.take(10).ok()?;
            let mut mask = [0u8; 10];
            mask.copy_from_slice(mask_bytes);
            let n = r.u32().ok()? as usize;
            let mut ntypes: Vec<&[u8]> = Vec::with_capacity(n.min(1024));
            for _ in 0..n {
                ntypes.push(r.bytes().ok()?);
            }
            let stream = r.bytes().ok()?;
            let text = r.bytes().ok()?;
            let res = run_big(move || rules::execute(stream, text, old, &mask, &ntypes))?;
            Some(res)
        }
        OP_NAMES => {
            let mut r = R::new(req);
            let text = r.bytes().ok()?;
            let (clean, words) = run_big(move || names::script_names(text).ok_or(()))?;
            let mut w = Vec::with_capacity(clean.len() + words.len() * 12 + 8);
            w.extend_from_slice(&(words.len() as u32).to_le_bytes());
            for x in &words {
                w.extend_from_slice(&(x.len() as u32).to_le_bytes());
                w.extend_from_slice(x);
            }
            w.extend_from_slice(&(clean.len() as u32).to_le_bytes());
            w.extend_from_slice(&clean);
            Some(w)
        }
        _ => None,
    }
}

#[no_mangle]
pub extern "C" fn sr_versao() -> u32 {
    VERSAO
}

#[no_mangle]
pub extern "C" fn sr_call(
    op: u32,
    req: *const u8,
    req_len: usize,
    out: *mut u8,
    cap: usize,
) -> i64 {
    if req.is_null() && req_len > 0 {
        return -2;
    }
    let req_slice: &[u8] = if req_len == 0 {
        &[]
    } else {
        unsafe { std::slice::from_raw_parts(req, req_len) }
    };
    let res = match catch_unwind(AssertUnwindSafe(|| dispatch(op, req_slice))) {
        Ok(Some(v)) => v,
        _ => return -2,
    };
    if res.len() > cap {
        return -1;
    }
    if !res.is_empty() {
        if out.is_null() {
            return -2;
        }
        unsafe {
            std::ptr::copy_nonoverlapping(res.as_ptr(), out, res.len());
        }
    }
    res.len() as i64
}
