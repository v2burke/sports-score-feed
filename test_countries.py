import unittest,fetch_scores as f
class CountrySources(unittest.TestCase):
 def test_country_sources(self):
  for l,p,n in [('CHAMP','eng.2',24),('LGE1','eng.3',24),('LGE2','eng.4',24),('CDR','esp.copa_del_rey',0),('SEG','esp.2',22),('SUPESP','esp.super_cup',0),('DFB','ger.dfb_pokal',0),('BUND2','ger.2',18),('COPPA','ita.coppa_italia',0),('SERB','ita.2',20),('CDF','fra.coupe_de_france',0),('L2','fra.2',18),('EERSTE','ned.2',20),('USOC','usa.open',0),('USLC','usa.usl.1',30)]:
   self.assertIn((l,'soccer/'+p,''),f.SPORTS)
   if n:self.assertEqual(f.TABLES[l],(p,n))
   else:self.assertNotIn(l,f.TABLES)
