"""Bounded inspection of additive GET adapters, without running a request.

New adapters expose their delegate with ``__wrapped__``. Older installed
adapters predate that convention, so only their conventional delegate closure
names are followed. A class installation flag alone cannot establish that an
adapter is still reachable after another feature replaces ``do_GET``.
"""

MAX_ADAPTERS = 64
_DELEGATE_NAMES = frozenset(('original', 'original_get', 'original_post', 'previous'))


def contains(handler, module, qualname, method='do_GET'):
    if method not in ('do_GET', 'do_POST'):
        return False
    current = getattr(handler, method, None)
    visited = set()
    for _ in range(MAX_ADAPTERS):
        if not callable(current) or id(current) in visited:
            return False
        visited.add(id(current))
        if (getattr(current, '__module__', None) == module
                and getattr(current, '__qualname__', None) == qualname):
            return True
        delegate = getattr(current, '__wrapped__', None)
        if delegate is None:
            code = getattr(current, '__code__', None)
            closure = getattr(current, '__closure__', None)
            delegates = []
            for name, cell in zip(getattr(code, 'co_freevars', ()), closure or ()):
                if name in _DELEGATE_NAMES:
                    try:
                        value = cell.cell_contents
                    except ValueError:
                        continue
                    if callable(value):
                        delegates.append(value)
            if len(delegates) != 1:
                return False
            delegate = delegates[0]
        current = delegate
    return False
