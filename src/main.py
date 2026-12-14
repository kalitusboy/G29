# -*- coding: utf-8 -*-
"""G29 Pro — نقطة الدخول (Flask + WebView)."""
import sys, os, time, webbrowser, threading, socket, logging, subprocess
import urllib.request

APP_DIR = os.path.join(os.getenv('APPDATA') or os.path.expanduser('~'), 'G29Pro')
os.makedirs(APP_DIR, exist_ok=True)
logging.basicConfig(
    filename=os.path.join(APP_DIR, 'app.log'),
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s',
    encoding='utf-8',
)
log = logging.getLogger(__name__)


def base_dir():
    """المسار الحقيقي للموارد (سواء من المصدر أو من exe)."""
    if getattr(sys, 'frozen', False):
        # مُجمَّع بـ PyInstaller
        return sys._MEIPASS
    return os.path.abspath(os.path.dirname(__file__))


def find_free_port(start=5789, tries=20):
    for port in range(start, start + tries):
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.bind(('127.0.0.1', port))
                return port
        except OSError:
            continue
    raise RuntimeError("لا يوجد منفذ حر")


def wait_server(url, timeout=20):
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            urllib.request.urlopen(url, timeout=0.5)
            return True
        except Exception:
            time.sleep(0.2)
    return False


def try_pywebview(url):
    try:
        import webview
        log.info("Opening pywebview")
        webview.create_window("G29 — نظام التصريح الضريبي", url,
                              width=1440, height=900, min_size=(1024, 700))
        webview.start()
        return True
    except Exception as e:
        log.warning(f"pywebview failed: {e}")
        return False


def try_chrome_app(url):
    candidates = [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    ]
    profile = os.path.join(APP_DIR, 'browser_profile')
    os.makedirs(profile, exist_ok=True)
    for p in candidates:
        if os.path.exists(p):
            log.info(f"Opening with {p}")
            subprocess.Popen([p, f"--app={url}", "--window-size=1440,900",
                              f"--user-data-dir={profile}",
                              "--no-first-run", "--no-default-browser-check"])
            return True
    return False


def show_error(title, message):
    """عرض رسالة خطأ (messagebox أو console)."""
    try:
        import tkinter.messagebox as mb
        mb.showerror(title, message)
    except Exception:
        print(f"ERROR [{title}]: {message}")


def main():
    log.info("=" * 50)
    log.info("Starting G29 Pro")

    # ═══ فحص الملفات بالمسار الصحيح (BASE_DIR وليس CWD) ═══
    bdir = base_dir()
    log.info(f"BASE_DIR: {bdir}")

    required_files = ['web/index.html', 'ressources/page1.png', 'ressources/page2.png']
    missing = []
    for f in required_files:
        full = os.path.join(bdir, f)
        exists = os.path.exists(full)
        log.info(f"  {'✓' if exists else '✗'} {full}")
        if not exists:
            missing.append(f)

    if missing:
        msg = "الملفات التالية مفقودة:\n" + "\n".join(f"  • {m}" for m in missing)
        msg += f"\n\nالمجلد: {bdir}"
        log.error(f"MISSING FILES: {missing}")
        show_error("ملف مفقود", msg)
        return 1

    from server import create_app
    app = create_app()
    port = find_free_port()
    url = f"http://127.0.0.1:{port}/"
    log.info(f"Server URL: {url}")

    threading.Thread(
        target=lambda: app.run(host='127.0.0.1', port=port,
                              threaded=True, debug=False, use_reloader=False),
        daemon=True,
    ).start()

    if not wait_server(url):
        log.error("Server timeout")
        show_error("خطأ", f"لم يبدأ الخادم الداخلي.\n{APP_DIR}\\app.log")
        return 1

    # ═══ اختبار سريع لـ index.html ═══
    try:
        with urllib.request.urlopen(url, timeout=3) as r:
            body = r.read(200).decode('utf-8', errors='ignore')
            if '<html' not in body.lower() and '<!doctype' not in body.lower():
                log.warning(f"Unexpected response from /: {body[:100]}")
    except Exception as e:
        log.warning(f"Index check failed: {e}")

    if try_pywebview(url):
        return 0
    if try_chrome_app(url):
        try:
            while True: time.sleep(1)
        except KeyboardInterrupt: return 0

    webbrowser.open(url)
    try:
        while True: time.sleep(1)
    except KeyboardInterrupt:
        return 0


if __name__ == '__main__':
    sys.exit(main())
