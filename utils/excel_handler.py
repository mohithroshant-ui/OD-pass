"""
Excel handler for bulk user upload.
"""
import openpyxl
import bcrypt
from datetime import datetime
from bson import ObjectId
from config import get_current_academic_year


def _hash(plain):
    return bcrypt.hashpw(plain.encode("utf-8"), bcrypt.gensalt())


def process_student_excel(db, file_storage, created_by):
    """
    Read an Excel file with columns: roll_no, name, department, year, dob
    Create user + student docs.
    Returns (success_count, error_list).
    """
    wb = openpyxl.load_workbook(file_storage, data_only=True)
    ws = wb.active
    headers = [str(cell.value).strip().lower() if cell.value else "" for cell in ws[1]]

    required = {"roll_no", "name", "department", "year", "dob"}
    missing = required - set(headers)
    if missing:
        return 0, [f"Missing columns: {', '.join(missing)}"]

    col_idx = {h: i for i, h in enumerate(headers)}
    success = 0
    errors = []

    for row_num, row in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
        try:
            roll_no = str(row[col_idx["roll_no"]]).strip()
            name = str(row[col_idx["name"]]).strip()
            department = str(row[col_idx["department"]]).strip()
            year = str(row[col_idx["year"]]).strip()
            dob = str(row[col_idx["dob"]]).strip()

            if not all([roll_no, name, department, year, dob]):
                errors.append(f"Row {row_num}: missing required fields")
                continue

            # Check duplicate
            if db.users.find_one({"roll_no": roll_no}):
                errors.append(f"Row {row_num}: roll_no {roll_no} already exists")
                continue

            # Create user  – password = DOB
            user_doc = {
                "name": name,
                "email": f"{roll_no.lower()}@passproof.local",
                "password": _hash(dob),
                "role": "student",
                "department": department,
                "staff_id": None,
                "roll_no": roll_no,
                "is_active": True,
                "is_first_login": True,
                "academic_year": get_current_academic_year(),
                "created_at": datetime.utcnow(),
                "created_by": ObjectId(created_by),
            }
            user_res = db.users.insert_one(user_doc)

            # Create student
            student_doc = {
                "name": name,
                "roll_no": roll_no,
                "department": department,
                "year": year,
                "dob": dob,
                "user_id": user_res.inserted_id,
                "created_at": datetime.utcnow(),
            }
            db.students.insert_one(student_doc)
            success += 1

        except Exception as e:
            errors.append(f"Row {row_num}: {str(e)}")

    return success, errors


def process_staff_excel(db, file_storage, created_by):
    """
    Read an Excel file with columns: staff_id, name, email, department, role
    Create user docs.
    Returns (success_count, error_list).
    """
    wb = openpyxl.load_workbook(file_storage, data_only=True)
    ws = wb.active
    headers = [str(cell.value).strip().lower() if cell.value else "" for cell in ws[1]]

    required = {"staff_id", "name", "email", "department", "role"}
    missing = required - set(headers)
    if missing:
        return 0, [f"Missing columns: {', '.join(missing)}"]

    col_idx = {h: i for i, h in enumerate(headers)}
    success = 0
    errors = []

    valid_roles = {"hod", "dept_head", "event_head", "faculty"}

    for row_num, row in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
        try:
            staff_id = str(row[col_idx["staff_id"]]).strip()
            name = str(row[col_idx["name"]]).strip()
            email = str(row[col_idx["email"]]).strip()
            department = str(row[col_idx["department"]]).strip()
            role = str(row[col_idx["role"]]).strip().lower()

            if not all([staff_id, name, email, department, role]):
                errors.append(f"Row {row_num}: missing required fields")
                continue

            if role not in valid_roles:
                errors.append(f"Row {row_num}: invalid role '{role}'")
                continue

            if db.users.find_one({"staff_id": staff_id}):
                errors.append(f"Row {row_num}: staff_id {staff_id} already exists")
                continue

            user_doc = {
                "name": name,
                "email": email,
                "password": _hash(staff_id),     # default pw = staff_id
                "role": role,
                "department": department,
                "staff_id": staff_id,
                "roll_no": None,
                "is_active": True,
                "is_first_login": True,
                "academic_year": get_current_academic_year(),
                "created_at": datetime.utcnow(),
                "created_by": ObjectId(created_by),
            }
            db.users.insert_one(user_doc)
            success += 1

        except Exception as e:
            errors.append(f"Row {row_num}: {str(e)}")

    return success, errors
