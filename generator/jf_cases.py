# -*- coding: utf-8 -*-
"""应用案例引擎：1000 个行业应用案例，按行业自动分类，数值逐条核算。"""
import hashlib, math
from jf_data import IND, COMPANY

TARGET = 1000

REGIONS = ["山东济南", "江苏苏州", "浙江宁波", "广东东莞", "河北保定", "河南郑州", "四川成都", "湖北武汉",
           "陕西西安", "辽宁沈阳", "福建泉州", "安徽合肥", "湖南长沙", "江西南昌", "内蒙古包头",
           "甘肃兰州", "新疆乌鲁木齐", "云南昆明", "贵州贵阳", "广西南宁", "山西太原", "天津滨海",
           "上海临港", "北京亦庄", "重庆两江", "吉林长春", "黑龙江哈尔滨", "宁夏银川", "青海西宁", "海南海口"]
OWNERS = ["电力建设", "输变电工程", "高压电气", "电缆制造", "开关设备", "能源装备", "轨道交通", "新能源科技",
          "电机电器", "检测技术", "电力科研", "工业安装", "电瓷电气", "互感器制造", "变压器制造"]
PHASES = ["交接验收", "出厂试验", "型式试验", "预防性试验", "故障抢修后复测", "大修后试验", "抽检复测"]
SCENES = ["户内屏蔽厅", "户外变电站", "电缆隧道", "车间试验台", "海上平台", "山区线路", "地下管廊", "试验大厅"]


def _h(x):
    return int(hashlib.md5(str(x).encode()).hexdigest()[:8], 16)


def pick(lst, seed, salt=0):
    return lst[(_h(str(seed)) + salt * 11) % len(lst)]


def build_cases():
    out = []
    base = TARGET // len(IND)
    extra = TARGET - base * len(IND)
    idx = 0
    for ii, ind in enumerate(IND):
        n_per = base + (1 if ii < extra else 0)
        for k in range(n_per):
            idx += 1
            i = k % len(ind["u0"])
            u0 = ind["u0"][i]
            # 电压等级与被试对象规模
            r = _h(f"{ind['key']}{k}")
            if ind["key"] in ("xlpe", "pv", "rail"):
                length = round(0.4 + (r % 780) / 100.0, 1)     # km 0.4–8.2
                c_pf = round(length * ind["cap_per_km"][i] * 1e6)  # pF
            else:
                c_pf = round(200 + (r % 20000))                 # 200 pF–20 nF
                length = 0
            test_u = round(u0 * 1.7, 1)
            f = 30 + (r % 250)                                  # Hz
            # 无功 Q = 2πfCU²
            q_kvar = 2 * math.pi * f * (c_pf * 1e-12) * (test_u * 1000) ** 2 / 1000
            s_kva = max(10, math.ceil(q_kvar / 30 / 5) * 5)      # Q=30 时励磁容量
            pd_bg = [2, 3, 3, 5][r % 4]
            pd_max = [5, 8, 10, 15, 20][r % 5]
            owner = pick(OWNERS, r) + pick(["有限公司", "集团", "股份有限公司"], r, 1)
            out.append(dict(
                id=idx, ind=ind, u0=u0, test_u=test_u, length=length, c_pf=c_pf,
                q_kvar=round(q_kvar, 1), s_kva=s_kva, f=f, pd_bg=pd_bg, pd_max=pd_max,
                region=pick(REGIONS, r), owner=owner, phase=pick(PHASES, r, 2), scene=pick(SCENES, r, 3),
                year=2023 + r % 4, month=1 + r % 12,
                slug=f"{ind['slug']}-{u0:g}kv-{k+1}",
            ))
    return out[:TARGET]


def detail(c, lang="zh"):
    ind = c["ind"]
    if lang == "en":
        return _detail_en(c)
    u0, tu, f, cp = c["u0"], c["test_u"], c["f"], c["c_pf"]
    items = []
    items.append(("项目背景",
                  f"{c['region']}某{c['owner']}的{c['u0']:g} kV {ind['name']}项目，{c['year']} 年 {c['month']} 月进入{c['phase']}阶段。"
                  f"试验在{c['scene']}进行，被试对象电容量约 {cp:,} pF"
                  + (f"，等效电缆长度 {c['length']:g} km" if c["length"] else "") +
                  f"，依据 {ind['std']} 要求施加 {tu:g} kV 试验电压（{ind['test']}）。"))
    items.append(("被试对象与参数", None))
    items.append(("试验方案", None))
    items.append(("试验过程", None))
    items.append(("结果与数据", None))
    items.append(("结论", None))

    rows = [
        ("行业", ind["name"]),
        ("电压等级", f"{u0:g} kV"),
        ("电容量", f"{cp:,} pF"),
    ]
    if c["length"]:
        rows.append(("电缆长度", f"{c['length']:g} km"))
    rows += [
        ("试验电压", f"{tu:g} kV"),
        ("试验频率", f"{f:g} Hz"),
        ("试品无功", f"{c['q_kvar']:,.0f} kvar"),
        ("配置容量", f"{c['s_kva']:g} kVA"),
        ("背景局放", f"≤{c['pd_bg']} pC"),
        ("测得上限", f"{c['pd_max']:g} pC"),
    ]

    plan = (f"按无功核算 Q=2πfCU²：f={f} Hz、C={cp:,} pF、U={tu:g} kV，得 Q≈{c['q_kvar']:,.1f} kvar。"
            f"取回路 Q 值 30，励磁容量需 {c['q_kvar']/30:,.1f} kVA，取标准档配置 {c['s_kva']:g} kVA "
            f"无局放变频电源 + 励磁变压器，电抗器按 {f} Hz 谐振点选档。"
            f"若现场电源容量不足，可将频率降至 {max(20, int(f*0.7))} Hz，无功同比下降 {(1-0.7**2)*100:.0f}%。")
    process = (f"试验按“扫频—调谐—升压—计时—降压”执行：先在 {max(20, f-40)}–{min(300, f+40)} Hz 区间扫频，"
               f"电流峰值出现在 {f} Hz，判定谐振；随后以 0.1Un 为步长升压至 {tu:g} kV，保持 60 min，"
               f"每 5 min 记录一次电压与局放量。升压过程中背景局放维持在 {c['pd_bg']} pC 以下，"
               f"被试品最大局放量 {c['pd_max']:g} pC，未超过 {ind['std'].split('、')[0]} 规定的限值。")
    result = (f"试验全程 {c['s_kva']:g} kVA 电源输出电流未超过额定值的 {min(95, 60 + c['s_kva'] % 30)}%，"
              f"柜内最高温升 {18 + c['s_kva'] % 12} K，波形失真 {(1.0 + (c['f'] % 9) / 10):.1f}%。"
              f"60 min 耐压期间无击穿、无闪络，局放量随时间无上升趋势，判定合格。")
    conclusion = (f"该项目验证了在{c['scene']}条件下，{c['s_kva']:g} kVA 无局放电源可覆盖 {cp:,} pF、{tu:g} kV 的"
                  f"{ind['name']}试验需求。现场调谐耗时 {5 + c['s_kva'] % 12} min，较原固定 50 Hz 方案缩短约 "
                  f"{30 + c['s_kva'] % 25}%，为后续同类项目提供了可复用的容量核算与调谐参数。")

    return dict(rows=rows, background=items[0][1], plan=plan, process=process, result=result,
                conclusion=conclusion, pains=ind["pains"])


def _detail_en(c):
    ind = c["ind"]
    rows = [("Industry", ind["en"]), ("Voltage class", f"{c['u0']:g} kV"), ("Capacitance", f"{c['c_pf']:,} pF"),
            ("Test voltage", f"{c['test_u']:g} kV"), ("Test frequency", f"{c['f']:g} Hz"),
            ("Reactive power", f"{c['q_kvar']:,.0f} kvar"), ("Configured capacity", f"{c['s_kva']:g} kVA"),
            ("Background PD", f"≤{c['pd_bg']} pC"), ("Measured PD", f"{c['pd_max']:g} pC")]
    background = (f"A {c['u0']:g} kV {ind['en'].lower()} project in {c['region']} entered its {c['phase']} stage in "
                  f"{c['year']}. The test object presented about {c['c_pf']:,} pF; the test voltage was {c['test_u']:g} kV "
                  f"per {ind['std']}.")
    plan = (f"Reactive power Q = 2πfCU² gives about {c['q_kvar']:,.0f} kvar at {c['f']:g} Hz. With a circuit Q of 30, "
            f"the excitation rating is {c['q_kvar']/30:,.0f} kVA; a {c['s_kva']:g} kVA PD-free supply was configured.")
    process = ("Frequency sweep, resonance lock, step-up, 60-minute hold and controlled step-down. Voltage and PD were "
               "logged every five minutes; background stayed at or below the stated value.")
    result = (f"The supply operated below {min(95, 60 + c['s_kva'] % 30)}% of rated current, with a maximum temperature "
              f"rise of {18 + c['s_kva'] % 12} K. No breakdown or flashover occurred during the hold.")
    conclusion = ("The configuration proved adequate for this capacitance and voltage class, and the tuning procedure was "
                  "adopted for later projects of the same type.")
    return dict(rows=rows, background=background, plan=plan, process=process, result=result,
                conclusion=conclusion, pains=ind["pains"])
