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

## Control Room

Contributors and reporters use **New story** or **Notice desk** and **Send for review**. An editor must approve these submissions. Editors can use **Publish now** for their own local news and **Publish notice** for their local or non-federal notices. Only senior editors can publish wider news coverage or federal notices.

For original local reporting choose **Use current location** at the event. Location access requires HTTPS or localhost. The server looks up the area using [offline boundaries](backend/news_api/data/README.md). Local news shows coordinates rounded to three decimals. Local notices show only the area. You can save a private story draft without location. Official notices use the location of the selected issuing office.

Editors open **News review queue** or **Notice review queue**. Select another person's submission, verify the source and scroll to **Review decision**. News decisions require a note of at least five characters. **Approve and publish** makes the item public immediately. Use **Return for changes** or **Decline** to send feedback to the author. Authors can revise returned stories in **My stories**.

A direct publication is recorded under the author's account. Review decisions are reserved for other people's submissions. Administrators manage accounts separately. Super Admins review role applications and maintain agreements.

## Notice imports
Run Open-Arko-Collector.cmd after installing collector/requirements.txt into the backend environment. Select all enabled sources, municipalities or federal offices. Four sources currently support automated extraction. The office directory also includes links without automated extraction.

Export JSON, then open Open-Arko-Import.cmd and sign in. Verified editors and senior editors can preview the seven-day export under **Import notices**. Confirm to publish eligible items. For ordinary editors, federal notices go to the **Notice review queue** for senior review. Duplicates and expired imports are skipped. Keep collector/php/sources.json with the server to validate sources. The published board hides expired imports, while moderation records remain stored.

## Data

Use a private location for databases, account documents and keys. This repository excludes local databases, sessions, credentials and uploaded files. Keep the test server loopback-only. Review authentication, HTTPS, storage, backups and access controls before deployment.
