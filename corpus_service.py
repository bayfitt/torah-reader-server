"""Read-only text provider for the preserved Sefaria browser application."""
import json,re,sqlite3
from pathlib import Path
from urllib.parse import unquote
from text_markup import clean

VERSION_KEYS=('versionTitle','language','actualLanguage','license')
FAMILY={'he':'hebrew','en':'english','arc':'aramaic','yi':'yiddish','es':'spanish','fr':'french','de':'german'}
DEFAULTS={
 'Genesis':{'hebrew':"Tanach with Ta'amei Hamikra",'english':'The Holy Scriptures: A New Translation (JPS 1917)'},
 'Berakhot':{'hebrew':'William Davidson Edition - Vocalized Aramaic','english':'William Davidson Edition - English'},
}
def open_corpus(path):
 db=sqlite3.connect(Path(path).resolve().as_uri()+'?mode=ro&immutable=1',uri=True)
 db.execute('PRAGMA query_only=ON')
 return db

def plain_schema(node):
 return next((t['text'] for t in node.get('titles',[]) if t.get('lang')=='he' and t.get('primary')),None)

def norm_ref(ref):
 return re.sub(r'\s+',' ',unquote(ref).replace('_',' ')).strip()

def catalog(db):
 return {row[0]:json.loads(row[1])[1] for row in db.execute("SELECT title,document FROM records WHERE kind='index' AND title IS NOT NULL")}

class Corpus:
 def __init__(self,path):
  self.path=path
  with open_corpus(path) as db:
   # Keep only names and reference aliases in memory, not all chapter text or full schema.
   self.names={}
   for title,schema in db.execute("SELECT title,json_extract(document,'$[1].schema.titles') FROM records WHERE kind='index' AND title IS NOT NULL"):
    self.names[title.casefold()]=title
    for entry in json.loads(schema or '[]'):
     if s:=entry.get('text'):self.names.setdefault(s.casefold(),title)
 def index(self,title):
  with open_corpus(self.path) as db:
   row=db.execute("SELECT document FROM records WHERE kind='index' AND title=?",(title,)).fetchone()
  if not row:raise LookupError(title)
  return json.loads(row[0])[1]
 def resolve(self,raw):
  ref=norm_ref(raw)
  if len(ref)>360:raise LookupError('overlong reference')
  lookup=ref.casefold()
  for end in sorted({m.start() for m in re.finditer(r'[., :]',lookup)}|{len(lookup)},reverse=True):
   t=lookup[:end]
   if t not in self.names:continue
   title=self.names[t]; index=self.index(title); node=index['schema']; keys=[]; nodes=[]
   tail=ref[end:].lstrip(' ,.:')
   while node.get('nodes'):
    match=None
    for child in node['nodes']:
     for candidate in [child.get('key','')]+[t.get('text','') for t in child.get('titles',[])]:
      tail_lower=tail.casefold()
      if candidate and (tail_lower==candidate.casefold() or (tail_lower.startswith(candidate.casefold()) and tail[len(candidate)] in ' ,.:')):
       if match is None or len(candidate)>len(match[0]):match=(candidate,child)
    if match:
     label,node=match;tail=tail[len(label):].lstrip(' ,.:');keys.append(node['key']);nodes.append(label)
    else:
     node=next((c for c in node['nodes'] if c.get('default') or c.get('key')=='default'),None)
     if not node:raise LookupError('section required')
     keys.append(node['key'])
   addr=tail.replace('.',':').replace(' ',':').split(':') if tail else ['2a' if node.get('addressTypes',[None])[0]=='Talmud' else '1']
   if len(addr)>node.get('depth',0):raise LookupError('address depth')
   pos=[]
   for i,a in enumerate(addr):
    if node['addressTypes'][i]=='Talmud':
     m=re.fullmatch(r'([1-9][0-9]{0,3})([ab])',a)
     if not m:raise LookupError('daf expected')
     pos.append(2*int(m[1])-(m[2]=='a'))
    elif re.fullmatch(r'[1-9][0-9]{0,5}',a):pos.append(int(a))
    else:raise LookupError('address unavailable')
   return title,index,node,keys,nodes,addr,pos
  raise LookupError('title unavailable')

 def editions(self,title):
  sql="SELECT rowid,"+','.join(f"json_extract(document,'$[1].{s}')" for s in VERSION_KEYS)+" FROM records WHERE kind='texts' AND title=?"
  with open_corpus(self.path) as db:
   return [dict(zip(('id',)+VERSION_KEYS,r)) for r in db.execute(sql,(title,))]
 def text(self,raw,wanted=None):
  title,index,node,keys,nodes,addr,pos=self.resolve(raw)
  ed=self.editions(title)
  def normalize(v):
   family=FAMILY.get(v['actualLanguage'] or v['language'],v['actualLanguage'] or v['language'])
   if v['language']=='he' and family=='aramaic':family='hebrew'
   return {k:v[k] for k in VERSION_KEYS if v[k] is not None}|{'direction':'rtl' if v['language']=='he' else 'ltr','languageFamilyName':family,'isSource':v['language']=='he','isPrimary':False}
  versions=[]
  wanted=wanted or ['hebrew','english']
  expr='$[1].chapter'+''.join('.'+json.dumps(k) for k in keys)+''.join(f'[{i-1}]' for i in pos)
  with open_corpus(self.path) as db:
   for choice in wanted[:12]:
    family,sep,edition=choice.partition('|')
    des=edition.replace('_',' ') if edition else DEFAULTS.get(title,{}).get(family)
    candidates=[v for v in ed if (normalize(v)['languageFamilyName']==family or v['language']==family or family=='all')]
    if edition:candidates=[v for v in ed if v['versionTitle']==des]
    elif des:candidates.sort(key=lambda v:v['versionTitle']!=des)
    for v in candidates[:5]:
     rec=db.execute('SELECT json_extract(document,?) FROM records WHERE rowid=?',(expr,v['id'])).fetchone()
     if not rec or rec[0] is None:continue
     data=json.loads(rec[0]) if len(pos)<node.get('depth',len(pos)) else rec[0]
     if data in ('',[],None):continue
     versions.append(normalize(v)|{'text':clean(data)});break
  if not versions:raise LookupError('requested text unavailable')
  prefix=', '.join([title]+nodes)
  rf=prefix+' '+':'.join(addr)
  heb=plain_schema(node) or plain_schema(index['schema']) or title
  main=' '.join([prefix,addr[0]])
  category=index.get('categories',[])
  is_daf=node['addressTypes'][0]=='Talmud'
  def by_pos(z):return f'{(z+1)//2}'+('a' if z%2 else 'b') if is_daf else str(z)
  count=(node.get('lengths') or [0])[0]
  nxt=prefix+' '+by_pos(pos[0]+1) if count and pos[0]<count else None
  prv=prefix+' '+by_pos(pos[0]-1) if pos[0]>(3 if is_daf else 1) else None
  return {'versions':versions,'available_versions':[normalize(v) for v in ed],'ref':rf,'heRef':heb+' '+':'.join(addr),'sections':addr,'toSections':addr,'sectionRef':main,'heSectionRef':heb+' '+addr[0], 'firstAvailableSectionRef':prefix+(' 2a' if is_daf else ' 1'),'next':nxt,'prev':prv,'isSpanning':False,'title':prefix,'book':prefix,'heTitle':heb,'primary_category':category[0] if category else '', 'type':category[0] if category else '', 'indexTitle':title,'heIndexTitle':plain_schema(index['schema']) or title,'categories':category,'isComplex':bool(index['schema'].get('nodes')),'isDependant':False,'order':[],'collectiveTitle':None,'heCollectiveTitle':None,'alts':{},'lengths':node.get('lengths',[]),'length':count,'textDepth':node.get('depth',0),'sectionNames':node.get('sectionNames',[]),'addressTypes':node['addressTypes'],'titleVariants':[],'heTitleVariants':[],'index_offsets_by_depth':None,'warnings':[]}
