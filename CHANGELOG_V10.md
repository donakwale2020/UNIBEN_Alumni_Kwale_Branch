# Version 10 – E-Voting navigation visibility

- Added E-Voting link to the main navigation and footer.
- Added `/elections/` directory for nominations-open, voting-open, closed and archived elections.
- Added E-Voting quick access to the member dashboard.
- Added staff shortcuts to election and nomination management in Django Admin.
- Added election status, dates and links to details/results.
- Protected vote submission with login_required; active-member eligibility is still required.
- No database schema changes; no migration is required.
