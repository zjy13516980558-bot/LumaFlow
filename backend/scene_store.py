"""Per-user, atomic, data-only lighting documents. GPL-3.0, 2026-12-23."""
from pathlib import Path
from tempfile import NamedTemporaryFile
from copy import deepcopy
from contextlib import contextmanager
import json, os, re, time
from made90_settings import SETTINGS_FILE, restore_snapshot, valid, color, DEFAULTS
from made90_base import _check, DEFAULT as FLOOR
from made90_ipc import Mutex
from catalog import MODES, PALETTES, MUSICAL
from interactions import MOTIONS
import floor_motion

HOME = SETTINGS_FILE.parent
OLD = Path(os.environ['LOCALAPPDATA']) / 'MADE90-Lighting'
CURRENT, LIBRARY = HOME/'scene.json', HOME/'library.json'
MEDIA, PAUSE = HOME/'media',HOME/'give-to-hive.json'
SWATCHES=json.loads((Path(__file__).with_name('panel')/'palettes.json').read_text('utf8'))

def read(path, default=None, limit=1024*1024):
    try:
        with path.open('rb') as f:
            data=f.read(limit+1)
        if len(data)>limit:raise ValueError('文件过大')
        return json.loads(data.decode('utf-8-sig'))
    except FileNotFoundError:return deepcopy(default)

def atomic(path, value, raw=False):
    path.parent.mkdir(parents=True,exist_ok=True)
    data=value if raw else json.dumps(value,ensure_ascii=False,allow_nan=False,indent=1).encode('utf8')
    with NamedTemporaryFile(dir=path.parent,prefix='.partial-',delete=False) as tmp:
        out=Path(tmp.name)
        try:
            tmp.write(data);tmp.flush();tmp.close()
            for i in range(5):
                try:
                    os.replace(out,path)
                    return
                except PermissionError:
                    if i==4:raise
                    time.sleep(.025)
        finally:
            tmp.close()
            out.unlink(missing_ok=True)

@contextmanager
def locked():
    lock=Mutex('Desktop.Scene.Files.1')
    try:
        with lock.locked():yield
    finally:lock.close()

def layer(index=0):
    return dict(on=False,mode=('aurora','comet','twinkle')[index],zone=('all','ambient','key')[index],
                pixels=[],paint={},opacity=(64,80,52)[index],blend=('normal','lighten','screen')[index],
                amount=75,speed=(30,47,27)[index],scale=50,width=38,x=50,y=50,angle=0,
                reverse=False,saturation=100,hue=0,arms=5,scheme=('极光','月白','玫瑰')[index],
                colors=['#EB63A9','#734CF1','#5AD3FF'],media='',zoom=100,panx=50,pany=50)

def floor(raw):
    if not isinstance(raw,dict):raw={}
    name=raw.get('mode',FLOOR['mode'])
    require(type(name)==str and name in floor_motion.MODES,'底光样式')
    base={k:raw.get(k,d) for k,d in FLOOR.items()}
    if name in floor_motion.DYNAMIC:base['mode']='solid'
    v=_check(base)
    v['mode']=name
    for k,d in floor_motion.EXTRA.items():v[k]=raw.get(k,d)
    require(color(v['accent']) and type(v['auto_accent'])==bool and type(v['reverse'])==bool
            and type(v['density'])==int and 0<=v['density']<=100,'底光动效')
    v['outward_wave']=raw.get('outward_wave',True)
    if type(v['outward_wave'])!=bool:raise ValueError('水波设置无效')
    if raw.get('enabled',True) is False:v['brightness']=0
    return v

def scene(values=None,idle=None):
    return dict(values=restore_snapshot(values or {}),idle=floor(idle or {}),key_level=100,
                layers=[layer(j) for j in range(3)],audio=dict(style='native',direction='up',range='all',
                colors=['#62DBFF','#AB62FF','#FE558C'],arms=8,size=48,twist=42,random=False,custom=False),
                screen=dict(region='all',rate=8,smooth=55),
                interaction=dict(key='native',mouse='native'))

def require(ok,label='参数'):
    if not ok:raise ValueError(label+'无效，请检查后重试')

def validate(doc):
    template=scene()
    require(type(doc)==dict,'方案')
    if 'interaction' not in doc:
        # A v1 .light file keeps the exact original wave, heat and linear modes.
        doc=dict(doc,interaction=template['interaction'])
    require(doc.keys()==template.keys(),'方案')
    style=doc['interaction']
    require(type(style)==dict and style.keys()=={'key','mouse'} and
            type(style['key'])==str and style['key'] in ('native',*MOTIONS) and
            type(style['mouse'])==str and style['mouse'] in ('native','follow',*MOTIONS),'互动样式')
    require(type(doc['values'])==dict and doc['values'].keys()==DEFAULTS.keys() and all(valid(k,v) for k,v in doc['values'].items()),'水波参数')
    check=deepcopy(doc)
    check['values']=restore_snapshot(doc['values'])
    require(type(doc['idle'])==dict and not doc['idle'].keys()-floor({}).keys()
            and not floor({}).keys()-doc['idle'].keys()-floor_motion.EXTRA.keys(),'底光')
    check['idle']=floor(doc['idle'])
    def integer(n,l=0,h=100):return type(n)==int and l<=n<=h
    def colors(cs):return type(cs)==list and len(cs)==3 and all(color(c) for c in cs)
    require(integer(doc['key_level']),'键区亮度')
    require(type(doc['layers'])==list and len(doc['layers'])==3,'图层')
    for a in doc['layers']:
        require(type(a)==dict and a.keys()==layer().keys(),'灯效层')
        require(type(a['on'])==bool and type(a['reverse'])==bool and type(a['mode'])==str and a['mode'] in MODES,'效果')
        require(a['zone'] in ('all','key','ambient','custom') and a['blend'] in ('normal','add','screen','lighten','multiply'),'区域或混合模式')
        require(type(a['pixels'])==list and len(a['pixels'])<=298 and all(integer(i,0,297) for i in a['pixels']),'灯珠')
        require(type(a['paint'])==dict and len(a['paint'])<=298 and all(type(p)==str and re.fullmatch(r'(?:0|[1-9]\d{0,2})',p) and int(p)<298 and color(v) for p,v in a['paint'].items()),'逐键上色')
        require(a['scheme'] in [*PALETTES,'单色','双色','自定义','跟随水波','随机'] and colors(a['colors']),'配色')
        require(all(integer(a[x]) for x in ('opacity','speed','scale','amount','width','x','y','panx','pany')) and
                integer(a['saturation'],0,200) and integer(a['hue'],0,360) and integer(a['angle'],0,360) and
                integer(a['zoom'],25,400) and integer(a['arms'],1,16),'灯效参数')
        require(type(a['media'])==str and re.fullmatch(r'(?:[a-f0-9]{32})?',a['media']),'图片')
    a=doc['audio']
    require(type(a)==dict and a.keys()==template['audio'].keys() and a['style'] in ['native',*MUSICAL] and
            a['direction'] in ('up','down','both') and a['range'] in ('all','key','ambient') and
            colors(a['colors']) and integer(a['arms'],1,16) and integer(a['size']) and integer(a['twist']) and
            type(a['random'])==bool and type(a['custom'])==bool,'音乐')
    s=doc['screen']
    require(type(s)==dict and s.keys()==template['screen'].keys() and s['region'] in ('all','edge','center','top','bottom') and
            integer(s['rate'],1,15) and integer(s['smooth']),'同步')
    return check

def standard():
    v=restore_snapshot({'gradient_stops':SWATCHES[3]['stops'],'touch_speed':50,'mouse_speed':50,
       'touch_range':161,'mouse_range':106,'mouse_clicks':True,'mouse_shape':'spot',
       'mouse_brightness':95,'ambient_brightness':65,'music_brightness':0,'music_mode':'spectrum'})
    return scene(v,dict(brightness=14,color=SWATCHES[3]['color'],follow_profile=True,depth=7,period_seconds=5))

def link_color(doc):
    if doc['idle']['follow_profile']:
        stops=doc['values']['gradient_stops']
        doc['idle']['color']=next((x['color'] for x in SWATCHES if x['stops']==stops),stops[0][1])
    return doc

def original():
    vals=read(OLD/'settings.json',None)
    idle=read(OLD/'idle-light.json',{})
    try:current=scene(vals,idle) if vals else standard()
    except (ValueError,KeyError,TypeError):current=standard()
    items=read(OLD/'profiles.json',{},4*1024*1024)
    profiles={}
    if isinstance(items,dict):
        for k,v in list(items.items())[:250]:
            if 0<len(k)<=48 and isinstance(v,dict):
                profiles[k]=link_color(scene(v,current['idle']))
    return current,profiles

def _prior_documents():
    previous=HOME.parent/'made90-v2'
    if previous==HOME or not (previous/'scene.json').is_file():previous=HOME.parent/'made90'
    if not (previous/'scene.json').is_file():
        return original()
    # First launch only. Leave the prior versions and their private media untouched.
    d=validate(read(previous/'scene.json',None,131072))
    old=read(previous/'library.json',{},32*1024*1024)
    require(type(old)==dict,'原方案库')
    p={key:validate(value) for key,value in old.items()}
    folder=previous/'media'
    if folder.is_dir() and not folder.is_symlink() and not os.path.isjunction(folder):
        for f in folder.iterdir():
            target=MEDIA/f.name
            if (not target.exists() and not f.is_symlink() and f.is_file() and
                    re.fullmatch('[0-9a-f]{32}[.](json|lpx)',f.name) and
                    f.stat().st_size<=(4096 if f.suffix=='.json' else 1000000)):
                atomic(target,f.read_bytes(),True)
    return d,p

def initialise():
    with locked():
        if not CURRENT.exists() or not LIBRARY.exists():
            d,p=_prior_documents()
            if not CURRENT.exists():atomic(CURRENT,validate(d))
            if not LIBRARY.exists():atomic(LIBRARY,p)
        for k,sub in [('G610-Lighting','g610'),('Yaogan-Lighting','generic')]:
            folder=OLD.parent/k
            files=('settings.json','profiles.json') if sub=='g610' else tuple(p.name for p in folder.glob('*.json') if re.fullmatch('(windows|openrgb|via)-[0-9a-f]{20}.json',p.name))
            for file in files:
                dest=HOME.parent/sub/file
                if (folder/file).is_file() and not dest.exists():
                    try:atomic(dest,read(folder/file))
                    except (OSError,ValueError):pass

def get():
    return validate(read(CURRENT,standard(),131072))

def commit(doc):
    s=validate(doc)
    with locked():atomic(CURRENT,s)
    return s

def update_values(patch):
    from made90_settings import merge
    require(type(patch)==dict and all(valid(k,v) for k,v in patch.items()))
    with locked():
        s=get()
        s['values']=merge(s['values'],patch)
        if patch.keys() & {'core','edge','gradient_stops'}:link_color(s)
        atomic(CURRENT,validate(s))
        return s['values']

def profiles():
    data=read(LIBRARY,{},32*1024*1024)
    require(isinstance(data,dict),'方案库')
    return data

def rename_ok(name):
    require(type(name)==str and 0<len(name.strip())<=48 and not any(ord(c)<32 for c in name),'名称')
    return name.strip()

def profile(action,name='',other=''):
    with locked():
        data=profiles()
        if action=='list':return data
        name=rename_ok(name)
        if action in ('save','overwrite'):
            if name in data and action=='save':raise ValueError('方案已存在，请换个名称')
            if name not in data and len(data)>=300:raise ValueError('方案库已满')
            data[name]=get()
        elif name not in data:raise ValueError('未找到方案')
        elif action=='apply':
            s=validate(data[name])
            atomic(CURRENT,s)
            return s
        elif action=='rename':
            other=rename_ok(other)
            if other in data:raise ValueError('名称已存在')
            data={other if k==name else k:v for k,v in data.items()}
        elif action=='delete':del data[name]
        else:raise ValueError('不支持此操作')
        atomic(LIBRARY,data)
        return data

def paused():
    try:return read(PAUSE,False,256) is True
    except (ValueError,OSError):return False

def set_pause(value):
    require(type(value)==bool)
    if paused()!=value:atomic(PAUSE,value)
