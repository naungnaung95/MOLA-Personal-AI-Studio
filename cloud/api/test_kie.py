"""Offline safety tests; no provider requests or spend."""
import unittest
from uuid import uuid4
import kie
class TestKie(unittest.TestCase):
 def test_3000_character_prompts(self):
  from wavespeed import WaveRequest
  from pydantic import ValidationError
  for cls,options in [(kie.WanRequest,{}),(kie.WanRequest,{"image":uuid4()}),
                      (WaveRequest,{"model":"wan22","image":uuid4()})]:
   with self.subTest(model=cls.__name__,image="image" in options):
    args=dict(key=uuid4(),project=uuid4(),**options)
    prompt="က"*2999+"🎬"
    task=cls(**args,prompt=prompt).task("https://signed.invalid/image")
    self.assertEqual(task.get("input",task)["prompt"],prompt)
    with self.assertRaises(ValidationError):
     cls(**args,prompt=prompt+"x")
 def test_price_table(self):
  for res,expect in [("720p",(40,4,70,7)),("1080p",(60,6,105,11))]:
   i,p,t,q=expect
   x=kie.WanRequest(key=uuid4(),project=uuid4(),image=uuid4(),prompt="sailboat",resolution=res)
   self.assertEqual(x.cost(),(i,p))
   self.assertEqual(x.model_copy(update={"seconds":15}).cost(),(i*3,p*3))
   y=x.model_copy(update={"image":None})
   self.assertEqual(y.cost(),(t,q))
 def test_task_shapes(self):
  x=kie.WanRequest(key=uuid4(),project=uuid4(),image=uuid4(),prompt="sailboat")
  self.assertEqual(x.task("https://signed.invalid/image")["model"],"wan/2-6-flash-image-to-video")
  y=x.model_copy(update={"image":None})
  self.assertEqual(y.task()["model"],"wan/2-6-text-to-video")
 def test_bad_host(self):
  for u in ["http://file.aiquickdraw.com/a","https://127.0.0.1/a","https://file.aiquickdraw.com@evil.test/a"]:
   with self.assertRaises(ValueError):kie.download(u)
if __name__=="__main__":unittest.main()
