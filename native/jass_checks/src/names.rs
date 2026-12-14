// The file names a map cites, found in many files at once in Rust, the same names as mpqnames.py.
use super::{crypt_table, search_threads, HalfTab, PairSet};
use std::collections::{BTreeSet, HashSet};
use std::panic;

const REACH: usize = 181;
const CEILING: usize = 48;
const ROUNDS: usize = 3;
const PREFIXES: [&[u8]; 4] = [b"DIS", b"PAS", b"DISDIS", b"DISPAS"];
const GROUPS: [&[&[u8]]; 7] = [
    &[b".w3m", b".w3x", b".mpq", b".pud"],
    &[b".txt", b".ini"],
    &[b".j", b".lua"],
    &[b".wav", b".mp3", b".ogg", b".flac", b".aif", b".aiff"],
    &[b".mdl", b".mdx"],
    &[b".blp", b".tga", b".jpg", b".dds", b".gif", b".png"],
    &[b".ttf", b".otf", b".woff"],
];

#[inline]
fn extension(b: &[u8]) -> usize {
    let low = |i: usize| b.get(i).map_or(0, |c| c.to_ascii_lowercase());
    let a = [low(0), low(1), low(2), low(3)];
    match &a {
        b"flac" | b"aiff" | b"woff" | b"xlsx" => return 4,
        _ => {}
    }
    match &a[..3] {
        b"mdx" | b"mdl" | b"blp" | b"tga" | b"jpg" | b"dds" | b"gif" | b"png" | b"wav" | b"mp3" | b"ogg" | b"aif"
        | b"ttf" | b"otf" | b"fdf" | b"toc" | b"slk" | b"ini" | b"txt" | b"lua" | b"w3a" | b"w3t" | b"w3u" | b"w3d"
        | b"w3b" | b"w3h" | b"w3q" | b"w3i" | b"w3e" | b"w3r" | b"w3c" | b"w3s" | b"wts" | b"doo" | b"shd" | b"wpm"
        | b"mmp" | b"imp" | b"pld" => 3,
        _ => (a[0] == b'j') as usize,
    }
}

#[inline]
fn extension_nul(b: &[u8]) -> usize {
    let n = extension(b);
    if n > 0 && b.get(n) == Some(&0) {
        return n;
    }
    for m in [3usize, 1] {
        if m < n && b.get(m) == Some(&0) && extension(&b[..m]) == m {
            return m;
        }
    }
    0
}

const fn classes() -> [u8; 256] {
    let mut t = [0u8; 256];
    let mut c = 0;
    while c < 256 {
        let x = c as u8;
        if x.is_ascii_alphanumeric() {
            t[c] = 3;
        }
        c += 1;
    }
    let both = b"_-\\/.[(!#$%&@^~{=";
    let mut i = 0;
    while i < both.len() {
        t[both[i] as usize] = 3;
        i += 1;
    }
    let inside = b" ])+}";
    i = 0;
    while i < inside.len() {
        t[inside[i] as usize] = 1;
        i += 1;
    }
    t
}
static CLASS: [u8; 256] = classes();

fn find(d: &[u8], from: usize, what: &[u8]) -> Option<usize> {
    let first = what[0];
    let mut i = from;
    while i + what.len() <= d.len() {
        i += d[i..=d.len() - what.len()].iter().position(|&c| c == first)?;
        if &d[i..i + what.len()] == what {
            return Some(i);
        }
        i += 1;
    }
    None
}

fn strip(mut s: &[u8]) -> &[u8] {
    let blank = |c: u8| matches!(c, 9..=13 | 0x1c..=0x20 | 0x85 | 0xa0);
    while let Some((&c, rest)) = s.split_first() {
        if !blank(c) {
            break;
        }
        s = rest;
    }
    while let Some((&c, rest)) = s.split_last() {
        if !blank(c) {
            break;
        }
        s = rest;
    }
    s
}

fn climbs(s: &[u8]) -> bool {
    s.windows(3).any(|w| w == b"..\\")
}

fn backslashes(s: &[u8]) -> Vec<u8> {
    s.iter().map(|&c| if c == b'/' { b'\\' } else { c }).collect()
}

type Names = HashSet<Vec<u8>>;

fn put(out: &mut Names, s: &[u8]) {
    if !out.contains(s) {
        out.insert(s.to_vec());
    }
}

fn readings(m: &[u8], out: &mut Names) {
    let s = backslashes(m);
    let s = strip(&s);
    if s.is_empty() || climbs(s) {
        return;
    }
    let mut add = |r: &[u8]| {
        if r.is_empty() {
            return;
        }
        put(out, r);
        if r.windows(2).any(|w| w == b"\\\\") {
            let mut one = r.to_vec();
            one.dedup_by(|a, b| *a == b'\\' && *b == b'\\');
            put(out, &one);
        }
    };
    add(s);
    if let Some(i) = s.iter().rposition(|&c| c == b'=') {
        add(strip(&s[i + 1..]));
    }
    if let Some(last) = s.iter().rposition(|&c| c == b' ') {
        if let Some(b) = s.iter().position(|&c| c == b'\\') {
            if let Some(i) = s[..b].iter().rposition(|&c| c == b' ') {
                add(&s[i + 1..]);
            }
        }
        add(&s[last + 1..]);
    }
}

fn mine(d: &[u8], out: &mut Names) {
    if d.starts_with(b"MDLX") {
        if let Some(i) = find(d, 0, b"TEXS") {
            if i + 8 <= d.len() {
                let size = u32::from_le_bytes([d[i + 4], d[i + 5], d[i + 6], d[i + 7]]) as usize;
                if size % 268 == 0 && i + 8 + size <= d.len() {
                    for rec in d[i + 8..i + 8 + size].chunks_exact(268) {
                        let c = rec[4..264].split(|&c| c == 0).next().unwrap_or(&[]);
                        let c = backslashes(c);
                        let c = strip(&c);
                        if !c.is_empty() && !climbs(c) {
                            put(out, c);
                        }
                    }
                }
            }
        }
    }
    let mut pos = 0;
    let mut i = 0;
    while let Some(k) = d[i..].iter().position(|&c| c == b'.') {
        let dot = i + k;
        i = dot + 1;
        let n = extension(&d[i..]);
        if n == 0 {
            continue;
        }
        let m = extension_nul(&d[i..]);
        if m > 0 {
            let floor = dot.saturating_sub(200);
            let mut j = dot;
            while j > floor && (0x20..=0x7e).contains(&d[j - 1]) {
                j -= 1;
            }
            if j < dot && j > 0 && d[j - 1] == 0 {
                let v = backslashes(&d[j..i + m]);
                if !climbs(&v) {
                    put(out, &v);
                }
            }
        }
        if dot < pos {
            continue;
        }
        let floor = pos.max(dot.saturating_sub(REACH));
        let mut j = dot;
        while j > floor && CLASS[d[j - 1] as usize] != 0 {
            j -= 1;
        }
        while j < dot && CLASS[d[j] as usize] & 2 == 0 {
            j += 1;
        }
        if j < dot {
            readings(&d[j..i + n], out);
            pos = i + n;
        }
    }
    let mut i = 0;
    while let Some(k) = find(d, i, b"require") {
        i = k + 7;
        if let Some((s, e)) = required(d, i) {
            let module = backslashes(&d[s..e]);
            let path: Vec<u8> = module.iter().map(|&c| if c == b'.' { b'\\' } else { c }).collect();
            put(out, &[&path[..], b".lua"].concat());
            put(out, &[&path[..], b"\\init.lua"].concat());
            put(out, &[&module[..], b".lua"].concat());
            i = e + 1;
        }
    }
}

fn required(d: &[u8], mut i: usize) -> Option<(usize, usize)> {
    let blanks = |mut i: usize| {
        while matches!(d.get(i), Some(9..=13 | 32)) {
            i += 1;
        }
        i
    };
    i = blanks(i);
    if d.get(i) == Some(&b'(') {
        i = blanks(i + 1);
    }
    let quote = |c: Option<&u8>| matches!(c, Some(b'\'' | b'"'));
    if !quote(d.get(i)) {
        return None;
    }
    let s = i + 1;
    let mut e = s;
    while matches!(d.get(e), Some(c) if c.is_ascii_alphanumeric() || b"_.-/\\ ".contains(c)) {
        e += 1;
    }
    (e > s && e - s <= 120 && quote(d.get(e))).then_some((s, e))
}

fn plain(s: &[u8]) -> bool {
    let s = strip(s);
    s.is_ascii() && !s.starts_with(b"\\\\") && !s.iter().any(|&c| c == b':' || c == b'/')
}

fn stem(n: &[u8]) -> usize {
    let base = n.iter().rposition(|&c| c == b'\\').map_or(0, |i| i + 1);
    match n[base..].iter().rposition(|&c| c == b'.') {
        Some(k) if n[base..base + k].iter().any(|&c| c != b'.') => base + k,
        _ => n.len(),
    }
}

fn ends_portrait(s: &[u8]) -> bool {
    s.len() >= 9 && s[s.len() - 9..].eq_ignore_ascii_case(b"_PORTRAIT")
}

fn variants(name: &[u8], each: &mut dyn FnMut(&[u8])) {
    let name = strip(name);
    if name.is_empty() {
        return;
    }
    let mut now: BTreeSet<Vec<u8>> = BTreeSet::new();
    now.insert(name.to_vec());
    let mut direct: BTreeSet<Vec<u8>> = BTreeSet::new();
    for round in 0..ROUNDS {
        let mut new = now.clone();
        for n in &now {
            if round > 0 && new.len() >= CEILING {
                break;
            }
            let (root, ext) = n.split_at(stem(n));
            if let Some(g) = GROUPS.iter().find(|g| g.iter().any(|e| ext.eq_ignore_ascii_case(e))) {
                for other in g.iter().filter(|e| !ext.eq_ignore_ascii_case(e)) {
                    new.insert([root, other].concat());
                }
            }
            let cut = root.iter().rposition(|&c| c == b'\\').map_or(0, |i| i + 1);
            let (mut folder, base) = root.split_at(cut);
            if cut > 0 {
                let mut end = cut;
                while end > 1 && folder[end - 1] == b'\\' {
                    end -= 1;
                }
                folder = &root[..end];
            }
            let sep: &[u8] = if folder.is_empty() || folder.ends_with(b"\\") { b"" } else { b"\\" };
            for p in PREFIXES {
                if base.len() >= p.len() && base[..p.len()].eq_ignore_ascii_case(p) {
                    let mut x = &base[p.len()..];
                    while let Some((b'_' | b'-' | b' ', rest)) = x.split_first() {
                        x = rest;
                    }
                    new.insert([folder, sep, x, ext].concat());
                } else {
                    new.insert([folder, sep, p, base, ext].concat());
                    new.insert([folder, sep, p, b"_", base, ext].concat());
                }
            }
            if !ends_portrait(root) {
                new.insert([root, b"_PORTRAIT", ext].concat());
            }
        }
        if round == 0 {
            direct = new.clone();
        }
        let stop = new == now || new.len() >= CEILING;
        now = new;
        if stop {
            break;
        }
    }
    let mut left = CEILING.saturating_sub(direct.len());
    for n in direct.iter().take(CEILING) {
        if !n.is_empty() {
            each(n);
        }
    }
    for n in now.iter().filter(|n| !direct.contains(*n)) {
        if left == 0 {
            break;
        }
        left -= 1;
        if !n.is_empty() {
            each(n);
        }
    }
    let (root, ext) = name.split_at(stem(name));
    if ext.eq_ignore_ascii_case(b".mdl") && !ends_portrait(root) {
        each(&[root, b"_PORTRAIT.mdx"].concat());
    }
}

fn spread<S: Default + Send>(n: usize, work: impl Fn(usize, &mut S) + Sync) -> Vec<S> {
    let next = std::sync::atomic::AtomicUsize::new(0);
    let run = || {
        let mut s = S::default();
        loop {
            let i = next.fetch_add(1, std::sync::atomic::Ordering::Relaxed);
            if i >= n {
                return s;
            }
            work(i, &mut s);
        }
    };
    let threads = search_threads().min(n.max(1));
    if threads < 2 {
        return vec![run()];
    }
    std::thread::scope(|sc| {
        let hs: Vec<_> = (0..threads).map(|_| sc.spawn(&run)).collect();
        hs.into_iter().map(|h| h.join().unwrap()).collect()
    })
}

fn names_of(files: &[&[u8]], more: &[u8], expand: bool, keys: Option<&PairSet>) -> (Vec<Vec<u8>>, Vec<Vec<u8>>) {
    let mut mined = Names::new();
    for set in spread(files.len(), |i, s: &mut Names| mine(files[i], s)) {
        if mined.is_empty() {
            mined = set;
        } else {
            mined.extend(set);
        }
    }
    for s in more.split(|&c| c == 0).filter(|s| !s.is_empty()) {
        put(&mut mined, s);
    }
    let (mut easy, mut hard): (Vec<_>, Vec<_>) = if expand {
        mined.into_iter().partition(|s| plain(s))
    } else {
        (mined.into_iter().collect(), Vec::new())
    };
    hard.sort_unstable();
    if expand {
        let crypt = crypt_table();
        let (t1, t2) = (HalfTab::new(&crypt, 0x100), HalfTab::new(&crypt, 0x200));
        let start = (0x7FED_7FED, 0xEEEE_EEEE);
        const STEP: usize = 256;
        let sets = spread(easy.len().div_ceil(STEP), |i, s: &mut Names| {
            for n in &easy[i * STEP..easy.len().min((i + 1) * STEP)] {
                variants(n, &mut |v| {
                    if let Some(keys) = keys {
                        let h1 = t1.one(start, v).0;
                        if !keys.maybe_h1(h1) || !keys.contains((h1 as u64) << 32 | t2.one(start, v).0 as u64) {
                            return;
                        }
                    }
                    put(s, v);
                });
            }
        });
        let mut all = Names::new();
        for set in sets {
            if all.is_empty() {
                all = set;
            } else {
                all.extend(set);
            }
        }
        easy = all.into_iter().collect();
    }
    easy.sort_unstable();
    (easy, hard)
}

#[no_mangle]
pub extern "C" fn names_cited(
    files: *const *const u8,
    lens: *const usize,
    n: usize,
    more: *const u8,
    more_len: usize,
    flags: u32,
    table: *const u32,
    entries: usize,
    out: *mut *mut u8,
    out_len: *mut usize,
) -> i32 {
    if out.is_null() || out_len.is_null() || (n > 0 && (files.is_null() || lens.is_null())) {
        return 1;
    }
    let part = |p: *const u8, k: usize| unsafe {
        if p.is_null() || k == 0 {
            &[][..]
        } else {
            std::slice::from_raw_parts(p, k)
        }
    };
    let r = panic::catch_unwind(|| {
        let files: Vec<&[u8]> = (0..n).map(|i| unsafe { part(*files.add(i), *lens.add(i)) }).collect();
        let keys = (flags & 2 != 0 && !table.is_null()).then(|| {
            let t = unsafe { std::slice::from_raw_parts(table, entries * 4) };
            let pairs: Vec<u64> = t.chunks_exact(4).map(|e| (e[0] as u64) << 32 | e[1] as u64).collect();
            PairSet::new(&pairs)
        });
        let (names, hard) = names_of(&files, part(more, more_len), flags & 1 != 0, keys.as_ref());
        let mut b = Vec::new();
        for s in names {
            b.extend_from_slice(&s);
            b.push(0);
        }
        b.push(0);
        for s in hard {
            b.extend_from_slice(&s);
            b.push(0);
        }
        b
    });
    match r {
        Ok(b) => {
            let mut boxed = b.into_boxed_slice();
            unsafe {
                *out_len = boxed.len();
                *out = boxed.as_mut_ptr();
            }
            std::mem::forget(boxed);
            0
        }
        _ => 1,
    }
}
