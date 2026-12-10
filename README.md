# Read-only Torah library server

A self-hosted Python/SQLite reader with a browser catalog, chapter and daf
navigation, and a small JSON API. No account, MongoDB, Redis, or private
upstream is required. The server reads text from SQLite as needed instead of
loading the collection into RAM. This project is independent of Sefaria.

## Run it

1. Clone this repository. Download `library.sqlite.gz` and `SHA256SUMS` from
   the GitHub release.
2. Verify the download with `sha256sum -c SHA256SUMS`, then run
   `gzip -d -k library.sqlite.gz`.
3. With Python 3.9+ and the standard SQLite module, run
   `python3 server.py library.sqlite`. Open
   [http://127.0.0.1:8080](http://127.0.0.1:8080/) on the same machine.

The listener is loopback-only by default. To use it from other devices, put a
proper HTTPS reverse proxy in front of it, or configure a private network.
Do not expose the Python development listener directly to the public internet.

## API and data

- `GET /api/status` returns the snapshot size and read-only status.
- `GET /api/catalog` lists titles in the export.
- `GET /api/v3/texts/Genesis%201?version=hebrew` reads an available edition.
- Repeat `version` to request more than one edition. Use
  `language|edition title` for an exact edition.

The release database is a separate export, not a copy of any live deployment.
It contains only texts explicitly tagged **Public Domain** or **CC0** in the
source data. It preserves edition names, language, license labels, and clean
source URLs where supplied. Unlisted, restricted, and ambiguously licensed
editions are omitted; this is not the entire website. See
[Sefaria’s edition-level copyright and data-use guidance](https://developers.sefaria.org/docs/usage-of-our-name-and-logo).
No accounts, configuration, private draft tables, comments, or credentials
are distributed. `export.py` produces the same allowlisted database schema
from a compatible SQLite dump of the Sefaria corpus.

The separate Android APK is pinned to a particular catalog and proof format.
This public export is intended for the browser and JSON API, and **is not a
drop-in backend for that signed APK**.
