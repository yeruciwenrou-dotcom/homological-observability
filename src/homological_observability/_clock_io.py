"""Exact calibrated coordinates at the boundary between JSON and native requests."""

import json
import math
from copy import deepcopy
from decimal import Decimal
from fractions import Fraction

from ._integer_io import is_integer, parse_json_integer
from ._record_inputs import marked_time


def clock_value(t):
    """Write an exact coordinate that survives both native and authored JSON readers."""
    if t.denominator == 1:
        return t.numerator
    try:
        f = float(t)
    except OverflowError:
        return str(t)
    if Fraction(f) == t and Fraction(str(f)) == t:
        return f
    return str(t)


def same_schedule(left, right):
    if left is None or right is None:
        return False
    return [marked_time(t, "frame time") for t in left] == [
        marked_time(t, "frame time") for t in right
    ]


def _ordinary(x):
    if isinstance(x, Decimal):
        return float(x)
    if isinstance(x, list):
        return [_ordinary(v) for v in x]
    if isinstance(x, dict):
        return {k: _ordinary(v) for k, v in x.items()}
    return x


def _authored(t):
    if not isinstance(t, Decimal):
        return t
    # A full binary64 expansion emitted by this package may be used verbatim.
    native = float(t)
    if (
        math.isfinite(native)
        and Fraction(native) == t
        and not t == t.to_integral_value()
    ):
        return native
    return clock_value(Fraction(t))


def _record(obj, convert):
    if isinstance(obj, dict) and isinstance(obj.get("times"), (list, tuple)):
        obj["times"] = [convert(t) for t in obj["times"]]


def _marked(q, convert):
    if not isinstance(q, dict):
        return
    _record(q.get("record"), convert)
    weights = q.get("weights")
    if isinstance(weights, dict):
        _record(weights.get("source_record"), convert)
        qualification = weights.get("qualification")
        if isinstance(qualification, dict):
            for key in ("original_artifact_request", "parent_request"):
                _marked(qualification.get(key), convert)
        inheritance = weights.get("inheritance")
        if isinstance(inheritance, dict):
            _marked(inheritance.get("source_request"), convert)
    for p in q.get("protocols", []):
        _record(p, convert)
    for c in q.get("candidates", []):
        if isinstance(c, dict):
            for s in c.get("segments", []):
                if isinstance(s, dict) and "start" in s:
                    s["start"] = convert(s["start"])


def _table(rows, settings, convert):
    mapping = settings.get("mapping")
    if (
        not isinstance(rows, list)
        or not isinstance(mapping, dict)
        or settings.get("adapter")
    ):
        return
    col = mapping.get("time")
    for i, row in enumerate(rows):
        if (
            isinstance(row, (list, tuple))
            and is_integer(col)
            and -len(row) <= col < len(row)
        ):
            if isinstance(row, tuple):
                row = rows[i] = list(row)
            row[col] = convert(row[col])
        elif isinstance(row, dict) and col in row:
            row[col] = convert(row[col])


def read_authored(data, *, onboard=False, table_settings=None):
    """Keep decimal clock tokens before ordinary JSON numbers become binary64."""
    obj = json.loads(data, parse_float=Decimal, parse_int=parse_json_integer)
    if table_settings is not None:
        _table(obj, table_settings, _authored)
    else:
        _map_clock_fields(obj, onboard, _authored)
    return _ordinary(obj)


def preserve_native_clocks(request, *, onboard=False):
    """Keep exact native clock scalars before generic numeric normalization."""
    obj = deepcopy(request)
    _map_clock_fields(
        obj, onboard, lambda t: clock_value(t) if isinstance(t, Fraction) else t
    )
    return obj


def _map_clock_fields(obj, onboard, convert):
    if not isinstance(obj, dict):
        return
    if onboard:
        _table(obj.get("rows"), obj, convert)
        if "preparation_origin" in obj:
            obj["preparation_origin"] = convert(obj["preparation_origin"])
        _marked(obj.get("mechanism"), convert)
    elif obj.get("schema_version") in (2, 3):
        _marked(obj, convert)


def _wire_number(v):
    if isinstance(v, float) and Fraction(str(v)) != Fraction(v):
        return Decimal.from_float(v)
    return v


def _render(obj, level=0):
    """Decimal markers occur only at clock positions. Emit them as JSON numbers."""
    if isinstance(obj, Decimal):
        return str(obj)
    if isinstance(obj, (dict, list)) and obj:
        indent = "  " * (level + 1)
        if isinstance(obj, dict):
            entries = (
                json.dumps(k, ensure_ascii=False) + ": " + _render(obj[k], level + 1)
                for k in sorted(obj)
            )
            opening, closing = "{", "}"
        else:
            entries = (_render(item, level + 1) for item in obj)
            opening, closing = "[", "]"
        return (
            opening
            + "\n"
            + indent
            + (",\n" + indent).join(entries)
            + "\n"
            + "  " * level
            + closing
        )
    return json.dumps(obj, ensure_ascii=False, allow_nan=False)


def _wire_request(request, onboard):
    obj = deepcopy(request)
    _map_clock_fields(obj, onboard, _wire_number)
    return obj


def result_json_with_clocks(document):
    """Write runnable requests in the documented public result envelopes."""
    kind = document.get("schema_name")
    eligible = {
        "homological-observability.marked-posterior",
        "homological-observability.marked-protocol-comparison",
        "homological-observability.enclosed-posterior",
        "homological-observability.onboard",
    }
    if kind not in eligible or not isinstance(document.get("request"), dict):
        return None
    onboard = kind == "homological-observability.onboard"
    wire = dict(document, request=_wire_request(document["request"], onboard))
    if onboard:
        result = wire["result"] = dict(document["result"])
        if isinstance(result.get("posterior_request"), dict):
            result["posterior_request"] = _wire_request(
                result["posterior_request"], False
            )
        posterior = result.get("posterior")
        if isinstance(posterior, dict) and isinstance(posterior.get("request"), dict):
            result["posterior"] = dict(
                posterior, request=_wire_request(posterior["request"], False)
            )

    def mixture_clocks(envelope):
        result = envelope.get("result", {})
        mixture = result.get("mixture")
        if isinstance(mixture, dict) and isinstance(
            mixture.get("conditioned_weights"), dict
        ):
            weights = deepcopy(mixture["conditioned_weights"])
            _marked({"weights": weights}, _wire_number)
            envelope["result"] = dict(
                result, mixture=dict(mixture, conditioned_weights=weights)
            )

    mixture_clocks(wire)
    if onboard and isinstance(wire["result"].get("posterior"), dict):
        mixture_clocks(wire["result"]["posterior"])
    return _render(wire) + "\n"


def request_json(request):
    from ._artifacts import target_json
    from ._integer_io import check_output_integers

    onboard = "mapping" in request or "mechanism" in request
    if not onboard and not (
        request.get("schema_version") in (2, 3)
        and ("record" in request or "protocols" in request)
    ):
        return target_json(request)
    check_output_integers(request)
    return _render(_wire_request(request, onboard)) + "\n"
