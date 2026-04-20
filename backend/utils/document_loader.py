"""
文档加载工具
支持 PDF、Word、TXT、Markdown 等格式
"""
from pathlib import Path
from langchain_core.documents import Document
from langchain_community.document_loaders import (
    PyPDFLoader,
    Docx2txtLoader,
    TextLoader,
    UnstructuredMarkdownLoader,
)
from typing import List
import logging

logger = logging.getLogger(__name__)


def load_document(file_path: str, user_id: str) -> List[Document]:
    """
    根据文件类型自动选择 loader 加载文档
    """
    path = Path(file_path)
    suffix = path.suffix.lower()

    try:
        if suffix == ".pdf":
            loader = PyPDFLoader(file_path)
        elif suffix in (".docx", ".doc"):
            loader = Docx2txtLoader(file_path)
        elif suffix in (".md", ".markdown"):
            loader = TextLoader(file_path, encoding="utf-8")
        elif suffix == ".txt":
            loader = TextLoader(file_path, encoding="utf-8")
        else:
            # 尝试作为文本加载
            loader = TextLoader(file_path, encoding="utf-8")

        docs = loader.load()

        # 为每个文档添加元数据
        for doc in docs:
            doc.metadata.update({
                "user_id": user_id,
                "source_file": path.name,
                "file_type": suffix,
            })

        logger.info(f"加载文档 {path.name}，共 {len(docs)} 页/段")
        return docs

    except Exception as e:
        logger.error(f"加载文档 {file_path} 失败: {e}")
        raise ValueError(f"无法加载文件 {path.name}: {str(e)}")


def load_text_content(content: str, user_id: str, source_name: str = "manual_input") -> List[Document]:
    """直接从文本内容创建文档"""
    return [Document(
        page_content=content,
        metadata={
            "user_id": user_id,
            "source_file": source_name,
            "file_type": "text",
        }
    )]
