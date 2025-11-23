"""
회로 그래프 분석 엔진
Circuit Graph Analysis Engine

회로를 그래프로 변환하여 토폴로지 분석 수행
"""
from typing import Dict, List, Set, Tuple, Any
from collections import defaultdict, deque
import heapq


class CircuitGraph:
    """회로 그래프 표현"""
    
    def __init__(self):
        self.nodes = {}  # {part_name: part_data}
        self.edges = defaultdict(list)  # {part_name: [connected_parts]}
        self.nets = {}  # {net_name: [connected_parts]}
    
    def add_node(self, part_name: str, part_data: Dict):
        """노드(부품) 추가"""
        self.nodes[part_name] = part_data
    
    def add_edge(self, part1: str, part2: str, net_name: str = None):
        """엣지(연결) 추가"""
        if part1 != part2:  # 자기 자신과의 연결 제외
            self.edges[part1].append(part2)
            self.edges[part2].append(part1)
    
    def add_net(self, net_name: str, connected_parts: List[str]):
        """네트 추가"""
        self.nets[net_name] = connected_parts
        
        # 같은 네트에 연결된 부품들끼리 엣지 생성
        for i, part1 in enumerate(connected_parts):
            for part2 in connected_parts[i+1:]:
                self.add_edge(part1, part2, net_name)
    
    def get_neighbors(self, part_name: str) -> List[str]:
        """인접 노드 반환"""
        return self.edges.get(part_name, [])
    
    def node_count(self) -> int:
        """노드 개수"""
        return len(self.nodes)
    
    def edge_count(self) -> int:
        """엣지 개수 (무방향 그래프이므로 /2)"""
        return sum(len(neighbors) for neighbors in self.edges.values()) // 2


class CircuitGraphAnalyzer:
    """회로 그래프 분석기"""
    
    @staticmethod
    def build_graph_from_parsed_data(parsed_data: Dict[str, Any]) -> CircuitGraph:
        """
        파싱된 회로 데이터로부터 그래프 생성
        
        Args:
            parsed_data: eagle_parser 또는 kicad_parser의 결과
        
        Returns:
            CircuitGraph 객체
        """
        graph = CircuitGraph()
        
        # 노드 추가 (전원 심볼 제외)
        parts = parsed_data.get("parts", [])
        for part in parts:
            if part.get("type") != "power_symbol":
                part_name = part.get("name") or part.get("reference")
                if part_name:
                    graph.add_node(part_name, part)
        
        # 엣지 추가 (네트 기반)
        file_format = parsed_data.get("format", "eagle")
        
        if file_format == "eagle":
            # EAGLE 형식
            nets = parsed_data.get("nets", [])
            for net in nets:
                net_name = net.get("name", "")
                connections = net.get("connections", [])
                connected_parts = [conn.get("part") for conn in connections if conn.get("part")]
                
                # 전원 심볼 제외
                connected_parts = [p for p in connected_parts if not p.startswith("#")]
                
                if len(connected_parts) >= 2:
                    graph.add_net(net_name, connected_parts)
        
        elif file_format == "kicad":
            # KiCad 형식 - symbol_instances 기반 연결 추정
            # 같은 시트의 부품들을 연결된 것으로 간주
            parts_by_sheet = {}
            
            for part in parts:
                part_name = part.get("name") or part.get("reference")
                if not part_name:
                    continue
                
                # 전원 심볼 제외
                if part_name.startswith("#PWR") or part_name.startswith("#FLG"):
                    continue
                
                # path에서 시트 정보 추출
                path = part.get("path", "")
                # path 형식: "/시트UUID/부품UUID" 또는 "/부품UUID"
                sheet_path = "/".join(path.split("/")[:-1]) if "/" in path else "/"
                
                if sheet_path not in parts_by_sheet:
                    parts_by_sheet[sheet_path] = []
                parts_by_sheet[sheet_path].append(part_name)
            
            # 같은 시트의 부품들을 net으로 연결
            for sheet_path, sheet_parts in parts_by_sheet.items():
                if len(sheet_parts) >= 2:
                    net_name = f"sheet_{hash(sheet_path) % 10000}"
                    graph.add_net(net_name, sheet_parts)
        
        return graph
    
    @staticmethod
    def analyze_connectivity(graph: CircuitGraph) -> Dict[str, Any]:
        """
        연결성 분석 (Connected Components)
        
        Returns:
            {
                "is_fully_connected": bool,
                "component_count": int,
                "components": [[part1, part2, ...], ...],
                "isolated_parts": [...]
            }
        """
        visited = set()
        components = []
        
        def dfs(node: str, component: List[str]):
            """깊이 우선 탐색"""
            visited.add(node)
            component.append(node)
            
            for neighbor in graph.get_neighbors(node):
                if neighbor not in visited:
                    dfs(neighbor, component)
        
        # 모든 노드에 대해 DFS 수행
        for node in graph.nodes:
            if node not in visited:
                component = []
                dfs(node, component)
                components.append(component)
        
        # 고립된 부품 (연결이 0개인 부품)
        isolated_parts = [comp[0] for comp in components if len(comp) == 1]
        
        return {
            "is_fully_connected": len(components) == 1,
            "component_count": len(components),
            "components": components,
            "isolated_parts": isolated_parts,
            "largest_component_size": max(len(comp) for comp in components) if components else 0
        }
    
    @staticmethod
    def find_critical_path(graph: CircuitGraph, start_part: str = None) -> Dict[str, Any]:
        """
        크리티컬 패스 찾기 (최장 경로)
        
        Args:
            start_part: 시작 부품 (없으면 자동 선택)
        
        Returns:
            {
                "path": [part1, part2, ...],
                "length": int,
                "start": str,
                "end": str
            }
        """
        if not graph.nodes:
            return {"path": [], "length": 0, "start": None, "end": None}
        
        # 시작 노드 선택 (전원 관련 부품 우선)
        if start_part is None:
            power_parts = [p for p, data in graph.nodes.items() 
                          if data.get("type") in ["ic", "voltage_regulator"]]
            start_part = power_parts[0] if power_parts else list(graph.nodes.keys())[0]
        
        # BFS로 가장 먼 노드 찾기
        def bfs_farthest(start: str) -> Tuple[str, int]:
            visited = {start}
            queue = deque([(start, 0)])
            farthest = (start, 0)
            
            while queue:
                node, dist = queue.popleft()
                
                if dist > farthest[1]:
                    farthest = (node, dist)
                
                for neighbor in graph.get_neighbors(node):
                    if neighbor not in visited:
                        visited.add(neighbor)
                        queue.append((neighbor, dist + 1))
            
            return farthest
        
        # 1단계: 임의의 노드에서 가장 먼 노드 찾기
        far_node, _ = bfs_farthest(start_part)
        
        # 2단계: 그 노드에서 다시 가장 먼 노드 찾기 (최장 경로의 끝점)
        end_node, max_dist = bfs_farthest(far_node)
        
        # 3단계: 경로 재구성
        def reconstruct_path(start: str, end: str) -> List[str]:
            visited = {start: None}
            queue = deque([start])
            
            while queue:
                node = queue.popleft()
                
                if node == end:
                    # 경로 역추적
                    path = []
                    current = end
                    while current is not None:
                        path.append(current)
                        current = visited[current]
                    return list(reversed(path))
                
                for neighbor in graph.get_neighbors(node):
                    if neighbor not in visited:
                        visited[neighbor] = node
                        queue.append(neighbor)
            
            return []
        
        path = reconstruct_path(far_node, end_node)
        
        return {
            "path": path,
            "length": max_dist,
            "start": far_node,
            "end": end_node
        }
    
    @staticmethod
    def calculate_centrality(graph: CircuitGraph) -> Dict[str, Any]:
        """
        중심성 분석 (어떤 부품이 중요한가)
        
        Returns:
            {
                "degree_centrality": {part: score, ...},
                "most_central": [(part, score), ...],
                "hub_parts": [...]
            }
        """
        if not graph.nodes:
            return {
                "degree_centrality": {},
                "most_central": [],
                "hub_parts": []
            }
        
        # Degree Centrality (연결 개수)
        degree_centrality = {}
        for part in graph.nodes:
            degree = len(graph.get_neighbors(part))
            degree_centrality[part] = degree
        
        # 정규화 (0~1)
        max_degree = max(degree_centrality.values()) if degree_centrality else 1
        if max_degree > 0:
            degree_centrality = {
                part: degree / max_degree 
                for part, degree in degree_centrality.items()
            }
        
        # 상위 5개
        most_central = sorted(
            degree_centrality.items(), 
            key=lambda x: x[1], 
            reverse=True
        )[:5]
        
        # Hub 부품 (연결이 평균보다 2배 이상 많은 부품)
        avg_degree = sum(degree_centrality.values()) / len(degree_centrality)
        hub_parts = [
            part for part, score in degree_centrality.items() 
            if score > avg_degree * 2
        ]
        
        return {
            "degree_centrality": degree_centrality,
            "most_central": most_central,
            "hub_parts": hub_parts,
            "average_degree": round(avg_degree, 3)
        }
    
    @staticmethod
    def detect_cycles(graph: CircuitGraph) -> Dict[str, Any]:
        """
        사이클 탐지
        
        Returns:
            {
                "has_cycles": bool,
                "cycle_count": int,
                "cycles": [[part1, part2, ...], ...]
            }
        """
        visited = set()
        cycles = []
        
        def dfs_cycle(node: str, parent: str, path: List[str]):
            """사이클 탐지 DFS"""
            visited.add(node)
            path.append(node)
            
            for neighbor in graph.get_neighbors(node):
                if neighbor == parent:
                    continue
                
                if neighbor in path:
                    # 사이클 발견
                    cycle_start = path.index(neighbor)
                    cycle = path[cycle_start:] + [neighbor]
                    cycles.append(cycle)
                elif neighbor not in visited:
                    dfs_cycle(neighbor, node, path[:])
        
        for node in graph.nodes:
            if node not in visited:
                dfs_cycle(node, None, [])
        
        return {
            "has_cycles": len(cycles) > 0,
            "cycle_count": len(cycles),
            "cycles": cycles[:5]  # 최대 5개만
        }
    
    @staticmethod
    def calculate_network_metrics(graph: CircuitGraph) -> Dict[str, Any]:
        """
        네트워크 메트릭 계산
        
        Returns:
            {
                "density": float,
                "average_degree": float,
                "diameter": int,
                "clustering_coefficient": float
            }
        """
        n = graph.node_count()
        e = graph.edge_count()
        
        if n == 0:
            return {
                "density": 0,
                "average_degree": 0,
                "diameter": 0,
                "clustering_coefficient": 0
            }
        
        # 밀도 (Density)
        max_edges = n * (n - 1) / 2
        density = e / max_edges if max_edges > 0 else 0
        
        # 평균 차수 (Average Degree)
        total_degree = sum(len(graph.get_neighbors(node)) for node in graph.nodes)
        average_degree = total_degree / n if n > 0 else 0
        
        # 지름 (Diameter) - 가장 먼 두 노드 간 거리
        diameter = 0
        for node in list(graph.nodes.keys())[:min(10, n)]:  # 샘플링 (성능)
            visited = {node}
            queue = deque([(node, 0)])
            max_dist = 0
            
            while queue:
                current, dist = queue.popleft()
                max_dist = max(max_dist, dist)
                
                for neighbor in graph.get_neighbors(current):
                    if neighbor not in visited:
                        visited.add(neighbor)
                        queue.append((neighbor, dist + 1))
            
            diameter = max(diameter, max_dist)
        
        # 군집 계수 (Clustering Coefficient) 간소화
        clustering_coefficient = 0
        if n > 2:
            # 샘플링으로 계산
            sample_nodes = list(graph.nodes.keys())[:min(20, n)]
            local_clustering = []
            
            for node in sample_nodes:
                neighbors = graph.get_neighbors(node)
                if len(neighbors) < 2:
                    continue
                
                # 이웃끼리 연결된 개수
                connected = 0
                for i, n1 in enumerate(neighbors):
                    for n2 in neighbors[i+1:]:
                        if n2 in graph.get_neighbors(n1):
                            connected += 1
                
                max_possible = len(neighbors) * (len(neighbors) - 1) / 2
                if max_possible > 0:
                    local_clustering.append(connected / max_possible)
            
            clustering_coefficient = sum(local_clustering) / len(local_clustering) if local_clustering else 0
        
        return {
            "density": round(density, 4),
            "average_degree": round(average_degree, 2),
            "diameter": diameter,
            "clustering_coefficient": round(clustering_coefficient, 4)
        }


def analyze_circuit_graph(parsed_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    회로 그래프 종합 분석
    
    Args:
        parsed_data: 파싱된 회로 데이터
    
    Returns:
        {
            "success": bool,
            "graph_stats": {...},
            "connectivity": {...},
            "critical_path": {...},
            "centrality": {...},
            "cycles": {...},
            "network_metrics": {...}
        }
    """
    try:
        # 그래프 생성
        graph = CircuitGraphAnalyzer.build_graph_from_parsed_data(parsed_data)
        
        if graph.node_count() == 0:
            return {
                "success": False,
                "error": "그래프를 생성할 수 없습니다 (노드 없음)"
            }
        
        # 각종 분석 수행
        connectivity = CircuitGraphAnalyzer.analyze_connectivity(graph)
        critical_path = CircuitGraphAnalyzer.find_critical_path(graph)
        centrality = CircuitGraphAnalyzer.calculate_centrality(graph)
        cycles = CircuitGraphAnalyzer.detect_cycles(graph)
        network_metrics = CircuitGraphAnalyzer.calculate_network_metrics(graph)
        
        return {
            "success": True,
            "graph_stats": {
                "node_count": graph.node_count(),
                "edge_count": graph.edge_count(),
                "net_count": len(graph.nets)
            },
            "connectivity": connectivity,
            "critical_path": critical_path,
            "centrality": centrality,
            "cycles": cycles,
            "network_metrics": network_metrics
        }
    
    except Exception as e:
        return {
            "success": False,
            "error": f"그래프 분석 중 오류: {str(e)}"
        }