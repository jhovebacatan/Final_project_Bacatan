"""
!!! FOR TESTING THE CODE ONLY !!!
Creates SMALL FAKE CSV files in the same format as the Kaggle Fitbit files so you can
check that the program runs. These numbers are made up. NEVER use them for your
paper, graphs or demonstration - use the real dataset in data/ instead.

Usage:  python tests/make_test_data.py       (writes to tests/fake_data/)
"""
from pathlib import Path
import numpy as np
import pandas as pd

rng = np.random.default_rng(1)
out = Path(__file__).parent / "fake_data"
out.mkdir(exist_ok=True)

hr_rows, int_rows = [], []
for pid in [1001, 1002, 1003]:
    start = pd.Timestamp("2016-04-12 06:00")
    for day in range(10):
        t = start + pd.Timedelta(days=day)
        hr_now = 70.0
        for minute in range(180):
            now = t + pd.Timedelta(minutes=minute)
            phase = minute % 60
            if 10 <= phase < 20:                      # exercise
                level = 3 if (minute // 60 + day + pid) % 2 else 2
                target = 150 if level == 3 else 125
            else:
                level, target = 0, 72
            hr_now += (target - hr_now) * 0.35 + rng.normal(0, 1.5)
            for sec in range(0, 60, 15):
                hr_rows.append((pid, (now + pd.Timedelta(seconds=sec)).strftime("%m/%d/%Y %I:%M:%S %p"),
                                round(hr_now + rng.normal(0, 1), 1)))
            int_rows.append((pid, now.strftime("%m/%d/%Y %I:%M:%S %p"), level))

pd.DataFrame(hr_rows, columns=["Id", "Time", "Value"]).to_csv(out / "heartrate_seconds_merged.csv", index=False)
pd.DataFrame(int_rows, columns=["Id", "ActivityMinute", "Intensity"]).to_csv(out / "minuteIntensitiesNarrow_merged.csv", index=False)
print("Fake test files written to", out)
