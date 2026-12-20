#!/usr/bin/env python3
"""ElePomodoro - 초경량 맥 메뉴바 뽀모도로 (PyObjC + WKWebView, 파일 1개)

설치:  pip3 install pyobjc-framework-Cocoa pyobjc-framework-WebKit
실행:  python3 pomodoro.py
"""
import json, math, os, time, datetime
import objc
from Foundation import NSObject, NSTimer, NSMakeRect, NSMakeSize, NSAttributedString
from AppKit import (
    NSApplication, NSApplicationActivationPolicyAccessory, NSStatusBar,
    NSVariableStatusItemLength, NSPopover, NSViewController, NSWindow,
    NSBackingStoreBuffered, NSColor, NSFont, NSFontAttributeName,
    NSForegroundColorAttributeName, NSFontWeightMedium, NSEventMaskLeftMouseUp,
    NSEventMaskRightMouseUp, NSEventTypeRightMouseUp, NSEventModifierFlagControl,
    NSMinYEdge, NSPopoverBehaviorApplicationDefined, NSEvent, NSEventMaskLeftMouseDown, NSEventMaskRightMouseDown, NSSound, NSOpenPanel,
    NSBitmapImageRep, NSBitmapImageFileTypePNG, NSWindowStyleMaskTitled,
    NSWindowStyleMaskClosable, NSWindowStyleMaskMiniaturizable,
    NSWindowStyleMaskResizable,
)
from WebKit import WKWebView, WKWebViewConfiguration

APP_DIR = os.path.expanduser("~/Library/Application Support/ElePomodoro")
DATA_FILE = os.path.join(APP_DIR, "data.json")
DOWNLOADS = os.path.expanduser("~/Downloads")
MODES = {25: (25, 5), 50: (50, 10)}  # 작업분, 휴식분
CIRCLED = "①②③④"

# ───────────────────────── 팝오버 UI ─────────────────────────
POPOVER_HTML = r"""<!doctype html><meta charset=utf-8><style>
:root{--fg:#111;--bg:#f2f2f2}
@media(prefers-color-scheme:dark){:root{--fg:#eee;--bg:#232323}}
*{box-sizing:border-box}
html,body{margin:0}
body{padding:12px 14px 9px;background:var(--bg);color:var(--fg);
 font:13px -apple-system,sans-serif;user-select:none;display:flex;flex-direction:column;gap:7px}
.dots{display:flex;gap:10px;justify-content:center;transition:opacity .2s}
.dot{width:18px;height:18px;border-radius:50%;border:1.5px solid var(--fg);cursor:pointer}
.dot.on{background-image:repeating-linear-gradient(45deg,var(--fg) 0 1.5px,transparent 1.5px 4px)}
.dot.done{background-image:repeating-linear-gradient(45deg,var(--fg) 0 1.5px,transparent 1.5px 4px),
 repeating-linear-gradient(-45deg,var(--fg) 0 1.5px,transparent 1.5px 4px)}
body.run .dots{opacity:.35;pointer-events:none}
.time{position:relative;text-align:center;cursor:pointer}
.t{font-size:56px;font-weight:300;font-variant-numeric:tabular-nums;line-height:1;transition:.18s}
.brk{font-size:15px;opacity:.6;line-height:1.1;margin-top:2px;transition:.18s}
.rs{position:absolute;inset:0;display:flex;align-items:center;justify-content:center;
 font-size:15px;opacity:0;transition:.18s;pointer-events:none}
.time.paused .t{opacity:.35;transform:scale(.9)}
.time.paused .brk{opacity:.25}
.time.hot .t,.time.hot .brk{opacity:.12}
.time.hot .t{transform:scale(.88)}
.time.hot .rs{opacity:1}
input:disabled{opacity:.4}
input{background:transparent;border:0;border-bottom:1px solid var(--fg);color:var(--fg);
 text-align:center;font-size:15px;padding:3px;outline:none;width:100%}
.row{display:flex;justify-content:space-between;align-items:center}
.ic{cursor:pointer;opacity:.85;width:22px;height:22px;margin:-4px;display:flex;align-items:center;justify-content:center}.ic:hover{opacity:1}
.num{display:inline-block;font:800 14.3px/1 -apple-system,'Helvetica Neue',sans-serif;letter-spacing:-1.5px;transform:scaleX(.72)}
svg{width:14.3px;height:14.3px;display:block;stroke:var(--fg);fill:none;stroke-width:2.4;stroke-linecap:round;stroke-linejoin:round}
</style>
<div class=dots id=dots></div>
<div class=time id=time><div class=t id=t>50:00</div><div class=brk id=brk></div><div class=rs id=rs></div></div>
<input id=task placeholder="작업 이름" maxlength=40>
<div class=row>
 <div class=ic onclick="P({a:'cal'})"><svg viewBox="0 0 24 24"><rect x=3 y=5 width=18 height=16 rx=2 /><path d="M3 10h18M8 3v4M16 3v4"/></svg></div>
 <div class=ic id=mid onclick="P({a:'mid'})"></div>
 <div class=ic onclick="P({a:'quit'})"><svg viewBox="0 0 24 24"><path d="M12 3v8M6.5 6.5a8 8 0 1 0 11 0"/></svg></div>
</div>
<script>
const P=o=>webkit.messageHandlers.a.postMessage(o);
const dots=document.getElementById('dots');
for(let i=0;i<4;i++){const d=document.createElement('div');d.className='dot';d.onclick=()=>P({a:'count',n:i+1});dots.appendChild(d)}
const tm=document.getElementById('time');let armed=true;
tm.onclick=()=>{armed=false;tm.classList.remove('hot');P({a:'tclick'})};
tm.onmouseenter=()=>{if(armed)tm.classList.add('hot')};
tm.onmouseleave=()=>{armed=true;tm.classList.remove('hot')};
const task=document.getElementById('task');
task.oninput=()=>P({a:'task',v:task.value});
let lastH=0,midKey='';
const RST='<svg viewBox="0 0 24 24"><path d="M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/><path d="M3 3v5h5"/></svg>';
function setState(s){
 [...dots.children].forEach((d,i)=>{d.className='dot'+(i<s.count?' on':'')+(i<s.done?' done':'')});
 document.getElementById('t').textContent=s.time;
 document.getElementById('brk').textContent=s.phase=='break'?'휴식 중':s.brk;
 document.body.classList.toggle('run',s.running);
 tm.classList.toggle('paused',!s.running&&s.dirty);
 document.getElementById('rs').textContent=s.running?'일시정지':(s.dirty?'다시재생':'재생');
 const can=s.running||s.dirty,key=can?'r':s.mode;
 if(key!==midKey){midKey=key;document.getElementById('mid').innerHTML=can?RST:'<span class=num>'+(s.mode==50?25:50)+'</span>'}
 task.disabled=s.locked;
 if(document.activeElement!==task)task.value=s.task;
 const h=Math.ceil(document.body.getBoundingClientRect().height);
 if(h!=lastH){lastH=h;P({a:'size',h:h})}
}
P({a:'ready'});
</script>"""

# ───────────────────────── 캘린더 UI ─────────────────────────
CAL_HTML = r"""<!doctype html><meta charset=utf-8><style>
:root{--fg:#111;--bg:#fff;--line:#111;--today:#d8d8d8}
@media(prefers-color-scheme:dark){:root{--fg:#eee;--bg:#1c1c1c;--line:#bbb;--today:#444}}
*{box-sizing:border-box}
body{margin:0;padding:18px;background:var(--bg);color:var(--fg);font:13px -apple-system,sans-serif;user-select:none}
.top{display:flex;justify-content:space-between;align-items:center;margin-bottom:10px}
.nav{font-size:24px;display:flex;align-items:center;gap:12px}
.nav b{cursor:pointer;font-size:16px;padding:0 4px}.nav small{font-size:13px;opacity:.6}
.hint{font-size:12px;opacity:.7}
.g{display:grid;grid-template-columns:repeat(7,1fr);border-top:2px solid var(--line);border-left:2px solid var(--line)}
.h,.c{border-right:2px solid var(--line);border-bottom:2px solid var(--line);padding:4px 6px}
.h{text-align:center;font-size:12px;opacity:.7;padding:2px}
.c{min-height:110px;line-height:1.5;overflow:hidden}
.c.today{background:var(--today)}.n{font-weight:600;font-size:12px}
.e{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
#toast{position:fixed;bottom:14px;left:50%;transform:translateX(-50%);background:#000c;color:#fff;
 padding:6px 14px;border-radius:14px;opacity:0;transition:.3s;pointer-events:none}
</style>
<div class=top><div class=nav><b onclick="mv(-1)">◀</b><span id=m></span><small id=y></small><b onclick="mv(1)">▶</b></div>
<div class=hint>cmd+s 캡쳐 &nbsp; cmd+l 내보내기 &nbsp; cmd+i 가져오기</div></div>
<div class=g id=g></div><div id=toast></div>
<script>
const D=__DATA__, P=o=>webkit.messageHandlers.a.postMessage(o);
const now=new Date();let y=now.getFullYear(),m=now.getMonth();
const pad=n=>String(n).padStart(2,'0');
const esc=s=>String(s).replace(/[&<>]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;'}[c]));
function mv(d){m+=d;if(m<0){m=11;y--}if(m>11){m=0;y++}render()}
function render(){
 document.getElementById('m').textContent=(m+1);document.getElementById('y').textContent=y;
 let h=['일','월','화','수','목','금','토'].map(d=>`<div class=h>${d}</div>`).join('');
 const first=new Date(y,m,1).getDay(),days=new Date(y,m+1,0).getDate();
 for(let i=0;i<first;i++)h+='<div class=c></div>';
 for(let d=1;d<=days;d++){
  const k=`${y}-${pad(m+1)}-${pad(d)}`;
  const t=(now.getFullYear()==y&&now.getMonth()==m&&now.getDate()==d)?' today':'';
  const es=D.filter(e=>e.date==k).map(e=>`<div class=e>${e.min>=50?'■':'▤'} ${esc(e.task||'작업')}</div>`).join('');
  h+=`<div class="c${t}"><div class=n>${d}</div>${es}</div>`;
 }
 const rest=(7-(first+days)%7)%7;for(let i=0;i<rest;i++)h+='<div class=c></div>';
 document.getElementById('g').innerHTML=h;
}
function toast(s){const t=document.getElementById('toast');t.textContent=s;t.style.opacity=1;setTimeout(()=>t.style.opacity=0,1800)}
document.addEventListener('keydown',e=>{
 if(!e.metaKey)return;const k=e.key.toLowerCase();
 if(k=='s'){e.preventDefault();P({a:'capture',name:`${y}-${pad(m+1)}`})}
 else if(k=='l'){e.preventDefault();P({a:'export'})}
 else if(k=='i'){e.preventDefault();P({a:'import'})}
});
render();
</script>"""


class Bridge(NSObject):
    """JS → Python 메시지 수신"""
    def userContentController_didReceiveScriptMessage_(self, uc, msg):
        APP.handle(dict(msg.body()))


class App(NSObject):
    def init(self):
        self = objc.super(App, self).init()
        os.makedirs(APP_DIR, exist_ok=True)
        self.logs, st = [], {}
        try:
            with open(DATA_FILE) as f:
                d = json.load(f)
            self.logs, st = d.get("logs", []), d.get("settings", {})
        except Exception:
            pass
        self.count = int(st.get("count", 4))
        self.mode = int(st.get("mode", 50))
        if self.mode not in MODES:
            self.mode = 50
        self.task = st.get("task", "")
        self.done, self.phase, self.running = 0, "work", False
        self.rem, self.end = self.mode * 60, 0
        self.bridge = Bridge.alloc().init()
        self.alpha, self.fader = 0.3, None
        self.started, self.session_task, self.pop_open = False, "", False
        return self

    # ── 시작 ──
    def start(self):
        self.item = NSStatusBar.systemStatusBar().statusItemWithLength_(NSVariableStatusItemLength)
        self.btn = self.item.button()
        self.btn.setTarget_(self)
        self.btn.setAction_("clicked:")
        self.btn.sendActionOn_(NSEventMaskLeftMouseUp | NSEventMaskRightMouseUp)

        self.pweb = self.make_web(NSMakeRect(0, 0, 200, 150))
        self.pweb.loadHTMLString_baseURL_(POPOVER_HTML, None)
        vc = NSViewController.alloc().init()
        vc.setView_(self.pweb)
        self.pop = NSPopover.alloc().init()
        self.pop.setContentSize_(NSMakeSize(200, 150))
        self.pop.setBehavior_(NSPopoverBehaviorApplicationDefined)
        self.pop.setAnimates_(True)
        self.pop.setContentViewController_(vc)

        self.win = None
        # 다른 앱/바탕화면 클릭 시 팝오버 닫기 (자체 클릭은 감지 안 됨 → 토글 충돌 없음)
        self.mon = NSEvent.addGlobalMonitorForEventsMatchingMask_handler_(
            NSEventMaskLeftMouseDown | NSEventMaskRightMouseDown,
            lambda ev: self.close_pop())
        NSTimer.scheduledTimerWithTimeInterval_target_selector_userInfo_repeats_(
            1.0, self, "tick:", None, True)
        self.refresh()

    @objc.python_method
    def make_web(self, frame):
        cfg = WKWebViewConfiguration.alloc().init()
        cfg.userContentController().addScriptMessageHandler_name_(self.bridge, "a")
        return WKWebView.alloc().initWithFrame_configuration_(frame, cfg)

    # ── 상태 계산 ──
    def full(self):
        return MODES[self.mode][0 if self.phase == "work" else 1] * 60

    def dirty(self):
        return self.phase == "break" or self.done > 0 or self.rem != self.full()

    def save(self):
        with open(DATA_FILE, "w") as f:
            json.dump({"logs": self.logs, "settings": {
                "count": self.count, "mode": self.mode, "task": self.task}}, f, ensure_ascii=False)

    @objc.python_method
    def reset_all(self):
        self.running, self.phase, self.done, self.started = False, "work", 0, False
        self.rem = self.full()

    def beep(self):
        s = NSSound.soundNamed_("Glass")
        (s.play() if s else NSSound.beep())

    # ── 상단바 ──
    @objc.python_method
    def draw_title(self):
        mm, ss = divmod(self.rem, 60)
        icon = "☕" if self.phase == "break" else CIRCLED[min(self.done, 3)]
        col = NSColor.labelColor().colorWithAlphaComponent_(self.alpha)
        attrs = {NSFontAttributeName: NSFont.monospacedDigitSystemFontOfSize_weight_(13, NSFontWeightMedium),
                 NSForegroundColorAttributeName: col}
        self.btn.setAttributedTitle_(
            NSAttributedString.alloc().initWithString_attributes_(f"{icon} {mm:02d}:{ss:02d}", attrs))

    @objc.python_method
    def refresh(self):
        self.draw_title()
        tgt = 1.0 if self.running else 0.3
        if abs(self.alpha - tgt) > 0.01 and self.fader is None:  # 디졸브 시작
            self.fader = NSTimer.scheduledTimerWithTimeInterval_target_selector_userInfo_repeats_(
                1 / 30.0, self, "fade:", None, True)
        if self.pop.isShown():
            mm, ss = divmod(self.rem, 60)
            st = {"count": self.count, "done": self.done, "mode": self.mode,
                  "brk": f"{MODES[self.mode][1]}:00", "task": self.task, "phase": self.phase,
                  "running": self.running, "locked": self.running or self.started, "time": f"{mm:02d}:{ss:02d}", "dirty": self.dirty()}
            self.pweb.evaluateJavaScript_completionHandler_("setState(%s)" % json.dumps(st), None)

    def fade_(self, timer):
        d = (1.0 if self.running else 0.3) - self.alpha
        if abs(d) < 0.02:
            self.alpha += d
            timer.invalidate()
            self.fader = None
        else:
            self.alpha += d * 0.18
        self.draw_title()

    def tick_(self, timer):
        if not self.running:
            return
        self.rem = max(0, int(math.ceil(self.end - time.time())))
        if self.rem <= 0:
            self.phase_done()
        self.refresh()

    @objc.python_method
    def phase_done(self):
        self.beep()
        if self.phase == "work":
            self.logs.append({"id": int(time.time() * 1000),
                              "date": datetime.date.today().isoformat(),
                              "task": self.session_task, "min": MODES[self.mode][0]})
            self.done += 1
            self.started = False
            if self.done >= self.count:
                self.reset_all()
            else:
                self.phase, self.rem = "break", MODES[self.mode][1] * 60
                self.end = time.time() + self.rem
            self.save()
        else:  # 휴식 끝 → 바로 다음 세트 시작
            self.phase, self.started, self.session_task = "work", True, self.task
            self.rem = self.full()
            self.end = time.time() + self.rem

    # ── 클릭 ──
    @objc.python_method
    def pause(self):
        self.rem = max(0, int(math.ceil(self.end - time.time())))
        self.running = False

    @objc.python_method
    def toggle_run(self):
        if self.running:
            self.pause()
        else:
            if self.phase == "work" and not self.started:
                self.started, self.session_task = True, self.task  # 시작 시점 이름으로 고정
            self.end = time.time() + self.rem
            self.running = True

    @objc.python_method
    def close_pop(self):
        # 애니메이션 중에도 즉시 토글되도록 자체 플래그 사용
        if self.pop_open:
            self.pop_open = False
            self.pop.close()

    def clicked_(self, sender):
        from AppKit import NSApp
        ev = NSApp.currentEvent()
        right = ev.type() == NSEventTypeRightMouseUp or bool(ev.modifierFlags() & NSEventModifierFlagControl)
        if right:
            self.toggle_run()
            self.refresh()
        elif self.pop_open:
            self.close_pop()
        else:
            self.pop_open = True
            self.pop.showRelativeToRect_ofView_preferredEdge_(self.btn.bounds(), self.btn, NSMinYEdge)
            NSApp.activateIgnoringOtherApps_(True)
            self.refresh()

    # ── JS 메시지 ──
    @objc.python_method
    def handle(self, m):
        a = m.get("a")
        if a == "ready":
            pass
        elif a == "count" and not self.running:
            self.count = max(1, int(m["n"]), self.done + 1)
            self.save()
        elif a == "tclick":
            self.toggle_run()
        elif a == "mid":
            if self.running or self.dirty():
                self.reset_all()
            else:  # 기본 상태: 25 ↔ 50분
                self.mode = 25 if self.mode == 50 else 50
                self.rem = self.full()
                self.save()
        elif a == "size":
            self.pop.setContentSize_(NSMakeSize(200, float(m["h"])))
            return
        elif a == "task":
            if not (self.running or self.started):
                self.task = str(m.get("v", ""))
                self.save()
            return
        elif a == "reset" and not self.running:
            self.reset_all()
        elif a == "cal":
            self.close_pop()
            self.open_cal()
        elif a == "quit":
            from AppKit import NSApp
            NSApp.terminate_(None)
        elif a == "capture":
            self.capture(str(m.get("name", "calendar")))
        elif a == "export":
            self.export()
        elif a == "import":
            self.do_import()
        self.refresh()

    # ── 캘린더 창 ──
    @objc.python_method
    def open_cal(self):
        from AppKit import NSApp
        html = CAL_HTML.replace("__DATA__", json.dumps(self.logs, ensure_ascii=False).replace("<", "\\u003c"))
        if self.win is None:
            style = (NSWindowStyleMaskTitled | NSWindowStyleMaskClosable |
                     NSWindowStyleMaskMiniaturizable | NSWindowStyleMaskResizable)
            self.win = NSWindow.alloc().initWithContentRect_styleMask_backing_defer_(
                NSMakeRect(0, 0, 960, 720), style, NSBackingStoreBuffered, False)
            self.win.setReleasedWhenClosed_(False)
            self.win.setTitle_("ElePomodoro")
            self.cal = self.make_web(NSMakeRect(0, 0, 960, 720))
            self.win.setContentView_(self.cal)
            self.win.center()
        self.cal.loadHTMLString_baseURL_(html, None)
        self.win.makeKeyAndOrderFront_(None)
        NSApp.activateIgnoringOtherApps_(True)

    @objc.python_method
    def toast(self, s):
        self.cal.evaluateJavaScript_completionHandler_("toast(%s)" % json.dumps(s, ensure_ascii=False), None)

    @objc.python_method
    def capture(self, name):
        path = os.path.join(DOWNLOADS, f"pomodoro-{name}.png")

        def done(image, error):
            if image is None:
                return
            rep = NSBitmapImageRep.imageRepWithData_(image.TIFFRepresentation())
            png = rep.representationUsingType_properties_(NSBitmapImageFileTypePNG, None)
            png.writeToFile_atomically_(path, True)
            self.toast("캡쳐 저장: 다운로드/" + os.path.basename(path))
        self.cal.takeSnapshotWithConfiguration_completionHandler_(None, done)

    def export(self):
        path = os.path.join(DOWNLOADS, "pomodoro-backup.json")
        with open(path, "w") as f:
            json.dump({"logs": self.logs}, f, ensure_ascii=False, indent=1)
        self.toast("내보냄: 다운로드/pomodoro-backup.json")

    @objc.python_method
    def do_import(self):
        p = NSOpenPanel.openPanel()
        p.setAllowedFileTypes_(["json"])
        if p.runModal() != 1:
            return
        try:
            with open(p.URL().path()) as f:
                new = json.load(f).get("logs", [])
            have = {e["id"] for e in self.logs}
            self.logs += [e for e in new if e.get("id") not in have]
            self.save()
            self.open_cal()
        except Exception:
            self.toast("가져오기 실패")


if __name__ == "__main__":
    app = NSApplication.sharedApplication()
    app.setActivationPolicy_(NSApplicationActivationPolicyAccessory)  # 독 아이콘 없음
    APP = App.alloc().init()
    APP.start()
    app.run()
