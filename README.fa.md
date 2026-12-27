<p align="center">
  <a href="README.md">English</a> · <strong>فارسی</strong>
</p>

# Novin Academy (نوین آکادمی)

یک پکیج **کاملاً مستقل (Self-Contained)** برای ساخت کلاس درس هوشمند مبتنی بر ایجنت‌های هوش مصنوعی، همراه با **صدای آفلاین دوزبانه فارسی + انگلیسی** (`tiny-ava v2`، بسته‌بندی‌شده داخل خود پروژه در `models/tiny-ava/`).

> برای راهنمای گام‌به‌گام نصب، اتصال MCP، اجرا روی سیستم دیگر و انتشار روی GitHub، فایل **[GUIDE.md](GUIDE.md)** را بخوانید.

## ویژگی‌های کلیدی

- **کاملاً آفلاین و مستقل:** مدل‌های `tiny-ava v2` (جمعاً ۴۶ مگابایت) داخل `models/tiny-ava/` قرار دارند و بدون نیاز به پوشه خارجی یا GPU روی CPU اجرا می‌شوند (حدود ۲۰ تا ۳۰ برابر سریع‌تر از زمان واقعی).
- **وضعیت ساختاریافته (JSON):** [core/state.py](core/state.py) همه دوره‌ها، مهارت‌ها، نردبان سرنخ (`H0–H6`)، محافظت آزمون مستقل، توقف/ادامه و مرور فاصله‌دار (Spaced Repetition) را مدیریت می‌کند و خروجی خواندنی Markdown/Obsidian می‌دهد.
- **خروجی دوگانه مدرس:** `display_content` (متن/کد/جدول کامل) + `spoken_script` (گفتار کوتاه و طبیعی برای `tiny-ava`).
- **سه روش اجرا:**
  - **وب‌اپ محلی فارسی RTL:** `python web/server.py --open` → `http://127.0.0.1:8090`
  - **MCP Server محلی (stdio JSON-RPC 2.0):** `python novin_mcp.py`
  - **CLI صوتی:** `python -m voice.cli --text "سلام!" --voice mana --out out/test.wav`

## شروع سریع (یک‌کلیک بدون نیاز به ترمینال)

- **ویندوز:** فقط روی **`start.bat`** دوبار کلیک کنید. (خودش Python و پیش‌نیازها را بررسی می‌کند، سرور را اجرا کرده و مرورگر را روی `http://127.0.0.1:8090` باز می‌کند.)
- **لینوکس / مک:** فایل `start.sh` را اجرا کنید (`./start.sh`).

### اجرای دستی

```bash
pip install -r requirements.txt
python -m unittest discover -s tests -v
python demo_tts.py
python web/server.py --open
```

## مجوزها و منابع

- کد پروژه: **Apache-2.0** ([LICENSE](LICENSE))
- جزئیات و ارجاعات مدل‌های third-party (`tiny-ava` تحت **CC BY 4.0**): [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)
