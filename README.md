# Task Tracker (เวอร์ชันหลายผู้ใช้ + deploy ได้จริง)

เว็บแอปติดตามงาน/วิชา ที่รองรับผู้ใช้หลายคนพร้อมกัน แต่ละคนสมัครสมาชิก (login)
และมีข้อมูลวิชา/งานแยกจากกันโดยสมบูรณ์

## โครงสร้างไฟล์

```
task_tracker/
├── app.py                 # Flask app หลัก (routes, auth, อ่าน/เขียนข้อมูล)
├── requirements.txt
├── Procfile                # สำหรับ deploy ด้วย gunicorn (Render/Railway ฯลฯ)
├── .gitignore
├── users.db                 # (สร้างอัตโนมัติตอนรันครั้งแรก) เก็บ username + รหัสผ่านที่เข้ารหัสแล้ว
├── data/                    # (สร้างอัตโนมัติ) ไฟล์ข้อมูลแยกตามผู้ใช้แต่ละคน
│   ├── user_1_data.json
│   ├── user_1_settings.json
│   └── ...
├── templates/
│   ├── index.html
│   ├── login.html
│   └── register.html
└── static/
    ├── css/style.css
    ├── js/notifications.js
    ├── js/sw.js
    ├── manifest.json
    └── icon.svg
```

Flask หา template จากโฟลเดอร์ `templates/` และไฟล์ static (css/js/รูป) จาก `static/`
โดยอัตโนมัติ ทุกไฟล์ในโปรเจกต์เดิมถูกย้ายเข้าตำแหน่งที่ถูกต้องแล้ว

## ติดตั้ง (รันในเครื่องตัวเอง)

```
pip install -r requirements.txt
python app.py
```

เปิดเบราว์เซอร์ไปที่ `http://127.0.0.1:5000` — ครั้งแรกจะให้ไปหน้า `/login` ให้กด
"สมัครสมาชิก" เพื่อสร้างบัญชีก่อน

## ระบบ Login ทำงานอย่างไร

- ใช้ `flask-login` จัดการ session และ `werkzeug.security` ทำการ hash รหัสผ่าน
  (ไม่มีการเก็บรหัสผ่านตัวจริงไว้ที่ไหนเลย)
- ข้อมูลบัญชีทั้งหมดเก็บใน SQLite ไฟล์เดียวคือ `users.db` (ตาราง `users`)
- ทุกหน้า (`/`, `/action`, `/settings`) ถูกป้องกันด้วย `@login_required` —
  ถ้ายังไม่ login จะถูกเด้งไปหน้า `/login` อัตโนมัติ

## ข้อมูลแยกต่อคนอย่างไร

แต่ละบัญชีจะมี id เป็นตัวเลข (auto increment จาก SQLite) และไฟล์ข้อมูลของตัวเองคือ

- `data/user_<id>_data.json` — รายวิชา/งานทั้งหมดของคนนั้น
- `data/user_<id>_settings.json` — ค่าตั้งค่า (จำนวนวันแจ้งเตือนล่วงหน้า) ของคนนั้น

ทุกครั้งที่มีการอ่าน/เขียนข้อมูลใน `app.py` จะอิงจาก `current_user.id` เสมอ (ไม่มีตัวแปร
global ที่ใช้ร่วมกันข้ามผู้ใช้แบบโค้ดเดิม) จึงมั่นใจได้ว่าข้อมูลของแต่ละคนไม่ปนกัน แม้จะมี
หลายคนเข้าใช้งานพร้อมกันบน server เดียว

## เรื่องการแจ้งเตือน (notifier.py ถูกตัดออกจากเวอร์ชันนี้)

`notifier.py` เดิมทำงานแบบต้องเปิดโปรแกรมค้างไว้บนคอมพิวเตอร์ 1 เครื่องของผู้ใช้ 1 คน
และอ่านไฟล์ `Data.json` ไฟล์เดียว ซึ่ง**ใช้ไม่ได้แล้ว**กับเว็บแอปแบบหลายผู้ใช้บน server กลาง
(server ไม่ควรและไม่จำเป็นต้องรันโปรแกรมแจ้งเตือนแยกต่อผู้ใช้)

เวอร์ชันนี้ใช้การแจ้งเตือนผ่านเบราว์เซอร์แทน (`static/js/notifications.js` ที่มีอยู่แล้วในโปรเจกต์เดิม)
โดยแต่ละคนกดปุ่ม "🔔 อนุญาตการแจ้งเตือน" ในหน้าตั้งค่า แล้วเบราว์เซอร์ของคนนั้นจะเช็ควันครบกำหนด
และแจ้งเตือนเองขณะเปิดแท็บ/แอปทิ้งไว้ — ไม่ต้องพึ่ง process แยกบน server

> ถ้าอยากได้ระบบแจ้งเตือนที่ทำงานแม้ปิดแท็บ/แอปสนิท (true push notification) ต้องทำ Web Push
> ผ่าน Service Worker + VAPID key และมี logic แยกต่อผู้ใช้บน server ซึ่งเป็นงานเพิ่มเติมนอกเหนือ
> จากที่ทำในรอบนี้ — บอกได้เลยถ้าอยากทำต่อ

## เตรียม deploy จริง

1. **ปิด debug mode** — `app.run(debug=True)` ใน `if __name__ == "__main__":` ใช้เฉพาะรัน
   ในเครื่องเท่านั้น เวลา deploy จริงจะใช้ gunicorn เรียก `app` โดยตรง (ไม่ผ่านบรรทัดนี้เลย)
   จึงปลอดภัยอยู่แล้ว แต่ **ห้ามลืมตั้ง `SECRET_KEY`** (ข้อถัดไป)

2. **ตั้งค่า SECRET_KEY** — ห้ามใช้ค่า default ใน `app.py` ตอน production เด็ดขาด เพราะใช้เซ็น
   session cookie ถ้าหลุด/เดาได้ คนอื่นจะปลอมตัวเป็นผู้ใช้อื่นได้ ให้ตั้งเป็น environment
   variable บน hosting ที่เลือก เช่น:
   ```
   SECRET_KEY=สุ่มตัวอักษร/ตัวเลขยาวๆ ที่ไม่มีใครเดาได้
   ```
   สร้างค่าที่สุ่มปลอดภัยได้ด้วย `python -c "import secrets; print(secrets.token_hex(32))"`

3. **Procfile** และ **requirements.txt** เตรียมไว้ให้แล้ว (ใช้ `gunicorn app:app` เป็นตัวรัน)

## เลือก hosting

### ตัวเลือกที่ 1: PythonAnywhere (แนะนำถ้าอยากง่ายและไฟล์ไม่หาย)
- มี free tier, ไฟล์ที่เขียนบน disk (เช่น `users.db`, `data/*.json`) จะอยู่ถาวร ไม่หายตอน
  restart/redeploy — เหมาะกับโปรเจกต์นี้ที่เก็บข้อมูลเป็นไฟล์
- ตั้งค่าแบบ WSGI (ไม่ต้องใช้ gunicorn/Procfile) — อัปโหลดโค้ด แล้วตั้งค่า Web app ให้ชี้ไปที่
  `app.py` ตาม docs ของ PythonAnywhere พร้อมตั้ง `SECRET_KEY` เป็น environment variable ในหน้า
  Web app ของเขา
- ข้อจำกัด: free tier มี CPU time/traffic จำกัด และ custom domain ทำไม่ได้ในแผนฟรี

### ตัวเลือกที่ 2: Render หรือ Railway (ลิงก์ดูทันสมัยกว่า, deploy จาก GitHub ได้เลย)
- เชื่อม repo GitHub แล้ว deploy อัตโนมัติทุกครั้งที่ push, ใช้ `Procfile` ที่เตรียมไว้ได้ทันที
- **ข้อควรระวัง**: หลาย hosting กลุ่มนี้ใช้ filesystem แบบ ephemeral คือไฟล์ที่เขียนระหว่างรัน
  (`users.db`, โฟลเดอร์ `data/`) **จะหายเมื่อ redeploy หรือ restart container** ถ้าไม่ได้ผูก
  persistent disk/volume ไว้ ต้องเช็คว่าแผนที่ใช้รองรับ persistent disk (Render มี "Persistent
  Disk" ในแผนเสียเงิน) ไม่งั้นบัญชี/งานของเพื่อนจะหายเวลามีการ deploy เวอร์ชันใหม่

สรุป: ถ้าอยากได้ความชัวร์เรื่องข้อมูลไม่หายด้วย free tier → PythonAnywhere, ถ้าอยากได้ workflow
ที่ทันสมัย deploy จาก GitHub อัตโนมัติ และพร้อมจ่ายเงินซื้อ persistent disk (หรือย้ายไปใช้
database บริการนอก เช่น Postgres ในอนาคต) → Render/Railway
