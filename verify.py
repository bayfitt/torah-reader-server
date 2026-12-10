#!/usr/bin/env python3
"""Read-only publication checks; reports labels and counts, not passage contents."""
import collections, json, os, pathlib, re, sqlite3, sys
p=pathlib.Path(sys.argv[1])
db=sqlite3.connect(p.resolve().as_uri()+"?mode=ro&immutable=1",uri=True)
allowed={"public domain","cc0","cc0 1.0"}
assert db.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()==[("records",)]
deny=re.compile(r"(?i)([a-z0-9.-]+\.ts\.net|-----BEGIN [A-Z ]*PRIVATE KEY-----|gh[pousr]_[a-z0-9]{25,}|github_pat_[a-z0-9_]{30,}|sk-proj-[a-z0-9_-]{25,})")
local_needles=tuple(v.casefold() for v in os.environ.get("READER_EXCLUDED_MARKERS","").split(",") if v)
counts=collections.Counter()
for kind, raw in db.execute("SELECT kind,document FROM records"):
 assert not deny.search(raw) and not any(x in raw.casefold() for x in local_needles), "Found a private endpoint or credential-shaped value"
 a,d=json.loads(raw);assert not a
 if kind=="texts":
  assert str(d.get("license")).casefold() in allowed
  assert not re.search(r"\b(?:Ben[’']?s\s+(?:English|Vowel|Reader)|draft|private)\b",d.get("versionTitle",""),re.I)
  assert not {"user","email","owner","notes","comments","lastEdit"}.intersection(d)
 elif kind!="index":raise AssertionError(kind)
 counts[kind]+=1
assert counts['texts'] and counts['index']
print(json.dumps(dict(counts)))
