# core/memory_manager.py
import os
from typing import List, Dict, Any
from mem0 import Memory

class MemoryManager:
    """记忆管理器 - 使用mem0管理知识图谱"""
    
    def __init__(self, session_id: str):
        self.session_id = session_id
        
        # 配置mem0
        self.config = {
            "llm": {
                "provider": "deepseek",
                "model": "deepseek-chat",
                "temperature": 0.2,
                "max_tokens": 2000,
                "top_p": 1.0
            },
            "embedder": {
                "provider": "ollama",
                "model": "mxbai-embed-large"
            },
            "vector_store": {
                "provider": "qdrant",
                "config": {
                    "collection_name": f"roleplay_{session_id}",
                    "embedding_model_dims": 768,
                    "host": "localhost",
                    "port": 6333,
                }
            },
            "reset_vector_store": False
        }
        
        # 初始化记忆系统
        self.memory = Memory.from_config(self.config)
        
        print(f"MemoryManager 初始化完成 - 会话ID: {session_id}")
    
    def debug_memory_contents(self, limit: int = 10):
        """调试方法：显示内存中的内容"""
        print(f"\n--- Memory Contents (最多显示 {limit} 条) ---")
        try:
            all_memories = self.get_all_knowledge()
            memories_list = all_memories.get("results", []) if isinstance(all_memories, dict) else all_memories
            
            if not memories_list:
                print("内存为空")
                return
            
            print(f"总记忆数量: {len(memories_list)}")
            
            for i, memory in enumerate(memories_list[:limit]):
                print(f"\n记忆 #{i+1}:")
                if isinstance(memory, dict):
                    # 处理从mem0返回的记忆格式
                    if 'memory' in memory:
                        print(f"  内容: {memory['memory']}")
                    elif 'content' in memory:
                        print(f"  内容: {memory['content']}")
                    else:
                        print(f"  内容: {str(memory)[:200]}...")
                    
                    if 'metadata' in memory:
                        print(f"  元数据: {memory['metadata']}")
                    if 'score' in memory:
                        print(f"  相似度分数: {memory.get('score', 'N/A')}")
                else:
                    print(f"  内容: {str(memory)[:200]}...")
                    
        except Exception as e:
            print(f"调试内存内容时出错: {e}")
            import traceback
            traceback.print_exc()
    
    def search_and_show(self, query: str, limit: int = 5):
        """搜索并显示相关记忆"""
        print(f"\n--- 搜索记忆: '{query}' ---")
        try:
            results = self.retrieve_related_knowledge(query)
            if not results:
                print("未找到相关记忆")
                return
            
            print(f"找到 {len(results)} 条相关记忆:")
            for i, memory in enumerate(results[:limit]):
                memory_content = memory.get('memory', '')
                score = memory.get('score', 0.0)
                print(f"#{i+1}: {memory_content} (相似度: {score:.3f})")
                
        except Exception as e:
            print(f"搜索记忆时出错: {e}")

    def store_knowledge(self, triples: List[Dict]):
        """使用mem0存储知识"""
        if not triples:
            return
        
        # 将三元组转换为文本记忆
        memories = []
        for triple in triples:
            memory_text = f"{triple['head']} {triple['relation']} {triple['tail']}"
            memories.append({
                "role": "user",
                "content": f"{triple['head']} {triple['relation']} {triple['tail']}",
            })
        
        # 使用mem0存储记忆
        if memories:
            self.memory.add(memories, user_id=self.session_id, metadata={"type": "knowledge_graph"})
            print(f"存储了 {len(memories)} 条知识记忆")
    
    def retrieve_related_knowledge(self, query: str) -> List[Dict]:
        """使用mem0检索相关知识"""
        try:
            memories = self.memory.search(query=query, user_id=self.session_id)
            return memories.get("results", [])
        except Exception as e:
            print(f"检索记忆时出错: {e}")
            return []
    
    def get_all_knowledge(self) -> List[Dict]:
        """获取所有知识记忆"""
        try:
            all_memories = self.memory.get_all(user_id=self.session_id)
            return all_memories.get("results", [])
        except Exception as e:
            print(f"获取所有记忆时出错: {e}")
            return []

    def get_memory_stats(self) -> Dict[str, Any]:
        """获取记忆统计信息"""
        try:
            all_memories = self.get_all_knowledge()
            memories_list = all_memories.get("results", []) if isinstance(all_memories, dict) else all_memories
            
            # 按类型统计
            type_count = {}
            for memory in memories_list:
                mem_type = memory.get('metadata', {}).get('type', 'unknown')
                type_count[mem_type] = type_count.get(mem_type, 0) + 1
            
            return {
                "total_memories": len(memories_list),
                "memory_types": type_count,
                "session_id": self.session_id
            }
        except Exception as e:
            return {"error": str(e)}