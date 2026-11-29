# Reads an MDL text model (versions 800 to 1100) and writes it as a binary MDX model.
import math
import re
import struct



BOM = chr(0xFEFF)
WRITE_MAX = 1100


class MdlError(ValueError):
    pass


class Ident(str):
    __slots__ = ()


class Text(str):
    __slots__ = ()


class Group(list):
    __slots__ = ('line',)


COLON = object()
_TOKEN_RX = re.compile(r'''
    (?P<ws>[ \t\r\n\f\v]+|;)
  | (?P<com>//[^\n]*)
  | (?P<str>"[^"]*")
  | (?P<num>[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?(?:\#[A-Za-z]+\d*)?
           |[-+]?(?:nan|inf|infinity)(?:\([A-Za-z]*\))?(?![A-Za-z0-9_]))
  | (?P<id>[A-Za-z_][A-Za-z0-9_]*)
  | (?P<sym>[{},:])
  | (?P<bad>.)
''', re.X | re.I | re.S)
_INT_RX = re.compile(r'[-+]?\d+$')


def _number(raw):
    if _INT_RX.match(raw):
        return int(raw)
    low = raw.lower()
    if '#' in low:
        if 'inf' in low:
            return -math.inf if low.startswith('-') else math.inf
        return math.nan
    if 'nan' in low:
        return math.nan
    if 'inf' in low:
        return -math.inf if low.startswith('-') else math.inf
    return float(raw)


def tree(text):
    if isinstance(text, (bytes, bytearray)):
        raw = bytes(text)
        if raw.startswith(b'\xef\xbb\xbf'):
            raw = raw[3:]
        text = raw.decode('latin-1')
    text = text.lstrip(BOM)
    body, stmt, stack = Group(), [], []
    body.line = 1
    line = 1
    for m in _TOKEN_RX.finditer(text):
        kind = m.lastgroup
        if kind == 'ws' or kind == 'comment':
            line += m.group().count('\n')
            continue
        tok = m.group()
        if kind == 'str':
            line += tok.count('\n')
            stmt.append(Text(tok[1:-1]))
        elif kind == 'num':
            stmt.append(_number(tok))
        elif kind == 'id':
            stmt.append(Ident(tok))
        elif kind == 'sym':
            if tok == '{':
                stack.append((body, stmt))
                body, stmt = Group(), []
                body.line = line
            elif tok == '}':
                if not stack:
                    raise MdlError('line %d: a "}" with no "{"' % line)
                if stmt:
                    body.append(stmt)
                group = body
                body, stmt = stack.pop()
                stmt.append(group)
                body.append(stmt)
                stmt = []
            elif tok == ',':
                if stmt:
                    body.append(stmt)
                    stmt = []
            else:
                stmt.append(COLON)
        else:
            raise MdlError('line %d: unexpected character %r' % (line, tok))
    if stack:
        raise MdlError('the text ends inside a block opened at line %d' % body.line)
    if stmt:
        body.append(stmt)
    return body


def nums(x):
    out = []

    def walk(v):
        if isinstance(v, bool):
            return
        if isinstance(v, (int, float)):
            out.append(v)
        elif isinstance(v, list):
            for w in v:
                walk(w)
    walk(x)
    return out


def _group(stmt):
    for a in stmt:
        if isinstance(a, Group):
            return a
    return None


def _first_text(stmt):
    for a in stmt:
        if isinstance(a, Text):
            return str(a)
    return None


def _num1(stmt, default=0):
    v = nums(stmt[1:])
    return v[0] if v else default


INTERP = {'DontInterp': 0, 'Linear': 1, 'Hermite': 2, 'Bezier': 3}


def _is_track(stmt):
    g = _group(stmt)
    return bool(g) and bool(g[0]) and isinstance(g[0][0], Ident) and str(g[0][0]) in INTERP


def _track(stmt, words, notes, what):
    g = _group(stmt)
    t = {'interp': 0, 'gseq': -1, 'keys': []}
    for s in g:
        if not s:
            continue
        head = s[0]
        if isinstance(head, Ident):
            name = str(head)
            if name in INTERP and len(s) == 1:
                t['interp'] = INTERP[name]
            elif name == 'GlobalSeqId':
                v = nums(s[1:])
                t['gseq'] = int(v[0]) if v else -1
            elif name in ('InTan', 'OutTan'):
                if not t['keys']:
                    notes.append('%s: a %s before any key, left out' % (what, name))
                    continue
                t['keys'][-1][2 if name == 'InTan' else 3] = _width(nums(s[1:]), words)
            else:
                notes.append('%s: track field %s left out' % (what, name))
        elif isinstance(head, (int, float)) and len(s) >= 2 and s[1] is COLON:
            t['keys'].append([int(head), _width(nums(s[2:]), words), None, None])
        else:
            notes.append('%s: a track line that is not a key, left out' % what)
    return t


def _width(v, words):
    if len(v) == words:
        return list(v)
    return (list(v) + [0] * words)[:words]


def _value(stmt, words):
    v = nums(stmt[1:])
    if not v:
        return None
    return _width(v, words)


def _field(stmt):
    if stmt and isinstance(stmt[0], Ident) and str(stmt[0]) == 'static' and len(stmt) > 1:
        return str(stmt[1]), True, stmt[1:]
    return (str(stmt[0]) if stmt and isinstance(stmt[0], Ident) else None), False, stmt


def _reverse(kind_val):
    kind, val = kind_val
    if kind == 'track':
        for k in val['keys']:
            for i in (1, 2, 3):
                if k[i] is not None:
                    k[i] = list(reversed(k[i]))
    elif val is not None:
        val = list(reversed(val))
    return kind, val


COLOURS = ('Color', 'AmbColor')


def _anim_or_static(stmt, words, notes, what):
    if _is_track(stmt):
        return 'track', _track(stmt, words, notes, what)
    return 'static', _value(stmt, words)


NODE_TYPE = {'Helper': 0, 'Bone': 0x100, 'Light': 0x200, 'EventObject': 0x400, 'Attachment': 0x800,
             'ParticleEmitter': 0x1000, 'ParticleEmitter2': 0x1000, 'ParticleEmitterPopcorn': 0x1000,
             'CollisionShape': 0x2000, 'RibbonEmitter': 0x4000}
NODE_FLAGS = {'DontInheritTranslation': 0x1, 'DontInheritRotation': 0x2, 'DontInheritScaling': 0x4,
              'Billboarded': 0x8, 'BillboardedLockX': 0x10, 'BillboardedLockY': 0x20, 'BillboardedLockZ': 0x40,
              'CameraAnchored': 0x80}
PREM_FLAGS = {'EmitterUsesMDL': 0x8000, 'EmitterUsesTGA': 0x10000}
PRE2_FLAGS = {'Unshaded': 0x8000, 'SortPrimsFarZ': 0x10000, 'LineEmitter': 0x20000, 'Unfogged': 0x40000,
              'ModelSpace': 0x80000, 'XYQuad': 0x100000}
CORN_FLAGS = {'Unshaded': 0x8000, 'SortPrimsFarZ': 0x10000, 'Unfogged': 0x40000}
PRE2_FILTER = {'Blend': 0, 'Additive': 1, 'Modulate': 2, 'Modulate2x': 3, 'AlphaKey': 4}
LAYER_FILTER = {'None': 0, 'Transparent': 1, 'Blend': 2, 'Additive': 3, 'AddAlpha': 4, 'Modulate': 5,
                'Modulate2x': 6}
LAYER_SHADING = {'Unshaded': 0x1, 'SphereEnvMap': 0x2, 'TwoSided': 0x10, 'Unfogged': 0x20, 'NoDepthTest': 0x40,
                 'NoDepthSet': 0x80, 'Unlit': 0x100}
MATERIAL_FLAGS = {'ConstantColor': 0x1, 'TwoSided': 0x2, 'SortPrimsNearZ': 0x8, 'SortPrimsFarZ': 0x10,
                  'FullResolution': 0x20}
LAYER_TEXTURES = ('TextureID', 'NormalTextureID', 'ORMTextureID', 'EmissiveTextureID', 'TeamColorTextureID',
                  'ReflectionsTextureID')
LIGHT_TYPE = {'Omnidirectional': 0, 'Directional': 1, 'Ambient': 2}
SHAPE = {'Box': 0, 'Plane': 1, 'Sphere': 2, 'Cylinder': 3}
SHAPE_VERTICES = {0: 2, 1: 2, 2: 1, 3: 2}
NODE_TRACKS = {'Translation': ('KGTR', 3), 'Rotation': ('KGRT', 4), 'Scaling': ('KGSC', 3)}
OBJECT_TRACKS = {
    'Light': {'AttenuationStart': ('KLAS', 1, 'i'), 'AttenuationEnd': ('KLAE', 1, 'i'), 'Color': ('KLAC', 3, 'f'),
              'Intensity': ('KLAI', 1, 'f'), 'AmbIntensity': ('KLBI', 1, 'f'), 'AmbColor': ('KLBC', 3, 'f'),
              'Visibility': ('KLAV', 1, 'f')},
    'Attachment': {'Visibility': ('KATV', 1, 'f')},
    'ParticleEmitter': {'EmissionRate': ('KPEE', 1, 'f'), 'Gravity': ('KPEG', 1, 'f'), 'Longitude': ('KPLN', 1, 'f'),
                        'Latitude': ('KPLT', 1, 'f'), 'LifeSpan': ('KPEL', 1, 'f'), 'InitVelocity': ('KPES', 1, 'f'),
                        'Visibility': ('KPEV', 1, 'f')},
    'ParticleEmitter2': {'Speed': ('KP2S', 1, 'f'), 'Variation': ('KP2R', 1, 'f'), 'Latitude': ('KP2L', 1, 'f'),
                         'Gravity': ('KP2G', 1, 'f'), 'EmissionRate': ('KP2E', 1, 'f'), 'Visibility': ('KP2V', 1, 'f'),
                         'Length': ('KP2N', 1, 'f'), 'Width': ('KP2W', 1, 'f')},
    'ParticleEmitterPopcorn': {'Alpha': ('KPPA', 1, 'f'), 'Color': ('KPPC', 3, 'f'), 'EmissionRate': ('KPPE', 1, 'f'),
                               'LifeSpan': ('KPPL', 1, 'f'), 'Speed': ('KPPS', 1, 'f'), 'Visibility': ('KPPV', 1, 'f')},
    'RibbonEmitter': {'HeightAbove': ('KRHA', 1, 'f'), 'HeightBelow': ('KRHB', 1, 'f'), 'Alpha': ('KRAL', 1, 'f'),
                      'Color': ('KRCO', 3, 'f'), 'TextureSlot': ('KRTX', 1, 'i'), 'Visibility': ('KRVS', 1, 'f')},
    'CollisionShape': {}, 'EventObject': {}, 'Bone': {}, 'Helper': {},
}
NODE_KINDS = ('Bone', 'Light', 'Helper', 'Attachment', 'ParticleEmitter', 'ParticleEmitter2',
              'ParticleEmitterPopcorn', 'RibbonEmitter', 'EventObject', 'CollisionShape')
LIGHT_3_0 = ('ShadowIntensity', 'ShadowCastingStart', 'ShadowCastingEnd', 'QuadraticFalloff', 'LinearFalloff',
             'Damping')


def _empty_model():
    return {'version': 800, 'info': {'name': '', 'anim_file': '', 'extent': [0.0] * 7, 'blend_time': 150},
            'sequences': [], 'global_sequences': [], 'textures': [], 'materials': [], 'texture_anims': [],
            'geosets': [], 'geoset_anims': [], 'nodes': dict((k, []) for k in NODE_KINDS), 'cameras': [],
            'pivots': [], 'face_fx': [], 'bind_poses': [], 'notes': []}


def _extent(stmts, ext=None):
    ext = list(ext or [0.0] * 7)
    for s in stmts:
        name, _st, s2 = _field(s)
        if name == 'BoundsRadius':
            v = nums(s2[1:])
            if v:
                ext[0] = v[0]
        elif name == 'MinimumExtent':
            ext[1:4] = _width(nums(s2[1:]), 3)
        elif name == 'MaximumExtent':
            ext[4:7] = _width(nums(s2[1:]), 3)
    return ext


def parse(text):
    top = tree(text)
    m = _empty_model()
    notes = m['notes']
    for s in top:
        if s and isinstance(s[0], Ident) and str(s[0]) == 'Version':
            for f in _group(s) or ():
                if f and str(f[0]) == 'FormatVersion':
                    v = nums(f[1:])
                    if v:
                        m['version'] = int(v[0])
    seen_any = False
    for s in top:
        if not s or not isinstance(s[0], Ident):
            raise MdlError('a top-level statement that is not a block')
        kw = str(s[0])
        g = _group(s)
        if kw == 'Version':
            seen_any = True
            continue
        if g is None:
            notes.append('top-level %s without a block, left out' % kw)
            continue
        seen_any = True
        try:
            if kw == 'Model':
                _model_info(m, s, g)
            elif kw == 'Sequences':
                _sequences(m, g)
            elif kw == 'GlobalSequences':
                for f in g:
                    if f and str(f[0]) == 'Duration':
                        m['global_sequences'].append(int(_num1(f)))
            elif kw == 'Textures':
                _textures(m, g)
            elif kw == 'Materials':
                _materials(m, g)
            elif kw == 'TextureAnims':
                _texture_anims(m, g)
            elif kw == 'Geoset':
                _geoset(m, g)
            elif kw == 'GeosetAnim':
                _geoset_anim(m, g)
            elif kw in NODE_KINDS:
                _node(m, kw, s, g)
            elif kw == 'Camera':
                _camera(m, s, g)
            elif kw == 'PivotPoints':
                for f in g:
                    v = nums(f)
                    if v:
                        m['pivots'].append(_width(v, 3))
            elif kw == 'FaceFX':
                path = ''
                for f in g:
                    if f and str(f[0]) == 'Path':
                        path = _first_text(f) or ''
                m['face_fx'].append({'name': _first_text(s) or '', 'path': path})
            elif kw == 'BindPose':
                for f in g:
                    if f and str(f[0]) == 'Matrices':
                        for row in _group(f) or ():
                            v = nums(row)
                            if v:
                                m['bind_poses'].append(_width(v, 12))
            else:
                notes.append('block %s left out (unknown to the reader)' % kw)
        except MdlError:
            raise
        except (IndexError, TypeError, ValueError, KeyError, OverflowError) as e:
            raise MdlError('line %s: block %s: %s' % (getattr(g, 'line', '?'), kw, e))
    if not seen_any:
        raise MdlError('no MDL block in the text')
    return m


def _model_info(m, s, g):
    info = m['info']
    info['name'] = _first_text(s) or ''
    info['extent'] = _extent(g)
    for f in g:
        name, _st, f2 = _field(f)
        if name == 'BlendTime':
            info['blend_time'] = int(_num1(f2, 150))
        elif name == 'AnimationFile':
            info['anim_file'] = _first_text(f2) or ''


def _sequences(m, g):
    for s in g:
        if not s or str(s[0]) != 'Anim':
            continue
        body = _group(s) or []
        seq = {'name': _first_text(s) or '', 'interval': [0, 0], 'move_speed': 0.0, 'non_looping': False,
               'rarity': 0.0, 'sync': 0, 'extent': _extent(body)}
        for f in body:
            name, _st, f2 = _field(f)
            if name == 'Interval':
                seq['interval'] = [int(x) for x in _width(nums(f2[1:]), 2)]
            elif name == 'NonLooping':
                seq['non_looping'] = True
            elif name == 'MoveSpeed':
                seq['move_speed'] = _num1(f2, 0.0)
            elif name == 'Rarity':
                seq['rarity'] = _num1(f2, 0.0)
            elif name == 'SyncPoint':
                seq['sync'] = int(_num1(f2))
        m['sequences'].append(seq)


def _textures(m, g):
    for s in g:
        if not s or str(s[0]) != 'Bitmap':
            continue
        t = {'path': '', 'replaceable': 0, 'flags': 0}
        for f in _group(s) or ():
            name, _st, f2 = _field(f)
            if name == 'Image':
                t['path'] = _first_text(f2) or ''
            elif name == 'ReplaceableId':
                t['replaceable'] = int(_num1(f2))
            elif name == 'WrapWidth':
                t['flags'] |= 1
            elif name == 'WrapHeight':
                t['flags'] |= 2
        m['textures'].append(t)


def _materials(m, g):
    notes = m['notes']
    for s in g:
        if not s or str(s[0]) != 'Material':
            continue
        mat = {'priority': 0, 'flags': 0, 'shader': '', 'layers': []}
        for f in _group(s) or ():
            name, _st, f2 = _field(f)
            if name == 'Layer':
                mat['layers'].append(_layer(m, _group(f2) or [], len(m['materials']), len(mat['layers'])))
            elif name == 'PriorityPlane':
                mat['priority'] = int(_num1(f2))
            elif name == 'RenderMode':
                mat['flags'] = int(_num1(f2))
            elif name in MATERIAL_FLAGS:
                mat['flags'] |= MATERIAL_FLAGS[name]
            elif name == 'Shader':
                mat['shader'] = _first_text(f2) or ''
            else:
                notes.append('material field %s left out' % name)
        m['materials'].append(mat)


def _layer(m, body, im, il):
    notes = m['notes']
    what = 'material %d layer %d' % (im, il)
    lay = {'filter': 0, 'shading': 0, 'texture': 0, 'texanim': -1, 'coord': 0, 'alpha': 1.0, 'emissive': 1.0,
           'fresnel_color': [1.0, 1.0, 1.0], 'fresnel_opacity': 0.0, 'fresnel_team': 0.0, 'shader_type': 0,
           'slots': [], 'tracks': {}}
    for f in body:
        name, _st, f2 = _field(f)
        if name == 'FilterMode':
            v = str(f2[1]) if len(f2) > 1 else 'None'
            if v in LAYER_FILTER:
                lay['filter'] = LAYER_FILTER[v]
            else:
                notes.append('%s: filter mode %s left as None' % (what, v))
        elif name in LAYER_SHADING:
            lay['shading'] |= LAYER_SHADING[name]
        elif name in LAYER_TEXTURES:
            kind, val = _anim_or_static(f2, 1, notes, what)
            slot = LAYER_TEXTURES.index(name)
            if kind == 'track':
                lay['slots'].append((slot, 0, val))
                if name == 'TextureID':
                    lay['tracks']['KMTF'] = (val, 'i')
            else:
                tid = int(val[0]) if val else 0
                lay['slots'].append((slot, tid, None))
                if name == 'TextureID':
                    lay['texture'] = tid
        elif name == 'TVertexAnimId':
            lay['texanim'] = int(_num1(f2, -1))
        elif name == 'CoordId':
            lay['coord'] = int(_num1(f2))
        elif name == 'ShaderTypeId':
            lay['shader_type'] = int(_num1(f2))
        elif name in ('Alpha', 'EmissiveGain', 'FresnelOpacity', 'FresnelTeamColor'):
            key = {'Alpha': ('alpha', 'KMTA'), 'EmissiveGain': ('emissive', 'KMTE'),
                   'FresnelOpacity': ('fresnel_opacity', 'KFCA'), 'FresnelTeamColor': ('fresnel_team', 'KFTC')}[name]
            kind, val = _anim_or_static(f2, 1, notes, what)
            if kind == 'track':
                lay['tracks'][key[1]] = (val, 'f')
            elif val:
                lay[key[0]] = val[0]
        elif name == 'FresnelColor':
            kind, val = _anim_or_static(f2, 3, notes, what)
            if kind == 'track':
                lay['tracks']['KFC3'] = (val, 'f')
            elif val:
                lay['fresnel_color'] = val
        else:
            notes.append('%s: field %s left out' % (what, name))
    return lay


def _texture_anims(m, g):
    tags = {'Translation': ('KTAT', 3), 'Rotation': ('KTAR', 4), 'Scaling': ('KTAS', 3)}
    for s in g:
        if not s or str(s[0]) != 'TVertexAnim':
            continue
        ta = {}
        for f in _group(s) or ():
            name, _st, f2 = _field(f)
            if name in tags and _is_track(f2):
                ta[tags[name][0]] = (_track(f2, tags[name][1], m['notes'], 'texture animation'), 'f')
            elif name:
                m['notes'].append('texture animation field %s left out' % name)
        m['texture_anims'].append(ta)


def _rows(stmt, width):
    out = []
    for row in _group(stmt) or []:
        v = nums(row)
        if v:
            out.append(_width(v, width))
    return out


def _geoset(m, g):
    notes = m['notes']
    ig = len(m['geosets'])
    geo = {'vertices': [], 'normals': [], 'uvs': [], 'groups_of_vertex': [], 'faces': [], 'matrices': [],
           'extent': _extent(g), 'anims': [], 'material': 0, 'selection': 0, 'flags': 0, 'lod': 0, 'lod_name': '',
           'tangents': [], 'skin': []}
    for f in g:
        name, _st, f2 = _field(f)
        if name == 'Vertices':
            geo['vertices'] = _rows(f2, 3)
        elif name == 'Normals':
            geo['normals'] = _rows(f2, 3)
        elif name == 'TVertices':
            geo['uvs'].append(_rows(f2, 2))
        elif name == 'VertexGroup':
            geo['groups_of_vertex'] = [int(x) for x in nums(_group(f2) or [])]
        elif name == 'Tangents':
            geo['tangents'] = _rows(f2, 4)
        elif name == 'SkinWeights':
            geo['skin'] = [int(x) for x in nums(_group(f2) or [])]
        elif name == 'Faces':
            for part in _group(f2) or ():
                if part and isinstance(part[0], Ident) and str(part[0]) != 'Triangles':
                    raise MdlError('geoset %d: faces of type %s (only Triangles are read)' % (ig, part[0]))
                geo['faces'] += [int(x) for x in nums(_group(part) or [])]
        elif name == 'Groups':
            for row in _group(f2) or ():
                if row and str(row[0]) == 'Matrices':
                    geo['matrices'].append([int(x) for x in nums(row[1:])])
        elif name in ('MinimumExtent', 'MaximumExtent', 'BoundsRadius'):
            pass
        elif name == 'Anim':
            geo['anims'].append(_extent(_group(f2) or []))
        elif name == 'MaterialID':
            geo['material'] = int(_num1(f2))
        elif name == 'SelectionGroup':
            geo['selection'] = int(_num1(f2))
        elif name == 'Unselectable':
            geo['flags'] |= 4
        elif name == 'LevelOfDetail':
            geo['lod'] = int(_num1(f2))
        elif name == 'Name':
            geo['lod_name'] = _first_text(f2) or ''
        else:
            notes.append('geoset field %s left out' % name)
    nv = len(geo['vertices'])
    if len(geo['faces']) % 3:
        raise MdlError('geoset %d: %d face indices (not a multiple of 3)' % (ig, len(geo['faces'])))
    if geo['faces'] and (max(geo['faces']) >= nv or min(geo['faces']) < 0):
        raise MdlError('geoset %d: a face points to vertex %d of %d' % (ig, max(geo['faces']), nv))
    if len(geo['normals']) != nv:
        notes.append('geoset %d: %d normals for %d vertices' % (ig, len(geo['normals']), nv))
    if geo['groups_of_vertex'] and len(geo['groups_of_vertex']) != nv:
        notes.append('geoset %d: %d vertex groups for %d vertices' % (ig, len(geo['groups_of_vertex']), nv))
    m['geosets'].append(geo)


def _geoset_anim(m, g):
    notes = m['notes']
    ga = {'alpha': 1.0, 'flags': 0, 'color': [1.0, 1.0, 1.0], 'geoset': -1, 'tracks': {}}
    for f in g:
        name, _st, f2 = _field(f)
        if name == 'Alpha':
            kind, val = _anim_or_static(f2, 1, notes, 'geoset animation')
            if kind == 'track':
                ga['tracks']['KGAO'] = (val, 'f')
            elif val:
                ga['alpha'] = val[0]
        elif name == 'Color':
            ga['flags'] |= 2
            kind, val = _reverse(_anim_or_static(f2, 3, notes, 'geoset animation'))
            if kind == 'track':
                ga['tracks']['KGAC'] = (val, 'f')
            elif val:
                ga['color'] = val
        elif name == 'DropShadow':
            ga['flags'] |= 1
        elif name == 'UseColor':
            ga['flags'] |= 2
        elif name == 'GeosetId':
            v = nums(f2[1:])
            ga['geoset'] = int(v[0]) if v else -1
        else:
            notes.append('geoset animation field %s left out' % name)
    m['geoset_anims'].append(ga)


def _node(m, kind, s, g):
    notes = m['notes']
    node = {'kind': kind, 'name': _first_text(s) or '', 'id': None, 'parent': -1, 'flags': NODE_TYPE[kind],
            'tracks': {}, 'static': {}, 'path': '', 'attachment_id': 0, 'geoset': -1, 'geoset_anim': -1,
            'light_type': 0, 'filter': 0, 'rows': 0, 'columns': 0, 'head_tail': 0, 'segment_color': None,
            'alpha3': [255, 255, 255], 'scaling3': [1.0, 1.0, 1.0], 'uv_anims': {}, 'texture': -1, 'squirt': 0,
            'priority': 0, 'replaceable': 0, 'material': 0, 'emission': 0, 'shape': 0, 'shape_vertices': [],
            'radius': 0.0, 'events': [], 'event_gseq': -1, 'anim_guide': ''}
    what = '%s "%s"' % (kind, node['name'])
    own = OBJECT_TRACKS[kind]
    left_3_0 = []
    for f in g:
        name, static, f2 = _field(f)
        if name is None:
            notes.append('%s: a line that is not a field, left out' % what)
            continue
        if name == 'ObjectId':
            node['id'] = int(_num1(f2))
        elif name == 'Parent':
            node['parent'] = int(_num1(f2, -1))
        elif name in NODE_TRACKS and _is_track(f2):
            tag, words = NODE_TRACKS[name]
            node['tracks'][tag] = (_track(f2, words, notes, what), 'f')
        elif name in NODE_FLAGS:
            node['flags'] |= NODE_FLAGS[name]
        elif name == 'DontInherit':
            for row in _group(f2) or ():
                for a in row:
                    if isinstance(a, Ident) and 'DontInherit' + str(a) in NODE_FLAGS:
                        node['flags'] |= NODE_FLAGS['DontInherit' + str(a)]
        elif name in own:
            tag, words, ik = own[name]
            kind_v, val = _anim_or_static(f2, words, notes, what)
            if name in COLOURS:
                kind_v, val = _reverse((kind_v, val))
            if kind_v == 'track' and not static:
                node['tracks'][tag] = (val, ik)
            elif val is not None:
                node['static'][name] = val
        elif kind == 'Bone' and name in ('GeosetId', 'GeosetAnimId'):
            v = nums(f2[1:])
            node['geoset' if name == 'GeosetId' else 'geoset_anim'] = int(v[0]) if v else -1
        elif kind == 'Attachment' and name == 'AttachmentID':
            node['attachment_id'] = int(_num1(f2))
        elif kind in ('Attachment', 'ParticleEmitterPopcorn') and name == 'Path':
            node['path'] = _first_text(f2) or ''
        elif kind == 'ParticleEmitterPopcorn' and name == 'AnimVisibilityGuide':
            node['anim_guide'] = _first_text(f2) or ''
        elif kind == 'ParticleEmitterPopcorn' and name in CORN_FLAGS:
            node['flags'] |= CORN_FLAGS[name]
        elif kind == 'ParticleEmitterPopcorn' and name == 'ReplaceableId':
            node['replaceable'] = int(_num1(f2))
        elif kind == 'Light' and name in LIGHT_TYPE:
            node['light_type'] = LIGHT_TYPE[name]
        elif kind == 'Light' and name in LIGHT_3_0:
            left_3_0.append(name)
        elif kind == 'ParticleEmitter' and name in PREM_FLAGS:
            node['flags'] |= PREM_FLAGS[name]
        elif kind == 'ParticleEmitter' and name == 'Particle':
            for f3 in _group(f2) or ():
                n3, st3, f4 = _field(f3)
                if n3 == 'Path':
                    node['path'] = _first_text(f4) or ''
                elif n3 in own:
                    tag, words, ik = own[n3]
                    kind_v, val = _anim_or_static(f4, words, notes, what)
                    if kind_v == 'track' and not st3:
                        node['tracks'][tag] = (val, ik)
                    elif val is not None:
                        node['static'][n3] = val
                elif n3:
                    notes.append('%s: particle field %s left out' % (what, n3))
        elif kind == 'ParticleEmitter2' and name in PRE2_FLAGS:
            node['flags'] |= PRE2_FLAGS[name]
        elif kind == 'ParticleEmitter2' and name in PRE2_FILTER:
            node['filter'] = PRE2_FILTER[name]
        elif kind == 'ParticleEmitter2' and name in ('Head', 'Tail', 'Both'):
            node['head_tail'] = {'Head': 0, 'Tail': 1, 'Both': 2}[name]
        elif kind == 'ParticleEmitter2' and name == 'Squirt':
            node['squirt'] = 1
        elif kind == 'ParticleEmitter2' and name == 'SegmentColor':
            node['segment_color'] = [list(reversed(_width(nums(row), 3))) for row in (_group(f2) or []) if nums(row)][
                :3
            ]
        elif kind == 'ParticleEmitter2' and name == 'Alpha':
            node['alpha3'] = [int(x) for x in _width(nums(f2[1:]), 3)]
        elif kind == 'ParticleEmitter2' and name == 'ParticleScaling':
            node['scaling3'] = _width(nums(f2[1:]), 3)
        elif kind == 'ParticleEmitter2' and name in ('LifeSpanUVAnim', 'DecayUVAnim', 'TailUVAnim', 'TailDecayUVAnim'):
            node['uv_anims'][name] = [int(x) for x in _width(nums(f2[1:]), 3)]
        elif kind == 'ParticleEmitter2' and name in ('Rows', 'Columns', 'TextureID', 'ReplaceableId', 'PriorityPlane'):
            key = {'Rows': 'rows', 'Columns': 'columns', 'TextureID': 'texture', 'ReplaceableId': 'replaceable',
                   'PriorityPlane': 'priority'}[name]
            node[key] = int(_num1(f2))
        elif kind == 'ParticleEmitter2' and name in ('TailLength', 'Time', 'LifeSpan'):
            node['static'][name] = nums(f2[1:])[:1]
        elif kind == 'RibbonEmitter' and name in ('Rows', 'Columns', 'MaterialID', 'EmissionRate'):
            key = {'Rows': 'rows', 'Columns': 'columns', 'MaterialID': 'material', 'EmissionRate': 'emission'}[name]
            node[key] = int(_num1(f2))
        elif kind == 'RibbonEmitter' and name in ('LifeSpan', 'Gravity'):
            node['static'][name] = nums(f2[1:])[:1]
        elif kind == 'EventObject' and name == 'EventTrack':
            for row in _group(f2) or ():
                if row and isinstance(row[0], Ident) and str(row[0]) == 'GlobalSeqId':
                    node['event_gseq'] = int(_num1(row, -1))
                else:
                    node['events'] += [int(x) for x in nums(row)]
        elif kind == 'CollisionShape' and name in SHAPE:
            node['shape'] = SHAPE[name]
        elif kind == 'CollisionShape' and name == 'Vertices':
            node['shape_vertices'] = _rows(f2, 3)
        elif kind == 'CollisionShape' and name == 'BoundsRadius':
            node['radius'] = _num1(f2, 0.0)
        elif name == 'Visibility' and kind in ('Bone', 'Helper', 'EventObject', 'CollisionShape'):
            notes.append('%s: Visibility left out (the MDX has no visibility track for this node)' % what)
        else:
            notes.append('%s: field %s left out' % (what, name))
    if left_3_0:
        notes.append('%s: the 3.0 light fields %s left out (no place for them in version %d)'
                     % (what, ', '.join(left_3_0), WRITE_MAX))
    m['nodes'][kind].append(node)


def _camera(m, s, g):
    notes = m['notes']
    cam = {'name': _first_text(s) or '', 'position': [0.0] * 3, 'fov': 0.0, 'far': 0.0, 'near': 0.0,
           'target': [0.0] * 3, 'tracks': {}}
    what = 'camera "%s"' % cam['name']
    for f in g:
        name, _st, f2 = _field(f)
        if name == 'Position':
            cam['position'] = _width(nums(f2[1:]), 3)
        elif name in ('FieldOfView', 'FarClip', 'NearClip'):
            cam[{'FieldOfView': 'fov', 'FarClip': 'far', 'NearClip': 'near'}[name]] = _num1(f2, 0.0)
        elif name == 'Translation' and _is_track(f2):
            cam['tracks']['KCTR'] = (_track(f2, 3, notes, what), 'f')
        elif name == 'Rotation' and _is_track(f2):
            cam['tracks']['KCRL'] = (_track(f2, 1, notes, what), 'f')
        elif name == 'Target':
            for f3 in _group(f2) or ():
                n3, _s3, f4 = _field(f3)
                if n3 == 'Position':
                    cam['target'] = _width(nums(f4[1:]), 3)
                elif n3 == 'Translation' and _is_track(f4):
                    cam['tracks']['KTTR'] = (_track(f4, 3, notes, what), 'f')
        else:
            notes.append('%s: field %s left out' % (what, name))
    m['cameras'].append(cam)


def _f(v):
    return struct.pack('<%df' % len(v), *v)


def _i(v):
    return struct.pack('<%di' % len(v), *[int(x) for x in v])


def _str(s, n):
    b = s.encode('latin-1', 'replace') if isinstance(s, str) else bytes(s)
    return b[:n - 1].ljust(n, b'\0') if len(b) >= n else b.ljust(n, b'\0')


def _track_bytes(tag, track, kind):
    pack = _i if kind == 'i' else _f
    keys = track['keys']
    words = len(keys[0][1]) if keys else 1
    out = [tag.encode('ascii'), struct.pack('<IIi', len(keys), track['interp'], track['gseq'])]
    for frame, val, tin, tout in keys:
        out.append(struct.pack('<i', frame))
        out.append(pack(val))
        if track['interp'] > 1:
            out.append(pack(tin if tin is not None else [0] * words))
            out.append(pack(tout if tout is not None else [0] * words))
    return b''.join(out)


def _tracks_bytes(tracks, order):
    return b''.join(_track_bytes(t, tracks[t][0], tracks[t][1]) for t in order if t in tracks)


def _chunk(tag, body):
    return tag + struct.pack('<I', len(body)) + body


def _node_bytes(n):
    tr = _tracks_bytes(n['tracks'], ('KGTR', 'KGRT', 'KGSC'))
    return (struct.pack('<I', 96 + len(tr)) + _str(n['name'], 80) +
            struct.pack('<iiI', n['id'], n['parent'], n['flags']) + tr)


def _st(n, name, default, words=1):
    v = n['static'].get(name)
    if v is None or not len(v):
        return [default] * words
    return _width(v, words)


def _sized(b):
    return struct.pack('<I', 4 + len(b)) + b


def to_mdx(m, version=None):
    v = int(version or m['version'] or 800)
    _assign_ids(m)
    out = [b'MDLX', _chunk(b'VERS', struct.pack('<I', v))]
    info = m['info']
    out.append(_chunk(b'MODL', _str(info['name'], 80) + _str(info['anim_file'], 260) + _f(info['extent']) +
                      struct.pack('<I', info['blend_time'])))
    if m['sequences']:
        out.append(_chunk(b'SEQS', b''.join(
            _str(s['name'], 80) + struct.pack('<IIfIfI', s['interval'][0], s['interval'][1], s['move_speed'],
                                              1 if s['non_looping'] else 0, s['rarity'], s['sync']) + _f(s['extent'])
            for s in m['sequences'])))
    if m['global_sequences']:
        out.append(_chunk(b'GLBS', struct.pack('<%dI' % len(m['global_sequences']), *m['global_sequences'])))
    if m['materials']:
        out.append(_chunk(b'MTLS', b''.join(_material_bytes(mat, v) for mat in m['materials'])))
    if m['textures']:
        out.append(_chunk(b'TEXS', b''.join(struct.pack('<I', t['replaceable']) + _str(t['path'], 260) +
                                            struct.pack('<I', t['flags']) for t in m['textures'])))
    if m['texture_anims']:
        out.append(_chunk(b'TXAN', b''.join(_sized(_tracks_bytes(ta, ('KTAT', 'KTAR', 'KTAS')))
                                            for ta in m['texture_anims'])))
    if m['geosets']:
        out.append(_chunk(b'GEOS', b''.join(_geoset_bytes(g, v) for g in m['geosets'])))
    if m['geoset_anims']:
        out.append(_chunk(b'GEOA', b''.join(
            _sized(struct.pack('<fI', ga['alpha'], ga['flags']) + _f(ga['color']) + struct.pack('<i', ga['geoset']) +
                   _tracks_bytes(ga['tracks'], ('KGAO', 'KGAC'))) for ga in m['geoset_anims'])))
    nodes = m['nodes']
    if nodes['Bone']:
        out.append(_chunk(b'BONE', b''.join(_node_bytes(n) + struct.pack('<ii', n['geoset'], n['geoset_anim'])
                                            for n in nodes['Bone'])))
    if nodes['Light']:
        out.append(_chunk(b'LITE', b''.join(_sized(_node_bytes(n) + _light_fixed(n) + _tracks_bytes(
            n['tracks'], ('KLAS', 'KLAE', 'KLAC', 'KLAI', 'KLBI', 'KLBC', 'KLAV'))) for n in nodes['Light'])))
    if nodes['Helper']:
        out.append(_chunk(b'HELP', b''.join(_node_bytes(n) for n in nodes['Helper'])))
    if nodes['Attachment']:
        out.append(_chunk(b'ATCH', b''.join(_sized(_node_bytes(n) + _str(n['path'], 260) +
                                                   struct.pack('<i', n['attachment_id']) +
                                                   _tracks_bytes(n['tracks'], ('KATV',)))
                                            for n in nodes['Attachment'])))
    if m['pivots']:
        out.append(_chunk(b'PIVT', b''.join(_f(p) for p in m['pivots'])))
    if nodes['ParticleEmitter']:
        out.append(_chunk(b'PREM', b''.join(_sized(_node_bytes(n) + _prem_fixed(n) + _tracks_bytes(
            n['tracks'], ('KPEE', 'KPEG', 'KPLN', 'KPLT', 'KPEL', 'KPES', 'KPEV')))
            for n in nodes['ParticleEmitter'])))
    if nodes['ParticleEmitter2']:
        out.append(_chunk(b'PRE2', b''.join(_sized(_node_bytes(n) + _pre2_fixed(n) + _tracks_bytes(
            n['tracks'], ('KP2S', 'KP2R', 'KP2L', 'KP2G', 'KP2E', 'KP2V', 'KP2N', 'KP2W')))
            for n in nodes['ParticleEmitter2'])))
    if nodes['ParticleEmitterPopcorn'] and v >= 900:
        out.append(_chunk(b'CORN', b''.join(_sized(_node_bytes(n) + _corn_fixed(n) + _tracks_bytes(
            n['tracks'], ('KPPA', 'KPPC', 'KPPE', 'KPPL', 'KPPS', 'KPPV')))
            for n in nodes['ParticleEmitterPopcorn'])))
    if nodes['RibbonEmitter']:
        out.append(_chunk(b'RIBB', b''.join(_sized(_node_bytes(n) + _ribb_fixed(n) + _tracks_bytes(
            n['tracks'], ('KRVS', 'KRHA', 'KRHB', 'KRAL', 'KRCO', 'KRTX')))
            for n in nodes['RibbonEmitter'])))
    if m['cameras']:
        out.append(_chunk(b'CAMS', b''.join(
            _sized(_str(c['name'], 80) + _f(c['position']) + _f([c['fov'], c['far'], c['near']]) + _f(c['target']) +
                   _tracks_bytes(c['tracks'], ('KCTR', 'KCRL', 'KTTR'))) for c in m['cameras'])))
    if nodes['EventObject']:
        out.append(_chunk(b'EVTS', b''.join(
            _node_bytes(n) + b'KEVT' + struct.pack('<Ii', len(n['events']), n['event_gseq']) +
            struct.pack('<%dI' % len(n['events']), *n['events']) for n in nodes['EventObject'])))
    if nodes['CollisionShape']:
        out.append(_chunk(b'CLID', b''.join(_clid_bytes(n) for n in nodes['CollisionShape'])))
    if m['face_fx'] and v >= 900:
        out.append(_chunk(b'FAFX', b''.join(_str(x['name'], 80) + _str(x['path'], 260) for x in m['face_fx'])))
    if m['bind_poses'] and v >= 900:
        out.append(_chunk(b'BPOS', struct.pack('<I', len(m['bind_poses'])) + b''.join(_f(x) for x in m['bind_poses'])))
    return b''.join(out)


def _material_bytes(mat, v):
    head = struct.pack('<iI', mat['priority'], mat['flags'])
    if 900 <= v < 1100:
        head += _str(mat['shader'], 80)
    layers = b''.join(_layer_bytes(lay, v) for lay in mat['layers'])
    return _sized(head + b'LAYS' + struct.pack('<I', len(mat['layers'])) + layers)


def _layer_bytes(lay, v):
    b = struct.pack('<IIiiIf', lay['filter'], lay['shading'], lay['texture'] if v < 1100 else 0, lay['texanim'],
                    lay['coord'], lay['alpha'])
    tracks = dict(lay['tracks'])
    if v >= 900:
        b += struct.pack('<f', lay['emissive'])
    if v >= 1000:
        b += _f(lay['fresnel_color']) + struct.pack('<ff', lay['fresnel_opacity'], lay['fresnel_team'])
    if v >= 1100:
        slots = sorted(lay['slots'], key=lambda x: x[0]) or [(0, lay['texture'], None)]
        b += struct.pack('<II', lay['shader_type'], len(slots))
        for slot, tid, track in slots:
            b += struct.pack('<ii', tid, slot)
            if track is not None:
                b += _track_bytes('KMTF', track, 'i')
        tracks.pop('KMTF', None)
    order = ('KMTA', 'KMTF', 'KMTE', 'KFC3', 'KFCA', 'KFTC') if v >= 900 else ('KMTA', 'KMTF')
    return _sized(b + _tracks_bytes(tracks, order))


def _geoset_bytes(g, v):
    verts = g['vertices']
    nv = len(verts)
    normals = g['normals'] if len(g['normals']) == nv else (g['normals'] + [[0.0, 0.0, 1.0]] * nv)[:nv]
    gndx = g['groups_of_vertex'] if len(g['groups_of_vertex']) == nv else (g['groups_of_vertex'] + [0] * nv)[:nv]
    flat_m = [x for row in g['matrices'] for x in row]
    faces = g['faces']
    b = [b'VRTX', struct.pack('<I', nv), _f([c for p in verts for c in p]),
         b'NRMS', struct.pack('<I', nv), _f([c for p in normals for c in p]),
         b'PTYP', struct.pack('<II', 1, 4),
         b'PCNT', struct.pack('<II', 1, len(faces)),
         b'PVTX', struct.pack('<I', len(faces)), struct.pack('<%dH' % len(faces), *faces),
         b'GNDX', struct.pack('<I', nv), bytes(bytearray(x & 0xFF for x in gndx)),
         b'MTGC', struct.pack('<I', len(g['matrices'])), struct.pack('<%dI' % len(g['matrices']),
                                                                    *[len(r) for r in g['matrices']]),
         b'MATS', struct.pack('<I', len(flat_m)), struct.pack('<%dI' % len(flat_m), *flat_m),
         struct.pack('<III', g['material'], g['selection'], g['flags'])]
    if v >= 900:
        b.append(struct.pack('<I', g['lod']) + _str(g['lod_name'], 80))
    b.append(_f(g['extent']))
    b.append(struct.pack('<I', len(g['anims'])))
    b += [_f(a) for a in g['anims']]
    if v >= 900:
        if g['tangents']:
            b += [b'TANG', struct.pack('<I', len(g['tangents'])), _f([c for t in g['tangents'] for c in t])]
        if g['skin']:
            b += [b'SKIN', struct.pack('<I', len(g['skin'])), bytes(bytearray(x & 0xFF for x in g['skin']))]
    uvs = g['uvs'] or [[[0.0, 0.0]] * nv]
    b += [b'UVAS', struct.pack('<I', len(uvs))]
    for uv in uvs:
        b += [b'UVBS', struct.pack('<I', len(uv)), _f([c for p in uv for c in p])]
    return _sized(b''.join(b))


def _light_fixed(n):
    return (struct.pack('<I', n['light_type']) + _f(_st(n, 'AttenuationStart', 0.0) + _st(n, 'AttenuationEnd', 0.0)) +
            _f(_st(n, 'Color', 1.0, 3)) + _f(_st(n, 'Intensity', 0.0)) + _f(_st(n, 'AmbColor', 1.0, 3)) +
            _f(_st(n, 'AmbIntensity', 0.0)))


def _prem_fixed(n):
    return (_f(_st(n, 'EmissionRate', 0.0) + _st(n, 'Gravity', 0.0) + _st(n, 'Longitude', 0.0) +
               _st(n, 'Latitude', 0.0)) + _str(n['path'], 260) +
            _f(_st(n, 'LifeSpan', 0.0) + _st(n, 'InitVelocity', 0.0)))


def _pre2_fixed(n):
    seg = ((n['segment_color'] or []) + [[1.0, 1.0, 1.0]] * 3)[:3]
    uv = [n['uv_anims'].get(k, [0, 0, 1]) for k in ('LifeSpanUVAnim', 'DecayUVAnim', 'TailUVAnim', 'TailDecayUVAnim')]
    return (_f(_st(n, 'Speed', 0.0) + _st(n, 'Variation', 0.0) + _st(n, 'Latitude', 0.0) + _st(n, 'Gravity', 0.0) +
               _st(n, 'LifeSpan', 0.0) + _st(n, 'EmissionRate', 0.0) + _st(n, 'Width', 0.0) + _st(n, 'Length', 0.0)) +
            struct.pack('<IIII', n['filter'], n['rows'], n['columns'], n['head_tail']) +
            _f(_st(n, 'TailLength', 0.0) + _st(n, 'Time', 0.0)) + _f([c for row in seg for c in row]) +
            bytes(bytearray(int(x) & 0xFF for x in n['alpha3'])) + _f(n['scaling3']) +
            _i([x for row in uv for x in row]) +
            struct.pack('<iIiI', n['texture'], n['squirt'], n['priority'], n['replaceable']))


def _corn_fixed(n):
    return (_f(_st(n, 'LifeSpan', 0.0) + _st(n, 'EmissionRate', 1.0) + _st(n, 'Speed', 0.0)) +
            _f(_st(n, 'Color', 1.0, 3)) + _f(_st(n, 'Alpha', 1.0)) + struct.pack('<I', n['replaceable']) +
            _str(n['path'], 260) + _str(n['anim_guide'], 260))


def _ribb_fixed(n):
    return (_f(_st(n, 'HeightAbove', 0.0) + _st(n, 'HeightBelow', 0.0) + _st(n, 'Alpha', 1.0)) +
            _f(_st(n, 'Color', 1.0, 3)) + _f(_st(n, 'LifeSpan', 0.0)) +
            struct.pack('<iIIII', int(_st(n, 'TextureSlot', 0)[0]), n['emission'], n['rows'], n['columns'],
                        n['material']) + _f(_st(n, 'Gravity', 0.0)))


def _clid_bytes(n):
    want = SHAPE_VERTICES[n['shape']]
    verts = (n['shape_vertices'] + [[0.0, 0.0, 0.0]] * want)[:want]
    b = _node_bytes(n) + struct.pack('<I', n['shape']) + _f([c for p in verts for c in p])
    if n['shape'] in (2, 3):
        b += _f([n['radius']])
    return b


def _assign_ids(m):
    used = set()
    for kind in NODE_KINDS:
        for n in m['nodes'][kind]:
            if n['id'] is not None:
                used.add(n['id'])
    nxt = 0
    for kind in NODE_KINDS:
        for n in m['nodes'][kind]:
            if n['id'] is None:
                while nxt in used:
                    nxt += 1
                n['id'] = nxt
                used.add(nxt)
                m['notes'].append('%s "%s" had no ObjectId: %d given' % (kind, n['name'], nxt))


def counts(m):
    nodes = m['nodes']
    return {'version': m['version'], 'sequences': len(m['sequences']), 'global_sequences': len(m['global_sequences']),
            'textures': len(m['textures']), 'materials': len(m['materials']),
            'layers': sum(len(x['layers']) for x in m['materials']), 'texture_anims': len(m['texture_anims']),
            'geosets': len(m['geosets']), 'vertices': sum(len(g['vertices']) for g in m['geosets']),
            'faces': sum(len(g['faces']) // 3 for g in m['geosets']), 'geoset_anims': len(m['geoset_anims']),
            'bones': len(nodes['Bone']), 'nodes': sum(len(nodes[k]) for k in NODE_KINDS),
            'cameras': len(m['cameras']), 'pivots': len(m['pivots'])}


def mdx_counts(data):
    from doctor.fix import mdx_struct
    x = mdx_struct.read(data)
    nv = nf = 0
    for g in x.geos:
        parts = g.get('parts') or {}
        nv += parts.get('VRTX', (0,))[0]
        nf += parts.get('PVTX', (0,))[0] // 3
    return {'version': x.version, 'sequences': len(x.seqs), 'global_sequences': len(x.glbs),
            'textures': len(x.texs), 'materials': len(x.mats), 'layers': sum(len(mm['layers']) for mm in x.mats),
            'texture_anims': len(x.txan), 'geosets': len(x.geos), 'vertices': nv, 'faces': nf,
            'geoset_anims': len(x.geoa), 'bones': sum(1 for n in x.nodes if n['kind'] == b'BONE'),
            'nodes': len(x.nodes), 'cameras': len(x.cams), 'pivots': x.pivots}, list(x.notes)


def convert(text, version=None):
    m = parse(text)
    version_mdl = m['version']
    if not version and m['version'] > WRITE_MAX:
        m['notes'].append('MDL version %d written as MDX %d (the newer 3.0 light fields have no known layout; %d is '
                          'what the readers know)' % (m['version'], WRITE_MAX, WRITE_MAX))
        version = WRITE_MAX
    data = to_mdx(m, version)
    want = counts(m)
    if version:
        want['version'] = int(version)
    got, read_notes = mdx_counts(data)
    diff = [k for k in want if want[k] != got.get(k)]
    if diff:
        raise ValueError('the MDX written does not read back with the MDL counts: %s'
                         % ', '.join('%s %s != %s' % (k, want[k], got.get(k)) for k in diff))
    notes = list(m['notes']) + ['the MDX written: %s' % n for n in read_notes]
    return data, {'version': want['version'], 'version_mdl': version_mdl, 'counts': want, 'notes': notes,
                  'read_notes': read_notes}


def compare(mdx_a, mdx_b, tol=1e-3):
    from doctor.fix import mdx_struct
    a, b = mdx_struct.read(mdx_a), mdx_struct.read(mdx_b)
    out = []

    def same(what, x, y):
        if x != y:
            out.append('%s: %r != %r' % (what, x, y))
    same('version', a.version, b.version)
    same('sequences', [(s['name'], s['start'], s['end']) for s in a.seqs],
         [(s['name'], s['start'], s['end']) for s in b.seqs])
    same('global sequences', a.glbs, b.glbs)
    same('textures', [(t['replaceable'], t['path'].lower(), t['flags']) for t in a.texs],
         [(t['replaceable'], t['path'].lower(), t['flags']) for t in b.texs])

    def layers(x):
        return [[(ly['filter'], ly['shading'], ly['texture'], ly['texanim'], ly['coord']) for ly in mm['layers']]
                for mm in x.mats]
    same('materials', layers(a), layers(b))
    same('nodes', [(n['kind'], n['name'], n['id'], n['parent'], n['flags']) for n in a.nodes],
         [(n['kind'], n['name'], n['id'], n['parent'], n['flags']) for n in b.nodes])
    ta = sorted((t.owner, t.tag, t.count, t.interp, t.gseq, tuple(t.frames)) for t in a.tracks)
    tb = sorted((t.owner, t.tag, t.count, t.interp, t.gseq, tuple(t.frames)) for t in b.tracks)
    if ta != tb:
        sa, sb = set(ta), set(tb)
        out.append('tracks: %d only in the first, %d only in the second (e.g. %s / %s)'
                   % (len(sa - sb), len(sb - sa), sorted(sa - sb)[:1], sorted(sb - sa)[:1]))
    same('geosets', len(a.geos), len(b.geos))
    for i, (ga, gb) in enumerate(zip(a.geos, b.geos)):
        pa, pb = ga.get('parts') or {}, gb.get('parts') or {}
        same('geoset %d parts' % i, dict((k, v[0]) for k, v in pa.items()), dict((k, v[0]) for k, v in pb.items()))
        if 'VRTX' in pa and 'VRTX' in pb and pa['VRTX'][0] == pb['VRTX'][0]:
            n = pa['VRTX'][0] * 3
            va = struct.unpack_from('<%df' % n, a.data, pa['VRTX'][1])
            vb = struct.unpack_from('<%df' % n, b.data, pb['VRTX'][1])
            worst = max([abs(x - y) for x, y in zip(va, vb)] or [0])
            if worst > tol * max(1.0, max([abs(x) for x in vb] or [1])):
                out.append('geoset %d: a vertex moved by %g' % (i, worst))
        if 'PVTX' in pa and 'PVTX' in pb and pa['PVTX'][0] == pb['PVTX'][0]:
            n = pa['PVTX'][0]
            if a.data[pa['PVTX'][1]:pa['PVTX'][1] + 2 * n] != b.data[pb['PVTX'][1]:pb['PVTX'][1] + 2 * n]:
                out.append('geoset %d: the faces differ' % i)
    same('cameras', [c['name'] for c in a.cams], [c['name'] for c in b.cams])
    same('pivots', a.pivots, b.pivots)
    return out
