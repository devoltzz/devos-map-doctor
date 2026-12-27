// The object-file icon string filter of disabled_icons in Rust.
pub type Item = ([u8; 4], [u8; 4], Vec<u8>);

fn u32at(data: &[u8], p: usize) -> Option<u32> {
    if p.checked_add(4).map_or(true, |e| e > data.len()) {
        return None;
    }
    Some(u32::from_le_bytes([data[p], data[p + 1], data[p + 2], data[p + 3]]))
}

fn take<'a>(data: &'a [u8], p: &mut usize, n: usize) -> Option<&'a [u8]> {
    if p.checked_add(n).map_or(true, |e| e > data.len()) {
        return None;
    }
    let s = &data[*p..*p + n];
    *p += n;
    Some(s)
}

pub fn icon_strings(data: &[u8], levelled: bool, fields: &[[u8; 4]]) -> Option<Vec<Item>> {
    let ver = u32at(data, 0)?;
    if !(1..=3).contains(&ver) {
        return None;
    }
    let mut out: Vec<Item> = Vec::new();
    let mut p = 4usize;
    for _table in 0..2 {
        let n = u32at(data, p)? as usize;
        p += 4;
        for _ in 0..n {
            let ob = take(data, &mut p, 8)?;
            let old = [ob[0], ob[1], ob[2], ob[3]];
            let new = [ob[4], ob[5], ob[6], ob[7]];
            let ident = if new.iter().any(|&c| c != 0) { new } else { old };
            let sets = if ver >= 3 { u32at(data, p)? as usize } else { 1 };
            if ver >= 3 {
                p += 4;
            }
            for _s in 0..sets {
                if ver >= 3 {
                    take(data, &mut p, 4)?;
                }
                let nm = u32at(data, p)? as usize;
                p += 4;
                for _m in 0..nm {
                    let fb = take(data, &mut p, 4)?;
                    let field = [fb[0], fb[1], fb[2], fb[3]];
                    let vt = u32at(data, p)?;
                    p = p.checked_add(if levelled { 12 } else { 4 })?;
                    if p > data.len() {
                        return None;
                    }
                    match vt {
                        0 | 1 | 2 => {
                            p = p.checked_add(4)?;
                            if p > data.len() {
                                return None;
                            }
                        }
                        3 => {
                            let rest = &data[p..];
                            let end = rest.iter().position(|&c| c == 0)?;
                            let value = rest[..end].to_vec();
                            if fields.contains(&field) {
                                out.push((ident, field, value));
                            }
                            p += end + 1;
                        }
                        _ => return None,
                    }
                    p = p.checked_add(4)?;
                    if p > data.len() {
                        return None;
                    }
                }
            }
        }
    }
    if p > data.len() || data[p..].iter().any(|&c| c != 0) {
        return None;
    }
    Some(out)
}
