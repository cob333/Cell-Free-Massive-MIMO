# Cell-Free Massive MIMO 博弈论功率控制实验说明

本项目使用 Stackelberg 思想建模 CPU/operator 的价格设置，并在用户侧采用非合作博弈求解上行功率控制问题。

## 运行环境

- Python 3.9 及以上
- 现代浏览器，用于运行 `sims/` 前端模拟器

## 复现实验

在项目根目录运行：

```bash
python3 simulate_game_power_control.py
```

运行后会生成或更新：

```text
figures/*.pdf
results/simulation_summary.csv
```

主要实验包括：

- 收敛性分析
- 平均频谱效率对比
- 能量效率与功率价格系数对比
- CPU/operator 价格选择实验
- AP 数量对公平性的影响
- 公平性权重消融实验

## 演示 Demo

本项目提供一个无需安装依赖的前端实时模拟器，用于直观展示 Cell-Free Massive MIMO 上行功率控制的迭代过程：

```text
sims/index.html
```

直接用浏览器打开该文件即可运行，也可以在终端中执行：

```bash
open sims/index.html
```

模拟器包含三个主要区域：

- 左侧控制面板：调节 AP 数量、用户数量、价格系数 `lambda`、松弛因子和迭代速度。
- 中间网络拓扑：显示 AP、用户以及用户与附近 AP 的连接关系，用户圆点半径随发射功率变化。
- 右侧指标面板：实时显示迭代次数、平均频谱效率、能量效率、Jain 公平性指数和用户功率柱状图。

页面底部的 `Total Utility` 大图用于比较不同策略的总效用变化：

- `Game-Based`：本文的加权博弈式功率控制方法，采用迭代最优响应更新。
- `Unweighted Game`：不考虑公平性权重的博弈式功率控制，用于消融对比。
- `Centralized Search`：CPU/operator 掌握全局信息后的集中式坐标搜索，通常作为性能上界型 baseline。
- `Full Power`、`Equal Power`、`Random Power`、`Fractional Power`：固定功率或一次性功率分配 baseline，因此在迭代图中显示为水平参考线。

模拟器实时显示的内容包括：

- Cell-Free 网络拓扑
- 用户发射功率变化
- 系统总效用曲线
- 平均频谱效率
- 能量效率
- Jain 公平性指数
- 多个策略与 baseline 的总效用收敛对比

注意：前端模拟器侧重交互演示，采用轻量化信道和功率更新模型；论文中的正式实验结果仍以 `simulate_game_power_control.py` 生成的 `figures/` 和 `results/` 为准。

## 编译论文

生成实验图片后，运行：

```bash
pdflatex -interaction=nonstopmode cell_free_game_power_control.tex
pdflatex -interaction=nonstopmode cell_free_game_power_control.tex
```

编译结果为：

```text
cell_free_game_power_control.pdf
```

## 项目结构

```text
.
├── cell_free_game_power_control.tex   # IEEE 论文 LaTeX 源文件
├── simulate_game_power_control.py     # 实验入口脚本
├── experiment/                        # 仿真模块
├── sims/                              # 前端实时演示 demo
├── figures/                           # 论文图片输出目录
└── results/                           # 实验结果 CSV 输出目录
```

`experiment/` 中主要模块：

- `config.py`：实验参数与绘图样式
- `channel.py`：AP、用户位置与信道增益生成
- `power_control.py`：各类功率控制算法与 baseline
- `metrics.py`：频谱效率、能量效率、公平性等指标
- `plots.py`：生成论文图表
- `runner.py`：组织并运行全部实验

## Baseline 方法

论文中比较的方法包括：

- Full Power
- Equal Power
- Random Power
- Fractional Power
- Centralized Search
- Unweighted Game
- Game-Based Power Control

其中 `Game-Based Power Control` 为本文提出的基于博弈论的功率控制方法。

## 结果文件

`results/simulation_summary.csv` 保存所有实验的数值结果，主要字段包括：

- `experiment`：实验名称
- `x`：横坐标变量
- `scheme`：功率控制方法
- `avg_se`：平均频谱效率
- `sum_se`：系统总频谱效率
- `ee`：能量效率
- `fairness`：Jain 公平性指数
- `min_se`：最低用户频谱效率
- `total_power_w`：总发射功率，单位 W
