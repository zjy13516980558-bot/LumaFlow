"""Draw the desktop launcher's LumaFlow glyph at Windows icon sizes."""
from PIL import Image,ImageDraw,ImageFilter
import numpy as np
from pathlib import Path

def generate():
    n=1024
    y,x=np.mgrid[0:n,0:n]/n
    def mix(a,b,t):
        return np.asarray(a)+(np.asarray(b)-a)*np.clip(t,0,1)[...,None]
    def d(a,b,scale):return np.exp(-((x-a)**2+(y-b)**2)/scale)
    def mask(rect,r):
        m=Image.new('L',(n,n));ImageDraw.Draw(m).rounded_rectangle(rect,r,fill=255);return m
    edge=mask([54,46,970,962],222)
    glow=mask([78,91,946,965],220).filter(ImageFilter.GaussianBlur(22))
    im=Image.new('RGBA',(n,n));im.paste((24,39,78,91),(0,0,n,n),glow)
    background=mix([37,57,111],[11,17,40],.55*y+.5*x)
    background=mix(background,[39,146,237],d(.04,.08,.13)*.8)
    background=mix(background,[111,48,189],d(.89,.92,.17)*.83)
    # L-shaped illuminated keys. The coloured wave moves through all five.
    art=background
    for j in range(5):
        cx=.24+j*.13
        upper=[.225,.365,.45,.375,.284][j]
        lower=[.686,.794,.73,.588,.497][j]
        signed=np.hypot(x-cx,y-np.clip(y,upper,lower))
        bloom=np.exp(-np.maximum(signed-.035,0.)**1.58/.013)
        color=np.array([[83,241,253],[73,171,255],[129,119,255],[216,121,250],[255,168,219]][j])
        art+=bloom[:,:,None]*color*.155
        ink=mix(color,[243,255,255],np.clip((lower-y)/(lower-upper),0,1)*.64)
        art=mix(art,ink,np.clip((.052-signed)*1000+.5,0,1))
    art=Image.fromarray(np.clip(art,0,255).astype('u1')).convert('RGBA')
    g=ImageDraw.Draw(art,'RGBA')
    g.rounded_rectangle([60,52,964,956],216,outline=(210,246,255,90),width=7)
    im.paste(art,(0,0),edge)
    im.resize((256,256),Image.Resampling.LANCZOS).save('assets/app.ico',sizes=[(i,i) for i in (16,20,24,32,40,48,64,128,256)])
if __name__=='__main__':generate()
