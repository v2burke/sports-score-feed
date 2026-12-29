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
if __name__=='__main__':unittest.main()
