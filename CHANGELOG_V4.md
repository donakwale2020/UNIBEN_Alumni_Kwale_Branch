# Version 4 changes

## Financial reporting and Treasurer reconciliation
- Added bank statement import records and parsed statement lines.
- Added exact reference-and-amount auto-matching and manual amount-checked matching.
- Added reverse-match control with audit trail.
- Added Treasurer/Chairman financial reporting page, date filters, category totals and two-sheet Excel export.
- Added member-only payment receipts with print/save-as-PDF support.

## Secret-ballot elections
- Preserved the old V3 identified ElectionBallot table as a legacy archive.
- Added ElectionParticipation to enforce one vote per member per office.
- Added SecretBallot with random UUID key and no member identifier or timestamp.
- New vote action writes to SecretBallot only and audit records never include candidate choice.
- Added aggregate result display only after election closure.

## Migration note
Back up an existing database, preserve prior migration files, run build.bat locally, inspect and commit generated migrations before deploying. The new tables are created by Django migrations. Existing V3 ballots remain identifiable legacy records.

## Validation
Python source files passed AST/compile checks and the ZIP archive was integrity-tested. Django/MariaDB runtime tests were not executed in this environment because Django dependencies could not be installed here.
