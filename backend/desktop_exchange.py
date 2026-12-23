"""Read selected local lighting preferences from Hive and exchange data-only presets."""
import json,os,re,struct,hashlib,zipfile
from pathlib import Path
from copy import deepcopy
import webview
import scene_store as store
from light_texture import HEADER,SIG,MAX,BYTES

def hive_settings(chip):
    source=Path(os.environ['APPDATA'])/'MelGeek/mghive/default/syncLight'
    out={}
    def data(name):
        try:
            table=store.read(source/(name+'.json'),{},4000000)
            obj=table.get(chip,{}) if isinstance(table,dict) else {}
            return obj if isinstance(obj,dict) else {}
        except (ValueError,OSError,TypeError):return {}
    music=data('rhythmSyncLight')
    def num(name,default,lo=0,hi=100):
        v=music.get(name,default)
        return round(max(lo,min(v,hi))) if type(v) in (int,float) else default
    def col(name,default):
        v=music.get(name,default)
        return v.upper() if store.color(v) else default
    movie=data('desktopSyncLight')
    if music:
        idx=num('currentEffectIndex',0,0,3)
        colors=[[col('spectrumStartColor','#E957A3'),col('spectrumStartColor','#E957A3'),col('spectrumEndColor','#9093FF')],
                [col('centerColor'+str(k),'#23DEFF') for k in (0,1,2)],[col('beatSpotColor','#FCC228')]*3,
                [col('kaleidoPrimaryColor','#6E87FD'),col('kaleidoSecondaryColor','#EE67C5'),col('kaleidoPrimaryColor','#6E87FD')]]
        out['music']=dict(style=['spectrum','diffuse','fireworks','kaleido'][idx],direction=['up','down','both'][num('frequencyDirection',0,0,2)],
                          colors=colors[idx],arms=num('kaleidoPetalCount',6,1,16),size=num('beatRadiusScaleValue',50),random=bool(num('beatColorMode',0)),custom=True)
        out['values']=dict(music_range=num('expansionRangeValue',92),music_brightness=num(['brightnessValue','centerBrightnessValue','brightnessValue','kaleidoBrightnessValue'][idx],80),
                           music_sensitivity=num('beatSensitivityValue' if idx==2 else 'centerSensitivityValue',65))
    if movie:
        def percent(field):
            val=movie.get(field,50)
            return max(0,min(100,round(val))) if type(val) in (int,float) else 50
        out['movie']=dict(brightness=percent('brightnessValue'),speed=percent('movieSpeedValue'))
    return out

def export_scene():
    dest=webview.windows[0].create_file_dialog(webview.FileDialog.SAVE,save_filename='我的灯效.light',file_types=('灯光方案 (*.light)',))
    if not dest:return None
    path=Path(dest if isinstance(dest,str) else dest[0])
    if path.suffix.lower()!='.light':
        path=path.with_suffix('.light')
        if path.exists():raise ValueError('文件名已存在，请换一个名称')
    if path.is_symlink():raise ValueError('请直接选择普通文件')
    import io
    data=io.BytesIO()
    scene=store.get()
    tokens={a['media'] for a in scene['layers'] if a['mode']=='image' and a['media']}
    with zipfile.ZipFile(data,'w',zipfile.ZIP_DEFLATED) as z:
        z.writestr('scene.json',json.dumps(scene,ensure_ascii=False).encode())
        for token in tokens:
            f=store.MEDIA/(token+'.lpx')
            if not f.is_file() or f.stat().st_size>MAX*(BYTES+2)+8:raise ValueError('方案中的图片不可用')
            z.writestr(token+'.lpx',f.read_bytes())
    store.atomic(path,data.getvalue(),True)
    return path.name

def _import(path):
    if path.stat().st_size>4000000:raise ValueError('方案包过大')
    if path.suffix.lower()!='.light':raise ValueError('请选择 .light 文件')
    blobs={}
    try:
        with zipfile.ZipFile(path) as z:
            if len(z.infolist())>4 or z.getinfo('scene.json').file_size>131072:raise ValueError('方案格式不正确')
            s=store.validate(json.loads(z.read('scene.json').decode('utf8')))
            needed={a['media'] for a in s['layers'] if a['mode']=='image' and a['media']}
            for token in needed:
                member=token+'.lpx'
                if z.getinfo(member).file_size>MAX*(BYTES+2)+8:raise ValueError('灯图过大')
                buf=z.read(member)
                sig,n=HEADER.unpack_from(buf)
                if sig!=SIG or not 0<n<=MAX or len(buf)!=8+n*(BYTES+2) or hashlib.sha256(buf).hexdigest()[:32]!=token:raise ValueError('灯图无效')
                ms=struct.unpack_from('<'+'H'*n,buf,8)
                if min(ms)<20:raise ValueError('灯图帧率无效')
                blobs[token]=(buf,dict(id=token,frames=n,name='导入素材 '+token[:5],duration=sum(ms),cut=False))
    except (KeyError,TypeError,struct.error,zipfile.BadZipFile,OSError,ValueError) as e:raise ValueError('无法读取此灯光方案') from e
    with store.locked():
        for token,(buf,info) in blobs.items():
            store.atomic(store.MEDIA/(token+'.lpx'),buf,True)
            meta=store.MEDIA/(token+'.json')
            if not meta.exists():store.atomic(meta,info)
    return s

def import_scene():
    chosen=webview.windows[0].create_file_dialog(webview.FileDialog.OPEN,allow_multiple=False,file_types=('灯光方案 (*.light)',))
    return _import(Path(chosen[0])) if chosen else None
