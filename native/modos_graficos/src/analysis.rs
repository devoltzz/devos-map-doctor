// The three-mode analysis BFS of modos_graficos in Rust, the same missing, where and nowhere as the Python.
use crate::paths;
use std::collections::HashMap;

type Resolve = HashMap<Vec<u8>, [Option<Vec<u8>>; 3]>;
const MODES: &[&str] = &["sd", "hd", "de"];
const CHAINS: &[&[&str]] = &[&[""], &["_hd.w3mod:", ""], &["_de.w3mod:", "_hd.w3mod:", ""]];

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

pub struct AnalysisOut {
    pub missing: Vec<Vec<(Vec<u8>, Vec<Vec<u8>>)>>,
    pub where_: Vec<(Vec<u8>, Vec<(usize, Vec<u8>)>)>,
    pub nowhere: Vec<Vec<u8>>,
    pub examined: Vec<Vec<u8>>,
}

fn add_unique(v: &mut Vec<Vec<u8>>, x: Vec<u8>) {
    if !v.iter().any(|y| *y == x) {
        v.push(x);
    }
}

fn folders_of(mode: usize) -> Vec<Vec<u8>> {
    let mut out = Vec::new();
    for s in CHAINS[mode] {
        if !s.is_empty() {
            out.push(s.as_bytes().iter().map(|&c| if c == b':' { b'\\' } else { c }).collect());
        }
    }
    out
}

fn map_has(forms: &[Vec<u8>], folders: &[Vec<u8>], in_map: &std::collections::HashSet<Vec<u8>>) -> bool {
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

pub fn analyse(windows: bool, in_map: &[Vec<u8>], base: &[(Vec<u8>, Vec<Vec<u8>>)],
               cache: &HashMap<Vec<u8>, Vec<Vec<u8>>>, resolve: &Resolve) -> Result<AnalysisOut, ()> {
    for &(ref p, _) in base {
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
    let mut in_set: std::collections::HashSet<Vec<u8>> = std::collections::HashSet::with_capacity(in_map.len());
    for x in in_map {
        in_set.insert(x.clone());
    }
    let folders: Vec<Vec<Vec<u8>>> = (0..MODES.len()).map(folders_of).collect();
    let mut missing: Vec<MissingMode> = (0..MODES.len()).map(|_| MissingMode::new()).collect();
    let mut where_order: Vec<Vec<u8>> = Vec::new();
    let mut where_map: HashMap<Vec<u8>, Vec<(usize, Vec<u8>)>> = HashMap::new();
    let mut nowhere_order: Vec<Vec<u8>> = Vec::new();
    let mut nowhere_set: std::collections::HashSet<Vec<u8>> = std::collections::HashSet::new();
    let mut examined_order: Vec<Vec<u8>> = Vec::new();
    let mut examined_set: std::collections::HashSet<Vec<u8>> = std::collections::HashSet::new();

    for mode in 0..MODES.len() {
        let mode_prefix = format!("@{} ", MODES[mode]).into_bytes();
        let mut queue: Vec<(Vec<u8>, Vec<Vec<u8>>)> = base.to_vec();
        let mut seen: std::collections::HashSet<Vec<u8>> = std::collections::HashSet::new();
        while let Some((path, srcs)) = queue.pop() {
            let srcs = if !srcs.is_empty() && srcs.iter().all(|s| s.starts_with(b"@")) {
                if !srcs.iter().any(|s| s.starts_with(&mode_prefix)) {
                    continue;
                }
                let mut out: Vec<Vec<u8>> = Vec::new();
                for s in srcs {
                    if s.starts_with(&mode_prefix) {
                        add_unique(&mut out, s[mode_prefix.len()..].to_vec());
                    }
                }
                out
            } else {
                srcs
            };
            let fs = if path.is_ascii() {
                paths::forms(&path, windows)
            } else {
                return Err(());
            };
            let key = fs[0].clone();
            if seen.contains(&key) {
                missing[mode].update(&path, &srcs);
                continue;
            }
            seen.insert(key.clone());
            if !examined_set.contains(&key) {
                examined_set.insert(key.clone());
                examined_order.push(key.clone());
            }
            if map_has(&fs, &folders[mode], &in_set) {
                continue;
            }
            let entry = match resolve.get(&path) {
                Some(e) => e,
                None => return Err(()),
            };
            match &entry[mode] {
                None => {
                    if !where_map.contains_key(&key) {
                        let mut w = Vec::new();
                        for m in 0..MODES.len() {
                            if let Some(ck) = &entry[m] {
                                w.push((m, ck.clone()));
                            }
                        }
                        where_order.push(key.clone());
                        where_map.insert(key.clone(), w);
                    }
                    let empty = where_map[&key].is_empty();
                    if !empty {
                        missing[mode].insert(path, srcs);
                    } else if !nowhere_set.contains(&key) {
                        nowhere_set.insert(key.clone());
                        nowhere_order.push(key);
                    }
                }
                Some(ck) => {
                    let (_, ext) = paths::split_ext(&path, windows);
                    if paths::is_model_ext(ext) {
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
    Ok(AnalysisOut { missing: missing_out, where_: where_out, nowhere: nowhere_order,
                     examined: examined_order })
}
