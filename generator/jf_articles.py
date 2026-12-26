# -*- coding: utf-8 -*-
"""技术文章引擎：1000 篇基线 + 每日增量（daily.json），按栏目生成，含逐篇唯一核算段。"""
import hashlib, json, math, os
from jf_data import IND, ART_CATS, SERIES

TARGET = 1000
PER_CAT = TARGET // len(ART_CATS)  # 200


def _h(x):
    return int(hashlib.md5(str(x).encode()).hexdigest()[:8], 16)


def pick(lst, seed, salt=0):
    return lst[(_h(str(seed)) + salt * 13) % len(lst)]


def shuffle_pick(lst, seed, n):
    out = []
    k = 0
    while len(out) < n:
        x = pick(lst, seed, k)
        if x not in out:
            out.append(x)
        k += 1
        if k > len(lst) * 4:
            break
    return out


TITLES = {
    "selection": [
        "{ind}{u0}kV 局放试验电源容量怎么核算",
        "{ind}局放试验：直出式电源还是串联谐振",
        "{u0}kV {ind}无局放电源选型容易忽略的三个参数",
        "{ind}局放试验频率选 50Hz 还是 20–300Hz 扫频",
        "{u0}kV {ind}试验电源容量与试品电容的对应关系",
        "无局放变频电源给{ind}做耐压，容量怎么留余量",
        "{ind}局放试验用隔离滤波电源值不值",
        "{u0}kV {ind}试验：电抗器档位与频率的匹配方法",
        "{ind}局放电源的 Q 值怎么估算",
        "从试品电容量反推{ind}局放试验电源容量",
        "{ind}局放试验，电源容量不足会有哪些表现",
        "{u0}kV {ind}交接试验设备清单与配置逻辑",
        "{ind}局放试验电源：一体机与分体机怎么选",
    ],
    "method": [
        "{ind}局放测量回路怎么搭：{u0}kV 现场做法",
        "GB/T 7354 对{ind}局放试验电压频率的要求",
        "{ind}局放试验的校准脉冲注入位置",
        "{u0}kV {ind}耐压试验的升压程序与判据",
        "{ind}局放测量：脉冲电流法与超声法的取舍",
        "{ind}试验背景干扰高，测量回路怎么改",
        "{u0}kV {ind}局放定位的双端测量做法",
        "{ind}局放试验中分压比与刻度系数的核对",
        "{ind}局放起始电压与熄灭电压的测量步骤",
        "{u0}kV {ind}试验，频率偏离 50Hz 的报告怎么写",
        "{ind}局放试验的湿度与温度修正",
        "{ind}交流耐压与局放测量能否一次完成",
        "{ind}局放试验接线里的三个接地细节",
    ],
    "fault": [
        "{ind}局放量随电压非线性增长，先查什么",
        "{u0}kV {ind}试验电压升不上去的原因排查",
        "{ind}局放试验中背景突然抬升的处理",
        "{ind}试验波形畸变，是电源还是回路问题",
        "{ind}局放信号间歇出现，怎么区分干扰与真实放电",
        "{ind}试验中电流表摆动大的几种可能",
        "{u0}kV {ind}耐压时击穿，事后怎么复盘",
        "{ind}局放试验数据与出厂值偏差大怎么判",
        "{ind}试验电源报过流，先动哪里",
        "{ind}局放试验中接头处放电的定位经验",
        "{ind}试验回路谐振点漂移的现场处理",
        "{ind}局放试验，地网不良会引起什么现象",
    ],
    "procurement": [
        "{ind}无局放电源采购技术协议怎么写",
        "{u0}kV {ind}试验设备验收清单",
        "{ind}局放电源报价差异大的原因",
        "{ind}局放试验系统招标参数怎么设",
        "{ind}无局放电源的出厂试验项目有哪些",
        "{ind}试验设备到货验收的五个动作",
        "{ind}局放电源质保与备件条款怎么写",
        "{u0}kV {ind}系统集成项目的交付边界",
        "{ind}局放电源的计量校准要求",
        "{ind}试验设备采购：一体机与成套系统的成本对比",
        "{ind}局放电源技术协议里的背景局放条款",
        "{ind}试验设备验收：现场复测怎么做",
    ],
    "operation": [
        "{ind}局放试验现场的安全距离怎么定",
        "{ind}试验设备年检项目与周期",
        "{ind}局放试验的接地与放电操作顺序",
        "{u0}kV {ind}试验前的现场条件确认",
        "{ind}试验设备长期停用的保养",
        "{ind}局放试验的温湿度控制经验",
        "{ind}试验人员操作资格与双人复核",
        "{ind}局放试验应急预案怎么写",
        "{ind}试验设备的运输与转场注意事项",
        "{ind}局放试验数据归档与追溯",
        "{ind}试验室屏蔽与接地年度检查",
        "{ind}局放试验的用电安全与漏电保护",
    ],
}


def _q(v):
    return f"{v:,.1f}" if v < 10 else f"{v:,.0f}"


def _calc(seed, ind, u0):
    r = _h(seed)
    f = 20 + r % 280
    c = 300 + r % 15000
    tu = round(u0 * 1.7, 1)
    q = 2 * math.pi * f * c * 1e-12 * (tu * 1000) ** 2 / 1000
    i = q / tu
    return dict(f=f, c=c, tu=tu, q=q, i=i, s=max(10, math.ceil(q / 30 / 5) * 5),
                km=round(c / 0.2e6, 2), pd=2 + r % 8)


EN_TITLES = {
    "selection": ["Sizing a PD test supply for {ind} at {u} kV", "Direct HV supply or series resonance for {ind} PD tests",
                  "Three parameters that decide {ind} PD test capacity", "Which test frequency for {ind}: 50 Hz or 20–300 Hz sweep",
                  "Capacitance versus capacity for {u} kV {ind} testing", "How much margin should a {ind} PD supply carry",
                  "Reactor taps and frequency matching for {u} kV {ind} tests", "From test object capacitance to supply rating: {ind}"],
    "method": ["Building a PD measuring circuit for {ind} at {u} kV", "What GB/T 7354 and IEC 60270 require for {ind} tests",
               "Calibration pulse injection for {ind} PD measurement", "Step-up programme and pass criteria for {u} kV {ind}",
               "Pulse current versus ultrasonic detection for {ind}", "Reducing background noise in {ind} PD tests",
               "Double-ended PD location on {u} kV {ind}", "Checking divider ratio and scale factor for {ind}",
               "Measuring PD inception and extinction voltage on {ind}", "Reporting test frequency when it is not 50 Hz: {ind}"],
    "fault": ["PD rising non-linearly with voltage on {ind}", "Why the voltage stalls during {u} kV {ind} tests",
              "Sudden background rise during {ind} PD testing", "Waveform distortion: supply or circuit? {ind}",
              "Separating interference from real discharge in {ind}", "Over-current trips on a {ind} test supply",
              "Post-breakdown review after a {u} kV {ind} test", "When {ind} site data differs from factory values",
              "Resonance drift during {ind} testing", "Poor earthing symptoms in {ind} PD tests"],
    "procurement": ["Writing a technical agreement for {ind} PD supplies", "Acceptance checklist for {u} kV {ind} test equipment",
                    "Why quotations for {ind} PD supplies differ", "Setting tender parameters for {ind} PD systems",
                    "Factory tests for a PD-free supply used on {ind}", "Five steps on delivery inspection for {ind} equipment",
                    "Warranty and spares terms for {ind} test systems", "Scope boundaries in {u} kV {ind} system integration",
                    "Calibration requirements for {ind} PD supplies", "Integrated set versus system cost for {ind}"],
    "operation": ["Safety distances for {ind} PD testing", "Annual inspection of {ind} test equipment",
                  "Earthing and discharge sequence for {ind} tests", "Site checks before a {u} kV {ind} test",
                  "Preserving {ind} test equipment in long storage", "Humidity and temperature control in {ind} testing",
                  "Two-person rule and operator qualification for {ind}", "Emergency plan for {ind} PD testing",
                  "Transporting {ind} test systems between sites", "Archiving {ind} test records for traceability"],
}


def plan(lang="zh"):
    global _CT
    _CT = set()
    out = []
    idx = 0
    for cat in ART_CATS:
        made = 0
        k = 0
        while made < PER_CAT:
            for ind in IND:
                for u0 in ind["u0"][:3]:
                    if made >= PER_CAT:
                        break
                    if lang == "en":
                        pool = EN_TITLES[cat["slug"]]
                        tpl = pool[(k + _h(ind["key"])) % len(pool)]
                        title = tpl.format(ind=ind["en"], u=f"{u0:g}")
                        if "{u}" not in tpl:
                            title += f" — {u0:g} kV case"
                    else:
                        tpl = TITLES[cat["slug"]][(k + _h(ind["key"])) % len(TITLES[cat["slug"]])]
                        title = tpl.format(ind=ind["name"], u0=f"{u0:g}")
                        if "{u0}" not in tpl:
                            title += f"（{u0:g}kV）"
                    idx += 1
                    if title in _CT:
                        cc = _calc(seed, ind, u0)["c"]
                        title += (f"（{cc:,} pF）" if lang == "zh" else f" ({cc:,} pF)")
                        n2 = 2
                        while title in _CT:
                            title = title.rstrip("）)") + (f"·{n2}）" if lang == "zh" else f" {n2})")
                            n2 += 1
                    _CT.add(title)
                    seed = f"{cat['slug']}-{ind['key']}-{u0}-{k}"
                    out.append(dict(id=idx, cat=cat["slug"], cat_name=cat["name"], ind=ind, u0=u0,
                                    title=title, seed=seed,
                                    slug=f"{cat['slug']}-{ind['key']}-{u0:g}kv-{k+1}"))
                    made += 1
                if made >= PER_CAT:
                    break
            k += 1
    return load_daily(lang) + out[:TARGET]


DAILY_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "daily.json")


def load_daily(lang="zh"):
    """读取每日增量文章（新→旧），叠加到栏目最前面。"""
    if not os.path.exists(DAILY_PATH):
        return []
    try:
        data = json.load(open(DAILY_PATH, encoding="utf-8"))
    except Exception:
        return []
    ind_by = {i["key"]: i for i in IND}
    cat_by = {c["slug"]: c for c in ART_CATS}
    out = []
    for n, d in enumerate(sorted(data, key=lambda x: (x.get("date", ""), x.get("seq", 0)), reverse=True)):
        ind = ind_by.get(d.get("ind"))
        cat = cat_by.get(d.get("cat"))
        if not ind or not cat:
            continue
        out.append(dict(id=1000 + d.get("seq", n), cat=d["cat"],
                        cat_name=(cat["name"] if lang == "zh" else cat["en"]),
                        ind=ind, u0=float(d["u0"]),
                        title=(d["title_zh"] if lang == "zh" else d.get("title_en", d["title_zh"])),
                        seed=d["seed"], slug=d["slug"], date=d.get("date", "")))
    return out


# ---------------- 正文块 ----------------
def body(a, lang="zh"):
    if lang == "en":
        return _body_en(a)
    ind, u0, seed = a["ind"], a["u0"], a["seed"]
    c = _calc(seed, ind, u0)
    cat = a["cat"]
    t = a["title"]

    paras = []
    paras.append(f"<p>{ind['name']}在 {u0:g} kV 等级做局放试验，电源选型与回路搭建是最容易出问题的两个环节。"
                 f"本文按 {t} 这一具体问题展开，给出可以直接套用的核算方法与现场判据，数据以 {c['tu']:g} kV、"
                 f"{c['c']:,} pF 的试品为例。</p>")

    if cat == "selection":
        paras.append(_sec("先算无功，再谈容量",
                          [f"试验回路的无功功率由 Q=2πfCU² 决定。以本文算例：f={c['f']} Hz、C={c['c']:,} pF、"
                           f"U={c['tu']:g} kV，代入得 Q≈{_q(c['q'])} kvar，回路电流约 {c['i']:.2f} A。"
                           f"这个数值决定了电抗器与励磁变的规格，而不是电源铭牌上的 kVA。",
                           f"串联谐振状态下，电源只需提供有功损耗，励磁容量约为 Q 的 1/30~1/50，因此算例只需 "
                           f"{c['s']:g} kVA 级励磁；若改成直出式加压，电源要承担全部无功，容量需放大到 "
                           f"{max(10, math.ceil(c['q']/10)*10):,.0f} kVA 以上。两者差一个数量级，选型时必须先明确回路形式。"]))
        paras.append(_sec("三个容易被忽略的参数",
                          ["一是频率下限。长电缆在 20 Hz 附近才能谐振，电源下限若只到 45 Hz，实际调不到谐振点；"
                           "二是背景局放指标对应的是屏蔽室条件，现场往往高 3–5 倍；三是电流的短时过载能力，"
                           "升压瞬间的励磁涌流可达额定 1.5 倍。",
                           f"以本文算例 {c['c']:,} pF 为例，若电缆长度再增加 30%，谐振频率会降到 "
                           f"{max(20, int(c['f']*0.77))} Hz，这时电源下限就成了硬约束。"]))
        paras.append(_sec("容量余量怎么留",
                          [f"工程上按 Q 值 30、电源容量 {c['s']:g} kVA 配置时，实际余量约 "
                           f"{min(99, (c['q']/30/c['s'])*100):.0f}%。余量低于 10% 时，环境温度升高或试品电容量偏差都会导致升压困难；"
                           f"高于 50% 则设备体积与成本浪费。",
                           "建议把余量控制在 15%–30%，并在技术协议里写明“在额定电压、额定电容量下连续运行 60 min 不降额”。"]))
        paras.append(_sec("本文算例的配置结论",
                          [f"按 {c['tu']:g} kV、{c['c']:,} pF 的试品，推荐 {c['s']:g} kVA 无局放变频电源 + 励磁变压器 + "
                           f"单节可调电抗器，谐振频率预置 {c['f']} Hz，现场扫频范围设为 "
                           f"{max(20, c['f']-30)}–{min(300, c['f']+30)} Hz。"]))
    elif cat == "method":
        paras.append(_sec("测量回路的三个节点",
                          ["局放测量按脉冲电流法搭建：耦合电容、测量阻抗、校准脉冲注入端。耦合电容的容量应不小于试品电容的 1/10，"
                           "测量阻抗靠近接地端，校准脉冲在试品高压端注入，三个节点的接地汇总到同一点。",
                           f"本文算例中试品 {c['c']:,} pF，耦合电容建议选 {max(1000, int(c['c']/10/100)*100):,} pF 以上，"
                           f"分压器分压比按 1000:1 核对，刻度系数用 50 pC 与 500 pC 两点校验。"]))
        paras.append(_sec("升压程序与判据",
                          [f"从 0.2Un 开始，每级升 0.1Un 并停留 1 min，记录局放起始电压；到达 {c['tu']:g} kV 后保持 60 min。"
                           f"判据是：局放量不超过 {ind['std'].split('、')[0]} 规定的限值，且 60 min 内无上升趋势。",
                           "若局放量在恒压阶段持续上升，即使未超限也应延长观察 30 min；连续上升通常意味着绝缘内部有发展性缺陷。"]))
        paras.append(_sec("频率与波形的影响",
                          [f"标准允许 20–300 Hz。频率降低时无功下降、电源更容易带载，但局放脉冲重复率也随之下降，"
                           f"统计型局放仪的读数会偏低；频率升高则相反。本文算例取 {c['f']} Hz，报告中应注明实际频率。",
                           "波形失真度控制在 2% 以内，峰值与有效值比偏离正弦波会使局放起始电压判断出现偏差。"]))
        paras.append(_sec("一次完成耐压与局放的接线",
                          [f"把耦合电容并在试品高压端，测量阻抗接耦合电容低压端，即可在耐压的同时测局放。"
                           f"本文算例的接线中，高压引线长度控制在 3 m 以内，引线直径不小于 25 mm，端部加均压环。"]))
    elif cat == "fault":
        paras.append(_sec("先分清是干扰还是放电",
                          ["局放量随电压非线性增长，先看相位分布：真实放电集中在工频相位特定区间，干扰通常均匀分布或与某设备开关动作同步。"
                           "关掉试验电源只留测量系统，若背景仍在，问题在测量回路或外部干扰。",
                           f"本文算例中，若在 {c['tu']*0.6:.1f} kV 时局放突然从 {c['pd']} pC 跳到 "
                           f"{c['pd']*6} pC，优先怀疑试品端部电场集中，而不是电源。"]))
        paras.append(_sec("升压升不上去的四类原因",
                          [f"一是容量不足：电流已到额定而电压停在 {c['tu']*0.7:.1f} kV 附近；二是谐振点偏离：频率扫过但电流无明显峰值；"
                           "三是保护电阻压降过大；四是接地回路接触电阻高，回路电流被限制。",
                           "按电流表读数逐项排查：电流到额定说明容量或谐振问题，电流远低于额定说明回路断点或接触不良。"]))
        paras.append(_sec("背景突然抬升的处理",
                          ["现场常见的突升原因是邻近设备启停、照明回路、变频器与手机信号。先把测量回路改为光纤传输，"
                           "再逐路断开试验室用电，定位干扰源。",
                           f"若背景从 {c['pd']} pC 抬到 {c['pd']*10} pC 以上，多半是接地线被移动或屏蔽层断开，先查接地。"]))
        paras.append(_sec("复盘方法",
                          [f"记录击穿时的电压、电流、相位与局放波形，与 60 min 内的趋势对比；本文算例建议同时保存 "
                           f"{c['f']} Hz 下的原始波形，便于与出厂数据同频率比对。"]))
    elif cat == "procurement":
        paras.append(_sec("技术协议必须写清的指标",
                          [f"背景局放、频率范围、额定容量下的连续运行时间、波形失真、保护动作值，这五项是最容易在验收时扯皮的。"
                           f"背景局放要写明测试条件：屏蔽室内、1.0 倍额定电压、测量系统本底 ≤1 pC。",
                           f"以 {u0:g} kV 等级为例，若只写“局放 ≤5 pC”而不写测试条件，现场在 {c['tu']:g} kV 下测到 "
                           f"{c['pd']*3} pC 就无法判定是否合格。"]))
        paras.append(_sec("出厂试验与到货验收",
                          ["出厂试验至少包含：空载升压、额定负载 60 min、背景局放测量、保护动作试验、绝缘电阻与耐压。"
                           "到货验收做五项：外观与铭牌、绝缘电阻、空载升压、校准脉冲核对、带试品升压至 0.8 倍试验电压。",
                           f"本文算例的验收电压建议取 {c['tu']*0.8:.1f} kV，保持 10 min，观察局放是否稳定。"]))
        paras.append(_sec("报价差异的来源",
                          ["同样标称容量的设备，价格差异主要来自：功率器件品牌与冗余、隔离变压器是否自产、"
                           "滤波与屏蔽等级、是否含电抗器与分压器、控制系统的数据接口。",
                           "把报价拆成“电源本体 / 高压单元 / 电抗器 / 测量单元 / 服务”五项对比，比总价更有意义。"]))
        paras.append(_sec("交付边界",
                          [f"成套系统要写明谁负责现场调谐、谁提供被试品参数、接地由谁施工。本文算例的 {c['s']:g} kVA 系统，"
                           f"建议把首次现场调谐写入服务范围。"]))
    else:  # operation
        paras.append(_sec("安全距离与围栏",
                          [f"{u0:g} kV 等级试验，高压端对地及对人员的距离按 DL/T 596 与现场规程执行，"
                           f"通常不小于 {max(0.7, u0*0.01):.1f} m，并设围栏与警示牌。",
                           "试验区域单点接地，所有设备外壳、围栏、金属构架连到同一接地排，接地电阻 ≤4 Ω。"]))
        paras.append(_sec("操作顺序",
                          ["送电前确认接地棒已拆除、人员已撤离、围栏门联锁有效；升压过程一人操作一人监护；"
                           "试验结束先降压到零、断开电源、对试品放电并接地，再拆线。",
                           f"本文算例的 {c['tu']:g} kV 试品，放电时间不少于 5 min，电容量越大放电越慢。"]))
        paras.append(_sec("年检与保养",
                          ["每年检查：绝缘油耐压与微水（油浸设备）、套管表面清洁度、接地连续性、保护动作值、"
                           "冷却风机与滤网。长期停用后重新投运，先做空载升压并测量背景局放。",
                           f"背景局放若从 {c['pd']} pC 上升到 {c['pd']*3} pC，先查套管与均压环表面是否积尘受潮。"]))
        paras.append(_sec("数据归档",
                          [f"每份报告至少包含：试品参数、试验电压与频率、环境温湿度、背景局放、最大局放量、"
                           f"校准记录与操作人。本文算例的 {c['f']} Hz、{c['c']:,} pF 数据应连同原始波形一并归档。"]))
    paras.append("<h2>算例小结</h2>")
    paras.append(f"<p>按 {c['tu']:g} kV、{c['c']:,} pF（约 {c['km']:g} km 电缆）计算，无功约 {_q(c['q'])} kvar，"
                 f"回路电流 {c['i']:.2f} A，串联谐振方案取标准档 {c['s']:g} kVA 励磁即可；直出式方案则需 "
                 f"{max(10, math.ceil(c['q']/10)*10):,.0f} kVA 以上。背景局放控制在 {c['pd']} pC 以内时，"
                 f"测量结果可作为交接试验的判定依据。</p>")
    return "\n".join(paras)


def _sec(h, ps):
    return f"<h2>{h}</h2>" + "".join(f"<p>{p}</p>" for p in ps)


def _body_en(a):
    ind, u0 = a["ind"], a["u0"]
    c = _calc(a["seed"], ind, u0)
    cat = a["cat"]
    t = a["title"]
    out = [f"<p>{t} — this note uses a {c['tu']:g} kV, {c['c']:,} pF test object ({c['km']:g} km of 0.2 μF/km cable) "
           f"to show the calculation, the circuit and the acceptance criteria in numbers you can reuse.</p>"]
    if cat == "selection":
        out.append(_sec("Reactive power before nameplate kVA",
                        [f"Q = 2πfCU² gives {c['q']:,.2f} kvar and {c['i']:.2f} A at {c['f']} Hz, {c['tu']:g} kV. "
                         f"That number, not the supply kVA, sizes the reactor and the excitation transformer.",
                         f"In series resonance the supply only covers losses, so excitation is roughly Q/30 to Q/50; "
                         f"a direct HV supply would have to carry the whole {c['q']:,.2f} kvar and would need "
                         f"{max(10, int(c['q']))} kVA or more."]))
        out.append(_sec("Three parameters that are easy to miss",
                        ["Frequency lower limit: long cables resonate near 20 Hz, so a 45–300 Hz supply may never reach resonance. "
                         "Background PD is quoted for a shielded hall and is often three to five times higher on site. "
                         "Short-time overload matters because magnetising inrush reaches 1.5× rated."]))
        out.append(_sec("Margin",
                        [f"With a circuit Q of 30 the configured {c['s']:g} kVA leaves a working margin for "
                         f"{c['c']:,} pF. Keep 15–30% margin; ask for 60 minutes at rated voltage without derating."]))
        out.append(_sec("Conclusion for this case",
                        [f"A {c['s']:g} kVA PD-free supply plus excitation transformer and a single adjustable reactor, "
                         f"preset to {c['f']} Hz, covers this test object."]))
    elif cat == "method":
        out.append(_sec("Measuring circuit",
                        ["Coupling capacitor at least one tenth of the test object capacitance, measuring impedance at the "
                         "earthed end, calibration pulse injected at the HV terminal, all screens bonded to one earth point.",
                         f"For {c['c']:,} pF use at least {max(1000, int(c['c']/10))} pF of coupling capacitance and check the "
                         f"divider ratio with 50 pC and 500 pC pulses."]))
        out.append(_sec("Voltage programme",
                        [f"Step up in 0.1 Un increments with a one-minute hold, record inception voltage, then hold "
                         f"{c['tu']:g} kV for 60 minutes and log PD every five minutes.",
                         f"Pass limits follow {ind['std']}; a steady rise over the hold is not acceptable even below the limit."]))
        out.append(_sec("Frequency and waveform",
                        [f"Standards allow 20–300 Hz. Lower frequency reduces reactive power but also the pulse repetition rate, "
                         f"which biases statistical readings; state the actual frequency ({c['f']} Hz here) in the report.",
                         "Keep waveform THD below 2% so inception voltage is judged on a clean sine."]))
        out.append(_sec("Earthing details",
                        ["Single-point earth, screened HV leads shorter than 3 m, grading ring at every termination, "
                         "and a discharge rod rated for the test voltage."]))
    elif cat == "fault":
        out.append(_sec("Interference or discharge",
                        ["Check phase distribution: real discharge clusters in specific phase windows, interference is spread "
                         "or synchronised with nearby switching. Run the measuring system with the supply off; residual "
                         "background points to the circuit or to external noise.",
                         f"If PD jumps from {c['pd']} pC to about {c['pd']*6} pC at {c['tu']*0.6:.1f} kV, suspect the stress "
                         f"grading at the test object terminals rather than the supply."]))
        out.append(_sec("Voltage stalls",
                        [f"Either the supply is at rated current, the resonance point is missed, the protective resistor drops "
                         f"too much voltage, or the earth path has high resistance. Current at rated with voltage stuck near "
                         f"{c['tu']*0.7:.1f} kV means capacity or tuning; current far below rated means an open circuit or bad contact."]))
        out.append(_sec("Background jumps",
                        [f"A jump from {c['pd']} pC to {c['pd']*10} pC usually follows a moved earth conductor or a broken screen. "
                         f"Check earthing before blaming the supply."]))
        out.append(_sec("Review",
                        [f"Archive the voltage, current, phase and PD waveform at {c['f']} Hz so it can be compared with factory data."]))
    elif cat == "procurement":
        out.append(_sec("Clauses that matter",
                        [f"Background PD (with test conditions), frequency range, continuous rating at rated voltage, THD and "
                         f"protection settings. Write the PD clause as measured in a shielded hall at 1.0× rated voltage with "
                         f"the measuring system below 1 pC.",
                         f"Without the test conditions a site reading of {c['pd']*3} pC at {c['tu']:g} kV cannot be judged."]))
        out.append(_sec("Factory and delivery tests",
                        ["Factory: no-load step-up, 60 minutes at rated load, background PD, protection operation, insulation "
                         "resistance. Delivery: nameplate, insulation, no-load step-up, calibration pulse check, and a run to "
                         f"0.8× test voltage ({c['tu']*0.8:.1f} kV) with the actual test object."]))
        out.append(_sec("Why quotations differ",
                        ["Semiconductor brand and redundancy, in-house versus bought-in transformers, filtering and shielding "
                         "grade, whether reactor and divider are included, and the control/data interface."]))
        out.append(_sec("Scope",
                        [f"State who tunes the system on site and who supplies test object data; for a {c['s']:g} kVA set, "
                         f"include the first on-site tuning in the service scope."]))
    else:
        out.append(_sec("Safety distances",
                        [f"For {u0:g} kV tests keep at least {max(0.7, u0*0.01):.1f} m to live parts, fence the area and use "
                         f"one earth point for all equipment, fences and structural steel."]))
        out.append(_sec("Sequence",
                        ["Confirm earths removed, people clear and interlocks active; one operator, one supervisor; after the "
                         f"test step down, isolate, discharge for at least five minutes and earth before touching leads."]))
        out.append(_sec("Annual inspection",
                        ["Oil dielectric strength and moisture, bushing cleanliness, earth continuity, protection settings, "
                         f"cooling fans. After long storage, repeat a no-load step-up and measure background PD."]))
        out.append(_sec("Records",
                        [f"Keep test object data, voltage and frequency ({c['f']} Hz), ambient conditions, background PD, "
                         f"maximum PD, calibration record and operator in one file."]))
    out.append("<h2>Summary</h2>")
    out.append(f"<p>At {c['tu']:g} kV and {c['c']:,} pF the circuit needs about {c['q']:,.2f} kvar and {c['i']:.2f} A; "
               f"a {c['s']:g} kVA excitation unit in series resonance is sufficient, and background PD below "
               f"{c['pd']} pC makes the result usable for acceptance.</p>")
    return "\n".join(out)
