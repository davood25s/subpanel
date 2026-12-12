import os,re,uuid,time,base64,secrets,asyncio,threading,json,hashlib,html,contextvars,urllib.request,urllib.error,urllib.parse
from datetime import datetime,timezone
from functools import wraps
from urllib.parse import urlparse,quote
from flask import Flask,request,session,redirect,url_for,render_template_string,flash,Response,abort,jsonify
from contextlib import contextmanager
import PasarGuardNodeBridge as Bridge
from PasarGuardNodeBridge.common import service_pb2 as service

app=Flask(__name__); app.secret_key=secrets.token_hex(32)
app.config.update(SESSION_COOKIE_HTTPONLY=True,SESSION_COOKIE_SAMESITE="Lax",SESSION_COOKIE_SECURE=bool(os.getenv("RAILWAY_PUBLIC_DOMAIN")))
LOCK=threading.RLock()
PANEL_CTX=contextvars.ContextVar("panel_ctx",default="default")
STATE={"admin_user":"admin","admin_pass":"admin","settings":{"site_name":"مشتی","public_base_url":"","panel_url":"https://dab-production-441847e2.up.railway.app","panel_api_key":""},"panel_users":{},"nodes":{},"clients":{},"logs":[]}
CORE="Sukot-Core"
INBOUNDS=[("JX-VLESS-WS-1","vless",10001),("JX-VLESS-WS-2","vless",10002),("JX-TROJAN-WS","trojan",10003),("JX-VMESS-WS","vmess",10004),("JX-VLESS-HU","vless",10005),("JX-VLESS-WS-1-IP","vless",10011),("JX-VLESS-WS-2-IP","vless",10012),("JX-TROJAN-WS-IP","trojan",10013),("JX-VMESS-WS-IP","vmess",10014),("JX-VLESS-HU-IP","vless",10015)]
def log(s):
 with LOCK: STATE["logs"].insert(0,{"at":datetime.now().strftime("%Y-%m-%d %H:%M:%S"),"msg":str(s)[:240]}); del STATE["logs"][100:]
def admin(f):
 @wraps(f)
 def w(*a,**k):
  if not session.get("admin"): return redirect("/login")
  return f(*a,**k)
 return w
def run(c): return asyncio.run(c)
def api(n):
 p=urlparse(n["address"] if "://" in n["address"] else "https://"+n["address"])
 key=(n.get("key") or "").strip()
 try: uuid.UUID(key)
 except (ValueError, AttributeError): raise ValueError("API Key نامعتبر است؛ باید UUID واقعی ساخته‌شده توسط Node مشتی باشد.")
 ca=(n.get("server_ca") or "").strip()
 if not ca.startswith("-----BEGIN CERTIFICATE-----"):
  raise ValueError("گواهی TLS نود وارد نشده؛ کد اتصال JX1 مشتی یا متن Certificate را وارد کن.")
 return Bridge.create_node(connection=Bridge.NodeType.grpc,address=p.hostname,port=int(n.get("port") or p.port or 62050),api_port=int(n.get("api_port") or 62051),server_ca=ca,api_key=key,name=n["name"],default_timeout=20)
def info(n):
 async def x(): return await api(n).info()
 return run(x())
def remote_user(c):
 return Bridge.create_user(email=c["username"],proxies=Bridge.create_proxy(vmess_id=c["vmess"],vless_id=c["vless"],vless_flow=c.get("flow",""),trojan_password=c["trojan"]),inbounds=c["inbounds"])
def sync(n,c):
 async def x(): return await api(n).sync_users([remote_user(c)],timeout=20)
 return run(x())
def unsync(n,c):
 async def x(): return await api(n).sync_users([remote_user({**c,"inbounds":[]})],timeout=20)
 return run(x())
def usage(n,email):
 async def x(): return await api(n).get_stats(stat_type=service.StatType.UserStat,name=email,reset=False,timeout=15)
 return run(x())
def value_of(obj):
 for o in (getattr(obj,"stats",None) or [obj]):
  for k in ("value","total","usage"):
   v=getattr(o,k,None)
   if v is not None:
    try:return int(v)
    except:pass
  d=getattr(o,"download",None); u=getattr(o,"upload",None)
  if d is not None or u is not None:return int(d or 0)+int(u or 0)
 return None
def fmt(v):
 v=max(0,int(v or 0))
 for u in ("B","KB","MB","GB","TB"):
  if v<1024 or u=="TB":return f"{v:.1f} {u}"
  v/=1024
def expiry(s): return datetime.strptime(s,"%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp() if s else None
def active(c): return c.get("enabled",True) and (not c.get("expires") or c["expires"]>time.time()) and (not c.get("quota") or c.get("used",0)<c["quota"])
def update_usage(c):
 n=STATE["nodes"].get(c.get("node"))
 if n:
  v=value_of(usage(n,c["username"]))
  if v is not None:c["used"]=max(0,v)
def worker():
 while True:
  time.sleep(45)
  for c in list(STATE["clients"].values()):
   n=STATE["nodes"].get(c.get("node"))
   if n:
    try:update_usage(c)
    except Exception as e:log("usage poll error "+str(e))
   if n and not c.get("remote_off") and not active(c):
    try:unsync(n,c);c["remote_off"]=True;log("غیرفعال‌سازی خودکار "+c["username"])
    except Exception as e:log("disable error "+str(e))
BASE="""<!doctype html><html lang="fa" dir="rtl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{{title}}</title><style>
@import url('https://fonts.googleapis.com/css2?family=Vazirmatn:wght@400;500;600;700;800&display=swap');:root{--bg:#080d19;--card:#121d32;--line:#2a3b58;--muted:#9aabc5;--txt:#edf3ff}*{box-sizing:border-box}body{margin:0;background:radial-gradient(ellipse at 85% 0,#20365d,transparent 43%),var(--bg);color:var(--txt);font-family:Vazirmatn,sans-serif}a{color:#b5caff;text-decoration:none}.wrap{max-width:1200px;margin:auto;padding:22px}.top,.nav,.actions{display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap}.brand{font-size:24px;font-weight:800}.nav a{padding:8px 11px;border:1px solid var(--line);border-radius:10px}.muted,.hint{color:var(--muted)}.small,.hint{font-size:12px}.card{background:linear-gradient(145deg,#172540,#10182a);border:1px solid var(--line);border-radius:16px;padding:18px;margin:14px 0}.grid,.formgrid,.inbounds{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:12px}.stat{font-size:28px;font-weight:800}.btn,button{border:0;border-radius:10px;padding:10px 14px;background:linear-gradient(120deg,#557aff,#795cf5);color:white;font:600 14px Vazirmatn;cursor:pointer}.secondary{background:#293956}.danger{background:#a83d59}input,select,textarea{width:100%;background:#0b1427;border:1px solid #30415f;color:var(--txt);border-radius:10px;padding:11px;font:14px Vazirmatn;margin:5px 0 12px}input[type=checkbox]{width:auto}label{font-size:13px;color:#c3cee0}table{width:100%;border-collapse:collapse}th,td{text-align:right;padding:10px;border-bottom:1px solid var(--line);font-size:13px}th{color:#aabbd6}.flash{background:#193d37;border:1px solid #276b5c;padding:10px;border-radius:10px;margin:10px 0}.pill{background:#1c403a;color:#78e6bd;border-radius:30px;padding:3px 9px}.break{direction:ltr;text-align:left;overflow-wrap:anywhere}.inbound{padding:10px;border:1px solid var(--line);border-radius:10px;background:#0b1427}.login{max-width:420px;margin:10vh auto}@media(max-width:650px){.wrap{padding:12px}table{display:block;overflow:auto}}
/* مشتی visual refresh */
:root{--bg:#070b14;--card:#101a2d;--line:#263958;--muted:#93a8c8;--txt:#f2f6ff;--accent:#7c8cff;--cyan:#44d8d0}
body{background:radial-gradient(900px 500px at 100% -10%,#253b70 0%,transparent 62%),radial-gradient(700px 420px at 0% 30%,#142b3b 0%,transparent 65%),#070b14}
.wrap{max-width:1320px;padding:28px 22px}
.top{padding:14px 0 22px;border-bottom:1px solid #24334d;margin-bottom:22px}
.brand{letter-spacing:.4px;font-size:27px;background:linear-gradient(90deg,#fff,#a9bcff);-webkit-background-clip:text;background-clip:text;color:transparent}
.brand:before{content:"";display:inline-block;width:10px;height:10px;border-radius:3px;background:linear-gradient(135deg,#53e0d2,#7889ff);margin-left:10px;box-shadow:0 0 22px #6e8cff}
.nav{gap:8px}.nav a{border-color:#2b3c5b;background:#111d31;padding:9px 14px;transition:.2s}.nav a:hover{background:#243655;border-color:#7189ff;color:white}
.card{background:linear-gradient(145deg,rgba(22,36,61,.96),rgba(12,20,35,.98));border:1px solid #293c5e;border-radius:20px;padding:22px;margin:16px 0;box-shadow:0 14px 38px #02061155}
h2,h3,h4{letter-spacing:-.3px}h2{font-size:25px}h3{font-size:19px}
.grid{grid-template-columns:repeat(auto-fit,minmax(210px,1fr))}
.stat{font-size:32px;color:#f3f6ff}.stat-label{color:#9fb1d0;font-size:13px}
.btn,button{background:linear-gradient(120deg,#627cff,#8064ef);box-shadow:0 6px 18px #5d70ed33;transition:transform .15s,filter .15s}.btn:hover,button:hover{filter:brightness(1.12);transform:translateY(-1px)}
.secondary{background:#253957;box-shadow:none}.danger{background:#a83d59}
input,select,textarea{background:#091426;border-color:#2a3d5e}input:focus,select:focus,textarea:focus{outline:1px solid #7189ff;border-color:#7189ff}
table{border-collapse:separate;border-spacing:0 6px}th{font-size:12px;color:#9fb2d3}td{background:#0d192c;border:0;padding:13px 11px}td:first-child{border-radius:0 10px 10px 0}td:last-child{border-radius:10px 0 0 10px}
.pill{display:inline-block;background:#123e3b;color:#75e8c6;border:1px solid #22645a;padding:4px 11px}
.flash{background:#123a35;border-color:#267b69;color:#baf8e7}
.kpi{min-height:126px;display:flex;flex-direction:column;justify-content:center;gap:7px}.kpi .stat{font-size:29px}.sub-link{background:#071224;border:1px dashed #536b99;border-radius:13px;padding:14px;direction:ltr;text-align:left;overflow-wrap:anywhere;color:#b9d0ff}
.user-row:hover td{background:#152744}
@media(max-width:650px){.wrap{padding:12px}.top{align-items:flex-start}.brand{font-size:23px}.nav{width:100%}.nav a{font-size:12px;padding:7px 9px}.card{padding:16px;border-radius:16px}td,th{white-space:nowrap}}
</style></head><body><div class="wrap"><div class="top"><div><div class="brand">◈ {{site}} <span class="muted small">مشتی</span></div><div class="muted small">مدیریت کاربران پنل اصلی مشتی</div></div>{% if session.get('admin') %}<div class="nav"><a href="/">داشبورد</a><a href="/panel-users">کاربران</a><a href="/connect">اتصال مشتی</a><a href="/settings">تنظیمات</a><a href="/logs">گزارش</a><a href="/logout">خروج</a></div>{% endif %}</div>{% for m in get_flashed_messages() %}<div class="flash">{{m}}</div>{% endfor %}{{body|safe}}</div></body></html>"""
def page(body,title="مشتی"):return render_template_string(BASE,body=body,title=title,site=STATE["settings"]["site_name"])
@app.get("/health")
def health():return jsonify(status="ok",storage="sqlite_panels_and_subscriptions",core=CORE)
@app.route("/login",methods=["GET","POST"])
def login():
 if request.method=="POST":
  if secrets.compare_digest(request.form.get("username",""),STATE["admin_user"]) and secrets.compare_digest(request.form.get("password",""),STATE["admin_pass"]):session.clear();session["admin"]=1;log("admin login");return redirect("/")
  flash("نام کاربری یا رمز اشتباه است.")
 return page('<div class="card login"><h2>ورود مدیر</h2><form method="post"><label>نام کاربری</label><input name="username" required><label>رمز عبور</label><input name="password" type="password" required><button>ورود</button></form><p class="hint">ورود اولیه admin / admin</p></div>',"ورود")
@app.get("/logout")
def logout():session.clear();return redirect("/login")
@app.get("/")
@admin
def home():
 try:
  data=panel_api("GET","/api/users"); users=list_payload(data,"users")
  total=len(users); used=sum(int(u.get("used_traffic") or 0) for u in users); limited=sum(1 for u in users if (u.get("status") or "").lower()=="active")
  quota=sum(int(u.get("data_limit") or 0) for u in users)
  stats=f'<div class="grid"><div class="card kpi"><div class="stat-label">کل کاربران</div><div class="stat">{total}</div></div><div class="card kpi"><div class="stat-label">کاربران فعال</div><div class="stat">{limited}</div></div><div class="card kpi"><div class="stat-label">مصرف ثبت‌شده</div><div class="stat">{fmt(used)}</div></div><div class="card kpi"><div class="stat-label">مجموع سقف پلن‌ها</div><div class="stat">{fmt(quota) if quota else "نامحدود / تعریف‌نشده"}</div></div></div>'
 except Exception as e: stats=f'<div class="card"><p>برای نمایش آمار، اتصال پنل اصلی را بررسی کن.</p><p class="hint">{str(e)[:180]}</p><a class="btn" href="/connect">تنظیم اتصال</a></div>'
 return page(f'<div class="card"><div class="top"><div><h2>خوش آمدی به مشتی</h2><p class="hint">مرکز مدیریت اشتراک‌ها و کاربران پنل مشتی</p></div><a class="btn" href="/panel-users/new">＋ ساخت کاربر</a></div>{stats}<div class="grid"><div class="card"><h3>مدیریت کاربران</h3><p class="hint">جست‌وجو، مشاهده مصرف، ویرایش حجم و تاریخ انقضا و مدیریت اشتراک.</p><a class="btn" href="/panel-users">ورود به کاربران</a></div><div class="card"><h3>اتصال اصلی</h3><p class="hint">اتصال امن با آدرس پنل و API Key.</p><a class="btn secondary" href="/connect">تنظیم اتصال مشتی</a></div></div></div>',"داشبورد")

@app.route("/settings",methods=["GET","POST"])
@admin
def settings():
 if request.method=="POST":
  if request.form.get("action")=="site":STATE["settings"].update(site_name=request.form.get("site_name","مشتی").strip(),public_base_url=request.form.get("base","").strip().rstrip("/"));flash("ذخیره شد.")
  elif secrets.compare_digest(request.form.get("old",""),STATE["admin_pass"]) and len(request.form.get("new",""))>=8:STATE["admin_user"]=request.form.get("user","admin");STATE["admin_pass"]=request.form["new"];flash("رمز عوض شد.")
  else:flash("رمز فعلی اشتباه است یا رمز جدید کوتاه است.")
  return redirect("/settings")
 s=STATE["settings"]
 return page(f'<div class="card"><h3>تنظیمات</h3><form method="post"><input type="hidden" name="action" value="site"><label>عنوان</label><input name="site_name" value="{s["site_name"]}"><label>دامنه عمومی اشتراک</label><input name="base" value="{s["public_base_url"]}" placeholder="https://app.up.railway.app"><button>ذخیره</button></form></div><div class="card"><h3>تغییر رمز مدیر</h3><form method="post"><label>نام کاربری</label><input name="user" value="{STATE["admin_user"]}"><label>رمز فعلی</label><input name="old" type="password"><label>رمز جدید (۸ کاراکتر)</label><input name="new" type="password"><button>تغییر</button></form></div>',"تنظیمات")
@app.route("/nodes",methods=["GET","POST"])
@admin
def nodes():
 return redirect("/panel-users")
 if request.method=="POST":
  try:
   addr=request.form["address"].strip();addr=addr if "://" in addr else "https://"+addr;p=urlparse(addr)
   join_code=request.form.get("join_code","").strip()
   key=request.form.get("key","").strip();ca=request.form.get("server_ca","").strip()
   if join_code:
    if not join_code.startswith("JX1."): raise ValueError("کد اتصال باید با JX1. شروع شود.")
    raw=join_code[4:];payload=json.loads(base64.urlsafe_b64decode(raw+"="*(-len(raw)%4)))
    key=payload.get("api_key","").strip();ca=payload.get("cert","").strip()
   n={"name":request.form.get("name","مشتی Node").strip() or "مشتی Node","address":addr.rstrip("/"),"port":int(request.form.get("port") or p.port or 62050),"api_port":int(request.form.get("api_port") or 62051),"key":key,"server_ca":ca,"connection":"grpc"}
   inf=info(n);nid=uuid.uuid4().hex[:10];STATE["nodes"][nid]=n;log("node added "+n["name"]);flash("اتصال gRPC به Node مشتی موفق بود؛ Node ثبت شد.")
  except Exception as e:flash("اتصال ناموفق: "+str(e)[:220])
  return redirect("/nodes")
 rows="".join(f'<tr><td>{n["name"]}</td><td class="break">{n["address"]}</td><td>{n["port"]} / {n["api_port"]}</td><td><form method="post" action="/nodes/{i}/test"><button class="secondary">تست</button></form></td><td><form method="post" action="/nodes/{i}/delete"><button class="danger">حذف</button></form></td></tr>' for i,n in STATE["nodes"].items())
 return page(f'<div class="card"><h3>اتصال به مشتی-Panel-V2</h3><form method="post"><div class="formgrid"><div><label>نام</label><input name="name" value="مشتی"></div><div><label>دامنه TCP Proxy مشتی</label><input name="address" placeholder="xxxx.proxy.rlwy.net" required></div><div><label>پورت عمومی TCP Proxy</label><input name="port" type="number" value="62050" required></div><div><label>پورت API مدیریتی Node</label><input name="api_port" type="number" value="62051"></div><div><label>API Key (UUID)</label><input name="key" type="password" placeholder="از Node مشتی"></div></div><label>کد اتصال JX1 از صفحه API Keys ← Locations مشتی</label><textarea name="join_code" rows="3" placeholder="JX1...."></textarea><label>یا گواهی TLS نود (PEM) در صورت ورود دستی API Key</label><textarea name="server_ca" rows="4" placeholder="-----BEGIN CERTIFICATE-----"></textarea><p class="hint">حالت پیشنهادی: کد JX1 را وارد کن تا API Key و Certificate به‌صورت خودکار استخراج شوند. اگر دستی وارد می‌کنی، هر دو مقدار API Key و گواهی PEM لازم‌اند. نوع اتصال gRPC است؛ پورت داخلی پیش‌فرض Node برابر 62050 است. در Railway مقدار public TCP Proxy port را وارد کن، نه لزوماً 62050.</p><button>تست gRPC و ثبت Node</button></form></div><div class="card"><h3>Nodeهای ثبت‌شده</h3><table><tr><th>نام</th><th>آدرس</th><th>پورت سرویس/API</th><th>تست</th><th>حذف</th></tr>{rows or "<tr><td colspan=5>Node ثبت نشده</td></tr>"}</table></div>',"نودها")
@app.post("/nodes/<nid>/test")
@admin
def node_test(nid):
 try:info(STATE["nodes"][nid]);flash("ارتباط Node برقرار است.")
 except Exception as e:flash("خطا: "+str(e)[:200])
 return redirect("/nodes")
@app.post("/nodes/<nid>/delete")
@admin
def node_delete(nid):
 if any(c.get("node")==nid for c in STATE["clients"].values()):flash("ابتدا کاربران این Node را حذف کن.")
 else:STATE["nodes"].pop(nid,None);flash("Node حذف شد.")
 return redirect("/nodes")
def inbound_html():
 return "".join(f'<div class="inbound"><label><input type="checkbox" name="inbounds" value="{t}"> <b>{t}</b></label><span class="hint">{p.upper()} · :{port} · {CORE}</span></div>' for t,p,port in INBOUNDS)
@app.get("/clients")
@admin
def clients():
 return redirect("/panel-users")
 rows=""
 for i,c in STATE["clients"].items():
  ex=datetime.fromtimestamp(c["expires"]).strftime("%Y-%m-%d") if c.get("expires") else "بدون انقضا"
  rows+=f'<tr><td>{c["username"]}</td><td>{c["name"]}</td><td>{"فعال" if active(c) else "غیرفعال"}</td><td>{fmt(c["used"])}</td><td>{fmt(c["quota"]-c["used"]) if c["quota"] else "نامحدود"}</td><td>{ex}</td><td><a href="/clients/{i}">مدیریت</a></td></tr>'
 return page(f'<div class="card"><div class="top"><h3>کاربران</h3><a class="btn" href="/clients/new">ساخت کاربر</a></div><table><tr><th>شناسه</th><th>نام</th><th>وضعیت</th><th>مصرف</th><th>باقی‌مانده</th><th>انقضا</th><th></th></tr>{rows or "<tr><td colspan=7>خالی</td></tr>"}</table></div>',"کاربران")
@app.route("/clients/new",methods=["GET","POST"])
@admin
def client_new():
 return redirect("/panel-users/new")
 if request.method=="POST":
  try:
   u=request.form["username"].strip()
   if not re.fullmatch(r"[A-Za-z0-9_.-]{3,64}",u) or any(c["username"]==u for c in STATE["clients"].values()):raise ValueError("شناسه نامعتبر یا تکراری است.")
   nid=request.form["node"];n=STATE["nodes"].get(nid)
   if not n:raise ValueError("Node را انتخاب کن.")
   ins=request.form.getlist("inbounds");known={x[0]:x for x in INBOUNDS}
   if not ins or any(x not in known for x in ins):raise ValueError("اینباند انتخاب نشده.")
   protos={known[x][1] for x in ins}
   if len(protos)!=1:raise ValueError("در هر کاربر فقط یک پروتکل انتخاب کن.")
   c={"id":uuid.uuid4().hex[:12],"username":u,"name":request.form.get("name",""),"token":secrets.token_urlsafe(36),"node":nid,"inbounds":ins,"protocol":next(iter(protos)),"vless":str(uuid.uuid4()),"vmess":str(uuid.uuid4()),"trojan":secrets.token_urlsafe(24),"flow":request.form.get("flow",""),"quota":int(float(request.form.get("quota") or 0)*1024**3),"used":0,"expires":expiry(request.form.get("expires","")),"enabled":True,"remote_off":False,"note":request.form.get("note",""),"connection":{}}
   sync(n,c);STATE["clients"][c["id"]]=c;log("user synced "+u);flash("کاربر با موفقیت روی Node Sync شد.")
   return redirect("/clients/"+c["id"])
  except Exception as e:flash("خطا: "+str(e)[:230])
 opts="".join(f'<option value="{i}">{n["name"]} — {n["address"]}</option>' for i,n in STATE["nodes"].items())
 return page(f'<div class="card"><h3>ساخت کاربر روی {CORE}</h3><form method="post"><div class="formgrid"><div><label>Node</label><select name="node" required>{opts}</select></div><div><label>شناسه کاربر</label><input name="username" required></div><div><label>نام</label><input name="name"></div><div><label>حجم GB (صفر نامحدود)</label><input name="quota" type="number" step=".1" value="0"></div><div><label>انقضا</label><input name="expires" type="date"></div><div><label>VLESS flow</label><input name="flow" placeholder="xtls-rprx-vision"></div></div><h4>اینباندها</h4><div class="inbounds">{inbound_html()}</div><p class="hint">فقط اینباندهای هم‌پروتکل را همزمان انتخاب کن.</p><label>یادداشت</label><textarea name="note"></textarea><button>ساخت و Sync</button></form></div>',"کاربر جدید")
def make_uri(c,tag,cfg):
 proto=next(x[1] for x in INBOUNDS if x[0]==tag);host=cfg.get("host","").strip();port=cfg.get("port")
 if not host:return ""
 net=cfg.get("network","ws");sec=cfg.get("security","tls");path=cfg.get("path","/");sni=cfg.get("sni") or host;wh=cfg.get("ws_host","")
 name=quote(c["username"]+"-"+tag,safe="")
 q={"type":net,"security":sec}
 if net=="ws":q.update(path=path,host=wh)
 if sec in ("tls","reality"):q["sni"]=sni
 query="&".join(quote(k)+"="+quote(str(v),safe="/") for k,v in q.items() if v)
 if proto=="vless":
  if c.get("flow"):query+="&flow="+quote(c["flow"])
  return f'vless://{c["vless"]}@{host}:{port}?{query}#{name}'
 if proto=="trojan":return f'trojan://{quote(c["trojan"],safe="")}@{host}:{port}?{query}#{name}'
 obj={"v":"2","ps":c["username"]+"-"+tag,"add":host,"port":str(port),"id":c["vmess"],"aid":"0","scy":"auto","net":net,"type":"none","host":wh,"path":path if net=="ws" else "","tls":"tls" if sec=="tls" else "","sni":sni}
 return "vmess://"+base64.b64encode(json.dumps(obj,separators=(",",":")).encode()).decode()
@app.route("/clients/<cid>",methods=["GET","POST"])
@admin
def client_detail(cid):
 c=STATE["clients"].get(cid)
 if not c:abort(404)
 if request.method=="POST":
  try:
   act=request.form["action"];n=STATE["nodes"].get(c["node"])
   if act=="save":
    c["name"]=request.form.get("name","");c["quota"]=int(float(request.form.get("quota") or 0)*1024**3);c["expires"]=expiry(request.form.get("expires",""));c["note"]=request.form.get("note","");c["enabled"]=request.form.get("enabled")=="on"
    if n:
     if active(c):sync(n,c);c["remote_off"]=False
     else:unsync(n,c);c["remote_off"]=True
   elif act=="conn":
    tag=request.form["tag"]
    if tag not in c["inbounds"]:raise ValueError("inbound نامعتبر")
    default=next(x[2] for x in INBOUNDS if x[0]==tag)
    cfg={"host":request.form.get("host",""),"port":int(request.form.get("port") or default),"network":request.form.get("network","ws"),"security":request.form.get("security","tls"),"path":request.form.get("path","/"),"sni":request.form.get("sni",""),"ws_host":request.form.get("ws_host","")}
    c["connection"][tag]=cfg
   elif act=="refresh":update_usage(c);flash("آمار از Node خوانده شد.")
   elif act=="delete":
    if n:unsync(n,c)
    STATE["clients"].pop(cid);flash("کاربر از Node حذف شد.");return redirect("/clients")
   if act!="refresh":flash("تغییرات ذخیره شد.")
  except Exception as e:flash("خطا: "+str(e)[:220])
  return redirect("/clients/"+cid)
 try:update_usage(c)
 except Exception as e:log("stats error "+str(e))
 ex=datetime.fromtimestamp(c["expires"]).strftime("%Y-%m-%d") if c.get("expires") else ""
 base=STATE["settings"]["public_base_url"] or request.url_root.rstrip("/");sub=base+"/sub/"+c["token"]
 forms="";uris=[]
 for tag in c["inbounds"]:
  cfg=c["connection"].get(tag,{});default=next(x[2] for x in INBOUNDS if x[0]==tag);uri=make_uri(c,tag,cfg)
  if uri:uris.append(uri)
  forms+=f'<div class="card"><h4>{tag}</h4><form method="post"><input type="hidden" name="action" value="conn"><input type="hidden" name="tag" value="{tag}"><div class="formgrid"><div><label>Host عمومی</label><input name="host" value="{cfg.get("host","")}" required></div><div><label>Port</label><input name="port" type="number" value="{cfg.get("port",default)}"></div><div><label>Transport</label><select name="network"><option value="ws">WebSocket</option><option value="tcp">TCP</option><option value="grpc">gRPC</option><option value="httpupgrade">HTTPUpgrade</option></select></div><div><label>Security</label><select name="security"><option value="tls">TLS</option><option value="none">None</option><option value="reality">Reality</option></select></div><div><label>Path</label><input name="path" value="{cfg.get("path","/")}"></div><div><label>WS Host</label><input name="ws_host" value="{cfg.get("ws_host","")}"></div><div><label>SNI</label><input name="sni" value="{cfg.get("sni","")}"></div></div><button>ذخیره اتصال</button></form>{("<p class=break>"+uri+"</p>") if uri else "<p class=hint>برای تولید لینک، Host را وارد و ذخیره کن.</p>"}</div>'
 links="\n".join(uris)
 body = f"""
<div class="card">
<h3>{c["username"]}</h3>
<p class="break">{sub}</p>
<button class="secondary" onclick="navigator.clipboard.writeText('{sub}')">کپی اشتراک</button>
<p>مصرف: {fmt(c["used"])} | سقف: {fmt(c["quota"]) if c["quota"] else "نامحدود"} | {"فعال" if active(c) else "غیرفعال"}</p>
<form method="post"><input type="hidden" name="action" value="refresh"><button class="secondary">تازه‌سازی آمار</button></form>
</div>
<div class="card"><h3>تنظیمات کاربر</h3>
<form method="post">
<input type="hidden" name="action" value="save">
<label>نام</label><input name="name" value="{c["name"]}">
<label>حجم GB</label><input name="quota" type="number" step=".1" value="{c["quota"]/1024**3:.2f}">
<label>انقضا</label><input name="expires" type="date" value="{ex}">
<label><input type="checkbox" name="enabled" {"checked" if c["enabled"] else ""}> فعال</label>
<textarea name="note">{c["note"]}</textarea><button>ذخیره و Sync</button>
</form></div>
<h3>تولید کانفیگ</h3>
<p class="hint">Host، TLS، path و SNI را مطابق پیکربندی واقعی Core وارد کن؛ این مقادیر از tag و port قابل حدس نیستند.</p>
{forms}
<div class="card"><h3>کانفیگ‌های اشتراک</h3><textarea readonly rows="6">{links}</textarea>
<button class="secondary" onclick="navigator.clipboard.writeText(document.querySelector('textarea[readonly]').value)">کپی کانفیگ‌ها</button></div>
<div class="card"><form method="post" onsubmit="return confirm('کاربر حذف شود؟')">
<input type="hidden" name="action" value="delete"><button class="danger">حذف کاربر از Node</button></form></div>
"""
 return page(body, "مدیریت کاربر")
@app.get("/sub/<token>")
def subscription(token):
 c=next((x for x in STATE["clients"].values() if secrets.compare_digest(x["token"],token)),None)
 if not c or not active(c):abort(404)
 links=[make_uri(c,t,c["connection"].get(t,{})) for t in c["inbounds"]];links=[x for x in links if x]
 if not links:return Response("No configured inbounds",404,mimetype="text/plain")
 data=base64.b64encode("\n".join(links).encode()).decode()
 return Response(data,mimetype="text/plain",headers={"profile-title":"base64: "+base64.b64encode(("مشتی "+c["username"]).encode()).decode(),"Cache-Control":"no-store","profile-update-interval":"6"})
@app.get("/logs")
@admin
def logs():
 rows="".join(f'<tr><td>{x["at"]}</td><td>{x["msg"]}</td></tr>' for x in STATE["logs"])
 return page(f'<div class="card"><h3>گزارش‌ها</h3><table><tr><th>زمان</th><th>رویداد</th></tr>{rows}</table></div>',"گزارش")
@app.errorhandler(404)
def nf(e):return page('<div class="card">صفحه پیدا نشد <a href="/">بازگشت</a></div>',"404"),404

# Direct HTTPS integration with the مشتی / PasarGuard panel using a panel API key.
def panel_api_direct(p,method="GET",path="/api/admin",payload=None):
 base=(p.get("panel_url") or "").strip().rstrip("/"); key=(p.get("panel_api_key") or "").strip()
 if not base or not key: raise ValueError("آدرس و API Key پنل الزامی است.")
 data=json.dumps(payload).encode() if payload is not None else None
 headers={"Accept":"application/json","X-Api-Key":key}
 if data is not None: headers["Content-Type"]="application/json"
 req=urllib.request.Request(base+path,data=data,method=method,headers=headers)
 try:
  with urllib.request.urlopen(req,timeout=20) as resp:
   raw=resp.read().decode(); return json.loads(raw) if raw.strip() else {}
 except urllib.error.HTTPError as e:
  raw=e.read().decode(errors="replace")
  try: val=json.loads(raw)
  except Exception: val={"detail":raw[:300]}
  raise RuntimeError(f"API مشتی ({e.code}): {val.get('detail',val)}")
 except urllib.error.URLError as e: raise RuntimeError("ارتباط با پنل برقرار نشد: "+str(e.reason))
def panel_api(method,path,payload=None,panel_id=None):
 return panel_api_direct(get_panel(panel_id or PANEL_CTX.get()),method,path,payload)


def list_payload(obj,key):
 if isinstance(obj,list): return obj
 if isinstance(obj,dict): return obj.get(key) or obj.get("items") or []
 return []

# Durable per-user subscription links and manually managed external configs.
# Mount a Railway Volume at /data so this SQLite database survives deployments.
try:
 DATA_DIR=os.getenv('DATA_DIR','/data')
 os.makedirs(DATA_DIR,exist_ok=True)
except OSError:
 DATA_DIR='/tmp/mushti-data'
 os.makedirs(DATA_DIR,exist_ok=True)
DB_PATH=os.path.join(DATA_DIR,'mushti.sqlite3')
@contextmanager
def db():
 import sqlite3
 con=sqlite3.connect(DB_PATH,timeout=20)
 con.row_factory=sqlite3.Row
 try:
  yield con
  con.commit()
 except Exception:
  con.rollback()
  raise
 finally:
  con.close()
def init_db():
 with db() as con:
  con.execute('CREATE TABLE IF NOT EXISTS panels (id TEXT PRIMARY KEY, name TEXT NOT NULL, panel_url TEXT NOT NULL, panel_api_key TEXT NOT NULL, created_at TEXT NOT NULL)')
  if not con.execute("SELECT 1 FROM panels LIMIT 1").fetchone():
   st=STATE["settings"]; con.execute("INSERT INTO panels VALUES(?,?,?,?,?)",("default","پنل اول",st.get("panel_url",""),st.get("panel_api_key",""),datetime.now(timezone.utc).isoformat()))
  cols={r[1] for r in con.execute('PRAGMA table_info(subscriptions)').fetchall()}
  if cols and 'panel_id' not in cols:
   con.execute('ALTER TABLE subscriptions RENAME TO subscriptions_legacy')
   con.execute('CREATE TABLE subscriptions (panel_id TEXT NOT NULL, username TEXT NOT NULL, token TEXT UNIQUE NOT NULL, source_url TEXT, PRIMARY KEY(panel_id,username))')
   oldcols={r[1] for r in con.execute('PRAGMA table_info(subscriptions_legacy)').fetchall()}
   source="source_url" if "source_url" in oldcols else "NULL"
   con.execute(f'INSERT INTO subscriptions(panel_id,username,token,source_url) SELECT "default",username,token,{source} FROM subscriptions_legacy')
   con.execute('DROP TABLE subscriptions_legacy')
  else:
   con.execute('CREATE TABLE IF NOT EXISTS subscriptions (panel_id TEXT NOT NULL, username TEXT NOT NULL, token TEXT UNIQUE NOT NULL, source_url TEXT, PRIMARY KEY(panel_id,username))')
  cols={r[1] for r in con.execute('PRAGMA table_info(subscription_configs)').fetchall()}
  if cols and 'panel_id' not in cols:
   con.execute('ALTER TABLE subscription_configs RENAME TO subscription_configs_legacy')
   con.execute('CREATE TABLE subscription_configs (id INTEGER PRIMARY KEY AUTOINCREMENT, panel_id TEXT NOT NULL, username TEXT NOT NULL, label TEXT NOT NULL, uri TEXT NOT NULL, enabled INTEGER NOT NULL DEFAULT 1, created_at TEXT NOT NULL)')
   con.execute('INSERT INTO subscription_configs(id,panel_id,username,label,uri,enabled,created_at) SELECT id,"default",username,label,uri,enabled,created_at FROM subscription_configs_legacy')
   con.execute('DROP TABLE subscription_configs_legacy')
  else:
   con.execute('CREATE TABLE IF NOT EXISTS subscription_configs (id INTEGER PRIMARY KEY AUTOINCREMENT, panel_id TEXT NOT NULL, username TEXT NOT NULL, label TEXT NOT NULL, uri TEXT NOT NULL, enabled INTEGER NOT NULL DEFAULT 1, created_at TEXT NOT NULL)')
  cols={r[1] for r in con.execute('PRAGMA table_info(subscription_name_overrides)').fetchall()}
  if cols and 'panel_id' not in cols:
   con.execute('ALTER TABLE subscription_name_overrides RENAME TO subscription_name_overrides_legacy')
   con.execute('CREATE TABLE subscription_name_overrides (panel_id TEXT NOT NULL, username TEXT NOT NULL, config_key TEXT NOT NULL, custom_name TEXT NOT NULL, PRIMARY KEY(panel_id,username,config_key))')
   con.execute('INSERT INTO subscription_name_overrides SELECT "default",username,config_key,custom_name FROM subscription_name_overrides_legacy')
   con.execute('DROP TABLE subscription_name_overrides_legacy')
  else:
   con.execute('CREATE TABLE IF NOT EXISTS subscription_name_overrides (panel_id TEXT NOT NULL, username TEXT NOT NULL, config_key TEXT NOT NULL, custom_name TEXT NOT NULL, PRIMARY KEY(panel_id,username,config_key))')

def get_panel(panel_id=None):
 pid=panel_id or "default"
 with db() as con: row=con.execute("SELECT id,name,panel_url,panel_api_key FROM panels WHERE id=?",(pid,)).fetchone()
 if not row: raise ValueError("پنل انتخاب‌شده وجود ندارد.")
 return dict(row)

def all_panels():
 with db() as con: return [dict(x) for x in con.execute("SELECT id,name,panel_url,panel_api_key FROM panels ORDER BY created_at").fetchall()]

@app.before_request
def choose_panel_context():
 if request.path.startswith("/s/"): return
 pid=request.values.get("panel_id") or request.args.get("panel_id")
 if pid: session["active_panel_id"]=pid
 PANEL_CTX.set(session.get("active_panel_id","default"))
def subscription_token(username,panel_id=None):
 pid=panel_id or PANEL_CTX.get()
 with db() as con:
  row=con.execute('SELECT token FROM subscriptions WHERE panel_id=? AND username=?',(pid,username)).fetchone()
  if row:return row['token']
  token=secrets.token_urlsafe(36)
  con.execute('INSERT INTO subscriptions(panel_id,username,token) VALUES(?,?,?)',(pid,username,token))
  return token
init_db()

@app.route("/connect",methods=["GET","POST"])
@admin
def connect_sukot():
 if request.method=="POST":
  action=request.form.get("action","save"); pid=request.form.get("panel_id","").strip()
  if action=="delete":
   if pid=="default": flash("پنل اول قابل حذف نیست.")
   else:
    with db() as con: con.execute("DELETE FROM panels WHERE id=?",(pid,))
    if session.get("active_panel_id")==pid: session["active_panel_id"]="default"
    flash("پنل حذف شد؛ لینک‌های قبلی آن دیگر قابل دریافت نیستند.")
   return redirect("/connect")
  name=request.form.get("name","").strip()[:80]; base=request.form.get("panel_url","").strip().rstrip("/"); key=request.form.get("panel_api_key","").strip()
  try:
   if not name or not base or not key: raise ValueError("نام، آدرس و API Key الزامی است.")
   if not pid:
    default_panel=get_panel("default")
    if not default_panel.get("panel_api_key"): pid="default"
   test={"id":pid or uuid.uuid4().hex[:16],"name":name,"panel_url":base,"panel_api_key":key}
   panel_api_direct(test)
   with db() as con:
    if pid: con.execute("UPDATE panels SET name=?,panel_url=?,panel_api_key=? WHERE id=?",(name,base,key,pid))
    else: con.execute("INSERT INTO panels VALUES(?,?,?,?,?)",(test["id"],name,base,key,datetime.now(timezone.utc).isoformat()))
   session["active_panel_id"]=test["id"]
   flash("اتصال تست شد و پنل ذخیره شد.")
  except Exception as e: flash("اتصال ناموفق: "+str(e)[:220])
  return redirect("/connect")
 panels=all_panels()
 rows="".join(f'<tr><td>{html.escape(p["name"])}</td><td class="break">{html.escape(p["panel_url"])}</td><td><a class="btn secondary" href="/panel-users?panel_id={p["id"]}">کاربران</a> <form style="display:inline" method="post"><input type="hidden" name="action" value="delete"><input type="hidden" name="panel_id" value="{p["id"]}"><button class="danger" onclick="return confirm(\'حذف پنل؟\')">حذف</button></form></td></tr>' for p in panels)
 return page(f"""<div class="card"><h2>مدیریت پنل‌ها</h2><p class="hint">بدون محدودیت می‌توانی پنل اضافه کنی. هر پنل کاربران و اشتراک‌های مستقل خودش را دارد.</p><form method="post"><label>نام پنل</label><input name="name" required><label>آدرس پنل</label><input name="panel_url" type="url" required placeholder="https://panel.example.com"><label>API Key</label><input name="panel_api_key" type="password" required><button>تست اتصال و افزودن</button></form></div><div class="card"><h3>پنل‌های ثبت‌شده ({len(panels)})</h3><table><tr><th>نام</th><th>آدرس</th><th>عملیات</th></tr>{rows}</table></div>""","مدیریت پنل‌ها")

@app.get("/panel-users")
@admin
def panel_users():
 try:
  data=panel_api("GET","/api/users")
  users=list_payload(data,"users")
  rows=""
  for u in users:
   username=str(u.get("username","")); used=int(u.get("used_traffic") or 0); limit=int(u.get("data_limit") or 0)
   left=max(0,limit-used) if limit else None
   status=str(u.get("status","unknown")); status_fa={"active":"فعال","disabled":"غیرفعال","limited":"محدود","expired":"منقضی","on_hold":"در انتظار"}.get(status.lower(),status)
   rows+=f'<tr class="user-row"><td><b>{username}</b></td><td><span class="pill">{status_fa}</span></td><td>{fmt(used)}</td><td>{fmt(limit) if limit else "نامحدود"}</td><td>{fmt(left) if left is not None else "—"}</td><td><a class="btn secondary" href="/panel-users/{quote(username,safe="")}?panel_id={PANEL_CTX.get()}">مدیریت کاربر ←</a></td></tr>'
  return page(f"""<div class="card"><div class="top"><div><h2>کاربران مشتی</h2><p class="hint">مدیریت کامل اشتراک‌ها، حجم و کانفیگ هر کاربر</p></div><a class="btn" href="/panel-users/new?panel_id={PANEL_CTX.get()}">＋ کاربر جدید</a></div><input id="userSearch" placeholder="جست‌وجوی نام کاربر..." oninput="filterمشتیUsers(this.value)"><script>function filterمشتیUsers(q){{q=q.toLowerCase();document.querySelectorAll(".user-row").forEach(function(r){{r.style.display=r.innerText.toLowerCase().includes(q)?"":"none"}})}}</script><div style="overflow:auto"><table><tr><th>کاربر</th><th>وضعیت</th><th>مصرف‌شده</th><th>سقف حجم</th><th>باقی‌مانده</th><th>مدیریت</th></tr>{rows or "<tr><td colspan=6>کاربری پیدا نشد</td></tr>"}</table></div><p class="hint">آمار از API پنل اصلی دریافت می‌شود و اطلاعات ساختگی یا محلی نیست.</p></div>""","کاربران مشتی")
 except Exception as e:
  return page(f'<div class="card"><h3>دریافت کاربران ممکن نشد</h3><p>{str(e)[:300]}</p><a class="btn" href="/connect">تنظیم اتصال</a></div>',"کاربران مشتی")

@app.route("/panel-users/<path:username>",methods=["GET","POST"])
@admin
def panel_user_detail(username):
 try:
  path="/api/user/by-username/"+quote(username,safe="")
  u=panel_api("GET",path)
  if not isinstance(u,dict): raise ValueError("پاسخ اطلاعات کاربر معتبر نیست.")
  if request.method=="POST":
   action=request.form.get("action")
   if action=="save":
    gb=float(request.form.get("data_limit_gb") or 0)
    if gb<0: raise ValueError("حجم نمی‌تواند منفی باشد.")
    exp=request.form.get("expire","").strip()
    payload={"data_limit":int(gb*1024**3),"status":request.form.get("status","active"),"note":request.form.get("note","")}
    if exp:
     payload["expire"]=datetime.strptime(exp,"%Y-%m-%d").replace(tzinfo=timezone.utc).isoformat()
    else: payload["expire"]=0
    panel_api("PUT","/api/user/"+quote(username,safe=""),payload)
    flash("تنظیمات کاربر در پنل اصلی ذخیره شد.")
   elif action=="reset":
    panel_api("POST","/api/user/"+quote(username,safe="")+"/reset")
    flash("مصرف کاربر در پنل اصلی صفر شد.")
   return redirect("/panel-users/"+quote(username,safe="")+"?panel_id="+PANEL_CTX.get())
  used=int(u.get("used_traffic") or 0); limit=int(u.get("data_limit") or 0); left=max(0,limit-used) if limit else None
  exp=u.get("expire") or ""; exp_date=str(exp)[:10] if exp else ""
  panel_sub=str(u.get("subscription_url") or "")
  if panel_sub and not panel_sub.startswith(("https://","http://")): panel_sub=get_panel(PANEL_CTX.get()).get("panel_url","").rstrip("/")+"/"+panel_sub.lstrip("/")
  token=subscription_token(username,PANEL_CTX.get())
  if panel_sub:
   with db() as con: con.execute("UPDATE subscriptions SET source_url=? WHERE panel_id=? AND username=?",(panel_sub,PANEL_CTX.get(),username))
  base=STATE["settings"].get("public_base_url") or request.url_root.rstrip("/")
  sub=base+"/s/"+token
  pset=u.get("proxy_settings") or {}; protocols=[k for k,v in pset.items() if v]
  protocol_cards="".join(f'<div class="inbound"><b>{k.upper()}</b><p class="hint">این پروتکل در اشتراک این کاربر فعال است.</p></div>' for k in protocols) or '<p class="hint">اطلاعات پروتکل در پاسخ API ارائه نشده؛ لینک اشتراک اصلی، کانفیگ‌های فعال را ارائه می‌کند.</p>'
  status=str(u.get("status","active")); statuses="".join(f'<option value="{v}" {"selected" if status==v else ""}>{label}</option>' for v,label in [("active","فعال"),("disabled","غیرفعال"),("on_hold","در انتظار"),("limited","محدود")])
  return page(f"""<div class="card"><div class="top"><div><h2>{username}</h2><p class="hint">صفحه اختصاصی مدیریت اشتراک</p></div><a class="btn secondary" href="/panel-users">بازگشت به کاربران</a></div><div class="grid"><div class="card kpi"><div class="stat-label">مصرف‌شده</div><div class="stat">{fmt(used)}</div></div><div class="card kpi"><div class="stat-label">حجم کل</div><div class="stat">{fmt(limit) if limit else "نامحدود"}</div></div><div class="card kpi"><div class="stat-label">باقی‌مانده</div><div class="stat">{fmt(left) if left is not None else "نامحدود"}</div></div><div class="card kpi"><div class="stat-label">وضعیت</div><div class="stat">{status}</div></div></div><h3>لینک اختصاصی اشتراک مشتی</h3><div class="sub-link">{sub}</div><p><button class="secondary" onclick="navigator.clipboard.writeText({json.dumps(sub)})">کپی لینک اشتراک مشتی</button> <a class="btn" href="/panel-users/{quote(username,safe="")}/configs?panel_id={PANEL_CTX.get()}">مدیریت کانفیگ‌های اشتراک</a></p><p class="hint">این لینک مستقل از لینک اشتراک پنل اصلی است و فقط کانفیگ‌هایی را نمایش می‌دهد که در مشتی اضافه و فعال کرده‌ای.</p>{("<p class=hint>لینک اشتراک پنل اصلی: <span class=sub-link>"+panel_sub+"</span></p>") if panel_sub else ""}</div><div class="card"><h3>ویرایش حجم و وضعیت</h3><form method="post"><input type="hidden" name="action" value="save"><div class="formgrid"><div><label>حجم کل (GB) — صفر یعنی نامحدود</label><input name="data_limit_gb" type="number" step="0.1" min="0" value="{limit/1024**3:.2f}"></div><div><label>تاریخ انقضا</label><input name="expire" type="date" value="{exp_date}"></div><div><label>وضعیت کاربر</label><select name="status">{statuses}</select></div></div><label>یادداشت</label><textarea name="note">{u.get("note") or ""}</textarea><button>ذخیره تغییرات در پنل اصلی</button></form><form method="post" onsubmit="return confirm('مصرف این کاربر صفر شود؟')"><input type="hidden" name="action" value="reset"><button class="secondary">صفر کردن مصرف</button></form></div><div class="card"><h3>کانفیگ‌های این اشتراک</h3><p class="hint">کانفیگ‌های کامل و به‌روز از لینک اشتراک اختصاصی خود کاربر دریافت می‌شوند. این پنل اطلاعات Host و تنظیمات Core را حدس نمی‌زند.</p><div class="inbounds">{protocol_cards}</div>{("<a class=btn href="+json.dumps(sub)+" target=_blank>مشاهده کانفیگ‌های اشتراک</a>") if sub else ""}</div>""","مدیریت اشتراک")
 except Exception as e:
  return page(f'<div class="card"><h3>دریافت اطلاعات کاربر ناموفق بود</h3><p>{str(e)[:300]}</p><a class="btn" href="/panel-users">بازگشت</a></div>',"خطای کاربر")

@app.route('/panel-users/<path:username>/configs',methods=['GET','POST'])
@admin
def panel_user_configs(username):
 try:
  detail=panel_api('GET','/api/user/by-username/'+quote(username,safe=''))
  if not isinstance(detail,dict): raise ValueError('اطلاعات کاربر معتبر نیست.')
  with db() as con:
   owner=con.execute('SELECT source_url FROM subscriptions WHERE panel_id=? AND username=?',(PANEL_CTX.get(),username)).fetchone()
  source_url=(owner['source_url'] if owner else '') or str(detail.get('subscription_url') or '')
  if source_url and not source_url.startswith(('https://','http://')):
   source_url=get_panel(PANEL_CTX.get()).get('panel_url','').rstrip('/')+'/'+source_url.lstrip('/')
  if source_url:
   with db() as con: con.execute('UPDATE subscriptions SET source_url=? WHERE panel_id=? AND username=?',(source_url,PANEL_CTX.get(),username))
  upstream=[]
  upstream_error=''
  if source_url:
   try: upstream=fetch_main_subscription(source_url,PANEL_CTX.get())
   except Exception as e: upstream_error=str(e)[:160]
  if request.method=='POST':
   action=request.form.get('action','')
   if action=='add':
    label=request.form.get('label','').strip()[:80]; uri=request.form.get('uri','').strip()
    allowed=('vless://','vmess://','trojan://','ss://','ssr://','hysteria://','hysteria2://','tuic://','wireguard://')
    if not label: raise ValueError('برای کانفیگ نام وارد کن.')
    if not uri.lower().startswith(allowed): raise ValueError('نوع لینک کانفیگ پشتیبانی نمی‌شود.')
    if any(ch.isspace() for ch in uri): raise ValueError('لینک کانفیگ نباید فاصله یا خط جدید داشته باشد.')
    with db() as con: con.execute('INSERT INTO subscription_configs(panel_id,username,label,uri,enabled,created_at) VALUES(?,?,?,?,?,?)',(PANEL_CTX.get(),username,label,uri,1,datetime.now(timezone.utc).isoformat()))
    flash('کانفیگ دستی اضافه شد.')
   elif action=='toggle':
    cid=int(request.form.get('id') or 0)
    with db() as con: con.execute('UPDATE subscription_configs SET enabled=CASE enabled WHEN 1 THEN 0 ELSE 1 END WHERE id=? AND panel_id=? AND username=?',(cid,PANEL_CTX.get(),username))
    flash('وضعیت کانفیگ تغییر کرد.')
   elif action=='delete':
    cid=int(request.form.get('id') or 0)
    with db() as con: con.execute('DELETE FROM subscription_configs WHERE id=? AND panel_id=? AND username=?',(cid,PANEL_CTX.get(),username))
    flash('کانفیگ حذف شد.')
   elif action=='rename':
    key=request.form.get('config_key','')
    custom=request.form.get('custom_name','').strip()[:100]
    valid={hashlib.sha256(x.encode()).hexdigest() for x in upstream}
    with db() as con:
     manual_rows=con.execute('SELECT uri FROM subscription_configs WHERE panel_id=? AND username=?',(PANEL_CTX.get(),username)).fetchall()
     valid.update(hashlib.sha256(x['uri'].encode()).hexdigest() for x in manual_rows)
     if key not in valid: raise ValueError('کانفیگ برای تغییر نام پیدا نشد؛ صفحه را تازه‌سازی کن.')
     if custom: con.execute('INSERT INTO subscription_name_overrides(panel_id,username,config_key,custom_name) VALUES(?,?,?,?) ON CONFLICT(panel_id,username,config_key) DO UPDATE SET custom_name=excluded.custom_name',(PANEL_CTX.get(),username,key,custom))
     else: con.execute('DELETE FROM subscription_name_overrides WHERE panel_id=? AND username=? AND config_key=?',(PANEL_CTX.get(),username,key))
    flash('نام نمایشی ذخیره شد.' if custom else 'نام پیش‌فرض بازیابی شد.')
   return redirect('/panel-users/'+quote(username,safe='')+'/configs?panel_id='+PANEL_CTX.get())
  with db() as con:
   manual=con.execute('SELECT id,label,uri,enabled FROM subscription_configs WHERE panel_id=? AND username=? ORDER BY id',(PANEL_CTX.get(),username)).fetchall()
   overrides={x['config_key']:x['custom_name'] for x in con.execute('SELECT config_key,custom_name FROM subscription_name_overrides WHERE panel_id=? AND username=?',(PANEL_CTX.get(),username)).fetchall()}
  token=subscription_token(username,PANEL_CTX.get()); base=STATE['settings'].get('public_base_url') or request.url_root.rstrip('/'); sub=base+'/s/'+token
  entries=[]
  all_uris=upstream+[x['uri'] for x in manual]
  for idx,uri in enumerate(all_uris):
   key=hashlib.sha256(uri.encode()).hexdigest()
   default=f'Mashti [{username} | اطلاعات حجم و زمان]' if idx==0 else f'Mashti {idx}'
   current=overrides.get(key,default)
   source='پنل اصلی' if idx<len(upstream) else 'دستی'
   manual_row=manual[idx-len(upstream)] if idx>=len(upstream) else None
   enabled=(bool(manual_row['enabled']) if manual_row else True)
   toggle_delete=''
   if manual_row:
    toggle_delete=f"""<td><form method="post"><input type="hidden" name="action" value="toggle"><input type="hidden" name="id" value="{manual_row['id']}"><button class="secondary">{"خاموش کردن" if enabled else "روشن کردن"}</button></form></td><td><form method="post"><input type="hidden" name="action" value="delete"><input type="hidden" name="id" value="{manual_row['id']}"><button class="danger">حذف</button></form></td>"""
   else: toggle_delete='<td>—</td><td>—</td>'
   entries.append(f"""<tr><td>{idx+1}</td><td>{source}</td><td class="break">{html.escape(uri[:150])}{'…' if len(uri)>150 else ''}</td><td><form method="post"><input type="hidden" name="action" value="rename"><input type="hidden" name="config_key" value="{key}"><input name="custom_name" maxlength="100" value="{html.escape(overrides.get(key,''),quote=True)}" placeholder="{html.escape(default,quote=True)}"><button class="secondary">ذخیره نام</button><span class="hint">خالی = پیش‌فرض: {html.escape(default)}</span></form><div class="hint">نام فعلی: {html.escape(current)}</div></td><td>{"روشن" if enabled else "خاموش"}</td>{toggle_delete}</tr>""")
  warning=f'<p class="hint">دریافت کانفیگ‌های پنل اصلی ناموفق بود: {html.escape(upstream_error)}</p>' if upstream_error else ''
  return page(f'''<div class="card"><div class="top"><h2>کانفیگ‌های {html.escape(username)}</h2><a class="btn secondary" href="/panel-users/{quote(username,safe="")}">بازگشت به کاربر</a></div><h3>لینک اشتراک مشتی</h3><div class="sub-link">{html.escape(sub)}</div><button class="secondary" onclick="navigator.clipboard.writeText({json.dumps(sub)})">کپی لینک</button><p class="hint">تمام کانفیگ‌های پنل اصلی و کانفیگ‌های دستی اینجا نمایش داده می‌شوند. برای هر مورد می‌توانی نام دلخواه ثبت کنی؛ خالی‌گذاشتن نام، پیش‌فرض را برمی‌گرداند.</p>{warning}</div><div class="card"><h3>افزودن کانفیگ دستی</h3><form method="post"><input type="hidden" name="action" value="add"><label>نام اولیه</label><input name="label" required maxlength="80"><label>لینک کامل کانفیگ</label><textarea name="uri" rows="4" required placeholder="vless://... یا vmess://... یا trojan://..."></textarea><button>افزودن کانفیگ</button></form></div><div class="card"><h3>همه کانفیگ‌ها ({len(entries)})</h3><div style="overflow:auto"><table><tr><th>#</th><th>منبع</th><th>لینک</th><th>نام دلخواه</th><th>وضعیت</th><th>فعال/غیرفعال</th><th>حذف</th></tr>{''.join(entries) or '<tr><td colspan=7>کانفیگی دریافت یا اضافه نشده است.</td></tr>'}</table></div></div>''','مدیریت کانفیگ‌ها')
 except Exception as e:
  return page(f'<div class="card"><h3>مدیریت کانفیگ ناموفق بود</h3><p>{html.escape(str(e)[:250])}</p><a class="btn" href="/panel-users">بازگشت</a></div>','خطا')

def subscription_display_name(username,panel_id=None):
 # First profile name includes live remaining quota and expiry information.
 try:
  u=panel_api('GET','/api/user/by-username/'+quote(str(username),safe=''),panel_id=panel_id)
  used=max(0,int(u.get('used_traffic') or 0))
  limit=max(0,int(u.get('data_limit') or 0))
  volume=f'{max(0,limit-used)/1024**3:.2f}GB' if limit else 'Unlimited'
  exp=u.get('expire')
  if not exp:
   days='Unlimited'
  else:
   if isinstance(exp,(int,float)):
    end=datetime.fromtimestamp(float(exp),timezone.utc)
   else:
    raw=str(exp).strip()
    try: end=datetime.fromisoformat(raw.replace('Z','+00:00'))
    except ValueError: end=datetime.strptime(raw[:10],'%Y-%m-%d').replace(tzinfo=timezone.utc)
    if end.tzinfo is None: end=end.replace(tzinfo=timezone.utc)
   seconds=(end-datetime.now(timezone.utc)).total_seconds()
   days=f'{max(0,int((seconds+86399)//86400))}D'
  return f'Mashti [{username} | {volume} | {days}]'
 except Exception as e:
  log('subscription label lookup failed: '+str(e)[:140])
  return 'Mashti'

def apply_subscription_display_name(uri, display_name):
 # VMess stores its display name inside a base64-encoded JSON payload.
 parts=urllib.parse.urlsplit(uri)
 if parts.scheme.lower()=='vmess':
  try:
   raw=parts.netloc+parts.path
   decoded=base64.b64decode(raw+'='*((4-len(raw)%4)%4)).decode('utf-8')
   config=json.loads(decoded)
   if isinstance(config,dict):
    config['ps']=display_name
    encoded=base64.b64encode(json.dumps(config,separators=(',',':'),ensure_ascii=False).encode()).decode()
    return 'vmess://'+encoded
  except Exception:
   pass
 return urllib.parse.urlunsplit((parts.scheme,parts.netloc,parts.path,parts.query,urllib.parse.quote(display_name,safe='')))

def fetch_main_subscription(source_url,panel_id=None):
 parsed=urlparse(source_url)
 panel=urlparse((get_panel(panel_id or PANEL_CTX.get()).get('panel_url') or '').strip())
 if parsed.scheme not in ('http','https') or not parsed.hostname or parsed.hostname.lower()!=(panel.hostname or '').lower():
  raise ValueError('آدرس اشتراک اصلی با دامنه پنل متصل‌شده مطابقت ندارد.')
 if not parsed.path.startswith('/sub/'): raise ValueError('مسیر اشتراک اصلی معتبر نیست.')
 req=urllib.request.Request(source_url,headers={'Accept':'text/plain,*/*','User-Agent':'Mushti-SubPanel/1.0'})
 with urllib.request.urlopen(req,timeout=15) as resp: raw=resp.read(2*1024*1024)
 if not raw: return []
 value=raw.decode('utf-8-sig',errors='replace').strip()
 try:
  compact=''.join(value.split())
  decoded=base64.b64decode(compact+'='*((4-len(compact)%4)%4),validate=False).decode('utf-8-sig',errors='strict')
  if '://' in decoded or decoded.startswith('#'): value=decoded
 except Exception: pass
 return [line.strip() for line in value.splitlines() if line.strip() and '://' in line]

@app.get('/s/<token>')
def independent_subscription(token):
 with db() as con:
  owner=con.execute('SELECT panel_id,username,source_url FROM subscriptions WHERE token=?',(token,)).fetchone()
  if not owner: abort(404)
  rows=con.execute('SELECT uri FROM subscription_configs WHERE panel_id=? AND username=? AND enabled=1 ORDER BY id',(owner['panel_id'],owner['username'])).fetchall()
 manual=[x['uri'] for x in rows]
 source_url=owner['source_url']
 panel_token=PANEL_CTX.set(owner['panel_id'])
 if not source_url:
  try:
   detail=panel_api('GET','/api/user/by-username/'+quote(owner['username'],safe=''),panel_id=owner['panel_id'])
   source_url=str((detail or {}).get('subscription_url') or '')
   if source_url and not source_url.startswith(('https://','http://')): source_url=get_panel(owner['panel_id']).get('panel_url','').rstrip('/')+'/'+source_url.lstrip('/')
   if source_url:
    with db() as con: con.execute('UPDATE subscriptions SET source_url=? WHERE panel_id=? AND username=?',(source_url,owner['panel_id'],owner['username']))
  except Exception as e: log('main subscription URL lookup failed: '+str(e)[:160])
 upstream=[]
 if source_url:
  try: upstream=fetch_main_subscription(source_url,PANEL_CTX.get())
  except Exception as e:
   log('main subscription sync failed: '+str(e)[:180])
   if not manual: return Response('Could not fetch the main panel subscription',502,mimetype='text/plain')
 display_name=subscription_display_name(owner['username'],owner['panel_id'])
 renamed=[]
 with db() as con:
  overrides={x['config_key']:x['custom_name'] for x in con.execute('SELECT config_key,custom_name FROM subscription_name_overrides WHERE panel_id=? AND username=?',(owner['panel_id'],owner['username'])).fetchall()}
 for index,uri in enumerate(upstream+manual):
  key=hashlib.sha256(uri.encode()).hexdigest()
  name=overrides.get(key) or (display_name if index==0 else f'Mashti {index}')
  renamed.append(apply_subscription_display_name(uri,name))
 combined=list(dict.fromkeys(renamed))
 if not combined: return Response('No active configurations',404,mimetype='text/plain')
 content='\n'.join(combined)
 data=base64.b64encode(content.encode()).decode()
 title=base64.b64encode(('مشتی '+owner['username']).encode()).decode()
 PANEL_CTX.reset(panel_token)
 return Response(data,mimetype='text/plain',headers={'profile-title':'base64: '+title,'Cache-Control':'no-store','profile-update-interval':'6'})

@app.route("/panel-users/new",methods=["GET","POST"])
@admin
def panel_user_new():
 try:
  templates=list_payload(panel_api("GET","/api/user_templates/simple"),"templates")
 except Exception as e:
  templates=[]; template_error=str(e)[:220]
 else:
  template_error=""
 if request.method=="POST":
  try:
   username=request.form.get("username","").strip()
   if not re.fullmatch(r"[A-Za-z0-9_.-]{3,64}",username): raise ValueError("شناسه باید ۳ تا ۶۴ کاراکتر و شامل حروف انگلیسی، عدد، نقطه، خط تیره یا زیرخط باشد.")
   tid=int(request.form.get("template_id") or 0)
   result=panel_api("POST","/api/user/from_template",{"user_template_id":tid,"username":username,"note":request.form.get("note","")})
   log("user created in مشتی panel: "+username)
   sub=(result or {}).get("subscription_url","")
   flash("کاربر در پنل اصلی مشتی ساخته شد." + ((" لینک اشتراک: "+sub) if sub else ""))
   return redirect("/panel-users/"+quote(str((result or {}).get("username") or username),safe="")+"?panel_id="+PANEL_CTX.get())
  except Exception as e: flash("ساخت کاربر ناموفق: "+str(e)[:250])
 opts="".join(f'<option value="{t.get("id")}">{t.get("name","Template #"+str(t.get("id")))}</option>' for t in templates)
 return page(f'<div class="card"><h3>ساخت کاربر در مشتی - {html.escape(get_panel(PANEL_CTX.get())["name"])}</h3><p class="hint">ابتدا پنل را انتخاب کن؛ فهرست Templateها از همان پنل خوانده می‌شود.</p>{f'<p class="hint">{html.escape(template_error)}</p>' if template_error else ''}<form method="get"><label>انتخاب پنل</label><select name="panel_id" onchange="this.form.submit()">{''.join(f"<option value=\"{p['id']}\" {'selected' if p['id']==PANEL_CTX.get() else ''}>{html.escape(p['name'])}</option>" for p in all_panels())}</select><noscript><button>انتخاب</button></noscript></form><form method="post"><input type="hidden" name="panel_id" value="{PANEL_CTX.get()}"><label>شناسه کاربر</label><input name="username" required minlength="3" maxlength="64"><label>پلن / Template</label><select name="template_id" required>{opts or "<option value=\"\">هیچ Templateای در پنل پیدا نشد</option>"}</select><label>یادداشت</label><textarea name="note"></textarea><button {"disabled" if not templates else ""}>ساخت کاربر در پنل مشتی</button></form></div>',"ساخت کاربر")

threading.Thread(target=worker,daemon=True).start()

if __name__=="__main__":
 app.run(host="0.0.0.0",port=8080)
