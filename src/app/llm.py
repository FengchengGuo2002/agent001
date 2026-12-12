from langchain_openai import ChatOpenAI

from app.config import settings
from app.tools.registry import TOOLS

llm = ChatOpenAI(
    model=settings.model_name,
    base_url=settings.openai_base_url,
    api_key=settings.openai_api_key,
    temperature=0,
)

llm_with_tools = llm.bind_tools(TOOLS)