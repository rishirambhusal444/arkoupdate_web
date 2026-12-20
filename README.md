# Arko Update web reader and newsroom

Version 0.5.1 includes the bilingual news reader, FastAPI backend, editorial control room and public office directory. The Android source is maintained separately.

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

The static reader supports guest browsing. Accounts and approvals require the backend. Read [Notice board and directory](docs/NOTICE_DIRECTORY.md) for coverage and updates. The optional desktop collector and PHP export are separate from the moderated newsroom.

## Data

Use a private location for databases, account documents and keys. This repository excludes local databases, sessions, credentials and uploaded files. Keep the test server loopback-only. Review authentication, HTTPS, storage, backups and access controls before deployment.
