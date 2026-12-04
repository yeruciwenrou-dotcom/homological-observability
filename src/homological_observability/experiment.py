"""Physical calibration and traceable revisions of a finite experiment."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass


def calibration(*, model, initial, candidates, time_unit, source, emissions=None):

    from ._marked_process import distribution
    from ._record_inputs import fields, marked_time, number, text
    from .channels import ChannelSupport
    from .model import _array

    graph = ChannelSupport.parse(model)
    prep = distribution(initial, graph.states, "initial preparation")
    if any(v and state not in graph.starts for v, state in zip(prep, graph.states)):
        raise ValueError("preparation includes an undeclared initial state")
    text(time_unit, "time unit")
    text(source, "source")
    names = set()
    for c in _array(candidates, label="rate candidates"):
        fields(c, ("name", "rates", "segments"), ("name", "rates"), "rate candidate")
        name = text(c["name"], "candidate name")
        if name in names:
            raise ValueError("duplicate candidate name")
        names.add(name)
        previous = 0
        for segment in c.get("segments", ()):
            fields(segment, ("start", "rates"), ("start", "rates"), "segment")
            start = marked_time(segment["start"], "segment start")
            if start <= previous:
                raise ValueError("segment starts must increase")
            previous = start
        for rates in (
            c["rates"],
            *(segment["rates"] for segment in c.get("segments", ())),
        ):
            if (
                not isinstance(rates, dict)
                or rates.keys() != graph.channels.keys()
                or any(number(r, "rate") < 0 for r in rates.values())
            ):
                raise ValueError(
                    "rates must cover the declared channels with nonnegative values"
                )
    if not names:
        raise ValueError("provide at least one candidate")
    data = dict(
        schema_version=2,
        model=model,
        initial=initial,
        candidates=candidates,
        time_unit=time_unit,
        source=source,
    )
    if emissions is not None:
        if (
            not isinstance(emissions, dict)
            or set(emissions) != set(graph.states)
            or any(not isinstance(row, dict) for row in emissions.values())
        ):
            raise ValueError("emissions must cover every state")
        labels = sorted(
            {text(label, "symbol") for row in emissions.values() for label in row}
        )
        for row in emissions.values():
            distribution(row, labels, "emissions")
        data["emissions"] = emissions

    return data


class ChannelExperiment:
    """An immutable physical definition shared by structure, records and designs.

    Store an owned scientific definition. Every request is a fresh revision.
    Identical observations on separate acquisitions do not imply independence.
    """

    __slots__ = ("_encoded",)

    def __init__(
        self, *, model, initial, candidates, time_unit, source, emissions=None
    ):
        import json

        from ._clock_io import preserve_native_clocks
        from .channels import native_request

        data = calibration(
            model=model,
            initial=initial,
            candidates=candidates,
            time_unit=time_unit,
            source=source,
            emissions=emissions,
        )
        object.__setattr__(
            self,
            "_encoded",
            json.dumps(
                native_request(preserve_native_clocks(data)),
                allow_nan=False,
                ensure_ascii=False,
            ),
        )

    def __setattr__(self, key, value):
        raise AttributeError("create a new experimental definition")

    def record(
        self, acquisition_id, record, *, target, query, weights=None, limits=None
    ):
        """Bind a named acquisition for re-analysis and prospective design."""
        study = RecordStudy(
            self, acquisition_id, record, target, query, weights, limits
        )
        if (
            weights
            and weights["basis"] == "conditioned_on_current_record"
            and "evidence_sha256" not in weights
        ):
            from ._marked_experiment import evidence_identity

            bound = dict(
                weights, evidence_sha256=evidence_identity(study.request(), record)
            )
            return RecordStudy(
                self, acquisition_id, record, target, query, bound, limits
            )
        return study

    def definition(self):
        import json

        from ._integer_io import parse_json_integer

        return json.loads(self._encoded, parse_int=parse_json_integer)

    @classmethod
    def from_request(cls, request):
        keys = ("model", "initial", "candidates", "time_unit", "source", "emissions")
        return cls(**{k: request[k] for k in keys if k in request})

    def structure(
        self, target, *, readouts=(), candidates=None, preparation_scope=None
    ):
        """Use the concrete preparation unless the model declares a broader support."""
        data = self.definition()
        model = data["model"]
        if preparation_scope is None:
            preparation_scope = "allowed" if "initial_states" in model else "prepared"
        if preparation_scope == "prepared":
            model["initial_states"] = [
                s for s in model["states"] if data["initial"].get(s, 0) > 0
            ]
        elif preparation_scope != "allowed":
            raise ValueError("preparation_scope must be 'prepared' or 'allowed'")
        request = dict(
            schema_version=2,
            model=model,
            target=target,
            readouts=list(readouts),
            operation="analyze",
            source=data["source"],
            preparation_scope=preparation_scope,
        )
        if candidates is not None:
            request.update(operation="design", candidates=list(candidates))
        from .tasks import analyze_structure

        return analyze_structure(request)

    def infer(
        self, target, record, *, query, weights=None, limits=None, propagation=None
    ):
        request = dict(self.definition(), target=target, record=record, query=query)
        for k, v in (
            ("weights", weights),
            ("limits", limits),
            ("propagation", propagation),
        ):
            if v is not None:
                request[k] = deepcopy(v)
        from .tasks import infer_history

        return infer_history(request)

    def compare(
        self, target, protocols, *, query, weights=None, limits=None, sampling=None
    ):
        request = dict(
            self.definition(), target=target, protocols=protocols, query=query
        )
        for k, v in (("weights", weights), ("limits", limits), ("sampling", sampling)):
            if v is not None:
                request[k] = deepcopy(v)
        from .tasks import compare_observations

        return compare_observations(request)


@dataclass(frozen=True, init=False)
class RecordStudy:
    """A revision of one acquisition with its original model knowledge."""

    experiment: ChannelExperiment
    _definition: str

    def __init__(
        self,
        experiment,
        acquisition_id,
        record,
        target,
        query,
        weights=None,
        limits=None,
        *,
        parent=None,
        independent_of=None,
        excluded_models=None,
    ):
        import json

        from ._clock_io import preserve_native_clocks
        from ._record_inputs import text
        from .channels import native_request

        text(acquisition_id, "acquisition ID")
        request = dict(
            experiment.definition(),
            record=record,
            target=target,
            query=query,
            acquisition={"id": acquisition_id},
        )
        if independent_of is not None:
            if independent_of == acquisition_id:
                raise ValueError(
                    "a new independent experiment needs its own acquisition ID"
                )
            request["acquisition"]["independent_given_model_of"] = text(
                independent_of, "earlier acquisition ID"
            )
        if excluded_models is not None:
            request["acquisition"]["excluded_by_previous_observation"] = excluded_models
        if parent:
            request["acquisition"]["parent_request_sha256"] = parent
        if weights is not None:
            request["weights"] = weights
        if limits is not None:
            request["limits"] = limits
        object.__setattr__(self, "experiment", experiment)
        object.__setattr__(
            self,
            "_definition",
            json.dumps(
                native_request(preserve_native_clocks(request)),
                allow_nan=False,
                ensure_ascii=False,
            ),
        )

    def request(self):
        import json

        from ._integer_io import parse_json_integer

        return json.loads(self._definition, parse_int=parse_json_integer)

    @classmethod
    def from_request(cls, request):
        """Resume a saved study, retaining the physical acquisition and its evidence."""
        from .marked_records import _request

        _request(request, "record")
        identity = request.get("acquisition", {})
        if not identity.get("id"):
            raise ValueError(
                "resuming a RecordStudy requires acquisition.id identifying the record"
            )
        if set(identity) - {
            "id",
            "parent_request_sha256",
            "independent_given_model_of",
            "excluded_by_previous_observation",
        }:
            raise ValueError(
                "RecordStudy requires a named record acquisition with an optional parent and independent predecessor"
            )
        if "propagation" in request:
            raise ValueError(
                "RecordStudy can resume only requests using implicit default propagation"
            )
        return cls(
            ChannelExperiment.from_request(request),
            identity["id"],
            request["record"],
            request["target"],
            request["query"],
            request.get("weights"),
            request.get("limits"),
            parent=identity.get("parent_request_sha256"),
            independent_of=identity.get("independent_given_model_of"),
            excluded_models=identity.get("excluded_by_previous_observation"),
        )

    def run(self):
        """Infer the target for this acquisition under its current query and loss."""
        from .tasks import infer_history

        return infer_history(self.request())

    def revise(self, *, record=None, target=None, query=None, limits=None):
        """Recondition from the original knowledge when evidence changes."""
        from ._artifacts import _sha256
        from ._marked_experiment import evidence_identity, verified_identity

        request = self.request()
        weights = request.get("weights")
        if weights and weights["basis"] == "conditioned_on_current_record":
            weights = deepcopy(weights)
            if "qualification" in weights:
                # The qualification archives the original payload and signature.
                # A display reorder must not prevent retaining its source frames.
                weights.setdefault("source_record", request["record"])
            elif (
                "evidence_sha256" not in weights
                and "parent_request_sha256" not in request["acquisition"]
            ):
                weights["evidence_sha256"] = evidence_identity(
                    request, request["record"]
                )
            if "qualification" not in weights:
                if identity := verified_identity(
                    request, request["record"], weights.get("evidence_sha256")
                ):
                    weights["evidence_sha256"] = identity
                    weights["source_record"] = request["record"]
        return RecordStudy(
            self.experiment,
            request["acquisition"]["id"],
            request["record"] if record is None else record,
            request["target"] if target is None else target,
            request["query"] if query is None else query,
            weights,
            request.get("limits") if limits is None else limits,
            parent=_sha256(request),
            independent_of=request["acquisition"].get("independent_given_model_of"),
            excluded_models=request["acquisition"].get(
                "excluded_by_previous_observation"
            ),
        )

    def next_record(
        self,
        acquisition_id,
        record,
        *,
        initial=None,
        target=None,
        query=None,
        limits=None,
    ):
        """Prepare an independent trajectory with model knowledge supplied by this record."""
        from ._artifacts import _sha256
        from ._marked_experiment import (
            independent_acquisition,
            inherit_record_knowledge,
        )

        previous = self.request()
        request = dict(
            previous,
            record=deepcopy(record),
            acquisition=independent_acquisition(
                acquisition_id, previous["acquisition"]["id"], _sha256(previous)
            ),
        )
        request.pop("weights", None)
        for key, value in (
            ("initial", initial),
            ("target", target),
            ("query", query),
            ("limits", limits),
        ):
            if value is not None:
                request[key] = deepcopy(value)
        inherit_record_knowledge(previous, request)
        return RecordStudy.from_request(request)

    def next_experiment(
        self,
        acquisition_id,
        protocols,
        *,
        limits=None,
        initial=None,
        target=None,
        query=None,
    ):
        """Compare protocols for a new trajectory independent of this record given the model."""
        from ._artifacts import _sha256
        from ._marked_experiment import (
            independent_acquisition,
            inherit_record_knowledge,
        )

        previous = self.request()
        identity = independent_acquisition(
            acquisition_id, previous["acquisition"]["id"], _sha256(previous)
        )
        request = dict(
            self.experiment.definition(),
            target=previous["target"],
            query=previous["query"],
            protocols=protocols,
            acquisition=identity,
        )
        for key, value in (("initial", initial), ("target", target), ("query", query)):
            if value is not None:
                request[key] = deepcopy(value)
        inherit_record_knowledge(previous, request)
        if limits is not None or "limits" in previous:
            request["limits"] = previous.get("limits") if limits is None else limits
        from .tasks import compare_observations

        return compare_observations(request)
