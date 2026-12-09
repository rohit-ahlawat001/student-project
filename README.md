# Student Management System

A simple student management app with an Angular frontend and a FastAPI backend. Student, fee, and admin data are stored in JSON files by the backend.

## Project folders

- `student-managment-backend/` - FastAPI API, JSON data files, and fee notification email.
- `student-managment-frontend/` - Angular user interface.

## Run the backend

Open PowerShell in the backend folder:

```powershell
cd student-managment-backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install fastapi uvicorn "pydantic[email]" python-dotenv
```

Create `student-managment-backend/.env` with your own Gmail SMTP credentials:

```env
SMTP_EMAIL=your-sender@gmail.com
SMTP_PASSWORD=your-gmail-app-password
```

For Gmail, use an App Password (with 2-Step Verification enabled), not your normal account password. Keep `.env` private and never add real credentials to source code or commit them.

Start the API from the backend folder:

```powershell
uvicorn main:app --reload
```

The API runs at `http://127.0.0.1:8000`. Interactive API documentation is at `http://127.0.0.1:8000/docs`.

Run the backend from its folder so its relative JSON file paths use the expected `student_data.json`, `dashboard_data.json`, and `admin_data.json` files.

## Run the frontend

In another PowerShell window:

```powershell
cd student-managment-frontend
npm install
npm start
```

Open `http://localhost:4200`. The frontend currently calls the backend at `http://127.0.0.1:8000`.

## API endpoints

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/students_list` | List students |
| `GET` | `/student-view/{student_id}` | Get one student |
| `DELETE` | `/students_delete/{student_id}` | Delete one student |
| `GET` | `/student_dashboard` | Read dashboard data |
| `POST` | `/add_student_fee` | Add a student and fee record, then send a fee notification email |
| `POST` | `/aadmin_Create` | Register an admin |
| `POST` | `/login` | Check admin login |
| `GET` | `/admin_profile` | Get the first saved admin profile |

The `POST /add_student_fee` endpoint expects fields such as `name`, `course`, `semester`, `fee_paid_amount`, `fee_paid_date`, `pending_fee_amount`, and optionally `next_fee_date`. It assigns the student ID itself. `fee_paid_date` should be an ISO date/time string, for example `"2026-12-09T10:30:00"`.

## Fee email: what was fixed

When a fee record is added, the backend saves it and calls `send_email(student_dict)` with that newly created student.

The previous implementation passed the complete student list, built a welcome email instead of a fee notification, and used a misspelled recipient constant. This caused incorrect email content and could make recipient lookup fail. The function now:

1. Receives only the new student's record, so it does not accidentally use the first or an older student.
2. Sends a plain-text fee notification with student ID, name, course, semester, fee paid, payment date, pending fee, next fee date, and fully-paid status.
3. Uses the corrected `RECIPIENT_EMAIL` constant for the notification destination.
4. Checks that `SMTP_EMAIL` and `SMTP_PASSWORD` are set, then connects to Gmail over SMTP with TLS.

The recipient is currently set in `student-managment-backend/main.py` as `RECIPIENT_EMAIL`. Change that value if the notification should go to another admin address. The student model does not currently have a student email field, so this email is sent to the configured admin recipient, not to the student.

## Troubleshooting the email

- **Missing SMTP settings:** Confirm `student-managment-backend/.env` exists and contains non-empty `SMTP_EMAIL` and `SMTP_PASSWORD` values.
- **Gmail login rejected:** Use a Gmail App Password and confirm 2-Step Verification is enabled. Do not use the normal Gmail password.
- **Email does not arrive:** Check the recipient constant, spam folder, network access to Gmail SMTP (`smtp.gmail.com:587`), and the backend console for the SMTP error.
- **The API reports an error but the student appears in the list:** The endpoint saves the JSON record before attempting to send email. If SMTP fails, the record may already exist. Check `student_data.json` before retrying to avoid adding a duplicate.
- **Backend cannot find or update data:** Start Uvicorn from `student-managment-backend/`, because the JSON file names are relative to the current working directory.

## Limitations to keep in mind

- Data is stored in JSON files. This is suitable for a small local project, but simultaneous writes or larger deployments should use a database.
- Admin passwords are currently stored and checked as plain text. Do not use this authentication approach for a public or production service; use password hashing and a proper authentication flow.
- CORS currently allows all origins. Restrict it to the frontend's trusted origin before deploying.
- Email is sent synchronously as part of the create request. A mail server failure can make the request return an error even though the student record has already been saved. A future improvement is to handle email delivery separately and report its status without creating duplicate records on retry.
- The total course fee is not stored, so the backend cannot validate whether `fee_paid_amount` plus `pending_fee_amount` equals the full fee.

## How to debug and fix similar issues

1. Find where the feature starts: for fee emails, follow the `/add_student_fee` route to the `send_email` call.
2. Check the data passed between functions. Confirm the email function receives one new record, not a list of unrelated records.
3. Compare every email field with the model and frontend payload. Keep field names consistent, including underscores.
4. Check each integration input: recipient address, sender settings, SMTP host, port, TLS, and authentication.
5. Test without sending a real message first. Replace or mock the SMTP connection and assert the recipient, subject, and email body.
6. Check persistence and side effects separately. Here, the JSON record is saved before SMTP runs, so an email error does not mean the save was rolled back.
7. After a fix, run Python compilation (`python -m py_compile main.py`) from the backend folder and test the affected behavior.
