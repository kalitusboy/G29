import sqlite3
import pandas as pd
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import landscape, A3
from reportlab.lib.utils import ImageReader
from arabic_reshaper import reshape
from bidi.algorithm import get_display
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfbase import pdfmetrics
import math
import os
import sys
import shutil


def resource_path(relative_path):
    try:
        base_path = sys._MEIPASS
    except AttributeError:
        base_path = os.path.abspath(".")

    return os.path.join(base_path, relative_path)

# ---------------------- الثوابت العامة ----------------------
PAGE_SIZE = landscape(A3)
PX_TO_PT = 72 / 300  # تحويل البكسل إلى نقاط (300dpi)
FONT_SIZE_PAGE1 = 50 * PX_TO_PT
FONT_SIZE_PAGE2 = 28 * PX_TO_PT
LINE_SPACING_PX = 94  # لأن كل موظف له سطرين × 47
LINE_SPACING_PT = LINE_SPACING_PX * PX_TO_PT
EMPLOYEES_PER_PAGE = 25  # لأن كل موظف يأخذ سطرين، 50 سطر ÷ 2
BACKGROUND_IMAGES = {
    "page1": resource_path("ressources/page1.png"),
    "page2": resource_path("ressources/page2.png")
}

MONTH_MAPPING = {
    'JANUARY': 1, 'FEBRUARY': 2, 'MARCH': 3, 'APRIL': 4,
    'MAY': 5, 'JUNE': 6, 'JULY': 7, 'AUGUST': 8,
    'SEPTEMBER': 9, 'OCTOBER': 10, 'NOVEMBER': 11, 'DECEMBER': 12
}

DECIMAL_FIELDS = [
    "TOTAL_SALARY_YEARLY_2",
    "TOTAL_SALARY_YEARLY_3",
    "TOTAL_TAX_YEARLY_2",
    "TOTAL_TAX_YEARLY_3",
    "total_raw_salary_yearly",
    "TOTAL_SALARY_JANUARY",
    "TOTAL_SALARY_FEBRUARY",
    "TOTAL_SALARY_MARCH",
    "TOTAL_SALARY_APRIL",
    "TOTAL_SALARY_MAY",
    "TOTAL_SALARY_JUNE",
    "TOTAL_SALARY_JULY",
    "TOTAL_SALARY_AUGUST",
    "TOTAL_SALARY_SEPTEMBER",
    "TOTAL_SALARY_OCTOBER",
    "TOTAL_SALARY_NOVEMBER",
    "TOTAL_SALARY_DECEMBER",
    "FORFAITAIRE",
    "TOTAL_SALARY_YEARLY",
    "EXEMPT_SALARY_TOTAL",
    "TOTAL_TAX_JANUARY",
    "TOTAL_TAX_FEBRUARY",
    "TOTAL_TAX_MARCH",
    "TOTAL_TAX_APRIL",
    "TOTAL_TAX_MAY",
    "TOTAL_TAX_JUNE",
    "TOTAL_TAX_JULY",
    "TOTAL_TAX_AUGUST",
    "TOTAL_TAX_SEPTEMBER",
    "TOTAL_TAX_OCTOBER",
    "TOTAL_TAX_NOVEMBER",
    "TOTAL_TAX_DECEMBER",
    "TAX_FORFAITAIRE",
    "TOTAL_TAX_YEARLY",
    "total_raw_salary_yearly_2"
]    

TAX_ID_FIELDS = 15  # عدد خانات الرقم الضريبي
TAX_ID_SPACING = 65 * PX_TO_PT  # المسافة بين المربعات (بالنقاط)
# ---------------------- الخطوط ----------------------
try:
    font_path = resource_path("ressources/Amiri-Regular.ttf")
    pdfmetrics.registerFont(TTFont('ArabicFont', font_path))
except Exception as e:
    print(f"خطأ في تحميل الخط: {str(e)}")
    sys.exit(1)
# ---------------------- الدوال المساعدة ----------------------
def load_data():
    try:
        excel_path = resource_path("ressources/الحقول واحداثياتها.xlsx")
        df = pd.read_excel(excel_path, sheet_name=None)
        
        # الاتصال المباشر بقاعدة البيانات دون نسخ
        app_data_dir = os.path.join(os.getenv('APPDATA'), 'TaxSystem')
        db_path = os.path.join(app_data_dir, 'tax_system.db')
        conn = sqlite3.connect(db_path)
        
        return df, conn
    except Exception as e:
        print(f"خطأ في تحميل البيانات: {str(e)}")
        sys.exit(1)

def process_arabic(text):
    if pd.isna(text) or str(text).strip() in ['', '0', 'None']:
        return ""
    return get_display(reshape(str(text)))

def get_db_value(conn, query, params=()):
    try:
        str_params = tuple(str(p) for p in params)
        cur = conn.execute(query, str_params)
        result = cur.fetchone()
        return str(result[0]) if result else ""
    except Exception as e:
        print(f"الاستعلام: '{query}' | المعلمات: {str_params}\nالخطأ: {str(e)}")
        return ""

def add_background_image(c, image_path):
    try:
        resolved_path = resource_path(image_path)
        img = ImageReader(resolved_path)
        c.drawImage(img, 0, 0, width=PAGE_SIZE[0], height=PAGE_SIZE[1], preserveAspectRatio=True)
    except Exception as e:
        print(f"خطأ في تحميل الصورة: {str(e)}")
        sys.exit(1)

# ---------------------- دالة معالجة الرقم الضريبي ----------------------
def process_tax_id(c, tax_id, start_x, start_y, spacing, font_size):
    if not tax_id:
        return
    
    tax_id = str(tax_id).zfill(15)[::-1]  # إضافة أصفار وعكس الأرقام
    
    for i, digit in enumerate(tax_id):
        x = start_x - (i * spacing)
        y = start_y
        
        # رسم الرقم (بدون تحويل إلى عربية)
        text_width = c.stringWidth(digit, "ArabicFont", font_size)
        c.drawString(x - text_width, y, digit)

# ---------------------- الصفحة الأولى ----------------------
def create_cover_page(c, df1, conn):
    add_background_image(c, BACKGROUND_IMAGES["page1"])
    main_font_size = FONT_SIZE_PAGE1
    small_font_size = 38 * PX_TO_PT

    small_font_fields = [
        "TOTAL_SALARY_YEARLY_2",
        "TOTAL_SALARY_YEARLY_3",
        "TOTAL_TAX_YEARLY_2",
        "TOTAL_TAX_YEARLY_3"
    ]

    # تجهيز قائمة مقارنة بالأحرف الكبيرة
    decimal_fields_upper = [f.upper() for f in DECIMAL_FIELDS]
    small_font_fields_upper = [f.upper() for f in small_font_fields]

    # ----------- رسم جميع الحقول الأصلية -----------
    for _, row in df1.iterrows():
        x = row["X"] * PX_TO_PT
        y = PAGE_SIZE[1] - (row["Y"] * PX_TO_PT)
        query = row["sql_query"]
        field_name = row["field_name"].strip()
        field_name_upper = field_name.upper()

        # تخطي حقل TAX_ID مؤقتًا (سيتم معالجته لاحقًا)
        if field_name_upper == "TAX_ID":
            continue

        # استخراج القيمة من قاعدة البيانات
        if str(query).strip() in ['0', "'0'"]:
            value = "0"
        else:
            value = get_db_value(conn, query)

        if value is None or str(value).strip() == "":
            continue  # لا نعرض القيم الفارغة إطلاقًا

        # تنسيق القيمة العشرية إن لزم
        if field_name_upper in decimal_fields_upper:
            try:
                num = float(value)
                formatted_value = "{:,.2f}".format(num).replace(",", "X").replace(".", ",").replace("X", ".")
                value_to_draw = formatted_value
            except:
                value_to_draw = value
        else:
            value_to_draw = value

        # معالجة النص العربي
        arabic_text = process_arabic(value_to_draw)

        # تحديد حجم الخط
        current_font_size = small_font_size if field_name_upper in small_font_fields_upper else main_font_size
        c.setFont("ArabicFont", current_font_size)

        # رسم النص
        if arabic_text:
            text_width = c.stringWidth(arabic_text, "ArabicFont", current_font_size)
            c.drawString(x - text_width, y, arabic_text)

    # ----------- معالجة حقل TAX_ID بشكل منفصل -----------
    tax_row = df1[df1['field_name'].str.strip().str.upper() == 'TAX_ID']
    if not tax_row.empty:
        tax_data = tax_row.iloc[0]
        tax_id = get_db_value(conn, tax_data["sql_query"])       
        # حساب الإحداثيات من ملف Excel
        start_x = tax_data["X"] * PX_TO_PT  # المربع الأول على اليمين
        start_y = PAGE_SIZE[1] - (tax_data["Y"] * PX_TO_PT)
        spacing = 65 * PX_TO_PT  # المسافة بين المربعات  
        # تأكد من أن الرقم يتكون من 15 خانة
        tax_id = str(tax_id).zfill(15)[::-1]  # عكس الأرقام
        
        # رسم كل رقم في مكانه (أرقام إنجليزية)
        for i, digit in enumerate(tax_id):
            x = start_x - (i * spacing)
            text_width = c.stringWidth(digit, "ArabicFont", main_font_size)
            c.drawString(x - text_width, start_y, digit)
# ---------------------- صفحات الموظفين ----------------------


def create_employee_pages(c, df2, conn, employees, progress_callback):
    print("عدد الموظفين:", len(employees))
    print("أعمدة ورقة page2:", df2.columns.tolist())
    total_pages = math.ceil(len(employees) / EMPLOYEES_PER_PAGE)  # إجمالي الصفحات

    # قائمة الحقول التي تُخفي القيم ≤ 0
    hide_if_zero_or_negative = [
        "EMP_1_OTHER_SALARY_JANUARY", "EMP_1_OTHER_TAX_JANUARY",
        "EMP_1_OTHER_SALARY_FEBRUARY", "EMP_1_OTHER_TAX_FEBRUARY",
        "EMP_1_OTHER_SALARY_MARCH", "EMP_1_OTHER_TAX_MARCH",
        "EMP_1_OTHER_SALARY_APRIL", "EMP_1_OTHER_TAX_APRIL",
        "EMP_1_OTHER_SALARY_MAY", "EMP_1_OTHER_TAX_MAY",
        "EMP_1_OTHER_SALARY_JUNE", "EMP_1_OTHER_TAX_JUNE",
        "EMP_1_OTHER_SALARY_JULY", "EMP_1_OTHER_TAX_JULY",
        "EMP_1_OTHER_SALARY_AUGUST", "EMP_1_OTHER_TAX_AUGUST",
        "EMP_1_OTHER_SALARY_SEPTEMBER", "EMP_1_OTHER_TAX_SEPTEMBER",
        "EMP_1_OTHER_SALARY_OCTOBER", "EMP_1_OTHER_TAX_OCTOBER",
        "EMP_1_OTHER_SALARY_NOVEMBER", "EMP_1_OTHER_TAX_NOVEMBER",
        "EMP_1_OTHER_SALARY_DECEMBER", "EMP_1_OTHER_TAX_DECEMBER"
    ]

    # الحقول التي تُعرض كأرقام صحيحة أو نصوص
    integer_fields = [
        "employee_id",
        "Auto_serial_number",
        "EMP_1_CHILDREN"
    ]

    # دالة تنسيق الأرقام والنصوص
    def format_number_arabic(value, field_name):
        try:
            # إذا كان الحقل من integer_fields
            if field_name.strip().lower() in [f.lower() for f in integer_fields]:
                # محاولة تحويل القيمة إلى عدد صحيح
                return str(int(float(value))) if value else ""
            # الحقول الأخرى: تنسيق عشري
            else:
                num = float(value)
                if num == 0:
                    return "0,00"
                formatted = "{:,.2f}".format(num).replace(",", "X").replace(".", ",").replace("X", ".")
                return formatted
        except:
            return str(value) if value else ""

    for page_idx in range(math.ceil(len(employees) / EMPLOYEES_PER_PAGE)):
        c.showPage()
        add_background_image(c, BACKGROUND_IMAGES["page2"])
        c.setFont("ArabicFont", FONT_SIZE_PAGE2)
        c.setFillColorRGB(0, 0, 0)

        for i in range(EMPLOYEES_PER_PAGE):
            emp_idx = page_idx * EMPLOYEES_PER_PAGE + i
            if emp_idx >= len(employees):
                break
            emp_id = employees[emp_idx][0]

            for _, row in df2.iterrows():
                base_x = row["X"] * PX_TO_PT
                base_y = PAGE_SIZE[1] - (row["Y"] * PX_TO_PT)
                y_offset = i * LINE_SPACING_PT
                x = base_x
                y = base_y - y_offset

                field_name = row["field_name"].strip()
                query = row["sql_query"]

                # تجاهل حقل employee_id
                if field_name.lower() == "employee_id":
                    continue

                # استخراج القيمة من قاعدة البيانات
                if field_name == "Auto_serial_number":
                    value = str(emp_idx + 1)
                elif "EMP_1_" in field_name:
                    new_query = query.replace("1", "?")
                    params = [emp_id]
                    month_name = next((m for m in MONTH_MAPPING if m in field_name.upper()), None)
                    if month_name:
                        params.append(MONTH_MAPPING[month_name])
                    value = get_db_value(conn, new_query, tuple(params))
                else:
                    if str(query).strip() in ['0', "'0'", "", None]:
                        value = ""
                    elif "?" in query:
                        num_placeholders = query.count("?")
                        params = [emp_id]
                        if num_placeholders == 2:
                            month_name = next((m for m in MONTH_MAPPING if m in field_name.upper()), None)
                            if month_name:
                                params.append(MONTH_MAPPING[month_name])
                            else:
                                print(f"⚠️ لم يتم التعرف على اسم الشهر في الحقل '{field_name}'")
                                params.append(None)
                        value = get_db_value(conn, query, tuple(params))
                    else:
                        value = get_db_value(conn, query)

                # معالجة القيمة بناءً على نوع الحقل
                if field_name in hide_if_zero_or_negative:
                    try:
                        numeric_value = float(value) if value else 0.0
                        if numeric_value <= 0:
                            arabic_text = ""  # إخفاء الحقل
                        else:
                            formatted_value = format_number_arabic(value, field_name)
                            arabic_text = process_arabic(formatted_value)
                    except:
                        arabic_text = ""
                else:
                    try:
                        formatted_value = format_number_arabic(value, field_name)
                        arabic_text = process_arabic(formatted_value)
                    except:
                        arabic_text = ""

                print(f"[{emp_id}] {field_name}: '{value}' at x={x}, y={y}")
                if arabic_text:
                    text_width = c.stringWidth(arabic_text, "ArabicFont", FONT_SIZE_PAGE2)
                    x_draw = max(0, min(x - text_width, PAGE_SIZE[0] - text_width))
                    y_draw = max(0, min(y, PAGE_SIZE[1]))
                    c.drawString(x_draw, y_draw, arabic_text)
    # رسم الخطوط في الصفحة الأخيرة فقط
        if page_idx == total_pages - 1:
            try:
                name_field = None
                serial_field = None
                
                for _, row in df2.iterrows():
                    field_name = str(row["field_name"]).strip().lower()
                    
                    if "name" in field_name or "اسم" in field_name:
                        name_field = row  # تخزين الصف كاملاً
                        print(f"تم العثور على حقل الاسم: {row['field_name']}")
                    
                    if "serial" in field_name or "مسلسل" in field_name:
                        serial_field = row  # تخزين الصف كاملاً
                        print(f"تم العثور على حقل التسلسل: {row['field_name']}")

                # التعديل الحاسم هنا
                if name_field is None or serial_field is None:
                    available_fields = df2['field_name'].unique().tolist()
                    raise ValueError(f"الحقول المطلوبة غير موجودة. المتاحة: {available_fields}")

                # حساب إحداثيات آخر موظف
                last_emp_pos = (len(employees) - 1) % EMPLOYEES_PER_PAGE
                if last_emp_pos < 0:
                    last_emp_pos = EMPLOYEES_PER_PAGE - 1

                # إحداثيات بداية الخط الأفقي
                name_x = float(name_field["X"]) * PX_TO_PT
                name_y = PAGE_SIZE[1] - (float(name_field["Y"]) * PX_TO_PT)
                line_start_y = name_y - ((last_emp_pos + 1) * LINE_SPACING_PT) + 10

                # رسم الخط الأفقي (25 سم)
                horizontal_length = 25 * 28.3465  # 708.66 نقطة
                line_end_x = name_x + horizontal_length
                if line_end_x > PAGE_SIZE[0]:
                    line_end_x = PAGE_SIZE[0] - 50

                c.setStrokeColorRGB(0, 0, 0)
                c.setLineWidth(1.5)
                c.line(name_x, line_start_y, line_end_x, line_start_y)

                # رسم الخط المائل إلى نهاية الصفحة
                serial_x = float(serial_field["X"]) * PX_TO_PT + 100
                serial_y = PAGE_SIZE[1] - (float(serial_field["Y"]) * PX_TO_PT) - (EMPLOYEES_PER_PAGE * LINE_SPACING_PT)
                c.line(line_end_x, line_start_y, serial_x, serial_y)

                print(f"الخط الأفقي: ({name_x}, {line_start_y}) → ({line_end_x}, {line_start_y})")
                print(f"الخط المائل: → ({serial_x}, {serial_y})")

            except Exception as e:
                print(f"❌ خطأ في الرسم: {str(e)}")
                c.setStrokeColorRGB(1, 0, 0)
                c.line(50, 50, 200, 50)
                c.line(200, 50, 350, 150)

        if progress_callback:
            progress_percent = 10 + int((page_idx + 1) / total_pages * 90)
            progress_callback(progress_percent)
# ---------------------- الدالة الرئيسية ----------------------


def main():
    df, conn = load_data()
    print("أوراق ملف Excel:", df.keys())
    employees = conn.execute("SELECT id FROM employees").fetchall()
    print("عدد الموظفين في قاعدة البيانات:", len(employees))
    
    c = canvas.Canvas("tax_report.pdf", pagesize=PAGE_SIZE)
    
    create_cover_page(c, df["page1"], conn)
    create_employee_pages(c, df["page2"], conn, employees, None)  # تمت إضافة None هنا
    
    c.save()
    print("تم إنشاء التقرير بنجاح: tax_report.pdf")


if __name__ == "__main__":
    main()


class PDFFiller:
    def __init__(self, db_path=None):
        # تحديد مسار قاعدة البيانات بشكل موحد
        if db_path is None:
            app_data_dir = os.path.join(os.getenv('APPDATA'), 'TaxSystem')
            self.db_path = os.path.join(app_data_dir, 'tax_system.db')
        else:
            self.db_path = db_path

    def generate_report(self, output_path, progress_callback=None):
        conn = None
        try:
            # 1. الاتصال بقاعدة البيانات
            conn = sqlite3.connect(self.db_path)
            
            # 2. تحميل ملف الإحداثيات
            excel_path = resource_path("ressources/الحقول واحداثياتها.xlsx")
            df = pd.read_excel(excel_path, sheet_name=None)
            
            # 3. جلب بيانات الموظفين
            employees = conn.execute("SELECT id FROM employees").fetchall()
            if not employees:
                raise ValueError("⚠️ لا يوجد موظفين لعرضهم!")
            
            # 4. إنشاء مستند PDF
            c = canvas.Canvas(output_path, pagesize=PAGE_SIZE)
            
            # 5. إضافة صفحة الغلاف
            create_cover_page(c, df["page1"], conn)
            if progress_callback:
                progress_callback(10)  # 10% للتقدم
            
            # 6. إضافة صفحات الموظفين
            create_employee_pages(c, df["page2"], conn, employees, progress_callback)
            
            # 7. حفظ الملف وإغلاق الاتصال
            c.save()
            return output_path
            
        except Exception as e:
            if progress_callback:
                progress_callback(f"فشل: {str(e)}")
            raise
        finally:
            if conn:
                conn.close()  # إغلاق الاتصال بأمان