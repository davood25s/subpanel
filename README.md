# Sukot SubPanel

پنل مدیریت PasarGuard Node با Core برابر `Sukot-Core`.

## Railway
- Python 3.12 از runtime.txt
- اجرا روی پورت 8080 از Procfile
- بدون SQL و بدون متغیر محیطی الزامی؛ داده‌ها فقط در RAM هستند.
- ورود اولیه: `admin` / `admin`؛ پس از ورود رمز را تغییر دهید.

## اتصال Node
در صفحه نودها آدرس HTTPS، API Key و پورت‌ها را وارد کنید. پیش‌فرض سرویس REST برابر 2096 و API مدیریتی برابر 2097 است. اگر پورت‌های نصب شما متفاوت است، مقدار واقعی را وارد کنید.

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
