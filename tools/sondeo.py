"""Sondeo: scry.cl precios de 2 cartas."""
import re, urllib.request, urllib.parse, html as H_
H={"User-Agent":"Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/120 Safari/537.36","Accept-Language":"es-CL"}
def g(u):
    r=urllib.request.urlopen(urllib.request.Request(u,headers=H),timeout=30); return r.geturl(), r.read().decode("utf-8","replace")
txt=lambda s: re.sub(r"\s+"," ",H_.unescape(re.sub(r"<[^>]+>"," ",s))).strip()
for q in ["Moon Girl and Devil Dinosaur","The Fourth Doctor"]:
    u,h=g("https://scry.cl/autocomplete?q="+urllib.parse.quote(q))
    print("RAW", " ".join(h.split())[:1500])
    links=re.findall(r"(?:href|hx-get|data-href|data-url)=\"([^\"]+)\"[^>]*>([\s\S]*?)</(?:a|div|li)>", h)
    print("AC", q, [(l, txt(t)[:60]) for l,t in links][:6])
    for l,t in links[:2]:
        u2,p=g(urllib.parse.urljoin("https://scry.cl/",l))
        print("PAGE", u2, len(p))
        body=p[p.find("<main") if "<main" in p else 0:]
        print("TXT", txt(body)[:3500])
