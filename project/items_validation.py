import math
import re

ID = re.compile(r'^item_\d+$')
KINDS = ('item', 'key')
STACK_LIMIT = 999


def check(p):
    items = p.get('items', {})
    if type(items) is not dict:
        raise ValueError('Invalid item list')
    for key, item in items.items():
        if not isinstance(key, str) or not ID.match(key):
            raise ValueError('Invalid item id: ' + str(key))
        if type(item) is not dict:
            raise ValueError('Invalid item: ' + key)
        name = item.get('name')
        if not isinstance(name, str) or not name.strip() or len(name) > 60:
            raise ValueError('Invalid item name: ' + key)
        if not isinstance(item.get('description', ''), str) or len(item.get('description', '')) > 600:
            raise ValueError('Invalid item description: ' + key)
        if not isinstance(item.get('icon', ''), str) or len(item.get('icon', '')) > 1000:
            raise ValueError('Invalid item icon: ' + key)
        if item.get('kind', 'item') not in KINDS:
            raise ValueError('Invalid item kind: ' + key)
        stack = item.get('stack', 99)
        if type(stack) is not int or not 1 <= stack <= STACK_LIMIT:
            raise ValueError('Invalid item stack: ' + key)
        if type(item.get('consume', True)) is not bool:
            raise ValueError('Invalid item consume flag: ' + key)
        if type(item.get('on_use', [])) is not list:
            raise ValueError('Invalid item use commands: ' + key)
