# Thrift Committee Appointment Source Correction

## Business rule
Thrift Committee appointments must be selected from active, approved `ThriftMember` registrations. The wider Association `Member` register is not an eligible source for committee appointment.

## Changes
- Added `ThriftCommitteeMember.thrift_member` relationship.
- Appointment form now lists only active Thrift registrations.
- Login creation lists only active committee appointments linked to active Thrift registrations and without a committee login.
- Creating committee credentials creates a separate committee user and does not overwrite the existing Association member or Thrift registration login.
- Existing appointments linked to Association members are migrated to matching active Thrift registrations where a match exists.
- Updated tests for appointment eligibility and login dropdown filtering.

## Migration
Run `python manage.py migrate` to apply `0006_thriftcommittee_uses_thriftmember.py`.

## Validation
Python syntax compilation passed. Django runtime checks/tests could not be executed in the build environment because Django is not installed.
