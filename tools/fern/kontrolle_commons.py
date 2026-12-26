# Kontrolle Fernsicht (Hilfsskript, Mac mini: cd ~/drift/teufelsberg/fern && ~/drift/venv/bin/python -I <datei>). Liest nur, schreibt höchstens nach roh/commons.
import json, urllib.request, urllib.parse, re, sys
def api(**p):
    p.update(format='json'); u = 'https://commons.wikimedia.org/w/api.php?' + urllib.parse.urlencode(p)
    return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'drift-recherche/1.0'}), timeout=30))
r = api(action='query', list='categorymembers', cmtitle='Category:Views from Teufelsberg', cmlimit=200, cmtype='file|subcat')
m = r['query']['categorymembers']; print(len(m), 'Einträge')
titel = [x['title'] for x in m if x['title'].startswith('File:')]
for x in m:
    if not x['title'].startswith('File:'): print('  Unterkategorie', x['title'])
out = []
for i in range(0, len(titel), 40):
    q = api(action='query', titles='|'.join(titel[i:i + 40]), prop='imageinfo', iiprop='url|size|extmetadata|commonmetadata', iiurlwidth=2400)
    for pg in q['query']['pages'].values():
        ii = pg['imageinfo'][0]; em = ii.get('extmetadata', {})
        desc = re.sub('<[^>]+>', '', em.get('ImageDescription', {}).get('value', ''))[:140].replace('\n', ' ')
        lic = em.get('LicenseShortName', {}).get('value', ''); art = re.sub('<[^>]+>', '', em.get('Artist', {}).get('value', ''))[:40]
        cm = {d['name']: d['value'] for d in ii.get('commonmetadata', []) if isinstance(d.get('value'), (str, int, float))}
        fl = cm.get('FocalLength', ''); fl35 = cm.get('FocalLengthIn35mmFilm', '')
        out.append(dict(t=pg['title'], w=ii['width'], h=ii['height'], thumb=ii.get('thumburl'), url=ii['url'], lic=lic, art=art, desc=desc, fl=fl, fl35=fl35, cam=cm.get('Model', ''), datum=cm.get('DateTimeOriginal', '')))
json.dump(out, open('roh/commons/liste.json', 'w'), ensure_ascii=False, indent=1)
for o in out: print(f"{o['t'][:70]:70s} {o['w']}x{o['h']} {o['lic'][:12]:12s} f={o['fl']} f35={o['fl35']} | {o['desc'][:90]}")
