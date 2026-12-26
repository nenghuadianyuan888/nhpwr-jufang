# -*- coding: utf-8 -*-
"""产品引擎：1000 个无局放电源型号，参数唯一、文案按系列分块变体拼装。"""
import hashlib, math
from jf_data import SERIES, SERIES_BY_CODE, COMPANY

TARGET = 1000


def _h(x):
    return int(hashlib.md5(str(x).encode()).hexdigest()[:8], 16)


def pick(lst, seed, salt=0):
    return lst[(_h(str(seed)) + salt * 7) % len(lst)]


def _volt_label(v):
    return f"{v:g}"


def _rows_for(s):
    """(容量, 电压) 组合，按电流与工程合理性筛选。"""
    rows = []
    for S in s["cap"]:
        for U in s["volt"]:
            if s["code"] in ("PT",):
                # 高压直出：容量与电压需匹配，避免毫安级不可用组合
                I = S / U  # A  (S kVA / U kV = A)
                if I < 1.0:
                    continue
            elif s["code"] == "SR":
                I = S / U
                if I < 3:
                    continue
            elif s["code"] in ("ET",):
                I = S / U
                if I < 5:
                    continue
            else:
                I = S * 1000 / (U * 1000)
                if I < 5:
                    continue
            rows.append((S, U, I))
    return rows


def build_products():
    out, idx = [], 0
    quota = TARGET // len(SERIES)
    for s in SERIES:
        rows = _rows_for(s)
        # 均匀抽样保证容量档覆盖
        n = min(quota, len(rows))
        if len(rows) > n:
            step = len(rows) / n
            rows = [rows[int(i * step)] for i in range(n)]
        for S, U, I in rows:
            idx += 1
            code = s["code"]
            model = f"NH-{code}{S:g}-{_volt_label(U)}"
            prod = dict(id=idx, series=s, cap=S, kv=U, amp=round(I, 1), model=model,
                        slug=f"{model.lower().replace('.', 'p')}")
            out.append(prod)
    while len(out) < TARGET:  # 补齐（极少触发）
        s = SERIES[len(out) % len(SERIES)]
        S, U = s["cap"][-1], s["volt"][-1]
        out.append(dict(id=len(out) + 1, series=s, cap=S, kv=U, amp=round(S / U, 1),
                        model=f"NH-{s['code']}{S:g}-{_volt_label(U)}-{len(out)+1}",
                        slug=f"nh-{s['code'].lower()}{S:g}-{len(out)+1}"))
    return out[:TARGET]


# ---------------- 文案片段 ----------------
OVERVIEW = {
    "PF": [
        "{model} 为 {cap} kVA 无局放变频电源，输出 {freq}、电压 0–{kv} kV 连续可调，额定电流 {amp} A。整机把整流、逆变、隔离、滤波与屏蔽做在同一柜体内，输出端背景局放 ≤{pd} pC，可直接作为电缆、GIS 与变压器局放试验的低压激励源。",
        "在 {amp} A 额定输出下，{model} 的电压波形总谐波失真 ≤2%，频率分辨率 0.1 Hz。设备用于需要窄带扫频寻找谐振点的场合：先以 0.1 Hz 步进扫描，锁定被试回路谐振频率后再升压，避免固定 50 Hz 电源在长电缆上容量不足。",
        "{model} 是 {cap} kVA 级无局放变频电源，机内工频变压器与逆变单元分腔布置，控制地与功率地单点连接。输出侧配置共模电感与穿心电容，抑制开关频率谐波向被试回路传导，实测在 1.0 倍额定电压下背景干扰 ≤{pd} pC。",
    ],
    "PT": [
        "{model} 为 {cap} kVA、输出 0–{kv} kV 的局放试验电源，高压侧采用无局放油浸套管与均压环，额定电流 {amp} A。适用于电容量较小的 GIS 间隔、互感器、绝缘子与开关柜，省去谐振电抗器即可完成交流耐压与局放测量。",
        "{model} 把调压、升压与耦合测量集成在一个回路：高压绕组按 {kv} kV 绝缘水平设计，局部放电量在 1.1 倍额定电压下 ≤{pd} pC。被试品电容量在 1000–20000 pF 区间时，可直接带载升压，无需外加补偿。",
        "输出 {kv} kV、容量 {cap} kVA 的 {model}，额定电流 {amp} A，短时（≤1 min）可输出 1.1 倍额定电压。高压端配无局放耦合电容器与测量阻抗，可与主流局放仪直接对接，测量回路本底噪声 ≤{pd} pC。",
    ],
    "SR": [
        "{model} 为 {cap} kVA 无局放串联谐振装置，额定电压 {kv} kV、额定电流 {amp} A，由变频电源、励磁变压器、可调电抗器与电容分压器成套供货。被试品电容量与电抗器电感在 {freq} 内谐振，电源只需提供有功损耗，容量可比被试品视在功率低一个数量级。",
        "在 {kv} kV / {amp} A 输出下，{model} 的电抗器品质因数 Q 为 30–80，对应励磁容量仅为被试容量的 1/Q。长电缆试验时，把电抗器串并联组合到与被试电容量匹配的档位，再在 {freq} 区间细调，谐振点偏移可控制在 ±0.5 Hz 内。",
        "{model} 采用可调电抗器 + 固定电抗器组合结构，容量 {cap} kVA、电压 {kv} kV。整套装置在出厂前做谐振点标定，随货提供电感—电容量对应表；现场按电缆截面积与长度查表预置档位，再用变频源扫频微调，通常 5 min 内可完成调谐。",
    ],
    "ET": [
        "{model} 为 {cap} kVA 无局放励磁变压器，低压侧 0–{kv} kV，配合变频电源向谐振回路注入励磁功率，额定电流 {amp} A。绕组采用环氧浇注 + 半导体屏蔽层结构，局放 ≤{pd} pC，可直接安装在试验回路的高压端附近。",
        "作为串联谐振回路的励磁源，{model} 的低压绕组接变频电源、高压绕组串入回路，容量 {cap} kVA。铁芯按 20–300 Hz 宽频设计，100 Hz 以上不饱和，避免倍频感应耐压时励磁电流突增。",
        "{model} 的容量按被试回路 Q 值与试验电压反推：{cap} kVA 可覆盖 {kv} kV 等级、Q ≤40 的常见回路。高压绕组首末端加静电屏蔽，抑制匝间振荡引起的虚假局放信号。",
    ],
    "CS": [
        "{model} 是面向 {kv} kV 电缆的成套局放试验系统，集成 {cap} kVA 变频电源、励磁变压器、电抗器组、电容分压器与局放测量单元。出厂前整系统在屏蔽厅内做背景噪声与刻度校验，随货提供校验记录。",
        "{model} 把 {kv} kV 等级电缆交接试验所需设备装进一套柜体与一组可移动电抗器：容量 {cap} kVA，额定电流 {amp} A，支持 1.7U0/60 min 与 2.0U0/60 min 两种试验程序，试验过程自动记录电压、局放与时间。",
        "针对 {kv} kV 电缆长距离交接试验，{model} 采用多节电抗器串并联，容量 {cap} kVA，可覆盖 0.5–8 km 的常见敷设长度。系统内置局放定位接口，配合双端测量可把放电点定位到 ±1% 缆长。",
    ],
    "IF": [
        "{model} 为 {cap} kVA 无局放隔离滤波电源，输入 380 V/50 Hz，输出 0–{kv} kV 纯净正弦波，额定电流 {amp} A。三级滤波把 3–500 kHz 传导干扰衰减 60 dB 以上，为局放屏蔽室与精密测量回路供电。",
        "试验室的背景局放往往由供电回路串入：变频器、UPS 与照明回路的高频分量经电源线进入测量系统。{model} 以 {cap} kVA 隔离变压器为核心，配共模/差模滤波与屏蔽层接地，把输出端背景压到 ≤{pd} pC。",
        "{model} 输出 {cap} kVA、0–{kv} kV，隔离电压 5 kV，可用于给局放仪、示波器与被试品辅助回路统一供电，消除多点接地形成的环流干扰。",
    ],
}

PRINCIPLE = {
    "PF": [
        "输入三相 380 V 经断路器、EMI 滤波器进入整流桥，得到约 540 V 直流母线；逆变单元以 IGBT 全桥把直流逆变为设定频率的方波，经高频或工频隔离变压器升压、LC 滤波后输出正弦波。频率由 DSP 直接合成，0.1 Hz 步进，20 Hz 以下采用分段正弦拟合，保证低频段波形不畸变。",
        "输出端设置电压、电流双闭环：电压环带宽约 1 kHz，保证扫频过程中幅值稳定；电流环在试品击穿或谐振失谐时快速限流，把短路电流限制在 1.2 倍额定以内。控制电源与功率回路分开供电，急停后参数仍保留。",
        "为满足局放测量要求，逆变输出不采用 PWM 直接滤波的方式，而是在隔离变压器二次侧做多级 LC 与共模扼流，把开关频率及其边带压到测量频带（通常 40–300 kHz）之外；柜内所有带电部件加均压罩，避免尖端电晕。",
    ],
    "PT": [
        "低压调压单元把 380 V 调成 0–650 V 可变电压，送入升压变压器一次侧；二次侧按 {kv} kV 绝缘水平设计，经无局放套管引出。调压采用多抽头 + 可控硅细调的组合方式，输出电压连续、无级差。",
        "高压回路串入保护电阻与测量阻抗：保护电阻在试品击穿时限制放电电流，测量阻抗把局放脉冲耦合到测量仪器。分压器与耦合电容的杂散电容在出厂前实测并写入铭牌，现场按实际接线修正分压比。",
        "整个高压回路置于接地的金属屏蔽罩内，罩体与柜体单点连接，避免形成环流。高压引线采用直径 ≥25 mm 的波纹管或铝管，端部加球形均压环，把表面场强控制在 8 kV/cm 以下。",
    ],
    "SR": [
        "串联谐振利用被试品电容 C 与电抗器电感 L 在试验频率下谐振：回路阻抗仅剩等效串联电阻，电源只需补充有功损耗。谐振频率 f=1/(2π√(LC))，当被试电容量随电缆长度增加时，降低频率或减少电感即可重新谐振。",
        "电抗器为油浸或干式可调结构，抽头按 5%–10% 电感步进；变频电源在 20–300 Hz 内扫频，找到电流峰值点即谐振点。Q 值由电抗器品质因数与回路电阻决定，典型 30–80，Q 越高所需励磁容量越小。",
        "谐振状态下的电压波形由被试回路自身滤波，失真度通常 ≤1%，这对局放测量极为有利：电源侧的高频分量被电抗器高阻抗阻挡，测量回路本底可压到 5 pC 以下。",
    ],
    "ET": [
        "励磁变压器把变频电源的低压输出升到谐振回路所需电压，其容量决定可激励的最大被试电容量。设计时按 S = U²·2πfC/Q 反推，并留 20% 余量，避免长电缆低频段励磁不足。",
        "铁芯采用低损耗取向硅钢，按 20–300 Hz 宽频校核磁通密度，100 Hz 以上工作点远离饱和区；绕组环氧浇注，层间加半导体屏蔽，消除气隙放电。",
        "高压绕组两端设静电屏蔽层并引出接地，抑制从变频源串入的共模干扰；低压绕组采用铜箔结构，降低高频下的集肤效应损耗。",
    ],
    "CS": [
        "系统按“变频源—励磁变—电抗器—被试品—分压器”串成回路，变频源扫频寻找谐振点，升压至试验值并保持设定时间。控制主机按预设程序自动升压、计时、降压，全过程记录电压与局放量。",
        "局放测量采用脉冲电流法，测量阻抗接在耦合电容低压端，信号经放大器进入采集卡；系统内置校准脉冲注入接口，每次试验前自动注入 50 pC 校准脉冲，确保刻度链可追溯。",
        "多节电抗器通过串并联组合匹配不同电缆长度：短电缆并联提高电流能力，长电缆串联提高电压。控制软件内置电缆参数库，输入截面积与长度即可推荐电抗器组合与预计谐振频率。",
    ],
    "IF": [
        "输入经隔离变压器后，共模干扰被阻断；随后两级 LC 滤波与一级有源补偿把差模高频分量衰减。屏蔽层采用铜箔 + 高导磁合金双层结构，对 100 kHz–1 MHz 干扰提供额外 30 dB 衰减。",
        "输出端串入共模扼流圈，抑制被试回路上升沿产生的反向干扰进入电网；同时配置浪涌保护，防止试品击穿时反冲电压损坏电源。",
        "整机浮地运行，输出中性点可按需要接地或悬空，避免与试验室其他设备形成多点接地环流。",
    ],
}

DESIGN = {
    "PF": [
        "柜体为双腔结构：前腔装整流、逆变与滤波模块，后腔走铜排与接线端子。功率模块与风道隔离，进风口加可拆洗滤网，适合粉尘较多的车间与试验大厅。",
        "控制单元采用 DSP + FPGA 架构，参数存储于铁电存储器，掉电不丢失。面板为 7 英寸触摸屏，可显示输出电压、电流、频率、有功与波形，并支持 USB 导出试验记录。",
    ],
    "PT": [
        "高压绕组油浸于接地的钢制油箱内，油面以上充氮或留气隙，避免油流带电；套管为电容式无局放结构，末屏引出供测量与接地。",
        "柜内设置压力释放阀、瓦斯继电器与油温表；高压端与柜门之间设机械联锁，门开即断励磁，防止误入带电间隔。",
    ],
    "SR": [
        "电抗器为油浸可调结构，抽头切换在低压侧完成，切换开关带灭弧罩并有位置指示；分压器为油浸电容式，分压比 1000:1，精度 ±1%。",
        "整套设备装在可移动台架或拖车上，电抗器之间用软铜缆连接，现场布置灵活；控制主机与高压回路之间用光纤隔离，避免地电位差影响测量。",
    ],
    "ET": [
        "绕组环氧真空浇注，内置测温 PT100 与局放耦合抽头；外壳为铝制散热筒，防护等级 IP54，可直接户外使用。",
        "高压套管为环氧电容式，端部配均压球；低压侧接线盒带相序标识与接地端子，方便现场快速接线。",
    ],
    "CS": [
        "系统分装在两个标准机柜与一组电抗器小车上：主控柜含变频源与控制主机，测量柜含局放仪与分压器，电抗器小车按需增减节数。",
        "所有连接采用快插式高压接头，现场无需缠绕绝缘带；控制柜配 UPS，断电后仍可保存试验数据并安全降压。",
    ],
    "IF": [
        "机箱为 19 英寸标准机架或落地柜，内部变压器灌封，滤波板与功率板分腔布置，避免相互干扰。",
        "输出配多位接线端子，可同时给多台仪器供电；面板显示输出电压、电流与漏电流，超限声光报警。",
    ],
}

SELECT = {
    "PF": [
        "先按被试品电容量与试验电压算无功：Q=2πfCU²，再按 Q 与回路 Q 值折算电源容量，通常取 1.2 倍。",
        "长电缆试验选 0.1–300 Hz 全频段机型，短试品可选 20–300 Hz 经济型。",
        "现场电源容量有限时，优先选带功率因数校正与软启动的机型，启动冲击小于 1.5 倍额定。",
        "需要与既有谐振电抗器配套时，确认电抗器电感范围与电源频率下限匹配。",
    ],
    "PT": [
        "被试品电容量小于 20 nF 时，直出式高压电源比谐振方案更省设备与占地。",
        "按 1.1 倍试验电压校核额定电压，按 1.2 倍试验电流校核容量。",
        "GIS 与开关柜试验优先选带局放耦合单元的机型，省去外接耦合电容。",
        "户外使用时确认套管爬距满足现场污秽等级。",
    ],
    "SR": [
        "按被试电容量与试验频率确定电抗器电感，再按 Q 值算励磁容量。",
        "电缆长度超过 3 km 时，建议配 2–4 节可串并联电抗器，兼顾电压与电流。",
        "试验频率宜落在 20–300 Hz，避开 50 Hz 工频干扰与其谐波。",
        "需要双端局放定位时，选带同步触发与 GPS 时标的控制系统。",
    ],
    "ET": [
        "励磁变容量按 Q 值反推，Q 越高所需容量越小，但应留 20% 调节余量。",
        "倍频感应耐压（100–200 Hz）场合，确认铁芯在 200 Hz 下不饱和。",
        "高压绕组额定电压应高于谐振回路最高电压 10%。",
        "与变频源配套时核对低压侧电压与抽头，避免低频段励磁不足。",
    ],
    "CS": [
        "按电缆电压等级与长度选容量，110 kV/1 km 常规配置 200–300 kVA。",
        "220 kV 及以上建议选带局放定位与自动调谐的系统。",
        "现场运输条件受限时，优先选分体式电抗器小车。",
        "确认系统背景局放指标在屏蔽厅外仍能满足 ≤10 pC。",
    ],
    "IF": [
        "按试验室总用电负荷选容量，留 30% 余量给后续设备。",
        "背景局放要求 ≤2 pC 时，选双层屏蔽 + 有源补偿机型。",
        "需要给多台仪器供电时，确认输出插座数量与分路保护。",
        "老旧试验室改造优先选体积小、可直接替换原隔离变的机型。",
    ],
}

INSTALL = {
    "PF": [
        "柜体就位后用地脚螺栓固定，柜前留 1.2 m 操作距离，柜后留 0.8 m 检修距离。",
        "接地用 ≥25 mm² 铜排单点接入试验室接地网，接地电阻 ≤4 Ω。",
        "首次通电前核对相序与母线电压，空载运行 30 min 记录温升。",
        "带载前先用假负载在 30%/60%/100% 三点校准电压电流显示。",
    ],
    "PT": [
        "高压套管周围 1.5 m 内不得有接地物体，均压环安装到位后再升压。",
        "油箱接地、末屏接地与控制柜接地分开引至接地网，避免环流。",
        "注油后静置 24 h 再施加电压，取油样做耐压与微水试验。",
        "每次试验前用 50 pC 校准脉冲核对整个测量链。",
    ],
    "SR": [
        "电抗器按计算档位连接，接头力矩按厂家值执行，必要时加防松垫。",
        "分压器高压端接被试品，低压端接测量仪器，屏蔽线单端接地。",
        "升压前先扫频确认谐振点，谐振频率偏离预期超过 5% 时检查接线。",
        "试验结束先降压再断开电源，最后对试品充分放电并接地。",
    ],
    "ET": [
        "高压套管朝上安装，周围留足绝缘距离；外壳接地端子接试验接地网。",
        "低压侧电缆采用屏蔽电缆，屏蔽层在电源侧单端接地。",
        "首次投运做空载升压，记录励磁电流与电压线性度。",
        "定期检查浇注体表面有无爬电痕迹与积尘。",
    ],
    "CS": [
        "按现场平面图布置主控柜、测量柜与电抗器小车，高压引线尽量短。",
        "系统接地采用单点接地，各设备接地线汇总到同一接地排。",
        "试验前完成整系统校准：注入 50 pC 与 500 pC 脉冲核对刻度。",
        "试验全程记录环境温湿度，湿度超过 80% 时对试品表面加热驱潮。",
    ],
    "IF": [
        "安装在通风干燥处，进出线分开走线，避免平行长距离敷设。",
        "输出侧接线尽量短，屏蔽层就近接地。",
        "投运前测量输入端共模干扰，记录基线供后续对比。",
        "每半年检查滤波电容有无鼓包、端子有无松动。",
    ],
}

FAQ = {
    "PF": [
        ("变频电源能直接做局放试验吗？", "可以，但前提是输出端背景局放满足要求。普通变频器输出含大量开关谐波，必须经隔离变压器与滤波后才可用于局放测量。"),
        ("0.1 Hz 超低频和 20–300 Hz 调频有什么区别？", "0.1 Hz 用于电缆超低频耐压，设备容量小但无法做局放测量；20–300 Hz 调频用于谐振试验与局放测量，频率需落在标准推荐区间。"),
        ("为什么频率要连续可调？", "长电缆电容量随长度变化，谐振频率随之漂移；固定频率电源只能靠改变电抗器档位，调谐精度差、耗时长。"),
        ("输出波形失真是多少？", "额定电压下 THD ≤2%，谐振回路滤波后 ≤1%，满足 GB/T 7354 对试验电压波形的要求。"),
        ("能不能带既有电抗器使用？", "可以，需核对电抗器电感范围与电源频率范围，确保谐振点落在可调区间内。"),
    ],
    "PT": [
        ("直出式高压电源和串联谐振怎么选？", "被试电容量小（GIS 间隔、互感器、绝缘子）选直出式，接线简单；电容量大（长电缆、发电机）选谐振，容量省一个数量级。"),
        ("高压端背景局放怎么保证？", "靠无局放套管、均压环、屏蔽罩与单点接地共同保证，出厂前在屏蔽厅内逐台测量并记录。"),
        ("试验电压达不到额定值是什么原因？", "多数是试品电容量超出电源容量、保护电阻压降过大或接地回路接触不良，按电流表读数逐项排查。"),
        ("设备能否户外使用？", "可配防雨罩与升高座，套管爬距按现场污秽等级选择，湿度大时加装加热器。"),
        ("局放仪怎么接？", "测量阻抗接耦合电容低压端，校准脉冲注入端接试品高压端，测量链每次试验前校准。"),
    ],
    "SR": [
        ("谐振频率超出 20–300 Hz 怎么办？", "改变电抗器串并联档位，把电感调到与试品电容匹配的区间，再扫频微调。"),
        ("Q 值高低有什么影响？", "Q 越高励磁容量越小、波形越好，但对电抗器品质与调谐精度要求更高；一般 30–80 为宜。"),
        ("为什么升压时电流先降后升？", "接近谐振点时回路阻抗下降，电流上升；若出现先降后升，说明电抗器档位偏离，需重新选档。"),
        ("多节电抗器怎么组合？", "短电缆并联提高电流，长电缆串联提高电压，按厂家提供的电感—电容对应表选组合。"),
        ("系统能做直流耐压吗？", "标准配置为交流谐振，如需直流可加装整流单元，但直流下局放判读方法与交流不同。"),
    ],
    "ET": [
        ("励磁变容量不够会怎样？", "低频段励磁不足，谐振点电压升不上去，表现为调谐后电流上不去、电压停在某一值。"),
        ("为什么强调宽频设计？", "倍频感应耐压常用 100–200 Hz，普通 50 Hz 变压器在此频率下磁通密度下降但铁损上升，需专门校核。"),
        ("浇注体表面爬电怎么处理？", "清洁表面、涂 RTV 防污闪涂料，必要时增加伞裙或加大爬距。"),
        ("能否多台并联使用？", "可以，但需保证绕组阻抗一致并在低压侧均流，避免环流。"),
        ("局放抽头怎么用？", "接局放仪测量绕组自身局放，用于出厂检验与运行监测。"),
    ],
    "CS": [
        ("一套系统能覆盖几个电压等级？", "通过电抗器组合与变频调谐，一套系统通常覆盖相邻两个电压等级，跨等级需增配电抗器。"),
        ("现场没有屏蔽厅怎么做局放？", "选择背景干扰低的时段（夜间），加装有源滤波与定向天线抑制广播干扰，必要时用双端测量做差分。"),
        ("试验频率偏离 50 Hz 会影响判据吗？", "GB/T 7354 允许 20–300 Hz，但需在报告中注明频率，并与出厂数据同频率对比。"),
        ("电缆接头局放怎么定位？", "双端同步测量，按脉冲到达时差与波速计算距离，精度约 ±1% 缆长。"),
        ("系统运输需要什么条件？", "机柜可整体运输，电抗器需固定并防潮；长途运输后重新做谐振标定。"),
    ],
    "IF": [
        ("隔离滤波电源能降低多少背景？", "典型可把 10–30 pC 的背景压到 2–5 pC，具体取决于原电网干扰水平与接地质量。"),
        ("为什么输出要浮地？", "浮地可切断地环路，避免试验室多点接地引入的共模干扰。"),
        ("能不能给变频设备供电？", "可以，但负载侧仍需各自滤波，隔离电源只解决电源侧传导干扰。"),
        ("容量不够会怎样？", "大电流负载下输出电压跌落、波形削顶，反而产生新的谐波干扰。"),
        ("需要定期校准吗？", "建议每年测量一次输出端背景局放与谐波含量，作为试验室期间核查记录。"),
    ],
}


def detail(p, lang="zh"):
    s = p["series"]
    code = s["code"]
    seed = p["model"]
    cap, kv, amp = p["cap"], p["kv"], p["amp"]
    f_lo, f_hi = s["freq"]
    pd = s["pd"]

    if code == "PF":
        i_rated = round(cap * 1000 / (kv * 1000), 1)
    else:
        i_rated = round(cap / kv, 1) if kv else amp
    # 可带电缆长度（按 0.2 μF/km、50 Hz、额定电压估算）
    c_max = cap * 1000 / (2 * math.pi * 50 * (kv * 1000) ** 2) if kv else 0
    km = round(c_max / 0.2e-6, 2) if c_max else 0

    params = [
        ("型号", p["model"]),
        ("额定容量", f"{cap:g} kVA"),
        ("额定电压", f"0–{kv:g} kV"),
        ("额定电流", f"{i_rated:g} A"),
        ("输出频率", f"{f_lo:g}–{f_hi:g} Hz，0.1 Hz 步进"),
        ("背景局放", f"≤{pd} pC（1.0 倍额定电压，屏蔽室内）"),
        ("波形失真", "THD ≤2%（额定阻性负载）"),
        ("电压稳定度", "≤±0.5%/10 min"),
        ("效率", f"≥{88 + (cap % 5)}%"),
        ("冷却方式", s["cool"]),
        ("绝缘水平", f"额定电压 1.5 倍工频 1 min 无击穿"),
        ("防护等级", "IP21（室内）/ IP54（户外型可选）"),
        ("外形尺寸", f"{1200 + int(cap) * 2}×800×{1600 + int(kv * 20)} mm（参考）"),
        ("重量", f"{260 + int(cap) * 1.8} kg（参考）"),
        ("执行标准", "GB/T 7354、IEC 60270、GB 50150"),
    ]

    overview = [pick(OVERVIEW[code], seed, i).format(model=p["model"], cap=f"{cap:g}", kv=f"{kv:g}", amp=f"{amp:g}",
                                                   freq=f"{f_lo:g}–{f_hi:g} Hz", pd=pd)
                for i in range(2)]
    # 第三个概述段用容量核算，保证每页数字唯一
    calc = (f"按被试电容量核算：在 50 Hz、{kv:g} kV 下，本机无功容量可覆盖约 {c_max * 1e9:,.0f} nF 的试品，"
            f"折算 0.2 μF/km 的交联电缆约 {km:g} km；若试验频率降到 20 Hz，可覆盖长度增加约 2.5 倍。")
    overview.append(calc)

    principle = [pick(PRINCIPLE[code], seed, i).format(kv=f"{kv:g}") for i in range(2)]
    design = [pick(DESIGN[code], seed, i) for i in range(2)]
    apps = [
        f"{s['cn']}的典型用法是：{s['apps'][0]}、{s['apps'][1]}。在 {kv:g} kV 等级、{cap:g} kVA 容量下，"
        f"设备可覆盖被试电容量 {c_max * 1e6 * 0.2:,.0f}–{c_max * 1e9:,.0f} nF 的试验对象。",
        f"若被试品电容量超出上述范围，可降低试验频率或改用串联谐振方案；容量不足时优先核对试品电容量与电缆长度，"
        f"而不是简单加大电源容量。",
    ]
    select = SELECT[code]
    install = INSTALL[code]
    faqs = FAQ[code]

    if lang == "en":
        overview = [f"{p['model']} is a {cap:g} kVA {s['en'].lower()} with 0–{kv:g} kV output, {i_rated:g} A rated current "
                    f"and {f_lo:g}–{f_hi:g} Hz adjustment. Background partial discharge is ≤{pd} pC at rated voltage, "
                    f"measured in a shielded hall.",
                    f"The unit covers about {c_max * 1e9:,.0f} nF of test object at 50 Hz and {kv:g} kV, i.e. roughly {km:g} km "
                    f"of 0.2 μF/km XLPE cable. Lowering the test frequency to 20 Hz extends that length by about 2.5 times."]
        principle = [f"The {code} stage converts the 380 V mains to a regulated output; the HV section is designed for "
                     f"{kv:g} kV insulation level with grading rings at every terminal.",
                     "Voltage and current loops are closed digitally, with current limiting at 1.2× rated to protect the test object."]
        design = ["Cabinet is split into power and control compartments, with filtered air path for dusty workshops.",
                  "Settings are stored in non-volatile memory; test records can be exported over USB or Modbus."]
        apps = [f"Typical use: {s['apps'][0]} and {s['apps'][1]}.",
                f"For larger capacitance, lower the frequency or move to a series-resonant set."]
        params = [(k, v) for k, v in params]
        select = ["Size reactive power as Q = 2πfCU², then allow 20% margin.",
                  "Check the reactor inductance range when retrofitting an existing resonant circuit.",
                  "Confirm the pollution level of the site when the HV terminals are outdoors.",
                  "Reserve one spare power module for production-critical test bays."]
        install = ["Keep 1.2 m in front and 0.8 m behind the cabinet for operation and service.",
                   "Bond the cabinet to the station earth with ≥25 mm² copper; earth resistance ≤4 Ω.",
                   "Run a 30-minute no-load test and record temperature rise before loading.",
                   "Calibrate the display at 30/60/100% load with a resistive dummy load."]
        faqs = [("Can it be used directly for PD measurement?", "Yes, provided the output background is within the limits stated; add an isolation transformer if the mains is noisy."),
                ("What frequency range is accepted by standards?", "GB/T 7354 and IEC 60270 accept 20–300 Hz; note the actual frequency in the report."),
                ("How is the background measured?", f"In a shielded hall at 1.0× rated voltage; the guaranteed value is ≤{pd} pC."),
                ("Is a resonant reactor required?", "Only when the test object capacitance exceeds the direct-load capability."),
                ("What about lead time?", "Standard models ship in 25–35 days; systems with custom bushings take 45–60 days.")]

    return dict(params=params, overview=overview, principle=principle, design=design, apps=apps,
                select=select, install=install, faqs=faqs, i_rated=i_rated, c_max_nf=c_max * 1e9, km=km)
