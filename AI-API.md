# 光序 · LumaFlow 本地接口

LightingCtl.exe 支持 UTF-8 JSON 输入，单次请求最大 128 KiB。原生 MADE90 和 G610 以及通用设备使用独立版配置。使用标准输入时，最后一个命令行参数为减号。普通命令行不能申请游戏模式、同意屏幕取色或接受 Hive 授权。

## 0.3.0 多设备与底光

- LightingCtl.exe layouts 返回参考配列、按键代码、USB 键码和键帽中心、宽高，单位为 1u。LightingCtl.exe floors 返回十种底光的字段名、名称及说明。
- MADE90 完整场景的 idle.mode 接受 solid、breathe、tide、aurora、starlit、pond、heartbeat、dawn、comets、mist。brightness 为 0 时底光关闭。新增字段包括 reverse、density、auto_accent、accent。读取旧方案时会补足默认值。
- G610 采用 idle_mode、idle_period、idle_depth、idle_density、idle_reverse、key_style 和 mouse_style。白光模式没有色相。两种 style 可选 native 或 motions 中的六种样式，鼠标另可 follow。
- 先调用 devices，再用 LightingCtl.exe topology 加具体的 windows 或 openrgb 设备 ID，读取 model、scene 和 revision。用 demo:ansi80 可查询离线 TKL 演示，演示不会写盘或访问硬件。model.lamps 按控制器顺序给出零基 id、usage、x_mm、y_mm、basis 和 binding。unplaced 是显示用占位，不能当作物理坐标。
- 逐灯配置使用 save-map，启动使用 start-map。JSON 包含 action、device、values，values 中须提供上次读取的 revision、model.signature 对应的 signature、完整 scene 和 model.edit 对应的 edit。编辑字段包括 template、order、keys、points。keys 和 points 的键为十进制灯珠索引字符串，值分别为 USB 键码和一对毫米坐标。灯珠表和版本必须匹配。启动成功后用 status 查询最新 revision 及状态。
- locate 仅接受正在运行的逐灯设备，values 必须包含 signature 与零基 index。单颗灯会点亮三秒，传入 -1 即时停止定位。通过 stop 和设备 ID 结束输出。
- 旧的 start 和 set 指令仍保留原有单色和整板模式。要使用按键起点和鼠标波纹，请通过新接口 start-map。只有面板能要求开启 MADE90 游戏模式。通用灯控为普通权限。

## 0.2.0 新增互动样式

LightingCtl.exe motions 列出六种新样式和说明。scene 中的 interaction.key 可为 native、echo、return、diamond、petals、spiral、embers。interaction.mouse 在此基础上另支持 follow，运动样式跟随按键，其他鼠标参数继续独立。native 沿用原来的 warm_touch、outward_wave 或 mouse_shape。旧方案不含 interaction 时按两个 native 读取。建议始终先读取完整场景再改所需字段。

previous 和 previousGame 分别表示旧版独立灯控的普通或游戏后台。只有面板可以确认接管。使用 LumaFlow.exe --interactions 可直接打开键鼠互动页。

## 独立版的扩展命令

| 命令 | 作用 |
| --- | --- |
| LightingCtl.exe mode | 显示控制方、游戏模式、Hive 交接、接收器和帧状态 |
| LightingCtl.exe scene | 当前完整 MADE90 灯效，包括底光、三层灯效与音乐参数 |
| LightingCtl.exe layout | 298 个灯珠编号、区域、按键用法和位置 |
| LightingCtl.exe frame | 最近一次确认的 RGB 灯光帧，按灯珠顺序编码，非按键记录 |
| LightingCtl.exe profile | 查看独立版的方案库 |

需要写入整个方案时，先读取 scene 的 data 字段，保留其结构，修改需要的字段，然后发送含 action 为 write-scene 和 scene 为新对象的 JSON。配置文件只接受枚举内的效果与有限范围的参数。profile 请求支持 list、apply、save、rename、delete。操作名称通过 op 传递，方案名称使用 name，重命名的新名称使用 other。保存方案时不允许覆盖同名记录。

mode 的 owner 为 normal 或 game 时，独立版正在管理后台。original 或 originalGame 表示原耀感仍在运行，off 表示无灯控后台。paused 和 sync 分别表示手动交接和检测到 Hive 同步。键盘灯光真正由独立版接管需要同时满足独立版后台已运行、两项均为 false、status 为 live。硬件回传仅表示已确认灯光帧，不代表肉眼亮度。仅发送与当前用户操作有关的请求。

## PowerShell 示例

~~~powershell
.\LightingCtl.exe devices
.\LightingCtl.exe schema
.\LightingCtl.exe status g610
.\LightingCtl.exe get made90
'{"action":"set","device":"g610","values":{"brightness":45,"idle_brightness":5}}' | .\LightingCtl.exe -
'{"action":"start","device":"made90","values":{"brightness":65,"mouse_clicks":true}}' | .\LightingCtl.exe -
.\LightingCtl.exe stop made90
~~~

## 通用设备与 AI 自动化

~~~python
import json, subprocess, time

def call(action, device="", **values):
    request = {"action": action, "device": device}
    if values:
        request["values"] = values
    result = subprocess.run(["./LightingCtl.exe", "-"],
        input=json.dumps(request).encode(), capture_output=True, timeout=35)
    obj = json.loads(result.stdout)
    if result.returncode or not obj["ok"]:
        raise RuntimeError(obj.get("error"))
    return obj["data"]

devices = call("devices")["devices"]
for row in devices:
    print(row["id"], row["name"], row["available"], row["modes"])

# 替换为用户选择的设备 ID。不要自动挑第一把。
def light(device):
    row = next(d for d in devices if d["id"] == device and d["available"])
    call("start", row["id"], mode="solid", brightness=50, color="#337AFF")
    for _ in range(8):
        state = call("status", device)["status"]
        if state["state"] == "live":
            return state["applied"]
        if state["state"] == "error":
            raise RuntimeError(state["error"])
        time.sleep(0.5)
    raise TimeoutError("请重新查询设备状态")

# call("stop", device)
~~~

| action | 行为 |
|---|---|
| devices | native 列出内置型号及连接状态，devices 列出通用通道及候选，errors 按通道记录检测异常，active 表示当前通用后台 |
| schema | 返回内置参数的 JSON Schema 与通用模式、范围 |
| get | 原生返回设置对象，通用返回 values 和 status |
| set | 局部保存 values，若对应后台已运行则自动应用，不主动启动 |
| start | 应用可选 values 并请求运行。通用设备同一时间只能启用一把 |
| status | 原生返回 running、state、timestamp_ms、connected。通用返回 values 和 status。省略 device 则只查询当前通用后台 |
| stop | 请求结束指定后台，重复调用不会启动其他设备 |

通用设备 ID 由通道和设备标识的哈希组成。更换 USB 接口、重装驱动后应重新枚举。不要把接收器在线、available 或 start 返回成功当作实物亮灯确认。原生设备看 state 是否为 live。通用设备看 status.state（starting、live、stopping、idle、error），并核对 applied。live 表示驱动调用成功，不能证明硬件实际发光。停止后等待 idle 再切换设备。

- windows / openrgb 支持 solid、breath、wave、music、reactive，color 为 #RRGGBB，brightness 和 speed 为 0–100 整数。音乐模式的 speed 表示灵敏度。旧接口的 reactive 模式使用本机全部键盘及左右键，只产生整板亮度变化。
- via 只支持 solid、color、brightness。扫描只列出符合接口特征的候选，必须确认设备支持标准 VIA 12/13 RGB Matrix 或 RGBLight 才能请求启动。不会写 EEPROM、键位或固件。
- 原生 G610 和 MADE90 的配置按型号共享。更改前可先 get 留存旧值，需要时用 set 恢复。AI 应只向用户指定的设备发出写入请求。
