# -*- coding: utf-8 -*-
"""Flask API — جسر بين HTML وقاعدة البيانات و PDF."""
import os, sys, time, shutil, tempfile, logging
import pandas as pd
from flask import Flask, jsonify, request, send_file, send_from_directory

BASE_DIR = getattr(sys, '_MEIPASS', os.path.abspath(os.path.dirname(__file__)))
WEB_DIR = os.path.join(BASE_DIR, 'web')
log = logging.getLogger(__name__)

TYPE_NAMES = {
    't_base':   'الأجر الخاضع',
    't_prime':  'المردودية',
    't_arrier': 'مخلفات الراتب',
    't_arrpri': 'مخلفات المردودية',
}
NAME_TO_ID = {v: k for k, v in TYPE_NAMES.items()}


def create_app():
    app = Flask(__name__, static_folder=WEB_DIR, static_url_path='/static')
    app.config['JSON_AS_ASCII'] = False
    app.config['JSON_SORT_KEYS'] = False

    from database import Database
    db = Database()

    # ═══════════════ الواجهة ═══════════════
    @app.route('/')
    def index():
        return send_from_directory(WEB_DIR, 'index.html')

    # ═══════════════ حالة كاملة ═══════════════
    @app.route('/api/state')
    def api_state():
        try:
            emp_df = db.get_all_employees()
            employees = []
            for _, e in emp_df.iterrows():
                employees.append({
                    'id': str(int(e['id'])),
                    'name': e['full_name'] or '',
                    'sit': e['marital_status'] or 'أعزب',
                    'kids': int(e['children']) if e.get('children') is not None else 0,
                    'contract': e['contract_type'] or '',
                    'change': e['status_change'] or '',
                    'cdate': str(e['change_date'] or ''),
                    'notes': e['notes'] or '',
                    'ccp': str(e.get('ccp') or '') if 'ccp' in e else '',
                })

            company_df = db.get_company_info()
            company, year = {}, 2026
            if not company_df.empty:
                row = company_df.iloc[0]
                for k in ['tax_id', 'denomination', 'activity', 'address', 'city',
                          'commune', 'state', 'inspection', 'art_imp', 'year']:
                    company[k] = str(row.get(k) or '')
                try:
                    year = int(company.get('year') or 2026)
                except Exception:
                    year = 2026

            entries = {}
            flags = {}
            try:
                for r in db.conn.execute(
                    "SELECT emp_id, amount_type, month, amount_manual, tax_manual "
                    "FROM financial_flags"
                ):
                    flags[(r[0], r[1], r[2])] = (r[3] or 0, r[4] or 0)

                for r in db.conn.execute(
                    "SELECT emp_id, amount_type, month, amount, tax "
                    "FROM financial_data WHERE amount > 0 OR tax > 0"
                ):
                    emp_id, atype, month, amt, tax = r
                    tid = NAME_TO_ID.get(atype)
                    if not tid:
                        continue
                    key = f"{emp_id}|{tid}|{month}|{year}"
                    am, tm = flags.get((emp_id, atype, month), (0, 0))
                    entries[key] = {'a': float(amt or 0), 't': float(tax or 0),
                                    'am': int(am), 'tm': int(tm)}
            except Exception as e:
                log.warning(f"entries load: {e}")

            return jsonify({
                'ok': True,
                'employees': employees,
                'company': company,
                'entries': entries,
                'year': year,
                'types': [
                    {'id': 't_base',   'name': 'الأجر الخاضع',    'group': 'base'},
                    {'id': 't_prime',  'name': 'المردودية',        'group': 'other'},
                    {'id': 't_arrier', 'name': 'مخلفات الراتب',    'group': 'other'},
                    {'id': 't_arrpri', 'name': 'مخلفات المردودية', 'group': 'other'},
                ],
            })
        except Exception as e:
            log.exception("state error")
            return jsonify({'ok': False, 'error': str(e)}), 500

    # ═══════════════ حفظ الحجوزات ═══════════════
    @app.route('/api/entries/bulk', methods=['POST'])
    def api_save_entries():
        try:
            data = request.get_json() or {}
            entries = data.get('entries', {})
            db.conn.execute("BEGIN TRANSACTION")
            for key, val in entries.items():
                parts = key.split('|')
                if len(parts) != 4:
                    continue
                emp_id, type_id, month, _y = parts
                tname = TYPE_NAMES.get(type_id)
                if not tname:
                    continue
                amt = float(val.get('a') or 0)
                tax = float(val.get('t') or 0)
                db.conn.execute(
                    "INSERT OR REPLACE INTO financial_data "
                    "(emp_id, amount_type, month, amount, tax) VALUES (?, ?, ?, ?, ?)",
                    (int(emp_id), tname, int(month), amt, tax))
                db.conn.execute(
                    "INSERT OR REPLACE INTO financial_flags "
                    "(emp_id, amount_type, month, amount_manual, tax_manual) "
                    "VALUES (?, ?, ?, ?, ?)",
                    (int(emp_id), tname, int(month),
                     int(val.get('am') or 0), int(val.get('tm') or 0)))
            db.conn.commit()
            return jsonify({'ok': True})
        except Exception as e:
            try: db.conn.rollback()
            except Exception: pass
            log.exception("save entries")
            return jsonify({'ok': False, 'error': str(e)}), 500

    # ═══════════════ إضافة موظف ═══════════════
    @app.route('/api/employees', methods=['POST'])
    def api_add_employee():
        try:
            d = request.json or {}
            name = (d.get('name') or '').strip()
            if not name:
                return jsonify({'ok': False, 'error': 'الاسم إجباري'}), 400
            has_ccp = _has_ccp(db)
            if has_ccp:
                db.conn.execute(
                    "INSERT INTO employees (full_name, ccp, role, marital_status, "
                    "children, contract_type, status_change, change_date, notes) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (name, (d.get('ccp') or '').strip().upper() or None,
                     'عامل', d.get('sit'), d.get('kids'), d.get('contract'),
                     d.get('change'), d.get('cdate'), d.get('notes')))
            else:
                db.add_employee(name, d.get('sit'), d.get('kids'),
                                d.get('contract'), d.get('change'),
                                d.get('cdate'), d.get('notes'))
            db.conn.commit()
            return jsonify({'ok': True,
                            'id': db.conn.execute(
                                "SELECT last_insert_rowid()").fetchone()[0]})
        except Exception as e:
            log.exception("add employee")
            return jsonify({'ok': False, 'error': str(e)}), 500

    @app.route('/api/employees/<int:emp_id>', methods=['PUT', 'DELETE'])
    def api_employee(emp_id):
        try:
            if request.method == 'DELETE':
                db.delete_employee(emp_id)
                return jsonify({'ok': True})
            d = request.json or {}
            has_ccp = _has_ccp(db)
            if has_ccp:
                db.conn.execute(
                    "UPDATE employees SET full_name=?, ccp=?, marital_status=?, "
                    "children=?, contract_type=?, status_change=?, change_date=?, "
                    "notes=? WHERE id=?",
                    ((d.get('name') or '').strip(),
                     (d.get('ccp') or '').strip().upper() or None,
                     d.get('sit'), d.get('kids'), d.get('contract'),
                     d.get('change'), d.get('cdate'), d.get('notes'), emp_id))
            else:
                db.conn.execute(
                    "UPDATE employees SET full_name=?, marital_status=?, children=?, "
                    "contract_type=?, status_change=?, change_date=?, notes=? WHERE id=?",
                    ((d.get('name') or '').strip(), d.get('sit'), d.get('kids'),
                     d.get('contract'), d.get('change'), d.get('cdate'),
                     d.get('notes'), emp_id))
            db.conn.commit()
            return jsonify({'ok': True})
        except Exception as e:
            log.exception("employee ops")
            return jsonify({'ok': False, 'error': str(e)}), 500

    # ═══════════════ المؤسسة ═══════════════
    @app.route('/api/company', methods=['PUT'])
    def api_company():
        try:
            db.update_company_info(request.json or {})
            return jsonify({'ok': True})
        except Exception as e:
            return jsonify({'ok': False, 'error': str(e)}), 500

    # ═══════════════ استيراد Excel ذكي ═══════════════
    @app.route('/api/import-excel', methods=['POST'])
    def api_import_excel():
        if 'file' not in request.files:
            return jsonify({'ok': False, 'error': 'لا يوجد ملف'}), 400
        tmp = tempfile.NamedTemporaryFile(delete=False, suffix='.xlsx')
        try:
            request.files['file'].save(tmp.name)
            tmp.close()
            df_raw = pd.read_excel(tmp.name, header=None, dtype=str)
            hidx = _detect_header(df_raw)
            df = pd.read_excel(tmp.name, header=hidx)
            df.columns = [str(c).strip() for c in df.columns]
            mapping = _auto_detect_columns(df.columns.tolist())

            from helpers import find_best_match
            employees = db.get_all_employees()
            rows = []
            for _, row in df.iterrows():
                def cell(k):
                    col = mapping.get(k)
                    if not col: return ''
                    v = row.get(col)
                    return '' if pd.isna(v) else str(v).strip()

                ccp = cell('ccp').upper().replace(' ', '')
                name = cell('name')
                if not ccp and not name:
                    continue
                amount = _parse_num(row.get(mapping.get('amount'))
                                    if mapping.get('amount') else 0)
                tax = _parse_num(row.get(mapping.get('tax'))
                                 if mapping.get('tax') else 0)

                matched, note, conf = None, '🔴 غير موجود', 0.0
                if ccp and 'ccp' in employees.columns:
                    m = employees[employees['ccp'].fillna('').astype(str)
                                  .str.upper().str.replace(' ', '') == ccp]
                    if not m.empty:
                        matched = int(m.iloc[0]['id'])
                        note, conf = '🟢 CCP', 1.0
                if matched is None and name:
                    eid, score = find_best_match(name, employees)
                    if eid:
                        matched, conf = int(eid), score
                        note = '🟡 اسم' if score >= 0.95 else f'🟠 {int(score*100)}%'

                rows.append({'ccp': ccp, 'name': name, 'amount': amount,
                             'tax': tax, 'matched_id': matched,
                             'note': note, 'confidence': conf})

            return jsonify({'ok': True, 'rows': rows, 'mapping': mapping,
                            'headers': df.columns.tolist(),
                            'header_row': hidx + 1})
        except Exception as e:
            log.exception("import excel")
            return jsonify({'ok': False, 'error': str(e)}), 500
        finally:
            try: os.unlink(tmp.name)
            except Exception: pass

    # ═══════════════ توليد PDF ═══════════════
    @app.route('/api/generate-pdf', methods=['POST'])
    def api_generate_pdf():
        try:
            home = os.path.expanduser('~')
            out_dir = os.path.join(home, 'Documents', 'G29_Reports')
            os.makedirs(out_dir, exist_ok=True)
            out_path = os.path.join(out_dir, f'G29_{int(time.time())}.pdf')

            from pdf_filler import PDFFiller
            PDFFiller(db.db_path).generate_report(out_path)

            if os.name == 'nt':
                try: os.startfile(out_path)
                except Exception: pass

            return jsonify({'ok': True, 'path': out_path})
        except Exception as e:
            log.exception("pdf")
            return jsonify({'ok': False, 'error': str(e)}), 500

    # ═══════════════ نسخة احتياطية ═══════════════
    @app.route('/api/backup')
    def api_backup():
        tmp = tempfile.NamedTemporaryFile(delete=False, suffix='.db')
        tmp.close()
        shutil.copy(db.db_path, tmp.name)
        return send_file(tmp.name, as_attachment=True,
                         download_name=f'g29_backup_{int(time.time())}.db')

    return app


# ═══════════════ أدوات ═══════════════
def _has_ccp(db):
    try:
        cols = [r[1] for r in db.conn.execute("PRAGMA table_info(employees)").fetchall()]
        return 'ccp' in cols
    except Exception:
        return False


def _detect_header(df_raw):
    kws = ['ccp', 'اسم', 'nom', 'name', 'مبلغ', 'montant', 'salaire',
           'irg', 'ضريبة', 'impot', 'tax', 'اللقب']
    best, score = 0, 0
    for i in range(min(20, len(df_raw))):
        t = ' '.join(str(x).lower() for x in df_raw.iloc[i].values if pd.notna(x))
        s = sum(1 for kw in kws if kw in t)
        if s > score:
            score, best = s, i
    return best


def _auto_detect_columns(headers):
    patterns = {
        'ccp':    ['ccp', 'compte'],
        'name':   ['اسم', 'nom', 'name', 'اللقب'],
        'amount': ['مبلغ', 'montant', 'salaire', 'brut', 'base'],
        'tax':    ['ضريبة', 'irg', 'tax', 'impot', 'retenue'],
    }
    m = {}
    for h in headers:
        hl = h.lower()
        for k, kws in patterns.items():
            if k not in m and any(kw in hl for kw in kws):
                m[k] = h
    return m


def _parse_num(v):
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return 0.0
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).strip().replace(' ', '').replace('\u00a0', '').replace("'", '')
    s = ''.join(c for c in s if c.isdigit() or c in '.,-')
    if not s:
        return 0.0
    if ',' in s and '.' in s:
        s = (s.replace('.', '').replace(',', '.') if s.rfind(',') > s.rfind('.')
             else s.replace(',', ''))
    elif ',' in s:
        s = s.replace(',', '.') if len(s.split(',')[-1]) <= 2 else s.replace(',', '')
    try:
        return float(s)
    except ValueError:
        return 0.0