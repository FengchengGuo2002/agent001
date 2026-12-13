from langchain_core.tools import tool

from app.rag.retriever import search

@tool
def search_knowledge(query: str) -> str:
    """检索商品参数、平台规则、售后政策等知识条目。

    用户询问商品材质、尺码、容量、续航、保温等参数，
    或优惠券、发货时效、运费、发票、退换货政策等规则时使用。
    查询订单状态、物流轨迹、本人售后进度不要用本工具。

    Args:
        query: 用于检索的关键词或用户原句，中文即可。
    """
    query = query.strip()
    if not query:
        return "检索关键词为空，请提供要查询的问题。"
    hits = search(query, k=3)
    if not hits:
        return "知识库里没有检索到相关内容。不要凭常识回答，请直接说明查不到。"
    return "\n".join(f"[{hit.doc_id}] {hit.title}：{hit.text}" for hit in hits)