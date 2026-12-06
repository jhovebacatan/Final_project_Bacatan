"""
visuals.py  (Pipeline stage 6: Visualize)
3 static graphs (Matplotlib, saved as PNG) and 2 animations (Plotly, saved as HTML).
Every graph is made from the same cleaned events table.
"""
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")            # no pop-up windows; needed for a web server
import matplotlib.pyplot as plt

COLORS = {"Moderate": "#2a9d8f", "Vigorous": "#e63946"}


def _finish(fig, path):
    fig.tight_layout()
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=150)
    plt.close(fig)


# ---------------------------------------------------------------------------
# Static graph 1: histogram
# ---------------------------------------------------------------------------
def plot_hrr_histogram(events, path):
    """Question: how is HRR1 distributed, and is it symmetric?"""
    values = events["hrr1"].to_numpy()
    fig, ax = plt.subplots(figsize=(6, 4))
    ax.hist(values, bins="auto", color="#457b9d", edgecolor="white")
    ax.axvline(np.mean(values), color="#e63946", linestyle="--",
               label=f"Mean = {np.mean(values):.1f} bpm")
    ax.axvline(np.median(values), color="#2a9d8f", linestyle="-",
               label=f"Median = {np.median(values):.1f} bpm")
    ax.set_title(f"Distribution of 1-Minute Heart Rate Recovery (n = {len(values)})")
    ax.set_xlabel("HRR1 (bpm)")
    ax.set_ylabel("Number of recovery events")
    ax.legend()
    _finish(fig, path)


# ---------------------------------------------------------------------------
# Static graph 2: boxplot
# ---------------------------------------------------------------------------
def plot_group_boxplot(events, path):
    """Question: does HRR1 differ between moderate and vigorous bouts?"""
    names = sorted(events["group"].unique())
    data = [events.loc[events["group"] == g, "hrr1"].to_numpy() for g in names]
    fig, ax = plt.subplots(figsize=(6, 4))
    box = ax.boxplot(data, patch_artist=True)
    for patch, name in zip(box["boxes"], names):
        patch.set_facecolor(COLORS.get(name, "#999999"))
    ax.set_xticks(range(1, len(names) + 1))
    ax.set_xticklabels([f"{g}\n(n = {len(d)})" for g, d in zip(names, data)])
    ax.set_title("HRR1 by Exercise Intensity Group")
    ax.set_xlabel("Intensity group at end of exercise")
    ax.set_ylabel("HRR1 (bpm)")
    _finish(fig, path)


# ---------------------------------------------------------------------------
# Static graph 3: scatter plot
# ---------------------------------------------------------------------------
def plot_peak_vs_hrr_scatter(events, path):
    """Question: is a higher peak heart rate associated with a bigger 1-minute drop?"""
    fig, ax = plt.subplots(figsize=(6, 4))
    for name in sorted(events["group"].unique()):
        part = events[events["group"] == name]
        ax.scatter(part["peak_hr"], part["hrr1"], s=22, alpha=0.7,
                   color=COLORS.get(name, "#999999"), label=f"{name} (n = {len(part)})")
    x = events["peak_hr"].to_numpy()
    y = events["hrr1"].to_numpy()
    if len(x) >= 3 and np.std(x) > 0:
        slope, intercept = np.polyfit(x, y, 1)
        xs = np.linspace(x.min(), x.max(), 50)
        ax.plot(xs, slope * xs + intercept, color="black", linewidth=1.2, label="Linear fit")
    ax.set_title("Peak Heart Rate vs. 1-Minute Heart Rate Recovery")
    ax.set_xlabel("Peak heart rate (bpm)")
    ax.set_ylabel("HRR1 (bpm)")
    ax.legend()
    _finish(fig, path)


# ---------------------------------------------------------------------------
# Animations (Plotly)
# ---------------------------------------------------------------------------
def _play_pause_menu(go_frame_ms):
    """Play and Pause buttons for a Plotly animation."""
    return [dict(
        type="buttons", showactive=False, x=0.0, y=-0.22, xanchor="left", yanchor="top",
        direction="left",
        buttons=[
            dict(label="Play", method="animate",
                 args=[None, {"frame": {"duration": go_frame_ms, "redraw": True},
                              "fromcurrent": True, "transition": {"duration": 0}}]),
            dict(label="Pause", method="animate",
                 args=[[None], {"frame": {"duration": 0, "redraw": False},
                                "mode": "immediate", "transition": {"duration": 0}}]),
        ])]


def _slider(frame_names, prefix):
    steps = [dict(method="animate", label=str(name),
                  args=[[str(name)], {"mode": "immediate",
                                      "frame": {"duration": 0, "redraw": True},
                                      "transition": {"duration": 0}}])
             for name in frame_names]
    return [dict(active=0, steps=steps, x=0.2, y=-0.15, len=0.78,
                 currentvalue={"prefix": prefix})]


def make_recovery_animation(events, path):
    """
    Animation 1. Frame variable = minutes after the exercise bout ended (0 to 3).
    Bars show the mean heart-rate drop below the peak for each intensity group.
    The y-axis stays fixed so frames can be compared.
    """
    import plotly.graph_objects as go

    names = sorted(events["group"].unique())
    columns = {0: None, 1: "hrr1", 2: "hrr2", 3: "hrr3"}

    def frame_values(minute):
        means, sds = [], []
        for g in names:
            part = events[events["group"] == g]
            vals = np.zeros(len(part)) if minute == 0 else part[columns[minute]].to_numpy()
            means.append(float(np.mean(vals)))
            sds.append(float(np.std(vals, ddof=1)) if len(vals) > 1 else 0.0)
        return means, sds

    all_top = [m + s for minute in range(4) for m, s in zip(*frame_values(minute))]
    y_max = max(all_top) * 1.15 + 1

    def make_bar(minute):
        means, sds = frame_values(minute)
        return go.Bar(x=[f"{g} (n={int((events['group'] == g).sum())})" for g in names],
                      y=means, error_y=dict(type="data", array=sds, visible=True),
                      marker_color=[COLORS.get(g, "#999999") for g in names])

    frames = [go.Frame(data=[make_bar(m)], name=str(m)) for m in range(4)]
    fig = go.Figure(data=[make_bar(0)], frames=frames)
    fig.update_layout(
        title="Mean heart-rate drop below peak after exercise ends (error bars = 1 SD)",
        xaxis_title="Intensity group at end of exercise",
        yaxis=dict(title="Drop from peak HR (bpm)", range=[0, y_max]),
        updatemenus=_play_pause_menu(1000),
        sliders=_slider(range(4), "Minutes after exercise ended: "),
        margin=dict(b=120), showlegend=False)
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    fig.write_html(str(path), include_plotlyjs=True, full_html=True, auto_play=False)


def make_cumulative_animation(events, path, max_frames=40):
    """
    Animation 2. Frame variable = number of recovery events revealed so far,
    in chronological order of bout end time. Axes stay fixed.
    """
    import plotly.graph_objects as go

    data = events.sort_values("bout_end_time").reset_index(drop=True)
    total = len(data)
    step = max(1, int(np.ceil(total / max_frames)))
    counts = list(range(step, total, step)) + [total]
    names = sorted(data["group"].unique())

    def traces_for(n):
        part = data.iloc[:n]
        out = []
        for g in names:
            sel = part[part["group"] == g]
            out.append(go.Scatter(x=sel["peak_hr"], y=sel["hrr1"], mode="markers", name=g,
                                  marker=dict(color=COLORS.get(g, "#999999"), size=8, opacity=0.75)))
        return out

    x_pad = 3
    y_pad = 3
    frames = [go.Frame(data=traces_for(n), name=str(n)) for n in counts]
    fig = go.Figure(data=traces_for(counts[0]), frames=frames)
    fig.update_layout(
        title="Recovery events revealed in time order (HRR1 vs. peak HR)",
        xaxis=dict(title="Peak heart rate (bpm)",
                   range=[float(data["peak_hr"].min()) - x_pad, float(data["peak_hr"].max()) + x_pad]),
        yaxis=dict(title="HRR1 (bpm)",
                   range=[float(data["hrr1"].min()) - y_pad, float(data["hrr1"].max()) + y_pad]),
        updatemenus=_play_pause_menu(300),
        sliders=_slider(counts, "Events revealed: "),
        margin=dict(b=120))
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    fig.write_html(str(path), include_plotlyjs=True, full_html=True, auto_play=False)
