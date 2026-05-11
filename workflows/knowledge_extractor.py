# workflows/knowledge_extractor.py
import re
import requests
import os
from typing import List, Dict, Tuple

class KnowledgeExtractor:
    """知识提取器 - 从文本中提取和验证三元组"""
    
    def __init__(self, character_name: str):
        self.character_name = character_name
    
    def extract_triples_from_role_description(self, role_description: str) -> List[Dict]:
        """专门从角色描述中提取三元组"""
        try:
            # DeepSeek API配置
            api_key = os.getenv("DEEPSEEK_API_KEY")
            if not api_key:
                print("警告: 未设置DEEPSEEK_API_KEY环境变量，跳过角色描述提取")
                return []
        
            # 构建专门针对角色描述的英文提示词 - 明确角色信息
            system_prompt = f"""You are a knowledge graph construction expert. Extract the TOP 10 most essential and distinctive triples from the role description.

    CRITICAL CONTEXT: 
    - All triples should be about "{self.character_name}" (Main Character)
    - Focus exclusively on extracting triples where "{self.character_name}" is the head/subject
    - This is the initial character setup, so extract foundational character knowledge

    STRICT LIMIT: Extract MAXIMUM 10 triples - choose only the most important ones

    CRITICAL SELECTION CRITERIA (in priority order):
    1. CORE IDENTITY - What fundamentally defines "{self.character_name}"
    2. UNIQUE PROFESSION/ROLE - "{self.character_name}"'s occupation or social role
    3. DISTINCTIVE PERSONALITY - Core personality traits of "{self.character_name}"
    4. KEY RELATIONSHIPS - Important named relationships of "{self.character_name}"
    5. SIGNIFICANT BACKGROUND - Life-changing events or important history of "{self.character_name}"
    6. STRONG PREFERENCES - "{self.character_name}"'s clear likes/dislikes that shape behavior
    7. UNUSUAL SKILLS - "{self.character_name}"'s special abilities or talents
    8. GEOGRAPHIC IDENTITY - Locations central to "{self.character_name}"'s identity

    CONCISENESS REQUIREMENTS:
    - Head: MUST be "{self.character_name}" (1-2 words)
    - Relation: 1-2 words (simple, direct)
    - Tail: 1-3 words (specific, meaningful)

    MANDATORY FORMAT: Every triple must start with "{self.character_name}" as head

    MUST-SKIP CATEGORIES (do not extract):
    - Generic attributes ("is human", "has feelings")
    - Obvious facts ("can speak", "needs food")
    - Temporary states ("is tired today")
    - Vague descriptions ("knows things")
    - Common traits ("is nice", "is smart")
    - Any triple not directly about "{self.character_name}"

    RELATIONSHIP EXAMPLES (use most specific):
    - "is" for core identity
    - "works as" for profession
    - "lives in" for location
    - "friend of" for relationships
    - "skilled in" for abilities
    - "loves" for strong preferences
    - "from" for origin
    - "has personality" for traits

    OUTPUT FORMAT:
    [{self.character_name}→relation→tail]
    One triple per line
    Maximum 10 triples total

    FINAL CHECK: Before output, ensure EVERY triple has "{self.character_name}" as head and remove any triple that isn't absolutely essential to understanding this character's uniqueness."""

            user_prompt = f"Please extract all meaningful knowledge triples from the following role description of {self.character_name}:\n\n{role_description}"
            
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
                "max_tokens": 1000
            }
            
            response = requests.post(
                "https://api.deepseek.com/chat/completions",
                headers=headers,
                json=payload,
                timeout=30
            )
            
            if response.status_code == 200:
                result = response.json()
                summary_text = result["choices"][0]["message"]["content"]
                print(f"角色描述提取结果: {summary_text}")
                
                # 解析三元组
                triples = self.parse_triples_from_text(summary_text)
                
                # 验证所有三元组都以角色名为head
                valid_triples = []
                for triple in triples:
                    if triple['head'] == self.character_name:
                        valid_triples.append(triple)
                    else:
                        print(f"警告: 跳过不以{self.character_name}为head的三元组: {triple}")
                
                print(f"有效角色中心三元组数量: {len(valid_triples)}")
                return valid_triples
            else:
                print(f"DeepSeek API调用失败: {response.status_code} - {response.text}")
                return []
                
        except Exception as e:
            print(f"调用DeepSeek API时出错: {e}")
            return []

    def call_deepseek_for_triples(self, conversation_text: str) -> List[Dict]:
        """调用DeepSeek API从当前对话内容中提取三元组"""
        try:
            # DeepSeek API配置
            api_key = os.getenv("DEEPSEEK_API_KEY")
            if not api_key:
                print("警告: 未设置DEEPSEEK_API_KEY环境变量，跳过AI提取")
                return []
        
            # 构建英文提示词 - 明确指定角色信息
            system_prompt = f"""You are a knowledge extraction expert. Extract MAXIMUM 5 new, essential triples from current conversation.

    CRITICAL CONTEXT: 
    - The Assistant is roleplaying as "{self.character_name}" (Main Character)
    - Focus FIRST on extracting triples related to {self.character_name}
    - Only extract triples about other entities if they have strong connections to {self.character_name}

    STRICT LIMIT: Extract ONLY 3-5 most important new triples

    EXTRACTION PRIORITY (highest to lowest):
    1. {self.character_name}'s NEW RELATIONSHIPS - First mention of specific people connected to {self.character_name}
    2. {self.character_name}'s CORE IDENTITY - Fundamental character traits revealed about {self.character_name}
    3. {self.character_name}'s BACKGROUND FACTS - Significant life events/history of {self.character_name}
    4. {self.character_name}'s PREFERENCES - Clear likes/dislikes with emotional weight
    5. {self.character_name}'s SKILLS/ABILITIES - Special capabilities mentioned

    CONCISENESS RULES:
    - Head: 1-2 words MAX (often "{self.character_name}" or related entities)
    - Relation: 1-2 words MAX  
    - Tail: 1-3 words MAX

    STRICT FILTERING - ONLY EXTRACT IF:
    - Information is TRULY NEW and not similar to existing knowledge
    - Represents a DISTINCTIVE character trait or fact about {self.character_name}
    - Involves SPECIFIC named entities connected to {self.character_name}
    - Has lasting relevance (not temporary/conversational)

    AUTOMATIC SKIP - DO NOT EXTRACT:
    - Conversational filler or polite expressions
    - Generic compliments or common courtesies
    - Temporary emotional states
    - Vague or general statements
    - Information already clearly known
    - Triples unrelated to {self.character_name} unless strongly connected

    RELATION PRECISION:
    - Use "friend" only for confirmed friendships with {self.character_name}
    - Use "knows" for {self.character_name}'s acquaintances
    - Use "from" for {self.character_name}'s confirmed origins
    - Use "works as" for {self.character_name}'s stated professions
    - Use "lives in" for {self.character_name}'s stated residences
    - Use "likes"/"loves"/"hates" for {self.character_name}'s preferences
    - Use "skilled in" for {self.character_name}'s abilities

    OUTPUT FORMAT:
    [head→relation→tail]
    3-5 triples maximum
    One per line, no explanations

    FINAL CHECK: 
    - At least 60% of triples should have "{self.character_name}" as head
    - Remove any triple that isn't essential to understanding {self.character_name}'s character development"""

            user_prompt = f"""Current conversation where Assistant is roleplaying as {self.character_name}:

    {conversation_text}

    Please extract meaningful knowledge triples, focusing on information about {self.character_name}."""
            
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
                "max_tokens": 1000
            }
            
            response = requests.post(
                "https://api.deepseek.com/chat/completions",
                headers=headers,
                json=payload,
                timeout=30
            )
            
            if response.status_code == 200:
                result = response.json()
                summary_text = result["choices"][0]["message"]["content"]
                print(f"DeepSeek提取结果: {summary_text}")
                
                # 解析三元组
                triples = self.parse_triples_from_text(summary_text)
                return triples
            else:
                print(f"DeepSeek API调用失败: {response.status_code} - {response.text}")
                return []
                
        except Exception as e:
            print(f"调用DeepSeek API时出错: {e}")
            return []

    def parse_triples_from_text(self, text: str) -> List[Dict]:
        """统一解析从文本中提取的三元组"""
        triples = []
        
        # 提取方括号中的三元组 [head→relation→tail]
        pattern = r'\[([^→]+)→([^→]+)→([^\]]+)\]'
        matches = re.findall(pattern, text)
        
        for head, relation, tail in matches:
            head = head.strip()
            tail = tail.strip()
            relation = relation.strip()
            
            triple = {
                "head": head,
                "relation": relation,
                "tail": tail
            }
            triples.append(triple)
            print(f"提取三元组: {triple}")
        
        return triples
    
    def check_vector_similarity(self, memory_manager, new_triple: Dict, similarity_threshold: float = 0.8) -> bool:
        """使用mem0和向量存储检查新三元组与现有知识的语义相似度"""
        try:
            # 将三元组转换为查询文本
            query_text = self.triple_to_query_text(new_triple)
            print(f"向量相似度检查 - 查询文本: {query_text}")
            
            # 使用mem0检索相似记忆
            similar_memories = memory_manager.retrieve_related_knowledge(query_text)
            
            if not similar_memories:
                print("未找到相似记忆，允许添加新知识")
                return False
            
            # 检查最相似记忆的分数
            max_similarity = 0.0
            best_match = None
            
            for memory in similar_memories[:3]:  # 检查前3个最相似的
                similarity_score = memory.get('score', 0.0)
                memory_content = memory.get('memory', '')
                
                print(f"相似记忆 - 分数: {similarity_score:.3f}, 内容: {memory_content}")
                
                if similarity_score > max_similarity:
                    max_similarity = similarity_score
                    best_match = memory_content
            
            print(f"向量相似度检查结果 - 最高相似度: {max_similarity:.3f} (阈值: {similarity_threshold})")
            
            if max_similarity >= similarity_threshold:
                print(f"检测到高度相似记忆: {best_match}")
                return True
            else:
                print("相似度低于阈值，允许添加新知识")
                return False
                
        except Exception as e:
            print(f"向量相似度检查时出错: {e}")
            import traceback
            traceback.print_exc()
            return False  # 出错时允许添加，避免丢失知识

    def triple_to_query_text(self, triple: Dict) -> str:
        """将三元组转换为适合向量检索的查询文本"""
        # 创建多种查询变体以提高检索效果
        query_variants = [
            # 完整关系描述
            f"{triple['head']} {triple['relation']} {triple['tail']}",
            # 简化描述
            f"{triple['head']} {triple['relation']}",
            f"{triple['relation']} {triple['tail']}",
            # 实体重点描述
            f"{triple['head']} and {triple['tail']}",
            # 关系重点描述
            f"relationship {triple['relation']} between {triple['head']} and {triple['tail']}",
        ]
        
        # 返回最相关的几个变体
        return " ".join(query_variants[:3])
    
    def deduplicate_triples(self, triples: List[Dict]) -> List[Dict]:
        """去重三元组"""
        seen = set()
        unique_triples = []
        
        for triple in triples:
            # 创建唯一标识：head + relation + tail
            key = (triple['head'], triple['relation'], triple['tail'])
            if key not in seen:
                seen.add(key)
                unique_triples.append(triple)
        
        return unique_triples