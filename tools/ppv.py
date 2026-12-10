# -*- coding: utf-8 -*-
"""基率平原检查器（J4 · SID-F8 机械化）。

任何二分类主张（灵敏度 sensitivity / 特异度 specificity）在部署场景的
阳性预测值 PPV 由基率（患病率/异常率 prevalence）决定：

    PPV = sens · prev / (sens · prev + (1 − spec) · (1 − prev))

规则（预注册写定）：
  - 分类主张**必须披露目标场景的 prevalence**；未披露 ⇒ 主张判「受阻」；
  - 声称的 PPV 必须在披露 prevalence 下可复算，否则判「未通过」。
自测用例即文档 VEA 案例（AUC 0.93 的高分模型在 1% 基率下 PPV 仅 ~8%）。
"""
import argparse
import json
import sys


def ppv(prev, sens, spec):
    for name, v in (("prevalence", prev), ("sensitivity", sens), ("specificity", spec)):
        if not (0 <= v <= 1):
            raise ValueError("%s 必须在 [0,1]：%r" % (name, v))
    tp = sens * prev
    fp = (1 - spec) * (1 - prev)
    if tp + fp == 0:
        return 0.0
    return tp / (tp + fp)


def selftest():
    # 同一模型（sens=0.9, spec=0.9）：基率 1% vs 50%，PPV 差一个数量级
    low = ppv(0.01, 0.9, 0.9)
    high = ppv(0.5, 0.9, 0.9)
    assert abs(low - 0.0833) < 0.001, low
    assert abs(high - 0.9) < 1e-9, high
    # VEA 案例：AUC 0.93、患病率 1–2% ⇒ PPV 0.055–0.105（文档 SID-F8）
    ppv_1 = ppv(0.01, 0.93, 0.85)
    assert 0.05 <= ppv_1 <= 0.11, ppv_1
    print("selftest OK: prev1%%→PPV=%.4f | prev50%%→PPV=%.4f | VEA口径=%.4f" % (low, high, ppv_1))


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--selftest":
        selftest()
        sys.exit(0)
    ap = argparse.ArgumentParser()
    ap.add_argument("--prevalence", type=float, help="目标场景基率（必须披露）")
    ap.add_argument("--sensitivity", type=float)
    ap.add_argument("--specificity", type=float)
    ap.add_argument("--claimed-ppv", type=float, default=None, help="主张的 PPV（用于复算核对）")
    a = ap.parse_args()
    if a.prevalence is None:
        print(json.dumps({"verdict": "受阻",
                          "reason": "分类主张未披露目标场景 prevalence（SID-F8 基率平原）"},
                         ensure_ascii=False, indent=1))
        sys.exit(0)
    v = ppv(a.prevalence, a.sensitivity, a.specificity)
    out = {"verdict": "通过", "ppv": round(v, 6),
           "note": "基率 %.2f%% 下，每 %.0f 个阳性报警中约 %.0f 个为真"
                   % (a.prevalence * 100, 1 / max(v, 1e-9), 1)}
    if a.claimed_ppv is not None:
        if abs(a.claimed_ppv - v) > 0.01:
            out = {"verdict": "未通过", "ppv_computed": round(v, 6),
                   "ppv_claimed": a.claimed_ppv,
                   "reason": "主张 PPV 与披露基率下可复算值不符"}
    print(json.dumps(out, ensure_ascii=False, indent=1))
