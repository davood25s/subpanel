import os,re,uuid,time,base64,secrets,asyncio,threading,json,urllib.request,urllib.error,urllib.parse
from datetime import datetime,timezone
from functools import wraps
from urllib.parse import urlparse,quote
from flask import Flask,request,session,redirect,url_for,render_template_string,flash,Response,abort,jsonify
import PasarGuardNodeBridge as Bridge
from PasarGuardNodeBridge.common import service_pb2 as service

app=Flask(__name__); app.secret_key=secrets.token_hex(32)
app.config.update(SESSION_COOKIE_HTTPONLY=True,SESSION_COOKIE_SAMESITE="Lax",SESSION_COOKIE_SECURE=bool(os.getenv("RAILWAY_PUBLIC_DOMAIN")))
LOCK=threading.RLock()
STATE={"admin_user":"admin","admin_pass":"admin","settings":{"site_name":"Sukot SubPanel","public_base_url":"","panel_url":"https://dab-production-441847e2.up.railway.app","panel_user":"","panel_pass":""},"panel_users":{},"nodes":{},"clients":{},"logs":[]}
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
 except (ValueError, AttributeError): raise ValueError("API Key نامعتبر است؛ باید UUID واقعی ساخته‌شده توسط Node سوکوت باشد.")
 ca=(n.get("server_ca") or "").strip()
 if not ca.startswith("-----BEGIN CERTIFICATE-----"):
  raise ValueError("گواهی TLS نود وارد نشده؛ کد اتصال JX1 سوکوت یا متن Certificate را وارد کن.")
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
@import url('https://fonts.googleapis.com/css2?family=Vazirmatn:wght@400;500;600;700;800&display=swap');:root{--bg:#080d19;--card:#121d32;--line:#2a3b58;--muted:#9aabc5;--txt:#edf3ff}*{box-sizing:border-box}body{margin:0;background:radial-gradient(ellipse at 85% 0,#20365d,transparent 43%),var(--bg);color:var(--txt);font-family:Vazirmatn,sans-serif}a{color:#b5caff;text-decoration:none}.wrap{max-width:1200px;margin:auto;padding:22px}.top,.nav,.actions{display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap}.brand{font-size:24px;font-weight:800}.nav a{padding:8px 11px;border:1px solid var(--line);border-radius:10px}.muted,.hint{color:var(--muted)}.small,.hint{font-size:12px}.card{background:linear-gradient(145deg,#172540,#10182a);border:1px solid var(--line);border-radius:16px;padding:18px;margin:14px 0}.grid,.formgrid,.inbounds{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:12px}.stat{font-size:28px;font-weight:800}.btn,button{border:0;border-radius:10px;padding:10px 14px;background:linear-gradient(120deg,#557aff,#795cf5);color:white;font:600 14px Vazirmatn;cursor:pointer}.secondary{background:#293956}.danger{background:#a83d59}input,select,textarea{width:100%;background:#0b1427;border:1px solid #30415f;color:var(--txt);border-radius:10px;padding:11px;font:14px Vazirmatn;margin:5px 0 12px}input[type=checkbox]{width:auto}label{font-size:13px;color:#c3cee0}table{width:100%;border-collapse:collapse}th,td{text-align:right;padding:10px;border-bottom:1px solid var(--line);font-size:13px}th{color:#aabbd6}.flash{background:#193d37;border:1px solid #276b5c;padding:10px;border-radius:10px;margin:10px 0}.pill{background:#1c403a;color:#78e6bd;border-radius:30px;padding:3px 9px}.break{direction:ltr;text-align:left;overflow-wrap:anywhere}.inbound{padding:10px;border:1px solid var(--line);border-radius:10px;background:#0b1427}.login{max-width:420px;margin:10vh auto}@media(max-width:650px){.wrap{padding:12px}table{display:block;overflow:auto}}</style></head><body><div class="wrap"><div class="top"><div><div class="brand">◈ {{site}} <span class="muted small">SUKOT-CORE</span></div><div class="muted small">PasarGuard Node Manager</div></div>{% if session.get('admin') %}<div class="nav"><a href="/">داشبورد</a><a href="/nodes">نودها</a><a href="/clients">کاربران</a><a href="/panel-users">کاربران سوکوت</a><a href="/connect">اتصال سوکوت</a><a href="/settings">تنظیمات</a><a href="/logs">گزارش</a><a href="/logout">خروج</a></div>{% endif %}</div>{% for m in get_flashed_messages() %}<div class="flash">{{m}}</div>{% endfor %}{{body|safe}}</div></body></html>"""
def page(body,title="Sukot SubPanel"):return render_template_string(BASE,body=body,title=title,site=STATE["settings"]["site_name"])
@app.get("/health")
def health():return jsonify(status="ok",storage="memory",core=CORE)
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
 cs=list(STATE["clients"].values())
 return page(f'<div class="grid"><div class="card">کل کاربران<div class="stat">{len(cs)}</div></div><div class="card">فعال<div class="stat">{sum(active(c) for c in cs)}</div></div><div class="card">Nodeها<div class="stat">{len(STATE["nodes"])}</div></div><div class="card">مصرف ثبت‌شده<div class="stat">{fmt(sum(c.get("used",0) for c in cs))}</div></div></div><div class="card"><h3>{CORE}</h3><p>۱۰ اینباند آماده مدیریت است. داده‌ها فقط در RAM نگهداری می‌شوند.</p><a class="btn" href="/nodes">افزودن Node</a> <a class="btn secondary" href="/clients/new">ساخت کاربر</a></div><div class="card hint">هشدار: پس از Restart اطلاعات پنل پاک می‌شود؛ کاربران قبلی ممکن است روی Node همچنان فعال بمانند و نیاز به پاک‌سازی دستی داشته باشند.</div>',"داشبورد")
@app.route("/settings",methods=["GET","POST"])
@admin
def settings():
 if request.method=="POST":
  if request.form.get("action")=="site":STATE["settings"].update(site_name=request.form.get("site_name","Sukot").strip(),public_base_url=request.form.get("base","").strip().rstrip("/"));flash("ذخیره شد.")
  elif secrets.compare_digest(request.form.get("old",""),STATE["admin_pass"]) and len(request.form.get("new",""))>=8:STATE["admin_user"]=request.form.get("user","admin");STATE["admin_pass"]=request.form["new"];flash("رمز عوض شد.")
  else:flash("رمز فعلی اشتباه است یا رمز جدید کوتاه است.")
  return redirect("/settings")
 s=STATE["settings"]
 return page(f'<div class="card"><h3>تنظیمات</h3><form method="post"><input type="hidden" name="action" value="site"><label>عنوان</label><input name="site_name" value="{s["site_name"]}"><label>دامنه عمومی اشتراک</label><input name="base" value="{s["public_base_url"]}" placeholder="https://app.up.railway.app"><button>ذخیره</button></form></div><div class="card"><h3>تغییر رمز مدیر</h3><form method="post"><label>نام کاربری</label><input name="user" value="{STATE["admin_user"]}"><label>رمز فعلی</label><input name="old" type="password"><label>رمز جدید (۸ کاراکتر)</label><input name="new" type="password"><button>تغییر</button></form></div>',"تنظیمات")
@app.route("/nodes",methods=["GET","POST"])
@admin
def nodes():
 if request.method=="POST":
  try:
   addr=request.form["address"].strip();addr=addr if "://" in addr else "https://"+addr;p=urlparse(addr)
   join_code=request.form.get("join_code","").strip()
   key=request.form.get("key","").strip();ca=request.form.get("server_ca","").strip()
   if join_code:
    if not join_code.startswith("JX1."): raise ValueError("کد اتصال باید با JX1. شروع شود.")
    raw=join_code[4:];payload=json.loads(base64.urlsafe_b64decode(raw+"="*(-len(raw)%4)))
    key=payload.get("api_key","").strip();ca=payload.get("cert","").strip()
   n={"name":request.form.get("name","Sukot Node").strip() or "Sukot Node","address":addr.rstrip("/"),"port":int(request.form.get("port") or p.port or 62050),"api_port":int(request.form.get("api_port") or 62051),"key":key,"server_ca":ca,"connection":"grpc"}
   inf=info(n);nid=uuid.uuid4().hex[:10];STATE["nodes"][nid]=n;log("node added "+n["name"]);flash("اتصال gRPC به Node سوکوت موفق بود؛ Node ثبت شد.")
  except Exception as e:flash("اتصال ناموفق: "+str(e)[:220])
  return redirect("/nodes")
 rows="".join(f'<tr><td>{n["name"]}</td><td class="break">{n["address"]}</td><td>{n["port"]} / {n["api_port"]}</td><td><form method="post" action="/nodes/{i}/test"><button class="secondary">تست</button></form></td><td><form method="post" action="/nodes/{i}/delete"><button class="danger">حذف</button></form></td></tr>' for i,n in STATE["nodes"].items())
 return page(f'<div class="card"><h3>اتصال به Sukot-Panel-V2</h3><form method="post"><div class="formgrid"><div><label>نام</label><input name="name" value="Sukot-Core"></div><div><label>دامنه TCP Proxy سوکوت</label><input name="address" placeholder="xxxx.proxy.rlwy.net" required></div><div><label>پورت عمومی TCP Proxy</label><input name="port" type="number" value="62050" required></div><div><label>پورت API مدیریتی Node</label><input name="api_port" type="number" value="62051"></div><div><label>API Key (UUID)</label><input name="key" type="password" placeholder="از Node سوکوت"></div></div><label>کد اتصال JX1 از صفحه API Keys ← Locations سوکوت</label><textarea name="join_code" rows="3" placeholder="JX1...."></textarea><label>یا گواهی TLS نود (PEM) در صورت ورود دستی API Key</label><textarea name="server_ca" rows="4" placeholder="-----BEGIN CERTIFICATE-----"></textarea><p class="hint">حالت پیشنهادی: کد JX1 را وارد کن تا API Key و Certificate به‌صورت خودکار استخراج شوند. اگر دستی وارد می‌کنی، هر دو مقدار API Key و گواهی PEM لازم‌اند. نوع اتصال gRPC است؛ پورت داخلی پیش‌فرض Node برابر 62050 است. در Railway مقدار public TCP Proxy port را وارد کن، نه لزوماً 62050.</p><button>تست gRPC و ثبت Node</button></form></div><div class="card"><h3>Nodeهای ثبت‌شده</h3><table><tr><th>نام</th><th>آدرس</th><th>پورت سرویس/API</th><th>تست</th><th>حذف</th></tr>{rows or "<tr><td colspan=5>Node ثبت نشده</td></tr>"}</table></div>',"نودها")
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
 rows=""
 for i,c in STATE["clients"].items():
  ex=datetime.fromtimestamp(c["expires"]).strftime("%Y-%m-%d") if c.get("expires") else "بدون انقضا"
  rows+=f'<tr><td>{c["username"]}</td><td>{c["name"]}</td><td>{"فعال" if active(c) else "غیرفعال"}</td><td>{fmt(c["used"])}</td><td>{fmt(c["quota"]-c["used"]) if c["quota"] else "نامحدود"}</td><td>{ex}</td><td><a href="/clients/{i}">مدیریت</a></td></tr>'
 return page(f'<div class="card"><div class="top"><h3>کاربران</h3><a class="btn" href="/clients/new">ساخت کاربر</a></div><table><tr><th>شناسه</th><th>نام</th><th>وضعیت</th><th>مصرف</th><th>باقی‌مانده</th><th>انقضا</th><th></th></tr>{rows or "<tr><td colspan=7>خالی</td></tr>"}</table></div>',"کاربران")
@app.route("/clients/new",methods=["GET","POST"])
@admin
def client_new():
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
 return Response(data,mimetype="text/plain",headers={"profile-title":"base64: "+base64.b64encode(("Sukot-Core "+c["username"]).encode()).decode(),"Cache-Control":"no-store","profile-update-interval":"6"})
@app.get("/logs")
@admin
def logs():
 rows="".join(f'<tr><td>{x["at"]}</td><td>{x["msg"]}</td></tr>' for x in STATE["logs"])
 return page(f'<div class="card"><h3>گزارش‌ها</h3><table><tr><th>زمان</th><th>رویداد</th></tr>{rows}</table></div>',"گزارش")
@app.errorhandler(404)
def nf(e):return page('<div class="card">صفحه پیدا نشد <a href="/">بازگشت</a></div>',"404"),404

# Direct HTTPS integration with the Sukot / PasarGuard panel.
def panel_api(method, path, payload=None):
 s=STATE["settings"]; base=(s.get("panel_url") or "").strip().rstrip("/")
 if not base: raise ValueError("ابتدا آدرس پنل سوکوت را در بخش اتصال ثبت کن.")
 if not s.get("panel_user") or not s.get("panel_pass"): raise ValueError("نام کاربری و رمز پنل سوکوت تنظیم نشده است.")
 def send(m,u,data=None,headers=None):
  req=urllib.request.Request(u,data=data,method=m,headers=headers or {})
  try:
   with urllib.request.urlopen(req,timeout=20) as resp:
    raw=resp.read().decode(); return resp.status,(json.loads(raw) if raw.strip() else {})
  except urllib.error.HTTPError as e:
   raw=e.read().decode(errors="replace")
   try: val=json.loads(raw)
   except Exception: val={"detail":raw[:300]}
   raise RuntimeError(f"API سوکوت ({e.code}): {val.get('detail',val)}")
 token=STATE.get("_panel_token")
 if not token or time.time()>STATE.get("_panel_token_exp",0):
  form=urllib.parse.urlencode({"username":s["panel_user"],"password":s["panel_pass"]}).encode()
  _,auth=send("POST",base+"/api/admin/token",form,{"Content-Type":"application/x-www-form-urlencoded","Accept":"application/json"})
  token=(auth or {}).get("access_token")
  if not token: raise RuntimeError("پنل توکن ورود برنگرداند؛ نام کاربری و رمز را بررسی کن.")
  STATE["_panel_token"]=token; STATE["_panel_token_exp"]=time.time()+int((auth or {}).get("expires_in",900))-30
 data=json.dumps(payload).encode() if payload is not None else None
 headers={"Accept":"application/json","Authorization":"Bearer "+token}
 if data is not None: headers["Content-Type"]="application/json"
 try: return send(method,base+path,data,headers)[1]
 except RuntimeError as e:
  if "401" not in str(e): raise
  STATE.pop("_panel_token",None); STATE["_panel_token_exp"]=0
  return panel_api(method,path,payload)

def list_payload(obj,key):
 if isinstance(obj,list): return obj
 if isinstance(obj,dict): return obj.get(key) or obj.get("items") or []
 return []

@app.route("/connect",methods=["GET","POST"])
@admin
def connect_sukot():
 if request.method=="POST":
  s=STATE["settings"]
  s["panel_url"]=request.form.get("panel_url","").strip().rstrip("/")
  s["panel_user"]=request.form.get("panel_user","").strip()
  if request.form.get("panel_pass"): s["panel_pass"]=request.form.get("panel_pass")
  try:
   me=panel_api("GET","/api/admin")
   role=(me or {}).get("role") or {}
   if not role.get("is_owner"): raise ValueError("این حساب مالک پنل نیست؛ برای مدیریت کامل، حساب Owner لازم است.")
   flash("اتصال HTTPS به پنل سوکوت موفق شد؛ دسترسی Owner تأیید شد.")
   log("Sukot panel connected")
  except Exception as e: flash("اتصال ناموفق: "+str(e)[:220])
  return redirect("/connect")
 s=STATE["settings"]
 return page(f"""<div class="card"><h3>اتصال امن به پنل اصلی Sukot</h3><p class="hint">اطلاعات فقط در حافظه RAM این SubPanel می‌ماند و در GitHub ذخیره نمی‌شود. آدرس داشبورد را وارد کن؛ مسیر /dashboard حذف می‌شود.</p><form method="post"><label>آدرس پنل اصلی</label><input name="panel_url" value="{s.get('panel_url','')}" placeholder="https://your-panel.up.railway.app/dashboard/" required><label>نام کاربری Owner</label><input name="panel_user" value="{s.get('panel_user','')}" required><label>رمز Owner {("(ذخیره شده؛ برای حفظ رمز خالی بگذار)" if s.get('panel_pass') else "")}</label><input type="password" name="panel_pass" placeholder="رمز ورود پنل اصلی" {(" " if s.get('panel_pass') else "required")}><button>ذخیره و آزمایش اتصال</button></form></div>""","اتصال پنل سوکوت")

@app.get("/panel-users")
@admin
def panel_users():
 try:
  data=panel_api("GET","/api/users")
  users=list_payload(data,"users")
  rows="".join(f'<tr><td>{u.get("username","")}</td><td>{u.get("status","")}</td><td>{fmt(u.get("used_traffic",0))}</td><td>{fmt(u.get("data_limit",0)) if u.get("data_limit") else "نامحدود"}</td><td class="break">{u.get("subscription_url","")}</td></tr>' for u in users)
  return page(f'<div class="card"><div class="top"><h3>کاربران پنل اصلی سوکوت</h3><a class="btn" href="/panel-users/new">ساخت کاربر</a></div><table><tr><th>شناسه</th><th>وضعیت</th><th>مصرف</th><th>سقف</th><th>اشتراک</th></tr>{rows or "<tr><td colspan=5>کاربری پیدا نشد</td></tr>"}</table><p class="hint">فهرست مستقیم از API پنل اصلی دریافت شده است.</p></div>',"کاربران سوکوت")
 except Exception as e:
  return page(f'<div class="card"><h3>دریافت کاربران ممکن نشد</h3><p>{str(e)[:300]}</p><a class="btn" href="/connect">تنظیم اتصال</a></div>',"کاربران سوکوت")

@app.route("/panel-users/new",methods=["GET","POST"])
@admin
def panel_user_new():
 try:
  templates=list_payload(panel_api("GET","/api/user_templates"),"user_templates")
 except Exception as e:
  return page(f'<div class="card">ابتدا اتصال Owner را از <a href="/connect">اینجا</a> برقرار کن.<p>{str(e)[:250]}</p></div>',"ساخت کاربر")
 if request.method=="POST":
  try:
   username=request.form.get("username","").strip()
   if not re.fullmatch(r"[A-Za-z0-9_.-]{3,64}",username): raise ValueError("شناسه باید ۳ تا ۶۴ کاراکتر و شامل حروف انگلیسی، عدد، نقطه، خط تیره یا زیرخط باشد.")
   tid=int(request.form.get("template_id") or 0)
   result=panel_api("POST","/api/user/from_template",{"user_template_id":tid,"username":username,"note":request.form.get("note","")})
   log("user created in Sukot panel: "+username)
   sub=(result or {}).get("subscription_url","")
   flash("کاربر در پنل اصلی سوکوت ساخته شد." + ((" لینک اشتراک: "+sub) if sub else ""))
   return redirect("/panel-users")
  except Exception as e: flash("ساخت کاربر ناموفق: "+str(e)[:250])
 opts="".join(f'<option value="{t.get("id")}">{t.get("name","Template #"+str(t.get("id")))}</option>' for t in templates)
 return page(f'<div class="card"><h3>ساخت کاربر در Sukot-Core</h3><p class="hint">کاربر مستقیماً در پنل اصلی ساخته می‌شود و تنظیمات حجم، انقضا و گروه‌ها از Template انتخابی به ارث می‌رسد.</p><form method="post"><label>شناسه کاربر</label><input name="username" required minlength="3" maxlength="64"><label>پلن / Template</label><select name="template_id" required>{opts or "<option value=\"\">هیچ Templateای در پنل پیدا نشد</option>"}</select><label>یادداشت</label><textarea name="note"></textarea><button {"disabled" if not templates else ""}>ساخت کاربر در پنل سوکوت</button></form></div>',"ساخت کاربر")

threading.Thread(target=worker,daemon=True).start()

if __name__=="__main__":
 app.run(host="0.0.0.0",port=8080)
