"""Optional pipeline runner (no web app):  python main.py"""
from analysis.pipeline import run_pipeline
from analysis.errors import DataError

if __name__ == "__main__":
    try:
        r = run_pipeline()
        print(f"Done. {r['n_events']} recovery events from {r['n_participants']} participants.")
        print("Timing (seconds):", r["timing_seconds"])
    except DataError as err:
        print("Data problem:", err)
