"""Distribute the local reader, newsroom and tests without runtime accounts or secrets."""
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

root = Path(__file__).resolve().parents[1]
target = root / "outputs" / "Arko-Newsroom-Local.zip"
files = [
    "docs/NOTICE_DIRECTORY.md", "collector/directory/build_links.py", "collector/directory/municipalities.json", "collector/directory/government-offices.json",
    "Open-Arko-Test.cmd", "Connect-Arko-Phone.cmd", "backend/test_portal.py", "backend/test_portal.js",
    "Setup-Arko-Google.cmd", "backend/news_api/google_signin.py", "backend/tests/test_google.py", "Setup-Arko-Email.cmd", "backend/news_api/email_codes.py", "backend/tests/test_email_codes.py", "backend/tests/conftest.py", "Open-Arko-Reader.cmd", "backend/tests/test_reader_accounts.py", "backend/tests/test_role_login.py", "backend/tests/test_editor_documents.py", "open-control-room.cmd", "start-backend.cmd", "README.md", "docs/READER_PREVIEW.md", "docs/GOOGLE_SIGNIN.md",
    "backend/open_control.py", "backend/requirements.txt", "backend/requirements-dev.txt",
    "backend/requirements.lock", "backend/tests/test_workflow.py",
    "backend/control/control.css", "backend/control/control.js", "backend/control/posters.js", "backend/control/index.html",
    "backend/news_api/__init__.py", "backend/news_api/main.py", "backend/news_api/editor_documents.py", "backend/news_api/seed.py",
    "backend/news_api/bootstrap_admin.py", "backend/news_api/notices.py", "backend/news_api/source_check.py", "backend/news_api/notice_watch.py", "backend/control/watch.js",
    "backend/news_api/read_document.py", "backend/tessdata/LICENSE",
    "backend/tessdata/nep.traineddata", "backend/tessdata/eng.traineddata",
]
setup = r"""Arko Update 0.5.1 — local web reader and newsroom

This archive contains source files for a fresh local installation. No database,
passwords, virtual environment or private account data are included.

For a new Windows installation, extract to an empty folder with 64-bit Python 3.14
installed. From that folder, open PowerShell and run

cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m news_api.seed
cd ..

Open-Arko-Test.cmd starts a separate lab at http://127.0.0.1:8035/#login.
Choose Reader, Editor or Super Admin and press Sign in. For test recovery, use
testadmin@example.test. The test code appears in the verification dialog.
The lab uses temporary accounts and deletes them on exit. Only use dummy data.
For Android, connect a trusted phone by USB and run Connect-Arko-Phone.cmd.
Account links open the browser. Native bookmarks stay on the device.
Local links require the laptop server and USB connection on the phone.

For Google sign-in, run Setup-Arko-Google.cmd with a Google Web client ID and open
http://localhost:8031. See docs/GOOGLE_SIGNIN.md.
Before accepting registrations, run Setup-Arko-Email.cmd on Windows with a dedicated
Gmail sender and app password. The sending credential is stored for this Windows user.
Double-click Open-Arko-Reader.cmd to open http://localhost:8031/ and choose
Profile for a shared reader and staff sign-in. Super Admin controls roles and
registration from the control room. New readers need a unique username and Gmail.
Choose Profile > Go to Control Room > Apply for a role. All role applications require
address, citizenship document (JPG, PNG or PDF up to 5 MB), purpose and agreement acceptance.
Admin and Super Admin can open Control Room > Role agreements. Choose the role,
edit the English and Nepali text, preview it and save the new version.
Both role applications and community notices record account, terms, language, version and time.
The separate community notice terms are set in backend/news_api/main.py.
Have local counsel review these draft terms before launch. A checkbox records consent.
Keep the private-accounts key outside the web root and protect it separately. Reading preferences remain in the current browser.

Editors and admins can use Poster editor to create a private PNG and save the editable
layout for each story and format. It does not replace public social previews.
For staff access, double-click open-control-room.cmd and use the super_admin entry in
backend\.data\demo-accounts.json. These accounts are for local testing only.
Keep that file private. For your own first admin on a clean database, replace
the seed step with .\.venv\Scripts\python.exe -m news_api.bootstrap_admin followed
by your email. Do not do both.

For website alerts, sign in with a verified editorial account. Open Notice
inbox and choose Check all websites. The first successful scan of each site
records a baseline. Expand an office to see existing links or search by name.
An editor can turn on Check every 30 minutes. This setting survives restarts.
Leave the local server running. One local server process is supported.
The inbox checks for new results every minute while signed in. Enable browser
alerts separately if desired. Read status and alert permission are local to
this browser. Prepare draft copies the URL and title for independent review.
Only public links on the selected index or highlights are tracked. A file
changed at the same URL will not generate a new alert.

In Notice desk, select District Administration Office, Arghakhanchi or
Kathmandu Metropolitan City. Click Check for unlisted notices. The optional
30-minute refresh runs while this desk remains open, subject to browser
timer throttling. Reopening the desk resets it. Older links may appear.
Arghakhanchi supports single same-site scans via Read scan. Kathmandu
provides links and titles only. Check that the office and topic match.
Source dates can be in BS. Verify dates, hours and text before submission.
The server caches results for 15 minutes. Nothing publishes automatically.

Registered readers can open Notice Board > Submit a notice. The community form
uses the district selected in Settings. An independent editor reviews the topic,
body and optional public file (PDF, PNG or JPG up to 5 MB) in Notice desk.
For official imports, sign in as a verified contributor or editor. Open Notice desk,
select the appropriate office, level and topic, and open its official page.
Copy the link to the individual notice on that same host. Paste the public
text or select a PDF (up to 6 pages), PNG or JPG under 5 MB. Extract text,
correct OCR errors, remove private information, and verify the dates in AD.
Submit and sign in as a different editor to check the original and publish.
Federal notices need a senior editor. Refresh the local reader to see updates.

The Android debug build connects via emulator or adb reverse tcp:8000 tcp:8000
on a USB device. The private static web preview is a separate snapshot.
OCR data from github.com/tesseract-ocr/tessdata_fast is bundled under its
Apache 2.0 license in backend/tessdata. No external AI key is used.

See docs\READER_PREVIEW.md for the workflow. The Android app and standalone
offline reader are distributed separately.
"""
with ZipFile(target, "w", compression=ZIP_DEFLATED) as archive:
    archive.writestr("START-HERE.txt", setup)
    for file in files:
        archive.write(root / file, file)
    with ZipFile(root / "outputs" / "Arko-Web-Portal.zip") as reader:
        for name in reader.namelist():
            if name.startswith(("/", ".")) or ".." in name or "\\" in name:
                raise ValueError(name)
            archive.writestr("web/dist/" + name, reader.read(name))
with ZipFile(target) as archive:
    assert archive.testzip() is None
    print(f"{target.name} contains {len(archive.namelist())} files")

