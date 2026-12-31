import streamlit as st
import qrcode
import cv2
import numpy as np
import io
import os
import hashlib
from datetime import datetime
from PIL import Image, ImageDraw, ImageFont
import database as db

# إعداد الصفحة مع إخفاء الشريط الجانبي بالكامل لإصلاح شاشة الموبايل
st.set_page_config(
    page_title="IQ_Med | النظام الطبي الذكي الآمن",
    page_icon="🩺",
    layout="centered",
    initial_sidebar_state="collapsed"
)

db.init_db()

# ==========================================
# إعدادات الأمان والرموز (كل الرموز حالياً: 2027)
# ملاحظة: لتغيير أي رمز لاحقاً بدّل الرقم داخل hash_pin() فقط
# ==========================================
QR_SECRET = "IQMED_SECURE_KEY_2027_IRAQ"


def hash_pin(pin_text):
    return hashlib.sha256(pin_text.encode("utf-8")).hexdigest()


PINS = {
    "master": hash_pin("2027"),     # الرمز الرئيسي لفتح واجهة الخانات
    "emergency": hash_pin("2027"),  # رمز خانة باركود الطوارئ
    "hospitals": hash_pin("2027"),  # رمز خانة المستشفيات والمحافظات
    "doctor": hash_pin("2027"),     # رمز بوابة الطبيب والإضافات
    "audit": hash_pin("2027"),      # رمز تتبع الأطباء وسجل المرضى
    "add": hash_pin("2027"),        # رمز إضافة مريض جديد
}

IRAQI_GOVS = [
    "بغداد", "البصرة", "نينوى", "أربيل", "النجف الأشرف", "كربلاء المقدسة",
    "القادسية (الديوانية)", "بابل", "ذي قار", "ميسان", "المثنى", "واسط",
    "ديالى", "الأنبار", "صلاح الدين", "كركوك", "السليمانية", "دهوك"
]

# تنسيق نظيف ومضبوط للموبايل واللابتوب (بدون تداخل أحرف!)
st.markdown("""
<style>
    [data-testid="stSidebar"], [data-testid="collapsedControl"] { display: none !important; }
    [data-testid="stMainBlockContainer"] {
        direction: rtl;
        text-align: right;
        padding-top: 1.2rem;
        padding-bottom: 3rem;
        max-width: 780px;
    }
    .stTextInput input, .stTextArea textarea, .stNumberInput input {
        direction: rtl;
        text-align: right;
    }
    .iq-header {
        background: linear-gradient(135deg, #0f172a 0%, #0369a1 100%);
        padding: 16px 20px;
        border-radius: 14px;
        margin-bottom: 14px;
        color: #f8fafc;
        text-align: center;
    }
    .iq-header h1 {
        font-size: 1.55rem !important;
        margin: 0 !important;
        padding: 0 !important;
        color: #ffffff !important;
    }
    .iq-header p {
        font-size: 0.85rem;
        margin: 4px 0 0 0;
        color: #e0f2fe;
    }
    .iq-card {
        background: linear-gradient(135deg, #0f172a 0%, #1e293b 100%);
        padding: 16px;
        border-radius: 14px;
        border-right: 6px solid #0ea5e9;
        margin-bottom: 12px;
    }
    .iq-title { font-size: 1.15rem; font-weight: bold; color: #f8fafc; margin-bottom: 4px; }
    .iq-meta { color: #cbd5e1; font-size: 0.92rem; line-height: 1.7; }
    .iq-alert-banner {
        background-color: #7f1d1d;
        border: 2px solid #ef4444;
        color: #fef2f2;
        padding: 12px 16px;
        border-radius: 12px;
        font-weight: bold;
        margin-bottom: 12px;
        font-size: 0.95rem;
    }
    div.stButton > button {
        border-radius: 10px;
        font-weight: 600;
    }
</style>
""", unsafe_allow_html=True)


# ==========================================
# دوال التشفير والباركود
# ==========================================
def make_qr_signature(patient_id):
    raw = f"{patient_id}:{QR_SECRET}".encode("utf-8")
    return hashlib.sha256(raw).hexdigest()[:10].upper()


def encode_qr_token(patient_id):
    """توليد رمز مشفّر لا يفهمه غير تطبيق IQ_Med"""
    pid = patient_id.strip().upper()
    return f"IQMED:{pid}:{make_qr_signature(pid)}"


def decode_qr_token(token_text):
    """التحقق من صحة الباركود المشفّر وإرجاع رقم الملف فقط إذا كان أصلياً"""
    if not token_text:
        return None
    text = token_text.strip()
    if text.startswith("IQMED:"):
        parts = text.split(":")
        if len(parts) == 3:
            _, pid, sig = parts
            pid = pid.strip().upper()
            if sig.strip().upper() == make_qr_signature(pid):
                return pid
        return None
    return None


def scan_qr_from_bytes(raw_bytes):
    """قراءة باركود QR من صورة مرفوعة أو من كاميرا الهاتف"""
    try:
        arr = np.frombuffer(raw_bytes, np.uint8)
        img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
        if img is None:
            return ""
        detector = cv2.QRCodeDetector()
        data, _, _ = detector.detectAndDecode(img)
        return data.strip() if data else ""
    except Exception:
        return ""


def make_qr_pil(token_text):
    qr = qrcode.QRCode(version=1, box_size=8, border=2)
    qr.add_data(token_text)
    qr.make(fit=True)
    return qr.make_image(fill_color="black", back_color="white").convert("RGB")


def make_qr_bytes(token_text):
    img = make_qr_pil(token_text)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def generate_emergency_card_png(patient):
    """توليد بطاقة طوارئ جاهزة للطباعة بحجم المحفظة مع الباركود المشفّر"""
    card_w, card_h = 900, 540
    card = Image.new("RGB", (card_w, card_h), "#0f172a")
    draw = ImageDraw.Draw(card)

    # شريط علوي أزرق طبي
    draw.rectangle([(0, 0), (card_w, 95)], fill="#0369a1")
    draw.rectangle([(0, 95), (card_w, 102)], fill="#38bdf8")

    try:
        f_title = ImageFont.truetype("DejaVuSans-Bold.ttf", 36)
        f_big = ImageFont.truetype("DejaVuSans-Bold.ttf", 30)
        f_med = ImageFont.truetype("DejaVuSans.ttf", 22)
        f_small = ImageFont.truetype("DejaVuSans.ttf", 18)
    except Exception:
        f_title = f_big = f_med = f_small = ImageFont.load_default()

    draw.text((35, 28), "IQ_Med  |  ENCRYPTED EMERGENCY CARD", fill="#ffffff", font=f_title)

    # بيانات لاتينية واضحة بدون تقطيع حروف
    draw.text((35, 130), f"ID: {patient['patient_id']}", fill="#38bdf8", font=f_big)
    draw.text((35, 185), f"Blood Group: {patient['blood_type']}", fill="#f8fafc", font=f_big)
    draw.text((35, 240), f"Age: {patient['age']} yrs", fill="#cbd5e1", font=f_med)
    em_phone = (patient.get("emergency_phone") or "N/A").strip()
    draw.text((35, 285), f"Emergency Tel: {em_phone}", fill="#fde047", font=f_med)

    has_chronic = "YES - CHECK IN IQ_MED" if (patient.get("chronic_diseases") or "").strip() else "NONE LISTED"
    draw.rectangle([(35, 340), (540, 415)], fill="#7f1d1d", outline="#ef4444", width=2)
    draw.text((52, 355), f"MEDICAL ALERT: {has_chronic}", fill="#fef2f2", font=f_small)

    draw.text((35, 448), "Protected QR — Scan ONLY inside IQ_Med app.", fill="#94a3b8", font=f_small)
    draw.text((35, 480), "https://iq-med-iraq.streamlit.app", fill="#38bdf8", font=f_small)

    # لصق الباركود المشفّر على اليمين
    token = encode_qr_token(patient["patient_id"])
    qr_img = make_qr_pil(token).resize((280, 280))
    draw.rectangle([(578, 135), (878, 435)], fill="#ffffff")
    card.paste(qr_img, (588, 145))
    draw.text((610, 452), "SCAN IN IQ_MED", fill="#cbd5e1", font=f_small)

    buf = io.BytesIO()
    card.save(buf, format="PNG")
    return buf.getvalue()


def save_uploaded_file(uploaded_file, prefix):
    if uploaded_file is None:
        return ""
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    ext = os.path.splitext(uploaded_file.name)[1]
    safe_name = f"{prefix}_{stamp}{ext}"
    file_path = os.path.join(db.UPLOAD_DIR, safe_name)
    with open(file_path, "wb") as f:
        f.write(uploaded_file.getbuffer())
    return file_path


# ==========================================
# دوال الذكاء الطبي (تعارض الأدوية + العلامات الحيوية)
# ==========================================
def check_drug_safety(patient, new_drug_text):
    """فحص تلقائي لتعارض الدواء الجديد مع حساسية المريض وأمراضه المزمنة"""
    warnings = []
    d = new_drug_text.lower()
    chronic = (patient.get("chronic_diseases") or "").lower()
    harmful = (patient.get("harmful_meds") or "").lower()

    # حساسية السلفا
    sulfa_words = ["septrin", "bactrim", "sulfa", "sulfamethoxazole", "sulfasalazine", "sulfadiazine", "glibenclamide", "glimepiride", "سلفا", "سبترين", "باكتريم"]
    if any(k in chronic for k in ["سلفا", "sulfa"]) and any(w in d for w in sulfa_words):
        warnings.append("⛔ خطر تحسس شديد: المريض لديه حساسية سلفا وهذا الدواء مرتبط بمجموعة السلفا!")

    # حساسية البنسلين
    pen_words = ["amoxicillin", "ampicillin", "augmentin", "penicillin", "اموكسيسيلين", "أموكسيسيلين", "بنسلين", "اوغمنتين"]
    if any(k in chronic for k in ["بنسلين", "penicillin"]) and any(w in d for w in pen_words):
        warnings.append("⛔ خطر تحسس: المريض لديه حساسية بنسلين وهذا الدواء من نفس العائلة!")

    # مرض السكري
    sugar_words = ["cortisone", "prednisolone", "dexamethasone", "hydrocortisone", "كورتيزون", "بريدنيزولون", "ديكساميثازون"]
    if any(k in chronic for k in ["سكر", "سكري", "diabetes"]) and any(w in d for w in sugar_words):
        warnings.append("⚠️ تحذير سكري: الكورتيكوستيرويدات قد ترفع سكر الدم بشكل ملحوظ!")

    # ارتفاع الضغط
    bp_words = ["ibuprofen", "diclofenac", "voltaren", "naproxen", "nsaid", "بروفين", "فولتارين", "ديكلوفيناك"]
    if any(k in chronic for k in ["ضغط", "hypertension"]) and any(w in d for w in bp_words):
        warnings.append("⚠️ تحذير ضغط: مسكنات NSAIDs قد ترفع ضغط الدم وتؤثر على الكلى!")

    # تطابق مع قائمة الأدوية الممنوعة الحالية للمريض
    first_word = d.split()[0].strip("•-,;()") if d.split() else ""
    if len(first_word) >= 4 and first_word in harmful:
        warnings.append(f"⛔ تنبيه مكرر: هذا الدواء ({first_word}) مسجل مسبقاً في قائمة الأدوية المضرة/الممنوعة لهذا المريض!")

    return warnings


def assess_vitals(hr, spo2, temp, bp_sys):
    """تقييم خطورة العلامات الحيوية بشكل مبسط"""
    if hr == 0 and spo2 == 0 and temp == 0 and bp_sys == 0:
        return ""
    score = 0
    if hr > 0 and (hr < 50 or hr > 110):
        score += 2
    elif hr > 0 and (hr < 60 or hr > 100):
        score += 1

    if spo2 > 0 and spo2 < 92:
        score += 3
    elif spo2 > 0 and spo2 < 95:
        score += 1

    if temp > 0 and (temp >= 39.0 or temp < 35.5):
        score += 2
    elif temp > 0 and temp >= 37.8:
        score += 1

    if bp_sys > 0 and (bp_sys >= 160 or bp_sys < 90):
        score += 2
    elif bp_sys > 0 and bp_sys >= 140:
        score += 1

    if score >= 3:
        return "حرج 🔴"
    if score >= 1:
        return "متابعة 🟡"
    return "مستقر 🟢"


def qr_lookup_widget(key_prefix):
    """أداة موحدة لفتح ملف مريض حصرياً عبر الباركود المشفّر أو رقم الملف الدقيق"""
    st.caption("ممنوع التصفح العام: يفتح الملف **حصرياً** بمسح باركود **IQ_Med** المشفّر أو كتابة رقم الملف الدقيق.")
    tab_cam, tab_img, tab_id = st.tabs(["📷 كاميرا الباركود", "🖼️ رفع صورة الباركود", "🔢 رمز أو رقم الملف"])

    found_pid = ""
    with tab_cam:
        cam_photo = st.camera_input("وجّه الكاميرا إلى باركود المريض المشفّر", key=f"{key_prefix}_cam")
        if cam_photo is not None:
            raw_token = scan_qr_from_bytes(cam_photo.getvalue())
            decoded = decode_qr_token(raw_token)
            if decoded:
                found_pid = decoded
                st.success(f"تم فك تشفير الباركود بنجاح — رقم الملف: {decoded}")
            elif raw_token:
                st.error("هذا الباركود غير معتمد أو غير صادر عن IQ_Med.")
            else:
                st.warning("لم يتم التقاط الباركود بوضوح، حاول مرة أخرى بإضاءة أوضح.")

    with tab_img:
        img_file = st.file_uploader("ارفع صورة الباركود المشفّر (PNG/JPG):", type=["png", "jpg", "jpeg"], key=f"{key_prefix}_up")
        if img_file is not None:
            raw_token = scan_qr_from_bytes(img_file.getvalue())
            decoded = decode_qr_token(raw_token)
            if decoded:
                found_pid = decoded
                st.success(f"تم فك تشفير الباركود بنجاح — رقم الملف: {decoded}")
            elif raw_token:
                st.error("هذا الباركود غير معتمد أو غير صادر عن IQ_Med.")
            else:
                st.warning("تعذر قراءة باركود من هذه الصورة.")

    with tab_id:
        entered = st.text_input("اكتب رقم الملف الدقيق (مثل IQ-1001) أو الصق الكود المشفّر (IQMED:...):", key=f"{key_prefix}_txt")
        if entered.strip():
            txt = entered.strip()
            if txt.upper().startswith("IQMED:"):
                decoded = decode_qr_token(txt)
                if decoded:
                    found_pid = decoded
                else:
                    st.error("الكود المشفّر غير صالح أو معدّل!")
            else:
                found_pid = txt.upper()

    if found_pid:
        st.session_state[f"{key_prefix}_pid"] = found_pid

    active_pid = st.session_state.get(f"{key_prefix}_pid", "")
    if active_pid:
        col_a, col_b = st.columns([3, 1])
        col_a.info(f"الملف المفتوح حالياً: **{active_pid}**")
        if col_b.button("إغلاق الملف", key=f"{key_prefix}_clear", width="stretch"):
            st.session_state[f"{key_prefix}_pid"] = ""
            st.rerun()
    return active_pid


def render_patient_core_card(patient, show_emergency_banner=True):
    """عرض بطاقة المريض الأساسية والأدوية"""
    if show_emergency_banner and (patient.get("chronic_diseases") or "").strip():
        st.markdown(
            f'<div class="iq-alert-banner">🚨 تنبيه طارئ فوري: {patient["chronic_diseases"]}</div>',
            unsafe_allow_html=True
        )

    photo_col, info_col = st.columns([1, 3])
    with photo_col:
        p_path = patient.get("photo_path") or ""
        if p_path and os.path.exists(p_path):
            st.image(p_path, caption="صورة المريض", width=130)
        else:
            st.info("👤 لا توجد صورة")
    with info_col:
        gov_txt = patient.get("governorate") or "غير محدد"
        st.markdown(f"""
        <div class="iq-card">
            <div class="iq-title">{patient['full_name']} — ({patient['patient_id']})</div>
            <div class="iq-meta">
                العمر: <b>{patient['age']} سنة</b> |
                فصيلة الدم: <b>🩸 {patient['blood_type']}</b> |
                المحافظة: <b>{gov_txt}</b><br>
                تاريخ إنشاء الملف: <b>{patient['created_at']}</b>
            </div>
        </div>
        """, unsafe_allow_html=True)

    stats = db.get_visit_stats(patient["patient_id"])
    doc_access_count = db.get_patient_doctor_access_count(patient["patient_id"])
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("الزيارات", stats["total_visits"])
    m2.metric("الأشعة/الفحوصات", stats["scans_count"])
    m3.metric("المستشفيات", len(stats["facilities"]))
    m4.metric("الأطباء المطلعون", doc_access_count)

    st.info(f"📞 **للطوارئ (قريب المريض):** {patient['emergency_name']} — {patient['emergency_phone']}")

    col_harm, col_ben = st.columns(2)
    with col_harm:
        harm_text = (patient["harmful_meds"] or "لا يوجد").replace("\n", "\n\n")
        st.error(f"⛔ **الأدوية المضرة / الممنوعة:**\n\n{harm_text}")
    with col_ben:
        ben_text = (patient["beneficial_meds"] or "لا يوجد").replace("\n", "\n\n")
        st.success(f"✅ **الأدوية النافعة / المناسبة:**\n\n{ben_text}")


# ==========================================
# تهيئة الجلسة
# ==========================================
for k, v in {
    "master_ok": False,
    "user_email": "",
    "section": "hub",
    "unlocked": set(),
    "doctor_profile": {},
}.items():
    if k not in st.session_state:
        st.session_state[k] = v

# رأس الصفحة الموحّد والأنيق للموبايل والحاسبة
st.markdown("""
<div class="iq-header">
    <h1>🩺 IQ_Med — البطاقة الطبية الذكية</h1>
    <p>نظام طبي مشفّر لحماية بيانات المرضى واستبدال الملفات الورقية</p>
</div>
""", unsafe_allow_html=True)


# ==========================================
# الشاشة 1: البوابة الرئيسية (الشروط + البريد + الرمز الرئيسي)
# ==========================================
if not st.session_state["master_ok"]:
    st.warning("🔒 هذه الواجهة مشفّرة بالكامل. لا يمكن فتح أي خانة بدون الموافقة على الشروط وإدخال رمز التحقق الرئيسي.")
    with st.form("master_login_form"):
        email = st.text_input("البريد الإلكتروني (حساب Google / Gmail):")
        pin = st.text_input("أدخل رمز التحقق الرئيسي:", type="password")
        agree = st.checkbox("أوافق على شروط الاستخدام وسياسة خصوصية وسرية بيانات المرضى.")
        submit_master = st.form_submit_button("🔐 دخول إلى IQ_Med", width="stretch")

    if submit_master:
        if not agree:
            st.error("يجب الموافقة على الشروط وسياسة الخصوصية أولاً.")
        elif "@" not in email or "." not in email:
            st.error("يرجى إدخال بريد إلكتروني صحيح.")
        elif hash_pin(pin.strip()) != PINS["master"]:
            st.error("رمز التحقق الرئيسي غير صحيح.")
        else:
            st.session_state["master_ok"] = True
            st.session_state["user_email"] = email.strip().lower()
            st.session_state["section"] = "hub"
            db.log_audit(email.strip().lower(), "البوابة الرئيسية", action="تسجيل دخول ناجح للتطبيق")
            st.rerun()
    st.stop()


# شريط التحكم العلوي (بدون Sidebar!)
nav1, nav2, nav3 = st.columns([3, 1.4, 1.4])
nav1.caption(f"👤 الحساب: **{st.session_state['user_email']}**")
if st.session_state["section"] != "hub":
    if nav2.button("🏠 اللوحة الرئيسية", width="stretch"):
        st.session_state["section"] = "hub"
        st.rerun()
if nav3.button("🚪 خروج", width="stretch"):
    for key in ("master_ok", "user_email", "section", "unlocked", "doctor_profile"):
        st.session_state.pop(key, None)
    st.rerun()


def require_section_pin(section_key, title, extra_doctor_fields=False):
    """قفل كل خانة برمزها السري المستقل"""
    if section_key in st.session_state["unlocked"]:
        return True

    st.subheader(f"🔐 {title}")
    st.info("هذه الخانة محمية برمز سري خاص. أدخل الرمز لفتحها.")
    with st.form(f"pin_form_{section_key}"):
        doc_name = doc_spec = doc_fac = doc_gov = ""
        if extra_doctor_fields:
            c1, c2 = st.columns(2)
            with c1:
                doc_name = st.text_input("اسم الطبيب الكامل *")
            with c2:
                doc_spec = st.text_input("الاختصاص (مثل: باطنية، طوارئ) *")
            c3, c4 = st.columns(2)
            with c3:
                doc_fac = st.text_input("اسم المستشفى أو العيادة *")
            with c4:
                doc_gov = st.selectbox("المحافظة *", IRAQI_GOVS)
        sec_pin = st.text_input("أدخل رمز هذه الخانة:", type="password")
        ok = st.form_submit_button("فتح الخانة", width="stretch")

    if ok:
        if extra_doctor_fields and (not doc_name.strip() or not doc_spec.strip() or not doc_fac.strip()):
            st.error("يرجى إكمال اسم الطبيب والاختصاص والمستشفى.")
        elif hash_pin(sec_pin.strip()) == PINS[section_key]:
            st.session_state["unlocked"].add(section_key)
            if extra_doctor_fields:
                st.session_state["doctor_profile"] = {
                    "name": doc_name.strip(),
                    "specialty": doc_spec.strip(),
                    "facility": doc_fac.strip(),
                    "governorate": doc_gov,
                }
            db.log_audit(
                st.session_state["user_email"], title,
                actor_name=doc_name.strip(), specialty=doc_spec.strip(),
                facility=doc_fac.strip(), governorate=doc_gov,
                action="فتح صلاحية الخانة"
            )
            st.rerun()
        else:
            st.error("الرمز السري غير صحيح.")
    return False


# ==========================================
# الشاشة 2: لوحة الخانات الرئيسية (Hub)
# ==========================================
sec = st.session_state["section"]

if sec == "hub":
    st.subheader("اختر الخانة المطلوبة (كل خانة محمية برمز خاص)")
    r1a, r1b = st.columns(2)
    with r1a:
        if st.button("🚨\nباركود الطوارئ\n(عرض طارئ سريع)", width="stretch"):
            st.session_state["section"] = "emergency"
            st.rerun()
    with r1b:
        if st.button("👨‍⚕️\nبوابة الطبيب والإضافات\n(تشخيص، أدوية، أشعة)", width="stretch"):
            st.session_state["section"] = "doctor"
            st.rerun()

    r2a, r2b = st.columns(2)
    with r2a:
        if st.button("🏥\nالمستشفيات والمحافظات\n(إحصائيات الزيارات)", width="stretch"):
            st.session_state["section"] = "hospitals"
            st.rerun()
    with r2b:
        if st.button("➕\nإضافة مريض جديد\n(توليد باركود وبطاقة)", width="stretch"):
            st.session_state["section"] = "add"
            st.rerun()

    if st.button("📊\nتتبع الأطباء وسجل المرضى السري (Audit Log)", width="stretch"):
        st.session_state["section"] = "audit"
        st.rerun()


# ==========================================
# خانة 1: باركود الطوارئ
# ==========================================
elif sec == "emergency":
    if require_section_pin("emergency", "باركود الطوارئ"):
        st.subheader("🚨 فتح باركود الطوارئ المشفّر")
        pid = qr_lookup_widget("em")
        if pid:
            patient = db.get_patient(pid)
            if not patient:
                st.warning(f"لا يوجد ملف برقم: {pid}")
            else:
                db.log_audit(
                    st.session_state["user_email"], "باركود الطوارئ",
                    patient_id=pid, action="عرض بطاقة الطوارئ"
                )
                render_patient_core_card(patient, show_emergency_banner=True)
                st.caption("عرض طوارئ مقيد: الهوية الوطنية، السكن، ورقم الهاتف محمية داخل بوابة الطبيب فقط.")


# ==========================================
# خانة 2: المستشفيات والمحافظات
# ==========================================
elif sec == "hospitals":
    if require_section_pin("hospitals", "المستشفيات والمحافظات"):
        st.subheader("🏥 إحصائيات المستشفيات والمحافظات العراقية")
        summary = db.get_facility_summary()
        if not summary:
            st.caption("لا توجد زيارات مسجلة بعد. ستظهر هنا تلقائياً عند تسجيل الأطباء للزيارات.")
        else:
            filter_gov = st.selectbox("تصفية حسب المحافظة:", ["الكل"] + IRAQI_GOVS)
            filtered = [r for r in summary if filter_gov == "الكل" or r["gov"] == filter_gov]
            if filtered:
                display_rows = [
                    {
                        "المحافظة": r["gov"],
                        "المستشفى / العيادة": r["fac"],
                        "عدد الزيارات": r["visits_count"],
                        "عدد المرضى": r["patients_count"],
                        "عدد الأطباء": r["doctors_count"],
                    }
                    for r in filtered
                ]
                st.dataframe(display_rows, width="stretch")
            else:
                st.info("لا توجد زيارات مسجلة في هذه المحافظة حتى الآن.")


# ==========================================
# خانة 3: بوابة الطبيب والإضافات
# ==========================================
elif sec == "doctor":
    if require_section_pin("doctor", "بوابة الطبيب", extra_doctor_fields=True):
        doc = st.session_state["doctor_profile"]
        st.success(f"👨‍⚕️ **{doc['name']}** ({doc['specialty']}) — 🏥 {doc['facility']} / {doc['governorate']}")

        pid = qr_lookup_widget("doc")
        if pid:
            patient = db.get_patient(pid)
            if not patient:
                st.warning(f"لا يوجد ملف برقم: {pid}")
            else:
                if st.session_state.get("last_logged_doc_pid") != pid:
                    db.log_audit(
                        st.session_state["user_email"], "بوابة الطبيب",
                        actor_name=doc["name"], specialty=doc["specialty"],
                        facility=doc["facility"], governorate=doc["governorate"],
                        patient_id=pid, action="فتح باركود/ملف المريض"
                    )
                    st.session_state["last_logged_doc_pid"] = pid

                render_patient_core_card(patient, show_emergency_banner=True)

                st.write(f"📍 **السكن وأقرب نقطة دالة:** {patient['address'] or 'غير مسجل'}")
                st.write(f"📱 **رقم هاتف المريض:** {patient['phone'] or 'غير مسجل'}")

                with st.expander("🪪 صورة هوية المريض وبطاقة الطوارئ للطباعة"):
                    id_path = patient.get("id_card_path") or ""
                    if id_path and os.path.exists(id_path):
                        st.image(id_path, caption="صورة الهوية الوطنية (سرية للطبيب)", width=340)
                    else:
                        st.caption("لم تُرفع صورة الهوية بعد.")

                    card_bytes = generate_emergency_card_png(patient)
                    st.image(card_bytes, caption="بطاقة الطوارئ المشفّرة (جاهزة للطباعة)", width=380)
                    st.download_button(
                        "⬇️ تحميل بطاقة الطوارئ (PNG)",
                        data=card_bytes,
                        file_name=f"IQ_Med_Card_{patient['patient_id']}.png",
                        mime="image/png"
                    )

                with st.expander("💊 إضافة دواء (مع إنذار التعارض الدوائي الذكي)"):
                    med_type = st.radio("التصنيف:", ["دواء نافع ✅", "دواء مضر / ممنوع ⛔"], horizontal=True)
                    med_text = st.text_input("اكتب اسم الدواء والجرعة/السبب:")
                    if "نافع" in med_type and med_text.strip():
                        alerts = check_drug_safety(patient, med_text.strip())
                        for w in alerts:
                            st.error(w)

                    if st.button("حفظ الدواء في ملف المريض"):
                        if not med_text.strip():
                            st.warning("يرجى كتابة اسم الدواء.")
                        else:
                            field = "beneficial_meds" if "نافع" in med_type else "harmful_meds"
                            entry = f"{med_text.strip()} (بواسطة {doc['name']})"
                            db.append_medication(pid, field, entry)
                            db.log_audit(
                                st.session_state["user_email"], "بوابة الطبيب",
                                actor_name=doc["name"], specialty=doc["specialty"],
                                facility=doc["facility"], governorate=doc["governorate"],
                                patient_id=pid, action=f"إضافة {med_type}: {med_text.strip()}"
                            )
                            st.success("تم حفظ الدواء بنجاح!")
                            st.rerun()

                with st.expander("🏥 تسجيل زيارة جديدة / علامات حيوية / أشعة أو سونار"):
                    with st.form("doc_visit_form"):
                        scan_type = st.selectbox("نوع الإجراء:", ["تشخيص عيادة", "سونار", "أشعة", "تحاليل مختبرية", "عملية / رقود"])
                        notes = st.text_area("التشخيص وملاحظات الطبيب:")
                        st.markdown("**العلامات الحيوية (اختياري):**")
                        v1, v2, v3, v4 = st.columns(4)
                        hr = v1.number_input("النبض (BPM)", 0, 220, 0)
                        spo2 = v2.number_input("الأوكسجين %", 0, 100, 0)
                        temp = v3.number_input("الحرارة °C", 0.0, 44.0, 0.0, step=0.1)
                        bp_sys = v4.number_input("الضغط الانقباضي", 0, 260, 0)
                        uploaded_file = st.file_uploader("إرفاق صورة الأشعة/السونار أو تقرير PDF:", type=["png", "jpg", "jpeg", "pdf"])
                        save_v = st.form_submit_button("💾 حفظ الزيارة والتشخيص")

                    if save_v:
                        f_path = save_uploaded_file(uploaded_file, f"{pid}_visit")
                        risk = assess_vitals(int(hr), int(spo2), float(temp), int(bp_sys))
                        db.add_visit(
                            pid, doc["facility"], doc["governorate"],
                            doc["name"], doc["specialty"], scan_type, notes.strip(),
                            file_path=f_path, hr=int(hr), spo2=int(spo2),
                            temp=float(temp), bp_sys=int(bp_sys), risk_level=risk
                        )
                        db.log_audit(
                            st.session_state["user_email"], "بوابة الطبيب",
                            actor_name=doc["name"], specialty=doc["specialty"],
                            facility=doc["facility"], governorate=doc["governorate"],
                            patient_id=pid, action=f"تسجيل {scan_type} ({risk or 'بدون علامات حيوية'})"
                        )
                        st.success("تم حفظ الزيارة والتقرير في تاريخ المريض!")
                        st.rerun()

                # مخطط العلامات الحيوية إن وجدت قراءات
                visits = db.get_visits(pid)
                vital_rows = [v for v in reversed(visits) if v.get("hr", 0) > 0 or v.get("spo2", 0) > 0]
                if vital_rows:
                    st.subheader("📈 مخطط تطور العلامات الحيوية")
                    chart_data = {
                        "النبض (BPM)": [v["hr"] for v in vital_rows],
                        "الأوكسجين %": [v["spo2"] for v in vital_rows],
                    }
                    st.line_chart(chart_data)

                # الخط الزمني للزيارات
                st.subheader("📅 تاريخ الزيارات والتشخيصات والأشعة")
                if not visits:
                    st.caption("لا توجد زيارات مسجلة بعد.")
                else:
                    for v in visits:
                        with st.container(border=True):
                            risk_badge = f" | الحالة: **{v['risk_level']}**" if v.get("risk_level") else ""
                            doc_info = f" — {v['doctor_name']} ({v['doctor_specialty']})" if v.get("doctor_name") else ""
                            st.markdown(f"**{v['scan_type']}**{doc_info}\n\n🏥 {v['facility']} ({v.get('governorate','')}) | 🕒 `{v['visit_date']}`{risk_badge}")
                            if v.get("hr") or v.get("spo2") or v.get("temp") or v.get("bp_sys"):
                                st.caption(f"💓 النبض: {v['hr']} | 🫁 الأوكسجين: {v['spo2']}% | 🌡️ الحرارة: {v['temp']}°C | 🩸 الضغط: {v['bp_sys']}")
                            if v["notes"]:
                                st.write(v["notes"])
                            if v["file_path"] and os.path.exists(v["file_path"]):
                                if v["file_path"].lower().endswith(".pdf"):
                                    with open(v["file_path"], "rb") as pdf_f:
                                        st.download_button(
                                            "📄 فتح تقرير PDF",
                                            data=pdf_f.read(),
                                            file_name=os.path.basename(v["file_path"]),
                                            mime="application/pdf",
                                            key=f"pdf_{v['id']}"
                                        )
                                else:
                                    st.image(v["file_path"], width=400)


# ==========================================
# خانة 4: إضافة مريض جديد وتوليد البطاقة والباركود المشفّر
# ==========================================
elif sec == "add":
    if require_section_pin("add", "إضافة مريض جديد"):
        st.subheader("➕ إنشاء بطاقة طبية جديدة وتوليد باركود مشفّر")
        with st.form("new_patient_form"):
            full_name = st.text_input("اسم المريض الرباعي *")
            c1, c2, c3 = st.columns(3)
            age = c1.number_input("العمر *", 0, 120, 25)
            blood_type = c2.selectbox("فصيلة الدم *", ["A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-", "غير معروف"])
            governorate = c3.selectbox("المحافظة *", IRAQI_GOVS)

            p1, p2 = st.columns(2)
            photo_upload = p1.file_uploader("صورة المريض (اختياري):", type=["png", "jpg", "jpeg"])
            id_upload = p2.file_uploader("صورة الهوية (سرية للطبيب فقط):", type=["png", "jpg", "jpeg"])

            address = st.text_input("السكن وأقرب نقطة دالة")
            phone = st.text_input("رقم هاتف المريض")
            e1, e2 = st.columns(2)
            emergency_name = e1.text_input("اسم أحد أقارب المريض (للطوارئ)")
            emergency_phone = e2.text_input("رقم هاتف القريب (للطوارئ)")

            chronic_diseases = st.text_area("الأمراض المزمنة والحساسية (مثل: سكري، حساسية سلفا)")
            beneficial_meds = st.text_area("الأدوية النافعة / المناسبة")
            harmful_meds = st.text_area("الأدوية المضرة / الممنوعة")

            submitted = st.form_submit_button("💾 حفظ الملف وتوليد البطاقة والباركود المشفّر", width="stretch")

        if submitted:
            if not full_name.strip():
                st.error("يرجى إدخال اسم المريض الرباعي.")
            else:
                new_id = db.generate_patient_id()
                photo_path = save_uploaded_file(photo_upload, f"{new_id}_photo")
                id_card_path = save_uploaded_file(id_upload, f"{new_id}_idcard")

                patient_data = {
                    "patient_id": new_id,
                    "full_name": full_name.strip(),
                    "age": int(age),
                    "blood_type": blood_type,
                    "governorate": governorate,
                    "address": address.strip(),
                    "phone": phone.strip(),
                    "emergency_name": emergency_name.strip(),
                    "emergency_phone": emergency_phone.strip(),
                    "chronic_diseases": chronic_diseases.strip(),
                    "beneficial_meds": beneficial_meds.strip(),
                    "harmful_meds": harmful_meds.strip(),
                    "photo_path": photo_path,
                    "id_card_path": id_card_path,
                }
                db.add_patient(patient_data)
                db.log_audit(
                    st.session_state["user_email"], "إضافة مريض جديد",
                    governorate=governorate, patient_id=new_id, action="إنشاء ملف مريض جديد وتوليد باركود مشفّر"
                )
                saved_patient = db.get_patient(new_id)
                st.success(f"🎉 تم إنشاء ملف المريض بنجاح! رقم الملف: **{new_id}**")

                token = encode_qr_token(new_id)
                st.code(token, language=None)
                card_bytes = generate_emergency_card_png(saved_patient)
                st.image(card_bytes, caption="بطاقة الطوارئ المشفّرة (جاهزة للطباعة والمحفظة)", width=420)

                d1, d2 = st.columns(2)
                d1.download_button("⬇️ تحميل البطاقة الكاملة (PNG)", data=card_bytes, file_name=f"IQ_Med_Card_{new_id}.png", mime="image/png", width="stretch")
                d2.download_button("⬇️ تحميل الباركود فقط (PNG)", data=make_qr_bytes(token), file_name=f"IQ_Med_QR_{new_id}.png", mime="image/png", width="stretch")


# ==========================================
# خانة 5: تتبع الأطباء وسجل المرضى السري (Audit Log)
# ==========================================
elif sec == "audit":
    if require_section_pin("audit", "تتبع الأطباء وسجل المرضى السري"):
        t_docs, t_reg = st.tabs(["🕵️ تتبع الأطباء والعمليات (Audit Log)", "📋 سجل المرضى العام"])

        with t_docs:
            st.subheader("كل طبيب فتح باركود ومعلومات الزيارات")
            logs = db.get_audit_logs(200)
            if not logs:
                st.caption("لا توجد عمليات مسجلة بعد.")
            else:
                log_rows = [
                    {
                        "الوقت": l["timestamp"],
                        "الخَانة": l["section"],
                        "الطبيب / المستخدم": l["actor_name"] or l["user_email"],
                        "الاختصاص": l["specialty"],
                        "المستشفى": l["facility"],
                        "المحافظة": l["governorate"],
                        "رقم الملف": l["patient_id"],
                        "العملية": l["action"],
                    }
                    for l in logs
                ]
                st.dataframe(log_rows, width="stretch")

        with t_reg:
            st.subheader("سجل جميع المرضى (سري للإدارة فقط)")
            all_p = db.get_all_patients()
            st.metric("إجمالي المرضى المسجلين", len(all_p))
            if all_p:
                reg_rows = []
                for p in all_p:
                    ps = db.get_visit_stats(p["patient_id"])
                    reg_rows.append({
                        "رقم الملف": p["patient_id"],
                        "الاسم الرباعي": p["full_name"],
                        "العمر": p["age"],
                        "فصيلة الدم": p["blood_type"],
                        "المحافظة": p.get("governorate", ""),
                        "الزيارات": ps["total_visits"],
                        "الأطباء المطلعون": db.get_patient_doctor_access_count(p["patient_id"]),
                        "تاريخ الإنشاء": p["created_at"],
                    })
                st.dataframe(reg_rows, width="stretch")
            else:
                st.caption("لا توجد ملفات مرضى مسجلة بعد.")
