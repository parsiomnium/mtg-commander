"""Sondeo: scry.cl página de carta."""
import re, urllib.request, html as H_
H={"User-Agent":"Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/120 Safari/537.36","Accept-Language":"es-CL"}
def g(u):
    return urllib.request.urlopen(urllib.request.Request(u,headers=H),timeout=40).read().decode("utf-8","replace")
txt=lambda s: re.sub(r"\s+"," ",H_.unescape(re.sub(r"<(script|style)[\s\S]*?</\1>|<[^>]+>"," ",s))).strip()
for slug in ["moon-girl-and-devil-dinosaur","the-fourth-doctor"]:
    p=g("https://scry.cl/card/"+slug)
    print("HX", slug, sorted(set(re.findall(r'hx-get="([^"]+)"', p)))[:10], re.findall(r'fetch\(\s*[`"\']([^`"\']+)', p)[:10])
    i=p.find("<main"); print("TXT", txt(p[i:])[:4000])
