"""Loopback test fixture for the SDK client, never accesses physical devices."""
import socketserver
import struct
from threading import Thread
from openrgb import utils as u


def controller():
    mode = u.ModeData(0, 'Direct', 0, u.ModeFlags.HAS_PER_LED_COLOR, *([None]*9),
                      u.ModeColors.PER_LED, None)
    meta = u.MetaData('QA', 'Fixture', '1', '123', 'Virtual')
    return u.ControllerData('Test Keyboard', meta, u.DeviceType.KEYBOARD,
                            [u.LEDData('A',0), u.LEDData('B',1)], [], [mode],
                            [u.RGBColor(1,2,3), u.RGBColor(4,5,6)], 0).pack(4)


def serpentine():
    """A shuffled 60-percent board with a zone offset, holes and a logo."""
    from key_layouts import TEMPLATES,CODES
    from lighting_layout import sorted_caps
    keys=TEMPLATES['ansi60']
    index=sorted_caps(keys,'snake')
    labels={v:k for k,v in CODES.items()}
    leds=[u.LEDData('Logo',0)]+[u.LEDData('Key: '+labels[k],i+1) for i,k in enumerate(index)]
    rows=[[0xffffffff]*15 for _ in range(5)]
    for y in range(5):
        row=sorted((v[0],k) for k,v in keys.items() if int(v[1])==y)
        for j,(_,k) in enumerate(row):
            rows[y][j]=index.index(k)
    class Matrix:
        def pack(self,version):
            # The wire protocol has no padding after the matrix length.
            return (u.pack_string('Main Keys') + struct.pack('<i3I',2,61,61,61)+
                    struct.pack('<HII75I',308,5,15,*(j for row in rows for j in row))+bytes(2))
    zones=[u.ZoneData('Logo',u.ZoneType.SINGLE,1,1,1,0,0,segments=[]),Matrix()]
    mode=u.ModeData(0,'Direct',0,u.ModeFlags.HAS_PER_LED_COLOR,*([None]*9),u.ModeColors.PER_LED,None)
    meta=u.MetaData('QA','Layout fixture','1','virtual-serial','test-location')
    return u.ControllerData('Virtual 60%',meta,u.DeviceType.KEYBOARD,leds,zones,[mode],
                            [u.RGBColor(1,2,3) for _ in leds],0).pack(4)


class Handler(socketserver.StreamRequestHandler):
    def handle(self):
        while True:
            header = self.rfile.read(16)
            if not header:
                return
            magic, number, op, size = struct.unpack('<4sIII', header)
            data = self.rfile.read(size)
            if op == 1050:
                self.server.frames.append(data[6:])
            result = self.server.responses.get(op)
            if result:
                self.wfile.write(struct.pack('<4sIII',magic,number,op,len(result))+result)


class Fixture(socketserver.ThreadingTCPServer):
    daemon_threads = True

    def __exit__(self, *args):
        self.shutdown()
        self.server_close()

    def __init__(self, port=0):
        super().__init__(('127.0.0.1',port), Handler)
        self.frames = []
        self.responses = {0:struct.pack('<I',1), 1:controller(), 40:struct.pack('<I',4),
                          150:struct.pack('<IH',6,0), 200:struct.pack('<IH',6,0)}
        Thread(target=self.serve_forever, daemon=True).start()
