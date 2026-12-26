 
from flask import Flask, jsonify, request, send_from_directory, session
from flask_cors import CORS
from flask_sqlalchemy import SQLAlchemy
from flask_bcrypt import Bcrypt
from sqlalchemy import inspect
from datetime import datetime
from difflib import SequenceMatcher
import os
import uuid
import re

app = Flask(__name__)

# CONFIGURATION
app.config["SECRET_KEY"] = os.environ.get(
    "SECRET_KEY",
    "findora-local-development-secret"
)

app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get(
    "DATABASE_URL",
    "sqlite:///findora.db"
).replace("postgres://", "postgresql://", 1)

app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024 * 1024
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"] = (
    os.environ.get("COOKIE_SECURE", "false").lower() == "true"
)

CORS(app, supports_credentials=True)

db = SQLAlchemy(app)
bcrypt = Bcrypt(app)

# IMAGE STORAGE
UPLOAD_FOLDER = os.path.join(app.root_path, "uploads")
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

ALLOWED_EXTENSIONS = {"jpg", "jpeg", "png", "webp"}
MAX_IMAGES = 3
MAX_IMAGE_SIZE = 5 * 1024 * 1024


# TEXT MATCHING CONFIGURATION

STOP_WORDS = {
    "the", "a", "an", "and", "or", "but", "is", "are",
    "was", "were", "in", "on", "at", "to", "of", "for",
    "with", "my", "our", "your", "their", "it", "this",
    "that", "i", "me", "we", "you", "have", "has", "had",
    "lost", "found", "item", "please", "very", "some",
    "there", "near", "nearby"
}

MATCH_THRESHOLD = 20


def allowed_file(filename):
    return (
        "." in filename
        and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS
    )


def get_logged_in_user():
    user_id = session.get("user_id")

    if not user_id:
        return None

    return db.session.get(User, user_id)


def item_to_dict(item):
    return {
        "id": item.id,
        "item_type": item.item_type,
        "title": item.title,
        "description": item.description,
        "location": item.location,
        "contact": item.contact,
        "user_id": item.user_id,
        "status": item.status,
        "created_at": item.created_at.isoformat(),
        "images": [
            f"/uploads/{image.filename}"
            for image in item.images
        ]
    }


# SMART MATCHING ENGINE

def tokenize(text):
    """
    Convert text into meaningful lowercase words.
    Remove common words that do not help identify an item.
    """

    words = re.findall(
        r"[a-z0-9]+",
        str(text or "").lower()
    )

    return {
        word for word in words
        if word not in STOP_WORDS and len(word) > 1
    }


def calculate_similarity(text1, text2):
    """
    Calculate text similarity using:
    1. Word overlap (Jaccard similarity)
    2. Sequence similarity

    Returns a score between 0 and 100.
    """

    text1 = str(text1 or "").lower().strip()
    text2 = str(text2 or "").lower().strip()

    if not text1 or not text2:
        return 0

    words1 = tokenize(text1)
    words2 = tokenize(text2)

    if words1 and words2:
        intersection = len(words1.intersection(words2))
        union = len(words1.union(words2))

        jaccard_score = intersection / union if union else 0
    else:
        jaccard_score = 0

    sequence_score = SequenceMatcher(
        None,
        text1,
        text2
    ).ratio()

    combined_score = (
        (jaccard_score * 0.6) +
        (sequence_score * 0.4)
    )

    return round(combined_score * 100)


def calculate_match_score(item1, item2):
    """
    Compare two reports using weighted similarity.

    Title:       50%
    Description: 30%
    Location:    20%
    """

    title_score = calculate_similarity(
        item1.title,
        item2.title
    )

    description_score = calculate_similarity(
        item1.description,
        item2.description
    )

    location_score = calculate_similarity(
        item1.location,
        item2.location
    )

    total_score = (
        title_score * 0.50 +
        description_score * 0.30 +
        location_score * 0.20
    )

    reasons = []

    if title_score >= 35:
        reasons.append("Similar item name")

    if description_score >= 35:
        reasons.append("Similar description")

    if location_score >= 35:
        reasons.append("Similar location")

    return {
        "score": round(total_score),
        "title_similarity": title_score,
        "description_similarity": description_score,
        "location_similarity": location_score,
        "reasons": reasons
    }


def find_matching_items(item):
    """
    Find active reports of the opposite type.

    Only reports belonging to other users are considered.
    """

    opposite_type = (
        "found" if item.item_type == "lost" else "lost"
    )

    possible_items = Item.query.filter(
        Item.item_type == opposite_type,
        Item.status == "active",
        Item.user_id.isnot(None),
        Item.user_id != item.user_id,
        Item.id != item.id
    ).all()

    matches = []

    for candidate in possible_items:

        comparison = calculate_match_score(
            item,
            candidate
        )

        # Require some actual item-name or description similarity.
        meaningful_similarity = (
            comparison["title_similarity"] >= 12
            or comparison["description_similarity"] >= 18
        )

        if (
            comparison["score"] >= MATCH_THRESHOLD
            and meaningful_similarity
        ):

            match_data = item_to_dict(candidate)

            match_data["match_score"] = comparison["score"]
            match_data["match_reasons"] = comparison["reasons"]

            match_data["similarity_details"] = {
                "title": comparison["title_similarity"],
                "description": comparison["description_similarity"],
                "location": comparison["location_similarity"]
            }

            matches.append(match_data)

    matches.sort(
        key=lambda match: (
            match["match_score"],
            match["created_at"]
        ),
        reverse=True
    )

    return matches


# DATABASE MODELS

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(150), unique=True, nullable=False)
    password = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class Item(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    item_type = db.Column(db.String(20), nullable=False)
    title = db.Column(db.String(150), nullable=False)
    description = db.Column(db.Text, nullable=False)
    location = db.Column(db.String(200), nullable=False)
    contact = db.Column(db.String(100), nullable=False)

    status = db.Column(
        db.String(20),
        nullable=False,
        default="active"
    )

    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id"),
        nullable=True
    )

    owner = db.relationship("User", backref="items")

    images = db.relationship(
        "ItemImage",
        backref="item",
        lazy=True,
        cascade="all, delete-orphan"
    )


class ItemImage(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    item_id = db.Column(
        db.Integer,
        db.ForeignKey("item.id"),
        nullable=False
    )
    filename = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


# HOME
@app.route("/")
def home():
    return jsonify({
        "success": True,
        "project": "FINDORA",
        "message": "Findora API is running!",
        "version": "6.0.0"
    })


# HEALTH CHECK
@app.route("/api/health")
def health():
    return jsonify({
        "status": "healthy",
        "application": "Findora",
        "features": [
            "Authentication",
            "Lost and Found Reports",
            "Image Uploads",
            "Report Management",
            "Smart Matching"
        ]
    })


# SIGN UP
@app.route("/api/auth/signup", methods=["POST"])
def signup():
    data = request.get_json(silent=True) or {}

    name = str(data.get("name", "")).strip()
    email = str(data.get("email", "")).strip().lower()
    password = str(data.get("password", ""))

    if not name or not email or not password:
        return jsonify({
            "success": False,
            "message": "Please fill in all fields."
        }), 400

    if len(name) > 100:
        return jsonify({
            "success": False,
            "message": "Name must be under 100 characters."
        }), 400

    if "@" not in email or len(email) > 150:
        return jsonify({
            "success": False,
            "message": "Please enter a valid email address."
        }), 400

    if len(password) < 8:
        return jsonify({
            "success": False,
            "message": "Password must contain at least 8 characters."
        }), 400

    if User.query.filter_by(email=email).first():
        return jsonify({
            "success": False,
            "message": "An account with this email already exists."
        }), 409

    hashed_password = bcrypt.generate_password_hash(
        password
    ).decode("utf-8")

    user = User(
        name=name,
        email=email,
        password=hashed_password
    )

    try:
        db.session.add(user)
        db.session.commit()
    except Exception:
        db.session.rollback()
        return jsonify({
            "success": False,
            "message": "Could not create your account. Please try again."
        }), 500

    session.clear()
    session["user_id"] = user.id

    return jsonify({
        "success": True,
        "message": "Account created successfully!",
        "user": {
            "id": user.id,
            "name": user.name,
            "email": user.email
        }
    }), 201


# LOGIN
@app.route("/api/auth/login", methods=["POST"])
def login():
    data = request.get_json(silent=True) or {}

    email = str(data.get("email", "")).strip().lower()
    password = str(data.get("password", ""))

    if not email or not password:
        return jsonify({
            "success": False,
            "message": "Please enter your email and password."
        }), 400

    user = User.query.filter_by(email=email).first()

    if not user or not bcrypt.check_password_hash(
        user.password, password
    ):
        return jsonify({
            "success": False,
            "message": "Incorrect email or password."
        }), 401

    session.clear()
    session["user_id"] = user.id

    return jsonify({
        "success": True,
        "message": "Login successful!",
        "user": {
            "id": user.id,
            "name": user.name,
            "email": user.email
        }
    })


# CHECK CURRENT LOGIN
@app.route("/api/auth/me", methods=["GET"])
def current_user():
    user = get_logged_in_user()

    if not user:
        session.clear()
        return jsonify({
            "success": False,
            "message": "You are not logged in."
        }), 401

    return jsonify({
        "success": True,
        "user": {
            "id": user.id,
            "name": user.name,
            "email": user.email
        }
    })


# LOGOUT
@app.route("/api/auth/logout", methods=["POST"])
def logout():
    session.clear()

    return jsonify({
        "success": True,
        "message": "Logged out successfully."
    })


# CREATE ITEM REPORT
@app.route("/api/items", methods=["POST"])
def create_item():
    user = get_logged_in_user()

    if not user:
        return jsonify({
            "success": False,
            "message": "Please log in before submitting a report."
        }), 401

    if request.is_json:
        data = request.get_json(silent=True) or {}
        uploaded_images = []
    else:
        data = request.form
        uploaded_images = [
            file for file in request.files.getlist("images")
            if file and file.filename
        ]

    required_fields = [
        "item_type", "title", "description", "location", "contact"
    ]

    for field in required_fields:
        value = data.get(field, "")

        if not isinstance(value, str) or not value.strip():
            return jsonify({
                "success": False,
                "message": f"{field} is required."
            }), 400

    item_type = data["item_type"].strip().lower()

    if item_type not in ["lost", "found"]:
        return jsonify({
            "success": False,
            "message": "Item type must be lost or found."
        }), 400

    if len(data["title"].strip()) > 150:
        return jsonify({
            "success": False,
            "message": "Title must be under 150 characters."
        }), 400

    if len(data["location"].strip()) > 200:
        return jsonify({
            "success": False,
            "message": "Location must be under 200 characters."
        }), 400

    if len(uploaded_images) > MAX_IMAGES:
        return jsonify({
            "success": False,
            "message": "You can upload a maximum of 3 images."
        }), 400

    for file in uploaded_images:
        if not allowed_file(file.filename):
            return jsonify({
                "success": False,
                "message": "Only JPG, JPEG, PNG and WEBP images are allowed."
            }), 400

        file.stream.seek(0, os.SEEK_END)
        file_size = file.stream.tell()
        file.stream.seek(0)

        if file_size > MAX_IMAGE_SIZE:
            return jsonify({
                "success": False,
                "message": "Each image must be smaller than 5 MB."
            }), 400

    item = Item(
        item_type=item_type,
        title=data["title"].strip(),
        description=data["description"].strip(),
        location=data["location"].strip(),
        contact=data["contact"].strip(),
        user_id=user.id,
        status="active"
    )

    saved_files = []

    try:
        db.session.add(item)
        db.session.flush()

        for file in uploaded_images:
            extension = file.filename.rsplit(".", 1)[1].lower()
            unique_filename = f"{uuid.uuid4().hex}.{extension}"

            file.save(os.path.join(UPLOAD_FOLDER, unique_filename))
            saved_files.append(unique_filename)

            db.session.add(ItemImage(
                item_id=item.id,
                filename=unique_filename
            ))

        db.session.commit()

    except Exception:
        db.session.rollback()

        for filename in saved_files:
            path = os.path.join(UPLOAD_FOLDER, filename)
            if os.path.exists(path):
                os.remove(path)

        return jsonify({
            "success": False,
            "message": "Could not save your report. Please try again."
        }), 500

    return jsonify({
        "success": True,
        "message": "Item reported successfully!",
        "item_id": item.id,
        "user_id": user.id,
        "status": item.status,
        "image_count": len(saved_files)
    }), 201


# GET ALL ITEMS
@app.route("/api/items", methods=["GET"])
def get_items():
    items = Item.query.order_by(Item.created_at.desc()).all()

    return jsonify({
        "success": True,
        "count": len(items),
        "items": [item_to_dict(item) for item in items]
    })


# GET REPORTS BELONGING TO CURRENT USER
@app.route("/api/my-items", methods=["GET"])
def get_my_items():
    user = get_logged_in_user()

    if not user:
        return jsonify({
            "success": False,
            "message": "Please log in to view your reports."
        }), 401

    items = Item.query.filter_by(
        user_id=user.id
    ).order_by(Item.created_at.desc()).all()

    return jsonify({
        "success": True,
        "count": len(items),
        "items": [item_to_dict(item) for item in items]
    })


# GET SMART MATCHES FOR A REPORT
@app.route("/api/items/<int:item_id>/matches", methods=["GET"])
def get_item_matches(item_id):
    user = get_logged_in_user()

    if not user:
        return jsonify({
            "success": False,
            "message": "Please log in to view possible matches."
        }), 401

    item = db.session.get(Item, item_id)

    if not item:
        return jsonify({
            "success": False,
            "message": "Report not found."
        }), 404

    if item.user_id != user.id:
        return jsonify({
            "success": False,
            "message": "You are not allowed to view matches for this report."
        }), 403

    if item.status != "active":
        return jsonify({
            "success": True,
            "message": "Resolved reports do not receive new matches.",
            "report_id": item.id,
            "count": 0,
            "matches": []
        })

    matches = find_matching_items(item)

    return jsonify({
        "success": True,
        "message": "Smart matching completed!",
        "report_id": item.id,
        "report_title": item.title,
        "count": len(matches),
        "matches": matches
    })


# EDIT AN ITEM REPORT
@app.route("/api/items/<int:item_id>", methods=["PUT"])
def update_item(item_id):
    user = get_logged_in_user()

    if not user:
        return jsonify({
            "success": False,
            "message": "Please log in to edit reports."
        }), 401

    item = db.session.get(Item, item_id)

    if not item:
        return jsonify({
            "success": False,
            "message": "Report not found."
        }), 404

    if item.user_id != user.id:
        return jsonify({
            "success": False,
            "message": "You are not allowed to edit this report."
        }), 403

    data = request.get_json(silent=True) or {}

    editable_fields = [
        "item_type", "title", "description", "location", "contact"
    ]

    for field in editable_fields:
        if field not in data:
            continue

        value = data[field]

        if not isinstance(value, str) or not value.strip():
            return jsonify({
                "success": False,
                "message": f"{field} cannot be empty."
            }), 400

        value = value.strip()

        if field == "item_type":
            value = value.lower()
            if value not in ["lost", "found"]:
                return jsonify({
                    "success": False,
                    "message": "Item type must be lost or found."
                }), 400

        if field == "title" and len(value) > 150:
            return jsonify({
                "success": False,
                "message": "Title must be under 150 characters."
            }), 400

        if field == "location" and len(value) > 200:
            return jsonify({
                "success": False,
                "message": "Location must be under 200 characters."
            }), 400

        setattr(item, field, value)

    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        return jsonify({
            "success": False,
            "message": "Could not update the report."
        }), 500

    return jsonify({
        "success": True,
        "message": "Report updated successfully!",
        "item": item_to_dict(item)
    })


# UPDATE REPORT STATUS
@app.route("/api/items/<int:item_id>/status", methods=["PATCH"])
def update_item_status(item_id):
    user = get_logged_in_user()

    if not user:
        return jsonify({
            "success": False,
            "message": "Please log in to update report status."
        }), 401

    item = db.session.get(Item, item_id)

    if not item:
        return jsonify({
            "success": False,
            "message": "Report not found."
        }), 404

    if item.user_id != user.id:
        return jsonify({
            "success": False,
            "message": "You are not allowed to update this report."
        }), 403

    data = request.get_json(silent=True) or {}
    status = str(data.get("status", "")).strip().lower()

    if status not in ["active", "resolved"]:
        return jsonify({
            "success": False,
            "message": "Status must be active or resolved."
        }), 400

    item.status = status

    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        return jsonify({
            "success": False,
            "message": "Could not update report status."
        }), 500

    return jsonify({
        "success": True,
        "message": (
            "Report marked as resolved!"
            if status == "resolved"
            else "Report marked as active!"
        ),
        "item": item_to_dict(item)
    })


# DELETE AN ITEM REPORT
@app.route("/api/items/<int:item_id>", methods=["DELETE"])
def delete_item(item_id):
    user = get_logged_in_user()

    if not user:
        return jsonify({
            "success": False,
            "message": "Please log in to delete reports."
        }), 401

    item = db.session.get(Item, item_id)

    if not item:
        return jsonify({
            "success": False,
            "message": "Report not found."
        }), 404

    if item.user_id != user.id:
        return jsonify({
            "success": False,
            "message": "You are not allowed to delete this report."
        }), 403

    filenames = [image.filename for image in item.images]

    try:
        db.session.delete(item)
        db.session.commit()
    except Exception:
        db.session.rollback()
        return jsonify({
            "success": False,
            "message": "Could not delete the report."
        }), 500

    for filename in filenames:
        path = os.path.join(UPLOAD_FOLDER, filename)
        if os.path.exists(path):
            try:
                os.remove(path)
            except OSError:
                app.logger.warning("Could not remove image: %s", filename)

    return jsonify({
        "success": True,
        "message": "Report deleted successfully!",
        "deleted_id": item_id
    })


# DISPLAY UPLOADED IMAGES
@app.route("/uploads/<path:filename>")
def get_uploaded_image(filename):
    return send_from_directory(UPLOAD_FOLDER, filename)


# HANDLE LARGE REQUESTS
@app.errorhandler(413)
def file_too_large(error):
    return jsonify({
        "success": False,
        "message": "Total upload size is too large."
    }), 413


# DATABASE INITIALIZATION AND SAFE COLUMN MIGRATION
with app.app_context():
    db.create_all()

    existing_columns = {
        column["name"]
        for column in inspect(db.engine).get_columns("item")
    }

    with db.engine.begin() as connection:
        if "user_id" not in existing_columns:
            connection.exec_driver_sql(
                "ALTER TABLE item ADD COLUMN user_id "
                "INTEGER REFERENCES user (id)"
            )

        if "status" not in existing_columns:
            connection.exec_driver_sql(
                "ALTER TABLE item ADD COLUMN status "
                "VARCHAR(20) NOT NULL DEFAULT 'active'"
            )


if __name__ == "__main__":
    app.run(debug=True, port=5000)
