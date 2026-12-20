# Arko Update web reader and newsroom

Version 0.5.2 includes the bilingual news reader, FastAPI backend, editorial control room and public office directory. The Android source is maintained separately.

## Run locally on Windows

Use Python 3.14 x64 and start in the repository root.

    cd backend
    python -m venv .venv
    .\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
    cd ..

Run **Open-Arko-Test.cmd** for [disposable test accounts](http://127.0.0.1:8035/#login). This isolated lab shows simulated codes locally and resets when stopped. Never enter real credentials or upload personal documents there.

For your own local database, create the first administrator once from within **backend/**. Replace the example email with your own.

    .\.venv\Scripts\python.exe -m news_api.bootstrap_admin owner@example.com

Return to the repository root and run **Open-Arko-Reader.cmd**. Open [the reader](http://localhost:8031/) or [Control Room](http://localhost:8031/control/). Configure a mail sender with **Setup-Arko-Email.cmd** for registration and recovery codes. See [Google sign-in](docs/GOOGLE_SIGNIN.md) for optional Google authentication.

## Tests and packages

Run these commands from the repository root after installing the development dependencies. Browser tests use Chrome.

    cd backend
    .\.venv\Scripts\python.exe -m pytest -q tests
    cd ..
    backend\.venv\Scripts\python.exe web\export-reader.py
    backend\.venv\Scripts\python.exe web\test-guest.py
    backend\.venv\Scripts\python.exe web\export-newsroom.py

The static reader supports guest browsing. Accounts and approvals require the backend. Read [Notice board and directory](docs/NOTICE_DIRECTORY.md) for coverage and updates. The desktop JSON export feeds the moderated newsroom. The standalone PHP demonstration uses a separate database and import key. Keep that demonstration local if you need role-based access.

## Notice imports
Run Open-Arko-Collector.cmd after installing collector/requirements.txt into the backend environment. Select all enabled sources, municipalities or federal offices. Four sources currently support automated extraction. The office directory also includes links without automated extraction.

Export JSON, then open Open-Arko-Import.cmd and sign in. Verified editors, senior editors and super admins can preview and submit the combined seven-day export under Import notices. A different editor must review each submission in Notice desk. Only senior editors can approve federal notices. Keep collector/php/sources.json with the server to validate sources. The published board hides expired imports, while moderation records remain stored.

## Data

Use a private location for databases, account documents and keys. This repository excludes local databases, sessions, credentials and uploaded files. Keep the test server loopback-only. Review authentication, HTTPS, storage, backups and access controls before deployment.
