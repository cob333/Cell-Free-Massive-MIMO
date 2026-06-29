# 基于博弈论的 Cell-Free Massive MIMO 上行功率控制实验说明

本文实验用于支撑论文 **Game-Theoretic Uplink Power Control for Energy-Efficient Cell-Free Massive MIMO**。实验目标是在无蜂窝大规模 MIMO 上行链路中，对比不同用户发射功率分配策略在频谱效率、能量效率、收敛性和公平性方面的表现。

## 1. 实验目标

本实验主要验证以下问题：

1. 所提出的博弈论功率控制算法是否能够收敛；
2. 相比传统功率分配方法，是否能提升平均频谱效率；
3. 是否能在降低发射功率的同时提高能量效率；
4. 公平性权重 \(w_k\) 是否能改善用户间性能均衡；
5. 与更强 baseline，例如 fractional power control 和 unweighted game，相比是否具有更好的综合折中。
6. 与具有全局信息的 centralized search 参考方案相比，分布式博弈算法是否能接近集中式性能；
7. CPU/operator 是否能够通过扫描 \(\lambda\) 选择较优价格 \(\lambda^*\)。

## 2. 系统模型

实验考虑一个上行 Cell-Free Massive MIMO 系统：

- 区域大小：\(500 \mathrm{m} \times 500 \mathrm{m}\)；
- AP 数量：\(M = 20, 40, 60\)；
- 用户数量：\(K = 5, 10, 15, 20\)；
- 用户最大发射功率：\(P_{\max}=100\) mW；
- 用户最小发射功率：\(P_{\min}=5\) mW；
- 噪声功率：-94 dBm；
- Monte Carlo 次数：50；
- 随机种子：20260504。

信道模型包括：

- 路径损耗；
- 阴影衰落；
- 小尺度 Rayleigh 衰落；
- 基于 MR combining 思想构造的有效信道增益矩阵。

用户 \(k\) 的 SINR 采用有效增益形式：

\[
\mathrm{SINR}_k =
\frac{p_k G_{kk}}
{\sum_{j\neq k} p_j G_{kj}+\sigma^2}.
\]

其中，\(G_{kk}\) 表示用户 \(k\) 的有效期望信道增益，\(G_{kj}\) 表示用户 \(j\) 对用户 \(k\) 的有效干扰增益。

## 3. 提出的方法

论文提出一种 CPU/operator 定价与用户功率响应相结合的层级博弈机制。CPU/operator 作为网络侧 leader，选择功率价格系数 \(\lambda\)，用于调节系统对发射功率消耗的惩罚强度；用户作为 followers，在给定 \(\lambda\) 后进行非合作功率控制。

从通信系统角度看，CPU/operator 关心的是系统吞吐量、用户公平性和总发射功率之间的折中。论文中可将网络侧目标理解为：

\[
V_{\mathrm{op}}(\lambda)=
\alpha R_{\mathrm{sum}}(p^*(\lambda))
+\beta J(p^*(\lambda))
-\gamma \sum_{k=1}^{K}p_k^*(\lambda).
\]

其中 \(p^*(\lambda)\) 表示给定价格 \(\lambda\) 后用户侧博弈达到的稳定功率向量，\(J\) 表示 Jain 公平性指数，\(\alpha,\beta,\gamma\) 分别表示 operator 对吞吐量、公平性和节能的偏好。本文实验不在线求解复杂双层优化，而是通过扫描 \(\lambda\) 展示 operator 价格策略对系统性能的影响。

用户 \(k\) 的效用函数为：

\[
U_k =
w_k\log_2(1+\mathrm{SINR}_k)-\lambda p_k.
\]

其中：

- 第一项表示加权频谱效率收益；
- 第二项表示功率消耗代价；
- \(\lambda\) 是 CPU/operator 广播的功率价格或功率代价系数；
- \(w_k\) 是公平性权重。

公平性权重定义为：

\[
w_k =
\left[
\left(\frac{\bar{G}}{G_{kk}}\right)^{1/2}
\right]_{w_{\min}}^{w_{\max}},
\]

其中：

- \(\bar{G}\) 是所有用户有效信道增益的平均值；
- \(w_{\min}=0.6\)；
- \(w_{\max}=2.5\)。

该设计的作用是：弱信道用户获得更高权重，强信道用户获得较低权重，从而缓解强用户过度竞争功率导致的公平性下降。

最优响应更新为：

\[
p_k^{\mathrm{BR}} =
\left[
\frac{w_k}{\lambda \ln 2}
-\frac{I_k}{G_{kk}}
\right]_{P_{\min}}^{P_{\max}},
\]

其中：

\[
I_k=\sum_{j\neq k}p_jG_{kj}+\sigma^2.
\]

实际迭代时使用松弛更新：

\[
p_k(t)=(1-\rho)p_k(t-1)+\rho p_k^{\mathrm{BR}},
\]

其中 \(\rho=0.55\)。

在分布式实现中，用户不需要知道完整的全局信道矩阵，只需要获得：

- CPU/operator 广播的价格 \(\lambda\)；
- 自身有效期望信道增益 \(G_{kk}\)；
- 自身公平性权重 \(w_k\)；
- 当前聚合干扰加噪声 \(I_k\)。

因此，该算法可理解为“CPU/operator 轻量定价 + 用户本地最优响应”的半分布式机制。

## 4. Baseline 对比方案

实验中对比了 7 种功率控制方法。

### 4.1 Full Power

所有用户均采用最大功率：

\[
p_k=P_{\max}.
\]

该方法简单，但容易造成严重干扰和较高能耗。

### 4.2 Equal Power

所有用户采用相同固定功率：

\[
p_k=0.5P_{\max}.
\]

该方法功耗低于 full power，但无法根据用户信道状态自适应调整。

### 4.3 Random Power

每个用户在允许区间内随机选择发射功率。

该方法用于表示无优化的随机资源分配。

### 4.4 Fractional Power

该方法是一种信道补偿型启发式功率控制。弱信道用户获得更高功率，强信道用户降低功率。

实验中 fractional power exponent 设置为 0.5。

该方法通常具有较好公平性，但可能消耗更多功率。

### 4.5 Centralized Search

该方法作为集中式参考方案。CPU 假设知道全局有效信道增益矩阵，并在离散功率集合：

\[
\{P_{\min},0.25P_{\max},0.5P_{\max},0.75P_{\max},P_{\max}\}
\]

上进行坐标搜索，以最大化与本文方法一致的全局加权效用。

该方法不是分布式算法，需要更多全局信息和集中式计算，因此主要用于作为 centralized reference。

### 4.6 Unweighted Game

该方法使用相同的博弈论最优响应算法，但设置：

\[
w_k=1.
\]

该 baseline 用于验证公平性权重 \(w_k\) 的作用。

### 4.7 Game-Based Power Control

本文提出的方法，使用带公平性权重的效用函数和最优响应更新。

该方法目标是在频谱效率、能量效率和用户公平性之间取得平衡。

## 5. 评价指标

### 5.1 平均频谱效率

\[
R_{\mathrm{avg}}=
\frac{1}{K}\sum_{k=1}^{K}R_k.
\]

该指标表示平均每个用户的传输速率。

### 5.2 系统总频谱效率

\[
R_{\mathrm{sum}}=
\sum_{k=1}^{K}R_k.
\]

该指标表示系统总吞吐能力。

### 5.3 能量效率

\[
EE =
\frac{\sum_{k=1}^{K}R_k}
{\sum_{k=1}^{K}p_k+P_c}.
\]

其中 \(P_c=0.1\) W。该指标表示单位功率带来的频谱效率收益。

### 5.4 Jain 公平性指数

\[
J =
\frac{\left(\sum_{k=1}^{K}R_k\right)^2}
{K\sum_{k=1}^{K}R_k^2}.
\]

该指标越接近 1，说明用户之间性能越均衡。

### 5.5 最低用户频谱效率

\[
R_{\min}=\min_k R_k.
\]

该指标用于观察弱用户性能。

## 6. 代码结构

实验代码已经拆分到 `experiment/` 文件夹中。

```text
experiment/
├── __init__.py
├── config.py
├── channel.py
├── metrics.py
├── power_control.py
├── pdf_canvas.py
├── plots.py
└── runner.py
```

各模块作用如下：

- `config.py`：保存实验参数、baseline 名称、绘图颜色和 marker；
- `channel.py`：生成 AP/用户位置、信道系数和有效增益矩阵；
- `metrics.py`：计算频谱效率、能量效率、公平性等指标；
- `power_control.py`：实现各种功率控制方法；
- `pdf_canvas.py`：提供无第三方依赖的 PDF 绘图工具；
- `plots.py`：生成论文中的曲线图和网络架构图；
- `runner.py`：运行全部实验并输出图片和 CSV 文件。

顶层入口文件为：

```text
simulate_game_power_control.py
```

## 7. 如何运行实验

### 7.1 运行环境

建议环境：

```text
Python >= 3.9
TeX Live 2024 或其他支持 IEEEtran 的 LaTeX 发行版
```

实验绘图代码不依赖 matplotlib、numpy 等第三方 Python 包，项目使用内置 `random`、`math`、`csv` 等标准库生成仿真结果和 PDF 曲线图。

### 7.2 复现实验

在项目根目录下运行：

```bash
python3 simulate_game_power_control.py
```

运行后会自动生成：

```text
figures/
results/
```

其中：

- `figures/` 保存论文使用的 PDF 图片；
- `results/` 保存实验数值结果 CSV 文件。

## 8. 输出图片说明

### 8.1 Cell-Free 网络架构图

论文中使用的结构示意图文件为：

```text
figures/Cell-Free_MIMO.png
```

实验脚本还可生成一个备用 PDF 架构图：

```text
figures/cell_free_network_architecture.pdf
```

该图展示了三层结构：

- CPU / central processing layer；
- distributed AP layer；
- user layer。

灰色线表示 fronthaul links，蓝色线表示 AP 到用户的 cooperative wireless links。

### 8.2 收敛性曲线

文件：

```text
figures/convergence_utility.pdf
figures/convergence_power_delta.pdf
```

这两张图用于说明所提出的最优响应迭代算法能够逐渐稳定。

- `convergence_utility.pdf`：系统总效用随迭代次数变化；
- `convergence_power_delta.pdf`：相邻两次迭代的功率变化量。

### 8.3 平均频谱效率对比

文件：

```text
figures/avg_se_vs_users.pdf
```

该图比较不同用户数量下各方法的平均频谱效率。

主要结论：

- 随着用户数增加，多用户干扰增强，平均频谱效率下降；
- 本文方法相比 full/equal/random/fractional power baseline 有更高平均频谱效率；
- 相比 unweighted game，本文方法通过公平权重改善弱用户功率分配，同时保持较高平均速率。

### 8.4 能量效率对比

文件：

```text
figures/ee_vs_lambda.pdf
figures/operator_objective_vs_lambda.pdf
```

该图比较不同功率代价系数 \(\lambda\) 下的能量效率。

主要结论：

- \(\lambda\) 越大，博弈算法越倾向于降低发射功率；
- unweighted game 能效可能最高，但公平性较差；
- 本文方法在能效和公平性之间取得更平衡的折中。
- `operator_objective_vs_lambda.pdf` 展示 CPU/operator 如何根据
  \(V_{\mathrm{op}}(\lambda)\) 从候选集合中选择价格 \(\lambda^*\)。

### 8.5 公平性对比

文件：

```text
figures/fairness_vs_aps.pdf
```

该图比较不同 AP 数量下的 Jain 公平性指数。

主要结论：

- AP 数量增加通常有助于提高覆盖均匀性；
- fractional power control 公平性较强，但功耗较高；
- 本文方法相比 unweighted game 显著提升公平性。

### 8.6 公平性权重消融实验

文件：

```text
figures/fairness_ablation_vs_users.pdf
```

该图只比较：

- Unweighted Game；
- Game-Based Power Control。

目的是验证 \(w_k\) 的作用。

主要结论：

- 加入公平性权重后，Jain 公平性指数在不同用户数下均有提升；
- 这说明公平性改善并不只是由博弈迭代本身带来，而是与 \(w_k\) 的设计直接相关。

## 9. 输出数据说明

实验结果保存在：

```text
results/simulation_summary.csv
```

CSV 中主要字段包括：

- `experiment`：实验类型；
- `x`：横坐标变量，例如用户数、AP 数或 \(\lambda\)；
- `scheme`：功率控制方法；
- `avg_se`：平均频谱效率；
- `sum_se`：系统总频谱效率；
- `ee`：能量效率；
- `fairness`：Jain 公平性指数；
- `min_se`：最低用户频谱效率；
- `total_power_w`：总发射功率，单位 W。

## 10. LaTeX 编译

生成图片后，可编译论文：

```bash
pdflatex -interaction=nonstopmode cell_free_game_power_control.tex
pdflatex -interaction=nonstopmode cell_free_game_power_control.tex
```

编译两次是为了刷新 LaTeX 中的图片编号和交叉引用。

## 11. 实验结论总结

实验结果表明：

1. 所提出的 best-response 算法具有较好的数值收敛性；
2. 与 full power、equal power 和 random power 相比，本文方法能获得更高频谱效率；
3. 与 fractional power control 相比，本文方法能量效率更高；
4. 与 unweighted game 相比，本文方法公平性更好；
5. 与 centralized search 相比，本文方法在不依赖完整集中式搜索的情况下接近其频谱效率表现；
6. operator price selection 实验表明，CPU/operator 可以通过扫描候选 \(\lambda\) 选择较优价格；
7. 本文方法并非在所有单一指标上都最优，而是在频谱效率、能量效率和公平性之间实现更均衡的折中。

## 12. 与结课报告要求的对应关系

本项目对应结课报告要求中的核心部分如下：

1. 问题建模：将 Cell-Free Massive MIMO 上行功率控制抽象为 CPU/operator 与用户组成的层级博弈；
2. 参与者与策略：CPU/operator 的策略为价格 \(\lambda\)，用户策略为发射功率 \(p_k\)；
3. 效用函数：用户效用由频谱效率收益、公平性权重和功率代价组成；
4. 理论分析：论文给出了最优响应、Nash 均衡存在性、收敛条件和复杂度讨论；
5. 分布式算法：用户只需局部有效信道、聚合干扰和广播价格即可更新功率；
6. 仿真验证：实验比较了 full power、equal power、random power、fractional power、centralized search、unweighted game 和本文方法；
7. 集中式参考：实验加入 centralized search，用于满足“与集中式最优或简单 baseline 对比”的要求；
8. 价格机制：实验加入 operator objective versus price，用于展示 leader 价格选择过程；
9. 代码复现：运行 `python3 simulate_game_power_control.py` 即可重新生成主要实验结果和论文图片。

其中，\(\lambda\) 扫描实验可解释为 CPU/operator 的 price-setting 实验：较大的 \(\lambda\) 会促使用户降低发射功率，从而提升能量效率；较小的 \(\lambda\) 则更偏向速率提升。实际系统可根据频谱效率、能量效率和公平性需求选择合适的价格参数。
