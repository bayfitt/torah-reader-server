#!/usr/bin/env python3
"""Generate a standalone, public-domain-only replica from a read-only Sefaria snapshot."""
import gzip, json, os, re, sqlite3, sys
from collections import Counter
from pathlib import Path
ALLOW={"public domain","cc0","cc0 1.0"}
# Resolve labels conservatively; anything else needs a separate rights pass.
INDEX={"title","categories","schema","titleVariants","collective_title","dependence","base_text_titles","heTitle"}
NODE={"key","titles","nodes","default","nodeType","addressTypes","sectionNames","depth","lengths","length","title","heTitle"}
TEXT={"title","versionTitle","language","actualLanguage","license","versionSource","chapter"}
PRIVATE=re.compile(r"\b(?:Ben[’']?s\s+(?:English|Vowel|Reader)|draft|private)\b",re.I)
def compact(x):
 return json.dumps(x,ensure_ascii=False,separators=(",",":"))
def schema(node):
 if not isinstance(node,dict): return {}
 out={k:v for k,v in node.items() if k in NODE}
 if "nodes" in out: out["nodes"]=[schema(n) for n in out["nodes"]]
 if "titles" in out: out["titles"]=[{k:t[k] for k in ("lang","text","primary") if k in t} for t in out["titles"] if isinstance(t,dict)]
 return out
def index(doc):
 out={k:v for k,v in doc.items() if k in INDEX}
 out["schema"]=schema(out.get("schema"))
 return out
if len(sys.argv)!=3: raise SystemExit("Usage: python3 export.py INPUT.sqlite OUTPUT.sqlite")
src,dst=map(Path,sys.argv[1:]); assert src.is_file() and not dst.exists()
origin=sqlite3.connect(src.resolve().as_uri()+"?mode=ro&immutable=1",uri=True)
db=sqlite3.connect(dst); db.execute("PRAGMA journal_mode=OFF")
db.executescript("CREATE TABLE records(kind TEXT NOT NULL,title TEXT NOT NULL,document TEXT NOT NULL); CREATE INDEX kind_title ON records(kind,title);")
counts=Counter(); titles=set(); indexed=set(); pending=[]
for title, payload in origin.execute("SELECT title,document FROM records WHERE kind='texts' AND title IS NOT NULL"):
 # Skip private additions regardless of their metadata. Only explicitly marked public-domain/CC0 source texts are copied.
 d=json.loads(payload)[1]; label=str(d.get("license") or "").strip().casefold()
 if label not in ALLOW or PRIVATE.search(d.get("versionTitle") or ""):
  counts["excluded_editions"]+=1; continue
 source=d.get("versionSource")
 # Drop source URIs with authentication, query strings, local hosts, or nonpublic protocol.
 if source:
  from urllib.parse import urlsplit
  try:
   u=urlsplit(source)
   if u.scheme not in ("http","https") or u.username or u.password or u.query or u.fragment or not u.hostname or u.hostname.endswith((".local",".ts.net")) or "." not in u.hostname:
    d.pop("versionSource",None)
  except ValueError: d.pop("versionSource",None)
 if not isinstance(d.get("chapter"),(dict,list)):
  counts["excluded_editions"]+=1;continue
 out={k:v for k,v in d.items() if k in TEXT}
 pending.append(("texts",title,compact([{},out])));titles.add(title);counts["included_editions"]+=1
 if len(pending)>=32:
  db.executemany("INSERT INTO records VALUES (?,?,?)",pending);pending.clear()
db.executemany("INSERT INTO records VALUES (?,?,?)",pending)
for title,payload in origin.execute("SELECT title,document FROM records WHERE kind='index' AND title IS NOT NULL"):
 if title not in titles or title in indexed:continue
 obj=index(json.loads(payload)[1]);db.execute("INSERT INTO records VALUES ('index',?,?)",(title,compact([{},obj])));indexed.add(title)
db.execute("DELETE FROM records WHERE kind='texts' AND title NOT IN (SELECT title FROM records WHERE kind='index')")
db.commit(); counts["included_editions"]=db.execute("SELECT count(*) FROM records WHERE kind='texts'").fetchone()[0]; counts["included_works"]=len(indexed)
assert db.execute("PRAGMA integrity_check").fetchone()[0]=="ok"
assert counts["included_editions"]>0
print(json.dumps(dict(counts),indent=2),flush=True)
