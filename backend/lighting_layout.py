"""Keyboard-only topology extraction, confidence reporting and calibration.

No commands are sent to the device by the discovery / matching functions.
The physical lamp index remains the only output index, even for sparse maps.
"""
from collections import defaultdict
from hashlib import sha256
import math
import json
import re
from statistics import median
from key_layouts import KEYS, LABELS, TEMPLATES, PITCH, FN, VKEYS, usage_of

AUTO = dict(template='auto', order='off', keys={}, points={})
HEX = re.compile(r'[0-9a-f]{24}')
INDEX = re.compile(r'0|[1-9]\d{0,3}')


def digest(obj):
    return sha256(json.dumps(obj, sort_keys=True, allow_nan=False, separators=(',',':')).encode()).hexdigest()[:24]


def valid_point(p):
    return (type(p) in (tuple,list) and len(p)==2 and
            all(type(v) in (int,float) and -4000<=v<=4000 and math.isfinite(v) for v in p))


def descriptor(kind, points, usages, accents=(), mono=False, extra=''):
    n=len(usages)
    if len(points)!=n or not 1<=n<=4096:
        raise ValueError('键盘灯珠数量无效')
    pts = [tuple(round(x,3) for x in p) if valid_point(p) else None for p in points]
    use = [k if k in KEYS else 0 for k in usages]
    aux=sorted(set(i for i in accents if 0 <= i < n and not use[i]))
    sig=digest([kind,pts,use,aux,bool(mono),extra])
    return dict(kind=kind,points=pts,usages=use,aux=aux,mono=bool(mono),signature=sig)


def windows(lamps):
    from winrt.windows.system import VirtualKey
    n=lamps.lamp_count
    if not 1<=n<=4096:
        raise ValueError('动态照明返回的灯珠数量无效')
    points,uses,aux=[None]*n,[0]*n,set()
    mono=[]
    for i in range(n):
        try:
            entry=lamps.get_lamp_info(i)
            pos=entry.position
            if valid_point((pos.x,pos.y)):
                points[i]=(pos.x*1000,pos.y*1000)
            flags=int(entry.purposes)
            if flags and not flags & 1:
                aux.add(i)
            levels=(entry.red_level_count,entry.green_level_count,entry.blue_level_count)
            if all(type(c) is int for c in levels):
                mono.append(max(levels)<=1)
        except (OSError,ValueError,TypeError,AttributeError,OverflowError):
            pass
    if getattr(lamps,'supports_virtual_keys',False):
        for vk,usage in VKEYS.items():
            try:
                for idx in lamps.get_indices_for_key(VirtualKey(vk)):
                    if type(idx) is int and 0<=idx<n and uses[idx]==0:
                        uses[idx]=usage
                        aux.discard(idx)
            except (ValueError,TypeError,AttributeError,OverflowError,OSError):
                continue
    # VK_RETURN does not distinguish the two Return keys. A far-right Return
    # next to a confirmed number pad is the keypad Enter.
    returns=[i for i,u in enumerate(uses) if u==40 and points[i]]
    pad=[points[i][0] for i,u in enumerate(uses) if 89<=u<=99 and points[i]]
    if len(returns)==1 and n<=25 and len(pad)>=4 and set(uses)<={0,40,*TEMPLATES['pad']}:
        uses[returns[0]]=88
    if len(returns)>1 and len(pad)>=3:
        for i in returns:
            if points[i][0]>median(pad)+PITCH*.4:
                uses[i]=88
    return descriptor('windows',points,uses,aux,bool(mono and all(mono)))


def openrgb(device):
    leds=device.leds
    n=len(leds)
    if not 1<=n<=4096:
        raise ValueError('OpenRGB 返回的灯珠数量无效')
    names=[str(getattr(x,'name','') or '')[:120] for x in leds]
    uses=[usage_of(s) for s in names]
    aux={i for i,s in enumerate(names) if not uses[i] and re.search(
        r'logo|strip|ambient|underglow|lightbar|edge light|indicator|status|侧灯|灯带',s,re.I)}
    pts=[None]*n
    xoff,offset=0.,0
    for zone in getattr(device,'zones',[]) or []:
        subset=list(getattr(zone,'leds',[]) or [])
        zlen=len(subset) or (n if len(device.zones)==1 else 0)
        zids=[]
        for j in range(zlen):
            idx=getattr(subset[j],'id',None) if subset else None
            zids.append(idx if type(idx) is int and 0<=idx<n else offset+j)
        offset+=zlen
        if re.search(r'logo|strip|underglow|lightbar|indicator|ambient|侧灯|灯带',str(getattr(zone,'name','')),re.I):
            aux.update(i for i in zids if i<n and not uses[i])
        matrix=getattr(zone,'matrix_map',None)
        if not matrix or not zids:
            continue
        entries=[(x,y,i) for y,row in enumerate(matrix) for x,i in enumerate(row)
                 if type(i) is int and 0<=i<n and i!=0xffffffff]
        if not entries:continue
        # The protocol uses zone-local indexes. Some controllers supply global
        # values. Accept the latter when a local interpretation is impossible.
        absolute=any(i>=zlen for _,_,i in entries) and {i for _,_,i in entries}<=set(zids)
        coords=defaultdict(list)
        for x,y,i in entries:
            idx=i if absolute else zids[i] if i<zlen else n
            if idx<n:
                coords[idx].append((x,y))
        if not coords:continue
        x0=min(x for x,_,_ in entries)
        for idx,cells in coords.items():
            xs,ys=zip(*cells)
            pts[idx]=((sum(xs)/len(xs)-x0+xoff)*PITCH,sum(ys)/len(ys)*PITCH)
        xoff+=max(x for x,_,_ in entries)-x0+1.5
    return descriptor('openrgb',pts,uses,aux,extra=digest(names))


def validate_edit(value,n):
    if type(value)!=dict or value.keys()-AUTO.keys():
        raise ValueError('校准字段无效')
    v={**AUTO,**value}
    if (not isinstance(v['template'],str) or v['template'] not in ('auto',*TEMPLATES) or
        v['order'] not in ('off','rows','snake','reverse')):
        raise ValueError('配列或灯珠顺序无效')
    for kind in ('keys','points'):
        if type(v[kind])!=dict or len(v[kind])>n:
            raise ValueError('校准数据过多')
        for k,val in v[kind].items():
            if not isinstance(k,str) or not INDEX.fullmatch(k) or int(k)>=n:
                raise ValueError('灯珠序号超出范围')
            if kind=='keys':
                if type(val)!=int or val!=0 and val not in KEYS:
                    raise ValueError('键位无效')
            elif not valid_point(val):
                raise ValueError('灯珠坐标无效')
    return v


def choose(uses,n,has_geometry):
    known=set(uses)-{0}
    if known and known<=set(TEMPLATES['pad']) and (len(known)>=4 or 15<=n<=20):
        return 'pad'
    if len(known)<8 and not has_geometry:
        return 'custom'
    if n<35 and len(known)<15:
        return 'pad' if n==17 and has_geometry else 'custom'
    if n>150 and len(known)<15:
        return 'custom'
    def score(item):
        t,caps=item
        expected=set(caps)
        missing=expected-known
        return (len(known-expected)*4+len(missing)*.34+abs(len(caps)-n)*(.6 if len(known)<30 else .15)
                +(3 if (100 in known or 50 in known)!=t.startswith('iso') and len(known)>=12 else 0))
    return min(((t,c) for t,c in TEMPLATES.items() if t not in ('pad','custom')),key=score)[0]


def sorted_caps(caps,order='rows'):
    rows=defaultdict(list)
    for u,(x,y,w,h) in caps.items():
        rows[round(y-h*.5,2)].append((x,u))
    usages=[]
    for i,row in enumerate(sorted(rows)):
        usages.extend(u for x,u in sorted(rows[row],reverse=(order=='snake' and i%2==1)))
    return usages[::-1] if order=='reverse' else usages


def row_groups(indices,points):
    if not indices:return []
    groups=[]
    for i in sorted(indices,key=lambda k:points[k][1]):
        if not groups or points[i][1]-points[groups[-1][0]][1] > PITCH*.36:
            groups.append([])
        groups[-1].append(i)
    return [sorted(row,key=lambda i:points[i][0]) for row in groups]


def infer(pts,uses,normal,caps):
    """Assign by spatial rows only when shape and existing key anchors agree."""
    if not caps or len(normal)>140:return set()
    ids=[i for i in normal if pts[i] is not None]
    groups=row_groups(ids,pts)
    if len(groups)<4 or len(groups)>10:return set()
    hints={u:((x-w*.5)*PITCH,(y-h*.5)*PITCH) for u,(x,y,w,h) in caps.items()}
    # ISO enter and tall numpad keys are sometimes centred, sometimes aligned
    # to the first or last occupied row.
    matches=[]
    for a in (0,.5,1):
        coords={u:(p[0],p[1]+a*(caps[u][3]-1)*PITCH) for u,p in hints.items()}
        rows=row_groups(list(caps),coords)
        if len(rows)!=len(groups):continue
        mapped={}
        for left,right in zip(groups,rows):
            if len(left)!=len(right):continue
            if any(uses[i] and uses[i]!=u for i,u in zip(left,right)):continue
            if any(pts[j][0]-pts[i][0] < PITCH*.24 for i,j in zip(left,left[1:])):continue
            mapped.update(zip(left,right))
        matches.append(mapped)
    best=max(matches,key=len,default={})
    if len(best)<len(caps)*.57:return set()
    bound=set(uses)
    inferred=set()
    for i,u in best.items():
        if not uses[i] and u not in bound:
            uses[i]=u
            inferred.add(i);bound.add(u)
    return inferred


def _geometry(raw,normal):
    points=list(raw['points'])
    present=[points[i] for i in normal if points[i]]
    if len(set(present))<min(3,len(normal)) or len(present)<2:
        return [None]*len(points)
    # Descriptors in arbitrary coordinate units are given a plausible key pitch.
    if len(present)>15 and raw['kind']=='windows':
        widths=[points[b][0]-points[a][0] for row in row_groups([i for i in normal if points[i]],points)
                for a,b in zip(row,row[1:]) if points[b][0]>points[a][0]]
        if widths and not 10<=median(widths)<=28:
            pitch=max(.001,median(widths))
            points=[(p[0]*PITCH/pitch,p[1]*PITCH/pitch) if p else None for p in points]
    return points


def solve(raw,edit=None):
    """Return a stable device-order model, with evidence for every position."""
    n=len(raw['usages'])
    opts=validate_edit(edit or {},n)
    uses=raw['usages'][:]
    aux=set(raw['aux'])
    for k,val in opts['keys'].items():
        if val:aux.discard(int(k))
    if len(aux)==n:aux.clear()
    normal=[i for i in range(n) if i not in aux]
    pts=_geometry(raw,normal)
    evidence='metric' if raw['kind']=='windows' else 'matrix'
    sources=[evidence if p else '' for p in pts]
    hw=sum(1 for i in normal if pts[i])
    guess=choose(uses,len(normal),hw>=len(normal)*.7)
    if hw>=.7*len(normal) and len(normal)<=140 and len(set(uses)-{0})<len(normal)*.75:
        # A 99-lamp ISO 98 and an ANSI 96 have different row lengths. Prefer
        # physical evidence over a tied key count, even for incomplete maps.
        def matched(name):
            c=TEMPLATES[name]
            if not c or abs(len(c)-len(normal))>4:return -100
            return len(infer(pts,uses[:],normal,c))-2*abs(len(c)-len(normal))
        shape=max(TEMPLATES,key=matched)
        if matched(shape)>max(0,matched(guess)):guess=shape
    t=guess if opts['template']=='auto' else opts['template']
    caps=TEMPLATES[t]
    inferred=infer(pts,uses,normal,caps) if hw else set()
    order=opts['order']
    manual=set()
    if order!='off':
        if not caps or len(normal)!=len(caps):
            raise ValueError('灯珠数和所选配列不一致，请用逐灯校准')
        for i,u in zip(normal,sorted_caps(caps,order)):
            uses[i]=u
            manual.add(i)
            pts[i]=None
    for k,u in opts['keys'].items():
        i=int(k)
        uses[i]=u
        manual.add(i)
    for k,p in opts['points'].items():
        i=int(k)
        pts[i]=tuple(p);sources[i]='manual';manual.add(i)
    offsets=[(pts[i][0]-caps[u][0]*PITCH,pts[i][1]-caps[u][1]*PITCH)
             for i,u in enumerate(uses) if u in caps and pts[i] and i not in aux]
    ox,oy=(map(median,zip(*offsets)) if offsets else (0.,0.))
    for i,u in enumerate(uses):
        if pts[i] is not None:continue
        if u in caps:
            x,y,w,h=caps[u]
            pts[i]=(x*PITCH+ox,y*PITCH+oy)
            sources[i]='manual' if i in manual else 'template'
        elif u and u!=FN and (t=='custom' or i in manual) and (not hw or i in manual):
            cap=TEMPLATES['ansi100'].get(u) or TEMPLATES['iso100'].get(u)
            if cap:
                x,y,_,_=cap
                pts[i]=(x*PITCH+ox,y*PITCH+oy)
                sources[i]='manual' if i in manual else 'template'
    known=[i for i in normal if pts[i]]
    placed=len(known)
    distinct=len({pts[i] for i in known})
    origins=len({uses[i] for i in known if uses[i] not in (0,FN)})
    source=('manual' if manual or opts['template']!='auto' else
            evidence if hw else 'template' if known else 'unknown')
    # A placeholder rail lets a user locate unpositioned lamps. It never
    # participates in spatial rendering until mapped individually.
    unplaced=[i for i,p in enumerate(pts) if not p]
    left=min((p[0] for p in pts if p),default=0)
    bottom=max((p[1] for p in pts if p),default=-PITCH*1.5)+PITCH*1.5
    width=max((p[0] for p in pts if p),default=left)-left
    cols=min(64,max(15,round(width/PITCH)+1,math.ceil(math.sqrt(len(unplaced)*2))))
    for k,i in enumerate(unplaced):
        pts[i]=(left+(k%cols)*PITCH,bottom+(k//cols)*PITCH)
    lamps=[]
    for i,u in enumerate(uses):
        x,y=pts[i]
        w,h=caps.get(u,(0,0,1,1))[2:]
        if sources[i] in ('metric','matrix'):
            # Matrix cells often all have the same pitch (even space bars).
            w,h=1,1
        a=i in aux
        if a:w=h=.56
        lamps.append(dict(id=i,usage=u,zone='ambient' if a else 'key',
                          x_mm=round(x,3),y_mm=round(y,3),w=round(w*PITCH,3),h=round(h*PITCH,3),
                          label=KEYS.get(u,'·' if a else str(i+1)),
                          basis=sources[i] or 'unplaced',
                          binding='manual' if i in manual else 'estimated' if i in inferred else 'reported' if u else 'none'))
    return dict(lamps=lamps,count=n,signature=raw['signature'],source=source,template=t,auto=guess,
                layout=LABELS[t],located=placed,assigned=origins,measured=hw,estimated=len(inferred-manual),
                keys=len(normal),aux=len(aux),mono=raw['mono'],corrected=len(manual),
                spatial=distinct>=2,edit=opts)


def summary(model):
    return {k:v for k,v in model.items() if k not in ('edit','lamps')}


def demo(template):
    if template not in TEMPLATES or not TEMPLATES[template]:
        raise ValueError('没有该示例')
    caps=TEMPLATES[template]
    ids=sorted_caps(caps)
    return descriptor('demo',[None]*len(ids),ids,extra=template)


def catalogue():
    from key_layouts import CODES
    return dict(labels=LABELS,keys=KEYS,codes=CODES,
                templates={k:[[u,*caps[u]] for u in sorted_caps(caps)] for k,caps in TEMPLATES.items()})
