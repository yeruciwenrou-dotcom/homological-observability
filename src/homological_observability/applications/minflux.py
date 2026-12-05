"""MINFLUX K28C scan-center estimator and signed on-axis projection.

Based on the dataset deposited by Jan Otto Wirth (10.5281/zenodo.10718784, CC BY 4.0)
and the project's independently translated reference analysis.
"""

import numpy as np


def moving(x, width, method="mean"):
    """MATLAB centered integer window, shrinking endpoints; omitnan for mean."""
    x = np.asarray(x, dtype=float)
    left = width // 2
    right = width - left - 1
    f = np.nanmean if method == "mean" else np.median
    result = np.empty(len(x))
    for i in range(len(x)):
        window = x[max(0, i - left) : min(len(x), i + right + 1)]
        result[i] = f(window) if np.any(np.isfinite(window)) else np.nan
    return result


def sce(raw, min_phot=7, max_phot=150, photon_width=9, curvature_width=None):
    # Preserve padding while determining SWW, matching the author's function.
    xM, yM = raw[:-1, 0], raw[:-1, 1]
    nx, ny = raw[1:, 4:7].copy(), raw[1:, 7:10].copy()
    Lx, Ly = 2 * raw[1:, 13], 2 * raw[1:, 14]
    t = np.r_[0, np.cumsum(raw[:-2, 17])]
    NX, NY = nx.sum(axis=1), ny.sum(axis=1)
    ncurr = np.mean(np.r_[NX, NY])
    if ncurr <= 0:
        raise ValueError("no detected photons in this trace")
    width = int(np.ceil(300 / ncurr)) if curvature_width is None else curvature_width
    filtN = (
        (moving(NX, photon_width, "median") > min_phot)
        & (moving(NX, photon_width, "median") < max_phot)
        & (moving(NY, photon_width, "median") > min_phot)
        & (moving(NY, photon_width, "median") < max_phot)
    )
    filtT = (Lx > 0) & (Ly > 0)
    bx = nx[:, 0] + nx[:, 2] - 2 * nx[:, 1]
    by = ny[:, 0] + ny[:, 2] - 2 * ny[:, 1]
    bx[~(filtN & filtT)] = np.nan
    by[~(filtN & filtT)] = np.nan
    cx, cy = moving(bx, width), moving(by, width)
    filtL = (abs(nx[:, 2] - nx[:, 0]) < 4 * cx) & (abs(ny[:, 2] - ny[:, 0]) < 4 * cy)
    valid = filtN & filtT & filtL
    with np.errstate(divide="ignore", invalid="ignore"):
        x = xM + Lx / 4 * (nx[:, 2] - nx[:, 0]) / cx
        y = yM + Ly / 4 * (ny[:, 2] - ny[:, 0]) / cy
    valid &= np.isfinite(x) & np.isfinite(y)
    return {
        "t": t[valid],
        "x": x[valid],
        "y": y[valid],
        "nx": nx[valid],
        "ny": ny[valid],
        "x_fpga": xM[valid],
        "y_fpga": yM[valid],
        "raw_position_row_1based": np.flatnonzero(valid) + 1,
        "raw_photon_row_1based": np.flatnonzero(valid) + 2,
        "mask": valid,
        "curvature_width": width,
        "mean_photons_including_padding": float(ncurr),
        "Lx": Lx[valid],
        "Ly": Ly[valid],
    }


def align(rec):
    x = rec["x"] - np.mean(rec["x"][:5])
    y = rec["y"] - np.mean(rec["y"][:5])
    with np.errstate(divide="ignore", invalid="ignore"):
        ratio = np.arctan(y / x)
    if not np.any(np.isfinite(ratio)):
        raise ValueError("the retained localizations do not identify an axis")
    angle = np.nanmedian(ratio)
    axis = np.array([np.cos(angle), np.sin(angle)])
    along = np.column_stack([x, y]) @ axis
    across = np.column_stack([x, y]) @ np.array([-axis[1], axis[0]])
    # An analysis coordinate convention, not independently known MT polarity.
    sign = 1 if np.mean(along[-5:]) - np.mean(along[:5]) >= 0 else -1
    return along * sign, across * sign, axis * sign


def localizations(rows):
    raw = np.asarray(rows, dtype=float)
    if (
        raw.ndim != 2
        or raw.shape[1] != 19
        or len(raw) < 3
        or not np.isfinite(raw).all()
    ):
        raise ValueError(
            "provide the finite 19-column K28C localization and photon array for one trace"
        )
    if (raw[:, 4:10] < 0).any() or (raw[:, 17] < 0).any():
        raise ValueError(
            "exposures require nonnegative photon counts and elapsed times"
        )
    rec = sce(raw)
    if len(rec["t"]) < 5:
        raise ValueError("too few retained localizations for the motion-axis estimate")
    along, _, axis = align(rec)
    checks = {
        "raw_rows": len(raw),
        "retained_positions": len(along),
        "curvature_window": rec["curvature_width"],
        "axis_unit_vector": axis.tolist(),
        "raw_position_rows_1based": rec["raw_position_row_1based"].tolist(),
        "raw_photon_rows_1based": rec["raw_photon_row_1based"].tolist(),
    }
    return np.column_stack((rec["t"], along)).tolist(), checks
