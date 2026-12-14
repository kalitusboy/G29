import pandas as pd
import difflib
import unicodedata


def load_employee_data_from_excel(file_path):
    try:
        df = pd.read_excel(file_path, header=None, skiprows=1, usecols=range(7))

        df.columns = [
            "الاسم الكامل",
            "الحالة الاجتماعية",
            "عدد الأبناء",
            "نوع العقد",
            "تغيير الحالة",
            "تاريخ التغيير",
            "ملاحظات",
        ]

        df = df.where(pd.notna(df), None)

        print(
            "✅ تم تحميل بيانات الإكسل بنجاح:\n", df.head()
        )  # 🔍 فحص البيانات قبل الحفظ

        return df
    except Exception as e:
        print(f"❌ خطأ أثناء قراءة ملف الإكسل: {str(e)}")
        raise ValueError(f"خطأ في قراءة الملف: {str(e)}")


def normalize_arabic(text):
    """توحيد النص العربي (تجاهل التشكيل والهمزات)."""
    if not text:
        return ""
    text = str(text).strip().lower()
    text = "".join(c for c in text if unicodedata.category(c) != "Mn")
    text = (
        text.replace("أ", "ا")
        .replace("إ", "ا")
        .replace("آ", "ا")
        .replace("ى", "ي")
        .replace("ة", "ه")
    )
    return " ".join(text.split())


def find_best_match(name, employees_df, threshold=0.70):
    """يبحث عن أقرب مطابقة بالاسم. يُرجع (emp_id, score)."""
    if not name or employees_df is None or employees_df.empty:
        return None, 0
    target = normalize_arabic(name)
    best_id, best_score = None, 0
    for _, emp in employees_df.iterrows():
        norm = normalize_arabic(emp["full_name"])
        if target == norm:
            return emp["id"], 1.0
        ratio = difflib.SequenceMatcher(None, target, norm).ratio()
        if ratio > best_score:
            best_score, best_id = ratio, emp["id"]
    return (best_id, best_score) if best_score >= threshold else (None, best_score)
