# Pre-deployment testing checklist

Run `build.bat`, create a superuser and test on a staging database before production.

- Confirm migrations create the portal tables on a new MariaDB database.
- Add a Meeting and upload its minutes with a dedication; keep it unpublished and confirm it is not visible. Publish it and confirm the public Downloads & Minutes page offers the correct file.
- Confirm Secretary/records-officer permission permits upload and an ordinary member cannot access the upload endpoint.
- Add attendance for a member and meeting; attempt a duplicate and confirm the unique constraint rejects it.
- Submit a welfare request as an active member and confirm only authorised welfare staff can access it.
- Publish a career opportunity and an alumni award and verify public display.
- Configure a test election with approved candidates; verify one ballot per office per member and ensure closed elections reject votes.
- Confirm the membership card QR opens the public active-membership verification page.
- Inspect Audit Trail after administrative create/edit/delete, EXCO archive, welfare submission and voting.
- Test payment flows in Paystack test mode only. Do not accept live funds until webhook verification, idempotency and reconciliation are completed.
- Test backups and restore, persistent media storage, permissions and privacy settings.


## Financial statements and reconciliation
- [ ] Treasurer and Chairman permissions can access financial reports; ordinary members cannot.
- [ ] Date filters include/exclude payments correctly; totals agree with the underlying successful/manual payments.
- [ ] Excel export opens and contains correct headings, categories, member names, references and totals.
- [ ] Member A cannot view Member B's receipt URL; only own successful/manual receipts are accessible.
- [ ] CSV upload accepts Date/Credit with optional Description/Reference/Debit and reports invalid rows without partial imports.
- [ ] Exact reference + amount matches reconcile automatically.
- [ ] A manual match rejects amount mismatches and prevents a payment being matched twice.
- [ ] Reconciliation actions are present in Audit Trail.

## Secret-ballot elections
- [ ] Only active members can vote and only during the configured voting window.
- [ ] An unapproved nomination or nomination from another election/office cannot be voted for.
- [ ] A member can vote only once per office; repeat attempts are rejected by the database constraint.
- [ ] New SecretBallot records contain no voter/member foreign key or voter identifier.
- [ ] ElectionParticipation records turnout but cannot be joined to a SecretBallot by a stored relation or ballot token.
- [ ] Legacy ElectionBallot records are retained as restricted, identified historical records and never labelled secret.
- [ ] Audit descriptions never include the candidate choice.
- [ ] Election administrators can count results without access to voter-choice mapping.
- [ ] Existing Version 3 identified ballots are preserved as legacy records; they are not described as anonymous.


## Version 5 membership registration and approvals
- [ ] Confirm Surname and First Name are required; Other Name optional.
- [ ] Confirm Phone Number is required and Email Address may be blank.
- [ ] Confirm State dropdown contains all 36 states and FCT.
- [ ] Confirm LGA options change when State changes and invalid state/LGA combinations are rejected.
- [ ] Confirm Certificate choices and conditional Others textbox.
- [ ] Confirm passport upload, mobile capture and desktop webcam capture.
- [ ] Confirm passport files over 5 MB are rejected.
- [ ] Confirm application starts as PENDING and does not receive active membership number.
- [ ] Confirm Secretary can approve one application and a batch.
- [ ] Confirm Chairman cannot approve until Secretary approval is recorded.
- [ ] Confirm Chairman can approve one application and a batch after Secretary approval.
- [ ] Confirm member becomes ACTIVE only after both approvals.
- [ ] Confirm approval names and timestamps are retained.
- [ ] Confirm users outside Secretary/Chairman groups cannot run their approval actions.
- [ ] Confirm birthday reminders require opt-in and show day/month only.
- [ ] Back up and test the upgrade against a copy of the V4 MariaDB database.
