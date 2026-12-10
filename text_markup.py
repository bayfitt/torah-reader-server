"""Preserve reader typography and refs without permitting executable text markup."""
from html import escape
from html.parser import HTMLParser
from urllib.parse import urlsplit
import re
TAGS={'a','abbr','b','bdi','bdo','blockquote','br','cite','code','div','em','hr','i','li','ol','p','q','s','small','span','strong','sub','sup','table','tbody','td','th','thead','tr','u','ul'}
VOID={'br','hr'}
DROP={'script','style','iframe','object','embed','template','svg','math'}
ATTR={'class','dir','lang','title','colspan','rowspan','data-ref','data-order','data-label','data-commentator','data-overlay','data-value','data-slug','data-entity'}
class Clean(HTMLParser):
 def __init__(self):super().__init__();self.out=[];self.open=[];self.hidden=[]
 def handle_starttag(self,name,attrs):
  if name in DROP:self.hidden.append(name);return
  if self.hidden or name not in TAGS:return
  keep=[]
  for k,v in attrs:
   if v is None or len(v)>1000 or any(ord(ch)<32 for ch in v):continue
   if k=='href' and name=='a':
    raw=v.strip()
    if raw.startswith(('/', '#')) and not raw.startswith('//') and '\\' not in raw:keep.append(('href',raw))
   if k in ATTR:keep.append((k,v))
  if name=='a' and any(k=='href' for k,v in keep):keep.append(('rel','noopener noreferrer'))
  self.out.append('<'+name+''.join(' '+k+'="'+escape(v,quote=True)+'"' for k,v in keep)+'>')
  if name not in VOID:self.open.append(name)
 def handle_endtag(self,name):
  if self.hidden:
   if name==self.hidden[-1]:self.hidden.pop()
   return
  if name in self.open:
   while self.open:
    tag=self.open.pop();self.out.append('</'+tag+'>')
    if tag==name:break
 def handle_data(self,s):
  if not self.hidden:self.out.append(escape(s,quote=False))
 def finish(self):
  self.close()
  return ''.join(self.out+['</'+x+'>' for x in reversed(self.open)])
def clean(x):
 if isinstance(x,list):return [clean(a) for a in x]
 if not isinstance(x,str):return x
 if not re.search(r'[<&]',x):return x
 p=Clean();p.feed(x);return p.finish()
if __name__=='__main__':
 assert clean('<i data-ref="Genesis 1">אָב</i>')=='<i data-ref="Genesis 1">אָב</i>'
 assert clean('<a href="javascript:alert(1)" onclick="x()">hi</a><script>bad()</script><img src="x" onerror="x()">')=='<a>hi</a>'
 assert clean('&lt;em&gt;')=='&lt;em&gt;'
