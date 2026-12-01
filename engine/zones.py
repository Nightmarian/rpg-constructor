def object_zones(project, m):
    defs = project.get('object_defs', {})
    zones = []
    for o in m.get('objects', []):
        od = defs.get(o['def'])
        if od is None:
            continue
        for zx, zy, zw, zh in od.get('zones', []):
            left = o['x'] + zx
            top = o['y'] + zy
            zones.append((left, top, left + zw, top + zh))
    return zones
