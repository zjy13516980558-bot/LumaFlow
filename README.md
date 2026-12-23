# 光序 · LumaFlow

让光从你按下的那颗键开始，向外荡开。光序是一款 Windows 键盘灯控软件，可以让底光缓缓流动，同时用按键、鼠标点击和音乐驱动灯效。

**[下载 Windows x64 免安装版 · 0.3.0](https://github.com/zjy13516980558-bot/LumaFlow/releases/download/v0.3.0/LumaFlow-0.3.0-Windows-x64.zip)**　 · 　[发行说明与校验值](https://github.com/zjy13516980558-bot/LumaFlow/releases/tag/v0.3.0)　 · 　[使用指南](使用说明.md)　 · 　[构建与测试](开发说明.md)

![光序的灯光总览，展示 MADE90 键盘预览、六组互动配色和独立的键鼠开关](docs/总览预览.png)

## 先试一次粉紫水波

1. 下载上方 Windows 压缩包，完整解压后双击 **LumaFlow.exe**。请保留同目录的程序和子文件夹。面板需要 [Microsoft Edge WebView2 运行时](https://developer.microsoft.com/zh-cn/microsoft-edge/webview2/#download)。
2. 在左上角选键盘，或进入「所有键盘」点「重新检测」。选择设备并点「启动灯效」。没有兼容硬件时，也能用参考配列在屏幕上试播。
3. 使用 MADE90 时，接上 2.4G 接收器。在「方案库」里导入「灯效方案」中的 **00 极光漫游 · 粉紫水波.light**。导入将切换当前效果，想保留原方案请先按 Ctrl + S。
4. 轻按一个键，再点一下鼠标。试着换成「双环回声」或「花瓣绽放」，也可以关闭「跟随互动配色」，让底光和水波使用不同的颜色。

## 可以怎样调灯

| 功能 | 可以做什么 |
| --- | --- |
| 键鼠互动 | 分开调节按键和点击的形状、速度、范围与亮度。鼠标可单设起点，也能跟随键盘样式 |
| 动态底光 | 在常亮、呼吸、潮汐流光、极光漫游、星河微闪等 10 种模式间切换 |
| 配色与方案 | 一键切换 6 组互动配色，调整渐变色标，按需保存或导入整套方案 |
| 音乐律动 | 跟随电脑正在播放的声音变化。音频来自系统播放端，不使用麦克风 |
| 位置校准 | 在 15 种参考配列中选择相近的一种，点亮单颗灯，修正按键和灯珠的对应关系 |
| MADE90 扩展 | 支持三层合成、独立灯带、逐键绘制、图片与 GIF、屏幕取色，以及和 Hive 之间的控制权切换 |

<details>
<summary>查看键鼠互动与底光设置</summary>

![键盘和鼠标的独立互动设置](docs/键鼠互动.png)

![底光模式与参数](docs/动态底光.png)

</details>

## 我的键盘能用吗？

| 连接方式 | 支持范围 |
| --- | --- |
| MelGeek MADE90 · 2.4G | 原生 RGB 与灯带控制，支持以上完整功能和可选的游戏模式 |
| Logitech G610 · USB | 单色背光。底光、互动和音乐通过亮度变化表现 |
| Windows 动态照明 | 设备需要开放键盘 LampArray 接口，可按设备提供的物理坐标和键位做映射 |
| OpenRGB | 需要兼容的逐灯模式，并在本机开启 OpenRGB SDK 服务。默认地址为 `127.0.0.1:6742` |
| VIA | 仅部分支持标准 RGB Matrix 或 RGBLight 的 VIA 12 / 13 设备可整板调色，不能实现逐键水波 |

通用设备能否从按键位置起波，取决于逐灯控制能力和位置映射。缺少坐标或按键对应关系时可尝试「布局校准」。参考配列用于演示和辅助校准，具体型号仍需实机验证。请避免多个灯控程序同时控制同一设备。

<details>
<summary>查看设备检测与布局校准</summary>

![识别设备和参考配列](docs/通用键盘.png)

![逐灯定位及按键映射](docs/布局校准.png)

</details>

## 权限和退出方式

- 首次运行使用普通权限。仅在 MADE90 需要响应高权限程序里的键鼠操作时，才需要打开「游戏模式」。Windows 将询问是否允许 **MADE90-Game.exe** 提权。关闭开关即可恢复普通权限。
- 「屏幕取色」需要主动开启并确认，关闭面板后停止取色。设置、校准与方案保存在本机的 `%LOCALAPPDATA%\Lighting Desktop`。
- 关闭窗口后已启动的灯效继续运行。要释放设备，请点「停止灯效」。需要使用 Hive 的官方专有功能时，选择「交给 Hive」，用完点「切回本软件」。
- 发行包未经代码签名。可下载同一版本的 [SHA256SUMS.txt](https://github.com/zjy13516980558-bot/LumaFlow/releases/download/v0.3.0/SHA256SUMS.txt)，在下载目录运行以下命令核对压缩包。

```powershell
Get-FileHash -Algorithm SHA256 .\LumaFlow-0.3.0-Windows-x64.zip
```

## 参与开发

[开发说明](开发说明.md)包含 Python 3.12 构建、离线测试和模块说明。[本地控制接口](AI-API.md)提供命令示例。反馈兼容性问题时，请说明键盘型号、连接方式、Windows 版本和复现步骤，并遮盖设备序列号等个人信息。

光序基于 [Yaolo86 / Yaogan Lighting Studio v2.0.0](https://github.com/Yaolo86/yaogan-lighting-studio/tree/v2.0.0) 开发，沿用 [GPL-3.0](LICENSE) 许可证。参见[上游说明](UPSTREAM.md)、[改动和第三方声明](THIRD_PARTY_NOTICES.md)及[依赖许可](notices/)。发行包不含 Hive、OpenRGB 或其他厂商驱动。
