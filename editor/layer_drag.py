import math
from engine.layers import stack
from support.i18n import _

ALPHA_MIN = 8


def install(app):
    state = dict(layer=None, last=None, sx=0, sy=0, ox=0.0, oy=0.0, moved=False)

    def hits(e):
        found = []
        zoom = app.zoom
        for layer in reversed(stack(app.world.map)):
            if layer.get('kind') != 'image' or not layer.get('visible', True):
                continue
            data = app.scene.layer_frames(layer)
            if not data or not data[0]:
                continue
            frame = data[0][0]
            scale = max(0.01, float(layer.get('scale', 1.0)))
            tw = frame.width * scale * zoom
            th = frame.height * scale * zoom
            if tw < 1 or th < 1:
                continue
            k = float(layer.get('parallax', 1.0))
            px = (layer.get('offset_x', 0.0) - app.cx * k) * zoom
            py = (layer.get('offset_y', 0.0) - app.cy * k) * zoom
            repeat = layer.get('repeat', 'none')
            lx = (e.x - px) % tw if repeat in ('x', 'both') else e.x - px
            ly = (e.y - py) % th if repeat in ('y', 'both') else e.y - py
            if not (0 <= lx < tw and 0 <= ly < th):
                continue
            ix = min(frame.width - 1, int(lx / tw * frame.width))
            iy = min(frame.height - 1, int(ly / th * frame.height))
            if frame.getpixel((ix, iy))[3] > ALPHA_MIN:
                found.append(layer)
        return found

    def press(e, cycle):
        app.canvas.focus_set()
        state['layer'] = None
        if app.playing or app.job or app.modal:
            return
        found = hits(e)
        if not found:
            app.status.set(_('Здесь нет слоя-картинки. Shift + мышь — двигать слой под курсором, Ctrl + Shift — слой ниже.'))
            return
        layer = found[0]
        if cycle and state['last'] is not None:
            ids = [item['id'] for item in found]
            if state['last'] in ids:
                layer = found[(ids.index(state['last']) + 1) % len(found)]
        state.update(layer=layer, last=layer['id'], sx=e.x, sy=e.y, ox=float(layer.get('offset_x', 0.0)), oy=float(layer.get('offset_y', 0.0)), moved=False)
        app.status.set(_('Слой «{0}»: тяните мышью, не отпуская Shift.').format(str(layer.get('name', layer['id']))))

    def move(e):
        layer = state['layer']
        if layer is None:
            return
        layer['offset_x'] = round(state['ox'] + (e.x - state['sx']) / app.zoom, 2)
        layer['offset_y'] = round(state['oy'] + (e.y - state['sy']) / app.zoom, 2)
        state['moved'] = True
        app.dirty = True
        app.invalidate()

    def release(e):
        layer = state['layer']
        if layer is not None and state['moved']:
            app.status.set(_('Слой «{0}»: смещение {1}, {2}. Окно «Слои карты» покажет новые значения после повторного открытия.').format(str(layer.get('name', layer['id'])), str(layer['offset_x']), str(layer['offset_y'])))
        state['layer'] = None

    canvas = app.canvas
    canvas.bind('<Shift-Button-1>', lambda e: press(e, False), add='+')
    canvas.bind('<Control-Shift-Button-1>', lambda e: press(e, True), add='+')
    canvas.bind('<Shift-B1-Motion>', move, add='+')
    canvas.bind('<Control-Shift-B1-Motion>', move, add='+')
    canvas.bind('<ButtonRelease-1>', release, add='+')
