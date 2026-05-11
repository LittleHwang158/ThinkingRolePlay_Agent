# workflows/graph_manager.py
from typing import Dict, List, Set
from datetime import datetime

class GraphManager:
    """图结构管理器"""
    
    def __init__(self, character_name: str):
        self.character_name = character_name
    
    def sync_update_knowledge_graph(self, state, triple: Dict) -> bool:
        """同步更新知识图谱状态（假设已经通过连接性检查）
        返回: True表示成功更新，False表示更新失败"""
        print(f"=== 同步更新知识图谱状态 ===")
        print(f"要同步的三元组: {triple}")
        
        try:
            # 添加节点
            for node_key in ['head', 'tail']:
                node_id = triple[node_key]
                if node_id not in state.nodes:
                    node_type = self.classify_node_type(node_id, triple.get('relation', ''))
                    state.nodes[node_id] = {
                        'id': node_id,
                        'type': node_type,
                        'created_at': datetime.now().isoformat(),
                    }
                    print(f"同步添加新节点: {node_id} (类型: {node_type})")
            
            # 添加边（避免重复）
            edge = {
                'head': triple['head'],
                'relation': triple['relation'],
                'tail': triple['tail'],
            }
            
            # 检查是否已存在相同的关系
            is_duplicate = any(
                e['head'] == edge['head'] and 
                e['relation'] == edge['relation'] and 
                e['tail'] == edge['tail']
                for e in state.edges
            )
            
            if not is_duplicate:
                state.edges.append(edge)
                print(f"同步添加新边: {edge['head']} --{edge['relation']}--> {edge['tail']}")
            else:
                print(f"跳过精确重复边: {edge['head']} --{edge['relation']}--> {edge['tail']}")
            
            print(f"同步更新完成 - 当前节点数: {len(state.nodes)}, 边数: {len(state.edges)}")
            return True
            
        except Exception as e:
            print(f"同步更新知识图谱时出错: {e}")
            return False

    # 其他方法保持不变...
    def build_graph_adjacency(self, state) -> Dict[str, List[str]]:
        """构建图的邻接表用于路径检查"""
        adjacency = {}
        
        # 初始化所有节点的邻接列表
        for node in state.nodes:
            adjacency[node] = []
        
        # 添加边到邻接表
        for edge in state.edges:
            if edge['head'] in adjacency:
                adjacency[edge['head']].append(edge['tail'])
            # 如果是无向图，也可以添加反向连接
            if edge['tail'] in adjacency:
                adjacency[edge['tail']].append(edge['head'])
        
        return adjacency

    def is_connected_to_main_character(self, triple: Dict, adjacency: Dict[str, List[str]]) -> bool:
        """检查三元组是否可以通过现有图连接到主角色"""
        head, tail = triple['head'], triple['tail']
        
        # 如果头实体或尾实体直接是主角色，直接连接
        if head == self.character_name or tail == self.character_name:
            return True
        
        # 检查头实体是否连接到主角色（通过现有边）
        if self.has_path_to_character(head, self.character_name, adjacency, set()):
            return True
        
        # 检查尾实体是否连接到主角色（通过现有边）
        if self.has_path_to_character(tail, self.character_name, adjacency, set()):
            return True
        
        return False

    def has_path_to_character(self, start: str, target: str, adjacency: Dict[str, List[str]], visited: set) -> bool:
        """使用DFS检查从start到target是否存在路径"""
        if start == target:
            return True
        
        if start in visited:
            return False
        
        visited.add(start)
        
        # 检查所有邻居
        if start in adjacency:
            for neighbor in adjacency[start]:
                if self.has_path_to_character(neighbor, target, adjacency, visited):
                    return True
        
        return False

    def update_adjacency(self, adjacency: Dict[str, List[str]], edge: Dict):
        """更新邻接表"""
        head, tail = edge['head'], edge['tail']
        
        # 确保头尾实体都在邻接表中
        if head not in adjacency:
            adjacency[head] = []
        if tail not in adjacency:
            adjacency[tail] = []
        
        # 添加边到邻接表（双向）
        if tail not in adjacency[head]:
            adjacency[head].append(tail)
        if head not in adjacency[tail]:
            adjacency[tail].append(head)

    def classify_node_type(self, node_id: str, relation: str) -> str:
        """简化节点类型分类"""
        node_lower = node_id.lower()
        relation_lower = relation.lower()
        
        # 主角色
        if node_lower == self.character_name.lower() or 'character' in node_lower:
            return 'Character'
        
        # 根据关系判断
        if any(word in relation_lower for word in ['is a', 'works as', 'has job']):
            return 'Occupation'
        elif any(word in relation_lower for word in ['lives in', 'located in', 'from']):
            return 'Location'
        elif any(word in relation_lower for word in ['has experience', 'experienced', 'was', 'background']):
            return 'Background'
        elif any(word in relation_lower for word in ['likes', 'hates', 'prefers', 'loves', 'enjoys']):
            return 'Hobby'
        elif any(word in relation_lower for word in ['feels']):
            return 'Emotion'
        elif any(word in relation_lower for word in ['has name']):
            return 'Name'
        elif any(word in relation_lower for word in ['has personality']):
            return 'Personality'
        elif any(word in relation_lower for word in ['is skilled in', 'can do']):
            return 'Skill'
        elif any(word in relation_lower for word in ['interested in']):
            return 'Interest'
        elif any(word in relation_lower for word in ['wants to', 'has goal']):
            return 'Goal'
        elif any(word in relation_lower for word in ['believes in', 'values']):
            return 'Value'
        else:
            return 'Attribute'