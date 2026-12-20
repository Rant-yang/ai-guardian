"""Opt-in Windows smoke test. Run with the desktop venv and an unlocked desktop.
Only compare corners over our two-color QA form. No screenshots, user settings,
production service or real Agent hooks are needed. Keep the test window visible.
"""
import sys,ctypes as ct,threading,time,traceback
from pathlib import Path
from http.server import ThreadingHTTPServer
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from guardian import desktop as d,server
import webview
class Handler(server.Handler):
    def do_GET(self):
        if self.path not in ['/overlay','/style.css','/app.js','/orb.js','/viz.js','/deep-space.webp']:return self.reply(404,{})
        super().do_GET()
    def do_POST(self):self.reply(401,{})
srv=ThreadingHTTPServer(('127.0.0.1',0),Handler)
srv.origin=f'http://127.0.0.1:{srv.server_port}'
srv.request_read_timeout=5
threading.Thread(target=srv.serve_forever,daemon=True).start()
w=webview.create_window('Guardian QA',srv.origin+'/overlay',width=360,height=330,frameless=True,
    transparent=True,background_color='#010203',shadow=False,on_top=True,easy_drag=False,resizable=False,x=36,y=36)
ready=threading.Event()
passed=threading.Event()
status={}
def before():
    def guard(sender,event):
        if str(event.Uri).split('#',1)[0] != srv.origin+'/overlay':event.Cancel=True
    w.native.webview.NavigationStarting += guard
    d.install_composition(w.native,status)
def loaded():
    from System import Action
    w.native.Invoke(Action(w.native._guardian_refresh))
    ready.set()
w.events.before_show+=before
w.events.loaded+=loaded
def test():
    ok=True
    try:
        assert ready.wait(14)
        from System import Action
        from System.Drawing import Color
        from System.Windows.Forms import Form,FormBorderStyle,FormWindowState
        f=w.native
        def ui(fn):f.Invoke(Action(fn))
        def create():
            global base
            base=Form()
            base.FormBorderStyle=getattr(FormBorderStyle,'None')
            base.ShowInTaskbar=False
            base.Bounds=f.Bounds
            base.TopMost=True
            base.Show()
            f.BringToFront()
        ui(create)
        user=ct.windll.user32
        user.GetDC.restype=ct.c_void_p
        gdi=ct.windll.gdi32
        gdi.GetPixel.argtypes=[ct.c_void_p,ct.c_int,ct.c_int]
        gdi.GetPixel.restype=ct.c_uint
        user.ReleaseDC.argtypes=[ct.c_void_p,ct.c_void_p]
        def probe(label):
            nonlocal ok
            attr=ct.c_int(-1)
            ct.windll.dwmapi.DwmGetWindowAttribute(ct.c_void_p(f.Handle.ToInt64()),38,ct.byref(attr),4)
            hits=0
            for rgb in [(21,117,182),(194,76,43)]:
                def paint():
                    base.Bounds=f.Bounds
                    base.BackColor=Color.FromArgb(*rgb)
                    base.Refresh()
                ui(paint)
                time.sleep(.14)
                dc=user.GetDC(None)
                try:
                    for x,y in [(7,12),(f.Width-8,12),(8,f.Height-15),(f.Width-9,f.Height-15)]:
                        raw=gdi.GetPixel(dc,f.Left+x,f.Top+y)
                        hits+=int(max(abs(((raw>>(k*8))&255)-rgb[k]) for k in range(3))<=3)
                finally:user.ReleaseDC(None,dc)
            print(label,attr.value,hits,'/8',flush=True)
            ok &= hits==8 and attr.value in (1,-1)
        time.sleep(.35)
        print('dark',f.is_dark_theme(),'overlay',w.evaluate_js("document.body.classList.contains('desktop-overlay')"))
        probe('boot')
        def theme():
            # Exercise pywebview's actual preference-change handler for this test window only.
            orig=f.is_dark_theme
            f.is_dark_theme=lambda:True
            try:f.on_system_theme_changed(None,None)
            finally:f.is_dark_theme=orig
        ui(theme)
        time.sleep(.3)
        probe('preference')
        ui(f.Hide);time.sleep(.12);ui(f.Show);ui(f.BringToFront)
        time.sleep(.28);probe('shown')
        h=f.Height
        for height in [h+180,h]:
            ui(lambda:setattr(f,'Height',height));time.sleep(.3);probe('resize')
        ui(lambda:setattr(f,'WindowState',FormWindowState.Minimized))
        time.sleep(.28)
        ui(lambda:setattr(f,'WindowState',FormWindowState.Normal));ui(f.BringToFront)
        time.sleep(.48);probe('restore')
        ready.clear()
        ui(f.webview.Reload)
        assert ready.wait(10)
        time.sleep(.3);probe('reload')
        w.evaluate_js("document.querySelector('#overlay-stage').click()")
        time.sleep(.12)
        assert w.evaluate_js("getComputedStyle(document.body).backgroundColor")=='rgb(2, 3, 10)'
        w.evaluate_js("document.querySelector('#overlay-stage').click()")
        time.sleep(.18)
        probe('stage-off')
        def force_backdrop():
            attr=ct.c_int(2)
            ct.windll.dwmapi.DwmSetWindowAttribute(ct.c_void_p(f.Handle.ToInt64()),38,ct.byref(attr),4)
        ui(force_backdrop);time.sleep(2.4);probe('idle')
        if ok:passed.set()
        print('PASS' if ok else 'FAIL',status,flush=True)
    except Exception:
        traceback.print_exc()
    finally:
        if 'base' in globals():ui(base.Close)
        w.destroy()
webview.start(test,gui='edgechromium',private_mode=True)

srv.shutdown()
srv.server_close()
if not passed.is_set():raise SystemExit(1)
