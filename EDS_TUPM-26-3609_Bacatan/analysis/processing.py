"""
processing.py  (Pipeline stages 3 and 4: Filter and Clean, plus event detection)
"""
import pandas as pd

from .errors import DataError


def add_step(log, stage, action, before, after, note=""):
    """Save one line of the cleaning summary table."""
    log["steps"].append({
        "stage": stage,
        "action": action,
        "rows_before": int(before),
        "rows_removed": int(before - after),
        "rows_after": int(after),
        "note": note,
    })


# ---------------------------------------------------------------------------
# Stage 3: FILTER (the unique filter)
# ---------------------------------------------------------------------------
def apply_unique_filter(df, cfg, label, log):
    """Keep only the approved participants and the approved date range."""
    before = len(df)
    start = pd.Timestamp(cfg["start_date"])
    end = pd.Timestamp(cfg["end_date"]) + pd.Timedelta(days=1)   # include the last day
    out = df[(df["time"] >= start) & (df["time"] < end)]
    add_step(log, "3 Filter", f"{label}: date range {cfg['start_date']} to {cfg['end_date']}",
             before, len(out))

    if cfg["participant_ids"]:
        before = len(out)
        out = out[out["id"].isin(cfg["participant_ids"])]
        add_step(log, "3 Filter", f"{label}: participant IDs in approved list", before, len(out))

    if out.empty:
        raise DataError(
            f"The unique filter removed every row of the {label} data. "
            f"Check start_date, end_date and participant_ids in config.py."
        )
    return out


# ---------------------------------------------------------------------------
# Stage 4: CLEAN
# ---------------------------------------------------------------------------
def clean_heart_rate(df, cfg, log):
    """
    Cleaning rules for heart rate readings:
    1. Missing values are removed (not filled) so no readings are invented.
    2. Exact duplicate readings are removed.
    3. Readings outside 30-220 bpm are flagged invalid and excluded.
    """
    before = len(df)
    out = df.dropna(subset=["value"])
    add_step(log, "4 Clean", "HR: removed missing values", before, len(out))

    before = len(out)
    out = out.drop_duplicates(subset=["id", "time", "value"])
    add_step(log, "4 Clean", "HR: removed duplicate readings", before, len(out))

    before = len(out)
    out = out.copy()
    out["valid"] = out["value"].between(cfg["min_hr"], cfg["max_hr"])
    flagged = int((~out["valid"]).sum())
    out = out[out["valid"]].drop(columns="valid")
    add_step(log, "4 Clean",
             f"HR: flagged and excluded values outside {cfg['min_hr']}-{cfg['max_hr']} bpm",
             before, len(out), note=f"{flagged} flagged")

    if out.empty:
        raise DataError("No valid heart rate readings remain after cleaning.")
    return out


def clean_intensity(df, cfg, log):
    """Cleaning rules for the activity intensity minutes."""
    before = len(df)
    out = df.dropna(subset=["value"])
    add_step(log, "4 Clean", "Intensity: removed missing values", before, len(out))

    before = len(out)
    out = out.drop_duplicates(subset=["id", "time"])
    add_step(log, "4 Clean", "Intensity: removed duplicate minutes", before, len(out))

    before = len(out)
    out = out[out["value"].isin(cfg["valid_intensity"])]
    add_step(log, "4 Clean", "Intensity: excluded values that are not 0, 1, 2 or 3",
             before, len(out))

    if out.empty:
        raise DataError("No valid intensity rows remain after cleaning.")
    return out


def make_minute_table(hr_df, int_df, log):
    """
    Average the heart rate readings (about every 5 s) into 1-minute values and
    join them with the intensity of the same minute for the same participant.
    """
    hr = hr_df.copy()
    hr["minute"] = hr["time"].dt.floor("min")
    per_minute = hr.groupby(["id", "minute"], as_index=False).agg(
        hr=("value", "mean"), n_readings=("value", "count"))

    intensity = int_df.rename(columns={"time": "minute", "value": "intensity"})
    intensity = intensity[["id", "minute", "intensity"]]

    before = len(per_minute)
    merged = per_minute.merge(intensity, on=["id", "minute"], how="inner")
    add_step(log, "4 Clean", "Joined HR minutes with intensity minutes (inner join)",
             before, len(merged), note="HR minutes with no intensity row are excluded")

    if merged.empty:
        raise DataError("Heart rate and intensity data do not share any minutes.")
    return merged.sort_values(["id", "minute"]).reset_index(drop=True)


# ---------------------------------------------------------------------------
# Recovery event detection
# ---------------------------------------------------------------------------
def find_recovery_events(minute_df, cfg, log):
    """
    A recovery event = an exercise bout followed by rest.
      bout    : >= min_bout_minutes consecutive minutes with intensity >= active_level
      rest    : the next `recovery_minutes` minutes all have intensity <= rest_level
      peak HR : highest minute-average HR in the last `peak_window` minutes of the bout
      HRR_k   : peak HR minus HR k minutes after the bout ends (k = 1, 2, 3)
      group   : "Vigorous" if the end of the bout reached intensity 3, else "Moderate"
    """
    one_min = pd.Timedelta(minutes=1)
    active = cfg["active_level"]
    rest = cfg["rest_level"]
    min_len = cfg["min_bout_minutes"]
    pw = cfg["peak_window"]
    k_max = cfg["recovery_minutes"]

    counts = {"bouts_found": 0, "too_short": 0, "no_clean_recovery": 0, "kept": 0}
    events = []

    for pid, g in minute_df.groupby("id"):
        g = g.sort_values("minute")
        times = g["minute"].tolist()
        hrs = g["hr"].tolist()
        levels = g["intensity"].tolist()
        lookup = {t: (h, lv) for t, h, lv in zip(times, hrs, levels)}
        n = len(times)

        i = 0
        while i < n:
            if levels[i] < active:
                i += 1
                continue

            # extend the bout while the next minute is consecutive and still active
            j = i
            while j + 1 < n and times[j + 1] - times[j] == one_min and levels[j + 1] >= active:
                j += 1
            bout_len = j - i + 1
            counts["bouts_found"] += 1

            if bout_len < min_len:
                counts["too_short"] += 1
                i = j + 1
                continue

            end_time = times[j]
            recovery_hr = {}
            ok = True
            for k in range(1, k_max + 1):
                item = lookup.get(end_time + k * one_min)
                if item is None or item[1] > rest:
                    ok = False
                    break
                recovery_hr[k] = item[0]
            if not ok:
                counts["no_clean_recovery"] += 1
                i = j + 1
                continue

            window_hr = hrs[j - pw + 1: j + 1]
            window_levels = levels[j - pw + 1: j + 1]
            peak_hr = max(window_hr)
            group = "Vigorous" if max(window_levels) == 3 else "Moderate"

            events.append({
                "participant_id": pid,
                "bout_end_time": end_time,
                "bout_minutes": bout_len,
                "group": group,
                "peak_hr": peak_hr,
                "hr_1min": recovery_hr[1],
                "hr_2min": recovery_hr[2],
                "hr_3min": recovery_hr[3],
                "hrr1": peak_hr - recovery_hr[1],
                "hrr2": peak_hr - recovery_hr[2],
                "hrr3": peak_hr - recovery_hr[3],
            })
            counts["kept"] += 1
            i = j + 1

    log["event_counts"] = counts
    add_step(log, "4 Clean", "Exercise bouts found", counts["bouts_found"], counts["bouts_found"],
             note="count of bouts, not rows")
    add_step(log, "4 Clean", "Bouts shorter than the minimum length excluded",
             counts["bouts_found"], counts["bouts_found"] - counts["too_short"])
    add_step(log, "4 Clean", "Bouts without 3 clean rest minutes afterwards excluded",
             counts["bouts_found"] - counts["too_short"], counts["kept"])

    if not events:
        raise DataError(
            "No recovery events were found. Try a longer date range, a shorter "
            "min_bout_minutes, or check the intensity file."
        )
    out = pd.DataFrame(events).sort_values("bout_end_time").reset_index(drop=True)
    out.insert(0, "event_no", range(1, len(out) + 1))
    return out
