# The command line: the jobs of the window run from a terminal, with the flags the page shows.
import json
import os
import sys
import time


USAGE = '''Devo's Map Doctor {version}, command line
Devo's Map Doctor is free. If you paid for it, you were scammed.
Official download: https://github.com/devoltzz/devos-map-doctor

usage: doctor <command> <map> [options]

<map> is a map (.w3x, .w3m), a campaign (.w3n) or an art package (a .mix, .asi or .dll with an MPQ inside, a .mpq,
a .w3mod, an .xmpq): a package is read as data, never run; diag, files and extract work on it. The Moon Java AoS
containers (.xw3x map, .xmpq pack) are unpacked automatically and read the same way.

  diag <map>                      what protects the map and what the World Editor needs (a package: what it carries)
  fix <map> [steps] [extras]      Fix map: saves <map>_fixed.w3x; on an art package with MHEC models (StarWE/MemHack)
                                  it saves <package>_fixed.mix with them as normal MDX; --plugin=<map>: the map
                                  whose MemHack plugin has their key (by default the key of a map the Doctor read)
                                  ; with models and images under a 16-byte XOR (a .asi) it saves
                                  <package>_fixed.asi with them decoded
  editor <map> [steps] [extras] [--editor-version=<v>]
                                  Open in World Editor: saves <map>_editor.w3x; --editor-version: the World
                                  Editor to open it in, reforged (the default), 1.24 to 1.29 (keeps the map's
                                  version), jn (the JassNative Editor: keeps the 1.27 version, with that editor's
                                  own trigger functions and variable types), or auto (the version the map was
                                  saved for)
  port <map> [--to=<version>] [--package=<name>] [--icons] [--textures] [--keep-memory] [--balance-numbers]
       [--strip-indent]
       (the icons and the textures are on, as in the window: --no-icons, --no-textures)
       [--remove-game-files] [--lossy] [--classic-effects] [--start-on-loading-screen] [--keep-b0]
       [--editor-copy] [--no-tmo] [--tmo-save=local|server]
                                  Port to Reforged (KK and M16 maps): saves <map>_reforged.w3x and the report;
                                  --to=<version>: to another version of the classic game instead (1.24a to
                                  1.29.2; newer or older than the map, a Reforged map included; no platform, no
                                  Lua), or to Reforged 2.0.4 (--to=2.0.4: a map made for a newer Reforged, Lua
                                  too): saves <map>_<version>.w3x;
                                  --package: the art packages the map needs, comma separated, the first wins (a
                                  .mix, .asi, .dll or .mpq, a .zip of the map's art, or a folder of loose files the
                                  map read from the game folder with "Allow Local Files");
                                  --remove-game-files: the map's images and models with the path of a game file
                                  (they replace the game's own; counted in the report either way) come out;
                                  --keep-b0: a map with the B0 loader keeps it (by default the loader is turned
                                  off and the report lists its encrypted Lua modules);
                                  --lossy: a map still above 512 MiB after the lossless shrink gets its biggest
                                  textures halved and its WAV sounds mono at 22 kHz until it fits;
                                  --classic-effects: the game's own effect models the map uses keep their classic
                                  (SD) look, copied into the map under new names with the references rewritten
                                  (Reforged shows their HD variant, another effect for many spells);
                                  --editor-copy: the ported map also goes through Open in World Editor in the
                                  same job: saves <map>_reforged_editor.w3x too (the one to open in the World
                                  Editor; the ported map is the one to play);
                                  a map that talks to the Korean TMO launcher gets it emulated: login and server
                                  time answered, and the save as the map's script calls for (its own save file
                                  when it has one and a switch to the server, else the server save kept on this
                                  PC); a map that already runs on Reforged gets only that. --no-tmo leaves the
                                  launcher calls as they are; --tmo-save=local|server picks the save instead
  check <map> [--game=<version>]  Runs on Reforged? (what crashes or misses on 3.0, and the threads of a JASS script's
                                  start that do more work than the game lets one thread do, the script lines that
                                  change the game for one player only); --game=1.27 (or
                                  --version=1.27) checks an older game instead: 1.24a to 1.28.5 and 1.29.2
  cheatpacks <map>                the cheat packs the map takes, with their options
  cheat <map> --pack=<id> [--set <key>=<value> ...] [--strip-indent] [--durable]
                                  adds a cheat pack: saves <map>_<pack>.w3x; --durable: also a readable copy in
                                  the map's triggers, so the pack can survive a save in the World Editor
  qol <map>                       what the map has for each quality of life edit
  qol <map> [--xp=<x>] [--gold=<x>] [--lumber=<x>] [--drop=<x>] [--craft=<x>] [--respawn=<x>] [--creep=<x>]
            [--noshake] [--noshake-off] [--reveal] [--vip] [--qwer] [--strip-indent]
                                  the quality of life edits (multipliers; --respawn=0.5 halves the hero revive
                                  time, --creep=0.5 the monster respawn time; --qwer: the heroes' abilities on
                                  Q W E R, in the object data): saves <map>_qol.w3x
  translation groups <map>        the files the texts come from
  translation export <map> <file.json|file.html> [--only=<group>,...] [--images]
  translation check <map> <file>  checks a translated file against the map (apply it: fix --translation=<file>)
  translation override <map> <file>
                                  for a map that must stay the original (M16 rooms): the translation in an archive
                                  of its own, saves <map>_translation.mpq with only the files outside the map
                                  checksum (the script's texts stay); a .mix loader the Doctor does not make must
                                  open it above the map (priority 17 or more), and only while that map is played
  translation machine <map> <file.json> [--quality=best|fast|large] [--only=<group>,...] [--images] [--keep=<file>]
                                  translates the texts into English on this computer (an open translation model,
                                  downloaded the first time) and checks the file against the map; --quality=large:
                                  an AI translator (Hy-MT3 on llama.cpp, ~1.4 GB, much slower; the graphics card
                                  when there is one); --keep: a
                                  translation file of the map whose filled texts stay, only its empty ones are
                                  translated (a translation done in parts)
  --images (export, machine): the text drawn in the map's images too (read by OCR; the import redraws them)
  files <map>                     the files inside the map (an unnamed one as #<block>)
  extract <map> <name>... [--to=<folder>]
  extract <map> --all [--to=<folder>]
                                  every file, at its path (the unnamed ones in a folder named unnamed)
  extract <map> --models [--to=<folder>]
                                  every model with the textures and emitter models it needs, at the paths the
                                  models cite (a viewer opens them); what only the game has is listed
  extract <map> --source [--to=<folder>] [--game=<folder>]
                                  an xmload map (a luahelper.tga DLL) as readable text: its compiled Lua modules
                                  decompiled, its JASS, its loader, and what its DLL holds; --game=<a Warcraft III
                                  1.27a folder, with game.dll and Storm.dll> also writes the natives the DLL
                                  registers (dll/natives_map.txt)
  script <map> [--to=<file>]      the map script (printed, or saved)
  script <map> --lua              the JASS script converted to Lua: saves <map>_lua.w3x (the game 1.31 or later);
                                  lists what only the game decides: test the map in game
  rawcodes <map>                  the object ids with their names
  recipes <map> [--out=<file>] [--all]
                                  the item recipes the script makes (result = ingredients, with ids and names);
                                  --out writes them: .txt (one per line), .json or .csv by the extension;
                                  --all also lists one item for another and the blocks that make several items
  guide <map> [--sections=<s>,...] [--out=<file.html>] [--review=<file.md>]
                                  a player guide as one web page made from what the map says (quests, recipes,
                                  where items come from, shops, heroes, chat commands and choices, the minimap with
                                  pins): saves <map>_guide.html and prints the review; --sections: quests, items,
                                  heroes, modes, atlas (none given: all); --review also saves the review
  card <map>                      name, author, players, loading screen
  compare <map> <other map>       what differs between two maps
  export-models <map> [<map>...] [--target=reforged|reforged204|classic] [--to=<file.zip>]
                                  every model free to use: protections undone, crash fixes, written for the game
                                  (reforged: 3.0, as it is; reforged204: up to version 1200; classic: 1.24 to 1.31,
                                  MDX 800 and BLP), one folder per model with its textures, in one zip (none given:
                                  <map>_models.zip); MANIFEST.json in it says what was done to each model
  diagnose <map> [--all]          the diagnostic copy: saves <map>_diag.w3x, which writes a log to
                                  CustomMapData\\DevosMapDoctor while it is played (--all: every function marked)
  diagnose <map> --init           the same, and every step of the load marked in its own file (a load that hangs)
  log [<file.pld>|<folder _init>] reads the log of a diagnostic copy (none given: the newest one the game wrote)
  replay [<file.w3g>|<folder>]    reads a replay: the players, chat, who left, sync and frame events, the checksums
                                  (none given: lists the replays the game kept)
  replay-compare <a.w3g> <b.w3g>  the first turn where the two games' state checksums differ (a desync)
  save <file.w3z|file.w3v> [--to=<folder>]
                                  reads a save game or a campaign save (the container, the map, the game); --to
                                  writes its parts
  savecode <map> [--name=<player>]
                                  the map's save/load system: its commands, what it accepts and what its code keeps
                                  (the map's own save and load run here)
  savecode <map> --read=<code>|--read-file=<file> [--name=<player>]
                                  what a save code (or a save file) holds, read by the map's own load
  savecode <map> --make=<state.json> [--name=<player>] [--to=<file>]
                                  the code the map's own save makes for that state (hero, level, items, gold...),
                                  checked by its own load; --to writes it (the save file of a file system)
  crash [<folder|Crash.txt|War3Log.txt>] [--map=<map>]
                                  reads the game's crash report or log (none given: lists the crash reports);
                                  the stack frames (function, class) when the installed game is the same build;
                                  --map: counts that map's files at the game's own paths

Steps of fix / editor (none given: the defaults the window ticks for this map; --no-<step> drops one):
  --unprotect --fake-files --listfile --ids --data --script-back --editor-files --counts --doodads
  --gui-triggers --script-objects --safe-units --identical-textures
  --jrp-open (KK CAME container: open the JRP1 models and textures; on by default)
  --keep-platform-data (KK CAME container: also keep the platform loader and the encrypted container, so the copy
                        still starts on the KK platform; off by default, adds to the default steps; about twice as big)
  --ehta-lua (KK CAME container: open the Lua game of the EHTA package into readable .lua files under ehta\\; on by
              default)
  --platform (turn off the StarWE/MemHack platform integrity check)
  --xor-art (decode the models and textures under the platform plugin 16-byte XOR)
  --webp-art (convert textures stored as WebP images to real BLP/TGA)
  --xm-unpack --xm-keep-package --xm-open --xm-script (xmload maps: unpack game.pkg, keep it too, open encrypted
              files, or restore the real script)
  --lua-reforged (replace the DLL Reforged cannot load with the Port's Lua route)
Extras of fix / editor (fix turns on by itself the ones the window ticks when its check finds them: --models
  --model-names --data-pointers --kk-textures --green-icons --console-sides --fix-attributes --fix-graphics-modes
  --fix-requirements --fix-model-paths --fix-fdf --strip-comment-blocks; --no-<extra> leaves one out; the others are
  off unless given):
  --models --model-names --portraits --data-pointers --kk-textures --green-icons --console-sides --uabi --preload
  --single-player --shrink --shrink-lossy --translation=<file> --translation-keep --strip-indent
  --translation-layers[=<locale>]
                           with --translation: one map for two languages, the translation as the default text and
                           the map's own text kept for a game in its language (koKR, zhCN, ruRU...; alone: told from
                           the texts). Not tested in the game
  --fix-attributes --remove-game-files --remove-game-copies --fix-requirements --fix-model-paths --fix-fdf
  --null-handles --minify --strip-comment-blocks
  --slk-objects --fix-graphics-modes
  --portraits=stamp|upgrade --shrink-models --shrink-models-lossy --lobby-image=<picture>
  --fix-attributes         redo the file checksums
  --remove-game-files      take out the map files that replace the game's own (needs the game installed)
  --remove-game-copies     only the ones that are byte-for-byte copies of the game's file (needs the game installed)
  --fix-requirements       unlock abilities and items that require a tech the map lacks
  --fix-model-paths        point model paths that name no file at the one model of the map with that name
  --fix-fdf                fix frame file lists
  --null-handles           null handle locals (JASS)
  --minify                 shrink the JASS script
  --strip-comment-blocks   remove the comment blocks the tool recognizes from the scripts (the rest byte for byte)
  --slk-objects            make the editor object files from the SLK tables of an optimized map (needs the game)
  --fix-graphics-modes     copy into the map the game files that only some graphics modes have (Classic,
                           Reforged, Definitive Edition), as many as fit below 512 MB (needs the game)
  --portraits=stamp|upgrade  the black portrait fix with the model version 1800 (stamp), or also the 3.0 layout
                           (upgrade): untested in game, try one hero first
  --shrink-models          models smaller without loss; --shrink-models-lossy also drops animation keys that change
                           a movement by less than 0.05 units or a rotation by less than 0.002 rad
  --lobby-image=<picture>  your own lobby image (the minimap moves to war3mapMap_ingame.blp); untested in game
  --shrink-lossy           the shrink, and if the map is still above 512 MiB its art made smaller until it fits

--strip-indent (fix, editor, port, cheat, qol): the script without the spaces and tabs that start its lines

Everywhere: --json (what the job returned), --quiet (no progress), --help, --version
--json-schema (or: doctor schema)  the --json contract: each command's options and result keys, versioned by the
                                   "schema" number every --json result carries (readme/CLI.md)
'''

STEP_FLAGS = {'mpq': 'unprotect', 'fake_list': 'fake-files', 'fake_list': 'fake-files', 'listing': 'listfile',
              'listing': 'listfile', 'ids': 'ids', 'unprotection': 'unprotect', 'unprotection': 'unprotect',
              'script_restore': 'script-back', 'script_restore': 'script-back',
              'editor_only_files': 'editor-files', 'editor_only_files': 'editor-files',
              'inflated_counts': 'counts', 'inflated_counts': 'counts', 'invalid_doodads': 'doodads',
              'invalid_doodads': 'doodads', 'gui_triggers': 'gui-triggers', 'script_objects': 'script-objects',
              'safe_units': 'safe-units',
              'readable_names': 'readable-names', 'readable_names': 'readable-names',
              'jrp_open': 'jrp-open', 'keep_platform_data': 'keep-platform-data',
              'ehta_lua': 'ehta-lua',
              'platform': 'platform', 'platform': 'platform',
              'xor_art': 'xor-art', 'webp_art': 'webp-art',
              'xm_unpack': 'xm-unpack', 'xm_unpack': 'xm-unpack',
              'xm_keep_package': 'xm-keep-package', 'xm_keep_package': 'xm-keep-package',
              'xm_open': 'xm-open', 'xm_open': 'xm-open',
              'xm_script': 'xm-script', 'lua_reforged': 'lua-reforged'}
ADDON_STEPS = frozenset(['keep-platform-data'])
EXTRA_FLAGS = {
    'models': 'models',
    'model-names': 'model_names',
    'portraits': 'portraits',
    'data-pointers': 'data_pointers',
    'kk-textures': 'kk_textures',
    'green-icons': 'disabled_icons',
    'console-sides': 'console_sides',
    'uabi': 'uabi',
    'preload': 'preload',
    'single-player': 'single_player',
    'strip-indent': 'strip_indent',
    'fix-attributes': 'attributes',
    'remove-game-files': 'game_overrides',
    'fix-requirements': 'requirements',
    'fix-fdf': 'fdf',
    'null-handles': 'null_handles',
    'minify': 'minify',
    'slk-objects': 'slk_objects',
    'fix-graphics-modes': 'graphics_modes',
    'fix-model-paths': 'model_paths',
    'strip-comment-blocks': 'comment_blocks',
}
EDITOR_EXTRAS = ('single-player', 'translation', 'strip-indent')
OUTCOME_CODE = {'ok': 0, 'nothing': 0, 'partial': 3, 'failed': 1}


class UsageError(Exception):
    pass


class _Opts(dict):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.seen = set()

    def get(self, k, d=None):
        self.seen.add(k)
        return super().get(k, d)

    def __getitem__(self, k):
        self.seen.add(k)
        return super().__getitem__(k)

    def __contains__(self, k):
        self.seen.add(k)
        return super().__contains__(k)


def parse(argv):
    pos, opts = [], _Opts()
    i = 0
    while i < len(argv):
        a = argv[i]
        if a in ('-h', '--help'):
            opts['help'] = True
        elif a == '--set':
            if i + 1 >= len(argv):
                raise UsageError('--set needs <key>=<value>')
            opts.setdefault('set', []).append(argv[i + 1])
            i += 1
        elif a.startswith('--'):
            name, eq, value = a[2:].partition('=')
            if eq:
                opts[name] = value
            elif name.startswith('no-'):
                opts[name[3:]] = False
            else:
                opts[name] = True
        else:
            pos.append(a)
        i += 1
    return pos, opts


def step_flag(key):
    if key.startswith(('data:', 'dados:')):
        return 'data'
    if key in ('duplicate_textures', 'duplicate_textures'):
        return 'identical-textures'
    return STEP_FLAGS.get(key) or key.replace('_', '-').replace(':', '-')


def pick_steps(steps, action, opts):
    mine = [s for s in steps if s['action'] == action]
    known = set(step_flag(s['key']) for s in mine)
    named = [f for f in sorted(known) if opts.get(f) is True and f not in ADDON_STEPS]
    addons = [f for f in sorted(known) if opts.get(f) is True and f in ADDON_STEPS]
    out = {}
    for s in mine:
        flag = step_flag(s['key'])
        if s['locked']:
            out[s['key']] = s['applies']
        elif flag in addons:
            out[s['key']] = s['applies']
        elif named:
            out[s['key']] = s['applies'] and flag in named
        else:
            out[s['key']] = s['applies'] and s['on'] and opts.get(flag) is not False
    return out


DEFAULT_EXTRAS = (
    ('models', 'models', 'models'),
    ('model-names', 'model_names', 'model_names'),
    ('data-pointers', 'data_pointers', 'data_pointers'),
    ('kk-textures', 'kk_textures', 'kk_textures'),
    ('green-icons', 'disabled_icons', 'disabled_icons'),
    ('fix-attributes', 'attributes', 'attributes'),
    ('console-sides', 'console_sides', 'console_sides'),
    ('fix-graphics-modes', 'graphics_modes', 'graphics_modes'),
    ('fix-requirements', 'requirements', 'requirements'),
    ('fix-model-paths', 'model_paths', 'model_paths'),
    ('fix-fdf', 'fdf', 'fdf'),
    ('strip-comment-blocks', 'comment_blocks', 'comment_blocks'),
)


def default_extras(path, opts, run):
    wanted = [x for x in DEFAULT_EXTRAS if opts.get(x[0]) is not False]
    if not wanted:
        return {}
    try:
        r = run({'task': 'reforged', 'map': path}) or {}
    except Exception as e:
        sys.stderr.write('doctor: the check that picks the default extras failed (%s): none of them runs\n' % e)
        return {}
    return dict((key, True) for _flag, found, key in wanted if ((r.get(found) or {}).get('fixable')))


def pick_extras(action, opts):
    extras = {}
    for flag, key in EXTRA_FLAGS.items():
        if opts.get(flag) is True and (action == 'fix' or flag in EDITOR_EXTRAS):
            extras[key] = True
    if action == 'fix' and opts.get('remove-game-copies') is True and not extras.get('game_overrides'):
        extras['game_overrides'] = 'identical'
    if opts.get('translation') is True:
        raise UsageError('--translation needs =<file>')
    if isinstance(opts.get('translation'), str):
        if not os.path.isfile(opts['translation']):
            raise UsageError('no such translation file: %s' % opts['translation'])
        extras['translation'] = os.path.abspath(opts['translation'])
        if opts.get('translation-keep') is True:
            extras['translation_keep'] = True
        if opts.get('translation-layers') is True or isinstance(opts.get('translation-layers'), str):
            if (
                opts['translation-layers'] is not True
                and opts['translation-layers'] not in TRANSLATION_LAYERS['values']
            ):
                raise UsageError('--translation-layers takes a game language: %s' %
                                 ' '.join(TRANSLATION_LAYERS['values']))
            extras['translation_layers'] = opts['translation-layers']
    if isinstance(opts.get('portraits'), str) and action == 'fix':
        if opts['portraits'] not in ('stamp', 'upgrade'):
            raise UsageError('--portraits takes stamp or upgrade (or nothing)')
        extras['portraits'] = opts['portraits']
    if (opts.get('shrink-models') is True or opts.get('shrink-models-lossy') is True) and action == 'fix':
        extras['shrink_models'] = {'lossy': opts.get('shrink-models-lossy') is True}
    if opts.get('lobby-image') is True:
        raise UsageError('--lobby-image needs =<picture>')
    if isinstance(opts.get('lobby-image'), str) and action == 'fix':
        if not os.path.isfile(opts['lobby-image']):
            raise UsageError('no such picture: %s' % opts['lobby-image'])
        extras['lobby_image'] = os.path.abspath(opts['lobby-image'])
    if (opts.get('shrink') is True or opts.get('shrink-lossy') is True) and action == 'fix':
        extras['shrink'] = {'recompress': True, 'blp': True, 'dedup': True}
        if opts.get('shrink-lossy') is True:
            extras['shrink']['lossy'] = True
    return extras


def _clock(s):
    s = int(s or 0)
    return '%d:%02d' % (s // 60, s % 60)


class Out:
    def __init__(self, quiet):
        self.quiet = quiet
        self.err = sys.stderr
        self.tty = hasattr(self.err, 'isatty') and self.err.isatty()
        self.last = ''
        self.shown = ''
        for stream in (sys.stdout, sys.stderr):
            try:
                stream.reconfigure(encoding='utf-8', errors='replace')
            except (AttributeError, ValueError):
                pass

    def event(self, ev):
        if not self.quiet and ev.get('type') == 'mt_log':
            self.mt_log(ev)
            return
        if self.quiet or ev.get('type') != 'progress':
            return
        label = str(ev.get('label') or '').strip()
        if not label:
            return
        line = label + (' %d/%d' % (ev['done'], ev['total']) if ev.get('total') else '')
        if self.tty:
            if line == self.shown:
                return
            self.shown = line
            self.err.write('\r\x1b[2K' + line[:100])
        else:
            if label == self.last:
                return
            self.err.write(label + '\n')
        self.last = label
        self.err.flush()

    def mt_log(self, ev):
        if not getattr(self, 'mt_device', None):
            self.mt_device = ev.get('device') or '?'
            self.err.write(('\r\x1b[2K' if self.tty else '') + 'Translating with %s on %s\n' % (
                ev.get('engine'), self.mt_device))
            self.shown = ''
        if not self.tty:
            return
        eta = ev.get('eta')
        line = 'Translating %d/%d  %.1f/s now, %.1f/s average  %s gone%s' % (
            ev.get('done') or 0, ev.get('total') or 0, ev.get('rate') or 0, ev.get('avg') or 0,
            _clock(ev.get('elapsed')), '' if eta is None else ', %s left' % _clock(eta))
        self.shown = self.last = line
        self.err.write('\r\x1b[2K' + line[:100])
        self.err.flush()

    def done(self):
        if self.tty and self.last and not self.quiet:
            self.err.write('\r\x1b[2K')
            self.err.flush()
        self.last = self.shown = ''


def print_lines(lines):
    for style, text in lines or []:
        if style == 'title':
            print('== %s' % text)
        elif style == 'subtitle':
            print('-- %s' % text)
        else:
            print(text)


def _mhec_line(r):
    m = r.get('mhec') or {}
    if m.get('decoded'):
        print('%d models in the StarWE/MemHack format written as normal MDX.' % m['decoded'])
    if m.get('failed'):
        print('%d models in the StarWE/MemHack format left as they are: no key opens them (the map that carries '
              'their plugin has it).' % m['failed'])


def _d7rs_line(r):
    d = r.get('d7rs') or {}
    if d.get('decoded'):
        print("%d files encrypted by the map's Lua engine (D7RSC001) written as the files they hold." % d['decoded'])
    if d.get('failed'):
        print("%d files encrypted by the map's Lua engine (D7RSC001) left as they are: no key in the map opens them, "
              'or they have no name.' % d['failed'])


def _webp_line(r):
    w = r.get('webp') or {}
    if w.get('converted'):
        print('%d textures stored as WebP images written as real BLP/TGA.' % w['converted'])
    if w.get('failed'):
        print('%d textures stored as WebP images left as they are: they do not decode.' % w['failed'])


def print_changes(changes):
    files = (changes or {}).get('files') or []
    if files:
        print('\nWhat changed:')
        width = min(40, max(len(str(f.get('file', ''))) for f in files))
        for f in files:
            print('  %-*s  %-10s  %s' % (width, f.get('file', ''), f.get('how', ''), f.get('why', '')))
    for note in (changes or {}).get('notes') or []:
        print(note)


def show(command, r):
    if command == 'replay list':
        for x in r.get('replays') or []:
            print('%s  %s  %d bytes' % (x.get('path'), x.get('kind'), x.get('bytes') or 0))
        return
    if command == 'replay compare':
        print(r.get('text') or r.get('error') or '')
        return
    if command in ('log', 'crash', 'replay'):
        print(r.get('text') or r.get('error') or '')
        return
    if command in ('savecode', 'savecode read', 'savecode make'):
        print_lines(r.get('lines'))
        if command == 'savecode':
            for k in ('heroes', 'items'):
                ids = r.get(k) or []
                if ids:
                    print('%s it accepts (%d): %s' % (k.capitalize(), len(ids), ', '.join(
                        '%s%s' % (x['id'], ' (%s)' % x['name'] if x.get('name') else '') for x in ids[:30])))
            if r.get('values'):
                print('Map values in the code: %s' % ', '.join(r['values']))
        if command == 'savecode read' and r.get('state'):
            st = r['state']
            for u in r.get('units') or []:
                print('  unit %s%s level %s xp %s str %s agi %s int %s%s' % (
                    u['type'], ' (%s)' % u['name'] if u.get('name') else '', u.get('level'), u.get('xp'),
                    u.get('str'), u.get('agi'), u.get('int'), ' in %s' % u['slot'] if u.get('slot') else ''))
                for x in u.get('items') or []:
                    print('    item %s%s charges %s' % (x['type'], ' (%s)' % x['name'] if x.get('name') else '',
                                                     x.get('charges')))
            for k, v in sorted((st.get('values') or {}).items()):
                print('  %s = %s' % (k, v))
        if command == 'savecode make':
            if r.get('code'):
                print('Code: %s' % r['code'])
            for path, text in sorted((r.get('files') or {}).items()):
                print('Save file (%s):' % path)
                print(text)
            if r.get('written'):
                print('Saved as: %s' % r['written'])
        return
    if command == 'save':
        for line in r.get('lines') or []:
            print(line)
        for p in r.get('written') or []:
            print('  ' + p)
        return
    if command == 'crash list':
        reports = r.get('reports') or []
        if not reports:
            print('No crash report in %s' % r.get('folder'))
        for x in reports:
            print('%s  %s in %s  %s' % (x.get('path'), x.get('kind'), x.get('module'), x.get('map') or ''))
        if r.get('log'):
            print('The game\'s log: %s' % r['log'])
        return
    if command in ('diag', 'fix', 'editor', 'port', 'cheat', 'qol apply', 'diagnose', 'export models', 'script lua'):
        print_lines(r.get('lines'))
        if command in ('fix', 'editor'):
            print_changes(r.get('changes'))
        if command == 'port' and r.get('report'):
            print('\nReport: %s' % r['report'])
        return
    if command == 'check':
        game = r.get('version') or '3.0'
        print('Runs on %s? %s' % ('Reforged' if game == '3.0' else 'Warcraft III ' + game, r.get('verdict')))
        made = r.get('made_for') or {}
        if made.get('label'):
            print('Made for: %s (%s)' % (made['label'], '; '.join(made.get('reasons') or [])))
        for it in r.get('items') or []:
            print('  [%s] %s' % (it.get('severity'), it.get('text')))
        return
    if command == 'cheatpacks':
        if r.get('error'):
            print(r['error'])
        print('Script: %s (%s)' % (r.get('script'), r.get('language')))
        for p in r.get('packs') or []:
            print('\n%s  %s%s  (%s)' % (p['id'], p.get('title'), '  [default]' if p.get('default') else '',
                                       p.get('needs')))
            for o in p.get('options') or []:
                print('    --set %s=%s   %s' % (o.get('key'), o.get('default'), o.get('label')))
        return
    if command == 'qol':
        if not r.get('supported'):
            print(r.get('reason') or 'The map cannot take the QoL edits.')
            return
        print('Script: %s (%s)' % (r.get('script'), r.get('language')))
        for k, v in (r.get('found') or {}).items():
            print('  %-18s %s' % (k, ', '.join(v) if isinstance(v, list) else v))
        return
    if command == 'files':
        if r.get('error'):
            print(r['error'])
        for f in r.get('files') or []:
            print('%10d  %-8s  %s' % (f.get('size') or 0, f.get('kind') or '', f.get('name')))
        for f in r.get('unnamed') or []:
            print('%10d  %-8s  #%s  (no name%s)' % (f.get('size') or 0, f.get('kind') or '', f.get('block'),
                                                   ', ' + f['ext'] if f.get('ext') else ''))
        hidden = r.get('hidden') or []
        for f in hidden:
            print('%10d  %-8s  %s' % (f.get('size') or 0, 'hidden', f.get('name')))
        print('%d files' % (r.get('total') or 0) + (', %d hidden (KK virtual MPQ): extract --all writes them under '
                                                      'hidden\\' % len(hidden) if hidden else ''))
        for note in r.get('notes') or []:
            print(note)
        return
    if command == 'rawcodes':
        if r.get('error'):
            print(r['error'])
        sys.stdout.write(r.get('text') or '')
        return
    if command == 'recipes':
        if r.get('error'):
            print(r['error'])
        sys.stdout.write(r.get('text') or '')
        return
    if command == 'guide':
        sys.stdout.write(r.get('review') or r.get('error') or '')
        return
    if command == 'translation groups':
        if r.get('error'):
            print(r['error'])
        for g in r.get('groups') or []:
            print('%-24s %5d  %s' % (g.get('key'), g.get('count') or 0, g.get('label')))
        if r.get('script_note'):
            print(r['script_note'])
        for line in r.get('script_info') or []:
            print(line)
        return
    if command == 'translation export':
        if r.get('error'):
            print(r['error'])
        else:
            print('Exported %d texts to %s' % (r.get('entries') or 0, r.get('file')))
        if r.get('script_note'):
            print(r['script_note'])
        for line in r.get('script_info') or []:
            print(line)
        return
    if command == 'translation machine':
        if r.get('error'):
            print(r['error'])
            return
        print('Translated %d of %d texts into English (%s, from %s) in %s s: %s' % (
            r.get('translated') or 0, r.get('entries') or 0, r.get('model'), r.get('language'), r.get('seconds'),
            r.get('file')))
        if r.get('kept'):
            print('  %d of them kept from the file given with --keep' % r['kept'])
        if r.get('official'):
            print("  %d of them are the game's own texts: Blizzard's official English, not machine translated"
                  % r['official'])
        for why, n in sorted((r.get('rejected') or {}).items()):
            print('  %d left in the original: %s' % (n, why))
        im = r.get('images') or {}
        if im:
            print(
                '  %d text(s) in images%s' % (im.get('entries') or 0, (': ' + im['error']) if im.get('error') else '')
            )
        c = r.get('check') or {}
        print('%d pass the checks' % (c.get('ok') or 0))
        if r.get('log'):
            from doctor.translation import machine_translate
            print('')
            for line in machine_translate.log_lines(r['log']):
                print(line)
            if r.get('log_file'):
                print('Log: %s' % r['log_file'])
        return
    if command == 'translation check':
        if r.get('error'):
            print(r['error'])
            return
        print('%d translated, %d still empty, %d rejected, %d not in this map' % (
            r.get('ok') or 0, r.get('empty') or 0, len(r.get('rejected') or []), len(r.get('unknown') or [])))
        for x in (r.get('rejected') or [])[:20]:
            print('  rejected: %s' % (x if isinstance(x, str) else json.dumps(x, ensure_ascii=False)[:200]))
        return
    if command == 'translation override':
        if r.get('state') == 'failed':
            print(r.get('error'))
            return
        if r.get('state') == 'done':
            print('Saved %d texts in %d files as: %s' % (r.get('applied') or 0, len(r.get('files') or []),
                                                          r.get('output')))
            for name in r.get('files') or []:
                print('  %s' % name)
        else:
            print('No translation can go in the archive.')
        held = {'script': 'in the script, which the map checksum covers',
                'checksum': 'in object data the map checksum covers', 'compared': 'compared by the script'}
        for why, n in sorted((r.get('held') or {}).items()):
            print('%d translated texts stay in the original: %s' % (n, held.get(why, why)))
        if r.get('rejected'):
            print('%d rejected (translation check lists them)' % len(r['rejected']))
        m = r.get('map_texts') or {}
        if m:
            print(
                'An archive can carry %d of the %d texts of this map.' % (m.get('reachable') or 0, m.get('total') or 0)
            )
        if r.get('state') == 'done':
            print('The map is not touched. A .mix loader (not made by the Doctor) must open the archive above the map '
                  '(priority 17 or more; the game opens the map at 16); while it is loaded it replaces the same files '
                  'of every map.')
        return
    if command == 'compare':
        if r.get('error'):
            print(r['error'])
        f = r.get('files') or {}
        for k in ('added', 'removed', 'changed'):
            for x in f.get(k) or []:
                print('%-8s %s' % (k, x.get('name')))
        print('%d files the same' % len(f.get('same') or []))
        s = r.get('script') or {}
        for k in ('added', 'removed', 'changed'):
            if s.get(k):
                print('script: %d functions %s' % (len(s[k]), k))
        for part in ('info', 'strings'):
            n = sum(len((r.get(part) or {}).get(k) or []) for k in ('added', 'removed', 'changed'))
            if n:
                print('%s: %d differences' % (part, n))
        if r.get('objects'):
            print('objects: %d kinds differ (--json has them)' % len(r['objects']))
        return
    if command == 'extract all':
        for f in r.get('failed') or []:
            print('not written: %s (%s)' % (f.get('name'), f.get('reason')))
        for f in r.get('exists') or []:
            print('%s: a different file is already there, left as it was' % f.get('name'))
        if r.get('error'):
            print(r['error'])
            return
        print('Extracted %d of %d files to %s (%d already there, %d left as they were, %d failed).' % (
            len(r.get('written') or []), len(r.get('written') or []) + len(r.get('same') or []) +
            len(r.get('exists') or []) + len(r.get('failed') or []), r.get('out_dir'), len(r.get('same') or []),
            len(r.get('exists') or []), len(r.get('failed') or [])))
        for x in r.get('source') or []:
            print(x)
        _mhec_line(r)
        _d7rs_line(r)
        _webp_line(r)
        if r.get('kind') in ('models', 'model'):
            print('%d models with %d textures and other files they need.' % (r.get('models') or 0,
                                                                             r.get('textures') or 0))
            outside = r.get('outside') or []
            if outside:
                print('%d paths the models cite are not in the file (the game has them, or they are missing):'
                      % len(outside))
                for x in outside[:40]:
                    print('  ' + x)
                if len(outside) > 40:
                    print('  ... (--json lists them all)')
        return
    if command == 'extract':
        for w in r.get('written') or []:
            print('%s -> %s' % (w.get('name'), os.path.join(r.get('out_dir') or '', w.get('path') or '')))
        for w in r.get('same') or []:
            print('%s: already there, the same' % w.get('name'))
        _webp_line(r)
        for f in r.get('failed') or []:
            print('not written: %s (%s)' % (f.get('name'), f.get('reason')))
        for f in r.get('exists') or []:
            print('%s: a different file is already there, left as it was' % f.get('name'))
        if r.get('error'):
            print(r['error'])
        _mhec_line(r)
        _d7rs_line(r)
        return
    if command == 'card':
        if r.get('ok') is False:
            print(r.get('message') or r.get('error'))
            return
        for k in ('name', 'author', 'players_suggested', 'description'):
            if r.get(k):
                print('%s: %s' % (k.replace('_', ' ').capitalize(), r[k]))
        return
    if r.get('lines'):
        print_lines(r['lines'])
        return
    print(json.dumps(r, ensure_ascii=False, indent=1, default=str))


def editor_version_flag(command, opts):
    value = opts.get('editor-version')
    if value is None or value is False:
        return None
    if command != 'editor':
        raise UsageError('--editor-version is an option of editor')
    if value is True:
        raise UsageError('--editor-version needs a value: reforged, auto, jn or 1.24 to 1.29')
    from doctor.fix import editor_version
    try:
        v = editor_version.normalize(value)
    except ValueError as e:
        raise UsageError(str(e))
    return v


def need(pos, n, what):
    if len(pos) < n:
        raise UsageError('missing %s' % what)
    for p in pos[1:2]:
        if not os.path.isfile(p):
            raise UsageError('no such %s: %s' % ('map' if what.startswith('<map') else 'file', p))


def guide_job(pos, opts):
    from doctor.data import player_guide
    need(pos, 2, '<map>')
    for k in ('out', 'review', 'sections'):
        if opts.get(k) is True:
            raise UsageError('--%s needs =<%s>' % (k, 'section>,<section>...' if k == 'sections' else 'file'))
    sections = list(player_guide.SECTIONS)
    if isinstance(opts.get('sections'), str):
        sections = [x.strip() for x in opts['sections'].split(',') if x.strip()]
        bad = [x for x in sections if x not in player_guide.SECTIONS]
        if bad or not sections:
            raise UsageError('--sections takes %s (not: %s)' % (', '.join(player_guide.SECTIONS),
                                                                ', '.join(bad) or 'nothing'))
    return 'guide', {'task': 'guide', 'map': pos[1], 'sections': sections}


def build_job(command, pos, opts, run):
    if command == 'diag':
        need(pos, 2, '<map>')
        return 'diag', {'task': 'open', 'map': pos[1]}
    if command in ('fix', 'editor'):
        need(pos, 2, '<map>')
        version = editor_version_flag(command, opts)
        extras = pick_extras(command, opts)
        opened = run({'task': 'open', 'map': pos[1]})
        if command == 'fix':
            extras = dict(default_extras(pos[1], opts, run), **extras)
        job = {'task': command, 'map': pos[1], 'options': pick_steps(opened['steps'], command, opts),
               'extras': extras}
        if command == 'fix' and opts.get('plugin') is True:
            raise UsageError('--plugin needs =<file>')
        if command == 'fix' and isinstance(opts.get('plugin'), str):
            if not os.path.isfile(opts['plugin']):
                raise UsageError('--plugin: no such file: %s' % opts['plugin'])
            job['options'] = dict(job['options'] or {}, plugin=os.path.abspath(opts['plugin']))
        if version:
            job['editor_version'] = version
        return command, job
    if command == 'port':
        need(pos, 2, '<map>')
        if opts.get('package') is True:
            raise UsageError('--package needs =<art packages>')
        if opts.get('to') is True:
            raise UsageError('--to needs =<version>')
        packages = [p for p in opts['package'].split(',') if p] if isinstance(opts.get('package'), str) else []
        return 'port', {'task': 'port', 'map': pos[1], 'packages': packages,
                        'memory': opts.get('keep-memory') is not True, 'icons': opts.get('icons') is not False,
                        'textures': opts.get('textures') is not False,
                        'balance': opts.get('balance-numbers') is True,
                        'strip_indent': opts.get('strip-indent') is True,
                        'game_files': opts.get('remove-game-files') is True,
                        'lossy': opts.get('lossy') is True,
                        'classic': opts.get('classic-effects') is True,
                        'on_load': opts.get('start-on-loading-screen') is True,
                        'b0': opts.get('keep-b0') is not True,
                        'editor_copy': opts.get('editor-copy') is True,
                        'tmo': tmo_choice(opts),
                        'to': opts.get('to') if isinstance(opts.get('to'), str) else ''}
    if command == 'check':
        need(pos, 2, '<map>')
        job = {'task': 'reforged', 'map': pos[1]}
        if opts.get('game') is True:
            raise UsageError('--game needs =<version>')
        game = opts.get('game') if isinstance(opts.get('game'), str) else \
            opts.get('version') if isinstance(opts.get('version'), str) else None
        if game:
            from doctor.data import wc3_versions
            v = wc3_versions.normalize(game)
            if v is None:
                raise UsageError('unknown game version %r: %s or 3.0' % (game, ', '.join(wc3_versions.versions())))
            if v in wc3_versions.REFORGED_OLD:
                raise UsageError('check --game=%s: the check knows 3.0 and the classic games; port the map to %s '
                                 '(port <map> --to=%s) and read its report' % (game, v, v))
            if v != wc3_versions.REFORGED:
                job['version'] = v
        return 'check', job
    if command == 'cheatpacks':
        need(pos, 2, '<map>')
        return 'cheatpacks', {'task': 'cheatpacks', 'map': pos[1]}
    if command == 'cheat':
        need(pos, 2, '<map>')
        if not isinstance(opts.get('pack'), str):
            raise UsageError('cheat needs --pack=<id> (doctor cheatpacks <map> lists them)')
        options = {}
        for kv in opts.get('set') or []:
            k, eq, v = kv.partition('=')
            if not eq:
                raise UsageError('--set takes <key>=<value>, not %r' % kv)
            options[k] = {'true': True, 'false': False}.get(v.lower(), v)
        return 'cheat', {'task': 'cheatpack_inject', 'map': pos[1], 'pack': opts['pack'], 'options': options,
                         'strip_indent': opts.get('strip-indent') is True, 'durable': opts.get('durable') is True}
    if command == 'qol':
        need(pos, 2, '<map>')
        options = {}
        for k in ('xp', 'gold', 'lumber', 'drop', 'craft', 'respawn', 'creep'):
            if k in opts:
                try:
                    options[k] = float(opts[k])
                except (TypeError, ValueError):
                    raise UsageError('--%s takes a number, not %r' % (k, opts[k]))
        for flag, key in (('noshake', 'noshake'), ('noshake-off', 'noshake_default'), ('reveal', 'reveal'),
                          ('vip', 'vip'), ('qwer', 'qwer')):
            if opts.get(flag) is True:
                options[key] = True
        if not options:
            return 'qol', {'task': 'qol', 'map': pos[1]}
        return 'qol apply', {'task': 'qol_apply', 'map': pos[1], 'options': options,
                             'strip_indent': opts.get('strip-indent') is True}
    if command == 'translation':
        sub = pos[1] if len(pos) > 1 else None
        rest = pos[1:]
        if sub == 'groups':
            need(rest, 2, '<map>')
            return 'translation groups', {'task': 'translation_groups', 'map': rest[1]}
        if sub == 'export':
            need(rest, 3, '<map> <file>')
            if opts.get('only') is True:
                raise UsageError('--only needs =<group>[,<group>...]')
            only = [x for x in str(opts['only']).split(',') if x] if isinstance(opts.get('only'), str) else None
            return 'translation export', {'task': 'translation_export', 'map': rest[1],
                                          'file': os.path.abspath(rest[2]), 'only': only,
                                          'images': opts.get('images') is True}
        if sub == 'check':
            need(rest, 3, '<map> <file>')
            return 'translation check', {'task': 'translation_check', 'map': rest[1], 'file': os.path.abspath(rest[2])}
        if sub == 'override':
            need(rest, 3, '<map> <file>')
            return 'translation override', {'task': 'translation_override', 'map': rest[1],
                                            'file': os.path.abspath(rest[2])}
        if sub == 'machine':
            need(rest, 3, '<map> <file.json>')
            if opts.get('only') is True:
                raise UsageError('--only needs =<group>[,<group>...]')
            only = [x for x in str(opts['only']).split(',') if x] if isinstance(opts.get('only'), str) else None
            if opts.get('quality') is True:
                raise UsageError('--quality needs =best, =fast or =large')
            quality = opts.get('quality') if isinstance(opts.get('quality'), str) else 'best'
            if quality not in ('best', 'fast', 'large'):
                raise UsageError('--quality=best, --quality=fast or --quality=large')
            keep = opts.get('keep')
            if keep is True:
                raise UsageError('--keep needs =<translation file>')
            if isinstance(keep, str) and not os.path.isfile(keep):
                raise UsageError('no such translation file: %s' % keep)
            return 'translation machine', {'task': 'translation_machine', 'map': rest[1],
                                           'file': os.path.abspath(rest[2]), 'only': only, 'quality': quality,
                                           'images': opts.get('images') is True,
                                           'keep': os.path.abspath(keep) if isinstance(keep, str) else None}
        raise UsageError('translation groups | export | check | override | machine')
    if command == 'files':
        need(pos, 2, '<map>')
        return 'files', {'task': 'files', 'map': pos[1]}
    if command == 'extract':
        source = opts.get('source') is True
        every = opts.get('all') is True or opts.get('models') is True or source
        need(pos, 2 if every else 3, '<map>' if every else '<map> <name> (or --all, --models, --source)')
        if opts.get('to') is True:
            raise UsageError('--to needs =<folder>')
        folder = os.path.abspath(opts['to']) if isinstance(opts.get('to'), str) else \
            os.path.splitext(os.path.abspath(pos[1]))[0] + ('_models' if opts.get('models') is True else
                                                            '_source' if source else '_files')
        if every:
            if len(pos) > 2:
                raise UsageError('--all, --models and --source take no file names')
            if 'game' in opts and not (source and isinstance(opts['game'], str)):
                raise UsageError('--game=<a Warcraft III 1.27a folder> goes with --source')
            job = {'task': 'extract_all', 'map': pos[1], 'folder': folder,
                   'kind': 'models' if opts.get('models') is True else 'source' if source else None}
            if source and 'game' in opts:
                job['game'] = os.path.abspath(opts['game'])
            return 'extract all', job
        return 'extract', {'task': 'extract', 'map': pos[1], 'names': pos[2:], 'folder': folder}
    if command == 'script':
        need(pos, 2, '<map>')
        if opts.get('to') is True:
            raise UsageError('--to needs =<file>')
        if opts.get('lua') is True:
            return 'script lua', {'task': 'script_lua', 'map': pos[1]}
        return 'script', {'task': 'script', 'map': pos[1]}
    if command == 'rawcodes':
        need(pos, 2, '<map>')
        return 'rawcodes', {'task': 'rawcodes', 'map': pos[1]}
    if command == 'recipes':
        need(pos, 2, '<map>')
        if opts.get('out') is True:
            raise UsageError('--out needs a file: --out=<file.txt|.json|.csv>')
        return 'recipes', {'task': 'recipes', 'map': pos[1], 'all': opts.get('all') is True}
    if command == 'guide':
        return guide_job(pos, opts)
    if command == 'card':
        need(pos, 2, '<map>')
        return 'card', {'task': 'card', 'map': pos[1]}
    if command == 'compare':
        need(pos, 3, '<map> <other map>')
        if not os.path.isfile(pos[2]):
            raise UsageError('no such map: %s' % pos[2])
        return 'compare', {'task': 'compare', 'map': pos[1], 'other': pos[2]}
    if command == 'export-models':
        need(pos, 2, '<map> [<map>...]')
        if opts.get('to') is True:
            raise UsageError('--to needs =<file.zip>')
        if opts.get('target') is True:
            raise UsageError('--target needs =reforged, =reforged204 or =classic')
        target = opts.get('target') if isinstance(opts.get('target'), str) else 'reforged'
        if target not in ('reforged', 'reforged204', 'classic'):
            raise UsageError('--target=reforged, --target=reforged204 or --target=classic')
        for p in pos[2:]:
            if not os.path.isfile(p):
                raise UsageError('no such map: %s' % p)
        out = (
            os.path.abspath(opts['to'])
            if isinstance(opts.get('to'), str)
            else os.path.splitext(os.path.abspath(pos[1]))[0] + '_models.zip'
        )
        return 'export models', {'task': 'models_export', 'map': pos[1], 'maps': [os.path.abspath(p) for p in pos[2:]],
                                 'target': target, 'zip': out}
    if command == 'diagnose':
        need(pos, 2, '<map>')
        if opts.get('all') is True and opts.get('init') is True:
            raise UsageError('diagnose takes --all or --init, not both')
        mode = 'all' if opts.get('all') is True else 'init' if opts.get('init') is True else 'entry'
        return 'diagnose', {'task': 'diag_make', 'map': pos[1], 'mode': mode}
    if command == 'replay':
        if len(pos) == 1:
            return 'replay list', {'task': 'replay_list'}
        return 'replay', {'task': 'replay_read', 'file': os.path.abspath(pos[1])}
    if command == 'save':
        need(pos, 2, '<file.w3z|file.w3v>')
        if opts.get('to') is True:
            raise UsageError('--to needs =<folder>')
        folder = os.path.abspath(opts['to']) if isinstance(opts.get('to'), str) else None
        return 'save', {'task': 'save_read', 'file': os.path.abspath(pos[1]), 'folder': folder}
    if command == 'savecode' and savecode_on():
        need(pos, 2, '<map>')
        name = opts.get('name') if isinstance(opts.get('name'), str) else None
        if isinstance(opts.get('make'), str):
            try:
                with open(opts['make'], encoding='utf-8-sig') as f:
                    state = json.load(f)
            except (OSError, ValueError) as e:
                raise UsageError('--make takes a state file (JSON): %s' % e)
            to = os.path.abspath(opts['to']) if isinstance(opts.get('to'), str) else None
            return 'savecode make', {'task': 'savecode_make', 'map': pos[1], 'state': state, 'name': name, 'to': to}
        if isinstance(opts.get('read-file'), str):
            try:
                with open(opts['read-file'], encoding='utf-8', errors='surrogateescape') as f:
                    text = f.read()
            except OSError as e:
                raise UsageError('--read-file: %s' % e)
            return 'savecode read', {'task': 'savecode_read', 'map': pos[1], 'file_text': text, 'name': name}
        if isinstance(opts.get('read'), str):
            return 'savecode read', {'task': 'savecode_read', 'map': pos[1], 'code': opts['read'], 'name': name}
        for k in ('make', 'read', 'read-file'):
            if opts.get(k) is True:
                raise UsageError('--%s needs =<value>' % k)
        return 'savecode', {'task': 'savecode', 'map': pos[1], 'name': name}
    if command == 'replay-compare':
        need(pos, 3, '<a.w3g> <b.w3g>')
        return 'replay compare', {'task': 'replay_compare', 'a': os.path.abspath(pos[1]), 'b': os.path.abspath(pos[2])}
    if command == 'log':
        if len(pos) > 1:
            return 'log', {'task': 'diag_read', 'file': os.path.abspath(pos[1])}
        from doctor.fix import diagnose
        logs = diagnose.logs(1)
        if not logs:
            raise UsageError('no diagnostic log in %s: give the file' % diagnose.log_folder())
        return 'log', {'task': 'diag_read', 'file': logs[0]['path']}
    if command == 'crash':
        if len(pos) == 1:
            return 'crash list', {'task': 'crash_list'}
        if opts.get('map') is True:
            raise UsageError('--map needs =<map>')
        mapa = opts.get('map') if isinstance(opts.get('map'), str) else None
        return 'crash', {'task': 'crash_read', 'file': os.path.abspath(pos[1]), 'map': mapa, 'check_map': bool(mapa)}
    raise UsageError('unknown command %r' % command)


COMMANDS = (
    'diag',
    'fix',
    'editor',
    'port',
    'check',
    'cheatpacks',
    'cheat',
    'qol',
    'translation',
    'files',
    'extract',
    'script',
    'rawcodes',
    'recipes',
    'guide',
    'card',
    'compare',
    'export-models',
    'diagnose',
    'log',
    'crash',
    'replay',
    'replay-compare',
    'save',
    'savecode',
    'schema',
)


def usage_text():
    if savecode_on():
        return USAGE
    lines = USAGE.split('\n')
    out, skip = [], False
    for line in lines:
        if line.startswith('  savecode '):
            skip = True
            continue
        if skip and line.startswith('    '):
            continue
        skip = False
        out.append(line)
    return '\n'.join(out)


def savecode_on():
    from doctor.app import doctor_app
    return doctor_app.SAVECODE_ON


def cli_command(argv):
    skip = False
    for a in argv:
        if skip:
            skip = False
        elif a == '--set':
            skip = True
        elif not a.startswith('-'):
            return a if a in COMMANDS else None
    return None


class _PlainTerminal:
    TABLE = dict((c, '?') for c in list(range(0x20)) + list(range(0x7f, 0xa0)) if c not in (9, 10, 13))

    def __init__(self, stream):
        self._stream = stream

    def write(self, text):
        return self._stream.write(text.translate(self.TABLE) if isinstance(text, str) else text)

    def __getattr__(self, name):
        return getattr(self._stream, name)


def plain_terminal(stream):
    try:
        tty = stream.isatty()
    except (AttributeError, ValueError):
        tty = False
    return _PlainTerminal(stream) if tty else stream

JSON_SCHEMA = 1
GLOBAL_OPTIONS = {'json': {'kind': 'flag', 'about': 'print the result as one JSON object on stdout'},
                  'quiet': {'kind': 'flag', 'about': 'no progress on stderr'},
                  'help': {'kind': 'flag', 'about': 'the usage (also -h)'},
                  'version': {'kind': 'flag', 'about': 'the program version (with --json: the envelope only)'},
                  'json-schema': {'kind': 'flag', 'about': 'this contract as JSON (also the command: schema)'}}
ENVELOPE = {'schema': 'integer', 'doctor_version': 'string', 'command': 'string', 'exit_code': 'integer'}
FAILURE = {'outcome': 'string', 'error': 'string', 'error_kind': 'string'}
OUTCOMES = ('ok', 'nothing', 'partial', 'failed')
DIAG_FAILED = ('not_a_map', 'incomplete', 'cannot_read', 'unreadable')
EXIT_CODES = {'0': 'done, or nothing to do', '1': 'failed', '2': 'wrong command line', '3': 'done with leftovers',
              '130': 'cancelled'}
_WRITES = {'outcome': 'string', 'file': 'string|null', 'lines': 'array'}
_STEP_NAMES = sorted(set(STEP_FLAGS.values()) | {'data', 'identical-textures'})


def tmo_choice(opts):
    save = opts.get('tmo-save')
    if save is True:
        raise UsageError('--tmo-save needs =local or =server')
    if save is not None and save not in ('local', 'server'):
        raise UsageError('--tmo-save: local or server')
    if opts.get('tmo') is False:
        return 'off'
    return save if save is not None else 'auto'


def _steps():
    return dict((f, {'kind': 'step'}) for f in _STEP_NAMES)


def _flags(*names):
    return dict((n, {'kind': 'flag'}) for n in names)


def _value(about, values=None):
    v = {'kind': 'value', 'about': about}
    if values:
        v['values'] = list(values)
    return v


TRANSLATION_LAYERS = {'kind': 'flag-or-value', 'values': ['deDE', 'enUS', 'esES', 'esMX', 'frFR', 'itIT', 'jaJP',
                                                          'koKR', 'plPL', 'ptBR', 'ruRU', 'thTH', 'zhCN', 'zhTW']}


def _fix_options():
    o = _steps()
    o.update(_flags(*EXTRA_FLAGS))
    o.update(_flags('remove-game-copies', 'shrink', 'shrink-lossy', 'shrink-models', 'shrink-models-lossy'))
    o['portraits'] = {'kind': 'flag-or-value', 'values': ['stamp', 'upgrade']}
    o['translation'] = _value('a translation file of the map')
    o.update(_flags('translation-keep'))
    o['translation-layers'] = TRANSLATION_LAYERS
    o['lobby-image'] = _value('a picture')
    o['plugin'] = _value('an art package with MHEC models: the map (or MemHackLoader.dll) whose plugin has their key')
    return o


def _editor_options():
    o = _steps()
    o.update(_flags(*[f for f in EDITOR_EXTRAS if f in EXTRA_FLAGS]))
    o['translation'] = _value('a translation file of the map')
    o.update(_flags('translation-keep'))
    o['translation-layers'] = TRANSLATION_LAYERS
    o['editor-version'] = _value('the World Editor to open the map in',
                                 ['reforged', 'auto', 'jn', '1.24', '1.25', '1.26', '1.27', '1.28', '1.29'])
    return o


CONTRACT = (
    (
        'diag',
        'diag <map>',
        {},
        {
            'map': 'string',
            'name': 'string',
            'size': 'integer',
            'lines': 'array',
            'steps': 'array',
            'summary': 'object',
            'editor_version': 'object',
            'state': 'string|null?',
        },
    ),
    ('fix', 'fix <map> [steps] [extras]', _fix_options(), dict(_WRITES, changes='object')),
    (
        'editor',
        'editor <map> [steps] [extras] [--editor-version=<v>]',
        _editor_options(),
        dict(_WRITES, changes='object'),
    ),
    (
        'port',
        'port <map> [options]',
        dict(
            _flags(
                'icons',
                'textures',
                'keep-memory',
                'balance-numbers',
                'strip-indent',
                'remove-game-files',
                'lossy',
                'classic-effects',
                'start-on-loading-screen',
                'keep-b0',
                'editor-copy',
                'tmo',
            ),
            **{'tmo-save': _value('the save of a TMO map', ('local', 'server'))},
            to=_value('a game version: 1.24a to 1.29.2, 2.0.4 (none: Reforged 3.0)'),
            package=_value('art packages, comma separated'),
        ),
        dict(_WRITES, report='string', port='object', editor='object|null?'),
    ),
    (
        'check',
        'check <map> [--game=<version>]',
        {'game': _value('1.24a to 1.28.5, 1.29.2 or 3.0')},
        {
            'verdict': 'string',
            'verdict_code': 'string',
            'items': 'array',
            'version': 'string',
            'made_for': 'object|null',
            'versions': 'array',
        },
    ),
    (
        'cheatpacks',
        'cheatpacks <map>',
        {},
        {'language': 'string|null', 'script': 'string|null', 'packs': 'array', 'error': 'string|null'},
    ),
    (
        'cheat',
        'cheat <map> --pack=<id> [--set <key>=<value> ...]',
        dict(
            _flags('strip-indent', 'durable'),
            pack=_value('a pack id (cheatpacks lists them)'),
            set={'kind': 'repeat', 'about': '<key>=<value>'},
        ),
        dict(_WRITES, pack='string|null'),
    ),
    (
        'qol',
        'qol <map>',
        {},
        {
            'supported': 'boolean',
            'reason': 'string|null',
            'language': 'string|null',
            'script': 'string|null',
            'found': 'object?',
        },
    ),
    (
        'qol apply',
        'qol <map> --xp=<x> ... (any edit given)',
        dict(
            dict((k, _value('a multiplier')) for k in ('xp', 'gold', 'lumber', 'drop', 'craft', 'respawn', 'creep')),
            **_flags('noshake', 'noshake-off', 'reveal', 'vip', 'qwer', 'strip-indent'),
        ),
        dict(_WRITES, state='string|null'),
    ),
    (
        'translation groups',
        'translation groups <map>',
        {},
        {'groups': 'array', 'entries': 'integer', 'error': 'string|null'},
    ),
    (
        'translation export',
        'translation export <map> <file.json|file.html>',
        dict(_flags('images'), only=_value('groups, comma separated')),
        {'state': 'string|null', 'file': 'string|null', 'entries': 'integer', 'error': 'string|null'},
    ),
    (
        'translation check',
        'translation check <map> <file>',
        {},
        {'ok': 'integer', 'empty': 'integer', 'rejected': 'array', 'unknown': 'array', 'error': 'string|null'},
    ),
    (
        'translation override',
        'translation override <map> <file>',
        {},
        {
            'state': 'string|null',
            'output': 'string|null',
            'applied': 'integer',
            'files': 'array',
            'error': 'string|null',
        },
    ),
    (
        'translation machine',
        'translation machine <map> <file.json>',
        dict(
            _flags('images'),
            only=_value('groups, comma separated'),
            quality=_value('the model', ['best', 'fast', 'large']),
            keep=_value('a translation file whose filled texts stay'),
        ),
        {
            'state': 'string|null?',
            'translated': 'integer?',
            'entries': 'integer?',
            'file': 'string|null?',
            'error': 'string|null?',
        },
    ),
    (
        'files',
        'files <map>',
        {},
        {'files': 'array', 'unnamed': 'array', 'total': 'integer', 'error': 'string|null', 'hidden': 'array?'},
    ),
    (
        'extract',
        'extract <map> <name>... [--to=<folder>]',
        {'to': _value('the folder')},
        {
            'out_dir': 'string',
            'written': 'array',
            'same': 'array',
            'exists': 'array',
            'failed': 'array',
            'error': 'string|null',
            'mhec': 'object?',
            'd7rs': 'object?',
        },
    ),
    (
        'extract all',
        'extract <map> --all|--models|--source [--to=<folder>] [--game=<folder>]',
        dict(
            _flags('all', 'models', 'source'),
            to=_value('the folder'),
            game=_value('a Warcraft III 1.27a folder (game.dll and Storm.dll): --source also writes the DLL natives'),
        ),
        {
            'out_dir': 'string',
            'written': 'array',
            'same': 'array',
            'exists': 'array',
            'failed': 'array',
            'kind': 'string|null',
            'total': 'integer',
            'models': 'integer',
            'textures': 'integer',
            'outside': 'array',
            'error': 'string|null',
            'source': 'array?',
            'mhec': 'object?',
            'd7rs': 'object?',
        },
    ),
    (
        'script',
        'script <map> [--to=<file>]',
        {'to': _value('a file')},
        {'language': 'string', 'text': 'string', 'size': 'integer', 'error': 'string|null'},
    ),
    ('script lua', 'script <map> --lua', _flags('lua'), dict(_WRITES, state='string|null', game_cases='array')),
    ('rawcodes', 'rawcodes <map>', {}, {'total': 'integer', 'text': 'string', 'error': 'string|null'}),
    (
        'recipes',
        'recipes <map> [--out=<file>] [--all]',
        dict(_flags('all'), out=_value('a .txt, .json or .csv file')),
        {'recipes': 'array', 'text': 'string', 'csv': 'string', 'json': 'string', 'error': 'string|null'},
    ),
    (
        'guide',
        'guide <map> [--sections=<s>,...] [--out=<file.html>] [--review=<file.md>]',
        {
            'sections': _value(
                'sections, comma separated (none: all)', ['quests', 'items', 'heroes', 'modes', 'atlas']
            ),
            'out': _value('the .html file (none: <map>_guide.html)'),
            'review': _value('a file for the review'),
        },
        {
            'map': 'string',
            'name': 'string',
            'sections': 'array',
            'coverage': 'object',
            'warnings': 'array',
            'html': 'string|null',
            'review': 'string',
            'language': 'string|null',
            'error': 'string|null',
        },
    ),
    ('card', 'card <map>', {}, {'name': 'string?', 'author': 'string?', 'players_suggested': 'string?'}),
    (
        'compare',
        'compare <map> <other map>',
        {},
        {
            'files': 'object',
            'script': 'object',
            'info': 'object',
            'strings': 'object',
            'objects': 'object',
            'error': 'string|null',
        },
    ),
    (
        'export models',
        'export-models <map> [<map>...] [--target=reforged|reforged204|classic] [--to=<file.zip>]',
        {'target': _value('the game', ['reforged', 'reforged204', 'classic']), 'to': _value('a .zip file')},
        dict(_WRITES, counts='object', duplicates='integer?'),
    ),
    ('diagnose', 'diagnose <map> [--all|--init]', _flags('all', 'init'), dict(_WRITES)),
    ('log', 'log [<file.pld>|<folder _init>]', {}, {'text': 'string?', 'error': 'string|null?'}),
    ('crash list', 'crash', {}, {'folder': 'string', 'reports': 'array', 'log': 'string|null'}),
    (
        'crash',
        'crash <folder|Crash.txt|War3Log.txt> [--map=<map>]',
        {'map': _value('a map')},
        {'text': 'string?', 'error': 'string|null?'},
    ),
    ('replay list', 'replay', {}, {'replays': 'array'}),
    ('replay', 'replay <file.w3g|folder>', {}, {'text': 'string?', 'error': 'string|null?'}),
    ('replay compare', 'replay-compare <a.w3g> <b.w3g>', {}, {'text': 'string?'}),
    (
        'save',
        'save <file.w3z|file.w3v> [--to=<folder>]',
        {'to': _value('a folder')},
        {'lines': 'array', 'ok': 'boolean', 'written': 'array'},
    ),
    (
        'savecode',
        'savecode <map> [--name=<player>]',
        {'name': _value('the player name the code is made for')},
        {
            'kind': 'string|null',
            'limit': 'string|null',
            'save': 'array',
            'load': 'array',
            'name_read': 'boolean',
            'heroes': 'array',
            'items': 'array',
            'fields': 'object',
            'values': 'array',
            'lines': 'array',
        },
    ),
    (
        'savecode read',
        'savecode <map> --read=<code>|--read-file=<file> [--name=<player>]',
        {'read': _value('a save code'), 'read-file': _value('a save file'), 'name': _value('a player name')},
        {'took': 'boolean', 'state': 'object?', 'units': 'array?', 'limit': 'string|null', 'lines': 'array'},
    ),
    (
        'savecode make',
        'savecode <map> --make=<state.json> [--name=<player>] [--to=<file>]',
        {'make': _value('a state file (JSON)'), 'name': _value('a player name'), 'to': _value('a file')},
        {
            'took': 'boolean',
            'code': 'string|null',
            'files': 'object|null',
            'loaded': 'object|null',
            'differences': 'array',
            'limit': 'string|null',
            'lines': 'array',
        },
    ),
)
ALIASES = {'check': {'version': 'game'}}
CONTRACT_BY_NAME = dict((c[0], c) for c in CONTRACT)


def contract(version=''):
    commands = []
    for name, usage, options, result in CONTRACT:
        if name.startswith('savecode') and not savecode_on():
            continue
        x = {'command': name, 'usage': 'doctor ' + usage, 'options': options, 'result': result}
        if ALIASES.get(name):
            x['aliases'] = ALIASES[name]
        commands.append(x)
    return {'schema': JSON_SCHEMA, 'doctor_version': version, 'command': 'schema', 'exit_code': 0,
            'envelope': ENVELOPE, 'failure': FAILURE, 'outcomes': list(OUTCOMES), 'exit_codes': EXIT_CODES,
            'global_options': GLOBAL_OPTIONS,
            'refusal': {'error': 'string', 'outcome': 'string', 'no_edit': 'boolean?', 'package': 'boolean?'},
            'types': 'string, integer, number, boolean, array, object; "x|null" may be null; a trailing "?": the key '
                     'may be missing; keys not listed may appear',
            'commands': commands}


def envelope(r, version, command, code):
    from doctor.app import doctor_app
    out = doctor_app._jsonable(r) if isinstance(r, dict) else {'result': doctor_app._jsonable(r)}
    out.update(schema=JSON_SCHEMA, doctor_version=version, command=command, exit_code=code)
    return out


def failure(version, command, error, kind, code):
    return {'schema': JSON_SCHEMA, 'doctor_version': version, 'command': command, 'exit_code': code,
            'outcome': 'failed', 'error': error, 'error_kind': kind}


_MISSING = object()


def print_json(obj):
    print(json.dumps(obj, ensure_ascii=False, indent=1))


def allowed_options(command):
    spec = CONTRACT_BY_NAME.get(command)
    return set(spec[2] if spec else ()) | set(ALIASES.get(command) or ()) | set(GLOBAL_OPTIONS)


_OPTION_KINDS = None


def _option_kinds():
    global _OPTION_KINDS
    if _OPTION_KINDS is None:
        flags, values, flex, repeats = set(GLOBAL_OPTIONS), set(), set(), set()
        flags.discard('version')
        for _name, _usage, options, _result in CONTRACT:
            for k, v in options.items():
                kind = v.get('kind')
                if kind in ('flag', 'step'):
                    flags.add(k)
                elif kind == 'value':
                    values.add(k)
                elif kind == 'flag-or-value':
                    flex.add(k)
                elif kind == 'repeat':
                    repeats.add(k)
        _OPTION_KINDS = (flags, values, flex, repeats)
    return _OPTION_KINDS


def validate_option_values(pos, opts):
    flags, values, flex, repeats = _option_kinds()
    for k, v in opts.items():
        if k == 'version':
            if not (isinstance(v, bool) or (isinstance(v, str) and pos and pos[0] == 'check')):
                raise UsageError('--version takes no value' if pos and pos[0] != 'check' else
                                 '--version= is only for check (use --game=<version>)')
        elif k in values:
            if not isinstance(v, str):
                raise UsageError('--%s needs =<value>' % k)
        elif k in repeats:
            if not isinstance(v, list) or any(not isinstance(x, str) for x in v):
                raise UsageError('--%s takes <key>=<value>' % k)
        elif k in flex:
            if not (isinstance(v, bool) or isinstance(v, str)):
                raise UsageError('--%s takes no value or =<value>' % k)
        elif k in flags:
            if not isinstance(v, bool):
                raise UsageError('--%s takes no value' % k)


def outcome_code(command, r):
    if 'outcome' in (r or {}):
        return OUTCOME_CODE.get(r['outcome'], 1)
    if (r or {}).get('error') or (r or {}).get('state') == 'failed':
        return 1
    if command == 'diag' and (r or {}).get('state') in DIAG_FAILED:
        return 1
    if command == 'check' and (r or {}).get('verdict') == 'no':
        return 1
    r = r or {}
    if command == 'check' and any((it or {}).get('code') in ('not_a_map', 'unreadable') for it in r.get('items') or []):
        return 1
    if command in ('savecode read', 'savecode make') and not r.get('took'):
        return 1
    if command == 'savecode' and r.get('limit'):
        return 1
    if command == 'qol' and r.get('unreadable'):
        return 1
    if command in ('extract', 'extract all') and r.get('failed'):
        return 3 if r.get('written') or r.get('same') or r.get('exists') else 1
    return 0


def save_text(path, text, newline='\n'):
    path = os.path.abspath(path)
    part = path + '.part'
    try:
        with open(part, 'w', encoding='utf-8', newline=newline) as f:
            f.write(text)
        os.replace(part, path)
    except BaseException:
        try:
            os.remove(part)
        except OSError:
            pass
        raise
    return path


def save_output(command, r, opts):
    if (r or {}).get('error'):
        return None
    if command == 'recipes' and isinstance(opts.get('out'), str):
        low = opts['out'].lower()
        data = r.get('json') if low.endswith('.json') else r.get('csv') if low.endswith('.csv') else r.get('text')
        return save_text(opts['out'], data or '', newline='')
    if command == 'script' and isinstance(opts.get('to'), str) and r.get('text'):
        return save_text(opts['to'], r['text'], newline='\r\n' if r.get('line_endings') == 'crlf' else '\n')
    if command == 'guide' and r.get('html'):
        from doctor.fix import unprotect
        out = opts['out'] if isinstance(opts.get('out'), str) else unprotect.free_output(r['map'], '_guide', '.html')
        try:
            if isinstance(opts.get('review'), str):
                save_text(opts['review'], r.get('review') or '')
            return save_text(out, r['html'])
        finally:
            unprotect.release_reserved(out)
    return None


def script_notes(r, saved):
    if r.get('note'):
        sys.stderr.write('doctor: %s\n' % r['note'])
    if r.get('truncated'):
        sys.stderr.write(
            'doctor: the script has %d bytes and only its first part was %s; extract <map> %s writes it '
            'whole\n' % (r.get('size') or 0, 'saved' if saved else 'printed', r.get('name') or 'war3map.j')
        )


def main(argv, window, version=''):
    from doctor.app import doctor_app
    from doctor.app import windows_rules
    windows_rules.apply()
    argv = list(argv)
    try:
        pos, opts = parse(argv)
    except UsageError as e:
        sys.stderr.write('doctor: %s\n' % e)
        if '--json' in argv:
            print_json(failure(version, '', str(e), 'usage', 2))
        return 2
    as_json = opts.get('json') is True
    if opts.get('json-schema') is True or (pos and pos[0] == 'schema'):
        print_json(contract(version))
        return 0
    if opts.get('version') is True:
        if as_json:
            print_json({'schema': JSON_SCHEMA, 'doctor_version': version, 'command': 'version', 'exit_code': 0})
        else:
            print(version)
        return 0
    if opts.get('help') is True or not pos:
        sys.stdout.write(usage_text().replace('{version}', version))
        return 0 if opts.get('help') is True else 2
    asked = ' '.join(pos[:2]) if pos[0] == 'translation' and len(pos) > 1 else pos[0]
    out = Out(opts.get('quiet') is True or (as_json and not sys.stderr.isatty()))
    if version and not os.environ.get('DOCTOR_CACHE'):
        os.environ['DOCTOR_CACHE'] = doctor_app.cache_folder(version)

    def run(job):
        real = sys.stdout
        sys.stdout = open(os.devnull, 'w', encoding='utf-8') if out.quiet else sys.stderr
        mark = doctor_app.MARK
        doctor_app.MARK = True
        try:
            return doctor_app.run_job(job, out.event, window)
        finally:
            doctor_app.MARK = mark
            if sys.stdout is not sys.stderr:
                sys.stdout.close()
            sys.stdout = real
            out.done()

    def stopped(e, name):
        if isinstance(e, KeyboardInterrupt):
            sys.stderr.write('doctor: cancelled\n')
            if as_json:
                print_json(failure(version, name, 'cancelled', 'cancelled', 130))
            return 130
        sys.stderr.write('doctor: %s failed: %s: %s\n' % (pos[0], type(e).__name__, e))
        if os.environ.get('DOCTOR_TRACE'):
            raise e
        if as_json:
            print_json(failure(version, name, '%s: %s' % (type(e).__name__, e), 'exception', 1))
        return 1

    try:
        validate_option_values(pos, opts)
        command, job = build_job(pos[0], pos, opts, run)
        asked = command
        allowed = allowed_options(command)
        unknown = sorted(k for k in opts if k not in GLOBAL_OPTIONS and (
            k not in allowed or (k not in opts.seen and k not in ('out', 'to'))))
        if unknown:
            named = ', '.join('--' + k for k in unknown)
            if command in ('fix', 'editor'):
                sys.stderr.write('doctor: not used (no such step or extra for this map, or a typo): %s\n' % named)
            else:
                raise UsageError('unknown option%s: %s' % ('s' if len(unknown) > 1 else '', named))
    except UsageError as e:
        sys.stderr.write('doctor: %s\n(doctor --help lists the commands)\n' % e)
        if as_json:
            print_json(failure(version, asked, str(e), 'usage', 2))
        return 2
    except (KeyboardInterrupt, Exception) as e:
        return stopped(e, asked)
    t0 = time.time()
    try:
        r = run(job)
    except (KeyboardInterrupt, Exception) as e:
        return stopped(e, command)
    refused = (r or {}).get('package') or (r or {}).get('no_edit')
    try:
        saved = None if refused else save_output(command, r, opts)
    except OSError as e:
        where = str(e.filename or opts.get('out' if command in ('recipes', 'guide') else 'to') or '.')
        where = where[:-5] if where.endswith('.part') else where
        message = 'cannot write %s: %s' % (os.path.abspath(str(where)), e.strerror or e)
        sys.stderr.write('doctor: %s\n' % message)
        if as_json:
            print_json(failure(version, command, message, 'exception', 1))
        return 1
    if command == 'script' and not as_json and not refused:
        script_notes(r, saved)
    real = sys.stdout
    if not as_json:
        sys.stdout = plain_terminal(real)
    try:
        _print_result(command, r, opts, refused, saved, as_json, version)
    finally:
        sys.stdout = real
    sys.stdout.flush()
    if opts.get('quiet') is not True and not as_json:
        sys.stderr.write('(%.1f s)\n' % (time.time() - t0))
    return outcome_code(command, r)


def _print_result(command, r, opts, refused, saved, as_json, version):
    if as_json:
        result = envelope(r, version, command, outcome_code(command, r))
        if saved:
            result['saved'] = saved
        print_json(result)
    elif refused:
        print(r.get('error'))
    elif command == 'recipes' and saved:
        print('%d recipes saved as: %s' % (len(r.get('recipes') or []), saved))
    elif command == 'guide':
        sys.stdout.write(r.get('review') or r.get('error') or '')
        if saved:
            print('\nGuide saved as: %s' % saved)
            if isinstance(opts.get('review'), str):
                print('Review saved as: %s' % os.path.abspath(opts['review']))
    elif command == 'script' and saved:
        print('Saved as: %s' % saved)
    elif command == 'script':
        if not isinstance(opts.get('to'), str):
            sys.stdout.write(r.get('text') or '')
        if r.get('error'):
            print(r['error'])
    else:
        show(command, r)


def install_launcher():
    if os.name != 'nt' or not getattr(sys, 'frozen', False):
        return
    src = os.path.join(getattr(sys, '_MEIPASS', ''), 'doctor.exe')
    dst = os.path.join(os.path.dirname(sys.executable), 'doctor.exe')
    try:
        with open(src, 'rb') as f:
            blob = f.read()
        if os.path.isfile(dst):
            with open(dst, 'rb') as f:
                if f.read() == blob:
                    return
        with open(dst + '.new', 'wb') as f:
            f.write(blob)
        os.replace(dst + '.new', dst)
    except OSError:
        try:
            os.remove(dst + '.new')
        except OSError:
            pass


if __name__ == '__main__':
    sys.stderr.write('doctor_cli is not run by itself: give the command to the Doctor (doctor --help lists them)\n')
    sys.exit(2)
