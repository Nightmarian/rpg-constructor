import ast
import gettext
import io
import re
import struct
from collections import Counter
from pathlib import Path

CODE = re.compile(r'^[a-z]{2,3}$')
BRACE = re.compile(r'\{(\d+)(?:![rsa])?(?::[^{}]*)?\}')
PERCENT = re.compile(r'%(?:\([^)]+\))?[-+ #0]*\d*(?:\.\d+)?[sdifrxXeEgGc]')


def holders(text):
    return Counter(BRACE.findall(text) + PERCENT.findall(text))


def parse(text):
    entries = []
    state = dict(cur=None, field=None, pending=False)

    def flush():
        if state['cur'] is not None:
            entries.append(state['cur'])
        state['cur'] = None

    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith('#~'):
            continue
        if line.startswith('#'):
            if state['cur'] is not None and state['cur']['strs']:
                flush()
            if line.startswith('#,') and 'fuzzy' in line:
                state['pending'] = True
            continue
        cur = state['cur']
        if line.startswith('"'):
            if cur is not None and state['field'] is not None:
                piece = ast.literal_eval(line)
                field = state['field']
                if isinstance(field, int):
                    cur['strs'][field] += piece
                else:
                    cur[field] += piece
            continue
        word, _sep, rest = line.partition(' ')
        if word in ('msgctxt', 'msgid') and cur is not None and cur['strs']:
            flush()
            cur = None
        if cur is None:
            cur = dict(ctx=None, id='', plural=None, strs={}, fuzzy=state['pending'])
            state['cur'] = cur
            state['pending'] = False
        value = ast.literal_eval(rest.strip())
        if word == 'msgctxt':
            cur['ctx'] = value
            state['field'] = 'ctx'
        elif word == 'msgid':
            cur['id'] = value
            state['field'] = 'id'
        elif word == 'msgid_plural':
            cur['plural'] = value
            state['field'] = 'plural'
        elif word.startswith('msgstr'):
            found = re.match(r'msgstr\[(\d+)\]$', word)
            index = int(found.group(1)) if found else 0
            cur['strs'][index] = value
            state['field'] = index
    flush()
    return entries


def build_mo(messages):
    keys = sorted(messages)
    ids = b''
    strs = b''
    offsets = []
    for key in keys:
        value = messages[key]
        offsets.append((len(ids), len(key), len(strs), len(value)))
        ids += key + b'\0'
        strs += value + b'\0'
    keystart = 7 * 4 + 16 * len(keys)
    valuestart = keystart + len(ids)
    koffsets = []
    voffsets = []
    for id_off, id_len, str_off, str_len in offsets:
        koffsets += [id_len, id_off + keystart]
        voffsets += [str_len, str_off + valuestart]
    table = koffsets + voffsets
    head = struct.pack('<Iiiiiii', 0x950412DE, 0, len(keys), 7 * 4, 7 * 4 + len(keys) * 8, 0, 0)
    return head + struct.pack('<%di' % len(table), *table) + ids + strs


def compile_po(text):
    messages = {}
    skipped = 0
    language = ''
    header = 'Content-Type: text/plain; charset=UTF-8\n'
    for entry in parse(text):
        strs = [entry['strs'][i] for i in sorted(entry['strs'])]
        if entry['id'] == '' and entry['ctx'] is None:
            header = strs[0] if strs else header
            found = re.search(r'^Language:\s*([A-Za-z_@-]+)', header, re.M)
            if found:
                language = found.group(1)
            continue
        if entry['fuzzy'] or not strs or not all(s.strip() for s in strs):
            continue
        allowed = [holders(entry['id'])]
        if entry['plural'] is not None:
            allowed.append(holders(entry['plural']))
        if not all(holders(s) in allowed for s in strs):
            skipped += 1
            continue
        key = entry['id'] if entry['ctx'] is None else entry['ctx'] + '\x04' + entry['id']
        if entry['plural'] is not None:
            key += '\0' + entry['plural']
        messages[key.encode('utf-8')] = '\0'.join(strs).encode('utf-8')
    if re.search(r'charset=[^\s;]+', header):
        header = re.sub(r'charset=[^\s;\\]+', 'charset=UTF-8', header)
    else:
        header = 'Content-Type: text/plain; charset=UTF-8\n' + header
    messages[b''] = header.encode('utf-8')
    return build_mo(messages), len(messages) - 1, skipped, language


def guess_code(language, stem):
    for source in (language, stem):
        text = str(source or '').lower()
        found = re.match(r'^(?:rpg[._-])?([a-z]{2,3})(?:[._@-].*)?$', text)
        if found and CODE.match(found.group(1)):
            return found.group(1)
    return ''


def install(root, source, ask_code):
    source = Path(source)
    data = source.read_bytes()
    language = ''
    skipped = 0
    if source.suffix.lower() == '.po':
        mo, count, skipped, language = compile_po(data.decode('utf-8-sig'))
    else:
        mo = data
        count = 0
    catalog = gettext.GNUTranslations(io.BytesIO(mo))
    if not count:
        count = max(0, len(getattr(catalog, '_catalog', {})) - 1)
    code = guess_code(language, source.stem)
    if not CODE.match(code or ''):
        code = (ask_code(code or '') or '').strip().lower()
        if not CODE.match(code):
            raise ValueError('Bad language code')
    folder = Path(root) / 'assets' / 'locales' / code / 'LC_MESSAGES'
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / 'rpg.mo'
    if target.exists():
        backup = folder / 'rpg.mo.bak'
        backup.write_bytes(target.read_bytes())
    target.write_bytes(mo)
    return code, count, skipped
