import { useState, useEffect } from 'react'
import { uploadFile, uploadText, getKbStats, generateWebsite, listWebsites, deleteKb } from './api/index.js'

// ─── Step indicator ───────────────────────────────────────────────────────────
const steps = ['配置用户', '上传知识库', '生成网站', '预览结果']

function StepBar({ current }) {
  return (
    <div className="step-bar">
      {steps.map((s, i) => (
        <div key={i} className={`step ${i < current ? 'done' : i === current ? 'active' : ''}`}>
          <div className="step-num">{i < current ? '✓' : i + 1}</div>
          <span>{s}</span>
        </div>
      ))}
    </div>
  )
}

// ─── Step 1: User setup ───────────────────────────────────────────────────────
function UserSetup({ userId, setUserId, onNext }) {
  const [input, setInput] = useState(userId)
  return (
    <div className="card">
      <h2>👤 设置用户 ID</h2>
      <p className="hint">每个用户拥有独立的知识库。建议使用英文字母和数字（支持中文但会转为内部编码）</p>
      <input
        className="text-input"
        placeholder="例如: user001 / alice / company_a"
        value={input}
        onChange={e => setInput(e.target.value)}
      />
      <button
        className="btn-primary"
        disabled={!input.trim()}
        onClick={() => { setUserId(input.trim()); onNext() }}
      >
        确认 →
      </button>
    </div>
  )
}

// ─── Step 2: Knowledge base ───────────────────────────────────────────────────
function KnowledgeBase({ userId, onNext }) {
  const [tab, setTab]       = useState('file')
  const [file, setFile]     = useState(null)
  const [text, setText]     = useState('')
  const [stats, setStats]   = useState(null)
  const [loading, setLoading] = useState(false)
  const [msg, setMsg]       = useState('')

  const loadStats = async () => {
    try {
      const res = await getKbStats(userId)
      setStats(res.data)
    } catch (e) {
      console.error('获取知识库统计失败', e)
    }
  }

  useEffect(() => { loadStats() }, [userId])

  const handleFileUpload = async () => {
    if (!file) return
    setLoading(true); setMsg('')
    try {
      const res = await uploadFile(userId, file)
      setMsg(`✅ ${res.data.message}`)
      setFile(null)
      loadStats()
    } catch (e) {
      setMsg(`❌ ${e.response?.data?.detail || e.message}`)
    }
    setLoading(false)
  }

  const handleTextUpload = async () => {
    if (!text.trim()) return
    setLoading(true); setMsg('')
    try {
      const res = await uploadText(userId, text)
      setMsg(`✅ ${res.data.message}`)
      setText('')
      loadStats()
    } catch (e) {
      setMsg(`❌ ${e.response?.data?.detail || e.message}`)
    }
    setLoading(false)
  }

  const handleDelete = async () => {
    if (!confirm('确认清空知识库？')) return
    await deleteKb(userId)
    loadStats()
    setMsg('🗑️ 知识库已清空')
  }

  return (
    <div className="card">
      <h2>📚 知识库管理 <span className="uid-badge">{userId}</span></h2>

      {stats && (
        <div className="stats-box">
          <span>📦 当前知识库：{stats.exists ? `${stats.document_count} 个文档块` : '空'}</span>
          {stats.exists && (
            <button className="btn-danger-sm" onClick={handleDelete}>清空</button>
          )}
        </div>
      )}

      <div className="tabs">
        <button className={tab === 'file' ? 'tab active' : 'tab'} onClick={() => setTab('file')}>📄 上传文件</button>
        <button className={tab === 'text' ? 'tab active' : 'tab'} onClick={() => setTab('text')}>✍️ 输入文本</button>
      </div>

      {tab === 'file' ? (
        <div className="upload-area">
          <label className="file-drop">
            <input type="file" accept=".pdf,.docx,.doc,.txt,.md" onChange={e => setFile(e.target.files[0])} hidden />
            {file ? <span>📎 {file.name}</span> : <span>点击选择文件（PDF / Word / TXT / MD）</span>}
          </label>
          <button className="btn-primary" disabled={!file || loading} onClick={handleFileUpload}>
            {loading ? '上传中…' : '上传到知识库'}
          </button>
        </div>
      ) : (
        <div className="text-upload">
          <textarea
            className="textarea"
            rows={6}
            placeholder="粘贴你的网站方案、品牌规范、内容文案…"
            value={text}
            onChange={e => setText(e.target.value)}
          />
          <button className="btn-primary" disabled={!text.trim() || loading} onClick={handleTextUpload}>
            {loading ? '存入中…' : '存入知识库'}
          </button>
        </div>
      )}

      {msg && <div className="msg-box">{msg}</div>}

      <div className="nav-row">
        <button className="btn-secondary" onClick={onNext}>跳过，直接生成 →</button>
        {stats?.document_count > 0 && (
          <button className="btn-primary" onClick={onNext}>下一步：生成网站 →</button>
        )}
      </div>
    </div>
  )
}

// ─── Step 3: Generate ─────────────────────────────────────────────────────────
const EXAMPLES = [
  '生成一个科技感十足的暗色调 SaaS 产品落地页，有粒子动画背景，包含定价表和特性介绍',
  '创建一个清新自然的有机食品电商首页，绿色主题，展示产品和品牌故事',
  '制作一个极简风格的设计师个人作品集，大量留白，展示作品集和联系方式',
  '做一个充满活力的健身房官网，橙黑配色，包含课程表、教练介绍和会员注册',
]

// 进度条步骤 + 每步预计耗时（秒）
const PROGRESS_STEPS = [
  { label: '🔍 检索知识库…',    seconds: 3  },
  { label: '🏗️ 规划网站结构…', seconds: 20 },
  { label: '⚡ 生成完整代码…',  seconds: 60 },
  { label: '🔧 组装完整网站…',  seconds: 5  },
]

function Generate({ userId, onGenerated }) {
  const [requirement, setRequirement] = useState('')
  const [loading, setLoading]         = useState(false)
  const [stepIdx, setStepIdx]         = useState(0)
  const [elapsed, setElapsed]         = useState(0)
  const [error, setError]             = useState('')

  // 计时器：每秒更新已用时间 + 推进步骤
  useEffect(() => {
    if (!loading) { setElapsed(0); setStepIdx(0); return }
    const timer = setInterval(() => {
      setElapsed(prev => {
        const next = prev + 1
        // 根据累计秒数推进步骤
        let cumulative = 0
        for (let i = 0; i < PROGRESS_STEPS.length; i++) {
          cumulative += PROGRESS_STEPS[i].seconds
          if (next < cumulative) { setStepIdx(i); break }
          if (i === PROGRESS_STEPS.length - 1) setStepIdx(i)
        }
        return next
      })
    }, 1000)
    return () => clearInterval(timer)
  }, [loading])

  const totalEstimate = PROGRESS_STEPS.reduce((s, p) => s + p.seconds, 0)

  const handleGenerate = async () => {
    setLoading(true); setError('')
    try {
      const res = await generateWebsite(userId, requirement)
      if (res.data.success) {
        onGenerated(res.data)
      } else {
        setError(res.data.error || '生成失败，请重试')
      }
    } catch (e) {
      // 区分超时和其他错误
      if (e.code === 'ECONNABORTED' || e.message?.includes('timeout')) {
        setError('请求超时，模型响应过慢。建议：① 换用更快的模型（gpt-4o-mini / deepseek-chat）② 简化需求描述')
      } else {
        setError(e.response?.data?.detail || e.response?.data?.error || e.message)
      }
    }
    setLoading(false)
  }

  return (
    <div className="card">
      <h2>🚀 生成网站 <span className="uid-badge">{userId}</span></h2>
      <p className="hint">描述你想要的网站风格、内容、功能，越详细越好</p>

      <div className="examples">
        {EXAMPLES.map((ex, i) => (
          <button key={i} className="example-chip" onClick={() => setRequirement(ex)}>
            {ex.slice(0, 22)}…
          </button>
        ))}
      </div>

      <textarea
        className="textarea big"
        rows={5}
        placeholder="例如：生成一个科技感的 AI 公司官网，暗色主题，有动画效果，包含产品介绍、团队和联系我们…"
        value={requirement}
        onChange={e => setRequirement(e.target.value)}
      />

      {loading && (
        <div className="progress-box" style={{ flexDirection: 'column', alignItems: 'flex-start', gap: '12px' }}>
          {/* 步骤列表 */}
          <div style={{ display: 'flex', flexDirection: 'column', gap: '6px', width: '100%' }}>
            {PROGRESS_STEPS.map((p, i) => (
              <div key={i} style={{ display: 'flex', alignItems: 'center', gap: '8px', opacity: i > stepIdx ? 0.3 : 1 }}>
                {i < stepIdx
                  ? <span style={{ color: 'var(--success)', fontSize: '14px' }}>✓</span>
                  : i === stepIdx
                  ? <div className="spinner" style={{ width: 14, height: 14 }} />
                  : <span style={{ width: 14, display: 'inline-block' }} />
                }
                <span style={{ fontSize: '0.875rem', color: i === stepIdx ? 'var(--accent)' : 'inherit' }}>
                  {p.label}
                </span>
              </div>
            ))}
          </div>
          {/* 进度条 */}
          <div style={{ width: '100%', background: 'var(--border)', borderRadius: 4, height: 4 }}>
            <div style={{
              width: `${Math.min((elapsed / totalEstimate) * 100, 95)}%`,
              height: '100%',
              background: 'var(--primary)',
              borderRadius: 4,
              transition: 'width 1s linear',
            }} />
          </div>
          <span style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>
            已用时 {elapsed}s · 预计约 {totalEstimate}s · AI 正在生成，请勿关闭页面
          </span>
        </div>
      )}

      {error && (
        <div className="error-box">
          <div>❌ {error}</div>
          {error.includes('超时') && (
            <div style={{ marginTop: 8, fontSize: '0.8rem', opacity: 0.8 }}>
              💡 提示：在 backend/.env 中将 LLM_MODEL 改为 gpt-4o-mini 或 deepseek-chat 可大幅提速
            </div>
          )}
        </div>
      )}

      <button
        className="btn-primary big"
        disabled={!requirement.trim() || loading}
        onClick={handleGenerate}
      >
        {loading ? `生成中… (${elapsed}s)` : '✨ 开始生成网站'}
      </button>
    </div>
  )
}

// ─── Step 4: Preview ──────────────────────────────────────────────────────────
function Preview({ result, userId, onReset }) {
  const [history, setHistory]   = useState([])
  const [showPlan, setShowPlan] = useState(false)

  useEffect(() => {
    listWebsites(userId).then(r => setHistory(r.data.websites || [])).catch(() => {})
  }, [userId, result])

  const parsePlan = () => {
    try { return JSON.stringify(JSON.parse(result.website_plan), null, 2) }
    catch { return result.website_plan }
  }

  return (
    <div className="card preview-card">
      <div className="preview-header">
        <h2>✅ 网站生成成功！</h2>
        <div className="preview-actions">
          <a className="btn-primary" href={result.website_url} target="_blank" rel="noreferrer">
            🔗 新标签页打开
          </a>
          <a className="btn-secondary" href={result.website_url} download>
            ⬇️ 下载 HTML
          </a>
          <button className="btn-secondary" onClick={onReset}>
            ➕ 再生成一个
          </button>
        </div>
      </div>

      <div className="meta-row">
        <span>📦 文件大小: {(result.html_length / 1024).toFixed(1)} KB</span>
        <button className="link-btn" onClick={() => setShowPlan(!showPlan)}>
          {showPlan ? '隐藏' : '查看'}规划详情
        </button>
      </div>

      {showPlan && result.website_plan && (
        <pre className="plan-box">{parsePlan()}</pre>
      )}

      <iframe
        src={result.website_url}
        className="preview-frame"
        title="生成的网站预览"
        sandbox="allow-scripts allow-same-origin"
      />

      {history.length > 1 && (
        <div className="history">
          <h3>📂 历史生成记录</h3>
          {history.map((w, i) => (
            <div key={i} className="history-item">
              <span>{w.filename}</span>
              <a href={w.url} target="_blank" rel="noreferrer" className="link-btn">预览</a>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}

// ─── App Root ─────────────────────────────────────────────────────────────────
export default function App() {
  const [step, setStep]     = useState(0)
  const [userId, setUserId] = useState('')
  const [result, setResult] = useState(null)

  const handleGenerated = (data) => { setResult(data); setStep(3) }
  const handleReset     = ()     => { setResult(null); setStep(2) }

  return (
    <div className="app">
      <header className="header">
        <div className="logo">⚡ AI Website Generator</div>
        <div className="header-sub">LangGraph · RAG · ChromaDB</div>
      </header>

      <StepBar current={step} />

      <main className="main">
        {step === 0 && <UserSetup userId={userId} setUserId={setUserId} onNext={() => setStep(1)} />}
        {step === 1 && <KnowledgeBase userId={userId} onNext={() => setStep(2)} />}
        {step === 2 && <Generate userId={userId} onGenerated={handleGenerated} />}
        {step === 3 && result && <Preview result={result} userId={userId} onReset={handleReset} />}
      </main>

      <footer className="footer">
        Built with LangGraph + RAG + ChromaDB
        {userId && <span> · 当前用户: <b>{userId}</b></span>}
      </footer>
    </div>
  )
}
