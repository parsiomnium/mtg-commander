"""Sondeo: scry.cl formularios."""
import re, urllib.request
H={"User-Agent":"Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/120 Safari/537.36","Accept-Language":"es-CL"}
h=urllib.request.urlopen(urllib.request.Request("https://scry.cl/",headers=H),timeout=30).read().decode("utf-8","replace")
for m in re.finditer(r'<form[\s\S]{0,600}?>', h): print("FORM", " ".join(m.group(0).split())[:400])
for m in re.finditer(r'<input[\s\S]{0,400}?>', h):
    t=" ".join(m.group(0).split())
    if 'type="text"' in t or 'type="search"' in t or 'search' in t.lower() and 'radio' not in t and 'checkbox' not in t: print("IN", t[:300])
for m in re.findall(r'(?:fetch|action|href)\s*[=(]\s*["\'`]([^"\'`]*(?:search|buscar|card|carta)[^"\'`]*)', h)[:30]: print("U", m)
