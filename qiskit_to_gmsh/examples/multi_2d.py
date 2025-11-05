"""
Example: Multiple TransmonCross qubits with coupling
多个量子比特及耦合的示例
"""
import sys
sys.path.append('..')

from qiskit_metal import designs, MetalGUI
from qiskit_metal.qlibrary.qubits.transmon_cross import TransmonCross
from qiskit_to_gmsh import MultiTransmonGeometry
from mesh_2d import Mesh2DGenerator
import gmsh


def create_two_qubits_example():
    """创建两个耦合的量子比特示例"""
    
    print("\n" + "="*70)
    print("两个耦合量子比特示例")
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
            a=dict(connector_location='0', connector_type='0'),    # 东侧：爪形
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
            a=dict(connector_location='0', connector_type='1'),    # 东侧：间隙（用于耦合）
            b=dict(connector_location='90', connector_type='0'),   # 北侧：爪形
            c=dict(connector_location='180', connector_type='0'),  # 西侧：爪形
        ),
    )
    q2 = TransmonCross(design, 'Q2', options=q2_options)
    gui = MetalGUI(design)
    gui.rebuild()  # rebuild the design and plot
    gui.autoscale() #resize GUI to see QComponent
    gui.zoom_on_components(['Q2']) #Can also gui.zoom_on_components([q1.name])  
    
    print("  Q2 创建完成 @ (600μm, 0)")
    
    # 4. 创建多量子比特几何转换器
    print("\n步骤3: 转换为Gmsh几何...")
    multi_geom = MultiTransmonGeometry()
    multi_geom.add_transmon(q1)
    multi_geom.add_transmon(q2)
    
    # 5. 构建几何
    multi_geom.build_all(verbose=True)
    
    # 6. 添加耦合线（可选）
    print("\n步骤4: 添加耦合线...")
    coupling_line = multi_geom.add_coupling_line(
        point1=(230e-6, 0),   # Q1右侧
        point2=(370e-6, 0),   # Q2左侧
        width=20e-6,          # 耦合线宽度
        gap=10e-6,            # 蚀刻间隙
        name="coupler_Q1_Q2"
    )
    print("  ✓ 耦合线添加完成")
    
    # 7. 生成网格
    print("\n步骤5: 生成2D网格...")
    mesh_gen = Mesh2DGenerator(multi_geom)
    mesh_gen.generate(
        mesh_size=10e-6,       # 10μm网格
        algorithm='frontal',
        optimize=True,
        verbose=True
    )
    
    # 8. 保存文件
    mesh_gen.save(
        filename="two_qubits_coupled",
        format='msh',
        version=2.2,
        verbose=True
    )
    
    # 9. 可视化
    print("\n步骤6: 可视化...")
    mesh_gen.visualize()
    
    # 清理
    gmsh.finalize()


def create_linear_chain_example(n_qubits=3):
    """创建线性链量子比特阵列"""
    
    print("\n" + "="*70)
    print(f"{n_qubits}量子比特线性链示例")
    print("="*70)
    
    # 1. 创建设计
    design = designs.DesignPlanar()
    
    # 2. 创建多个量子比特
    print(f"\n创建{n_qubits}个量子比特...")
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
    print("\n构建几何模型...")
    multi_geom.build_all(verbose=False)
    
    # 4. 添加耦合线
    print("\n添加耦合线...")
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
    
    # 5. 生成网格
    print("\n生成网格...")
    mesh_gen = Mesh2DGenerator(multi_geom)
    mesh_gen.generate(mesh_size=15e-6, algorithm='frontal', optimize=True, verbose=False)
    
    # 6. 保存
    filename = f"qubit_chain_{n_qubits}"
    mesh_gen.save(filename=filename, format='msh', version=2.2, verbose=True)
    
    # 7. 可视化
    mesh_gen.visualize()
    
    # 清理
    gmsh.finalize()


def create_2d_grid_example(rows=2, cols=2):
    """创建2D网格量子比特阵列"""
    
    print("\n" + "="*70)
    print(f"{rows}x{cols} 量子比特网格示例")
    print("="*70)
    
    # 1. 创建设计
    design = designs.DesignPlanar()
    
    # 2. 创建多个量子比特
    print(f"\n创建{rows}x{cols}={rows*cols}个量子比特...")
    multi_geom = MultiTransmonGeometry()
    
    x_spacing = 600e-6  # X方向间距
    y_spacing = 600e-6  # Y方向间距
    
    for row in range(rows):
        for col in range(cols):
            idx = row * cols + col
            
            # 确定连接器配置（简化版本）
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
    print("\n构建几何模型...")
    multi_geom.build_all(verbose=False)
    
    # 4. 添加耦合线（最近邻耦合）
    print("\n添加耦合线...")
    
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
    
    # 6. 生成网格
    print("\n生成网格...")
    mesh_gen = Mesh2DGenerator(multi_geom)
    mesh_gen.generate(mesh_size=20e-6, algorithm='frontal', optimize=True, verbose=False)
    
    # 7. 保存
    filename = f"qubit_grid_{rows}x{cols}"
    mesh_gen.save(filename=filename, format='msh', version=2.2, verbose=True)
    
    # 8. 可视化
    mesh_gen.visualize()
    
    # 清理
    gmsh.finalize()


if __name__ == "__main__":
    import sys
    
    print("\n" + "="*70)
    print("多量子比特几何生成示例")
    print("="*70)
    print("\n选择示例:")
    print("1. 两个耦合量子比特")
    print("2. 线性链（3个量子比特）")
    print("3. 2x2网格")
    print("4. 自定义线性链")
    print("5. 自定义网格")
    
    choice = input("\n请选择 (1-5) [默认: 1]: ").strip() or '1'
    
    if choice == '1':
        create_two_qubits_example()
    elif choice == '2':
        create_linear_chain_example(3)
    elif choice == '3':
        create_2d_grid_example(2, 2)
    elif choice == '4':
        n = int(input("输入量子比特数量: "))
        create_linear_chain_example(n)
    elif choice == '5':
        rows = int(input("输入行数: "))
        cols = int(input("输入列数: "))
        create_2d_grid_example(rows, cols)
    else:
        print("无效选择，运行默认示例...")
        create_two_qubits_example()