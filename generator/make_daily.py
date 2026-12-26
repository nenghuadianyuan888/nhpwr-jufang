# -*- coding: utf-8 -*-
"""每日增量文章：在 1000 篇基线之外，按天追加 N 篇（默认 10），写入 daily.json。

用法：
    python3 generator/make_daily.py --n 10            # 追加今天的 10 篇
    python3 generator/make_daily.py --n 10 --dry-run  # 只看标题不落盘
"""
import argparse, datetime, json, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import jf_articles as JA
from jf_data import IND, ART_CATS

DAILY_PATH = JA.DAILY_PATH

# 与基线 1000 篇不同的措辞池，每类 10 条
T = {
    "selection": [
        "{ind}局放试验电源：按{u0}kV试品电容定容量的四步算法",
        "{u0}kV {ind}局放试验，直出式与谐振式的成本差在哪",
        "给{ind}配局放电源：容量、频率下限与过载三个数怎么定",
        "{ind}无局放电源选型：从试验大纲倒推设备参数",
        "{u0}kV {ind}试验电源余量留给谁",
        "{ind}局放试验电源的容量上限被什么限制",
        "{u0}kV {ind}局放试验：一体机能否替代分体配置",
        "{ind}局放电源 Q 值与励磁容量的换算表怎么用",
        "{u0}kV {ind}试验设备的一次性配置思路",
        "{ind}局放试验电源的频段覆盖与试品长度关系",
    ],
    "method": [
        "{ind}局放试验：{u0}kV 下测量系统的搭建顺序",
        "{u0}kV {ind}局放测量的校准与复核流程",
        "{ind}局放试验：起始电压、熄灭电压的判别细节",
        "{u0}kV {ind}耐压与局放同测的接线校核",
        "{ind}局放试验中分压器与耦合电容的配合",
        "{u0}kV {ind}局放试验的抗干扰布线与接地",
        "{ind}局放试验：脉冲电流法的量程与灵敏度设置",
        "{u0}kV {ind}试验升压曲线的记录规范",
        "{ind}局放试验报告里必须写清的六个数据",
        "{u0}kV {ind}局放试验的环境条件修正方法",
    ],
    "fault": [
        "{ind}局放试验异常：从{u0}kV升压曲线读故障",
        "{u0}kV {ind}试验中局放量突增的定位思路",
        "{ind}局放试验：背景噪声与真实放电的五分法",
        "{u0}kV {ind}试验电源保护动作的排查顺序",
        "{ind}局放试验谐振点找不到的六种原因",
        "{u0}kV {ind}试验电压波形异常的溯源方法",
        "{ind}局放试验数据离散度大怎么处理",
        "{u0}kV {ind}试验中途停机的复现与记录",
        "{ind}局放试验接地回路故障的现场判断",
        "{u0}kV {ind}试验后试品复测的比对要点",
    ],
    "procurement": [
        "{ind}局放试验系统采购：技术协议的关键条款",
        "{u0}kV {ind}试验设备招标参数的设定边界",
        "{ind}局放电源供应商比价：五项拆分法",
        "{u0}kV {ind}试验系统到货验收的实测项目",
        "{ind}局放试验设备合同里的交付边界",
        "{u0}kV {ind}试验系统质保与备件条款",
        "{ind}局放电源采购：背景局放指标怎么写才可验收",
        "{u0}kV {ind}试验设备的总拥有成本测算",
        "{ind}局放试验系统验收测试的第三方见证",
        "{u0}kV {ind}试验设备采购的常见争议点",
    ],
    "operation": [
        "{ind}局放试验现场作业的安全管控要点",
        "{u0}kV {ind}试验的操作票与监护分工",
        "{ind}局放试验设备的年度保养清单",
        "{u0}kV {ind}试验前后试品的放电与接地",
        "{ind}局放试验室的环境与接地维护",
        "{u0}kV {ind}试验人员的资格与复训要求",
        "{ind}局放试验数据归档与追溯方法",
        "{u0}kV {ind}试验设备的运输与就位注意",
        "{ind}局放试验的应急预案与常见处置",
        "{u0}kV {ind}试验设备的绝缘监督周期",
    ],
}

TE = {
    "selection": [
        "Sizing a PD-free supply for {ind} at {u} kV: a four-step method",
        "Direct HV versus series resonance for {ind} PD tests at {u} kV",
        "Capacity, frequency floor and overload: three numbers for {ind} PD supplies",
        "Choosing a PD-free supply for {ind} from the test procedure backwards",
        "How much margin does a {u} kV {ind} PD supply need",
        "What limits the upper capacity of a {ind} PD test supply",
        "One-box or two-box configuration for {u} kV {ind} PD testing",
        "Using circuit Q to size excitation for {ind} PD supplies",
        "A one-pass equipment list for {u} kV {ind} PD testing",
        "Frequency coverage versus test object length for {ind} PD supplies",
    ],
    "method": [
        "{ind} PD test at {u} kV: the order to build the measuring circuit",
        "Calibration and re-check routine for {u} kV {ind} PD measurement",
        "Inception and extinction voltage: practical discrimination for {ind}",
        "Wiring check when {u} kV {ind} withstand and PD run together",
        "Matching divider and coupling capacitor for {ind} PD tests",
        "Wiring and earthing against interference in {u} kV {ind} PD tests",
        "Range and sensitivity settings for the pulse current method on {ind}",
        "Recording the voltage ramp for {u} kV {ind} tests",
        "Six numbers every {ind} PD report must state",
        "Correcting ambient conditions in {u} kV {ind} PD tests",
    ],
    "fault": [
        "Reading faults from the ramp curve in {ind} PD tests at {u} kV",
        "Locating a PD step increase during {u} kV {ind} testing",
        "Five ways to separate background noise from real discharge in {ind}",
        "Troubleshooting supply protection trips in {u} kV {ind} tests",
        "Six reasons a {ind} PD circuit will not find resonance",
        "Tracing waveform distortion in {u} kV {ind} tests",
        "Handling scattered readings in {ind} PD tests",
        "Reproducing and recording an aborted {u} kV {ind} test",
        "Judging earth path faults on site during {ind} PD tests",
        "Re-test comparison points after a {u} kV {ind} test",
    ],
    "procurement": [
        "Key clauses in a {ind} PD test system contract",
        "Setting tender parameters for {u} kV {ind} test equipment",
        "Five-line comparison when {ind} PD supply quotes differ",
        "Acceptance measurements on delivery of a {u} kV {ind} system",
        "Defining the delivery boundary for {ind} PD test equipment",
        "Warranty and spares clauses for {u} kV {ind} test systems",
        "Writing a verifiable background PD clause for {ind} supplies",
        "Total cost of ownership for {u} kV {ind} test equipment",
        "Third-party witness testing of a {ind} PD test system",
        "Common disputes when buying {u} kV {ind} test equipment",
    ],
    "operation": [
        "Safety control points for on-site {ind} PD testing",
        "Permit and supervision split for {u} kV {ind} tests",
        "Annual maintenance list for {ind} PD test equipment",
        "Discharging and earthing before and after {u} kV {ind} tests",
        "Hall environment and earthing upkeep for {ind} PD testing",
        "Competence and refresher requirements for {u} kV {ind} test staff",
        "Archiving and traceability of {ind} PD test data",
        "Transport and siting of {u} kV {ind} test equipment",
        "Emergency response for {ind} PD testing",
        "Insulation supervision intervals for {u} kV {ind} test equipment",
    ],
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=10)
    ap.add_argument("--date", default=datetime.date.today().isoformat())
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--force", action="store_true", help="当日已有文章时仍然再生成一批")
    args = ap.parse_args()

    existing = json.load(open(DAILY_PATH, encoding="utf-8")) if os.path.exists(DAILY_PATH) else []
    if not args.force:
        same = [d for d in existing if d.get("date") == args.date]
        if same:
            # 幂等保护：同一天重复触发（重跑 workflow）时不再生成，避免 slug 冲突与重复 URL
            print(json.dumps([dict(slug=d["slug"], cat=d["cat"], title=d.get("title_zh", ""),
                                   title_en=d.get("title_en", "")) for d in same], ensure_ascii=False))
            print(f"skip: {args.date} 已生成 {len(same)} 篇", file=sys.stderr)
            return
    used_titles = {d["title_zh"] for d in existing} | {d.get("title_en", "") for d in existing}
    for a in JA.plan("zh") + JA.plan("en"):
        used_titles.add(a["title"])

    day = datetime.date.fromisoformat(args.date)
    seq0 = (max([d.get("seq", 0) for d in existing]) if existing else 0) + 1
    new = []
    for i in range(args.n):
        cat = ART_CATS[i % len(ART_CATS)]["slug"]
        # 行业与电压按日期轮转，保证跨天不重复题材
        ind = IND[(day.toordinal() * 7 + i * 3) % len(IND)]
        u0s = ind["u0"]
        u0 = u0s[(day.toordinal() + i) % len(u0s)]
        seed = f"daily-{args.date}-{cat}-{i}-{ind['key']}-{u0:g}"

        tz = T[cat][(day.toordinal() + i * 3) % len(T[cat])].format(ind=ind["name"], u0=f"{u0:g}")
        te = TE[cat][(day.toordinal() + i * 3) % len(TE[cat])].format(ind=ind["en"], u=f"{u0:g}")
        c = JA._calc(seed, ind, u0)
        n2 = 0
        while tz in used_titles:
            n2 += 1
            tz = tz.split("（")[0] + f"（{c['c']:,} pF 算例 {n2}）"
        used_titles.add(tz)
        if te in used_titles:
            te = f"{te} ({c['c']:,} pF case)"
        used_titles.add(te)

        new.append(dict(seq=seq0 + i, date=args.date, cat=cat, ind=ind["key"], u0=u0, seed=seed,
                        slug=f"daily-{args.date.replace('-', '')}-{cat}-{i + 1}",
                        title_zh=tz, title_en=te))

    if not args.dry_run:
        json.dump(existing + new, open(DAILY_PATH, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps([dict(slug=x["slug"], cat=x["cat"], title=x["title_zh"], title_en=x["title_en"])
                      for x in new], ensure_ascii=False))


if __name__ == "__main__":
    main()
