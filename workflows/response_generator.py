# workflows/response_generator.py
import requests
import re
import os
from typing import List, Tuple, Dict
from langchain.schema import BaseMessage, HumanMessage, SystemMessage, AIMessage  # 添加这行导入

class ResponseGenerator:
    """回复生成器"""
    
    def __init__(self, character_name: str, role_prompt: str):
        self.character_name = character_name
        self.role_prompt = role_prompt
    
    def build_system_prompt(self) -> str:
        """构建系统提示词（不再包含检索到的知识）"""
        base_system_prompt = f"""You need to play a role and conduct user conversations based on their role information and characteristics. Your character's first person introduction is: {self.role_prompt}. Now please start substituting your character to play the role. Before answering, think carefully about the question and create a step-by-step chain of thoughts of instruction (question) and characteristics to ensure a logical and accurate response."""
        
        return base_system_prompt
    
    def build_enhanced_user_message(self, state) -> str:
        """构建增强的用户消息：上下文背景 + 检索到的知识 + 当前用户消息"""
        enhanced_message_parts = []
        
        # 1. 添加上下文背景（如果有对话总结）
        if state.conversation_summary:
            enhanced_message_parts.append(f"Context from previous conversation: {state.conversation_summary}")
        
        # 2. 添加检索到的三元组相关知识
        if state.retrieved_memories:
            knowledge_context = "Relevant background knowledge:"
            for i, memory in enumerate(state.retrieved_memories[:5]):  # 限制数量避免过长
                memory_content = memory.get('memory', '')
                knowledge_context += f"\n{i+1}. {memory_content}"
            enhanced_message_parts.append(knowledge_context)
        
        # 3. 添加当前用户消息
        enhanced_message_parts.append(f"Current question: {state.current_question}")
        
        # 组合所有部分
        enhanced_message = "\n\n".join(enhanced_message_parts)
        
        print("=== 增强的用户消息结构 ===")
        print(enhanced_message)
        print("=== 增强消息结束 ===")
        
        return enhanced_message

    def build_conversation_text_for_summary(self, conversation_history: List[BaseMessage]) -> str:
        """构建用于总结的对话文本"""
        conversation_lines = []
        
        for msg in conversation_history:
            if isinstance(msg, HumanMessage):
                conversation_lines.append(f"User: {msg.content}")
            elif isinstance(msg, AIMessage):
                # 移除思考标签，只保留角色回复
                clean_content = re.sub(r'<think>.*?</think>', '', msg.content, flags=re.DOTALL).strip()
                conversation_lines.append(f"Assistant: {clean_content}")
        
        return "\n".join(conversation_lines)

    def call_deepseek_for_conversation_summary(self, conversation_text: str) -> str:
        """调用DeepSeek API总结对话"""
        try:
            # DeepSeek API配置
            api_key = os.getenv("DEEPSEEK_API_KEY")
            if not api_key:
                print("警告: 未设置DEEPSEEK_API_KEY环境变量，跳过对话总结")
                return ""
            
            # 构建英文提示词
            system_prompt = f"""You are a dialogue summarization expert. Your task is to analyze the conversation history and extract only the most essential information for continuity.

Summary Rules:

Extract only explicitly stated facts and key decisions
Remove conversational fillers, repetitions, and social exchanges
Consolidate related information into single statements
Preserve all factual claims, user preferences, and action items
Omit speculative statements and unconfirmed information

Output Format:

Focus on information that maintains session continuity
Use concise, declarative statements
Group related concepts together
Include only verifiable content from the conversation

Constraints:

Remove verbosity, repetition, examples, speculative content, emotional language, meta-discussion, and any details not directly contributing to factual continuity.
Maintain chronological order of key events
Preserve all numerical data and specific details
Do not invent, infer, or guess missing information. If something is unclear or not stated, exclude it.
Do not add commentary, explanations, prefixes, or suffixes. Output only the summary text.

Generate the summary directly without any introductory text."""

            user_prompt = f"Please summarize the following conversation:\n\n{conversation_text}"
            
            # 调用DeepSeek API
            headers = {
                "Content-Type": "application/json",
                "Authorization": f"Bearer {api_key}"
            }
            
            payload = {
                "model": "deepseek-chat",
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                "temperature": 0.1,
                "max_tokens": 300
            }
            
            response = requests.post(
                "https://api.deepseek.com/chat/completions",
                headers=headers,
                json=payload,
                timeout=30
            )
            
            if response.status_code == 200:
                result = response.json()
                summary_text = result["choices"][0]["message"]["content"].strip()
                print(f"DeepSeek对话总结结果: {summary_text}")
                return summary_text
            else:
                print(f"DeepSeek API调用失败: {response.status_code} - {response.text}")
                return ""
                
        except Exception as e:
            print(f"调用DeepSeek API时出错: {e}")
            return ""

    def call_llama_api(self, messages: List[BaseMessage]) -> str:
        """调用LLaMA API"""
        # 转换消息格式
        api_messages = []
        for msg in messages:
            if isinstance(msg, SystemMessage):
                api_messages.append({"role": "system", "content": msg.content})
            elif isinstance(msg, HumanMessage):
                api_messages.append({"role": "user", "content": msg.content})
            elif isinstance(msg, AIMessage):
                api_messages.append({"role": "assistant", "content": msg.content})
        
        payload = {
            "model": "RolePlay",
            "messages": api_messages,
            "temperature": 0.7,
            "max_tokens": 16384,
            "stream": False
        }
        
        print("=== 发送给模型的系统提示词 ===")
        for msg in api_messages:
            if msg["role"] == "system":
                print(f"系统提示词: {msg['content'][:500]}...")
        
        try:
            response = requests.post(
                "http://localhost:6006/v1/chat/completions",
                json=payload,
                headers={"Content-Type": "application/json"},
                timeout=60
            )
            
            if response.status_code == 200:
                raw_response = response.json()["choices"][0]["message"]["content"]
                print("=== 模型原始输出 ===")
                print(raw_response)
                print("=== 原始输出结束 ===")
                return raw_response
            else:
                print(f"API call failed with status {response.status_code}: {response.text}")
                return f"Error: API call failed with status {response.status_code}"
        except Exception as e:
            print(f"API call exception: {e}")
            return f"Error: {str(e)}"

    def parse_response(self, full_response: str) -> Tuple[str, str]:
        """解析模型回复，提取推理过程和角色回复"""
        reasoning = ""
        role_reply = ""
        
        # 使用与您数据集完全相同的解析逻辑
        think_pattern = r'<think>(.*?)</think>'
        think_match = re.search(think_pattern, full_response, re.DOTALL)
        
        if think_match:
            reasoning = think_match.group(1).strip()
            # 提取<think>标签之后的内容作为角色回复
            role_reply = full_response[think_match.end():].strip()
        else:
            # 如果没有<think>标签，检查是否是包含思考过程的历史消息
            if "<think>" in full_response and "</think>" in full_response:
                # 从历史消息中重新解析
                think_match = re.search(think_pattern, full_response, re.DOTALL)
                if think_match:
                    reasoning = think_match.group(1).strip()
                    role_reply = full_response[think_match.end():].strip()
            elif "【Reasoning Process】" in full_response and "【Character Reply】" in full_response:
                parts = full_response.split("【Character Reply】")
                reasoning_part = parts[0].replace("【Reasoning Process】", "").strip()
                role_reply = parts[1].strip()
                reasoning = reasoning_part
            else:
                # 如果都不符合，将整个回复作为角色回复
                role_reply = full_response
                reasoning = "Model did not return reasoning process in specified format"
        
        # 清理角色回复中的多余换行
        role_reply = re.sub(r'\n\s*\n', '\n\n', role_reply).strip()
        
        return reasoning, role_reply

    def build_current_conversation_text(self, state) -> str:
        """构建当前对话内容（仅当前轮次）"""
        current_conversation = []
        
        # 添加当前用户问题
        current_conversation.append(f"User: {state.current_question}")
        
        # 添加当前助手回复（清理思考标签）
        clean_response = re.sub(r'<think>.*?</think>', '', state.current_response, flags=re.DOTALL).strip()
        current_conversation.append(f"Assistant: {clean_response}")
        
        return "\n".join(current_conversation)