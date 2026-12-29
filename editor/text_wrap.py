def wrap_text(text, measure, width, max_lines=3):
    """Разбивает текст на строки не шире width пикселей (measure(строка) -> ширина).

    Переносит по словам, слишком длинное слово ломает по буквам, а если строк
    больше max_lines, последнюю обрезает и ставит «…».
    """
    width = max(20, int(width))
    lines = []
    line = ''
    for word in str(text).split():
        while measure(word) > width:
            cut = len(word)
            while cut > 1 and measure(word[:cut]) > width:
                cut -= 1
            if line:
                lines.append(line)
                line = ''
            lines.append(word[:cut])
            word = word[cut:]
        if not word:
            continue
        candidate = line + ' ' + word if line else word
        if measure(candidate) <= width:
            line = candidate
        else:
            lines.append(line)
            line = word
    if line:
        lines.append(line)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        last = lines[-1]
        while last and measure(last + '\u2026') > width:
            last = last[:-1]
        lines[-1] = last.rstrip() + '\u2026'
    return lines or ['']
