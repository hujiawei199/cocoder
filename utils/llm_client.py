from config import DEFAULT_CONFIG
from langchain_openai import ChatOpenAI
from dotenv import load_dotenv

load_dotenv()

def get_llm(config=None):
    cfg = config or DEFAULT_CONFIG
    model_name = cfg.get("model") or DEFAULT_CONFIG.get("model")  # 确保有默认值
    
    return ChatOpenAI(
        model=model_name,
        temperature=cfg.get("temperature", 0.3),
        streaming=True,   # 强制开启
    )
    
    
    
    
    
    
    # llm = ChatOpenAI(
    #     model=model_name,
    #     temperature=cfg.get("temperature", 0.3),
    #     streaming=cfg.get("streaming", True)
    # )
    # return llm