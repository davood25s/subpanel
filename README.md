# Sukot SubPanel

پنل مدیریت PasarGuard Node با Core برابر `Sukot-Core`.

## Railway
- Python 3.12 از runtime.txt
- اجرا روی پورت 8080 از Procfile
- بدون SQL و بدون متغیر محیطی الزامی؛ داده‌ها فقط در RAM هستند.
- ورود اولیه: `admin` / `admin`؛ پس از ورود رمز را تغییر دهید.

## اتصال به Sukot-Panel-V2
این نسخه برای Node داخلی پروژه [Sukot-Panel-V2](https://github.com/fffddeer4/Sukot-Panel-V2) تنظیم شده است:
- پروتکل اتصال: gRPC
- پورت داخلی Node: 62050
- پورت API مدیریتی Node: 62051
- آدرس و پورت قابل ورود در SubPanel: دامنه و پورت عمومی TCP Proxy سرویس Railway سوکوت (ممکن است پورت عمومی با 62050 متفاوت باشد).
- در پنل اصلی سوکوت، از بخش **API Keys → Locations** کد اتصال را کپی و در فیلد **JX1** صفحه نودها وارد کنید. SubPanel از کد فقط API Key و گواهی عمومی TLS را استخراج می‌کند؛ نیازی به واردکردن رمز پنل اصلی نیست.
- اگر کد JX1 ندارید، باید API Key UUID واقعی Node و متن Certificate با فرمت PEM را جداگانه وارد کنید. کلید خصوصی TLS را هرگز وارد نکنید.
- API Key و گواهی TLS محرمانه‌اند؛ آن‌ها را در چت یا مخزن عمومی منتشر نکنید.

**نکته:** کد JX1 سوکوت برای راه‌اندازی Location ساخته شده و شامل اطلاعات محرمانه اتصال است. فقط آن را در SubPanel خودتان و روی دامنه‌ای که به آن اعتماد دارید وارد کنید.

## اینباندهای Sukot-Core
- JX-VLESS-WS-1 | vless | 10001
- JX-VLESS-WS-2 | vless | 10002
- JX-TROJAN-WS | trojan | 10003
- JX-VMESS-WS | vmess | 10004
- JX-VLESS-HU | vless | 10005
- JX-VLESS-WS-1-IP | vless | 10011
- JX-VLESS-WS-2-IP | vless | 10012
- JX-TROJAN-WS-IP | trojan | 10013
- JX-VMESS-WS-IP | vmess | 10014
- JX-VLESS-HU-IP | vless | 10015

ساخت کاربر از طریق `sync_users` کتابخانه رسمی انجام می‌شود. برای تولید URI صحیح، Host عمومی، transport، TLS، path و SNI باید در جزئیات کاربر مطابق تنظیم واقعی هر اینباند وارد شوند؛ این اطلاعات از نام و پورت قابل استنتاج نیستند.

محدودیت RAM-only: بعد از Restart، نودها و اطلاعات محلی پاک می‌شوند؛ کاربران قبلی روی Node ممکن است فعال بمانند. worker در یک پردازه انقضا/سقف مصرف ثبت‌شده را بررسی و کاربر را با inbounds خالی Sync می‌کند. آمار با Node Stats API درخواست می‌شود؛ سازگاری دقیق فیلدهای آمار باید روی نسخه Node شما تست شود.
