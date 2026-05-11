# core/state_models.py
from pydantic import BaseModel, Field
from typing import Dict, List, Any, Optional
from langchain.schema import BaseMessage

class GraphState(BaseModel):
    """Knowledge Graph State"""
    nodes: Dict[str, Dict] = Field(default_factory=dict)
    edges: List[Dict] = Field(default_factory=list)
    conversation_history: List[BaseMessage] = Field(default_factory=list)
    current_question: str = ""
    current_response: str = ""
    current_reasoning: str = ""
    retrieved_memories: List[Dict] = Field(default_factory=list)
    role_prompt: str = ""
    conversation_summary: str = ""
    character_name: str = "Main Character"
    conversation_count: int = 0