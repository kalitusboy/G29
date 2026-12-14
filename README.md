# G29 Pro — نظام التصريح الضريبي

واجهة عصرية بـ HTML + محرك بايثون لتحرير PDF الرسمي وحفظ البيانات.

## المتطلبات
- Windows 10 / 11
- Python 3.11+
- (اختياري) WebView2 — مدمج في Win10/11

## التثبيت (للمطورين)

```bash
git clone <repo>
cd G29Pro
pip install -r requirements.txt

# 1. ضع ملف g29_app.html في جذر المشروع
# 2. شغّل المُحوِّل
python tools/patch_html.py

# 3. شغّل التطبيق
cd src && python main.py