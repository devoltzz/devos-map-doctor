// The MDX structure reader (mdx_struct) in Rust, the same chunks and fields as the Python.
use crate::util::*;
use std::collections::HashSet;
use std::rc::Rc;

pub type Tag = [u8; 4];

pub const NODE_SIZE: usize = 96;
pub const GEO_PARTS: [(Tag, usize); 8] = [
    (*b"VRTX", 12),
    (*b"NRMS", 12),
    (*b"PTYP", 4),
    (*b"PCNT", 4),
    (*b"PVTX", 2),
    (*b"GNDX", 1),
    (*b"MTGC", 4),
    (*b"MATS", 4),
];

pub struct Chunk {
    pub tag: Tag,
    pub size: usize,
    pub off: usize,
}

pub struct Seq {
    pub name: String,
    pub start: u32,
    pub end: u32,
    pub bounds: [f32; 7],
}

pub struct Tex {
    pub replaceable: u32,
    pub path: String,
    pub flags: u32,
}

pub struct Track {
    pub tag: Tag,
    pub start: usize,
    pub end: usize,
    pub count: u32,
    pub interp: u32,
    pub gseq: i32,
    pub words: u32,
    pub kind: char,
    pub frames: Vec<i32>,
    pub owner: Rc<str>,
    pub event: bool,
}

impl Track {
    pub fn stride(&self) -> usize {
        4 * (1 + (self.words as usize) * if self.interp > 1 { 3 } else { 1 })
    }
    pub fn body(&self) -> usize {
        self.start + if self.event { 12 } else { 16 }
    }
}

pub struct Layer {
    pub off: usize,
    pub end: usize,
    pub filter: u32,
    pub shading: u32,
    pub texture: i32,
    pub texanim: i32,
    pub coord: u32,
    pub alpha: f32,
    pub tracks: Vec<usize>,
    pub slots: Vec<(u32, u32)>,
}

pub struct Material {
    pub off: usize,
    pub end: usize,
    pub priority: i32,
    pub flags: u32,
    pub shader: String,
    pub layers: Vec<Layer>,
}

#[derive(Clone, Copy)]
pub struct Part {
    pub tag: Tag,
    pub cnt: u32,
    pub off: usize,
}

pub struct Geoset {
    pub off: usize,
    pub end: usize,
    pub parts: Vec<Part>,
    pub skin: Option<(u32, usize, u8)>,
    pub tang: Option<(u32, usize)>,
    pub uvas: Option<(u32, usize)>,
    pub lod: Option<bool>,
    pub lod_at: usize,
    pub bounds: Option<[f32; 7]>,
    pub seq_extents: Option<(u32, usize)>,
    pub tail_at: Option<usize>,
    pub material: Option<u32>,
    pub group: Option<u32>,
    pub flags: Option<u32>,
}

impl Geoset {
    pub fn part(&self, tag: &Tag) -> Option<Part> {
        self.parts.iter().find(|p| &p.tag == tag).copied()
    }
}

pub struct Node {
    pub kind: Tag,
    pub off: usize,
    pub end: usize,
    pub name: String,
    pub id: u32,
    pub parent: i32,
    pub flags: u32,
    pub owner: Rc<str>,
    pub geoset: Option<i32>,
    pub geoset_anim: Option<i32>,
    pub path: Option<String>,
    pub light_type: Option<u32>,
    pub speed: Option<f32>,
    pub latitude: Option<f32>,
    pub filter: Option<u32>,
    pub rows: Option<u32>,
    pub cols: Option<u32>,
    pub texture: Option<u32>,
    pub squirt: Option<u32>,
    pub priority: Option<i32>,
    pub replaceable: Option<u32>,
    pub time_middle: Option<f32>,
    pub xyquad: Option<bool>,
    pub material: Option<u32>,
    pub height_above: Option<f32>,
    pub height_below: Option<f32>,
}

pub struct GeoAn {
    pub geoset: i32,
}

pub struct Model {
    pub version: u32,
    pub chunks: Vec<Chunk>,
    pub seqs: Vec<Seq>,
    pub glbs: Vec<u32>,
    pub texs: Vec<Tex>,
    pub mats: Vec<Material>,
    pub geos: Vec<Geoset>,
    pub nodes: Vec<Node>,
    pub txan_n: usize,
    pub geoa: Vec<GeoAn>,
    pub tracks: Vec<Track>,
    pub modl_bounds: Option<[f32; 7]>,
    pub pivots: usize,
    pub notes: Vec<String>,
}

impl Model {
    pub fn note(&mut self, s: String) {
        if self.notes.len() < 40 {
            self.notes.push(s);
        }
    }
}

pub fn is_node_bone(tag: &Tag) -> bool {
    matches!(tag, b"BONE" | b"HELP" | b"EVTS" | b"CLID")
}

pub fn is_node_after(tag: &Tag) -> bool {
    matches!(tag, b"LITE" | b"ATCH" | b"PREM" | b"PRE2" | b"RIBB" | b"CORN")
}

fn track_info(tag: &Tag) -> Option<(u32, char)> {
    match tag {
        b"KMTF" => Some((1, 'i')),
        b"KMTA" | b"KMTE" => Some((1, 'f')),
        b"KFC3" => Some((3, 'f')),
        b"KFCA" | b"KFTC" => Some((1, 'f')),
        b"KTAT" => Some((3, 'f')),
        b"KTAR" => Some((4, 'f')),
        b"KTAS" => Some((3, 'f')),
        b"KGAO" => Some((1, 'f')),
        b"KGAC" => Some((3, 'f')),
        b"KGTR" => Some((3, 'f')),
        b"KGRT" => Some((4, 'f')),
        b"KGSC" => Some((3, 'f')),
        b"KLAS" | b"KLAE" | b"KLAI" | b"KLBI" | b"KLAV" | b"KLSI" => Some((1, 'f')),
        b"KLAC" | b"KLBC" => Some((3, 'f')),
        b"KATV" => Some((1, 'f')),
        b"KPEE" | b"KPEG" | b"KPLN" | b"KPLT" | b"KPEL" | b"KPES" | b"KPEV" => Some((1, 'f')),
        b"KP2E" | b"KP2G" | b"KP2L" | b"KP2R" | b"KP2N" | b"KP2W" | b"KP2S" | b"KP2V" => Some((1, 'f')),
        b"KPPA" | b"KPPE" | b"KPPL" | b"KPPS" | b"KPPV" => Some((1, 'f')),
        b"KPPC" => Some((3, 'f')),
        b"KRHA" | b"KRHB" | b"KRAL" | b"KRVS" => Some((1, 'f')),
        b"KRCO" => Some((3, 'f')),
        b"KRTX" => Some((1, 'i')),
        b"KCTR" | b"KTTR" => Some((3, 'f')),
        b"KCRL" => Some((1, 'f')),
        b"IDUF" | b"ELAF" | b"PTSF" => Some((1, 'f')),
        _ => None,
    }
}

pub fn is_track_tag(b: &[u8]) -> bool {
    if b.len() < 4 {
        return false;
    }
    let t: Tag = [b[0], b[1], b[2], b[3]];
    track_info(&t).is_some()
}

pub fn caminha(data: &[u8]) -> Result<Vec<Chunk>, ()> {
    if data.len() < 4 || (slice(data, 0, 4) != b"MDLX" && slice(data, 0, 4) != b"EMAM") {
        return Err(());
    }
    let n = data.len();
    let mut p = 4usize;
    let mut out = Vec::new();
    while p < n {
        if p + 8 > n {
            return Err(());
        }
        let tag: Tag = [data[p], data[p + 1], data[p + 2], data[p + 3]];
        let size = rd_u32(data, p + 4)? as usize;
        let next = p.checked_add(8).and_then(|x| x.checked_add(size)).ok_or(())?;
        if next > n {
            return Err(());
        }
        out.push(Chunk { tag, size, off: p + 8 });
        p = next;
    }
    Ok(out)
}

fn chain(
    data: &[u8],
    pos0: usize,
    end: usize,
    owner: &Rc<str>,
    allowed: Option<&[Tag]>,
    dead: Option<&HashSet<usize>>,
) -> Result<(usize, Vec<Track>), ()> {
    let mut pos = pos0;
    let mut out = Vec::new();
    while pos + 16 <= end {
        if let Some(d) = dead {
            if d.contains(&pos) {
                break;
            }
        }
        let tag: Tag = [data[pos], data[pos + 1], data[pos + 2], data[pos + 3]];
        let _ = &tag;
        let info = match track_info(&tag) {
            Some(x) => x,
            None => break,
        };
        if let Some(a) = allowed {
            if !a.contains(&tag) {
                break;
            }
        }
        let count = rd_u32(data, pos + 4)?;
        let interp = rd_u32(data, pos + 8)?;
        let gseq = rd_i32(data, pos + 12)?;
        if interp > 3 {
            break;
        }
        let (words, kind) = info;
        let stride = 4 * (1 + (words as usize) * if interp > 1 { 3 } else { 1 });
        let last = pos + 16 + (count as usize) * stride;
        if count > 0x1000000 || last > end {
            break;
        }
        let frames = if count == 0 {
            Vec::new()
        } else {
            let mut fr = Vec::with_capacity(count as usize);
            for i in 0..count as usize {
                fr.push(rd_i32(data, pos + 16 + i * stride)?);
            }
            fr
        };
        out.push(Track {
            tag,
            start: pos,
            end: last,
            count,
            interp,
            gseq,
            words,
            kind,
            frames,
            owner: owner.clone(),
            event: false,
        });
        pos = last;
    }
    Ok((pos, out))
}

fn tail_tracks(
    data: &[u8],
    lo: usize,
    end: usize,
    owner: &Rc<str>,
    allowed: Option<&[Tag]>,
    candidates: &[usize],
) -> Result<(bool, Vec<Track>), ()> {
    if lo >= end {
        return Ok((true, Vec::new()));
    }
    let search_end = end.min(data.len());
    let mut has = false;
    if search_end >= lo + 4 {
        for p in lo..=search_end - 4 {
            if is_track_tag(&data[p..p + 4]) {
                has = true;
                break;
            }
        }
    }
    if !has {
        return Ok((true, Vec::new()));
    }
    let mut dead: HashSet<usize> = HashSet::new();
    let mut tags_at = Vec::new();
    if search_end >= lo + 4 {
        for p in lo..=search_end - 4 {
            if is_track_tag(&data[p..p + 4]) && p + 16 <= end {
                tags_at.push(p - lo);
            }
        }
    }
    let mut offsets: Vec<usize> = candidates.to_vec();
    offsets.extend(tags_at);
    for off in offsets {
        let p = lo + off;
        if p + 16 > end || dead.contains(&p) {
            continue;
        }
        let (stop, got) = chain(data, p, end, owner, allowed, Some(&dead))?;
        if stop == end && !got.is_empty() {
            return Ok((true, got));
        }
        dead.insert(p);
        for t in &got {
            dead.insert(t.start);
        }
    }
    Ok((false, Vec::new()))
}

fn read_node(data: &[u8], kind: Tag, pos: usize, model: &mut Model) -> Result<Node, ()> {
    let size = rd_u32(data, pos)? as usize;
    let end = pos.checked_add(size).ok_or(())?;
    let name = cstr(slice(data, pos + 4, pos + 84));
    let id = rd_u32(data, pos + 84)?;
    let parent = rd_i32(data, pos + 88)?;
    let flags = rd_u32(data, pos + 92)?;
    let owner: Rc<str> = Rc::from(format!("{} \"{}\"", tag_str(&kind), name));
    let (stop, got) = chain(data, pos + NODE_SIZE, end, &owner, None, None)?;
    model.tracks.extend(got);
    if stop != end {
        model.note(format!(
            "{}: the node tracks do not close ({} bytes left)",
            owner,
            end as i64 - stop as i64
        ));
    }
    Ok(Node {
        kind,
        off: pos,
        end,
        name,
        id,
        parent,
        flags,
        owner,
        geoset: None,
        geoset_anim: None,
        path: None,
        light_type: None,
        speed: None,
        latitude: None,
        filter: None,
        rows: None,
        cols: None,
        texture: None,
        squirt: None,
        priority: None,
        replaceable: None,
        time_middle: None,
        xyquad: None,
        material: None,
        height_above: None,
        height_below: None,
    })
}

fn event_track(data: &[u8], pos: usize, end: usize, owner: &Rc<str>, model: &mut Model) -> Result<usize, ()> {
    if pos + 12 > end || slice(data, pos, pos + 4) != b"KEVT" {
        return Ok(pos);
    }
    let count = rd_u32(data, pos + 4)?;
    let gseq = rd_i32(data, pos + 8)?;
    let last = pos + 12 + (count as usize) * 4;
    if last > end {
        return Ok(pos);
    }
    let mut frames = Vec::with_capacity(count as usize);
    for i in 0..count as usize {
        frames.push(rd_i32(data, pos + 12 + i * 4)?);
    }
    model.tracks.push(Track {
        tag: *b"KEVT",
        start: pos,
        end: last,
        count,
        interp: 0,
        gseq,
        words: 0,
        kind: 'i',
        frames,
        owner: owner.clone(),
        event: true,
    });
    Ok(last)
}

fn pre2_fields(data: &[u8], node: &mut Node, first: usize, end: usize) -> Result<(), ()> {
    if first + 171 > end {
        return Ok(());
    }
    let vals = rd_f32s(data, first, 8)?;
    let filt = rd_u32(data, first + 32)?;
    let rows = rd_u32(data, first + 36)?;
    let cols = rd_u32(data, first + 40)?;
    let _head = rd_u32(data, first + 44)?;
    node.speed = Some(vals[0]);
    node.latitude = Some(vals[2]);
    node.filter = Some(filt);
    node.rows = Some(rows);
    node.cols = Some(cols);
    node.time_middle = Some(rd_f32(data, first + 52)?);
    node.texture = Some(rd_u32(data, first + 155)?);
    node.squirt = Some(rd_u32(data, first + 159)?);
    node.priority = Some(rd_i32(data, first + 163)?);
    node.replaceable = Some(rd_u32(data, first + 167)?);
    node.xyquad = Some((node.flags & 0x100000) != 0);
    Ok(())
}

fn read_nodes(model: &mut Model, data: &[u8], tag: Tag, size: usize, off: usize) -> Result<(), ()> {
    let end = off.checked_add(size).ok_or(())?;
    let mut q = off;
    while q + 4 <= end {
        if is_node_bone(&tag) {
            let ns = rd_u32(data, q)? as usize;
            if ns < NODE_SIZE || q + ns > end {
                model.note(format!("{}: a node of {} bytes", tag_str(&tag), ns));
                return Ok(());
            }
            let mut node = read_node(data, tag, q, model)?;
            q += ns;
            if tag == *b"BONE" {
                if q + 8 <= end {
                    node.geoset = Some(rd_i32(data, q)?);
                    node.geoset_anim = Some(rd_i32(data, q + 4)?);
                } else {
                    node.geoset = Some(-1);
                    node.geoset_anim = Some(-1);
                }
                q += 8;
            } else if tag == *b"EVTS" {
                if slice(data, q, q + 4) == b"KEVT" {
                    let nq = event_track(data, q, end, &node.owner, model)?;
                    if nq == q {
                        return Err(());
                    }
                    q = nq;
                }
            } else if tag == *b"CLID" {
                let kind = if q + 4 <= end { rd_u32(data, q)? } else { 99 };
                let extra = match kind {
                    0 | 1 => Some(24usize),
                    2 => Some(16),
                    3 => Some(28),
                    _ => None,
                };
                match extra {
                    None => {
                        model.note(format!("a collision shape of type {}", kind));
                        return Ok(());
                    }
                    Some(extra) => q += 4 + extra,
                }
            }
            model.nodes.push(node);
        } else {
            let total = rd_u32(data, q)? as usize;
            if total < 4 + NODE_SIZE || q + total > end {
                model.note(format!("{}: an entry of {} bytes", tag_str(&tag), total));
                return Ok(());
            }
            let mut node = read_node(data, tag, q + 4, model)?;
            let first = node.end;
            let owner = node.owner.clone();
            if tag == *b"ATCH" {
                node.path = Some(cstr(slice(data, first, first + 260)));
                let (_, got) = tail_tracks(
                    data,
                    first + 264,
                    q + total,
                    &owner,
                    Some(&[*b"KATV"]),
                    &[],
                )?;
                model.tracks.extend(got);
            } else if tag == *b"LITE" {
                node.light_type = if first + 4 <= q + total {
                    Some(rd_u32(data, first)?)
                } else {
                    None
                };
                let allowed: [Tag; 8] = [
                    *b"KLAS", *b"KLAE", *b"KLAC", *b"KLAI", *b"KLBI", *b"KLBC", *b"KLAV", *b"KLSI",
                ];
                let (ok, got) = tail_tracks(
                    data,
                    first,
                    q + total,
                    &owner,
                    Some(&allowed),
                    &[44, 48, 72],
                )?;
                model.tracks.extend(got);
                if !ok {
                    model.note(format!("{}: the light tracks do not close", owner));
                }
            } else if tag == *b"PRE2" {
                pre2_fields(data, &mut node, first, q + total)?;
                let allowed: [Tag; 8] = [
                    *b"KP2E", *b"KP2G", *b"KP2L", *b"KP2R", *b"KP2N", *b"KP2W", *b"KP2S", *b"KP2V",
                ];
                let (ok, got) =
                    tail_tracks(data, first, q + total, &owner, Some(&allowed), &[171])?;
                model.tracks.extend(got);
                if !ok {
                    model.note(format!("{}: the emitter tracks do not close", owner));
                }
            } else if tag == *b"RIBB" {
                if first + 52 <= q + total {
                    node.material = Some(rd_u32(data, first + 44)?);
                    node.height_above = Some(rd_f32(data, first)?);
                    node.height_below = Some(rd_f32(data, first + 4)?);
                }
                let allowed: [Tag; 6] =
                    [*b"KRHA", *b"KRHB", *b"KRAL", *b"KRCO", *b"KRTX", *b"KRVS"];
                let (ok, got) =
                    tail_tracks(data, first, q + total, &owner, Some(&allowed), &[52])?;
                model.tracks.extend(got);
                if !ok {
                    model.note(format!("{}: the ribbon tracks do not close", owner));
                }
            } else if tag == *b"CORN" {
                let allowed: [Tag; 6] =
                    [*b"KPPA", *b"KPPC", *b"KPPE", *b"KPPL", *b"KPPS", *b"KPPV"];
                let (ok, got) =
                    tail_tracks(data, first, q + total, &owner, Some(&allowed), &[552])?;
                model.tracks.extend(got);
                if !ok {
                    model.note(format!("{}: the popcorn tracks do not close", owner));
                }
            } else if tag == *b"PREM" {
                let allowed: [Tag; 7] = [
                    *b"KPEE", *b"KPEG", *b"KPLN", *b"KPLT", *b"KPEL", *b"KPES", *b"KPEV",
                ];
                let (ok, got) =
                    tail_tracks(data, first, q + total, &owner, Some(&allowed), &[])?;
                model.tracks.extend(got);
                if !ok {
                    model.note(format!("{}: the emitter tracks do not close", owner));
                }
            }
            q += total;
            model.nodes.push(node);
        }
    }
    if q != end {
        model.note(format!("{}: the chunk does not close on its entries", tag_str(&tag)));
    }
    Ok(())
}

fn read_cams(model: &mut Model, data: &[u8], size: usize, off: usize) -> Result<(), ()> {
    let end = off.checked_add(size).ok_or(())?;
    let mut q = off;
    while q + 4 <= end {
        let raw = rd_u32(data, q)?;
        let ent = (raw & 0x00FF_FFFF) as usize;
        if ent < 120 || q + ent > end {
            model.note(format!("CAMS: a camera of {} bytes", ent));
            return Ok(());
        }
        let name = cstr(slice(data, q + 4, q + 84));
        let _values = rd_f32s(data, q + 84, 9)?;
        let owner: Rc<str> = Rc::from(format!("CAMS \"{}\"", name));
        let (ok, got) = tail_tracks(data, q + 120, q + ent, &owner, None, &[0])?;
        model.tracks.extend(got);
        if !ok {
            model.note(format!("{}: the camera tracks do not close", owner));
        }
        q += ent;
    }
    Ok(())
}

fn layer_fixed(version: u32, data: &[u8], q: usize) -> Result<usize, ()> {
    if version < 900 {
        Ok(28)
    } else if version < 1000 {
        Ok(32)
    } else if version < 1100 {
        Ok(52)
    } else {
        let n = rd_u32(data, q + 56)? as usize;
        Ok(60 + 8 * n)
    }
}

fn read_mtls(model: &mut Model, data: &[u8], size: usize, off: usize) -> Result<(), ()> {
    let end = off.checked_add(size).ok_or(())?;
    let mut p = off;
    let allowed_lay: [Tag; 6] = [*b"KMTF", *b"KMTA", *b"KMTE", *b"KFC3", *b"KFCA", *b"KFTC"];
    while p + 4 <= end {
        let inc = rd_u32(data, p)? as usize;
        if inc < 20 || p + inc > end {
            model.note(format!("MTLS: a material of {} bytes", inc));
            return Ok(());
        }
        let priority = rd_i32(data, p + 4)?;
        let flags = rd_u32(data, p + 8)?;
        let mat_idx = model.mats.len();
        let mut mat = Material {
            off: p,
            end: p + inc,
            priority,
            flags,
            shader: String::new(),
            layers: Vec::new(),
        };
        let mut q = p + 12;
        let at_q = slice(data, q, q + 4);
        if at_q != b"LAYS" && q + 84 <= p + inc && slice(data, q + 80, q + 84) == b"LAYS" {
            mat.shader = cstr(slice(data, q, q + 80));
            q += 80;
        } else if at_q != b"LAYS" {
            model.note(format!("MTLS: material {} has no LAYS", mat_idx));
            model.mats.push(mat);
            p += inc;
            continue;
        }
        let nlay = rd_u32(data, q + 4)?;
        q += 8;
        for k in 0..nlay {
            if q + 28 > p + inc {
                model.note(format!(
                    "MTLS: layer {} of material {} past the material",
                    k, mat_idx
                ));
                break;
            }
            let linc = rd_u32(data, q)? as usize;
            if linc < 28 || q + linc > p + inc {
                model.note(format!("MTLS: a layer of {} bytes", linc));
                break;
            }
            let filter = rd_u32(data, q + 4)?;
            let shading = rd_u32(data, q + 8)?;
            let texture = rd_i32(data, q + 12)?;
            let texanim = rd_i32(data, q + 16)?;
            let coord = rd_u32(data, q + 20)?;
            let alpha = rd_f32(data, q + 24)?;
            let mut slots = Vec::new();
            if model.version >= 1100 && linc >= 64 {
                let n = rd_u32(data, q + 56)? as usize;
                if 60 + 8 * n <= linc {
                    for j in 0..n {
                        slots.push((rd_u32(data, q + 60 + 8 * j)?, rd_u32(data, q + 64 + 8 * j)?));
                    }
                }
            }
            let mut lay = Layer {
                off: q,
                end: q + linc,
                filter,
                shading,
                texture,
                texanim,
                coord,
                alpha,
                tracks: Vec::new(),
                slots,
            };
            let owner: Rc<str> = Rc::from(format!("material {} layer {}", mat_idx, k));
            let n0 = model.tracks.len();
            if !lay.slots.is_empty() {
                let mut pos = q + 60;
                for _ in 0..lay.slots.len() {
                    pos += 8;
                    if slice(data, pos, pos + 4) == b"KMTF" {
                        let (np, got) = chain(
                            data,
                            pos,
                            q + linc,
                            &owner,
                            Some(&[*b"KMTF"]),
                            None,
                        )?;
                        model.tracks.extend(got);
                        pos = np;
                    }
                }
                let (np, got) = chain(data, pos, q + linc, &owner, Some(&allowed_lay), None)?;
                model.tracks.extend(got);
                if np != q + linc {
                    model.note(format!(
                        "{}: the layer tracks do not close (version {})",
                        owner, model.version
                    ));
                }
            } else {
                let fixed = if model.version < 1100 || linc >= 64 {
                    layer_fixed(model.version, data, q)?
                } else {
                    28
                };
                let (ok1, got1) = tail_tracks(
                    data,
                    q + fixed,
                    q + linc,
                    &owner,
                    Some(&allowed_lay),
                    &[0],
                )?;
                model.tracks.extend(got1);
                if !ok1 {
                    let (ok2, got2) =
                        tail_tracks(data, q + 28, q + linc, &owner, Some(&allowed_lay), &[])?;
                    model.tracks.extend(got2);
                    if !ok2 {
                        model.note(format!(
                            "{}: the layer tracks do not close (version {})",
                            owner, model.version
                        ));
                    }
                }
            }
            lay.tracks = (n0..model.tracks.len()).collect();
            mat.layers.push(lay);
            q += linc;
        }
        model.mats.push(mat);
        p += inc;
    }
    Ok(())
}

fn geo_tail(model: &mut Model, data: &[u8], g: &mut Geoset, q0: usize, end: usize, lod: bool) -> Result<bool, ()> {
    let mut q = q0;
    let lod_at = q0;
    if lod {
        q += 84;
    }
    if q + 32 > end {
        return Ok(false);
    }
    let bounds_v = rd_f32s(data, q, 7)?;
    let mut bounds = [0f32; 7];
    bounds.copy_from_slice(&bounds_v[..7]);
    let nex = rd_u32(data, q + 28)?;
    let ext_at = q + 32;
    q = ext_at.checked_add((nex as usize) * 28).ok_or(())?;
    if q > end {
        return Ok(false);
    }
    let mut skin: Option<(u32, usize, u8)> = None;
    let mut tang: Option<(u32, usize)> = None;
    while q + 8 <= end && (slice(data, q, q + 4) == b"TANG" || slice(data, q, q + 4) == b"SKIN") {
        let is_tang = slice(data, q, q + 4) == b"TANG";
        let cnt = rd_u32(data, q + 4)?;
        if is_tang {
            tang = Some((cnt, q + 8));
            q = (q + 8)
                .checked_add((cnt as usize).checked_mul(16).ok_or(())?)
                .ok_or(())?;
        } else {
            let mut w: Option<usize> = None;
            for width in [1usize, 2] {
                let nxt = (q + 8)
                    .checked_add((cnt as usize).checked_mul(width).ok_or(())?)
                    .ok_or(())?;
                if nxt + 8 <= end {
                    let t = slice(data, nxt, nxt + 4);
                    if t == b"UVAS" || t == b"TANG" || t == b"SKIN" {
                        w = Some(width);
                        break;
                    }
                }
            }
            let width = match w {
                Some(x) => x,
                None => return Ok(false),
            };
            skin = Some((cnt, q + 8, width as u8));
            q = (q + 8)
                .checked_add((cnt as usize).checked_mul(width).ok_or(())?)
                .ok_or(())?;
        }
    }
    if slice(data, q, q + 4) != b"UVAS" || q + 8 > end {
        return Ok(false);
    }
    let nsets = rd_u32(data, q + 4)?;
    let mut r = q + 8;
    for _ in 0..nsets {
        if r + 8 > end || slice(data, r, r + 4) != b"UVBS" {
            return Ok(false);
        }
        let c2 = rd_u32(data, r + 4)? as usize;
        r = (r + 8)
            .checked_add(c2.checked_mul(8).ok_or(())?)
            .ok_or(())?;
    }
    if r != end {
        return Ok(false);
    }
    g.lod = Some(lod);
    g.lod_at = lod_at;
    g.bounds = Some(bounds);
    g.seq_extents = Some((nex, ext_at));
    g.skin = skin;
    g.tang = tang;
    g.uvas = Some((nsets, q + 8));
    g.tail_at = Some(q);
    let _ = &model;
    Ok(true)
}

fn read_geos(model: &mut Model, data: &[u8], size: usize, off: usize) -> Result<(), ()> {
    let end = off.checked_add(size).ok_or(())?;
    let mut p = off;
    while p + 8 <= end {
        let inc = rd_u32(data, p)? as usize;
        if inc < 12 || p + inc > end {
            model.note(format!("GEOS: a geoset of {} bytes", inc));
            return Ok(());
        }
        let gi = model.geos.len();
        let mut g = Geoset {
            off: p,
            end: p + inc,
            parts: Vec::new(),
            skin: None,
            tang: None,
            uvas: None,
            lod: None,
            lod_at: 0,
            bounds: None,
            seq_extents: None,
            tail_at: None,
            material: None,
            group: None,
            flags: None,
        };
        let mut q = p + 4;
        let mut ok = true;
        for (tag, width) in GEO_PARTS {
            if q + 8 > p + inc || slice(data, q, q + 4) != tag {
                ok = false;
                break;
            }
            let cnt = rd_u32(data, q + 4)?;
            g.parts.push(Part { tag, cnt, off: q + 8 });
            q = (q + 8)
                .checked_add((cnt as usize).checked_mul(width).ok_or(())?)
                .ok_or(())?;
        }
        if !ok || q + 12 > p + inc {
            model.note(format!(
                "GEOS: geoset {} does not parse ({})",
                gi,
                if !ok { "a part is missing" } else { "it ends" }
            ));
            model.geos.push(g);
            p += inc;
            continue;
        }
        g.material = Some(rd_u32(data, q)?);
        g.group = Some(rd_u32(data, q + 4)?);
        g.flags = Some(rd_u32(data, q + 8)?);
        let mut placed = false;
        let lods: [bool; 2] = if model.version >= 900 {
            [true, false]
        } else {
            [false, true]
        };
        for lod in lods {
            if geo_tail(model, data, &mut g, q + 12, p + inc, lod)? {
                placed = true;
                break;
            }
        }
        if !placed {
            model.note(format!(
                "GEOS: geoset {}: the tail (extents, SKIN, UVAS) does not parse",
                gi
            ));
        }
        model.geos.push(g);
        p += inc;
    }
    Ok(())
}

fn read_simple_tracks(model: &mut Model, data: &[u8], size: usize, off: usize, what: &str) -> Result<(), ()> {
    let end = off.checked_add(size).ok_or(())?;
    let mut q = off;
    let min_inc = if what == "TXAN" { 4 } else { 8 };
    while q + 4 <= end {
        let inc = rd_u32(data, q)? as usize;
        if inc < min_inc || q + inc > end {
            model.note(format!("{}: an entry of {} bytes", what, inc));
            return Ok(());
        }
        let n = if what == "GEOA" { model.geoa.len() } else { model.txan_n };
        let owner: Rc<str> = Rc::from(format!("{} {}", what, n));
        if what == "GEOA" {
            if inc < 28 {
                model.note(format!("GEOA: an entry of {} bytes", inc));
                return Ok(());
            }
            let _alpha = rd_f32(data, q + 4)?;
            let geoset = rd_i32(data, q + 24)?;
            let (ok, got) =
                tail_tracks(data, q + 28, q + inc, &owner, Some(&[*b"KGAO", *b"KGAC"]), &[])?;
            model.tracks.extend(got);
            if !ok {
                model.note(format!("{}: the tracks do not close", owner));
            }
            model.geoa.push(GeoAn { geoset });
        } else {
            let (ok, got) =
                tail_tracks(data, q + 4, q + inc, &owner, Some(&[*b"KTAT", *b"KTAR", *b"KTAS"]), &[])?;
            model.tracks.extend(got);
            if !ok {
                model.note(format!("{}: the tracks do not close", owner));
            }
            model.txan_n += 1;
        }
        q += inc;
    }
    Ok(())
}

pub fn read(data: &[u8]) -> Result<Model, ()> {
    let chunks = caminha(data)?;
    let mut version: Option<u32> = None;
    for c in &chunks {
        if c.tag == *b"VERS" && c.size >= 4 {
            version = Some(rd_u32(data, c.off)?);
            break;
        }
    }
    let version = match version {
        Some(v) => v,
        None => return Err(()),
    };
    let mut model = Model {
        version,
        chunks: Vec::new(),
        seqs: Vec::new(),
        glbs: Vec::new(),
        texs: Vec::new(),
        mats: Vec::new(),
        geos: Vec::new(),
        nodes: Vec::new(),
        txan_n: 0,
        geoa: Vec::new(),
        tracks: Vec::new(),
        modl_bounds: None,
        pivots: 0,
        notes: Vec::new(),
    };
    let chunks_copy: Vec<(Tag, usize, usize)> = chunks.iter().map(|c| (c.tag, c.size, c.off)).collect();
    model.chunks = chunks;
    for (tag, size, off) in chunks_copy {
        match &tag {
            b"MODL" => {
                if size >= 372 {
                    let v = rd_f32s(data, off + 340, 7)?;
                    let mut b = [0f32; 7];
                    b.copy_from_slice(&v[..7]);
                    model.modl_bounds = Some(b);
                }
            }
            b"SEQS" => {
                for i in 0..(size / 132) {
                    let p = off + i * 132;
                    let name = cstr(slice(data, p, p + 80));
                    let start = rd_u32(data, p + 80)?;
                    let end = rd_u32(data, p + 84)?;
                    let bounds_v = rd_f32s(data, p + 104, 7)?;
                    let mut bounds = [0f32; 7];
                    bounds.copy_from_slice(&bounds_v[..7]);
                    model.seqs.push(Seq { name, start, end, bounds });
                }
                if size % 132 != 0 {
                    model.note(format!("SEQS: {} bytes left over", size % 132));
                }
            }
            b"GLBS" => {
                let n = size / 4;
                let mut glbs = Vec::with_capacity(n);
                for i in 0..n {
                    glbs.push(rd_u32(data, off + i * 4)?);
                }
                model.glbs = glbs;
            }
            b"TEXS" => {
                for i in 0..(size / 268) {
                    let p = off + i * 268;
                    let replaceable = rd_u32(data, p)?;
                    let path = cstr(slice(data, p + 4, p + 264));
                    let flags = rd_u32(data, p + 264)?;
                    model.texs.push(Tex { replaceable, path, flags });
                }
            }
            b"MTLS" => read_mtls(&mut model, data, size, off)?,
            b"GEOS" => read_geos(&mut model, data, size, off)?,
            b"GEOA" => read_simple_tracks(&mut model, data, size, off, "GEOA")?,
            b"TXAN" => read_simple_tracks(&mut model, data, size, off, "TXAN")?,
            b"CAMS" => read_cams(&mut model, data, size, off)?,
            _ if is_node_bone(&tag) || is_node_after(&tag) => {
                read_nodes(&mut model, data, tag, size, off)?
            }
            b"PIVT" => model.pivots = size / 12,
            b"BPOS" => {
                if size >= 4 {
                    let _ = rd_u32(data, off)?;
                }
            }
            _ => {}
        }
    }
    Ok(model)
}
