"""
FastAPI 主应用
提供知识库管理和网站生成 API
"""
import uuid
import shutil
import logging
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, UploadFile, File, Form, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from config import settings
from db.vector_store import (
    add_documents_to_user_kb,
    get_user_kb_stats,
    delete_user_kb,
    list_all_users,
)
from utils.document_loader import load_document, load_text_content
from agents.website_agent import run_website_agent

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="AI Website Generator",
    description="基于 LangGraph + Kimi + ChromaDB 的智能网站生成系统",
    version="1.0.0",
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.get_cors_origins(),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 静态文件服务（生成的网站）
output_path = Path(settings.output_dir)
output_path.mkdir(parents=True, exist_ok=True)
app.mount("/outputs", StaticFiles(directory=settings.output_dir), name="outputs")


# ─────────────────────────────────────────────
# Pydantic Models
# ─────────────────────────────────────────────
class TextUploadRequest(BaseModel):
    user_id: str
    content: str
    source_name: Optional[str] = "manual_input"


class GenerateWebsiteRequest(BaseModel):
    user_id: str
    requirement: str


class GenerateResponse(BaseModel):
    success: bool
    task_id: str
    user_id: str
    website_url: Optional[str] = None
    website_plan: Optional[str] = None
    error: Optional[str] = None
    html_length: Optional[int] = None


# ─────────────────────────────────────────────
# 知识库管理接口
# ─────────────────────────────────────────────
@app.post("/api/kb/upload-file")
async def upload_file_to_kb(
    user_id: str = Form(...),
    file: UploadFile = File(...),
):
    """上传文件到用户知识库（支持 PDF、Word、TXT、MD）"""
    allowed_extensions = {".pdf", ".docx", ".doc", ".txt", ".md", ".markdown"}
    suffix = Path(file.filename).suffix.lower()

    if suffix not in allowed_extensions:
        raise HTTPException(
            status_code=400,
            detail=f"不支持的文件类型 {suffix}，支持: {', '.join(allowed_extensions)}"
        )

    # 保存上传文件
    upload_dir = Path(settings.upload_dir) / user_id
    upload_dir.mkdir(parents=True, exist_ok=True)
    file_path = upload_dir / f"{uuid.uuid4().hex}_{file.filename}"

    try:
        with open(file_path, "wb") as f:
            content = await file.read()
            f.write(content)

        # 加载并存入向量库
        docs = load_document(str(file_path), user_id)
        count = add_documents_to_user_kb(user_id, docs)

        return {
            "success": True,
            "user_id": user_id,
            "filename": file.filename,
            "chunks_added": count,
            "message": f"成功将 {file.filename} 存入知识库，共 {count} 个文档块",
        }
    except Exception as e:
        logger.error(f"文件上传失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/kb/upload-text")
async def upload_text_to_kb(request: TextUploadRequest):
    """上传文本内容到用户知识库"""
    if not request.content.strip():
        raise HTTPException(status_code=400, detail="内容不能为空")

    docs = load_text_content(request.content, request.user_id, request.source_name)
    count = add_documents_to_user_kb(request.user_id, docs)

    return {
        "success": True,
        "user_id": request.user_id,
        "chunks_added": count,
        "message": f"文本已存入知识库，共 {count} 个文档块",
    }


@app.get("/api/kb/stats/{user_id}")
async def get_kb_stats(user_id: str):
    """获取用户知识库统计"""
    return get_user_kb_stats(user_id)


@app.delete("/api/kb/{user_id}")
async def delete_kb(user_id: str):
    """删除用户知识库"""
    success = delete_user_kb(user_id)
    if success:
        return {"success": True, "message": f"用户 {user_id} 的知识库已删除"}
    raise HTTPException(status_code=500, detail="删除失败")


@app.get("/api/kb/users")
async def list_users():
    """列出所有有知识库的用户"""
    users = list_all_users()
    return {"users": users, "count": len(users)}


# ─────────────────────────────────────────────
# 网站生成接口
# ─────────────────────────────────────────────
@app.post("/api/generate", response_model=GenerateResponse)
async def generate_website(request: GenerateWebsiteRequest):
    """
    根据用户需求生成网站
    这是核心接口，调用 LangGraph Agent
    """
    if not request.requirement.strip():
        raise HTTPException(status_code=400, detail="需求描述不能为空")

    task_id = uuid.uuid4().hex[:8]
    logger.info(f"开始生成网站 [{request.user_id}] task={task_id}: {request.requirement[:50]}")

    result = await run_website_agent(request.user_id, request.requirement)

    if not result["success"]:
        return GenerateResponse(
            success=False,
            task_id=task_id,
            user_id=request.user_id,
            error=result.get("error", "生成失败"),
        )

    # 保存生成的 HTML 文件
    output_file = output_path / f"{request.user_id}_{task_id}.html"
    with open(output_file, "w", encoding="utf-8") as f:
        f.write(result["final_html"])

    website_url = f"/outputs/{request.user_id}_{task_id}.html"

    logger.info(f"网站生成成功 [{request.user_id}] -> {website_url}")

    return GenerateResponse(
        success=True,
        task_id=task_id,
        user_id=request.user_id,
        website_url=website_url,
        website_plan=result.get("website_plan", ""),
        html_length=result.get("html_length", 0),
    )


@app.get("/api/websites/{user_id}")
async def list_user_websites(user_id: str):
    """列出用户生成的所有网站"""
    files = list(output_path.glob(f"{user_id}_*.html"))
    websites = [
        {
            "filename": f.name,
            "url": f"/outputs/{f.name}",
            "task_id": f.stem.split("_")[-1],
            "size": f.stat().st_size,
            "created_at": f.stat().st_mtime,
        }
        for f in sorted(files, key=lambda x: x.stat().st_mtime, reverse=True)
    ]
    return {"user_id": user_id, "websites": websites}


@app.get("/api/preview/{filename}")
async def preview_website(filename: str):
    """预览生成的网站（返回 HTML 内容）"""
    file_path = output_path / filename
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="网站文件不存在")
    with open(file_path, "r", encoding="utf-8") as f:
        content = f.read()
    return HTMLResponse(content=content)


@app.get("/health")
async def health_check():
    return {"status": "ok", "message": "AI Website Generator 运行正常"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host=settings.api_host,
        port=settings.api_port,
        reload=True,
    )
