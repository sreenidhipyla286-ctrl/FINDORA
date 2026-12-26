# FINDORA 🔎
### Smart Lost & Found Management Platform

FINDORA is a web-based Lost & Found platform designed to help people report, discover, and recover misplaced belongings.

It uses intelligent text matching to identify potentially related lost and found reports, making the recovery process easier and more efficient.

## ✨ Features

- **User Authentication** – Secure signup and login with password hashing.
- **Lost & Found Reporting** – Submit detailed reports for lost and found belongings.
- **Image Uploads** – Attach images to item reports.
- **Discover Items** – Browse, search, and filter reported items.
- **Smart Matching** – Identify potentially matching lost and found reports using text similarity.
- **Report Management** – View, edit, delete, and manage your reports.
- **Status Management** – Mark reports as active or resolved.
- **Privacy Controls** – Restrict report management and match access to authorized users.

## 🛠️ Tech Stack

| Category | Technology |
|---|---|
| Frontend | HTML, CSS, JavaScript |
| Backend | Python, Flask |
| Database | SQLite / PostgreSQL |
| ORM | Flask-SQLAlchemy |
| Authentication | Flask-Bcrypt, Flask Sessions |
| Image Processing | Pillow |
| Version Control | Git & GitHub |

## 📁 Project Structure

```text
FINDORA/
│
├── backend/
│   ├── app.py
│   ├── requirements.txt
│   └── uploads/
│
├── frontend/
│   ├── css/
│   │   └── style.css
│   ├── js/
│   │   └── script.js
│   ├── index.html
│   ├── login.html
│   ├── signup.html
│   ├── discover.html
│   ├── report.html
│   └── my-reports.html
│
├── .gitignore
├── requirements.txt
└── README.md
```

## ⚙️ Installation & Setup

### 1. Clone the repository

```bash
git clone https://github.com/sreenidhipyla286-ctrl/FINDORA.git
```

### 2. Navigate to the project

```bash
cd FINDORA
```

### 3. Create a virtual environment

```bash
py -m venv backend/venv
```

### 4. Activate the environment

**Windows (Git Bash):**

```bash
source backend/venv/Scripts/activate
```

### 5. Install dependencies

```bash
pip install -r requirements.txt
```

### 6. Start the backend

```bash
cd backend
py app.py
```

The Flask backend runs at:

`http://127.0.0.1:5000`

### 7. Start the frontend

Open another terminal:

```bash
cd FINDORA/frontend
py -m http.server 5500
```

Open in your browser:

`http://127.0.0.1:5500`

## 🧠 Smart Matching Logic

FINDORA compares lost and found reports using a weighted similarity algorithm.

- Item title similarity – 50%
- Description similarity – 30%
- Location similarity – 20%

The algorithm combines word overlap (Jaccard similarity) and sequence similarity to identify potential matches.

## 🎯 Project Goal

To simplify the lost-and-found process through an accessible platform that connects people with potentially matching belongings.

## 🚀 Future Enhancements

- Claim request and owner approval workflow.
- Enhanced notification system.
- Advanced image-based item matching.
- Deployment with a production database.
- Improved user experience and accessibility.

## 👩‍💻 Developer

Developed as a personal software engineering project to explore full-stack web development, backend engineering, database management, authentication, and intelligent matching systems.

---

**FINDORA – Helping lost belongings find their way home.** 💚