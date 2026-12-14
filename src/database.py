import sqlite3
import pandas as pd
import os
import sys
import shutil
from typing import Optional, List, Tuple, TypeVar


T = TypeVar('T', bound='Database')  # تعريف TypeVar لكلاس Database

class Database:
    def __init__(self, db_path=None):
        # تحديد مسار قاعدة البيانات القابل للكتابة
        app_data_dir = os.path.join(os.getenv('APPDATA'), 'TaxSystem')
        os.makedirs(app_data_dir, exist_ok=True)
        self.db_path = os.path.join(app_data_dir, 'tax_system.db')
        
        # الاتصال بقاعدة البيانات (سيتم إنشاؤها تلقائيًا إذا لم تكن موجودة)
        self.conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.create_tables()
        self.migrate_add_ccp_and_role()
        self.insert_default_data()


    def resource_path(self, relative_path):
        """ تحديد المسار الصحيح للمورد """
        try:
            base_path = sys._MEIPASS
        except AttributeError:
            base_path = os.path.abspath(".")
        return os.path.join(base_path, relative_path)

    def __enter__(self: T) -> T:
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()

    def close(self):
        self.conn.close()

    def create_tables(self):
        """
        إنشاء الجداول في قاعدة البيانات إذا لم تكن موجودة.
        """
        self.conn.execute('''CREATE TABLE IF NOT EXISTS employees (
                                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                                    full_name TEXT NOT NULL,
                                    marital_status TEXT,
                                    children TEXT,
                                    contract_type TEXT,
                                    status_change TEXT,
                                    change_date DATE,
                                    notes TEXT)''')

        self.conn.execute('''CREATE TABLE IF NOT EXISTS financial_data (
                                    emp_id INTEGER NOT NULL,
                                    amount_type TEXT NOT NULL,
                                    month INTEGER NOT NULL CHECK(month BETWEEN 1 AND 12),
                                    amount REAL DEFAULT 0,
                                    tax REAL DEFAULT 0,
                                    PRIMARY KEY (emp_id, amount_type, month),
                                    FOREIGN KEY(emp_id) REFERENCES employees(id) ON DELETE CASCADE)''')
        self.conn.execute('''CREATE TABLE IF NOT EXISTS financial_flags (
                                    emp_id INTEGER NOT NULL,
                                    amount_type TEXT NOT NULL,
                                    month INTEGER NOT NULL CHECK(month BETWEEN 1 AND 12),
                                    amount_manual INTEGER DEFAULT 0,  -- 1 إذا تم الإدخال يدويًا، 0 خلاف ذلك
                                    tax_manual INTEGER DEFAULT 0,
                                    PRIMARY KEY (emp_id, amount_type, month),
                                    FOREIGN KEY(emp_id) REFERENCES employees(id) ON DELETE CASCADE)''')                
        self.conn.execute('''CREATE TABLE IF NOT EXISTS company_info (
                                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                                    tax_id TEXT NOT NULL,
                                    denomination TEXT NOT NULL,
                                    activity TEXT NOT NULL,
                                    address TEXT NOT NULL,
                                    city TEXT NOT NULL,
                                    commune TEXT NOT NULL,
                                    state TEXT NOT NULL,
                                    inspection TEXT NOT NULL,
                                    art_imp TEXT NOT NULL,
                                    year TEXT NOT NULL)''')
        self.conn.commit()
      
    def migrate_add_ccp_and_role(self):
        """إضافة أعمدة CCP والصفة — صامتة عن الواجهة."""
        for sql in [
            "ALTER TABLE employees ADD COLUMN ccp TEXT",
            "ALTER TABLE employees ADD COLUMN role TEXT DEFAULT 'عامل'",
            "CREATE INDEX IF NOT EXISTS idx_ccp ON employees(ccp)",
        ]:
            try:
                self.conn.execute(sql)
            except sqlite3.OperationalError:
                pass
        self.conn.commit()

    def add_employee_with_ccp(self, full_name, ccp=None, role=None,
                              marital_status=None, children=None,
                              contract_type=None, status_change=None,
                              change_date=None, notes=None):
        query = '''INSERT INTO employees
                   (full_name, ccp, role, marital_status, children,
                    contract_type, status_change, change_date, notes)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)'''
        self.conn.execute(query, (full_name, ccp, role or 'عامل',
                                  marital_status, children, contract_type,
                                  status_change, change_date, notes))
        self.conn.commit()  
     
    def insert_default_data(self):
        if not self.get_company_info().empty:
            self.insert_default_company_info()   

    def get_all_financial_data(self, amount_type: str, month: int) -> pd.DataFrame:
        query = """
            SELECT 
                e.id AS emp_id,
                e.full_name,
                f.amount_type,
                f.month,
                COALESCE(f.amount, 0) AS amount,
                COALESCE(f.tax, 0) AS tax,
                COALESCE(fl.amount_manual, 0) AS amount_manual,
                COALESCE(fl.tax_manual, 0) AS tax_manual
            FROM employees e
            LEFT JOIN financial_data f 
                ON e.id = f.emp_id 
                AND f.amount_type = ? 
                AND f.month = ?
            LEFT JOIN financial_flags fl 
                ON f.emp_id = fl.emp_id 
                AND f.amount_type = fl.amount_type 
                AND f.month = fl.month
        """
        return pd.read_sql(query, self.conn, params=(amount_type, month))
        
    def get_all_employees(self) -> pd.DataFrame:
        """
        استرجاع جميع الموظفين من قاعدة البيانات.

        Returns:
            pd.DataFrame: إطار بيانات يحتوي على معلومات الموظفين.
        """
        return pd.read_sql("SELECT * FROM employees", self.conn)

    def get_financial_data(self, emp_id: int, month: int, amount_type: str) -> pd.DataFrame:
        query = """
           SELECT f.emp_id, f.amount_type, f.month, 
                  f.amount, f.tax, 
                  COALESCE(fl.amount_manual, 0) as amount_manual, 
                  COALESCE(fl.tax_manual, 0) as tax_manual
        FROM financial_data f
        LEFT JOIN financial_flags fl 
            ON f.emp_id = fl.emp_id AND f.amount_type = fl.amount_type AND f.month = fl.month
        WHERE f.emp_id = ? AND f.month = ? AND f.amount_type = ?
        """
        return pd.read_sql(query, self.conn, params=(emp_id, month, amount_type))

    def update_employee(self, emp_id: int, marital_status: str, children: str,
                    contract_type: str, status_change: str, change_date: str, notes: str):
        query = """
            UPDATE employees
            SET marital_status = ?,
            children = ?,
            contract_type = ?,
            status_change = ?,
            change_date = ?,
            notes = ?
            WHERE id = ?
        """
        self.conn.execute(query, (marital_status, children, contract_type, status_change, change_date, notes, emp_id))
        self.conn.commit()

    def update_employees_bulk(self, employees_data):
        """
        تحديث بيانات الموظفين الثابتة دفعة واحدة.
        employees_data: قائمة من الـ tuples لكل موظف،
        كل tuple يحتوي على (marital_status, children, contract_type, status_change, change_date, notes, emp_id)
        """
        query = """
            UPDATE employees 
            SET marital_status = ?,
            children = ?,
            contract_type = ?,
            status_change = ?,
            change_date = ?,
            notes = ?
            WHERE id = ?
        """
        self.conn.execute("BEGIN TRANSACTION;")
        self.conn.executemany(query, employees_data)
        self.conn.commit()

    def save_all_financial_data_bulk(self, data):
        """
        حفظ جميع البيانات المالية دفعة واحدة باستخدام `executemany()` مع `TRANSACTION`.
        """
        query = '''INSERT OR REPLACE INTO financial_data (emp_id, amount_type, month, amount, tax)
               VALUES (?, ?, ?, ?, ?)'''
        try:
            self.conn.execute("BEGIN TRANSACTION;")  # ⏳ بدء المعاملة
            self.conn.executemany(query, data)
            self.conn.commit()  # ✅ تنفيذ التغييرات دفعة واحدة
            print("✅ تم حفظ جميع البيانات بسرعة!")
        except Exception as e:
            self.conn.rollback()  # ❌ إلغاء التغييرات في حالة الخطأ
            print(f"❌ خطأ أثناء الحفظ: {str(e)}")

   
    def get_company_info(self) -> pd.DataFrame:
        """
        استرجاع معلومات المؤسسة.

        Returns:
            pd.DataFrame: إطار بيانات يحتوي على معلومات المؤسسة.
        """
        query = "SELECT * FROM company_info LIMIT 1"
        return pd.read_sql(query, self.conn)
        
    def delete_all_data(self):
        """حذف جميع البيانات من جميع الجداول (بما في ذلك sqlite_sequence)"""
        try:
            self.conn.execute("BEGIN TRANSACTION;")
            
            # حذف البيانات من الجداول العادية
            self.conn.execute("DELETE FROM employees;")
            self.conn.execute("DELETE FROM financial_data;")
            self.conn.execute("DELETE FROM financial_flags;")
            
            # إعادة تعيين sqlite_sequence (اختياري - اقرأ التحذيرات أدناه)
            self.conn.execute("DELETE FROM sqlite_sequence;")
            
            self.conn.commit()
            return True
        except Exception as e:
            self.conn.rollback()
            print(f"❌ فشل الحذف: {str(e)}")
            return False 

    def get_monthly_totals(self):
        """إرجاع المجاميع الشهرية للمبالغ والضرائب لكل شهر من جانفي إلى ديسمبر"""
        try:
            query = """
            SELECT month, SUM(amount) as total_amount, SUM(tax) as total_tax
            FROM financial_data
            GROUP BY month
            ORDER BY month;
            """
            return pd.read_sql(query, self.conn)  # إرجاع النتائج كـ DataFrame

        except Exception as e:
           print(f"❌ خطأ أثناء جلب المجاميع الشهرية: {str(e)}")
           return pd.DataFrame(columns=["month", "total_amount", "total_tax"])

    def get_employees(self):
        """إرجاع قائمة الموظفين من قاعدة البيانات"""
        try:
            query = """
            SELECT id, full_name, marital_status, children, status_change, change_date, notes, contract_type
            FROM employees
            ORDER BY id;
            """
            return pd.read_sql(query, self.conn)  # إرجاع النتائج كـ DataFrame

        except Exception as e:
            print(f"❌ خطأ أثناء جلب بيانات الموظفين: {str(e)}")
            return pd.DataFrame(columns=["id", "full_name", "marital_status", "children",
                                     "status_change", "change_date", "notes", "contract_type"])

    def update_company_info(self, data):
        """
        تحديث معلومات المؤسسة في قاعدة البيانات.
        """
        try:
            query = """UPDATE company_info SET
                       tax_id = ?, denomination = ?, activity = ?, address = ?,
                       city = ?, commune = ?, state = ?, inspection = ?, art_imp = ?, year = ?"""
        
            self.conn.execute(query, tuple(data.values()))
            self.conn.commit()
            print("✅ تم تحديث بيانات المؤسسة بنجاح!")
    
        except Exception as e:
            print(f"❌ خطأ أثناء تحديث البيانات: {str(e)}")

    def insert_default_company_info(self):
        """
        إدخال بيانات المؤسسة إذا لم تكن موجودة مسبقًا.
        """
        cursor = self.conn.execute("SELECT COUNT(*) FROM company_info")
        count = cursor.fetchone()[0]

        if count == 0:  # إذا لم تكن هناك بيانات، قم بإدخال القيم الافتراضية
            insert_query = """INSERT INTO company_info 
                          (tax_id, denomination, activity, address, city, commune, state, inspection, art_imp, year)
                          VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)"""
                          
            default_data = ("123456789", "جماعة محلية", "جماعة محلية", "شارع الشهيدين عموري", "المدية", "بلدية الحوضان", 
                           "المدية", "تابلاط", "IRG", "2025")

            self.conn.execute(insert_query, default_data)
            self.conn.commit()
            print("✅ تم إدخال بيانات المؤسسة الافتراضية بنجاح!")
        else:
            print("✅ بيانات المؤسسة موجودة بالفعل.")

    def update_company_info(self, data):
        """
        تحديث معلومات المؤسسة في قاعدة البيانات.
        """
        query = """UPDATE company_info SET
                tax_id = ?, denomination = ?, activity = ?, address = ?,
                city = ?, commune = ?, state = ?, inspection = ?, art_imp = ?, year = ?"""
        self.conn.execute(query, tuple(data.values()))
        self.conn.commit()
        print("✅ تم تحديث بيانات المؤسسة بنجاح!")

    def add_employee(self, full_name: str, marital_status: Optional[str], children: Optional[str],
                     contract_type: Optional[str], status_change: Optional[str],
                     change_date: Optional[str], notes: Optional[str]):
        """
        إضافة موظف جديد إلى قاعدة البيانات.

        Args:
            full_name (str): الاسم الكامل.
            marital_status (Optional[str]): الحالة الاجتماعية.
            children (Optional[str]): عدد الأبناء.
            contract_type (Optional[str]): نوع العقد.
            status_change (Optional[str]): تغيير الحالة.
            change_date (Optional[str]): تاريخ التغيير.
            notes (Optional[str]): ملاحظات.
        """
        query = '''INSERT INTO employees
                    (full_name, marital_status, children, contract_type, status_change, change_date, notes)
                    VALUES (?, ?, ?, ?, ?, ?, ?)'''
        self.conn.execute(query, (full_name, marital_status, children, contract_type, status_change, change_date, notes))
        self.conn.commit()

    # في ملف database.py داخل كلاس Database
    def delete_employee(self, emp_id: int):
        """
        حذف موظف من قاعدة البيانات.
        
        Args:
            emp_id (int): معرف الموظف.
        """
        try:
            self.conn.execute("BEGIN TRANSACTION;")
            # 1. حذف السجلات من الجداول التابعة أولًا
            self.conn.execute("DELETE FROM financial_flags WHERE emp_id = ?", (emp_id,))
            self.conn.execute("DELETE FROM financial_data WHERE emp_id = ?", (emp_id,))
            # 2. حذف السجل الرئيسي من employees
            self.conn.execute("DELETE FROM employees WHERE id = ?", (emp_id,))
            self.conn.commit()
            print(f"✅ تم حذف الموظف {emp_id} بنجاح!")
        except sqlite3.Error as e:
            self.conn.rollback()
            print(f"❌ فشل حذف الموظف {emp_id}: {str(e)}")
            raise

    def add_employees_bulk(self, employees: List[Tuple[str, Optional[str], Optional[str], Optional[str], Optional[str], Optional[str], Optional[str]]]):
        """
        إضافة مجموعة من الموظفين إلى قاعدة البيانات دفعة واحدة.

        Args:
             employees (List[Tuple[str, Optional[str], Optional[str], Optional[str], Optional[str], Optional[str], Optional[str]]]): قائمة تحتوي على بيانات الموظفين.
        """
        query = '''INSERT INTO employees
                (full_name, marital_status, children, contract_type, status_change, change_date, notes)
                VALUES (?, ?, ?, ?, ?, ?, ?)'''
    
        try:
            print("🔄 جاري إدخال البيانات إلى قاعدة البيانات...")
        
            # التحقق من البيانات قبل الإدخال
            for emp in employees:
                print(f"📝 إضافة الموظف: {emp}")  

            self.conn.executemany(query, employees)
            self.conn.commit()

            print("✅ تم الإدخال بنجاح!")
    
        except sqlite3.IntegrityError as e:
           print(f"❌ خطأ في سلامة البيانات (IntegrityError): {str(e)}")
        except sqlite3.OperationalError as e:
           print(f"❌ خطأ تشغيلي (OperationalError): {str(e)}")
        except Exception as e:
           print(f"❌ خطأ غير متوقع أثناء إدخال البيانات: {str(e)}")

    # 🟢 (1) جلب جميع البيانات المالية دفعة واحدة
    def get_all_employees_with_financial_data(self):
        try:
            query = """
            SELECT e.id AS emp_id, e.full_name, e.marital_status, e.children, 
                   e.contract_type, e.status_change, e.change_date, e.notes,
                   f.month, f.amount_type, f.amount, f.tax
            FROM employees e
            LEFT JOIN financial_data f ON e.id = f.emp_id
            ORDER BY e.id, f.month
            """
            return pd.read_sql(query, self.conn)
        except Exception as e:
            print(f"❌ خطأ عند جلب بيانات الموظفين: {e}")
            return pd.DataFrame()

    # 🟢 (2) جلب المجاميع المالية لكل الأشهر دفعة واحدة
    def get_all_financial_totals(self):
        try:
            query = """
            SELECT month, 
                   SUM(amount) as total_salary, 
                   SUM(tax) as total_tax, 
                   SUM(CASE WHEN amount_type = 'الأجر الخاضع' THEN amount ELSE 0 END) AS total_base_salary,
                   SUM(CASE WHEN amount_type = 'الأجر الخاضع' AND tax = 0 THEN amount ELSE 0 END) AS exempt_base_salary,
                   SUM(CASE WHEN amount_type IN ('المردودية', 'مخلفات الراتب', 'مخلفات المردودية') THEN amount ELSE 0 END) AS total_other_salaries,
                   SUM(CASE WHEN amount_type IN ('المردودية', 'مخلفات الراتب', 'مخلفات المردودية') THEN tax ELSE 0 END) AS total_other_taxes
            FROM financial_data
            GROUP BY month
            ORDER BY month
            """
            return pd.read_sql(query, self.conn)
        except Exception as e:
            print(f"❌ خطأ عند جلب المجاميع المالية: {e}")
            return pd.DataFrame()

    # 🟢 (3) جلب معلومات المؤسسة
    def get_company_info(self):
        try:
            query = "SELECT * FROM company_info LIMIT 1"
            return pd.read_sql(query, self.conn)
        except Exception as e:
            print(f"❌ خطأ عند جلب معلومات المؤسسة: {e}")
            return pd.DataFrame()

    # 🟢 (4) جلب جميع الموظفين بدون بيانات مالية
    def get_all_employees(self):
        try:
            return pd.read_sql("SELECT * FROM employees", self.conn)
        except Exception as e:
            print(f"❌ خطأ عند جلب قائمة الموظفين: {e}")
            return pd.DataFrame()

    # 🟢 (5) جلب مجموع الأجر الخاضع المعفى من الضرائب
    def get_exempt_salary_total(self):
        try:
            query = "SELECT SUM(amount) as exempt_salary_total FROM financial_data WHERE amount_type = 'الأجر الخاضع' AND tax = 0"
            result = self.conn.execute(query).fetchone()
            return result["exempt_salary_total"] if result else 0
        except Exception as e:
            print(f"❌ خطأ عند جلب الأجر الخاضع المعفى من الضريبة: {e}")
            return 0

    # 🟢 (6) جلب المجاميع حسب نوع المبلغ
    def get_totals_by_amount_type(self, amount_type):
        try:
            query = "SELECT SUM(amount) as total_amount, SUM(tax) as total_tax FROM financial_data WHERE amount_type = ?"
            return self.conn.execute(query, (amount_type,)).fetchone()
        except Exception as e:
            print(f"❌ خطأ عند جلب المجاميع لنوع {amount_type}: {e}")
            return {"total_amount": 0, "total_tax": 0}
    def get_total_amount_for_month(self, month: int) -> float:
        """
        حساب مجموع المبالغ المالية لشهر معين.
        
        Args:
            month (int): رقم الشهر (1-12)
            
        Returns:
            float: المجموع أو 0.0 إذا لم يوجد بيانات
        """
        try:
            query = "SELECT SUM(amount) as total FROM financial_data WHERE month = ?"
            result = self.conn.execute(query, (month,)).fetchone()
            return result[0] if result[0] else 0.0
        except Exception as e:
            print(f"❌ خطأ في حساب مجموع المبالغ للشهر {month}: {e}")
            return 0.0
    def get_total_tax_for_month(self, month: int) -> float:
        """
        حساب مجموع الضرائب لشهر معين.
        
        Args:
            month (int): رقم الشهر (1-12)
            
        Returns:
            float: المجموع أو 0.0 إذا لم يوجد بيانات
        """
        try:
            query = "SELECT SUM(tax) as total FROM financial_data WHERE month = ?"
            result = self.conn.execute(query, (month,)).fetchone()
            return result[0] if result[0] else 0.0
        except Exception as e:
            print(f"❌ خطأ في حساب الضرائب للشهر {month}: {e}")
            return 0.0

    def get_total_amount(self) -> float:
        """
        حساب مجموع جميع المبالغ المالية بغض النظر عن الشهر.
        
        Returns:
            float: المجموع أو 0.0 إذا لم يوجد بيانات
        """
        try:
            query = "SELECT SUM(amount) as total FROM financial_data"
            result = self.conn.execute(query).fetchone()
            return result[0] if result[0] else 0.0
        except Exception as e:
            print(f"❌ خطأ في حساب مجموع المبالغ الكلي: {e}")
            return 0.0

    def get_exempt_base_salary_total(self) -> float:
        """
        حساب مجموع الأجر الخاضع المعفى من الضريبة.
        
        Returns:
            float: المجموع أو 0.0 إذا لم يوجد بيانات
        """
        try:
            query = "SELECT SUM(amount) as total FROM financial_data WHERE amount_type = 'الأجر الخاضع' AND tax = 0"
            result = self.conn.execute(query).fetchone()
            return result[0] if result[0] else 0.0
        except Exception as e:
            print(f"❌ خطأ في حساب الأجر المعفى: {e}")
            return 0.0

    def get_company_year(self) -> str:
        """
        استرجاع سنة البيانات من معلومات المؤسسة.
        
        Returns:
            str: السنة أو سلسلة فارغة إذا لم توجد بيانات
        """
        try:
            query = "SELECT year FROM company_info LIMIT 1"
            result = self.conn.execute(query).fetchone()
            return result[0] if result else ""
        except Exception as e:
            print(f"❌ خطأ في جلب سنة المؤسسة: {e}")
            return ""
      
