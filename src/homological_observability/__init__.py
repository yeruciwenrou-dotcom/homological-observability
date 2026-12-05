"""Public API for homological observability.

The request and result formats are designed for AI agents running calculations
on a researcher's behalf. Use load_task_schema() for the versioned schemas and
the bundled AGENT_GUIDE.md for agent workflows.
"""

from ._target_common import TargetLimits
from ._weight_definition import Distribution as ModelWeightDistribution
from .analysis import AnalysisLimit, AnalysisStatus, TopologyAnalysis, analyze_model
from .comparison import compare_configurations, load_study, parse_study
from .comparison_reporting import (
    load_study_example,
    render_comparison_markdown,
    render_comparison_text,
    write_comparison_bundle,
)
from .critical import (
    poisson_averaged_binomial_map_bessel,
    poisson_averaged_binomial_map_direct,
    tv_c3_count_vector,
    tv_c4_visible_count,
)
from .critical_experiment import (
    CriticalCatalogueResult,
    CriticalExperimentResult,
    CriticalLimits,
    CriticalModel,
    CriticalStatus,
    analyze_critical_model,
    critical_experiment_to_dict,
    critical_model_to_dict,
    load_critical_model,
    normalized_critical_model_sha256,
    parse_critical_model,
    render_critical_json,
    render_critical_text,
)
from .critical_recovery import critical_request_from_catalogue, run_critical_request
from .cycles import (
    c3_conditional_hidden_winding_probability,
    c4_diametric_endpoint_probability,
    c4_each_leading_route_probability,
    residue_probability,
    ring_bridge_probability,
)
from .design import design_readouts
from .examples import (
    ExampleCategory,
    ExampleSpec,
    get_example,
    list_examples,
    load_example,
)
from .experiment import ChannelExperiment, RecordStudy
from .lattice import reciprocal_lattice_peak_error
from .model import GraphModel, IntegerReadout, load_model, parse_model
from .onboarding import onboard_data
from .posterior import infer_target_posterior
from .protocols import compare_recording_protocols
from .replay import replay_run
from .schema import (
    load_analysis_schema,
    load_comparison_schema,
    load_critical_experiment_schema,
    load_critical_model_schema,
    load_error_schema,
    load_examples_schema,
    load_model_schema,
    load_posterior_request_schema,
    load_posterior_schema,
    load_protocol_comparison_schema,
    load_protocol_request_schema,
    load_reproduction_schema,
    load_study_schema,
    load_target_request_schema,
    load_target_task_schema,
    load_task_schema,
)
from .serialization import (
    ArtifactRole,
    EvidenceCategory,
    analysis_to_dict,
    model_to_dict,
    normalized_model_sha256,
    render_json,
    render_markdown,
    render_text,
)
from .target import analyze_target, evaluate_target
from .target_io import (
    load_target_request,
    render_target_text,
    run_target_request,
    write_target_bundle,
)
from .tasks import (
    analyze_structure,
    compare_observations,
    infer_history,
    prepare_task,
    recover_critical,
)
from .version import __version__
from .weight_knowledge import (
    adopt_current_weights,
    declare_current_weights,
    verify_current_weights,
)

__all__ = [
    "ModelWeightDistribution",
    "adopt_current_weights",
    "declare_current_weights",
    "verify_current_weights",
    "ChannelExperiment",
    "RecordStudy",
    "analyze_structure",
    "compare_observations",
    "infer_history",
    "prepare_task",
    "recover_critical",
    "run_critical_request",
    "critical_request_from_catalogue",
    "onboard_data",
    "replay_run",
    "load_posterior_request_schema",
    "load_posterior_schema",
    "load_protocol_request_schema",
    "load_protocol_comparison_schema",
    "infer_target_posterior",
    "compare_recording_protocols",
    "AnalysisLimit",
    "AnalysisStatus",
    "ArtifactRole",
    "CriticalCatalogueResult",
    "CriticalExperimentResult",
    "CriticalLimits",
    "CriticalModel",
    "CriticalStatus",
    "EvidenceCategory",
    "ExampleCategory",
    "ExampleSpec",
    "GraphModel",
    "IntegerReadout",
    "TopologyAnalysis",
    "TargetLimits",
    "analyze_target",
    "design_readouts",
    "evaluate_target",
    "load_target_request",
    "load_target_request_schema",
    "load_target_task_schema",
    "load_task_schema",
    "render_target_text",
    "run_target_request",
    "write_target_bundle",
    "__version__",
    "analysis_to_dict",
    "analyze_critical_model",
    "analyze_model",
    "compare_configurations",
    "c3_conditional_hidden_winding_probability",
    "c4_diametric_endpoint_probability",
    "c4_each_leading_route_probability",
    "critical_experiment_to_dict",
    "critical_model_to_dict",
    "get_example",
    "list_examples",
    "load_example",
    "load_study",
    "load_study_example",
    "load_study_schema",
    "load_comparison_schema",
    "poisson_averaged_binomial_map_bessel",
    "poisson_averaged_binomial_map_direct",
    "load_model",
    "load_error_schema",
    "load_examples_schema",
    "load_model_schema",
    "load_analysis_schema",
    "load_critical_experiment_schema",
    "load_critical_model",
    "load_critical_model_schema",
    "load_reproduction_schema",
    "model_to_dict",
    "normalized_model_sha256",
    "normalized_critical_model_sha256",
    "parse_critical_model",
    "parse_model",
    "parse_study",
    "reciprocal_lattice_peak_error",
    "residue_probability",
    "render_json",
    "render_comparison_text",
    "render_comparison_markdown",
    "render_critical_json",
    "render_critical_text",
    "render_markdown",
    "render_text",
    "ring_bridge_probability",
    "tv_c3_count_vector",
    "tv_c4_visible_count",
    "write_comparison_bundle",
]
