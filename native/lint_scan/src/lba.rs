// The local_branch_audit script scan in Rust, the same findings as the Python.
use crate::util::{ascii_lower, contains_sub, is_word, is_ws, trim_ws};
use std::collections::{HashMap, HashSet};
use std::rc::Rc;

const FONTES_LOCAIS: &[&[u8]] = &[
    b"GetLocalPlayer",
    b"__so_local",
    b"BlzGetLocalClientWidth",
    b"BlzGetLocalClientHeight",
    b"GetLocalizedString",
    b"GetLocalizedHotkey",
    b"BlzGetMouseFocusUnit",
    b"BlzIsLocalClientActive",
    b"BlzGetLocale",
];

const NAO_CHAMADA: &[&str] = &[
    "if", "elseif", "while", "for", "return", "and", "or", "not", "function", "local", "end", "then", "do", "until",
    "repeat", "takes", "returns", "call", "set", "loop", "exitwhen", "else",
];

const ORDEM: &[&str] = &["callback", "handle", "motor", "chave-local", "quadro-busca"];

fn mascara(text: &[u8], lua: bool) -> Result<Vec<u8>, ()> {
    let n = text.len();
    let mut out = Vec::with_capacity(n);
    let mut i = 0usize;
    while i < n {
        let c = text[i];
        if c == b'"' || c == b'\'' {
            let quote = c;
            let mut j = i + 1;
            let mut ok = false;
            let mut has_nl = false;
            while j < n {
                let d = text[j];
                if d == b'\n' {
                    break;
                }
                if d == b'\\' {
                    if j + 1 >= n {
                        break;
                    }
                    if text[j + 1] == b'\n' {
                        has_nl = true;
                    }
                    j += 2;
                    continue;
                }
                if d == quote {
                    ok = true;
                    j += 1;
                    break;
                }
                j += 1;
            }
            if ok {
                if has_nl {
                    return Err(());
                }
                out.push(quote);
                out.push(quote);
                i = j;
                continue;
            }
        }
        if lua {
            if i + 1 < n && c == b'-' && text[i + 1] == b'-' {
                let mut handled = false;
                if i + 2 < n && text[i + 2] == b'[' {
                    let mut p = i + 3;
                    let mut eq = 0usize;
                    while p < n && text[p] == b'=' {
                        eq += 1;
                        p += 1;
                    }
                    if p < n && text[p] == b'[' {
                        let mut q = p + 1;
                        let mut found = None;
                        while q + eq + 2 <= n {
                            if text[q] == b']' {
                                let mut same = true;
                                for t in 0..eq {
                                    if text[q + 1 + t] != b'=' {
                                        same = false;
                                        break;
                                    }
                                }
                                if same && text[q + 1 + eq] == b']' {
                                    found = Some(q + eq + 2);
                                    break;
                                }
                            }
                            q += 1;
                        }
                        if let Some(end) = found {
                            out.push(b' ');
                            for &b in &text[i..end] {
                                if b == b'\n' {
                                    out.push(b'\n');
                                }
                            }
                            i = end;
                            handled = true;
                        }
                    }
                }
                if handled {
                    continue;
                }
                let mut j = i + 2;
                while j < n && text[j] != b'\n' {
                    j += 1;
                }
                out.push(b' ');
                i = j;
                continue;
            }
        } else {
            if i + 1 < n && c == b'/' && text[i + 1] == b'/' {
                let mut j = i + 2;
                while j < n && text[j] != b'\n' {
                    j += 1;
                }
                out.push(b' ');
                i = j;
                continue;
            }
            if i + 1 < n && c == b'/' && text[i + 1] == b'*' {
                let mut j = i + 2;
                let mut end = None;
                while j + 1 < n {
                    if text[j] == b'*' && text[j + 1] == b'/' {
                        end = Some(j + 2);
                        break;
                    }
                    j += 1;
                }
                if let Some(end) = end {
                    out.push(b' ');
                    for &b in &text[i..end] {
                        if b == b'\n' {
                            out.push(b'\n');
                        }
                    }
                    i = end;
                    continue;
                }
            }
        }
        out.push(c);
        i += 1;
    }
    if out.iter().any(|&b| b >= 128) {
        return Err(());
    }
    Ok(out)
}

fn boundary_before(s: &[u8], i: usize) -> bool {
    i == 0 || !is_word(s[i - 1])
}

fn boundary_after(s: &[u8], end: usize) -> bool {
    end >= s.len() || !is_word(s[end])
}

fn starts_with_word(s: &[u8], i: usize, w: &[u8]) -> Option<usize> {
    if i + w.len() <= s.len() && &s[i..i + w.len()] == w {
        Some(i + w.len())
    } else {
        None
    }
}

fn starts_ci(s: &[u8], w: &[u8]) -> bool {
    s.len() >= w.len() && s[..w.len()].eq_ignore_ascii_case(w)
}

fn skip_ws(s: &[u8], mut i: usize) -> usize {
    while i < s.len() && is_ws(s[i]) {
        i += 1;
    }
    i
}

fn skip_ws_plus(s: &[u8], i: usize) -> Option<usize> {
    let n = skip_ws(s, i);
    if n == i {
        None
    } else {
        Some(n)
    }
}

fn fontes_positions(text: &[u8]) -> Vec<usize> {
    let mut out = Vec::new();
    let n = text.len();
    let mut i = 0usize;
    while i < n {
        if is_word(text[i]) && (i == 0 || !is_word(text[i - 1])) {
            let mut matched = None;
            for alt in FONTES_LOCAIS {
                if let Some(end) = starts_with_word(text, i, alt) {
                    if boundary_after(text, end) {
                        matched = Some(end);
                        break;
                    }
                }
            }
            if let Some(end) = matched {
                out.push(i);
                i = end;
                continue;
            }
        }
        i += 1;
    }
    out
}

fn match_tautologia(t: &[u8], i: usize) -> Option<usize> {
    if !(boundary_before(t, i) && t[i..].starts_with(b"GetLocalPlayer")) {
        return None;
    }
    let n = t.len();
    let mut j = i + 14;
    j = skip_ws(t, j);
    if j >= n || t[j] != b'(' {
        return None;
    }
    j += 1;
    j = skip_ws(t, j);
    if j >= n || t[j] != b')' {
        return None;
    }
    j += 1;
    j = skip_ws(t, j);
    if j + 2 > n || &t[j..j + 2] != b"==" {
        return None;
    }
    j += 2;
    j = skip_ws(t, j);
    if !t[j..].starts_with(b"GetLocalPlayer") {
        return None;
    }
    j += 14;
    j = skip_ws(t, j);
    if j >= n || t[j] != b'(' {
        return None;
    }
    j += 1;
    j = skip_ws(t, j);
    if j >= n || t[j] != b')' {
        return None;
    }
    Some(j + 1)
}

fn tautologia_sub(t: &[u8]) -> Vec<u8> {
    let mut out = Vec::with_capacity(t.len());
    let n = t.len();
    let mut i = 0usize;
    while i < n {
        if t[i] == b'G' {
            if let Some(end) = match_tautologia(t, i) {
                out.extend_from_slice(b" true ");
                i = end;
                continue;
            }
        }
        out.push(t[i]);
        i += 1;
    }
    out
}

fn has_fonte_after_tautologia(t: &[u8]) -> bool {
    if !contains_sub(t, b"GetLocalPlayer")
        && !contains_sub(t, b"__so_local")
        && !contains_sub(t, b"BlzGetLocalClient")
        && !contains_sub(t, b"GetLocalized")
        && !contains_sub(t, b"BlzGetMouseFocusUnit")
        && !contains_sub(t, b"BlzIsLocalClientActive")
        && !contains_sub(t, b"BlzGetLocale")
    {
        return false;
    }
    let sub = tautologia_sub(t);
    !fontes_positions(&sub).is_empty()
}

fn palavras_intersect(t: &[u8], vars: &HashSet<Vec<u8>>) -> bool {
    let n = t.len();
    let mut i = 0usize;
    while i < n {
        if is_word(t[i]) {
            let st = i;
            while i < n && is_word(t[i]) {
                i += 1;
            }
            if vars.contains(&t[st..i]) {
                return true;
            }
        } else {
            i += 1;
        }
    }
    false
}

fn le_local(t: &[u8], line_has_fonte: bool, vars: &HashSet<Vec<u8>>) -> bool {
    if line_has_fonte && has_fonte_after_tautologia(t) {
        return true;
    }
    if !vars.is_empty() && palavras_intersect(t, vars) {
        return true;
    }
    false
}

fn find_calls(line: &[u8]) -> Vec<&[u8]> {
    let mut out = Vec::new();
    let n = line.len();
    let mut i = 0usize;
    while i < n {
        let c = line[i];
        if (c.is_ascii_alphabetic() || c == b'_')
            && (i == 0 || !matches!(line[i - 1], b'A'..=b'Z' | b'a'..=b'z' | b'0'..=b'9' | b'_' | b'.' | b':'))
        {
            let st = i;
            i += 1;
            while i < n && is_word(line[i]) {
                i += 1;
            }
            let name = &line[st..i];
            let j = skip_ws(line, i);
            if j < n && line[j] == b'(' {
                out.push(name);
                i = j + 1;
            }
        } else {
            i += 1;
        }
    }
    out
}

fn find_ref_funcao(line: &[u8]) -> Vec<&[u8]> {
    let mut out = Vec::new();
    let n = line.len();
    let mut i = 0usize;
    while i < n {
        if line[i] == b'f' && boundary_before(line, i) && line[i..].starts_with(b"function") {
            let mut j = i + 8;
            if j < n && is_ws(line[j]) {
                while j < n && is_ws(line[j]) {
                    j += 1;
                }
                if j < n && (line[j].is_ascii_alphabetic() || line[j] == b'_') {
                    let st = j;
                    j += 1;
                    while j < n && is_word(line[j]) {
                        j += 1;
                    }
                    out.push(&line[st..j]);
                    i = j;
                    continue;
                }
            }
        }
        i += 1;
    }
    out
}

fn decode_prev_char_word(s: &[u8], i: usize) -> bool {
    if i == 0 {
        return false;
    }
    let mut start = i - 1;
    while start > 0 && (s[start] & 0xC0) == 0x80 {
        start -= 1;
    }
    match std::str::from_utf8(&s[start..i]) {
        Ok(t) => {
            let c = t.chars().next().unwrap_or('\0');
            c == '_' || c.is_alphanumeric()
        }
        Err(_) => false,
    }
}

fn exec_boundary_before(s: &[u8], i: usize) -> bool {
    if i == 0 {
        return true;
    }
    if s[i - 1] < 128 {
        !is_word(s[i - 1])
    } else {
        !decode_prev_char_word(s, i)
    }
}

fn skip_ws_raw(s: &[u8], mut i: usize) -> usize {
    let n = s.len();
    while i < n {
        if is_ws(s[i]) {
            i += 1;
            continue;
        }
        let b = s[i];
        if b >= 128 {
            let len = if b & 0xE0 == 0xC0 {
                2
            } else if b & 0xF0 == 0xE0 {
                3
            } else if b & 0xF8 == 0xF0 {
                4
            } else {
                1
            };
            if i + len <= n {
                if let Ok(t) = std::str::from_utf8(&s[i..i + len]) {
                    if let Some(c) = t.chars().next() {
                        if c.is_whitespace() {
                            i += len;
                            continue;
                        }
                    }
                }
            }
        }
        break;
    }
    i
}

fn find_exec_literal(line: &[u8]) -> Vec<&[u8]> {
    let mut out = Vec::new();
    let n = line.len();
    let mut i = 0usize;
    while i < n {
        if line[i] == b'E' && exec_boundary_before(line, i) && line[i..].starts_with(b"ExecuteFunc") {
            let mut j = i + 11;
            j = skip_ws_raw(line, j);
            if j < n && line[j] == b'(' {
                j += 1;
                j = skip_ws_raw(line, j);
                if j < n && line[j] == b'"' {
                    j += 1;
                    if j < n && (line[j].is_ascii_alphabetic() || line[j] == b'_') {
                        let st = j;
                        j += 1;
                        while j < n && is_word(line[j]) {
                            j += 1;
                        }
                        if j < n && line[j] == b'"' {
                            out.push(&line[st..j]);
                            i = j + 1;
                            continue;
                        }
                    }
                }
            }
        }
        i += 1;
    }
    out
}

fn roda_callback_search(line: &[u8]) -> bool {
    const EXACT: &[&[u8]] = &[
        b"ForGroup",
        b"ForForce",
        b"ForGroupBJ",
        b"ForForceBJ",
        b"EnumItemsInRect",
        b"EnumDestructablesInRect",
        b"EnumUnitsInRange",
        b"EnumUnitsOfPlayer",
        b"EnumUnitsOfType",
    ];
    let n = line.len();
    let mut i = 0usize;
    while i < n {
        if is_word(line[i]) && (i == 0 || !is_word(line[i - 1])) {
            let st = i;
            while i < n && is_word(line[i]) {
                i += 1;
            }
            let tok = &line[st..i];
            let ok = EXACT.contains(&tok) || tok.starts_with(b"GroupEnum");
            if ok {
                let j = skip_ws(line, i);
                if j < n && line[j] == b'(' {
                    return true;
                }
            }
        } else {
            i += 1;
        }
    }
    false
}

fn nao_chamada(c: &[u8]) -> bool {
    for k in NAO_CHAMADA {
        if k.as_bytes() == c {
            return true;
        }
    }
    match ascii_lower(c) {
        Ok(low) => NAO_CHAMADA.iter().any(|k| k.as_bytes() == low.as_slice()),
        Err(_) => false,
    }
}

fn hash_escrita(c: &[u8]) -> bool {
    c.starts_with(b"Save") || c.starts_with(b"Flush") || c.starts_with(b"RemoveSaved")
}

fn is_ui(c: &str) -> bool {
    let b = c.as_bytes();
    if b.len() >= 3 && &b[..2] == b"Dz" && b[2].is_ascii_uppercase() {
        return true;
    }
    for p in [
        "BlzFrame",
        "BlzGetFrame",
        "BlzGetOriginFrame",
        "BlzCreateFrame",
        "BlzLoadTOC",
        "DisplayText",
        "DisplayTimedText",
        "PanCamera",
        "SetCamera",
        "CameraSet",
        "SetCineFilter",
        "VolumeGroup",
        "PingMinimap",
        "SetTerrainFog",
        "SetTextTag",
    ] {
        if c.starts_with(p) {
            return true;
        }
    }
    matches!(
        c,
        "ClearTextMessages"
            | "ResetToGameCamera"
            | "StopCamera"
            | "SelectUnit"
            | "ClearSelection"
            | "SetTextTagVisibility"
            | "ShowInterface"
            | "EnableUserControl"
            | "EnableUserUI"
            | "TimerDialogDisplay"
            | "MultiboardDisplay"
            | "LeaderboardDisplay"
            | "QuestSetEnabled"
            | "FlashQuestDialogButton"
            | "DisplayCineFilter"
            | "EnableOcclusion"
            | "SetDayNightModels"
            | "SetSkyModel"
            | "SetMusicVolume"
            | "StopMusic"
            | "ClearMapMusic"
            | "EnableWorldFogBoundary"
            | "FogMaskEnable"
            | "FogEnable"
            | "SetUnitVertexColor"
            | "BlzSetSpecialEffectAlpha"
            | "SetUnitAnimation"
            | "PlaySoundBJ"
            | "StartSound"
            | "StopSound"
            | "BlzEnableCursor"
            | "SetTerrainFogEx"
            | "DisplayTimedTextToForce"
            | "DisplayTextToForce"
            | "BlzSetUnitName"
            | "SetUnitName"
    )
}

fn is_suprime(c: &str) -> bool {
    if matches!(c, "EndGame" | "SetUnitVertexColorBJ" | "SetUnitLookAt" | "ResetUnitLookAt") {
        return true;
    }
    c.starts_with("SyncStored")
        || c.starts_with("SetUnitScale")
        || c.starts_with("SetUnitTimeScale")
        || c.starts_with("SetUnitAnimation")
        || c.starts_with("QueueUnitAnimation")
}

fn is_callback(c: &str) -> bool {
    if c.starts_with("GroupEnum") || c.starts_with("TriggerRegister") {
        return true;
    }
    matches!(
        c,
        "TriggerEvaluate"
            | "TriggerExecute"
            | "ConditionalTriggerExecute"
            | "ExecuteFunc"
            | "ForGroup"
            | "ForForce"
            | "ForGroupBJ"
            | "ForForceBJ"
            | "EnumItemsInRect"
            | "EnumDestructablesInRect"
            | "CountPlayersInForceBJ"
            | "Filter"
            | "Condition"
            | "EnumUnitsInRange"
            | "EnumUnitsOfPlayer"
            | "EnumUnitsOfType"
    )
}

fn is_handle(c: &str) -> bool {
    if matches!(
        c,
        "GetUnitLoc"
            | "GetSpellTargetLoc"
            | "GetOrderPointLoc"
            | "GetRectCenter"
            | "GetWorldBounds"
            | "GetRandomLocInRect"
            | "PolarProjectionBJ"
            | "GetCameraTargetPositionLoc"
            | "GetCameraEyePositionLoc"
            | "GetStartLocationLoc"
            | "OffsetLocation"
            | "Location"
            | "Rect"
            | "RectFromLoc"
            | "GetRectFromCircleBJ"
            | "DialogAddButton"
            | "MultiboardGetItem"
            | "MultiboardCreateItem"
            | "GetPlayerUnitTypeCount"
            | "GetPlayerStructureCount"
            | "InitHashtable"
    ) {
        return true;
    }
    for p in [
        "CreateGroup",
        "CreateForce",
        "CreateTimer",
        "CreateTrigger",
        "CreateRegion",
        "CreateRect",
        "CreateMultiboard",
        "CreateLeaderboard",
        "CreateTextTag",
        "CreateTimerDialog",
        "CreateDialog",
        "CreateImage",
        "CreateUbersplat",
        "CreateLightning",
        "CreateSound",
        "CreateQuest",
        "CreateDestructable",
        "CreateItem",
        "CreateUnit",
        "CreateCorpse",
        "CreateFogModifier",
    ] {
        if c.starts_with(p) {
            return true;
        }
    }
    c.starts_with("GetUnits")
        || c.starts_with("GetPlayers")
        || c.starts_with("AddSpecialEffect")
        || c.starts_with("AddSpellEffect")
        || c.starts_with("AddLightning")
}

fn is_motor(c: &str) -> bool {
    for p in [
        "Create",
        "Destroy",
        "Kill",
        "Remove",
        "Issue",
        "UnitAdd",
        "UnitRemove",
        "UnitApplyTimedLife",
        "SetUnit",
        "SetHero",
        "SetPlayer",
        "SetItem",
        "SetDestructable",
        "SetTerrain",
        "Save",
        "Flush",
        "EnableTrigger",
        "DisableTrigger",
        "EnableWeatherEffect",
        "SetRandomSeed",
        "GetRandom",
        "RandomInt",
        "RandomReal",
        "SetTimeOfDay",
        "UnitDamage",
        "AddHeroXP",
        "SetHeroLevel",
        "RemovePlayer",
        "EndGame",
        "CustomDefeat",
        "CustomVictory",
        "RestartGame",
        "StoreInteger",
        "StoreReal",
        "StoreBoolean",
        "StoreString",
        "SyncStored",
        "CopySaveGame",
        "ForceUIKey",
        "ForceUICancel",
        "TimerStart",
        "PauseTimer",
        "ResumeTimer",
    ] {
        if c.starts_with(p) {
            return true;
        }
    }
    false
}

fn categoria(c: &[u8]) -> Option<&'static str> {
    let s = std::str::from_utf8(c).ok()?;
    if matches!(
        s,
        "BlzCreateFrame"
            | "BlzCreateSimpleFrame"
            | "BlzCreateFrameByType"
            | "DzCreateFrame"
            | "DzCreateSimpleFrame"
            | "DzCreateFrameByTagName"
    ) {
        return Some("handle");
    }
    if matches!(
        s,
        "BlzGetFrameByName"
            | "BlzGetOriginFrame"
            | "BlzFrameGetChild"
            | "DzFrameFindByName"
            | "DzSimpleFrameFindByName"
            | "DzSimpleFontStringFindByName"
            | "DzSimpleTextureFindByName"
    ) {
        return Some("quadro-busca");
    }
    if s.starts_with("BlzTriggerRegister") || s.starts_with("DzTriggerRegister") {
        return Some("callback");
    }
    if matches!(s, "BlzSendSyncData" | "DzSyncData" | "DzSyncBuffer") {
        return None;
    }
    if is_suprime(s) {
        return None;
    }
    if is_ui(s) {
        return None;
    }
    if is_callback(s) {
        return Some("callback");
    }
    if is_handle(s) {
        return Some("handle");
    }
    if is_motor(s) {
        return Some("motor");
    }
    None
}

fn is_opaca(c: &[u8]) -> bool {
    if categoria(c).is_some() {
        return true;
    }
    match std::str::from_utf8(c) {
        Ok(s) => is_ui(s),
        Err(_) => false,
    }
}

fn contains_get_handle_getlocal(seg: &[u8]) -> bool {
    let n = seg.len();
    let mut i = 0usize;
    while i + 11 <= n {
        if &seg[i..i + 11] == b"GetHandleId" {
            let mut j = skip_ws(seg, i + 11);
            if j < n && seg[j] == b'(' {
                j = skip_ws(seg, j + 1);
                if j + 14 <= n && &seg[j..j + 14] == b"GetLocalPlayer" {
                    return true;
                }
            }
        }
        i += 1;
    }
    false
}

fn contains_getlocal_open(seg: &[u8]) -> bool {
    let n = seg.len();
    let mut i = 0usize;
    while i + 14 <= n {
        if &seg[i..i + 14] == b"GetLocalPlayer" {
            let j = skip_ws(seg, i + 14);
            if j < n && seg[j] == b'(' {
                return true;
            }
        }
        i += 1;
    }
    false
}

fn chave_local_search(line: &[u8]) -> bool {
    let n = line.len();
    let mut i = 0usize;
    while i < n {
        let start_after_prefix = if line[i..].starts_with(b"HaveSaved") {
            Some(i + 9)
        } else if line[i..].starts_with(b"Load") {
            Some(i + 4)
        } else if line[i..].starts_with(b"Save") {
            Some(i + 4)
        } else {
            None
        };
        if let Some(mut j) = start_after_prefix {
            while j < n && is_word(line[j]) {
                j += 1;
            }
            let k = skip_ws(line, j);
            if k < n && line[k] == b'(' {
                let mut close = k + 1;
                while close < n && line[close] != b')' {
                    close += 1;
                }
                let seg = &line[k + 1..close];
                if contains_get_handle_getlocal(seg) || contains_getlocal_open(seg) {
                    return true;
                }
            }
        }
        if line[i] == b'G' && boundary_before(line, i) && line[i..].starts_with(b"GetHandleId") {
            let mut j = i + 11;
            j = skip_ws(line, j);
            if j < n && line[j] == b'(' {
                j = skip_ws(line, j + 1);
                if line[j..].starts_with(b"GetLocalPlayer") {
                    j += 14;
                    j = skip_ws(line, j);
                    if j < n && line[j] == b'(' {
                        return true;
                    }
                }
            }
        }
        i += 1;
    }
    false
}

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
enum Tipo {
    Function,
    If,
    For,
    While,
    Do,
    Repeat,
    Loop,
    Anonima,
}

fn word_at_start(s: &[u8], w: &[u8]) -> bool {
    if s.len() < w.len() || &s[..w.len()] != w {
        return false;
    }
    s.len() == w.len() || !is_word(s[w.len()])
}

fn word_at_start_ci(s: &[u8], w: &[u8]) -> bool {
    if s.len() < w.len() || !s[..w.len()].eq_ignore_ascii_case(w) {
        return false;
    }
    s.len() == w.len() || !is_word(s[w.len()])
}

fn match_funcao_lua(s: &[u8]) -> bool {
    let try_function_at = |p: usize| -> bool {
        if p + 8 <= s.len() && &s[p..p + 8] == b"function" {
            let end = p + 8;
            end == s.len() || !is_word(s[end])
        } else {
            false
        }
    };
    if s.starts_with(b"local") {
        if let Some(q) = skip_ws_plus(s, 5) {
            if try_function_at(q) {
                return true;
            }
        }
    }
    if try_function_at(0) {
        return true;
    }
    let n = s.len();
    if n > 0 && is_word(s[0]) {
        let mut j = 1usize;
        while j < n && (is_word(s[j]) || s[j] == b'.' || s[j] == b':') {
            j += 1;
        }
        j = skip_ws(s, j);
        if j < n && s[j] == b'=' {
            j = skip_ws(s, j + 1);
            if j + 8 <= n && &s[j..j + 8] == b"function" {
                let end = j + 8;
                if end == n || !is_word(s[end]) {
                    return true;
                }
            }
        }
    }
    false
}

fn has_word_after(s: &[u8], word: &[u8], from: usize) -> bool {
    let n = s.len();
    let mut i = from;
    while i + word.len() <= n {
        if &s[i..i + word.len()] == word && boundary_before(s, i) && boundary_after(s, i + word.len()) {
            return true;
        }
        i += 1;
    }
    false
}

fn contains_anonima_lua(s: &[u8]) -> bool {
    let n = s.len();
    let mut i = 0usize;
    while i + 8 <= n {
        if &s[i..i + 8] == b"function" && boundary_before(s, i) {
            let j = skip_ws(s, i + 8);
            if j < n && s[j] == b'(' {
                return true;
            }
        }
        i += 1;
    }
    false
}

fn match_funcao_jass(s: &[u8]) -> bool {
    let n = s.len();
    let p = skip_ws(s, 0);
    let try_rest = |q: usize| -> bool {
        if q + 8 <= n && s[q..q + 8].eq_ignore_ascii_case(b"function") {
            let end = q + 8;
            if end == n || !is_word(s[end]) {
                return true;
            }
        }
        if q + 8 <= n && s[q..q + 8].eq_ignore_ascii_case(b"constant") {
            if let Some(r) = skip_ws_plus(s, q + 8) {
                if r + 8 <= n && s[r..r + 8].eq_ignore_ascii_case(b"function") {
                    let end = r + 8;
                    if end == n || !is_word(s[end]) {
                        return true;
                    }
                }
            }
        }
        false
    };
    for kw in [b"private".as_slice(), b"public", b"static"] {
        if p + kw.len() <= n && s[p..p + kw.len()].eq_ignore_ascii_case(kw) {
            if let Some(q) = skip_ws_plus(s, p + kw.len()) {
                return try_rest(q);
            }
        }
    }
    try_rest(p)
}

fn abre_bloco(s: &[u8], lua: bool) -> Option<Tipo> {
    if s.is_empty() {
        return None;
    }
    if lua {
        let com_funcao = contains_sub(s, b"function");
        if com_funcao && match_funcao_lua(s) {
            return Some(Tipo::Function);
        }
        if word_at_start(s, b"if") && has_word_after(s, b"then", 2) {
            return Some(Tipo::If);
        }
        if word_at_start(s, b"for") && has_word_after(s, b"do", 3) {
            return Some(Tipo::For);
        }
        if word_at_start(s, b"while") && has_word_after(s, b"do", 5) {
            return Some(Tipo::While);
        }
        if s == b"do" {
            return Some(Tipo::Do);
        }
        if s == b"repeat" {
            return Some(Tipo::Repeat);
        }
        if com_funcao && contains_anonima_lua(s) {
            return Some(Tipo::Anonima);
        }
        return None;
    }
    if match_funcao_jass(s) {
        return Some(Tipo::Function);
    }
    if word_at_start_ci(s, b"if") {
        return Some(Tipo::If);
    }
    if word_at_start_ci(s, b"loop") {
        return Some(Tipo::Loop);
    }
    None
}

fn count_word_boundary(s: &[u8], w: &[u8]) -> usize {
    let n = s.len();
    let mut cnt = 0usize;
    let mut i = 0usize;
    while i + w.len() <= n {
        if &s[i..i + w.len()] == w && boundary_before(s, i) && boundary_after(s, i + w.len()) {
            cnt += 1;
            i += w.len();
            continue;
        }
        i += 1;
    }
    cnt
}

fn count_fecha_jass(s: &[u8]) -> usize {
    let n = s.len();
    let mut cnt = 0usize;
    let mut i = 0usize;
    while i < n {
        if boundary_before(s, i) && i + 3 <= n && s[i..i + 3].eq_ignore_ascii_case(b"end") {
            let mut matched = None;
            for suf in [b"if".as_slice(), b"loop", b"function"] {
                let e = i + 3 + suf.len();
                if e <= n && s[i + 3..e].eq_ignore_ascii_case(suf) && boundary_after(s, e) {
                    matched = Some(e);
                    break;
                }
            }
            if let Some(e) = matched {
                cnt += 1;
                i = e;
                continue;
            }
        }
        i += 1;
    }
    cnt
}

fn fecha_bloco(s: &[u8], lua: bool) -> usize {
    if s.is_empty() {
        return 0;
    }
    if lua {
        let mut n = 0;
        if contains_sub(s, b"end") {
            n += count_word_boundary(s, b"end");
        }
        if contains_sub(s, b"until") {
            n += count_word_boundary(s, b"until");
        }
        n
    } else {
        count_fecha_jass(s)
    }
}

fn eh_else(s: &[u8], lua: bool) -> bool {
    let ci = !lua;
    let starts = |w: &[u8]| -> bool { if ci { starts_ci(s, w) } else { s.starts_with(w) } };
    if starts(b"elseif") {
        let e = 6;
        if e == s.len() || !is_word(s[e]) {
            return true;
        }
    }
    if starts(b"else") {
        let e = 4;
        if e == s.len() || !is_word(s[e]) {
            return true;
        }
    }
    false
}

fn comando_match(s: &[u8]) -> bool {
    for k in ["if", "elseif", "while", "until", "return"] {
        let w = k.as_bytes();
        if s.starts_with(w) && (s.len() == w.len() || !is_word(s[w.len()])) {
            return true;
        }
    }
    false
}

fn parse_name_eq_lua<'a>(s: &'a [u8], p: usize) -> Option<(&'a [u8], &'a [u8])> {
    let n = s.len();
    if p >= n || !(s[p].is_ascii_alphabetic() || s[p] == b'_') {
        return None;
    }
    let st = p;
    let mut q = p + 1;
    while q < n && is_word(s[q]) {
        q += 1;
    }
    let name = &s[st..q];
    q = skip_ws(s, q);
    if q >= n || s[q] != b'=' {
        return None;
    }
    q += 1;
    if q < n && s[q] == b'=' {
        return None;
    }
    Some((name, &s[q..]))
}

fn parse_atrib<'a>(s: &'a [u8], lua: bool) -> Option<(&'a [u8], &'a [u8])> {
    let n = s.len();
    let p = skip_ws(s, 0);
    if lua {
        if p + 5 <= n && &s[p..p + 5] == b"local" {
            if let Some(q) = skip_ws_plus(s, p + 5) {
                if let Some(r) = parse_name_eq_lua(s, q) {
                    return Some(r);
                }
            }
        }
        return parse_name_eq_lua(s, p);
    }
    let mut after_prefix: Option<usize> = None;
    if p + 5 <= n && s[p..p + 5].eq_ignore_ascii_case(b"local") {
        if let Some(q) = skip_ws_plus(s, p + 5) {
            if q < n && is_word(s[q]) {
                let mut r = q + 1;
                while r < n && is_word(s[r]) {
                    r += 1;
                }
                if let Some(t) = skip_ws_plus(s, r) {
                    after_prefix = Some(t);
                }
            }
        }
    }
    if after_prefix.is_none() && p + 3 <= n && s[p..p + 3].eq_ignore_ascii_case(b"set") {
        if let Some(q) = skip_ws_plus(s, p + 3) {
            after_prefix = Some(q);
        }
    }
    let q0 = after_prefix?;
    if q0 >= n || !(s[q0].is_ascii_alphabetic() || s[q0] == b'_') {
        return None;
    }
    let st = q0;
    let mut q = q0 + 1;
    while q < n && is_word(s[q]) {
        q += 1;
    }
    let name = &s[st..q];
    q = skip_ws(s, q);
    if q >= n || s[q] != b'=' {
        return None;
    }
    q += 1;
    if q < n && s[q] == b'=' {
        return None;
    }
    Some((name, &s[q..]))
}

fn is_return_start(s: &[u8]) -> bool {
    s.starts_with(b"return") && (s.len() == 6 || !is_word(s[6]))
}

fn nome_def_lua<'a>(line: &'a [u8]) -> Option<&'a [u8]> {
    let n = line.len();
    let p = skip_ws(line, 0);
    let try_first = |start: usize| -> Option<&'a [u8]> {
        let mut q = start;
        if q + 5 <= n && &line[q..q + 5] == b"local" {
            if let Some(t) = skip_ws_plus(line, q + 5) {
                q = t;
            } else {
                return None;
            }
        }
        if q + 8 <= n && &line[q..q + 8] == b"function" {
            let mut r = skip_ws_plus(line, q + 8)?;
            if r < n && (line[r].is_ascii_alphabetic() || line[r] == b'_') {
                let st = r;
                r += 1;
                while r < n && (is_word(line[r]) || line[r] == b'.' || line[r] == b':') {
                    r += 1;
                }
                let name = &line[st..r];
                r = skip_ws(line, r);
                if r < n && line[r] == b'(' {
                    return Some(name);
                }
            }
        }
        None
    };
    if let Some(x) = try_first(p) {
        return Some(x);
    }
    let try_second = |start: usize| -> Option<&'a [u8]> {
        let mut q = start;
        if q + 5 <= n && &line[q..q + 5] == b"local" {
            if let Some(t) = skip_ws_plus(line, q + 5) {
                q = t;
            }
        }
        if q < n && (line[q].is_ascii_alphabetic() || line[q] == b'_') {
            let st = q;
            q += 1;
            while q < n && (is_word(line[q]) || line[q] == b'.') {
                q += 1;
            }
            let name = &line[st..q];
            q = skip_ws(line, q);
            if q < n && line[q] == b'=' {
                q = skip_ws(line, q + 1);
                if q + 8 <= n && &line[q..q + 8] == b"function" {
                    q = skip_ws(line, q + 8);
                    if q < n && line[q] == b'(' {
                        return Some(name);
                    }
                }
            }
        }
        None
    };
    if let Some(x) = try_second(p) {
        return Some(x);
    }
    if p + 5 <= n && &line[p..p + 5] == b"local" {
        if let Some(q) = skip_ws_plus(line, p + 5) {
            let _ = q;
            return try_second_name_at(line, p);
        }
    }
    None
}

fn try_second_name_at<'a>(line: &'a [u8], p: usize) -> Option<&'a [u8]> {
    let n = line.len();
    if p < n && (line[p].is_ascii_alphabetic() || line[p] == b'_') {
        let st = p;
        let mut q = p + 1;
        while q < n && (is_word(line[q]) || line[q] == b'.') {
            q += 1;
        }
        let name = &line[st..q];
        q = skip_ws(line, q);
        if q < n && line[q] == b'=' {
            q = skip_ws(line, q + 1);
            if q + 8 <= n && &line[q..q + 8] == b"function" {
                q = skip_ws(line, q + 8);
                if q < n && line[q] == b'(' {
                    return Some(name);
                }
            }
        }
    }
    None
}

fn nome_def_jass<'a>(line: &'a [u8]) -> Option<&'a [u8]> {
    let n = line.len();
    let mut p = skip_ws(line, 0);
    for kw in [b"private".as_slice(), b"public", b"static"] {
        if p + kw.len() <= n && line[p..p + kw.len()].eq_ignore_ascii_case(kw) {
            if let Some(q) = skip_ws_plus(line, p + kw.len()) {
                p = q;
                break;
            }
        }
    }
    if p + 8 <= n && line[p..p + 8].eq_ignore_ascii_case(b"constant") {
        if let Some(q) = skip_ws_plus(line, p + 8) {
            p = q;
        }
    }
    if !(p + 8 <= n && line[p..p + 8].eq_ignore_ascii_case(b"function")) {
        return None;
    }
    let mut q = skip_ws_plus(line, p + 8)?;
    if q >= n || !(line[q].is_ascii_alphabetic() || line[q] == b'_') {
        return None;
    }
    let st = q;
    q += 1;
    while q < n && is_word(line[q]) {
        q += 1;
    }
    let name = &line[st..q];
    q = skip_ws_plus(line, q)?;
    if q + 5 <= n && line[q..q + 5].eq_ignore_ascii_case(b"takes") && boundary_after(line, q + 5) {
        return Some(name);
    }
    None
}

fn nome_def(line: &[u8], lua: bool) -> Option<Vec<u8>> {
    if lua {
        nome_def_lua(line).map(|x| x.to_vec())
    } else {
        nome_def_jass(line).map(|x| x.to_vec())
    }
}

fn chamadas(l: &[u8], l_bruta: &[u8], defined: &HashMap<Vec<u8>, usize>) -> Vec<Vec<u8>> {
    let mut out: Vec<Vec<u8>> = Vec::new();
    for c in find_calls(l) {
        if defined.contains_key(c) {
            out.push(c.to_vec());
        }
    }
    if roda_callback_search(l) {
        for c in find_ref_funcao(l) {
            if defined.contains_key(c) {
                out.push(c.to_vec());
            }
        }
    }
    for c in find_exec_literal(l_bruta) {
        if defined.contains_key(c) {
            out.push(c.to_vec());
        }
    }
    out.retain(|c| !is_opaca(c));
    out
}

pub struct Rec {
    pub line: u32,
    pub jass: Option<i64>,
    pub funcao: Option<Vec<u8>>,
    pub categoria: &'static str,
    pub chamada: Vec<u8>,
    pub via: Option<Vec<u8>>,
}

pub struct LbaOut {
    pub nlinhas: u32,
    pub records: Vec<Rec>,
}

#[derive(Clone, Copy)]
struct Block {
    local: bool,
    tipo: Tipo,
    ret: bool,
}

struct Corpo {
    efeitos: Vec<(&'static str, Vec<u8>)>,
    arestas: Vec<usize>,
}

type Resultado = Option<(&'static str, Vec<Vec<u8>>)>;

struct Analyzer<'a> {
    linhas: Vec<&'a [u8]>,
    linhas_brutas: Vec<&'a [u8]>,
    marcadas: HashSet<u64>,
    marcas_lines: Vec<u32>,
    marcas_vals: Vec<i64>,
    def_lines: Vec<u32>,
    def_fnids: Vec<usize>,
    fn_names: Vec<Vec<u8>>,
    fn_defs: Vec<Vec<usize>>,
    defined: HashMap<Vec<u8>, usize>,
    lua: bool,
    maximo: usize,
    seguir: bool,
    lidos: Vec<Option<Rc<Corpo>>>,
    memo: Vec<Option<Resultado>>,
    pilha: Vec<Block>,
    vars: HashSet<Vec<u8>>,
    achados: Vec<Rec>,
}

impl<'a> Analyzer<'a> {
    fn onde(&self, i: usize) -> (Option<Vec<u8>>, Option<i64>) {
        let k = self.def_lines.partition_point(|&y| (y as usize) <= i);
        let fnname = if k > 0 {
            Some(self.fn_names[self.def_fnids[k - 1]].clone())
        } else {
            None
        };
        let j = self.marcas_lines.partition_point(|&y| (y as usize) <= i);
        let jl = if j > 0 { Some(self.marcas_vals[j - 1]) } else { None };
        (fnname, jl)
    }

    fn corpo(&self, id: usize) -> Corpo {
        let fn_name = &self.fn_names[id];
        let mut efeitos: Vec<(&'static str, Vec<u8>)> = Vec::new();
        let mut arestas: Vec<usize> = Vec::new();
        let nlines = self.linhas.len();
        for &k in &self.fn_defs[id] {
            let start = self.def_lines[k] as usize + 1;
            let end = if k + 1 < self.def_lines.len() {
                self.def_lines[k + 1] as usize
            } else {
                nlines
            };
            for i in start..end {
                let l = self.linhas[i];
                let lb = self.linhas_brutas[i];
                if !contains_sub(lb, b"(") || self.marcadas.contains(&(i as u64)) {
                    continue;
                }
                for c in chamadas(l, lb, &self.defined) {
                    if c.as_slice() != fn_name.as_slice() {
                        if let Some(&gid) = self.defined.get(c.as_slice()) {
                            arestas.push(gid);
                        }
                    }
                }
                for c in find_calls(l) {
                    let definida = self.defined.contains_key(c);
                    if (definida && !is_opaca(c)) || nao_chamada(c) {
                        continue;
                    }
                    if let Some(cat) = categoria(c) {
                        if !hash_escrita(c) {
                            efeitos.push((cat, c.to_vec()));
                        }
                    }
                }
            }
        }
        Corpo { efeitos, arestas }
    }

    fn fecho_de(&mut self, raiz: usize) -> Resultado {
        if let Some(v) = self.memo[raiz].clone() {
            return v;
        }
        let mut vistos: HashSet<usize> = HashSet::new();
        vistos.insert(raiz);
        let mut fila: Vec<(usize, Vec<usize>)> = vec![(raiz, vec![raiz])];
        let mut k = 0usize;
        let mut achado: Resultado = None;
        while k < fila.len() && achado.is_none() {
            let (f, cam) = fila[k].clone();
            k += 1;
            let cached = self.lidos[f].clone();
            let corpo = if let Some(c) = cached {
                c
            } else {
                let novo = Rc::new(self.corpo(f));
                self.lidos[f] = Some(novo.clone());
                novo
            };
            for cat in ORDEM {
                if *cat == "quadro-busca" {
                    continue;
                }
                for (c_cat, c_call) in &corpo.efeitos {
                    if *c_cat == *cat {
                        let mut path: Vec<Vec<u8>> =
                            cam.iter().map(|&id| self.fn_names[id].clone()).collect();
                        path.push(c_call.clone());
                        achado = Some((cat, path));
                        break;
                    }
                }
                if achado.is_some() {
                    break;
                }
            }
            if achado.is_some() {
                break;
            }
            for &g in &corpo.arestas {
                if vistos.insert(g) {
                    let mut ncam = cam.clone();
                    ncam.push(g);
                    fila.push((g, ncam));
                }
            }
        }
        self.memo[raiz] = Some(achado.clone());
        achado
    }

    fn tira(&mut self, n: usize) {
        for _ in 0..n {
            let b = match self.pilha.pop() {
                Some(x) => x,
                None => return,
            };
            if b.tipo == Tipo::If && b.ret && b.local && !self.pilha.iter().any(|x| x.local) {
                for x in self.pilha.iter_mut().rev() {
                    if x.tipo == Tipo::Function {
                        x.local = true;
                        break;
                    }
                }
            }
        }
    }
}

fn join_path(path: &[Vec<u8>]) -> Vec<u8> {
    let mut out = Vec::new();
    for (i, p) in path.iter().enumerate() {
        if i > 0 {
            out.extend_from_slice(b" > ");
        }
        out.extend_from_slice(p);
    }
    out
}

fn line_abre_min(line: &[u8]) -> bool {
    let mut p = 0usize;
    while p < line.len() && is_ws(line[p]) && line[p] != b'\n' {
        p += 1;
    }
    let rest = &line[p..];
    if word_at_start(rest, b"if") || word_at_start(rest, b"loop") {
        return true;
    }
    let mut r = 0usize;
    for kw in [b"private".as_slice(), b"public", b"static"] {
        if rest.len() > kw.len()
            && &rest[..kw.len()] == kw
            && is_ws(rest[kw.len()])
            && rest[kw.len()] != b'\n'
        {
            let mut t = kw.len();
            while t < rest.len() && is_ws(rest[t]) && rest[t] != b'\n' {
                t += 1;
            }
            r = t;
            break;
        }
    }
    if rest.len() > r + 8 && &rest[r..r + 8] == b"constant" {
        let after = r + 8;
        if is_ws(rest[after]) && rest[after] != b'\n' {
            let mut t = after;
            while t < rest.len() && is_ws(rest[t]) && rest[t] != b'\n' {
                t += 1;
            }
            r = t;
        }
    }
    if rest.len() >= r + 8 && &rest[r..r + 8] == b"function" && boundary_after(rest, r + 8) {
        return true;
    }
    false
}

fn fecham_positions(baixo: &[u8]) -> Vec<usize> {
    let n = baixo.len();
    let mut out = Vec::new();
    let mut i = 0usize;
    while i < n {
        if boundary_before(baixo, i) && i + 3 <= n && &baixo[i..i + 3] == b"end" {
            let mut matched = None;
            for suf in [b"if".as_slice(), b"loop", b"function"] {
                let e = i + 3 + suf.len();
                if e <= n && &baixo[i + 3..e] == suf && boundary_after(baixo, e) {
                    matched = Some(e);
                    break;
                }
            }
            if let Some(e) = matched {
                out.push(i);
                i = e;
                continue;
            }
        }
        i += 1;
    }
    out
}

pub fn analisa(
    bruto: &[u8],
    lua: bool,
    maximo: usize,
    seguir: bool,
    marcas_in: &[(u64, i64)],
) -> Result<LbaOut, ()> {
    let texto = mascara(bruto, lua)?;
    let bruto_nl = bruto.iter().filter(|&&b| b == b'\n').count();
    let texto_nl = texto.iter().filter(|&&b| b == b'\n').count();
    if bruto_nl != texto_nl {
        return Err(());
    }
    let linhas: Vec<&[u8]> = texto.split(|&b| b == b'\n').collect();
    let linhas_brutas: Vec<&[u8]> = bruto.split(|&b| b == b'\n').collect();
    if linhas.len() != linhas_brutas.len() {
        return Err(());
    }
    let nlinhas = linhas.len();
    let fpos = fontes_positions(&texto);
    if fpos.is_empty() {
        return Ok(LbaOut { nlinhas: nlinhas as u32, records: Vec::new() });
    }
    let mut comecos: Vec<usize> = Vec::with_capacity(nlinhas + 1);
    comecos.push(0);
    let mut acc = 0usize;
    for l in &linhas {
        acc += l.len() + 1;
        comecos.push(acc);
    }
    let mut com_fonte_set: HashSet<u32> = HashSet::new();
    for &pos in &fpos {
        let idx = comecos.partition_point(|&x| x <= pos);
        if idx > 0 {
            com_fonte_set.insert((idx - 1) as u32);
        }
    }
    let mut fontes: Vec<u32> = com_fonte_set.iter().copied().collect();
    fontes.sort_unstable();

    let baixo: Vec<u8> = texto.iter().map(|&c| c.to_ascii_lowercase()).collect();
    let baixo_lines: Vec<&[u8]> = baixo.split(|&b| b == b'\n').collect();
    if baixo_lines.len() != nlinhas {
        return Err(());
    }

    let mut marcas: Vec<(u64, i64)> = marcas_in.to_vec();
    marcas.sort_by_key(|x| x.0);
    let mut marcadas: HashSet<u64> = HashSet::new();
    let mut marcas_lines: Vec<u32> = Vec::with_capacity(marcas.len());
    let mut marcas_vals: Vec<i64> = Vec::with_capacity(marcas.len());
    for &(ln, jl) in &marcas {
        marcadas.insert(ln);
        marcas_lines.push(ln as u32);
        marcas_vals.push(jl);
    }

    let so_com: &[u8] = if lua { b"function" } else { b"takes" };
    let mut def_lines: Vec<u32> = Vec::new();
    let mut def_names: Vec<Vec<u8>> = Vec::new();
    for i in 0..nlinhas {
        let bl = baixo_lines[i];
        if contains_sub(bl, b"function") && contains_sub(bl, so_com) && !marcadas.contains(&(i as u64)) {
            if let Some(nd) = nome_def(linhas[i], lua) {
                def_lines.push(i as u32);
                def_names.push(nd);
            }
        }
    }
    let mut defined: HashMap<Vec<u8>, usize> = HashMap::new();
    let mut fn_names: Vec<Vec<u8>> = Vec::new();
    let mut fn_defs: Vec<Vec<usize>> = Vec::new();
    let mut def_fnids: Vec<usize> = Vec::with_capacity(def_lines.len());
    for (k, name) in def_names.iter().enumerate() {
        let id = if let Some(&id) = defined.get(name.as_slice()) {
            id
        } else {
            let id = fn_names.len();
            defined.insert(name.clone(), id);
            fn_names.push(name.clone());
            fn_defs.push(Vec::new());
            id
        };
        fn_defs[id].push(k);
        def_fnids.push(id);
    }

    let mut abrem: Vec<usize> = Vec::new();
    let mut fecham: Vec<usize> = Vec::new();
    if !lua {
        for i in 0..nlinhas {
            if line_abre_min(baixo_lines[i]) {
                abrem.push(comecos[i]);
            }
        }
        fecham = fecham_positions(&baixo);
    }

    let mut cortes: Vec<usize> = Vec::new();
    cortes.push(0);
    for &ln in &def_lines {
        if ln != 0 {
            let u = ln as usize;
            if cortes.last() != Some(&u) {
                cortes.push(u);
            }
        }
    }
    cortes.push(nlinhas);

    let nfn = fn_names.len();
    let mut az = Analyzer {
        linhas,
        linhas_brutas,
        marcadas,
        marcas_lines,
        marcas_vals,
        def_lines,
        def_fnids,
        fn_names,
        fn_defs,
        defined,
        lua,
        maximo,
        seguir,
        lidos: vec![None; nfn],
        memo: vec![None; nfn],
        pilha: Vec::new(),
        vars: HashSet::new(),
        achados: Vec::new(),
    };

    for seg in 0..cortes.len().saturating_sub(1) {
        let a = cortes[seg];
        let b = cortes[seg + 1];
        let mut pular = false;
        if !lua && az.pilha.is_empty() {
            let no_fonte = fontes.partition_point(|&x| (x as usize) < a)
                == fontes.partition_point(|&x| (x as usize) < b);
            if no_fonte {
                let ini = comecos[a];
                let fim = comecos[b];
                let ca = abrem.partition_point(|&x| x < fim) - abrem.partition_point(|&x| x < ini);
                let cf = fecham.partition_point(|&x| x < fim) - fecham.partition_point(|&x| x < ini);
                if ca == cf {
                    pular = true;
                }
            }
        }
        if pular {
            continue;
        }
        for i in a..b {
            let l = az.linhas[i];
            let s = trim_ws(l);
            if s.is_empty() {
                continue;
            }
            let line_has_fonte = com_fonte_set.contains(&(i as u32));
            let eh_else_aqui = if az.lua {
                s.starts_with(b"else") && eh_else(s, true)
            } else {
                eh_else(s, false)
            };
            let abre = abre_bloco(s, az.lua);
            let fecha = fecha_bloco(s, az.lua);
            if abre == Some(Tipo::Function) {
                az.vars.clear();
            }
            let ambos = abre.is_some() && fecha > 0;
            if !ambos {
                az.tira(fecha);
            }
            let mut local_aqui = az.pilha.iter().any(|x| x.local);
            let proprio = le_local(s, line_has_fonte, &az.vars);
            let ma = if s.contains(&b'=') && abre.is_none() {
                parse_atrib(s, az.lua)
            } else {
                None
            };
            if let Some((nome_v, rhs)) = ma {
                if !comando_match(s) {
                    if le_local(rhs, line_has_fonte, &az.vars) {
                        az.vars.insert(nome_v.to_vec());
                    } else {
                        az.vars.remove(nome_v);
                    }
                }
            }
            if let Some(ab) = abre {
                if fecha == 0 {
                    let lc = local_aqui || (proprio && ab != Tipo::Function);
                    az.pilha.push(Block { local: lc, tipo: ab, ret: false });
                    local_aqui = az.pilha.last().unwrap().local;
                } else {
                    if fecha > 1 {
                        az.tira(fecha - 1);
                        local_aqui = az.pilha.iter().any(|x| x.local);
                    }
                    if ab == Tipo::If
                        && proprio
                        && !local_aqui
                        && contains_word_boundary(s, b"return")
                    {
                        for x in az.pilha.iter_mut().rev() {
                            if x.tipo == Tipo::Function {
                                x.local = true;
                                break;
                            }
                        }
                    }
                    local_aqui = local_aqui || proprio;
                }
            } else if eh_else_aqui && !az.pilha.is_empty() {
                let la = az.pilha.last().unwrap().local
                    || proprio
                    || az.pilha[..az.pilha.len() - 1].iter().any(|x| x.local);
                local_aqui = la;
                az.pilha.last_mut().unwrap().local = la;
            }
            if s.starts_with(b"return")
                && is_return_start(s)
                && !az.pilha.is_empty()
                && az.pilha.last().unwrap().tipo == Tipo::If
            {
                az.pilha.last_mut().unwrap().ret = true;
            }
            if !local_aqui {
                continue;
            }
            let (fnopt, jl) = az.onde(i);
            let fnref = fnopt.as_deref();
            if chave_local_search(l) {
                az.achados.push(Rec {
                    line: i as u32,
                    jass: jl,
                    funcao: fnopt.clone(),
                    categoria: "chave-local",
                    chamada: b"hashtable@GetLocalPlayer".to_vec(),
                    via: None,
                });
            }
            let mut seguidas: HashSet<Vec<u8>> = HashSet::new();
            let lslice = az.linhas[i];
            let calls = find_calls(lslice);
            for c in calls {
                let definida = az.defined.contains_key(c);
                if definida && !is_opaca(c) {
                    if az.seguir && !seguidas.iter().any(|x| x.as_slice() == c) && fnref != Some(c) {
                        seguidas.insert(c.to_vec());
                        let id = *az.defined.get(c).unwrap();
                        if let Some((cat, path)) = az.fecho_de(id) {
                            let via = join_path(&path);
                            az.achados.push(Rec {
                                line: i as u32,
                                jass: jl,
                                funcao: fnopt.clone(),
                                categoria: cat,
                                chamada: c.to_vec(),
                                via: Some(via),
                            });
                        }
                    }
                    continue;
                }
                if nao_chamada(c) {
                    continue;
                }
                if let Some(cat) = categoria(c) {
                    az.achados.push(Rec {
                        line: i as u32,
                        jass: jl,
                        funcao: fnopt.clone(),
                        categoria: cat,
                        chamada: c.to_vec(),
                        via: None,
                    });
                }
                if az.achados.len() >= az.maximo {
                    return Ok(LbaOut { nlinhas: nlinhas as u32, records: std::mem::take(&mut az.achados) });
                }
            }
            if az.seguir {
                let lb = az.linhas_brutas[i];
                let chs = chamadas(lslice, lb, &az.defined);
                for c in chs {
                    if seguidas.iter().any(|x| x.as_slice() == c.as_slice())
                        || fnref == Some(c.as_slice())
                    {
                        continue;
                    }
                    seguidas.insert(c.clone());
                    let id = *az.defined.get(c.as_slice()).unwrap();
                    if let Some((cat, path)) = az.fecho_de(id) {
                        let via = join_path(&path);
                        az.achados.push(Rec {
                            line: i as u32,
                            jass: jl,
                            funcao: fnopt.clone(),
                            categoria: cat,
                            chamada: c,
                            via: Some(via),
                        });
                    }
                }
            }
            if az.achados.len() >= az.maximo {
                return Ok(LbaOut { nlinhas: nlinhas as u32, records: std::mem::take(&mut az.achados) });
            }
        }
    }
    Ok(LbaOut { nlinhas: nlinhas as u32, records: std::mem::take(&mut az.achados) })
}

fn contains_word_boundary(s: &[u8], w: &[u8]) -> bool {
    let n = s.len();
    let mut i = 0usize;
    while i + w.len() <= n {
        if &s[i..i + w.len()] == w && boundary_before(s, i) && boundary_after(s, i + w.len()) {
            return true;
        }
        i += 1;
    }
    false
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn mask_and_basic_scan() {
        let t = b"function f takes nothing returns nothing\n  if GetLocalPlayer() == Player(0) then\n    call CreateTimer()\n  endif\nendfunction\n";
        assert_eq!(mascara(t, false).unwrap().len(), t.len());
        let r = analisa(t, false, 400, true, &[]).unwrap();
        assert_eq!(r.records.len(), 1);
        assert_eq!(r.records[0].categoria, "handle");
        assert_eq!(r.records[0].chamada, b"CreateTimer");
        assert_eq!(r.records[0].funcao.as_deref(), Some(b"f".as_slice()));
    }

    #[test]
    fn lua_sample() {
        let t = b"local function f()\n  if old then DestroyTrigger(old) end\n  CreateTimer()\n  if GetLocalPlayer() == Player(0) then\n    CreateTimer()\n    TriggerEvaluate(t)\n  end\n  SaveInteger(YDLOC, k, v)\n  if LoadBoolean(H, GetHandleId(GetLocalPlayer()), k) then\n    SaveInteger(YDLOC, k, v)\n  end\n  if a == 1 then\n    CreateTimer()\n  end\nend\n";
        let r = analisa(t, true, 400, true, &[]).unwrap();
        let got: Vec<(u32, &str)> = r.records.iter().map(|x| (x.line + 1, x.categoria)).collect();
        assert_eq!(got, vec![(5, "handle"), (6, "callback"), (9, "chave-local"), (10, "motor")]);
    }

    #[test]
    fn closure_and_skip() {
        let j = b"function Deep takes nothing returns nothing\n    call CreateUnit(Player(0), 'hfoo', 0., 0., 0.)\nendfunction\nfunction Mid takes nothing returns nothing\n    call Deep()\nendfunction\nfunction Branch takes nothing returns nothing\n    local player p = GetLocalPlayer()\n    if p == Player(0) then\n        call Mid()\n        call DisplayTextToPlayer(p, 0, 0, \"GetLocalPlayer() CreateUnit(\")\n    endif\n    call Deep()\nendfunction\n";
        let r = analisa(j, false, 400, true, &[]).unwrap();
        let got: Vec<(u32, &str, Vec<u8>, Option<Vec<u8>>)> = r
            .records
            .iter()
            .map(|x| (x.line + 1, x.categoria, x.chamada.clone(), x.via.clone()))
            .collect();
        assert_eq!(got.len(), 1);
        assert_eq!(got[0].0, 10);
        assert_eq!(got[0].1, "handle");
        assert_eq!(got[0].2, b"Mid");
        assert_eq!(got[0].3.as_deref(), Some(b"Mid > Deep > CreateUnit".as_slice()));
    }

    #[test]
    fn fallback_on_non_ascii_or_escaped_newline() {
        let j = "function F takes nothing returns nothing\n  if GetLocalPlayer() == p then\n    set 변수 = 1\n  endif\nendfunction\n";
        assert!(analisa(j.as_bytes(), false, 400, true, &[]).is_err());
        let s = b"local x = \"a\\\nb\"\nif GetLocalPlayer() == p then CreateTimer() end\n";
        assert!(analisa(s, true, 400, true, &[]).is_err());
    }
}
