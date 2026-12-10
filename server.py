#!/usr/bin/env python3
"""A lightweight, read-only Torah library HTTP server. Defaults to loopback."""
import argparse, html, json, re
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, quote, urlsplit
from corpus_service import Corpus

def json_bytes(o):return json.dumps(o,ensure_ascii=False,separators=(",",":")).encode()
def page(title,body):
 esc=html.escape
 return (f'<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>{esc(title)}</title>'
 '<style>body{font:18px system-ui;max-width:55em;margin:2em auto;padding:1em}p{margin:.65em 0}a{color:#3e488f}</style>'
 f'<h1>{esc(title)}</h1>{body}</html>').encode()
def render(value):
 if isinstance(value,list):return "".join(render(v) for v in value)
 if isinstance(value,str):return "<p dir=auto>"+html.escape(value)+"</p>"
 return ""
def handler(corpus):
 names=sorted(set(corpus.names.values()))
 class Handler(BaseHTTPRequestHandler):
  def send(self,code,body,kind):
   self.send_response(code);self.send_header("Content-Type",kind);self.send_header("Content-Length",str(len(body)))
   self.send_header("X-Content-Type-Options","nosniff")
   self.send_header("Content-Security-Policy","default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; frame-ancestors 'none'")
   self.end_headers()
   if self.command=="GET":
    try:self.wfile.write(body)
    except (BrokenPipeError,ConnectionResetError):pass
  def do_HEAD(self):self.do_GET()
  def do_GET(self):
   p=urlsplit(self.path);q=parse_qs(p.query)
   j="application/json; charset=utf-8";h="text/html; charset=utf-8"
   try:
    if p.path=="/api/status":return self.send(200,json_bytes({"read_only":True,"works":len(names)}),j)
    if p.path=="/api/catalog":return self.send(200,json_bytes({"titles":names}),j)
    if p.path.startswith("/api/v3/texts/"):
     return self.send(200,json_bytes(corpus.text(p.path[len("/api/v3/texts/"):],q.get("version"))),j)
    if p.path in ("/","/texts"):
     term=q.get("q",[""])[0][:160].casefold(); filtered=[t for t in names if term in t.casefold()]
     try:n=max(1,int(q.get("page",["1"])[0]))
     except ValueError:n=1
     rows=''.join(f'<li><a href="/read/{quote(t,safe="")}">{html.escape(t)}</a></li>' for t in filtered[(n-1)*100:n*100])
     more=f'<a href="/?q={quote(term,safe="")}&amp;page={n+1}">Next page</a>' if len(filtered)>n*100 else ""
     prev=f'<a href="/?q={quote(term,safe="")}&amp;page={n-1}">Previous page</a> ' if n>1 else ""
     return self.send(200,page("Read-only Torah library",'<form><label>Find a title <input name="q"></label><button>Search</button></form><ul>'+rows+"</ul>"+prev+more),h)
    if p.path.startswith("/read/"):
     result=corpus.text(p.path[len("/read/"):],q.get("version"))
     nav='<a href="/">Library</a> '
     for label,key in (("Previous","prev"),("Next","next")):
      if result.get(key):nav+=f'<a href="/read/{quote(result[key],safe="")}">{label}</a> '
     versions="".join("<h2>"+html.escape(v["versionTitle"])+"</h2>"+render(v["text"]) for v in result["versions"])
     return self.send(200,page(result["ref"],nav+versions+nav),h)
   except (LookupError,ValueError,IndexError):pass
   return self.send(404,json_bytes({"error":"Not in the published snapshot"}),j)
 return Handler
if __name__=="__main__":
 p=argparse.ArgumentParser(description=__doc__);p.add_argument("database");p.add_argument("--bind",default="127.0.0.1");p.add_argument("--port",type=int,default=8080)
 a=p.parse_args()
 with HTTPServer((a.bind,a.port),handler(Corpus(a.database))) as srv:srv.serve_forever()
