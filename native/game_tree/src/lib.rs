// The game-tree index, layer resolution, three-mode analysis and game-path name hits of game_paths, modos_graficos, fdf_lint and sombra_jogo in Rust.
use std::collections::{HashMap, HashSet};
use std::sync::{Arc, Mutex, OnceLock};

pub const VERSAO: u32 = 1;

const ROOT: &[u8] = b"war3.w3mod:";
const IMAGE: &[&[u8]] = &[b".dds", b".blp", b".tga", b".tif", b".png"];
const MODEL: &[&[u8]] = &[b".mdx", b".mdl"];
const SOUND: &[&[u8]] = &[b".flac", b".ogg", b".wav", b".mp3"];
const SOMBRA_IMAGEM: &[&[u8]] = &[b".blp", b".tga", b".dds"];
const SOMBRA_MODELO: &[&[u8]] = &[b".mdx", b".mdl"];
const MODES: usize = 3;
const CHAINS: [[&[u8]; 3]; 3] = [
    [b"", b"", b""],
    [b"_hd.w3mod:", b"", b""],
    [b"_de.w3mod:", b"_hd.w3mod:", b""],
];
const CHAIN_LEN: [usize; 3] = [1, 2, 3];
const MODE_NAMES: [&str; 3] = ["sd", "hd", "de"];

#[inline]
fn hash_bytes(b: &[u8]) -> u64 {
    let mut h: u64 = 0x9e3779b97f4a7c15 ^ (b.len() as u64);
    let mut chunks = b.chunks_exact(8);
    for c in &mut chunks {
        let v = u64::from_le_bytes([c[0], c[1], c[2], c[3], c[4], c[5], c[6], c[7]]);
        h = (h ^ v).wrapping_mul(0x100000001b3);
        h = h.rotate_left(13);
    }
    for &c in chunks.remainder() {
        h = (h ^ (c as u64)).wrapping_mul(0x100000001b3);
    }
    h ^ (h >> 32)
}

fn is_space(c: u8) -> bool {
    matches!(c, b'\t' | b'\n' | 0x0b | 0x0c | b'\r' | 0x1c | 0x1d | 0x1e | 0x1f | b' ')
}

fn norm_modos(raw: &[u8]) -> Vec<u8> {
    let mut a = 0;
    let mut b = raw.len();
    while a < b && is_space(raw[a]) {
        a += 1;
    }
    while b > a && is_space(raw[b - 1]) {
        b -= 1;
    }
    while a < b && raw[a] == b'"' {
        a += 1;
    }
    while b > a && raw[b - 1] == b'"' {
        b -= 1;
    }
    let mut out = Vec::with_capacity(b - a + 4);
    let mut prev_bs = false;
    let mut leading = true;
    for &c in &raw[a..b] {
        let c = if c == b'/' { b'\\' } else { c };
        if c == b'\\' {
            if prev_bs {
                continue;
            }
            prev_bs = true;
            if leading {
                continue;
            }
        } else {
            prev_bs = false;
            leading = false;
        }
        out.push(if c >= b'A' && c <= b'Z' { c + 32 } else { c });
    }
    out
}

fn norm_simple(raw: &[u8]) -> Vec<u8> {
    let mut out = Vec::with_capacity(raw.len());
    let mut started = false;
    for &c in raw {
        let c = if c == b'/' { b'\\' } else { c };
        if !started && c == b'\\' {
            continue;
        }
        started = true;
        out.push(if c >= b'A' && c <= b'Z' { c + 32 } else { c });
    }
    out
}

fn rfind(p: &[u8], c: u8) -> isize {
    match p.iter().rposition(|&x| x == c) {
        Some(i) => i as isize,
        None => -1,
    }
}

fn split_ext<'a>(p: &'a [u8], windows: bool) -> (&'a [u8], &'a [u8]) {
    let mut si = rfind(p, if windows { b'\\' } else { b'/' });
    if windows {
        let alt = rfind(p, b'/');
        if alt > si {
            si = alt;
        }
    }
    let di = rfind(p, b'.');
    if di > si {
        let mut fi = si + 1;
        while fi < di {
            if p[fi as usize] != b'.' {
                return (&p[..di as usize], &p[di as usize..]);
            }
            fi += 1;
        }
    }
    (p, b"")
}

fn ext_in(ext: &[u8], list: &[&[u8]]) -> bool {
    list.iter().any(|x| *x == ext)
}

fn forms_modos(raw: &[u8], windows: bool) -> Vec<Vec<u8>> {
    let p = norm_modos(raw);
    let (stem, ext) = split_ext(&p, windows);
    let list: Option<&[&[u8]]> = if ext_in(ext, IMAGE) {
        Some(IMAGE)
    } else if ext_in(ext, MODEL) {
        Some(MODEL)
    } else if ext_in(ext, SOUND) {
        Some(SOUND)
    } else {
        None
    };
    match list {
        Some(exts) => exts.iter().map(|e| {
            let mut v = Vec::with_capacity(stem.len() + e.len());
            v.extend_from_slice(stem);
            v.extend_from_slice(e);
            v
        }).collect(),
        None => vec![p],
    }
}

fn lower_ascii(b: &[u8]) -> Vec<u8> {
    b.iter().map(|&c| if c >= b'A' && c <= b'Z' { c + 32 } else { c }).collect()
}

struct ShortIndex {
    blob: Vec<u8>,
    offs: Vec<u32>,
    slots: Vec<u32>,
}

impl ShortIndex {
    fn build(raw: &[u8], n_shorts: usize) -> Result<ShortIndex, ()> {
        let (blob, offs) = split_shorts(raw)?;
        if offs.len() != n_shorts + 1 {
            return Err(());
        }
        let slots = {
            let fr = |i: usize| key_at(&blob, &offs, i);
            build_table(n_shorts, &fr)?
        };
        Ok(ShortIndex { blob, offs, slots })
    }

    fn index_of(&self, short: &[u8]) -> Option<usize> {
        if self.slots.is_empty() {
            return None;
        }
        let mask = self.slots.len() - 1;
        let h = hash_bytes(short);
        let mut p = (h as usize) & mask;
        loop {
            let s = self.slots[p];
            if s == 0 {
                return None;
            }
            let idx = (s - 1) as usize;
            if key_at(&self.blob, &self.offs, idx) == short {
                return Some(idx);
            }
            p = (p + 1) & mask;
        }
    }

    fn at(&self, i: usize) -> &[u8] {
        key_at(&self.blob, &self.offs, i)
    }
}

struct FullData {
    keys: Vec<u8>,
    koffs: Vec<u32>,
    sstarts: Vec<u32>,
    skeys: Vec<u32>,
    n_keys: usize,
    slots: OnceLock<Vec<u32>>,
}

impl FullData {
    fn new(keys: Vec<u8>, koffs: Vec<u32>, sstarts: Vec<u32>, skeys: Vec<u32>,
           n_keys: usize, n_shorts: usize) -> Result<FullData, ()> {
        if koffs.len() != n_keys + 1 || sstarts.len() != n_shorts + 1 || skeys.len() != n_keys {
            return Err(());
        }
        if koffs.first().copied().unwrap_or(0) != 0 || sstarts.first().copied().unwrap_or(0) != 0 {
            return Err(());
        }
        for i in 0..n_keys {
            if koffs[i] > koffs[i + 1] {
                return Err(());
            }
            let s = koffs[i] as usize;
            let e = (koffs[i + 1] as usize).saturating_sub(1);
            if s > keys.len() || e > keys.len() || e < s {
                return Err(());
            }
        }
        if (sstarts[n_shorts] as usize) != skeys.len() {
            return Err(());
        }
        for i in 0..n_shorts {
            if sstarts[i] > sstarts[i + 1] || sstarts[i + 1] as usize > skeys.len() {
                return Err(());
            }
        }
        for &ki in &skeys {
            if ki as usize >= n_keys {
                return Err(());
            }
        }
        Ok(FullData { keys, koffs, sstarts, skeys, n_keys, slots: OnceLock::new() })
    }

    fn slots(&self) -> &Vec<u32> {
        self.slots.get_or_init(|| {
            let fr = |i: usize| key_at(&self.keys, &self.koffs, i);
            build_table(self.n_keys, &fr).unwrap_or_default()
        })
    }

    fn has(&self, key: &[u8]) -> bool {
        let slots = self.slots();
        if slots.is_empty() {
            return false;
        }
        let mask = slots.len() - 1;
        let h = hash_bytes(key);
        let mut p = (h as usize) & mask;
        loop {
            let s = slots[p];
            if s == 0 {
                return false;
            }
            if key_at(&self.keys, &self.koffs, (s - 1) as usize) == key {
                return true;
            }
            p = (p + 1) & mask;
        }
    }
}

struct GameTree {
    full: OnceLock<FullData>,
    shorts_raw: Vec<u8>,
    short_idx: OnceLock<Option<ShortIndex>>,
    n_shorts: usize,
}

#[inline]
fn key_at<'a>(blob: &'a [u8], offs: &[u32], i: usize) -> &'a [u8] {
    let s = offs[i] as usize;
    let e = (offs[i + 1] as usize).saturating_sub(1);
    let e = e.min(blob.len());
    if s > e || s > blob.len() {
        return b"";
    }
    &blob[s..e]
}

fn build_table<'a>(count: usize, slice: &dyn Fn(usize) -> &'a [u8]) -> Result<Vec<u32>, ()> {
    let cap = (count.saturating_mul(2).saturating_add(1)).next_power_of_two().max(16);
    let mask = cap - 1;
    let mut slots = vec![0u32; cap];
    for i in 0..count {
        let k = slice(i);
        let h = hash_bytes(k);
        let mut p = (h as usize) & mask;
        loop {
            if slots[p] == 0 {
                slots[p] = (i as u32) + 1;
                break;
            }
            p = (p + 1) & mask;
        }
    }
    Ok(slots)
}

fn parse_u32s(raw: &[u8], expected: usize) -> Result<Vec<u32>, ()> {
    if raw.len() != expected * 4 {
        return Err(());
    }
    let mut out = Vec::with_capacity(expected);
    for c in raw.chunks_exact(4) {
        out.push(u32::from_le_bytes([c[0], c[1], c[2], c[3]]));
    }
    Ok(out)
}

fn split_shorts(blob: &[u8]) -> Result<(Vec<u8>, Vec<u32>), ()> {
    let mut parts: Vec<&[u8]> = blob.split(|&b| b == 0).collect();
    if blob.is_empty() {
        parts.clear();
    } else if parts.last().map(|x| x.is_empty()).unwrap_or(false) {
        parts.pop();
    }
    let mut joined = Vec::with_capacity(blob.len());
    let mut offs = Vec::with_capacity(parts.len() + 1);
    let mut pos: u32 = 0;
    offs.push(0);
    for (i, p) in parts.iter().enumerate() {
        if i > 0 {
            joined.push(0);
            pos += 1;
        }
        joined.extend_from_slice(p);
        pos += p.len() as u32;
        offs.push(pos + 1);
    }
    Ok((joined, offs))
}

impl GameTree {
    fn build(keys: Vec<u8>, koffs: Vec<u32>, shorts: Vec<u8>, sstarts: Vec<u32>, skeys: Vec<u32>,
             n_keys: usize, n_shorts: usize) -> Result<GameTree, ()> {
        let full = FullData::new(keys, koffs, sstarts, skeys, n_keys, n_shorts)?;
        let gt = GameTree {
            full: OnceLock::new(),
            shorts_raw: shorts,
            short_idx: OnceLock::new(),
            n_shorts,
        };
        let _ = gt.full.set(full);
        Ok(gt)
    }

    fn build_short(shorts: Vec<u8>, n_shorts: usize) -> GameTree {
        GameTree {
            full: OnceLock::new(),
            shorts_raw: shorts,
            short_idx: OnceLock::new(),
            n_shorts,
        }
    }

    fn attach(&self, keys: Vec<u8>, koffs: Vec<u32>, sstarts: Vec<u32>, skeys: Vec<u32>,
              n_keys: usize, n_shorts: usize) -> Result<(), ()> {
        let full = FullData::new(keys, koffs, sstarts, skeys, n_keys, n_shorts)?;
        match self.full.set(full) {
            Ok(()) => Ok(()),
            Err(_) => Ok(()),
        }
    }

    fn has_full(&self, key: &[u8]) -> bool {
        match self.full.get() {
            Some(f) => f.has(key),
            None => false,
        }
    }

    fn shorts(&self) -> Option<&ShortIndex> {
        self.short_idx
            .get_or_init(|| ShortIndex::build(&self.shorts_raw, self.n_shorts).ok())
            .as_ref()
    }

    fn has_short(&self, short: &[u8]) -> Option<bool> {
        let si = self.shorts()?;
        Some(si.index_of(short).is_some())
    }

    fn keys_of_short(&self, short: &[u8]) -> Option<Vec<&[u8]>> {
        let si = self.shorts()?;
        let full = self.full.get()?;
        let idx = match si.index_of(short) {
            Some(i) => i,
            None => return Some(Vec::new()),
        };
        let s0 = full.sstarts[idx] as usize;
        let s1 = full.sstarts[idx + 1] as usize;
        let mut out = Vec::with_capacity(s1.saturating_sub(s0));
        for &ki in &full.skeys[s0..s1] {
            out.push(key_at(&full.keys, &full.koffs, ki as usize));
        }
        Some(out)
    }

    fn resolve_fs(&self, pre_de: &[Vec<u8>], pre_hd: &[Vec<u8>], pre_sd: &[Vec<u8>],
                  fs: &[Vec<u8>]) -> [Option<Vec<u8>>; 3] {
        let clean: Vec<&[u8]> = if fs.iter().any(|f| f.contains(&b':')) {
            fs.iter().filter(|f| !f.contains(&b':')).map(|f| f.as_slice()).collect()
        } else {
            fs.iter().map(|f| f.as_slice()).collect()
        };
        let mut out: [Option<Vec<u8>>; 3] = [None, None, None];
        let mut buf: Vec<u8> = Vec::with_capacity(128);
        for pre in pre_de {
            if out[2].is_some() {
                break;
            }
            for f in &clean {
                buf.clear();
                buf.extend_from_slice(pre);
                buf.extend_from_slice(f);
                if self.has_full(&buf) {
                    out[2] = Some(buf.clone());
                    break;
                }
            }
        }
        for pre in pre_hd {
            if out[2].is_some() && out[1].is_some() {
                break;
            }
            for f in &clean {
                buf.clear();
                buf.extend_from_slice(pre);
                buf.extend_from_slice(f);
                if self.has_full(&buf) {
                    if out[2].is_none() {
                        out[2] = Some(buf.clone());
                    }
                    if out[1].is_none() {
                        out[1] = Some(buf.clone());
                    }
                    break;
                }
            }
        }
        for pre in pre_sd {
            if out[2].is_some() && out[1].is_some() && out[0].is_some() {
                break;
            }
            for f in &clean {
                buf.clear();
                buf.extend_from_slice(pre);
                buf.extend_from_slice(f);
                if self.has_full(&buf) {
                    for i in [2usize, 1, 0] {
                        if out[i].is_none() {
                            out[i] = Some(buf.clone());
                        }
                    }
                    break;
                }
            }
        }
        out
    }
}

fn prefixes(tileset: &[u8]) -> Result<(Vec<Vec<u8>>, Vec<Vec<u8>>, Vec<Vec<u8>>), ()> {
    if !tileset.is_ascii() {
        return Err(());
    }
    let ts = lower_ascii(tileset);
    let build_chain = |mode: usize| -> Vec<Vec<u8>> {
        let mut out = Vec::new();
        for s in &CHAINS[mode][..CHAIN_LEN[mode]] {
            if !ts.is_empty() {
                let mut p = Vec::new();
                p.extend_from_slice(ROOT);
                p.extend_from_slice(s);
                p.extend_from_slice(b"_tilesets\\");
                p.extend_from_slice(&ts);
                p.extend_from_slice(b".w3mod:");
                out.push(p);
            }
            let mut p1 = Vec::new();
            p1.extend_from_slice(ROOT);
            p1.extend_from_slice(s);
            out.push(p1);
            let mut p2 = Vec::new();
            p2.extend_from_slice(ROOT);
            p2.extend_from_slice(s);
            p2.extend_from_slice(b"_locales\\enus.w3mod:");
            out.push(p2);
        }
        out
    };
    let ch_de = build_chain(2);
    let ch_hd = build_chain(1);
    let ch_sd = build_chain(0);
    let n_de = ch_de.len() - ch_hd.len();
    let n_hd = ch_hd.len() - ch_sd.len();
    let pre_de = ch_de[..n_de].to_vec();
    let pre_hd = ch_de[n_de..n_de + n_hd].to_vec();
    let pre_sd = ch_de[n_de + n_hd..].to_vec();
    Ok((pre_de, pre_hd, pre_sd))
}

struct Registry {
    next: u32,
    trees: Vec<(u32, Arc<GameTree>)>,
}

static REG: OnceLock<Mutex<Registry>> = OnceLock::new();

fn reg() -> &'static Mutex<Registry> {
    REG.get_or_init(|| Mutex::new(Registry { next: 1, trees: Vec::new() }))
}

fn get_tree(handle: u32) -> Option<Arc<GameTree>> {
    let r = reg().lock().ok()?;
    r.trees.iter().find(|(h, _)| *h == handle).map(|(_, t)| t.clone())
}

fn inp<'a>(ptr: *const u8, len: usize) -> Result<&'a [u8], ()> {
    if len == 0 {
        return Ok(&[]);
    }
    if ptr.is_null() {
        return Err(());
    }
    Ok(unsafe { std::slice::from_raw_parts(ptr, len) })
}

fn copy_out(resp: &[u8], out: *mut u8, cap: usize) -> i64 {
    if resp.len() > cap {
        return -1;
    }
    if !resp.is_empty() {
        if out.is_null() {
            return -2;
        }
        unsafe {
            std::ptr::copy_nonoverlapping(resp.as_ptr(), out, resp.len());
        }
    }
    resp.len() as i64
}

#[no_mangle]
pub extern "C" fn gt_versao() -> u32 {
    VERSAO
}

#[no_mangle]
pub unsafe extern "C" fn gt_tree_build(
    keys: *const u8, keys_len: usize,
    koffs: *const u8, koffs_len: usize,
    shorts: *const u8, shorts_len: usize,
    sstarts: *const u8, sstarts_len: usize,
    skeys: *const u8, skeys_len: usize,
    n_keys: u32, n_shorts: u32,
) -> i64 {
    let res = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| -> Result<u32, ()> {
        let kb = inp(keys, keys_len)?;
        let kofb = inp(koffs, koffs_len)?;
        let shb = inp(shorts, shorts_len)?;
        let ssb = inp(sstarts, sstarts_len)?;
        let skb = inp(skeys, skeys_len)?;
        let mut koffs_v = parse_u32s(kofb, (n_keys as usize) + 1)?;
        let mut sstarts_v = parse_u32s(ssb, (n_shorts as usize) + 1)?;
        let skeys_v = parse_u32s(skb, n_keys as usize)?;
        if koffs_v.is_empty() || sstarts_v.is_empty() {
            return Err(());
        }
        koffs_v[0] = 0;
        sstarts_v[0] = 0;
        let tree = GameTree::build(kb.to_vec(), koffs_v, shb.to_vec(), sstarts_v, skeys_v,
                                   n_keys as usize, n_shorts as usize)?;
        let mut r = reg().lock().map_err(|_| ())?;
        let h = r.next;
        r.next = r.next.wrapping_add(1).max(1);
        r.trees.push((h, Arc::new(tree)));
        while r.trees.len() > 8 {
            r.trees.remove(0);
        }
        Ok(h)
    }));
    match res {
        Ok(Ok(h)) => h as i64,
        _ => -1,
    }
}

#[no_mangle]
pub unsafe extern "C" fn gt_tree_build_short(shorts: *const u8, shorts_len: usize, n_shorts: u32) -> i64 {
    let res = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| -> Result<u32, ()> {
        let shb = inp(shorts, shorts_len)?;
        let tree = GameTree::build_short(shb.to_vec(), n_shorts as usize);
        let mut r = reg().lock().map_err(|_| ())?;
        let h = r.next;
        r.next = r.next.wrapping_add(1).max(1);
        r.trees.push((h, Arc::new(tree)));
        while r.trees.len() > 8 {
            r.trees.remove(0);
        }
        Ok(h)
    }));
    match res {
        Ok(Ok(h)) => h as i64,
        _ => -1,
    }
}

#[no_mangle]
pub unsafe extern "C" fn gt_tree_attach(
    handle: u32,
    keys: *const u8, keys_len: usize,
    koffs: *const u8, koffs_len: usize,
    sstarts: *const u8, sstarts_len: usize,
    skeys: *const u8, skeys_len: usize,
    n_keys: u32,
) -> i32 {
    let res = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| -> Result<(), ()> {
        let tree = get_tree(handle).ok_or(())?;
        if tree.full.get().is_some() {
            return Ok(());
        }
        let kb = inp(keys, keys_len)?;
        let kofb = inp(koffs, koffs_len)?;
        let ssb = inp(sstarts, sstarts_len)?;
        let skb = inp(skeys, skeys_len)?;
        let mut koffs_v = parse_u32s(kofb, (n_keys as usize) + 1)?;
        let mut sstarts_v = parse_u32s(ssb, (tree.n_shorts) + 1)?;
        let skeys_v = parse_u32s(skb, n_keys as usize)?;
        if koffs_v.is_empty() || sstarts_v.is_empty() {
            return Err(());
        }
        koffs_v[0] = 0;
        sstarts_v[0] = 0;
        tree.attach(kb.to_vec(), koffs_v, sstarts_v, skeys_v, n_keys as usize, tree.n_shorts)
    }));
    match res {
        Ok(Ok(())) => 0,
        _ => -1,
    }
}

#[no_mangle]
pub extern "C" fn gt_tree_free(handle: u32) {
    if let Ok(mut r) = reg().lock() {
        r.trees.retain(|(h, _)| *h != handle);
    }
}

#[no_mangle]
pub unsafe extern "C" fn gt_view_has(handle: u32, short: *const u8, len: usize) -> i32 {
    let tree = match get_tree(handle) {
        Some(t) => t,
        None => return -1,
    };
    let s = match inp(short, len) {
        Ok(x) => x,
        Err(_) => return -1,
    };
    match tree.has_short(s) {
        Some(true) => 1,
        Some(false) => 0,
        None => -1,
    }
}

fn enc_blobs(parts: &[&[u8]]) -> Vec<u8> {
    let mut total = 4usize;
    for p in parts {
        total += 4 + p.len();
    }
    let mut o = Vec::with_capacity(total);
    o.extend_from_slice(&(parts.len() as u32).to_le_bytes());
    for p in parts {
        o.extend_from_slice(&(p.len() as u32).to_le_bytes());
        o.extend_from_slice(p);
    }
    o
}

#[no_mangle]
pub unsafe extern "C" fn gt_view_keys(handle: u32, short: *const u8, len: usize, out: *mut u8, cap: usize) -> i64 {
    let tree = match get_tree(handle) {
        Some(t) => t,
        None => return -2,
    };
    let s = match inp(short, len) {
        Ok(x) => x,
        Err(_) => return -2,
    };
    let keys = match tree.keys_of_short(s) {
        Some(k) => k,
        None => return -2,
    };
    let resp = enc_blobs(&keys);
    copy_out(&resp, out, cap)
}

#[no_mangle]
pub unsafe extern "C" fn gt_view_glob(handle: u32, ext: *const u8, len: usize, out: *mut u8, cap: usize) -> i64 {
    let tree = match get_tree(handle) {
        Some(t) => t,
        None => return -2,
    };
    let e = match inp(ext, len) {
        Ok(x) => x,
        Err(_) => return -2,
    };
    let si = match tree.shorts() {
        Some(x) => x,
        None => return -2,
    };
    let mut out_slices: Vec<&[u8]> = Vec::new();
    for i in 0..tree.n_shorts as usize {
        let s = si.at(i);
        if s.ends_with(e) {
            out_slices.push(s);
        }
    }
    let resp = enc_blobs(&out_slices);
    copy_out(&resp, out, cap)
}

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
    fn blob(&mut self) -> Result<&'a [u8], ()> {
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
        1 => {
            let handle = r.u32()?;
            let windows = r.u8()? != 0;
            let tileset = r.blob()?;
            let n = r.u32()? as usize;
            let tree = get_tree(handle).ok_or(())?;
            if tree.full.get().is_none() {
                return Err(());
            }
            let pre = prefixes(tileset);
            let mut paths: Vec<&[u8]> = Vec::with_capacity(n);
            for _ in 0..n {
                paths.push(r.blob()?);
            }
            put_u32(&mut out, n as u32);
            for path in paths {
                if !path.is_ascii() || pre.is_err() {
                    out.push(1);
                    continue;
                }
                let (ref pde, ref phd, ref psd) = pre.as_ref().unwrap();
                let fs = forms_modos(path, windows);
                let keys = tree.resolve_fs(pde, phd, psd, &fs);
                out.push(0);
                for k in keys.iter() {
                    match k {
                        Some(k) => {
                            out.push(1);
                            put_bytes(&mut out, k);
                        }
                        None => out.push(0),
                    }
                }
            }
        }
        2 => {
            let handle = r.u32()?;
            let windows = r.u8()? != 0;
            let tileset = r.blob()?;
            let tree = get_tree(handle).ok_or(())?;
            if tree.full.get().is_none() {
                return Err(());
            }
            let (pde, phd, psd) = prefixes(tileset)?;
            let ni = r.u32()? as usize;
            let mut in_map: Vec<Vec<u8>> = Vec::with_capacity(ni);
            for _ in 0..ni {
                in_map.push(r.blob()?.to_vec());
            }
            let nb = r.u32()? as usize;
            let mut base: Vec<(Vec<u8>, Vec<Vec<u8>>)> = Vec::with_capacity(nb);
            for _ in 0..nb {
                let p = r.blob()?.to_vec();
                let ns = r.u32()? as usize;
                let mut srcs = Vec::with_capacity(ns);
                for _ in 0..ns {
                    srcs.push(r.blob()?.to_vec());
                }
                base.push((p, srcs));
            }
            let nc = r.u32()? as usize;
            let mut cache: HashMap<Vec<u8>, Vec<Vec<u8>>> = HashMap::with_capacity(nc);
            for _ in 0..nc {
                let k = r.blob()?.to_vec();
                let nr = r.u32()? as usize;
                let mut refs = Vec::with_capacity(nr);
                for _ in 0..nr {
                    refs.push(r.blob()?.to_vec());
                }
                cache.insert(k, refs);
            }
            let got = analyse_tree(&tree, windows, &pde, &phd, &psd, &in_map, &base, &cache)?;
            for mode in got.0 {
                put_u32(&mut out, mode.len() as u32);
                for (p, srcs) in mode {
                    put_bytes(&mut out, &p);
                    put_u32(&mut out, srcs.len() as u32);
                    for s in srcs {
                        put_bytes(&mut out, &s);
                    }
                }
            }
            put_u32(&mut out, got.1.len() as u32);
            for (k, modes) in got.1 {
                put_bytes(&mut out, &k);
                put_u32(&mut out, modes.len() as u32);
                for (m, ck) in modes {
                    out.push(m as u8);
                    put_bytes(&mut out, &ck);
                }
            }
            put_u32(&mut out, got.2.len() as u32);
            for x in got.2 {
                put_bytes(&mut out, &x);
            }
            put_u32(&mut out, got.3.len() as u32);
            for x in got.3 {
                put_bytes(&mut out, &x);
            }
        }
        3 => {
            let handle = r.u32()?;
            let windows = r.u8()? != 0;
            let kind = r.u8()?;
            let n = r.u32()? as usize;
            let tree = get_tree(handle).ok_or(())?;
            if tree.shorts().is_none() {
                return Err(());
            }
            let mut names: Vec<&[u8]> = Vec::with_capacity(n);
            for _ in 0..n {
                let x = r.blob()?;
                if !x.is_ascii() {
                    return Err(());
                }
                names.push(x);
            }
            if kind == 0 {
                let mut hits: Vec<u32> = Vec::new();
                for (i, name) in names.iter().enumerate() {
                    let (_, raw_ext) = split_ext(name, windows);
                    let ext = lower_ascii(raw_ext);
                    if !ext_in(&ext, SOMBRA_IMAGEM) && !ext_in(&ext, SOMBRA_MODELO) {
                        continue;
                    }
                    let p = norm_simple(name);
                    let (base, ext2) = split_ext(&p, windows);
                    let list: &[&[u8]] = if ext_in(ext2, SOMBRA_IMAGEM) {
                        SOMBRA_IMAGEM
                    } else if ext_in(ext2, SOMBRA_MODELO) {
                        SOMBRA_MODELO
                    } else {
                        continue;
                    };
                    let mut hit = false;
                    for e in list {
                        let mut c = Vec::with_capacity(base.len() + e.len());
                        c.extend_from_slice(base);
                        c.extend_from_slice(e);
                        if tree.has_short(&c) == Some(true) {
                            hit = true;
                            break;
                        }
                    }
                    if hit {
                        hits.push(i as u32);
                    }
                }
                put_u32(&mut out, hits.len() as u32);
                for i in hits {
                    put_u32(&mut out, i);
                }
            } else if kind == 1 {
                let mut hits: Vec<(u32, u8)> = Vec::new();
                for (i, name) in names.iter().enumerate() {
                    let (_, raw_ext) = split_ext(name, windows);
                    let ext = lower_ascii(raw_ext);
                    if !(ext == b".fdf" || ext == b".toc" || ext == b".txt" || ext == b".slk") {
                        continue;
                    }
                    let c = if ext == b".fdf" || ext == b".toc" {
                        1u8
                    } else {
                        let n2 = norm_simple(name);
                        if n2.starts_with(b"ui\\") { 2u8 } else { continue; }
                    };
                    let nrm = norm_simple(name);
                    if tree.has_short(&nrm) == Some(true) {
                        hits.push((i as u32, c));
                    }
                }
                put_u32(&mut out, hits.len() as u32);
                for (i, c) in hits {
                    put_u32(&mut out, i);
                    out.push(c);
                }
            } else {
                return Err(());
            }
        }
        _ => return Err(()),
    }
    Ok(out)
}

#[no_mangle]
pub unsafe extern "C" fn gt_call(op: u32, req: *const u8, req_len: usize, out: *mut u8, cap: usize) -> i64 {
    let req_slice = match inp(req, req_len) {
        Ok(x) => x,
        Err(_) => return -2,
    };
    let got = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| dispatch(op, req_slice)));
    let res = match got {
        Ok(Ok(v)) => v,
        _ => return -2,
    };
    copy_out(&res, out, cap)
}

struct MissingMode {
    order: Vec<Vec<u8>>,
    idx: HashMap<Vec<u8>, usize>,
    vals: Vec<Vec<Vec<u8>>>,
}

impl MissingMode {
    fn new() -> MissingMode {
        MissingMode { order: Vec::new(), idx: HashMap::new(), vals: Vec::new() }
    }
    fn insert(&mut self, path: Vec<u8>, srcs: Vec<Vec<u8>>) {
        let i = self.order.len();
        self.idx.insert(path.clone(), i);
        self.order.push(path);
        self.vals.push(srcs);
    }
    fn update(&mut self, path: &[u8], srcs: &[Vec<u8>]) {
        if let Some(&i) = self.idx.get(path) {
            for s in srcs {
                if !self.vals[i].iter().any(|x| x == s) {
                    self.vals[i].push(s.clone());
                }
            }
        }
    }
    fn into_entries(self) -> Vec<(Vec<u8>, Vec<Vec<u8>>)> {
        self.order.into_iter().zip(self.vals).collect()
    }
}

fn add_unique(v: &mut Vec<Vec<u8>>, x: Vec<u8>) {
    if !v.iter().any(|y| *y == x) {
        v.push(x);
    }
}

fn folders_of(mode: usize) -> Vec<Vec<u8>> {
    let mut out = Vec::new();
    for s in &CHAINS[mode][..CHAIN_LEN[mode]] {
        if !s.is_empty() {
            out.push(s.iter().map(|&c| if c == b':' { b'\\' } else { c }).collect());
        }
    }
    out
}

fn map_has(forms: &[Vec<u8>], folders: &[Vec<u8>], in_map: &HashSet<Vec<u8>>) -> bool {
    for f in forms {
        if in_map.contains(f) {
            return true;
        }
        for d in folders {
            let mut k = Vec::with_capacity(d.len() + f.len());
            k.extend_from_slice(d);
            k.extend_from_slice(f);
            if in_map.contains(&k) {
                return true;
            }
        }
    }
    false
}

type AnalysisOut = (
    Vec<Vec<(Vec<u8>, Vec<Vec<u8>>)>>,
    Vec<(Vec<u8>, Vec<(usize, Vec<u8>)>)>,
    Vec<Vec<u8>>,
    Vec<Vec<u8>>,
);

fn analyse_tree(
    tree: &GameTree,
    windows: bool,
    pre_de: &[Vec<u8>],
    pre_hd: &[Vec<u8>],
    pre_sd: &[Vec<u8>],
    in_map: &[Vec<u8>],
    base: &[(Vec<u8>, Vec<Vec<u8>>)],
    cache: &HashMap<Vec<u8>, Vec<Vec<u8>>>,
) -> Result<AnalysisOut, ()> {
    for (p, _) in base {
        if !p.is_ascii() {
            return Err(());
        }
    }
    for (_, refs) in cache {
        for r in refs {
            if !r.is_ascii() {
                return Err(());
            }
        }
    }
    let mut in_set: HashSet<Vec<u8>> = HashSet::with_capacity(in_map.len());
    for x in in_map {
        in_set.insert(x.clone());
    }
    let folders: Vec<Vec<Vec<u8>>> = (0..MODES).map(folders_of).collect();
    let mut missing: Vec<MissingMode> = (0..MODES).map(|_| MissingMode::new()).collect();
    let mut where_order: Vec<Vec<u8>> = Vec::new();
    let mut where_map: HashMap<Vec<u8>, Vec<(usize, Vec<u8>)>> = HashMap::new();
    let mut nowhere_order: Vec<Vec<u8>> = Vec::new();
    let mut nowhere_set: HashSet<Vec<u8>> = HashSet::new();
    let mut examined_order: Vec<Vec<u8>> = Vec::new();
    let mut examined_set: HashSet<Vec<u8>> = HashSet::new();
    let mut res_cache: HashMap<Vec<u8>, [Option<Vec<u8>>; 3]> = HashMap::new();
    let mut forms_cache: HashMap<Vec<u8>, (Vec<Vec<u8>>, Vec<u8>)> = HashMap::new();

    for mode in 0..MODES {
        let mode_prefix = format!("@{} ", MODE_NAMES[mode]).into_bytes();
        let mut queue: Vec<(Vec<u8>, Vec<Vec<u8>>)> = base.to_vec();
        let mut seen: HashSet<Vec<u8>> = HashSet::new();
        while let Some((path, srcs)) = queue.pop() {
            let srcs = if !srcs.is_empty() && srcs.iter().all(|s| s.starts_with(b"@")) {
                if !srcs.iter().any(|s| s.starts_with(&mode_prefix)) {
                    continue;
                }
                let mut out: Vec<Vec<u8>> = Vec::new();
                for s in &srcs {
                    if s.starts_with(&mode_prefix) {
                        add_unique(&mut out, s[mode_prefix.len()..].to_vec());
                    }
                }
                out
            } else {
                srcs
            };
            if !path.is_ascii() {
                return Err(());
            }
            if !forms_cache.contains_key(&path) {
                let fs = forms_modos(&path, windows);
                let key = fs[0].clone();
                forms_cache.insert(path.clone(), (fs, key));
            }
            let (fs, key) = match forms_cache.get(&path) {
                Some(x) => x,
                None => return Err(()),
            };
            if seen.contains(key) {
                missing[mode].update(&path, &srcs);
                continue;
            }
            seen.insert(key.clone());
            if !examined_set.contains(key) {
                examined_set.insert(key.clone());
                examined_order.push(key.clone());
            }
            if map_has(fs, &folders[mode], &in_set) {
                continue;
            }
            let entry = if let Some(e) = res_cache.get(key) {
                e.clone()
            } else {
                let e = tree.resolve_fs(pre_de, pre_hd, pre_sd, fs);
                res_cache.insert(key.clone(), e.clone());
                e
            };
            match &entry[mode] {
                None => {
                    if !where_map.contains_key(key) {
                        let mut w = Vec::new();
                        for m in 0..MODES {
                            if let Some(ck) = &entry[m] {
                                w.push((m, ck.clone()));
                            }
                        }
                        where_order.push(key.clone());
                        where_map.insert(key.clone(), w);
                    }
                    let empty = where_map[key].is_empty();
                    if !empty {
                        missing[mode].insert(path, srcs);
                    } else if !nowhere_set.contains(key) {
                        nowhere_set.insert(key.clone());
                        nowhere_order.push(key.clone());
                    }
                }
                Some(ck) => {
                    let (_, ext) = split_ext(&path, windows);
                    if ext_in(ext, MODEL) {
                        let refs = match cache.get(ck) {
                            Some(r) => r,
                            None => return Err(()),
                        };
                        let mut src = b"game model ".to_vec();
                        src.extend_from_slice(&path);
                        for r in refs {
                            queue.push((r.clone(), vec![src.clone()]));
                        }
                    }
                }
            }
        }
    }
    let missing_out = missing.into_iter().map(|m| m.into_entries()).collect();
    let where_out = where_order.into_iter().map(|k| {
        let v = where_map.remove(&k).unwrap_or_default();
        (k, v)
    }).collect();
    Ok((missing_out, where_out, nowhere_order, examined_order))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn path_rules() {
        assert_eq!(norm_modos(b"Units/X/Y.MDL"), b"units\\x\\y.mdl");
        assert_eq!(norm_modos(b"  \"A//B\\\\C\"  "), b"a\\b\\c");
        assert_eq!(norm_simple(b"/UI//X\\Y.BLP"), b"ui\\\\x\\y.blp");
        assert_eq!(split_ext(b"a.b\\c", false), (&b"a"[..], &b".b\\c"[..]));
        assert_eq!(split_ext(b"a.b\\c", true), (&b"a.b\\c"[..], &b""[..]));
        assert_eq!(forms_modos(b"Units/X/Y.MDL", false),
                   vec![b"units\\x\\y.mdx".to_vec(), b"units\\x\\y.mdl".to_vec()]);
        assert_eq!(forms_modos(b"a\\b_diffuse.TIF", false)[0], b"a\\b_diffuse.dds".to_vec());
    }

    #[test]
    fn tree_and_view() {
        let keys = b"war3.w3mod:units\\a.mdx\0war3.w3mod:_hd.w3mod:units\\a.mdx\0war3.w3mod:_hd.w3mod:shorts\\b.blp".to_vec();
        let mut koffs = vec![0u32];
        for part in keys.split(|&b| b == 0) {
            koffs.push(*koffs.last().unwrap() + part.len() as u32 + 1);
        }
        let shorts = b"units\\a.mdx\0shorts\\b.blp".to_vec();
        let sstarts = vec![0u32, 2, 3];
        let skeys = vec![0u32, 1, 2];
        let t = GameTree::build(keys, koffs, shorts, sstarts, skeys, 3, 2).unwrap();
        assert_eq!(t.keys_of_short(b"units\\a.mdx").unwrap(),
                   vec![&b"war3.w3mod:units\\a.mdx"[..], &b"war3.w3mod:_hd.w3mod:units\\a.mdx"[..]]);
        assert_eq!(t.has_short(b"shorts\\b.blp"), Some(true));
        assert_eq!(t.has_short(b"shorts\\c.blp"), Some(false));
        assert_eq!(t.keys_of_short(b"nope").unwrap().len(), 0);
        let (pde, phd, psd) = prefixes(b"").unwrap();
        let got = t.resolve_fs(&pde, &phd, &psd, &forms_modos(b"units/a.mdx", false));
        assert_eq!(got[0], Some(b"war3.w3mod:units\\a.mdx".to_vec()));
        assert_eq!(got[1], Some(b"war3.w3mod:_hd.w3mod:units\\a.mdx".to_vec()));
        assert_eq!(got[2], Some(b"war3.w3mod:_hd.w3mod:units\\a.mdx".to_vec()));
        let (pde, phd, psd) = prefixes(b"").unwrap();
        let f = forms_modos(b"shorts/b.blp", false);
        let got = t.resolve_fs(&pde, &phd, &psd, &f);
        assert_eq!(got[0], None);
        assert_eq!(got[1], Some(b"war3.w3mod:_hd.w3mod:shorts\\b.blp".to_vec()));
        assert_eq!(got[2], Some(b"war3.w3mod:_hd.w3mod:shorts\\b.blp".to_vec()));
    }

    #[test]
    fn short_then_attach() {
        let keys = b"war3.w3mod:units\\a.mdx\0war3.w3mod:_hd.w3mod:units\\b.mdx".to_vec();
        let mut koffs = vec![0u32];
        for part in keys.split(|&b| b == 0) {
            koffs.push(*koffs.last().unwrap() + part.len() as u32 + 1);
        }
        let shorts = b"units\\a.mdx\0units\\b.mdx".to_vec();
        let t = GameTree::build_short(shorts, 2);
        assert_eq!(t.full.get().is_none(), true);
        assert_eq!(t.has_short(b"units\\a.mdx"), Some(true));
        assert_eq!(t.keys_of_short(b"units\\a.mdx"), None);
        t.attach(keys, koffs, vec![0, 1, 2], vec![0, 1], 2, 2).unwrap();
        assert_eq!(t.keys_of_short(b"units\\a.mdx").unwrap(),
                   vec![&b"war3.w3mod:units\\a.mdx"[..]]);
        assert_eq!(t.keys_of_short(b"units\\b.mdx").unwrap(),
                   vec![&b"war3.w3mod:_hd.w3mod:units\\b.mdx"[..]]);
    }

    #[test]
    fn analyse_basic() {
        let keys = b"war3.w3mod:units\\a.mdx\0war3.w3mod:_hd.w3mod:units\\b.mdx".to_vec();
        let mut koffs = vec![0u32];
        for part in keys.split(|&b| b == 0) {
            koffs.push(*koffs.last().unwrap() + part.len() as u32 + 1);
        }
        let shorts = b"units\\a.mdx\0units\\b.mdx".to_vec();
        let tree = GameTree::build(keys, koffs, shorts, vec![0, 1, 2], vec![0, 1], 2, 2).unwrap();
        let (pde, phd, psd) = prefixes(b"").unwrap();
        let in_map = vec![b"war3map.j".to_vec()];
        let base = vec![
            (b"units\\a.mdx".to_vec(), vec![b"model".to_vec()]),
            (b"units\\b.mdx".to_vec(), vec![b"model".to_vec()]),
        ];
        let mut cache: HashMap<Vec<u8>, Vec<Vec<u8>>> = HashMap::new();
        cache.insert(b"war3.w3mod:units\\a.mdx".to_vec(), Vec::new());
        cache.insert(b"war3.w3mod:_hd.w3mod:units\\b.mdx".to_vec(), Vec::new());
        let got = analyse_tree(&tree, false, &pde, &phd, &psd, &in_map, &base, &cache).unwrap();
        let sd: Vec<Vec<u8>> = got.0[0].iter().map(|(p, _)| p.clone()).collect();
        assert_eq!(sd, vec![b"units\\b.mdx".to_vec()]);
        assert!(got.0[1].is_empty());
        assert_eq!(got.0[2].len(), 0);
    }
}
