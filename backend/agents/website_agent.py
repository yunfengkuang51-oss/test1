"""
LangGraph 网站生成智能体
使用 Kimi (moonshot) 作为 LLM
流程: 分析需求 → 检索知识库 → 规划结构 → 生成代码 → 优化输出
"""
import json
import logging
from typing import TypedDict, Annotated, List, Optional
from langgraph.graph import StateGraph, END
from langgraph.graph.message import add_messages
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage
from langchain_openai import ChatOpenAI

from config import settings
from db.vector_store import query_user_kb

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────
# Agent 状态定义
# ─────────────────────────────────────────────
class WebsiteAgentState(TypedDict):
    user_id: str
    user_requirement: str          # 用户需求描述
    retrieved_context: str         # 从知识库检索到的内容
    website_plan: str              # 网站结构规划
    html_code: str                 # 生成的 HTML
    css_code: str                  # 生成的 CSS
    js_code: str                   # 生成的 JS
    final_html: str                # 最终合并的完整 HTML
    error: Optional[str]           # 错误信息
    messages: Annotated[List, add_messages]  # 消息历史


# ─────────────────────────────────────────────
# LLM 客户端（Kimi）
# ─────────────────────────────────────────────
def get_kimi_llm(temperature: float = 1) -> ChatOpenAI:
    return ChatOpenAI(
        model=settings.kimi_model,
        api_key=settings.kimi_api_key,
        base_url=settings.kimi_base_url,
        temperature=temperature,
        max_tokens=8000,
    )


# ─────────────────────────────────────────────
# Node 1: 检索用户知识库
# ─────────────────────────────────────────────
def retrieve_context_node(state: WebsiteAgentState) -> WebsiteAgentState:
    """从用户知识库中检索与需求相关的内容"""
    user_id = state["user_id"]
    requirement = state["user_requirement"]

    logger.info(f"[{user_id}] 检索知识库: {requirement[:50]}...")

    # 多维度检索
    queries = [
        requirement,
        f"网站设计风格 {requirement[:30]}",
        f"颜色方案 布局 {requirement[:20]}",
    ]

    all_contexts = []
    for q in queries:
        results = query_user_kb(user_id, q, n_results=3)
        all_contexts.extend(results)

    # 去重
    seen = set()
    unique_contexts = []
    for ctx in all_contexts:
        if ctx not in seen:
            seen.add(ctx)
            unique_contexts.append(ctx)

    context = "\n\n---\n\n".join(unique_contexts[:8]) if unique_contexts else "（用户暂未上传知识库，将根据需求直接生成）"

    return {**state, "retrieved_context": context}


# ─────────────────────────────────────────────
# Node 2: 规划网站结构
# ─────────────────────────────────────────────
def plan_website_node(state: WebsiteAgentState) -> WebsiteAgentState:
    """根据需求和知识库内容规划网站结构"""
    llm = get_kimi_llm(temperature=1)

    system_prompt = """你是一位专业的网站架构师和UI设计师。
根据用户需求和知识库内容，制定详细的网站结构规划。

你的规划需要包含：
1. 网站类型和主题
2. 色彩方案（主色、辅色、背景色、文字色的具体十六进制值）
3. 字体选择（标题字体、正文字体）
4. 页面结构（Header、各Section、Footer的具体内容和布局）
5. 交互效果（动画、hover效果等）
6. 响应式设计要点

输出格式为 JSON，例如：
{
  "theme": "科技感暗色主题",
  "colors": {
    "primary": "#6C63FF",
    "secondary": "#FF6584",
    "background": "#0A0A1A",
    "surface": "#1A1A2E",
    "text": "#E0E0E0",
    "accent": "#00F5FF"
  },
  "fonts": {
    "heading": "Orbitron",
    "body": "Inter"
  },
  "sections": [
    {"name": "hero", "content": "大标题+副标题+CTA按钮", "layout": "全屏居中"},
    {"name": "features", "content": "3列特性卡片", "layout": "网格布局"},
    {"name": "about", "content": "左图右文", "layout": "两列"},
    {"name": "contact", "content": "联系表单", "layout": "居中"},
    {"name": "footer", "content": "版权信息+链接", "layout": "简洁底部"}
  ],
  "animations": ["渐入动画", "卡片悬浮效果", "粒子背景"],
  "style_notes": "使用霓虹发光效果，科技感十足"
}"""

    messages = [
        SystemMessage(content=system_prompt),
        HumanMessage(content=f"""
用户需求：{state['user_requirement']}

知识库参考内容：
{state['retrieved_context']}

请根据以上信息制定网站规划，输出纯JSON，不要有其他文字。
""")
    ]

    response = llm.invoke(messages)
    plan_text = response.content.strip()

    # 清理 JSON
    if "```json" in plan_text:
        plan_text = plan_text.split("```json")[1].split("```")[0].strip()
    elif "```" in plan_text:
        plan_text = plan_text.split("```")[1].split("```")[0].strip()

    logger.info(f"[{state['user_id']}] 网站规划完成")
    return {**state, "website_plan": plan_text}


# ─────────────────────────────────────────────
# Node 3: 生成 HTML 结构
# ─────────────────────────────────────────────
def generate_html_node(state: WebsiteAgentState) -> WebsiteAgentState:
    """生成网站 HTML 骨架"""
    llm = get_kimi_llm(temperature=1)

    try:
        plan = json.loads(state["website_plan"])
    except Exception:
        plan = {"raw": state["website_plan"]}

    system_prompt = """你是一位资深前端开发工程师，专注于创建精美的现代网站。
生成高质量的 HTML 结构，要求：
- 语义化 HTML5
- 预留 CSS class 用于样式
- 内容真实、完整，不使用 Lorem ipsum
- 包含必要的 meta 标签和 SEO 优化
- 引用 Google Fonts
- 只输出 HTML body 内容（不含 <html><head><body> 标签，但可以含 <link> 标签放在最前面）"""

    messages = [
        SystemMessage(content=system_prompt),
        HumanMessage(content=f"""
用户需求：{state['user_requirement']}

网站规划：
{json.dumps(plan, ensure_ascii=False, indent=2)}

知识库内容参考（用于填充真实内容）：
{state['retrieved_context'][:3000]}

请生成完整的 HTML 结构，包含真实内容。只输出 HTML，不要解释。
""")
    ]

    response = llm.invoke(messages)
    html = response.content.strip()
    if "```html" in html:
        html = html.split("```html")[1].split("```")[0].strip()
    elif "```" in html:
        html = html.split("```")[1].split("```")[0].strip()

    logger.info(f"[{state['user_id']}] HTML 生成完成")
    return {**state, "html_code": html}


# ─────────────────────────────────────────────
# Node 4: 生成 CSS 样式
# ─────────────────────────────────────────────
def generate_css_node(state: WebsiteAgentState) -> WebsiteAgentState:
    """生成精美的 CSS 样式"""
    llm = get_kimi_llm(temperature=1)

    try:
        plan = json.loads(state["website_plan"])
    except Exception:
        plan = {}

    system_prompt = """你是一位专注于视觉美感的 CSS 大师。
创作精美、现代的 CSS 样式，要求：
- 使用 CSS 变量（CSS Custom Properties）
- 包含响应式设计（移动端优先）
- 精心设计的动画和过渡效果
- 现代布局（Flexbox/Grid）
- 细腻的阴影、渐变、圆角等视觉细节
- 悬停状态和焦点状态
- 平滑的滚动动画
只输出纯 CSS 代码，不要解释。"""

    messages = [
        SystemMessage(content=system_prompt),
        HumanMessage(content=f"""
网站规划配色和风格：
{json.dumps(plan, ensure_ascii=False, indent=2)}

HTML 结构：
{state['html_code'][:4000]}

请生成完整、精美的 CSS 样式。只输出纯 CSS，不要解释。
""")
    ]

    response = llm.invoke(messages)
    css = response.content.strip()
    if "```css" in css:
        css = css.split("```css")[1].split("```")[0].strip()
    elif "```" in css:
        css = css.split("```")[1].split("```")[0].strip()

    logger.info(f"[{state['user_id']}] CSS 生成完成")
    return {**state, "css_code": css}


# ─────────────────────────────────────────────
# Node 5: 生成 JavaScript
# ─────────────────────────────────────────────
def generate_js_node(state: WebsiteAgentState) -> WebsiteAgentState:
    """生成交互 JavaScript"""
    llm = get_kimi_llm(temperature=1)

    system_prompt = """你是一位前端 JavaScript 专家。
生成增强网站交互体验的 JS 代码，包括：
- 滚动动画（Intersection Observer）
- 导航栏滚动效果
- 平滑滚动
- 移动端菜单
- 表单交互（如有）
- 粒子效果或其他视觉增强（如规划中有）
使用原生 JS，不依赖外部库（除非必要）。只输出纯 JS 代码。"""

    messages = [
        SystemMessage(content=system_prompt),
        HumanMessage(content=f"""
网站规划：{state['website_plan'][:1000]}
HTML 结构：{state['html_code'][:2000]}
CSS 样式（部分）：{state['css_code'][:1000]}

请生成完整的 JS 交互代码。只输出纯 JS，不要解释。
""")
    ]

    response = llm.invoke(messages)
    js = response.content.strip()
    if "```javascript" in js or "```js" in js:
        js = js.split("```")[1].split("```")[0].strip()
        if js.startswith("javascript") or js.startswith("js"):
            js = js.split("\n", 1)[1]
    elif "```" in js:
        js = js.split("```")[1].split("```")[0].strip()

    logger.info(f"[{state['user_id']}] JS 生成完成")
    return {**state, "js_code": js}


# ─────────────────────────────────────────────
# Node 6: 合并生成完整 HTML
# ─────────────────────────────────────────────
def assemble_website_node(state: WebsiteAgentState) -> WebsiteAgentState:
    """将 HTML + CSS + JS 合并为完整的单文件网站"""
    try:
        plan = json.loads(state["website_plan"])
        fonts_heading = plan.get("fonts", {}).get("heading", "Inter")
        fonts_body = plan.get("fonts", {}).get("body", "Inter")
        font_query = f"{fonts_heading}:wght@400;700&family={fonts_body}:wght@300;400;600".replace(" ", "+")
    except Exception:
        font_query = "Inter:wght@300;400;600;700"

    final_html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <meta name="description" content="由 AI 智能生成的网站">
    <title>AI Generated Website</title>
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link href="https://fonts.googleapis.com/css2?family={font_query}&display=swap" rel="stylesheet">
    <style>
{state['css_code']}
    </style>
</head>
<body>
{state['html_code']}
    <script>
{state['js_code']}
    </script>
</body>
</html>"""

    logger.info(f"[{state['user_id']}] 网站组装完成，大小: {len(final_html)} 字节")
    return {**state, "final_html": final_html}


# ─────────────────────────────────────────────
# 构建 LangGraph 工作流
# ─────────────────────────────────────────────
def build_website_agent() -> StateGraph:
    graph = StateGraph(WebsiteAgentState)

    graph.add_node("retrieve_context", retrieve_context_node)
    graph.add_node("plan_website", plan_website_node)
    graph.add_node("generate_html", generate_html_node)
    graph.add_node("generate_css", generate_css_node)
    graph.add_node("generate_js", generate_js_node)
    graph.add_node("assemble_website", assemble_website_node)

    graph.set_entry_point("retrieve_context")
    graph.add_edge("retrieve_context", "plan_website")
    graph.add_edge("plan_website", "generate_html")
    graph.add_edge("generate_html", "generate_css")
    graph.add_edge("generate_css", "generate_js")
    graph.add_edge("generate_js", "assemble_website")
    graph.add_edge("assemble_website", END)

    return graph.compile()


# 全局 agent 实例
website_agent = build_website_agent()


async def run_website_agent(user_id: str, requirement: str) -> dict:
    """
    运行网站生成 agent
    返回包含最终 HTML 和规划信息的字典
    """
    initial_state = WebsiteAgentState(
        user_id=user_id,
        user_requirement=requirement,
        retrieved_context="",
        website_plan="",
        html_code="",
        css_code="",
        js_code="",
        final_html="",
        error=None,
        messages=[],
    )

    try:
        result = await website_agent.ainvoke(initial_state)
        return {
            "success": True,
            "user_id": user_id,
            "final_html": result["final_html"],
            "website_plan": result["website_plan"],
            "html_length": len(result["final_html"]),
        }
    except Exception as e:
        logger.error(f"Agent 运行失败 [{user_id}]: {e}", exc_info=True)
        return {
            "success": False,
            "user_id": user_id,
            "error": str(e),
            "final_html": "",
        }
