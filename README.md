# PassProof — Smart OD Management System

A full stack web application for managing On-Duty (OD) attendance in colleges.

## Tech Stack
- Frontend: HTML, CSS, JavaScript
- Backend: Python, Flask
- Database: MongoDB (Local)
- Auth: Flask-JWT-Extended

## Six User Roles
- Admin
- HOD
- Department Head
- Event Head
- Faculty
- Student

## Features
- Dual OD type: Event OD + Individual OD
- Two level approval: Dept Head → HOD
- OD Pass generation with unique ID
- QR code verification
- Bulk Excel upload for users
- Analytics dashboard
- Audit log
- PDF export

## Setup Instructions
1. Clone the repo:
   ```
   git clone https://github.com/mohithroshant-ui/OD-pass.git
   ```

2. Install dependencies:
   ```
   pip install -r requirements.txt
   ```

3. Create config.py:
   ```python
   MONGO_URI = "mongodb://localhost:27017/"
   DB_NAME = "passproof_db"
   JWT_SECRET_KEY = "your_secret_key"
   ```

4. Run the app:
   ```
   python app.py
   ```

5. Open browser:
   ```
   http://localhost:5000
   ```

## Folder Structure
```
passproof/
├── app.py
├── config.py
├── requirements.txt
├── models/
├── routes/
├── middleware/
├── utils/
├── static/
├── templates/
└── uploads/
```
