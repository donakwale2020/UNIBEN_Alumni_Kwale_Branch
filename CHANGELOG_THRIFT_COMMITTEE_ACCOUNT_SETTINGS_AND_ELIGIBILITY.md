# Thrift Committee Account Settings and Login Eligibility

- The Create a Thrift Committee Login dropdown now lists only active association members who also have an approved/active Thrift registration and do not yet have a portal login.
- The server validates the selected member against the same active Thrift registration rule when creating the committee login.
- Active Thrift Committee members now have an Account Settings page linked from the Thrift Management dashboard.
- Committee members can change their own username (with format, length and uniqueness checks) and password (with current-password confirmation, Django password validation and confirmation matching).
- Password changes preserve the current authenticated session. Both changes are recorded in the audit trail.
- No database migration is required.
