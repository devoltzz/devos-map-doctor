// The MPQ block validation, read, light head validation and masked-asset scan of mpqread.py in Rust (no dependencies), many blocks per call on threads, as a library the engine loads.
pub mod bloco;
pub mod crypt;
pub mod inflate;

use bloco::{Mpq, Oficina, Pedido, Resposta, NAO_DECIDIDO};
use std::sync::atomic::{AtomicUsize, Ordering};

pub const VERSAO: u32 = 3;

#[no_mangle]
pub extern "C" fn mpqb_versao() -> u32 {
    VERSAO
}

fn um(m: &Mpq, op: u32, p: &Pedido, of: &mut Oficina) -> Resposta {
    let r = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| match op {
        0 => bloco::valida(m, p, of),
        1 => {
            let mut v = Vec::new();
            let mut r = bloco::le(m, p, of, &mut v);
            if r.codigo == bloco::L_OK && !v.is_empty() {
                let mut v = std::mem::ManuallyDrop::new(v);
                r.nsaida = v.len() as u64;
                r.capsaida = v.capacity() as u64;
                r.ptr = v.as_mut_ptr() as u64;
            } else if r.codigo == bloco::L_OK {
                r.nsaida = 0;
            }
            r
        }
        2 => bloco::valida_leve(m, p, of, if p.modo & 2 != 0 { Some(p.chave) } else { None }),
        3 => bloco::xor4_scan(m, p, of, false),
        4 => bloco::xor4_scan(m, p, of, true),
        _ => Resposta { codigo: NAO_DECIDIDO, ..Default::default() },
    }));
    match r {
        Ok(x) => x,
        Err(_) => {
            *of = Oficina::new();
            Resposta { codigo: NAO_DECIDIDO, ..Default::default() }
        }
    }
}

#[no_mangle]
pub unsafe extern "C" fn mpqb_solta(ptr: u64, n: u64, cap: u64) {
    if ptr != 0 {
        drop(Vec::from_raw_parts(ptr as *mut u8, n as usize, cap as usize));
    }
}

#[no_mangle]
pub unsafe extern "C" fn mpqb_lote(op: u32, dados: *const u8, n: usize, hoff: u64, setor: u64,
                                   pedidos: *const Pedido, respostas: *mut Resposta, k: usize, fios: u32) -> i32 {
    if k == 0 {
        return 0;
    }
    if dados.is_null() && n != 0 || pedidos.is_null() || respostas.is_null() {
        return 1;
    }
    let d: &[u8] = if n == 0 { &[] } else { std::slice::from_raw_parts(dados, n) };
    let peds = std::slice::from_raw_parts(pedidos, k);
    let resp = std::slice::from_raw_parts_mut(respostas, k);
    if setor == 0 {
        for r in resp.iter_mut() {
            *r = Resposta { codigo: NAO_DECIDIDO, ..Default::default() };
        }
        return 0;
    }
    let m = Mpq { d, hoff, setor };
    lote(&m, op, peds, resp, fios);
    0
}

#[no_mangle]
pub unsafe extern "C" fn mpqb_inflate(body: *const u8, n: usize, expected: usize, out: *mut u8, cap: usize,
                                      nout: *mut usize) -> i32 {
    let b: &[u8] = if n == 0 { &[] } else { std::slice::from_raw_parts(body, n) };
    let mut v = Vec::new();
    let mut t = inflate::Tabelas::new();
    match inflate::inflate(b, expected, &mut v, &mut t) {
        Ok(()) => {
            let k = v.len().min(cap);
            std::ptr::copy_nonoverlapping(v.as_ptr(), out, k);
            *nout = k;
            0
        }
        Err(true) => 1,
        Err(false) => 2,
    }
}

#[no_mangle]
pub unsafe extern "C" fn mpqb_setor(sector: *const u8, n: usize, expected: usize, out: *mut u8, cap: usize,
                                    nout: *mut usize) -> i32 {
    let s: &[u8] = if n == 0 { &[] } else { std::slice::from_raw_parts(sector, n) };
    let mut v = Vec::new();
    let mut t = inflate::Tabelas::new();
    match bloco::descomprime_pub(s, expected, &mut v, &mut t) {
        Ok(()) => {
            let k = v.len().min(cap);
            std::ptr::copy_nonoverlapping(v.as_ptr(), out, k);
            *nout = k;
            0
        }
        Err(c) => c,
    }
}

pub fn lote(m: &Mpq, op: u32, peds: &[Pedido], resp: &mut [Resposta], fios: u32) {
    let k = peds.len();
    let fios = (fios.max(1) as usize).min(k);
    if fios <= 1 {
        let mut of = Oficina::new();
        for (p, r) in peds.iter().zip(resp.iter_mut()) {
            *r = um(m, op, p, &mut of);
        }
        return;
    }
    let mut ordem: Vec<usize> = (0..k).collect();
    ordem.sort_by_key(|&i| std::cmp::Reverse(peds[i].fs));
    let prox = AtomicUsize::new(0);
    let saidas: Vec<std::sync::Mutex<Vec<(usize, Resposta)>>> =
        (0..fios).map(|_| std::sync::Mutex::new(Vec::new())).collect();
    std::thread::scope(|sc| {
        for f in 0..fios {
            let (ordem, prox, saidas) = (&ordem, &prox, &saidas);
            sc.spawn(move || {
                let mut of = Oficina::new();
                let mut meus = Vec::new();
                loop {
                    let j = prox.fetch_add(1, Ordering::Relaxed);
                    if j >= k {
                        break;
                    }
                    let i = ordem[j];
                    meus.push((i, um(m, op, &peds[i], &mut of)));
                }
                *saidas[f].lock().unwrap() = meus;
            });
        }
    });
    for s in saidas {
        for (i, r) in s.into_inner().unwrap() {
            resp[i] = r;
        }
    }
}
