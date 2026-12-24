"""LumaFlow · 光序. Independent desktop keyboard lighting editor. GPL-3.0."""
import sys,os,time,threading,base64,ctypes,math,json
from pathlib import Path
from contextlib import suppress
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'g610'))
import webview
import lighting_studio as old
import lighting_worker as generic
import lighting_devices
import map_panel,lighting_layout,floor_motion
import made90_panel, g610_panel, g610_effect, g610_settings
from desktop_device import Device,startup
from desktop_effect import DesktopEffect
import catalog, scene_store as store
from interactions import MOTIONS
import light_assets as assets
from light_texture import ScreenColors
from desktop_exchange import hive_settings,import_scene,export_scene
from shared import game_signals as sig

def asset_root():
    return ROOT if (ROOT/'ui').is_dir() else ROOT.parent

def page():
    ui=asset_root()/'ui'
    html=(ui/'index.html').read_text('utf8')
    css='\n'.join((ui/n).read_text('utf-8-sig') for n in ('base.css','controls.css','pages.css','interact.css','luma.css'))
    js='\n'.join((ui/n).read_text('utf-8-sig') for n in ('icons.js','board.js','kit.js','interact.js','floor.js','pages.js','mapped.js','calibration.js','events.js','app.js'))
    return html.replace('/* APP_CSS */',css).replace('/* APP_JS */',js)

def screen_source(scene):
    return any(f['on'] and f['mode']=='screen' and f['opacity'] for f in scene['layers'])

class Bridge:
    def __init__(self):
        store.initialise()
        self._lighting=Device()
        self._screen=ScreenColors()
        self._capture=assets.Capture(self._screen)
        self._maps=map_panel.Panel()
        self._mono=g610_panel.Panel()
        self._doc=store.get()
        self._fx=DesktopEffect(self._lighting.lamps,self._doc,self._screen)
        self._mono_fx=g610_effect.Effect(self._mono._lamps)
        self._mono_fx.configure(g610_settings.read_settings())
        self._guard=threading.RLock()
        self._noise=0.
        self._next_beat=0.
        self._stamp=store.CURRENT.stat().st_mtime_ns
        self._last_preview=0
        self._last_link=0
        self._original_status={}
        self._version=0

    def _status(self,force=False):
        state=self._lighting.snapshot(force)
        if (state['paused'] or state['sync']) and self._capture.active():self._capture.stop()
        if force or time.monotonic()-self._last_link>5:
            self._original_status={'present':old.detected('g610')}
            self._hardware=lighting_devices.change_key()
            self._last_link=time.monotonic()
        state.update(hardware=getattr(self,'_hardware',''),capturing=self._capture.active(),screenError=self._capture.error,
                     mono=dict(self._original_status,running=self._mono.running(),state=self._mono.frame()['state']),
                     version=self._stamp)
        # Report disk changes made by the CLI or a second window. Keep the
        # loaded document's own stamp for optimistic concurrency checks.
        state['version']=str(store.CURRENT.stat().st_mtime_ns)
        return state

    def _receive(self,scene):
        with self._guard:
            self._doc=scene
            self._fx.apply(scene)
            self._capture.config=scene['screen'].copy()
            if not screen_source(scene) and self._capture.active():self._capture.stop()
            self._stamp=store.CURRENT.stat().st_mtime_ns
        return dict(scene=scene,version=str(self._stamp))

    def _boot(self):
        current=self._status(True)
        current['version']=str(self._stamp)
        return dict(doc=self._doc,settings=current,library=store.profiles(),swatches=store.SWATCHES,
                    open_interactions='--interactions' in sys.argv[1:],open_devices='--devices' in sys.argv[1:],open_floor='--floor' in sys.argv[1:],
                    layouts=lighting_layout.catalogue(),floors=floor_motion.MODES,
                    prefs=store.read(store.HOME.parent/'appearance.json',{},1024),
                    palettes=catalog.PALETTES,groups=catalog.CATALOG,motions=MOTIONS,default=store.standard(),models=['made90','g610'],
                    startup={d:startup(d) for d in ('made90','g610')},hivePrefs=hive_settings(self._lighting.chip),
                    mono=self._mono.state(),monoList=self._mono.profile('list'),assets=assets.library(),
                    lamps=store.read(ROOT/'panel'/'lamps.json'),monoLamps=self._mono._lamps)

    def _preview(self,p):
        with self._guard:
            fx=self._mono_fx if p.get('mono') else self._fx
            t=time.monotonic()
            if self._last_preview and t-self._last_preview>6:self._next_beat=0.
            self._last_preview=t
            if p.get('key') and type(p['key'])==int:fx.press(p['key'],t)
            if p.get('button') in ('left','right'):fx.click(p['button'],t)
            if p.get('beat'):self._noise=t+3.2
            sound=p.get('music') or self._noise>t
            if sound:
                low=.04+.34*(.5+.5*math.cos(t*10.8))**4
                mids=.015+.22*(.5+.5*math.cos(t*8.5+.6))
                high=.017+.17*(.5+.5*math.cos(t*12+1.7))**2
                hit=[(t,.86)] if t>=self._next_beat else []
                if hit:self._next_beat=t+.58
                values=fx.frame(t,(low+mids+high)/3.,hit,(low,mids,high),(low,mids,high))
            else:values=fx.frame(t,0.)
            b=bytes(values) if p.get('mono') else b''.join(bytes(col) for col in values)
            return base64.b64encode(b).decode()

    def _handle(self,method,p):
        if method=='boot':return self._boot()
        if method=='prefs':
            if p.get('theme') not in ('light','dark','auto') or p.get('keycap') not in ('dark','light'):raise ValueError('无效外观')
            return store.atomic(store.HOME.parent/'appearance.json',dict(theme=p['theme'],keycap=p['keycap']))
        if method=='status':return self._status(bool(p.get('scan')))
        if method=='frame':
            if p.get('mono'):return self._mono.frame(str(p.get('after','')))
            return self._lighting.bus.read(str(p.get('after','')))
        if method=='preview':return self._preview(p)
        if method=='window':
            if p['op']=='close':
                if self._lighting.lock.locked():raise ValueError('请等待切换完成')
                self._capture.stop()
                return webview.windows[0].destroy()
            return self._mono.window_action(p['op'])
        if method=='output':
            if p['op'] in ('handoff','pause','stop'):self._capture.stop()
            message=self._lighting.change(p['op'])
            return dict(message=message,status=self._status(True))
        if method=='startup':
            if p['device'] not in ('made90','g610') or type(p.get('on'))!=bool:raise ValueError('无效自启动请求')
            return startup(p['device'],p['on'])
        if method=='save':
            with self._guard,store.locked():
                if p.get('version') and p['version']!=str(store.CURRENT.stat().st_mtime_ns):
                    raise ValueError('设置已在外部更新，请先重新载入')
                v=store.validate(p['doc'])
                store.atomic(store.CURRENT,v)
                return self._receive(v)
        if method=='reload':
            with self._guard,store.locked():
                return self._receive(store.get())
        if method=='profile':
            action=p['op']
            value=store.profile(action,p.get('name',''),p.get('other',''))
            if action=='apply':return self._receive(value)
            return value
        if method=='export':return export_scene()
        if method=='import':
            s=import_scene()
            if s:return dict(doc=s,assets=assets.library())
            return None
        if method=='media':
            if p['op']=='choose':
                selected=assets.choose()
                if not selected:return None
                return dict(selected=selected,assets=assets.library())
            if p['op']=='remove':assets.discard(p['id'])
            return assets.library()
        if method=='capture':
            if p.get('on') is True:
                if not screen_source(self._doc):raise ValueError('请先选择并启用屏幕取色图层')
                if self._status()['paused'] or self._status()['sync']:raise ValueError('请先从 Hive 切回')
                self._capture.start(self._doc['screen'])
            else:self._capture.stop()
            return self._status()
        if method=='mono':
            op=p['op']
            if op=='save':
                self._mono.save(p['values'])
                result=self._mono.state()['values']
                self._mono_fx.configure(result)
                return result
            if op=='start':
                if not old.detected('g610'):raise ValueError('未找到 G610 键盘')
                return self._mono.start_renderer()
            if op=='stop':return self._mono.stop_renderer()
            if op in ('saveProfile','apply','delete','list'):
                result=self._mono.profile('save' if op=='saveProfile' else op,p.get('name',''))
                if op=='apply':self._mono_fx.configure(result)
                return result
        if method=='scan':return lighting_devices.discover()
        if method=='mapped':return self._maps.call(p,self._doc)
        if method=='universal':return generic.command(p['op'],p.get('id',''),p.get('values'))
        raise ValueError('未知选项')

    def rpc(self,operation,payload=None):
        try:
            if payload is not None and not isinstance(payload,dict):raise ValueError('无效操作')
            return {'ok':True,'result':self._handle(operation,payload or {})}
        except (ValueError,KeyError,OSError,RuntimeError,TimeoutError,TypeError,AttributeError,PermissionError) as e:
            text=str(e)
            if not text or len(text)>180 or 'Traceback' in text:text='未能完成操作，请检查连接或设置'
            return {'ok':False,'message':text}
        except Exception as e:
            return {'ok':False,'message':str(e)[:160] or '灯控正忙，请稍后重试'}

def cli():
    import yaoganctl
    args=sys.argv[1:]
    if len(args)==2 and args[0]=='--worker':
        generic.worker(args[1]);return 0
    try:
        if args and args[0]!='-':
            if len(args)>3:raise ValueError('请使用 JSON 标准输入')
            req=dict(action=args[0],device=args[1] if len(args)>1 else '')
        else:
            raw=sys.stdin.buffer.read(131073)
            if len(raw)>131072:raise ValueError('输入不能超过 128 KiB')
            req=json.loads(raw.decode('utf-8-sig'))
        store.initialise()
        device=Device()
        class Compat(old.Studio):
            def invoke(self,key,method,args):
                if key=='made90':
                    if method=='state':return dict(values=store.get()['values'])
                    if method=='save':return store.update_values(args[0])
                    if method=='start_renderer':device.change('start');return True
                    if method=='stop_renderer':device.change('stop');return True
                return super().invoke(key,method,args)
        action=req['action']
        if action=='scene':out=store.get()
        elif action=='write-scene':out=store.commit(req['scene'])
        elif action=='profile':
            out=store.profile(req.get('op','list'),req.get('name',''),req.get('other',''))
        elif action=='mode':out=device.snapshot()
        elif action=='motions':out=MOTIONS
        elif action=='layouts':out=lighting_layout.catalogue()
        elif action=='floors':out=floor_motion.MODES
        elif action in ('topology','save-map','start-map','locate'):
            panel=map_panel.Panel()
            try:
                target=req.get('device','')
                out=panel.call(dict(op='open',id=target),store.get())
                if action!='topology':
                    opts=req.get('values') or {}
                    out=panel.call(dict(opts,id=target,op={'save-map':'save','start-map':'start','locate':'locate'}[action]))
            finally:panel.close()
        elif action=='frame':out=device.bus.read()
        elif action=='layout':out=store.read(ROOT/'panel'/'lamps.json')
        else:out=yaoganctl.call(Compat(),req)
        print(json.dumps(dict(version=3,ok=True,data=out),allow_nan=False))
        return 0
    except Exception as e:print(json.dumps(dict(version=3,ok=False,error=str(e)[:200])));return 1

def main(*, force_panel=False):
    if not force_panel and (Path(sys.executable).stem.lower()=='lightingctl' or '--cli' in sys.argv):
        if '--cli' in sys.argv:sys.argv.remove('--cli')
        return cli()
    ctypes.windll.user32.SetProcessDPIAware()
    api=Bridge()
    user=ctypes.windll.user32
    # WebView's CSS pixels follow the user's Windows scaling.
    with suppress(Exception):
        dpi=user.GetDpiForSystem()/96.
        if not 1<=dpi<=4:dpi=1.
    if 'dpi' not in locals():dpi=1.
    width=int(user.GetSystemMetrics(0)/dpi)
    height=int(user.GetSystemMetrics(1)/dpi)
    window=webview.create_window('光序 · LumaFlow',html=page(),js_api=api,
              width=min(1248,max(820,width-62)),height=min(866,max(580,height-90)),
              min_size=(750,540),frameless=True,easy_drag=False,
              background_color='#F5F5F7',text_select=False)
    def allow_close():
        if api._lighting.lock.locked():return False
        api._capture.stop()
        api._maps.close()
        return True
    window.events.closing+=allow_close
    webview.start(gui='edgechromium',icon=str(asset_root()/'assets'/'app.ico'),private_mode=True)
    return 0

if __name__=='__main__':
    from desktop_entry import main as start_desktop
    sys.exit(start_desktop())
