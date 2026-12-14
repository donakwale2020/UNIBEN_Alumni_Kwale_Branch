# Version 28 – Thrift navigation and payment visibility correction

- Rebuilt the main navigation into two clearly separated, wrapping rows: public navigation and account/finance/thrift actions.
- Made “Payments / Upload Receipt” visible to every visitor. The destination retains the existing sign-in and member-access checks.
- Kept Logout visible for every authenticated account, independently of administrator, member, or committee role.
- Made Thrift Member Registration visible to every signed-in user.
- Made Thrift Management, Create Thrift Committee / Committee Login, and Thrift Committee Login visible to system administrators and active Thrift Committee members.
- Kept Administration visible to recognised system administrators.
- Preserved the existing server-side permission checks; navigation visibility does not grant additional backend privileges.
- Improved mobile navigation by stacking links and allowing the menu to scroll instead of clipping links.
