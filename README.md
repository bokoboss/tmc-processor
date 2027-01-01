# TMC Studio

วิเคราะห์ปริมาณจราจรทางแยกจาก Excel จับคู่ทิศทาง ตรวจชั่วโมงเร่งด่วน และจัดหน้ารายงาน A4 ในเบราว์เซอร์ ใช้ได้ทั้งงานวันเดียวและหลายวัน

[![เปิด TMC Studio](https://img.shields.io/badge/เปิด_TMC_Studio-ใช้งานฟรี-086853?style=for-the-badge)](https://tmc-studio-clw.pages.dev/) [![Public Beta](https://img.shields.io/badge/Public_Beta-v2.0.0--beta.2-185782?style=for-the-badge)](https://github.com/bokoboss/tmc-processor/releases/tag/v2.0.0-beta.2)

**[เปิดเว็บ](https://tmc-studio-clw.pages.dev/)** · [ดาวน์โหลด Excel ตัวอย่าง](https://raw.githubusercontent.com/bokoboss/tmc-processor/main/samples/demo/DEMO_TMC1_FourLeg.xlsx) · [ชุดไฟล์ตัวอย่าง](samples/demo/) · [ข้อมูลรุ่นเบต้า](docs/releases/v2.0.0-beta.2.md)

![หน้าส่งออกรายงาน A4 แบบแนวนอนจากข้อมูลจำลอง](docs/figures/studio-export.png)

## ใหม่ใน Beta 2 · เลือกประเภทรถที่สำรวจ

ถ้าโครงการสำรวจรถ 5 ประเภท ให้กด **ประเภทรถที่สำรวจ** → **ล้างทั้งหมด** แล้วเลือก 5 รายการให้ตรงกับคอลัมน์ใน Excel กด **ใช้การเลือก** สำหรับงานเดี่ยว หรือ **ใช้ทั้งชุด** สำหรับหลายไฟล์ งานที่สำรวจครบ 12 ประเภทใช้ค่าเริ่มต้นได้เลย

![ตัวอย่างการเลือก 5 จาก 12 ประเภทใน TMC Studio](docs/figures/studio-vehicles.png)

- **เปลี่ยนชุดรถ** แล้ววิเคราะห์และยืนยัน Peak อีกครั้ง จำนวนคัน PCU และ PHF จะคำนวณตามชุดที่เลือก บันทึกชุดนี้ไว้ใช้ซ้ำได้ใน Preset หรือไฟล์โครงการ
- **ซ่อนประเภทรถยอดศูนย์ทั้งวัน** ตอนส่งออก เมื่อต้องการย่อตารางและกราฟโดยคงยอดและข้อมูลราย 15 นาทีไว้ ช่องว่างหรือข้อมูลที่ขาดจะไม่ถูกซ่อนเป็นศูนย์

## ลองทำรายงานแรก

แนะนำ Chrome หรือ Edge บนคอมพิวเตอร์ เปิดเว็บแล้วรอให้เครื่องมือโหลดเสร็จ ไม่ต้องติดตั้ง Python หรือล็อกอิน

1. **นำเข้า** เลือก Excel สำรวจ ระบุชื่อโครงการ จุดสำรวจ และวันที่ หากมีหลายวัน ให้กด **หลายไฟล์** ก่อนเลือกสมุดงาน
2. **จับคู่** ตรวจทีละชีตว่ารถมาจากขาไหนและไปทางไหน ระบุทางหลัก M หรือทางขนาน F ให้ตรงกับต้นฉบับ ตัดชีตรวมที่ซ้ำกับชีตย่อยเพื่อป้องกันการนับซ้ำ
3. **วิเคราะห์** ตรวจช่วงค้นหา Peak และค่า PCE ที่ใช้แปลงจำนวนคันเป็น PCU แล้วกด **วิเคราะห์ข้อมูล**
4. **ตรวจผล** อ่านคำเตือน QC เทียบปริมาณรายชั่วโมงและ PHF เลือกช่วงเช้าและเย็นเต็มชั่วโมง ช่วงละสี่รายการ 15 นาที แล้วกด **ยืนยัน Peak ทั้งคู่**
5. **ส่งออก** เลือกแยกหรือรวม M/F ในผังและตาราง จากนั้นบันทึก PDF หรือ PNG เลือก **Excel และ ZIP** เพื่อดาวน์โหลดตารางและชุดรายงาน

**ทางลัดสำหรับไฟล์ตัวอย่าง** ดาวน์โหลด [ชุด Demo ZIP](https://github.com/bokoboss/tmc-processor/releases/download/v1.1.0/TMC-Processor-v1.1.0-Demo-Files.zip) แล้วแตกไฟล์ กด **เปิดงานเดิม** เลือก `DEMO_TMC1_FourLeg.mapping.json` จากนั้นเลือก `DEMO_TMC1_FourLeg.xlsx` เพื่อลองจับคู่ด้วย Preset ที่เตรียมไว้

| จับคู่ทิศทาง | ตรวจและยืนยัน Peak |
| --- | --- |
| ![ผังแยกทางหลักและทางขนาน](docs/figures/studio-mapping.png) | ![กราฟรายชั่วโมงและการเลือก Peak](docs/figures/studio-review.png) |

## เลือกไฟล์ให้ตรงกับงาน

| ต้องการ | เลือก |
| --- | --- |
| พิมพ์รายงานหน้าเดียว | PDF ขนาด A4 แนวนอน ขอบบนขาว |
| วางผังหรือกราฟใน Word | **บันทึกภาพแยก** เพื่อเลือกผัง A1 กราฟรายชั่วโมง หรือกราฟสัดส่วนรถ |
| ตรวจย้อนกลับราย 15 นาที | Excel ชีต `Intervals` และ `Normalized_Data` มีข้อมูลเต็มวันแม้เลือกแสดงเฉพาะ Peak |
| วิเคราะห์ข้ามวัน | **หลายไฟล์** ใช้ Preset ร่วมกัน ตรวจและยืนยันแต่ละงาน แล้วเปิด `Traffic_Database.xlsx` และ `batch_summary.xlsx` ใน ZIP |
| ใช้เทมเพลตเดิม | Standard สำหรับ V1/V2 หรือ Safe PNG สำหรับ V1 ตรวจโหมดที่ใช้จริงและข้อความแจ้งเตือนหลังสร้างไฟล์ |

## ไฟล์อยู่ที่ไหน

**เว็บ Studio บน Pages** โหลดเครื่องมือจากโฮสต์แล้วอ่านและคำนวณ Excel ในแท็บ ไม่มีขั้นตอนอัปโหลดไฟล์สำรวจไปประมวลผลบนเซิร์ฟเวอร์ เมื่อโหลดครบแล้วทำงานต่อได้แม้เครือข่ายหลุด **ดาวน์โหลดผลก่อนรีโหลดหรือปิดแท็บ** เพราะงานในหน่วยความจำจะหาย การเปิดเว็บครั้งใหม่ยังต้องเข้าถึงโฮสต์

รุ่นเบต้าผ่านการเทียบข้อมูลกับ RC4 บน Chromium แล้ว ภาพอาจต่างระดับพิกเซลและชุดใหญ่ใช้หน่วยความจำสูง ควรเริ่มจากไฟล์จำนวนน้อย ตรวจผลก่อนใช้จริง และดู [ผลทดสอบในเครื่อง](docs/development/EVIDENCE_TMC_STUDIO_BETA2.md)

## รุ่นเดิมและคู่มือ

- [TMC Processor v1.1.0 Stable](https://github.com/bokoboss/tmc-processor/releases/tag/v1.1.0) · [Windows ZIP](https://github.com/bokoboss/tmc-processor/releases/download/v1.1.0/TMC-Processor-v1.1.0-Windows.zip) · [คู่มือเดิม](USER_GUIDE.md)
- [Streamlit Community Cloud](https://tmc-process.streamlit.app/) ประมวลผลบนเซิร์ฟเวอร์ หากต้องการเก็บไฟล์ไว้ในอุปกรณ์ ให้เลือก Studio บน Pages หรือ Windows ในเครื่อง
- [TMC Studio สำหรับ Windows และ HTTPS](docs/STUDIO.md) · [แผนพัฒนา](docs/ROADMAP.md) · [คู่มือ TMC Processor ฉบับเต็มก่อนเปลี่ยนหน้าโครงการ](https://github.com/bokoboss/tmc-processor/blob/3defca07f1e3342d651b37a99b1ec698502cfbf4/README.md)

## สำหรับนักพัฒนา

ดู [วิธีสร้างและทดสอบเว็บ static](browser/README.md) และ [สถาปัตยกรรม Studio](docs/architecture/tmc-studio.html) เลขรุ่น 2.0.0-beta.2 ใช้กับ Studio Browser ส่วนแพ็กเกจ Python ยังคงเป็น [1.2.0](docs/releases/v1.2.0.md) และตัวเปิดเดิมยังอยู่ครบ

```sh
python -m pip install -e ".[dev,studio,studio-test]"
python -m pytest
npm ci --prefix studio-web
npm --prefix studio-web test
```

ใช้เฉพาะชุดข้อมูลจำลองสำหรับ CI และภาพตัวอย่าง เก็บสมุดงานจริงนอกประวัติ Git

[MIT License](LICENSE)
