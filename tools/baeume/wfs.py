import json,urllib.request,urllib.parse
U="https://gdi.berlin.de/services/wfs/baumbestand"
x0,x1,n0,n1=390616.5-70,393896.5+70,5819047.5-70,5821047.5+70
for t in ("strassenbaeume","anlagenbaeume"):
    f=[];s=0
    while True:
        q=dict(SERVICE="WFS",VERSION="2.0.0",REQUEST="GetFeature",TYPENAMES="baumbestand:"+t,OUTPUTFORMAT="application/json",SRSNAME="EPSG:25833",BBOX=f"{x0},{n0},{x1},{n1},EPSG:25833",COUNT=5000,STARTINDEX=s,SORTBY="gisid")
        d=json.load(urllib.request.urlopen(U+"?"+urllib.parse.urlencode(q),timeout=50))
        f+=d["features"];s+=5000
        if len(d["features"])<5000:break
    json.dump(f,open(f"roh/{t}.json","w"))
    print(t,len(f),d.get("numberMatched"));print(f[0])
