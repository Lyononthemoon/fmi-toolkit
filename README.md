# FMI Toolkit — Multi-dimensional Fat-mimetic Index

Portable implementation of the **FMI** framework: score a set of fat-mimetic
gels against a reference material (PBF, pork backfat) on six measurement
axes, aggregate into a single 0–1 index, and attach uncertainty,
robustness and factor attribution — reproducibly, on any machine.

计算核心零依赖（纯 Python 标准库）；Excel 读写为可选增强（`openpyxl`）。

```
git clone <repo> && cd fmi-toolkit
pip install openpyxl          # 可选：xlsx 输入/报告
py -3 -m unittest discover -s tests    # 验收：应 10/10 通过
```

---

## 1. 原理（五层管线）

1. **轴与域**（六轴两域，照搬原方案）

   | 域 | 轴 | 含义 |
   |---|---|---|
   | 质构 (texture, 2 轴) | `H` | TPA 硬度 |
   | | `C` | TPA 内聚性 |
   | 烹饪 (cooking, 4 轴) | `U` | 颜色转变均一性 Hpix（20 min） |
   | | `BI` | 褐变指数（20 min） |
   | | `y0` | 快速失重幅度（一阶动力学拟合） |
   | | `CL` | 总烹饪损失 |

2. **轴得分**：`S = min(r, 1/r)`，`r = 样品值 / PBF值`。
   方向无关（2 倍过硬与 1/2 过软同罚）、有界 `(0, 1]`、乘性语义（与量纲无关）。

3. **两级几何平均**：域分 = 域内各轴 S 的几何平均；
   `FMI = sqrt(质构域 × 烹饪域)` —— 两域永远对半开，且任何一轴崩塌都会拖垮总分
   （几何平均不允许长板补短板）。参考物 PBF 每轴 S ≡ 1，只作分母，不进排名。

4. **蒙特卡洛不确定度**（默认 10⁴ 抽样、seed 42）：
   每轴乘性扰动 `值 × (1 + N(0, CV))`，`CV = SD/M` 来自输入表；
   同一 replicate 内 PBF 分母误差对各样品**共享**（保留共分母相关）。
   产出均值 ± SD、95% 分位 CI、P(rank 1)、P(rank ≤ 2)、两两 P(A > B)。

5. **PBF 自比较参考带**：每轴抽两个独立 PBF 复制、令其互为样品与参考走完整管线
   —— 得到"真实 PBF 复制品自评"的分数分布（原数据集 0.897 ± 0.039，
   CI [0.816, 0.958]）。没有凝胶的 CI 触到该带 = 不存在整体 PBF 级模拟者。

**稳健性三件套**（全部确定性重算）：
- **LOO** 留一轴：剔除任一轴，家族结构不变才算结论稳；
- **权重扫描**：质构域权重 0.25–0.75 + 六轴全等权共 8 种方案；
- **指标替换变体**：如 U 轴 Hpix → Hrad（抗光泽径向剖面），检验结论对
  单一指标定义的敏感性。

**配对对比**：设计变量两两配对（蛋白/比例/加入方式…），逐轴给 ΔS 与 ΔFMI，
回答"哪个变量动了哪条轴"。

## 2. 快速上手

```bash
py -3 -m fmi --template .                    # 生成 inputs_template.csv + contrasts_template.csv
#   —— 填表：每样品一行（M ± SD × 六轴），PBF 一行（重新实测的参考值）
py -3 -m fmi inputs_template.csv -o report.xlsx --contrasts contrasts_template.csv
```

输出（stdout 摘要 + xlsx 报告）：
`Inputs / Scores / MonteCarlo / LOO / weight_scan / Contrasts / Variants / README`
八个 sheet（无 openpyxl 时自动落 CSV）。

## 3. 输入表规范

CSV（或 xlsx 首个 sheet），一行一样品、参考物行必须存在：

```
sample,H_M,H_SD,C_M,C_SD,U_M,U_SD,BI_M,BI_SD,y0_M,y0_SD,CL_M,CL_SD
PBF,72.895,5.924,0.805,0.034,13.528,3.394,50.1378,4.1827,88.379,1.503,23.412,3.801
GEL1,...
```

可选列：

| 列 | 作用 |
|---|---|
| `<axis>_R0` | 锚定比值：该轴得分直接用此 sample/PBF 比值，不用 M/M(PBF)（原方案中 H、C 两轴锚定 TPA 散点源） |
| `<axis>__<变体>_M` / `_SD` | 替代指标列（如 `U__Hrad_M`），自动触发 Variants 稳健性重算 |

约束：所有 M > 0、SD ≥ 0（蒙特卡洛需要 SD）；样品名唯一；**行序即蒙特卡洛
迭代序**（换序不改变分布，但逐位复现金标准需保持示例顺序）。

## 4. 移植到新项目（Maillard_reaction）清单

1. 重新实测 **PBF 六轴 M ± SD**（参考值独立于旧项目，直接填入 PBF 行）；
2. 每个新样品一行，同轴同法测量（轴定义、时间点、拟合方法与原方案对齐）；
3. H/C 若有更合适的散点锚定源，填 `H_R0`/`C_R0`，否则留空自动用均值比；
4. 设计 `contrasts.csv`（新项目的设计变量配对 + 标签）；
5. 轴准入论证照旧：每条轴要能回答"为何进、为何不排除"；排除项（如 aw、
   NMR 保留比等）在论文中给理由——这是方法的核心，不是参数。

## 5. 报告口径（三条，与原论文一致）

1. 前几名蒙特卡洛不可区分时不排座次，只报"不可区分"；
2. 家族间隙给 P 值（如 P(2:8 > 8:2) = 1.000）；
3. PBF 带表述为"真实 PBF 复制品自评水平"，不写成满分 1.0 的阈值。

## 6. 验收（golden test）

`tests/test_golden.py` 用参考数据集逐位复现全部已发表数值：

- 确定性 FMI：2S8A 0.6850 / 2C8A 0.6751 / 2C8AC 0.6590 / 2S8AC 0.6350 /
  8C2A 0.4313 / 8S2A 0.3900（Δ < 1e-9）；
- 蒙特卡洛（n = 10⁴, seed 42）逐位复现：每样品 mean/SD/CI/P(rank)、
  PBF 带 0.897 ± 0.039 [0.816, 0.958]、全部两两 P 值；
- LOO 6×6、权重扫描 8 方案、Panel B 七组对比 ΔFMI、Hrad 变体 FMI。

在任何新机器上先跑 `py -3 -m unittest discover -s tests`，
**10/10 通过即证明工具与参考实现等价**。

## 7. API（嵌入式使用）

```python
from fmi import FmiConfig, load_inputs, deterministic_scores, monte_carlo

cfg = FmiConfig()                      # 六轴两域；FmiConfig(reference="XXX") 换参考物
inp = load_inputs("inputs.csv", cfg)   # FmiInputs
det = deterministic_scores(inp, cfg)   # {sample: {axis: S, domain_*, FMI}}
mc  = monte_carlo(inp, cfg, n=10000, seed=42)
```

## 目录

```
fmi/            axes, core, inputs, mc, robustness, contrasts, report, __main__
fmi/data/       example_droplet_control.csv（金标准数据）, example_contrasts.csv
tests/          test_golden.py
```

## License

MIT
