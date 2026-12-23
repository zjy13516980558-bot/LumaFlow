"""Run the real editor API behind the headless test page with all writes isolated."""
import sys,os,json,tempfile,shutil,base64
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
sys.path[:0]=[str(ROOT/'backend'),str(ROOT/'backend'/'g610')]
os.chdir(ROOT)
work=ROOT/'preview'
work.mkdir(exist_ok=True)
sandbox=tempfile.TemporaryDirectory(dir=work)
base=Path(sandbox.name)
os.environ['LOCALAPPDATA']=os.environ['APPDATA']=str(base)
from desktop_main import Bridge,page
from desktop_effect import DesktopEffect
from unittest.mock import patch
import scene_store as store
import numpy as np
from copy import deepcopy
# Exercise the same views even on computers with no existing application data.
store.initialise()
standard=store.standard()
fixtures={}
for swatch in store.SWATCHES:
    item=deepcopy(standard)
    item['values'].update(core=swatch['stops'][0][1],edge=swatch['stops'][-1][1],gradient_stops=swatch['stops'])
    fixtures[swatch['label']]=store.validate(store.link_color(item))
if '--preview' in sys.argv and (ROOT/'export/我的灯光方案').is_dir():
    from desktop_exchange import _import
    fixtures={f.stem:_import(f) for f in sorted((ROOT/'export/我的灯光方案').glob('*.light'))}
store.atomic(store.LIBRARY,fixtures)
(work/'panel.html').write_text(page().replace('})();</script></body>','Object.assign(window,{S,flush,editorStatus:status,value});})();</script></body>'),'utf8')
api=Bridge()
api._capture.sampler=lambda region:np.full((20,68,3),[65,252,142],dtype='u1')
state={'owner':('previousGame' if '--preview' in sys.argv else 'originalGame'),'connected':True,'busy':False,'hive':True,'paused':False,'sync':False,'status':'live'}
def life(op):
    if op=='handoff':state['paused']=True
    elif op in ('start','take','off'):
        state['owner']='game' if op=='start' and state['owner']=='game' else 'normal';state['paused']=False
    elif op in ('on','takeGame'):state['owner']='game'
    elif op=='stop':state['owner']='off'
    return '已切换'
from unittest.mock import Mock
api._lighting.snapshot=lambda *a,**kw:dict(state)
api._lighting.change=life
def frame(after):
    return dict(state='live',seq=str(1),rgb=api._preview({}))
api._lighting.bus.read=frame
with patch('desktop_main.startup',return_value={'state':'off','other':True}),patch('desktop_main.old.detected',return_value=True),patch('desktop_main.lighting_devices.change_key',return_value='offline'):
    for line in sys.stdin:
        try:
            task,payload=json.loads(line)
            if task=='stop-test':break
            if task=='test-external':
                doc=store.get()
                doc['idle'].update(mode=payload['mode'])
                store.commit(doc)
                print(json.dumps({'ok':True,'result':'committed'}),flush=True)
                continue
            if task in ('window','prefs','startup','import','media','export','scan','universal') or (task=='mono' and payload.get('op') in ('start','stop')):
                result={'ok':True,'result':{'devices':[],'state':'idle'} if task=='scan' else {}}
            else:result=api.rpc(task,payload)
        except Exception as ex:result={'ok':False,'message':str(ex)}
        print(json.dumps(result,allow_nan=False),flush=True)
api._capture.stop()
sandbox.cleanup()
