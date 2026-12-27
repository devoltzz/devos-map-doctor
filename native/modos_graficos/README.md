# modos_graficos

The native kernels of `common/scripts/modos_graficos.py` (`scan`/`Analysis`/`references`), in Rust with no
dependencies:

- `paths`: `norm`, `forms`, `_model_paths` (ASCII; the Python bridge keeps non-ASCII paths on the Python rules).
- `objrefs`: the object-data stage of `references` (merge the classic and skin object files, `custom`/`nvars`,
  `_model_paths`, the `looks_like_art` filter and the base-model flags), plus `objects` for one file.
- `slk`: `_slk_rows` (ASCII SLKs), the cells as `slk_cols.celulas` reads them.
- `ini`: `_ini_files` (ASCII profile text, `[section]`, `file=`, `file:sd|hd|de=`).
- `analysis`: the three-mode `Analysis` BFS (`missing`, `where`, `nowhere`, `examined`), over the layers' answers
  (`Layers.find` per path in Python) and the game-model cache (`cache`).
- `ini`/`objrefs`/`analysis`/`slk`/`paths` refuse a request they cannot reproduce exactly (a non-ASCII text, a
  malformed file, a number out of range) and the caller runs the Python for that piece.

The Python caller is `common/scripts/modos_graficos_native.py`; `MODOS_NATIVO=0` disables the library and
`MODOS_NATIVO=<path>` picks one. Without the library (or with an old one), every caller runs the original Python.
The `Layers` lookup itself stays in Python (direct candidate lookups in the CASC dict, no 175k-path scan).

## Build

Linux (the host):

    python common/scripts/modos_graficos_native.py compila

The output goes to `common/cache/modos_graficos/modos_graficos.so` (the release/exe also looks beside the module and
in `_MEIPASS`); copy the `.dll`/`.so` into the release or let the integration build it from `common/native/modos_graficos`.

Windows (with Rust and the MSVC build tools):

    python common/scripts/modos_graficos_native.py compila --saida=common/cache/modos_graficos

From Linux without the Windows SDK, the crate can be cross-built with `cargo build --release --target
x86_64-pc-windows-msvc` once the MSVC/SDK import libraries are available, or on the Windows machine itself.

## Tests and proofs

    cd common/native/modos_graficos && cargo test
    python common/scripts/modos_graficos_native.py --confere                 # synthetic kernels vs Python rules
    python common/scripts/modos_graficos_native.py --confere <map.w3x> ...  # full scan dicts, both processes

`--confere` checks norm/forms/_model_paths, SLK rows, ini files, object files, `object_refs` and (on maps) the whole
`scan` dict in two fresh processes (`MODOS_NATIVO=0` vs the library), printing both times.
