# script_rules

The JASS script rules of `reforged_check.script_rule_items` and the reference tables of
`reforged_check.reference()`, in Rust with no dependencies:

- `rules`: one pass over the `jass_parse_tree` tree stream (the one `jass_ast._decode_tree` reads) gives the data of
  `handle_nulls.reforged_items` (the null flow and `script_checks.heat_of`, including code variables, timers, trigger
  events and callbacks), the two `script_lint` rules that the Doctor reports (`item_type_literal` and
  `renamed_native`), `script_locks.reforged_items` and `cheat_signs.reforged_items`/`summary`, and the facts of
  `reforged_check.jass_items` (natives, functions, globals, uses, calls by arity, neutral-team comparisons). The
  Python bridge feeds the native results to the existing `reforged_items`, `summary` and `jass_items`, so every
  English report text stays in its module. The bridge asks the stream to the bounded content cache of `jass_ast`
  (`parse_shared`, `runtime_names` and this bridge share one `jass_parse_tree` per text). The hot name-keyed tables
  use a small Fx-style hasher.
- `names` (`OP_NAMES`): the cleaned text and word runs of `wc3_versoes.script_names` (`RX_JASS_NOISE` comments and
  strings to one space, CR/LF normalized, the leading newline, `\w+` runs that start as a name); it refuses text whose
  clean result still has a non-ASCII byte, so the Python regexes keep the Unicode rules.
- `refs`: the natives, AI natives, functions and globals of the `common.j`, `blizzard.j` and `common.ai` texts,
  without parsing a Python tree (`reforged_check.reference` for 3.0 and the classic versions).
- `stream`: the decoder of the `jass_parse_tree` stream (`canon_jass.rs` `Col`).
- `lib`: the C ABI (`sr_versao`, `sr_call`), with a large-stack worker and a refusal (-2) that makes the Python
  fallback run. Ops: 1 reference tables, 2 rules and jass_items facts, 3 script names (`OP_NAMES`).

The Python caller is `common/scripts/script_rules_native.py`; `SCRIPT_RULES_NATIVO=0` disables it and
`SCRIPT_RULES_NATIVO=<path>` picks a library. Without the library, the stream (`JASS_NATIVO=0` or an old
`jass_checks`), or a refused input, `reforged_check` runs its Python code as before.

## Build

Linux (the host):

    python common/scripts/script_rules_native.py compila

The output goes to `common/cache/script_rules/script_rules.so` (the release and the exe also look beside the module
and in `_MEIPASS`), or to `--saida=<dir>`.

Windows (with Rust and the MSVC build tools):

    python common/scripts/script_rules_native.py compila --saida=common/cache/script_rules

From Linux without the Windows SDK, cross-build with `cargo build --release --target x86_64-pc-windows-msvc` once
the MSVC/SDK import libraries are available (as in the other crates), or build on Windows.

## Tests and proofs

    cd common/native/script_rules && cargo test
    python common/scripts/script_rules_native_confere.py [<map.w3x | script.j> ...]

`cargo test` covers the reference scanner, integer literal wrapping, number values, skeleton names, LIS and
signatures, and the script-names clean/word scan. The confere script compares native and Python on synthetic cases
for all four rules and both severity modes, the reference tables against the pure Python parser (`ref/3.0`,
`ref/1.24`, `ref/1.29`), and the complete `script_rule_items` items and raw rule data on the maps given
(FNF_RPG_J_76 and NOX_RPG_B4.2 by default), printing both times. `OP_NAMES` is checked against
`wc3_versoes.script_names` on the same maps and synthetic inputs.
