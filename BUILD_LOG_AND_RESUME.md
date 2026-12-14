# Build log and resume support

## Build log
The updated `build.bat` writes a running log to `build.log` in the project root. The log is appended on each run and records timestamps, steps, command output, errors and completion. Open it with Notepad after a failure.

## Resume behaviour
A checkpoint file named `.build_state` stores the next step to execute. If a build stops, the completed steps are skipped on the next run. The batch file asks whether to:
- `R`: Resume from the last failed/incomplete step.
- `N`: Start the build again from step 1.
- `S`: Open the build log.

The checkpoint is advanced only after a step succeeds. If a command fails, the checkpoint remains on that step. For example, if `migrate` fails, the next run resumes at migration rather than reinstalling dependencies or repeating database setup.

## Steps
1. Create virtual environment.
2. Upgrade pip.
3. Install requirements.
4. Configure/test local database connection.
5. Run Django system check.
6. Generate missing portal migrations.
7. Apply migrations.
8. Verify membership registration schema.
9. Collect static files.

## Important
- Keep `build.log` for troubleshooting; it does not contain the hidden password typed into `setup_database.py`.
- `.build_state` is a local checkpoint and should not be committed to GitHub.
- Do not delete `.build_state` if you want to resume. Choose `N` only when you intentionally want to restart all build steps.
- The build script does not automatically retry a failed step forever. It stops, logs the failure and waits for the user to correct the cause.
