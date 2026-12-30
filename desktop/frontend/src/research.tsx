import React, { useState, useEffect, useMemo } from 'react'
import {
  Play,
  Square,
  FlaskConical,
  ChevronDown,
  ArrowRight,
  RefreshCw,
  Settings2,
  Download,
  FileText,
  Activity,
} from 'lucide-react'
import {
  Card,
  api,
  Budget,
  Field,
  NumberBox,
  Player,
  Empty,
  num,
  metric,
  cp,
  pct,
  elo,
  stored,
  Tag,
  Chart,
  xy,
  axis,
  label,
  colors,
  useLab,
  Experiments,
  na,
  short,
  pretty,
  states,
  Pairs,
} from './ui'
import { Board } from './board'

function Preset({ v, set }: any) {
  return (
    <Field title="UCI 搜索预设" wide>
      <select
        value={v.mode === 'clock' ? 'native' : v.preset}
        disabled={v.mode === 'clock'}
        onChange={(e) => set({ ...v, preset: e.target.value })}
      >
        <option value="controlled">受控预算 · 零预留，关闭 Lc0 智能剪枝</option>
        <option value="native">引擎原生计时与剪枝</option>
      </select>
    </Field>
  )
}
function Numeric({ v, set, items }: any) {
  return items.map(([key, title, min = 1, max = 100000]) => (
    <Field key={key} title={title}>
      <NumberBox value={v[key]} min={min} max={max} onChange={(x) => set({ ...v, [key]: x })} />
    </Field>
  ))
}
function Running({ task }: any) {
  const { notify, refresh } = useLab()
  async function stop(force = false) {
    try {
      await api('stop', { id: task.id, force })
      refresh()
    } catch (e) {
      notify(e.message)
    }
  }
  return (
    <div className="stack">
      <div className="split">
        <Tag>{states[task.status]}</Tag>
        <b>
          {task.progress} / {task.total}
        </b>
      </div>
      <div className="bar">
        <i style={{ width: (task.progress * 100) / task.total + '%' }} />
      </div>
      <span className="sub">{task.info}</span>
      <div className="row wrap">
        <button onClick={() => stop()} disabled={task.status === 'stopping'}>
          <Square />
          完成本批后停止
        </button>
        <button
          className="danger"
          onClick={() => {
            if (confirm('强制中断会保留已结束的结果，但该实验无法续跑。')) stop(true)
          }}
        >
          立即中断
        </button>
      </div>
    </div>
  )
}
function Watch({ task }: any) {
  const [choice, choose] = useState('')
  const ids = Object.keys(task.live),
    t = task.live[choice] || task.live[ids[0]]
  if (!task.settings.watch)
    return (
      <Card title="批量评测">
        <div className="body">
          <Running task={task} />
        </div>
      </Card>
    )
  return (
    <Card
      title="实时观战"
      extra={
        ids.length > 1 ? (
          <select value={choice} onChange={(e) => choose(e.target.value)}>
            {ids.map((i) => (
              <option key={i} value={i}>
                对局 {i}
              </option>
            ))}
          </select>
        ) : (
          <Tag>LIVE</Tag>
        )
      }
    >
      {t ? (
        <div className="watch body">
          <Board v={t} />
          <div className="stack">
            {['white', 'black'].map((k) => {
              const e = t[k]
              return (
                <div key={k} className="think">
                  <div className="row">
                    <span className={'pawn ' + k} />
                    <b>{t[k === 'white' ? 'whiteName' : 'blackName'] || e?.engine}</b>
                  </div>
                  <Pairs
                    items={[
                      [k === 'white' ? '白方' : '黑方', e?.move || e?.pv?.[0]],
                      ['白方评估', cp(e?.score)],
                      ['深度', e?.depth],
                      ['节点', num(e?.nodes)],
                      ['NPS', num(e?.nps)],
                      ['用时', metric(e?.time_ms, ' ms')],
                    ]}
                  />
                  <small>PV　{e?.pv?.slice(0, 8).join(' ') || '—'}</small>
                </div>
              )
            })}
          </div>
        </div>
      ) : (
        <Empty msg="正在准备配对对局" />
      )}
    </Card>
  )
}
export function Arena() {
  const { s, name, prefs, refresh, notify, inspect } = useLab()
  const [v, set] = stored('arena-2', {
    a: 't1',
    b: 't512',
    games: 2,
    mode: 'nodes',
    budget: 100,
    paired: true,
    watch: true,
    seed: prefs.seed,
    concurrency: 1,
    threads: prefs.threads,
    batch: prefs.batch,
    book: 'classic.epd',
    gpu_slots: 2,
    margin: 100,
    hash: 32,
    cache: 50000,
    maxmoves: 0,
    increment: 0,
    preset: 'controlled',
    options_a: '{}',
    options_b: '{}',
  })
  const [pending, send] = useState(false)
  const active = s.active?.kind === 'arena' ? s.active : null
  const records = s.runs.filter((r) => r.kind === 'arena')
  const r = active || records[0]
  const p = r?.result || {}
  async function begin() {
    send(true)
    try {
      await api('run/arena', {
        ...v,
        options_a: JSON.parse(v.options_a),
        options_b: JSON.parse(v.options_b),
      })
      await refresh()
    } catch (e) {
      notify(e.message)
    } finally {
      send(false)
    }
  }
  return (
    <div className="two research">
      <div className="stack">
        <Card title="对战配置" extra={<span className="sub">Fastchess</span>}>
          <div className="body stack">
            <fieldset disabled={!!active || pending}>
              <div className="form">
                {['a', 'b'].map((k) => (
                  <Field title={'引擎 ' + k.toUpperCase()} key={k}>
                    <Player value={v[k]} onChange={(x) => set({ ...v, [k]: x })} />
                  </Field>
                ))}
                <Budget v={v} set={set} clock />
                <Numeric
                  v={v}
                  set={set}
                  items={[
                    ['games', '总局数'],
                    ['concurrency', '并行局数', 1, 12],
                  ]}
                />
                <Field title="开局库">
                  <select value={v.book} onChange={(e) => set({ ...v, book: e.target.value })}>
                    {s.books.map((x) => (
                      <option key={x}>{x}</option>
                    ))}
                  </select>
                </Field>
                <Numeric v={v} set={set} items={[['seed', '开局种子', 0, 2147483647]]} />
                <Preset v={v} set={set} />
              </div>
              <label className="row checkline">
                <input
                  type="checkbox"
                  checked={v.paired}
                  onChange={(e) => set({ ...v, paired: e.target.checked })}
                />
                配对开局，交换先后手
              </label>
              <div className="switch">
                {[true, false].map((flag, i) => (
                  <button
                    key={i}
                    className={v.watch === flag ? 'selected' : ''}
                    onClick={() => set({ ...v, watch: flag })}
                  >
                    {flag ? '实时观战' : '批量评测'}
                  </button>
                ))}
              </div>
              <details>
                <summary>资源限制与 UCI 参数</summary>
                <div className="form">
                  <Numeric
                    v={v}
                    set={set}
                    items={[
                      ['threads', '每个引擎线程', 1, 16],
                      ['batch', 'Lc0 Minibatch', 1, 128],
                      ['gpu_slots', 'GPU 进程上限', 1, 8],
                      ['hash', 'Stockfish Hash (MiB)', 1, 1024],
                      ['cache', 'Lc0 NN 缓存', 1000, 500000],
                      ['margin', '容时 (ms)', 0, 10000],
                      ['maxmoves', '判和回合数 · 0 关闭', 0, 500],
                    ]}
                  />
                  {['options_a', 'options_b'].map((k, i) => (
                    <Field title={['A · UCI JSON', 'B · UCI JSON'][i]} key={k} wide>
                      <textarea
                        value={v[k]}
                        rows={2}
                        onChange={(e) => set({ ...v, [k]: e.target.value })}
                      />
                    </Field>
                  ))}
                </div>
                <p className="sub">可用参数按引擎支持情况生效。{s.tuning.join(' · ')}</p>
              </details>
            </fieldset>
            {active ? (
              <Running task={active} />
            ) : (
              <button
                className="primary full"
                disabled={pending || !!s.active || s.searching}
                onClick={begin}
              >
                <Play />
                {pending ? '正在校验权重…' : '开始实验'}
              </button>
            )}
            <small>
              GPU
              限制作用于进程数和批量上限。实时模式每批运行一组并发开局，批量模式每批最多四组。停止后可在记录中继续。
            </small>
          </div>
        </Card>
      </div>
      <div className="stack">
        {active?.settings.watch && <Watch task={active} />}
        <Card
          title={active ? '实时统计' : '最近一次对战'}
          extra={
            r && (
              <button className="text" onClick={() => inspect(r.id)}>
                查看文件 <ArrowRight />
              </button>
            )
          }
        >
          {!r ? (
            <Empty />
          ) : (
            <div className="body stack">
              <div className="versus">
                <div>
                  <small>引擎 A</small>
                  <strong>{name(r.settings.a)}</strong>
                </div>
                <span>VS</span>
                <div>
                  <small>引擎 B</small>
                  <strong>{name(r.settings.b)}</strong>
                </div>
              </div>
              <div className="split sub">
                <span>
                  {label(r.settings)} · {r.settings.paired ? '换色' : '固定颜色'}
                </span>
                <span>
                  {r.progress} / {r.total} 局
                </span>
              </div>
              <div className="readouts">
                <div>
                  <small>A 方胜 / 和 / 负</small>
                  <strong>
                    {p.w ?? 0} / {p.d ?? 0} / {p.l ?? 0}
                  </strong>
                </div>
                <div>
                  <small>得分率</small>
                  <strong>{pct(p.score)}</strong>
                </div>
                <div>
                  <small>相对 Elo</small>
                  <strong>{elo(p.elo)}</strong>
                </div>
              </div>
              <div className="wdl">
                {p.n
                  ? [p.w, p.d, p.l].map((x, i) => (
                      <i
                        key={i}
                        style={{
                          width: (x / p.n) * 100 + '%',
                          background: [colors[0], '#798598', colors[3]][i],
                        }}
                      />
                    ))
                  : null}
              </div>
              <div className="stats-grid">
                <Pairs
                  items={[
                    ['95% 置信区间', p.n ? '[' + elo(p.lo) + ', ' + elo(p.hi) + ']' : na],
                    ['A 胜率', pct(p.win)],
                    ['A 执白胜率', pct(p.white)],
                    ['A 执黑胜率', pct(p.black)],
                    ['独立开局组', p.clusters],
                  ]}
                />
                <Pairs
                  items={[
                    ['平均局长', metric(p.moves, ' 回合')],
                    ['平均每步耗时', metric(p.time, ' ms')],
                    ['平均搜索 NPS', num(p.nps)],
                    ['超时 / 非法', (p.timeouts || 0) + ' / ' + (p.illegal || 0)],
                    ['掉线或停滞', p.crashes ?? 0],
                  ]}
                />
              </div>
              {r.errors?.length > 0 && <p className="warn">{r.errors.join(' ')}</p>}
              <small>
                按 A 方得分计算，平局计半分。95% 区间按开局分组，同一 FEN
                一起估计。全胜或全负时点估计无有限值。局长及耗时为双方合计统计。
              </small>
            </div>
          )}
        </Card>
        <Card title="对战记录">
          <Experiments runs={records.slice(0, 8)} compact />
        </Card>
      </div>
    </div>
  )
}

function useResults() {
  const { s, notify } = useLab()
  const [query, Q] = useState({ group: '', ref: '', offset: '0', bench: '' }),
    [a, update] = useState<any>(null)
  const sig = s.runs.map((x) => x.id + x.status).join()
  useEffect(() => {
    let ok = true
    api(
      'analytics?' +
        new URLSearchParams({ ...query, offset: String(Math.round(Number(query.offset) || 0)) }),
    )
      .then((data) => {
        if (ok) update(data)
      })
      .catch((e) => notify(e.message))
    return () => {
      ok = false
    }
  }, [sig, query])
  return { a, query, Q }
}
const bar = (data: any[], name: string) => ({
  name,
  type: 'bar',
  barMaxWidth: 36,
  data: data.map((value, i) => ({
    value,
    itemStyle: { color: colors[i % 6], borderRadius: [4, 4, 0, 0] },
  })),
})
function selector(a: any, query: any, Q: any) {
  return (
    <select
      title="性能实验"
      value={a.benchmark || ''}
      onChange={(e) => Q({ ...query, bench: e.target.value })}
    >
      {a.benchmarks.map((x) => (
        <option key={x}>{x}</option>
      ))}
    </select>
  )
}
export function Benchmark() {
  const { s, prefs, refresh, notify, name, inspect } = useLab()
  const { a, query, Q } = useResults()
  const [v, set] = stored('benchmark-2', {
    ...s.defaults,
    nodes: s.defaults.nodes.join(', '),
    movetime: s.defaults.movetime.join(', '),
    threads: prefs.threads,
    batch: prefs.batch,
    fen: '',
    preset: 'controlled',
  })
  const [pending, P] = useState(false)
  const task = s.active?.kind === 'benchmark' ? s.active : null
  const rows = a?.bench || [],
    keys = Array.from(new Set<string>(rows.map((x) => x.model))),
    [selected, D] = useState('nodes:800')
  const labels = keys.map(short)
  const points = Array.from(new Set<string>(rows.map((r) => r.mode + ':' + r.budget)))
  const point = points.includes(selected) ? selected : points[0]
  function values(k: string) {
    return keys.map((id) => {
      const vals = rows
        .filter((x) => x.model === id && x.mode + ':' + x.budget === point && x[k] != null)
        .map((x) => x[k])
      return vals.length ? Math.round(vals.reduce((a, b) => a + b) / vals.length) : null
    })
  }
  const parse = (x) =>
    x.trim()
      ? x
          .trim()
          .split(/[,，\s]+/)
          .map(Number)
      : []
  async function begin() {
    P(true)
    try {
      await api('run/benchmark', { ...v, nodes: parse(v.nodes), movetime: parse(v.movetime) })
      Q({ ...query, bench: '' })
      await refresh()
    } catch (e) {
      notify(e.message)
    } finally {
      P(false)
    }
  }
  return (
    <div className="stack">
      <div className="two research">
        <Card title="测试矩阵" extra={<FlaskConical />}>
          <div className="body stack">
            <div className="checkboxes">
              {s.models.map((m) => (
                <label key={m.id} className="row">
                  <input
                    type="checkbox"
                    checked={v.models.includes(m.id)}
                    onChange={(e) =>
                      set({
                        ...v,
                        models: e.target.checked ? [...v.models, m.id] : v.models.filter((x) => x !== m.id),
                      })
                    }
                  />
                  {m.name}
                </label>
              ))}
            </div>
            {['nodes', 'movetime', 'fen'].map((k, i) => (
              <Field key={k} title={['节点预算 · nodes', '时间预算 · 毫秒', 'FEN · 留空为初始局面'][i]}>
                <input value={v[k]} onChange={(e) => set({ ...v, [k]: e.target.value })} />
              </Field>
            ))}
            <div className="form">
              <Numeric
                v={v}
                set={set}
                items={[
                  ['repeats', '重复次数', 1, 100],
                  ['threads', '线程数', 1, 16],
                  ['batch', 'Minibatch', 1, 128],
                ]}
              />
              <Preset v={v} set={set} />
            </div>
            {task ? (
              <Running task={task} />
            ) : (
              <button
                className="primary full"
                onClick={begin}
                disabled={pending || !!s.active || s.searching}
              >
                <Play />
                运行 {v.models.length * (parse(v.nodes).length + parse(v.movetime).length) * v.repeats}{' '}
                个测试点
              </button>
            )}
            <small>
              每个模型冷启动后先搜索 128 节点预热。每次测量重置棋局，记录真实节点。NPS 为搜索速度。显存和
              GPU 为整卡读数，极短任务可能没有采样。
            </small>
          </div>
        </Card>
        <div className="stack">
          <Card title="性能对比" extra={a?.benchmark && selector(a, query, Q)}>
            {a?.benchmark ? (
              <div className="body split wrap">
                <span className="sub">
                  {s.runs.find((r) => r.id === a.benchmark)?.settings.preset === 'controlled'
                    ? '受控预算'
                    : '原生预设'}{' '}
                  · 同一测试点
                </span>
                <select value={point} onChange={(e) => D(e.target.value)}>
                  {points.map((x) => (
                    <option key={x} value={x}>
                      {label({ mode: x.split(':')[0], budget: x.split(':')[1] })}
                    </option>
                  ))}
                </select>
                <button className="text" onClick={() => inspect(a.benchmark)}>
                  查看原始文件
                </button>
              </div>
            ) : (
              <Empty />
            )}
          </Card>
          <div className="two">
            {[
              ['搜索 NPS', 'nps'],
              ['整卡峰值 · MiB', 'peak_vram'],
              ['响应时间 · ms', 'elapsed_ms'],
              ['首次加载 · ms', 'load_ms'],
            ].map(([t, k]) => (
              <Card title={t} key={k}>
                <Chart
                  height={186}
                  empty={!values(k).some((x) => x != null)}
                  opt={xy(
                    labels,
                    [bar(values(k), t)],
                    {},
                    { grid: { left: 49, top: 10, right: 14, bottom: 35 } },
                  )}
                />
              </Card>
            ))}
          </div>
        </div>
      </div>
      <Card title="逐次测量" extra={<span className="sub">{rows.length} 条 · 时间单位为毫秒</span>}>
        <div className="scroll bounded">
          <table>
            <thead>
              <tr>
                {[
                  '模型',
                  '预算',
                  '次数',
                  '实际节点',
                  'NPS',
                  '响应',
                  '加载',
                  '平均 MiB',
                  '峰值 MiB',
                  'GPU %',
                  'CPU %',
                  '最佳着法',
                ].map((x) => (
                  <th key={x}>{x}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((r, i) => (
                <tr key={i}>
                  <td>{name(r.model)}</td>
                  <td>{label(r)}</td>
                  <td>{r.trial}</td>
                  {['nodes', 'nps', 'elapsed_ms', 'load_ms', 'avg_vram', 'peak_vram', 'gpu', 'cpu'].map(
                    (k) => (
                      <td key={k}>{num(r[k], 1)}</td>
                    ),
                  )}
                  <td>{r.best}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
      <div className="hint">
        棋力数据由竞技场对局产生。切换至棋力排行，可在相同参照、相同设置下比较不同搜索预算与相对 Elo。
      </div>
    </div>
  )
}
function Curve({ a, mode, ids }: any) {
  const pts = a.curves.filter((x) => x.mode === mode)
  const xs = Array.from(new Set<number>(pts.map((p) => p.budget))).sort((a, b) => a - b)
  return (
    <Card
      title={mode === 'nodes' ? '节点预算与 Elo' : '每步时间与 Elo · ms'}
      extra={<small>{xs.length} 档</small>}
    >
      <Chart
        empty={!xs.length}
        opt={xy(
          xs.map(String),
          ids.map((id) => ({
            type: 'line',
            symbolSize: 8,
            name: short(id),
            data: xs.map((x) => pts.find((p) => p.budget === x && p.id === id)?.elo ?? null),
          })),
          { scale: true },
          {
            legend: { textStyle: { color: '#abb6c6' }, itemWidth: 12 },
            grid: { left: 56, right: 30, bottom: 35, top: 42 },
          },
        )}
      />
    </Card>
  )
}
export function Ranking() {
  const { a, query, Q } = useResults(),
    { name, inspect } = useLab()
  if (!a?.group)
    return (
      <Card>
        <Empty msg="暂无同条件对局数据" />
      </Card>
    )
  const cur = a.conditions.find((c) => c.id === a.group),
    rows = a.ranking,
    ids = rows.map((x) => x.id),
    labels = ids.map(short)
  const scatter = (k: string) =>
    rows.map((r, i) => ({
      type: 'scatter',
      symbolSize: 12,
      name: labels[i],
      label: { show: true, position: 'top', formatter: labels[i], color: '#ccd6e5' },
      data: typeof r[k] === 'number' ? [[+(r[k] / (k === 'parameters' ? 1e6 : 1)).toFixed(2), r.elo]] : [],
    }))
  const opts = (series: any) => ({
    tooltip: { trigger: 'item', renderMode: 'richText' },
    xAxis: { ...axis, type: 'value', scale: true },
    yAxis: { ...axis, type: 'value', scale: true },
    series,
    grid: { top: 45, right: 50, left: 55, bottom: 32 },
  })
  const pts = rows.filter((r) => r.ms != null).sort((a, b) => a.ms - b.ms || b.elo - a.elo)
  const frontier = pts
    .filter((r, i) => !pts.slice(0, i).some((x) => x.elo >= r.elo))
    .map((x) => [x.ms, x.elo])
  return (
    <div className="stack">
      <Card title="本地相对 Elo" extra={<Tag>Bradley–Terry</Tag>}>
        <div className="body stack">
          <div className="filters">
            <Field title="实验条件">
              <select value={a.group} onChange={(e) => Q({ ...query, group: e.target.value, ref: '' })}>
                {a.conditions.map((c) => (
                  <option key={c.id} value={c.id}>
                    {label(c.settings)} · {c.settings.preset === 'controlled' ? '受控' : '原生'} · {c.n} 局
                    · {c.settings.max_batch || 32} 容量 · {c.id.slice(0, 6)}
                    {c.failed ? ' · 含异常' : ''}
                  </option>
                ))}
              </select>
            </Field>
            <Field title="零分参考">
              <select value={a.ref} onChange={(e) => Q({ ...query, ref: e.target.value })}>
                {cur.participants.map((x) => (
                  <option key={x} value={x}>
                    {name(x)}
                  </option>
                ))}
              </select>
            </Field>
            <Field title="平移参考分">
              <NumberBox
                value={query.offset}
                min={-10000}
                max={10000}
                onChange={(x) => Q({ ...query, offset: String(x) })}
              />
            </Field>
            <Field title="匹配显存的性能记录">{selector(a, query, Q)}</Field>
          </div>
          <div className="row wrap sub">
            {cur.hardware.gpu} · {cur.settings.threads} 线程 · {cur.settings.book} · 种子{' '}
            {cur.settings.seed} · {cur.settings.concurrency} 路并发
            {cur.ids.map((id) => (
              <button className="text" key={id} onClick={() => inspect(id)}>
                {id.slice(-6)} ↗
              </button>
            ))}
          </div>
          {cur.failed > 0 && (
            <span className="warn">包含 {cur.failed} 组中断或有异常的记录，请查阅日志。</span>
          )}
          {a.unconnected.length > 0 && (
            <span className="warn">未连通参考模型，暂无法估计 {a.unconnected.map(name).join('、')}</span>
          )}
        </div>
        <div className="scroll">
          <table>
            <thead>
              <tr>
                {[
                  '模型',
                  '相对 Elo',
                  '95% 区间',
                  '平移后',
                  '局数',
                  '胜 / 和 / 负',
                  '得分率',
                  '参数量',
                  '搜索 NPS',
                  '峰值 MiB',
                ].map((x) => (
                  <th key={x}>{x}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((p) => (
                <tr key={p.id}>
                  <td>
                    <b>{name(p.id)}</b>
                    {a.ref === p.id && <small>　基准</small>}
                  </td>
                  <td className="green">{elo(p.elo)}</td>
                  <td>{p.lo == null ? na : '[' + elo(p.lo) + ', ' + elo(p.hi) + ']'}</td>
                  <td>{num(p.shifted, 1)}</td>
                  <td>{p.n}</td>
                  <td>
                    {p.w} / {p.d} / {p.l}
                  </td>
                  <td>{pct(p.score)}</td>
                  <td>{typeof p.parameters === 'number' ? (p.parameters / 1e6).toFixed(1) + ' M' : '—'}</td>
                  <td>{num(p.nps)}</td>
                  <td>{num(p.peak)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <div className="body">
          <small>
            仅代表所选环境内的相对强度。平移分只更改零点，与 FIDE
            和公共引擎榜无换算关系。和棋各计半分，每组对手各加半个伪胜以稳定小样本。区间按开局分组并校正多重比较。NPS
            为比赛搜索速度，显存取匹配的独立性能测试。
          </small>
        </div>
      </Card>
      <div className="two">
        <Card title="相对 Elo 对比">
          <Chart
            opt={xy(labels, [
              bar(
                rows.map((x) => x.elo),
                '相对 Elo',
              ),
            ])}
          />
        </Card>
        <Card title="参数量与 Elo · 百万参数">
          <Chart
            opt={opts(scatter('parameters'))}
            empty={!rows.some((x) => typeof x.parameters === 'number')}
          />
        </Card>
        {['nodes', 'movetime'].map((mode) => (
          <Curve key={mode} a={a} ids={ids} mode={mode} />
        ))}
        <Card title="胜平负分布">
          <Chart
            opt={xy(
              labels,
              ['w', 'd', 'l'].map((k, i) => ({
                name: ['胜', '和', '负'][i],
                stack: 'wdl',
                type: 'bar',
                barMaxWidth: 40,
                color: [colors[0], '#677489', colors[3]][i],
                data: rows.map((x) => x[k]),
              })),
              { minInterval: 1 },
            )}
          />
        </Card>
        <Card title="两两胜率 · 行对列 (%)">
          <Chart
            opt={{
              grid: { left: 86, right: 30, top: 20, bottom: 38 },
              tooltip: { trigger: 'item', renderMode: 'richText' },
              xAxis: { type: 'category', data: labels },
              yAxis: { type: 'category', data: labels, inverse: true },
              visualMap: {
                min: 0,
                max: 100,
                dimension: 2,
                show: false,
                inRange: { color: ['#28323e', '#205c59', '#19a683'] },
              },
              series: [
                {
                  type: 'heatmap',
                  data: a.heat,
                  label: { show: true, color: '#fff', formatter: (p) => p.data[2] + '%' },
                },
              ],
            }}
          />
        </Card>
        <Card title="Pareto 前沿 · 每步耗时 (ms) 与 Elo">
          <Chart
            opt={opts([
              ...scatter('ms'),
              {
                type: 'line',
                data: frontier,
                showSymbol: false,
                lineStyle: { type: 'dashed', color: colors[0] },
              },
            ])}
          />
        </Card>
        <Card title="如何阅读这些数据">
          <div className="body stack sub">
            <p>
              每个点表示指定预算下的本地比赛结果。成本取双方各自实际走子的平均时间，越靠左、越靠上越好。
            </p>
            <p>
              曲线仅连接同一组模型、硬件与设置下的不同预算。单个预算只显示点。固定节点的比赛不能保证双方消耗相同算力。
            </p>
            <p>样本少时，平滑后的榜单分数与双模型直接换算值可能不同。请先检查配对数量和区间宽度。</p>
          </div>
        </Card>
      </div>
    </div>
  )
}
