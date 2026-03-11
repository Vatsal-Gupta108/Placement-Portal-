from flask import Flask, render_template, request, redirect, url_for, flash, session
from models import db, Admin, Student, Company, PlacementDrive, Application
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)

# ----------------------------
# CONFIGURATION
# ----------------------------
app.config["SECRET_KEY"] = "supersecretkey"
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///placement.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db.init_app(app)

# ----------------------------
# CREATE DATABASE TABLES
# ----------------------------
with app.app_context():
    db.create_all()

    # Default Admin Create (if not exists)
    if not Admin.query.filter_by(username="admin").first():
        admin = Admin(
            username="admin",
            password=generate_password_hash("admin123")
        )
        db.session.add(admin)
        db.session.commit()
        print("Default Admin Created")


# ==============================
# HOME ROUTE
# ==============================
@app.route("/")
@app.route("/home")
def home():
    return render_template("home.html")


# ==============================
# STUDENT REGISTER
# ==============================
@app.route("/student/register", methods=["GET", "POST"])
def student_register():
    if request.method == "GET":
        return render_template("student_register.html")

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


# ==============================
# STUDENT LOGIN
# ==============================
@app.route("/student/login", methods=["GET", "POST"])
def student_login():
    if request.method == "GET":
        return render_template("student_login.html")

    email = request.form.get("email")
    password = request.form.get("password")

    student = Student.query.filter_by(email=email).first()

    if not student:
        flash("Invalid email")
        return redirect(url_for("student_login"))

    if not check_password_hash(student.password, password):
        flash("Invalid password")
        return redirect(url_for("student_login"))

    session["student_id"] = student.id
    session["role"] = "student"

    flash("Login successful")
    return redirect(url_for("student_dashboard"))


# ==============================
# STUDENT DASHBOARD
# ==============================
@app.route("/student/dashboard")
def student_dashboard():
    if session.get("role") != "student":
        flash("Unauthorized access")
        return redirect(url_for("student_login"))

    drives = PlacementDrive.query.filter_by(status="Approved").all()

    return render_template("student_dashboard.html", drives=drives)


# ==============================
# COMPANY REGISTER
# ==============================
@app.route("/company/register", methods=["GET", "POST"])
def company_register():
    if request.method == "GET":
        return render_template("company_register.html")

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


# ==============================
# COMPANY LOGIN
# ==============================
@app.route("/company/login", methods=["GET", "POST"])
def company_login():
    if request.method == "GET":
        return render_template("company_login.html")

    email = request.form.get("email")
    password = request.form.get("password")

    company = Company.query.filter_by(email=email).first()

    if not company:
        flash("Invalid email")
        return redirect(url_for("company_login"))

    if company.approval_status != "Approved":
        flash("Company not approved yet")
        return redirect(url_for("company_login"))

    if not check_password_hash(company.password, password):
        flash("Invalid password")
        return redirect(url_for("company_login"))

    session["company_id"] = company.id
    session["role"] = "company"

    flash("Login successful")
    return redirect(url_for("company_dashboard"))


# ==============================
# COMPANY DASHBOARD
# ==============================
@app.route("/company/dashboard")
def company_dashboard():
    if session.get("role") != "company":
        flash("Unauthorized access")
        return redirect(url_for("company_login"))

    company_id = session.get("company_id")
    drives = PlacementDrive.query.filter_by(company_id=company_id).all()

    return render_template("company_dashboard.html", drives=drives)


# ==============================
# ADMIN LOGIN
# ==============================
@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    if request.method == "GET":
        return render_template("admin_login.html")

    username = request.form.get("username")
    password = request.form.get("password")

    admin = Admin.query.filter_by(username=username).first()

    if not admin:
        flash("Invalid username")
        return redirect(url_for("admin_login"))

    if not check_password_hash(admin.password, password):
        flash("Invalid password")
        return redirect(url_for("admin_login"))

    session["admin_id"] = admin.id
    session["role"] = "admin"

    flash("Admin login successful")
    return redirect(url_for("admin_dashboard"))


# ==============================
# ADMIN DASHBOARD
# ==============================
@app.route("/admin/dashboard")
def admin_dashboard():
    if session.get("role") != "admin":
        flash("Unauthorized access")
        return redirect(url_for("admin_login"))

    total_students = Student.query.count()
    total_companies = Company.query.count()
    total_drives = PlacementDrive.query.count()
    total_applications = Application.query.count()

    return render_template(
        "admin_dashboard.html",
        total_students=total_students,
        total_companies=total_companies,
        total_drives=total_drives,
        total_applications=total_applications
    )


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