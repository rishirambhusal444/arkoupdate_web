# Arko daily collector

The packaged PHP site is a separate reader with a seven-day official link board. The existing Python newsroom remains separate. The APK is unchanged.

## Windows
Use Python 3.11+ and run these from the extracted folder.

    python -m venv .venv
    .\.venv\Scripts\python.exe -m pip install -r requirements.txt
    .\.venv\Scripts\python.exe collect.py

Inspect state/preview.json. It contains this scan's eligible links, not the upload history. The collector visits one public listing per registered source, reads BS dates in dated rows, converts to Gregorian dates and uses Kathmandu calendar days. It ignores missing dates, future dates and anything older than six days before today. It can miss items pushed off the first page between runs. Sources with no readable dates produce a warning. Location is office coverage, not an inferred location for each story. Topics are keyword suggestions with a directory fallback.

## Hosting
Deploy php/ with only php/public/ exposed as the document root. Keep sources.json one level above that root. Use PHP 8.2+ with PDO MySQL, HTTPS, and pass Authorization through to PHP. Set these server environment variables privately.

- ARKO_DSN e.g. mysql:host=localhost;dbname=arko;charset=utf8mb4
- ARKO_USER and ARKO_PASSWORD for the MySQL account with CREATE, INSERT, SELECT, UPDATE and DELETE for the app database
- ARKO_TOKEN generated using python -c "import secrets;print(secrets.token_hex(32))"

Without a DSN PHP uses PDO SQLite outside the document root for local testing. Use php -S 127.0.0.1:8170 -t php/public with the extensions enabled. Set the same token on both ends. Never put tokens or passwords in public files.

On Windows set user environment variables ARKO_TOKEN and ARKO_ENDPOINT (the full HTTPS address ending in /notices.php, or http://127.0.0.1:8170/notices.php for local testing). Restart the shell. Do not copy MySQL credentials to the collector.

    .\.venv\Scripts\python.exe collect.py --send
    .\.venv\Scripts\python.exe collect.py --retry-only --send

The endpoint is specific to the PHP board. Successfully acknowledged records retain only an identifier and date locally. Failed batches stay queued until retried or expired. Local state is separate for each endpoint. Keep the state directory private. Each original URL, ignoring a trailing slash, is unique within the active period. Corrections at the same URL are skipped. If an entry is invalid, the whole batch is rejected. Monitor exit codes and review failed sources. No OCR or document download is involved.

After verifying the live website, install-daily.ps1 -Python .\.venv\Scripts\python.exe registers a Windows task at 6 AM computer time under your signed-in account. Enable it only after verifying the environment variables. The server removes expired rows on requests. For cleanup even with no visitors run php /absolute/path/to/public/notices.php daily using the same server environment.

For a local integration test after collection run python test_pipeline.py PATH_TO_PHP PATH_TO_EXTENSION_DIR state/preview.json using PHP with loadable pdo_sqlite, a free loopback port 8171 and at least one eligible preview row. The test uses a temporary database.


## Local Windows board without hosting
Use the PHP 8.4 Windows binary with its ext/pdo_sqlite module. Set the ARKO_PHP user environment variable to the absolute php.exe path if it is outside the project's .cache/php directory. Run these commands inside the extracted folder after installing requirements.

    .\.venv\Scripts\python.exe local.py
    .\.venv\Scripts\python.exe local.py --open

This mode writes directly to the local PHP receiver using a pipe. It does not need a persistent upload token or an open browser. The web server listens only on 127.0.0.1:8170. The job writes state/last-run.log and state/preview.json. The board uses state/board.sqlite on new installations and reuses .cache/board10.sqlite if present in the original workspace. Keep the queue and database together when backing up.

For local scheduling use install-local.ps1 -Python .\.venv\Scripts\pythonw.exe on Windows systems that allow PowerShell scripts. Alternatively use Task Scheduler to run pythonw.exe with -B and the full quoted path to local.py daily under your account. Do not install both schedules for the same destination. Disable or remove the Arko local notice board task in Task Scheduler to stop it.

## Export and synchronization
The scheduled local.py job writes state/notices.json from the entire active local board after each successful import, even if a website is temporarily unavailable. The file contains the last seven Kathmandu calendar days. It is distinct from preview.json, which contains only rows visible during the latest collection. The desktop JSON folder button opens this directory.

Use one of these deployment options.

1. Read-only PHP site. Extract Arko-PHP-JSON.zip. Keep sources.json and notices.json directly above the public document root. Serve only public/ on PHP 8.2 or newer. No database extension or Python is needed. Replace notices.json with a fresh exported file using a temporary upload followed by rename. The website filters expired links at request time. This mode rejects API updates.
2. Automatic database-backed site. Use the php folder in Arko-Notice-Collector.zip. Do not install notices.json beside sources.json on this server. Set the HTTPS endpoint, token and database settings described above. The local scheduled job also sends new rows from its snapshot to that endpoint, independently tracking receipts for each destination. No second scheduled task is needed. Python runs only on the collector PC. Without a configured endpoint the job stays local.

Run benchmark.py to time serial and parallel downloads plus parsing of registered sites. This diagnostic makes two live passes, without publishing or retrying. It is independent of the daily task and includes paused sites. The daily collector respects paused sites, retries temporary failures, and uses at most four workers. If multiple configured sources share a host, checks run sequentially.
