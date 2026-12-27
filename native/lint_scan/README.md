# lint_scan

The native kernels of `local_branch_audit` and `fdf_lint`, in Rust with no dependencies:

- `lba`: the `local_branch_audit.analisa_texto` scan (the comment/string mask, lines, block stack, local variables,
  categories, call-graph closure and the limit), returning the same findings/order as the Python; the caller builds
  the exact `OrderedDict`s (the `texto` field comes from the raw line in Python, so non-ASCII source text stays
  exact). Any script whose masked code is not ASCII (or whose masking would move a line break) returns fallback so
  the Python runs it as before.
- `fdf`: `fdf_lint.definitions` (the lowercase frame/string/texture MainFrame names) and the parse/rules of
  `fdf_lint.lint_text` that need no callbacks (`fdf_braces`, `fdf_missing_comma`, `fdf_text_font`, `fdf_keyword`,
  `fdf_frame_type`, `fdf_hierarchy`, `fdf_duplicate_mainframe`), plus the includes and inherits the caller resolves
  against the map/game and turns into `fdf_include_missing`/`fdf_inherits_missing`. A non-ASCII token that needs a
  case fold returns fallback and the Python runs that file.

The Python caller is `common/scripts/lint_native.py`; `LINT_NATIVO=0` disables the library and
`LINT_NATIVO=<path>` picks one. Without the library (or with an old one), `local_branch_audit` and `fdf_lint` run
the original Python.

The C ABI (`src/lib.rs`): `lint_scan_versao`, `lint_scan_lba`, `lint_scan_fdf_defs`, `lint_scan_fdf_lint`; the
response is a small little-endian binary packet, written into the caller's buffer (`-1` asks for a bigger one, `-2`
means fallback to Python).

## Build

Linux (the host):

    python common/scripts/lint_native.py compila

The output goes to `common/cache/lint_scan/lint_scan.so` (the release/exe also looks beside the module and in
`_MEIPASS`); copy the `.dll`/`.so` into the release or let the integration build it from `common/native/lint_scan`.

Windows (with Rust and the MSVC build tools):

    python common/scripts/lint_native.py compila --saida=common/cache/lint_scan

From Linux without the Windows SDK, the crate can be cross-built with `cargo build --release --target
x86_64-pc-windows-msvc` once the MSVC/SDK import libraries are available (`xwin splat` plus `lld-link`), or on the
Windows machine itself.

## Tests and proofs

    cd common/native/lint_scan && cargo test
    python common/scripts/lint_native_confere.py [--itens] <map.w3x> ...

`lint_native_confere.py` compares native and Python on synthetic texts (Lua/JASS branches, closures, limits,
markers, FDF rules with resolve/known), on all game FDFs (`game_frame_names` and `lint_text`), and on each map
(`local_branch_audit.reforged_items`/`analisa_texto` and `fdf_lint.lint`; `--itens` also the whole
`reforged_check.check_items` JSON), printing both times.
