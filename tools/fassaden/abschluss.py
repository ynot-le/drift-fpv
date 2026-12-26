import json,sys,os
F=sys.argv[2]; json.dump({s:json.load(open(f'{sys.argv[1]}/{s}.json')) for s in ('altbau','platte','glas','stein','band','ziegel','klassik','raster','rathaus','kirche','bogen','laden','eingang','dom','parkinn','behrens','kaufhaus','rohbau','schaufenster') if os.path.exists(f'{sys.argv[1]}/{s}.json')},open(F+'/fassaden.json','w'),indent=1); print(open(F+'/fassaden.json').read())
