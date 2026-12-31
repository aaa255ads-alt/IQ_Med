import streamlit as st
import qrcode
import io
import os
from datetime import datetime
import database as db

st.set_page_config(
    page_title="IQ_Med | البطاقة الطبية الذكية",
    page_icon="🩺",
    layout="centered"
)

db.init_db()
DOCTOR_PIN = "1234"

st.markdown("""
<style>
    .main, .stApp { direction: rtl; text-align: right; }
    .stTextInput input, .stTextArea textarea, .stNumberInput input { direction: rtl; text-align: right; }
    .iq-card {
        background: linear-gradient(135deg, #0f172a 0%, #1e293b 100%);
        padding: 18px;
        border-radius: 14px;
        border-right: 6px solid #0ea5e9;
        margin-bottom: 14px;
        box-shadow: 0 4px 12px rgba(0,0,0,0.25);
    }
    .iq-title { font-size: 21px; font-weight: bold; color: #f8fafc; margin-bottom: 6px; }
    .iq-meta { color: #cbd5e1; font-size: 15px; line-height: 1.7; }
</style>
""", unsafe_allow_html=True)


def make_qr_bytes(url_text):
    qr = qrcode.QRCode(version=1, box_size=10, border=3)
    qr.add_data(url_text)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def save_uploaded_file(uploaded_file, prefix):
    """حفظ أي صورة أو تقرير PDF داخل مجلد uploads"""
    if uploaded_file is None:
        return ""
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    ext = os.path.splitext(uploaded_file.name)[1]
    safe_name = f"{prefix}_{stamp}{ext}"
    file_path = os.path.join(db.UPLOAD_DIR, safe_name)
    with open(file_path, "wb") as f:
        f.write(uploaded_file.getbuffer())
    return file_path


# رأس التطبيق
st.title("🩺 IQ_Med — البطاقة الطبية الذكية")
st.caption("نسخة عرض جامعية تجريبية لاستبدال الملفات الورقية — أداة مساعدة وليست بديلاً عن التشخيص الطبي الرسمي.")

with st.sidebar:
    st.header("⚙️ إعدادات IQ_Med")
    base_url = st.text_input(
        "رابط التطبيق للباركود:",
        value="[https://iq-med-iraq.streamlit.app](https://iq-med-iraq.streamlit.app)",
        help="ضع رابط الشبكة المحلية أو رابط الموقع بعد الرفع ليعمل الباركود من أي موبايل."
    )
    st.info("🔑 رمز الطبيب التجريبي لفتح الهوية وإضافة الزيارات: **1234**")

url_patient_id = st.query_params.get("id", "")

tab_view, tab_add, tab_list = st.tabs([
    "🔍 ملف المريض والزيارات",
    "➕ تسجيل مريض جديد",
    "📋 سجل المرضى"
])

# ==========================================
# التبويب الأول: عرض وتحديث ملف المريض
# ==========================================
with tab_view:
    patients = db.get_all_patients()
    patient_ids = [p["patient_id"] for p in patients]

    default_index = 0
    if url_patient_id in patient_ids:
        default_index = patient_ids.index(url_patient_id) + 1

    options = ["-- اختر أو ابحث عن رقم الملف --"] + patient_ids
    selected_id = st.selectbox("اختر رقم الملف الطبي (أو افتح عبر QR):", options, index=default_index)
    manual_id = st.text_input("أو اكتب رقم الملف يدوياً (مثل IQ-1001):", value=url_patient_id if url_patient_id else "")
    active_id = manual_id.strip().upper() if manual_id.strip() else (selected_id if selected_id != options[0] else "")

    if active_id:
        patient = db.get_patient(active_id)
        if not patient:
            st.warning(f"لم يتم العثور على ملف برقم: {active_id}")
        else:
            stats = db.get_visit_stats(patient["patient_id"])

            # بطاقة الطوارئ مع صورة المريض
            photo_col, info_col = st.columns([1, 3])
            with photo_col:
                photo_path = patient.get("photo_path") or ""
                if photo_path and os.path.exists(photo_path):
                    st.image(photo_path, caption="صورة المريض", width=150)
                else:
                    st.info("👤 لا توجد صورة مرفوعة بعد")
            with info_col:
                st.markdown(f"""
                <div class="iq-card">
                    <div class="iq-title">{patient['full_name']} — ({patient['patient_id']})</div>
                    <div class="iq-meta">
                        العمر: <b>{patient['age']} سنة</b> |
                        فصيلة الدم: <b>🩸 {patient['blood_type']}</b><br>
                        تاريخ إنشاء السجل: <b>{patient['created_at']}</b>
                    </div>
                </div>
                """, unsafe_allow_html=True)

            # مؤشرات الزيارات والمستشفيات والأشعة
            m1, m2, m3 = st.columns(3)
            m1.metric("عدد الزيارات", stats["total_visits"])
            m2.metric("الفحوصات والأشعة", stats["scans_count"])
            m3.metric("عدد المستشفيات/العيادات", len(stats["facilities"]))

            if stats["facilities"]:
                fac_list = " ، ".join(stats["facilities"])
                st.caption(f"🏥 **العيادات والمستشفيات التي تمت زيارتها:** {fac_list}")

            st.info(f"📞 **للطوارئ (قريب المريض):** {patient['emergency_name']} — {patient['emergency_phone']}")
            st.warning(f"⚠️ **الأمراض المزمنة والحساسية:** {patient['chronic_diseases'] or 'لا توجد أمراض مزمنة مسجلة'}")

            # الأدوية المضرة والنافعة (سطر مستقل لكل دواء)
            col_harm, col_ben = st.columns(2)
            with col_harm:
                harm_text = (patient["harmful_meds"] or "لا يوجد").replace("\n", "\n\n")
                st.error(f"⛔ **الأدوية المضرة / الممنوعة:**\n\n{harm_text}")
            with col_ben:
                ben_text = (patient["beneficial_meds"] or "لا يوجد").replace("\n", "\n\n")
                st.success(f"✅ **الأدوية النافعة / المناسبة:**\n\n{ben_text}")

            # الباركود الخاص بالمريض
            with st.expander("📲 عرض وتحميل باركود (QR Code) هذا المريض"):
                qr_link = f"{base_url.rstrip('/')}/?id={patient['patient_id']}"
                qr_img = make_qr_bytes(qr_link)
                st.image(qr_img, caption=f"الرابط داخل الكود: {qr_link}", width=230)
                st.download_button(
                    label="⬇️ تحميل صورة الباركود (PNG)",
                    data=qr_img,
                    file_name=f"IQ_Med_{patient['patient_id']}.png",
                    mime="image/png"
                )

            # بوابة الطبيب (الهوية + الخصوصية + الإضافات)
            st.subheader("👨‍⚕️ بوابة الطبيب (الهوية، البيانات الخاصة، والإضافات)")
            pin = st.text_input("أدخل رمز الطبيب لفتح الهوية والتعديل:", type="password", key="doc_pin")

            if pin == DOCTOR_PIN:
                st.success("تم فتح وضع الطبيب.")
                st.write(f"📍 **السكن وأقرب نقطة دالة:** {patient['address'] or 'غير مسجل'}")
                st.write(f"📱 **رقم هاتف المريض:** {patient['phone'] or 'غير مسجل'}")

                # عرض صورة الهوية أو رفعها / تحديثها
                with st.expander("🪪 صورة هوية المريض وصورته الشخصية"):
                    id_path = patient.get("id_card_path") or ""
                    if id_path and os.path.exists(id_path):
                        st.image(id_path, caption="صورة هوية المريض (البطاقة الوطنية)", width=360)
                    else:
                        st.caption("لم يتم رفع صورة الهوية بعد.")

                    with st.form("update_images_form"):
                        new_photo = st.file_uploader("تحديث / رفع صورة المريض:", type=["png", "jpg", "jpeg"])
                        new_id_card = st.file_uploader("تحديث / رفع صورة الهوية:", type=["png", "jpg", "jpeg"])
                        if st.form_submit_button("حفظ الصور"):
                            updated_any = False
                            if new_photo is not None:
                                p_path = save_uploaded_file(new_photo, f"{patient['patient_id']}_photo")
                                db.update_patient_image(patient["patient_id"], "photo_path", p_path)
                                updated_any = True
                            if new_id_card is not None:
                                i_path = save_uploaded_file(new_id_card, f"{patient['patient_id']}_idcard")
                                db.update_patient_image(patient["patient_id"], "id_card_path", i_path)
                                updated_any = True
                            if updated_any:
                                st.success("تم تحديث الصور بنجاح!")
                                st.rerun()
                            else:
                                st.warning("يرجى اختيار صورة واحدة على الأقل.")

                with st.expander("💊 إضافة دواء نافع أو مضر جديد"):
                    with st.form("add_med_form"):
                        med_type = st.radio("نوع الدواء:", ["دواء نافع ✅", "دواء مضر / ممنوع ⛔"], horizontal=True)
                        med_text = st.text_input("اسم الدواء والسبب")
                        if st.form_submit_button("حفظ الدواء"):
                            if med_text.strip():
                                field = "beneficial_meds" if "نافع" in med_type else "harmful_meds"
                                db.append_medication(patient["patient_id"], field, med_text.strip())
                                st.success("تمت إضافة الدواء بنجاح!")
                                st.rerun()
                            else:
                                st.warning("يرجى كتابة اسم الدواء.")

                with st.expander("🏥 تسجيل زيارة جديدة / تشخيص / أشعة أو سونار"):
                    with st.form("add_visit_form"):
                        facility = st.text_input("اسم العيادة أو المستشفى *")
                        scan_type = st.selectbox("نوع الإجراء:", ["تشخيص عيادة", "سونار", "أشعة", "تحاليل مختبرية", "عملية / رقود"])
                        notes = st.text_area("التشخيص وملاحظات الطبيب")
                        uploaded_file = st.file_uploader(
                            "إرفاق صورة الأشعة/السونار أو تقرير PDF (اختياري):",
                            type=["png", "jpg", "jpeg", "pdf"]
                        )
                        if st.form_submit_button("حفظ الزيارة في السجل"):
                            file_path = save_uploaded_file(uploaded_file, f"{patient['patient_id']}_visit")
                            db.add_visit(patient["patient_id"], facility.strip(), scan_type, notes.strip(), file_path)
                            st.success("تم حفظ الزيارة والتقرير في تاريخ المريض!")
                            st.rerun()
            elif pin:
                st.error("الرمز السري غير صحيح.")

            # الخط الزمني للزيارات والأشعة والسونار
            st.subheader("📅 تاريخ الزيارات والتشخيصات والأشعة والسونار")
            visits = db.get_visits(patient["patient_id"])
            if not visits:
                st.caption("لا توجد زيارات مسجلة لهذا المريض بعد.")
            else:
                for v in visits:
                    with st.container(border=True):
                        st.markdown(f"**{v['scan_type']}** — 🏥 {v['facility'] or 'عيادة/مستشفى'} | 🕒 `{v['visit_date']}`")
                        if v["notes"]:
                            st.write(v["notes"])
                        if v["file_path"] and os.path.exists(v["file_path"]):
                            if v["file_path"].lower().endswith(".pdf"):
                                with open(v["file_path"], "rb") as pdf_f:
                                    st.download_button(
                                        label="📄 فتح / تحميل تقرير PDF",
                                        data=pdf_f.read(),
                                        file_name=os.path.basename(v["file_path"]),
                                        mime="application/pdf",
                                        key=f"pdf_{v['id']}"
                                    )
                            else:
                                st.image(v["file_path"], caption=f"مرفق {v['scan_type']}", width=420)


# ==========================================
# التبويب الثاني: تسجيل مريض جديد
# ==========================================
with tab_add:
    st.subheader("إنشاء بطاقة طبية جديدة وتوليد باركود QR")
    with st.form("new_patient_form"):
        full_name = st.text_input("اسم المريض الرباعي *")
        c1, c2 = st.columns(2)
        with c1:
            age = st.number_input("العمر *", min_value=0, max_value=120, value=25)
        with c2:
            blood_type = st.selectbox("فصيلة الدم *", ["A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-", "غير معروف"])

        p1, p2 = st.columns(2)
        with p1:
            photo_upload = st.file_uploader("صورة المريض (اختياري):", type=["png", "jpg", "jpeg"])
        with p2:
            id_upload = st.file_uploader("صورة هوية المريض (تحفظ بسرية للطبيب):", type=["png", "jpg", "jpeg"])

        address = st.text_input("السكن وأقرب نقطة دالة")
        phone = st.text_input("رقم هاتف المريض")
        e1, e2 = st.columns(2)
        with e1:
            emergency_name = st.text_input("اسم أحد أقارب المريض (للطوارئ)")
        with e2:
            emergency_phone = st.text_input("رقم هاتف القريب (للطوارئ)")

        chronic_diseases = st.text_area("الأمراض المزمنة (مثل: السكر، الضغط، الحساسية...)")
        beneficial_meds = st.text_area("الأدوية النافعة / المناسبة للمريض")
        harmful_meds = st.text_area("الأدوية المضرة / الممنوعة (حساسية أو تعارض)")

        submitted = st.form_submit_button("💾 حفظ الملف وتوليد باركود QR")

    if submitted:
        if not full_name.strip():
            st.error("يرجى إدخال اسم المريض الرباعي.")
        else:
            temp_id = db.generate_patient_id()
            photo_path = save_uploaded_file(photo_upload, f"{temp_id}_photo")
            id_card_path = save_uploaded_file(id_upload, f"{temp_id}_idcard")

            new_id = db.add_patient({
                "full_name": full_name.strip(),
                "age": int(age),
                "blood_type": blood_type,
                "address": address.strip(),
                "phone": phone.strip(),
                "emergency_name": emergency_name.strip(),
                "emergency_phone": emergency_phone.strip(),
                "chronic_diseases": chronic_diseases.strip(),
                "beneficial_meds": beneficial_meds.strip(),
                "harmful_meds": harmful_meds.strip(),
                "photo_path": photo_path,
                "id_card_path": id_card_path
            })
            st.success(f"🎉 تم إنشاء ملف المريض بنجاح! رقم الملف: **{new_id}**")
            qr_link = f"{base_url.rstrip('/')}/?id={new_id}"
            qr_img = make_qr_bytes(qr_link)
            st.image(qr_img, caption=f"باركود المريض ({new_id})", width=250)
            st.download_button(
                label="⬇️ تحميل صورة الباركود (PNG)",
                data=qr_img,
                file_name=f"IQ_Med_{new_id}.png",
                mime="image/png"
            )


# ==========================================
# التبويب الثالث: سجل المرضى
# ==========================================
with tab_list:
    st.subheader("قائمة جميع الملفات المسجلة في IQ_Med")
    all_p = db.get_all_patients()
    st.metric("إجمالي المرضى المسجلين", len(all_p))
    if all_p:
        display_rows = []
        for p in all_p:
            p_stats = db.get_visit_stats(p["patient_id"])
            display_rows.append({
                "رقم الملف": p["patient_id"],
                "الاسم الرباعي": p["full_name"],
                "العمر": p["age"],
                "فصيلة الدم": p["blood_type"],
                "عدد الزيارات": p_stats["total_visits"],
                "الأشعة/الفحوصات": p_stats["scans_count"],
                "العيادات/المستشفيات": " ، ".join(p_stats["facilities"]) if p_stats["facilities"] else "لا يوجد",
                "تاريخ الإنشاء": p["created_at"]
            })
        st.dataframe(display_rows, use_container_width=True)
    else:
        st.caption("لا توجد ملفات مرضى مسجلة بعد.")
