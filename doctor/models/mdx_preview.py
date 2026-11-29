# The preview copy of a model for a SPRITE frame: version 800, facing the screen, only Stand, the scale and center measured, checked by the strict reader.


class UIFailed(Exception):
    pass


PV_TRANSPARENT = 'war3mapImported\\KKUI\\pv\\transparente.tga'
_FINAL_DEFECTS = ('bone_bad_geosetId', 'bone_bad_geosetAnimId')


def _mdx_version(data_bytes):
    import struct
    if data_bytes[:8] != b'MDLXVERS' or len(data_bytes) < 16:
        return None
    return struct.unpack_from('<I', data_bytes, 12)[0]


def _fix_bad_extents(d):
    v = _mdx_version(d)
    if v is None or v > 800:
        return d
    import math
    import struct
    from doctor.models import mdx_boxes
    from doctor.models import mdxnodes as mn
    chunks = mn.parse_chunks(d)
    geos = next((c for c in chunks if c[0] == b'GEOS'), None)
    if geos is None:
        return d
    gsets = mn.split_geosets(geos[1])
    changed = False
    for g in gsets:
        parts, after = mn.geoset_parts(g)
        ext = struct.unpack_from('<7f', g, after + 12)
        if any(math.isnan(x) or math.isinf(x) or abs(x) > 1e7 for x in ext):
            nv = parts[b'VRTX'][1]
            vs = struct.unpack_from('<%df' % (nv * 3), g, parts[b'VRTX'][2])
            lo, hi = mdx_boxes.bounds(vs)
            struct.pack_into('<7f', g, after + 12, *mdx_boxes.extents_from(lo, hi))
            changed = True
    if not changed:
        return d
    geos[1] = bytearray(b''.join(struct.pack('<I', len(g) + 4) + bytes(g) for g in gsets))
    return b'MDLX' + b''.join(c[0] + struct.pack('<I', len(c[1])) + bytes(c[1]) for c in chunks)


def preview_copy(data_bytes, accept_hd=False, _bench_geoa_defect=False, texture_exists=None, _old_copy=False,
                 kind='unit', view_name='auto', map_height=None, aspect_ratio=None, info=None):
    from doctor.fix import mdx_struct
    from doctor.models import mdx_800
    from doctor.models import mdx_boxes
    from doctor.models import mdx_ui
    from doctor.models import mdx_strict
    if kind not in ('unit', 'effect'):
        raise UIFailed('defeito: copy kind %r (unit or effect)' % (kind,))
    effect = kind == 'effect'
    done = info
    if effect and (accept_hd or _bench_geoa_defect or _old_copy):
        raise UIFailed('defeito: an effect copy has no bench switches')

    def defeito(e):
        return UIFailed('defeito: %s: %s' % (type(e).__name__, e))

    def cannot_read(e):
        v = _mdx_version(data_bytes)
        if v is not None and v > 800:
            return UIFailed('material_hd: v%d %s' % (v, type(e).__name__))
        return defeito(e)
    try:
        m = mdx_struct.read(data_bytes)
        stand = any(q['name'].lower().startswith('stand') for q in m.seqs)
    except Exception as e:
        raise cannot_read(e)
    if effect and not m.seqs:
        raise UIFailed('sem_stand: the effect model has no sequence')
    if not stand and not effect:
        raise UIFailed('sem_stand')
    try:
        d, info = mdx_800.convert(data_bytes)
    except Exception as e:
        raise cannot_read(e)
    if info.get('hd_materials', 0) > 0:
        if not accept_hd:
            raise UIFailed('material_hd: v%s %d HD material(s)' % (_mdx_version(data_bytes), info['hd_materials']))
        d = data_bytes
    try:
        d, _i = mdx_boxes.fix(d)
        d = _fix_bad_extents(d)
    except Exception as e:
        raise defeito(e)
    if _i.get('mats') and not (_bench_geoa_defect or _old_copy):
        raise UIFailed(
            'defeito: the source: geoset_indice: %d matrix id(s) (MATS) that are no node of the model' % _i['mats']
        )
    try:
        if effect:
            c, _inf = mdx_ui.effect_preview(d, transparent=PV_TRANSPARENT, view=view_name,
                                            box=mdx_ui.EFFECT_BOX if map_height is None else map_height,
                                            aspect=0.6 if aspect_ratio is None else aspect_ratio)
            k, cx, cy = _inf['k'], _inf['cx'], _inf['cy']
            _bbox = (
                mdx_ui.EFFECT_BOX if map_height is None else map_height,
                0.6 if aspect_ratio is None else aspect_ratio,
            )
            if done is not None:
                done.update(_inf)
        elif _bench_geoa_defect or _old_copy:
            c, _n, k, cx, cy = mdx_ui.facing_preview_old(
                d, transparent=PV_TRANSPARENT, free_bones=not _bench_geoa_defect
            )
        else:
            c, _n, k, cx, cy = mdx_ui.facing_preview(d, transparent=PV_TRANSPARENT)
    except ValueError as e:
        if str(e) == 'the turned copy has no extent':
            raise UIFailed('caixa_vazia')
        if str(e).startswith('framing out of range'):
            raise UIFailed('defeito: framing: %s' % e)
        raise defeito(e)
    except Exception as e:
        raise defeito(e)
    if _bench_geoa_defect or _old_copy:
        return c, k, cx, cy
    try:
        if (_mdx_version(c) or 0) > 800:
            from doctor.models import mdxdeep
            r = mdxdeep.deep(c)
            matches = [(x, str(r[x])) for x in _FINAL_DEFECTS if r.get(x)]
        else:
            matches = mdx_strict.verify(c, prior=True, texture_exists=None if texture_exists is None else (
                lambda cpath: True if cpath.lower() == PV_TRANSPARENT.lower() else texture_exists(cpath)), **(
                    {'kind': 'effect', 'bbox': _bbox} if effect else {}))
    except Exception as e:
        raise defeito(e)
    if matches:
        raise UIFailed('defeito: the final copy: %s' % '; '.join('%s: %s' % a for a in matches[:3]))
    return c, k, cx, cy
