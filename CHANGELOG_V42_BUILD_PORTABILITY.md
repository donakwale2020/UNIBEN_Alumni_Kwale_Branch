# V42 – Reliable Windows Build and Dependency Installation

- Made pip self-upgrade optional so a transient network interruption does not stop the build.
- Added pip bootstrap verification, longer network timeouts and retry attempts for requirements installation.
- Removed the compiled `mysqlclient` dependency; the project now uses the already-required PyMySQL driver through Django's MySQLdb compatibility shim.
- Kept the existing database setup, migrations, schema checks, administrator setup and application features.
- Added clearer build failure messages and retained resumable build checkpoints.

Note: A working internet connection is still required to download project dependencies on a fresh computer. If installation fails, inspect `build.log` for the specific package and error.
