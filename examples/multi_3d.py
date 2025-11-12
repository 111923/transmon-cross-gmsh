"""
Example: 3D mesh generation for multiple TransmonCross qubits
多个量子比特3D网格生成示例（包含基板和空气盒）
"""
import sys
sys.path.append('..')

from qiskit_metal import designs, MetalGUI
from qiskit_metal.qlibrary.qubits.transmon_cross import TransmonCross
from qiskit_to_gmsh import MultiTransmonGeometry
from mesh_3d import Mesh3DGenerator
import gmsh


class GeometryAdapter:
    """
    几何适配器类，使MultiTransmonGeometry兼容Mesh3DGenerator
    将MultiTransmonGeometry的all_metal_surfaces映射为metal_surfaces
    """
    def __init__(self, multi_geometry):
        self.multi_geometry = multi_geometry
        # 创建兼容属性
        self.metal_surfaces = multi_geometry.all_metal_surfaces
        self.etch_surfaces = multi_geometry.all_etch_surfaces
    
    def get_bounding_box(self):
        """转发get_bounding_box调用"""
        return self.multi_geometry.get_bounding_box()
    
    def __getattr__(self, name):
        """转发其他属性访问到原始对象"""
        return getattr(self.multi_geometry, name)


def create_two_qubits_3d():
    """两个耦合量子比特的3D网格"""
    
    print("\n" + "="*70)
    print("两个耦合量子比特 - 3D网格生成")
    print("="*70)
    
    # 1. 创建Qiskit Metal设计
    print("\n步骤1: 创建Qiskit Metal设计...")
    design = designs.DesignPlanar()
    
    # 2. 定义第一个量子比特（Q1）
    print("\n步骤2: 创建量子比特...")
    
    q1_options = dict(
        pos_x='0um',
        pos_y='0um',
        orientation=0,
        connection_pads=dict(
            a=dict(connector_location='0', connector_type='0'),    #1 东侧：爪形
            b=dict(connector_location='90', connector_type='0'),   # 北侧：爪形
            c=dict(connector_location='180', connector_type='1'),  # 西侧：间隙（用于耦合）
        ),
    )
    q1 = TransmonCross(design, 'Q1', options=q1_options)
    print("  ✓ Q1 创建完成 @ (0, 0)")
    
    # 3. 定义第二个量子比特（Q2）
    q2_options = dict(
        pos_x='600um',  # 向右600微米
        pos_y='0um',
        orientation=0,
        connection_pads=dict(
            a=dict(connector_location='0', connector_type='1'),    # 东侧：间隙
            b=dict(connector_location='90', connector_type='0'),   # 北侧：爪形
            c=dict(connector_location='180', connector_type='0'),  # 西侧：爪形
        ),
    )
    q2 = TransmonCross(design, 'Q2', options=q2_options)
    print("  ✓ Q2 创建完成 @ (600μm, 0)")
    
    # 4. 创建多量子比特几何转换器
    print("\n步骤3: 转换为Gmsh几何...")
    multi_geom = MultiTransmonGeometry()
    multi_geom.add_transmon(q1)
    multi_geom.add_transmon(q2)
    
    # 5. 构建几何
    multi_geom.build_all(verbose=True)
    
    # # 6. 添加耦合线
    # print("\n步骤4: 添加耦合线...")
    # coupling_line = multi_geom.add_coupling_line(
    #     point1=(230e-6, 0),   # Q1右侧
    #     point2=(370e-6, 0),   # Q2左侧
    #     width=20e-6,          # 耦合线宽度
    #     gap=10e-6,            # 蚀刻间隙
    #     name="coupler_Q1_Q2"
    # )
    # print("  ✓ 耦合线添加完成")
    
    # 7. 创建3D网格生成器并添加基板和空气盒
    print("\n步骤5: 添加基板和空气盒...")
    # 使用适配器包装MultiTransmonGeometry以兼容Mesh3DGenerator
    geometry_adapter = GeometryAdapter(multi_geom)
    mesh_gen = Mesh3DGenerator(geometry_adapter)
    mesh_gen.add_substrate_and_airbox(
        metal_height=200e-9,           # 金属厚度: 200nm
        substrate_height=250e-6,       # 基板厚度: 250μm
        airbox_height_multiplier=4,    # 空气盒高度: 4倍基板厚度
        margin=200e-6,                 # 边距: 200μm
        verbose=True
    )
    
    # 8. 生成3D网格
    print("\n步骤6: 生成3D网格...")
    mesh_gen.generate(
        base_mesh_size=80e-6,          # 基础网格: 80μm
        metal_mesh_size=10e-6,         # 金属区域: 10μm
        use_distance_field=True,       # 使用距离场细化
        algorithm_3d='delaunay',       # Delaunay算法
        optimize=True,
        verbose=True
    )
    
    # 9. 保存网格
    print("\n步骤7: 保存网格...")
    mesh_gen.save(
        filename="two_qubits_3d",
        format='msh',
        version=2.2,
        binary=False,
        verbose=True
    )
    
    # 10. 可视化
    print("\n步骤8: 可视化...")
    mesh_gen.visualize()
    
    # 清理
    gmsh.finalize()


def create_linear_chain_3d(n_qubits=3):
    """线性链量子比特阵列的3D网格"""
    
    print("\n" + "="*70)
    print(f"{n_qubits}量子比特线性链 - 3D网格生成")
    print("="*70)
    
    # 1. 创建设计
    design = designs.DesignPlanar()
    
    # 2. 创建多个量子比特
    print(f"\n步骤1: 创建{n_qubits}个量子比特...")
    multi_geom = MultiTransmonGeometry()
    
    spacing = 600e-6  # 量子比特间距
    
    for i in range(n_qubits):
        # 确定连接器配置
        if i == 0:
            # 第一个量子比特：只在右侧有耦合
            conn_pads = dict(
                a=dict(connector_location='0', connector_type='1'),   # 右侧耦合
                b=dict(connector_location='90', connector_type='0'),  # 上侧控制
                c=dict(connector_location='-90', connector_type='0'), # 下侧读出
            )
        elif i == n_qubits - 1:
            # 最后一个量子比特：只在左侧有耦合
            conn_pads = dict(
                a=dict(connector_location='180', connector_type='1'), # 左侧耦合
                b=dict(connector_location='90', connector_type='0'),  # 上侧控制
                c=dict(connector_location='-90', connector_type='0'), # 下侧读出
            )
        else:
            # 中间的量子比特：两侧都有耦合
            conn_pads = dict(
                a=dict(connector_location='0', connector_type='1'),   # 右侧耦合
                b=dict(connector_location='180', connector_type='1'), # 左侧耦合
                c=dict(connector_location='90', connector_type='0'),  # 上侧控制
                d=dict(connector_location='-90', connector_type='0'), # 下侧读出
            )
        
        options = dict(
            pos_x=f'{i * spacing * 1e6}um',
            pos_y='0um',
            orientation=0,
            connection_pads=conn_pads
        )
        
        q = TransmonCross(design, f'Q{i+1}', options=options)
        multi_geom.add_transmon(q)
        print(f"  ✓ Q{i+1} @ ({i * spacing * 1e6:.0f}μm, 0)")
    
    # 3. 构建几何
    print("\n步骤2: 构建几何模型...")
    multi_geom.build_all(verbose=False)
    
    # 4. 添加耦合线
    print("\n步骤3: 添加耦合线...")
    for i in range(n_qubits - 1):
        x1 = i * spacing + 230e-6
        x2 = (i + 1) * spacing - 230e-6
        multi_geom.add_coupling_line(
            point1=(x1, 0),
            point2=(x2, 0),
            width=20e-6,
            gap=10e-6,
            name=f"coupler_Q{i+1}_Q{i+2}"
        )
        print(f"  ✓ 耦合线 Q{i+1}-Q{i+2}")
    
    # 5. 创建3D网格生成器
    print("\n步骤4: 添加基板和空气盒...")
    geometry_adapter = GeometryAdapter(multi_geom)
    mesh_gen = Mesh3DGenerator(geometry_adapter)
    mesh_gen.add_substrate_and_airbox(
        metal_height=200e-9,
        substrate_height=250e-6,
        airbox_height_multiplier=4,
        margin=200e-6,
        verbose=True
    )
    
    # 6. 生成网格
    print("\n步骤5: 生成3D网格...")
    mesh_gen.generate(
        base_mesh_size=100e-6,
        metal_mesh_size=15e-6,
        use_distance_field=True,
        algorithm_3d='delaunay',
        optimize=True,
        verbose=True
    )
    
    # 7. 保存
    print("\n步骤6: 保存网格...")
    filename = f"qubit_chain_{n_qubits}_3d"
    mesh_gen.save(filename=filename, format='msh', version=2.2, verbose=True)
    
    # 8. 可视化
    print("\n步骤7: 可视化...")
    mesh_gen.visualize()
    
    # 清理
    gmsh.finalize()


def create_2d_grid_3d(rows=2, cols=2):
    """2D网格量子比特阵列的3D网格"""
    
    print("\n" + "="*70)
    print(f"{rows}x{cols} 量子比特网格 - 3D网格生成")
    print("="*70)
    
    # 1. 创建设计
    design = designs.DesignPlanar()
    
    # 2. 创建多个量子比特
    print(f"\n步骤1: 创建{rows}x{cols}={rows*cols}个量子比特...")
    multi_geom = MultiTransmonGeometry()
    
    x_spacing = 600e-6  # X方向间距
    y_spacing = 600e-6  # Y方向间距
    
    for row in range(rows):
        for col in range(cols):
            idx = row * cols + col
            
            # 确定连接器配置
            conn_pads = dict(
                a=dict(connector_location='0', connector_type='0'),
                b=dict(connector_location='90', connector_type='0'),
                c=dict(connector_location='180', connector_type='0'),
                d=dict(connector_location='-90', connector_type='0'),
            )
            
            options = dict(
                pos_x=f'{col * x_spacing * 1e6}um',
                pos_y=f'{row * y_spacing * 1e6}um',
                orientation=0,
                connection_pads=conn_pads
            )
            
            q = TransmonCross(design, f'Q_{row}_{col}', options=options)
            multi_geom.add_transmon(q)
            print(f"  ✓ Q_{row}_{col} @ ({col * x_spacing * 1e6:.0f}, {row * y_spacing * 1e6:.0f})μm")
    
    # 3. 构建几何
    print("\n步骤2: 构建几何模型...")
    multi_geom.build_all(verbose=False)
    
    # 4. 添加耦合线
    print("\n步骤3: 添加耦合线...")
    
    # 水平耦合
    for row in range(rows):
        for col in range(cols - 1):
            x1 = col * x_spacing + 230e-6
            x2 = (col + 1) * x_spacing - 230e-6
            y = row * y_spacing
            multi_geom.add_coupling_line(
                point1=(x1, y),
                point2=(x2, y),
                width=15e-6,
                gap=8e-6,
                name=f"h_coupler_{row}_{col}"
            )
    
    # 垂直耦合
    for row in range(rows - 1):
        for col in range(cols):
            x = col * x_spacing
            y1 = row * y_spacing + 230e-6
            y2 = (row + 1) * y_spacing - 230e-6
            multi_geom.add_coupling_line(
                point1=(x, y1),
                point2=(x, y2),
                width=15e-6,
                gap=8e-6,
                name=f"v_coupler_{row}_{col}"
            )
    
    print(f"  ✓ 耦合线添加完成")
    
    # 5. 获取边界框信息
    bbox = multi_geom.get_bounding_box()
    print(f"\n几何边界框:")
    print(f"  X范围: {bbox['x_min']*1e6:.1f} - {bbox['x_max']*1e6:.1f} μm")
    print(f"  Y范围: {bbox['y_min']*1e6:.1f} - {bbox['y_max']*1e6:.1f} μm")
    print(f"  尺寸: {bbox['width']*1e6:.1f} x {bbox['height']*1e6:.1f} μm")
    
    # 6. 创建3D网格生成器
    print("\n步骤4: 添加基板和空气盒...")
    geometry_adapter = GeometryAdapter(multi_geom)
    mesh_gen = Mesh3DGenerator(geometry_adapter)
    mesh_gen.add_substrate_and_airbox(
        metal_height=200e-9,
        substrate_height=300e-6,        # 稍厚的基板
        airbox_height_multiplier=3,
        margin=250e-6,                  # 更大的边距
        verbose=True
    )
    
    # 7. 生成网格
    print("\n步骤5: 生成3D网格...")
    mesh_gen.generate(
        base_mesh_size=120e-6,          # 较粗的基础网格（因为结构更大）
        metal_mesh_size=20e-6,          # 金属区域网格
        use_distance_field=True,
        algorithm_3d='delaunay',
        optimize=True,
        verbose=True
    )
    
    # 8. 保存
    print("\n步骤6: 保存网格...")
    filename = f"qubit_grid_{rows}x{cols}_3d"
    mesh_gen.save(filename=filename, format='msh', version=2.2, verbose=True)
    
    # 9. 可视化
    print("\n步骤7: 可视化...")
    mesh_gen.visualize()
    
    # 清理
    gmsh.finalize()


def create_custom_layout_3d():
    """自定义布局的3D网格（高级示例）"""
    
    print("\n" + "="*70)
    print("自定义量子比特布局 - 3D网格生成")
    print("="*70)
    
    # 1. 创建设计
    design = designs.DesignPlanar()
    
    # 2. 创建多个量子比特（T型布局）
    print("\n步骤1: 创建T型布局...")
    multi_geom = MultiTransmonGeometry()
    
    # 定义量子比特位置（μm）
    qubit_positions = [
        ('Q_center', 0, 0),           # 中心
        ('Q_left', -600, 0),          # 左侧
        ('Q_right', 600, 0),          # 右侧
        ('Q_top', 0, 600),            # 顶部
    ]
    
    for name, x_um, y_um in qubit_positions:
        options = dict(
            pos_x=f'{x_um}um',
            pos_y=f'{y_um}um',
            orientation=0,
            connection_pads=dict(
                a=dict(connector_location='0', connector_type='0'),
                b=dict(connector_location='90', connector_type='0'),
                c=dict(connector_location='180', connector_type='0'),
                d=dict(connector_location='-90', connector_type='0'),
            )
        )
        
        q = TransmonCross(design, name, options=options)
        multi_geom.add_transmon(q)
        print(f"  ✓ {name} @ ({x_um}, {y_um}) μm")
    
    # 3. 构建几何
    print("\n步骤2: 构建几何模型...")
    multi_geom.build_all(verbose=True)
    
    # 4. 添加耦合线（星型连接）
    print("\n步骤3: 添加耦合线...")
    
    # 中心-左侧
    multi_geom.add_coupling_line(
        point1=(-230e-6, 0), point2=(-370e-6, 0),
        width=20e-6, gap=10e-6, name="coupler_center_left"
    )
    
    # 中心-右侧
    multi_geom.add_coupling_line(
        point1=(230e-6, 0), point2=(370e-6, 0),
        width=20e-6, gap=10e-6, name="coupler_center_right"
    )
    
    # 中心-顶部
    multi_geom.add_coupling_line(
        point1=(0, 230e-6), point2=(0, 370e-6),
        width=20e-6, gap=10e-6, name="coupler_center_top"
    )
    
    print("  ✓ 耦合线添加完成")
    
    # 5. 创建3D网格生成器
    print("\n步骤4: 添加基板和空气盒...")
    geometry_adapter = GeometryAdapter(multi_geom)
    mesh_gen = Mesh3DGenerator(geometry_adapter)
    mesh_gen.add_substrate_and_airbox(
        metal_height=200e-9,
        substrate_height=250e-6,
        airbox_height_multiplier=4,
        margin=200e-6,
        verbose=True
    )
    
    # 6. 生成网格
    print("\n步骤5: 生成3D网格...")
    mesh_gen.generate(
        base_mesh_size=90e-6,
        metal_mesh_size=12e-6,
        use_distance_field=True,
        algorithm_3d='delaunay',
        optimize=True,
        verbose=True
    )
    
    # 7. 保存
    print("\n步骤6: 保存网格...")
    mesh_gen.save(
        filename="custom_t_layout_3d",
        format='msh',
        version=2.2,
        verbose=True
    )
    
    # 8. 可视化
    print("\n步骤7: 可视化...")
    mesh_gen.visualize()
    
    # 清理
    gmsh.finalize()


if __name__ == "__main__":
    import sys
    
    print("\n" + "="*70)
    print("多量子比特3D网格生成示例")
    print("="*70)
    print("\n选择示例:")
    print("1. 两个耦合量子比特 (3D)")
    print("2. 线性链（3个量子比特）(3D)")
    print("3. 2x2网格 (3D)")
    print("4. 自定义T型布局 (3D)")
    print("5. 自定义线性链 (3D)")
    print("6. 自定义网格 (3D)")
    
    choice = input("\n请选择 (1-6) [默认: 1]: ").strip() or '1'
    
    if choice == '1':
        create_two_qubits_3d()
    elif choice == '2':
        create_linear_chain_3d(3)
    elif choice == '3':
        create_2d_grid_3d(2, 2)
    elif choice == '4':
        create_custom_layout_3d()
    elif choice == '5':
        n = int(input("输入量子比特数量: "))
        create_linear_chain_3d(n)
    elif choice == '6':
        rows = int(input("输入行数: "))
        cols = int(input("输入列数: "))
        create_2d_grid_3d(rows, cols)
    else:
        print("无效选择，运行默认示例...")
        create_two_qubits_3d()