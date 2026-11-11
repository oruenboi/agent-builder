import unittest,tempfile,sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import builder
class Tests(unittest.TestCase):
 def test_init(self):
  with tempfile.TemporaryDirectory() as t:
   p=Path(t)/'new';builder.init(p,'Example');self.assertEqual(builder.validate(p),[])
   self.assertFalse(json.loads((p/'project.json').read_text())['external_actions'])
 def test_no_overwrite(self):
  with tempfile.TemporaryDirectory() as t:
   p=Path(t);(p/'keep').write_text('safe')
   with self.assertRaises(FileExistsError):builder.init(p,'Example')
   self.assertEqual((p/'keep').read_text(),'safe')
 def test_missing(self):
  with tempfile.TemporaryDirectory() as t:self.assertTrue(builder.validate(t))
 def test_skills(self):
  for stage in json.loads((builder.ROOT/'config/stages.json').read_text()):
   self.assertIn('description:',(builder.ROOT/'.agents/skills'/stage['id']/'SKILL.md').read_text())
if __name__=='__main__':unittest.main()
