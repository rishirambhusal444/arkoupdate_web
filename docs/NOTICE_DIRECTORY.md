# Notice board and office directory

An empty search shows published notices for the selected area and federal notices. An editor must approve contributor submissions before they appear. Editors can publish their own local notices and eligible imports directly. Federal notices require a senior editor. Original local notices use the area resolved from device location. Official notices follow the issuing office's coverage. A collector scan or preview alone never publishes anything.

Office links appear only after a search. The reader and APK search the same data locally. Browser preferences and Android interests do not trigger a directory listing. The app can search the packaged snapshot without contacting a government site. Opening a link needs internet access.

## Coverage

The starting list covers 753 local governments and district administration offices for all 77 districts. Central, provincial and other agencies are a partial directory. Only confirmed notice listing URLs are marked as notice pages. An unverified link is a directory entry whose current destination still needs checking.

- [Local government directory](https://mofaga.gov.np/local-contact?visible=753)
- [Ministry of Home Affairs directory](https://moha.gov.np/offices)
- [Kathmandu district offices](https://daokathmandu.moha.gov.np/offices)
- [Public agency links](https://nnsw.gov.np/trade/common/usefulLinks)
- [Department of Roads directory](https://www.dor.gov.np/home/page/links)

## Maintenance

The local backend seeds missing office URLs from web/dist/office-links.json into office_links at startup. The public endpoint /office-links.json returns that table. The mobile client refreshes it when connected. Each row has a display name, Nepali name or district alias, level, province, district, HTTPS website URL and type. A type of 1 denotes a notice page, 0 a homepage and -1 a link awaiting verification.

To extend the source list, add government pages to collector/directory/government-offices.json, run python collector/directory/build_links.py from the project root and restart the backend. Rebuild the web and Android packages to refresh offline copies. Existing database rows are preserved, so review obsolete URLs separately before retiring them. Never put private contact data into this public table.
