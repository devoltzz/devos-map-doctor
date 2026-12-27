// The ASCII SLK row reader of modos_graficos in Rust, the same cells as the Python.
use std::collections::HashMap;

fn lines_of(data: &[u8]) -> Vec<Vec<u8>> {
    let mut a = Vec::with_capacity(data.len());
    let mut p = 0;
    while p < data.len() {
        if p + 2 < data.len() && data[p] == b'\r' && data[p + 1] == b'\r' && data[p + 2] == b'\n' {
            a.push(b'\r');
            a.push(b'\n');
            p += 3;
        } else {
            a.push(data[p]);
            p += 1;
        }
    }
    let mut b = Vec::with_capacity(a.len());
    let mut p = 0;
    while p < a.len() {
        if p + 1 < a.len() && a[p] == b'\r' && a[p + 1] == b'\n' {
            b.push(b'\n');
            p += 2;
        } else {
            b.push(a[p]);
            p += 1;
        }
    }
    b.split(|&c| c == b'\n').map(|l| l.to_vec()).collect()
}

fn campos_slk(line: &[u8]) -> Vec<Vec<u8>> {
    let mut out = Vec::new();
    let mut buf: Option<Vec<u8>> = None;
    for p in line.split(|&c| c == b';').skip(1) {
        if let Some(mut b) = buf.take() {
            b.push(b';');
            b.extend_from_slice(p);
            if b.iter().filter(|&&c| c == b'"').count() % 2 == 0 {
                out.push(b);
            } else {
                buf = Some(b);
            }
        } else if p.starts_with(b"K\"") && p.iter().filter(|&&c| c == b'"').count() % 2 == 1 {
            buf = Some(p.to_vec());
        } else {
            out.push(p.to_vec());
        }
    }
    if let Some(b) = buf {
        out.push(b);
    }
    out
}

fn trim_quotes(v: &[u8]) -> Vec<u8> {
    let mut a = 0;
    let mut b = v.len();
    while a < b && v[a] == b'"' {
        a += 1;
    }
    while b > a && v[b - 1] == b'"' {
        b -= 1;
    }
    v[a..b].to_vec()
}

fn parse_num(c: &[u8], start: usize) -> Result<i64, ()> {
    let mut v: i64 = 0;
    let mut any = false;
    for &b in &c[start..] {
        if b.is_ascii_digit() {
            any = true;
            v = v.checked_mul(10).ok_or(())?.checked_add((b - b'0') as i64).ok_or(())?;
        } else {
            break;
        }
    }
    if !any {
        return Err(());
    }
    Ok(v)
}

pub fn rows(data: &[u8], key_col: &[u8], cols: &[Vec<u8>]) -> Result<Vec<(Vec<u8>, Vec<(Vec<u8>, Option<Vec<u8>>)>)>, ()> {
    if data.iter().any(|&b| b >= 0x80) {
        return Err(());
    }
    let linhas = lines_of(data);
    let mut cur_x: Option<i64> = None;
    let mut cur_y: Option<i64> = None;
    let mut names: Vec<(i64, Vec<u8>)> = Vec::new();
    let mut grid_order: Vec<i64> = Vec::new();
    let mut grid: HashMap<i64, HashMap<i64, Vec<u8>>> = HashMap::new();
    for l in &linhas {
        if !l.starts_with(b"C;") {
            continue;
        }
        let (mut x, mut y, mut k): (Option<i64>, Option<i64>, Option<Vec<u8>>) = (None, None, None);
        let cells: Vec<Vec<u8>> = if l.contains(&b'"') {
            campos_slk(l)
        } else {
            l.split(|&c| c == b';').skip(1).map(|s| s.to_vec()).collect()
        };
        for c in cells {
            if c.is_empty() {
                continue;
            }
            let c0 = c[0];
            if c0 == b'X' && c.len() >= 2 && c[1].is_ascii_digit() {
                x = Some(parse_num(&c, 1)?);
            } else if c0 == b'Y' && c.len() >= 2 && c[1].is_ascii_digit() {
                y = Some(parse_num(&c, 1)?);
            } else if c0 == b'K' {
                k = Some(c[1..].to_vec());
            }
        }
        if x.is_some() {
            cur_x = x;
        }
        if y.is_some() {
            cur_y = y;
        }
        let (cx, cy, k) = match (cur_x, cur_y, k) {
            (Some(cx), Some(cy), Some(k)) => (cx, cy, k),
            _ => continue,
        };
        let v = trim_quotes(&k);
        if cy == 1 {
            if let Some(e) = names.iter_mut().find(|e| e.0 == cx) {
                e.1 = v;
            } else {
                names.push((cx, v));
            }
        } else {
            if !grid.contains_key(&cy) {
                grid_order.push(cy);
            }
            grid.entry(cy).or_default().insert(cx, v);
        }
    }
    let mut inv: HashMap<Vec<u8>, i64> = HashMap::new();
    for (x, v) in &names {
        inv.insert(v.clone(), *x);
    }
    let key_idx = match inv.get(key_col) {
        Some(v) => *v,
        None => return Ok(Vec::new()),
    };
    let mut out = Vec::new();
    for y in grid_order {
        let row = match grid.get(&y) {
            Some(r) => r,
            None => continue,
        };
        let rid = match row.get(&key_idx) {
            Some(v) if !v.is_empty() => v.clone(),
            _ => continue,
        };
        let mut r = Vec::new();
        for c in cols {
            if let Some(&cx) = inv.get(c) {
                r.push((c.clone(), row.get(&cx).cloned()));
            }
        }
        out.push((rid, r));
    }
    Ok(out)
}
