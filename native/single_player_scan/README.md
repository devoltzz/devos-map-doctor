# single_player_scan

The native engine of `single_player.analyze` (`common/scripts/single_player.py`): the JASS and Lua parsers, the
small tree (`_jass_ir`/`_lua_ir`) and the passes of `_Analysis` (the aliases of the single-player value, the count of
human players and its forces, the branches/guards, the cheat probes, the locks and the triggers), in Rust with no
dependencies.

The Python keeps the public contract: the exact syntax-error reason (`jass_ast`/`lua_ast` messages), the note of the
bare `Cheat()` call, and every case the native side refuses (a text it does not parse or prove, a language other than
`jass`/`lua`, a strings dict it cannot encode). `single_player._analyze`/`find`/`unlock_text`/`unlock` keep the Python
analysis: they need the parser node identities (`_stmt`, `_terms`, `_ret`, `_cheat`) to patch the tree and the line
numbers.

## Layout

- `src/jass_parse.rs`: the JASS parser and `_jass_ir` (from `common/native/jass_checks/src/canon_jass.rs`).
- `src/lua_parse.rs`: the Lua 5.3 lexer/parser and `_lua_ir` (from `common/native/jass_checks/src/canon_lua.rs`).
- `src/ir.rs`: the arena tree (`Expr`/`Stmt`/`Unit`), the string interner and the cached `_flat`/`_deep` lists.
- `src/regras.rs`: the regular expressions of `single_player.py` (`RX_TRIGSTR`, `RX_SAVE_NAME`, `RX_SAVE_TEXT`,
  `RX_SINGLE`, `RX_LOCK_MESSAGE`, `RX_CHEAT_CODE`, the `exec-lua` prefix) over the WTF-8 of the Python `str`.
- `src/analysis.rs`: `_Analysis` (same order, same strings, same site/other-use order).
- `src/stream_ir.rs`: `_jass_ir` and the analysis straight from the `jass_parse_tree` stream (the arena schema of
  `common/native/script_rules/src/stream.rs`), so a script parsed once for the script rules is not parsed again.
- `src/wts.rs`: the `{number: text}` table of a `war3map.wts` (one pass, same entries and unclosed rule as
  `object_names.strings`; the caller does the `int` and the UTF-8 replace decode).
- `src/lib.rs`: the C ABI and the JSON writer.
- `src/tests.rs` + the tests in `src/regras.rs`/`src/wts.rs`: the Rust tests.

## C ABI

- `single_player_scan_versao() -> u32` (2; version 1 is still accepted by the Python bridge for the text path).
- `single_player_scan_analyze(text, len, lang, strings, slen, out, out_len) -> i32`: `text` in WTF-8
  (`str.encode('utf-8', 'surrogatepass')`), `lang` 0 JASS / 1 Lua, `strings` the `war3map.wts` dict as `u32 count`
  then per entry `i64 key`, `u32 len`, `len` WTF-8 bytes. 0 and `out` a JSON object (`found`, `cheat`, `sites`,
  `other_uses`); 1 a script/request the native side refuses (the caller runs Python); 3 internal error.
- `single_player_scan_analyze_stream(stream, len, strings, slen, out, out_len) -> i32`: the same JSON for a JASS
  `jass_parse_tree` stream (`jass_ast.native_stream_shared`); 0/1/3 as above.
- `single_player_scan_wts(data, len, out, out_len) -> i32`: `u32 count` then per entry the number digit bytes and the
  body bytes, each with a `u32` length; 0/1/3 as above.
- `single_player_scan_free(p, len)`: releases the output buffer.

## Build and proofs

    python common/scripts/single_player_native.py compila [--saida=common/cache/single_player_scan] [--linux]
    cd common/native/single_player_scan && cargo test
    python common/scripts/single_player_native_confere.py --sinteticos
    python common/scripts/single_player_native_confere.py <map.w3x> ... <script.lua> ... <script.j> ...

`SINGLE_PLAYER_NATIVO=0` disables the library; `SINGLE_PLAYER_NATIVO=<path>` picks one; the default places are beside
`common/scripts/single_player_native.py`, `common/cache/single_player_scan/` and the exe's `_MEIPASS`. The library
file is `single_player_scan.so` (Linux) or `single_player_scan.dll` (Windows).
