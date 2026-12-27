// The C ABI v2 and JSON output of the single-player lock analysis in Rust, with the shared tree stream and WTS table entries.
mod analysis;
mod ir;
mod jass_parse;
mod lua_parse;
mod regras;
mod stream_ir;
#[cfg(test)]
mod tests;
mod wts;

use analysis::{Analysis, AnalysisOut, Consts, OtherUse};
use ir::{Ir, StrId};
use crate::ir::HashMap;
use std::panic::{catch_unwind, AssertUnwindSafe};

pub const VERSAO: u32 = 2;

struct Reader<'a> {
    b: &'a [u8],
    p: usize,
}

impl<'a> Reader<'a> {
    fn u32(&mut self) -> Option<u32> {
        if self.p + 4 > self.b.len() {
            return None;
        }
        let v = u32::from_le_bytes([
            self.b[self.p],
            self.b[self.p + 1],
            self.b[self.p + 2],
            self.b[self.p + 3],
        ]);
        self.p += 4;
        Some(v)
    }

    fn i64(&mut self) -> Option<i64> {
        if self.p + 8 > self.b.len() {
            return None;
        }
        let mut a = [0u8; 8];
        a.copy_from_slice(&self.b[self.p..self.p + 8]);
        self.p += 8;
        Some(i64::from_le_bytes(a))
    }

    fn bytes(&mut self) -> Option<&'a [u8]> {
        let n = self.u32()? as usize;
        if self.p + n > self.b.len() {
            return None;
        }
        let v = &self.b[self.p..self.p + n];
        self.p += n;
        Some(v)
    }
}

fn parse_strings<'a>(raw: &'a [u8]) -> Result<Vec<(i64, &'a [u8])>, ()> {
    if raw.is_empty() {
        return Ok(Vec::new());
    }
    let mut r = Reader { b: raw, p: 0 };
    let n = r.u32().ok_or(())? as usize;
    let mut out = Vec::with_capacity(n);
    for _ in 0..n {
        let k = r.i64().ok_or(())?;
        let v = r.bytes().ok_or(())?;
        out.push((k, v));
    }
    if r.p != raw.len() {
        return Err(());
    }
    Ok(out)
}

fn json_esc(out: &mut Vec<u8>, bytes: &[u8]) {
    out.push(b'"');
    for &b in bytes {
        match b {
            b'"' => out.extend_from_slice(b"\\\""),
            b'\\' => out.extend_from_slice(b"\\\\"),
            b'\n' => out.extend_from_slice(b"\\n"),
            b'\r' => out.extend_from_slice(b"\\r"),
            b'\t' => out.extend_from_slice(b"\\t"),
            0x00..=0x1f => {
                out.extend_from_slice(format!("\\u{:04x}", b).as_bytes());
            }
            _ => out.push(b),
        }
    }
    out.push(b'"');
}

fn write_site(out: &mut Vec<u8>, ir: &Ir, s: &analysis::SiteOut) {
    out.extend_from_slice(b"{\"function\":");
    json_esc(out, ir.sbytes(s.function));
    out.extend_from_slice(format!(",\"line\":{},\"detection\":", s.line).as_bytes());
    json_esc(out, s.detection.as_bytes());
    out.extend_from_slice(b",\"what\":");
    json_esc(out, s.what.as_bytes());
    out.push(b'}');
}

fn write_other(out: &mut Vec<u8>, ir: &Ir, o: &OtherUse) {
    out.push(b'{');
    out.extend_from_slice(b"\"function\":");
    json_esc(out, ir.sbytes(o.function));
    out.extend_from_slice(format!(",\"line\":{}", o.line).as_bytes());
    if o.detection_first {
        out.extend_from_slice(b",\"detection\":");
        json_esc(out, o.detection.as_bytes());
        out.extend_from_slice(b",\"kind\":");
        json_esc(out, o.kind.as_bytes());
    } else {
        out.extend_from_slice(b",\"kind\":");
        json_esc(out, o.kind.as_bytes());
        out.extend_from_slice(b",\"detection\":");
        json_esc(out, o.detection.as_bytes());
    }
    if let Some(w) = &o.what {
        out.extend_from_slice(b",\"what\":");
        json_esc(out, w.as_bytes());
    }
    out.push(b'}');
}

fn to_json(ir: &Ir, out: &AnalysisOut) -> Vec<u8> {
    let mut j = Vec::with_capacity(256 + out.sites.len() * 128 + out.others.len() * 96);
    j.extend_from_slice(b"{\"found\":");
    j.extend_from_slice(if out.sites.is_empty() { b"false" } else { b"true" });
    j.extend_from_slice(b",\"cheat\":");
    j.extend_from_slice(if out.cheat { b"true" } else { b"false" });
    j.extend_from_slice(b",\"sites\":[");
    for (i, s) in out.sites.iter().enumerate() {
        if i > 0 {
            j.push(b',');
        }
        write_site(&mut j, ir, s);
    }
    j.extend_from_slice(b"],\"other_uses\":[");
    for (i, o) in out.others.iter().enumerate() {
        if i > 0 {
            j.push(b',');
        }
        write_other(&mut j, ir, o);
    }
    j.extend_from_slice(b"]}");
    j
}

fn analyze_ir(ir: &mut Ir, raw_strings: Vec<(i64, &[u8])>) -> Result<Vec<u8>, ()> {
    ir.finish();
    let mut smap: HashMap<i64, StrId> = HashMap::default();
    for (k, b) in raw_strings {
        let id = ir.intern(b);
        smap.insert(k, id);
    }
    let c = Consts::new(ir);
    let an = Analysis::new(ir, c, smap);
    let out = an.scan(ir)?;
    Ok(to_json(ir, &out))
}

fn analyze_inner(text: &[u8], lang: u32, sdata: &[u8]) -> Result<Vec<u8>, ()> {
    let lang_lua = match lang {
        0 => false,
        1 => true,
        _ => return Err(()),
    };
    let raw_strings = parse_strings(sdata)?;
    let mut ir = Ir::new(lang_lua);
    if lang_lua {
        lua_parse::to_ir(text, &mut ir)?;
    } else {
        jass_parse::to_ir(text, &mut ir)?;
    }
    analyze_ir(&mut ir, raw_strings)
}

fn analyze_stream_inner(stream: &[u8], sdata: &[u8]) -> Result<Vec<u8>, ()> {
    let raw_strings = parse_strings(sdata)?;
    let mut ir = Ir::new(false);
    stream_ir::to_ir(stream, &mut ir)?;
    analyze_ir(&mut ir, raw_strings)
}

pub fn analyze_json(text: &[u8], lang: u32, sdata: &[u8]) -> Option<Vec<u8>> {
    analyze_inner(text, lang, sdata).ok()
}

pub fn analyze_stream_json(stream: &[u8], sdata: &[u8]) -> Option<Vec<u8>> {
    analyze_stream_inner(stream, sdata).ok()
}

#[no_mangle]
pub extern "C" fn single_player_scan_versao() -> u32 {
    VERSAO
}

#[no_mangle]
pub extern "C" fn single_player_scan_analyze(
    text: *const u8,
    len: usize,
    lang: u32,
    strings: *const u8,
    slen: usize,
    out: *mut *mut u8,
    out_len: *mut usize,
) -> i32 {
    if out.is_null() || out_len.is_null() || (len > 0 && text.is_null()) || (slen > 0 && strings.is_null()) {
        return 3;
    }
    let data: &[u8] = if len == 0 { &[] } else { unsafe { std::slice::from_raw_parts(text, len) } };
    let sdata: &[u8] = if slen == 0 { &[] } else { unsafe { std::slice::from_raw_parts(strings, slen) } };
    let outcome = std::thread::scope(|scope| {
        match std::thread::Builder::new()
            .stack_size(128 << 20)
            .spawn_scoped(scope, || catch_unwind(AssertUnwindSafe(|| analyze_inner(data, lang, sdata))))
        {
            Ok(handle) => handle.join().ok(),
            Err(_) => None,
        }
    });
    let outcome = match outcome {
        Some(r) => r,
        None => return 3,
    };
    match outcome {
        Ok(Ok(bytes)) => {
            let mut b = bytes.into_boxed_slice();
            unsafe {
                *out_len = b.len();
                *out = b.as_mut_ptr();
            }
            std::mem::forget(b);
            0
        }
        Ok(Err(())) => 1,
        Err(_) => 3,
    }
}

#[no_mangle]
pub extern "C" fn single_player_scan_analyze_stream(
    stream: *const u8,
    len: usize,
    strings: *const u8,
    slen: usize,
    out: *mut *mut u8,
    out_len: *mut usize,
) -> i32 {
    if out.is_null() || out_len.is_null() || (len > 0 && stream.is_null()) || (slen > 0 && strings.is_null()) {
        return 3;
    }
    let data: &[u8] = if len == 0 { &[] } else { unsafe { std::slice::from_raw_parts(stream, len) } };
    let sdata: &[u8] = if slen == 0 { &[] } else { unsafe { std::slice::from_raw_parts(strings, slen) } };
    let outcome = std::thread::scope(|scope| {
        match std::thread::Builder::new()
            .stack_size(256 << 20)
            .spawn_scoped(scope, || catch_unwind(AssertUnwindSafe(|| analyze_stream_inner(data, sdata))))
        {
            Ok(handle) => handle.join().ok(),
            Err(_) => None,
        }
    });
    let outcome = match outcome {
        Some(r) => r,
        None => return 3,
    };
    match outcome {
        Ok(Ok(bytes)) => {
            let mut b = bytes.into_boxed_slice();
            unsafe {
                *out_len = b.len();
                *out = b.as_mut_ptr();
            }
            std::mem::forget(b);
            0
        }
        Ok(Err(())) => 1,
        Err(_) => 3,
    }
}

#[no_mangle]
pub extern "C" fn single_player_scan_wts(
    data: *const u8,
    len: usize,
    out: *mut *mut u8,
    out_len: *mut usize,
) -> i32 {
    if out.is_null() || out_len.is_null() || (len > 0 && data.is_null()) {
        return 3;
    }
    let src: &[u8] = if len == 0 { &[] } else { unsafe { std::slice::from_raw_parts(data, len) } };
    let outcome = std::thread::scope(|scope| {
        match std::thread::Builder::new().stack_size(16 << 20).spawn_scoped(scope, || {
            catch_unwind(AssertUnwindSafe(|| -> Result<Vec<u8>, ()> {
                let entries = wts::parse(src).ok_or(())?;
                let mut b = Vec::new();
                b.extend_from_slice(&(entries.len() as u32).to_le_bytes());
                for (k, v) in entries {
                    b.extend_from_slice(&(k.len() as u32).to_le_bytes());
                    b.extend_from_slice(&k);
                    b.extend_from_slice(&(v.len() as u32).to_le_bytes());
                    b.extend_from_slice(&v);
                }
                Ok(b)
            }))
        }) {
            Ok(handle) => handle.join().ok(),
            Err(_) => None,
        }
    });
    let outcome = match outcome {
        Some(r) => r,
        None => return 3,
    };
    match outcome {
        Ok(Ok(bytes)) => {
            let mut b = bytes.into_boxed_slice();
            unsafe {
                *out_len = b.len();
                *out = b.as_mut_ptr();
            }
            std::mem::forget(b);
            0
        }
        Ok(Err(())) => 1,
        Err(_) => 3,
    }
}

#[no_mangle]
pub extern "C" fn single_player_scan_free(p: *mut u8, len: usize) {
    if p.is_null() {
        return;
    }
    unsafe {
        let _ = Box::from_raw(std::ptr::slice_from_raw_parts_mut(p, len));
    }
}
