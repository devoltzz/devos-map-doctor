// The MDX sanity and numeric lint checks (mdx_sanity/mdxdeep) in Rust, the same issues as the Python.
use crate::mdx::{self, Model, Tag};
use crate::util::*;
use std::collections::{HashMap, HashSet};

const VERSOES: [u32; 11] = [800, 900, 1000, 1100, 1200, 1300, 1400, 1500, 1600, 1700, 1800];
const KNOWN_REPLACEABLE: [u32; 21] = [
    0, 1, 2, 11, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35, 36, 37,
];

pub struct Issue {
    pub code: String,
    pub level: String,
    pub text: String,
    pub count: u64,
    pub examples: Vec<String>,
}

struct Found {
    order: Vec<String>,
    by: HashMap<String, usize>,
    items: Vec<Issue>,
}

impl Found {
    fn new() -> Self {
        Found { order: Vec::new(), by: HashMap::new(), items: Vec::new() }
    }
    fn add(&mut self, code: &str, level: &str, text: &str, example: Option<String>) {
        if let Some(&idx) = self.by.get(code) {
            self.items[idx].count += 1;
            let it = &mut self.items[idx];
            if let Some(e) = example {
                if !e.is_empty() && it.examples.len() < 3 {
                    it.examples.push(e);
                }
            }
            return;
        }
        let mut examples = Vec::new();
        if let Some(e) = example {
            if !e.is_empty() && examples.len() < 3 {
                examples.push(e);
            }
        }
        let idx = self.items.len();
        self.items.push(Issue {
            code: code.to_string(),
            level: level.to_string(),
            text: text.to_string(),
            count: 1,
            examples,
        });
        self.by.insert(code.to_string(), idx);
        self.order.push(code.to_string());
    }
    fn result(mut self) -> Vec<Issue> {
        for code in &self.order {
            if let Some(&idx) = self.by.get(code) {
                let it = &mut self.items[idx];
                if it.text.contains("%(n)") {
                    it.text = it.text.replace("%(n)d", &it.count.to_string());
                }
            }
        }
        self.items
    }
}

fn bounds_problem(b: &[f32; 7]) -> Option<&'static str> {
    if b.iter().any(|v| !v.is_finite()) {
        return Some("nan");
    }
    let big = |v: f32| (v as f64) >= 3.0e38;
    let small = |v: f32| (v as f64) <= -3.0e38;
    if b[1..4].iter().all(|&v| big(v)) && b[4..7].iter().all(|&v| small(v)) {
        return None;
    }
    if b[0] < 0.0 || b[1] > b[4] || b[2] > b[5] || b[3] > b[6] {
        return Some("inverted");
    }
    None
}

fn header(m: &Model, game: bool, f: &mut Found) {
    if !VERSOES.contains(&m.version) {
        f.add(
            "mdx_version",
            "info",
            &format!(
                "The model version {} is not one the archive knows (800 to 1800).",
                m.version
            ),
            None,
        );
    } else if game && m.version != 800 {
        f.add(
            "mdx_version_classic",
            "warning",
            &format!(
                "The model is version {}: the game before Reforged reads version 800 only (the format documentation), so it should not load it.",
                m.version
            ),
            None,
        );
    }
    let mut boxes: Vec<(String, [f32; 7])> = Vec::new();
    if let Some(b) = m.modl_bounds {
        boxes.push(("the model".to_string(), b));
    }
    for s in &m.seqs {
        boxes.push((format!("sequence \"{}\"", s.name), s.bounds));
    }
    for (where_s, b) in boxes {
        match bounds_problem(&b) {
            Some("nan") => f.add(
                "mdx_extent_nan",
                "warning",
                "%(n)d bounds with a NaN or an infinity.",
                Some(where_s),
            ),
            Some(_) => f.add(
                "mdx_extent",
                "info",
                "%(n)d bounds that are not a box (a negative radius or a minimum above its maximum).",
                Some(where_s),
            ),
            None => {}
        }
    }
    for (i, s) in m.seqs.iter().enumerate() {
        if s.end <= s.start {
            f.add(
                "mdx_sequence_length",
                "info",
                "%(n)d sequence(s) with no length or a negative one.",
                Some(format!("\"{}\" {}..{}", s.name, s.start, s.end)),
            );
        }
        if m.version == 800 {
            for j in 0..i {
                let o = &m.seqs[j];
                if s.start == o.start || s.start < o.end {
                    f.add(
                        "mdx_sequence_overlap",
                        if game { "warning" } else { "info" },
                        "%(n)d sequence(s) start at or before the end of an earlier one (version 800).",
                        Some(format!("\"{}\" and \"{}\"", s.name, o.name)),
                    );
                    break;
                }
            }
        }
    }
    for (i, g) in m.glbs.iter().enumerate() {
        if *g == 0 {
            f.add(
                "mdx_track_duplicate",
                "info",
                "A global sequence of length 0.",
                Some(format!("global sequence {}", i)),
            );
        }
    }
}

fn textures(m: &Model, f: &mut Found) {
    let exts = [".blp", ".tga", ".tif", ".dds"];
    for (i, t) in m.texs.iter().enumerate() {
        let path = latin1_lower(&t.path);
        let ext = splitext_ext(&path);
        if !path.is_empty() && !exts.contains(&ext.as_str()) {
            let shown: String = t.path.chars().take(60).collect();
            f.add(
                "mdx_texture_path",
                "warning",
                "%(n)d texture path(s) that are not .blp, .tga, .tif or .dds.",
                Some(format!("texture {} \"{}\"", i, shown)),
            );
        }
        if !KNOWN_REPLACEABLE.contains(&t.replaceable) {
            f.add(
                "mdx_texture_replaceable",
                "info",
                "%(n)d texture(s) with a replaceable id the archive does not know (nothing is behind it).",
                Some(format!("texture {} id {}", i, t.replaceable)),
            );
        }
    }
}

fn materials(m: &Model, data: &[u8], f: &mut Found) -> Result<(), ()> {
    let ntex = m.texs.len() as i64;
    let nanim = m.txan_n as i64;
    for (i, mat) in m.mats.iter().enumerate() {
        if mat.layers.is_empty() {
            continue;
        }
        for (k, lay) in mat.layers.iter().enumerate() {
            let where_s = format!("material {} layer {}", i, k);
            let mut tex: Vec<i64> = if lay.slots.is_empty() {
                vec![lay.texture as i64]
            } else {
                lay.slots.iter().map(|x| x.0 as i64).collect()
            };
            for &ti in &lay.tracks {
                let t = &m.tracks[ti];
                if &t.tag == b"KMTF" {
                    let stride = t.stride();
                    let body = t.body();
                    let mut vals = Vec::with_capacity(t.count as usize);
                    for r in 0..t.count as usize {
                        vals.push(rd_i32(data, body + r * stride + 4)? as i64);
                    }
                    tex = vals;
                }
            }
            let bad_tex = tex
                .iter()
                .any(|&x| x != -1 && (x < 0 || x >= ntex));
            let last_only = tex.len() == 1 && tex[0] == -1 && lay.tracks.is_empty();
            if bad_tex || last_only {
                f.add(
                    "mdx_layer_texture",
                    "warning",
                    "%(n)d layer(s) name a texture the model does not have.",
                    Some(where_s.clone()),
                );
            }
            let ta = lay.texanim as i64;
            if ta != -1 && !(0 <= ta && ta < nanim) {
                f.add(
                    "mdx_layer_texanim",
                    "warning",
                    "%(n)d layer(s) name a texture animation the model does not have.",
                    Some(where_s.clone()),
                );
            }
            if lay.filter > 6 {
                f.add(
                    "mdx_layer_filter",
                    "info",
                    "%(n)d layer(s) with a filter mode above 6.",
                    Some(where_s),
                );
            }
        }
    }
    Ok(())
}

fn geosets(m: &Model, data: &[u8], game: bool, f: &mut Found) -> Result<(), ()> {
    let nmat = m.mats.len() as i64;
    let nodes = m.nodes.len() as i64;
    let ids: HashSet<u32> = m.nodes.iter().map(|n| n.id).collect();
    for (gi, g) in m.geos.iter().enumerate() {
        let vrtx = match g.part(b"VRTX") {
            Some(p) => p,
            None => continue,
        };
        let mats_part = match g.part(b"MATS") {
            Some(p) => p,
            None => continue,
        };
        let nv = vrtx.cnt;
        let where_s = format!("geoset {}", gi);
        if g.uvas.is_some() && (g.material.unwrap_or(0) as i64) >= nmat {
            f.add(
                "mdx_geoset_material",
                "warning",
                "%(n)d geoset(s) name a material the model does not have.",
                Some(where_s.clone()),
            );
        }
        if nv > 0 {
            let vf = rd_f32s(data, vrtx.off, nv as usize * 3)?;
            let v_bad = !vf.iter().all(|x| x.is_finite());
            if v_bad {
                f.add(
                    "mdx_geoset_nan",
                    "warning",
                    "%(n)d geoset(s) have a vertex or a normal that is a NaN or an infinity.",
                    Some(where_s.clone()),
                );
            } else if let Some(nrms) = g.part(b"NRMS") {
                if nrms.cnt == nv {
                    let nf = rd_f32s(data, nrms.off, nv as usize * 3)?;
                    if !nf.iter().all(|x| x.is_finite()) {
                        f.add(
                            "mdx_geoset_nan",
                            "warning",
                            "%(n)d geoset(s) have a vertex or a normal that is a NaN or an infinity.",
                            Some(where_s.clone()),
                        );
                    }
                }
            }
        }
        let pvtx = g.part(b"PVTX").ok_or(())?;
        let npv = pvtx.cnt;
        if npv == 0 {
            f.add(
                "mdx_geoset_empty",
                "info",
                "%(n)d geoset(s) with no faces.",
                Some(where_s.clone()),
            );
        } else {
            let mut maxv: u32 = 0;
            for i in 0..npv as usize {
                let x = rd_u16(data, pvtx.off + i * 2)? as u32;
                if i == 0 || x > maxv {
                    maxv = x;
                }
            }
            if maxv >= nv {
                f.add(
                    "mdx_geoset_index",
                    "warning",
                    "%(n)d geoset(s) have a triangle index at or above the vertex count.",
                    Some(format!("{}: index {}, {} vertices", where_s, maxv, nv)),
                );
            }
            let pcnt = g.part(b"PCNT").ok_or(())?;
            let mut total: u128 = 0;
            for i in 0..pcnt.cnt as usize {
                total += rd_u32(data, pcnt.off + i * 4)? as u128;
            }
            if npv % 3 != 0 || total != npv as u128 {
                f.add(
                    "mdx_geoset_faces",
                    "warning",
                    "%(n)d geoset(s) whose face lists disagree.",
                    Some(format!("{}: {} indices, counts add up to {}", where_s, npv, total)),
                );
            }
        }
        let classic = g.skin.is_none();
        if classic && nv >= 7433 {
            f.add(
                "mdx_geoset_big",
                if game { "warning" } else { "info" },
                "%(n)d geoset(s) of the classic skinning have 7,433 vertices or more: the old game rendered them bugged, as the mdx-m3-viewer author measured (not checked on 3.0).",
                Some(format!("{}: {} vertices", where_s, nv)),
            );
        }
        if classic && nv > 0 {
            if let Some(gndx) = g.part(b"GNDX") {
                let mtgc = g.part(b"MTGC").ok_or(())?;
                if gndx.cnt == nv && mtgc.cnt > 0 {
                    let mut mx: u32 = 0;
                    for i in 0..nv as usize {
                        let x = *data.get(gndx.off + i).ok_or(())? as u32;
                        if i == 0 || x > mx {
                            mx = x;
                        }
                    }
                    if mx >= mtgc.cnt {
                        f.add(
                            "mdx_vertex_group",
                            "warning",
                            "%(n)d geoset(s) have a vertex in a matrix group they do not have.",
                            Some(format!("{}: group {} of {}", where_s, mx, mtgc.cnt)),
                        );
                    }
                }
            }
        }
        if let Some((cnt, off, width)) = g.skin {
            if nv > 0 && cnt as u64 == (nv as u64) * 8 {
                let nvn = nv as usize;
                let mut bad: i64 = 0;
                let mut far: i64 = 0;
                for row in 0..nvn {
                    let mut sum: i64 = 0;
                    let mut bones = [0i64; 4];
                    let mut weights = [0i64; 4];
                    for j in 0..8 {
                        let idx = off + (row * 8 + j) * (width as usize);
                        let val = if width == 2 {
                            rd_u16(data, idx)? as i64
                        } else {
                            *data.get(idx).ok_or(())? as i64
                        };
                        if j < 4 {
                            bones[j] = val;
                        } else {
                            weights[j - 4] = val;
                            sum += val;
                        }
                    }
                    if sum != 255 {
                        bad += 1;
                    }
                    if nodes > 0 {
                        for j in 0..4 {
                            if bones[j] >= nodes && weights[j] > 0 {
                                far += 1;
                            }
                        }
                    }
                }
                if bad != 0 || far != 0 {
                    f.add(
                        "mdx_skin",
                        "warning",
                        "%(n)d geoset(s) have SKIN vertices whose weights do not add up to 255 (or that have none) or whose bone is past the nodes.",
                        Some(format!(
                            "{}: {} vertices off 255, {} bone indices past {} nodes",
                            where_s, bad, far, nodes
                        )),
                    );
                }
            }
        }
        if classic && mats_part.cnt > 0 && !ids.is_empty() {
            let mut missing = false;
            for i in 0..mats_part.cnt as usize {
                let x = rd_u32(data, mats_part.off + i * 4)?;
                if !ids.contains(&x) {
                    missing = true;
                    break;
                }
            }
            if missing {
                f.add(
                    "mdx_vertex_group",
                    "warning",
                    "%(n)d geoset(s) have a vertex in a matrix group they do not have.",
                    Some(format!("{}: a matrix names a node that does not exist", where_s)),
                );
            }
        }
    }
    Ok(())
}

fn nodes(m: &Model, f: &mut Found) {
    if !m.nodes.is_empty() || m.pivots != 0 || m.version == 0 || m.version >= 900 {
        return;
    }
    let loose: Vec<usize> = m
        .geos
        .iter()
        .enumerate()
        .filter(|(_i, g)| {
            g.skin.is_none() && g.part(b"VRTX").map_or(false, |p| p.cnt > 0)
        })
        .map(|(i, _g)| i)
        .collect();
    if !loose.is_empty() {
        f.add(
            "mdx_no_nodes",
            "info",
            "The model has geosets but no node at all (no bone, no PIVT): the matrix group their vertices name does not exist. The 3.0 draws such a model as a doodad (measured on 318 placed in the Lusin release); as a unit it was not measured (the Pride RPG goddess statue).",
            Some(format!("geoset {} of {}", loose[0], m.geos.len())),
        );
    }
}

fn references(m: &Model, f: &mut Found) -> Result<(), ()> {
    let ntex = m.texs.len() as i64;
    let nmat = m.mats.len() as i64;
    let ngeo = m.geos.len() as i64;
    for (i, a) in m.geoa.iter().enumerate() {
        let gi = a.geoset as i64;
        if gi != -1 && !(0 <= gi && gi < ngeo) {
            f.add(
                "mdx_ref_geoset",
                "warning",
                "%(n)d geoset animation(s) name a geoset the model does not have.",
                Some(format!("geoset animation {} -> geoset {}", i, a.geoset)),
            );
        }
    }
    for n in &m.nodes {
        if &n.kind == b"PRE2" && n.texture.is_some() {
            if (n.texture.unwrap() as i64) >= ntex {
                f.add(
                    "mdx_emitter_texture",
                    "warning",
                    "%(n)d particle emitter(s) name a texture the model does not have.",
                    Some(n.owner.to_string()),
                );
            }
            let tm = n.time_middle.unwrap_or(0.0);
            if !(0.0 <= tm && tm <= 1.0) {
                f.add(
                    "mdx_emitter_time",
                    "info",
                    "%(n)d particle emitter(s) have timeMiddle outside 0..1.",
                    Some(format!("{}: \u{0100}{:08x}\u{0101}", n.owner, tm.to_bits())),
                );
            }
            if n.xyquad.unwrap_or(false)
                && (n.speed.unwrap_or(0.0) == 0.0 || n.latitude.unwrap_or(0.0) == 0.0)
            {
                f.add(
                    "mdx_emitter_xyquad",
                    "info",
                    "%(n)d XY quad emitter(s) have no speed or no latitude.",
                    Some(n.owner.to_string()),
                );
            }
        } else if &n.kind == b"RIBB" && n.material.is_some() {
            if (n.material.unwrap() as i64) >= nmat {
                f.add(
                    "mdx_ribbon_material",
                    "warning",
                    "%(n)d ribbon emitter(s) name a material the model does not have.",
                    Some(n.owner.to_string()),
                );
            }
        }
    }
    Ok(())
}

fn lower_bound(fr: &[i32], x: i64) -> usize {
    let mut lo = 0usize;
    let mut hi = fr.len();
    while lo < hi {
        let mid = (lo + hi) / 2;
        if (fr[mid] as i64) < x {
            lo = mid + 1;
        } else {
            hi = mid;
        }
    }
    lo
}

fn upper_bound(fr: &[i32], x: i64) -> usize {
    let mut lo = 0usize;
    let mut hi = fr.len();
    while lo < hi {
        let mid = (lo + hi) / 2;
        if (fr[mid] as i64) <= x {
            lo = mid + 1;
        } else {
            hi = mid;
        }
    }
    lo
}

fn tracks(m: &Model, data: &[u8], f: &mut Found) -> Result<(), ()> {
    let nglbs = m.glbs.len() as i64;
    let seqs: Vec<(i64, i64, &str)> = m
        .seqs
        .iter()
        .map(|s| (s.start as i64, s.end as i64, s.name.as_str()))
        .collect();
    for t in &m.tracks {
        let tag = tag_str(&t.tag);
        let gseq = t.gseq as i64;
        if t.gseq != -1 && !(0 <= gseq && gseq < nglbs) {
            f.add(
                "mdx_track_global_seq",
                "warning",
                "%(n)d track(s) are on a global sequence the model does not have.",
                Some(format!("{} {} -> global sequence {}", t.owner, tag, t.gseq)),
            );
        }
        if t.count == 0 {
            f.add(
                "mdx_track_duplicate",
                "info",
                "%(n)d empty track(s), repeated or negative frames.",
                Some(format!("{} {}: no keys", t.owner, tag)),
            );
            continue;
        }
        let fr = &t.frames;
        let mut back: Option<usize> = None;
        for i in 1..fr.len() {
            if fr[i] < fr[i - 1] {
                back = Some(i);
                break;
            }
        }
        if let Some(b) = back {
            f.add(
                "mdx_track_order",
                "warning",
                "%(n)d track(s) have keys that go back in time.",
                Some(format!(
                    "{} {}: key {} at frame {} after frame {}",
                    t.owner,
                    tag,
                    b,
                    fr[b],
                    fr[b - 1]
                )),
            );
        } else {
            let mut seen = HashSet::new();
            let mut dup = false;
            for &x in fr {
                if !seen.insert(x) {
                    dup = true;
                    break;
                }
            }
            if dup || fr[0] < 0 {
                f.add(
                    "mdx_track_duplicate",
                    "info",
                    "%(n)d empty track(s), repeated or negative frames.",
                    Some(format!("{} {}: repeated or negative frame", t.owner, tag)),
                );
            }
        }
        if t.event || t.interp == 0 || t.gseq != -1 || back.is_some() || t.count < 2 {
            continue;
        }
        let stride = t.stride();
        let body = t.body();
        for &(s0, s1, name) in &seqs {
            let a = lower_bound(fr, s0);
            let b = upper_bound(fr, s1);
            let n = b.saturating_sub(a);
            if n < 2 || fr[a] as i64 == s0 {
                continue;
            }
            let off1 = body + a * stride + 4;
            let off2 = body + (b - 1) * stride + 4;
            let w = 4 * t.words as usize;
            let first = slice(data, off1, off1 + w);
            let last = slice(data, off2, off2 + w);
            if first != last {
                f.add(
                    "mdx_track_opening",
                    "info",
                    "%(n)d track(s) have no key at the start of a sequence where their values differ at its ends (bugged warping with negative interpolations, as the mdx-m3-viewer author puts it).",
                    Some(format!(
                        "{} {} in \"{}\" (starts at {}, first key {})",
                        t.owner, tag, name, s0, fr[a]
                    )),
                );
                break;
            }
        }
    }
    Ok(())
}

pub fn sanity_issues(data: &[u8], m: &Model, game: bool) -> Result<Vec<Issue>, ()> {
    let mut f = Found::new();
    if let Some(n0) = m.notes.first() {
        f.add(
            "mdx_unread",
            "info",
            &format!(
                "Part of the model could not be read ({}): the checks that need it were skipped.",
                n0
            ),
            Some(n0.clone()),
        );
    }
    header(m, game, &mut f);
    textures(m, &mut f);
    materials(m, data, &mut f)?;
    geosets(m, data, game, &mut f)?;
    nodes(m, &mut f);
    references(m, &mut f)?;
    tracks(m, data, &mut f)?;
    Ok(f.result())
}

struct RawGeo<'a> {
    g: &'a [u8],
    p2: usize,
}

fn raw_chunks<'a>(data: &'a [u8]) -> Vec<(Tag, &'a [u8])> {
    let mut out = Vec::new();
    let mut p = 4usize;
    while p + 8 <= data.len() {
        let tag: Tag = [data[p], data[p + 1], data[p + 2], data[p + 3]];
        let size = u32::from_le_bytes([data[p + 4], data[p + 5], data[p + 6], data[p + 7]]) as usize;
        let a = p + 8;
        let b = (a + size).min(data.len());
        out.push((tag, slice(data, a, b)));
        p += 8 + size;
    }
    out
}

fn geoset_parts(g: &[u8]) -> Option<(Vec<(Tag, u32, usize)>, usize)> {
    let mut parts: Vec<(Tag, u32, usize)> = Vec::new();
    let mut r = 0usize;
    while r + 8 <= g.len() {
        let t: Tag = [g[r], g[r + 1], g[r + 2], g[r + 3]];
        let cnt = u32::from_le_bytes([g[r + 4], g[r + 5], g[r + 6], g[r + 7]]);
        let sz: usize = match &t {
            b"VRTX" | b"NRMS" => (cnt as usize).checked_mul(12)?,
            b"PTYP" | b"PCNT" | b"MTGC" | b"MATS" => (cnt as usize).checked_mul(4)?,
            b"PVTX" => (cnt as usize).checked_mul(2)?,
            b"GNDX" => cnt as usize,
            _ => break,
        };
        parts.push((t, cnt, r + 8));
        r = r.checked_add(8)?.checked_add(sz)?;
        if &t == b"MATS" {
            return Some((parts, r));
        }
    }
    None
}

fn part_of(parts: &[(Tag, u32, usize)], tag: &Tag) -> Option<(u32, usize)> {
    parts.iter().find(|p| &p.0 == tag).map(|p| (p.1, p.2))
}

fn deep_check_safe(data: &[u8]) -> bool {
    for (tag, body) in raw_chunks(data) {
        match &tag {
            b"MODL" => {
                if body.len() < 372 {
                    return false;
                }
            }
            b"CAMS" => {
                let mut q = 0usize;
                while q + 4 <= body.len() {
                    let raw = u32::from_le_bytes([body[q], body[q + 1], body[q + 2], body[q + 3]]);
                    let sz = (raw & 0x00FF_FFFF) as usize;
                    if sz < 4 || q + sz > body.len() {
                        break;
                    }
                    if q + 112 > body.len() {
                        return false;
                    }
                    q += sz;
                }
            }
            t if matches!(
                t,
                b"BONE"
                    | b"HELP"
                    | b"ATCH"
                    | b"CLID"
                    | b"EVTS"
                    | b"LITE"
                    | b"PREM"
                    | b"PRE2"
                    | b"RIBB"
                    | b"CORN"
            ) =>
            {
                let n = body.len();
                let mut q = 0usize;
                while q + 4 <= n {
                    let rd = |p: usize| -> Option<u32> {
                        body.get(p..p + 4).map(|s| u32::from_le_bytes([s[0], s[1], s[2], s[3]]))
                    };
                    if t == b"BONE" {
                        let ns = rd(q).unwrap_or(0) as usize;
                        if ns < 96 || q + ns + 8 > n {
                            break;
                        }
                        if q + ns < 4 || q + ns > n {
                            return false;
                        }
                        q += ns + 8;
                    } else if t == b"HELP" {
                        let ns = rd(q).unwrap_or(0) as usize;
                        if ns < 96 || q + ns > n {
                            break;
                        }
                        q += ns;
                    } else if t == b"CLID" {
                        let ns = rd(q).unwrap_or(0) as usize;
                        if ns < 96 || q + ns + 4 > n {
                            break;
                        }
                        let typ = rd(q + ns).unwrap_or(0);
                        let extra = 4 + if typ == 2 { 12 } else { 24 } + if typ == 2 || typ == 3 { 4 } else { 0 };
                        q += ns + extra;
                    } else if t == b"EVTS" {
                        let ns = rd(q).unwrap_or(0) as usize;
                        if ns < 96 || q + ns > n {
                            break;
                        }
                        let r = q + ns;
                        let mut extra = 0usize;
                        if slice(body, r, r + 4) == b"KEVT" {
                            if r + 8 > n {
                                return false;
                            }
                            let cnt = rd(r + 4).unwrap_or(0) as usize;
                            extra = 12 + cnt * 4;
                        }
                        if r + 8 > n && slice(body, r, r + 4) == b"KEVT" {
                            return false;
                        }
                        q += ns + extra;
                    } else {
                        let total = rd(q).unwrap_or(0) as usize;
                        if total < 100 || q + total > n {
                            break;
                        }
                        q += total;
                    }
                    if t == b"ATCH" {
                    }
                }
                if t == b"ATCH" {
                    let mut q = 0usize;
                    while q + 4 <= n {
                        let total = u32::from_le_bytes([body[q], body[q + 1], body[q + 2], body[q + 3]]) as usize;
                        if total < 100 || q + total > n {
                            break;
                        }
                        let noff = q + 4;
                        let ns = u32::from_le_bytes([body[noff], body[noff + 1], body[noff + 2], body[noff + 3]]) as usize;
                        if noff + ns + 264 > n {
                            return false;
                        }
                        q += total;
                    }
                }
            }
            _ => {}
        }
    }
    true
}

fn build_geo_meta<'a>(data: &'a [u8], m: &Model) -> Result<Vec<RawGeo<'a>>, ()> {
    let chunks = raw_chunks(data);
    let geos_body = match chunks.iter().find(|c| &c.0 == b"GEOS") {
        Some((_, b)) => *b,
        None => return Ok(Vec::new()),
    };
    let mut gsets: Vec<&[u8]> = Vec::new();
    let mut q = 0usize;
    let glen = geos_body.len();
    while q + 4 <= glen {
        let gsize = u32::from_le_bytes([geos_body[q], geos_body[q + 1], geos_body[q + 2], geos_body[q + 3]]) as usize;
        if gsize < 4 || q + gsize > glen {
            break;
        }
        gsets.push(&geos_body[q + 4..q + gsize]);
        q += gsize;
    }
    if gsets.len() != m.geos.len() {
        return Err(());
    }
    let mut out = Vec::new();
    for (gi, &g) in gsets.iter().enumerate() {
        let (parts, after) = match geoset_parts(g) {
            Some(x) => x,
            None => continue,
        };
        for (t, cnt, off) in &parts {
            let sz = match t {
                b"VRTX" | b"NRMS" => (*cnt as usize) * 12,
                b"PTYP" | b"PCNT" | b"MTGC" | b"MATS" => (*cnt as usize) * 4,
                b"PVTX" => (*cnt as usize) * 2,
                _ => *cnt as usize,
            };
            if off.checked_add(sz).map_or(true, |e| e > g.len()) {
                return Err(());
            }
        }
        let vrtx = part_of(&parts, b"VRTX").ok_or(())?;
        let _pvtx = part_of(&parts, b"PVTX").ok_or(())?;
        let _gndx = part_of(&parts, b"GNDX").ok_or(())?;
        let _mtgc = part_of(&parts, b"MTGC").ok_or(())?;
        let _mats = part_of(&parts, b"MATS").ok_or(())?;
        let nv = vrtx.0;
        let info = if gi < m.geos.len() && m.geos[gi].uvas.is_some() {
            Some(&m.geos[gi])
        } else {
            None
        };
        if after + 12 > g.len() {
            return Err(());
        }
        let _matid = u32::from_le_bytes([g[after], g[after + 1], g[after + 2], g[after + 3]]);
        let lod = if info.map_or(false, |x| x.lod.unwrap_or(false)) { 84usize } else { 0 };
        if after + 44 + lod > g.len() {
            return Err(());
        }
        let next_ = u32::from_le_bytes([
            g[after + 40 + lod],
            g[after + 41 + lod],
            g[after + 42 + lod],
            g[after + 43 + lod],
        ]) as usize;
        let mut p2 = after + 44 + lod + next_ * 28;
        if let Some(x) = info {
            let tail = x.tail_at.ok_or(())?;
            let base = x.off + 4;
            if tail < base {
                return Err(());
            }
            p2 = tail - base;
        }
        let _ = nv;
        out.push(RawGeo { g, p2 });
    }
    Ok(out)
}

fn lint_extra(data: &[u8], m: &Model) -> Result<Vec<Issue>, ()> {
    if !deep_check_safe(data) {
        return Err(());
    }
    let geo_meta = build_geo_meta(data, m)?;
    let mut uv_bad: u64 = 0;
    let mut track_bad: u64 = 0;
    for rg in &geo_meta {
        let g = &rg.g;
        let p2 = rg.p2;
        if slice(g, p2, p2 + 4) == b"UVAS" {
            if p2 + 8 > g.len() {
                return Err(());
            }
            let nuv = u32::from_le_bytes([g[p2 + 4], g[p2 + 5], g[p2 + 6], g[p2 + 7]]);
            let mut p3 = p2 + 8;
            for _ in 0..nuv {
                if slice(g, p3, p3 + 4) != b"UVBS" {
                    break;
                }
                if p3 + 8 > g.len() {
                    return Err(());
                }
                let c2 = u32::from_le_bytes([g[p3 + 4], g[p3 + 5], g[p3 + 6], g[p3 + 7]]) as usize;
                if p3 + 8 + c2 * 8 > g.len() {
                    break;
                }
                let mut bad = 0u64;
                for r in 0..c2 {
                    let off = p3 + 8 + r * 8;
                    let u = f32::from_le_bytes([g[off], g[off + 1], g[off + 2], g[off + 3]]);
                    let v = f32::from_le_bytes([g[off + 4], g[off + 5], g[off + 6], g[off + 7]]);
                    let bad_row = !(u.is_finite() && u.abs() <= 1e7) || !(v.is_finite() && v.abs() <= 1e7);
                    if bad_row {
                        bad += 1;
                    }
                }
                uv_bad += bad;
                p3 += 8 + c2 * 8;
            }
        }
    }
    for t in &m.tracks {
        if t.event || t.kind != 'f' || t.count == 0 {
            continue;
        }
        let stride = t.stride();
        let end = t.body() + (t.count as usize) * stride;
        if end > data.len() {
            continue;
        }
        let nwords = stride / 4;
        let body = t.body();
        for r in 0..t.count as usize {
            let mut bad = false;
            for w in 1..nwords {
                let off = body + r * stride + w * 4;
                let f = f32::from_le_bytes([data[off], data[off + 1], data[off + 2], data[off + 3]]);
                if !f.is_finite() {
                    bad = true;
                    break;
                }
            }
            if bad {
                track_bad += 1;
            }
        }
    }
    let mut out = Vec::new();
    if track_bad > 0 {
        out.push(Issue {
            code: "mdx_track_nan".to_string(),
            level: "warning".to_string(),
            text: format!("{} x an animation key (a value or a tangent) that is not a number", track_bad),
            count: track_bad,
            examples: Vec::new(),
        });
    }
    if uv_bad > 0 {
        out.push(Issue {
            code: "mdx_uv_nan".to_string(),
            level: "warning".to_string(),
            text: format!("{} x a UV coordinate that is not a number or is absurdly far", uv_bad),
            count: uv_bad,
            examples: Vec::new(),
        });
    }
    Ok(out)
}

pub fn scan(data: &[u8], game: bool) -> Result<Vec<Issue>, ()> {
    let m = mdx::read(data)?;
    scan_with_model(data, &m, game)
}

pub fn scan_with_model(data: &[u8], m: &Model, game: bool) -> Result<Vec<Issue>, ()> {
    let mut issues = sanity_issues(data, m, game)?;
    let extra = lint_extra(data, m)?;
    issues.extend(extra);
    Ok(issues)
}

pub fn group_stats(data: &[u8], m: &Model) -> Result<Vec<u32>, ()> {
    let geos = match m.chunks.iter().find(|c| c.tag == *b"GEOS") {
        Some(c) => slice(data, c.off, c.off.saturating_add(c.size)),
        None => return Ok(Vec::new()),
    };
    let mut out = Vec::new();
    let mut q = 0usize;
    while q + 4 <= geos.len() {
        let gsize = u32::from_le_bytes([geos[q], geos[q + 1], geos[q + 2], geos[q + 3]]) as usize;
        if gsize < 4 || q.checked_add(gsize).map_or(true, |e| e > geos.len()) {
            break;
        }
        let g = &geos[q + 4..q + gsize];
        let (parts, _after) = geoset_parts(g).ok_or(())?;
        let mut mtgc: Option<u32> = None;
        for (t, cnt, _off) in &parts {
            if t == b"MTGC" {
                mtgc = Some(*cnt);
            }
        }
        out.push(mtgc.ok_or(())?);
        q += gsize;
    }
    Ok(out)
}

pub fn full(data: &[u8], game: bool, do_sanity: bool) -> Result<(bool, Vec<Issue>), ()> {
    if data.len() < 4 || &data[0..4] != b"MDLX" {
        return Err(());
    }
    let m = mdx::read(data)?;
    let groups = group_stats(data, &m)?;
    if groups.iter().any(|&n| n > 255) {
        return Err(());
    }
    let cam = m.version < 900 && m.chunks.iter().any(|c| c.tag == *b"CAMS");
    let issues = if do_sanity { scan_with_model(data, &m, game)? } else { Vec::new() };
    Ok((cam, issues))
}
