import matplotlib.pyplot as plt
import matplotlib

# 设置中文字体（任选一个可用字体）
plt.rcParams['font.sans-serif'] = ['SimHei']  # 黑体
# 或者使用其他字体：
# plt.rcParams['font.sans-serif'] = ['Microsoft YaHei']  # 微软雅黑
# plt.rcParams['font.sans-serif'] = ['KaiTi']  # 楷体

# 解决负号显示问题
plt.rcParams['axes.unicode_minus'] = False

# 然后绘制您的图形
import numpy as np
# 数据准备
x = np.array([0, 2, 4, 6, 8, 10])
y = np.array([0.072, 2.054, 4.054, 6.048, 7.94, 9.77])

# 创建图形
plt.figure(figsize=(8, 6))
plt.plot(x, y, 'co-', label='数据点')
plt.plot(x, x, 'r--', label='理想直线')

# 添加标题和标签
plt.title('直流电压档 10V 量程校正曲线', fontsize=14)
plt.xlabel('被校表读数 $\\alpha_{x}$ (V)', fontsize=12)
plt.ylabel('标准表平均值 $\\alpha$ (V)', fontsize=12)
plt.grid(True, linestyle='--', alpha=0.7)
plt.legend()

# 显示图形
plt.tight_layout()
plt.show()