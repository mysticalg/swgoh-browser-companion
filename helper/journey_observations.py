"""Copy plain diagnostic collections without re-dispatching every scalar.

This is still a deep copy with the caller's shared memo. Mutable observations
never leak across a failed combat transaction, including aliases to gameplay
objects. Unknown types use the normal deepcopy protocol unchanged.
"""
from copy import deepcopy

_SCALARS = frozenset((str, bytes, int, float, bool, type(None)))
_MISSING = object()


class _FrozenDict(dict):
    def __deepcopy__(self, memo):
        if self._shareable:
            return self
        result = _FrozenDict()
        memo[id(self)] = result
        dict.update(result, {deepcopy(key, memo): deepcopy(value, memo) for key, value in self.items()})
        result._shareable = False
        return result

    def _readonly(self, *args, **kwargs):
        raise TypeError('Completed diagnostic observations are immutable')

    __setitem__ = __delitem__ = clear = pop = popitem = setdefault = update = __ior__ = _readonly


class _FrozenList(list):
    def __deepcopy__(self, memo):
        if self._shareable:
            return self
        result = _FrozenList()
        memo[id(self)] = result
        list.extend(result, (deepcopy(value, memo) for value in self))
        result._shareable = False
        return result

    def _readonly(self, *args, **kwargs):
        raise TypeError('Completed diagnostic observations are immutable')

    __setitem__ = __delitem__ = append = clear = extend = insert = pop = remove = reverse = sort = __iadd__ = __imul__ = _readonly


def _snapshot(value, memo):
    kind = type(value)
    if kind in _SCALARS:
        return value, True
    prior = memo.get(id(value), _MISSING)
    if prior is not _MISSING:
        # Cyclic observations remain correctly deep-copyable, but are not
        # shareable immutable trees. Real native trace rows are acyclic.
        return prior, False
    if kind is dict:
        result = _FrozenDict()
        memo[id(value)] = result
        shareable = True
        for key, item in value.items():
            new, safe = _snapshot(item, memo)
            shareable = shareable and safe and type(key) in _SCALARS
            dict.__setitem__(result, deepcopy(key, memo), new)
        result._shareable = shareable
        return result, shareable
    if kind is list:
        result = _FrozenList()
        memo[id(value)] = result
        shareable = True
        for item in value:
            new, safe = _snapshot(item, memo)
            shareable = shareable and safe
            list.append(result, new)
        result._shareable = shareable
        return result, shareable
    if kind is tuple:
        rows = [_snapshot(item, memo) for item in value]
        return tuple(item for item, _ in rows), all(safe for _, safe in rows)
    return deepcopy(value, memo), False


class ObservationTrace(list):
    """List-compatible log whose completed rows retain their observed values.

    Rows snapshot nested containers once on append. A transaction can then
    share immutable history and copy only the outer list. Reads and JSON
    encoding retain the ordinary list/dictionary shape.
    """
    def append(self, value):
        list.append(self, _snapshot(value, {})[0])

    def extend(self, values):
        for value in values:
            self.append(value)

    def insert(self, index, value):
        list.insert(self, index, _snapshot(value, {})[0])

    def __setitem__(self, index, value):
        list.__setitem__(self, index, [_snapshot(row, {})[0] for row in value]
                         if isinstance(index, slice) else _snapshot(value, {})[0])

    def __iadd__(self, values):
        self.extend(values)
        return self

    def __deepcopy__(self, memo):
        result = ObservationTrace()
        memo[id(self)] = result
        list.extend(result, (deepcopy(row, memo) for row in self))
        return result


def copy_observations(value, memo):
    kind = type(value)
    if kind in _SCALARS:
        return value
    prior = memo.get(id(value), _MISSING)
    if prior is not _MISSING:
        return prior
    if kind is list:
        result = []
        memo[id(value)] = result
        for item in value:
            result.append(item if type(item) in _SCALARS else copy_observations(item, memo))
        return result
    if kind is dict:
        result = {}
        memo[id(value)] = result
        for key, item in value.items():
            if type(key) not in _SCALARS:
                key = deepcopy(key, memo)
            result[key] = item if type(item) in _SCALARS else copy_observations(item, memo)
        return result
    return deepcopy(value, memo)
