"""Which layer controls change light output? Compare actual frames on a varied fixture."""
from pathlib import Path
import os, sys, tempfile
from copy import deepcopy
from types import SimpleNamespace
import numpy as np
root=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(root/'backend'),str(root/'backend/g610')]
import catalog,scene_store as db
from recipes import Surface,Recipe
from made90_effect import read_geometry
from desktop_effect import DesktopEffect

def inventory():
    with tempfile.TemporaryDirectory() as temp:
        os.environ['APPDATA']=temp
        lamps=read_geometry()[1]
    s=db.standard()
    s['layers'][0].update(on=True,mode='emission')
    fx=DesktopEffect(lamps,s)
    fx.press(10,3.91);fx.press(15,4.18)
    fx.spectral=np.array([.325,.52,.21])
    fx.energy=.53
    fx.attacks=[(4.12,.46)]
    g=Surface(lamps)
    raw=db.layer()
    raw.update(scheme='自定义',angle=29,x=38,y=57,amount=88)
    values=dict(angle=88,x=53,y=74,scale=87,width=69,arms=9,speed=62,reverse=True)
    groups={k:[] for k in values}
    def sample(mode,**kw):
        d=dict(raw,mode=mode,**kw)
        r=Recipe(g,d,s['values']['gradient_stops'])
        return np.array([r.render(t,fx,None) for t in [0.,.31,.63,1.37,2.12,3.14,3.97,4.20,4.34,4.51,4.71,6.27,9.5,15.3]])
    for mode in sorted(catalog.MODES-{'image','paint','screen'}):
        rendering=sample(mode)
        for k,v in values.items():
            if np.max(np.abs(rendering-sample(mode,**{k:v})))>.0001:groups[k].append(mode)
    return groups
if __name__=='__main__':
    modes=catalog.MODES-{'image','paint','screen'}
    for k,v in inventory().items():
        missing=len(v)>50
        print(k,len(v),'except' if missing else 'only',' '.join(sorted(modes-set(v) if missing else v)))
