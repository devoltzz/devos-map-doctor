# game_tree

The game's file tree index and the shared path lookups of `game_paths`, `modos_graficos`, `fdf_lint` and
`sombra_jogo`, in Rust with no dependencies (R5).

The Python bridge `common/scripts/game_tree_native.py` hands the raw sections of the compact `memo` tree
(`memo._CascTree`: the 175k full storage keys and the 66k short paths) once per process; the native keeps both
indexes and answers, with the same results as the Python:

- short-path view (`gt_view_has`, `gt_view_keys`, `gt_view_glob`): `GameFiles.has/read/glob` without decoding every
  short path into Python strings; the short index is built lazily on first use, and a tree built for the view gets
  the full-key sections attached (`gt_tree_attach`) only when `read`, `Layers` or `Analysis` asks for them;
- `Layers` resolution (`op 1 RESOLVE`): the three graphics-mode chains (tileset and locale layers) of a batch of
  paths, the same keys as `Layers._resolve_uncached`; a path with non-ASCII characters is left to Python;
- `Analysis` (`op 2 ANALYSE`): the three-mode BFS with the game-model cache, the same `missing`, `where`, `nowhere`
  and `examined` as the Python/`modos_graficos_native` path; a non-ASCII path or a missing cache key refuses the
  batch so the caller runs its Python path;
- `sombra_jogo` and `core_files` (`op 3 SOMBRA`): the map-name hits at the game's paths (`_game_forms` and
  `core_class` rules) without building a Python set of the 66k game paths; non-ASCII names refuse the batch.

`GAME_TREE_NATIVO=0` disables the library and `GAME_TREE_NATIVO=<path>` picks one. Without the library (or with an
old one) every caller runs the Python path it had before.

## C ABI

`gt_versao`, `gt_tree_build`, `gt_tree_build_short`, `gt_tree_attach`, `gt_tree_free`, `gt_view_has`,
`gt_view_keys`, `gt_view_glob`, `gt_call` (`src/lib.rs` has the exact request/response layout). The registry keeps
the last 8 trees; the bridge evicts and frees its own handles too.

## Build

Linux (the host):

    python common/scripts/game_tree_native.py compila

The shared library goes to `common/cache/game_tree/game_tree.so`; the release/exe also looks beside the module and
in `_MEIPASS`. Windows (with Rust and the MSVC build tools):

    python common/scripts/game_tree_native.py compila --saida=common/cache/game_tree

or `cargo build --release --lib --manifest-path common/native/game_tree/Cargo.toml` with
`--target x86_64-pc-windows-msvc` on a host with the MSVC/SDK import libraries (`game_tree.dll`).

## Tests and proofs

    cd common/native/game_tree && cargo test --release
    python common/scripts/memo_confere.py <map.w3x>          # GameFiles old/new, map names/read/valid, fdf_lint
    python common/scripts/modos_graficos_native.py --confere <map.w3x>   # modos_graficos scan native/Python
    python common/scripts/lint_native_confere.py --itens <map.w3x>      # fdf_lint and check_items
