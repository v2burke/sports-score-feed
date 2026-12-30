"""Aggregate public sports facts; no client or personal data."""
import datetime as dt, json, pathlib, re, sys, time, urllib.request, concurrent.futures
from zoneinfo import ZoneInfo
from html.parser import HTMLParser
import unicodedata
ET=ZoneInfo("America/New_York")
ROOT="https://site.api.espn.com/apis/site/v2/sports/"
STATS="https://statsapi.mlb.com/api/v1/"
NCAA_AP="https://www.ncaa.com/rankings/basketball-men/d1/di-mens-basketball-associated-press"
SPORTS=[("NFL","football/nfl",""),("CFB","football/college-football","&groups=80&limit=100"),("EPL","soccer/eng.1",""),("CHAMP","soccer/eng.2",""),("LGE1","soccer/eng.3",""),("LGE2","soccer/eng.4",""),("CDR","soccer/esp.copa_del_rey",""),("SEG","soccer/esp.2",""),("SUPESP","soccer/esp.super_cup",""),("DFB","soccer/ger.dfb_pokal",""),("BUND2","soccer/ger.2",""),("COPPA","soccer/ita.coppa_italia",""),("SERB","soccer/ita.2",""),("CDF","soccer/fra.coupe_de_france",""),("L2","soccer/fra.2",""),("EERSTE","soccer/ned.2",""),("USOC","soccer/usa.open",""),("USLC","soccer/usa.usl.1",""),("LIGA","soccer/esp.1",""),("BUND","soccer/ger.1",""),("ITA","soccer/ita.1",""),("L1","soccer/fra.1",""),("MLS","soccer/usa.1",""),("UCL","soccer/uefa.champions",""),("UEL","soccer/uefa.europa",""),("UECL","soccer/uefa.europa.conf",""),("NED","soccer/ned.1",""),("KNVB","soccer/ned.cup",""),("FAC","soccer/eng.fa",""),("EFL","soccer/eng.league_cup",""),("NCAAM","basketball/mens-college-basketball","&groups=50&limit=300"),("NCAAB","baseball/college-baseball","&limit=300")]
TABLES={"EPL":("eng.1",20),"CHAMP":("eng.2",24),"LGE1":("eng.3",24),"LGE2":("eng.4",24),"SEG":("esp.2",22),"BUND2":("ger.2",18),"SERB":("ita.2",20),"L2":("fra.2",18),"EERSTE":("ned.2",20),"USLC":("usa.usl.1",30),"LIGA":("esp.1",20),"BUND":("ger.1",18),"ITA":("ita.1",20),"L1":("fra.1",18),"MLS":("usa.1",30),"NED":("ned.1",18),"UCL":("uefa.champions",36),"UEL":("uefa.europa",36),"UECL":("uefa.europa.conf",36)}
def safe(s,n=100):return str(s or "").strip()[:n]
def integer(x):
 try:
  n=float(x)
  return int(n) if n.is_integer() else None
 except (TypeError,ValueError,OverflowError):return None
def epoch(s):
 try:return int(dt.datetime.fromisoformat(s.replace("Z","+00:00")).timestamp()*1000)
 except (ValueError,TypeError,AttributeError):return None
def safe_link(s,id):
 if not isinstance(s,str):return None
 m=re.match(r'^https://www\.espn\.com/[a-z-]+/(?:game|match|boxscore|playbyplay)/_/gameId/(\d+)(?:[/?#]|$)',s,re.I)
 return s if m and m[1]==str(id) else None
def safe_logo(s):
 return s if isinstance(s,str) and re.match(r'^https://a\.espncdn\.com/i/teamlogos/[a-z0-9_./-]+\.png$',s,re.I) else None
def logo(t):
 for obj in t.get("logos",[]):
  if "dark" in obj.get("rel",[]) and safe_logo(obj.get("href")):return obj["href"]
 return safe_logo(t.get("logo")) or next((safe_logo(x.get("href")) for x in t.get("logos",[]) if safe_logo(x.get("href"))),None)
def record(x):return x if isinstance(x,str) and re.fullmatch(r'\d{1,3}-\d{1,3}(?:-\d{1,3})?',x) else None
def team(t,score,rank=None,rec=None):
 return {"id":str(t.get("id","")),"name":safe(t.get("displayName") or t.get("name")),"code":safe(t.get("abbreviation") or t.get("teamName"),5),"logo":logo(t),"score":integer(score["value"] if isinstance(score,dict) and "value" in score else score),"rank":integer(rank) if 1<=(integer(rank) or 0)<=25 else None,"record":record(rec)}
def safe_state(s,d):
 if re.search(r'postpon|cancel|suspend|delay|abandon|forfeit|tbd',d,re.I):return "special"
 return s if s in ("pre","in","post") else "special"
def game(l,id,date,a,h,state,detail,stamp,season,url,important):
 d=epoch(date)
 if d is None or not id or not a["name"] or not h["name"]:return None
 if state=="pre":a["score"]=h["score"]=None
 return {"id":l+":"+str(id),"league":l,"date":d,"away":a,"home":h,"state":state,"detail":safe(detail,45),"stamp":stamp,"season":integer(season),"url":url,"important":bool(important)}
def parse_espn(data,l,stamp):
 if not isinstance(data.get("events"),list):raise ValueError("Invalid ESPN response")
 out=[]
 for e in data["events"]:
  comps=e.get("competitions") or []
  if not comps:continue
  c=comps[0];sides={x.get("homeAway"):x for x in c.get("competitors",[])}
  if any(not sides.get(v,{}).get("team") for v in ("away","home")):continue
  def convert(x):return team(x["team"],x.get("score"),x.get("curatedRank",{}).get("current"),next((r.get("summary") for r in x.get("records",[]) if r.get("type")=="total" or r.get("name")=="overall"),None))
  ty=c.get("status",{}).get("type") or e.get("status",{}).get("type") or {};detail=ty.get("shortDetail") or ty.get("description") or ty.get("name") or "Unknown";state=safe_state(ty.get("state"),safe(ty.get("name"))+" "+detail)
  id=str(e.get("id") or c.get("id") or "");url=next((safe_link(x.get("href"),id) for x in e.get("links",[]) if "summary" in x.get("rel",[]) and safe_link(x.get("href"),id)),None) or next((safe_link(x.get("href"),id) for x in e.get("links",[]) if safe_link(x.get("href"),id)),None)
  g=game(l,id,c.get("date") or e.get("date"),convert(sides["away"]),convert(sides["home"]),state,detail,stamp,e.get("season",{}).get("year"),url,any(re.search(r"playoff|championship|final|bowl",x.get("headline",""),re.I) for x in c.get("notes",[])))
  if g:
   phase=integer(e.get("season",{}).get("type"))
   notes=" ".join(str(x.get("headline","")) for x in c.get("notes",[]))
   if phase==3 and l=="NCAAM" and re.search(r"NCAA Men's Basketball Championship",notes,re.I):
    g["tournament"]="NCAA"
   elif phase==3 and l=="CFB" and re.search(r"College Football Playoff|\bCFP\b",notes,re.I):
    g["tournament"]="CFP"
   if state=="post" and ty.get("completed") is True:
    g["confirmed"]=True
    g["phase"]=integer(e.get("season",{}).get("type"))
    if l in ("UCL","UEL","UECL"):g["stage"]=safe(e.get("season",{}).get("slug"))
    for side in ("away","home"):
     if any(r.get("type")=="total" and r.get("abbreviation")=="Game" and record(r.get("summary"))==g[side]["record"] for r in sides[side].get("records",[])):g[side]["gameTotal"]=True
   out.append(g)
 return out
def parse_mlb(data,l,stamp):
 if not isinstance(data.get("dates"),list):raise ValueError("Invalid MLB response")
 out=[]
 for day in data["dates"]:
  for e in day.get("games",[]):
   t=e.get("teams",{});a=t.get("away",{});h=t.get("home",{})
   if not a.get("team") or not h.get("team"):continue
   def cv(x):
    r=x.get("leagueRecord",{});rec=f"{r.get('wins')}-{r.get('losses')}" if "wins" in r and "losses" in r else None
    return team(x["team"],x.get("score"),None,rec)
   st=e.get("status",{});d=st.get("detailedState") or st.get("abstractGameState") or "Unknown";state=safe_state({"Live":"in","Final":"post","Preview":"pre"}.get(st.get("abstractGameState")),d);line=e.get("linescore",{})
   if state=="in" and line.get("currentInningOrdinal"):d=safe(line.get("inningState"))+" "+line["currentInningOrdinal"]
   id=str(e.get("gamePk",""));url="https://www.mlb.com/gameday/"+id if id.isdigit() else None
   g=game(l,id,e.get("gameDate"),cv(a),cv(h),state,d,stamp,e.get("season") or (e.get("gameDate","")[:4]),url,e.get("gameType") in ("F","D","L","W"))
   if g:
    if state=="post" and e.get("gameType")=="R" and st.get("abstractGameState")=="Final":
     g["confirmed"]=True;g["phase"]=2
     for side in ("away","home"):
      lr=t[side].get("leagueRecord",{});ties=integer(lr.get("ties",0))
      if g[side]["record"] and ties is not None and 0<=ties<=999:
       if ties:g[side]["record"]+="-"+str(ties)
       g[side]["gameTotal"]=True
    out.append(g)
 return out
def parse_standings(d,l):
 out={}
 if l in ("MLB","MiLB"):
  if not isinstance(d.get("records"),list):raise ValueError("Invalid standings")
  for r in d["records"]:
   for e in r.get("teamRecords",[]):
    n=integer(e.get("divisionRank"));s=integer(e.get("season") or r.get("season"));id=e.get("team",{}).get("id")
    if id and n and 1<=n<=8 and s:out[str(id)]={"type":"division","n":n,"season":s}
 else:
  if not isinstance(d.get("children"),list):raise ValueError("Invalid standings")
  s=integer(d.get("season",{}).get("year"))
  for r in d["children"]:
   for e in r.get("standings",{}).get("entries",[]):
    id=e.get("team",{}).get("id");n=integer(next((stat.get("value") for stat in e.get("stats",[]) if stat.get("name")==("rank" if l in TABLES else "playoffSeed")),None))
    if id and s and n and 1<=n<=(TABLES[l][1] if l in TABLES else 16):
     if l in ("MLS","USLC"):
      if r.get("abbreviation") in ("East","West"):out[str(id)]={"type":"conference","n":n,"group":r["abbreviation"],"season":s}
     elif l in TABLES:out[str(id)]={"type":"table","n":n,"season":s}
     elif r.get("abbreviation") in ("AFC","NFC"):out[str(id)]={"type":"conference","n":n,"group":r["abbreviation"],"season":s}
 return out
# Current tables are separate from event records and from curated game seeds.
COLLEGE={"NCAAM":"basketball/mens-college-basketball","CFB":"football/college-football","NCAAB":"baseball/college-baseball"}
def rows(doc):
 for group in doc.get("children",[]):
  yield from group.get("standings",{}).get("entries",[])
  yield from rows(group)
def standing_records(d,l,season,stamp):
 out={}
 if l in ("MLB","MiLB"):
  for group in d.get("records",[]):
   if group.get("standingsType")!="regularSeason":continue
   for entry in group.get("teamRecords",[]):
    ident=str(entry.get("team",{}).get("id",""))
    if not ident.isdigit() or integer(entry.get("season"))!=season:continue
    r=entry.get("leagueRecord",{})
    v=[integer(r.get(k,0 if k=="ties" else None)) for k in ("wins","losses","ties")]
    updated=epoch(entry.get("lastUpdated"))
    if not updated or updated>stamp+60000 or any(n is None or n<0 or n>999 for n in v) or sum(v)!=integer(entry.get("gamesPlayed")):continue
    out[ident]={"record":"-".join(str(n) for n in (v if v[-1] else v[:2])),"providerAt":updated}
 else:
  if integer(d.get("season",{}).get("year"))!=season:raise ValueError("Standings season")
  for e in rows(d):
   ident=str(e.get("team",{}).get("id",""))
   totals=[s for s in e.get("stats",[]) if s.get("name")=="overall" and s.get("type")=="total"]
   if not ident.isdigit() or len(totals)!=1:continue
   s=totals[0];v=record(s.get("summary") or s.get("displayValue"))
   if not v or s.get("displayValue",v)!=v or (l in TABLES and v.count("-")!=2):continue
   out[ident]={"record":v}
 if not out:raise ValueError("Missing overall records")
 return out

def poll_data(doc,season,stamp,l="NCAAM",bracket=False):
 # The selection committee ranking and bracket seeds are different data.
 prefs=[("College Football Playoff Seedings","SEED")] if bracket and l=="CFB" else ([("Playoff Committee Rankings","CFP"),("AP Top 25","AP")] if l=="CFB" else [("AP Top 25","AP")])
 for name,label in prefs:
  for p in doc.get("rankings",[]):
   date=epoch(p.get("date"));max_age=(70 if label in ("CFP","SEED") else 35)*86400000
   if p.get("name")!=name or not date or not stamp-max_age<=date<=stamp or integer(p.get("season",{}).get("year"))!=season:continue
   ranks={}
   for e in p.get("ranks",[]):
    k=str(e.get("team",{}).get("id",""));n=integer(e.get("current"))
    if k.isdigit() and n and 1<=n<=(12 if label=="SEED" else 25):ranks[k]=n
   if ranks:return {"label":label,"date":date,"ranks":ranks,"stamp":stamp,"season":season,"source":"ESPN rankings"}
 raise ValueError("No supported AP/CFP ranking")
class NCAAAPParser(HTMLParser):
 def __init__(self):
  super().__init__();self.table=False;self.row=None;self.cell=None;self.rows=[]
 def handle_starttag(self,tag,attrs):
  if tag=="table" and "sticky" in dict(attrs).get("class","").split():self.table=True
  if self.table and tag=="tr":self.row=[]
  if self.table and self.row is not None and tag in ("td","th"):self.cell=[]
 def handle_data(self,data):
  if self.cell is not None:self.cell.append(data)
 def handle_endtag(self,tag):
  if self.table and tag in ("td","th") and self.cell is not None:
   self.row.append(" ".join("".join(self.cell).split()));self.cell=None
  if self.table and tag=="tr" and self.row is not None:self.rows.append(self.row);self.row=None
  if tag=="table" and self.table:self.table=False
def name_key(value):
 return re.sub(r"[^a-z0-9]","",unicodedata.normalize("NFKD",str(value)).encode("ascii","ignore").decode().lower())
def ncaa_ap(html,standings,season,stamp):
 if not isinstance(html,str) or "Associated Press" not in html and "associated press" not in html.lower():raise ValueError("Not AP")
 date_match=re.search(r'"article_published_time":"([^"]+)"',html,re.I)
 date=epoch(date_match.group(1)) if date_match else None
 if not date or not stamp-35*86400000<=date<=stamp:raise ValueError("AP date unavailable")
 pub=dt.datetime.fromtimestamp(date/1000,dt.timezone.utc)
 if (pub.year+int(pub.month>=7))!=season or standings.get("season",{}).get("year")!=season:raise ValueError("AP season mismatch")
 p=NCAAAPParser();p.feed(html)
 if not p.rows or p.rows[0]!=["RANK","SCHOOL","POINTS","RECORD","PREVIOUS RANKING"]:raise ValueError("AP table headers")
 data=[r for r in p.rows[1:] if len(r)==5 and re.fullmatch(r"T?\d{1,2}",r[0])]
 if len(data)!=25:raise ValueError("AP expected 25 rows")
 idx={}
 for entry in rows(standings):
  t=entry.get("team",{});ident=str(t.get("id",""))
  if not ident.isdigit():continue
  for label in [t.get("location"),t.get("shortDisplayName"),t.get("displayName")]:
   if label:idx.setdefault(name_key(label),set()).add(ident)
 aliases={"miamifl":"miami","connecticut":"uconn","northcarolinastate":"ncstate","stjohnsny":"stjohns","southerncalifornia":"usc","southerncal":"usc"}
 ranks={};ties=[];unmatched=[]
 for row in data:
  rank=int(row[0].lstrip("T"));school=re.sub(r"\s*\(\d+\)\s*$","",row[1]).strip();k=name_key(school)
  matches=idx.get(k,set())
  if len(matches)!=1 and k in aliases:matches=idx.get(aliases[k],set())
  if not 1<=rank<=25 or len(matches)!=1:unmatched.append(school);continue
  ident=next(iter(matches))
  if ident in ranks:raise ValueError("duplicate AP team")
  ranks[ident]=rank
  if row[0].startswith("T"):ties.append(ident)
 if len(ranks)<20:raise ValueError("AP matching insufficient")
 return {"label":"AP","date":date,"stamp":stamp,"season":season,"ranks":ranks,"ties":ties,"source":"NCAA AP Top 25","unmatched":unmatched}

def tables(games,previous,stamp,fetcher):
 maps={};tasks=[]
 for l in sorted({g["league"] for g in games}):
  active=[g for g in games if g["league"]==l and g.get("season")]
  if not active or l not in ("NFL","MLB","MiLB",*TABLES,*COLLEGE):continue
  season=max(g["season"] for g in active)
  finals=[g for g in active if g["season"]==season and g["state"]=="post" and g.get("confirmed")]
  if l=="NCAAB" and not finals:continue
  old=previous.get(l) or {}
  if old.get("season")!=season or not 0<=stamp-old.get("stamp",0)<48*3600000:old={}
  latest=sorted(g["id"] for g in finals)
  age=stamp-old.get("stamp",0)
  if old and (l not in ("CFB","NCAAM") or old.get("rankPolicy")==2) and old.get("finals")==latest and age<(15 if latest else 120)*60000 and not old.get("failed"):
   maps[l]=old;continue
  tasks.append((l,season,latest,old))
 def load(task):
  l,season,latest,old=task
  try:
   if l in ("MLB","MiLB"):
    url=STATS+"standings?leagueId="+("103,104" if l=="MLB" else "113")+"&season="+str(season)+"&standingsTypes=regularSeason"
   else:
    path=COLLEGE[l] if l in COLLEGE else "football/nfl" if l=="NFL" else "soccer/"+TABLES[l][0]
    url="https://site.api.espn.com/apis/v2/sports/"+path+"/standings"
   d=fetcher(url)
   entry={"season":season,"stamp":stamp,"finals":latest,"places":{} if l in COLLEGE else parse_standings(d,l),"records":standing_records(d,l,season,stamp)}
   if l in ("CFB","NCAAM"):
    entry["rankPolicy"]=2
    cached=old.get("poll",{})
    if old.get("rankPolicy")==2 and cached.get("label") in ("AP","CFP") and 0<=stamp-cached.get("stamp",0)<6*3600000:
     entry["poll"]=cached
     if l=="CFB" and old.get("bracket"):entry["bracket"]=old["bracket"]
    else:
     doc={}
     try:doc=fetcher(ROOT+COLLEGE[l]+"/rankings")
     except Exception:pass
     try:entry["poll"]=poll_data(doc,season,stamp,l)
     except Exception:
      if l=="NCAAM":
       try:entry["poll"]=ncaa_ap(fetcher(NCAA_AP),d,season,stamp)
       except Exception:pass
     if l=="CFB":
      try:entry["bracket"]=poll_data(doc,season,stamp,l,True)
      except Exception:pass
   return l,entry
  except Exception:return l,dict(old,failed=True) if old else None
 with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
  for l,row in pool.map(load,tasks):
   if row:maps[l]=row
 return maps

def day_list(now):
 today=now.astimezone(ET).date()
 return [(today+dt.timedelta(days=n)).isoformat() for n in (-1,0,1)]
def merge_games(rows):
 out={}
 for r in rows:
  for g in r.get("games",[]):
   old=out.get(g["id"])
   if old is None or g["stamp"]>old["stamp"]:out[g["id"]]=g
 return list(out.values())
def fetch(url):
 req=urllib.request.Request(url,headers={"Accept":"application/json","User-Agent":"SportsScoreFeed/1.0"})
 with urllib.request.urlopen(req,timeout=12) as r:
  return r.read(1_000_000).decode("utf-8") if url==NCAA_AP else json.loads(r.read(25_000_000))
def collect(now,old,fetcher=fetch):
 stamp=int(now.timestamp()*1000);dates=day_list(now);today=dates[1];local=now.astimezone(ET)
 prev=old.get("sources",{}) if old.get("schema")==1 else {};sources={};jobs=[]
 # Sources are normalized only; no raw provider payloads are published.
 for l,path,q in SPORTS:
  for day in dates:
   # Calendar-day sources. Off-season empty feeds need only occasional refreshes.
   key=f"{l}:{day}";v=prev.get(key);age=(stamp-v.get("stamp",0))/60000 if v else 1e9
   urgent=day==today or (day==dates[0] and local.hour<4)
   ttl=10 if urgent and (not v or v.get("games") or age>90) else (90 if urgent else 120)
   if v and age<ttl:sources[key]=v
   else:jobs.append((key,l,ROOT+path+'/scoreboard?dates='+day.replace('-','')+q,'espn'))
 # All MLB and AA matches (public; no favorite-team filtering server-side).
 for l,sport in [("MLB",1),("MiLB",12)]:
  key=f"{l}:{dates[0]}:{dates[-1]}";v=prev.get(key);age=(stamp-v.get("stamp",0))/60000 if v else 1e9
  ttl=10 if not v or v.get("games") else 120
  if v and age<ttl:sources[key]=v
  else:jobs.append((key,l,STATS+'schedule?sportId='+str(sport)+'&startDate='+dates[0]+'&endDate='+dates[-1]+'&hydrate=team,linescore','mlb'))
 failed=[]
 def work(job):
  key,l,u,k=job
  try:
   games=(parse_espn if k=="espn" else parse_mlb)(fetcher(u),l,stamp)
   return key,{"stamp":stamp,"league":l,"games":games},None
  except Exception as e:return key,None,type(e).__name__
 with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
  for key,v,err in pool.map(work,jobs):
   if v is not None:sources[key]=v
   else:
    failed.append(key)
    if prev.get(key) and stamp-prev[key].get("stamp",0)<48*3600000:sources[key]=prev[key]
 games=merge_games(sources.values())
 maps=tables(games,old.get("standings",{}),stamp,fetcher)
 return {"schema":1,"asOf":stamp,"calendarZone":"America/New_York","dates":dates,"sources":sources,"standings":maps,"failed":failed}
def main():
 path=pathlib.Path(sys.argv[1] if len(sys.argv)>1 else "scoreboard.json");old={}
 if path.exists():
  try:old=json.loads(path.read_text())
  except Exception:pass
 data=collect(dt.datetime.now(dt.timezone.utc),old)
 if not data["sources"]:raise RuntimeError("All data sources unavailable; preserve previous file")
 raw=json.dumps(data,separators=(",",":"),ensure_ascii=False);new=path.with_suffix(".tmp");new.write_text(raw+"\n");new.replace(path)
 print(f"{len(merge_games(data['sources'].values()))} unique games; {len(data['sources'])} sources; {len(data['failed'])} failed; {len(raw)} characters")
if __name__=="__main__":main()

