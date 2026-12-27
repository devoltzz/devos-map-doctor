// The Rust tests of the single-player scan.
use crate::analyze_json;

fn enc_strs(items: &[(i64, &str)]) -> Vec<u8> {
    let mut out = Vec::new();
    out.extend_from_slice(&(items.len() as u32).to_le_bytes());
    for (k, v) in items {
        out.extend_from_slice(&k.to_le_bytes());
        let b = v.as_bytes();
        out.extend_from_slice(&(b.len() as u32).to_le_bytes());
        out.extend_from_slice(b);
    }
    out
}

fn run(text: &str, lua: bool, strings: &[(i64, &str)]) -> Option<String> {
    let s = enc_strs(strings);
    analyze_json(text.as_bytes(), if lua { 1 } else { 0 }, &s).map(|b| String::from_utf8(b).unwrap())
}

#[test]
fn jass_simple_lock() {
    let t = "function main takes nothing returns nothing\nif ReloadGameCachesFromDisk() then\ncall EndGame(false)\nendif\nendfunction\n";
    let j = run(t, false, &[]).unwrap();
    assert!(j.starts_with("{\"found\":true,\"cheat\":false,"), "{}", j);
    assert!(j.contains("\"function\":\"main\""), "{}", j);
    assert!(j.contains("\"line\":2"), "{}", j);
    assert!(j.contains("\"detection\":\"ReloadGameCachesFromDisk()\""), "{}", j);
    assert!(j.contains("\"what\":\"ends the game\""), "{}", j);
}

#[test]
fn jass_no_detection() {
    let t = "function main takes nothing returns nothing\nset udg_x = 1\nendfunction\n";
    let j = run(t, false, &[]).unwrap();
    assert_eq!(j, "{\"found\":false,\"cheat\":false,\"sites\":[],\"other_uses\":[]}");
}

#[test]
fn jass_parse_error_is_refused() {
    let t = "function main takes nothing returns nothing\ncall EndGame(\n";
    assert!(run(t, false, &[]).is_none());
}

#[test]
fn jass_trigstr_message() {
    let t = "function main takes nothing returns nothing\nif bj_isSinglePlayer then\ncall BJDebugMsg(\"TRIGSTR_1\")\nendif\nendfunction\n";
    let j = run(t, false, &[(1, "You cannot play in single player!")]).unwrap();
    assert!(j.contains("\"found\":true"), "{}", j);
    assert!(j.contains("shows a single player message"), "{}", j);
}

#[test]
fn jass_cheat_probe() {
    let t = "function main takes nothing returns nothing\nlocal integer g = GetPlayerState(Player(0), PLAYER_STATE_RESOURCE_GOLD)\ncall Cheat(\"greedisgood\")\nif GetPlayerState(Player(0), PLAYER_STATE_RESOURCE_GOLD) != g then\ncall CustomDefeatBJ(Player(0), \"cheat\")\nendif\nendfunction\n";
    let j = run(t, false, &[]).unwrap();
    assert!(j.contains("\"cheat\":true"), "{}", j);
    assert!(j.contains("a cheat code probe (Cheat)"), "{}", j);
    assert!(j.contains("defeats the players"), "{}", j);
}

#[test]
fn jass_count_and_other_branch() {
    let t = "function main takes nothing returns nothing\nlocal integer n = 0\nlocal integer i = 0\nloop\nif GetPlayerSlotState(Player(i)) == PLAYER_SLOT_STATE_PLAYING then\nset n = n + 1\nendif\nset i = i + 1\nexitwhen i >= 12\nendloop\nif n == 1 then\ncall BJDebugMsg(\"hard\")\nendif\nendfunction\n";
    let j = run(t, false, &[]).unwrap();
    assert!(j.contains("\"found\":false"), "{}", j);
    assert!(j.contains("\"detection\":\"the count of human players\""), "{}", j);
    assert!(j.contains("\"kind\":\"branch\""), "{}", j);
}

#[test]
fn lua_count_lock() {
    let t = "local n = 0\nfor i = 0, 11 do\nif GetPlayerSlotState(Player(i)) == PLAYER_SLOT_STATE_PLAYING then\nn = n + 1\nend\nend\nif n == 1 then\nBJDebugMsg(\"single player\")\nEndGame(false)\nend\n";
    let j = run(t, true, &[]).unwrap();
    assert!(j.contains("\"found\":true"), "{}", j);
    assert!(j.contains("the count of human players"), "{}", j);
}

#[test]
fn lua_inline_function() {
    let t = "local g = function()\nif bj_isSinglePlayer then\nEndGame(false)\nend\nend\n";
    let j = run(t, true, &[]).unwrap();
    assert!(j.contains("\"found\":true"), "{}", j);
    assert!(j.contains("\"function\":\"(main chunk)\""), "{}", j);
    assert!(j.contains("\"what\":\"ends the game\""), "{}", j);
}

#[test]
fn lua_parse_error_is_refused() {
    assert!(run("if x then\n", true, &[]).is_none());
}
