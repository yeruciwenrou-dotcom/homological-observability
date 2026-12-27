"""Reproduce the limiting probabilities with Homological Observability 2.3.0."""

import homological_observability as ho


def model(layer, theta, coefficient):
    """Unit rates on both rings. Optional readout coefficient*x + y."""
    edges = [
        ["0", "1"],
        ["1", "2"],
        ["2", "0"],
        ["0", "3"],
        ["3", "4"],
        ["4", "5"],
        ["5", "6"],
        ["6", "0"],
    ]
    readouts = []
    if coefficient is not None:
        readouts.append(
            {
                "name": "pi",
                "coefficients": [
                    {"edge": edges[2], "coefficient": coefficient},
                    {"edge": edges[-1], "coefficient": 1},
                ],
            }
        )
    return {
        "schema_version": 1,
        "name": "equilibrium-wedge",
        "vertices": list("0123456"),
        "edges": edges,
        "rates": [
            {"edge": directed, "rate": "1"}
            for edge in edges
            for directed in (edge, edge[::-1])
        ],
        "readouts": readouts,
        "critical": {
            "layer": layer,
            "theta": theta,
            "limits": {
                "max_paths": 5000,
                "max_estimated_integer_digits": 480,
                "max_integer_digits": 480,
                "max_output_records": 5000,
                "max_cycles": 1200,
            },
            "audit_paths": False,
        },
    }


def probability(layer, theta, coefficient):
    graph = ho.parse_critical_model(model(layer, theta, coefficient))
    catalogue = ho.analyze_critical_model(graph)
    request = ho.critical_request_from_catalogue(catalogue)
    response = ho.run_critical_request(request)
    if response["status"] != "COMPLETE":
        raise RuntimeError(response["status"])
    # x+y leaves a trivial quotient on this layer. Only 2x+y reveals parity.
    scheme = "configured_counters" if coefficient == 2 else "none"
    return response["result"]["schemes"][scheme]["map_success_analytic_range"]


def main():
    # With q=1, the two timing choices here give z_g -> 1 in Eq. (8.4).
    cases = [
        ("triangle", 2, "7/3", None, 0.4657596076),
        ("pentagon", 3, "21/5", None, 0.4657596076),
        ("pair, x+y", 3, "1", 1, 0.7993368742),
        ("pair, 2x+y", 3, "1", 2, 0.8938280218),
    ]
    for name, layer, theta, coeff, expected in cases:
        lower, upper = probability(layer, theta, coeff)
        if any(round(v, 10) != expected for v in (lower, upper)):
            raise ArithmeticError((name, lower, upper, expected))
        print(f"{name:12} layer {layer}   theta = {theta:4}   success = {lower:.10f}")


if __name__ == "__main__":
    main()
