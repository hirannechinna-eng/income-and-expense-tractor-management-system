from flask import Flask, request, jsonify
from flask_cors import CORS
import sqlite3
import os

app = Flask(__name__)
CORS(app)

DB_NAME = "tractor.db"


def get_db():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn


def initialize_database():
    conn = get_db()

    conn.execute("""
        CREATE TABLE IF NOT EXISTS records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT NOT NULL,
            type TEXT NOT NULL,
            description TEXT NOT NULL,
            amount REAL NOT NULL
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS tractor (
            id INTEGER PRIMARY KEY,
            name TEXT,
            number TEXT,
            model TEXT,
            owner TEXT
        )
    """)

    conn.commit()
    conn.close()


@app.route("/")
def home():
    return jsonify({
        "message": "Tractor Management Backend is Running!"
    })


@app.route("/api/health", methods=["GET"])
def health():
    return jsonify({"status": "success", "message": "Backend connected"})


@app.route("/api/records", methods=["GET"])
def get_records():
    conn = get_db()
    rows = conn.execute(
        "SELECT * FROM records ORDER BY id DESC"
    ).fetchall()
    conn.close()

    return jsonify([dict(row) for row in rows])


@app.route("/api/records", methods=["POST"])
def add_record():
    data = request.get_json(silent=True) or {}

    date = data.get("date")
    record_type = data.get("type")
    description = data.get("description")
    amount = data.get("amount")

    if not all([date, record_type, description]) or amount is None:
        return jsonify({"error": "All fields are required"}), 400

    if record_type not in ["Income", "Expense"]:
        return jsonify({"error": "Invalid transaction type"}), 400

    try:
        amount = float(amount)
        if amount <= 0:
            raise ValueError()
    except (ValueError, TypeError):
        return jsonify({"error": "Enter a valid positive amount"}), 400

    conn = get_db()
    cursor = conn.execute("""
        INSERT INTO records (date, type, description, amount)
        VALUES (?, ?, ?, ?)
    """, (date, record_type, description, amount))

    conn.commit()
    record_id = cursor.lastrowid
    conn.close()

    return jsonify({
        "message": "Record saved successfully",
        "id": record_id
    }), 201


@app.route("/api/records/<int:record_id>", methods=["DELETE"])
def delete_record(record_id):
    conn = get_db()
    cursor = conn.execute(
        "DELETE FROM records WHERE id = ?", (record_id,)
    )
    conn.commit()
    conn.close()

    if cursor.rowcount == 0:
        return jsonify({"error": "Record not found"}), 404

    return jsonify({"message": "Record deleted successfully"})


@app.route("/api/tractor", methods=["GET"])
def get_tractor():
    conn = get_db()
    row = conn.execute(
        "SELECT * FROM tractor WHERE id = 1"
    ).fetchone()
    conn.close()

    return jsonify(dict(row) if row else {})


@app.route("/api/tractor", methods=["POST"])
def save_tractor():
    data = request.get_json(silent=True) or {}

    name = data.get("name")
    number = data.get("number")

    if not name or not number:
        return jsonify({
            "error": "Tractor name and registration number are required"
        }), 400

    conn = get_db()
    conn.execute("""
        INSERT OR REPLACE INTO tractor
        (id, name, number, model, owner)
        VALUES (1, ?, ?, ?, ?)
    """, (
        name,
        number,
        data.get("model", ""),
        data.get("owner", "")
    ))

    conn.commit()
    conn.close()

    return jsonify({"message": "Tractor details saved successfully"})


@app.route("/api/report", methods=["GET"])
def get_report():
    month = request.args.get("month")

    if not month:
        return jsonify({"error": "Month is required"}), 400

    conn = get_db()

    rows = conn.execute("""
        SELECT
            type,
            SUM(amount) AS total
        FROM records
        WHERE date LIKE ?
        GROUP BY type
    """, (month + "%",)).fetchall()

    conn.close()

    income = 0
    expense = 0

    for row in rows:
        if row["type"] == "Income":
            income = row["total"] or 0
        elif row["type"] == "Expense":
            expense = row["total"] or 0

    return jsonify({
        "month": month,
        "total_income": income,
        "total_expense": expense,
        "profit": income - expense
    })


initialize_database()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)
