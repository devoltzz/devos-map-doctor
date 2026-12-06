// The XXTEA rounds of the EHTA, XMPKG and 2SAJ3raw packages in Rust, the same bytes as the Python.
const DELTA: u32 = 0x9E37_79B9;

#[inline(always)]
fn mx(sum: u32, y: u32, z: u32, p: usize, e: u32, k: &[u32; 4]) -> u32 {
    ((z >> 5 ^ y << 2).wrapping_add(y >> 3 ^ z << 4)) ^ ((sum ^ y).wrapping_add(k[(p & 3) ^ e as usize] ^ z))
}

pub fn encrypt(v: &mut [u32], k: &[u32; 4]) {
    let n = v.len();
    if n < 2 {
        return;
    }
    let mut z = v[n - 1];
    let mut sum: u32 = 0;
    for _ in 0..(6 + 52 / n) {
        sum = sum.wrapping_add(DELTA);
        let e = (sum >> 2) & 3;
        for p in 0..n {
            let y = v[if p + 1 == n { 0 } else { p + 1 }];
            v[p] = v[p].wrapping_add(mx(sum, y, z, p, e, k));
            z = v[p];
        }
    }
}

pub fn decrypt(v: &mut [u32], k: &[u32; 4]) {
    let n = v.len();
    if n < 2 {
        return;
    }
    let mut sum: u32 = ((6 + 52 / n) as u32).wrapping_mul(DELTA);
    let mut y = v[0];
    while sum != 0 {
        let e = (sum >> 2) & 3;
        for p in (1..n).rev() {
            let z = v[p - 1];
            v[p] = v[p].wrapping_sub(mx(sum, y, z, p, e, k));
            y = v[p];
        }
        let z = v[n - 1];
        v[0] = v[0].wrapping_sub(mx(sum, y, z, 0, e, k));
        y = v[0];
        sum = sum.wrapping_sub(DELTA);
    }
}

#[no_mangle]
pub extern "C" fn xxtea_words(buf: *mut u8, len: usize, key: *const u8, dir: i32) -> i32 {
    if buf.is_null() || key.is_null() || len % 4 != 0 || len < 8 {
        return 1;
    }
    let r = std::panic::catch_unwind(|| {
        let b = unsafe { std::slice::from_raw_parts_mut(buf, len) };
        let kb = unsafe { std::slice::from_raw_parts(key, 16) };
        let mut k = [0u32; 4];
        for (i, w) in k.iter_mut().enumerate() {
            *w = u32::from_le_bytes([kb[4 * i], kb[4 * i + 1], kb[4 * i + 2], kb[4 * i + 3]]);
        }
        let mut v: Vec<u32> = b.chunks_exact(4).map(|c| u32::from_le_bytes([c[0], c[1], c[2], c[3]])).collect();
        if dir != 0 {
            decrypt(&mut v, &k);
        } else {
            encrypt(&mut v, &k);
        }
        for (c, w) in b.chunks_exact_mut(4).zip(v) {
            c.copy_from_slice(&w.to_le_bytes());
        }
    });
    if r.is_ok() {
        0
    } else {
        1
    }
}
