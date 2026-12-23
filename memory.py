"""Project parameter protection and conservative, order-independent impact hints."""

_GEOMETRY = {'z1', 'z2', 'module', 'bore', 'width', 'stroke', 'stops'}
_MOTION = {'rpm', 'ratio', 'target', 'stroke', 'stops', 'z1', 'z2'}
_LOAD = {'power', 'torque', 'service', 'eff', 'rated'}
_ENGINEERING = _GEOMETRY | _MOTION | _LOAD
_GLOBAL = {'kind', 'level', 'title', 'requirements', 'idea', 'projectType'}
# Use stable IDs, not editable (and possibly repeated) step names. For custom
# stages, assume any engineering input may have been used in the model prompt.
_INPUTS = {
    'design': _ENGINEERING,
    'route': _MOTION | {'module'},
    'analysis': _ENGINEERING | {'drawings', 'improvements'},
    'report': _ENGINEERING,
    'cad': _GEOMETRY | {'ratio', 'rpm'},
    'drawing': _GEOMETRY | {'drawings'},
    'film': _GEOMETRY | _MOTION | {'improvements'},
    'slides': _ENGINEERING | {'improvements'},
    'control': _MOTION | _LOAD,
}
_MISSING = object()


def _changed(before, after):
    for key in before.keys() | after.keys():
        a, b = before.get(key, _MISSING), after.get(key, _MISSING)
        # JSON true is not 1, but 1 and 1.0 denote the same engineering value.
        if a != b or isinstance(a, bool) != isinstance(b, bool):
            yield key


def guard(before, after, mem):
    """Reject a changed or removed locked value before applying a revision."""
    locked = set((mem or {}).get('locks') or ())
    conflicts = sorted(locked.intersection(_changed(before, after)))
    if conflicts:
        raise ValueError('参数已锁定，请先在工程记忆中解锁：' + '、'.join(conflicts))


def impact(before, after, steps) -> list[str]:
    """Return enabled stages to review, preserving the project's flow order."""
    changes = set(_changed(before, after))
    result = []
    for step in steps:
        key = step.get('id')
        if not key or not step.get('enabled', True) or key in result:
            continue
        if changes & (_GLOBAL | _INPUTS.get(key, _ENGINEERING | {'drawings', 'improvements'})):
            result.append(key)
    return result
