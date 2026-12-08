# Core UI Runtime Fix — 26 November 2026 (Asia/Jakarta)

## Root Cause

The running HTTP process had imported the old Python model definitions before the
Core UI fields were added. A separate CLI upgrade loaded new source and installed
new XML, but the existing HTTP process retained old Python classes. Fresh-shell
tests therefore passed while browser get_views metadata was incomplete.

Before the fix, an authenticated HTTP fields_get probe as UAT Manager confirmed
that **all 11 new UI fields** below were missing from the live web process.
The new live validator also failed before the restart, demonstrating that it
reproduces the actual failure mode rather than only checking a fresh shell.

The existing registration field is correctly declared as a related Char:
`related='patient_id.medical_record_number'`. It is readonly by related-field
default and nonstored. No copy, duplicate declaration, or storage migration was
needed. Missing storage was not the cause of the Owl error.

## File Causing Error

`views/registration_views.xml` references medical_record_number in list, form,
search, and Kanban. The declaration is present in `models/registration.py:22`.
The XML/model source agrees; the mismatch was between installed architecture and
live HTTP runtime field metadata. No redesign rollback was performed.

## Fix Applied

1. Captured `.validation/runtime-fix-before.json` through read-only SQL.
2. Audited source references and new UI fields across the four core models.
3. Added recursive view/model metadata validation, including embedded prescription
   line subviews with their correct related model.
4. Upgraded existing simrs_rawat_jalan on kelompok3_ega_yasser_farras and ran all tests.
5. Restarted **only** odoo-19-odoo19-1 to import the current Python classes.
6. Verified fields, architectures, and sample data through the actual HTTP process
   for four existing UAT roles, then reran smoke and asset checks.
7. Compared stored SIMRS/Project fingerprints after all operations.

Odoo process started after reload at 2026-11-26 13:39:07 UTC. PostgreSQL container
retained its earlier start at 12:29:55 UTC; it was not restarted.
Version remains **19.0.1.2.0**, since no business/schema feature was changed.

## Other Undefined Fields Found

| Model | Fields missing in HTTP runtime before restart | After restart |
|---|---|---|
| simrs.patient | patient_status, registration_count | Present |
| simrs.registration | medical_record_number, doctor_specialization, examination_count | Present |
| simrs.examination | medical_record_number, patient_gender, patient_birth_date, doctor_specialization, prescription_count | Present |
| simrs.prescription | medical_record_number | Present |

No additional source/model field mismatch was found. All source fields already
existed. State/final indicators use existing state fields; counters and related
fields are now available in the running service. Newly returned view metadata
contains no undefined field references in the checked architectures.

## Files Created / Modified

Created:
- `scripts/view_consistency.py`
- `scripts/verify_live_ui.py`
- `.validation/runtime-fix-before.json`
- `.validation/runtime-fix-after.json`

Modified:
- `tests/test_phase1.py`: added test_36_installed_view_field_consistency.
- `README.md` and `VALIDATION.md`: documented required runtime reload and live checks.

No model, view XML, security file, asset, sequence, or manifest was changed by this
runtime fix. No password/secret was written to repository files.

## Module Upgrade / Regression Result

Existing-database upgrade and native TransactionCase regression run completed with
exit code 0. Final log `/tmp/simrs-runtime-fix-tests.log` records:

```text
35 post-tests
0 failed, 0 error(s) of 35 tests
```

This includes all 34 previous regression methods and the recursive installed-view
field consistency method. Test statistics include setup/teardown separately and
show 37 entries; the actual test count is 35. All fixtures roll back.

## Smoke Test

`/tmp/simrs-runtime-fix-smoke.log`: PASS. Form/view compilation, role views,
registration Kanban, smart navigation, sequence, finalization, and synchronized
states remain valid. All temporary fixtures are rolled back.

## View Validation — Running HTTP Service

Authenticated read-only HTTP checks use existing UAT accounts with no sudo:

| Role | Checked view responses | Field nodes checked | Result |
|---|---:|---:|---|
| Manager | 16 | 132 | PASS |
| Loket | 16 | 121 | PASS |
| Dokter | 16 | 131 | PASS |
| Farmasi | 3 prescription views | 27 | PASS |
| Total | 51 | 411 | PASS |

Checked actual get_views architecture and its accompanying model field metadata:
- Registration List, Form, Kanban, Search.
- Patient List, Form, Search.
- Doctor List, Form, Search.
- Examination List, Form, Search, including prescription subview.
- Prescription List, Form, Search, including medication line subviews.

Actual search_read also loaded a sample record per accessible model, including
new related/counter/status fields. Loket/Farmasi correctly returned zero visible
prescriptions because the existing prescription remains draft. No existing
prescription was finalized for testing.

Fresh-shell verification additionally confirmed all 16 installed view structures
match source; 22 ACL and 22 record rules remain active. No undefined field was
found in the checked live payloads. This addresses the reported Field.parseFieldNode
failure input; it does not claim a browser-rendering walkthrough was performed.

## Assets / HTTP

Native backend CSS compiled without errors; live CSS and original PNG/SVG icon
returned HTTP 200. Login endpoint returned 200. All existing containers are running,
and PostgreSQL readiness accepts connections. No asset purge or redesign rollback
was used as a substitute for reloading Python models.

## Data Verification

All six SIMRS tables still contain one existing record each. Before/after
fingerprints are identical, including IDs, clinical content, state, related
references, timestamps, prescription lines, and doctor-user mapping.
Snapshots contain hashes/metadata only, without clinical values.

## Project Verification

Project SIMRS Rawat Jalan - Agile Scrum, ID 7, remains unchanged:
6 milestones, 10 main tasks, 40 subtasks, 12 dependency rows, 51 assignee relation
rows, and 4 timesheets. All Project-related table fingerprints match exactly.
Marker: `EXISTING_DATA_AND_PROJECT_UNCHANGED PASS`.

## Commands

```powershell
docker exec odoo-19-odoo19-1 python3 -B /mnt/extra-addons/simrs_rawat_jalan/scripts/run_odoo.py -c /etc/odoo/odoo.conf -d kelompok3_ega_yasser_farras -u simrs_rawat_jalan --test-enable --test-tags /simrs_rawat_jalan --stop-after-init --no-http --http-port=0 --max-cron-threads=0 --dev= --logfile=/tmp/simrs-runtime-fix-tests.log

docker restart odoo-19-odoo19-1

# Interactive password prompt; do not put an actual password into this file.
docker exec -it odoo-19-odoo19-1 python3 -B /mnt/extra-addons/simrs_rawat_jalan/scripts/verify_live_ui.py --all-roles

docker exec odoo-19-odoo19-1 python3 -B /mnt/extra-addons/simrs_rawat_jalan/scripts/audit_snapshot.py --compare /mnt/extra-addons/simrs_rawat_jalan/.validation/runtime-fix-before.json --save /mnt/extra-addons/simrs_rawat_jalan/.validation/runtime-fix-after.json
```

The validator supports environment-based password input for automation; secret
values were supplied only at execution time. No UAT or Administrator credentials
were changed. A harmless empty logout response initially required a validator
adjustment; the final full four-role execution exits successfully.

## Browser Status

No actual browser UI automation has been used for this runtime fix. Live server
architecture/field consistency and data loading are verified, but screenshots and
visual layout/Owl rendering require browser confirmation. Hard refresh the open
Odoo tab (Ctrl+Shift+R) to discard the stale client-side view cache after reload.

---

# Earlier Validation History

The sections below are historical. The earlier server-only tests did not verify
that the already-running HTTP process had reloaded its Python model definitions;
that verification gap is corrected above.

# Core UI Redesign Validation — 26 November 2026 (Asia/Jakarta)

## Result

**IMPLEMENTED; AUTOMATED SERVER VALIDATION PASS.** Existing module upgraded to
`19.0.1.2.0` on `kelompok3_ega_yasser_farras`.

**MANUAL VISUAL UAT REQUIRED.** Browser inventory reported:
`Browsers: Error: The browser access host is unavailable`.
No browser screen, screenshot, responsive layout, or click walkthrough was verified.
Server Form/view checks and compiled assets are explicitly not a visual UAT pass.

## UI Before / UI After

| Screen | Before | Structure implemented |
|---|---|---|
| Patient | Basic identity/contact group | Prominent name and MRN, active/archive badge, two information sections, history smart button |
| Registration | Basic visit form/list | Patient/service sections, read-only MRN/poli, complaint area, full statusbar, examination shortcut, Kanban option |
| Examination | Flat fields and prescription tab | Patient header, structured summary, complaint, diagnosis/treatment columns, notes, related prescriptions, counter, final indicator, bottom chatter |
| Prescription | Basic header and inline lines | Patient/prescriber summary, medication section, Draft/Final badge, locked banner, bottom chatter |
| Lists | Mostly standard columns | Essential columns first, optional secondary fields, status badges, truncated long clinical text |

No dashboard, pharmacy/stock workflow, billing, payment, BPJS, API, PDF, or CI/CD
was added. No vendor source, screenshot, or proprietary icon was copied.

## Files Created

- `static/src/scss/simrs.scss`
- `static/description/icon.svg` — original vector icon
- `static/description/icon.png` — original 128px raster export
- `scripts/verify_core_ui_assets.py`
- `.validation/core-ui-before.json`
- `.validation/core-ui-after.json`

## Files Modified

- `__manifest__.py` — version, explicit web dependency, scoped backend asset
- `models/patient.py` — activity badge, permission-aware history count/action
- `models/registration.py` — read-only related summary, examination count/read-only navigation
- `models/examination.py` — read-only related summary and permission-aware prescription count
- `models/prescription.py` — read-only related MRN
- Patient, registration, examination, prescription view files, and `views/menus.xml`
- `tests/test_phase1.py` — seven UI/navigation regression methods
- `scripts/smoke_test.py`, `scripts/verify_phase1.py`
- `README.md`, `VALIDATION.md`

Doctor view/model, all security XML/CSV, sequences, and Phase 1 transition,
finalization, and deletion policy were preserved. No new model was introduced.

## Smart Navigation and Role-Based UX

| Navigation | Behavior | Access |
|---|---|---|
| Patient → Riwayat Kunjungan | Registration list/kanban filtered by patient, count scoped to current user's rules | Loket, Doctor, Manager |
| Registration → Pemeriksaan | Opens existing examination only; never creates it | Doctor, Manager button; server read access checked |
| Examination → Resep Digital | Existing prescription action with examination domain/default | Doctor, Manager button |

No sudo was added to the UI helpers. Grouped count queries apply current-user ACL
and record rules. Related summary fields are nonstored/read-only and do not copy
or rewrite clinical data. Existing Phase 1 workflow actions continue to perform
actual transitions; XML readonly/invisible is only a UX layer.

| Menu | Manager | Loket | Doctor | Farmasi |
|---|---|---|---|---|
| Pasien | VISIBLE | VISIBLE | HIDDEN | HIDDEN |
| Dokter | VISIBLE | HIDDEN | HIDDEN | HIDDEN |
| Registrasi Rawat Jalan | VISIBLE | VISIBLE | VISIBLE — own doctor | HIDDEN |
| Pemeriksaan | VISIBLE | HIDDEN | VISIBLE — own doctor | HIDDEN |
| Resep Digital | VISIBLE | HIDDEN | VISIBLE — own doctor | VISIBLE — finalized, read only |

Matrix is verified server-side via the retained Phase 1 menu test and role-specific
view compilation, not by a browser login walkthrough.

## Search / Filter and Kanban

- Registration: Hari Ini; Draft, Terdaftar, Dalam Pemeriksaan, Selesai, Dibatalkan;
  group by Doctor, Status, visit day.
- Examination: Hari Ini, Dalam Pemeriksaan, Selesai; group by Doctor/examination day.
- Prescription: Hari Ini, Draft, Final; group by Doctor/prescription day.
- Patient: Aktif and Diarsipkan; name, MRN, and NIK search.
- Hari Ini uses native relative datetime domain `now =0H` to `now =0H +1d`.
  Asia/Jakarta start-of-day inclusion/exclusion is regression-tested.
- Registration action is `list,kanban,form`; list remains default.
- Kanban groups by state; records_draggable, quick_create, group_create,
  group_edit, and group_delete are false. No status changes through dragging.

## Automated Validation

| Scenario | Expected | Actual | Result |
|---|---|---|---|
| Existing Phase 1 role/security/workflow/finalization suite | All 27 test methods pass | 27 pass | PASS |
| History count/action | Doctor count excludes other doctors' visits; action retains patient domain | Matched | PASS |
| Examination shortcut | No implicit creation; own exam opens; other doctor's registration denied | Matched | PASS |
| Prescription counter | Loket does not count draft prescriptions; final prescription counted | Matched | PASS |
| Role-specific view compilation | Patient/registration/exam roles and pharmacy prescription compile | Matched | PASS |
| Kanban safety | Correct card template, list default, no drag/group edit/quick-create | Matched | PASS |
| Summary fields | Related, readonly, nonstored, correct data source | Matched | PASS |
| Hari Ini timezone boundary | Include inside Jakarta day, exclude previous second | Matched | PASS |
| Full native regression run | Zero failure/error | 34 tests; 0 failed, 0 errors; exit 0 | PASS |
| Smoke | Form save, smart navigation, Kanban metadata, sequence, finalization, state sync | Passed; all fixtures rollback | PASS |
| Installed view/source match | All primary views match source | 16/16 | PASS |
| ACL/rules | Phase 1 permissions retained | 22 ACL / 22 rules | PASS |
| Module status | Installed at current version | 19.0.1.2.0 installed | PASS |
| Python AST / XML syntax | No syntax error | Passed | PASS |
| Native backend CSS compilation | No CSS errors, SIMRS selectors present | Passed | PASS |
| Served backend CSS | HTTP 200 and SIMRS selector present | 200 | PASS |
| Original PNG/SVG icon | HTTP 200, correct file signature | Both 200 | PASS |
| Host/container login | HTTP 200 | Both 200 | PASS |
| Runtime | Existing containers Up, PostgreSQL accepts connections | Matched | PASS |

Odoo test statistics report 36 entries including setup/teardown; the actual result
is **34 post-tests** (27 Phase 1 plus 7 UI tests). Fixture users and clinical data
are transactionally rolled back. Standard sequences may have gaps; no reset.

The asset verifier commits generated native CSS attachment metadata only. It does
not modify SIMRS or Project records. Backend bundle size includes Odoo's native
styles, not just the small addon's scoped stylesheet.

## Existing Data Verification

Read-only before/after snapshots use identical original-column projections.
Every fingerprint is identical, including stored IDs, business values, dates,
state, write_date, and doctor user_id mapping that existed before this redesign.

| Model/table | Before | After | Fingerprint |
|---|---:|---:|---|
| simrs.patient | 1 | 1 | Identical |
| simrs.doctor | 1 | 1 | Identical, including UAT mapping |
| simrs.registration | 1 | 1 | Identical |
| simrs.examination | 1 | 1 | Identical |
| simrs.prescription | 1 | 1 | Identical |
| simrs.prescription.line | 1 | 1 | Identical |

All six models read successfully as the built-in administrator with su=False.
Existing end-to-end links are valid. No existing prescription was finalized,
no clinical record was edited/deleted, no user mapping or credential was changed.

## Project Verification

Project `SIMRS Rawat Jalan - Agile Scrum`, ID 7:

- 1 project; 6 milestones; 10 main tasks; 40 subtasks.
- 12 task dependency relationships; 51 assignee relation rows; 4 timesheets.
- All six Project-related table fingerprints are identical before/after.
- No Project stage, allocation, dependency, assignee, or timesheet was changed.

Snapshot comparison returned `EXISTING_DATA_AND_PROJECT_UNCHANGED PASS`.

## SCSS / Assets

All CSS starts from `.simrs_form`, `.simrs_list`, or
`.simrs_registration_kanban`; no global Odoo selector overrides or JS patches.
Styling covers restrained clinical colors, typography hierarchy, spacing, summary
blocks, locked indicators, text truncation, and compact cards. Chatter is a native
component placed directly at the bottom of the form sheet, supported by the
installed Odoo compiler. Icon source is original SVG with a matching PNG export.

## Commands and Final Logs

```powershell
docker exec odoo-19-odoo19-1 python3 -B /mnt/extra-addons/simrs_rawat_jalan/scripts/run_odoo.py -c /etc/odoo/odoo.conf -d kelompok3_ega_yasser_farras -u simrs_rawat_jalan --test-enable --test-tags /simrs_rawat_jalan --stop-after-init --no-http --http-port=0 --max-cron-threads=0 --dev= --logfile=/tmp/simrs-core-ui-accepted.log

Get-Content -Raw scripts\smoke_test.py | docker exec -i odoo-19-odoo19-1 python3 -B /mnt/extra-addons/simrs_rawat_jalan/scripts/run_odoo.py shell -c /etc/odoo/odoo.conf -d kelompok3_ega_yasser_farras --no-http --max-cron-threads=0 --dev= --logfile=/tmp/simrs-core-ui-smoke.log

Get-Content -Raw scripts\verify_phase1.py | docker exec -i odoo-19-odoo19-1 python3 -B /mnt/extra-addons/simrs_rawat_jalan/scripts/run_odoo.py shell -c /etc/odoo/odoo.conf -d kelompok3_ega_yasser_farras --no-http --max-cron-threads=0 --dev= --logfile=/tmp/simrs-core-ui-verify.log

Get-Content -Raw scripts\verify_core_ui_assets.py | docker exec -i odoo-19-odoo19-1 python3 -B /mnt/extra-addons/simrs_rawat_jalan/scripts/run_odoo.py shell -c /etc/odoo/odoo.conf -d kelompok3_ega_yasser_farras --no-http --max-cron-threads=0 --dev= --logfile=/tmp/simrs-core-ui-assets.log

docker exec odoo-19-odoo19-1 python3 -B /mnt/extra-addons/simrs_rawat_jalan/scripts/audit_snapshot.py --compare /mnt/extra-addons/simrs_rawat_jalan/.validation/core-ui-before.json --save /mnt/extra-addons/simrs_rawat_jalan/.validation/core-ui-after.json
```

All four named final log files were checked: **zero ERROR, zero WARNING, no Traceback**.
Earlier failed iterations remain in separate log files for transparency; they are
superseded by the accepted run. No manual restart, dependency installation, new
database/project, credential change, or destructive SQL was performed.

## Bugs Found and Fixed

1. Odoo 19 rejected default_period=today. Replaced with supported relative datetime
   domains and added an actual ORM timezone-boundary test.
2. Counting a prefetched One2many could reuse relations cached by another role.
   Replaced counter computation with grouped ORM queries under the current user's
   rules; explicit cross-role regression now passes.
3. Accessibility warnings for icon-only elements were resolved with descriptive
   title attributes. Counter field labels were made unique.
4. The old verifier assumed no doctor mapping and the Phase 1 version. It now
   validates against this redesign's baseline/current manifest, preserving the
   mapping already authorized in Phase 1.5 instead of treating it as a regression.

## Manual Visual UAT Checklist

**Status for every screen below: NOT VISUALLY VERIFIED.** Use the existing UAT
accounts; passwords are not stored in this repository. Open the existing database
at http://localhost:10019 and hard-refresh to load the new CSS. Use one session
per role or log out between role checks. Do not alter existing final clinical data.

| Screen | Steps | Visual acceptance |
|---|---|---|
| Patient Form | Manager/Loket → Master Data → Pasien → existing patient | Name/MRN prominent; active badge; identity/contact groups readable; history counter/button usable |
| Registration List | Manager/Loket → Pelayanan → Registrasi | Essential columns fit, badge colors distinguish state; search/grouping useful |
| Registration Form | Open existing visit; follow examination shortcut as Manager/Doctor | Patient/service blocks aligned, complaint readable, completed visit remains readonly where required |
| Registration Kanban | Switch list to Kanban | Compact cards, two-line complaint, readable patient/date/status, dragging cannot change stage |
| Examination Form | Doctor/Manager → Pemeriksaan → existing completed exam | Patient summary, diagnosis/treatment columns and notes readable; FINAL indicator; clinical fields locked; chatter below |
| Prescription Form | Doctor/Manager → Resep → existing draft, inspect without saving changes | Header/MRN/prescriber clear, medication columns usable; finalize button only for authorized role |
| Final prescription | Inspect an authorized final UAT record when available; do not finalize existing data solely for visual testing | FINAL—TERKUNCI visible, no editable header/line |
| Role UX | Repeat navigation as Loket/Doctor/Farmasi | Menus and buttons match policy; Farmasi sees only final prescriptions |
| Narrow viewport | Repeat summary/forms at tablet/mobile width | No overlapping labels/actions; wrapping readable; medication list scroll usable |

## Remaining UI Limitations

- No browser screenshot/render review or responsive visual sign-off was possible.
- Odoo-native Kanban/client rendering and actual spacing still require the manual
  screen checks above; server view compilation is not proof of client rendering.
- There is only one existing record per core model, so dense-data scanning has not
  been visually tested. No dummy records were permanently added for this purpose.
- No complex dashboard, custom frontend, inline correction of final data, or new
  business process was introduced. Existing Phase 1 security remains authoritative.

---

# Historical Validation

Earlier sections below describe their respective historical versions and snapshots;
current UI/version/test counts and existing mapping are documented above.

# Phase 1 Validation — 26 November 2026 (Asia/Jakarta)

## Final result

**PASS** — existing module upgraded to `19.0.1.1.0` on database
`kelompok3_ega_yasser_farras`. No new database/project, volume deletion, credential
change, or manual container restart. Existing SIMRS and Project records preserved.

Final native regression runner:

```text
27 post-tests
0 failed, 0 error(s) of 27 tests
exit code 0
```

Odoo statistics count setup/teardown separately and show 29 entries; there are
27 actual test methods. Test method `test_09_10_finish_and_sync` covers the two
requested completion/synchronization scenarios.

## Test cases

| Case | Expected | Actual | Result |
|---|---|---|---|
| 1 Loket | Create patient/registration; deny clinical edit/unlink patient | Matched | PASS |
| 2 Doctor A | Read own registration/patient; deny Doctor B read/edit | Matched | PASS |
| 3 Farmasi | Read finalized prescription/lines/patient; deny diagnosis read/write and line write | Matched | PASS |
| 4 Manager | Access all six models across doctors; built-in admin retains Manager | Matched | PASS |
| 5 Register | Draft → registered via action | Matched | PASS |
| 6 Registration bypass | Direct create/write state and boolean context bypass rejected | Matched | PASS |
| 7 Examine | Registered → one examination; registration in_progress; reopen returns same exam | Matched | PASS |
| 8 Diagnosis absent | Finish rejected, both states remain in_progress | Matched | PASS |
| 9 Diagnosis present | Finish accepted | Matched | PASS |
| 10 Synchronization | Examination done and registration done | Matched | PASS |
| 11 Final examination edit | Diagnosis/notes/treatment/date/registration changes rejected, including Manager | Matched | PASS |
| 12 Final examination unlink | Manager unlink rejected | Matched | PASS |
| 13 Empty prescription | Finalization rejected | Matched | PASS |
| 14 Valid prescription | Draft → finalized, repeated finalization rejected | Matched | PASS |
| 15 Final header | Date/reparent edits rejected, including Manager | Matched | PASS |
| 16 Final lines | Create/write/unlink/reparent/one2many clear rejected | Matched | PASS |
| 17 Final prescription unlink | Manager unlink rejected | Matched | PASS |
| 18 Examination bypass | Create from draft, direct done create/write, identity injection rejected | Matched | PASS |
| 19 Prescription bypass | Direct finalized create/write and patient injection rejected | Matched | PASS |
| 20 Safe deletion/cancellation | Safe exam delete resets registration; exam with prescription protected; draft header cascades lines | Matched | PASS |
| 21 Doctor mapping | Duplicate active user rejected; archive/reassign supported; reactivation conflict rejected; no-user valid | Matched | PASS |
| 22 No operational role | Plain internal/SIMRS User lack six-model read; public/portal patient read denied | Matched | PASS |
| 23 Prescription after done | Create/finalize permitted without reopening examination | Matched | PASS |
| 24 Line content | Whitespace name/dosage/instructions and quantity zero rejected | Matched | PASS |
| 25 Mixed roles | Loket+Doctor may have broader read, but cannot mutate another doctor's clinical records | Matched | PASS |
| 26 Menus | Correct leaves for Loket/Doctor/Farmasi/Manager; no leaves for plain/base-only | Matched | PASS |
| 27 Tracking | Stored tracking values for registration state, exam state/diagnosis/treatment, prescription state | Matched | PASS |
| 28 Context defaults | default_state cannot create done/finalized records | Forced safe initial state | PASS |

All mutation fixtures use `TransactionCase` savepoints/rollback. Smoke creates
only temporary fixtures and calls rollback in finally. No fixture users remain.
Standard PostgreSQL sequences can advance despite rollback; no sequence reset.
Native mail creation callbacks are flushed in the audit-trail test to model
separate create/update requests; production request tracking uses normal Odoo behavior.

## Smoke and installed metadata

| Check | Expected | Actual | Result |
|---|---|---|---|
| Patient/doctor/registration/examination/prescription Form | Save valid form | Succeeded | PASS |
| Role-specific view compilation | Valid list/form/search | Succeeded for Manager, Loket, Dokter, Farmasi where relevant | PASS |
| Sequences | RM/RJ/RSP prefixes | Matched | PASS |
| End-to-end smoke | Final prescription; exam and registration done | Matched | PASS |
| Installed views | 15 active XML structures match source | 15/15 | PASS |
| ACL | No base.group_user full CRUD; role ACL | 22 active ACL; no base.group_user ACL | PASS |
| Record rules | Active role rules | 22 | PASS |
| Module | installed, 19.0.1.1.0 | Matched | PASS |
| Python/XML parsing | No syntax error | Passed | PASS |
| Existing doctor user mapping | Not assigned automatically | Empty | PASS |
| Existing prescription lifecycle | Draft, not auto-approved | Draft | PASS |

## Existing data verification

The read-only SQL snapshot is captured before business/security edits and saved as
`.validation/phase1-before.json`. Comparison after upgrade uses exactly the original
column projection, so additive schema columns do not invalidate the comparison.
Hashes include original IDs, clinical fields, references, create/write timestamps,
and other original stored columns. Snapshot output contains no patient values.

| Table | Before | After | Original-column SHA-256 identical |
|---|---:|---:|---|
| simrs_patient | 1 | 1 | Yes |
| simrs_doctor | 1 | 1 | Yes |
| simrs_registration | 1 | 1 | Yes |
| simrs_examination | 1 | 1 | Yes |
| simrs_prescription | 1 | 1 | Yes |
| simrs_prescription_line | 1 | 1 | Yes |

All six models also read successfully through ORM as built-in administrator with
`su=False`. Existing patient→registration→examination→prescription→line links remain
valid. Existing registration/examination remain done; prescription is now draft by
default. Existing doctor is valid without a user mapping. No old record was finalized,
rewritten, reassigned, or deleted by the implementation.

## Existing Project verification

Project `SIMRS Rawat Jalan - Agile Scrum`, ID 7:

| Component | Before | After | Stored fingerprint |
|---|---:|---:|---|
| Project | 1 | 1 | Identical |
| Milestones | 6 | 6 | Identical |
| Main tasks | 10 | 10 | Part of identical task fingerprint |
| Subtasks | 40 | 40 | Part of identical task fingerprint |
| All tasks | 50 | 50 | Identical |
| Dependency relationships | 12 | 12 | Identical |
| Assignee relation rows | 51 | 51 | Identical |
| Timesheets | 4 | 4 | Identical |

Comparison marker: `EXISTING_DATA_AND_PROJECT_UNCHANGED PASS`.
No Project stage, assignee, dependency, allocated hours, or timesheet correction was made.

## Runtime and logs

- Host HTTP: `http://localhost:10019/web/login?db=kelompok3_ega_yasser_farras` → **200**.
- Container HTTP `127.0.0.1:8069` → **200**, login content present.
- Both existing containers remain **Up**; PostgreSQL `pg_isready` accepts connections.
- Compose has no Docker healthcheck; Up + HTTP + PostgreSQL readiness are the
  checks performed, not a claim of a Docker `healthy` status.
- Final accepted upgrade/test log: `/tmp/simrs-phase1-accepted.log`.
- Final Form smoke log: `/tmp/simrs-phase1-smoke-final.log`.
- Final ORM verification log: `/tmp/simrs-phase1-verify-final.log`.
- Clean standalone upgrade log: `/tmp/simrs-phase1-clean-upgrade.log`.
- All four checked final logs: **zero ERROR lines, no Traceback**.
- Historical failed iterations remain in their earlier log files for transparency;
  they are superseded by the final passing run.

## Commands executed

The actual successful operations included:

```powershell
docker exec odoo-19-odoo19-1 python3 -B /mnt/extra-addons/simrs_rawat_jalan/scripts/audit_snapshot.py --save /mnt/extra-addons/simrs_rawat_jalan/.validation/phase1-before.json

docker exec odoo-19-odoo19-1 python3 -B /mnt/extra-addons/simrs_rawat_jalan/scripts/run_odoo.py -c /etc/odoo/odoo.conf -d kelompok3_ega_yasser_farras -u simrs_rawat_jalan --test-enable --test-tags /simrs_rawat_jalan --stop-after-init --no-http --http-port=0 --max-cron-threads=0 --dev= --logfile=/tmp/simrs-phase1-accepted.log

Get-Content -Raw scripts\smoke_test.py | docker exec -i odoo-19-odoo19-1 python3 -B /mnt/extra-addons/simrs_rawat_jalan/scripts/run_odoo.py shell -c /etc/odoo/odoo.conf -d kelompok3_ega_yasser_farras --no-http --max-cron-threads=0 --dev= --logfile=/tmp/simrs-phase1-smoke-final.log

Get-Content -Raw scripts\verify_phase1.py | docker exec -i odoo-19-odoo19-1 python3 -B /mnt/extra-addons/simrs_rawat_jalan/scripts/run_odoo.py shell -c /etc/odoo/odoo.conf -d kelompok3_ega_yasser_farras --no-http --max-cron-threads=0 --dev= --logfile=/tmp/simrs-phase1-verify-final.log

docker exec odoo-19-odoo19-1 python3 -B /mnt/extra-addons/simrs_rawat_jalan/scripts/audit_snapshot.py --compare /mnt/extra-addons/simrs_rawat_jalan/.validation/phase1-before.json --save /mnt/extra-addons/simrs_rawat_jalan/.validation/phase1-after.json

docker ps --format '{{.Names}}|{{.Status}}|{{.Ports}}'
docker exec odoo-19-db-1 pg_isready -U odoo -d kelompok3_ega_yasser_farras
Invoke-WebRequest -UseBasicParsing -Uri 'http://localhost:10019/web/login?db=kelompok3_ega_yasser_farras'
```

Additional read-only source/configuration/log inspection and AST/XML checks were
performed. No `docker restart`, volume removal, migration script rewriting old
records, or credential change was executed.

## Bugs found and fixed during validation

1. Test runner bound to 8069 despite no-http: use `--http-port=0`.
2. Context `default_state` could affect initial states: set safe initial state
   explicitly in create, with dedicated regression coverage.
3. Native test assertion wrapper does not accept exception tuples: use unittest's
   tuple-aware assertion where SQL/Python validation can both reject a conflict.
4. Native tracking discards initial writes on same-transaction new records:
   test request boundaries by flushing creation callbacks before tracked changes.
5. Partial unique index sees buffered archive state during same-transaction
   doctor replacement: flush active/user_id before inserting new doctor.
6. First upgrade skipped administrator membership inside noupdate: link built-in
   administrators in the regular Manager record; assert built-in admin access.
7. Markdown fallback module description produced docutils diagnostics: provide
   an explicit plain manifest description; final accepted runner is clean.
8. Loket saw a create-examination action it could not execute: restrict the button
   to Doctor/Manager while retaining the intended registration workflow for Loket.

## Remaining limitations and manual actions

- Assign operational roles and doctor-user mappings manually; no existing business
  account is reassigned automatically except the built-in administrator role links.
- Change `admin_passwd` manually with owner approval. Passwords/configuration were
  not changed. Use secrets outside version control for future deployment.
- No correction bypass for final clinical records, even Manager. A future amendment
  workflow must preserve the original and capture justification.
- Native chatter is a basic audit trail, not a tamper-proof external ledger.
- No browser UAT, load test, or real two-connection concurrency test was performed.
- No multi-company isolation, pharmacy, inventory, billing, BPJS, PDF, API, or CI/CD
  was added. PostgreSQL/Odoo version and existing deployment configuration remain.

---

# Historical validation (26 October 2026)

The following is retained as historical evidence. Its old ACL, workflow, zero-data,
and version statements describe the pre-Phase-1 state and are superseded above.

# Hasil validasi — 26 Oktober 2026 (Asia/Jakarta)

## Hasil

| Pemeriksaan | Hasil |
|---|---|
| Install pada database existing | Lulus, exit code 0 |
| Upgrade modul yang sama | Lulus, exit code 0 |
| CRUD enam model sebagai internal user tanpa sudo | Lulus |
| Form pasien, dokter, registrasi, resep dengan detail | Lulus melalui `odoo.tests.Form` |
| List/form/search kelima menu | Lulus melalui `get_views` sebagai internal user |
| Menu aplikasi terlihat bagi internal user | Lulus melalui `_visible_menu_ids` |
| Pengguna publik tidak memiliki akses baca enam model | Lulus |
| Rekam medis, registrasi, resep otomatis | Lulus |
| Relasi pasien → registrasi → pemeriksaan → resep → detail | Lulus |
| Draft → Terdaftar → Dalam Pemeriksaan → Selesai | Lulus |
| Pembatalan sebelum pemeriksaan | Lulus |
| Pembukaan ulang pemeriksaan tidak membuat duplikat | Lulus |
| NIK dan kode dokter duplikat | Ditolak sesuai harapan |
| NIK kosong pada beberapa pasien | Diterima |
| NIK invalid / tanggal lahir masa depan | Ditolak sesuai harapan |
| Pemeriksaan sebelum registrasi terdaftar | Ditolak sesuai harapan |
| Penyelesaian pemeriksaan tanpa diagnosis | Ditolak sesuai harapan |
| Jumlah obat nol | Ditolak sesuai harapan |
| Perubahan identitas registrasi setelah pemeriksaan | Ditolak sesuai harapan |
| Penghapusan master/transaksi yang masih direferensikan | Ditolak sesuai harapan |
| Penghapusan transaksi uji sesuai urutan relasi | Lulus |
| Rollback semua data uji | Lulus, tidak ada commit pada skrip |
| Web setelah restart | HTTP 200 pada halaman login database existing |
| Status final Apps | `installed`, application `True`, versi `19.0.1.0.0` |
| Container final | Odoo dan PostgreSQL berstatus Up |
| Data uji tersisa | 0 record pada keenam model; 0 akun uji |
| Log upgrade dan pemeriksaan final | Tidak ditemukan ERROR/Traceback |

Smoke test dijalankan dua kali: setelah install dan setelah upgrade/restart.
Ini merupakan pengujian ORM dan server form/view, bukan pengujian klik visual
browser. Tidak diperlukan kredensial login pengguna existing.

## Keutuhan Project existing

Project `SIMRS Rawat Jalan - Agile Scrum` tetap memiliki ID 7. Daftar ID sebelum
dan sesudah install/upgrade sama: 50 task/subtask, 6 milestone, 4 timesheet.
Semua timestamp perubahan terakhir tetap berasal dari 5 Oktober 2026:

| Model | Latest write_date (UTC) |
|---|---|
| project.project | 2026-10-05 13:24:49.662275 |
| project.task | 2026-10-05 14:59:09.935084 |
| project.milestone | 2026-10-05 13:28:26.730523 |
| account.analytic.line | 2026-10-05 14:59:09.935084 |

Fingerprint awal memakai `read()` seluruh field. Hash Project/task berbeda pada
pembacaan berikutnya karena cakupannya mencakup field runtime, termasuk
`duration_tracking`; hash tersebut tidak digunakan sebagai klaim kesamaan data
tersimpan. Hash milestone dan timesheet awal/akhir sama. Skrip snapshot diperbaiki
untuk membaca hanya field tersimpan. Tidak ada kode modul yang menulis model
Project, task, milestone, ataupun timesheet.

## Error dan perbaikan

- Docker API ditolak oleh sandbox pada inspeksi pertama. Inspeksi dan operasi
  Docker dilanjutkan melalui akses escalated yang disetujui.
- Odoo shell awal mencari PostgreSQL melalui socket lokal karena parameter DB
  disediakan entrypoint, bukan `odoo.conf`. Dibuat `scripts/run_odoo.py` untuk
  mengambil host/user/password dari environment container existing.
- Warning manifest tanpa `author` diperbaiki dengan menambahkan author.
- Constraint negatif pada smoke test sengaja memicu penolakan database/ORM;
  masing-masing diisolasi savepoint. Ini adalah hasil uji yang diharapkan.
- Tidak ada traceback install/upgrade atau startup final. Warning root berasal
  dari konfigurasi container existing (`user: root`), bukan kegagalan modul.

Log instalasi dan upgrade berada dalam container pada `/tmp/simrs-install.log`
dan `/tmp/simrs-upgrade.log`. Log pengujian final: `/tmp/simrs-smoke-final.log`.
Log web existing: `/etc/odoo/odoo-server.log`.

Tidak membuat database/project baru, tidak menghapus volume, tidak menjalankan
`docker compose down -v`, dan tidak mereset data existing.



