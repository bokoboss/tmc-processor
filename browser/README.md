# TMC Studio รุ่นทดลองในเบราว์เซอร์

เปิด [TMC Studio บน Cloudflare Pages](https://tmc-studio-clw.pages.dev/) ใน Chromium บนคอมพิวเตอร์ รอให้หน้าจอโหลดเครื่องมือเสร็จ เลือก Excel แล้วตรวจข้อมูลและจับคู่ทิศทาง หากมี Preset ให้เปิดชุดจับคู่เดิม ตรวจ “มาจาก / ไปทาง” ทางหลักและทางขนานของแต่ละขา และชีตรวมที่ต้องตัดออก ก่อนวิเคราะห์ ตรวจ QC และยืนยัน Peak เช้าและเย็น

หน้าส่งออกมี PNG และ PDF ทั้งหน้า ปุ่ม **บันทึกภาพแยก** สำหรับผังและกราฟ และ **Excel และ ZIP** สำหรับตารางราย 15 นาทีและตัวเลือกเทมเพลตเดิม กรณีหลายวันให้เลือก **หลายไฟล์** ก่อนเปิด Excel ยืนยัน Peak ของแต่ละงานแล้วสร้าง ZIP

ไฟล์สำรวจอยู่ในหน่วยความจำของแท็บเท่านั้น **บันทึกงานและดาวน์โหลดผลก่อนรีโหลดหรือปิดแท็บ** เปิดแท็บใหม่จะได้งานว่าง การโหลดเว็บครั้งแรกต้องเข้าถึงโฮสต์ เมื่อโหลดเสร็จแล้วการคำนวณและการส่งออกทำได้โดยไม่มีเครือข่าย ไม่ได้ติดตั้งแคชสำหรับเปิดเว็บใหม่ขณะออฟไลน์

## เลือกประเภทรถใน Beta 2

กด **ประเภทรถที่สำรวจ** ก่อนเปิดไฟล์หรือหลังนำเข้า ค่าเริ่มต้นคือ 12 ประเภท ถ้าสำรวจ 5 ประเภทให้กด **ล้างทั้งหมด** แล้วเลือก 5 รายการตามหัวคอลัมน์จริง กด **ใช้การเลือก** หรือ **ใช้ทั้งชุด** ในคิวหลายไฟล์ ตรวจคำเตือนหากชีตขาดคอลัมน์หรือมียอดของรถที่ไม่ได้เลือก ทุกครั้งที่เปลี่ยนชุดรถต้องวิเคราะห์และยืนยัน Peak ใหม่

เก็บชุดที่เลือกไว้ใน Preset หรือไฟล์โครงการ Studio ส่วน Mapping Excel เก็บเฉพาะการจับคู่ เมื่อเปิด Preset เก่าที่ไม่มีรายการรถ ระบบจะคงชุดรถที่เลือกไว้ ให้ตรวจจำนวนประเภทก่อนวิเคราะห์

ตัวเลือก **ซ่อนประเภทรถยอดศูนย์ทั้งวัน** ตอนส่งออกใช้กับตารางสรุปและกราฟ Studio เฉพาะประเภทที่มีข้อมูลครบและเป็นศูนย์ทุกช่วง ช่องว่างยังคงแสดงเป็นข้อมูลขาด หากทุกประเภทเป็นศูนย์จะยังแสดงครบ ยอดคำนวณและข้อมูลราย 15 นาทีคงเดิม เทมเพลต Excel เดิมยังมีโครง 12 ประเภท

## เปิดในเครื่องอีกครั้ง

จากโฟลเดอร์โครงการ ถ้าลิงก์ยังเปิดได้ ไม่ต้องรันซ้ำ ถ้าหยุดตัวเสิร์ฟแล้วและยังมี `dist/browser/` ให้รัน

```powershell
node browser/serve.mjs
```

เปิด [เว็บในเครื่อง](http://127.0.0.1:8795/) ตัวเสิร์ฟ Node รับเฉพาะ GET และ HEAD บน loopback เพื่อส่งไฟล์ static ปิดด้วย Ctrl+C ในหน้าต่างที่รัน ไม่ต้องเปิดเครื่องพัฒนาค้างไว้เมื่อใช้เว็บสาธารณะ

## สร้างชุดทดลอง

ใช้ Node 24 และ Python 3.12 ในสภาพแวดล้อม RC4 ติดตั้งโครงการพร้อม extras `dev,studio,studio-test` ขั้นตอนติดตั้งและเตรียม wheel ใช้เครือข่าย ไม่ต้องใส่ไฟล์จริงเพื่อสร้างเว็บ

```powershell
npm ci --prefix studio-web
.venv/Scripts/python -m pip install pandas==3.0.6 numpy==2.5.3 openpyxl==3.1.5
New-Item -ItemType Directory -Force outputs/browser-deps
Copy-Item browser/package*.json outputs/browser-deps/
npm ci --prefix outputs/browser-deps --ignore-scripts --no-audit --no-fund
.venv/Scripts/python browser/fetch.py
.venv/Scripts/python browser/build.py
node browser/serve.mjs
```

Vite ใช้ `browser/vite.mjs` แทนที่ตัวเรียก API เฉพาะ build นี้ ผลลัพธ์อยู่ที่ `dist/browser/` และ `dist/tmc-browser-pages.zip` โดย `index.html` กับ `_headers` อยู่ที่ราก ใช้โฮสต์ที่เสิร์ฟจากรากโดเมนและส่ง MIME ของ JavaScript และ WebAssembly ถูกต้อง ห้ามนำโฟลเดอร์โครงการหรือ `outputs/` ขึ้นเว็บ การสร้างชุดนี้ไม่มีคำสั่ง deploy

## ตรวจซ้ำ

เปิดอีกเทอร์มินัลในโครงการ ใช้ Chromium ของ Playwright ใน `studio-web` หรือกำหนด `$env:CHROMIUM` เป็นพาธของ Chromium ที่ติดตั้งไว้

```powershell
node browser/check.mjs demo
node browser/check.mjs five
node browser/check.mjs v2
node browser/check.mjs five-v2
node browser/check.mjs batch
node browser/check.mjs batch-five
node browser/check.mjs mixed
node browser/check.mjs isolation
.venv/Scripts/python browser/verify.py demo five v2 five-v2 batch batch-five mixed
```

เฉพาะเครื่องที่มีไฟล์กบินทร์บุรีและสคริปต์อ้างอิงส่วนตัวของ RC4 ให้ตรวจสคริปต์ในเครื่องก่อนรันคำสั่งต่อไปนี้ ข้อมูลที่สร้างอยู่ใน `outputs/browser-check/` ซึ่ง Git ละเว้น รวมถึงไฟล์ Preset ที่ใช้เปิดคู่กับสมุดงานจริง

```powershell
.venv/Scripts/python browser/verify.py prepare
node browser/check.mjs reference
node browser/check.mjs reference-five
node browser/check.mjs matrix
.venv/Scripts/python browser/verify.py reference reference-five matrix
```

ดู [ขอบเขตผลตรวจ](../docs/development/EVIDENCE_TMC_BROWSER.md) ก่อนใช้งาน
