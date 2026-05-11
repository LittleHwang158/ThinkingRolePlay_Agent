# agents/role_play_agent.py
import re
from typing import Dict, List, Any
from langchain.memory import ConversationBufferWindowMemory
from langgraph.graph import StateGraph, END
from datetime import datetime  # 添加这行导入
from langchain.schema import HumanMessage, SystemMessage  # 添加这行导入

from core.state_models import GraphState
from core.graph_state_manager import GraphStateManager
from core.memory_manager import MemoryManager
from workflows.knowledge_extractor import KnowledgeExtractor
from workflows.graph_manager import GraphManager
from workflows.response_generator import ResponseGenerator

class RolePlayAgent:
    """角色扮演代理 - 主类"""
    
    def __init__(self, role_prompt: str, session_id: str = "default"):
        self.session_id = session_id
        self.role_prompt = role_prompt
        
        # 从提示词中提取角色名
        self.character_name = self.extract_character_name(role_prompt)
        
        # 初始化各个管理器
        self.graph_state_manager = GraphStateManager(session_id)
        self.memory_manager = MemoryManager(session_id)
        self.knowledge_extractor = KnowledgeExtractor(self.character_name)
        self.graph_manager = GraphManager(self.character_name)
        self.response_generator = ResponseGenerator(self.character_name, role_prompt)
        
        # 初始化图状态和记忆
        self._initialize_graph_state()
        self._initialize_memory()
        
        # 构建工作流
        self.workflow = self.build_workflow()
        
        print(f"角色代理初始化完成 - 会话ID: {session_id}, 角色名: {self.character_name}")
    
    def extract_character_name(self, role_prompt: str) -> str:
        """从角色提示词中提取角色名"""
        # 尝试从提示词中提取名字
        name_patterns = [
            r'My name is ([A-Z][a-z]+)',  # "My name is Alice"
            r"I'm ([A-Z][a-z]+)",         # "I'm Bob"
            r"I am ([A-Z][a-z]+)",        # "I am Charlie"
            r"call me ([A-Z][a-z]+)",     # "You can call me David"
            r"name\'s ([A-Z][a-z]+)",     # "My name's Eve"
        ]
        
        for pattern in name_patterns:
            match = re.search(pattern, role_prompt, re.IGNORECASE)
            if match:
                name = match.group(1)
                print(f"从提示词中提取到角色名: {name}")
                return name
        
        # 如果没有找到明确的名字，使用默认名
        default_name = "Main Character"
        print(f"未在提示词中找到明确角色名，使用默认名: {default_name}")
        return default_name
    
    def _initialize_graph_state(self):
        """初始化图状态"""
        # 尝试加载现有的图状态
        saved_state = self.graph_state_manager.load_graph_state()
        
        if saved_state:
            # 使用保存的状态初始化
            self.graph_state = GraphState(
                nodes=saved_state.get('nodes', {}),
                edges=saved_state.get('edges', []),
                character_name=saved_state.get('character_name', self.character_name),
                role_prompt=saved_state.get('role_prompt', self.role_prompt),
                conversation_summary=saved_state.get('conversation_summary', ''),
                conversation_count=saved_state.get('conversation_count', 0)
            )
            print(f"已从存储加载图状态 - 节点: {len(self.graph_state.nodes)}, 边: {len(self.graph_state.edges)}")
        else:
            # 创建新的图状态
            self.graph_state = GraphState()
            self.graph_state.role_prompt = self.role_prompt
            self.graph_state.character_name = self.character_name
            
            # 从角色描述中初始化知识图谱
            self.initialize_knowledge_from_prompt(self.role_prompt)
            
            # 保存初始状态
            self.graph_state_manager.save_graph_state(self.graph_state)
    
    def _initialize_memory(self):
        """初始化记忆"""
        # 先尝试加载保存的对话历史
        saved_conversation_history = self.graph_state_manager.load_conversation_history()
        
        self.memory = ConversationBufferWindowMemory(
            k=10,
            return_messages=True,
            memory_key="conversation_history"
        )
        
        # 如果有保存的对话历史，加载到memory中
        if saved_conversation_history:
            print(f"加载了 {len(saved_conversation_history)} 条历史对话记录")
            # 清空初始记忆
            self.memory.clear()
            # 重新构建对话历史
            for i in range(0, len(saved_conversation_history), 2):
                if i + 1 < len(saved_conversation_history):
                    human_msg = saved_conversation_history[i]
                    ai_msg = saved_conversation_history[i + 1]
                    self.memory.save_context(
                        {"input": human_msg.content},
                        {"output": ai_msg.content}
                    )
    
    def initialize_knowledge_from_prompt(self, role_prompt: str):
        """从角色描述中初始化知识"""
        print("=== 从角色描述初始化知识 ===")
        print(f"角色描述: {role_prompt}")
        
        # 使用专门的角色描述提取函数
        initial_triples = self.knowledge_extractor.extract_triples_from_role_description(role_prompt)
        
        if initial_triples:
            print(f"从角色描述中提取的三元组数量: {len(initial_triples)}")
            
            # 构建图的邻接表用于连接性检查
            graph_adjacency = self.graph_manager.build_graph_adjacency(self.graph_state)
            
            # ⭐️ 关键修改：逐个三元组进行检查和存储
            stored_count = 0
            for triple in initial_triples:
                # 第一步：检查图连接性（在相似度检查之前）
                if not self.graph_manager.is_connected_to_main_character(triple, graph_adjacency):
                    print(f"跳过未连接到主角色的初始三元组: {triple}")
                    continue
                    
                # 第二步：相似度检查
                if self.knowledge_extractor.check_vector_similarity(self.memory_manager, triple, similarity_threshold=0.8):
                    print(f"跳过高度相似的初始三元组: {triple}")
                else:
                    # 存储单个三元组到记忆（包含连接性检查）
                    if self.store_single_triple_to_memory(triple):
                        stored_count += 1
                        print(f"已存储通过检查的初始三元组: {triple}")
            
            print(f"成功存储的初始三元组数量: {stored_count}")
            
            # 如果没有成功存储任何三元组，创建基础三元组
            if stored_count == 0:
                print("所有初始三元组都被跳过，使用基础信息")
                base_triples = [
                    {
                        "head": self.character_name,
                        "relation": "is a",
                        "tail": "RolePlay Character",
                    }
                ]
                # 存储基础三元组
                for triple in base_triples:
                    self.store_single_triple_to_memory(triple)
        else:
            print("未能从角色描述中提取到三元组，使用基础信息")
            # 如果提取失败，创建基础三元组
            base_triples = [
                {
                    "head": self.character_name,
                    "relation": "is a",
                    "tail": "RolePlay Character",
                }
            ]
            # 存储基础三元组
            for triple in base_triples:
                self.store_single_triple_to_memory(triple)
        
        print(f"知识初始化完成 - 节点数: {len(self.graph_state.nodes)}, 边数: {len(self.graph_state.edges)}")
    
    def build_workflow(self):
        """构建简化的LangGraph工作流"""
        workflow = StateGraph(GraphState)
        
        # 只保留两个节点
        workflow.add_node("generate_response", self.generate_response)
        workflow.add_node("update_knowledge", self.update_knowledge)
        
        # 简化边连接
        workflow.set_entry_point("generate_response")
        workflow.add_edge("generate_response", "update_knowledge")
        workflow.add_edge("update_knowledge", END)  # 直接结束
        
        return workflow.compile()
    
    def generate_response(self, state: GraphState):
        """生成角色回复（集成检索知识）"""
        # 更新对话计数
        state.conversation_count += 1
        
        # 第一步：在生成回复前先检索相关知识
        print(f"=== 在generate_response中检索相关知识 ===")
        print(f"当前问题: {state.current_question}")
        
        # 使用mem0检索相关记忆
        relevant_memories = self.memory_manager.retrieve_related_knowledge(state.current_question)
        state.retrieved_memories = relevant_memories
        
        print(f"检索到 {len(relevant_memories)} 条相关记忆")
        for i, memory in enumerate(relevant_memories[:3]):  # 只打印前3条
            memory_content = memory.get('memory', '')
            score = memory.get('score', 0.0)
            print(f"记忆 {i+1}: {memory_content} (相似度: {score:.3f})")
        
        # 第二步：构建系统提示词（不再包含检索到的知识）
        system_prompt = self.response_generator.build_system_prompt()
        
        # 第三步：构建消息历史
        messages = [SystemMessage(content=system_prompt)]
        
        # 添加对话历史
        memory_vars = self.memory.load_memory_variables({})
        if "conversation_history" in memory_vars:
            messages.extend(memory_vars["conversation_history"])
        
        # 第四步：构建增强的用户消息：上下文背景 + 检索到的知识 + 当前用户消息
        enhanced_user_message = self.response_generator.build_enhanced_user_message(state)
        
        # 每10轮对话进行一次总结
        if state.conversation_count % 10 == 0 and len(messages) > 3:
            print(f"=== 第 {state.conversation_count} 轮对话，进行总结 ===")
            
            # 构建对话文本用于总结
            conversation_text = self.response_generator.build_conversation_text_for_summary(memory_vars["conversation_history"])
            
            # 调用DeepSeek API进行总结
            summary = self.response_generator.call_deepseek_for_conversation_summary(conversation_text)
            
            if summary:
                # 清空记忆
                self.memory.clear()
                
                # 将总结和增强的用户消息合并
                combined_message = f"In the previous conversation, we discussed: {summary}\n\nNow, {enhanced_user_message}"
                
                # 更新当前问题为合并后的问题（用于状态跟踪）
                state.current_question = combined_message
                
                # 更新状态中的总结
                state.conversation_summary = summary
                
                # 重新构建消息列表，只包含系统提示和合并后的增强消息
                messages = [SystemMessage(content=system_prompt)]
                messages.append(HumanMessage(content=combined_message))
                
                print(f"对话总结完成，合并增强消息: {combined_message[:100]}...")
            else:
                # 如果总结失败，使用增强的用户消息
                messages.append(HumanMessage(content=enhanced_user_message))
        else:
            # 非总结轮次，使用增强的用户消息
            messages.append(HumanMessage(content=enhanced_user_message))
        
        # 第五步：调用模型生成回复
        response = self.response_generator.call_llama_api(messages)
        
        # 解析思考过程和回复
        reasoning, role_reply = self.response_generator.parse_response(response)
        
        state.current_response = role_reply
        state.current_reasoning = reasoning
        
        # 重要修改：将思考过程也保存到对话历史中
        # 创建包含思考过程的完整回复
        full_response_with_reasoning = f"<think>{reasoning}</think>\n\n{role_reply}"
        
        # 更新记忆 - 保存包含思考过程的完整回复
        self.memory.save_context(
            {"input": enhanced_user_message},  # 保存增强的用户消息
            {"output": full_response_with_reasoning}  # 保存完整回复，包含思考过程
        )
        
        return state
    
    # 在 agents/role_play_agent.py 中修改 update_knowledge 方法
    def update_knowledge(self, state: GraphState):
        """使用mem0更新知识 - 整合推理提取和AI提取"""
        try:
            print(f"=== 开始更新知识（整合提取策略）===")
            
            stored_count = 0

            # 使用DeepSeek API从当前对话内容中提取三元组
            current_conversation = self.response_generator.build_current_conversation_text(state)
            if current_conversation:
                deepseek_triples = self.knowledge_extractor.call_deepseek_for_triples(current_conversation)
                print(f"从DeepSeek提取中获取的三元组数量: {len(deepseek_triples)}")
                
                # ⭐️ 关键修改：简化检查流程，连接性检查在存储方法内部进行
                for triple in deepseek_triples:
                    # 第一步：相似度检查
                    if self.knowledge_extractor.check_vector_similarity(self.memory_manager, triple, similarity_threshold=0.8):
                        print(f"跳过高度相似的三元组: {triple}")
                        continue
                    
                    # 第二步：存储（内部会进行连接性检查）
                    if self.store_single_triple_to_memory(triple):
                        stored_count += 1
                        print(f"已存储通过检查的三元组: {triple}")
                    else:
                        print(f"存储失败的三元组: {triple}")
                
                print(f"成功存储的三元组数量: {stored_count}")
            else:
                print("没有可用的对话内容用于知识提取")
            
            # ⭐️ 关键修复：确保状态同步 - 更新传入的state参数
            state.nodes = self.graph_state.nodes.copy()
            state.edges = self.graph_state.edges.copy()
            
            print(f"知识更新完成 - 总节点数: {len(state.nodes)}, 总边数: {len(state.edges)}")
            
        except Exception as e:
            print(f"更新知识时出错: {e}")
            import traceback
            traceback.print_exc()
        
        return state

    # 在 agents/role_play_agent.py 中修改 store_single_triple_to_memory 方法
    def store_single_triple_to_memory(self, triple: Dict) -> bool:
        """将单个三元组存储到mem0，并同步更新知识图谱状态
        返回: True表示成功存储，False表示存储失败"""
        try:
            # ⭐️ 关键修改：在存储前先检查图连接性，使用现有函数
            graph_adjacency = self.graph_manager.build_graph_adjacency(self.graph_state)
            if not self.graph_manager.is_connected_to_main_character(triple, graph_adjacency):
                print(f"三元组无法连接到主角色，跳过存储: {triple}")
                return False
            
            memory_text = f"{triple['head']} {triple['relation']} {triple['tail']}"
            
            memory_data = [{
                "role": "user",
                "content": memory_text,
            }]
            
            # 使用mem0存储
            self.memory_manager.memory.add(
                memory_data, 
                user_id=self.session_id, 
                metadata={"type": "knowledge_graph"}
            )
            
            print(f"已存储三元组到向量记忆: {memory_text}")
            
            # ⭐️ 关键修复：同步更新知识图谱状态 - 使用主代理的 graph_state
            success = self.graph_manager.sync_update_knowledge_graph(self.graph_state, triple)
            
            if success:
                print(f"成功更新知识图谱状态: {triple}")
                # 立即验证状态
                print(f"验证 - 当前节点数: {len(self.graph_state.nodes)}, 边数: {len(self.graph_state.edges)}")
            else:
                print(f"更新知识图谱状态失败: {triple}")
            
            return success
            
        except Exception as e:
            print(f"存储单个三元组到记忆时出错: {e}")
            return False
    
    # 公共接口方法
    def process_message(self, user_input: str, debug: bool = True) -> Dict:
        """处理用户消息的主入口"""
        self.graph_state.current_question = user_input
        
        if debug:
            print(f"\n>>> 处理消息前Memory状态:")
            self.debug_memory(limit=5)
        
        try:
            # 执行工作流
            final_state_dict = self.workflow.invoke(self.graph_state.dict())
            self.graph_state = GraphState(**final_state_dict)
            
            # ⭐️ 关键修改：每次处理消息后保存图状态和对话历史
            self.save_current_graph_state()
            self.save_conversation_history()  # 新增：保存对话历史
            
            if debug:
                print(f"\n>>> 处理消息后Memory状态:")
                self.debug_memory(limit=5)
                print(f"\n>>> 新检索到的记忆:")
                for i, memory in enumerate(self.graph_state.retrieved_memories[:3]):
                    print(f"#{i+1}: {memory.get('memory', 'N/A')} (分数: {memory.get('score', 0):.3f})")
            
            # 返回结果
            result = {
                "reasoning": self.graph_state.current_reasoning,
                "role_reply": self.graph_state.current_response,
                "knowledge_retrieved": len(self.graph_state.retrieved_memories),
                "character_name": self.character_name,
                "graph_size": {
                    "nodes": len(self.graph_state.nodes),
                    "edges": len(self.graph_state.edges)
                }
            }
            
            return result
            
        except Exception as e:
            print(f"处理消息时出错: {e}")
            import traceback
            traceback.print_exc()
            return {"error": str(e)}
    
    def save_current_graph_state(self) -> bool:
        """保存当前图状态"""
        return self.graph_state_manager.save_graph_state(self.graph_state)

    def save_conversation_history(self) -> bool:
        """保存对话历史"""
        memory_vars = self.memory.load_memory_variables({})
        conversation_history = memory_vars.get("conversation_history", [])
        return self.graph_state_manager.save_conversation_history(conversation_history)

    def get_session_info(self) -> Dict:
        """获取会话信息，包括持久化状态"""
        return {
            "session_id": self.session_id,
            "character_name": self.character_name,
            "graph_state_exists": self.graph_state_manager.graph_state_exists(),
            "conversation_history_exists": self.graph_state_manager.conversation_history_exists(),
            "graph_stats": {
                "nodes": len(self.graph_state.nodes),
                "edges": len(self.graph_state.edges)
            },
            "conversation_stats": {
                "message_count": len(self.memory.load_memory_variables({}).get("conversation_history", []))
            },
            "role_prompt": self.role_prompt
        }

    def get_conversation_history_for_display(self) -> List[Dict]:
        """获取用于前端显示的对话历史"""
        memory_vars = self.memory.load_memory_variables({})
        conversation_history = memory_vars.get("conversation_history", [])
        
        display_history = []
        for i in range(0, len(conversation_history), 2):
            if i + 1 < len(conversation_history):
                human_msg = conversation_history[i]
                ai_msg = conversation_history[i + 1]
                
                # 解析AI消息的思考过程和回复
                reasoning, role_reply = self.response_generator.parse_response(ai_msg.content)
                
                display_history.append({
                    "type": "user",
                    "content": human_msg.content,
                    "time": datetime.now().strftime("%H:%M:%S")
                })
                display_history.append({
                    "type": "agent", 
                    "content": ai_msg.content,
                    "reasoning": reasoning,
                    "role_reply": role_reply,
                    "time": datetime.now().strftime("%H:%M:%S")
                })
        
        return display_history

    def get_knowledge_graph(self) -> Dict:
        """获取当前知识图谱状态"""
        print(f"=== 获取知识图谱状态 ===")
        print(f"节点数: {len(self.graph_state.nodes)}")
        print(f"边数: {len(self.graph_state.edges)}")
        
        # 确保返回完整的知识图谱数据
        graph_data = {
            "nodes": self.graph_state.nodes,
            "edges": self.graph_state.edges,
            "character_name": self.character_name
        }

        return graph_data

    def debug_memory(self, limit: int = 10, search_query: str = None):
        """调试memory的入口方法"""
        print("\n" + "="*50)
        print("MEMORY DEBUG INFORMATION")
        print("="*50)
        
        # 显示所有记忆内容
        self.memory_manager.debug_memory_contents(limit=limit)
        
        # 如果提供了搜索查询，执行搜索
        if search_query:
            self.memory_manager.search_and_show(search_query, limit=limit)
        
        # 显示图状态统计
        graph_data = self.get_knowledge_graph()
        print(f"\n--- 知识图谱统计 ---")
        print(f"节点数: {len(graph_data['nodes'])}")
        print(f"边数: {len(graph_data['edges'])}")
        print(f"角色名: {graph_data['character_name']}")

    def clear_memory(self):
        """清空记忆和对话历史"""
        self.memory.clear()
        # 删除保存的对话历史文件
        self.graph_state_manager.delete_conversation_history()

    def get_memory_stats(self) -> Dict:
        """获取memory统计信息"""
        return self.memory_manager.get_memory_stats()