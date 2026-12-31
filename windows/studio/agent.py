"""Windows scene merge support only; no agent CLI or MCP service."""
import json
import re

__all__ = ['merge']

# Keep the merge behavior from mac/studio/agent.py without importing its CLI.
_SECOND = r"^\d+(?:\.\d*)?$"
_TIMED = ("cuts", "speech", "pushes")


def _second(key):
    return float(key) if re.fullmatch(_SECOND, key) else None


def _by_time(keys, patch, path):
    """Change single entries of a list that runs in time, each [second, value] or {"at": second}, by their second."""
    from .schema import Problem

    out = {}
    for k in keys:
        out.setdefault(k[0] if isinstance(k, list) else k["at"], []).append(k)
    for key, val in patch.items():
        at = _second(key)
        matches = [t for t in out if abs(t-at) < 1e-6]
        if sum(len(out[t]) for t in matches) > 1:
            raise Problem(f"{path}.{key}", "Several entries at this second. Give the whole list to change them")
        if matches: at = matches[0]
        old = out[at][0] if matches else None
        if val is None:
            if not matches:
                raise Problem(f"{path}.{key}", "Nothing at this second. "+("There is "+", ".join(f"{t:g}" for t in sorted(out)) if out else "The list is empty"))
            del out[at]
        elif keys and isinstance(keys[0], list):
            old = old[1] if matches else None
            kinds = [{"along", "around", "follow"} & v.keys() if isinstance(v, dict) else set() for v in (old, val)]
            out[at] = [[at, merge(None if kinds[1]-kinds[0] else old, val, f"{path}.{key}")]]          # another way takes the place of the one before
        else:
            if not isinstance(val, dict):
                hint = ' Try '+json.dumps({"cuts": {key: {"view": "camera"}}}) if path.endswith(".cuts") else ""
                raise Problem(f"{path}.{key}", "Give an object or null."+hint)
            out[at] = [{"at": at, **merge(old, val, f"{path}.{key}")}]
    return [item for t in sorted(out) for item in out[t]]


def merge(data, patch, path="$"):
    if not isinstance(patch, dict):
        return patch
    if patch and all(_second(key) is not None for key in patch) and (data is None and path.split(".")[-1] in _TIMED or isinstance(data, list) and data and all(
            isinstance(k, list) and len(k) == 2 and type(k[0]) in (int, float) or isinstance(k, dict) and "at" in k for k in data)):
        return _by_time(data or [], patch, path)
    updated = dict(data) if isinstance(data, dict) else {}
    for key, val in patch.items():
        if val is None:
            updated.pop(key, None)
        else:
            new = merge(updated.get(key), val, f"{path}.{key}")
            if new == [] and new != val:                                  # the last key went, and the track or the cuts with it
                updated.pop(key, None)
            else:
                updated[key] = new
    return updated
