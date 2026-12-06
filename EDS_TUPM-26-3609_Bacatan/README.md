# HeartRecovery Lab — Engineering Data Analytics Web Application

**Course:** Computer Programming 1 · TUP Manila · BSECE-1C
**Author:** Jhove Armel D. Bacatan (TUPM-26-3609)
**Topic ID:** BIO-01 — Heart Rate Recovery (Pillar 9: Biomedical and Wearable Systems, Concept 01)
**Repository name:** `EDS_TUPM-26-3609_Bacatan`

## 1. What this project does
A Flask web app where a user registers, signs in, and opens a protected dashboard. The dashboard runs a
Python pipeline on Fitbit heart-rate data, finds exercise bouts, measures **heart rate recovery (HRR)**
(how many bpm the heart rate drops 1, 2 and 3 minutes after exercise stops), and shows statistics,
3 static graphs and 2 playable animations.

## 2. Dataset (must be verified with the instructor)
| Item | Value |
|---|---|
| Name | FitBit Fitness Tracker Data (Mobius) |
| URL | https://www.kaggle.com/datasets/arashnic/fitbit |
| License | CC0 Public Domain, as shown on the Kaggle page (re-check it) |
| Files used | `heartrate_seconds_merged.csv`, `minuteIntensitiesNarrow_merged.csv` (folder "Fitabase Data 4.12.16-5.12.16") |
| Variables | `Id`, `Time`, `Value` = heart rate in bpm · `Id`, `ActivityMinute`, `Intensity` = 0..3 |
| Unique filter | set in `config.py` (`start_date`, `end_date`, `participant_ids`) — **use the subset your instructor approved** |

If you cannot redistribute the data, do not commit it: download the two files from Kaggle and copy them into `data/`.

## 3. Components kept from Laboratory Activity 10 / new features
**Kept:** `app.py`, `models.py`, `forms.py`, Flask-WTF validation + CSRF, Flask-SQLAlchemy (SQLite), Flask-Login, `base.html`, protected-page pattern.
**New:** `analysis/` pipeline, research dashboard, data view, methodology page, animated Sign Up / Sign In / Sign Out pages, protected output files.

## 4. Setup (Windows PowerShell)
```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
python -c "import secrets; print(secrets.token_hex(32))"   # copy the output into .env after SECRET_KEY=
```
Put the two CSV files in the `data/` folder.

## 5. Database initialization
The empty account database is created automatically in `instance/users.db` the first time the app starts.
You can also run `flask --app app init-db`. The database is ignored by Git, so no real accounts are submitted.

## 6. Launch
```powershell
flask --app app run
```
Open http://127.0.0.1:5000

## 7. Using the app
1. **Sign up** (valid email, password of 8+ characters with a letter and a number, same confirmation).
2. **Sign in** → you are redirected to the dashboard.
3. Press **Run Analysis / Refresh Results** to regenerate everything (or run `python main.py` without the web app).
4. Look at the cleaning summary, statistics, 3 graphs, and play/pause both animations (buttons and slider under each animation).
5. **Sign out** (button in the top bar) → animated confirmation → "Sign in again".
6. Try opening `http://127.0.0.1:5000/dashboard` after signing out: you are sent back to Sign In.

## 8. Project structure
```
app.py  models.py  forms.py  config.py  main.py
analysis/   loader.py processing.py stats.py visuals.py pipeline.py errors.py
templates/  base, home, login, register, signed_out, dashboard, data_view, about, error
static/     css/style.css  js/app.js            (public files only)
data/       original and cleaned data
outputs/    static/ (PNG)  animations/ (HTML)  tables/ (CSV, JSON)   (served only to signed-in users)
tests/      make_test_data.py  (FAKE data for testing the code only - never use it for results)
```

## 9. Known limitations
- Small sample from a consumer wearable; results describe this sample only.
- Heart rate is averaged per minute; exercise is inferred from Fitbit intensity, not a controlled test.
- Association is not causation. HRR here is not a medical diagnosis.
- Animations embed Plotly.js inside each HTML file, so they work offline but each file is a few MB.

## 10. Acknowledgements
Laboratory Activity 10 manual (Flask foundation); Flask, Flask-Login, Flask-WTF, Flask-SQLAlchemy, NumPy, pandas, Matplotlib and Plotly documentation. List any other code or assets you used here.
