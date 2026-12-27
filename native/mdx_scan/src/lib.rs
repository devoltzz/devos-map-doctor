// The C ABI of the MDX scan in Rust, one model per call: the issue scan and the full sanity, lint and camera check.
pub mod mdx;
pub mod sanity;
pub mod util;

use sanity::Issue;
use util::push_json_str;

pub const VERSAO: u32 = 1;

#[no_mangle]
pub extern "C" fn mdx_scan_versao() -> u32 {
    VERSAO
}

fn issues_json(issues: &[Issue]) -> String {
    let mut s = String::from("[");
    for (i, it) in issues.iter().enumerate() {
        if i > 0 {
            s.push(',');
        }
        s.push_str("{\"code\":");
        push_json_str(&mut s, &it.code);
        s.push_str(",\"level\":");
        push_json_str(&mut s, &it.level);
        s.push_str(",\"text\":");
        push_json_str(&mut s, &it.text);
        s.push_str(&format!(",\"count\":{}", it.count));
        s.push_str(",\"examples\":[");
        for (k, e) in it.examples.iter().enumerate() {
            if k > 0 {
                s.push(',');
            }
            push_json_str(&mut s, e);
        }
        s.push_str("]}");
    }
    s.push(']');
    s
}

#[no_mangle]
pub unsafe extern "C" fn mdx_scan_model(
    data: *const u8,
    len: usize,
    game: i32,
    out: *mut *mut u8,
    out_len: *mut usize,
) -> i32 {
    if out.is_null() || out_len.is_null() || (data.is_null() && len != 0) {
        return 2;
    }
    *out = std::ptr::null_mut();
    *out_len = 0;
    let d: &[u8] = if len == 0 { &[] } else { std::slice::from_raw_parts(data, len) };
    let r = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| sanity::scan(d, game != 0)));
    match r {
        Ok(Ok(issues)) => {
            let json = issues_json(&issues);
            let boxed = json.into_bytes().into_boxed_slice();
            let n = boxed.len();
            let p = Box::into_raw(boxed) as *mut u8;
            *out = p;
            *out_len = n;
            0
        }
        Ok(Err(())) => 1,
        Err(_) => 1,
    }
}

fn full_json(cam: bool, issues: &[Issue]) -> String {
    let mut s = String::from("{\"camera\":");
    s.push_str(if cam { "true" } else { "false" });
    s.push_str(",\"issues\":");
    s.push_str(&issues_json(issues));
    s.push('}');
    s
}

#[no_mangle]
pub unsafe extern "C" fn mdx_scan_full(
    data: *const u8,
    len: usize,
    game: i32,
    do_sanity: i32,
    out: *mut *mut u8,
    out_len: *mut usize,
) -> i32 {
    if out.is_null() || out_len.is_null() || (data.is_null() && len != 0) {
        return 2;
    }
    *out = std::ptr::null_mut();
    *out_len = 0;
    let d: &[u8] = if len == 0 { &[] } else { std::slice::from_raw_parts(data, len) };
    let r = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| {
        sanity::full(d, game != 0, do_sanity != 0)
    }));
    match r {
        Ok(Ok((cam, issues))) => {
            let json = full_json(cam, &issues);
            let boxed = json.into_bytes().into_boxed_slice();
            let n = boxed.len();
            let p = Box::into_raw(boxed) as *mut u8;
            *out = p;
            *out_len = n;
            0
        }
        Ok(Err(())) => 1,
        Err(_) => 1,
    }
}

#[no_mangle]
pub unsafe extern "C" fn mdx_scan_free(ptr: *mut u8, len: usize) {
    if !ptr.is_null() {
        let _ = Box::from_raw(std::ptr::slice_from_raw_parts_mut(ptr, len));
    }
}

#[cfg(test)]
mod testes {
    use super::*;

    fn chunk(tag: &[u8; 4], body: &[u8]) -> Vec<u8> {
        let mut v = Vec::with_capacity(8 + body.len());
        v.extend_from_slice(tag);
        v.extend_from_slice(&(body.len() as u32).to_le_bytes());
        v.extend_from_slice(body);
        v
    }

    fn minimal(version: u32, extra: &[u8]) -> Vec<u8> {
        let mut out = b"MDLX".to_vec();
        out.extend(chunk(b"VERS", &version.to_le_bytes()));
        out.extend(chunk(b"MODL", &[0u8; 372]));
        out.extend_from_slice(extra);
        out
    }

    fn geos_uv_nan() -> Vec<u8> {
        let mut g = Vec::new();
        g.extend_from_slice(b"VRTX");
        g.extend_from_slice(&1u32.to_le_bytes());
        g.extend_from_slice(&[0u8; 12]);
        g.extend_from_slice(b"NRMS");
        g.extend_from_slice(&1u32.to_le_bytes());
        g.extend_from_slice(&[0u8; 12]);
        g.extend_from_slice(b"PTYP");
        g.extend_from_slice(&1u32.to_le_bytes());
        g.extend_from_slice(&4u32.to_le_bytes());
        g.extend_from_slice(b"PCNT");
        g.extend_from_slice(&1u32.to_le_bytes());
        g.extend_from_slice(&3u32.to_le_bytes());
        g.extend_from_slice(b"PVTX");
        g.extend_from_slice(&3u32.to_le_bytes());
        g.extend_from_slice(&[0u8; 6]);
        g.extend_from_slice(b"GNDX");
        g.extend_from_slice(&1u32.to_le_bytes());
        g.push(0);
        g.extend_from_slice(b"MTGC");
        g.extend_from_slice(&1u32.to_le_bytes());
        g.extend_from_slice(&1u32.to_le_bytes());
        g.extend_from_slice(b"MATS");
        g.extend_from_slice(&1u32.to_le_bytes());
        g.extend_from_slice(&0u32.to_le_bytes());
        g.extend_from_slice(&0u32.to_le_bytes());
        g.extend_from_slice(&0u32.to_le_bytes());
        g.extend_from_slice(&0u32.to_le_bytes());
        g.extend_from_slice(&[0u8; 28]);
        g.extend_from_slice(&0u32.to_le_bytes());
        g.extend_from_slice(b"UVAS");
        g.extend_from_slice(&1u32.to_le_bytes());
        g.extend_from_slice(b"UVBS");
        g.extend_from_slice(&1u32.to_le_bytes());
        g.extend_from_slice(&f32::NAN.to_le_bytes());
        g.extend_from_slice(&0f32.to_le_bytes());
        let mut payload = (g.len() as u32 + 4).to_le_bytes().to_vec();
        payload.extend_from_slice(&g);
        chunk(b"GEOS", &payload)
    }

    fn bone_track_nan() -> Vec<u8> {
        let mut trk = Vec::new();
        trk.extend_from_slice(b"KGTR");
        trk.extend_from_slice(&1u32.to_le_bytes());
        trk.extend_from_slice(&0u32.to_le_bytes());
        trk.extend_from_slice(&(-1i32).to_le_bytes());
        trk.extend_from_slice(&0i32.to_le_bytes());
        trk.extend_from_slice(&f32::NAN.to_le_bytes());
        trk.extend_from_slice(&0f32.to_le_bytes());
        trk.extend_from_slice(&0f32.to_le_bytes());
        let mut nb = Vec::new();
        nb.extend_from_slice(&((96 + trk.len()) as u32).to_le_bytes());
        nb.extend_from_slice(&[0u8; 80]);
        nb.extend_from_slice(&0u32.to_le_bytes());
        nb.extend_from_slice(&0xffff_ffffu32.to_le_bytes());
        nb.extend_from_slice(&0x100u32.to_le_bytes());
        nb.extend_from_slice(&trk);
        nb.extend_from_slice(&(-1i32).to_le_bytes());
        nb.extend_from_slice(&(-1i32).to_le_bytes());
        chunk(b"BONE", &nb)
    }

    #[test]
    fn minimal_model_has_no_issue() {
        let issues = sanity::scan(&minimal(800, &[]), false).unwrap();
        assert!(issues.is_empty(), "{} issues", issues.len());
    }

    #[test]
    fn bad_magic_falls_back() {
        assert!(sanity::scan(b"NOPE1234", false).is_err());
    }

    #[test]
    fn classic_version_is_reported() {
        let issues = sanity::scan(&minimal(900, &[]), true).unwrap();
        assert_eq!(issues.len(), 1);
        assert_eq!(issues[0].code, "mdx_version_classic");
        assert_eq!(issues[0].level, "warning");
    }

    #[test]
    fn texture_path_uv_and_track_nan() {
        let mut tex = Vec::new();
        tex.extend_from_slice(&0u32.to_le_bytes());
        tex.extend_from_slice(b"x.md");
        tex.extend_from_slice(&[0u8; 256]);
        tex.extend_from_slice(&0u32.to_le_bytes());
        let mut linc = Vec::new();
        linc.extend_from_slice(&28u32.to_le_bytes());
        linc.extend_from_slice(&0u32.to_le_bytes());
        linc.extend_from_slice(&0u32.to_le_bytes());
        linc.extend_from_slice(&0u32.to_le_bytes());
        linc.extend_from_slice(&(-1i32).to_le_bytes());
        linc.extend_from_slice(&0u32.to_le_bytes());
        linc.extend_from_slice(&1f32.to_le_bytes());
        let mut mat = Vec::new();
        mat.extend_from_slice(&48u32.to_le_bytes());
        mat.extend_from_slice(&0u32.to_le_bytes());
        mat.extend_from_slice(&0u32.to_le_bytes());
        mat.extend_from_slice(b"LAYS");
        mat.extend_from_slice(&1u32.to_le_bytes());
        mat.extend_from_slice(&linc);
        let mut model = minimal(800, &[]);
        model.extend(chunk(b"TEXS", &tex));
        model.extend(chunk(b"MTLS", &mat));
        model.extend(chunk(b"PIVT", &[0u8; 12]));
        model.extend(geos_uv_nan());
        model.extend(bone_track_nan());
        let issues = sanity::scan(&model, false).unwrap();
        let codes: Vec<&str> = issues.iter().map(|i| i.code.as_str()).collect();
        assert_eq!(codes, vec!["mdx_texture_path", "mdx_track_nan", "mdx_uv_nan"]);
        assert_eq!(issues[0].examples[0], "texture 0 \"x.md\"");
        assert_eq!(issues[1].count, 1);
        assert_eq!(issues[2].count, 1);
    }

    #[test]
    fn splitext_like_python() {
        assert_eq!(util::splitext_ext("a/b.blp"), ".blp");
        assert_eq!(util::splitext_ext("a.b/c"), "");
        assert_eq!(util::splitext_ext(".blp"), "");
        assert_eq!(util::splitext_ext("a.blp.old"), ".old");
    }

    #[test]
    fn full_clean_camera_and_fallbacks() {
        let clean = minimal(800, &[]);
        let (cam, issues) = sanity::full(&clean, false, true).unwrap();
        assert!(!cam);
        assert!(issues.is_empty());
        let mut walk = minimal(800, &[]);
        walk.extend(chunk(b"CAMS", &[]));
        let (cam2, issues2) = sanity::full(&walk, false, true).unwrap();
        assert!(cam2);
        assert!(issues2.is_empty());
        let (cam3, _issues3) = sanity::full(&minimal(900, &[0u8; 0]), false, false).unwrap();
        assert!(!cam3);
        assert!(sanity::full(b"MDLXNOPE", false, true).is_err());
        assert!(sanity::full(&clean, false, false).is_ok());
        let mut broken = minimal(800, &[]);
        broken.extend_from_slice(b"BONE\xff\xff\xff\xff");
        assert!(sanity::full(&broken, false, true).is_err());
        let mut geo = Vec::new();
        geo.extend_from_slice(b"VRTX");
        geo.extend_from_slice(&1u32.to_le_bytes());
        geo.extend_from_slice(&[0u8; 12]);
        geo.extend_from_slice(b"NRMS");
        geo.extend_from_slice(&1u32.to_le_bytes());
        geo.extend_from_slice(&[0u8; 12]);
        geo.extend_from_slice(b"PTYP");
        geo.extend_from_slice(&1u32.to_le_bytes());
        geo.extend_from_slice(&4u32.to_le_bytes());
        geo.extend_from_slice(b"PCNT");
        geo.extend_from_slice(&1u32.to_le_bytes());
        geo.extend_from_slice(&3u32.to_le_bytes());
        geo.extend_from_slice(b"PVTX");
        geo.extend_from_slice(&3u32.to_le_bytes());
        geo.extend_from_slice(&[0u8; 6]);
        geo.extend_from_slice(b"GNDX");
        geo.extend_from_slice(&1u32.to_le_bytes());
        geo.push(0);
        geo.extend_from_slice(b"MTGC");
        geo.extend_from_slice(&256u32.to_le_bytes());
        geo.extend_from_slice(&[0u8; 256 * 4]);
        geo.extend_from_slice(b"MATS");
        geo.extend_from_slice(&1u32.to_le_bytes());
        geo.extend_from_slice(&0u32.to_le_bytes());
        geo.extend_from_slice(&0u32.to_le_bytes());
        geo.extend_from_slice(&0u32.to_le_bytes());
        geo.extend_from_slice(&0u32.to_le_bytes());
        geo.extend_from_slice(&[0u8; 28 + 4]);
        geo.extend_from_slice(b"UVAS");
        geo.extend_from_slice(&1u32.to_le_bytes());
        geo.extend_from_slice(b"UVBS");
        geo.extend_from_slice(&1u32.to_le_bytes());
        geo.extend_from_slice(&[0u8; 8]);
        let mut payload = (geo.len() as u32 + 4).to_le_bytes().to_vec();
        payload.extend_from_slice(&geo);
        let mut model = minimal(800, &[]);
        model.extend(chunk(b"GEOS", &payload));
        assert!(sanity::full(&model, false, true).is_err());
        let groups = sanity::group_stats(&model, &mdx::read(&model).unwrap()).unwrap();
        assert_eq!(groups, vec![256]);
        let clean_groups = sanity::group_stats(&minimal(800, &[]), &mdx::read(&minimal(800, &[])).unwrap()).unwrap();
        assert!(clean_groups.is_empty());
    }
}
