"""Flask entry point - Chronic Kidney Disease Detection prototype.

Integrated features:
  * Medical staff login / logout (staff_auth - bcrypt-hashed, JSON-backed).
  * Staff dashboard with personal stats.
  * Patient registration and management (strict staff-wise ownership).
  * Per-patient prediction history (multiple predictions preserved).
  * All original routes preserved: home, predict, result, evaluation, about.
  * DB-disabled fallback: predictions always work even with no MySQL.
"""

import logging
import os
from functools import wraps

import pandas as pd
from flask import (Flask, redirect, render_template, request,
                   session, url_for, flash, abort)

from utils import db
from utils.config import FEATURES, FEATURE_NAMES, MODEL_VERSION
from utils.model_loader import (ModelNotAvailableError, load_metrics,
                                load_model_info, load_pipeline, model_available)
from utils.risk import assess_risk, feature_importance_note
import utils.staff_auth as staff_auth
import utils.patient_store as ps

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
log = logging.getLogger("ckd.app")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

try:
    from dotenv import load_dotenv
    load_dotenv(os.path.join(BASE_DIR, ".env"))
except Exception:
    pass

app = Flask(__name__,
            template_folder=os.path.join(BASE_DIR, "templates"),
            static_folder=os.path.join(BASE_DIR, "static"))
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "ckd-dev-secret-2026")
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

SYNTHETIC_EXAMPLE = {
    "age": "55", "blood_pressure": "80", "sugar": "0", "blood_urea": "55",
    "sodium": "138", "potassium": "4.5", "hemoglobin": "12.5",
    "hypertension": "yes", "diabetes_mellitus": "no",
}

DISCLAIMER = (
    "This application is an academic research/screening prototype and not a "
    "diagnostic device. A positive prediction is a reason for further "
    "professional medical evaluation, not a diagnosis. A negative prediction "
    "is not proof that kidney disease is absent."
)


def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not session.get("logged_in"):
            return redirect(url_for("login", next=request.path))
        return f(*args, **kwargs)
    return decorated


def _dynamic_stats():
    metrics = load_metrics()
    predictions_done = session.get("predictions_count", 0)
    models_tested    = len(metrics["comparison_table"]) if metrics else 0
    best_accuracy    = metrics["best_model_metrics"]["accuracy"] if metrics else None
    return {
        "predictions_count": predictions_done,
        "models_tested":     models_tested,
        "best_accuracy":     best_accuracy,
    }


@app.context_processor
def inject_globals():
    return {
        "model_version":   MODEL_VERSION,
        "model_available": model_available(),
        "logged_in":       session.get("logged_in", False),
        "username":        session.get("username", ""),
        "staff_name":      session.get("staff_name", ""),
        "staff_id":        session.get("staff_id", ""),
    }


@app.route("/login", methods=["GET", "POST"])
def login():
    if session.get("logged_in"):
        return redirect(url_for("dashboard"))
    error = None
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        s = staff_auth.authenticate(username, password)
        if s:
            session.clear()
            session["logged_in"]  = True
            session["username"]   = s["username"]
            session["staff_id"]   = s["staff_id"]
            session["staff_name"] = s["full_name"]
            session["role"]       = s.get("role", "Medical Staff")
            session["predictions_count"] = 0
            next_url = request.form.get("next") or url_for("dashboard")
            return redirect(next_url)
        error = "Invalid username or password."
    return render_template("login.html",
                           next=request.args.get("next", ""),
                           error=error)



@app.route("/register", methods=["GET", "POST"])
def register_view():
    if session.get("logged_in"):
        return redirect(url_for("dashboard"))
    error   = None
    success = None
    if request.method == "POST":
        username   = request.form.get("username", "").strip()
        full_name  = request.form.get("full_name", "").strip()
        password   = request.form.get("password", "")
        password2  = request.form.get("password2", "")
        if not full_name:
            error = "Full name is required."
        elif password != password2:
            error = "Passwords do not match."
        else:
            ok, msg = staff_auth.create_account(
                username=username,
                full_name=full_name,
                plain_password=password,
                role="Medical Staff",
            )
            if ok:
                success = "Account created! You can now sign in."
            else:
                error = msg
    return render_template("register.html", error=error, success=success)
@app.route("/logout")
def logout():
    session.clear()
    resp = redirect(url_for("login"))
    resp.delete_cookie("session")
    return resp


@app.route("/dashboard")
@login_required
def dashboard():
    staff_id = session["staff_id"]
    summary  = ps.staff_summary(staff_id)
    s        = staff_auth.get_staff(session["username"]) or {}
    return render_template("dashboard.html", summary=summary, staff=s)


@app.route("/patients")
@login_required
def patient_list():
    staff_id = session["staff_id"]
    search   = request.args.get("q", "").strip()
    page     = max(1, int(request.args.get("page", 1)))
    result   = ps.list_patients(staff_id, search=search, page=page, per_page=15)
    for pat in result["patients"]:
        pat["latest_prediction"] = ps.get_latest_prediction(staff_id, pat["patient_id"])
    return render_template("patient_list.html", result=result, search=search)


@app.route("/patients/new", methods=["GET", "POST"])
@login_required
def patient_new():
    staff_id   = session["staff_id"]
    staff_name = session["staff_name"]
    errors     = {}
    values     = {}

    if request.method == "POST":
        patient_name = request.form.get("patient_name", "").strip()
        if not patient_name:
            errors["patient_name"] = "Patient name is required."

        from utils.validation import validate_input
        feat_values, feat_errors = validate_input(request.form)
        errors.update(feat_errors)

        if not errors:
            patient = ps.add_patient(staff_id, patient_name)
            pid = patient["patient_id"]
            info = load_model_info() or {}
            predicted_class = None
            score = None
            if model_available():
                try:
                    pipe = load_pipeline()
                    row  = {f["name"]: feat_values[f["name"]] for f in FEATURES}
                    X    = pd.DataFrame([row], columns=FEATURE_NAMES)
                    pred = int(pipe.predict(X)[0])
                    predicted_class = "CKD" if pred == 1 else "non-CKD"
                    if hasattr(pipe, "predict_proba"):
                        score = float(pipe.predict_proba(X)[0][1])
                except ModelNotAvailableError:
                    predicted_class = "unknown"

            if predicted_class and predicted_class != "unknown":
                prediction = ps.add_prediction(
                    staff_id=staff_id, patient_id=pid,
                    feature_values=feat_values,
                    predicted_class=predicted_class, score=score,
                    model_version=info.get("version", MODEL_VERSION),
                )
                session["predictions_count"] = session.get("predictions_count", 0) + 1
                session["result"] = _build_result(feat_values, predicted_class,
                                                  score, info, patient, prediction)
                return redirect(url_for("result"))
            return redirect(url_for("patient_detail", patient_id=pid))

        values = dict(request.form)

    return render_template("patient_new.html",
                           features=FEATURES, errors=errors, values=values,
                           staff_name=staff_name)


@app.route("/patients/<patient_id>")
@login_required
def patient_detail(patient_id):
    staff_id = session["staff_id"]
    patient  = ps.get_patient(staff_id, patient_id)
    if patient is None:
        abort(404)
    predictions = ps.get_predictions(staff_id, patient_id)
    return render_template("patient_detail.html",
                           patient=patient, predictions=predictions)


@app.route("/patients/<patient_id>/predict", methods=["GET", "POST"])
@login_required
def patient_predict(patient_id):
    staff_id   = session["staff_id"]
    staff_name = session["staff_name"]
    patient    = ps.get_patient(staff_id, patient_id)
    if patient is None:
        abort(404)
    errors = {}
    values = {}

    if request.method == "POST":
        from utils.validation import validate_input
        feat_values, errors = validate_input(request.form)
        if not errors:
            info = load_model_info() or {}
            try:
                pipe = load_pipeline()
            except ModelNotAvailableError as exc:
                return render_template("patient_predict.html",
                                       patient=patient, features=FEATURES,
                                       errors={"_model": str(exc)}, values=request.form,
                                       staff_name=staff_name), 503
            row  = {f["name"]: feat_values[f["name"]] for f in FEATURES}
            X    = pd.DataFrame([row], columns=FEATURE_NAMES)
            pred = int(pipe.predict(X)[0])
            predicted_class = "CKD" if pred == 1 else "non-CKD"
            score = None
            if hasattr(pipe, "predict_proba"):
                score = float(pipe.predict_proba(X)[0][1])
            prediction = ps.add_prediction(
                staff_id=staff_id, patient_id=patient_id,
                feature_values=feat_values,
                predicted_class=predicted_class, score=score,
                model_version=info.get("version", MODEL_VERSION),
            )
            session["predictions_count"] = session.get("predictions_count", 0) + 1
            session["result"] = _build_result(feat_values, predicted_class,
                                              score, info, patient, prediction)
            return redirect(url_for("result"))
        values = dict(request.form)

    return render_template("patient_predict.html",
                           patient=patient, features=FEATURES,
                           errors=errors, values=values, staff_name=staff_name)


@app.route("/patients/<patient_id>/delete", methods=["POST"])
@login_required
def patient_delete(patient_id):
    staff_id = session["staff_id"]
    deleted  = ps.delete_patient(staff_id, patient_id)
    if not deleted:
        abort(403)
    flash("Patient record deleted.", "info")
    return redirect(url_for("patient_list"))


@app.route("/predictions")
@login_required
def prediction_history():
    staff_id = session["staff_id"]
    page     = max(1, int(request.args.get("page", 1)))
    result   = ps.list_all_predictions(staff_id, page=page, per_page=20)
    return render_template("prediction_history.html", result=result)


@app.route("/")
def home():
    if session.get("logged_in"):
        return redirect(url_for("dashboard"))
    stats = _dynamic_stats()
    return render_template("home.html", stats=stats)


@app.route("/predict", methods=["GET", "POST"])
@login_required
def predict():
    """Legacy standalone predict (no patient record created)."""
    if request.method == "POST":
        form = request.form.to_dict()
        from utils.validation import validate_input
        values, errors = validate_input(form)
        if errors:
            return render_template("predict.html", features=FEATURES,
                                   errors=errors, values=form)
        try:
            pipe = load_pipeline()
            info = load_model_info() or {}
        except ModelNotAvailableError as exc:
            log.warning("Prediction blocked - model not available: %s", exc)
            return render_template("predict.html", features=FEATURES,
                                   errors={"_model": str(exc)}, values=form), 503
        row         = {f["name"]: values[f["name"]] for f in FEATURES}
        X           = pd.DataFrame([row], columns=FEATURE_NAMES)
        pred        = int(pipe.predict(X)[0])
        probability = None
        if hasattr(pipe, "predict_proba"):
            probability = float(pipe.predict_proba(X)[0][1])
        label = "CKD" if pred == 1 else "non-CKD"
        risk_label, risk_text, risk_status = assess_risk(
            probability if probability is not None else 0.0)
        result = {
            "predicted_class":       label,
            "probability":           probability,
            "probability_supported": probability is not None,
            "risk_label":            risk_label,
            "risk_text":             risk_text,
            "risk_status":           risk_status,
            "inputs":                {f["label"]: values[f["name"]] for f in FEATURES},
            "selected_model":        info.get("selected_model", "-"),
            "importance_note":       feature_importance_note(),
            "disclaimer":            DISCLAIMER,
            "patient":               None,
            "prediction_id":         None,
        }
        session["result"] = result
        session["predictions_count"] = session.get("predictions_count", 0) + 1
        if os.environ.get("DB_ENABLED", "false").lower() == "true":
            db.save_prediction(user_id=1, feature_values=values,
                               predicted_class=label,
                               score=probability if probability is not None else 0.0)
        return redirect(url_for("result"))
    return render_template("predict.html", features=FEATURES, errors={}, values={})


@app.route("/result")
@login_required
def result():
    res = session.get("result")
    if not res:
        return redirect(url_for("predict"))
    return render_template("result.html", result=res)


@app.route("/evaluation")
@login_required
def evaluation():
    metrics = load_metrics()
    info    = load_model_info() or {}
    plots   = []
    if metrics:
        from utils.config import PLOTS_DIR
        if os.path.isdir(PLOTS_DIR):
            plots = sorted(f for f in os.listdir(PLOTS_DIR) if f.endswith(".png"))
    return render_template("evaluation.html", metrics=metrics,
                           info=info, plots=plots)


@app.route("/about")
def about():
    return render_template("about.html")


@app.route("/demo")
@login_required
def demo():
    return render_template("predict.html", features=FEATURES, errors={},
                           values=dict(SYNTHETIC_EXAMPLE), demo=True)


@app.route("/profile")
@login_required
def profile():
    s = staff_auth.get_staff(session["username"]) or {}
    summary = ps.staff_summary(session["staff_id"])
    return render_template("profile.html", staff=s, summary=summary)


def _build_result(feat_values, predicted_class, score, info, patient, prediction):
    probability = score
    risk_label, risk_text, risk_status = assess_risk(
        probability if probability is not None else 0.0)
    return {
        "predicted_class":       predicted_class,
        "probability":           probability,
        "probability_supported": probability is not None,
        "risk_label":            risk_label,
        "risk_text":             risk_text,
        "risk_status":           risk_status,
        "inputs":                {f["label"]: feat_values[f["name"]] for f in FEATURES},
        "selected_model":        info.get("selected_model", "-"),
        "importance_note":       feature_importance_note(),
        "disclaimer":            DISCLAIMER,
        "patient":               patient,
        "prediction_id":         prediction["prediction_id"] if prediction else None,
    }


@app.errorhandler(404)
def not_found(_e):
    return render_template("error.html", code=404,
                           message="The page you requested was not found."), 404


@app.errorhandler(403)
def forbidden(_e):
    return render_template("error.html", code=403,
                           message="You are not authorised to access this record."), 403


@app.errorhandler(500)
def server_error(e):
    log.error("Internal server error: %s", e)
    return render_template("error.html", code=500,
                           message="Something went wrong. Please try again."), 500


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000,
            debug=os.environ.get("FLASK_DEBUG", "false").lower() == "true")