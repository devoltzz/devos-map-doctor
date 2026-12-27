# blood_kernels

The Doctor's hot kernels in Blood:

- `bk_names_initial`: the initial candidate search of `mpqnames.nomes_derivados` (the `numerados` names, the extra
  candidates, the unique-byte-order filter, the `chaves` skip, the `teto` cut and the MPQ hash-pair lookup, with the
  prefix hash state and the suffix/extras lists shared; the output normalizes `/` to `\` as the Python reference).
- `bk_names_numerados`: the numeric part of that search (`numerados(prefixos, exts)` against the hash pairs) without
  the merge/chaves/teto: every hit, with the prefix hash state and the suffix list shared; the Python caches the hits
  per Archive and applies the same chaves/teto rules.
- `bk_names_icones`: the icon twins of `mpqnames.gemeos_de_icone` (the nucleus/prefix/folder/extension rules, the
  per-name dedup and the MPQ hash-pair lookup) for every image name in one call; returns the total candidates and the
  hits. The Python caller keeps the cutoff/fallback and the acceptance by content (`testa`).
- `bk_prefixos_caminho`: the path-prefix literals of `mpqnames.prefixos_de_caminho` (`RX_LITERAL`, `lua_literal` and
  `RX_PREFIXO`/`RX_TEM_EXT` over the script bytes), with the same matches as the Python.
- `bk_names_lookup`: the hash-pair filter of `mpqnames._com_entrada` (indices of the names whose MPQ pair is in the
  table, in order).
- `bk_names_varredura`: the cross-directory scan of `mpqnames.varredura_cruzada` (pastas x bases, the `ja` skip, the
  `teto` cut and the hash-pair lookup; returns the hit indices and the processed count).
- `bk_ids_embaralhados`: the object-file parse/roundtrip validation and the script rawcode-sum scan of
  `desprotege.ids_embaralhados`.
- `bk_runtime_static`: the static part of `runtime_names.file_names` over the native `jass_parse_tree` stream (walk,
  call classification, templates/substitution, `_ue` and string unescaping), without decoding the Python tree.
- `bk_obj_le`: the object-file reader of `objetos.le_objetos_bytes`/`objbin.le` (versions 1, 2 and 3, with or
  without levels and the end id, converting each record to the compact response of `blood_native.obj_le`; the v3
  sets are interleaved in the file and emitted as all pairs first, then the modifications).
- `bk_obj_escreve`: the inverse writer of `objetos.escreve_objetos_bytes`, rebuilding the record sets and end ids from
  the same compact records; `objetos` and `objbin` share a process LRU (`blood_native.CacheBytes`) of parsed files.

The Python caller is `common/scripts/blood_native.py`; without the library every caller keeps the original Python.

## Build

Linux (the host, or `--target linux-x64`):

    BLOOD_CPU=generic blood build --emit cdylib -o common/cache/blood_kernels/blood_kernels.so

Windows on a Windows machine with Blood, Clang and the MSVC build tools:

    blood build --target windows-x64 --emit cdylib -o blood_kernels.dll

From Linux without the Windows SDK, `xwin splat` provides the MSVC/SDK import libraries; put them in a
`vendor/win64` folder of a temporary copy of this package, add
`windows: Link { lib_dirs: ["vendor/win64"] }` to the `ffi` field of `package.blood`, and run the same
`blood build --target windows-x64 --emit cdylib`. Do not commit the vendor libraries.

## Tests and proofs

    cd common/native/blood_kernels && blood test
    python common/scripts/blood_native_confere.py [<map.w3x> ...]

`--confere` compares Blood and the Python on synthetic object files (parse and write, versions and levels), scripts,
candidate lists and hash tables, numeric candidates, icon twins, path-prefix literals, lookups and cross-directory
scans, on `runtime_names.file_names` cases (literals, escapes, comments, templates, params, locals, globals, frame
names and the limits) and, on each map, the full `desprotege._nomes_do_mapa`, `desprotege.ids_embaralhados` and
`runtime_names.file_names` (two fresh processes, `DOCTOR_BLOOD=0` and `DOCTOR_BLOOD=1`). `blood test` covers hashes,
rawcodes, radix sort, the object read/write kernels, the name candidates/numerados/icones/lookup/scan, the path-prefix
literals and the runtime static analysis (16 tests).
