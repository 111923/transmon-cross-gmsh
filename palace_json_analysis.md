# Palace电磁仿真JSON配置文件详解

## 概述

Palace（PArallel LArge-scale Computational Electromagnetics）是大规模并行计算电磁仿真软件，专门用于量子计算硬件设计。配置文件采用JSON格式，控制所有仿真参数。

## JSON文件总体结构

```json
{
  "Problem": { ... },      // 问题类型和基本设置
  "Model": { ... },        // 几何模型和网格
  "Domains": { ... },      // 材料属性和区域设置
  "Boundaries": { ... },   // 边界条件
  "Solver": { ... }        // 求解器参数
}
```

## 1. Problem（问题设置）

定义仿真类型和基本配置。

### 支持的仿真类型

| 类型 | 说明 | 应用场景 |
|------|------|----------|
| `"Eigenmode"` | 本征模式分析 | 求解谐振频率、Q值、EPR |
| `"Driven"` | 频域驱动 | S参数、频响分析 |
| `"Transient"` | 时域瞬态 | 脉冲响应、时域分析 |
| `"Electrostatic"` | 静电场 | 电容计算 |
| `"Magnetostatic"` | 静磁场 | 电感计算 |

### 示例
```json
"Problem": {
  "Type": "Eigenmode",     // 本征模式分析
  "Verbose": 2,            // 详细输出（0-2）
  "Output": "postpro"      // 输出目录
}
```

## 2. Model（模型设置）

定义计算几何和网格。

### 关键参数

```json
"Model": {
  "Mesh": "mesh/cavity.msh",      // 网格文件路径
  "L0": 1.0e-3,                   // 特征长度（米）
  "Refinement": {
    "UniformLevels": 2,           // 全局加密等级
    "Boxes": [ ... ],             // 盒子区域加密
    "Spheres": [ ... ]            // 球形区域加密
  }
}
```

### 支持的网格格式
- MFEM格式
- Nastran (.nas, .bdf)
- COMSOL (.mphtxt, .mphbin)
- Gmsh (.msh)

## 3. Domains（区域设置）

定义材料属性和后处理。

### 材料属性

```json
"Domains": {
  "Materials": [
    {
      "Attributes": [1],              // 网格属性标签
      "Permittivity": 11.7,           // 相对介电常数（硅）
      "Permeability": 1.0,            // 相对磁导率
      "LossTan": 1.0e-4,             // 介质损耗角正切
      "Conductivity": 5.96e7,         // 电导率（铜，S/m）
      "LondonDepth": 5.0e-8           // 伦敦穿透深度（超导体）
    }
  ]
}
```

### 常用材料参数

| 材料 | εᵣ | σ (S/m) | 备注 |
|------|----|---------| -----|
| 真空/空气 | 1.0 | 0 | 参考 |
| 硅 | 11.7 | ~0 | 衬底 |
| 蓝宝石 | 9.4 | ~0 | 衬底 |
| 铜 | 1.0 | 5.96×10⁷ | 金属 |
| 铝 | 1.0 | 3.5×10⁷ | 超导金属 |

### 后处理选项

```json
"Postprocessing": {
  "Energy": [                         // 能量计算
    {
      "Index": 1,
      "Attributes": [1, 2]
    }
  ],
  "Probe": [                          // 场探针
    {
      "Index": 1,
      "Center": [0.0, 0.0, 1.0e-3]   // 探针位置（米）
    }
  ],
  "Dielectric": [                     // 介质损耗
    {
      "Index": 1,
      "Attributes": [2],
      "Type": "Bulk",                 // "Bulk"（体）或"Interface"（界面）
      "Permittivity": 11.7,
      "LossTan": 1.0e-4
    }
  ]
}
```

## 4. Boundaries（边界条件）

定义边界条件和激励。

### 常用边界类型

#### PEC（理想导体）
```json
"PEC": {
  "Attributes": [1, 2, 3]             // 金属表面
}
```
- 边界条件：E_切向 = 0
- 应用：所有金属表面

#### PMC（理想磁导体）
```json
"PMC": {
  "Attributes": [10]                  // 对称面
}
```
- 边界条件：H_切向 = 0
- 应用：对称平面、磁壁

#### 吸收边界
```json
"Absorbing": {
  "Attributes": [20],                 // 外边界
  "Order": 2                          // 1或2阶
}
```
- 模拟辐射到无穷远
- 应用：开放区域边界

#### 集总端口
```json
"LumpedPort": [
  {
    "Index": 1,                       // 端口编号
    "Attributes": [5],                // 端口位置
    "Direction": "+Z",                // 电场方向：±X/±Y/±Z
    "Excitation": true,               // 是否激励
    "R": 50.0,                        // 端口电阻（欧姆）
    "L": 1.0e-9,                      // 端口电感（亨利）
    "C": 1.0e-12                      // 端口电容（法拉）
  }
]
```
- 用于离散端口连接
- 提取S参数、阻抗

#### 波导端口
```json
"WavePort": [
  {
    "Index": 1,
    "Attributes": [6],
    "Mode": 1,                        // 模式编号（TE₁₀=1）
    "Offset": 1.0e-3,                 // 端口偏移（米）
    "Excitation": true
  }
]
```
- 自动求解模式场
- 用于波导激励

#### 静电边界
```json
"Ground": {
  "Attributes": [1]                   // 接地（V=0）
},
"Terminal": [
  {
    "Index": 1,
    "Attributes": [2],
    "V": 1.0                          // 施加电压（可选）
  }
]
```

### 完整示例
```json
"Boundaries": {
  "PEC": {
    "Attributes": [1, 2, 3, 4]        // 金属腔体
  },
  "Absorbing": {
    "Attributes": [10],               // 外边界
    "Order": 2
  },
  "LumpedPort": [
    {
      "Index": 1,
      "Attributes": [5],
      "Direction": "+Z",
      "Excitation": true,
      "R": 50.0
    },
    {
      "Index": 2,
      "Attributes": [6],
      "Direction": "+Z",
      "Excitation": false,
      "R": 50.0
    }
  ]
}
```

## 5. Solver（求解器设置）

### 通用参数

```json
"Solver": {
  "Order": 2,                         // 有限元阶数（1-4）
  "Device": "CPU",                    // "CPU", "CUDA", "HIP"
}
```

### 本征模式求解器

```json
"Eigenmode": {
  "Target": 5.0,                      // 目标频率（GHz）
  "N": 10,                            // 求解模式数
  "Save": 5,                          // 保存模式数
  "Tol": 1.0e-6,                      // 收敛容差
  "MaxIts": 100                       // 最大迭代次数
}
```

**用于**：
- 谐振频率计算
- Q值分析
- EPR（能量参与比）计算
- 模式场可视化

### 频域驱动求解器

```json
"Driven": {
  "MinFreq": 4.0,                     // 最小频率（GHz）
  "MaxFreq": 8.0,                     // 最大频率（GHz）
  "FreqStep": 0.1,                    // 频率步长（GHz）
  "SaveStep": 10,                     // 保存间隔
  "AdaptiveTol": 1.0e-2               // 自适应扫频容差（0=禁用）
}
```

**用于**：
- S参数提取
- 频率响应分析
- 阻抗/导纳计算

### 时域瞬态求解器

```json
"Transient": {
  "Type": "GeneralizedAlpha",         // 时间积分方法
  "Excitation": "Gaussian",           // 激励类型
  "ExcitationFreq": 5.0,             // 激励频率（GHz）
  "ExcitationWidth": 1.0,            // 脉冲宽度
  "MaxTime": 10.0,                    // 仿真时长（ns）
  "TimeStep": 0.01,                   // 时间步长（ns）
  "SaveStep": 10                      // 保存间隔
}
```

**激励类型**：
- `"Sinusoidal"`: 正弦波
- `"Gaussian"`: 高斯脉冲
- `"DifferentiatedGaussian"`: 微分高斯脉冲
- `"ModulatedGaussian"`: 调制高斯脉冲
- `"Ramp"`: 斜坡
- `"SmoothStep"`: 平滑阶跃

### 线性求解器

```json
"Linear": {
  "Type": "AMS",                      // "AMS", "MUMPS", "SuperLU"
  "KSPType": "FGMRES",               // Krylov方法
  "Tol": 1.0e-6,
  "MaxIts": 100
}
```

## 完整配置示例：超导量子比特

```json
{
  "Problem": {
    "Type": "Eigenmode",
    "Verbose": 2,
    "Output": "results/qubit"
  },
  "Model": {
    "Mesh": "mesh/transmon_3d.msh",
    "L0": 1.0e-6,                     // 1 μm
    "Refinement": {
      "UniformLevels": 1
    }
  },
  "Domains": {
    "Materials": [
      {
        "Attributes": [1],            // 真空
        "Permittivity": 1.0,
        "Permeability": 1.0
      },
      {
        "Attributes": [2],            // 硅衬底
        "Permittivity": 11.7,
        "Permeability": 1.0,
        "LossTan": 1.0e-4
      },
      {
        "Attributes": [3],            // 蓝宝石
        "Permittivity": 9.4,
        "Permeability": 1.0,
        "LossTan": 1.0e-6
      }
    ],
    "Postprocessing": {
      "Dielectric": [
        {
          "Index": 1,
          "Attributes": [2],
          "Type": "Bulk",
          "Permittivity": 11.7,
          "LossTan": 1.0e-4
        },
        {
          "Index": 2,
          "Attributes": [10],         // 金属-介质界面
          "Type": "Interface",
          "Thickness": 3.0e-9,        // 3 nm
          "Permittivity": 10.0,
          "LossTan": 5.0e-3
        }
      ]
    }
  },
  "Boundaries": {
    "PEC": {
      "Attributes": [1, 2, 3]         // 超导金属表面
    },
    "LumpedPort": [
      {
        "Index": 1,
        "Attributes": [5],            // 耦合端口
        "Direction": "+Z",
        "Excitation": false,
        "R": 50.0,
        "L": 1.0e-9,
        "C": 1.0e-15
      }
    ]
  },
  "Solver": {
    "Order": 2,
    "Eigenmode": {
      "Target": 5.0,                  // 5 GHz
      "N": 5,
      "Save": 5,
      "Tol": 1.0e-8
    },
    "Linear": {
      "Type": "AMS",
      "KSPType": "FGMRES",
      "Tol": 1.0e-8,
      "MaxIts": 200
    }
  }
}
```

## 输出文件说明

### 主要输出文件

| 文件名 | 内容 | 用途 |
|--------|------|------|
| `eig.csv` | 本征频率、Q值 | 模式分析 |
| `port-S.csv` | S参数矩阵 | 频响分析 |
| `port-EPR.csv` | 能量参与比 | 量子化分析 |
| `port-Q.csv` | 端口耦合Q值 | 损耗分析 |
| `domain-E.csv` | 场能量分布 | 能量分析 |
| `port-V.csv` | 端口电压 | 端口特性 |
| `port-I.csv` | 端口电流 | 端口特性 |

### ParaView可视化文件

- 位置：`paraview/` 目录
- 格式：`.pvd` + `.vtu` 文件
- 包含：电场、磁场、能量密度等

## 量子计算应用要点

### 超导量子比特仿真

1. **本征频率计算**
   ```json
   "Problem": {"Type": "Eigenmode"}
   "Solver": {"Eigenmode": {"Target": 5.0, "N": 10}}
   ```

2. **EPR分析**
   - 添加集总端口代表线性化电路元件
   - 自动计算参与矩阵
   - 输出：`port-EPR.csv`

3. **介质损耗评估**
   ```json
   "Postprocessing": {
     "Dielectric": [
       {"Type": "Bulk", ...},        // 体损耗
       {"Type": "Interface", ...}    // 界面损耗
     ]
   }
   ```

4. **耦合强度计算**
   - 使用集总端口的电阻
   - 计算耦合Q值
   - 输出：`port-Q.csv`

### 典型参数参考

**超导量子比特**：
- 频率：4-8 GHz
- Q值：10⁴ - 10⁶
- 特征尺寸：10-100 μm
- 网格尺寸：0.5-2 μm
- 有限元阶数：2

**谐振腔**：
- 频率：5-10 GHz
- Q值：10⁵ - 10⁶
- 特征尺寸：mm级
- 网格尺寸：10-50 μm
- 有限元阶数：2-3

## 使用建议

1. **从粗网格开始**：先用低阶单元和粗网格验证设置
2. **逐步加密**：通过加密研究收敛性
3. **合理选择求解器**：根据问题规模和硬件选择
4. **启用详细输出**：调试时使用 `"Verbose": 2`
5. **检查边界**：确保所有外边界都有边界条件
6. **保存中间结果**：AMR时启用 `"SaveAdaptIterations"`

## 常见问题

### Q: 如何设置网格属性？
A: 在Gmsh等网格软件中为不同区域设置Physical Volume/Surface标签，这些标签对应JSON中的Attributes。

### Q: 单位是什么？
A: 
- 长度：米（m）
- 频率：Hz或GHz
- 时间：纳秒（ns）
- 电阻：欧姆（Ω）

### Q: 如何计算S参数？
A: 使用Driven类型，添加多个LumpedPort，设置一个激励，其他作为接收端口。

### Q: 如何并行运行？
```bash
palace -np 4 config.json    # 4个MPI进程
```

## 参考资源

- [Palace官方文档](https://awslabs.github.io/palace/)
- [Palace GitHub](https://github.com/awslabs/palace)
- [示例文件](https://github.com/awslabs/palace/tree/main/examples)

---

