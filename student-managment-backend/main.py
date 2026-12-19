import json
import os
from html import escape
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from datetime import date, datetime
from typing import Optional
from fastapi import FastAPI
from pydantic import BaseModel, Field, EmailStr
import smtplib
from email.message import EmailMessage
from dotenv import load_dotenv

load_dotenv()  # Load environment variables from .env file

RECIPIENT_EMAIL = "rohitahlawt160@gmail.com"



app = FastAPI()

# Enable CORS for Angular frontend compatibility
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

JSON_FILE = "student_data.json"
DASHBOARD_FILE = "dashboard_data.json"
ADMIN_DATA = "admin_data.json"

# Read or load data from the JSON file
def load_student_data():
    if not os.path.exists(JSON_FILE):
        return []
    with open(JSON_FILE, "r") as file:
        return json.load(file)

# Updated data of the Json
def save_student_data(data):
    with open(JSON_FILE, "w") as file:
        json.dump(data, file, indent=4)

# Helper: Load data from ANY JSON file
def load_json(filename):
    if not os.path.exists(filename):
        return []
    with open(filename, "r") as file:
        try:
            return json.load(file)
        except json.JSONDecodeError:
            return []


# Helper: Save data to ANY JSON file
def save_json(filename, data):
    with open(filename, "w") as file:
        json.dump(data, file, indent=4)

# 1. Get List of Students Endpoint
@app.get("/students_list")
def getStudents():
    students_db = load_student_data()
    return students_db

@app.get("/student_filter")
def filterStudents(
    student_id: int = Query(..., gt=0),
    name: str = Query(..., min_length=1),
    course: str = Query(..., min_length=1),
    semester: int = Query(..., gt=0),
):
    name = name.strip()
    course = course.strip()
    if not name or not course:
        raise HTTPException(status_code=422, detail="Name and course are required")

    students_db = load_student_data()
    filtered_students = [
        student
        for student in students_db
        if student["id"] == student_id
        and name.lower() in student["name"].lower()
        and course.lower() in student["course"].lower()
        and student["semester"] == semester
    ]

    return filtered_students

# 2. View Single Student Endpoint
@app.get("/student-view/{student_id}")
def viewStudent(student_id: int):
    students_db = load_student_data()
    for stu in students_db:
        if stu["id"] == student_id:
            return stu
    raise HTTPException(status_code=404, detail="Kindly search for the valid student")


# 3. Delete Student Endpoint
@app.delete("/students_delete/{student_id}")
def delete_student(student_id: int):
    students_db = load_student_data()
    
    for index, stu in enumerate(students_db):
        if stu["id"] == student_id:
            deleted_student = students_db.pop(index)
            save_student_data(students_db)
            return {
                "message": f"Student with ID {student_id} deleted successfully",
                "data": deleted_student,
            }
            
    raise HTTPException(status_code=404, detail="Student not found")

@app.get("/student_dashboard")
def get_dashboard_data():
    if not os.path.exists(DASHBOARD_FILE):
        raise HTTPException(status_code=404, detail="Dashboard data file not found")
        
    with open(DASHBOARD_FILE, "r") as file:
        data = json.load(file)
        
    return data

class CreateStudent(BaseModel):
    id: Optional[int] = None
    name: str = Field(..., min_length=2, example="Rohit Kumar")
    course: str = Field(..., example="Computer Science")
    semester: int = Field(..., gt=0, description="Semester must be greater than 0")
    fee_paid_amount: float = Field(..., ge=0.0)

    # FIX: Changed from `date` to `datetime` to handle timestamps like "2026-08-18T10:00:00"
    fee_paid_date: datetime

    pending_fee_amount: float = Field(default=0.0, ge=0.0)
    next_fee_date: Optional[date] = None
    is_fee_fully_paid: bool = False


@app.post("/add_student_fee")
def student_create(student: CreateStudent):
    students_db = load_student_data()

    student_dict = json.loads(student.json())
    # Pydantic v2: mode='json' date/datetime objects ko string mein convert karta hai
    if students_db:
        # Get the max ID existing in the file and add 1
        new_id = max(s.get("id", 0) for s in students_db) + 1
    else:
          new_id = 1

    # Insert the generated ID at the start of the dictionary
    student_dict["id"] = new_id
        
    students_db.append(student_dict)
    save_student_data(students_db)
    send_email(student_dict)
    return {"message": "Student created successfully", "student": student}

class userAuth(BaseModel):
    admin_id: Optional[int] = None
    firstName: str = Field(..., min_length=2, example="Rohit")
    lastName: str = Field(..., min_length=2, example="Kumar")
    phone: str = Field(
        ...,
        pattern=r"^\d{10}$",
        example="9876543210",
        description="Must be a 10-digit number",
    )
    email: EmailStr
    password: str = Field( ..., min_length=6,)

@app.post("/aadmin_Create")
def adminSignup(user: userAuth):
    users = load_json(ADMIN_DATA)
    if any(u.get("email") == user.email for u in users):
        raise HTTPException(status_code=400, detail="Email already registered")
    # if users:
    #         # Get the max ID existing in the file and add 1
    #         new_id = max(s.get("admin_id", 0) for s in users) + 1
    # else:
    #     new_id = 1
    
        # Insert the generated ID at the start of the dictionary
    user_dict = user.model_dump(mode="json")
    # user_dict = {"admin_id": new_id, **user_dict}
    users.append(user.model_dump())
    save_json(ADMIN_DATA, users)

    return {
        "message": "User registered successfully",
        # "admin_id": new_id,
        "user": user_dict,
    }

class adminLogin(BaseModel):
     email: EmailStr
     password: str = Field( ..., min_length=6,)


@app.post("/login")
def login(user: adminLogin):
    users = load_json(ADMIN_DATA)

    # Check if matching user and password exist in admin_data.json
    for registered_user in users:
        if (
            registered_user["email"] == user.email
            and registered_user["password"] == user.password
        ):
            return {"message": "Login successful"}

    raise HTTPException(status_code=401, detail="Invalid username or password")

# # Admin Profile details endpoint
@app.get("/admin_profile")
def adminProfile():
        admin_profiles = load_json(ADMIN_DATA)
        if not admin_profiles:
            raise HTTPException(status_code=404, detail="No admin data found")
        # Assuming only one admin user for simplicity
        return admin_profiles[0]    

def send_email(student):
    sender_email = os.environ.get("SMTP_EMAIL", "").strip()
    sender_password = os.environ.get("SMTP_PASSWORD", "").strip()

    if not sender_email or not sender_password:
        raise ValueError("SMTP_EMAIL and SMTP_PASSWORD must be set in the environment variables.")

    message = EmailMessage()
    message["From"] = sender_email
    message["To"] = RECIPIENT_EMAIL
    message["Subject"] = f"Fee payment received - {student.get('name', 'N/A')} (ID: {student.get('id', 'N/A')})"
    student_details = {
        key: escape(str(student.get(key) if student.get(key) is not None else "N/A"))
        for key in (
            "id",
            "name",
            "course",
            "semester",
            "fee_paid_amount",
            "fee_paid_date",
            "pending_fee_amount",
            "next_fee_date",
        )
    }
    fee_paid = student.get("is_fee_fully_paid", False)
    payment_status = "Fully paid" if fee_paid else "Payment recorded"
    student_name = student_details["name"]

    message.set_content(
        "\n".join(
            [
                "A student fee payment has been recorded.",
                f"Student: {student.get('name', 'N/A')}",
                f"Student ID: {student.get('id', 'N/A')}",
                f"Course: {student.get('course', 'N/A')}",
                f"Semester: {student.get('semester', 'N/A')}",
                f"Fee paid: {student.get('fee_paid_amount', 'N/A')}",
                f"Payment date: {student.get('fee_paid_date', 'N/A')}",
                f"Pending fee: {student.get('pending_fee_amount', 'N/A')}",
                f"Next fee date: {student.get('next_fee_date', 'N/A')}",
                f"Status: {payment_status}",
            ]
        )
    )
    message.add_alternative(
        f"""\
<!DOCTYPE html>
<html lang="en">
  <body style="margin:0; padding:24px 12px; background-color:#f3f5f9; font-family:Arial, Helvetica, sans-serif; color:#1f2937;">
    <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="max-width:600px; margin:0 auto; background-color:#ffffff; border:1px solid #e5e7eb; border-radius:12px; overflow:hidden;">
      <tr>
        <td style="padding:28px 32px; background-color:#173b70; color:#ffffff;">
          <p style="margin:0 0 8px; font-size:12px; letter-spacing:1px; text-transform:uppercase; color:#c7d8f3;">Student fee update</p>
          <h1 style="margin:0; font-size:24px; line-height:1.3;">Payment received</h1>
          <p style="margin:8px 0 0; font-size:14px; color:#e4ecf8;">A fee payment has been recorded for {student_name}.</p>
        </td>
      </tr>
      <tr>
        <td style="padding:24px 32px 8px;">
          <p style="display:inline-block; margin:0; padding:7px 12px; border-radius:20px; background-color:#e8f5ee; color:#18794e; font-size:13px; font-weight:bold;">{escape(payment_status)}</p>
          <h2 style="margin:22px 0 12px; font-size:17px;">Payment details</h2>
          <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="border-collapse:collapse; font-size:14px;">
            <tr><td style="padding:11px 0; color:#6b7280; border-bottom:1px solid #edf0f4;">Student ID</td><td style="padding:11px 0; text-align:right; font-weight:bold; border-bottom:1px solid #edf0f4;">{student_details["id"]}</td></tr>
            <tr><td style="padding:11px 0; color:#6b7280; border-bottom:1px solid #edf0f4;">Course</td><td style="padding:11px 0; text-align:right; font-weight:bold; border-bottom:1px solid #edf0f4;">{student_details["course"]}</td></tr>
            <tr><td style="padding:11px 0; color:#6b7280; border-bottom:1px solid #edf0f4;">Semester</td><td style="padding:11px 0; text-align:right; font-weight:bold; border-bottom:1px solid #edf0f4;">{student_details["semester"]}</td></tr>
            <tr><td style="padding:11px 0; color:#6b7280; border-bottom:1px solid #edf0f4;">Fee paid</td><td style="padding:11px 0; text-align:right; font-size:17px; font-weight:bold; color:#21bb86; border-bottom:1px solid #edf0f4;">{student_details["fee_paid_amount"]}</td></tr>
            <tr><td style="padding:11px 0; color:#6b7280; border-bottom:1px solid #edf0f4;">Payment date</td><td style="padding:11px 0; text-align:right; font-weight:bold; border-bottom:1px solid #edf0f4;">{student_details["fee_paid_date"]}</td></tr>
            <tr><td style="padding:11px 0; color:#6b7280; border-bottom:1px solid #edf0f4;">Pending fee</td><td style="color: #dc3545; padding:11px 0; text-align:right; font-weight:bold; border-bottom:1px solid #edf0f4;">{student_details["pending_fee_amount"]}</td></tr>
            <tr><td style="padding:11px 0; color:#6b7280;">Next fee date</td><td style="padding:11px 0; text-align:right; font-weight:bold;">{student_details["next_fee_date"]}</td></tr>
          </table>
        </td>
      </tr>
      <tr>
        <td style="padding:20px 32px 26px; color:#6b7280; font-size:12px; line-height:1.5;">
          This is an automated confirmation of a student fee payment.
        </td>
      </tr>
    </table>
  </body>
</html>
""",
        subtype="html",
    )

    with smtplib.SMTP("smtp.gmail.com", 587, timeout=30) as server:
        server.starttls()
        server.login(sender_email, sender_password)
        server.send_message(message)
