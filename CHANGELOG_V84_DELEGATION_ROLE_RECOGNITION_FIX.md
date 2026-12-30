# Version 84 – Delegation role recognition fix

- Strengthened recognition of existing Chairman and Secretary appointments.
- Matches active Executive Committee records through linked user, account/member email, full name, former name, structured member names, and order-insensitive exact name tokens.
- Canonicalises common position labels while preventing Vice Chairman from being treated as Chairman and Assistant Secretary from being treated as Secretary.
- Dashboard delegation controls continue to use the same canonical EXCO role helper as the delegation endpoint.
- No database schema change or migration is required.
