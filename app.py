import os, secrets, base64, uuid, time, threading
from datetime import datetime, timezone
from functools import wraps
from urllib.parse import urljoin
from flask import Flask, request, session, redirect, url_for, render_template_string, flash, Response, abort, jsonify
import requests

# SubPanel single-file / ephemeral in-memory edition.
# No SQL, no environment variables required. All data is lost on process restart/redeploy.
app = Flask(__name__)
app.secret_key = secrets.token_hex(32)
app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax",
                  SESSION_COOKIE_SECURE=os.environ.get("RAILWAY_PUBLIC_DOMAIN") is not None,
                  MAX_CONTENT_LENGTH=2*1024*1024)
LOCK=threading.RLock()
STATE={
 "admin_user":"admin","admin_pass":"admin",
 "settings":{"site_name":"SubPanel","public_base_url":"","subscription_note":"اشتراک شما"},
 "panels":{},"clients":{},"configs":{},
 "logs":[]
}
SESSIONS={}

def log(msg):
    STATE["logs"].insert(0, {"at":datetime.now().strftime("%Y-%m-%d %H:%M:%S"),"msg":str(msg)[:250]})
    del STATE["logs"][100:]

def admin_required(fn):
    @wraps(fn)
    def w(*a,**kw):
        if not session.get("admin"): return redirect(url_for("login"))
        return fn(*a,**kw)
    return w

def esc(v):
    # All user strings are rendered through Jinja autoescaping unless explicitly marked safe.
    return v

def fmt(n):
    n=max(0,int(n or 0))
    for u in ("B","KB","MB","GB","TB"):
        if n<1024 or u=="TB": return f"{n:.1f} {u}"
        n/=1024

def parse_exp(s):
    if not s:return None
    return datetime.strptime(s,"%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp()

def active(c):
    return c["enabled"] and (not c["expires"] or c["expires"]>time.time()) and (not c["quota"] or c["used"]<c["quota"])

def panel_request(panel, method, path, **kwargs):
    base=panel["url"].rstrip("/")+"/"
    s=requests.Session()
    s.verify=panel["verify_tls"]
    s.headers["Accept"]="application/json"
    if panel["kind"]=="3x-ui":
        if panel.get("token"):
            s.headers["Authorization"]="Bearer "+panel["token"]
        else:
            r=s.post(urljoin(base,"login"),json={"username":panel["username"],"password":panel["password"]},timeout=18)
            r.raise_for_status()
            data=r.json()
            if data.get("success") is False: raise RuntimeError(data.get("msg","3x-ui login failed"))
            s.cookies.update(r.cookies)
    elif panel["kind"]=="PasarGuard":
        tok=panel.get("token")
        if not tok and (not panel.get("access_token") or panel.get("token_expires",0)<time.time()+30):
            r=s.post(urljoin(base,"api/admin/token"),
                data={"username":panel["username"],"password":panel["password"],"grant_type":"password"},
                headers={"Content-Type":"application/x-www-form-urlencoded"},timeout=18)
            r.raise_for_status()
            data=r.json()
            tok=data.get("access_token")
            if not tok: raise RuntimeError("PasarGuard did not return access_token.")
            panel["access_token"]=tok
            panel["token_expires"]=time.time()+int(data.get("expires_in",3600))
        elif not tok:
            tok=panel.get("access_token")
        s.headers["Authorization"]="Bearer "+tok
    r=s.request(method,urljoin(base,path.lstrip("/")),timeout=25,**kwargs)
    r.raise_for_status()
    if not r.content:return {}
    try:return r.json()
    except ValueError:return {"raw":r.text[:1000]}

def pasarguard_user(panel, username):
    return panel_request(panel,"GET","/api/user/"+requests.utils.quote(username,safe=""))

def pasarguard_create_user(panel, payload):
    if not payload.get("group_ids"):
        raise RuntimeError("برای ساخت کاربر در PasarGuard حداقل یک شناسه گروه لازم است.")
    return panel_request(panel,"POST","/api/user",json=payload)

def pasarguard_update_user(panel, user_id, payload):
    return panel_request(panel,"PUT",f"/api/user/by-id/{int(user_id)}",json=payload)

def pasarguard_delete_user(panel, user_id):
    return panel_request(panel,"DELETE",f"/api/user/by-id/{int(user_id)}")

def panel_test(p):
    if p["kind"]=="3x-ui":
        d=panel_request(p,"GET","/panel/api/inbounds/list")
        if d.get("success") is False: raise RuntimeError(d.get("msg","API error"))
        return f"اتصال موفق؛ {len(d.get('obj') or [])} ورودی پیدا شد."
    d=panel_request(p,"GET","/api/admin")
    return "اتصال موفق به API پاسارگارد؛ حساب مدیر شناسایی شد."

def panel_info():
    return [{"id":k,"name":v["name"],"kind":v["kind"],"url":v["url"]} for k,v in STATE["panels"].items()]

BASE=r"""
<!doctype html><html lang="fa" dir="rtl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{{title}}</title><style>
@import url('https://fonts.googleapis.com/css2?family=Vazirmatn:wght@400;500;600;700;800&display=swap');
:root{--bg:#0a1020;--card:#121b30;--line:#293956;--muted:#9aa9c2;--txt:#eef3ff;--green:#45d6a3;--blue:#6989ff}
*{box-sizing:border-box}body{margin:0;background:radial-gradient(ellipse at 80% 0,#1b2c50 0,transparent 44%),var(--bg);color:var(--txt);font-family:Vazirmatn,sans-serif}
a{color:#adc4ff;text-decoration:none}.wrap{max-width:1200px;margin:auto;padding:22px}.top{display:flex;justify-content:space-between;align-items:center;gap:14px;margin-bottom:22px}.brand{font-size:23px;font-weight:800}.muted{color:var(--muted)}.small{font-size:12px}.nav,.actions{display:flex;gap:8px;flex-wrap:wrap}.nav a{padding:8px 11px;border:1px solid var(--line);border-radius:10px}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:13px}.card{background:linear-gradient(145deg,#15213a,#10182a);border:1px solid var(--line);border-radius:17px;padding:18px;margin-bottom:14px;box-shadow:0 12px 35px #0002}.stat{font-size:27px;font-weight:800;margin-top:5px}
.btn,button{display:inline-block;border:0;border-radius:10px;padding:10px 14px;background:linear-gradient(120deg,#557aff,#795cf5);color:white;font:600 14px Vazirmatn;cursor:pointer}.secondary{background:#293956}.danger{background:#a83d59}.ok{background:#176d55}
input,select,textarea{width:100%;background:#0b1427;border:1px solid #30415f;color:var(--txt);border-radius:10px;padding:11px;font:14px Vazirmatn;margin:5px 0 12px}input[type=checkbox]{width:auto}label{font-size:13px;color:#bfcaDC}table{width:100%;border-collapse:collapse}th,td{text-align:right;padding:11px;border-bottom:1px solid var(--line);font-size:13px;vertical-align:middle}th{color:#a6b8d7}.formgrid{display:grid;grid-template-columns:repeat(auto-fit,minmax(205px,1fr));gap:9px}.flash{background:#193d37;border:1px solid #276b5c;padding:10px 13px;border-radius:10px;margin:10px 0}.pill{padding:3px 9px;border-radius:30px;background:#1c403a;color:#78e6bd;font-size:12px}.login{max-width:430px;margin:9vh auto}.break{overflow-wrap:anywhere;direction:ltr;text-align:left}.metric{font-size:12px;color:var(--muted)}@media(max-width:650px){.wrap{padding:13px}.top{align-items:flex-start;flex-direction:column}table{display:block;overflow:auto}}
</style></head><body><div class="wrap"><div class="top"><div><div class="brand">◈ {{site_name}} <span class="muted small">EPHEMERAL</span></div><div class="muted small">مدیریت متمرکز اشتراک‌ها</div></div>{% if session.get('admin') %}<div class="nav"><a href="/">داشبورد</a><a href="/panels">پنل‌ها</a><a href="/clients">کاربران</a><a href="/settings">تنظیمات</a><a href="/logs">گزارش‌ها</a><a href="/logout">خروج</a></div>{% endif %}</div>{% for m in get_flashed_messages() %}<div class="flash">{{m}}</div>{% endfor %}{{content|safe}}</div></body></html>
"""
def page(content,title="SubPanel"):
    return render_template_string(BASE,content=content,title=title,site_name=STATE["settings"]["site_name"])

@app.get("/health")
def health():return jsonify(status="ok",storage="memory",persistent=False)

@app.route("/login",methods=["GET","POST"])
def login():
    if request.method=="POST":
        u=request.form.get("username","");p=request.form.get("password","")
        if secrets.compare_digest(u,STATE["admin_user"]) and secrets.compare_digest(p,STATE["admin_pass"]):
            session.clear();session["admin"]=True;log("ورود مدیر");return redirect("/")
        flash("نام کاربری یا رمز عبور اشتباه است.")
    return page("""<div class="card login"><h2>ورود مدیر</h2><form method="post"><label>نام کاربری</label><input name="username" required autocomplete="username"><label>رمز عبور</label><input name="password" type="password" required autocomplete="current-password"><button>ورود</button></form><p class="muted small">ورود اولیه: admin / admin</p></div>""","ورود")

@app.get("/logout")
def logout():session.clear();return redirect("/login")

@app.get("/")
@admin_required
def home():
    cs=list(STATE["clients"].values())
    content=f"""<div class="grid">
    <div class="card"><div class="muted">کل کاربران</div><div class="stat">{len(cs)}</div></div>
    <div class="card"><div class="muted">اشتراک فعال</div><div class="stat">{sum(active(c) for c in cs)}</div></div>
    <div class="card"><div class="muted">پنل مادر</div><div class="stat">{len(STATE['panels'])}</div></div>
    <div class="card"><div class="muted">کانفیگ‌ها</div><div class="stat">{sum(len(c['configs']) for c in cs)}</div></div>
    <div class="card"><div class="muted">مصرف ثبت‌شده</div><div class="stat">{fmt(sum(c['used'] for c in cs))}</div></div></div>
    <div class="card"><h3>شروع سریع</h3><p class="muted">پنل مادر را اضافه و اتصال را تست کن؛ سپس کاربر بساز و کانفیگ اختصاصی به اشتراکش بده.</p><div class="actions"><a class="btn" href="/panels">افزودن پنل</a><a class="btn secondary" href="/clients/new">ساخت کاربر</a></div></div>
    <div class="card"><b>توجه درباره ذخیره‌سازی</b><p class="muted">این نسخه عمداً فقط RAM استفاده می‌کند. با Restart، Deploy مجدد یا خاموش‌شدن پردازه، پنل‌ها، کاربران، تنظیمات و رمز مدیر به پیش‌فرض برمی‌گردند. برای تست و استفاده شخصی مناسب است؛ برای سرویس عمومی توصیه نمی‌شود.</p></div>"""
    return page(content,"داشبورد")

@app.route("/settings",methods=["GET","POST"])
@admin_required
def settings():
    if request.method=="POST":
        action=request.form.get("action")
        if action=="site":
            STATE["settings"]["site_name"]=request.form.get("site_name","SubPanel").strip()[:60] or "SubPanel"
            STATE["settings"]["public_base_url"]=request.form.get("public_base_url","").strip().rstrip("/")
            STATE["settings"]["subscription_note"]=request.form.get("subscription_note","")[:200]
            flash("تنظیمات سایت ذخیره شد.")
        elif action=="admin":
            old=request.form.get("old_password","")
            if not secrets.compare_digest(old,STATE["admin_pass"]):flash("رمز فعلی اشتباه است.")
            elif len(request.form.get("new_password",""))<8:flash("رمز جدید باید حداقل ۸ کاراکتر باشد.")
            else:
                STATE["admin_user"]=request.form.get("admin_user","admin").strip() or "admin"
                STATE["admin_pass"]=request.form["new_password"];flash("اطلاعات ورود تغییر کرد؛ بعد از ریستارت به admin/admin برمی‌گردد.")
        return redirect("/settings")
    s=STATE["settings"]
    return page(f"""<div class="card"><h3>تنظیمات عمومی</h3><form method="post"><input type="hidden" name="action" value="site"><label>نام سایت</label><input name="site_name" value="{s['site_name']}"><label>آدرس عمومی Railway (اختیاری)</label><input name="public_base_url" value="{s['public_base_url']}" placeholder="https://your-app.up.railway.app"><label>متن توضیح اشتراک</label><input name="subscription_note" value="{s['subscription_note']}"><button>ذخیره تنظیمات</button></form></div>
    <div class="card"><h3>تغییر رمز مدیر</h3><form method="post"><input type="hidden" name="action" value="admin"><label>نام کاربری جدید</label><input name="admin_user" value="{STATE['admin_user']}"><label>رمز فعلی</label><input name="old_password" type="password" required><label>رمز جدید (حداقل ۸ کاراکتر)</label><input name="new_password" type="password" minlength="8" required><button>تغییر اطلاعات ورود</button></form></div>
    <div class="card"><h3>وضعیت ذخیره‌سازی</h3><p class="muted">حافظه موقت RAM — بدون SQL، بدون فایل دیتابیس، بدون نیاز به Variables.</p></div>""","تنظیمات")

@app.route("/panels",methods=["GET","POST"])
@admin_required
def panels():
    if request.method=="POST":
        try:
            kind=request.form["kind"]
            url=request.form["url"].strip().rstrip("/")
            if kind not in ("3x-ui","PasarGuard"):raise ValueError("نوع پنل نامعتبر است.")
            if not url.startswith(("https://","http://")):raise ValueError("آدرس باید با http:// یا https:// شروع شود.")
            pid=uuid.uuid4().hex[:10]
            STATE["panels"][pid]={"id":pid,"name":request.form.get("name","پنل").strip(),"kind":kind,"url":url,
             "username":request.form.get("username",""),"password":request.form.get("password",""),
             "token":request.form.get("token",""),"verify_tls":request.form.get("verify_tls")=="on",
             "group_ids":[int(x.strip()) for x in request.form.get("group_ids","").split(",") if x.strip().isdigit()]}
            log("افزودن پنل "+STATE["panels"][pid]["name"]);flash("پنل در حافظه ثبت شد.")
        except Exception as e:flash("خطا: "+str(e))
        return redirect("/panels")
    rows=""
    for pid,p in STATE["panels"].items():
        rows+=f"""<tr><td>{p['name']}</td><td>{p['kind']}</td><td class="break">{p['url']}</td><td><form method="post" action="/panels/{pid}/test"><button class="secondary">تست اتصال</button></form></td><td><a href="/panels/{pid}/edit">ویرایش</a> <form style="display:inline" method="post" action="/panels/{pid}/delete" onsubmit="return confirm('حذف شود؟')"><button class="danger">حذف</button></form></td></tr>"""
    return page(f"""<div class="card"><h3>افزودن پنل مادر</h3><form method="post"><div class="formgrid"><div><label>نام نمایشی</label><input name="name" required placeholder="سرور آلمان"></div><div><label>نوع پنل</label><select name="kind"><option>3x-ui</option><option>PasarGuard</option></select></div><div><label>آدرس پایه پنل</label><input name="url" required placeholder="https://panel.example.com"></div><div><label>نام کاربری API</label><input name="username"></div><div><label>رمز عبور API</label><input name="password" type="password"></div><div><label>توکن API (اختیاری)</label><input name="token" type="password"></div><div><label>شناسه گروه‌های PasarGuard (با کاما)</label><input name="group_ids" placeholder="1,2"></div></div><label><input type="checkbox" name="verify_tls" checked> بررسی گواهی TLS</label><br><button>ثبت پنل</button></form><p class="muted small">اطلاعات اتصال فقط تا زمان Restart در RAM می‌ماند.</p></div><div class="card"><h3>پنل‌های ثبت‌شده</h3><table><tr><th>نام</th><th>نوع</th><th>آدرس</th><th>تست</th><th>مدیریت</th></tr>{rows or '<tr><td colspan="5">پنلی ثبت نشده است.</td></tr>'}</table></div>""","پنل‌ها")

@app.post("/panels/<pid>/test")
@admin_required
def panel_test_route(pid):
    p=STATE["panels"].get(pid)
    if not p:abort(404)
    try:flash(panel_test(p))
    except Exception as e:flash("تست اتصال ناموفق: "+str(e)[:250])
    return redirect("/panels")

@app.route("/panels/<pid>/edit",methods=["GET","POST"])
@admin_required
def panel_edit(pid):
    p=STATE["panels"].get(pid)
    if not p:abort(404)
    if request.method=="POST":
        for k in ("name","url","username","password","token"):p[k]=request.form.get(k,p.get(k,""))
        p["kind"]=request.form.get("kind",p["kind"]);p["verify_tls"]=request.form.get("verify_tls")=="on"
        p["group_ids"]=[int(x.strip()) for x in request.form.get("group_ids","").split(",") if x.strip().isdigit()]
        p.pop("access_token",None);p.pop("token_expires",None)
        flash("پنل ویرایش شد.");return redirect("/panels")
    return page(f"""<div class="card"><h3>ویرایش پنل</h3><form method="post"><label>نام</label><input name="name" value="{p['name']}"><label>نوع</label><select name="kind"><option {'selected' if p['kind']=='3x-ui' else ''}>3x-ui</option><option {'selected' if p['kind']=='PasarGuard' else ''}>PasarGuard</option></select><label>آدرس</label><input name="url" value="{p['url']}"><label>نام کاربری</label><input name="username" value="{p['username']}"><label>رمز</label><input name="password" value="{p['password']}"><label>توکن</label><input name="token" value="{p['token']}"><label>شناسه گروه‌های PasarGuard (با کاما)</label><input name="group_ids" value="{','.join(map(str,p.get('group_ids',[])))}"><label><input type="checkbox" name="verify_tls" {'checked' if p['verify_tls'] else ''}> بررسی TLS</label><button>ذخیره</button></form></div>""","ویرایش پنل")

@app.post("/panels/<pid>/delete")
@admin_required
def panel_delete(pid):
    STATE["panels"].pop(pid,None);log("حذف پنل");flash("پنل حذف شد.");return redirect("/panels")

@app.route("/clients")
@admin_required
def clients():
    rows=""
    for cid,c in STATE["clients"].items():
        exp=datetime.fromtimestamp(c["expires"]).strftime("%Y-%m-%d") if c["expires"] else "بدون انقضا"
        rows+=f"""<tr><td>{c['username']}</td><td>{c['name']}</td><td>{'<span class="pill">فعال</span>' if active(c) else 'غیرفعال/منقضی'}</td><td>{fmt(c['used'])}</td><td>{fmt(max(0,c['quota']-c['used'])) if c['quota'] else 'نامحدود'}</td><td>{exp}</td><td><a href="/clients/{cid}">مدیریت</a></td></tr>"""
    return page(f"""<div class="card"><div class="top"><h3>کاربران</h3><a class="btn" href="/clients/new">ساخت کاربر</a></div><table><tr><th>شناسه</th><th>نام</th><th>وضعیت</th><th>مصرف</th><th>باقی‌مانده</th><th>انقضا</th><th></th></tr>{rows or '<tr><td colspan="7">کاربری وجود ندارد.</td></tr>'}</table></div>""","کاربران")

@app.route("/clients/new",methods=["GET","POST"])
@admin_required
def client_new():
    if request.method=="POST":
        u=request.form.get("username","").strip()
        if not u or any(c["username"]==u for c in STATE["clients"].values()):flash("شناسه خالی یا تکراری است.")
        else:
            cid=uuid.uuid4().hex[:12]
            quota=max(0,int(float(request.form.get("quota_gb") or 0)*1024**3))
            expires=parse_exp(request.form.get("expires",""))
            panel_id=request.form.get("panel_id","")
            remote={}
            if panel_id:
                panel=STATE["panels"].get(panel_id)
                if not panel or panel["kind"]!="PasarGuard":raise ValueError("در این مرحله ساخت API فقط برای PasarGuard فعال است.")
                payload={"username":u,"status":"active","proxy_settings":{},"group_ids":panel.get("group_ids",[]),
                    "data_limit":quota,"data_limit_reset_strategy":"no_reset",
                    "expire":int(expires) if expires else 0,"note":request.form.get("note","")}
                remote=pasarguard_create_user(panel,payload)
            STATE["clients"][cid]={"id":cid,"username":u,"name":request.form.get("name",""),"token":secrets.token_urlsafe(36),
              "enabled":True,"quota":quota,"used":int(remote.get("used_traffic",0) or 0),"expires":expires,
              "note":request.form.get("note",""),"configs":[],"panel_id":panel_id or None,
              "remote_id":remote.get("id"),"remote_subscription_url":remote.get("subscription_url","")}
            log("ساخت کاربر "+u);flash("کاربر ساخته شد"+(" و در PasarGuard ثبت شد." if panel_id else " (محلی)."));return redirect(f"/clients/{cid}")
    panel_options=''.join(f'<option value="{pid}">{p["name"]} — {p["kind"]}</option>' for pid,p in STATE["panels"].items())
    return page(f"""<div class="card"><h3>ساخت کاربر</h3><form method="post"><div class="formgrid"><div><label>شناسه یکتا</label><input name="username" required></div><div><label>نام نمایشی</label><input name="name"></div><div><label>حجم کل GB (صفر=نامحدود)</label><input type="number" min="0" step=".1" name="quota_gb" value="0"></div><div><label>تاریخ انقضا</label><input type="date" name="expires"></div><div><label>پنل مادر PasarGuard</label><select name="panel_id"><option value="">فقط محلی</option>{panel_options}</select></div></div><label>یادداشت</label><textarea name="note"></textarea><button>ایجاد اشتراک</button></form></div>""","کاربر جدید")

@app.route("/clients/<cid>",methods=["GET","POST"])
@admin_required
def client_detail(cid):
    c=STATE["clients"].get(cid)
    if not c:abort(404)
    if request.method=="GET" and c.get("panel_id") and c.get("remote_id"):
        panel=STATE["panels"].get(c["panel_id"])
        if panel and panel["kind"]=="PasarGuard":
            try:
                live=pasarguard_user(panel,c["username"])
                c["used"]=int(live.get("used_traffic",c["used"]) or 0)
                c["quota"]=int(live.get("data_limit",c["quota"]) or 0)
                c["remote_subscription_url"]=live.get("subscription_url",c.get("remote_subscription_url",""))
                c["enabled"]=live.get("status") not in ("disabled","expired")
            except Exception as e:log("PasarGuard sync error: "+str(e)[:160])
    if request.method=="POST":
        act=request.form.get("action")
        if act=="save":
            new_quota=max(0,int(float(request.form.get("quota_gb") or 0)*1024**3))
            new_expires=parse_exp(request.form.get("expires",""))
            new_enabled=request.form.get("enabled")=="on"
            if c.get("panel_id") and c.get("remote_id"):
                panel=STATE["panels"].get(c["panel_id"])
                if panel and panel["kind"]=="PasarGuard":
                    pasarguard_update_user(panel,c["remote_id"],{"data_limit":new_quota,
                        "expire":int(new_expires) if new_expires else 0,
                        "status":"active" if new_enabled else "disabled","note":request.form.get("note","")})
            c["name"]=request.form.get("name","");c["quota"]=new_quota
            c["expires"]=new_expires;c["note"]=request.form.get("note","");c["enabled"]=new_enabled
        elif act=="usage":
            c["used"]=max(0,c["used"]+int(float(request.form.get("delta_gb") or 0)*1024**3))
        elif act=="config":
            uri=request.form.get("uri","").strip()
            if not uri.startswith(("vless://","vmess://","trojan://","ss://","hysteria2://","tuic://")):flash("فرمت کانفیگ پشتیبانی نمی‌شود.");return redirect(f"/clients/{cid}")
            c["configs"].append({"id":uuid.uuid4().hex[:10],"label":request.form.get("label","کانفیگ"),"uri":uri,"enabled":True})
        elif act=="toggle_config":
            cfg=next((x for x in c["configs"] if x["id"]==request.form.get("config_id")),None)
            if cfg:cfg["enabled"]=not cfg["enabled"]
        elif act=="delete_config":
            c["configs"]=[x for x in c["configs"] if x["id"]!=request.form.get("config_id")]
        elif act=="delete_client":
            if c.get("panel_id") and c.get("remote_id"):
                panel=STATE["panels"].get(c["panel_id"])
                if panel and panel["kind"]=="PasarGuard":pasarguard_delete_user(panel,c["remote_id"])
            STATE["clients"].pop(cid,None);log("حذف کاربر "+c["username"]);flash("کاربر حذف شد.");return redirect("/clients")
        log("ویرایش کاربر "+c["username"]);flash("تغییرات اعمال شد.");return redirect(f"/clients/{cid}")
    exp=datetime.fromtimestamp(c["expires"]).strftime("%Y-%m-%d") if c["expires"] else ""
    base=STATE["settings"]["public_base_url"].rstrip("/") or request.url_root.rstrip("/")
    sub=base+"/sub/"+c["token"]
    cfgrows=""
    for x in c["configs"]:
        cfgrows+=f"""<tr><td>{x['label']}</td><td>{x['uri'][:34]}…</td><td>{'فعال' if x['enabled'] else 'خاموش'}</td><td><form method="post" style="display:inline"><input type="hidden" name="action" value="toggle_config"><input type="hidden" name="config_id" value="{x['id']}"><button class="secondary">{'خاموش' if x['enabled'] else 'فعال'}</button></form> <form method="post" style="display:inline"><input type="hidden" name="action" value="delete_config"><input type="hidden" name="config_id" value="{x['id']}"><button class="danger">حذف</button></form></td></tr>"""
    return page(f"""<div class="card"><h3>مدیریت {c['username']}</h3><div class="muted small">لینک اشتراک اختصاصی</div><p class="break">{sub}</p><button class="secondary" onclick="navigator.clipboard.writeText('{sub}')">کپی لینک</button><p class="muted small">این لینک را در برنامه کلاینت V2Ray به‌عنوان Subscription وارد کنید.</p></div>
    <div class="card"><h3>مشخصات و محدودیت‌ها</h3><form method="post"><input type="hidden" name="action" value="save"><div class="formgrid"><div><label>نام نمایشی</label><input name="name" value="{c['name']}"></div><div><label>سقف حجم GB (صفر=نامحدود)</label><input name="quota_gb" type="number" step=".1" value="{c['quota']/1024**3:.2f}"></div><div><label>تاریخ انقضا</label><input name="expires" type="date" value="{exp}"></div></div><label><input type="checkbox" name="enabled" {'checked' if c['enabled'] else ''}> فعال‌بودن اشتراک</label><label>یادداشت</label><textarea name="note">{c['note']}</textarea><button>ذخیره</button></form></div>
    <div class="card"><h3>مدیریت مصرف</h3><p>مصرف: <b>{fmt(c['used'])}</b> | حجم کل: <b>{fmt(c['quota']) if c['quota'] else 'نامحدود'}</b> | باقی‌مانده: <b>{fmt(max(0,c['quota']-c['used'])) if c['quota'] else 'نامحدود'}</b></p><form method="post"><input type="hidden" name="action" value="usage"><label>تغییر مصرف GB (منفی برای کم‌کردن مصرف)</label><input name="delta_gb" type="number" step=".1" value="0"><button class="secondary">اعمال</button></form></div>
    <div class="card"><h3>کانفیگ‌های این اشتراک</h3><form method="post"><input type="hidden" name="action" value="config"><label>عنوان کانفیگ</label><input name="label" placeholder="سرور آلمان"><label>URI کانفیگ</label><textarea name="uri" required placeholder="vless://..."></textarea><button>افزودن کانفیگ</button></form><table><tr><th>عنوان</th><th>مقدمه URI</th><th>وضعیت</th><th>عملیات</th></tr>{cfgrows or '<tr><td colspan="4">کانفیگی وجود ندارد.</td></tr>'}</table></div>
    <div class="card"><form method="post" onsubmit="return confirm('این کاربر حذف شود؟')"><input type="hidden" name="action" value="delete_client"><button class="danger">حذف کامل کاربر</button></form></div>""","مدیریت کاربر")

@app.get("/sub/<token>")
def subscription(token):
    c=next((x for x in STATE["clients"].values() if secrets.compare_digest(x["token"],token)),None)
    if not c or not active(c):abort(404)
    if c.get("panel_id") and c.get("remote_subscription_url"):
        panel=STATE["panels"].get(c["panel_id"])
        if panel:
            try:
                upstream=requests.get(c["remote_subscription_url"],timeout=20,verify=panel["verify_tls"])
                upstream.raise_for_status()
                return Response(upstream.content,status=upstream.status_code,
                    headers={"Content-Type":upstream.headers.get("Content-Type","text/plain"),"Cache-Control":"no-store"})
            except Exception:abort(502)
    links=[x["uri"] for x in c["configs"] if x["enabled"]]
    if not links:return Response("No active configurations",status=404,mimetype="text/plain")
    data=base64.b64encode("\n".join(links).encode()).decode()
    title=base64.b64encode((STATE["settings"]["subscription_note"]+" "+c["username"]).encode()).decode()
    return Response(data,mimetype="text/plain; charset=utf-8",headers={"profile-title":"base64: "+title,"Cache-Control":"no-store","profile-update-interval":"6"})

@app.get("/logs")
@admin_required
def logs():
    rows="".join(f"<tr><td>{x['at']}</td><td>{x['msg']}</td></tr>" for x in STATE["logs"])
    return page(f'<div class="card"><h3>گزارش فعالیت</h3><table><tr><th>زمان</th><th>رویداد</th></tr>{rows or "<tr><td colspan=2>گزارشی وجود ندارد.</td></tr>"}</table></div>',"گزارش‌ها")

@app.errorhandler(404)
def nf(e):return page('<div class="card"><h2>یافت نشد</h2><a href="/">بازگشت</a></div>',"404"),404
@app.errorhandler(500)
def err(e):return page('<div class="card"><h2>خطای داخلی</h2><a href="/">بازگشت</a></div>',"خطا"),500

if __name__=="__main__":
    app.run(host="0.0.0.0",port=8080,debug=False)
