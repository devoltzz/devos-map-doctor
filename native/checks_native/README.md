# checks_native

The native kernels of the small Reforged checks (`reforged_check.check` / `check_items`) in Rust, with no dependencies:

- `spelled`: `native_loader._spelled_texts` — the texts a script spells in 32-bit integer constants (`0x...` / `$...`),
  the same loop, `_cut` and `_same_place` rules as the Python.
- `aicalls`: `native_loader.RX_AI_CALL` — the AI script names a map starts (`StartCampaignAI` / `StartMeleeAI`), the
  same matches in order.
- `blp`: `blp_check._sof_size` (the JPEG SOF marker walk), the byte-only part of `blp_check.check` (the same
  issues in the same order) and `jpeg_alpha_flat`: a conservative proof that the 4th component of a baseline
  interleaved 4-component JPEG has only a constant DC coefficient, so `blp_check._jpeg_alpha_opaque` can skip Pillow
  on that flat alpha band (anything else returns unknown and Pillow decides; the extra-level `_jpeg_decodes` stays in
  Python and a file that needs it falls back to the Python check).
- `objects`: `disabled_icons.object_strings` filtered by a set of 4-byte fields (the icon fields), versions 1-3, the
  sets of the Reforged editor; a malformed file is refused so the Python generator raises its own error after the same
  partial yields.
- `literals`: `model_paths._script_literals` candidates — the JASS/Lua string literals that may end in `.mdl`/`.mdx`
  and are not joined by `+`/`..`; the Python caller still applies `RX_EXT` and the unescape of each literal.
- `citations`: `model_names.RX_CITED_ANY_B.finditer` (case-insensitive `.mdl`/`.mdx`, the 3..180 path chars proposal),
  with an optional high-byte filter (the PR #9 non-UTF-8 names).

The Python bridge is `common/scripts/checks_native.py`; `CHECKS_NATIVO=0` disables the library and `CHECKS_NATIVO=<path>`
picks one. The library is found beside the bridge (the exe, the release), in `common/cache/checks_native/` (the acervo)
or in the exe's `_MEIPASS`.

## Build

Linux (the host):

    python common/scripts/checks_native.py compila

The output goes to `common/cache/checks_native/checks_native.so`.

Windows (with Rust and the MSVC build tools):

    python common/scripts/checks_native.py compila --saida=common/cache/checks_native

The C ABI is `checks_native_versao()` and `checks_native_call(op, req, req_len, out, cap) -> i64`; requests and
responses are little-endian length-prefixed byte strings and numbers. Any refused request returns -2 / a fallback
status and the Python caller runs exactly as before.

## Tests and proofs

    cd common/native/checks_native && cargo test
    python common/scripts/checks_native_confere.py [<map.w3x> ...]

`checks_native_confere.py` checks every op on synthetic cases (randomized constants, AI calls, JPEG marker walks, BLP
variants, object files versions 1-3 and mutations, literals, citations) and the public callers on the real maps
(`FNF_RPG_J_76_Reforged.w3x` and its 1.36.1 build by default), native against Python, plus the `kk_textures` and
`xor4` changes against their full-read references.
