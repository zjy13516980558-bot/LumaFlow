"""Native file chooser, bounded media decoding and explicitly started local tint sampling."""
import os,time,threading,ctypes as c,hashlib,re,struct,io,base64
from ctypes import wintypes as wt
from pathlib import Path
from PIL import Image, ImageOps
import numpy as np
import scene_store as store
from light_texture import SIG,HEADER,W,H,MAX,LightMap,MEDIA,ScreenColors

def _decode(path):
    if path.stat().st_size>48*1024*1024:raise ValueError('文件不能超过 48 MB')
    if path.suffix.lower() not in ('.png','.jpg','.jpeg','.gif','.webp','.bmp'):raise ValueError('请选择图片或 GIF')
    with Image.open(path,formats=['PNG','JPEG','GIF','WEBP','BMP']) as im:
        if im.width*im.height>24_000_000:raise ValueError('图片过大，请减小分辨率')
        frames=[];ms=[];used=0;cut=False
        for i in range(MAX+1):
            try:im.seek(i)
            except EOFError:break
            if i==MAX or used+im.width*im.height>180_000_000:
                cut=True;break
            used+=im.width*im.height
            tmp=ImageOps.exif_transpose(im) if i==0 and not getattr(im,'is_animated',False) else im
            tile=tmp.convert('RGBA').resize((W,H),Image.Resampling.LANCZOS)
            black=Image.new('RGB',(W,H));black.paste(tile,mask=tile.getchannel('A'))
            frames.append(black.tobytes())
            stamp=im.info.get('duration',100)
            ms.append(max(20,min(60000,int(stamp or 100))))
        if not frames:raise ValueError('未能读取图片')
    body=HEADER.pack(SIG,len(ms))+struct.pack('<'+'H'*len(ms),*ms)+b''.join(frames)
    token=hashlib.sha256(body).hexdigest()[:32]
    info=dict(id=token,name=path.name[:80],frames=len(ms),duration=sum(ms),cut=cut)
    with store.locked():
        store.atomic(MEDIA/(token+'.lpx'),body,True)
        store.atomic(MEDIA/(token+'.json'),info)
    return info

def choose():
    import webview
    paths=webview.windows[0].create_file_dialog(webview.FileDialog.OPEN,allow_multiple=False,
              file_types=('图片和动图 (*.jpg;*.jpeg;*.png;*.gif;*.webp;*.bmp)',))
    if not paths:return None
    try:return _decode(Path(paths[0]))
    except (OSError,Image.DecompressionBombError) as exc:raise ValueError('无法读取此图片，请改用 PNG、JPG 或 GIF') from exc

def library():
    items=[]
    for f in sorted(MEDIA.glob('*.json'),key=lambda p:p.stat().st_mtime,reverse=True):
        if not re.fullmatch('[a-f0-9]{32}',f.stem):continue
        try:
            d=store.read(f,None,4096)
            if d['id']!=f.stem:continue
            m=LightMap(f.stem)
            buf=io.BytesIO();Image.fromarray(m.frames[0]).save(buf,'PNG')
            items.append(dict(id=f.stem,name=str(d['name'])[:80],frames=len(m.frames),cut=bool(d['cut']),
                              duration=round(m.ends[-1]*1000),thumb=base64.b64encode(buf.getvalue()).decode('ascii')))
        except (OSError,KeyError,ValueError,TypeError,struct.error):continue
    return items

def discard(token):
    if type(token)!=str or not re.fullmatch('[0-9a-f]{32}',token):raise ValueError('无效素材')
    with store.locked():
        for scene in [store.get(),*store.profiles().values()]:
            if any(a['media']==token and a['mode']=='image' for a in scene['layers']):
                raise ValueError('该素材仍被当前灯效或已保存方案使用')
        for ext in ('.lpx','.json'):(MEDIA/(token+ext)).unlink(missing_ok=True)

# Get the primary monitor's average colours directly into a 68 x 20 DIB.
# No full-sized screenshot, disk file, network call or microphone.
G=c.WinDLL('gdi32',use_last_error=True);U=c.WinDLL('user32',use_last_error=True)
P=c.c_void_p;I=c.c_int
for dll,name,out,params in [
    (U,'GetDC',P,[P]),(U,'ReleaseDC',I,[P,P]),(U,'GetSystemMetrics',I,[I]),
    (G,'CreateCompatibleDC',P,[P]),(G,'CreateCompatibleBitmap',P,[P,I,I]),
    (G,'SelectObject',P,[P,P]),(G,'DeleteObject',I,[P]),(G,'DeleteDC',I,[P]),
    (G,'SetStretchBltMode',I,[P,I]),(G,'SetBrushOrgEx',I,[P,I,I,P]),
    (G,'StretchBlt',I,[P,I,I,I,I,P,I,I,I,I,wt.DWORD]),
    (G,'GetDIBits',I,[P,P,wt.UINT,wt.UINT,P,P,wt.UINT])]:
    fn=getattr(dll,name);fn.restype=out;fn.argtypes=params

def average(region):
    width=U.GetSystemMetrics(0);height=U.GetSystemMetrics(1)
    if width<1 or height<1:raise OSError('屏幕不可用')
    src=U.GetDC(None)
    if not src:raise OSError('无法读取显示器')
    dc=bmp=old=None
    try:
        dc=G.CreateCompatibleDC(src);bmp=G.CreateCompatibleBitmap(src,W,H)
        if not dc or not bmp:raise OSError('取色初始化失败')
        old=G.SelectObject(dc,bmp);G.SetStretchBltMode(dc,4);G.SetBrushOrgEx(dc,0,0,None)
        coords={'center':(width//4,height//4,width//2,height//2),'top':(0,0,width,height//3),
                'bottom':(0,height*2//3,width,height//3)}.get(region,(0,0,width,height))
        if not G.StretchBlt(dc,0,0,W,H,src,*coords,0x00CC0020):raise OSError('无法读取屏幕颜色')
        G.SelectObject(dc,old);old=None
        header=c.create_string_buffer(struct.pack('<IiiHHIIiiII',40,W,-H,1,32,0,0,0,0,0,0))
        out=np.empty((H,W,4),dtype='u1')
        if G.GetDIBits(dc,bmp,0,H,out.ctypes.data,header,0)!=H:raise OSError('无法读取色块')
        rgb=out[:,:,2::-1].copy()
        if region=='edge':
            rgb[2:-2,2:-2]=np.linspace(rgb[:2,2:-2].mean(0),rgb[-2:,2:-2].mean(0),H-4).astype('u1')
        return rgb
    finally:
        if old:G.SelectObject(dc,old)
        if bmp:G.DeleteObject(bmp)
        if dc:G.DeleteDC(dc)
        U.ReleaseDC(None,src)

class Capture:
    def __init__(self,bus,sampler=average):
        self.bus=bus;self.thread=None;self.error='';self.sampler=sampler
        self.cancel=threading.Event()
        self.config={'rate':8,'smooth':55,'region':'all'}
    def active(self):return bool(self.thread and self.thread.is_alive() and not self.cancel.is_set())
    def start(self,cfg):
        self.config=cfg.copy()
        if self.active():return
        if self.thread and self.thread.is_alive():raise ValueError('正在停止取色，请稍后再试')
        self.cancel.clear();self.error=''
        self.thread=threading.Thread(target=self._loop,daemon=True)
        self.thread.start()
    def stop(self):
        self.cancel.set()
        if self.thread:self.thread.join(1)
        self.bus.send()
    def _loop(self):
        last=None
        try:
            while not self.cancel.is_set():
                start=time.monotonic()
                cfg=self.config
                pixels=self.sampler(cfg['region']).astype('f')
                if last is not None:pixels+=.0096*cfg['smooth']*(last-pixels)
                last=pixels
                if self.cancel.is_set():break
                self.bus.send(pixels.astype('u1'))
                self.cancel.wait(max(.012,1/cfg['rate']-(time.monotonic()-start)))
        except Exception:self.error='屏幕取色暂停，请确认显示器可用后重试'
        finally:self.bus.send()
