// The C ABI dispatch of the local_branch_audit and fdf_lint kernels in Rust.
pub mod fdf;
pub mod lba;
pub mod util;

use util::{put_opt_blob, put_opt_i64, put_u32, put_u8};

pub const VERSAO: u32 = 1;

#[no_mangle]
pub extern "C" fn lint_scan_versao() -> u32 {
    VERSAO
}

unsafe fn inp<'a>(ptr: *const u8, len: usize) -> Result<&'a [u8], ()> {
    if len == 0 {
        return Ok(&[]);
    }
    if ptr.is_null() {
        return Err(());
    }
    Ok(std::slice::from_raw_parts(ptr, len))
}

fn copy_out(resp: &[u8], out: *mut u8, cap: usize) -> i64 {
    if resp.len() > cap {
        return -1;
    }
    if resp.is_empty() {
        return 0;
    }
    if out.is_null() {
        return -2;
    }
    unsafe {
        std::ptr::copy_nonoverlapping(resp.as_ptr(), out, resp.len());
    }
    resp.len() as i64
}

fn enc_lba(r: &lba::LbaOut) -> Vec<u8> {
    let mut o = Vec::new();
    put_u32(&mut o, r.nlinhas);
    put_u32(&mut o, r.records.len() as u32);
    for rec in &r.records {
        put_u32(&mut o, rec.line);
        put_opt_i64(&mut o, rec.jass);
        put_opt_blob(&mut o, rec.funcao.as_deref());
        util::put_blob(&mut o, rec.categoria.as_bytes());
        util::put_blob(&mut o, &rec.chamada);
        put_opt_blob(&mut o, rec.via.as_deref());
    }
    o
}

fn enc_defs(names: &[Vec<u8>]) -> Vec<u8> {
    let mut o = Vec::new();
    put_u32(&mut o, names.len() as u32);
    for n in names {
        util::put_blob(&mut o, n);
    }
    o
}

fn enc_lint(r: &fdf::LintOut) -> Vec<u8> {
    let mut o = Vec::new();
    put_u32(&mut o, r.findings.len() as u32);
    for f in &r.findings {
        util::put_blob(&mut o, f.code.as_bytes());
        util::put_blob(&mut o, f.severity.as_bytes());
        put_u32(&mut o, f.line);
        util::put_blob(&mut o, &f.text);
    }
    put_u32(&mut o, r.includes.len() as u32);
    for (line, inc) in &r.includes {
        put_u32(&mut o, *line);
        util::put_blob(&mut o, inc);
    }
    put_u32(&mut o, r.inherits.len() as u32);
    for (line, parent, in_mains) in &r.inherits {
        put_u32(&mut o, *line);
        util::put_blob(&mut o, parent);
        put_u8(&mut o, if *in_mains { 1 } else { 0 });
    }
    o
}

#[no_mangle]
pub unsafe extern "C" fn lint_scan_lba(
    text: *const u8,
    len: usize,
    lua: i32,
    maximo: u32,
    seguir: i32,
    marcas: *const u8,
    marcas_n: usize,
    out: *mut u8,
    cap: usize,
) -> i64 {
    let d = match inp(text, len) {
        Ok(x) => x,
        Err(_) => return -2,
    };
    let mut pairs: Vec<(u64, i64)> = Vec::with_capacity(marcas_n);
    if marcas_n > 0 {
        if marcas.is_null() {
            return -2;
        }
        let raw = unsafe { std::slice::from_raw_parts(marcas, marcas_n * 16) };
        for ch in raw.chunks_exact(16) {
            let a = u64::from_le_bytes(ch[0..8].try_into().unwrap());
            let b = i64::from_le_bytes(ch[8..16].try_into().unwrap());
            pairs.push((a, b));
        }
    }
    let r = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| {
        lba::analisa(d, lua != 0, maximo as usize, seguir != 0, &pairs)
    }));
    match r {
        Ok(Ok(x)) => copy_out(&enc_lba(&x), out, cap),
        _ => -2,
    }
}

#[no_mangle]
pub unsafe extern "C" fn lint_scan_fdf_defs(
    text: *const u8,
    len: usize,
    out: *mut u8,
    cap: usize,
) -> i64 {
    let d = match inp(text, len) {
        Ok(x) => x,
        Err(_) => return -2,
    };
    let r = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| fdf::definitions(d)));
    match r {
        Ok(Ok(x)) => copy_out(&enc_defs(&x), out, cap),
        _ => -2,
    }
}

#[no_mangle]
pub unsafe extern "C" fn lint_scan_fdf_lint(
    text: *const u8,
    len: usize,
    out: *mut u8,
    cap: usize,
) -> i64 {
    let d = match inp(text, len) {
        Ok(x) => x,
        Err(_) => return -2,
    };
    let r = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| fdf::lint_text(d)));
    match r {
        Ok(Ok(x)) => copy_out(&enc_lint(&x), out, cap),
        _ => -2,
    }
}
