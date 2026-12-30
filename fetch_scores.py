"""Aggregate public sports facts; no client or personal data."""
import datetime as dt, json, pathlib, re, sys, time, urllib.request, concurrent.futures
from zoneinfo import ZoneInfo
ET=ZoneInfo("America/New_York")
ROOT="https://site.api.espn.com/apis/site/v2/sports/"
STATS="https://statsapi.mlb.com/api/v1/"
SPORTS=[("NFL","football/nfl",""),("CFB","football/college-football","&groups=80&limit=100"),("EPL","soccer/eng.1",""),("UCL","soccer/uefa.champions",""),("UEL","soccer/uefa.europa",""),("UECL","soccer/uefa.europa.conf",""),("NED","soccer/ned.1",""),("KNVB","soccer/ned.cup",""),("FAC","soccer/eng.fa",""),("EFL","soccer/eng.league_cup",""),("NCAAM","basketball/mens-college-basketball","&groups=50&limit=300"),("NCAAB","baseball/college-baseball","&limit=300")]
TABLES={"EPL":("eng.1",20),"NED":("ned.1",18),"UCL":("uefa.champions",36),"UEL":("uefa.europa",36),"UECL":("uefa.europa.conf",36)}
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
     if l in TABLES:out[str(id)]={"type":"table","n":n,"season":s}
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

def poll_data(doc,season,stamp):
 # AP first; ESPN may publish only Coaches for basketball. No CFP seeds.
 for name,label in [("AP Top 25","AP"),("Coaches Poll","Coaches")]:
  for p in doc.get("rankings",[]):
   date=epoch(p.get("date"))
   if p.get("name")!=name or not date or not stamp-35*86400000<=date<=stamp or integer(p.get("season",{}).get("year"))!=season:continue
   ranks={}
   for e in p.get("ranks",[]):
    k=str(e.get("team",{}).get("id",""));n=integer(e.get("current"))
    if k.isdigit() and n and 1<=n<=25:ranks[k]=n
   if ranks:return {"label":label,"date":date,"ranks":ranks,"stamp":stamp,"season":season}
 raise ValueError("No supported poll")

def tables(games,previous,stamp,fetcher):
 maps={};tasks=[]
 for l in sorted({g["league"] for g in games}):
  active=[g for g in games if g["league"]==l and g.get("season")]
  if not active or l not in ("NFL","MLB","MiLB",*TABLES,*COLLEGE):continue
  season=max(g["season"] for g in active)
  finals=[g for g in active if g["season"]==season and g["state"]=="post" and g.get("confirmed")]
  if l in COLLEGE and not finals:continue
  old=previous.get(l) or {}
  if old.get("season")!=season or not 0<=stamp-old.get("stamp",0)<48*3600000:old={}
  latest=sorted(g["id"] for g in finals)
  age=stamp-old.get("stamp",0)
  if old and old.get("finals")==latest and age<(15 if latest else 120)*60000 and not old.get("failed"):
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
    cached=old.get("poll",{})
    if 0<=stamp-cached.get("stamp",0)<6*3600000:entry["poll"]=cached
    else:
     try:entry["poll"]=poll_data(fetcher(ROOT+COLLEGE[l]+"/rankings"),season,stamp)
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
  return json.loads(r.read(25_000_000))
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

