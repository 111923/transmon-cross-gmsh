"""
2D mesh generation module
"""

import gmsh
import sys


class Mesh2DGenerator:
    """2D网格生成器"""
    
    def __init__(self, geometry):
        """
        初始化2D网格生成器
        
        参数:
            geometry: TransmonGeometry 对象
        """
        self.geometry = geometry
    
    def generate(self, mesh_size=1e-6, algorithm='frontal', optimize=True, verbose=True):
        """
        生成2D网格
        
        参数:
            mesh_size: 网格尺寸 (m)
            algorithm: 网格算法 ('auto', 'meshadapt', 'delaunay', 'frontal', 'bamg', 'delquad')
            optimize: 是否优化网格
            verbose: 是否显示详细信息
        """
        if verbose:
            print("设置网格参数...")
        
        # 设置网格尺寸
        gmsh.option.setNumber("Mesh.CharacteristicLengthMin", mesh_size * 0.5)
        gmsh.option.setNumber("Mesh.CharacteristicLengthMax", mesh_size * 5)
        
        # 设置算法
        algorithm_map = {
            'auto': 1,
            'meshadapt': 1,
            'delaunay': 5,
            'frontal': 6,
            'bamg': 7,
            'delquad': 8
        }
        algo_num = algorithm_map.get(algorithm, 6)
        gmsh.option.setNumber("Mesh.Algorithm", algo_num)
        
        if verbose:
            print(f"生成二维网格 (尺寸={mesh_size*1e6:.2f}μm, 算法={algorithm})...")
        
        gmsh.model.mesh.generate(2)
        
        # 优化网格
        if optimize:
            if verbose:
                print("优化网格...")
            gmsh.model.mesh.optimize("Netgen")
        
        if verbose:
            print("网格生成完成")
    
    def get_statistics(self):
        """获取网格统计信息"""
        nodes = gmsh.model.mesh.getNodes()
        elements = gmsh.model.mesh.getElements()
        num_nodes = len(nodes[0])
        num_elements = sum(len(e) // 3 for e in elements[2] if len(e) > 0)
        
        return {
            'num_nodes': num_nodes,
            'num_elements': num_elements
        }
    
    def save(self, filename="transmon_2d", format='msh', version=2.2, verbose=True):
        """
        保存网格文件
        
        参数:
            filename: 文件名（不含扩展名）
            format: 文件格式 ('msh', 'vtk', 'stl')
            version: MSH文件版本 (2.2 或 4.1)
            verbose: 是否显示详细信息
        """
        if format == 'msh':
            gmsh.option.setNumber("Mesh.MshFileVersion", version)
            gmsh.option.setNumber("Mesh.Binary", 0)
            output_file = f"{filename}.msh"
        elif format == 'vtk':
            output_file = f"{filename}.vtk"
        elif format == 'stl':
            output_file = f"{filename}.stl"
        else:
            raise ValueError(f"Unsupported format: {format}")
        
        gmsh.write(output_file)
        
        if verbose:
            stats = self.get_statistics()
            print(f"\n文件已保存: {output_file}")
            print(f"网格统计: {stats['num_nodes']} 节点, {stats['num_elements']} 三角形单元")
    
    def visualize(self, block=True):
        """
        可视化网格
        
        参数:
            block: 是否阻塞（等待GUI关闭）
        """
        if '-nopopup' not in sys.argv:
            print("打开Gmsh可视化界面...")
            print("关闭GUI窗口以继续...")
            gmsh.fltk.run()