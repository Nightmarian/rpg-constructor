LIMIT = 1.8
FLOOR = 0.6


def fit_scale(width, height, room_w, room_h, limit=LIMIT, floor=FLOOR):
    """Масштаб листа в области просмотра: вписываем, но не мельче floor (дальше работает прокрутка)."""
    fit = min(limit, max(1, room_w) / max(1, width), max(1, room_h) / max(1, height))
    return max(floor, fit)


ZOOMS = (0.25, 0.33, 0.5, 0.6, 0.75, 1.0, 1.25, 1.5, 2.0, 3.0, 4.0)
MAX_PIXELS = 16000000


def next_zoom(current, direction):
    """Ближайший шаг масштаба выше (direction > 0) или ниже (direction < 0) текущего."""
    if direction > 0:
        return next((z for z in ZOOMS if z > current * 1.001), ZOOMS[-1])
    return next((z for z in reversed(ZOOMS) if z < current * 0.999), ZOOMS[0])


def cap_scale(scale, width, height, pixels=MAX_PIXELS):
    """Не даёт увеличенному листу занять слишком много памяти."""
    area = max(1, width) * max(1, height)
    return min(scale, (pixels / area) ** 0.5)


def view_box(x0, y0, view_w, view_h, scale, width, height):
    """Какая часть листа (в пикселях исходника) видна в окне просмотра."""
    scale = max(scale, 0.001)
    left = min(max(0, int(x0 / scale)), max(0, width - 1))
    top = min(max(0, int(y0 / scale)), max(0, height - 1))
    right = min(width, int((x0 + view_w) / scale) + 2)
    bottom = min(height, int((y0 + view_h) / scale) + 2)
    return (left, top, max(left + 1, right), max(top + 1, bottom))


BACKGROUND = (48, 52, 60)


def flatten(image, color=BACKGROUND):
    """Склеивает прозрачный лист с фоном: непрозрачные картинки Tk показывает и прокручивает быстрее."""
    from PIL import Image
    base = Image.new('RGBA', image.size, color + (255,))
    base.alpha_composite(image.convert('RGBA'))
    return base.convert('RGB')


def area_covers(area, x, y, view_w, view_h, full_w, full_h, margin=0.15):
    """Покрывает ли уже нарисованная область видимую часть с запасом по краям."""
    if not area:
        return False
    mx, my = view_w * margin, view_h * margin
    return (area[0] <= max(0, x - mx) and area[1] <= max(0, y - my)
            and area[2] >= min(full_w, x + view_w + mx) and area[3] >= min(full_h, y + view_h + my))
