import unittest,datetime as dt
import fetch_scores as f
class Preferred(unittest.TestCase):
 def setUp(self):
  self.now=f.epoch("2026-12-30T03:45:00Z")
  self.html='<meta><script>{"page":"Associated Press","article_published_time":"2026-12-21T13:13:12-05:00"}</script><table class="sticky"><thead><tr>'+''.join('<th>'+i+'</th>' for i in ["RANK","SCHOOL","POINTS","RECORD","PREVIOUS RANKING"])+'</tr></thead><tbody>'+''.join('<tr><td>'+str(i)+'</td><td>College '+str(i)+'</td><td>300</td><td>8-2</td><td>9</td></tr>' for i in range(1,26))+'</tbody></table>'
  self.table={"season":{"year":2027},"children":[{"standings":{"entries":[{"team":{"id":str(i),"location":"College "+str(i),"shortDisplayName":"College "+str(i)}} for i in range(1,26)]}}]}
 def test_ncaa_ap_exact_full_table(self):
  p=f.ncaa_ap(self.html,self.table,2027,self.now);self.assertEqual(p['label'],'AP');self.assertEqual(len(p['ranks']),25);self.assertEqual(p['ranks']['17'],17)
  self.assertEqual(p['date'],f.epoch("2026-12-21T13:13:12-05:00"))
 def test_ambiguous_and_aged_records(self):
  self.table['children'][0]['standings']['entries'].append({"team":{"id":"300","location":"College 17"}})
  p=f.ncaa_ap(self.html,self.table,2027,self.now);self.assertNotIn('17',p['ranks']);self.assertIn('College 17',p['unmatched'])
  with self.assertRaises(ValueError):f.ncaa_ap(self.html,self.table,2027,self.now+40*86400000)
  with self.assertRaises(ValueError):f.ncaa_ap(self.html.replace('<td>25</td>','<td>foo</td>',1),self.table,2027,self.now)
if __name__=='__main__':unittest.main()
