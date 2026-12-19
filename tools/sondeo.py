"""Sondeo: scry.cl endpoints."""
import re, urllib.request, urllib.parse, json
H={"User-Agent":"Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/120 Safari/537.36","Accept-Language":"es-CL"}
def g(u):
    try:
        r=urllib.request.urlopen(urllib.request.Request(u,headers=H),timeout=30); return r.status, r.geturl(), r.read().decode("utf-8","replace")
    except Exception as e: return str(e),u,""
_,_,h=g("https://scry.cl/")
print("PATHS", sorted(set(re.findall(r'["\'`](/(?:api|card|carta|cards|autocomplete|suggest|s|c)[/?][^"\'`\s]{0,60})', h)))[:40])
for s in re.findall(r'<script[^>]*src="([^"]+)"', h): print("JS", s)
i=h.find('homeSearchTermTab'); print("BLOCK", " ".join(h[i:i+3000].split())[:2500])
