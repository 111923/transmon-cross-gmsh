"""
Example: 2D mesh generation for TransmonCross
"""

import sys
sys.path.append('..')


from qiskit_metal import designs
from qiskit_metal.qlibrary.qubits.transmon_cross import TransmonCross
from qiskit_to_gmsh import TransmonGeometry, Mesh2DGenerator
import gmsh


def main():
    """生成TransmonCross的2D网格"""

    # 创建Qiskit Metal设计
    print("\n步骤1: 创建Qiskit Metal设计...")
    design = designs.DesignPlanar()

    # 定义TransmonCross选项
    xmon_options = dict(
        connection_pads=dict(
            a=dict(connector_location='0', connector_type='0'),    # 东侧：爪形
            b=dict(connector_location='90', connector_type='0'),   # 北侧：爪形
            c=dict(connector_location='180', connector_type='1'),  # 西侧：间隙
        ),
    )

    # 创建量子比特
    q1 = TransmonCross(design, 'Q1', options=xmon_options)
    print("  ✓ TransmonCross创建完成")

    # 转换为Gmsh几何
    geometry = TransmonGeometry(q1)
    geometry.build(verbose=True)

    # 生成2D网格
    mesh_gen = Mesh2DGenerator(geometry)
    mesh_gen.generate(
        mesh_size=2e-6,        # 2μm
        algorithm='frontal',   # Frontal-Delaunay算法
        optimize=True,
        verbose=True
    )

    # 保存网格
    mesh_gen.save(
        filename="transmon_2d",
        format='msh',
        version=2.2,
        verbose=True
    )

    # 可视化
    mesh_gen.visualize()

    # 清理
    gmsh.finalize()



if __name__ == "__main__":
    main()


