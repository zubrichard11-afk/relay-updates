import sys,base64,json,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import update as u
class Index(unittest.TestCase):
    url=u.RAW+"owner/project/main/sub.txt"
    def test_gate(self):
        for path in ("../a.txt","a.exe","a.txt?key","a%2fb.txt","a.txt#frag"):
            self.assertFalse(u.valid(u.RAW+"x/y/main/"+path))
        self.assertFalse(u.valid("http://example.org/sub.txt"))
    def test_format(self):
        raw=b"vless://example-only-for-test@example.invalid:443"
        for body in (raw,base64.b64encode(raw),base64.urlsafe_b64encode(raw)):
            self.assertEqual(u.count(body),1)
        for body in (b"",b"error",b"x"*(u.LIMIT+1)):
            self.assertEqual(u.count(body),0)
    def test_expire(self):
        doc=u.merge({}, {self.url:3}, 100000)
        self.assertEqual(u.merge(doc,{self.url:0},186400)["feeds"],[])
        for n in (1,2):
            doc=u.merge(doc,{self.url:0},100000+100*n)
            self.assertEqual(doc["feeds"][0]["miss"],n)
        self.assertEqual(u.merge(doc,{self.url:0},100400)["feeds"],[])
    def test_cap(self):
        doc=u.merge({}, {self.url.replace("sub",str(i)):i+1 for i in range(90)}, 100)
        self.assertEqual(len(doc["feeds"]),32)
    def test_rotation(self):
        old={self.url.replace("sub",str(i)):i+1 for i in range(32)}
        prior=u.merge({},old,100)
        fresh=u.merge(prior,{**old,self.url:1},200)
        self.assertIn(self.url,[r["url"] for r in fresh["feeds"]])
        self.assertEqual(len(fresh["feeds"]),32)
    def test_no_payload(self):
        doc=json.loads((u.ROOT/"catalog.json").read_bytes())
        for row in doc["feeds"]:
            self.assertEqual(set(row),{"url","count","seen","hits","miss"})
            self.assertTrue(u.valid(row["url"]))
if __name__=="__main__":unittest.main()
