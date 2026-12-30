import unittest
import fetch_scores as f
class Expanded(unittest.TestCase):
 def test_all_new_sources_and_standings(self):
  for l,p,n in [('LIGA','esp.1',20),('BUND','ger.1',18),('ITA','ita.1',20),('L1','fra.1',18),('MLS','usa.1',30)]:
   self.assertIn((l,'soccer/'+p,''),f.SPORTS)
   def group(name,key):
    return {'abbreviation':name,'standings':{'entries':[{'team':{'id':key},'stats':[{'name':'rank','value':4},{'name':'overall','type':'total','summary':'8-6-4'}]}]}}
   d={'season':{'year':2026},'children':[group('East','1'),group('West','2')] if l=='MLS' else [group('2026-27','1')]}
   r=f.parse_standings(d,l)
   if l=='MLS':
    self.assertEqual({t['group'] for t in r.values()},{'East','West'})
    self.assertTrue(all(t['type']=='conference' for t in r.values()))
   else:self.assertEqual(r,{'1':{'type':'table','n':4,'season':2026}})
   self.assertEqual(f.standing_records(d,l,2026,1798604000000)['1']['record'],'8-6-4')
