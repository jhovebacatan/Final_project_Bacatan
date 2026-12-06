import glob
import pandas as pd

files = [f for f in glob.glob("**/*.csv", recursive=True) if ".venv" not in f]
print("CSV files found:")
for f in files:
    print("  ", f)

path = next((f for f in files if "event" in f.lower()), None)
if path is None:
    raise SystemExit("No events file found. Pick one from the list above and put its name in path = '...'")

df = pd.read_csv(path)
print()
print("Using:", path)
print("Columns:", list(df.columns))

col = next(c for c in df.columns if c.lower() in ("id", "participant", "participant_id"))
counts = df[col].value_counts()
print()
print("Total events:", len(df))
print(counts.head(3))
print("Top share: %.1f %%" % (counts.iloc[0] / len(df) * 100))