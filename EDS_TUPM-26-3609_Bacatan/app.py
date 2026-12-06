"""
app.py - Flask entry point.
Run with:  flask run      (or)      python app.py
"""
import logging
from urllib.parse import urlparse

from flask import (Flask, render_template, redirect, url_for, flash, request,
                   abort, send_from_directory)
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from flask_wtf.csrf import CSRFProtect, CSRFError
from sqlalchemy.exc import IntegrityError

from config import Config, PIPELINE, OUTPUT_DIR
from models import db, User
from forms import RegistrationForm, LoginForm, ActionForm
from analysis.pipeline import run_pipeline, load_saved_results
from analysis.errors import DataError

app = Flask(__name__)
app.config.from_object(Config)

if not app.config["SECRET_KEY"]:
    raise RuntimeError(
        "SECRET_KEY is not set. Copy .env.example to .env and put a long random "
        "text after SECRET_KEY= (see README.md).")

csrf = CSRFProtect(app)
db.init_app(app)

login_manager = LoginManager(app)
login_manager.login_view = "login"
login_manager.login_message = "Please sign in to open that page."
login_manager.login_message_category = "warning"

logging.basicConfig(level=logging.INFO)


@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))


# Create an EMPTY account database the first time the app starts
with app.app_context():
    db.create_all()


@app.cli.command("init-db")
def init_db():
    """Create the (empty) account database:  flask init-db"""
    db.create_all()
    print("Database ready.")


def is_safe_next(target):
    """Only allow redirects to pages inside this website."""
    if not target:
        return False
    parts = urlparse(target)
    return parts.scheme == "" and parts.netloc == "" and target.startswith("/")


@app.context_processor
def inject_info():
    """Make the project settings available in every template as `info`."""
    return {"info": PIPELINE}


# ----------------------------- public pages ------------------------------
@app.route("/")
def home():
    return render_template("home.html")


@app.route("/about")
def about():
    return render_template("about.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    form = RegistrationForm()
    if form.validate_on_submit():
        user = User(email=form.email.data.strip().lower())
        user.set_password(form.password.data)
        db.session.add(user)
        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            flash("That email is already registered. Please sign in.", "danger")
            return render_template("register.html", form=form)
        flash("Account created! You can now sign in.", "success")
        return redirect(url_for("login"))
    return render_template("register.html", form=form)


@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(email=form.email.data.strip().lower()).first()
        if user and user.check_password(form.password.data):
            login_user(user)
            target = request.args.get("next")
            return redirect(target if is_safe_next(target) else url_for("dashboard"))
        flash("Invalid email or password.", "danger")
    return render_template("login.html", form=form)


@app.route("/logout", methods=["POST"])
@login_required
def logout():
    """Sign out uses POST (with a CSRF token) because it changes the session."""
    logout_user()
    return redirect(url_for("signed_out"))


@app.route("/signed-out")
def signed_out():
    return render_template("signed_out.html")


# --------------------------- protected pages -----------------------------
@app.route("/dashboard")
@login_required
def dashboard():
    return render_template("dashboard.html", r=load_saved_results(),
                           action_form=ActionForm())


@app.route("/data")
@login_required
def data_view():
    return render_template("data_view.html", r=load_saved_results(),
                           action_form=ActionForm())


@app.route("/run-analysis", methods=["POST"])
@login_required
def run_analysis():
    """Dashboard button: run the whole data pipeline again."""
    form = ActionForm()
    if form.validate_on_submit():
        try:
            result = run_pipeline()
            flash(f"Analysis finished: {result['n_events']} recovery events found "
                  f"in {result['timing_seconds']['total']} s.", "success")
        except DataError as err:
            flash(f"Data problem: {err}", "danger")
        except Exception:
            app.logger.exception("Unexpected error in the pipeline")
            flash("Something unexpected went wrong while running the analysis. "
                  "Check the terminal for details.", "danger")
    return redirect(url_for("dashboard"))


@app.route("/outputs/<path:filename>")
@login_required
def serve_output(filename):
    """Research outputs (graphs, animations, tables) are only given to signed-in users."""
    folder = filename.split("/")[0]
    if folder not in ("static", "animations", "tables"):
        abort(404)
    return send_from_directory(OUTPUT_DIR, filename)


# ----------------------------- error pages -------------------------------
@app.errorhandler(404)
def not_found(_):
    return render_template("error.html", code=404, message="Page not found."), 404


@app.errorhandler(405)
def not_allowed(_):
    return render_template("error.html", code=405, message="That action is not allowed here."), 405


@app.errorhandler(CSRFError)
def csrf_problem(_):
    flash("Your form expired. Please try again.", "warning")
    return redirect(url_for("login"))


@app.errorhandler(500)
def server_error(_):
    return render_template("error.html", code=500,
                           message="Something went wrong on our side."), 500


if __name__ == "__main__":
    app.run(debug=False)
