import sqlite3
import os
from datetime import datetime

DB_NAME = "iq_med.db"
UPLOAD_DIR = "uploads"


def get_connection():
    conn = sqlite3.connect(DB_NAME, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """إنشاء أو تحديث قاعدة البيانات ومجلد المرفقات تلقائياً"""
    os.makedirs(UPLOAD_DIR, exist_ok=True)
    conn = get_connection()
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS patients (
            patient_id TEXT PRIMARY KEY,
            full_name TEXT NOT NULL,
            age INTEGER,
            blood_type TEXT,
            address TEXT,
            phone TEXT,
            emergency_name TEXT,
            emergency_phone TEXT,
            chronic_diseases TEXT,
            beneficial_meds TEXT,
            harmful_meds TEXT,
            photo_path TEXT DEFAULT '',
            id_card_path TEXT DEFAULT '',
            created_at TEXT
        )
    """)

    # تحديث تلقائي إذا كانت قاعدة البيانات من النسخة القديمة
    for col in ("photo_path", "id_card_path"):
        try:
            cur.execute(f"ALTER TABLE patients ADD COLUMN {col} TEXT DEFAULT ''")
        except sqlite3.OperationalError:
            pass

    cur.execute("""
        CREATE TABLE IF NOT EXISTS visits (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            patient_id TEXT NOT NULL,
            visit_date TEXT,
            facility TEXT,
            scan_type TEXT,
            notes TEXT,
            file_path TEXT,
            FOREIGN KEY (patient_id) REFERENCES patients(patient_id)
        )
    """)

    conn.commit()
    conn.close()


def generate_patient_id():
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM patients")
    count = cur.fetchone()[0]
    conn.close()
    return f"IQ-{1001 + count}"


def add_patient(data):
    patient_id = generate_patient_id()
    now = datetime.now().strftime("%Y-%m-%d %H:%M")

    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO patients (
            patient_id, full_name, age, blood_type, address, phone,
            emergency_name, emergency_phone, chronic_diseases,
            beneficial_meds, harmful_meds, photo_path, id_card_path, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        patient_id,
        data["full_name"],
        data["age"],
        data["blood_type"],
        data["address"],
        data["phone"],
        data["emergency_name"],
        data["emergency_phone"],
        data["chronic_diseases"],
        data["beneficial_meds"],
        data["harmful_meds"],
        data.get("photo_path", ""),
        data.get("id_card_path", ""),
        now
    ))
    conn.commit()
    conn.close()
    return patient_id


def update_patient_image(patient_id, field, file_path):
    """تحديث صورة المريض أو صورة الهوية لاحقاً"""
    if field not in ("photo_path", "id_card_path"):
        return
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(f"UPDATE patients SET {field} = ? WHERE patient_id = ?", (file_path, patient_id))
    conn.commit()
    conn.close()


def get_patient(patient_id):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM patients WHERE patient_id = ?", (patient_id,))
    row = cur.fetchone()
    conn.close()
    return dict(row) if row else None


def get_all_patients():
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM patients ORDER BY created_at DESC")
    rows = cur.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def append_medication(patient_id, field, new_text):
    if field not in ("beneficial_meds", "harmful_meds"):
        return
    patient = get_patient(patient_id)
    if not patient:
        return
    old_text = patient[field] or ""
    updated = f"{old_text}\n• {new_text}".strip() if old_text else f"• {new_text}"

    conn = get_connection()
    cur = conn.cursor()
    cur.execute(f"UPDATE patients SET {field} = ? WHERE patient_id = ?", (updated, patient_id))
    conn.commit()
    conn.close()


def add_visit(patient_id, facility, scan_type, notes, file_path=""):
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO visits (patient_id, visit_date, facility, scan_type, notes, file_path)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (patient_id, now, facility, scan_type, notes, file_path))
    conn.commit()
    conn.close()


def get_visits(patient_id):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "SELECT * FROM visits WHERE patient_id = ? ORDER BY id DESC",
        (patient_id,)
    )
    rows = cur.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_visit_stats(patient_id):
    """إحصائيات الزيارات وأسماء العيادات والمستشفيات والأشعة/السونار"""
    visits = get_visits(patient_id)
    facilities = []
    scans_count = 0

    for v in visits:
        fac = (v.get("facility") or "").strip()
        if fac and fac not in facilities:
            facilities.append(fac)
        if v.get("file_path") or v.get("scan_type") in ("سونار", "أشعة", "تحاليل مختبرية"):
            scans_count += 1

    return {
        "total_visits": len(visits),
        "scans_count": scans_count,
        "facilities": facilities
    }