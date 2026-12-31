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
    """إنشاء وتحديث قاعدة البيانات ومجلد المرفقات تلقائياً دون فقدان البيانات السابقة"""
    os.makedirs(UPLOAD_DIR, exist_ok=True)
    conn = get_connection()
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS patients (
            patient_id TEXT PRIMARY KEY,
            full_name TEXT NOT NULL,
            age INTEGER,
            blood_type TEXT,
            governorate TEXT DEFAULT '',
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

    # تحديث تلقائي آمن لقواعد البيانات القديمة
    patient_migrations = [
        ("photo_path", "TEXT DEFAULT ''"),
        ("id_card_path", "TEXT DEFAULT ''"),
        ("governorate", "TEXT DEFAULT ''"),
    ]
    for col, col_type in patient_migrations:
        try:
            cur.execute(f"ALTER TABLE patients ADD COLUMN {col} {col_type}")
        except sqlite3.OperationalError:
            pass

    cur.execute("""
        CREATE TABLE IF NOT EXISTS visits (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            patient_id TEXT NOT NULL,
            visit_date TEXT,
            facility TEXT,
            governorate TEXT DEFAULT '',
            doctor_name TEXT DEFAULT '',
            doctor_specialty TEXT DEFAULT '',
            scan_type TEXT,
            notes TEXT,
            file_path TEXT,
            hr INTEGER DEFAULT 0,
            spo2 INTEGER DEFAULT 0,
            temp REAL DEFAULT 0.0,
            bp_sys INTEGER DEFAULT 0,
            bp_dia INTEGER DEFAULT 0,
            risk_level TEXT DEFAULT '',
            FOREIGN KEY (patient_id) REFERENCES patients(patient_id)
        )
    """)

    visit_migrations = [
        ("governorate", "TEXT DEFAULT ''"),
        ("doctor_name", "TEXT DEFAULT ''"),
        ("doctor_specialty", "TEXT DEFAULT ''"),
        ("hr", "INTEGER DEFAULT 0"),
        ("spo2", "INTEGER DEFAULT 0"),
        ("temp", "REAL DEFAULT 0.0"),
        ("bp_sys", "INTEGER DEFAULT 0"),
        ("bp_dia", "INTEGER DEFAULT 0"),
        ("risk_level", "TEXT DEFAULT ''"),
    ]
    for col, col_type in visit_migrations:
        try:
            cur.execute(f"ALTER TABLE visits ADD COLUMN {col} {col_type}")
        except sqlite3.OperationalError:
            pass

    # سجل المراقبة وتتبع الأطباء (Audit Log)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS audit_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT,
            user_email TEXT DEFAULT '',
            section TEXT DEFAULT '',
            actor_name TEXT DEFAULT '',
            specialty TEXT DEFAULT '',
            facility TEXT DEFAULT '',
            governorate TEXT DEFAULT '',
            patient_id TEXT DEFAULT '',
            action TEXT DEFAULT ''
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
    patient_id = data.get("patient_id") or generate_patient_id()
    now = datetime.now().strftime("%Y-%m-%d %H:%M")

    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO patients (
            patient_id, full_name, age, blood_type, governorate, address, phone,
            emergency_name, emergency_phone, chronic_diseases,
            beneficial_meds, harmful_meds, photo_path, id_card_path, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        patient_id,
        data["full_name"],
        data["age"],
        data["blood_type"],
        data.get("governorate", ""),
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


def add_visit(patient_id, facility, governorate, doctor_name, doctor_specialty,
              scan_type, notes, file_path="", hr=0, spo2=0, temp=0.0,
              bp_sys=0, bp_dia=0, risk_level=""):
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO visits (
            patient_id, visit_date, facility, governorate, doctor_name,
            doctor_specialty, scan_type, notes, file_path,
            hr, spo2, temp, bp_sys, bp_dia, risk_level
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        patient_id, now, facility, governorate, doctor_name,
        doctor_specialty, scan_type, notes, file_path,
        hr, spo2, temp, bp_sys, bp_dia, risk_level
    ))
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


def get_all_visits():
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM visits ORDER BY id DESC")
    rows = cur.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_visit_stats(patient_id):
    visits = get_visits(patient_id)
    facilities = []
    doctors = []
    scans_count = 0

    for v in visits:
        fac = (v.get("facility") or "").strip()
        if fac and fac not in facilities:
            facilities.append(fac)
        doc = (v.get("doctor_name") or "").strip()
        if doc and doc not in doctors:
            doctors.append(doc)
        if v.get("file_path") or v.get("scan_type") in ("سونار", "أشعة", "تحاليل مختبرية"):
            scans_count += 1

    return {
        "total_visits": len(visits),
        "scans_count": scans_count,
        "facilities": facilities,
        "doctors": doctors
    }


def log_audit(user_email, section, actor_name="", specialty="", facility="",
              governorate="", patient_id="", action=""):
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO audit_log (
            timestamp, user_email, section, actor_name, specialty,
            facility, governorate, patient_id, action
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (now, user_email, section, actor_name, specialty, facility, governorate, patient_id, action))
    conn.commit()
    conn.close()


def get_audit_logs(limit=200):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM audit_log ORDER BY id DESC LIMIT ?", (limit,))
    rows = cur.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_facility_summary():
    """ملخص عدد الزيارات والمرضى لكل مستشفى ومحافظة"""
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT
            COALESCE(NULLIF(governorate, ''), 'غير محدد') AS gov,
            COALESCE(NULLIF(facility, ''), 'غير محدد') AS fac,
            COUNT(*) AS visits_count,
            COUNT(DISTINCT patient_id) AS patients_count,
            COUNT(DISTINCT NULLIF(doctor_name, '')) AS doctors_count
        FROM visits
        GROUP BY gov, fac
        ORDER BY visits_count DESC
    """)
    rows = cur.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_patient_doctor_access_count(patient_id):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT COUNT(DISTINCT actor_name) FROM audit_log
        WHERE patient_id = ? AND section = 'بوابة الطبيب' AND actor_name != ''
    """, (patient_id,))
    count = cur.fetchone()[0]
    conn.close()
    return count
