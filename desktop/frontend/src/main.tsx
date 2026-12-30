import React, { useState, useEffect, useRef } from 'react'
import { createRoot } from 'react-dom/client'
import {
  LayoutDashboard,
  Swords,
  ScanSearch,
  Trophy,
  Activity,
  ChartNoAxesColumn,
  Boxes,
  ScrollText,
  Settings2,
  ArrowUpRight,
  ArrowRight,
  Play,
  Plus,
  RotateCw,
  RefreshCw,
  Radio,
  Server,
  Layers3,
  Cpu,
  Microchip,
  Database,
  Check,
  ChevronRight,
  ChevronLeft,
  X,
  Menu,
  HardDrive,
  Terminal,
  Monitor,
  ArrowDownToLine,
  FileText,
  Search,
  FlaskConical,
  CircleDot,
  BookOpen,
  Ellipsis,
} from 'lucide-react'
import {
  C,
  useLab,
  api,
  stored,
  Card,
  Tag,
  Pairs,
  Empty,
  Field,
  NumberBox,
  Chart,
  axis,
  xy,
  colors,
  metric,
  pct,
  elo,
  label,
  na,
  num,
  Modal,
  Experiments,
  Record,
  pretty,
} from './ui'
import { Board, Study, Replay, start } from './board'
import { Arena, Benchmark, Ranking } from './research'
import './style.css'
import './board.css'
const nav: any[] = [
  ['home', '总览', 'Dashboard', LayoutDashboard],
  ['play', '交互对战', 'Play', Swords],
  ['analysis', '局面分析', 'Analysis', ScanSearch],
  ['arena', '引擎竞技场', 'Arena', Trophy],
  ['benchmark', '性能评测', 'Benchmark', Activity],
  ['ranking', '棋力排行', 'Elo Ranking', ChartNoAxesColumn],
  ['models', '模型管理', 'Models', Boxes],
  ['logs', '运行日志', 'Logs', ScrollText],
  ['settings', '实验配置', 'Settings', Settings2],
]
function ModelMark({ i }: any) {
  return (
    <span className="modelmark" style={{ color: colors[i % colors.length] }}>
      <Layers3 size={18} />
    </span>
  )
}
function MiniMetrics({ history, field, color }: any) {
  const d = history
    .map((s) => s[field])
    .filter((x) => x != null)
    .slice(-50)
  if (d.length < 2) return null
  const base = Math.min(...d),
    span = Math.max(5, Math.max(...d) - base)
  return (
    <svg viewBox="0 0 90 32" className="spark">
      <polyline
        fill="none"
        stroke={color}
        strokeWidth={1.7}
        strokeLinejoin="round"
        points={d
          .map((n, i) => (i * 89) / (d.length - 1) + ',' + (29 - (26 * (n - base)) / span))
          .join(' ')}
      />
    </svg>
  )
}
function Resources() {
  const { s } = useLab(),
    [what, W] = useState('gpu')
  const arr = s.history.slice(-61),
    gpu = what === 'gpu'
  const pad = []
  const points = pad.concat(arr.map((x) => (gpu ? x.gpu : x.vram)))
  const hi = gpu ? 100 : s.host.vram
  const step = what === 'gpu' ? 25 : undefined
  const data = arr.map((x) => new Date(x.t * 1000).toTimeString().slice(0, 8))
  const opt = xy(
    pad.map(() => '').concat(data),
    [
      {
        type: 'line',
        symbol: arr.length < 2 ? 'circle' : 'none',
        smooth: 0.22,
        name: gpu ? 'GPU %' : '显存 MiB',
        data: points,
        areaStyle: {
          color: {
            type: 'linear',
            x: 0,
            y: 0,
            x2: 0,
            y2: 1,
            colorStops: [
              { offset: 0, color: '#52d8ae42' },
              { offset: 1, color: '#52d8ae04' },
            ],
          },
        },
        lineStyle: { color: colors[0], width: 2 },
      },
    ],
    {
      min: 0,
      max: hi,
      interval: step,
      axisLabel: { ...axis.axisLabel, formatter: gpu ? '{value}%' : '{value}' },
    },
    {
      grid: { top: 14, left: 52, right: 30, bottom: 34 },
      xAxis: {
        ...axis,
        type: 'category',
        boundaryGap: false,
        splitLine: { show: false },
        data: pad.map(() => '').concat(data),
        axisLabel: {
          ...axis.axisLabel,
          interval: Math.max(0, Math.floor(arr.length / 6) - 1),
          formatter: (s) => s?.slice(3),
        },
      },
    },
  )
  return (
    <Card
      title="资源监控"
      extra={
        <div className="switch small">
          {[
            ['gpu', 'GPU'],
            ['vram', '显存'],
          ].map(([k, t]) => (
            <button key={k} className={k === what ? 'selected' : ''} onClick={() => W(k)}>
              {t}
            </button>
          ))}
        </div>
      }
    >
      <div className="split legend">
        <span>
          <i />
          {s.host.gpu || na}
        </span>
        <small>最近 {arr.length} 次采样</small>
      </div>
      <Chart opt={opt} height={166} empty={!arr.some((x) => x[what] != null)} />
      <div className="split footpair">
        <span>CPU　{metric(s.metrics.cpu, '%')}</span>
        <span>内存　{metric(s.metrics.memory, '%')}</span>
        <span>磁盘可用　{metric(s.metrics.free, ' GB')}</span>
      </div>
    </Card>
  )
}
function LastGame() {
  const { s, go, inspect, notify, name } = useLab()
  const game = s.runs.find((r) => r.kind === 'arena' && r.progress > 0 && r.status !== 'running')
  const [v, V] = useState<any>(null),
    [g, G] = useState<any>(null),
    [cursor, I] = useState(0)
  useEffect(() => {
    if (!game) return
    let ok = true
    fetch('/api/files/' + game.id + '/match.pgn')
      .then((r) => r.text())
      .then((t) => api('import', { text: t }))
      .then((x) => {
        if (ok) {
          const last = x.at(-1)
          G(last)
          I(last.moves.length)
        }
      })
      .catch(() => {})
    return () => {
      ok = false
    }
  }, [game?.id])
  useEffect(() => {
    if (!g) return
    let ok = true
    api('board', { ...g, cursor })
      .then((x) => {
        if (ok) V(x)
      })
      .catch(() => {})
    return () => {
      ok = false
    }
  }, [g, cursor])
  if (!v || !game)
    return (
      <Card title="最近对局">
        <div className="body">
          <Board v={{ fen: start }} />
          <p className="sub">标准初始局面</p>
          <button className="full" onClick={() => go('play')}>
            进入对战 <ArrowRight />
          </button>
        </div>
      </Card>
    )
  const last = g.title.split(' · ').at(-1)
  const side = g.title
    .split(' · ')[0]
    .split(' – ')
    .map((p) => name(p.split('_').slice(1).join('_')))
  return (
    <Card
      title="最近对局"
      extra={
        <button className="text" onClick={() => inspect(game.id)}>
          实验详情 <ArrowUpRight />
        </button>
      }
      cls="lastGame"
    >
      <div className="recent-board">
        <div className="split playerlabel">
          <span>
            <i className="pawn black" />
            {side[1]}
          </span>
          <span className="sub">{label(game.settings)}</span>
        </div>
        <Board v={v} />
        <div className="split playerlabel">
          <span>
            <i className="pawn white" />
            {side[0]}
          </span>
          <b className="result">{last}</b>
        </div>
        <Replay index={cursor} total={g.moves.length} change={I} />
        {game.errors.length > 0 && <p className="warn">该实验有异常，请查看详情</p>}
      </div>
    </Card>
  )
}
function Dashboard() {
  const { s, go, name, inspect } = useLab(),
    h = s.host,
    m = s.metrics
  const verified = s.models.filter((x) => x.test === 'ok').length
  const games = s.runs.filter((r) => r.kind === 'arena')
  const total = games.reduce((a, r) => a + r.progress, 0),
    r = games.find((r) => r.result.n && r.status === 'completed')
  const metrics: any[] = [
    [
      Microchip,
      'GPU 利用率',
      m.gpu == null ? '—' : m.gpu,
      '%',
      h.gpu?.replace('NVIDIA GeForce ', '') || na,
      'gpu',
    ],
    [
      Database,
      '显存占用',
      m.vram == null ? '—' : (m.vram / 1024).toFixed(2),
      ' / ' + (h.vram / 1024).toFixed(1) + ' GB',
      '整卡 · NVML',
      'vram',
    ],
    [
      Boxes,
      '已部署模型',
      verified,
      ' / ' + s.models.length,
      verified === s.models.length ? '全部加载通过' : '存在未通过模型',
    ],
    [Swords, '已完成对局', num(total), ' 局', games.length + ' 组对战实验'],
  ]
  return (
    <div className="stack">
      <div className="metrics">
        {metrics.map(([Icon, k, value, u, note, key], i) => (
          <section className="panel metric" key={k}>
            <div className="split">
              <span>{k}</span>
              <Icon style={{ color: colors[i] }} />
            </div>
            <div className="split">
              <strong>
                {value}
                <em>{u}</em>
              </strong>
              {key && <MiniMetrics history={s.history} field={key} color={colors[i]} />}
            </div>
            <small>{note}</small>
          </section>
        ))}
      </div>
      <div className="dashboard">
        <div className="stack">
          <Resources />
          <Card
            title="推理模型"
            extra={
              <button className="text" onClick={() => go('models')}>
                模型管理 <ArrowRight />
              </button>
            }
          >
            <div className="scroll">
              <table className="modellist">
                <thead>
                  <tr>
                    <th>模型</th>
                    <th>层数 × 维度</th>
                    <th>参数量</th>
                    <th>后端</th>
                    <th>状态</th>
                  </tr>
                </thead>
                <tbody>
                  {s.models.slice(0, 4).map((x, i) => (
                    <tr key={x.id}>
                      <td>
                        <div className="row">
                          <ModelMark i={i} />
                          <b>{x.name}</b>
                        </div>
                      </td>
                      <td>
                        {x.layers} × {x.hidden}
                      </td>
                      <td>
                        {typeof x.parameters === 'number' ? (x.parameters / 1e6).toFixed(1) + ' M' : na}
                      </td>
                      <td>{x.backends.join(' ') || na}</td>
                      <td>
                        <Tag ok={x.test === 'ok'}>{x.test === 'ok' ? '可用' : '需检查'}</Tag>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
        </div>
        <div className="stack">
          <LastGame />
          <Card
            title="最新相对 Elo"
            extra={
              <button className="text" onClick={() => go('ranking')}>
                排行 <ArrowRight />
              </button>
            }
          >
            {r ? (
              <div className="body rating">
                <div>
                  <b>
                    {name(r.settings.a)} vs {name(r.settings.b)}
                  </b>
                  <span>
                    {r.progress} 局 · {label(r.settings)}
                  </span>
                </div>
                <strong>{elo(r.result.elo)}</strong>
                <small>
                  95% 区间 [{elo(r.result.lo)}, {elo(r.result.hi)}]{' '}
                  {r.errors.length ? ' · 含异常' : ' · 本地对战'}
                </small>
              </div>
            ) : (
              <Empty />
            )}
          </Card>
        </div>
      </div>
      <Card
        title="近期实验"
        extra={
          <button className="text" onClick={() => go('logs')}>
            全部记录 <ArrowRight />
          </button>
        }
      >
        <Experiments runs={s.runs.slice(0, 5)} />
      </Card>
      <Card title="本机环境" extra={<Server />}>
        <div className="body stats-grid">
          <Pairs
            items={[
              ['操作系统', h.os],
              ['CPU', h.cpu],
              ['核心', h.cores + ' 核 / ' + h.threads + ' 线程'],
              ['内存', num(h.memory_mib) + ' MiB'],
            ]}
          />
          <Pairs
            items={[
              ['GPU', h.gpu],
              ['驱动 / CUDA 兼容', h.driver + ' / ' + h.cuda],
              ['推理后端', s.engines.lc0.backend],
              [
                '引擎与裁判',
                'Lc0 ' +
                  s.engines.lc0.version +
                  ' · Stockfish ' +
                  s.engines.stockfish.version +
                  ' · Fastchess ' +
                  s.engines.fastchess.version,
              ],
            ]}
          />
        </div>
      </Card>
    </div>
  )
}
function Models() {
  const { s, refresh, notify } = useLab()
  const [files, L] = useState([]),
    [pick, P] = useState(''),
    [name, N] = useState(''),
    [busy, B] = useState('')
  const scan = () =>
    api('unregistered')
      .then((x) => {
        L(x)
        P(x[0] || '')
      })
      .catch((e) => notify(e.message))
  useEffect(() => {
    scan()
  }, [])
  async function check(id = '') {
    B(id || 'new')
    try {
      const r = await api(id ? 'model/test' : 'model/add', id ? { id } : { name, path: pick })
      notify(r.test === 'ok' ? '模型已通过合法落子测试' : r.error)
      await refresh()
      scan()
    } catch (e) {
      notify(e.message)
    } finally {
      B('')
    }
  }
  return (
    <div className="stack">
      <div className="two">
        {s.models.map((x, i) => (
          <Card
            key={x.id}
            title={
              <span className="row">
                <ModelMark i={i} />
                {x.name}
              </span>
            }
            extra={<Tag ok={x.test === 'ok'}>{x.test === 'ok' ? '加载通过' : '待检查'}</Tag>}
          >
            <div className="body stack">
              <span className="sub">{x.architecture}</span>
              <div className="readouts">
                <div>
                  <small>编码层</small>
                  <strong>{x.layers}</strong>
                </div>
                <div>
                  <small>隐藏维度</small>
                  <strong>{x.hidden}</strong>
                </div>
                <div>
                  <small>注意力头</small>
                  <strong>{x.heads}</strong>
                </div>
              </div>
              <Pairs
                items={[
                  ['存储参数', num(x.parameters)],
                  ['权重大小', num(x.bytes) + ' B'],
                  ['训练方式', x.training],
                  ['后端', x.backends.join(', ') || na],
                  ['最近验证', x.verified_at?.replace('T', ' ').slice(0, 19)],
                  ['验证走法', x.legal_move],
                ]}
              />
              <div className="codebox">
                <span>{x.path}</span>
                <span>SHA256　{x.sha256}</span>
              </div>
              {x.error && <p className="warn">{x.error}</p>}
              <div className="split">
                {x.source.startsWith('https://') ? (
                  <a href={x.source + '/tree/' + x.revision} target="_blank" rel="noreferrer">
                    官方权重 <ArrowUpRight />
                  </a>
                ) : (
                  <small>本地注册</small>
                )}
                <button disabled={!!busy || s.active || s.searching} onClick={() => check(x.id)}>
                  <RefreshCw />
                  {busy === x.id ? '测试中…' : '重新验证'}
                </button>
              </div>
            </div>
          </Card>
        ))}
      </div>
      <Card
        title="注册本地 Lc0 权重"
        extra={
          <button onClick={scan}>
            <RefreshCw />
            扫描
          </button>
        }
      >
        <div className="body stack">
          <p className="sub">
            将 .pb.gz 文件复制到项目的 weights/resnet 或 weights/chessformer
            目录，扫描后选择文件。注册时计算哈希并实际试走，未知元数据保留为 unknown。
          </p>
          <div className="row wrap">
            <select className="grow" value={pick} onChange={(e) => P(e.target.value)}>
              {files.length ? (
                files.map((f) => <option key={f}>{f}</option>)
              ) : (
                <option value="">暂未发现新权重</option>
              )}
            </select>
            <input placeholder="显示名称" value={name} onChange={(e) => N(e.target.value)} />
            <button className="primary" onClick={() => check()} disabled={!pick || !!busy || !!s.active}>
              <Plus />
              注册并验证
            </button>
          </div>
        </div>
      </Card>
    </div>
  )
}
function Logs() {
  const { s, notify } = useLab(),
    [file, F] = useState('lab.log'),
    [lines, L] = useState([])
  const load = () =>
    api('logs?name=' + file)
      .then(L)
      .catch((e) => notify(e.message))
  useEffect(() => {
    load()
  }, [file])
  return (
    <div className="stack">
      <Card title="全部实验" extra={<span className="sub">点击记录查看、下载或续跑</span>}>
        <Experiments runs={s.runs} />
      </Card>
      <Card
        title="服务与引擎日志"
        extra={
          <div className="row">
            <select value={file} onChange={(e) => F(e.target.value)}>
              {['lab.log', 'verification.log', 'uci.log'].map((x) => (
                <option key={x}>{x}</option>
              ))}
            </select>
            <button className="icon" onClick={load} title="重新读取">
              <RefreshCw />
            </button>
          </div>
        }
      >
        <div className="body">
          <pre>{lines.slice().reverse().join('\n') || na}</pre>
        </div>
      </Card>
    </div>
  )
}
function Settings() {
  const { s, prefs, savePrefs, notify } = useLab(),
    [v, V] = useState(prefs)
  return (
    <div className="two">
      <Card title="本机默认值">
        <div className="body stack">
          <div className="form">
            {[
              ['nodes', '交互默认节点', 1, 5000000],
              ['batch', 'Minibatch', 1, 128],
              ['threads', '每引擎线程', 1, 16],
              ['seed', '开局种子', 0, 2147483647],
            ].map(([k, l, min, max]) => (
              <Field key={k} title={l}>
                <NumberBox min={min} max={max} value={v[k]} onChange={(x) => V({ ...v, [k]: x })} />
              </Field>
            ))}
          </div>
          <button
            className="primary"
            onClick={() => {
              if (
                ![v.nodes, v.batch, v.threads, v.seed].every(Number.isInteger) ||
                v.nodes < 1 ||
                v.batch < 1 ||
                v.batch > 128 ||
                v.threads < 1 ||
                v.threads > 16 ||
                v.seed < 0 ||
                v.seed > 2147483647
              )
                return notify('请检查数值范围')
              savePrefs(v)
              for (const k of ['play-budget', 'ana-budget', 'benchmark-2', 'arena-2'])
                localStorage.removeItem(k)
              notify('已保存，重新进入页面时使用新默认配置')
            }}
          >
            <Check />
            保存并重置各页预算
          </button>
          <small>偏好保存在当前浏览器。不会修改运行中的实验。引擎只使用项目内的二进制文件与权重。</small>
        </div>
      </Card>
      <Card title="服务信息">
        <div className="body stack">
          <Pairs
            items={[
              ['地址', location.origin],
              ['后端', s.engines.lc0.backend],
              ['GPU', s.host.gpu],
              ['显卡驱动', s.host.driver],
              ['CUDA Runtime', s.models[0]?.evidence?.runtime],
              ['Python', s.host.python],
              ['Stockfish', s.engines.stockfish.version],
              ['Fastchess', s.engines.fastchess.version],
            ]}
          />
          <div className="codebox">{s.root}</div>
        </div>
      </Card>
      <Card title="统计约定">
        <div className="body stack sub">
          <p>
            双模型按得分率的对数几率计算 ΔElo，0
            分或满分显示无穷边界。按开局合并换色局，假设开局组相互独立，使用 KL-Chernoff
            保守区间，组权重不同时用 Hoeffding 界。
          </p>
          <p>
            多模型按 Bradley–Terry
            拟合，分组校正后沿对战图计算区间。不同预算、硬件和计时设置分别统计。异常完赛结果保留并标注。
          </p>
        </div>
      </Card>
      <Card title="数据目录">
        <div className="body stack sub">
          <p>
            把 .epd 或 .pgn 开局库放在 openings 目录。PGN 以各主线末局面为起点，按种子打乱，耗尽后从头循环。
          </p>
          <p>
            原始 PGN、逐步事件、表格与元数据存放在 results/experiments。运行 doctor.ps1
            重新核对版本、哈希和模型可用性。
          </p>
        </div>
      </Card>
    </div>
  )
}
function App() {
  const route = () => location.hash.slice(1) || 'home'
  const [page, P] = useState(route),
    [s, S] = useState<any>(null),
    [online, L] = useState(false),
    [record, inspect] = useState(''),
    [toast, T] = useState(''),
    [menu, M] = useState(false)
  const [prefs, savePrefs] = stored('cf-preferences', { nodes: 400, batch: 16, threads: 1, seed: 2026 })
  const timer = useRef<any>(null)
  const notify = (msg: string) => {
    T(msg)
    clearTimeout(timer.current)
    timer.current = setTimeout(() => T(''), 5500)
  }
  const go = (k: string) => {
    location.hash = k
    P(k)
    M(false)
  }
  async function refresh() {
    try {
      const d = await api('status')
      S(d)
      return d
    } catch (e) {
      notify(e.message)
    }
  }
  useEffect(() => {
    const hash = () => {
      P(route())
      window.scrollTo(0, 0)
    }
    window.addEventListener('hashchange', hash)
    let close = false,
      ws: WebSocket,
      t: number,
      before = ''
    function connect() {
      if (close) return
      ws = new WebSocket('ws://' + location.host + '/ws/status')
      ws.onopen = () => {
        L(true)
        refresh()
      }
      ws.onmessage = (e) => {
        const x = JSON.parse(e.data)
        const key = x.active?.id || ''
        if (before !== key) {
          before = key
          refresh()
        }
        S((old) => {
          if (!old || !x.metrics) return old
          const last = old.history.at(-1)
          const hist =
            x.metrics.t - (last?.t || 0) > 0.8 ? [...old.history.slice(-60), x.metrics] : old.history
          return {
            ...old,
            ...x,
            history: hist,
            runs: old.runs.map((r) => (r.id === key ? { ...r, ...x.active } : r)),
          }
        })
      }
      ws.onclose = () => {
        L(false)
        if (!close) t = window.setTimeout(connect, 1600)
      }
    }
    refresh()
    connect()
    const poll = window.setInterval(() => {
      if (document.visibilityState === 'visible') refresh()
    }, 15000)
    return () => {
      close = true
      clearTimeout(t)
      clearInterval(poll)
      ws?.close()
      window.removeEventListener('hashchange', hash)
    }
  }, [])
  if (!s)
    return (
      <div className="loading">
        <Activity />
        连接本机实验服务… {toast}
      </div>
    )
  const item = nav.find((x) => x[0] === page) || nav[0],
    name = (k) => s.models.find((m) => m.id === k)?.name || pretty(k)
  return (
    <C.Provider value={{ s, go, refresh, notify, inspect, name, prefs, savePrefs }}>
      <aside className={menu ? 'open' : ''}>
        <div className="brand">
          <span>
            <img src="/pieces/bN.svg" />
          </span>
          <b>
            Chessformer <em>Lab</em>
          </b>
        </div>
        <nav>
          {nav.map(([k, cn, en, I], i) => (
            <React.Fragment key={k}>
              {[0, 4, 6].includes(i) && (
                <small>{i === 0 ? '工作台' : i === 4 ? '研究评测' : '系统管理'}</small>
              )}
              <button onClick={() => go(k)} className={k === page ? 'active' : ''} title={en}>
                <I />
                <span>{cn}</span>
                {k === page && <ChevronRight className="right" size={14} />}
              </button>
            </React.Fragment>
          ))}
        </nav>
        <div className="sidefoot">
          <div className="row">
            <Server />
            <b>本地工作站</b>
            <i className={online ? 'on' : 'off'} />
          </div>
          <small>{location.host}</small>
          <small>
            Lc0 v{s.engines.lc0.version} · {s.engines.lc0.backend}
          </small>
        </div>
      </aside>
      {menu && <div className="scrim" onClick={() => M(false)} />}
      <main>
        <div className="topbar">
          <button className="icon mobile" onClick={() => M(true)} title="打开菜单">
            <Menu />
          </button>
          <span>Chessformer Lab</span>
          <ChevronRight />
          <b>{item[2]}</b>
          <div className="right row">
            <Tag ok={online}>{online ? '服务在线' : '重连中'}</Tag>
            <span className="divider" />
            <span className="engine">
              {s.host.gpu?.replace('NVIDIA GeForce ', '')}　·　{s.engines.lc0.backend}
            </span>
            <button className="icon" title="刷新数据" onClick={() => refresh()}>
              <RotateCw />
            </button>
          </div>
        </div>
        <div className="content">
          <div className="heading">
            <h1>{page === 'home' ? '实验总览' : item[1]}</h1>
            {page === 'home' ? (
              <div className="row">
                <button onClick={() => go('analysis')}>
                  <ScanSearch />
                  局面分析
                </button>
                <button className="primary" onClick={() => go('play')}>
                  <Play />
                  开始对战
                </button>
              </div>
            ) : (
              <span className="sub">{item[2]}</span>
            )}
          </div>
          {s.active && page !== s.active.kind && (
            <button className="banner" onClick={() => go(s.active.kind)}>
              <Activity />
              {s.active.info}　{s.active.progress} / {s.active.total}
              <ArrowRight className="right" />
            </button>
          )}
          {
            {
              home: <Dashboard />,
              play: <Study key="play" />,
              analysis: <Study key="analysis" analysis />,
              arena: <Arena />,
              benchmark: <Benchmark />,
              ranking: <Ranking />,
              models: <Models />,
              logs: <Logs />,
              settings: <Settings />,
            }[item[0]]
          }
        </div>
      </main>
      {record && <Record id={record} />}
      {toast && (
        <button className="toast" onClick={() => T('')}>
          {toast}
          <X />
        </button>
      )}
    </C.Provider>
  )
}
createRoot(document.getElementById('root')!).render(<App />)
