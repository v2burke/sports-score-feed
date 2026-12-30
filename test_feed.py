import datetime as dt, unittest
from fetch_scores import parse_espn,parse_mlb,parse_standings,merge_games,safe_link,day_list
class TestFeed(unittest.TestCase):
 def test_normalized_game(self):
  e={'id':'123','date':'2026-12-29T18:00Z','season':{'year':2026},'links':[{'rel':['summary'],'href':'https://www.espn.com/nfl/game/_/gameId/123/x'}],'competitions':[{'competitors':[{'homeAway':'away','team':{'id':'1','abbreviation':'DAL','displayName':'Dallas Cowboys'},'score':'0','records':[{'type':'total','summary':'5-10'}]},{'homeAway':'home','team':{'id':'2','displayName':'Philadelphia Eagles','abbreviation':'PHI'},'score':'14'}],'status':{'type':{'state':'in','shortDetail':'Q3','name':'STATUS_IN_PROGRESS'}}}]}
  g=parse_espn({'events':[e]},'NFL',1234000)[0]
  self.assertEqual((g['away']['score'],g['home']['score'],g['away']['record'],g['state']),(0,14,'5-10','in'));self.assertNotIn('favorite',g);self.assertNotIn('favorite',g['away']);self.assertTrue(g['url'].endswith('/123/x'))
 def test_link_reject(self):self.assertIsNone(safe_link('https://evil.com/gameId/123','123'));self.assertIsNone(safe_link('https://www.espn.com/nfl/game/_/gameId/456','123'))
 def test_mlb(self):
  g=parse_mlb({'dates':[{'games':[{'gamePk':818853,'gameDate':'2026-08-04T22:00Z','season':'2026','status':{'abstractGameState':'Final','detailedState':'Final'},'teams':{'away':{'team':{'id':538,'name':'Hartford Yard Goats'},'score':3},'home':{'team':{'id':505,'name':'Binghamton Rumble Ponies'},'score':4}}}]}]},'MiLB',123)[0]
  self.assertEqual(g['url'],'https://www.mlb.com/gameday/818853')
 def test_rank_explicit(self):
  d={'season':{'year':2026},'children':[{'abbreviation':'NFC','standings':{'entries':[{'team':{'id':'6'},'stats':[{'name':'playoffSeed','value':13}]},{'team':{'id':'7'},'stats':[{'name':'playoffSeed','value':0}]}]}}]}
  self.assertEqual(parse_standings(d,'NFL'),{'6':{'type':'conference','n':13,'group':'NFC','season':2026}})
 def test_day_list(self):self.assertEqual(day_list(dt.datetime(2026,12,31,23,tzinfo=dt.timezone.utc)),['2026-12-30','2026-12-31','2027-01-01'])
 def test_dedup_preserves_latest(self):self.assertEqual(merge_games([{'games':[{'id':'a','stamp':1}]},{'games':[{'id':'a','stamp':2}]}]),[{'id':'a','stamp':2}])
 def test_european_sources(self):
  from fetch_scores import SPORTS
  self.assertTrue({('NED','soccer/ned.1',''),('KNVB','soccer/ned.cup',''),('UEL','soccer/uefa.europa',''),('UECL','soccer/uefa.europa.conf','')}.issubset(set(SPORTS)))
 def test_uefa_league_phase_rank(self):
  d={'season':{'year':2026},'children':[{'name':'League Phase','standings':{'entries':[{'team':{'id':'140'},'stats':[{'name':'rank','value':25}]}]}}]}
  self.assertEqual(parse_standings(d,'UEL'),{'140':{'type':'table','n':25,'season':2026}})
class TestPostgame(unittest.TestCase):
 def setUp(self):
  import fetch_scores as f
  self.f=f
  self.at=f.epoch("2026-12-30T02:36:36Z")
 def table(self,season=2026):
  return {"season":{"year":season},"children":[{"abbreviation":"NFC","standings":{"entries":[{"team":{"id":"19"},"stats":[{"name":"overall","type":"total","summary":"8-6-1","displayValue":"8-6-1"},{"name":"playoffSeed","value":4}]}]}}]}
 def game(self,key="NFL:1"):
  return {"id":key,"league":key.split(":")[0],"state":"post","confirmed":True,"season":2026}
 def test_one_request_per_league_with_finals_cache_and_failure(self):
  calls=[]
  def get(url):
   calls.append(url);return self.table()
  games=[self.game(),self.game("NFL:2")]
  first=self.f.tables(games,{},self.at,get)
  self.assertEqual(len(calls),1)
  self.assertEqual(first["NFL"]["records"]["19"]["record"],"8-6-1")
  self.assertEqual(first["NFL"]["places"]["19"]["n"],4)
  self.assertEqual(self.f.tables(games,first,self.at+600000,get),first)
  self.assertEqual(len(calls),1)
  games.append(self.game("NFL:3"))
  updated=self.f.tables(games,first,self.at+610000,get)
  self.assertEqual(len(calls),2)
  def down(_):raise TimeoutError()
  failed=self.f.tables(games,updated,self.at+1800000,down)
  self.assertTrue(failed["NFL"]["failed"]);self.assertEqual(failed["NFL"]["stamp"],updated["NFL"]["stamp"])
  self.assertEqual(self.f.tables(games,updated,self.at+49*3600000,down),{})
 def test_season_mismatch_and_conflicting_totals(self):
  with self.assertRaises(ValueError):self.f.standing_records(self.table(2025),"NFL",2026,self.at)
  d=self.table();d['children'][0]['standings']['entries'][0]['stats'][0]['summary']='8-7'
  with self.assertRaises(ValueError):self.f.standing_records(d,"NFL",2026,self.at)
 def test_ap_separate_from_college_seed_and_date_check(self):
  def poll(label,num):return {"name":label,"season":{"year":2026},"date":"2026-12-28T08:00Z","ranks":[{"team":{"id":"19"},"current":num}]}
  doc={"rankings":[poll("CFP Seedings",1),poll("Coaches Poll",4),poll("AP Top 25",3)]}
  def get(u):return doc if u.endswith("/rankings") else self.table()
  r=self.f.tables([self.game("CFB:1")],{},self.at,get)["CFB"]
  self.assertEqual(r["places"],{});self.assertEqual(r["poll"]["ranks"]["19"],3)
  doc["rankings"].pop()
  with self.assertRaises(ValueError):self.f.poll_data(doc,2026,self.at)
  doc["rankings"].pop()
  with self.assertRaises(ValueError):self.f.poll_data(doc,2026,self.at)
  with self.assertRaises(ValueError):self.f.poll_data({"rankings":[poll("AP Top 25",3)]},2026,self.at+40*86400000)
 def test_mlb_uses_entry_season_and_source_update(self):
  r={"season":"2026","team":{"id":143},"divisionRank":"2","lastUpdated":"2026-08-05T02:33:40Z","gamesPlayed":114,"leagueRecord":{"wins":61,"losses":53,"ties":0}}
  d={"records":[{"standingsType":"regularSeason","teamRecords":[r]}]}
  self.assertEqual(parse_standings(d,"MLB")["143"]["n"],2)
  self.assertEqual(self.f.standing_records(d,"MLB",2026,self.at)["143"]["record"],"61-53")
  r["gamesPlayed"]=115
  with self.assertRaises(ValueError):self.f.standing_records(d,"MLB",2026,self.at)
 def test_total_is_provider_report_no_recount_ot_or_draw(self):
  side=lambda key,n,score,total:{"homeAway":key,"team":{"id":n,"name":"Team "+n},"score":str(score),"records":[{"type":"total","abbreviation":"Game","summary":total}]}
  c={"status":{"type":{"state":"post","shortDetail":"Final/OT","completed":True}},"competitors":[side("away","1",20,"8-6-1"),side("home","2",20,"9-5-1")]}
  d={"events":[{"id":"777","date":"2026-12-29T19:00Z","season":{"year":2026,"type":2},"competitions":[c]}]}
  g=parse_espn(d,"NFL",self.at)[0]
  self.assertTrue(g["confirmed"] and g["away"]["gameTotal"]);self.assertEqual(g["away"]["record"],"8-6-1")
  c["status"]["type"]["completed"]=False
  self.assertNotIn("confirmed",parse_espn(d,"NFL",self.at)[0])
  c["status"]["type"].update(completed=True,shortDetail="Canceled")
  self.assertNotIn("confirmed",parse_espn(d,"NFL",self.at)[0])
 def test_wdl_separate_from_american_tie_order(self):
  d=self.table();d["children"][0]["standings"]["entries"][0]["stats"]=[{"type":"total","name":"overall","summary":"10-4-4"},{"name":"rank","value":3}]
  self.assertEqual(self.f.standing_records(d,"EPL",2026,self.at)["19"]["record"],"10-4-4")
  self.assertEqual(parse_standings(d,"EPL")["19"]["type"],"table")
 def test_college_nonfinal_can_fetch_verified_poll(self):
  g=self.game("CFB:8");g["state"]="in"
  d={"rankings":[{"name":"Playoff Committee Rankings","date":"2026-12-28T08:00Z","season":{"year":2026},"ranks":[{"team":{"id":"19"},"current":7}]},{"name":"College Football Playoff Seedings","date":"2026-12-28T08:00Z","season":{"year":2026},"ranks":[{"team":{"id":"19"},"current":5}]}]}
  calls=[]
  def fetch(url):
   calls.append(url);return d if url.endswith("/rankings") else self.table()
  a=self.f.tables([g],{},self.at,fetch)["CFB"]
  self.assertEqual(a["poll"]["label"],"CFP");self.assertEqual(a["poll"]["ranks"]["19"],7)
  self.assertEqual(a["bracket"]["label"],"SEED");self.assertEqual(a["bracket"]["ranks"]["19"],5)
  self.assertEqual(len(calls),2)

if __name__=='__main__':unittest.main()
