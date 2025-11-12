# -*- coding: utf-8 -*-

# Qiskit Metal 量子比特 Palace 仿真配置文件生成器
# 此模块专门为超导量子比特生成Palace JSON配置文件
# 适用于通过multi_3d.py (Qiskit Metal + Gmsh)生成的网格

"""
量子比特Palace仿真配置文件生成器

功能特性:
    - 自动网格属性检测
    - 量子计算专用配置
    - EPR (能量参与比) 分析支持
    - 介电损耗计算
    - 常用量子比特材料预设

工作流程:
    1. 使用multi_3d.py生成3D网格 → 产生.msh文件
    2. 使用此脚本生成Palace JSON配置
    3. 运行Palace仿真: palace -np N config.json
    4. 分析结果: EPR, Q因子, 频率

示例:
    >>> gen = QubitPalaceGenerator("transmon_3d.msh")
    >>> gen.set_qubit_materials()
    >>> gen.add_lumped_ports_for_epr(n_ports=2)
    >>> gen.generate_eigenmode_config("config.json")
"""

import json
from pathlib import Path
from typing import List, Dict, Optional, Tuple
import sys


class QubitPalaceGenerator:
    """为超导量子比特生成Palace JSON配置的类
    
    此类专门为量子计算应用设计，特别适用于通过Qiskit Metal + Gmsh工作流
    生成的transmon量子比特和耦合量子比特系统。
    
    属性:
        mesh_file: .msh网格文件路径
        config: Palace配置字典
        metal_attrs: 金属表面属性列表
        substrate_attrs: 基底体积属性列表  
        air_attrs: 空气/真空体积属性列表
    """
    
    def __init__(self, mesh_file: str, L0: float = 1e-6):
        """使用网格文件初始化生成器
        
        参数:
            mesh_file: Gmsh .msh文件路径
            L0: 特征长度（单位：米，默认1微米）
        """
        self.mesh_file = Path(mesh_file)
        self.L0 = L0
        
        # 标准属性分配（根据您的网格修改）
        # 这些应与Gmsh网格中的物理标签匹配
        self.metal_attrs = []      # 金属表面（PEC边界）
        self.substrate_attrs = []  # 基底体积
        self.air_attrs = []        # 空气/真空体积
        self.port_attrs = []       # 端口边界位置
        
        # 初始化配置
        self.config = {
            "Problem": {},   # 问题类型设置
            "Model": {},     # 模型设置
            "Domains": {},   # 域和材料设置
            "Boundaries": {}, # 边界条件设置
            "Solver": {}     # 求解器设置
        }
    
    def set_mesh_attributes(self,
                           metal: List[int],
                           substrate: List[int], 
                           air: List[int],
                           ports: Optional[List[int]] = None):
        """设置网格属性映射
        
        参数:
            metal: 金属表面的属性ID
            substrate: 基底体积的属性ID  
            air: 空气/真空体积的属性ID
            ports: 端口位置的属性ID（可选）
        """
        self.metal_attrs = metal
        self.substrate_attrs = substrate
        self.air_attrs = air
        if ports:
            self.port_attrs = ports
        
        print(f"网格属性已设置:")
        print(f"  金属表面: {metal}")
        print(f"  基底: {substrate}")
        print(f"  空气: {air}")
        if ports:
            print(f"  端口: {ports}")
    
    def set_qubit_materials(self,
                           substrate_type: str = "silicon",
                           substrate_loss: float = 1e-4):
        """设置标准量子比特材料
        
        参数:
            substrate_type: 基底类型 ("silicon", "sapphire")
            substrate_loss: 介电损耗角正切
        """
        materials = []
        
        # 空气/真空材料
        if self.air_attrs:
            materials.append({
                "Attributes": self.air_attrs,
                "Permittivity": 1.0,    # 相对介电常数
                "Permeability": 1.0     # 相对磁导率
            })
        
        # 基底材料
        if self.substrate_attrs:
            if substrate_type.lower() == "silicon":
                permittivity = 11.7  # 硅的相对介电常数
            elif substrate_type.lower() == "sapphire":
                permittivity = 9.4   # 蓝宝石的相对介电常数
            else:
                permittivity = 11.7  # 默认使用硅
            
            materials.append({
                "Attributes": self.substrate_attrs,
                "Permittivity": permittivity,
                "Permeability": 1.0,
                "LossTan": substrate_loss  # 损耗角正切
            })
        
        self.config["Domains"]["Materials"] = materials
        print(f"材料已设置: {substrate_type}基底 (ε={materials[-1]['Permittivity']})")
    
    def add_dielectric_loss_calculation(self,
                                    bulk_loss: bool = True,
                                    interface_loss: bool = True,
                                    interface_thickness: float = 3e-9,
                                    interface_permittivity: float = 10.0,
                                    interface_loss_tan: float = 5e-3,
                                    interface_attrs: Optional[List[int]] = None):
        """添加介质损耗计算"""
        
        # 体损耗已经在材料定义中通过LossTan设置，不需要额外配置
        if bulk_loss:
            print("Bulk loss is set via Material LossTan parameter")
        
        # 界面损耗应该放在Boundaries.Postprocessing下
        if interface_loss:
            if "Postprocessing" not in self.config["Boundaries"]:
                self.config["Boundaries"]["Postprocessing"] = {}
            
            if interface_attrs is None:
                interface_attrs = self.metal_attrs
            
            if interface_attrs:
                self.config["Boundaries"]["Postprocessing"]["Dielectric"] = [{
                    "Index": 1,
                    "Attributes": interface_attrs,
                    "Type": "Interface",
                    "Thickness": interface_thickness,
                    "Permittivity": interface_permittivity,
                    "LossTan": interface_loss_tan
                }]
                print(f"Added interface dielectric loss (MA layer, {interface_thickness*1e9:.1f} nm)")
    
    def add_lumped_ports_for_epr(self,
                                 n_ports: int,
                                 port_attrs: Optional[List[List[int]]] = None,
                                 resistance: float = 50.0,
                                 inductance: float = 1e-9,
                                 direction: str = "+Z"):
        """添加集总端口用于EPR（能量参与比）分析
        
        参数:
            n_ports: 集总端口数量
            port_attrs: 每个端口的属性列表
            resistance: 端口电阻（欧姆，用于耦合Q计算）
            inductance: 端口电感（亨利，用于EPR计算）
            direction: 电场方向
        """
        if port_attrs is None:
            # 如果未指定，使用顺序端口属性
            if self.port_attrs:
                port_attrs = [[attr] for attr in self.port_attrs[:n_ports]]
            else:
                print("警告: 未指定端口属性!")
                return
        
        lumped_ports = []
        for i in range(n_ports):
            port = {
                "Index": i + 1,           # 端口索引（从1开始）
                "Attributes": port_attrs[i] if i < len(port_attrs) else [100 + i],
                "Direction": direction,   # 电场方向
                "Excitation": False,      # 本征模EPR分析无激励
                "R": resistance,          # 电阻
                "L": inductance,          # 电感
                "C": 0.0                  # 电容（EPR中不使用）
            }
            lumped_ports.append(port)
        
        self.config["Boundaries"]["LumpedPort"] = lumped_ports
        print(f"已添加{n_ports}个集总端口用于EPR分析")
    
    def generate_eigenmode_config(self,
                                  output_file: str,
                                  target_freq: float = 5.0,
                                  n_modes: int = 5,
                                  save_modes: Optional[int] = None,
                                  fe_order: int = 2,
                                  output_dir: str = "postpro",
                                  uniform_refinement: int = 0) -> str:
        """生成完整的本征模仿真配置
        
        参数:
            output_file: 输出JSON文件名
            target_freq: 目标频率（GHz）
            n_modes: 要计算的本征模数量
            save_modes: 要保存的本征模数量（默认：全部）
            fe_order: 有限元阶数（1-4）
            output_dir: 结果输出目录
            uniform_refinement: 均匀网格细化级别
            
        返回:
            生成的JSON文件路径
        """
        # 问题类型设置
        self.config["Problem"] = {
            "Type": "Eigenmode",  # 本征模分析
            "Verbose": 2,         # 详细输出级别
            "Output": output_dir  # 输出目录
        }
        
        # 模型设置
        self.config["Model"] = {
            "Mesh": str(self.mesh_file),  # 网格文件路径
            "L0": self.L0                 # 特征长度
        }
        
        # 网格细化设置
        if uniform_refinement > 0:
            self.config["Model"]["Refinement"] = {
                "UniformLevels": uniform_refinement  # 均匀细化级别
            }
        
        # 边界条件 - 所有金属表面设置为PEC（理想电导体）
        if self.metal_attrs:
            self.config["Boundaries"]["PEC"] = {
                "Attributes": self.metal_attrs
            }
        
        # 求解器设置
        self.config["Solver"] = {
            "Order": fe_order,  # 有限元阶数
            "Eigenmode": {
                "Target": target_freq,  # 目标频率
                "N": n_modes,           # 本征模数量
                "Save": save_modes if save_modes else n_modes,  # 保存数量
                "Tol": 1e-8,            # 容差
                "MaxIts": 200            # 最大迭代次数
            },
            "Linear": {
                "Type": "AMS",       # 线性求解器类型
                "KSPType": "FGMRES", # Krylov子空间方法
                "Tol": 1e-8,         # 线性求解器容差
                "MaxIts": 200         # 线性求解器最大迭代次数
            }
        }
        
        # 为所有域添加能量后处理
        if "Postprocessing" not in self.config["Domains"]:
            self.config["Domains"]["Postprocessing"] = {}
        
        all_attrs = []
        if self.air_attrs:
            all_attrs.extend(self.air_attrs)
        if self.substrate_attrs:
            all_attrs.extend(self.substrate_attrs)
        
        if all_attrs:
            self.config["Domains"]["Postprocessing"]["Energy"] = [{
                "Index": 1,
                "Attributes": all_attrs  # 计算能量的域
            }]
        
        # 保存配置
        self._save_config(output_file)
        
        return str(Path(output_file).absolute())
    
    def generate_driven_config(self,
                              output_file: str,
                              min_freq: float = 4.0,
                              max_freq: float = 8.0,
                              freq_step: float = 0.01,
                              excitation_port: int = 1,
                              fe_order: int = 2,
                              output_dir: str = "postpro",
                              adaptive_tol: float = 0.0) -> str:
        """生成频域驱动仿真配置用于S参数计算
        
        参数:
            output_file: 输出JSON文件名
            min_freq: 最小频率（GHz）
            max_freq: 最大频率（GHz） 
            freq_step: 频率步长（GHz）
            excitation_port: 激励端口（从1开始）
            fe_order: 有限元阶数
            output_dir: 输出目录
            adaptive_tol: 自适应扫描容差（0=禁用）
            
        返回:
            生成的JSON文件路径
        """
        # 问题类型设置
        self.config["Problem"] = {
            "Type": "Driven",  # 驱动分析
            "Verbose": 2,
            "Output": output_dir
        }
        
        # 模型设置
        self.config["Model"] = {
            "Mesh": str(self.mesh_file),
            "L0": self.L0
        }
        
        # 边界条件 - PEC
        if self.metal_attrs:
            self.config["Boundaries"]["PEC"] = {
                "Attributes": self.metal_attrs
            }
        
        # 在指定端口设置激励
        if "LumpedPort" in self.config["Boundaries"]:
            for port in self.config["Boundaries"]["LumpedPort"]:
                port["Excitation"] = (port["Index"] == excitation_port)
        
        # 求解器设置
        self.config["Solver"] = {
            "Order": fe_order,
            "Driven": {
                "MinFreq": min_freq,
                "MaxFreq": max_freq,
                "FreqStep": freq_step,
                "SaveStep": max(1, int(0.1 / freq_step))  # 每约100MHz保存一次
            },
            "Linear": {
                "Type": "AMS",
                "KSPType": "FGMRES", 
                "Tol": 1e-6,
                "MaxIts": 100
            }
        }
        
        # 自适应扫描设置
        if adaptive_tol > 0:
            self.config["Solver"]["Driven"]["AdaptiveTol"] = adaptive_tol
        
        # 保存配置
        self._save_config(output_file)
        
        return str(Path(output_file).absolute())
    
    def _save_config(self, filename: str):
        """保存配置到JSON文件
        
        参数:
            filename: 输出文件名
        """
        # 移除空章节
        config_clean = {k: v for k, v in self.config.items() if v}
        
        filepath = Path(filename)
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(config_clean, f, indent=2, ensure_ascii=False)
        
        print(f"\n{'='*70}")
        print(f"Palace配置已保存: {filepath.absolute()}")
        print(f"{'='*70}")
        print("\n运行仿真命令:")
        print(f"  palace -np 4 {filename}")
        print("\n输出文件将在目录: {}/".format(
            self.config.get("Problem", {}).get("Output", "postpro")))
    
    def print_summary(self):
        """打印配置摘要"""
        print("\n" + "="*70)
        print("配置摘要")
        print("="*70)
        print(f"问题类型: {self.config.get('Problem', {}).get('Type', '未设置')}")
        print(f"网格文件: {self.mesh_file}")
        print(f"特征长度: {self.L0 * 1e6:.2f} μm")
        
        if self.config.get("Domains", {}).get("Materials"):
            print(f"\n材料: 已定义{len(self.config['Domains']['Materials'])}种")
        
        if self.config.get("Boundaries", {}).get("LumpedPort"):
            print(f"集总端口: {len(self.config['Boundaries']['LumpedPort'])}个")
        
        if "Eigenmode" in self.config.get("Solver", {}):
            em = self.config["Solver"]["Eigenmode"]
            print(f"\n本征模分析:")
            print(f"  目标频率: {em.get('Target')} GHz")
            print(f"  模数: {em.get('N')}")
        
        if "Driven" in self.config.get("Solver", {}):
            dr = self.config["Solver"]["Driven"]
            print(f"\n驱动分析:")
            print(f"  频率范围: {dr.get('MinFreq')}-{dr.get('MaxFreq')} GHz")
            print(f"  步长: {dr.get('FreqStep')} GHz")
        
        print("="*70)


def create_two_qubit_config(mesh_file: str = "two_qubits_3d.msh",
                            output_file: str = "two_qubits_palace.json"):
    """双耦合量子比特的快速设置（来自multi_3d.py示例）
    
    参数:
        mesh_file: multi_3d.py生成的网格文件路径
        output_file: 输出JSON配置文件
    """
    print("正在为双耦合量子比特生成Palace配置...")
    
    gen = QubitPalaceGenerator(mesh_file, L0=1e-6)
    
    # multi_3d.py输出的典型属性分配
    # 注意：这些可能需要根据您的实际网格进行调整！
    # 检查您的.msh文件以获取正确的物理标签ID
    gen.set_mesh_attributes(
        metal=[1, 2, 3],        # 金属表面（PEC边界）
        substrate=[10],         # 硅基底体积
        air=[20],               # 空气/真空体积
        ports=[5, 6]            # 端口位置
    )
    
    # 设置材料（硅基底）
    gen.set_qubit_materials(substrate_type="silicon", substrate_loss=1e-4)
    
    # 添加介电损耗计算
    gen.add_dielectric_loss_calculation(
        bulk_loss=True,
        interface_loss=True,
        interface_thickness=3e-9,    # 3纳米MA层
        interface_loss_tan=5e-3
    )
    
    # 添加用于EPR分析的集总端口
    gen.add_lumped_ports_for_epr(
        n_ports=2,
        port_attrs=[[5], [6]],       # 每个量子比特一个端口
        resistance=50.0,
        inductance=1e-9,             # 1纳亨
        direction="+Z"
    )
    
    # 生成本征模配置
    gen.generate_eigenmode_config(
        output_file=output_file,
        target_freq=5.0,             # 5 GHz
        n_modes=10,                  # 查找10个模
        save_modes=5,                # 保存前5个
        fe_order=2,                  # 二阶单元
        uniform_refinement=0         # 无额外细化
    )
    
    gen.print_summary()
    
    return gen


def create_single_qubit_config(mesh_file: str = "transmon_3d.msh",
                               output_file: str = "transmon_palace.json"):
    """单量子比特的快速设置
    
    参数:
        mesh_file: 网格文件路径
        output_file: 输出JSON文件
    """
    print("正在为单量子比特生成Palace配置...")
    
    gen = QubitPalaceGenerator(mesh_file, L0=1e-6)
    
    gen.set_mesh_attributes(
        metal=[1, 2],
        substrate=[10], 
        air=[20],
        ports=[5]
    )
    
    gen.set_qubit_materials("silicon", substrate_loss=1e-4)
    gen.add_dielectric_loss_calculation()
    gen.add_lumped_ports_for_epr(n_ports=1, port_attrs=[[5]])
    
    gen.generate_eigenmode_config(
        output_file,
        target_freq=5.0,
        n_modes=5,
        fe_order=2
    )
    
    return gen


# ==================== 主程序执行 ====================

if __name__ == "__main__":
    print("="*70)
    print("量子比特Palace JSON生成器")
    print("="*70)
    print("\n此脚本为量子比特仿真生成Palace配置文件")
    print("适用于通过multi_3d.py生成的网格")
    
    # 示例1: 双耦合量子比特
    print("\n" + "="*70)
    print("示例1: 双耦合量子比特")
    print("="*70)
    
    try:
        gen = create_two_qubit_config(
            mesh_file="two_qubits_3d.msh",
            output_file="two_qubits_palace.json"
        )
        print("\n✓ 配置生成成功!")
    except Exception as e:
        print(f"\n✗ 错误: {e}")
        print("注意: 调整网格属性以匹配您的实际.msh文件")
    
    print("\n" + "="*70)
