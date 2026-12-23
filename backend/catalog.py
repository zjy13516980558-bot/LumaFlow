"""Original procedural recipes for the MADE90 renderer. Names describe their visual mode."""
GROUPS = {
 "基础": "solid 常亮|breathe 呼吸|gradient 静态渐变|gradBreath 渐变呼吸|cycle 色彩循环|rainbow 彩虹|flow 七彩流光|wave 彩虹波浪|mood 彩虹心情|duo 双色交替|blink 闪烁|rgb 三原色|twinkle 繁星闪烁|holiday 圣诞节|charge 充能",
 "指尖": "bloom 指尖绽放|respond 指尖灵动|press 按键点亮|shadow 按下渐暗|keyRipple 正向涟漪|reverseRipple 反向涟漪|emission 流光迸发|rainbowTap 彩色涟漪|cross 十字光轨|keyTrail 按键联动",
 "光波": "water 水波涟漪|halo 光晕扩散|center 中心奇点|electric 电流波纹|sine 正弦光波|electro 电磁波浪|colorwave 色波流动|spiral 漂移螺旋|vortex 幻彩漩涡|swirl 彩虹漩涡|field 中心磁场|pinwheel 风火轮|windmill 旋转风车|dual 双色回旋|rings 光环聚变|lissajous 利萨如曲线|heart 心动告白",
 "流动": "arrow 光箭穿行|beam 粒子光束|flight 流光飞射|shuttle 流光穿梭|diagonal 斜向流光|rush 虹彩逐浪|advance 彩光跃进|loop 循环流动|river 幻彩流光|bounce 灯光回弹|snake 贪吃蛇|knight 幽灵骑士|laser 激光|sineWalk 正弦游走|wander 漫步|refraction 折射|saw 锯齿波|dna DNA螺旋|zebra 斑马纹|grid 彩格波动",
 "自然": "aurora 极光|cloud 蓝色云团|flame 火焰闪烁|lava 熔岩|rain 落雨|matrix 矩阵雨|meteor 流星|comet 彗星|stars 星辰|storm 闪电风暴|spark 电光火花|mist 模糊光团|orb 光团|orbs 融合光球|celestial 星光闪烁|shadows 舞动光影",
 "幻彩": "prism 棱镜幻彩|weave 光影交织|fusion 幻彩交融|drift 流光交融|neon 霓虹|graffiti 霓虹涂鸦|random 随机跳色|flicker 彩色闪烁|pixel 像素色块|juggle 杂耍球|dots 光点游走|jitter 粒子抖动|ball 彩点跃动|particle 粒子|confetti 满天星",
 "律动": "spectrum 律动频谱|diffuse 中心扩散|fireworks 烟花盛放|kaleido 星芒乐动|bars 节拍色条|voice 纯色拾音|voiceRgb 彩色拾音",
 "素材": "paint 逐键上色|image 图片与GIF|screen 屏幕取色"
}
CATALOG = {k:[pair.split(' ',1) for pair in v.split('|')] for k,v in GROUPS.items()}
MODES = {m for group in CATALOG.values() for m,_ in group}
REACTIVE = {m for m,_ in CATALOG['指尖']}
MUSICAL = {m for m,_ in CATALOG['律动']}
PALETTES = {
 '云彩':['#263F94','#80A8FF','#E8FAFF'], '熔岩':['#471038','#FA3B1E','#FFCB52'],
 '海洋':['#1A2472','#2867EF','#31EDD1'], '森林':['#073B40','#28B575','#D7FC7A'],
 '彩虹':['#FF4B68','#FFB945','#E2F857','#48EB84','#3EE4F1','#5A7BFD','#C658F5','#FF4B68'],
 '彩带':['#E764A4','#FB987B','#FFF18A','#73D6C3','#5A9FEF','#9955ED','#E764A4'],
 '日落':['#622FA1','#FD576C','#FFC554'], '飞溅':['#00D6FF','#4C28D9','#FE34D5','#FDF083'],
 '极光':['#5227BD','#0CA6DA','#40F4AA'], '玫瑰':['#7131B4','#FA508D','#FFD2BB'],
 '雪松':['#175664','#4CEBD9','#D9FAFF'], '月白':['#88A0FE','#D4EAFF','#FFF9F2']}
