# راهنمای کامل راه‌اندازی، استفاده و انتشار «نوین آکادمی» (Novin Academy)

این پروژه یک **پکیج کاملاً مستقل (Self-Contained)** برای ساخت کلاس درس هوشمند مبتنی بر ایجنت‌های هوش مصنوعی است که:
- وضعیت یادگیری دانشجو را به‌صورت **ساختاریافته (JSON)** با الگوریتم مرور فاصله‌دار (Spaced Repetition) و نردبان سرنخ (`H0–H6`) مدیریت می‌کند؛
- مدل‌های صوتی دوزبانه فارسی + انگلیسی **`tiny-ava v2`** را **داخل خود پوشه پروژه** دارد (حدود ۴۶ مگابایت، ۱۰۰٪ آفلاین روی CPU)؛
- شامل **رابط وب فارسی**، **MCP Server محلی** و **CLI صوتی** است.

---

## ۱. پیش‌نیازها

- **Python 3.10 یا جدیدتر**
- تنها دو وابستگی سبک برای موتور صوتی:
  - `onnxruntime`
  - `numpy`

> موتور مدیریت دوره (`core/state.py`)، رابط وب (`web/server.py`) و سرور MCP (`novin_mcp.py`) **هیچ وابستگی خارجی اضافی** ندارند.

---

## ۲. نصب و راه‌اندازی سریع

### روش آسان (یک‌کلیک — مناسب کاربران غیرفنی)
- **ویندوز:** روی فایل **`start.bat`** دوبار کلیک کنید. این فایل به‌صورت خودکار:
  1. نصب بودن Python را بررسی می‌کند؛
  2. اگر پیش‌نیازها (`onnxruntime` و `numpy`) نصب نباشند، خودش نصب می‌کند؛
  3. سرور محلی را بالا می‌آورد و صفحه **`http://127.0.0.1:8090`** را در مرورگر باز می‌کند.
- **لینوکس / مک:** دستور `chmod +x start.sh && ./start.sh` را اجرا کنید.

### روش دستی (ویندوز PowerShell)
```powershell
cd novin-academy
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### لینوکس / مک
```bash
cd novin-academy
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### تست سلامت نصب
```bash
python -m unittest discover -s tests -v
python demo_tts.py
```
اگر تست‌ها `OK` شوند و فایل `out/mentor_demo_mana.wav` ساخته شود، پکیج کاملاً آماده است.

---

## ۳. سه روش استفاده از نوین آکادمی

### الف) رابط وب محلی (پیشنهادی برای استفاده روزمره)
```bash
python web/server.py
```
سپس در مرورگر باز کنید: **`http://127.0.0.1:8090`**

امکانات رابط وب:
- ساخت دوره جدید و مدیریت چند دوره مجزا
- استودیوی صدای مدرس (`mana`, `parisa`, `en_f2`, `voa_man`) با تنظیم سرعت
- دکمه **«بشنو»** روی سؤال فعلی
- نردبان سرنخ (`H1–H6`) با محافظت خودکار از آزمون مستقل
- تبدیل آزمون به تمرین و بستن جلسه با محاسبه خودکار زمان مرور بعدی
- پیش‌نمایش و کپی خروجی Markdown (سازگار با Obsidian)

### ب) اتصال به ایجنت‌ها با MCP Server (Claude Code / Codex / Gemini CLI / Antigravity)
کافی است این بخش را به فایل تنظیمات MCP ایجنت خود اضافه کنید (مسیر را مطابق سیستم خودتان تنظیم کنید):

```json
{
  "mcpServers": {
    "novin-academy": {
      "command": "python",
      "args": ["E:/project/tech/lean/novin-academy/novin_mcp.py"]
    }
  }
}
```

> اگر از محیط مجازی (`.venv`) استفاده می‌کنید، به‌جای `"python"` مسیر کامل مفسر داخل `.venv` را بدهید (مثلاً `E:/project/tech/lean/novin-academy/.venv/Scripts/python.exe`).

**ابزارهای MCP قابل فراخوانی توسط ایجنت:**
| نام ابزار | کاربرد |
| --- | --- |
| `speak_text` | تبدیل متن فارسی/انگلیسی به صوت آفلاین `tiny-ava v2`، ذخیره WAV و پخش اختیاری روی ویندوز |
| `course_list` | فهرست دوره‌های ذخیره‌شده |
| `course_init` | ایجاد دوره جدید |
| `course_status` | نمایش وضعیت دوره، مهارت‌ها، مرورهای موعدرسیده و اقدام بعدی |
| `course_pause` | ذخیره تسک تمرینی یا آزمون مستقل بدون افزایش تعداد جلسات |
| `course_record_hint` | ثبت سطح سرنخ (`0–6`) با جلوگیری از دادن سرنخ در آزمون مستقل |
| `course_switch_to_practice` | تبدیل آزمون مستقل به تمرین پس از موافقت دانشجو |
| `course_close_session` | بستن جلسه و به‌روزرسانی خودکار فاصله مرور |
| `course_export_markdown` | تولید گزارش Markdown سازگار با Obsidian |

### ج) ابزار خط فرمان صوتی (CLI)
```bash
python -m voice.cli --text "سلام! بیایید مفهوم loop را در Python یاد بگیریم." --voice mana --out out/lesson.wav
```
روی ویندوز می‌توانید `--play` را اضافه کنید تا بلافاصله پخش شود.

---

## ۴. راهنمای استفاده از ایجنت به‌عنوان مدرس

وقتی این پوشه را در یک ایجنت هوش مصنوعی باز می‌کنید، پیام زیر را بفرستید:

```text
فایل AGENTS.md را بخوان و نقش مدرس نوین آکادمی را بگیر.
می‌خواهم پایتون یاد بگیرم تا بتوانم فایل‌های CSV را تحلیل کنم.
در هر نوبت دو خروجی بده: display_content برای متن کامل روی صفحه، و spoken_script کوتاه برای پخش با ابزار speak_text.
```

---

## ۵. ساختار پوشه‌های پکیج

```text
novin-academy/
  AGENTS.md                 # پروتکل کوتاه مدرس و خروجی دوگانه
  GUIDE.md                  # همین راهنمای کامل
  README.md                 # معرفی سریع پروژه
  LICENSE                   # مجوز Apache-2.0
  THIRD_PARTY_NOTICES.md    # حقوق و ارجاعات مدل‌های third-party (CC BY 4.0)
  requirements.txt          # وابستگی‌ها
  pyproject.toml            # تعریف پکیج پایتون
  .gitignore                # جلوگیری از کامیت شدن داده‌های شخصی و خروجی‌های موقت
  novin_mcp.py              # MCP Server محلی (stdio JSON-RPC 2.0)
  demo_tts.py               # تست سریع تولید صوت دوزبانه
  core/
    state.py                # موتور وضعیت ساختاریافته JSON + مرور فاصله‌دار
  roles/
    mentor.md               # قواعد مدرس و نردبان سرنخ (0–6)
    examiner.md             # قواعد ممتحن مستقل
  voice/
    tts.py                  # موتور آفلاین tiny-ava v2 ONNX
    cli.py                  # رابط خط فرمان صوتی
  web/
    server.py               # وب‌سرور محلی
    static/index.html       # رابط کاربری فارسی RTL
  models/
    tiny-ava/               # مدل‌های آفلاین صوتی (46 MB جمعاً)
      tiny-ava-v2.onnx      # 34.36 MB
      tiny-ava-v2.json
      lexicon_en.tsv        # 3.29 MB
      g2p/
        g2p_encoder.onnx    # 3.30 MB
        g2p_decoder.onnx    # 5.06 MB
  data/courses/             # داده‌های خصوصی دوره‌های کاربر (gitignored)
  out/                      # فایل‌های صوتی موقت (gitignored)
  tests/                    # تست‌های واحد
```

---

## ۶. انتشار روی GitHub

تمام مدل‌های داخل `models/tiny-ava/` **زیر ۵۰ مگابایت** هستند (بزرگ‌ترین فایل: `tiny-ava-v2.onnx` با حجم ۳۴.۳۶ مگابایت)، بنابراین می‌توانید مستقیم روی GitHub منتشر کنید (بدون نیاز اجباری به Git LFS):

```bash
cd novin-academy
git init
git add .
git commit -m "Initial release: Novin Academy standalone package"
git branch -M main
git remote add origin https://github.com/<USERNAME>/novin-academy.git
git push -u origin main
```

**نکته مهم مجوز:** فایل‌های `LICENSE` و `THIRD_PARTY_NOTICES.md` را حتماً همراه پروژه منتشر کنید؛ وزن‌های مدل `tiny-ava` تحت مجوز **CC BY 4.0** هستند و نیاز به ذکر منبع دارند.

---

## ۷. عیب‌یابی سریع

- **خطای `ModuleNotFoundError: No module named 'onnxruntime'`:** مطمئن شوید `pip install -r requirements.txt` را داخل همان محیط پایتون اجرا کرده‌اید.
- **پخش نشدن خودکار صوت روی لینوکس/مک:** گزینه `--play` در `voice/cli.py` از `winsound` ویندوز استفاده می‌کند. در لینوکس/مک فایل WAV ذخیره می‌شود و می‌توانید آن را در رابط وب یا با پخش‌کننده سیستم باز کنید.
- **استفاده از مسیر دلخواه برای مدل‌ها:** می‌توانید متغیر محیطی `TINY_AVA_ASSETS` را به مسیر پوشه مدل‌ها اشاره دهید.
- **تلفظ نادرست یک کلمه مبهم فارسی (مثلاً گُل/گِل یا کسره اضافه):** در `spoken_script` از اعراب‌گذاری ساده (`ـَ`, `ـِ`, `ـُ`) استفاده کنید.
