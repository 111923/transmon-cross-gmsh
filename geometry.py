"""
Geometry conversion module for Qiskit Metal TransmonCross to Gmsh
"""

import gmsh
import math


class TransmonGeometry:
    """将 Qiskit Metal 的 TransmonCross 参数转换为 Gmsh 几何模型"""
    
    def __init__(self, transmon_cross, init_gmsh=True):
        """
        初始化几何转换器
        
        参数:
            transmon_cross: Qiskit Metal 的 TransmonCross 对象
            init_gmsh: 是否自动初始化 Gmsh
        """
        self.transmon = transmon_cross
        self.params = self._parse_parameters()
        self.metal_surfaces = []
        self.etch_surfaces = []
        self.josephson_junction = None
        
        if init_gmsh:
            self._init_gmsh()
    
    def _init_gmsh(self):
        """初始化 Gmsh"""
        gmsh.initialize()
        gmsh.option.setNumber("General.Terminal", 1)
        gmsh.model.add("transmon_cross")
    
    def _parse_parameters(self):
        """解析 TransmonCross 参数并转换为数值"""
        params = {}
        options = self.transmon.options
        
        # 基本参数
        params['pos_x'] = float(options['pos_x'].replace('um', '')) * 1e-6
        params['pos_y'] = float(options['pos_y'].replace('um', '')) * 1e-6
        params['orientation'] = float(options['orientation'])
        params['cross_width'] = float(options['cross_width'].replace('um', '')) * 1e-6
        params['cross_length'] = float(options['cross_length'].replace('um', '')) * 1e-6
        params['cross_gap'] = float(options['cross_gap'].replace('um', '')) * 1e-6
        
        # 连接器参数
        params['connectors'] = {}
        for name, conn in options['connection_pads'].items():
            params['connectors'][name] = {
                'type': conn['connector_type'],
                'location': int(conn['connector_location']),
                'claw_length': float(conn['claw_length'].replace('um', '')) * 1e-6,
                'claw_width': float(conn['claw_width'].replace('um', '')) * 1e-6,
                'ground_spacing': float(conn['ground_spacing'].replace('um', '')) * 1e-6,
                'claw_gap': float(conn['claw_gap'].replace('um', '')) * 1e-6,
                'cpw_length': float(conn['claw_cpw_length'].replace('um', '')) * 1e-6,
                'cpw_width': float(conn['claw_cpw_width'].replace('um', '')) * 1e-6,
            }
        
        return params
    
    def create_cross_shape(self):
        """创建十字形主体"""
        p = self.params
        
        cross_width = p['cross_width']
        cross_length = p['cross_length']
        
        # 创建完整的垂直矩形
        v_rect = gmsh.model.occ.addRectangle(
            -cross_width/2, -cross_length, 0,
            cross_width, 2*cross_length
        )
        
        # 创建完整的水平矩形
        h_rect = gmsh.model.occ.addRectangle(
            -cross_length, -cross_width/2, 0,
            2*cross_length, cross_width
        )
        
        # 合并形成完整的十字
        fused = gmsh.model.occ.fuse([(2, v_rect)], [(2, h_rect)])
        cross = fused[0][0][1]
        
        return cross
    
    def create_cross_etch(self):
        """创建十字的蚀刻区域"""
        p = self.params
        
        cross_width = p['cross_width']
        cross_length = p['cross_length']
        cross_gap = p['cross_gap']
        
        # 创建完整的扩展十字
        total_width = cross_width + 2*cross_gap
        
        v_rect = gmsh.model.occ.addRectangle(
            -total_width/2, -cross_length-cross_gap, 0,
            total_width, 2*cross_length + 2*cross_gap
        )
        
        h_rect = gmsh.model.occ.addRectangle(
            -cross_length-cross_gap, -total_width/2, 0,
            2*cross_length + 2*cross_gap, total_width
        )
        
        # 合并
        fused = gmsh.model.occ.fuse([(2, v_rect)], [(2, h_rect)])
        cross_etch = fused[0][0][1]
        
        return cross_etch
    
    def create_connector(self, name):
        """创建单个连接器"""
        conn = self.params['connectors'][name]
        
        if conn['type'] == '0':  # 爪形连接器
            return self._create_claw_connector(conn)
        else:  # 间隙连接器
            return self._create_gap_connector(conn)
    
    def _create_claw_connector(self, conn):
        """创建爪形连接器"""
        p = self.params
        cross_width = p['cross_width']
        cross_length = p['cross_length']
        cross_gap = p['cross_gap']
        
        c_g = conn['claw_gap']
        c_l = conn['claw_length']
        c_w = conn['claw_width']
        c_c_w = conn['cpw_width']
        c_c_l = conn['cpw_length']
        g_s = conn['ground_spacing']
        con_loc = conn['location']
        
        # ============ 第1部分: 创建金属连接器 ============
        
        # 1.1 创建CPW传输线部分
        claw_cpw = gmsh.model.occ.addRectangle(
            -c_w - c_c_l, -c_c_w/2, 0,
            c_c_l, c_c_w
        )
        
        # 1.2 计算爪的总高度
        t_claw_height = 2*c_g + 2*c_w + 2*g_s + 2*cross_gap + cross_width
        
        # 1.3 创建爪的基座
        claw_base = gmsh.model.occ.addRectangle(
            -c_w, -t_claw_height/2, 0,
            c_l + c_w, t_claw_height
        )
        
        # 1.4 创建中间要减去的矩形
        # 让内层爪稍短，在底部留出间隙（使用爪宽度的一半作为缩进）
        inner_claw_gap = c_w * 0.3  # 内层爪底部的缩进量
        claw_subtract = gmsh.model.occ.addRectangle(
            0, -t_claw_height/2 + c_w + inner_claw_gap, 0,
            c_l, t_claw_height - 2*c_w - inner_claw_gap
        )
        
        # 1.5 从爪基座中减去中间部分,形成"U"型
        cut_result = gmsh.model.occ.cut([(2, claw_base)], [(2, claw_subtract)])
        claw_shape = cut_result[0][0][1] if cut_result[0] else claw_base
        
        # 1.6 合并CPW和爪形,得到最终的金属连接器
        fused = gmsh.model.occ.fuse([(2, claw_cpw)], [(2, claw_shape)])
        connector_arm = fused[0][0][1]
        
        # ============ 第2部分: 创建蚀刻区域 ============
        # 创建包围金属的蚀刻区域
        
        # 2.1 计算蚀刻区域的尺寸（比金属大一个蚀刻间隙）
        etch_width = c_w + 2 * c_g
        etch_cpw_length = c_c_l + 2 * c_g
        etch_claw_length = c_l + c_w + 2 * c_g
        etch_total_height = t_claw_height + 2 * c_g
        
        # 2.2 创建CPW蚀刻部分
        cpw_etch = gmsh.model.occ.addRectangle(
            -etch_width - etch_cpw_length, -etch_width/2, 0,
            etch_cpw_length, etch_width
        )
        
        # 2.3 创建爪形蚀刻部分（U型）
        # 外矩形
        outer_rect = gmsh.model.occ.addRectangle(
            -etch_width, -etch_total_height/2, 0,
            etch_claw_length, etch_total_height
        )
        
        # 内矩形（要减去的部分）
        inner_rect = gmsh.model.occ.addRectangle(
            c_g, -etch_total_height/2 + etch_width, 0,
            etch_claw_length - c_g, etch_total_height - 2*etch_width
        )
        
        # 从外矩形中减去内矩形，形成U型
        u_etch_cut = gmsh.model.occ.cut([(2, outer_rect)], [(2, inner_rect)])
        u_etch = u_etch_cut[0][0][1] if u_etch_cut[0] else outer_rect
        
        # 2.4 合并CPW蚀刻和U型蚀刻
        try:
            fused_etch = gmsh.model.occ.fuse([(2, cpw_etch)], [(2, u_etch)])
            etch_box = fused_etch[0][0][1]
        except Exception as e:
            # 如果合并失败，使用U型蚀刻
            print(f"    警告: 蚀刻区域合并失败: {e}")
            etch_box = u_etch
        
        # ============ 第3部分: 平移和旋转 ============
        
        # 3.1 平移到十字臂末端位置
        dx = -(cross_length + cross_gap + g_s + c_g)
        gmsh.model.occ.translate([(2, connector_arm)], dx, 0, 0)
        gmsh.model.occ.translate([(2, etch_box)], dx, 0, 0)
        
        # 3.2 根据连接位置计算旋转角度
        claw_rotate_deg = 0
        if con_loc > 135:
            claw_rotate_deg = 180  # 西侧
        elif con_loc > 45:
            claw_rotate_deg = -90  # 北侧
        
        claw_rotate_rad = math.radians(claw_rotate_deg)
        
        # 3.3 旋转
        if claw_rotate_rad != 0:
            gmsh.model.occ.rotate([(2, connector_arm)], 0, 0, 0, 0, 0, 1, claw_rotate_rad)
            gmsh.model.occ.rotate([(2, etch_box)], 0, 0, 0, 0, 0, 1, claw_rotate_rad)
        
        return connector_arm, etch_box
    
    def _create_gap_connector(self, conn):
        """创建间隙连接器"""
        p = self.params
        cross_length = p['cross_length']
        cross_gap = p['cross_gap']
        
        c_w = conn['claw_width']
        c_g = conn['claw_gap']
        g_s = conn['ground_spacing']
        con_loc = conn['location']
        
        # 创建简单的矩形连接器
        connector_arm = gmsh.model.occ.addRectangle(
            0, -c_w/2, 0,
            -4*c_w, c_w
        )
        
        # 创建紧贴的蚀刻区域(与金属同比例扩大)
        connector_etch = gmsh.model.occ.addRectangle(
            c_g, -c_w/2 - c_g, 0,
            -4*c_w - 2*c_g, c_w + 2*c_g
        )
        
        # 平移到正确位置
        dx = -(cross_length + cross_gap + g_s + c_g)
        gmsh.model.occ.translate([(2, connector_arm)], dx, 0, 0)
        gmsh.model.occ.translate([(2, connector_etch)], dx, 0, 0)
        
        # 根据位置旋转
        if con_loc == 90:
            angle = -math.pi/2
        elif con_loc == 180:
            angle = math.pi
        else:
            angle = 0
            
        if angle != 0:
            gmsh.model.occ.rotate([(2, connector_arm)], 0, 0, 0, 0, 0, 1, angle)
            gmsh.model.occ.rotate([(2, connector_etch)], 0, 0, 0, 0, 0, 1, angle)
        
        return connector_arm, connector_etch
    
    def build(self, verbose=True):
        """
        构建完整的2D几何模型
        
        返回:
            tuple: (metal_surfaces, etch_surfaces)
        """
        if verbose:
            print("创建十字形主体...")
        cross = self.create_cross_shape()
        
        if verbose:
            print("创建十字蚀刻区域...")
        cross_etch = self.create_cross_etch()
        
        if verbose:
            print("\n创建连接器...")
            print("连接器配置:")
            for name, conn_params in self.params['connectors'].items():
                print(f"  {name}: 位置={conn_params['location']}°, 类型={'爪形' if conn_params['type']=='0' else '间隙'}")
            print()
        
        connector_arms = []
        connector_etches = []
        
        for name in self.params['connectors']:
            if verbose:
                print(f"正在创建连接器 '{name}'...")
            arm, etch = self.create_connector(name)
            connector_arms.append(arm)
            connector_etches.append(etch)
            if verbose:
                conn_type = "爪形" if self.params['connectors'][name]['type'] == '0' else "间隙"
                print(f"  ✓ 完成{conn_type}连接器 {name} (蚀刻区域已优化为紧贴形状)")
        
        # 同步几何模型
        if verbose:
            print("\n同步几何模型...")
        gmsh.model.occ.synchronize()
        
        # 设置物理组
        if verbose:
            print("设置物理组...")

        # metal部分
        self.metal_surfaces = [cross] + connector_arms
        gmsh.model.addPhysicalGroup(2, self.metal_surfaces, 1, name="metal")
        
        # 蚀刻部分
        self.etch_surfaces = [cross_etch] + connector_etches
        gmsh.model.addPhysicalGroup(2, self.etch_surfaces, 2, name="etch")
        
        if verbose:
            print("几何创建完成!\n")
        
        return self.metal_surfaces, self.etch_surfaces
    
    def get_bounding_box(self):
        """获取几何的边界框"""
        bbox = gmsh.model.getBoundingBox(-1, -1)
        return {
            'x_min': bbox[0],
            'y_min': bbox[1],
            'x_max': bbox[3],
            'y_max': bbox[4],
            'center_x': (bbox[0] + bbox[3]) / 2,
            'center_y': (bbox[1] + bbox[4]) / 2,
            'width': bbox[3] - bbox[0],
            'height': bbox[4] - bbox[1]
        }

# ==============================TEST=======================================
if __name__ == "__main__":
    from qiskit_metal import designs
    from qiskit_metal.qlibrary.qubits.transmon_cross import TransmonCross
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
    
    
    

    
    # 可视化
    gmsh.fltk.run()
    # 清理
    gmsh.finalize()