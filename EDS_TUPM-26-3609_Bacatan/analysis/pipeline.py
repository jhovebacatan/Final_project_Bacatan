"""
pipeline.py
Runs all 8 stages in order:
1 Load, 2 Standardize, 3 Filter, 4 Clean, 5 Analyze, 6 Visualize, 7 Present (Flask), 8 Export
This file has NO Flask code, so it can also be run alone:  python main.py
"""
import json
import time
from datetime import datetime

import pandas as pd

from config import PIPELINE, DATA_DIR, OUTPUT_DIR
from . import loader, processing, stats, visuals
from .errors import DataError

STATIC_FILES = {
    "hist": "static/fig1_hrr1_histogram.png",
    "box": "static/fig2_hrr1_boxplot.png",
    "scatter": "static/fig3_peak_vs_hrr1_scatter.png",
}
ANIM_FILES = {
    "recovery": "animations/anim1_recovery_by_minute.html",
    "cumulative": "animations/anim2_events_over_time.html",
}
RESULTS_FILE = OUTPUT_DIR / "tables" / "results.json"


def _to_python(value):
    """Make NumPy / pandas values safe for json.dump."""
    if hasattr(value, "item"):
        return value.item()
    if isinstance(value, (pd.Timestamp, datetime)):
        return str(value)
    return str(value)


def build_interpretations(s, events):
    """Write the engineering explanation from the real numbers (nothing is hard-coded)."""
    d = s["descriptive"]["hrr1"]
    p = s["descriptive"]["peak_hr"]
    out = {}

    skew = d["skewness"]
    if skew is None:
        shape = "has no defined skewness because all values are equal"
    elif skew > 0.5:
        shape = "is right-skewed (a few large drops pull the mean up)"
    elif skew < -0.5:
        shape = "is left-skewed (a few small or negative drops pull the mean down)"
    else:
        shape = "is roughly symmetric"
    o = s["outliers_hrr1"]
    out["hist"] = (
        f"Mean HRR1 is {d['mean']:.1f} bpm and the median is {d['median']:.1f} bpm "
        f"(SD = {d['std']:.1f} bpm, n = {d['count']}). The distribution {shape}. "
        f"The IQR rule flags {o['flagged_count']} event(s) ({o['flagged_percent']:.1f}%). "
        f"A flagged value is an unusual observation, not automatically a sensor fault."
    )

    g = s["groups"]["hrr1"]
    parts = []
    for name, v in g.items():
        if "mean" in v:
            parts.append(f"{name}: n = {v['count']}, mean = {v['mean']:.1f} bpm, "
                         f"median = {v['median']:.1f} bpm")
        else:
            parts.append(f"{name}: n = {v['count']} ({v['note']})")
    out["box"] = ("Group comparison of HRR1 - " + "; ".join(parts) + ". Differences describe "
                  "this sample only and do not prove that intensity causes the difference.")

    c = s["correlations"]["Peak HR vs HRR1"]
    if c.get("r") is not None:
        out["scatter"] = (
            f"Pearson r = {c['r']:.2f} ({c['strength']} association, n = {c['n']}). "
            f"Peak HR averaged {p['mean']:.1f} bpm. Correlation shows association only; "
            f"it does not show that a higher peak causes a bigger drop."
        )
    else:
        out["scatter"] = f"Correlation could not be calculated: {c.get('note')}"

    out["anim1"] = ("Each frame shows the average drop below the peak heart rate at 0, 1, 2 and 3 minutes "
                    "after the exercise bout ended, for each intensity group. The vertical scale is fixed "
                    "so the growing bars can be compared between frames.")
    out["anim2"] = (f"Each frame adds more recovery events in the order they happened (bout end time), "
                    f"from the first event to all {len(events)} events. Axes are fixed so you can see how "
                    f"the HRR1 vs peak HR pattern builds up.")
    return out


def run_pipeline(cfg=None, make_animations=True):
    """Run the whole analysis and save every output. Returns a dictionary of results."""
    cfg = cfg or PIPELINE
    log = {"steps": [], "conversions": []}
    timing = {}
    t_start = time.perf_counter()

    def tick(name, t0):
        timing[name] = round(time.perf_counter() - t0, 3)

    # Stage 1: Load
    t0 = time.perf_counter()
    hr_raw = loader.load_csv(cfg["hr_file"])
    int_raw = loader.load_csv(cfg["intensity_file"])
    raw_rows = {"heart_rate": int(len(hr_raw)), "intensity": int(len(int_raw))}
    tick("1_load", t0)

    # Stage 2: Standardize
    t0 = time.perf_counter()
    hr = loader.standardize(hr_raw, cfg["hr_cols"], cfg["date_format"], "Heart rate file", log)
    inten = loader.standardize(int_raw, cfg["int_cols"], cfg["date_format"], "Intensity file", log)
    tick("2_standardize", t0)

    # Stage 3: Filter
    t0 = time.perf_counter()
    hr = processing.apply_unique_filter(hr, cfg, "HR", log)
    inten = processing.apply_unique_filter(inten, cfg, "Intensity", log)
    tick("3_filter", t0)

    # Stage 4: Clean
    t0 = time.perf_counter()
    hr = processing.clean_heart_rate(hr, cfg, log)
    inten = processing.clean_intensity(inten, cfg, log)
    minute_df = processing.make_minute_table(hr, inten, log)
    events = processing.find_recovery_events(minute_df, cfg, log)
    tick("4_clean", t0)

    # Stage 5: Analyze
    t0 = time.perf_counter()
    statistics = stats.build_statistics(events, cfg)
    interpretations = build_interpretations(statistics, events)
    tick("5_analyze", t0)

    # Stage 6: Visualize
    t0 = time.perf_counter()
    visuals.plot_hrr_histogram(events, OUTPUT_DIR / STATIC_FILES["hist"])
    visuals.plot_group_boxplot(events, OUTPUT_DIR / STATIC_FILES["box"])
    visuals.plot_peak_vs_hrr_scatter(events, OUTPUT_DIR / STATIC_FILES["scatter"])
    if make_animations:
        try:
            visuals.make_recovery_animation(events, OUTPUT_DIR / ANIM_FILES["recovery"])
            visuals.make_cumulative_animation(events, OUTPUT_DIR / ANIM_FILES["cumulative"])
        except ImportError:
            raise DataError("The 'plotly' package is not installed. Run: pip install -r requirements.txt")
    tick("6_visualize", t0)

    # Stage 8: Export
    t0 = time.perf_counter()
    (OUTPUT_DIR / "tables").mkdir(parents=True, exist_ok=True)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    minute_df.to_csv(DATA_DIR / "cleaned_minute_data.csv", index=False)
    events.to_csv(OUTPUT_DIR / "tables" / "recovery_events.csv", index=False)
    pd.DataFrame(log["steps"]).to_csv(OUTPUT_DIR / "tables" / "cleaning_summary.csv", index=False)
    rows = []
    for var, v in statistics["descriptive"].items():
        rows.append({"variable": var, **v})
    pd.DataFrame(rows).to_csv(OUTPUT_DIR / "tables" / "descriptive_stats.csv", index=False)
    grp_rows = []
    for var, groups in statistics["groups"].items():
        for name, v in groups.items():
            grp_rows.append({"variable": var, "group": name, **v})
    pd.DataFrame(grp_rows).to_csv(OUTPUT_DIR / "tables" / "group_comparison.csv", index=False)
    tick("8_export", t0)
    timing["total"] = round(time.perf_counter() - t_start, 3)

    results = {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "topic_id": cfg["topic_id"],
        "title": cfg["title"],
        "dataset": {"name": cfg["dataset_name"], "url": cfg["dataset_url"],
                    "license": cfg["dataset_license"]},
        "filter": {"start_date": cfg["start_date"], "end_date": cfg["end_date"],
                   "participant_ids": cfg["participant_ids"] or "all participants in the file",
                   "min_bout_minutes": cfg["min_bout_minutes"]},
        "raw_rows": raw_rows,
        "minute_rows": int(len(minute_df)),
        "n_participants": int(events["participant_id"].nunique()),
        "n_events": int(len(events)),
        "conversions": log["conversions"],
        "cleaning_steps": log["steps"],
        "event_counts": log["event_counts"],
        "statistics": statistics,
        "interpretations": interpretations,
        "preview": events.head(15).astype(str).to_dict(orient="records"),
        "files": {"static": STATIC_FILES, "animations": ANIM_FILES},
        "timing_seconds": timing,
        "ddof_note": "Sample statistics (ddof=1).",
    }
    with open(RESULTS_FILE, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, default=_to_python)
    return results


def load_saved_results():
    """Read the results of the last run (used by the dashboard). Returns None if no run yet."""
    if not RESULTS_FILE.exists():
        return None
    try:
        with open(RESULTS_FILE, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, json.JSONDecodeError):
        return None
