"""
config.py
All settings of the project are kept here so they are easy to find and change.
"""
import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
OUTPUT_DIR = BASE_DIR / "outputs"

# Read the secret key from the .env file (the .env file is NOT uploaded to GitHub)
load_dotenv(BASE_DIR / ".env")


class Config:
    """Flask settings."""
    SECRET_KEY = os.environ.get("SECRET_KEY")          # see .env.example
    SQLALCHEMY_DATABASE_URI = "sqlite:///users.db"      # saved in the instance/ folder
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    WTF_CSRF_TIME_LIMIT = 3600                          # CSRF token valid for 1 hour
    PERMANENT_SESSION_LIFETIME = 3600                   # login session lasts 1 hour


# ---------------------------------------------------------------------------
# Research pipeline settings (Topic BIO-01: Heart Rate Recovery)
# Change the "unique filter" values below to the subset approved by your instructor.
# ---------------------------------------------------------------------------
PIPELINE = {
    "topic_id": "BIO-01",
    "title": "Heart Rate Recovery After Exercise Bouts in Wearable Fitbit Data",
    "dataset_name": "FitBit Fitness Tracker Data (Mobius, Kaggle)",
    "dataset_url": "https://www.kaggle.com/datasets/arashnic/fitbit",
    "dataset_license": "CC0: Public Domain (as stated on the Kaggle page; please re-check)",

    # Files that must be placed inside the data/ folder
    "hr_file": DATA_DIR / "heartrate_seconds_merged.csv",
    "intensity_file": DATA_DIR / "minuteIntensitiesNarrow_merged.csv",

    # Column names inside the CSV files  (internal name : name in the file)
    "hr_cols": {"id": "Id", "time": "Time", "value": "Value"},
    "int_cols": {"id": "Id", "time": "ActivityMinute", "value": "Intensity"},
    "date_format": "%m/%d/%Y %I:%M:%S %p",              # example: 4/12/2016 7:21:00 AM

    # ----- UNIQUE FILTER (edit this!) -----
    "start_date": "2016-04-12",        # keep readings from this date ...
    "end_date": "2016-05-12",          # ... until this date (inclusive)
    "participant_ids": None,           # None = all participants, or a list like [2022484408, 2347167796]

    # ----- cleaning rules -----
    "min_hr": 30,                      # bpm: values outside 30-220 are flagged as invalid
    "max_hr": 220,
    "valid_intensity": [0, 1, 2, 3],   # Fitbit: 0 sedentary, 1 light, 2 moderate, 3 very active

    # ----- recovery event definition -----
    "active_level": 2,                 # a minute with intensity >= 2 counts as exercise
    "rest_level": 1,                   # a minute with intensity <= 1 counts as rest
    "min_bout_minutes": 5,             # exercise must last at least 5 minutes in a row
    "peak_window": 2,                  # peak HR = highest minute-average HR in the last 2 exercise minutes
    "recovery_minutes": 3,             # we need 3 minutes of rest after exercise

    # ----- statistics -----
    "ddof": 1,                         # 1 = sample variance / standard deviation
}
