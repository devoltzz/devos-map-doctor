// The text rules of single_player.py over the WTF-8 of the Python string in Rust.
pub fn decode_wtf8(bytes: &[u8]) -> Vec<u32> {
    let mut out = Vec::with_capacity(bytes.len());
    let mut i = 0;
    let n = bytes.len();
    while i < n {
        let b = bytes[i];
        if b < 0x80 {
            out.push(b as u32);
            i += 1;
        } else if b & 0xE0 == 0xC0 && i + 1 < n {
            let cp = (((b & 0x1F) as u32) << 6) | ((bytes[i + 1] & 0x3F) as u32);
            out.push(cp);
            i += 2;
        } else if b & 0xF0 == 0xE0 && i + 2 < n {
            let cp = (((b & 0x0F) as u32) << 12)
                | (((bytes[i + 1] & 0x3F) as u32) << 6)
                | ((bytes[i + 2] & 0x3F) as u32);
            out.push(cp);
            i += 3;
        } else if b & 0xF8 == 0xF0 && i + 3 < n {
            let cp = (((b & 0x07) as u32) << 18)
                | (((bytes[i + 1] & 0x3F) as u32) << 12)
                | (((bytes[i + 2] & 0x3F) as u32) << 6)
                | ((bytes[i + 3] & 0x3F) as u32);
            out.push(cp);
            i += 4;
        } else {
            out.push(b as u32);
            i += 1;
        }
    }
    out
}

pub fn is_ws(cp: u32) -> bool {
    match cp {
        0x1C..=0x1F => true,
        _ => char::from_u32(cp).map_or(false, |c| c.is_whitespace()),
    }
}

pub fn is_word(cp: u32) -> bool {
    match cp {
        0x30..=0x39 | 0x41..=0x5A | 0x61..=0x7A | 0x5F => true,
        0..=0x7F => false,
        _ => char::from_u32(cp).map_or(false, |c| c.is_alphanumeric()),
    }
}

fn fold(cp: u32) -> u32 {
    match cp {
        0x130 | 0x131 => b'i' as u32,
        0x17F => b's' as u32,
        0x212A => b'k' as u32,
        0x41..=0x5A => cp + 32,
        0..=0x7F => cp,
        _ => match char::from_u32(cp) {
            Some(c) => {
                let mut it = c.to_lowercase();
                let lo = it.next().map(|x| x as u32).unwrap_or(cp);
                if it.next().is_some() {
                    cp
                } else {
                    lo
                }
            }
            None => cp,
        },
    }
}

fn match_ci(chars: &[u32], pos: usize, pat: &str) -> bool {
    let p = pat.as_bytes();
    if pos + p.len() > chars.len() {
        return false;
    }
    for (k, &b) in p.iter().enumerate() {
        let want = if b.is_ascii_uppercase() { b + 32 } else { b };
        if fold(chars[pos + k]) != want as u32 {
            return false;
        }
    }
    true
}

fn match_cps(chars: &[u32], pos: usize, pat: &[u32]) -> bool {
    if pos + pat.len() > chars.len() {
        return false;
    }
    chars[pos..pos + pat.len()] == *pat
}

fn word_boundary(chars: &[u32], pos: usize) -> bool {
    let before = pos > 0 && is_word(chars[pos - 1]);
    let after = pos < chars.len() && is_word(chars[pos]);
    before != after
}

pub fn rx_trigstr(bytes: &[u8]) -> Result<Option<i64>, ()> {
    if !bytes.starts_with(b"TRIGSTR_") {
        return Ok(None);
    }
    let chars = decode_wtf8(&bytes[8..]);
    let body = if chars.last() == Some(&0x0A) { &chars[..chars.len() - 1] } else { &chars[..] };
    if body.is_empty() {
        return Ok(None);
    }
    let mut v: u64 = 0;
    for &cp in body {
        if (b'0' as u32..=b'9' as u32).contains(&cp) {
            v = match v.checked_mul(10).and_then(|x| x.checked_add((cp - b'0' as u32) as u64)) {
                Some(x) => x,
                None => return Err(()),
            };
        } else if cp >= 0x80 {
            if char::from_u32(cp).map_or(false, |c| c.is_numeric()) {
                return Err(());
            }
            return Ok(None);
        } else {
            return Ok(None);
        }
    }
    if v > i64::MAX as u64 {
        return Err(());
    }
    Ok(Some(v as i64))
}

pub fn rx_save_name(bytes: &[u8]) -> bool {
    let c = decode_wtf8(bytes);
    for i in 0..c.len() {
        if match_ci(&c, i, "save") || match_ci(&c, i, "saving") {
            return true;
        }
        if match_ci(&c, i, "load") {
            let un = i >= 2 && fold(c[i - 2]) == b'u' as u32 && fold(c[i - 1]) == b'n' as u32;
            if !un {
                return true;
            }
        }
    }
    false
}

const CJK_SAVE: &[&[u32]] = &[
    &[0x5B58, 0x6863],
    &[0x5132, 0x5B58],
    &[0xC138, 0xC774, 0xBE0C],
    &[0xC800, 0xC7A5],
];

pub fn rx_save_text(bytes: &[u8]) -> bool {
    let c = decode_wtf8(bytes);
    let n = c.len();
    for i in 0..n {
        if word_boundary(&c, i) {
            if match_ci(&c, i, "save") && word_boundary(&c, i + 4) {
                return true;
            }
            if match_ci(&c, i, "saving") && word_boundary(&c, i + 6) {
                return true;
            }
            if match_ci(&c, i, "load") && word_boundary(&c, i + 4) {
                return true;
            }
        }
        for pat in CJK_SAVE {
            if match_cps(&c, i, pat) {
                return true;
            }
        }
    }
    false
}

const CJK_SINGLE: &[&[u32]] = &[
    &[0xC2F1, 0xAE00],
    &[0x5355, 0x673A],
    &[0x55AE, 0x6A5F],
    &[0x5355, 0x4EBA],
];

fn single_player_at(c: &[u32], i: usize) -> bool {
    if !match_ci(c, i, "single") {
        return false;
    }
    let mut j = i + 6;
    while j < c.len() && (is_ws(c[j]) || c[j] == b'_' as u32 || c[j] == b'-' as u32) {
        j += 1;
    }
    match_ci(c, j, "player")
}

pub fn rx_single(bytes: &[u8]) -> bool {
    let c = decode_wtf8(bytes);
    let n = c.len();
    for i in 0..n {
        if single_player_at(&c, i) || match_ci(&c, i, "offline") {
            return true;
        }
        if word_boundary(&c, i) && match_ci(&c, i, "sp") && word_boundary(&c, i + 2) {
            return true;
        }
        if word_boundary(&c, i) && match_ci(&c, i, "lan") && word_boundary(&c, i + 3) {
            return true;
        }
        for pat in CJK_SINGLE {
            if match_cps(&c, i, pat) {
                return true;
            }
        }
    }
    false
}

fn any_ci(c: &[u32], pos: usize, alts: &[&str]) -> bool {
    alts.iter().any(|a| match_ci(c, pos, a))
}

fn match_single_or_offline(c: &[u32], i: usize) -> bool {
    single_player_at(c, i) || match_ci(c, i, "offline")
}

fn battle_net_at(c: &[u32], pos: usize) -> bool {
    if !match_ci(c, pos, "battle") {
        return false;
    }
    if pos + 6 < c.len() && c[pos + 6] == b'.' as u32 {
        match_ci(c, pos + 7, "net")
    } else {
        match_ci(c, pos + 6, "net")
    }
}

fn play_target_at(c: &[u32], pos: usize) -> bool {
    if match_ci(c, pos, "in") {
        if pos + 2 < c.len() && c[pos + 2] == b' ' as u32 {
            let p = pos + 3;
            return match_ci(c, p, "lan") || match_ci(c, p, "multiplayer") || battle_net_at(c, p);
        }
    }
    if match_ci(c, pos, "on") {
        if pos + 2 < c.len() && c[pos + 2] == b' ' as u32 {
            let p = pos + 3;
            return match_ci(c, p, "lan") || match_ci(c, p, "multiplayer") || battle_net_at(c, p);
        }
    }
    if match_ci(c, pos, "with") {
        if pos + 4 < c.len() && c[pos + 4] == b' ' as u32 {
            let p = pos + 5;
            return match_ci(c, p, "lan") || match_ci(c, p, "multiplayer") || battle_net_at(c, p);
        }
    }
    false
}

pub fn rx_lock_message(bytes: &[u8]) -> bool {
    let c = decode_wtf8(bytes);
    let n = c.len();
    for i in 0..n {
        let mut plen = 0usize;
        for p in ["cannot", "can't", "can not", "not", "only"] {
            if match_ci(&c, i, p) {
                plen = p.len();
                break;
            }
        }
        if plen > 0 {
            let end = i + plen;
            if word_boundary(&c, end) {
                let maxj = (end + 40).min(n);
                let mut j = end;
                loop {
                    if match_single_or_offline(&c, j) {
                        return true;
                    }
                    if j >= maxj {
                        break;
                    }
                    if c[j] == b'.' as u32 || c[j] == b'!' as u32 {
                        break;
                    }
                    j += 1;
                }
            }
        }
    }
    for i in 0..n {
        if !match_ci(&c, i, "single") {
            continue;
        }
        let mut j = i + 6;
        while j < n && (is_ws(c[j]) || c[j] == b'_' as u32 || c[j] == b'-' as u32) {
            j += 1;
        }
        if !match_ci(&c, j, "player") {
            continue;
        }
        let endp = j + 6;
        if !word_boundary(&c, endp) {
            continue;
        }
        let maxj = (endp + 20).min(n);
        let mut k = endp;
        loop {
            if word_boundary(&c, k)
                && any_ci(&c, k, &["not allowed", "forbidden", "detected", "not supported"])
            {
                return true;
            }
            if k >= maxj {
                break;
            }
            if c[k] == b'.' as u32 || c[k] == b'!' as u32 {
                break;
            }
            k += 1;
        }
    }
    for i in 0..n {
        if !word_boundary(&c, i) || !match_ci(&c, i, "play") {
            continue;
        }
        let p = i + 4;
        if p < n && c[p] == b' ' as u32 {
            if play_target_at(&c, p + 1) {
                return true;
            }
            if match_ci(&c, p + 1, "it") && p + 3 < n && c[p + 3] == b' ' as u32 && play_target_at(&c, p + 4) {
                return true;
            }
        }
    }
    false
}

const CHEAT_WORDS: &[&str] = &[
    "whosyourdaddy",
    "greedisgood",
    "keysersoze",
    "leafittome",
    "thereisnospoon",
    "iseedeadpeople",
    "pointbreak",
    "warpten",
    "iocainepowder",
    "strengthandhonor",
    "thedudeabides",
    "synergy",
    "sharpandshiny",
    "allyourbasearebelongtous",
    "somebodysetupusthebomb",
    "itvexesme",
    "motherland",
    "riseandshine",
    "lightsout",
    "daylightsavings",
    "tenthleveltaurenchieftain",
    "whoisjohngalt",
];

pub fn rx_cheat_code(bytes: &[u8]) -> bool {
    let c = decode_wtf8(bytes);
    let n = c.len();
    for i in 0..n {
        for w in CHEAT_WORDS {
            if match_ci(&c, i, w) {
                return true;
            }
        }
        if word_boundary(&c, i) && match_ci(&c, i, "cheat") {
            return true;
        }
        if match_cps(&c, i, &[0x4F5C, 0x5F0A]) || match_cps(&c, i, &[0xCE58, 0xD2B8]) {
            return true;
        }
    }
    false
}

pub fn starts_exec_lua(bytes: &[u8]) -> bool {
    let c = decode_wtf8(bytes);
    let mut a = 0;
    let mut b = c.len();
    while a < b && is_ws(c[a]) {
        a += 1;
    }
    while b > a && is_ws(c[b - 1]) {
        b -= 1;
    }
    let s = &c[a..b];
    if s.len() < 8 {
        return false;
    }
    s[..8].iter().zip(b"exec-lua").all(|(&cp, &want)| fold(cp) == want as u32)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn t(s: &str) -> Vec<u8> {
        s.as_bytes().to_vec()
    }

    #[test]
    fn trigstr() {
        assert_eq!(rx_trigstr(b"TRIGSTR_12"), Ok(Some(12)));
        assert_eq!(rx_trigstr(b"TRIGSTR_0012"), Ok(Some(12)));
        assert_eq!(rx_trigstr(b"TRIGSTR_12\n"), Ok(Some(12)));
        assert_eq!(rx_trigstr(b"TRIGSTR_"), Ok(None));
        assert_eq!(rx_trigstr(b"TRIGSTR_12x"), Ok(None));
        assert_eq!(rx_trigstr(b"xTRIGSTR_12"), Ok(None));
        assert!(rx_trigstr("TRIGSTR_١".as_bytes()).is_err());
    }

    #[test]
    fn save_name() {
        for s in ["save", "SaveData", "saving", "udg_load", "LoadX", "reload", "download", "SAVING",
                  "upload", "un_load", "un-loaded"] {
            assert!(rx_save_name(s.as_bytes()), "{}", s);
        }
        for s in ["unload", "UNLOAD", "Unload", "x", "sav", "unloadx"] {
            assert!(!rx_save_name(s.as_bytes()), "{}", s);
        }
    }

    #[test]
    fn save_text() {
        for s in ["save", "Save", "saving", "load", "Load", "存档", "儲存", "세이브", "저장", "a save b"] {
            assert!(rx_save_text(s.as_bytes()), "{}", s);
        }
        for s in ["saved", "unsave", "saving_", "_load", "unload", "loader", "saver"] {
            assert!(!rx_save_text(s.as_bytes()), "{}", s);
        }
    }

    #[test]
    fn single() {
        for s in [
            "single player", "Single  Player", "single-player", "single_player", "offline", "offline2", "SP", "sp",
            "LAN", "lan", "싱글", "单机", "單機", "单人", "x singleplayer y",
        ] {
            assert!(rx_single(s.as_bytes()), "{}", s);
        }
        for s in ["single", "ASP", "plane", "player single", "xLAN"] {
            assert!(!rx_single(s.as_bytes()), "{}", s);
        }
    }

    #[test]
    fn lock_message() {
        for s in [
            "You cannot play in single player!",
            "cannot singleplayer",
            "This map is not for single player",
            "Only offline",
            "single player not allowed",
            "Cannot play in single player mode",
            "single-player is not supported",
            "play in lan",
            "play it on battlenet",
            "Play with battle.net",
            "PLAY ON MULTIPLAYER",
        ] {
            assert!(rx_lock_message(s.as_bytes()), "{}", s);
        }
        for s in [
            "single player mode",
            "cannot do it. single player",
            "single player is allowed",
            "play in the lan",
            "player",
        ] {
            assert!(!rx_lock_message(s.as_bytes()), "{}", s);
        }
    }

    #[test]
    fn cheat_code() {
        for s in ["whosyourdaddy", "Cheat", "cheater", "cheatx", "WHOSYOURDADDY detected", "作弊", "치트", " blah cheat"] {
            assert!(rx_cheat_code(s.as_bytes()), "{}", s);
        }
        for s in ["xcheat", "not a code", "seedyour"] {
            assert!(!rx_cheat_code(s.as_bytes()), "{}", s);
        }
    }

    #[test]
    fn exec_lua() {
        assert!(starts_exec_lua(t(" exec-lua:abc").as_slice()));
        assert!(starts_exec_lua(t("EXEC-LUA").as_slice()));
        assert!(starts_exec_lua(t("\n exec-lua ").as_slice()));
        assert!(!starts_exec_lua(t("exec-lu").as_slice()));
        assert!(!starts_exec_lua(t("İxec-lua").as_slice()));
    }

    #[test]
    fn wtf8_roundtrip() {
        assert_eq!(decode_wtf8(&[0xED, 0xB2, 0x80]), vec![0xDC80]);
        assert!(is_word(b'a' as u32));
        assert!(is_ws(0x1C));
    }
}
