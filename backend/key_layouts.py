"""LumaFlow. Physical keyboard vocabulary, using USB page 7 internally.

Centres and widths are in key units. This catalogue is for matching / user
corrections. LED index order is never assumed to be a keyboard's scan order.
"""
import re
import unicodedata

PITCH = 19.05  # mm, 1u
KEYS, ALIAS, VKEYS, CODES = {}, {}, {}, {}


def token(name):
    name = unicodedata.normalize('NFKC', name).strip().casefold()
    name = re.sub(r'^(?:(?:keyboard|kb|key|kbd|touche|taste|tecla|按键)\s*[:：]\s*|kc_)', '', name)
    # '-' is itself a legend, including in 'Number Pad -'.
    return re.sub(r'[\s_]', '', name)


def add(usage, code, legend, vk, *aliases):
    KEYS[usage] = legend
    CODES[code] = usage
    if vk:
        VKEYS[vk] = usage
    for a in (code, legend, *aliases):
        if a:
            ALIAS.setdefault(token(a), usage)


for n in range(26):
    char = chr(65+n)
    add(4+n, 'Key'+char, char, 65+n)
for n in range(10):
    char = str((n+1) % 10)
    add(30+n, 'Digit'+char, char, ord(char))
for n in range(1, 25):
    add(57+n if n <= 12 else 91+n, 'F'+str(n), 'F'+str(n), 111+n)
add(40,'Enter','Enter',13,'Return','↵','回车','回車','Entr')
add(41,'Escape','Esc',27,'退出')
add(42,'Backspace','⌫',8,'Back','Bksp','Bspc','退格')
add(43,'Tab','Tab',9,'制表')
add(44,'Space','Space',32,'Spacebar','空格')
add(45,'Minus','-',189,'−','Dash','Underscore','Mins')
add(46,'Equal','=',187,'Equals','Plus','+','Eql')
add(47,'BracketLeft','[',219,'LeftBracket','OpenBracket','Lbrc')
add(48,'BracketRight',']',221,'RightBracket','CloseBracket','Rbrc')
add(49,'Backslash','\\',220,'Pipe','Bsls','|')
add(50,'IntlHash','#',0,'NonUSHash','Europe1','Nuhs')
add(51,'Semicolon',';',186,'Colon',':','Scln')
add(52,'Quote',"'",222,'Apostrophe','SingleQuote','Quot')
add(53,'Backquote','~',192,'Grave','Grv','Tilde','Backtick','\u0060')
add(54,'Comma',',',188,'<','Comm')
add(55,'Period','.',190,'Dot','>')
add(56,'Slash','/',191,'ForwardSlash','?','Slsh')
add(57,'CapsLock','Caps',20,'Capital','大写锁定')
add(70,'PrintScreen','Prt',44,'PrtSc','PrtScn','Print','SysRq','Psc','Pscr')
add(71,'ScrollLock','Scr',145,'ScrLk','ScrLck','Slck')
add(72,'Pause','Pause',19,'Pause/Break','PauseBreak','Break','Paus')
for i,(code,label,vk,aliases) in enumerate([
    ('Insert','Ins',45,['插入']),('Home','Home',36,[]),('PageUp','PgUp',33,['Prior']),
    ('Delete','Del',46,['删除']),('End','End',35,[]),('PageDown','PgDn',34,['Next','PgDown']),
    ('ArrowRight','→',39,['Right','RightArrow','箭头右']),('ArrowLeft','←',37,['Left','LeftArrow','箭头左']),
    ('ArrowDown','↓',40,['Down','DownArrow','箭头下']),('ArrowUp','↑',38,['Up','UpArrow','箭头上'])]):
    add(i+73,code,label,vk,*aliases)
add(83,'NumLock','Num',144,'NumberLock','NmLk','NumPadLock','NumberPadLock','NumLk')
for i,(name,label,vk,aliases) in enumerate([
        ('Divide','/',111,['Slash']),('Multiply','×',106,['*','Times','Asterisk']),
        ('Subtract','−',109,['Minus','-']),('Add','+',107,['Plus']),('Enter','↵',0,['Return']),
        *((str(i),str(i),96+i,[]) for i in range(1,10)),('0','0',96,[]),('Decimal','.',110,['Del','Dot','Period'])]):
    use = i+84
    add(use,'Numpad'+name,label,vk)
    for prefix in ('NumberPad','NumPad','Num','NumericKeypad','KeyPad','KP','Pad','小键盘'):
        for alias in (label,name,*aliases):
            ALIAS[token(prefix+alias)] = use
add(100,'IntlBackslash','<>',226,'ISO','ISOBackslash','NonUSBackslash','Europe2','Nubs','OEM102')
add(101,'ContextMenu','Menu',93,'App','Application','Applications','Apps','菜单')
for i,(name,word,extra,vk) in enumerate([('Control','Ctrl',['Ctl'],162),('Shift','Shift',['Sft'],160),
                                       ('Alt','Alt',['Option','Opt'],164),('Meta','Win',['Windows','Gui','Super','Cmd','Command'],91)]):
    for right in (False, True):
        side='Right' if right else 'Left'
        add(224+i+4*right,name+side,word,vk+int(right),
            *(s+v for s in (side,side[0],'右' if right else '左') for v in (name,word,*extra)),
            *(v+s for s in (side,side[0]) for v in (name,word,*extra)))
ALIAS.update(altgr=230,control=224,windows=227,shift=225)
add(135,'IntlRo','Ro',0)
add(137,'IntlYen','¥',0,'Yen')
add(144,'Lang1','Lang1',0,'Hangul')
add(145,'Lang2','Lang2',0,'Hanja')
add(138,'Convert','変換',28)
add(139,'NonConvert','無変換',29)
add(136,'KanaMode','かな',21)
# Local pseudo usage for a key typically consumed by firmware.
FN = 0xFFFF
add(FN,'Fn','Fn',0,'Function','FnLock')


def usage_of(name):
    return ALIAS.get(token(name), 0) if isinstance(name, str) else 0


def keyboard(size, iso=False):
    """Common horizontal geometry. Shape detection may also return 'custom'."""
    caps = {}
    def row(x,y,*ids):
        for key in ids:
            u,w,h = (key+(1,))[:3] if isinstance(key, tuple) else (key,1,1)
            caps[u]=(x+w/2, y+h/2, w, h)
            x+=w
    pad = size=='pad'
    top = size not in ('60','65','pad')
    compact = size in ('65','75','96','98')
    num = size in ('96','98','100','pad')
    gap = size in ('80','100')
    y = 1.45 if gap else (1.22 if top else 0)
    if top:
        row(0,0,41)
        for n in range(3):
            row((2+n*4.5) if gap else (1.3+n*4.25),0,*range(58+n*4,62+n*4))
        if gap:
            row(15.25,0,70,71,72)
        elif size=='98':
            row(15,0,76,73,75,78)
        elif num:
            row(14,0,70,71,72,73,76)
        else:
            row(14,0,70,76)
    if not pad:
        row(0,y,53 if top else 41,*range(30,40),45,46,(42,2))
        row(0,y+1,(43,1.5),20,26,8,21,23,28,24,12,18,19,47,48,
            (40,1.25,2) if iso else (49,1.5))
        if iso:caps[40]=(14.375,y+2,1.25,2)
        row(0,y+2,(57,1.75),4,22,7,9,10,11,13,14,15,51,52,(50,1) if iso else (40,2.25))
        row(0,y+3,*([(225,1.25),100] if iso else [(225,2.25)]),
            29,27,6,25,5,17,16,54,55,56,(229,1.75 if compact else 2.75))
        row(0,y+4,(224,1.25),(227,1.25),(226,1.25),(44,6.25))
        if compact:
            row(10,y+4,230,FN,228)
            row(13,y+4,80,81,79)
            row(14,y+3,82)
            if not num:
                for i,u in enumerate(([76,74,75,78] if not top else [74,75,78,77])):
                    row(15,y+i,u)
        else:
            row(10,y+4,(230,1.25),(231 if top else FN,1.25),(101,1.25),(228,1.25))
        if gap:
            row(15.25,y,73,74,75)
            row(15.25,y+1,76,77,78)
            row(16.25,y+3,82)
            row(15.25,y+4,80,81,79)
    if num:
        x=0 if pad else (18.5 if gap else 16)
        row(x,y,83,84,85,86)
        row(x,y+1,95,96,97,(87,1,2))
        row(x,y+2,92,93,94)
        row(x,y+3,89,90,91,(88,1,2))
        row(x,y+4,(98,2),99)
    return caps


TEMPLATES, LABELS = {}, {}
for s in ('60','65','75','80','96','98','100','pad'):
    for iso in (False,True) if s!='pad' else (False,):
        t = 'pad' if s=='pad' else ('iso' if iso else 'ansi')+s
        TEMPLATES[t] = keyboard(s,iso)
        label = {'80':'TKL · 80%','96':'紧凑 96%','98':'98 配列','100':'全尺寸'}.get(s,s+'%')
        LABELS[t] = '数字键盘' if s=='pad' else label+(' ISO' if iso else ' ANSI')
TEMPLATES['custom'] = {}
LABELS['custom'] = '自定义布局'
