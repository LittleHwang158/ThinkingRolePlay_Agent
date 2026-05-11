# app_langchain.py
from flask import Flask, request, jsonify, render_template
from flask_cors import CORS
from agents.role_play_agent import RolePlayAgent
from core.graph_state_manager import GraphStateManager  # 新增导入
import json
import requests
import os
import pickle
from datetime import datetime

app = Flask(__name__)
CORS(app)

# 存储不同会话的智能体实例
agents = {}

# 角色历史存储文件
CHARACTER_HISTORY_FILE = "character_history.json"

def load_character_history():
    """加载角色历史"""
    try:
        if os.path.exists(CHARACTER_HISTORY_FILE):
            with open(CHARACTER_HISTORY_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
    except Exception as e:
        print(f"加载角色历史时出错: {e}")
    return {"characters": []}

def save_character_history(history):
    """保存角色历史"""
    try:
        with open(CHARACTER_HISTORY_FILE, 'w', encoding='utf-8') as f:
            json.dump(history, f, ensure_ascii=False, indent=2)
        return True
    except Exception as e:
        print(f"保存角色历史时出错: {e}")
        return False

def add_to_character_history(session_id, role_prompt, character_name):
    """添加角色到历史"""
    history = load_character_history()
    
    # 检查是否已存在
    existing_index = -1
    for i, char in enumerate(history["characters"]):
        if char["session_id"] == session_id:
            existing_index = i
            break
    
    character_data = {
        "session_id": session_id,
        "role_prompt": role_prompt,
        "character_name": character_name,
        "created_at": datetime.now().isoformat(),
        "updated_at": datetime.now().isoformat()
    }
    
    if existing_index >= 0:
        # 更新现有角色
        history["characters"][existing_index] = character_data
    else:
        # 添加新角色
        history["characters"].append(character_data)
    
    # 按更新时间排序（最新的在前面）
    history["characters"].sort(key=lambda x: x["updated_at"], reverse=True)
    
    # 限制历史数量（最多保存20个角色）
    if len(history["characters"]) > 20:
        history["characters"] = history["characters"][:20]
    
    return save_character_history(history)

def remove_from_character_history(session_id):
    """从历史中移除角色"""
    history = load_character_history()
    history["characters"] = [char for char in history["characters"] if char["session_id"] != session_id]
    return save_character_history(history)

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/create_agent', methods=['POST'])
def create_agent():
    try:
        data = request.json
        role_prompt = data.get('role_prompt', '')
        session_id = data.get('session_id', 'default')
        
        if not role_prompt:
            return jsonify({"error": "Role description cannot be empty"}), 400
        
        print(f"创建角色 - 会话ID: {session_id}, 角色描述长度: {len(role_prompt)}")
        
        # 创建新的智能体实例
        agents[session_id] = RolePlayAgent(role_prompt, session_id)
        
        # 获取初始化的知识图谱数据
        graph_data = agents[session_id].get_knowledge_graph()
        print(f"创建角色后知识图谱状态 - 节点: {len(graph_data.get('nodes', {}))}, 边: {len(graph_data.get('edges', []))}")
        
        # 格式化知识图谱数据用于前端显示
        formatted_graph = format_knowledge_graph(graph_data)
        
        # 添加到角色历史
        character_name = graph_data.get("character_name", "Main Character")
        add_to_character_history(session_id, role_prompt, character_name)
        
        return jsonify({
            "message": "Role-playing agent created successfully",
            "session_id": session_id,
            "role_prompt": role_prompt,
            "character_name": character_name,
            "initial_graph": {
                "nodes_count": len(formatted_graph.get('nodes', [])),
                "edges_count": len(formatted_graph.get('edges', []))
            }
        })
        
    except Exception as e:
        print(f"创建角色时出错: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({"error": f"Failed to create agent: {str(e)}"}), 500

@app.route('/api/character_history', methods=['GET'])
def get_character_history():
    """获取角色历史"""
    try:
        history = load_character_history()
        return jsonify(history)
    except Exception as e:
        print(f"获取角色历史时出错: {e}")
        return jsonify({"error": f"Failed to load character history: {str(e)}"}), 500

@app.route('/api/load_character', methods=['GET'])
def load_character():
    """加载特定角色"""
    try:
        session_id = request.args.get('session_id', 'default')
        
        # 检查角色是否存在
        history = load_character_history()
        character_data = None
        
        for char in history["characters"]:
            if char["session_id"] == session_id:
                character_data = char
                break
        
        if not character_data:
            return jsonify({"error": "Character not found in history"}), 404
        
        # 检查agent是否已存在，如果不存在则创建
        if session_id not in agents:
            agents[session_id] = RolePlayAgent(
                character_data["role_prompt"], 
                session_id
            )
        
        return jsonify({
            "session_id": session_id,
            "role_prompt": character_data["role_prompt"],
            "character_name": character_data["character_name"]
        })
        
    except Exception as e:
        print(f"加载角色时出错: {e}")
        return jsonify({"error": f"Failed to load character: {str(e)}"}), 500

@app.route('/api/delete_character', methods=['DELETE'])
def delete_character():
    """删除角色"""
    try:
        session_id = request.args.get('session_id', 'default')
        
        # 从内存中移除agent
        if session_id in agents:
            # 清空对话历史
            agents[session_id].clear_memory()
            del agents[session_id]
        
        # 从历史中移除
        success = remove_from_character_history(session_id)
        
        if success:
            return jsonify({"message": "Character deleted successfully"})
        else:
            return jsonify({"error": "Failed to delete character from history"}), 500
            
    except Exception as e:
        print(f"删除角色时出错: {e}")
        return jsonify({"error": f"Failed to delete character: {str(e)}"}), 500

@app.route('/api/conversation_history', methods=['GET'])
def get_conversation_history():
    """获取对话历史"""
    try:
        session_id = request.args.get('session_id', 'default')
        
        if session_id not in agents:
            return jsonify({"error": "Agent does not exist"}), 400
        
        agent = agents[session_id]
        conversation_history = agent.get_conversation_history_for_display()
        
        return jsonify({
            "session_id": session_id,
            "conversation_history": conversation_history
        })
        
    except Exception as e:
        print(f"获取对话历史时出错: {e}")
        return jsonify({"error": f"Failed to load conversation history: {str(e)}"}), 500

@app.route('/api/chat', methods=['POST'])
def chat():
    data = request.json
    user_input = data.get('message', '')
    session_id = data.get('session_id', 'default')
    
    if not user_input:
        return jsonify({"error": "Message cannot be empty"}), 400
    
    if session_id not in agents:
        return jsonify({"error": "Please create a role-playing agent first"}), 400
    
    # 获取智能体实例并处理消息
    agent = agents[session_id]
    response = agent.process_message(user_input)
    
    return jsonify(response)

@app.route('/api/knowledge_graph', methods=['GET'])
def get_knowledge_graph():
    """获取知识图谱数据"""
    session_id = request.args.get('session_id', 'default')
    
    if session_id not in agents:
        return jsonify({"error": "Agent does not exist"}), 400
    
    agent = agents[session_id]
    graph_data = agent.get_knowledge_graph()
    
    # 转换为前端需要的格式
    formatted_data = format_knowledge_graph(graph_data)
    
    return jsonify(formatted_data)

def format_knowledge_graph(graph_data):
    """格式化知识图谱数据为前端可视化格式"""
    print(f"=== 格式化知识图谱数据 ===")
    print(f"原始数据 - 节点: {graph_data.get('nodes', {})}, 边: {graph_data.get('edges', [])}")
    
    nodes = []
    edges = []
    
    # 处理节点
    nodes_dict = graph_data.get('nodes', {})
    print(f"节点字典类型: {type(nodes_dict)}, 长度: {len(nodes_dict)}")
    
    for node_id, node_info in nodes_dict.items():
        print(f"处理节点: {node_id} -> {node_info}")
        node_type = node_info.get('type', 'Attribute')
        nodes.append({
            'id': node_id,
            'label': node_id,
            'type': node_type,
            'color': get_node_color(node_type),
            'shape': 'dot',
            'size': 20,
            'font': {'size': 12, 'face': 'Tahoma'}
        })
    
    # 处理边
    edges_list = graph_data.get('edges', [])
    print(f"边列表类型: {type(edges_list)}, 长度: {len(edges_list)}")
    
    for i, edge in enumerate(edges_list):
        print(f"处理边 {i}: {edge}")
        if 'head' in edge and 'tail' in edge and 'relation' in edge:
            edges.append({
                'id': i,
                'from': edge['head'],
                'to': edge['tail'],
                'label': edge.get('relation', 'related_to'),
                'color': get_edge_color(edge.get('relation', '')),
                'arrows': 'to',
                'width': 2,
                'font': {'size': 10, 'align': 'middle'}
            })
    
    print(f"格式化后 - 节点: {len(nodes)}, 边: {len(edges)}")
    
    # 添加角色名信息
    result = {'nodes': nodes, 'edges': edges}
    if 'character_name' in graph_data:
        result['character_name'] = graph_data['character_name']
    
    return result

def get_node_color(node_type):
    """返回丰富的淡颜色，不区分节点类型"""
    # 使用一组丰富的淡颜色，随机分配
    light_colors = [
        '#A8E6CF', '#DCEDC1', '#FFD3B6', '#FFAAA5', '#FF8B94',
        '#D4A5A5', '#9C9C9C', '#96CEB4', '#FFEAA7', '#DDA0DD',
        '#B0E0E6', '#98D8C8', '#F7C8E0', '#DFFFD6', '#B5D5C5',
        '#BCC6CC', '#F0B7A4', '#F1E3D3', '#D9D2E9', '#A2D2FF',
        '#BDE0FE', '#FFAFCC', '#FFC8DD', '#CDB4DB', '#FFC8A2'
    ]
    
    # 基于节点ID的哈希值选择颜色，确保相同节点总是相同颜色
    import hashlib
    if node_type:
        hash_obj = hashlib.md5(node_type.encode())
        hash_num = int(hash_obj.hexdigest(), 16)
        color_index = hash_num % len(light_colors)
        return light_colors[color_index]
    
    return '#A8E6CF'  # 默认颜色

def get_edge_color(relation):
    """返回边的颜色，使用深色以在淡色背景上可见"""
    # 基于关系类型的深颜色
    dark_colors = [
        '#2E8B57', '#4682B4', '#B22222', '#D2691E', '#9932CC',
        '#20B2AA', '#DC143C', '#000080', '#8B4513', '#2F4F4F',
        '#8B0000', '#4B0082', '#006400', '#8B008B', '#556B2F'
    ]
    
    if relation:
        import hashlib
        hash_obj = hashlib.md5(relation.encode())
        hash_num = int(hash_obj.hexdigest(), 16)
        color_index = hash_num % len(dark_colors)
        return dark_colors[color_index]
    
    return '#2E8B57'  # 默认颜色

@app.route('/api/clear_history', methods=['POST'])
def clear_history():
    data = request.json
    session_id = data.get('session_id', 'default')
    
    if session_id in agents:
        agents[session_id].clear_memory()
        return jsonify({"message": "Conversation history cleared"})
    else:
        return jsonify({"error": "Agent does not exist"}), 400

@app.route('/api/health', methods=['GET'])
def health_check():
    try:
        response = requests.get("http://localhost:6006/docs", timeout=5)
        return jsonify({
            "status": "healthy",
            "llama_api": "running" if response.status_code == 200 else "unreachable"
        })
    except Exception as e:
        return jsonify({
            "status": "unhealthy",
            "llama_api": f"error: {str(e)}"
        }), 500

@app.route('/api/session_info', methods=['GET'])
def get_session_info():
    """获取会话信息，检查是否存在持久化的图状态"""
    session_id = request.args.get('session_id', 'default')
    
    if session_id in agents:
        # 如果agent已存在，返回其信息
        agent = agents[session_id]
        session_info = agent.get_session_info()
        return jsonify(session_info)
    else:
        # 检查是否存在持久化的图状态
        graph_state_manager = GraphStateManager(session_id)  # 使用新的导入
        exists = graph_state_manager.graph_state_exists()
        conversation_exists = graph_state_manager.conversation_history_exists()
        
        return jsonify({
            "session_id": session_id,
            "agent_exists": False,
            "graph_state_exists": exists,
            "conversation_history_exists": conversation_exists,
            "character_name": None
        })

@app.route('/api/restore_agent', methods=['POST'])
def restore_agent():
    """从持久化状态恢复agent"""
    try:
        data = request.json
        session_id = data.get('session_id', 'default')
        role_prompt = data.get('role_prompt', '')
        
        # 检查是否存在持久化状态
        graph_state_manager = GraphStateManager(session_id)  # 使用新的导入
        if not graph_state_manager.graph_state_exists():
            return jsonify({"error": "No saved state found for this session"}), 404
        
        # 如果提供了新的role_prompt，使用它；否则使用保存的
        saved_state = graph_state_manager.load_graph_state()
        actual_role_prompt = role_prompt if role_prompt else saved_state.get('role_prompt', '')
        
        if not actual_role_prompt:
            return jsonify({"error": "Role prompt is required to restore agent"}), 400
        
        # 创建agent（会自动加载保存的状态）
        agents[session_id] = RolePlayAgent(actual_role_prompt, session_id)
        
        # 获取知识图谱数据
        graph_data = agents[session_id].get_knowledge_graph()
        formatted_graph = format_knowledge_graph(graph_data)
        
        # 添加到角色历史
        character_name = graph_data.get("character_name", "Main Character")
        add_to_character_history(session_id, actual_role_prompt, character_name)
        
        return jsonify({
            "message": "Agent restored successfully from saved state",
            "session_id": session_id,
            "character_name": character_name,
            "initial_graph": {
                "nodes_count": len(formatted_graph.get('nodes', [])),
                "edges_count": len(formatted_graph.get('edges', []))
            }
        })
        
    except Exception as e:
        print(f"恢复agent时出错: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({"error": f"Failed to restore agent: {str(e)}"}), 500

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)