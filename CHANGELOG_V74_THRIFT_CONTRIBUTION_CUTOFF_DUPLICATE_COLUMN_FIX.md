# V74 – Thrift contribution cut-off duplicate-column migration fix

## Problem
The local build stopped with MariaDB error 1060 because
`portal_thriftsettings.contribution_change_cutoff_month` already existed in the
database while Django was applying the migration that introduced the field.

## Fix
Added `portal/migrations/0003_thrift_contribution_change_cutoff.py`.
The migration checks the physical `portal_thriftsettings` table before adding
the column. If the column already exists, it skips only the duplicate database
operation while still updating Django's migration state. If it is absent, the
migration adds it normally.

## Data safety
No table is dropped, truncated, recreated, or reset. Existing thrift settings,
member records, contributions, payments, loans, and other data are preserved.

## Build
Run `build.bat` again and choose **RESUME** when prompted. The migration is
safe whether the column is already present or still needs to be created.
