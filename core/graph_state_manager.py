# core/graph_state_manager.py
import os
import json
import pickle
from datetime import datetime
from typing import List, Tuple, Dict, Optional
from langchain.schema import BaseMessage, HumanMessage, AIMessage
import re

class GraphStateManager:
    """管理图状态的持久化存储"""
    
    def __init__(self, session_id: str, storage_dir: str = "graph_states"):
        self.session_id = session_id
        self.storage_dir = storage_dir
        os.makedirs(storage_dir, exist_ok=True)
        self.file_path = os.path.join(storage_dir, f"{session_id}_graph_state.pkl")
    
    def save_graph_state(self, graph_state) -> bool:
        """保存图状态到文件"""
        try:
            # 转换为可序列化的字典
            state_dict = {
                'nodes': graph_state.nodes,
                'edges': graph_state.edges,
                'character_name': graph_state.character_name,
                'role_prompt': graph_state.role_prompt,
                'conversation_summary': graph_state.conversation_summary,
                'conversation_count': graph_state.conversation_count,
                'saved_at': datetime.now().isoformat()
            }
            
            with open(self.file_path, 'wb') as f:
                pickle.dump(state_dict, f)
            
            print(f"图状态已保存到: {self.file_path}")
            return True
        except Exception as e:
            print(f"保存图状态时出错: {e}")
            return False
    
    def load_graph_state(self) -> Optional[dict]:
        """从文件加载图状态"""
        try:
            if not os.path.exists(self.file_path):
                print(f"图状态文件不存在: {self.file_path}")
                return None
            
            with open(self.file_path, 'rb') as f:
                state_dict = pickle.load(f)
            
            print(f"图状态已从 {self.file_path} 加载")
            return state_dict
        except Exception as e:
            print(f"加载图状态时出错: {e}")
            return None
    
    def delete_graph_state(self) -> bool:
        """删除图状态文件"""
        try:
            if os.path.exists(self.file_path):
                os.remove(self.file_path)
                print(f"图状态文件已删除: {self.file_path}")
                return True
            return False
        except Exception as e:
            print(f"删除图状态文件时出错: {e}")
            return False
    
    def graph_state_exists(self) -> bool:
        """检查图状态文件是否存在"""
        return os.path.exists(self.file_path)

    def save_conversation_history(self, conversation_history: List[BaseMessage]) -> bool:
        """保存对话历史到文件"""
        try:
            history_file = os.path.join(self.storage_dir, f"{self.session_id}_conversation.json")
            
            # 转换 LangChain Message 对象为可序列化格式
            serializable_history = []
            for msg in conversation_history:
                if isinstance(msg, HumanMessage):
                    serializable_history.append({
                        "type": "human", 
                        "content": msg.content,
                        "timestamp": datetime.now().isoformat()
                    })
                elif isinstance(msg, AIMessage):
                    # 解析思考过程和回复
                    reasoning, role_reply = self.parse_message_content(msg.content)
                    serializable_history.append({
                        "type": "ai", 
                        "content": msg.content,
                        "reasoning": reasoning,
                        "role_reply": role_reply,
                        "timestamp": datetime.now().isoformat()
                    })
            
            with open(history_file, 'w', encoding='utf-8') as f:
                json.dump(serializable_history, f, ensure_ascii=False, indent=2)
            
            print(f"对话历史已保存到: {history_file}")
            return True
        except Exception as e:
            print(f"保存对话历史时出错: {e}")
            return False

    def load_conversation_history(self) -> List[BaseMessage]:
        """从文件加载对话历史"""
        try:
            history_file = os.path.join(self.storage_dir, f"{self.session_id}_conversation.json")
            
            if not os.path.exists(history_file):
                print(f"对话历史文件不存在: {history_file}")
                return []
            
            with open(history_file, 'r', encoding='utf-8') as f:
                history_data = json.load(f)
            
            # 转换回 LangChain Message 对象
            conversation_history = []
            for msg_data in history_data:
                if msg_data["type"] == "human":
                    conversation_history.append(HumanMessage(content=msg_data["content"]))
                elif msg_data["type"] == "ai":
                    # 重建包含思考过程的完整消息
                    if "reasoning" in msg_data and "role_reply" in msg_data:
                        full_content = f"<think>{msg_data['reasoning']}</think>\n\n{msg_data['role_reply']}"
                    else:
                        full_content = msg_data["content"]
                    conversation_history.append(AIMessage(content=full_content))
            
            print(f"对话历史已从 {history_file} 加载，共 {len(conversation_history)} 条消息")
            return conversation_history
        except Exception as e:
            print(f"加载对话历史时出错: {e}")
            return []

    def parse_message_content(self, content: str) -> Tuple[str, str]:
        """解析消息内容，提取思考过程和角色回复"""
        reasoning = ""
        role_reply = ""
        
        # 使用与您数据集完全相同的解析逻辑
        think_pattern = r'<think>(.*?)</think>'
        think_match = re.search(think_pattern, content, re.DOTALL)
        
        if think_match:
            reasoning = think_match.group(1).strip()
            # 提取<think>标签之后的内容作为角色回复
            role_reply = content[think_match.end():].strip()
        else:
            # 如果没有<think>标签，将整个内容作为角色回复
            role_reply = content
            reasoning = "No reasoning process found"
        
        return reasoning, role_reply

    def conversation_history_exists(self) -> bool:
        """检查对话历史文件是否存在"""
        history_file = os.path.join(self.storage_dir, f"{self.session_id}_conversation.json")
        return os.path.exists(history_file)

    def delete_conversation_history(self) -> bool:
        """删除对话历史文件"""
        try:
            history_file = os.path.join(self.storage_dir, f"{self.session_id}_conversation.json")
            if os.path.exists(history_file):
                os.remove(history_file)
                print(f"对话历史文件已删除: {history_file}")
                return True
            return False
        except Exception as e:
            print(f"删除对话历史文件时出错: {e}")
            return False