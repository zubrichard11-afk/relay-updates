"""Build a public index of subscription metadata. Never export the payload."""
import base64,concurrent.futures,http.client,json,re,time,urllib.request as http
from pathlib import Path
ROOT=Path(__file__).resolve().parent
LIMIT=4<<20
class NoRedirect(http.HTTPRedirectHandler):
    def redirect_request(self,*args):return None

API="https://api.github.com/"
RAW="https://raw.githubusercontent.com/"
SEARCH="search/repositories?q=vless+free+configs&per_page=30"
SEEDS=["NiREvil/vless","sevcator/5ubscrpt10n","Au1rxx/free-vpn-subscriptions","217CnoC/configs-collector-v2ray"]
PART=r"[A-Za-z0-9_-][A-Za-z0-9_.-]{0,99}"
PATH=rf"(?:{PART}/){{0,4}}{PART}\.txt"
def valid(url):
    return bool(re.fullmatch(re.escape(RAW)+rf"(?:{PART}/){{3}}"+PATH,url))

def api(path):
    req=http.Request(API+path,headers={"User-Agent":"RelayCatalog/1.8.0"})
    with http.build_opener(NoRedirect()).open(req,timeout=6) as res:
        data=res.read(1048577)
        if len(data)>1048576:raise ValueError()
        return json.loads(data)

def search(offset):
    repos={}
    try:
        for item in api(SEARCH)["items"]:
            if item.get("archived") or item.get("fork"):continue
            name,branch=item["full_name"],item["default_branch"]
            if re.fullmatch(PART+"/"+PART,name) and re.fullmatch(PART,branch):
                repos[name]=branch
    except (OSError,ValueError,KeyError,TypeError,AttributeError):
        print("GitHub search unavailable")
    for name in SEEDS:repos.setdefault(name,"main")
    items=list(repos.items())
    cycle=offset//5
    offset%=len(items)
    urls=[]
    for name,branch in (items[offset:]+items[:offset])[:5]:
        try:
            files=[i["path"] for i in api(f"repos/{name}/git/trees/{branch}?recursive=1")["tree"]
                   if i.get("mode")=="100644" and 80<i.get("size",0)<=LIMIT
                   and re.fullmatch(PATH,i["path"]) and re.search("vless|sub|proxy|proxies|config|all|5ub",i["path"],re.I)]
            files.sort(key=lambda p:("vless" not in p.lower(),p.count("/"),len(p),p))
            if files:
                ranked=[p for p in files if re.search("vless|verified|best|all[.]txt",p,re.I)] or files
                urls.append(RAW+name+"/"+branch+"/"+ranked[cycle%len(ranked)])
        except (OSError,ValueError,KeyError,TypeError,AttributeError):continue
    return urls


def count(data):
    if not 0<len(data)<=LIMIT:return 0
    if b'://' not in data:
        try:data=base64.b64decode(b''.join(data.split())+b'===',altchars=b'-_')
        except ValueError:return 0
    return len(set(re.findall(rb'(?im)^\s*(?:vless|trojan|ss)://[^\s#]{16,2048}',data)))

def check(url):
    if not valid(url):return 0
    try:
        with http.build_opener(NoRedirect()).open(url,timeout=9) as res:
            return count(res.read(LIMIT+1)) if res.status==200 else 0
    except (OSError,ValueError,http.client.HTTPException):return 0

def merge(old,counts,now):
    prior={r['url']:r for r in old.get('feeds',[])}
    rows=[]
    for url,n in counts.items():
        if not valid(url):continue
        prev=prior.get(url,{})
        age=now-prev.get('seen',0)
        if not n and not (0<=age<86400 and prev.get('miss',0)<2):continue
        rows.append(dict(url=url,count=n or prev['count'],seen=now if n else prev['seen'],
            hits=min(1000,prev.get('hits',0)+int(bool(n))),miss=0 if n else prev['miss']+1))
    rows.sort(key=lambda r:(r["miss"],-r["hits"],-r["count"],r["url"]))
    # Leave space for new sources even when 32 files are still healthy.
    newcomers=[r for r in rows if r["url"] not in prior][:5]
    selected=rows[:32-len(newcomers)]
    for row in newcomers+rows:
        if len(selected)==32:break
        if row not in selected:selected.append(row)
    return dict(version=1,generated=now,feeds=selected)

def main():
    dest=ROOT/'catalog.json'
    old=json.loads(dest.read_text()) if dest.exists() else {}
    now=int(time.time())
    urls=list(dict.fromkeys((ROOT/'seeds.txt').read_text().split()+search(5*(now//21600))+
        [r['url'] for r in old.get('feeds',[])]))[:40]
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        counts=dict(zip(urls,pool.map(check,urls)))
    print('sources checked',len(urls),'with links',sum(bool(n) for n in counts.values()))
    if not any(counts.values()):raise SystemExit('All sources unavailable. Keeping previous index.')
    data=merge(old,counts,now)
    tmp=dest.with_suffix('.tmp')
    tmp.write_text(json.dumps(data,indent=2)+'\n',encoding='utf8')
    tmp.replace(dest)

if __name__=='__main__':main()
