# -*- coding: utf-8 -*-
"""يحوّل g29_app.html الأصلي إلى web/index.html المتصل بالخادم."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / 'g29_app.html'
OUT = ROOT / 'src' / 'web' / 'index.html'


def must(html, old, new, label):
    if old not in html:
        raise SystemExit(f"❌ فشل التعديل: {label}\n"
                         f"   البحث عن:\n{old[:200]}\n")
    return html.replace(old, new, 1)


def main():
    if not SRC.exists():
        raise SystemExit(f"❌ الملف المصدر غير موجود: {SRC}")
    if OUT.exists() and '_pushToServer' in OUT.read_text(encoding='utf-8'):
        print(f"✅ {OUT} مُعالَج مسبقاً — تخطيت.")
        return

    OUT.parent.mkdir(parents=True, exist_ok=True)
    html = SRC.read_text(encoding='utf-8')
    print(f"📖 قراءة: {SRC} ({len(html)} حرف)")

    # ═══ 1. RGB vars for color-mix fallback ═══
    html = must(html,
        '  --mono:"SFMono-Regular",Consolas,"Liberation Mono",Menlo,monospace;\n',
        '  --mono:"SFMono-Regular",Consolas,"Liberation Mono",Menlo,monospace;\n'
        '  --panel-rgb:255,255,255; --brand-rgb:15,118,110;\n'
        '  --line-rgb:227,233,242; --good-rgb:15,157,88; --bad-rgb:220,38,38;\n',
        '1a. RGB variables (:root)')

    html = must(html,
        '  --good-soft:#10322a; --bad-soft:#3a1414; --shadow:0 12px 30px rgba(0,0,0,.4);\n',
        '  --good-soft:#10322a; --bad-soft:#3a1414; --shadow:0 12px 30px rgba(0,0,0,.4);\n'
        '  --panel-rgb:17,26,43; --brand-rgb:45,212,191;\n'
        '  --line-rgb:30,43,66; --good-rgb:15,157,88; --bad-rgb:220,38,38;\n',
        '1b. RGB variables (dark)')

    # ═══ 2. Replace color-mix (Win7/older Edge) ═══
    replaces = [
        ('color-mix(in srgb, var(--panel) 88%, transparent)',
         'rgba(var(--panel-rgb), 0.88)'),
        ('color-mix(in srgb,var(--good) 25%, transparent)',
         'rgba(var(--good-rgb), 0.25)'),
        ('color-mix(in srgb,var(--brand) 45%,var(--line))',
         'rgba(var(--brand-rgb), 0.45)'),
        ('color-mix(in srgb,var(--brand) 15%,transparent)',
         'rgba(var(--brand-rgb), 0.15)'),
        ('color-mix(in srgb,var(--brand) 5%,transparent)',
         'rgba(var(--brand-rgb), 0.05)'),
        ('color-mix(in srgb,var(--brand) 10%,transparent)',
         'rgba(var(--brand-rgb), 0.10)'),
        ('color-mix(in srgb,var(--line) 65%,transparent)',
         'rgba(var(--line-rgb), 0.65)'),
    ]
    for old, new in replaces:
        if old in html:
            html = html.replace(old, new)
    print("✅ 2. color-mix → rgba")

    # ═══ 3. Replace saveState ═══
    old_save = (
        "function saveState(){\n"
        "  try { localStorage.setItem(STORAGE_KEY, JSON.stringify(state)); flashSaved(); }\n"
        "  catch (e) { toast('تعذّر الحفظ المحلي: ' + e.message); }\n"
        "}"
    )
    new_save = r"""let _saveTimer=null,_pendingSave=false;
async function _pushToServer(){
  if(!_pendingSave)return; _pendingSave=false;
  try{
    var r=await fetch('/api/entries/bulk',{method:'POST',
      headers:{'Content-Type':'application/json'},
      body:JSON.stringify({entries:state.entries,year:state.year})});
    if(!r.ok)throw new Error('HTTP '+r.status);
  }catch(e){console.error('sync',e);_pendingSave=true;setTimeout(_pushToServer,4000);}
}
function saveState(){
  try{localStorage.setItem(STORAGE_KEY,JSON.stringify(state));}catch(e){}
  flashSaved();
  _pendingSave=true;clearTimeout(_saveTimer);
  _saveTimer=setTimeout(_pushToServer,600);
}
async function loadStateFromServer(){
  try{
    var r=await fetch('/api/state');
    if(!r.ok)throw new Error('HTTP '+r.status);
    var d=await r.json();
    if(!d.ok)throw new Error(d.error||'unknown');
    state={
      version:1, year:d.year||2026,
      company:d.company||defaultState().company,
      employees:(d.employees||[]).map(function(e){return {
        id:String(e.id),name:e.name||'',sit:e.sit||'أعزب',
        kids:e.kids,contract:e.contract||'',change:e.change||'',
        cdate:e.cdate||'',notes:e.notes||'',ccp:e.ccp||''
      };}),
      types:d.types||defaultState().types,
      entries:d.entries||{},
      tax:defaultState().tax
    };
    return true;
  }catch(e){console.warn('server load failed',e);loadState();return false;}
}"""
    html = must(html, old_save, new_save, '3. saveState')

    # ═══ 4. Replace boot ═══
    old_boot = (
        "function boot(){\n"
        "  loadState();\n"
        "  try {\n"
        "    var th = localStorage.getItem('g29_theme');\n"
        "    if (th === 'dark'){ document.body.dataset.theme = 'dark'; $('#themeBtn').textContent = '☀️'; }\n"
        "  } catch (e) {}\n"
        "  $('#yearInput').value = state.year;\n"
        "  fillSelects();\n"
        "  bindEvents();\n"
        "  showTab('board');\n"
        "}"
    )
    new_boot = (
        "async function boot(){\n"
        "  await loadStateFromServer();\n"
        "  try {\n"
        "    var th = localStorage.getItem('g29_theme');\n"
        "    if (th === 'dark'){ document.body.dataset.theme = 'dark'; $('#themeBtn').textContent = '☀️'; }\n"
        "  } catch (e) {}\n"
        "  $('#yearInput').value = state.year;\n"
        "  fillSelects();\n"
        "  bindEvents();\n"
        "  showTab('board');\n"
        "}"
    )
    html = must(html, old_boot, new_boot, '4. boot → async')

    # ═══ 5. PDF button in G29 toolbar ═══
    old_g29 = '<button class="btn" id="btnPrint">🖨️ طباعة / PDF</button>'
    new_g29 = (old_g29 + '\n'
               '          <button class="btn primary" id="btnGeneratePdf">'
               '📄 توليد PDF الرسمي</button>')
    html = must(html, old_g29, new_g29, '5. PDF button')

    # ═══ 6. Smart import button in people toolbar ═══
    old_emp = '<button class="btn primary" id="btnAddEmp">➕ إضافة عامل</button>'
    new_emp = (old_emp + '\n'
               '          <label class="btn" style="cursor:pointer">'
               '📥 استيراد ذكي (CCP)'
               '<input type="file" id="fileSmartExcel" accept=".xlsx,.xls" hidden></label>')
    html = must(html, old_emp, new_emp, '6. Smart import button')

    # ═══ 7. Event handlers (insert before // modal) ═══
    old_hook = "  // modal\n  $('#modalOk').addEventListener('click'"
    new_hook = r"""  // ═══ PDF + Smart Import (injected) ═══
  var _pdfBtn=document.getElementById('btnGeneratePdf');
  if(_pdfBtn){_pdfBtn.addEventListener('click',async function(){
    var o=this.innerHTML;this.disabled=true;this.innerHTML='⏳ جاري التوليد...';
    try{
      await _pushToServer();
      var r=await fetch('/api/generate-pdf',{method:'POST'});
      var d=await r.json();if(!d.ok)throw new Error(d.error);
      toast('✅ تم توليد PDF وفتحه');
    }catch(e){toast('❌ '+e.message);}
    finally{this.disabled=false;this.innerHTML=o;}
  });}
  var _sImp=document.getElementById('fileSmartExcel');
  if(_sImp){_sImp.addEventListener('change',async function(){
    var f=this.files[0];if(!f)return;
    var fd=new FormData();fd.append('file',f);this.value='';
    try{
      var r=await fetch('/api/import-excel',{method:'POST',body:fd});
      var d=await r.json();if(!d.ok)throw new Error(d.error);
      var t=d.rows.length,m=d.rows.filter(function(x){return x.matched_id;}).length;
      if(!confirm('📊 '+t+' صف | ✅ '+m+' مطابق | ❌ '+(t-m)+
        '\n\nتطبيق على الشهر الحالي؟'))return;
      var tid=currentEntryType(),mo=currentEntryMonth(),cnt=0;
      d.rows.forEach(function(row){
        if(!row.matched_id)return;
        setEntry(row.matched_id,tid,mo,{
          a:row.amount,t:row.tax,
          am:row.amount?1:0,tm:row.tax?1:0});
        cnt++;
      });
      saveState();renderEntry();
      toast('✅ طُبِّق على '+cnt+' موظف');
    }catch(e){toast('❌ '+e.message);}
  });}
  // modal
  $('#modalOk').addEventListener('click'"""
    html = must(html, old_hook, new_hook, '7. Event handlers')

    OUT.write_text(html, encoding='utf-8')
    print(f"✅ كُتب: {OUT}")
    print(f"   الحجم: {len(html)} حرف")


if __name__ == '__main__':
    main()