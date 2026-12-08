# SIMRS Rawat Jalan — Core UI

Versi `19.0.1.2.0`, Odoo `19.0-20260908`. Phase 1 memperkuat akses,
workflow, finalisasi, dan audit trail pada MVP existing. Dependency: `base`,
`mail`, `web`. Tidak bergantung atau menulis data Project, task, milestone, atau timesheet.


## Core UI Redesign — 19.0.1.2.0

Gaya **Modern Clinical Odoo** diterapkan pada layar pasien, registrasi,
pemeriksaan, resep, dan daftar pelayanan. Pola vendor hanya menjadi inspirasi
information architecture; tidak ada source atau aset vendor yang disalin.

- Pasien: nama sebagai judul, nomor RM, badge Aktif/Diarsipkan, section identitas
  dan kontak, serta smart button **Riwayat Kunjungan**.
- Registrasi: informasi pasien/pelayanan, nomor RM/poli read-only, keluhan dengan
  ruang baca cukup, statusbar lengkap termasuk Batal, dan smart button pemeriksaan
  yang hanya membuka record existing tanpa membuat pemeriksaan baru.
- Pemeriksaan: header pasien/RM, ringkasan identitas dan dokter, keluhan, diagnosis
  dan tindakan dua kolom, catatan di bawah, resep terkait, smart button resep,
  indikator final, dan chatter native pada bagian bawah sheet.
- Resep: ringkasan pasien/RM/dokter/tanggal, detail obat, badge status, indikator
  **FINAL — TERKUNCI**, dan readonly visual yang mendampingi guard server Phase 1.
- List tetap menjadi tampilan awal registrasi. Kanban tersedia sebagai pilihan,
  dikelompokkan menurut state; drag record, quick create, dan edit/hapus grup
  dinonaktifkan. Perubahan state hanya melalui workflow resmi.
- Filter Hari Ini pada registrasi/pemeriksaan/resep memakai domain waktu relatif
  native Odoo 19 (`now =0H` sampai `now =0H +1d`), mengikuti timezone pengguna.
  Uji batas hari Asia/Jakarta tersedia. Filter state dan group by dokter/tanggal
  ditambahkan; pasien memiliki filter Aktif dan Diarsipkan.

Counter smart button dihitung tanpa sudo melalui grouped ORM query dengan ACL
serta record rule pengguna aktif. Tidak menghitung melalui cache One2many lintas
pengguna. Field ringkasan menggunakan related nonstored; tidak menyalin atau
mengubah identitas klinis existing. History pasien tidak diberi kepada Farmasi,
karena role tersebut tidak mempunyai akses registrasi.

SCSS `static/src/scss/simrs.scss` hanya memakai namespace `.simrs_form`,
`.simrs_list`, dan `.simrs_registration_kanban`. Tidak ada selector global, patch JS,
atau frontend pengganti. Icon aplikasi original tersedia dalam SVG dan PNG 128px.
Dependency `web` sudah tersedia di environment; tidak memasang paket Python baru.

Validasi server: 35 regression test (27 Phase 1 + 7 UI/navigation + 1 field consistency), smoke Form/view,
16 view source-match, kompilasi CSS native, serta HTTP CSS/icon. Skrip asset check:

```powershell
Get-Content -Raw scripts\verify_core_ui_assets.py | docker exec -i odoo-19-odoo19-1 python3 -B /mnt/extra-addons/simrs_rawat_jalan/scripts/run_odoo.py shell -c /etc/odoo/odoo.conf -d kelompok3_ega_yasser_farras --no-http --max-cron-threads=0 --dev= --logfile=/tmp/simrs-core-ui-assets.log
```

Snapshot sesi redesign: `.validation/core-ui-before.json` dan
`.validation/core-ui-after.json`; seluruh hash data SIMRS/Project identik,
termasuk mapping dokter-user yang sudah ada sebelum redesign. Verifier ORM memakai
baseline core UI secara default; jangan gunakan baseline Phase 1 lama untuk
mengasumsikan mapping dokter masih kosong.

**MANUAL VISUAL UAT REQUIRED.** Host browser automation tidak tersedia pada sesi
ini. Tampilan enam layar belum diperiksa melalui screenshot/browser; validasi XML,
Form, dan CSS tidak membuktikan kualitas layout pada layar nyata. Buka Odoo,
lakukan hard refresh, lalu ikuti checklist visual di VALIDATION.md.

## Runtime field consistency — targeted fix

Upgrade lewat proses CLI terpisah memperbarui XML/database, tetapi tidak memuat
ulang class Python pada proses HTTP yang sudah berjalan. Pada 26 November 2026,
proses web masih kehilangan 11 field Core UI walaupun source dan fresh shell benar.
Gejalanya adalah OwlError: `simrs.registration.medical_record_number` undefined.

Field tersebut sudah ada sebagai related `patient_id.medical_record_number`.
Tidak perlu field duplikat, menyalin nomor RM, atau mengubahnya menjadi stored
untuk mengatasi runtime stale. Perbaikan sesi ini: upgrade existing, restart hanya
service Odoo, lalu verifikasi respons HTTP yang benar-benar dikonsumsi web client.
Seluruh desain dan guard Phase 1 dipertahankan. Versi tetap `19.0.1.2.0`.

Setelah perubahan Python model, lakukan reload proses web secara terkontrol setelah
upgrade selesai. Jangan mengandalkan dev reload atau hasil shell saja:

```powershell
docker restart odoo-19-odoo19-1
docker exec -it odoo-19-odoo19-1 python3 -B /mnt/extra-addons/simrs_rawat_jalan/scripts/verify_live_ui.py --all-roles
```

Validator meminta password UAT melalui prompt tersembunyi (atau environment saat
otomasi), tanpa menyimpannya ke source/README. Jangan mencantumkan nilai password
pada command yang akan di-commit. Akun Administrator tidak digunakan atau diubah.

`verify_live_ui.py` memakai HTTP/session endpoint Odoo existing untuk `fields_get`,
`get_views`, dan pembacaan contoh record. `view_consistency.py` memeriksa field
termasuk embedded subview dengan model relasi yang tepat. Ini pemeriksaan server,
bukan browser automation atau fitur REST API baru.

Hasil akhir: 35 regression test PASS, smoke PASS, 16 installed view/source cocok,
dan 51 role/view response dengan 411 field node valid dari proses HTTP aktif.
SCSS/icon tetap HTTP 200; snapshot SIMRS/Project sebelum/sesudah identik.
Browser visual UAT tetap belum dilakukan. Setelah server reload, lakukan
Ctrl+Shift+R pada tab Odoo agar metadata view yang tersimpan di memori tab dimuat ulang.

## Role dan setup pengguna

| Role / XML ID setelah prefix `simrs_rawat_jalan.` | Akses |
|---|---|
| `group_simrs_user` — SIMRS User | Group dasar dan akses internal; sendiri tidak memberi ACL data atau menu operasional |
| `group_simrs_loket` — SIMRS Loket | Pasien read/create/write; dokter read; registrasi read/create/write sesuai workflow; metadata pemeriksaan read; resep final/detail read; tanpa unlink |
| `group_simrs_doctor` — SIMRS Dokter | Pasien dengan kunjungannya, registrasi/pemeriksaan/resep milik dokter; pemeriksaan dan resep create/write sesuai lifecycle; detail draft dapat dihapus; tanpa unlink header/pemeriksaan |
| `group_simrs_pharmacy` — SIMRS Farmasi | Resep final, detailnya, pasien terkait, dan master dokter read; tanpa akses registrasi/pemeriksaan atau dispensing |
| `group_simrs_manager` — SIMRS Manager | CRUD seluruh model, tetap tunduk pada aturan workflow/finalisasi/penghapusan |

Role operasional mengimplikasikan SIMRS User, yang mengimplikasikan internal user.
Pengguna internal biasa, public, dan portal tidak diberi ACL SIMRS.
Enam XML ID ACL lama dipertahankan dan dipindahkan ke Manager saat upgrade,
sehingga tidak meninggalkan ACL `base.group_user` yang terlalu luas.
Group memakai `res.groups.privilege`, sesuai versi Odoo 19 terpasang.
Administrator bawaan (`base.user_admin` dan `base.user_root`) dimasukkan ke
SIMRS Manager pada pemuatan/upgrade group untuk menjaga akses administrator. Tidak ada pemberian role massal kepada
pengguna existing lain. Pengguna tanpa role perlu ditetapkan oleh administrator.

Setup dokter:

1. Administrator membuka Settings → Users dan memilih internal user existing.
2. Tetapkan role **SIMRS Dokter**; jangan memberi Manager hanya untuk melewati rule.
3. Sebagai Manager buka SIMRS → Master Data → Dokter, lalu isi **User Odoo**.
4. Satu user hanya boleh terhubung ke satu dokter aktif. Partial unique index
   menegakkan aturan ini di database, termasuk request bersamaan.
5. Dokter existing tanpa user tetap valid, tetapi tidak muncul sebagai pekerjaan
   dokter sampai dipetakan. Tidak ada mapping existing yang diisi otomatis.

Master pasien/dokter yang telah digunakan dilindungi foreign key `restrict`.
Gunakan arsip, bukan menghapus master yang masih direferensikan.

## Record rules dan menu

Dokter mengakses data melalui `doctor_id.user_id = user.id`; dokter aktif
menjadi syarat untuk record operasional. Pasien terlihat bila memiliki kunjungan
ke dokter tersebut. Master dokter dapat dibaca agar pilihan dan label relasi bekerja.
Manager mempunyai rule seluruh record. Loket membaca data registrasi/pasien untuk
operasi loket. Farmasi hanya membaca resep **final** dan pasien terkait; diagnosis,
catatan, dan tindakan tidak diberikan kepada farmasi.

ACL/rule Odoo bersifat aditif bila role digabung. Role Loket + Dokter dapat
memperluas akses baca operasional, tetapi helper server tetap menolak perubahan
klinis di luar dokter pemilik. Manager mendapat akses lintas dokter.
Diagnosis/notes/treatment juga dibatasi field groups kepada Dokter/Manager.
Tracking native menyaring nilai tracked berdasarkan hak akses field.

Menu:

- Loket: Registrasi Rawat Jalan, Pasien.
- Dokter: Registrasi relevan, Pemeriksaan, Resep Digital.
- Farmasi: Resep Digital.
- Manager: seluruh menu.
- Internal biasa/SIMRS User tanpa role: tidak mempunyai menu operasional SIMRS.

## Workflow registrasi dan pemeriksaan

```text
Registrasi: draft → registered → in_progress → done
                         ↑            |
                         └────────────┘ hanya penghapusan pemeriksaan aman
             draft / registered → cancelled
Pemeriksaan: in_progress → done
```

Registrasi selalu dibuat Draft, termasuk jika context mengirim `default_state`.
Gunakan **Daftarkan**, **Buka Pemeriksaan**, **Batalkan**, dan
**Selesaikan Pemeriksaan**. Menulis field state langsung ditolak, bahkan dengan
context bypass buatan atau sebagai Manager.

- Pemeriksaan hanya dibuat dari registrasi Terdaftar, maksimal satu per registrasi.
- Pembuatan pemeriksaan mengubah registrasi menjadi Dalam Pemeriksaan.
- Diagnosis non-whitespace wajib sebelum selesai.
- Penyelesaian membuat pemeriksaan dan registrasi sama-sama Selesai.
- Identitas, keluhan, nomor, dan tanggal kunjungan terkunci sesudah pemeriksaan
  dibuat atau registrasi ditutup.
- Identitas related pemeriksaan/resep berasal dari relasi, bukan payload client.
- Pemeriksaan selesai mengunci tanggal, diagnosis, catatan, tindakan, dan relasinya.
- Pemeriksaan selesai atau yang memiliki resep tidak boleh dihapus.
- Manager boleh menghapus pemeriksaan belum selesai tanpa resep; registrasi
  kembali Terdaftar. Dokter tidak diberi ACL unlink pemeriksaan.
- Hanya Manager dapat menghapus registrasi Draft/Batal tanpa pemeriksaan.

Tidak ada bypass koreksi klinis untuk Manager pada fase ini. Final berarti final.
Kebutuhan amendemen harus dirancang terpisah dengan alasan dan riwayat revisi.

Implementasi memakai helper privat yang tidak diekspos melalui RPC; tidak memakai
boolean context untuk mengizinkan perubahan state. Dokter tidak mempunyai general
write ACL registrasi. Helper sinkronisasi menggunakan `sudo()` terbatas untuk
field **state saja**, setelah pemeriksaan lolos ACL, ownership, dan validasi
pasangan state. UID actor tetap dipertahankan untuk tracking.
Row lock dipakai untuk pemeriksaan state dan finalisasi. Mutasi detail resep
juga memperbarui tuple header agar transaksi repeatable-read yang bersamaan
menghadapi konflik/retry, bukan memfinalisasi snapshot detail yang usang.

## Resep dan finalisasi

```text
draft → finalized
```

1. Dari pemeriksaan, buka Resep Digital.
2. Buat resep Draft dan isi nama obat, dosis, jumlah, aturan pakai, dan catatan.
3. Klik **Finalisasi Resep**.
4. Minimal satu detail wajib, teks wajib tidak boleh kosong/whitespace, jumlah > 0.
5. Resep final mengunci header dan detail; tidak boleh dipindah atau dihapus.
6. Detail resep final tidak dapat ditambah, diedit, dihapus, atau dipindah masuk/keluar.

Resep boleh dibuat saat pemeriksaan berlangsung maupun setelah selesai, sehingga
alur demo existing tetap berjalan. Resep tidak wajib final untuk menyelesaikan
pemeriksaan; kedua lifecycle terpisah. Resep existing mendapat default **draft**,
tanpa mengubah isi/header/detail lama atau menganggapnya telah disetujui.
Akibatnya Farmasi belum melihat resep existing sampai dokter/Manager melakukan
finalisasi secara sengaja. Resep draft dapat dipindah hanya ke pemeriksaan yang
juga dapat diakses dan dikelola dokter tersebut. Dokter dapat menghapus detail
draft; penghapusan header draft hanya Manager dan melakukan cascade detail.

Obat tetap teks bebas. Tidak ada dispensing, stok, billing, atau farmasi operasional.

## Audit trail

`mail.thread` dan chatter ditambahkan pada registrasi, pemeriksaan, dan resep.
Field tracked:

- Registrasi: state.
- Pemeriksaan: state, diagnosis, notes, treatment.
- Resep: state.

Tracking menyimpan actor dan perubahan nilai melalui native Odoo. Perubahan dalam
satu transaksi dapat digabung; creation tracking mengikuti perilaku native Odoo.
Audit ini bukan ledger forensik immutable: administrator database/superuser tetap
privileged, dan konteks teknis native mail dapat menonaktifkan tracking. Detail
resep draft belum memiliki histori nilai per baris; finalisasi mencegah mutasinya.
Tidak ada pencatatan historis retroaktif untuk record sebelum Phase 1.

## Penomoran dan kompatibilitas

Sequence tetap `RM/000001`, `RJ/2026/000001`, `RSP/2026/000001`.
Sequence standard dapat memiliki gap setelah rollback test; prefix tahun bukan
reset counter tahunan. Tidak ada sequence yang direset pada Phase 1.

Snapshot `.validation/phase1-before.json` dan `phase1-after.json` berisi kolom,
jumlah, dan SHA-256 saja, tanpa nilai pasien. Perbandingan memakai kolom sebelum
upgrade agar penambahan kolom state/user_id kompatibel. Semua nilai kolom existing,
termasuk ID, isi klinis, dan write_date, harus tetap identik.

## Operasional dan pengujian

Root `C:\odoo-19`; database `kelompok3_ega_yasser_farras`.
Container `odoo-19-odoo19-1` / `odoo-19-db-1`; URL http://localhost:10019.
Tidak perlu database baru. Jangan memakai `-i` untuk environment existing.

Upgrade dan regression test standar pada database existing:

```powershell
docker exec odoo-19-odoo19-1 python3 -B /mnt/extra-addons/simrs_rawat_jalan/scripts/run_odoo.py -c /etc/odoo/odoo.conf -d kelompok3_ega_yasser_farras -u simrs_rawat_jalan --test-enable --test-tags /simrs_rawat_jalan --stop-after-init --no-http --http-port=0 --max-cron-threads=0 --dev= --logfile=/tmp/simrs-phase1-accepted.log
```

`--http-port=0` mencegah test runner bertabrakan dengan port server aktif.
`tests/test_phase1.py` memakai `TransactionCase`; fixture dan user uji di-rollback.
Gunakan jendela maintenance untuk upgrade berikutnya. Perubahan Python memerlukan reload proses web setelah upgrade berhasil. Verifikasi melalui verify_live_ui.py; hasil fresh shell saja belum membuktikan runtime HTTP sudah memuat model baru.

Smoke test Form/view, sequence, finalisasi, serta state:

```powershell
Get-Content -Raw scripts\smoke_test.py | docker exec -i odoo-19-odoo19-1 python3 -B /mnt/extra-addons/simrs_rawat_jalan/scripts/run_odoo.py shell -c /etc/odoo/odoo.conf -d kelompok3_ega_yasser_farras --no-http --max-cron-threads=0 --dev= --logfile=/tmp/simrs-phase1-smoke.log
```

Snapshot read-only sebelum upgrade dan perbandingan sesudahnya:

```powershell
docker exec odoo-19-odoo19-1 python3 -B /mnt/extra-addons/simrs_rawat_jalan/scripts/audit_snapshot.py --save /mnt/extra-addons/simrs_rawat_jalan/.validation/phase1-before.json
docker exec odoo-19-odoo19-1 python3 -B /mnt/extra-addons/simrs_rawat_jalan/scripts/audit_snapshot.py --compare /mnt/extra-addons/simrs_rawat_jalan/.validation/phase1-before.json --save /mnt/extra-addons/simrs_rawat_jalan/.validation/phase1-after.json
```

Pertahankan baseline asli untuk bukti sesi ini; gunakan nama baseline baru untuk
perubahan berikutnya. Snapshot/fingerprint bukan backup database untuk restore.

## Manual environment hardening

Credential tidak diubah oleh implementasi ini. Administrator perlu:

1. Mengganti `admin_passwd` di konfigurasi environment melalui prosedur terkontrol.
2. Menyimpan secret di luar repository; jangan commit nilai asli atau membagikannya.
3. Menghindari credential plaintext pada Compose/entrypoint untuk deployment lanjut.
4. Merencanakan non-root Odoo, pembatasan interface, HTTPS, backup dan restore test.

Master password database manager berbeda dari password akun pengguna Odoo dan
password PostgreSQL. Terapkan perubahan credential hanya dengan persetujuan owner.

## Batas Phase 1

Tidak menambahkan farmasi/dispensing, inventory, billing, payment, BPJS, dashboard,
REST API, PDF, atau CI/CD. Belum ada multi-company isolation, mekanisme amendemen,
load test, browser UAT, atau uji konkurensi dua koneksi nyata. Penguncian transaksi
tersedia tetapi tidak menjadi klaim lulus load/concurrency test. Role pengguna
existing selain administrator dan mapping dokter perlu disiapkan manual.

Rincian hasil dan batas validasi ada di `VALIDATION.md`.






