// The MPQ cipher and the key search of a block without its name in Rust.
use std::sync::OnceLock;

pub fn tabela() -> &'static [u32; 0x500] {
    static T: OnceLock<[u32; 0x500]> = OnceLock::new();
    T.get_or_init(|| {
        let mut t = [0u32; 0x500];
        let mut seed: u32 = 0x0010_0001;
        for i in 0..0x100 {
            let mut idx = i;
            while idx < 0x500 {
                seed = (seed * 125 + 3) % 0x2AAAAB;
                let a = (seed & 0xFFFF) << 16;
                seed = (seed * 125 + 3) % 0x2AAAAB;
                t[idx] = a | (seed & 0xFFFF);
                idx += 0x100;
            }
        }
        t
    })
}

#[inline(always)]
fn mix(k: u32) -> u32 {
    ((!k) << 0x15).wrapping_add(0x1111_1111) | (k >> 0x0B)
}

pub fn decifra(buf: &mut [u8], key: u32) {
    let t = tabela();
    let mut key = key;
    let mut sd: u32 = 0xEEEE_EEEE;
    for c in buf.chunks_exact_mut(4) {
        sd = sd.wrapping_add(t[0x400 + (key & 0xFF) as usize]);
        let v = u32::from_le_bytes([c[0], c[1], c[2], c[3]]);
        let pt = v ^ key.wrapping_add(sd);
        c.copy_from_slice(&pt.to_le_bytes());
        key = mix(key);
        sd = pt.wrapping_add(sd).wrapping_add(sd << 5).wrapping_add(3);
    }
}

pub fn detecta_todas<F: Fn(u32) -> bool>(enc0: u32, enc1: u32, d0: u32, aceita: F, saida: &mut Vec<u32>) {
    let t = tabela();
    let k12 = (enc0 ^ d0).wrapping_sub(0xEEEE_EEEE);
    for i in 0..0x100usize {
        let k1 = k12.wrapping_sub(t[0x400 + i]);
        let k2 = 0xEEEE_EEEEu32.wrapping_add(t[0x400 + (k1 & 0xFF) as usize]);
        if enc0 ^ k1.wrapping_add(k2) != d0 {
            continue;
        }
        let salvo = k1;
        let k1 = mix(k1);
        let k2 = d0.wrapping_add(k2).wrapping_add(k2 << 5).wrapping_add(3);
        let k2 = k2.wrapping_add(t[0x400 + (k1 & 0xFF) as usize]);
        if aceita(enc1 ^ k1.wrapping_add(k2)) {
            saida.push(salvo);
        }
    }
}

pub fn chaves_setores(tab: &[u8], tam_setor: u64, tam_tabela: u64) -> Vec<u32> {
    let mut out = Vec::new();
    if tab.len() < 8 {
        return out;
    }
    let e0 = u32::from_le_bytes([tab[0], tab[1], tab[2], tab[3]]);
    let e1 = u32::from_le_bytes([tab[4], tab[5], tab[6], tab[7]]);
    let mut ks = Vec::new();
    for d0 in tam_tabela..tam_tabela + 4 {
        if d0 > 0xFFFF_FFFF {
            break;
        }
        ks.clear();
        detecta_todas(e0, e1, d0 as u32, |v| (v as u64) <= tam_setor + d0, &mut ks);
        for &k in &ks {
            out.push(k.wrapping_add(1));
        }
    }
    out
}

pub fn chave_conteudo(d: &[u8], tam: u64) -> Option<u32> {
    if d.len() < 8 {
        return None;
    }
    let e0 = u32::from_le_bytes([d[0], d[1], d[2], d[3]]);
    let e1 = u32::from_le_bytes([d[4], d[5], d[6], d[7]]);
    let mut ks = Vec::new();
    let casos: [(u32, u8); 5] = [(0x584C444D, 0), (0x31504C42, 1), (0x46464952, 2), (0x00905A4D, 3), (0x6D783F3C, 4)];
    for &(d0, qual) in casos.iter() {
        ks.clear();
        detecta_todas(e0, e1, d0, |v| match qual {
            0 => v == 0x53524556,
            1 => v == 0 || v == 1,
            2 => tam >= 8 && (v as u64) == tam - 8,
            3 => v == 3,
            _ => v == 0x6576206C,
        }, &mut ks);
        if let Some(&k) = ks.first() {
            return Some(k);
        }
    }
    None
}
