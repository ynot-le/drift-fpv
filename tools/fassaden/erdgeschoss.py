# erdgeschoss.py <fertig>: legt Laeden, Hauseingaenge und Schaufenster ohne Schrift in ein gemeinsames Bild (9 x 3 Felder von 4 x 4 m)
import sys
from PIL import Image
for k in ('farbe','orm'):
    a=Image.new('RGB',(3072,1024)); [a.paste(Image.open(f'{sys.argv[1]}/{s}_{k}.jpg'),(i*1024,0)) for i,s in enumerate(('laden','eingang','schaufenster'))]
    a.save(f'{sys.argv[1]}/erdgeschoss_{k}.jpg',quality=91,subsampling=0,optimize=True); print(k,a.size)
