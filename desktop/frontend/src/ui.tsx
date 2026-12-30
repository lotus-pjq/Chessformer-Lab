import React, { useState, useEffect, useRef, useContext, createContext } from 'react'
import { ArrowUpRight, Download, X, ChevronRight, FolderOpen, RotateCcw, Box } from 'lucide-react'
import * as chart from 'echarts/core'
import { LineChart, BarChart, ScatterChart, HeatmapChart } from 'echarts/charts'
import { GridComponent, TooltipComponent, LegendComponent, VisualMapComponent } from 'echarts/components'
import { CanvasRenderer } from 'echarts/renderers'
chart.use([
  LineChart,
  BarChart,
  ScatterChart,
  HeatmapChart,
  GridComponent,
  TooltipComponent,
  LegendComponent,
  VisualMapComponent,
  CanvasRenderer,
])

export type Data = Record<string, any>
export const C = createContext<any>({})
export const useLab = () => useContext(C)
export const colors = ['#5bd8b1', '#819cfc', '#edb464', '#e47786', '#6cbcec', '#c79ae8']
export const na = '暂无数据'
export const num = (x: any, fix = 0) =>
  x == null ? na : typeof x === 'number' ? x.toLocaleString('en-US', { maximumFractionDigits: fix }) : x
export const pct = (x: any) => (x == null ? na : (x * 100).toFixed(1) + '%')
export const elo = (x: any) => (x == null ? na : typeof x === 'number' ? (x > 0 ? '+' : '') + num(x, 1) : x)
export const cp = (p: any) =>
  p?.mate != null ? 'M' + p.mate : p?.cp != null ? (p.cp > 0 ? '+' : '') + (p.cp / 100).toFixed(2) : '—'
export const metric = (x: any, u = '') => (x == null ? na : num(x, 1) + u)
export const modes = { nodes: '固定节点', movetime: '每步时间', clock: '全局计时', depth: '搜索深度' }
export const label = (c: any) =>
  c?.mode
    ? (c.mode === 'clock' ? '全局 ' : '') +
      c.budget +
      { nodes: ' nodes', movetime: ' ms / 步', depth: ' 层', clock: ' ms + ' + (c.increment || 0) + ' ms' }[
        c.mode
      ]
    : '性能矩阵'
export const states = {
  completed: '已完成',
  stopped: '已停止',
  stopping: '收尾中',
  running: '运行中',
  failed: '失败',
  interrupted: '已中断',
}
export const pretty = (k: string) =>
  ({ t1: 'T1-10Lx256D', t512: 'T1-512Dx15L', bt3: 'BT3', bt4: 'BT4', sf: 'Stockfish 19', human: '人类' })[
    k
  ] || k
export const short = (k: string) =>
  ({ t1: 'T1 · 256', t512: 'T1 · 512', bt3: 'BT3', bt4: 'BT4', sf: 'SF 19' })[k] || k
export async function api(path: string, body?: any) {
  const r = await fetch(
    '/api/' + path,
    body === undefined
      ? {}
      : { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) },
  )
  const t = await r.text()
  let d
  try {
    d = JSON.parse(t)
  } catch {
    throw Error(t.slice(0, 200))
  }
  if (!r.ok) throw Error(String(d.detail || r.status))
  return d
}
export function stored(key: string, init: any) {
  const [v, set] = useState<any>(() => {
    try {
      return JSON.parse(localStorage.getItem(key)!) ?? init
    } catch {
      return init
    }
  })
  useEffect(() => {
    try {
      localStorage.setItem(key, JSON.stringify(v))
    } catch {}
  }, [key, v])
  return [v, set] as const
}
export function Field({ title, children, wide = false }: any) {
  return (
    <label className={wide ? 'field wide' : 'field'}>
      <span>{title}</span>
      {children}
    </label>
  )
}
export function NumberBox({ value, onChange, min = 1, max = 5000000, step = 1 }: any) {
  return (
    <input
      type="number"
      value={value ?? ''}
      min={min}
      max={max}
      step={step}
      onChange={(e) => onChange(e.target.value === '' ? '' : Number(e.target.value))}
    />
  )
}
export function Player({ value, onChange, human = false }: any) {
  const { s } = useLab()
  return (
    <select value={value} onChange={(e) => onChange(e.target.value)}>
      {human && <option value="human">人类</option>}
      {s.models.map((m) => (
        <option key={m.id} disabled={m.test !== 'ok'} value={m.id}>
          {m.name}
        </option>
      ))}
      <option value="sf">Stockfish {s.engines.stockfish.version}</option>
    </select>
  )
}
export function Budget({ v, set, clock = false }: any) {
  const update = (k: string, x: any) => set({ ...v, [k]: x })
  return (
    <>
      <Field title="搜索限制">
        <select
          value={v.mode}
          onChange={(e) => {
            const mode = e.target.value
            set({ ...v, mode, budget: { nodes: 400, movetime: 500, depth: 8, clock: 30000 }[mode] })
          }}
        >
          {Object.entries(modes)
            .filter(([k]) => clock || k !== 'clock')
            .map(([k, title]) => (
              <option key={k} value={k}>
                {title}
              </option>
            ))}
        </select>
      </Field>
      <Field title={{ nodes: '节点数', movetime: '每步毫秒', clock: '每方毫秒', depth: '深度' }[v.mode]}>
        <NumberBox value={v.budget} onChange={(x) => update('budget', x)} />
      </Field>
      {v.mode === 'clock' && (
        <Field title="每步加时 (ms)">
          <NumberBox min={0} value={v.increment || 0} onChange={(x) => update('increment', x)} />
        </Field>
      )}
    </>
  )
}
export function Card({ title, extra, children, cls = '' }: any) {
  return (
    <section className={'panel ' + cls}>
      {title && (
        <header className="panel-head">
          <h3>{title}</h3>
          {extra}
        </header>
      )}
      {children}
    </section>
  )
}
export function Tag({ ok = true, children }: any) {
  return (
    <span className={'tag ' + (ok ? '' : 'muted')}>
      <i />
      {children}
    </span>
  )
}
export function Empty({ msg = na }: any) {
  return (
    <div className="empty">
      <Box size={23} strokeWidth={1.4} />
      {msg}
    </div>
  )
}
export function Pairs({ items }: any) {
  return (
    <dl className="pairs">
      {items.map(([a, b], i) => (
        <div key={i}>
          <dt>{a}</dt>
          <dd>{b ?? na}</dd>
        </div>
      ))}
    </dl>
  )
}
export function Chart({ opt, height = 240, empty = false }: any) {
  const ref = useRef<HTMLDivElement>(null),
    inst = useRef<any>(null)
  useEffect(() => {
    if (!ref.current || empty) return
    const c = chart.init(ref.current, undefined, { renderer: 'canvas' })
    inst.current = c
    const obs = new ResizeObserver(() => c.resize())
    obs.observe(ref.current)
    return () => {
      obs.disconnect()
      c.dispose()
      inst.current = null
    }
  }, [empty])
  useEffect(() => {
    if (inst.current && opt)
      inst.current.setOption(
        {
          animation: false,
          color: colors,
          grid: { top: 24, left: 56, right: 28, bottom: 36 },
          tooltip: {
            trigger: 'axis',
            renderMode: 'richText',
            backgroundColor: '#1d2631',
            borderColor: '#344255',
            textStyle: { color: '#eff3f9', fontSize: 12 },
          },
          textStyle: {
            color: '#8895a7',
            fontFamily: 'Segoe UI, Microsoft YaHei UI, sans-serif',
            fontSize: 11,
          },
          ...opt,
        },
        true,
      )
  }, [opt, empty])
  return empty ? <Empty /> : <div style={{ height, width: '100%', minWidth: 0 }} ref={ref} />
}
export const axis = {
  axisLine: { show: false },
  axisTick: { show: false },
  splitLine: { lineStyle: { color: '#27303a', type: 'dashed' } },
  axisLabel: { color: '#8a99ac', fontSize: 11, hideOverlap: true },
}
export const xy = (labels: any, series: any, y: any = {}, other: any = {}) => ({
  xAxis: { ...axis, type: 'category', data: labels, splitLine: { show: false } },
  yAxis: { ...axis, type: 'value', ...y },
  series,
  ...other,
})
export function Modal({ title, onClose, children }: any) {
  useEffect(() => {
    const f = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose()
    }
    window.addEventListener('keydown', f)
    return () => window.removeEventListener('keydown', f)
  }, [])
  return (
    <div
      className="shade"
      onMouseDown={(e) => {
        if (e.target === e.currentTarget) onClose()
      }}
    >
      <div className="modal" role="dialog" aria-label={title}>
        <header className="panel-head">
          <h3>{title}</h3>
          <button onClick={onClose} className="icon" title="关闭">
            <X />
          </button>
        </header>
        {children}
      </div>
    </div>
  )
}
export function Experiments({ runs, compact = false }: any) {
  const { inspect, name } = useLab()
  if (!runs.length) return <Empty msg="暂无实验记录" />
  return (
    <div className="scroll">
      <table>
        <thead>
          <tr>
            <th>实验</th>
            <th>预算</th>
            <th>进度</th>
            <th>结果 · A 胜 / 和 / 负</th>
            {!compact && <th>开始时间</th>}
            <th>状态</th>
            <th />
          </tr>
        </thead>
        <tbody>
          {runs.map((r) => (
            <tr key={r.id} className="click" onClick={() => inspect(r.id)}>
              <td>
                <b>
                  {r.kind === 'arena'
                    ? name(r.settings.a) + '  vs  ' + name(r.settings.b)
                    : '性能评测 · ' + r.settings.models.length + ' 个模型'}
                </b>
              </td>
              <td>{label(r.settings)}</td>
              <td>
                {r.progress} / {r.total}
              </td>
              <td>{r.result?.n ? r.result.w + ' / ' + r.result.d + ' / ' + r.result.l : '—'}</td>
              {!compact && <td>{r.started.slice(5, 16).replace('T', ' ')}</td>}
              <td>
                <Tag ok={r.status === 'completed' && !r.errors?.length}>
                  {states[r.status]}
                  {r.errors?.length ? ' · ' + r.errors.length + ' 项异常' : ''}
                </Tag>
              </td>
              <td>
                <ChevronRight size={15} />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
export function Record({ id }: any) {
  const { s, inspect, notify, refresh, go } = useLab()
  const [file, F] = useState('metadata.json'),
    [txt, T] = useState('')
  const r = s.runs.find((x) => x.id === id)
  const dir = '/api/files/' + id + '/'
  useEffect(() => {
    let show = true
    T('正在读取…')
    fetch(dir + file)
      .then((x) => x.text())
      .then((t) => {
        if (show)
          T(
            t.slice(0, 180000) + (t.length > 180000 ? '\n仅预览前 180,000 字符，下载可查看完整文件' : '') ||
              '本实验无此类数据',
          )
      })
      .catch((e) => notify(e.message))
    return () => {
      show = false
    }
  }, [file, id])
  return (
    <Modal title={'实验记录 · ' + id} onClose={() => inspect('')}>
      <div className="body stack">
        {r?.errors?.length > 0 && <p className="warn">{r.errors.join(' · ')}</p>}
        {r?.kind === 'arena' && r.result.n > 0 && (
          <div className="hint">
            A 方得分率 {pct(r.result.score)}　相对 Elo {elo(r.result.elo)}　95% 区间 [{elo(r.result.lo)},{' '}
            {elo(r.result.hi)}]　{r.result.clusters} 个独立开局组
          </div>
        )}
        <div className="row wrap">
          {s.files.map((f) => (
            <button key={f} className={file === f ? 'soft' : ''} onClick={() => F(f)}>
              {f}
            </button>
          ))}
        </div>
        <pre>{txt}</pre>
        <div className="row wrap">
          <a className="btn primary" href={dir + file + '?download=true'} download>
            <Download />
            下载 {file}
          </a>
          {r?.kind === 'arena' && r.progress > 0 && (
            <button
              onClick={async () => {
                try {
                  const g = await api('import', { text: await (await fetch(dir + 'match.pgn')).text() })
                  sessionStorage.setItem('load-pgn', JSON.stringify(g))
                  inspect('')
                  go('play')
                } catch (e) {
                  notify(e.message)
                }
              }}
            >
              <FolderOpen />
              棋谱回放
            </button>
          )}
          {r?.resumable && (
            <button
              onClick={async () => {
                try {
                  await api('run/resume', { id })
                  inspect('')
                  refresh()
                  go(r.kind)
                } catch (e) {
                  notify(e.message)
                }
              }}
            >
              <RotateCcw />
              校验并继续
            </button>
          )}
        </div>
      </div>
    </Modal>
  )
}
