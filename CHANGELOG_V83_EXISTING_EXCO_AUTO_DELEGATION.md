# Version 83 – Automatic delegation controls for existing officers

- Dashboard officer-role detection recognises active Executive records linked by the signed-in user, registered email, or legacy member email.
- Existing Chairman and Secretary appointments automatically expose their respective delegation button.
- No need to revisit Assign Roles or recreate an existing Executive appointment.
- The delegation endpoint uses the same role-detection helper, keeping button visibility and server-side authorisation consistent.
- No database schema migration is required.
