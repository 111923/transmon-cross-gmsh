"""
Example: 3D mesh generation for TransmonCross with substrate and airbox
"""

import sys
sys.path.append('..')

from qiskit_metal import designs,MetalGUI
from qiskit_metal.qlibrary.qubits.transmon_cross import TransmonCross
from qiskit_to_gmsh import TransmonGeometry, Mesh3DGenerator
import gmsh


def main():
    """生成TransmonCross的完整3D网格（包含基板和空气盒）"""
    
    print("="*70)
    print("TransmonCross 3D完整网格生成示例")
    print("="*70)
    
    # 1. 创建Qiskit Metal设计
    print("\n步骤1: 创建Qiskit Metal设计...")
    design = designs.DesignPlanar()
    
    # 2. 定义TransmonCross选项
    xmon_options = dict(
        connection_pads=dict(
            a=dict(connector_location='0', connector_type='0'),    
            b=dict(connector_location='90', connector_type='0'),   
            c=dict(connector_location='180', connector_type='1'),  
        ),
    )
    
    # 3. 创建量子比特
    q1 = TransmonCross(design, 'Q1', options=xmon_options)
    print("  ✓ TransmonCross创建完成")
    # # qiskit GUI 可视化
    # gui = MetalGUI(design)
    # gui.rebuild()  # rebuild the design and plot
    # gui.autoscale() #resize GUI to see QComponent
    # gui.zoom_on_components(['Q1']) #Can also gui.zoom_on_components([q1.name])
    
    # 4. 转换为Gmsh几何
    print("\n步骤2: 转换为Gmsh几何...")
    geometry = TransmonGeometry(q1)
    geometry.build(verbose=True)
    
    # 5. 创建3D网格生成器并添加基板和空气盒
    print("\n步骤3: 添加基板和空气盒...")
    mesh_gen = Mesh3DGenerator(geometry)
    mesh_gen.add_substrate_and_airbox(
        metal_height=200e-9,           # 金属厚度: 200nm
        substrate_height=250e-6,       # 基板厚度: 250μm
        airbox_height_multiplier=4,    # 空气盒高度: 4倍基板厚度
        margin=200e-6,                 # 边距: 200μm
        verbose=True
    )
    
    # 6. 生成3D网格
    print("\n步骤4: 生成3D网格...")
    mesh_gen.generate(
        base_mesh_size=80e-6,          # 基础网格: 80μm
        metal_mesh_size=10e-6,         # 金属区域: 10μm
        use_distance_field=True,       # 使用距离场细化
        algorithm_3d='delaunay',       # Delaunay算法（快速）
        optimize=True,
        verbose=True
    )
    
    # 7. 保存网格
    print("\n步骤5: 保存网格...")
    mesh_gen.save(
        filename="transmon_3d_complete",
        format='msh',
        version=2.2,
        binary=False,
        verbose=True
    )
    
    # 8. 可视化（可选）
    print("\n步骤6: 可视化...")
    mesh_gen.visualize()
    
    # 9. 清理
    gmsh.finalize()

if __name__ == "__main__":
    main()


