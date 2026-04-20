"""
ChromaDB 向量数据库管理器
每个用户有独立的 collection，实现知识库隔离
"""
import chromadb
from chromadb.config import Settings as ChromaSettings
from langchain_community.vectorstores import Chroma
from langchain_community.embeddings import OpenAIEmbeddings
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
from typing import List, Optional
import logging

from config import settings

logger = logging.getLogger(__name__)


def get_embedding_function():
    """使用 Kimi 兼容的 embedding（或本地 embedding）"""
    # Kimi 暂不支持 embedding，使用 chromadb 内置的 sentence-transformers
    # 生产环境可换成 OpenAI embedding
    return None  # ChromaDB 默认使用内置 embedding


def get_chroma_client() -> chromadb.PersistentClient:
    """获取持久化 ChromaDB 客户端"""
    return chromadb.PersistentClient(
        path=settings.chroma_persist_dir,
        settings=ChromaSettings(anonymized_telemetry=False),
    )


def get_user_collection_name(user_id: str) -> str:
    """每个用户独立的 collection 名"""
    # ChromaDB collection 名只允许字母数字和下划线
    safe_id = "".join(c if c.isalnum() else "_" for c in user_id)
    return f"user_{safe_id}_kb"


def get_user_vectorstore(user_id: str) -> Chroma:
    """获取指定用户的向量数据库实例"""
    collection_name = get_user_collection_name(user_id)
    client = get_chroma_client()

    vectorstore = Chroma(
        client=client,
        collection_name=collection_name,
        embedding_function=None,  # 使用 ChromaDB 内置 embedding
    )
    return vectorstore


def add_documents_to_user_kb(
    user_id: str,
    documents: List[Document],
    chunk_size: int = 1000,
    chunk_overlap: int = 200,
) -> int:
    """
    将文档切片并存入用户的知识库
    返回实际存入的文档块数量
    """
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        separators=["\n\n", "\n", "。", "！", "？", ".", "!", "?", " ", ""],
    )
    chunks = splitter.split_documents(documents)

    if not chunks:
        return 0

    collection_name = get_user_collection_name(user_id)
    client = get_chroma_client()

    # 准备数据
    ids = [f"{user_id}_{i}_{hash(chunk.page_content)}" for i, chunk in enumerate(chunks)]
    texts = [chunk.page_content for chunk in chunks]
    metadatas = [chunk.metadata for chunk in chunks]

    collection = client.get_or_create_collection(
        name=collection_name,
        metadata={"user_id": user_id},
    )
    collection.add(documents=texts, metadatas=metadatas, ids=ids)

    logger.info(f"用户 {user_id} 知识库新增 {len(chunks)} 个文档块")
    return len(chunks)


def query_user_kb(
    user_id: str,
    query: str,
    n_results: int = 5,
) -> List[str]:
    """
    从用户知识库检索相关内容
    返回相关文本列表
    """
    collection_name = get_user_collection_name(user_id)
    client = get_chroma_client()

    try:
        collection = client.get_collection(name=collection_name)
    except Exception:
        logger.warning(f"用户 {user_id} 知识库不存在，返回空结果")
        return []

    count = collection.count()
    if count == 0:
        return []

    results = collection.query(
        query_texts=[query],
        n_results=min(n_results, count),
    )

    documents = results.get("documents", [[]])[0]
    return documents


def delete_user_kb(user_id: str) -> bool:
    """删除用户的整个知识库"""
    collection_name = get_user_collection_name(user_id)
    client = get_chroma_client()
    try:
        client.delete_collection(collection_name)
        logger.info(f"已删除用户 {user_id} 的知识库")
        return True
    except Exception as e:
        logger.error(f"删除知识库失败: {e}")
        return False


def get_user_kb_stats(user_id: str) -> dict:
    """获取用户知识库统计信息"""
    collection_name = get_user_collection_name(user_id)
    client = get_chroma_client()
    try:
        collection = client.get_collection(name=collection_name)
        return {
            "user_id": user_id,
            "collection_name": collection_name,
            "document_count": collection.count(),
            "exists": True,
        }
    except Exception:
        return {
            "user_id": user_id,
            "collection_name": collection_name,
            "document_count": 0,
            "exists": False,
        }


def list_all_users() -> List[str]:
    """列出所有有知识库的用户"""
    client = get_chroma_client()
    collections = client.list_collections()
    users = []
    for col in collections:
        name = col.name
        if name.startswith("user_") and name.endswith("_kb"):
            user_id = name[5:-3]  # 去掉 user_ 前缀和 _kb 后缀
            users.append(user_id)
    return users
