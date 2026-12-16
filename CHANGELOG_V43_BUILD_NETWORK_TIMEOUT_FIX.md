# V43 – Fix slow-network dependency installation on Windows

- Increased pip's socket timeout to 300 seconds by default and up to 900 seconds on the final retry.
- Increased pip retry and interrupted-download resume attempts.
- Added three staged dependency-install attempts with a short pause between attempts.
- Removed the unnecessary pip self-upgrade download; the Python-bundled pip is used instead.
- Kept the existing database setup, migrations, schema checks, administrator setup and application features unchanged.
- The build remains resumable at the dependency-installation step.

A fresh installation still requires internet access to download packages. If all retries fail, check the named package and network connection in `build.log`; the project source and database are not changed by a failed package download.
