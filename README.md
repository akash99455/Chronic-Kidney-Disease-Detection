# Chronic Kidney Disease Detection

An academic decision-support / screening prototype that predicts the likelihood
of Chronic Kidney Disease (CKD) from selected patient attributes, with a full
medical staff login system, patient management, and per-staff prediction history.

> **This application is an academic research/screening prototype and not a
> diagnostic device.** A positive prediction is a reason for further professional
> medical evaluation, not a diagnosis. A negative prediction is not proof that
> kidney disease is absent.

---

## Project Identity

| Field | Value |
|------|-------|
| Project Title | Chronic Kidney Disease Detection |
| Domain | Machine Learning / Healthcare Analytics / Web Application |
| Institution | H.K.E. Society''s Sir M. Visvesvaraya College of Engineering |
| Department | Computer Science & Engineering |
| Guide | Prof. Anusha Nadagoud |
| Batch | B6 |
| Academic Year | 2026-27 |

**Student Team**
1. Akash Shanashappa Kurbar - 3SL23CS006
2. Arun Kumar S - 3SL23CS012
3. Mohammed Toufeeq - 3SL23CS042
4. Naveen Kumar - 3SL23CS043

---

## Technology Stack
Python, Pandas, NumPy, Scikit-learn, Flask, HTML (Jinja2 templates), bcrypt,
MySQL (optional), Matplotlib, Seaborn. Tooling: joblib, python-dotenv, PyMySQL, pytest.

## Folder Structure
```
ckd_project/
+-- app.py                    (Flask entry point - all routes)
+-- conftest.py               (pytest rootdir / sys.path)
+-- create_staff_accounts.py  (one-time staff account setup)
+-- requirements.txt
+-- README.md / .env.example / .gitignore
+-- model/                    (train.py + saved pipeline + metadata)
+-- data/                     (dataset + data dictionary + JSON stores)
+-- templates/                (all HTML templates)
+-- static/                   (css, js, generated plots)
+-- utils/
|   +-- config.py             (central feature/model configuration)
|   +-- staff_auth.py         (bcrypt authentication, account management)
|   +-- patient_store.py      (patient/prediction CRUD with ownership checks)
|   +-- validation.py         (server-side form validation)
|   +-- risk.py               (Low/Moderate/High risk assessment)
|   +-- db.py                 (optional MySQL integration)
|   +-- model_loader.py       (safe model loading)
+-- database/                 (schema.sql)
+-- tests/                    (test_staff_system, test_app, test_validation, test_pipeline)
```

---

## Setup

### 1. Install dependencies
```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 2. Configure environment
```powershell
copy .env.example .env
```
Edit `.env` and set `FLASK_SECRET_KEY` to a long random string.

### 3. Create staff accounts (first-time setup)
Set passwords as environment variables (Windows CMD):
```cmd
set STAFF_PASS_NAVEEN=YourSecurePass1!
set STAFF_PASS_ARUN=YourSecurePass2!
set STAFF_PASS_AKASH=YourSecurePass3!
set STAFF_PASS_TOUFEEQ=YourSecurePass4!
set STAFF_PASS_STAFF5=YourSecurePass5!
python create_staff_accounts.py
```
Or run without env vars to be prompted interactively (input is hidden).

### 4. Train the model
Place `ckd_dataset.csv` in `data/`, then:
```powershell
python model/train.py
```

### 5. (Optional) Configure MySQL
Set `DB_ENABLED=true` and database credentials in `.env`, then:
```
mysql -u <user> -p < database/schema.sql
```

### 6. Run the application
```powershell
python app.py
```
Open http://127.0.0.1:5000 and log in with a staff account.

---

## Staff Login System

Five demonstration accounts are created by `create_staff_accounts.py`:

| Username | Full Name | Role |
|----------|-----------|------|
| naveen.kumar | Naveen Kumar | Medical Staff |
| arun.kumar | Arun Kumar | Medical Staff |
| akash.kurbar | Akash Kurbar | Medical Staff |
| mohammed.toufeeq | Mohammed Toufeeq | Medical Staff |
| staff.member5 | Staff Member 5 | Medical Staff |

Additional staff can be added at any time by running `create_staff_accounts.py`
with new entries or calling `utils.staff_auth.create_account()` directly.

### Staff-wise ownership
- Every patient and prediction is linked to the staff member who created it.
- Staff cannot access other staff members'' patients via URL manipulation.
- Ownership is enforced server-side on every read, write, and delete operation.

---

## Pages

| Route | Description |
|-------|-------------|
| `/` | Public home (redirects logged-in staff to dashboard) |
| `/login` | Staff login |
| `/dashboard` | Personal dashboard with stats and recent activity |
| `/patients` | Staff-specific patient list with search and pagination |
| `/patients/new` | Register a new patient + initial CKD prediction |
| `/patients/<id>` | Patient details and full prediction history |
| `/patients/<id>/predict` | New CKD prediction for an existing patient |
| `/predictions` | Full prediction history for the logged-in staff |
| `/predict` | Standalone legacy prediction (no patient record) |
| `/result` | Latest prediction result |
| `/evaluation` | Model evaluation metrics and plots |
| `/profile` | Staff profile page |
| `/about` | Project information |
| `/logout` | Log out and clear session |

---

## Run Tests
```powershell
python -m pytest -q
```
- `tests/test_staff_system.py` - 21 tests covering all staff/patient/ownership requirements
- `tests/test_app.py` - Flask route and prediction flow tests
- `tests/test_validation.py` - Server-side input validation tests
- `tests/test_pipeline.py` - ML pipeline loading and determinism tests

---

## Security

- Passwords are hashed with bcrypt (HMAC-SHA256 fallback if bcrypt unavailable).
- All SQL uses parameterized queries.
- Credentials come from environment variables only.
- Session cookies are HttpOnly with SameSite=Lax.
- Patient ownership enforced on every backend operation.
- No stack traces or sensitive data exposed to users.

## Mandatory Disclaimers
- This application is an academic research/screening prototype and not a diagnostic device.
- A positive prediction is a reason for further professional medical evaluation, not a diagnosis.
- A negative prediction is not proof that kidney disease is absent.
- Do not claim clinical accuracy or that CKD can be confirmed from these inputs alone.