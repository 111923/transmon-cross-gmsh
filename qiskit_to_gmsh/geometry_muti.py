"""
Enhanced geometry conversion module for multiple Qiskit Metal TransmonCross to Gmsh
支持多个量子比特的几何转换模块
"""

import gmsh
import math
from typing import List, Dict, Tuple, Optional


class MultiTransmonGeometry:
    """将多个 Qiskit Metal 的 TransmonCross 参数转换为 Gmsh 几何模型"""
    
    def __init__(self, transmon_list: List = None, init_gmsh: bool = True):
        """
        初始化多量子比特几何转换器
        
        参数:
            transmon_list: TransmonCross 对象列表
            init_gmsh: 是否自动初始化 Gmsh
        """
        self.transmon_list = transmon_list if transmon_list else []
        self.geometries = []  # 存储每个transmon的几何信息
        self.all_metal_surfaces = []
        self.all_etch_surfaces = []
        
        if init_gmsh:
            self._init_gmsh()
    
    def _init_gmsh(self):
        """初始化 Gmsh"""
        gmsh.initialize()
        gmsh.option.setNumber("General.Terminal", 1)
        gmsh.model.add("multi_transmon_cross")
    
    def add_transmon(self, transmon_cross):
        """
        添加一个TransmonCross到几何模型
        
        参数:
            transmon_cross: Qiskit Metal 的 TransmonCross 对象
        """
        self.transmon_list.append(transmon_cross)
    
    def _parse_parameters(self, transmon):
        """解析单个TransmonCross参数并转换为数值"""
        params = {}
        options = transmon.options
        
        # 基本参数
        params['name'] = transmon.name
        params['pos_x'] = self._parse_length(options.get('pos_x', '0um'))
        params['pos_y'] = self._parse_length(options.get('pos_y', '0um'))
        params['orientation'] = float(options.get('orientation', 0))
        params['cross_width'] = self._parse_length(options.get('cross_width', '30um'))
        params['cross_length'] = self._parse_length(options.get('cross_length', '210um'))
        params['cross_gap'] = self._parse_length(options.get('cross_gap', '20um'))
        
        # 连接器参数
        params['connectors'] = {}
        connection_pads = options.get('connection_pads', {})
        for name, conn in connection_pads.items():
            params['connectors'][name] = {
                'type': conn.get('connector_type', '0'),
                'location': int(conn.get('connector_location', 0)),
                'claw_length': self._parse_length(conn.get('claw_length', '30um')),
                'claw_width': self._parse_length(conn.get('claw_width', '10um')),
                'ground_spacing': self._parse_length(conn.get('ground_spacing', '5um')),
                'claw_gap': self._parse_length(conn.get('claw_gap', '6um')),
                'cpw_length': self._parse_length(conn.get('claw_cpw_length', '40um')),
                'cpw_width': self._parse_length(conn.get('claw_cpw_width', '10um')),
            }
        
        return params
    
    def _parse_length(self, value_str):
        """解析长度字符串（如 '30um'）为米"""
        if isinstance(value_str, (int, float)):
            return float(value_str)
        
        # 移除空格并转换为小写
        value_str = str(value_str).strip().lower()
        
        # 解析数值和单位
        if 'mm' in value_str:
            return float(value_str.replace('mm', '')) * 1e-3
        elif 'um' in value_str or 'µm' in value_str:
            value_str = value_str.replace('um', '').replace('µm', '')
            return float(value_str) * 1e-6
        elif 'nm' in value_str:
            return float(value_str.replace('nm', '')) * 1e-9
        else:
            # 假设是米
            return float(value_str)
    
    def create_cross_shape(self, params):
        """创建十字形主体"""
        cross_width = params['cross_width']
        cross_length = params['cross_length']
        
        # 创建垂直矩形
        v_rect = gmsh.model.occ.addRectangle(
            -cross_width/2, -cross_length, 0,
            cross_width, 2*cross_length
        )
        
        # 创建水平矩形
        h_rect = gmsh.model.occ.addRectangle(
            -cross_length, -cross_width/2, 0,
            2*cross_length, cross_width
        )
        
        # 合并形成十字
        fused = gmsh.model.occ.fuse([(2, v_rect)], [(2, h_rect)])
        cross = fused[0][0][1]
        
        return cross
    
    def create_cross_etch(self, params):
        """创建十字的蚀刻区域"""
        cross_width = params['cross_width']
        cross_length = params['cross_length']
        cross_gap = params['cross_gap']
        
        # 创建扩展的十字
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
    
    def _create_claw_connector(self, conn, params):
        """创建爪形连接器（已修复内层爪问题）"""
        cross_width = params['cross_width']
        cross_length = params['cross_length']
        cross_gap = params['cross_gap']
        
        c_g = conn['claw_gap']
        c_l = conn['claw_length']
        c_w = conn['claw_width']
        c_c_w = conn['cpw_width']
        c_c_l = conn['cpw_length']
        g_s = conn['ground_spacing']
        con_loc = conn['location']
        
        # ============ 第1部分: 创建金属连接器 ============
        
        # CPW传输线部分
        claw_cpw = gmsh.model.occ.addRectangle(
            -c_w - c_c_l, -c_c_w/2, 0,
            c_c_l, c_c_w
        )
        
        # 计算爪的总高度
        t_claw_height = 2*c_g + 2*c_w + 2*g_s + 2*cross_gap + cross_width
        
        # 创建爪的基座
        claw_base = gmsh.model.occ.addRectangle(
            -c_w, -t_claw_height/2, 0,
            c_l + c_w, t_claw_height
        )
        
        # 创建中间要减去的矩形（修复：让内层爪稍短）
        inner_claw_gap = c_w * 0.5  # 内层爪底部的缩进量
        claw_subtract = gmsh.model.occ.addRectangle(
            0, -t_claw_height/2 + c_w + inner_claw_gap, 0,
            c_l, t_claw_height - 2*c_w - inner_claw_gap
        )
        
        # 从爪基座中减去中间部分,形成"U"型
        cut_result = gmsh.model.occ.cut([(2, claw_base)], [(2, claw_subtract)])
        claw_shape = cut_result[0][0][1] if cut_result[0] else claw_base
        
        # 合并CPW和爪形
        fused = gmsh.model.occ.fuse([(2, claw_cpw)], [(2, claw_shape)])
        connector_arm = fused[0][0][1]
        
        # ============ 第2部分: 创建蚀刻区域 ============
        
        # 蚀刻区域尺寸
        etch_width = c_w + 2 * c_g
        etch_cpw_length = c_c_l + 2 * c_g
        etch_claw_length = c_l + c_w + 2 * c_g
        etch_total_height = t_claw_height + 2 * c_g
        
        # CPW蚀刻部分
        cpw_etch = gmsh.model.occ.addRectangle(
            -etch_width - etch_cpw_length, -etch_width/2, 0,
            etch_cpw_length, etch_width
        )
        
        # U型蚀刻部分
        outer_rect = gmsh.model.occ.addRectangle(
            -etch_width, -etch_total_height/2, 0,
            etch_claw_length, etch_total_height
        )
        
        inner_rect = gmsh.model.occ.addRectangle(
            c_g, -etch_total_height/2 + etch_width, 0,
            etch_claw_length - c_g, etch_total_height - 2*etch_width
        )
        
        u_etch_cut = gmsh.model.occ.cut([(2, outer_rect)], [(2, inner_rect)])
        u_etch = u_etch_cut[0][0][1] if u_etch_cut[0] else outer_rect
        
        # 合并蚀刻区域
        try:
            fused_etch = gmsh.model.occ.fuse([(2, cpw_etch)], [(2, u_etch)])
            etch_box = fused_etch[0][0][1]
        except:
            etch_box = u_etch
        
        # ============ 第3部分: 平移和旋转到正确位置 ============
        
        # 平移到十字臂末端
        dx = -(cross_length + cross_gap + g_s + c_g)
        gmsh.model.occ.translate([(2, connector_arm)], dx, 0, 0)
        gmsh.model.occ.translate([(2, etch_box)], dx, 0, 0)
        
        # 根据连接位置旋转
        claw_rotate_deg = 0
        if con_loc > 135:
            claw_rotate_deg = 180  # 西侧
        elif con_loc > 45:
            claw_rotate_deg = -90  # 北侧
        elif con_loc < -45:
            claw_rotate_deg = 90   # 南侧
        
        claw_rotate_rad = math.radians(claw_rotate_deg)
        
        if claw_rotate_rad != 0:
            gmsh.model.occ.rotate([(2, connector_arm)], 0, 0, 0, 0, 0, 1, claw_rotate_rad)
            gmsh.model.occ.rotate([(2, etch_box)], 0, 0, 0, 0, 0, 1, claw_rotate_rad)
        
        return connector_arm, etch_box
    
    def _create_gap_connector(self, conn, params):
        """创建间隙连接器"""
        cross_length = params['cross_length']
        cross_gap = params['cross_gap']
        
        c_w = conn['claw_width']
        c_g = conn['claw_gap']
        g_s = conn['ground_spacing']
        con_loc = conn['location']
        
        # 创建简单的矩形连接器
        connector_arm = gmsh.model.occ.addRectangle(
            0, -c_w/2, 0,
            -4*c_w, c_w
        )
        
        # 创建蚀刻区域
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
        elif con_loc == -90 or con_loc == 270:
            angle = math.pi/2
        else:
            angle = 0
            
        if angle != 0:
            gmsh.model.occ.rotate([(2, connector_arm)], 0, 0, 0, 0, 0, 1, angle)
            gmsh.model.occ.rotate([(2, connector_etch)], 0, 0, 0, 0, 0, 1, angle)
        
        return connector_arm, connector_etch
    
    def build_single_transmon(self, transmon, verbose=False):
        """
        构建单个TransmonCross的几何
        
        返回:
            tuple: (metal_surfaces, etch_surfaces, params)
        """
        # 解析参数
        params = self._parse_parameters(transmon)
        
        if verbose:
            print(f"\n构建 {params['name']}...")
            print(f"  位置: ({params['pos_x']*1e6:.1f}, {params['pos_y']*1e6:.1f}) μm")
            print(f"  旋转: {params['orientation']}°")
        
        # 创建十字形主体
        cross = self.create_cross_shape(params)
        cross_etch = self.create_cross_etch(params)
        
        # 创建连接器
        connector_arms = []
        connector_etches = []
        
        for name, conn_params in params['connectors'].items():
            if verbose:
                conn_type = '爪形' if conn_params['type'] == '0' else '间隙'
                print(f"    添加{conn_type}连接器 '{name}' @ {conn_params['location']}°")
            
            if conn_params['type'] == '0':
                arm, etch = self._create_claw_connector(conn_params, params)
            else:
                arm, etch = self._create_gap_connector(conn_params, params)
            
            connector_arms.append(arm)
            connector_etches.append(etch)
        
        # 合并所有金属部分
        metal_surfaces = [cross] + connector_arms
        etch_surfaces = [cross_etch] + connector_etches
        
        # 应用整体平移和旋转
        if params['pos_x'] != 0 or params['pos_y'] != 0:
            for surface in metal_surfaces:
                gmsh.model.occ.translate([(2, surface)], params['pos_x'], params['pos_y'], 0)
            for surface in etch_surfaces:
                gmsh.model.occ.translate([(2, surface)], params['pos_x'], params['pos_y'], 0)
        
        if params['orientation'] != 0:
            angle_rad = math.radians(params['orientation'])
            for surface in metal_surfaces:
                gmsh.model.occ.rotate([(2, surface)], params['pos_x'], params['pos_y'], 0, 
                                     0, 0, 1, angle_rad)
            for surface in etch_surfaces:
                gmsh.model.occ.rotate([(2, surface)], params['pos_x'], params['pos_y'], 0, 
                                     0, 0, 1, angle_rad)
        
        return metal_surfaces, etch_surfaces, params
    
    def build_all(self, verbose=True):
        """
        构建所有TransmonCross的几何模型
        
        返回:
            tuple: (all_metal_surfaces, all_etch_surfaces)
        """
        if verbose:
            print(f"\n{'='*60}")
            print(f"开始构建 {len(self.transmon_list)} 个量子比特的几何模型")
            print(f"{'='*60}")
        
        self.all_metal_surfaces = []
        self.all_etch_surfaces = []
        self.geometries = []
        
        for i, transmon in enumerate(self.transmon_list, 1):
            if verbose:
                print(f"\n[{i}/{len(self.transmon_list)}] ", end='')
            
            metal_surfaces, etch_surfaces, params = self.build_single_transmon(transmon, verbose)
            
            self.all_metal_surfaces.extend(metal_surfaces)
            self.all_etch_surfaces.extend(etch_surfaces)
            self.geometries.append({
                'params': params,
                'metal': metal_surfaces,
                'etch': etch_surfaces
            })
        
        # 同步几何模型
        if verbose:
            print("\n同步几何模型...")
        gmsh.model.occ.synchronize()
        
        # 设置物理组
        if verbose:
            print("设置物理组...")
        
        # 为每个量子比特创建单独的物理组
        for i, geom in enumerate(self.geometries, 1):
            name = geom['params']['name']
            gmsh.model.addPhysicalGroup(2, geom['metal'], 100 + i, name=f"metal_{name}")
            gmsh.model.addPhysicalGroup(2, geom['etch'], 200 + i, name=f"etch_{name}")
        
        # 创建全局物理组
        if self.all_metal_surfaces:
            gmsh.model.addPhysicalGroup(2, self.all_metal_surfaces, 1, name="all_metal")
        if self.all_etch_surfaces:
            gmsh.model.addPhysicalGroup(2, self.all_etch_surfaces, 2, name="all_etch")
        
        if verbose:
            print(f"\n{'='*60}")
            print(f"✓ 几何构建完成！")
            print(f"  - 总共 {len(self.transmon_list)} 个量子比特")
            print(f"  - {len(self.all_metal_surfaces)} 个金属表面")
            print(f"  - {len(self.all_etch_surfaces)} 个蚀刻表面")
            print(f"{'='*60}\n")
        
        return self.all_metal_surfaces, self.all_etch_surfaces
    
    def get_bounding_box(self):
        """获取整体几何的边界框"""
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
    
    def add_coupling_line(self, point1: Tuple[float, float], point2: Tuple[float, float], 
                          width: float = 10e-6, gap: float = 6e-6, name: str = "coupler"):
        """
        添加耦合线（如两个量子比特之间的耦合）
        
        参数:
            point1: 起点坐标 (x, y)
            point2: 终点坐标 (x, y)
            width: 线宽
            gap: 蚀刻间隙
            name: 耦合线名称
        """
        # 计算线的长度和角度
        dx = point2[0] - point1[0]
        dy = point2[1] - point1[1]
        length = math.sqrt(dx**2 + dy**2)
        angle = math.atan2(dy, dx)
        
        # 创建金属线
        metal_line = gmsh.model.occ.addRectangle(
            0, -width/2, 0,
            length, width
        )
        
        # 创建蚀刻区域
        etch_line = gmsh.model.occ.addRectangle(
            -gap, -width/2 - gap, 0,
            length + 2*gap, width + 2*gap
        )
        
        # 旋转到正确角度
        if angle != 0:
            gmsh.model.occ.rotate([(2, metal_line)], 0, 0, 0, 0, 0, 1, angle)
            gmsh.model.occ.rotate([(2, etch_line)], 0, 0, 0, 0, 0, 1, angle)
        
        # 平移到正确位置
        gmsh.model.occ.translate([(2, metal_line)], point1[0], point1[1], 0)
        gmsh.model.occ.translate([(2, etch_line)], point1[0], point1[1], 0)
        
        # 添加到列表
        self.all_metal_surfaces.append(metal_line)
        self.all_etch_surfaces.append(etch_line)
        
        # 同步
        gmsh.model.occ.synchronize()
        
        return metal_line, etch_line