from flask import Flask, render_template, request, redirect, url_for, flash, session
from application.models import db, Admin, Student, Company, PlacementDrive, Application
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from datetime import datetime
import os

app = Flask(__name__)

# ----------------------------
# CONFIGURATION
# ----------------------------
app.config["SECRET_KEY"] = "supersecretkey"
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///placement.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["UPLOAD_FOLDER"] = os.path.join(app.root_path, "static/resumes")

# Ensure upload directory exists
os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

db.init_app(app)

# ----------------------------
# CREATE DATABASE TABLES + DEFAULT ADMIN
# ----------------------------
with app.app_context():
    db.create_all()

    if not Admin.query.filter_by(username="admin@gmail.com").first():
        admin = Admin(
            username="admin@gmail.com",
            password=generate_password_hash("admin123")
        )
        db.session.add(admin)
        db.session.commit()
        print("Default Admin Created")

# ==============================
# BROWSER CACHING PREVENTION
# ==============================
@app.after_request
def add_header(response):
    """
    Prevents the browser from caching pages.
    This ensures that after a user logs out, they cannot press the 
    'Back' button to view cached authenticated pages.
    """
    response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"
    return response


# ==============================
# HOME ROUTE
# ==============================
@app.route("/")
@app.route("/home")
def home():
    return render_template("home.html")


@app.route("/portal")
def portal():
    return render_template("portal.html")


# ==============================
# STUDENT REGISTER
# ==============================
@app.route("/student/register", methods=["GET", "POST"])
def student_register():

    if request.method == "POST":

        name = request.form.get("name")
        email = request.form.get("email")
        password = request.form.get("password")

        if Student.query.filter_by(email=email).first():
            flash("Email already registered")
            return redirect(url_for("student_register"))

        hashed_password = generate_password_hash(password)

        student = Student(
            name=name,
            email=email,
            password=hashed_password
        )

        db.session.add(student)
        db.session.commit()

        flash("Registration successful. Please login.")
        return redirect(url_for("student_login"))

    return render_template("student_register.html")


# ==============================
# STUDENT LOGIN (ADMIN ALSO HERE)
# ==============================
@app.route("/student/login", methods=["GET", "POST"])
def student_login():

    if request.method == "POST":

        email = request.form["email"]
        password = request.form["password"]

        # ADMIN LOGIN
        admin = Admin.query.filter_by(username=email).first()

        if admin and check_password_hash(admin.password, password):

            session.clear()
            session["admin_id"] = admin.id
            session["role"] = "admin"

            flash("Admin login successful")
            return redirect(url_for("admin_dashboard"))

        # STUDENT LOGIN
        student = Student.query.filter_by(email=email).first()

        if student and check_password_hash(student.password, password):
            if not student.is_active:
                flash("Your account has been deactivated. Please contact the administrator at admin@gmail.com.")
                return redirect(url_for("student_login"))

            session.clear()
            session["student_id"] = student.id
            session["role"] = "student"

            flash("Student login successful")
            return redirect(url_for("student_dashboard"))

        flash("Invalid Credentials")

    return render_template("student_login.html")


# ==============================
# STUDENT DASHBOARD
# ==============================
@app.route("/student/dashboard")
def student_dashboard():
    if session.get("role") != "student":
        return redirect(url_for("student_login"))

    # Only show active drives the student hasn't applied to yet
    student_id = session.get("student_id")
    applied_drives = [app.drive_id for app in Application.query.filter_by(student_id=student_id).all()]
    
    drives = PlacementDrive.query.filter(
        PlacementDrive.status == "Approved",
        ~PlacementDrive.id.in_(applied_drives) if applied_drives else True
    ).all()

    return render_template("student_dashboard.html", drives=drives)

# ==============================
# STUDENT PROFILE
# ==============================
@app.route("/student/profile", methods=["GET", "POST"])
def student_profile():
    if session.get("role") != "student":
        return redirect(url_for("student_login"))

    student = Student.query.get_or_404(session.get("student_id"))

    if request.method == "POST":
        student.name = request.form.get("name")
        student.contact = request.form.get("contact")
        
        # Handle password update if provided
        new_password = request.form.get("password")
        if new_password:
            student.password = generate_password_hash(new_password)
            
        # Handle Resume Upload
        resume = request.files.get("resume")
        if resume and resume.filename:
            # Basic check for allowed extensions
            allowed_extensions = {".pdf", ".doc", ".docx"}
            ext = os.path.splitext(resume.filename)[1].lower()
            
            if ext in allowed_extensions:
                filename = secure_filename(f"{student.id}_{resume.filename}")
                file_path = os.path.join(app.config["UPLOAD_FOLDER"], filename)
                resume.save(file_path)
                student.resume_filename = filename
            else:
                flash("Invalid file format. Only PDF, DOC, and DOCX are allowed.")
                return redirect(url_for("student_profile"))

        db.session.commit()
        flash("Profile updated successfully.")
        return redirect(url_for("student_profile"))

    return render_template("student_profile.html", student=student)


# ==============================
# COMPANY REGISTER
# ==============================
@app.route("/company/register", methods=["GET", "POST"])
def company_register():

    if request.method == "POST":

        company_name = request.form.get("company_name")
        email = request.form.get("email")
        password = request.form.get("password")

        if Company.query.filter_by(email=email).first():
            flash("Email already registered")
            return redirect(url_for("company_register"))

        hashed_password = generate_password_hash(password)

        company = Company(
            company_name=company_name,
            email=email,
            password=hashed_password
        )

        db.session.add(company)
        db.session.commit()

        flash("Company registered. Wait for admin approval.")
        return redirect(url_for("company_login"))

    return render_template("company_register.html")


# ==============================
# COMPANY LOGIN
# ==============================
@app.route("/company/login", methods=["GET", "POST"])
def company_login():

    if request.method == "POST":

        email = request.form.get("email")
        password = request.form.get("password")

        company = Company.query.filter_by(email=email).first()

        if not company:
            flash("Invalid email")
            return redirect(url_for("company_login"))

        if company.approval_status != "Approved":
            flash("Company not approved yet")
            return redirect(url_for("company_login"))

        if company.is_blacklisted:
            flash("This company account has been blacklisted. Please contact admin@gmail.com.")
            return redirect(url_for("company_login"))

        if not check_password_hash(company.password, password):
            flash("Invalid password")
            return redirect(url_for("company_login"))

        session["company_id"] = company.id
        session["role"] = "company"

        flash("Login successful")

        return redirect(url_for("company_dashboard"))

    return render_template("company_login.html")


# ==============================
# COMPANY DASHBOARD
# ==============================
@app.route("/company/dashboard")
def company_dashboard():

    if session.get("role") != "company":
        return redirect(url_for("company_login"))

    company_id = session.get("company_id")

    drives = PlacementDrive.query.filter_by(company_id=company_id).all()

    return render_template("company_dashboard.html", drives=drives)

# ==============================
# COMPANY PROFILE
# ==============================
@app.route("/company/profile", methods=["GET", "POST"])
def company_profile():
    if session.get("role") != "company":
        return redirect(url_for("company_login"))

    company = Company.query.get_or_404(session.get("company_id"))

    if request.method == "POST":
        company.hr_contact = request.form.get("hr_contact")
        company.website = request.form.get("website")
        
        # update password if provided
        new_password = request.form.get("password")
        if new_password:
            company.password = generate_password_hash(new_password)

        db.session.commit()
        flash("Company Profile updated successfully.")
        return redirect(url_for("company_profile"))

    return render_template("company_profile.html", company=company)


# ==============================
# CREATE DRIVE
# ==============================
@app.route("/company/create_drive", methods=["GET", "POST"])
def create_drive():
    if session.get("role") != "company":
        return redirect(url_for("company_login"))

    if request.method == "POST":
        job_title = request.form.get("job_title")
        salary = request.form.get("salary")
        eligibility = request.form.get("eligibility")
        description = request.form.get("description")
        deadline_str = request.form.get("deadline")

        # convert string → date
        deadline = datetime.strptime(deadline_str, "%Y-%m-%d").date()
        company_id = session.get("company_id")

        drive = PlacementDrive(
            company_id=company_id,
            job_title=job_title,
            salary=salary,
            eligibility=eligibility,
            deadline=deadline,
            job_description=description,
            status="Pending"
        )

        db.session.add(drive)
        db.session.commit()

        flash("Drive Created. Waiting for Admin Approval")
        return redirect(url_for("company_dashboard"))

    return render_template("create_drive.html")


# ==============================
# EDIT DRIVE
# ==============================
@app.route("/company/drive/<int:drive_id>/edit", methods=["GET", "POST"])
def edit_drive(drive_id):
    if session.get("role") != "company":
        return redirect(url_for("company_login"))

    drive = PlacementDrive.query.get_or_404(drive_id)
    
    # Ensure this company owns the drive
    if drive.company_id != session.get("company_id"):
        flash("Unauthorized access.")
        return redirect(url_for("company_dashboard"))

    if request.method == "POST":
        drive.job_title = request.form.get("job_title")
        drive.salary = request.form.get("salary")
        drive.eligibility = request.form.get("eligibility")
        drive.job_description = request.form.get("description")
        
        deadline_str = request.form.get("deadline")
        if deadline_str:
            drive.deadline = datetime.strptime(deadline_str, "%Y-%m-%d").date()

        # If it was rejected, editing sends it back to pending
        if drive.status == "Rejected":
            drive.status = "Pending"
            
        db.session.commit()
        flash("Drive updated successfully.")
        return redirect(url_for("company_dashboard"))

    return render_template("company_edit_drive.html", drive=drive)

# ==============================
# CLOSE DRIVE
# ==============================
@app.route("/company/drive/<int:drive_id>/close", methods=["POST"])
def close_drive(drive_id):
    if session.get("role") != "company":
        return redirect(url_for("company_login"))

    drive = PlacementDrive.query.get_or_404(drive_id)
    
    if drive.company_id != session.get("company_id"):
        flash("Unauthorized access.")
        return redirect(url_for("company_dashboard"))

    drive.status = "Closed"
    db.session.commit()
    
    flash("Drive closed successfully. No new applications will be accepted.")
    return redirect(url_for("company_dashboard"))

# ==============================
# REOPEN DRIVE
# ==============================
@app.route("/company/drive/<int:drive_id>/reopen", methods=["POST"])
def reopen_drive(drive_id):
    if session.get("role") != "company":
        return redirect(url_for("company_login"))

    drive = PlacementDrive.query.get_or_404(drive_id)
    
    if drive.company_id != session.get("company_id"):
        flash("Unauthorized access.")
        return redirect(url_for("company_dashboard"))

    drive.status = "Approved"
    db.session.commit()
    
    flash("Drive reopened successfully. Students can now apply again.")
    return redirect(url_for("company_dashboard"))

# ==============================
# VIEW DRIVE APPLICATIONS
# ==============================
@app.route("/company/drive/<int:drive_id>/applications")
def company_drive_applications(drive_id):
    if session.get("role") != "company":
        return redirect(url_for("company_login"))

    drive = PlacementDrive.query.get_or_404(drive_id)
    
    if drive.company_id != session.get("company_id"):
        flash("Unauthorized access.")
        return redirect(url_for("company_dashboard"))
        
    applications = Application.query.filter_by(drive_id=drive.id).all()
    
    return render_template("company_drive_applications.html", drive=drive, applications=applications)

# ==============================
# UPDATE APPLICATION STATUS
# ==============================
@app.route("/company/application/<int:app_id>/update_status", methods=["POST"])
def update_application_status(app_id):
    if session.get("role") != "company":
        return redirect(url_for("company_login"))

    application = Application.query.get_or_404(app_id)
    
    # Check if the company owns the drive for this application
    if application.drive.company_id != session.get("company_id"):
        flash("Unauthorized access.")
        return redirect(url_for("company_dashboard"))

    new_status = request.form.get("status")
    if new_status in ["Applied", "Shortlisted", "Selected", "Rejected"]:
        application.status = new_status
        db.session.commit()
        flash(f"Application status updated to {new_status}.")
    else:
        flash("Invalid status.")

    return redirect(url_for("company_drive_applications", drive_id=application.drive_id))


# ==============================
# ADMIN DASHBOARD
# ==============================
@app.route("/admin/dashboard")
def admin_dashboard():

    if session.get("role") != "admin":
        return redirect(url_for("student_login"))

    total_students = Student.query.count()
    total_companies = Company.query.count()
    total_drives = PlacementDrive.query.count()
    total_applications = Application.query.count()

    pending_companies = Company.query.filter_by(approval_status="Pending").count()
    pending_drives = PlacementDrive.query.filter_by(status="Pending").count()

    return render_template(
        "admin_dashboard.html",
        total_students=total_students,
        total_companies=total_companies,
        total_drives=total_drives,
        total_applications=total_applications,
        pending_companies=pending_companies,
        pending_drives=pending_drives
    )


# ==============================
# ADMIN STUDENTS
# ==============================
@app.route("/admin/students")
def admin_students():
    if session.get("role") != "admin":
        return redirect(url_for("student_login"))

    search_query = request.args.get('search', '').strip()
    
    if search_query:
        if search_query.isdigit():
            students = Student.query.filter(
                (Student.id == int(search_query)) |
                (Student.name.ilike(f"%{search_query}%")) |
                (Student.email.ilike(f"%{search_query}%")) |
                (Student.contact.ilike(f"%{search_query}%"))
            ).all()
        else:
            students = Student.query.filter(
                (Student.name.ilike(f"%{search_query}%")) |
                (Student.email.ilike(f"%{search_query}%")) |
                (Student.contact.ilike(f"%{search_query}%"))
            ).all()
    else:
        students = Student.query.all()

    return render_template("admin_students.html", students=students, search_query=search_query)

@app.route("/admin/student/<int:student_id>/edit", methods=["GET", "POST"])
def edit_student(student_id):
    if session.get("role") != "admin":
        return redirect(url_for("student_login"))

    student = Student.query.get_or_404(student_id)

    if request.method == "POST":
        student.name = request.form.get("name")
        student.email = request.form.get("email")
        student.contact = request.form.get("contact")
        
        db.session.commit()
        flash("Student details updated successfully.")
        return redirect(url_for("admin_students"))

    return render_template("admin_edit_student.html", student=student)

@app.route("/admin/student/<int:student_id>/delete", methods=["POST"])
def delete_student(student_id):
    if session.get("role") != "admin":
        return redirect(url_for("student_login"))

    student = Student.query.get_or_404(student_id)
    
    # Delete associated applications
    Application.query.filter_by(student_id=student.id).delete()
    
    db.session.delete(student)
    db.session.commit()
    
    flash("Student deleted successfully.")
    return redirect(url_for("admin_students"))

@app.route("/admin/student/<int:student_id>/blacklist", methods=["POST"])
def blacklist_student(student_id):
    if session.get("role") != "admin":
        return redirect(url_for("student_login"))

    student = Student.query.get_or_404(student_id)
    student.is_active = not student.is_active  # Toggle status
    
    db.session.commit()
    
    status = "Deactivated (Blacklisted)" if not student.is_active else "Reactivated"
    flash(f"Student account has been {status}.")
    return redirect(url_for("admin_students"))


# ==============================
# ADMIN COMPANIES
# ==============================
@app.route("/admin/companies")
def admin_companies():
    if session.get("role") != "admin":
        return redirect(url_for("student_login"))

    search_query = request.args.get('search', '').strip()
    
    if search_query:
        companies = Company.query.filter(
            (Company.company_name.ilike(f"%{search_query}%"))
        ).all()
    else:
        companies = Company.query.all()

    return render_template("admin_companies.html", companies=companies, search_query=search_query)

@app.route("/admin/company/<int:company_id>/edit", methods=["GET", "POST"])
def edit_company(company_id):
    if session.get("role") != "admin":
        return redirect(url_for("student_login"))

    company = Company.query.get_or_404(company_id)

    if request.method == "POST":
        company.company_name = request.form.get("company_name")
        company.email = request.form.get("email")
        company.hr_contact = request.form.get("hr_contact")
        company.website = request.form.get("website")
        
        db.session.commit()
        flash("Company details updated successfully.")
        return redirect(url_for("admin_companies"))

    return render_template("admin_edit_company.html", company=company)

@app.route("/admin/company/<int:company_id>/delete", methods=["POST"])
def delete_company(company_id):
    if session.get("role") != "admin":
        return redirect(url_for("student_login"))

    company = Company.query.get_or_404(company_id)
    
    # Delete associated drives and their applications (cascade handles most of this)
    db.session.delete(company)
    db.session.commit()
    
    flash("Company and all associated drives deleted successfully.")
    return redirect(url_for("admin_companies"))

@app.route("/admin/company/<int:company_id>/blacklist", methods=["POST"])
def blacklist_company(company_id):
    if session.get("role") != "admin":
        return redirect(url_for("student_login"))

    company = Company.query.get_or_404(company_id)
    company.is_blacklisted = not company.is_blacklisted  # Toggle blacklist status
    
    db.session.commit()
    
    status = "Blacklisted" if company.is_blacklisted else "Whitelisted"
    flash(f"Company account has been {status}.")
    return redirect(url_for("admin_companies"))


# ==============================
# APPROVE COMPANY
# ==============================
@app.route("/admin/approve_company/<int:company_id>", methods=["POST"])
def approve_company(company_id):
    if session.get("role") != "admin":
        return redirect(url_for("student_login"))

    company = Company.query.get(company_id)
    company.approval_status = "Approved"
    db.session.commit()

    flash("Company Approved Successfully")
    return redirect(url_for("admin_companies"))


# ==============================
# REJECT COMPANY
# ==============================
@app.route("/admin/reject_company/<int:company_id>", methods=["POST"])
def reject_company(company_id):
    if session.get("role") != "admin":
        return redirect(url_for("student_login"))

    company = Company.query.get(company_id)
    company.approval_status = "Rejected"
    db.session.commit()

    flash("Company Rejected")
    return redirect(url_for("admin_companies"))


# ==============================
# ADMIN DRIVES
# ==============================
@app.route("/admin/drives")
def admin_drives():
    if session.get("role") != "admin":
        return redirect(url_for("student_login"))

    search_query = request.args.get('search', '').strip()
    
    if search_query:
        drives = PlacementDrive.query.join(Company).filter(
            (PlacementDrive.job_title.ilike(f"%{search_query}%")) |
            (Company.company_name.ilike(f"%{search_query}%"))
        ).all()
    else:
        drives = PlacementDrive.query.all()
        
    return render_template("admin_drives.html", drives=drives)


# ==============================
# APPROVE DRIVE
# ==============================
@app.route("/admin/approve_drive/<int:drive_id>", methods=["POST", "GET"])
def approve_drive(drive_id):
    if session.get("role") != "admin":
        return redirect(url_for("student_login"))

    drive = PlacementDrive.query.get(drive_id)
    if drive:
        drive.status = "Approved"
        db.session.commit()
        flash("Drive Approved")
    
    return redirect(url_for("admin_drives"))


# ==============================
# REJECT DRIVE
# ==============================
@app.route("/admin/reject_drive/<int:drive_id>", methods=["POST", "GET"])
def reject_drive(drive_id):
    if session.get("role") != "admin":
        return redirect(url_for("student_login"))

    drive = PlacementDrive.query.get(drive_id)
    if drive:
        drive.status = "Rejected"
        db.session.commit()
        flash("Drive Rejected")

    return redirect(url_for("admin_drives"))

# ==============================
# ADMIN EDIT DRIVE
# ==============================
@app.route("/admin/drive/<int:drive_id>/edit", methods=["GET", "POST"])
def admin_edit_drive(drive_id):
    if session.get("role") != "admin":
        return redirect(url_for("student_login"))

    drive = PlacementDrive.query.get_or_404(drive_id)

    if request.method == "POST":
        drive.job_title = request.form.get("job_title")
        drive.salary = request.form.get("salary")
        drive.eligibility = request.form.get("eligibility")
        drive.job_description = request.form.get("description")
        
        deadline_str = request.form.get("deadline")
        if deadline_str:
            drive.deadline = datetime.strptime(deadline_str, "%Y-%m-%d").date()

        db.session.commit()
        flash("Drive updated successfully.")
        return redirect(url_for("admin_drives"))

    return render_template("admin_edit_drive.html", drive=drive)

# ==============================
# ADMIN DELETE DRIVE
# ==============================
@app.route("/admin/drive/<int:drive_id>/delete", methods=["POST"])
def admin_delete_drive(drive_id):
    if session.get("role") != "admin":
        return redirect(url_for("student_login"))

    drive = PlacementDrive.query.get_or_404(drive_id)
    
    # Delete associated applications
    Application.query.filter_by(drive_id=drive.id).delete()
    
    db.session.delete(drive)
    db.session.commit()
    
    flash("Placement drive and all related applications deleted successfully.")
    return redirect(url_for("admin_drives"))
# ==============================
# APPLY DRIVE
# ==============================
@app.route("/apply/<int:drive_id>")
def apply_drive(drive_id):

    if session.get("role") != "student":
        return redirect(url_for("student_login"))

    student_id = session.get("student_id")

    existing = Application.query.filter_by(
        student_id=student_id,
        drive_id=drive_id
    ).first()

    if existing:
        flash("Already applied to this drive")
        return redirect(url_for("student_dashboard"))

    application = Application(
        student_id=student_id,
        drive_id=drive_id,
        status="Applied"
    )

    db.session.add(application)
    db.session.commit()

    flash("Applied Successfully")

    return redirect(url_for("student_dashboard"))



# ==============================
# STUDENT APPLICATION
# ==============================
@app.route("/student/applications")
def student_applications():

    if session.get("role") != "student":
        return redirect(url_for("student_login"))

    student_id = session.get("student_id")

    applications = Application.query.filter_by(student_id=student_id).all()

    return render_template(
        "student_applications.html",
        applications=applications
    )


# ==============================
# ADMIN APPLICATIONS
# ==============================
@app.route("/admin/applications")
def admin_applications():
    if session.get("role") != "admin":
        return redirect(url_for("student_login"))

    # Check for drive filtering
    drive_id = request.args.get("drive_id")
    
    if drive_id:
        applications = Application.query.filter_by(drive_id=drive_id).order_by(Application.application_date.desc()).all()
    else:
        applications = Application.query.order_by(Application.application_date.desc()).all()

    return render_template("admin_applications.html", applications=applications)

# ==============================
# LOGOUT
# ==============================
@app.route("/logout")
def logout():

    session.clear()

    flash("Logged out successfully")

    return redirect(url_for("home"))


# ----------------------------
# RUN APP
# ----------------------------
if __name__ == "__main__":
    app.run(debug=True)