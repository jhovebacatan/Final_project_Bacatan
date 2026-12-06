"""
stats.py  (Pipeline stage 5: Analyze)
All main statistics are computed with NumPy.
Variance and standard deviation use ddof=1 (sample statistics).
"""
import numpy as np

from .errors import InsufficientDataError


def skewness(values):
    """
    Fisher-Pearson skewness g1 = m3 / m2^(3/2), where m2 and m3 are the
    second and third central moments (divide by N).
    Returns None when all values are equal (skewness is undefined).
    """
    x = np.asarray(values, dtype=float)
    if len(x) < 3:
        raise InsufficientDataError("At least 3 observations are needed for skewness.")
    m2 = np.mean((x - x.mean()) ** 2)
    if m2 == 0:
        return None
    m3 = np.mean((x - x.mean()) ** 3)
    return float(m3 / m2 ** 1.5)


def iqr_outliers(values):
    """IQR rule: a value is flagged if it is below Q1-1.5*IQR or above Q3+1.5*IQR."""
    x = np.asarray(values, dtype=float)
    if len(x) < 4:
        raise InsufficientDataError("At least 4 observations are needed for the IQR rule.")
    q1, q3 = np.percentile(x, [25, 75])
    iqr = q3 - q1
    low, high = q1 - 1.5 * iqr, q3 + 1.5 * iqr
    flags = (x < low) | (x > high)
    return {
        "q1": float(q1), "q3": float(q3), "iqr": float(iqr),
        "lower_fence": float(low), "upper_fence": float(high),
        "flagged_count": int(flags.sum()),
        "flagged_percent": float(100 * flags.mean()),
    }


def describe(values, ddof=1):
    """Count, mean, median, standard deviation, variance, spread and skewness."""
    x = np.asarray(values, dtype=float)
    n = len(x)
    if n <= ddof:
        raise InsufficientDataError(
            f"Only {n} observation(s): not enough for variance with ddof={ddof}.")
    q1, q3 = np.percentile(x, [25, 75])
    result = {
        "count": int(n),
        "mean": float(np.mean(x)),
        "median": float(np.median(x)),
        "std": float(np.std(x, ddof=ddof)),
        "variance": float(np.var(x, ddof=ddof)),
        "min": float(np.min(x)),
        "max": float(np.max(x)),
        "range": float(np.max(x) - np.min(x)),
        "iqr": float(q3 - q1),
        "skewness": skewness(x) if n >= 3 else None,
    }
    return result


def pearson_r(x, y):
    """Pearson correlation. Refuses to calculate when a variable is constant."""
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    if len(x) < 3:
        raise InsufficientDataError("At least 3 pairs are needed for correlation.")
    if np.std(x) == 0 or np.std(y) == 0:
        raise InsufficientDataError("A constant variable has no meaningful Pearson correlation.")
    return float(np.corrcoef(x, y)[0, 1])


def correlation_strength(r):
    """Words for the size of r (a common rule of thumb)."""
    size = abs(r)
    if size < 0.3:
        word = "weak"
    elif size < 0.7:
        word = "moderate"
    else:
        word = "strong"
    return f"{word} {'positive' if r > 0 else 'negative'}"


def compare_groups(events, column, group_col, ddof=1):
    """Describe one variable for every group. Groups that are too small are labelled, not zero-filled."""
    out = {}
    for name, part in events.groupby(group_col):
        try:
            out[name] = describe(part[column].to_numpy(), ddof)
        except InsufficientDataError as err:
            out[name] = {"count": int(len(part)), "note": str(err)}
    return out


def build_statistics(events, cfg):
    """Run every required analysis on the cleaned, filtered recovery events."""
    ddof = cfg["ddof"]
    stats = {"ddof": ddof, "n_events": int(len(events))}

    stats["descriptive"] = {
        "peak_hr": describe(events["peak_hr"], ddof),
        "hrr1": describe(events["hrr1"], ddof),
        "hrr3": describe(events["hrr3"], ddof),
    }
    stats["outliers_hrr1"] = iqr_outliers(events["hrr1"])

    stats["correlations"] = {}
    for name, a, b in [("Peak HR vs HRR1", "peak_hr", "hrr1"),
                       ("HRR1 vs HRR3", "hrr1", "hrr3")]:
        try:
            r = pearson_r(events[a], events[b])
            stats["correlations"][name] = {"r": r, "strength": correlation_strength(r),
                                           "n": int(len(events))}
        except InsufficientDataError as err:
            stats["correlations"][name] = {"r": None, "note": str(err)}

    stats["groups"] = {
        "hrr1": compare_groups(events, "hrr1", "group", ddof),
        "peak_hr": compare_groups(events, "peak_hr", "group", ddof),
    }
    return stats
