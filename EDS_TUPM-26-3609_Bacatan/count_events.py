import pandas as pd
df = pd.read_csv("outputs/YOUR_EVENTS_FILE.csv")
print(df.columns.tolist())
col = df.columns[1]          # change if this isn't the participant column
print(df[col].value_counts().head(3))
print(len(df))