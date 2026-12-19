"""Sondeo: scry.cl estructura de búsqueda."""
import re, urllib.request, urllib.parse
H={"User-Agent":"Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/120 Safari/537.36","Accept-Language":"es-CL"}
def g(u):
    try:
        r=urllib.request.urlopen(urllib.request.Request(u,headers=H),timeout=30); return r.status, r.geturl(), r.read().decode("utf-8","replace")
    except Exception as e: return str(e),u,""
s,u,h=g("https://scry.cl/")
print("HOME",s,len(h))
for m in re.findall(r'<form[^>]*>|<input[^>]*name="[^"]+"[^>]*>|<select[^>]*name="[^"]+"', h)[:30]: print("F",m[:200])
for m in sorted(set(re.findall(r'href="(/[^"]{1,80})"', h)))[:60]: print("L",m)
for q in ["Moon Girl and Devil Dinosaur","The Fourth Doctor"]:
    for pat in ["https://scry.cl/?nombre={}","https://scry.cl/search?nombre={}","https://scry.cl/cartas?q={}","https://scry.cl/?q={}"]:
        s,u,h=g(pat.format(urllib.parse.quote(q)))
        print("TRY",pat,s,u,len(h), "hit" if "Moon Girl" in h or "Fourth Doctor" in h else "")
