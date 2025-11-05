"""
3D mesh generation module with substrate and airbox
"""

import gmsh
import sys
import numpy as np

class Mesh3DGenerator:
    """3D网格生成器（包含基板和空气盒）"""
    
    def __init__(self, geometry):
        """
        初始化3D网格生成器
        
        参数:
            geometry: TransmonGeometry 对象
        """
        self.geometry = geometry
        self.substrate_domain = []
        self.air_domain = []
        self.metal_surfaces_3d = []
        self.airbox_boundary = []
    
    def add_substrate_and_airbox(self,
                                 metal_height=200e-9,
                                 substrate_height=500e-6,
                                 airbox_height_multiplier=3,
                                 margin=200e-6,
                                 verbose=True):
        """
        添加基板和空气盒
        
        参数:
            metal_height: 金属层厚度 (默认200nm)
            substrate_height: 基板厚度 (默认500μm)
            airbox_height_multiplier: 空气盒高度是基板厚度的倍数 (默认3倍)
            margin: 边距 (默认200μm)
            verbose: 是否显示详细信息
        """
        if verbose:
            print("\n" + "="*70)
            print("添加基板和空气盒")
            print("="*70)
        
        # 获取边界框
        bbox = self.geometry.get_bounding_box()
        
        # 计算基板尺寸
        substrate_x_start = bbox['x_min'] - margin
        substrate_y_start = bbox['y_min'] - margin
        substrate_length = bbox['width'] + 2 * margin
        substrate_width = bbox['height'] + 2 * margin
        
        # 空气盒尺寸
        airbox_height = airbox_height_multiplier * substrate_height
        
        if verbose:
            print(f"\n几何信息:")
            print(f"  中心: ({bbox['center_x']*1e6:.1f}, {bbox['center_y']*1e6:.1f}) μm")
            print(f"  尺寸: {bbox['width']*1e6:.1f} × {bbox['height']*1e6:.1f} μm")
            print(f"\n结构参数:")
            print(f"  金属厚度: {metal_height*1e9:.0f} nm")
            print(f"  基板厚度: {substrate_height*1e6:.0f} μm")
            print(f"  空气盒高度: {airbox_height*1e6:.0f} μm")
            print(f"  边距: {margin*1e6:.0f} μm")
        
        # 步骤1: 提取金属表面
        if verbose:
            print("\n步骤1: 提取金属图案到3D...")
        
        extruded_shapes = []
        for i, surf_id in enumerate(self.geometry.metal_surfaces):
            try:
                result = gmsh.model.occ.extrude([(2, surf_id)], 0, 0, metal_height)
                extruded_shapes.extend(result)
                if verbose:
                    print(f"  ✓ 提取表面 {i+1}/{len(self.geometry.metal_surfaces)}")
            except Exception as e:
                if verbose:
                    print(f"  ✗ 提取表面 {surf_id} 失败: {e}")
        
        gmsh.model.occ.synchronize()
        
        # 步骤2: 创建基板和空气盒
        if verbose:
            print("\n步骤2: 创建基板和空气盒...")
        
        # 空气盒 (z: -substrate_height 到 airbox_height - substrate_height)
        airbox = gmsh.model.occ.addBox(
            substrate_x_start, substrate_y_start, -substrate_height,
            substrate_length, substrate_width, airbox_height
        )
        if verbose:
            print(f"  ✓ 空气盒 (tag={airbox})")
        
        # 基板 (z: -substrate_height 到 0)
        substrate = gmsh.model.occ.addBox(
            substrate_x_start, substrate_y_start, -substrate_height,
            substrate_length, substrate_width, substrate_height
        )
        if verbose:
            print(f"  ✓ 基板 (tag={substrate})")
        
        gmsh.model.occ.synchronize()
        
        # 步骤3: 获取空气盒边界
        if verbose:
            print("\n步骤3: 识别空气盒边界...")
        
        success, domain_boundary_list = gmsh.model.occ.getSurfaceLoops(airbox)
        domain_boundary = []
        if success and len(domain_boundary_list) > 0:
            domain_boundary = list(domain_boundary_list[0])
            if verbose:
                print(f"  ✓ 找到 {len(domain_boundary)} 个边界表面")
        
        # 步骤4: 创建z=0切割平面（使用更大的容差）
        if verbose:
            print("\n步骤4: 创建z=0切割平面...")
        
        # 使用更大的容差以避免几何交叉问题
        eps = 1e-4  # 从1e-6增加到1e-4
        plane = gmsh.model.occ.addRectangle(
            substrate_x_start - eps,
            substrate_y_start - eps,
            0,
            substrate_length + 2.0 * eps,
            substrate_width + 2.0 * eps
        )
        if verbose:
            print(f"  ✓ 平面 (tag={plane})")
        
        gmsh.model.occ.synchronize()
        
        # 步骤5: Intersect操作（提取金属截面）
        if verbose:
            print("\n步骤5: 提取金属截面 (Intersect)...")
        
        extruded_volumes = [(dim, tag) for dim, tag in extruded_shapes if dim == 3]
        sections = []
        
        if extruded_volumes:
            try:
                sections, sections_map = gmsh.model.occ.intersect(
                    extruded_volumes,
                    [(2, plane)]
                )
                if verbose:
                    print(f"  ✓ 生成 {len(sections)} 个截面")
            except Exception as e:
                if verbose:
                    print(f"  ✗ Intersect失败: {e}")
                # 如果Intersect失败，使用替代方法获取金属下表面
                if verbose:
                    print("  尝试替代方法获取金属表面...")
                sections = self._get_metal_bottom_faces(extruded_volumes)
        
        gmsh.model.occ.synchronize()
        
        # 步骤6: 添加几何清理
        if verbose:
            print("\n步骤6: 执行几何清理...")
        gmsh.model.occ.removeAllDuplicates()
        gmsh.model.occ.synchronize()
        
        # 步骤7: Fragment操作（嵌入所有实体）
        if verbose:
            print("\n步骤7: 嵌入所有实体 (Fragment)...")
        
        all_entities = [
            entity for entity in gmsh.model.occ.getEntities()
            if entity[0] == 2 or entity[0] == 3
        ]
        
        try:
            result_entities, geom_map = gmsh.model.occ.fragment(all_entities, [])
            if verbose:
                print(f"  ✓ Fragment完成 ({len(all_entities)} → {len(result_entities)} 实体)")
        except Exception as e:
            if verbose:
                print(f"  ✗ Fragment失败: {e}")
            # 尝试更简单的Fragment方法
            try:
                gmsh.model.occ.fragment([], all_entities)
                gmsh.model.occ.synchronize()
                if verbose:
                    print("  ✓ 使用替代Fragment方法成功")
                geom_map = []
            except Exception as e2:
                if verbose:
                    print(f"  ✗ 替代Fragment方法失败: {e2}")
                geom_map = []
        
        gmsh.model.occ.synchronize()
        
        # 步骤8: 识别物理组
        if verbose:
            print("\n步骤8: 识别物理组...")
        
        if geom_map:
            # 使用映射识别
            try:
                substrate_index = next(i for i, x in enumerate(all_entities) if x == (3, substrate))
                self.substrate_domain = [item[1] for item in geom_map[substrate_index]]
                if verbose:
                    print(f"  ✓ 基板: {len(self.substrate_domain)} 个体积")
            except (StopIteration, IndexError) as e:
                if verbose:
                    print(f"  ✗ 识别基板失败: {e}")
            
            try:
                airbox_index = next(i for i, x in enumerate(all_entities) if x == (3, airbox))
                self.air_domain = [item[1] for item in geom_map[airbox_index]]
                # 移除基板部分
                self.air_domain = [x for x in self.air_domain if x not in self.substrate_domain]
                if verbose:
                    print(f"  ✓ 空气: {len(self.air_domain)} 个体积")
            except (StopIteration, IndexError) as e:
                if verbose:
                    print(f"  ✗ 识别空气失败: {e}")
            
            # 识别金属截面
            if sections:
                self.metal_surfaces_3d = []
                for i, sec in enumerate(sections):
                    try:
                        sec_index = next(j for j, x in enumerate(all_entities) if x == sec)
                        metal_surf = [item[1] for item in geom_map[sec_index]]
                        self.metal_surfaces_3d.extend(metal_surf)
                    except (StopIteration, IndexError):
                        pass
                if verbose:
                    print(f"  ✓ 金属表面: {len(self.metal_surfaces_3d)} 个")
            
            # 识别边界表面
            if domain_boundary:
                self.airbox_boundary = []
                for surf_tag in domain_boundary:
                    try:
                        surf_index = next(i for i, x in enumerate(all_entities) if x == (2, surf_tag))
                        boundary_surfs = [item[1] for item in geom_map[surf_index]]
                        self.airbox_boundary.extend(boundary_surfs)
                    except (StopIteration, IndexError):
                        pass
                if verbose:
                    print(f"  ✓ 边界: {len(self.airbox_boundary)} 个表面")
        else:
            # 备用方法：通过质心位置识别
            if verbose:
                print("  使用备用方法（质心位置）...")
            self._identify_by_centroid(substrate_height)
        
        # 步骤9: 添加物理组
        if verbose:
            print("\n步骤9: 添加物理组...")
        
        if self.substrate_domain:
            gmsh.model.addPhysicalGroup(3, self.substrate_domain, -1, "substrate")
            if verbose:
                print(f"  ✓ 'substrate': {len(self.substrate_domain)} 个体积")
        
        if self.air_domain:
            gmsh.model.addPhysicalGroup(3, self.air_domain, -1, "air")
            if verbose:
                print(f"  ✓ 'air': {len(self.air_domain)} 个体积")
        
        if self.metal_surfaces_3d:
            gmsh.model.addPhysicalGroup(2, self.metal_surfaces_3d, -1, "metal_surfaces")
            if verbose:
                print(f"  ✓ 'metal_surfaces': {len(self.metal_surfaces_3d)} 个表面")
        
        if self.airbox_boundary:
            gmsh.model.addPhysicalGroup(2, self.airbox_boundary, -1, "airbox_boundary")
            if verbose:
                print(f"  ✓ 'airbox_boundary': {len(self.airbox_boundary)} 个表面")
        
        if verbose:
            print("\n" + "="*70)
            print("3D结构创建完成!")
            print("="*70)
    
    def _get_metal_bottom_faces(self, extruded_volumes):
        """替代方法：获取金属下表面"""
        bottom_faces = []
        for vol in extruded_volumes:
            dim, tag = vol
            if dim != 3:
                continue
                
            # 获取体积的边界（所有面）
            boundary = gmsh.model.getBoundary([vol])
            for b in boundary:
                # 检查面的中心点z坐标
                try:
                    com = gmsh.model.occ.getCenterOfMass(b[0], b[1])
                    if abs(com[2]) < 1e-6:  # z≈0的面
                        bottom_faces.append((b[0], b[1]))
                except:
                    continue
        
        return bottom_faces
    
    def _identify_by_centroid(self, substrate_height):
        """通过质心位置识别实体"""
        all_volumes = [e[1] for e in gmsh.model.occ.getEntities(3)]
        
        self.substrate_domain = []
        self.air_domain = []
        
        for vol in all_volumes:
            try:
                com = gmsh.model.occ.getCenterOfMass(3, vol)
                z = com[2]
                
                if z < -substrate_height * 0.5:
                    self.substrate_domain.append(vol)
                else:
                    self.air_domain.append(vol)
            except:
                self.air_domain.append(vol)
    
    def generate(self,
                 base_mesh_size=10e-6,
                 metal_mesh_size=None,
                 use_distance_field=True,
                 algorithm_3d='delaunay',
                 optimize=True,
                 verbose=True):
        """
        生成3D网格
        
        参数:
            base_mesh_size: 基础网格尺寸 (m)
            metal_mesh_size: 金属区域网格尺寸 (如果为None，使用base_mesh_size的一半)
            use_distance_field: 是否使用距离场细化金属区域
            algorithm_3d: 3D网格算法 ('delaunay', 'frontal', 'mmg3d', 'hxt')
            optimize: 是否优化网格
            verbose: 是否显示详细信息
        """
        if verbose:
            print("\n" + "="*70)
            print("生成3D网格")
            print("="*70)
        
        if metal_mesh_size is None:
            metal_mesh_size = base_mesh_size * 0.5
        
        # 全局设置
        if verbose:
            print("\n配置网格参数...")
            print(f"  基础尺寸: {base_mesh_size*1e6:.1f} μm")
            print(f"  金属尺寸: {metal_mesh_size*1e6:.1f} μm")
        
        gmsh.option.setNumber("Mesh.MeshSizeMin", metal_mesh_size)
        gmsh.option.setNumber("Mesh.MeshSizeMax", base_mesh_size * 10)
        gmsh.option.setNumber("Mesh.MeshSizeFromPoints", 0)
        gmsh.option.setNumber("Mesh.MeshSizeFromCurvature", 0)
        gmsh.option.setNumber("Mesh.MeshSizeExtendFromBoundary", 0)
        
        # 设置距离场（如果启用）
        if use_distance_field and self.metal_surfaces_3d:
            if verbose:
                print("\n设置距离场...")
            
            gmsh.model.mesh.field.add("Distance", 1)
            gmsh.model.mesh.field.setNumbers(1, "SurfacesList", self.metal_surfaces_3d)
            gmsh.model.mesh.field.setNumber(1, "Sampling", 100)
            
            gmsh.model.mesh.field.add("Threshold", 2)
            gmsh.model.mesh.field.setNumber(2, "InField", 1)
            gmsh.model.mesh.field.setNumber(2, "SizeMin", metal_mesh_size)
            gmsh.model.mesh.field.setNumber(2, "SizeMax", base_mesh_size)
            gmsh.model.mesh.field.setNumber(2, "DistMin", 50e-6)
            gmsh.model.mesh.field.setNumber(2, "DistMax", 400e-6)
            
            gmsh.model.mesh.field.setAsBackgroundMesh(2)
            if verbose:
                print("  ✓ 距离场设置完成")
        
        # 设置算法
        algorithm_map = {
            'delaunay': 1,
            'frontal': 4,
            'mmg3d': 7,
            'hxt': 10,
            'rtree': 9  # 添加更稳健的算法
        }
        algo_num = algorithm_map.get(algorithm_3d, 1)
        
        gmsh.option.setNumber("Mesh.Algorithm", 6)      # 2D: Frontal-Delaunay
        gmsh.option.setNumber("Mesh.Algorithm3D", algo_num)
        
        if verbose:
            print(f"\n生成3D网格 (算法={algorithm_3d})...")

        try:
            gmsh.model.mesh.generate(3)
            gmsh.model.mesh.setOrder(1)
            if verbose:
                print("网格生成完成")
        except Exception as e:
            if verbose:
                print(f"网格生成失败: {e}")
                # 获取更详细的错误信息
                log = gmsh.logger.get()
                print("详细错误日志:")
                for msg in log:
                    if "error" in msg.lower():
                        print(f"  - {msg}")
            
            # 尝试生成表面网格诊断问题
            try:
                gmsh.model.mesh.generate(2)
                gmsh.write("debug_surface_mesh.msh")
                print("已保存表面网格用于调试: debug_surface_mesh.msh")
            except:
                pass
            
            return
        
        # 网格优化
        if optimize:
            if verbose:
                print("\n优化网格...")
            try:
                # 使用Netgen优化器
                gmsh.model.mesh.optimize("Netgen")
                if verbose:
                    print("  ✓ 优化完成")
            except Exception as e:
                if verbose:
                    print(f"  ⚠ 优化失败: {e}")
        
        # 网格平滑
        if verbose:
            print("\n平滑网格...")
        try:
            gmsh.model.mesh.setSmoothing(2, 3)  # 对所有面进行平滑
            if verbose:
                print("平滑完成")
        except Exception as e:
            if verbose:
                print(f"平滑失败: {e}")
        
        # 打印网格统计信息
        if verbose:
            self._print_statistics()

    def _print_statistics(self):
        """打印网格统计信息"""
        nodes = gmsh.model.mesh.getNodes()
        elements = gmsh.model.mesh.getElements()
        num_nodes = len(nodes[0])
        
        num_tets = 0
        for elem_type, elem_tags, _ in zip(elements[0], elements[1], elements[2]):
            if elem_type == 4:  # 四面体
                num_tets = len(elem_tags)
        
        print("\n" + "="*70)
        print("网格统计")
        print("="*70)
        print(f"  节点数: {num_nodes:,}")
        print(f"  四面体数: {num_tets:,}")
        print("="*70)
    
    def get_statistics(self):
        """获取网格统计信息"""
        nodes = gmsh.model.mesh.getNodes()
        elements = gmsh.model.mesh.getElements()
        num_nodes = len(nodes[0])
        
        num_tets = 0
        for elem_type, elem_tags, _ in zip(elements[0], elements[1], elements[2]):
            if elem_type == 4:
                num_tets = len(elem_tags)
        
        return {
            'num_nodes': num_nodes,
            'num_tetrahedra': num_tets
        }
    
    def save(self, filename="transmon_3d", format='msh', version=2.2, binary=False, verbose=True):
        """
        保存网格文件
        
        参数:
            filename: 文件名（不含扩展名）
            format: 文件格式 ('msh', 'vtk', 'stl')
            version: MSH文件版本 (2.2 或 4.1)
            binary: 是否使用二进制格式
            verbose: 是否显示详细信息
        """
        if format == 'msh':
            gmsh.option.setNumber("Mesh.MshFileVersion", version)
            gmsh.option.setNumber("Mesh.Binary", 1 if binary else 0)
            output_file = f"{filename}.msh"
        elif format == 'vtk':
            output_file = f"{filename}.vtk"
        elif format == 'stl':
            output_file = f"{filename}.stl"
        else:
            raise ValueError(f"Unsupported format: {format}")
        
        gmsh.write(output_file)
        
        if verbose:
            print(f"\n✓ 网格已保存: {output_file}")
    
    def visualize(self, block=True):
        """
        可视化网格
        
        参数:
            block: 是否阻塞（等待GUI关闭）
        """
        if '-nopopup' not in sys.argv:
            print("\n" + "="*70)
            print("打开Gmsh GUI...")
            print("="*70)
            gmsh.fltk.run()