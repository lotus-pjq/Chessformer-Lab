import React, { useState, useRef, useEffect } from 'react'
import {
  ArrowLeftRight,
  Undo2,
  RotateCcw,
  ChevronFirst,
  ChevronLeft,
  ChevronRight,
  ChevronLast,
  Pause,
  Play,
  FileInput,
  Download,
  Search,
  FlipVertical2,
  X,
  ArrowRight,
  Check,
  Square,
} from 'lucide-react'
import {
  api,
  Card,
  Field,
  NumberBox,
  Player,
  Chart,
  xy,
  cp,
  metric,
  stored,
  useLab,
  Modal,
  na,
  Empty,
  Tag,
  colors,
  label,
  Budget,
  num,
  pretty,
  Data,
} from './ui'
export const start = 'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1'
const blank = { fen: start, moves: [], cursor: 0 }
const files = 'abcdefgh'
function key(piece: string) {
  return (piece.toUpperCase() === piece ? 'w' : 'b') + piece.toUpperCase()
}
function coords(s: string, flip: boolean) {
  const x = files.indexOf(s[0]),
    y = 8 - Number(s[1])
  return flip ? [7 - x, 7 - y] : [x, y]
}
function grid(fen: string) {
  return fen
    .split(' ')[0]
    .replaceAll('/', '')
    .replace(/[1-8]/g, (n) => ' '.repeat(+n))
    .split('')
}
export function Board({ v, flip = false, move, arrows = [], interactive = false }: any) {
  const [pick, P] = useState(''),
    [promotion, Promote] = useState<string[]>([]),
    [drag, D] = useState<any>(null)
  const el = useRef<HTMLDivElement>(null),
    track = useRef<any>(null),
    uid = React.useId().replaceAll(':', '')
  const arr = grid(v.fen),
    legal = v.legal || []
  useEffect(() => {
    P('')
    Promote([])
    D(null)
    track.current = null
  }, [v.fen, interactive, flip])
  function drop(s: string, from = pick) {
    if (!interactive) return
    const valid = legal.filter((m) => m.startsWith(from + s))
    if (from && valid.length) {
      P('')
      if (valid.length > 1) Promote(valid)
      else move(valid[0])
      return
    }
    P(s !== from && legal.some((m) => m.startsWith(s)) ? s : '')
  }
  function hit(e: any) {
    const r = el.current!.getBoundingClientRect(),
      x = Math.floor((8 * (e.clientX - r.left)) / r.width),
      y = Math.floor((8 * (e.clientY - r.top)) / r.height)
    return x >= 0 && y >= 0 && x < 8 && y < 8 ? files[flip ? 7 - x : x] + (flip ? y + 1 : 8 - y) : ''
  }
  function down(e: any) {
    if (!interactive || e.button !== 0 || promotion.length) return
    const s = hit(e)
    e.preventDefault()
    el.current!.setPointerCapture(e.pointerId)
    track.current = { s, x: e.clientX, y: e.clientY, can: legal.some((m) => m.startsWith(s)) }
  }
  function moving(e: any) {
    const t = track.current
    if (!t?.can || Math.hypot(e.clientX - t.x, e.clientY - t.y) < 4) return
    P(t.s)
    const [x, y] = coords(t.s, false)
    D({ s: t.s, x: e.clientX, y: e.clientY, p: key(arr[y * 8 + x]), size: el.current!.clientWidth / 8 })
  }
  function up(e: any) {
    const t = track.current
    if (!t) return
    const s = hit(e)
    if (s && s !== t.s && t.can) drop(s, t.s)
    else if (s) drop(s)
    D(null)
    track.current = null
  }
  return (
    <div
      className={'board ' + (interactive ? 'interactive' : '')}
      ref={el}
      onPointerDown={down}
      onPointerMove={moving}
      onPointerUp={up}
      onPointerCancel={() => {
        track.current = null
        D(null)
      }}
    >
      {Array.from({ length: 64 }, (_, i) => {
        const ix = flip ? 63 - i : i,
          x = ix % 8,
          y = Math.floor(ix / 8),
          s = files[x] + (8 - y),
          p = arr[ix],
          dark = (x + y) % 2,
          possible = pick && legal.some((m) => m.startsWith(pick + s))
        return (
          <div
            data-square={s}
            className={
              'cell ' +
              (dark ? 'dark' : '') +
              (v.last?.includes(s) ? ' last' : '') +
              (s === pick ? ' picked' : '') +
              (v.check === s ? ' check' : '')
            }
            key={s}
            onKeyDown={(e) => {
              if (e.key === 'Enter' || e.key === ' ') drop(s)
            }}
            tabIndex={interactive ? 0 : -1}
            aria-label={s + ' ' + p}
          >
            {p !== ' ' && drag?.s !== s && (
              <img src={'/pieces/' + key(p) + '.svg'} alt={p} draggable={false} />
            )}
            {i % 8 === 0 && <small>{s[1]}</small>}
            {i > 55 && <small className="file">{s[0]}</small>}
            {possible && <span className={p === ' ' ? 'dot' : 'target'} />}
          </div>
        )
      })}
      {arrows.length > 0 && (
        <svg className="arrows" viewBox="0 0 8 8">
          {arrows.slice(0, 4).map((u, i) => {
            if (!u) return null
            const [x1, y1] = coords(u, flip),
              [x2, y2] = coords(u.slice(2), flip),
              angle = Math.atan2(y2 - y1, x2 - x1),
              len = Math.hypot(y2 - y1, x2 - x1)
            return (
              <g
                key={i}
                transform={
                  'translate(' + (x1 + 0.5) + ' ' + (y1 + 0.5) + ') rotate(' + (angle * 180) / Math.PI + ')'
                }
                opacity={i === 0 ? 0.9 : 0.68}
              >
                <path
                  fill={['#04785e', '#5252df', '#ce671e', '#ad3267'][i]}
                  d={'M0 -.073 H' + (len - 0.4) + ' v-.14 L' + len + ' 0 l-.4 .213 v-.14 H0 Z'}
                />
              </g>
            )
          })}
        </svg>
      )}
      {drag && (
        <img
          className="ghost"
          style={{ width: drag.size, left: drag.x, top: drag.y }}
          src={'/pieces/' + drag.p + '.svg'}
        />
      )}
      {promotion.length > 0 && (
        <div className="promote" onPointerDown={(e) => e.stopPropagation()}>
          {promotion.map((m) => (
            <button
              key={m}
              onClick={() => {
                Promote([])
                move(m)
              }}
            >
              <img src={'/pieces/' + v.turn + m[4].toUpperCase() + '.svg'} />
            </button>
          ))}
          <button onClick={() => Promote([])}>
            <X />
          </button>
        </div>
      )}
    </div>
  )
}
export function Replay({ index, total, change }: any) {
  return (
    <div className="replay">
      {[
        [ChevronFirst, 0, '起点'],
        [ChevronLeft, index - 1, '上一步'],
        [null, 0, ''],
        [ChevronRight, index + 1, '下一步'],
        [ChevronLast, total, '终点'],
      ].map(([I, n, t]: any, i) =>
        I ? (
          <button
            className="icon"
            key={i}
            title={t}
            disabled={n === index || n < 0 || n > total}
            onClick={() => change(n)}
          >
            <I />
          </button>
        ) : (
          <span key={i}>
            {index} / {total}
          </span>
        ),
      )}
    </div>
  )
}
function PV({ output }: any) {
  const { s, name } = useLab(),
    p = output?.pvs?.[0],
    wdl = p?.wdl
  return (
    <Card
      title="搜索信息"
      extra={output ? <Tag>{name(output.model)}</Tag> : <span className="sub">白方视角</span>}
    >
      <div className="body stack">
        {output && (
          <div className="split sub">
            <span>白方视角 · {label(output)}</span>
            <span>{output.event === 'info' ? '搜索中' : '已完成'}</span>
          </div>
        )}
        <div className="readouts">
          {[
            ['最佳着法', output?.best || p?.best || '—'],
            ['白方评估', cp(p)],
            ['深度', p?.depth ?? '—'],
            ['节点', num(p?.nodes)],
            ['搜索 NPS', num(p?.nps)],
            ['搜索耗时', metric(p?.time, ' ms')],
          ].map(([k, v]) => (
            <div key={k}>
              <small>{k}</small>
              <strong>{v}</strong>
            </div>
          ))}
        </div>
        <div className="row between sub">
          <span>WDL · 白胜 / 和 / 黑胜</span>
          <span>{wdl ? wdl.map((x) => (x / 10).toFixed(1) + '%').join(' / ') : na}</span>
        </div>
        {wdl && (
          <div className="wdl">
            {wdl.map((v, i) => (
              <i key={i} style={{ width: v / 10 + '%' }} />
            ))}
          </div>
        )}
        {output?.pvs?.length > 0 && (
          <div className="pv-list">
            {output.pvs.map((v, i) => (
              <div key={i}>
                <b style={{ color: colors[i % colors.length] }}>{cp(v)}</b>
                <span>{v.line || '—'}</span>
              </div>
            ))}
          </div>
        )}
        <div className="split sub">
          <span>整卡显存 {metric(s.metrics.vram, ' MiB')}</span>
          <span>{output?.actual?.backend || s.engines.lc0.backend}</span>
        </div>
      </div>
    </Card>
  )
}
function MoveList({ v, goto }: any) {
  const ref = useRef<HTMLDivElement>(null)
  useEffect(() => {
    const cur = ref.current?.querySelector('.now') as HTMLElement
    if (cur && ref.current) ref.current.scrollTop = cur.offsetTop - ref.current.clientHeight / 2
  }, [v.cursor])
  if (!v.steps?.length) return <p className="emptyline">走出第一步后，棋谱将显示在这里</p>
  return (
    <div className="movelist" ref={ref}>
      {v.steps.map((step, i) => (
        <React.Fragment key={i}>
          {(step.white || i === 0) && <span>{step.number}.</span>}
          {!step.white && i === 0 && <span>…</span>}
          <button className={i + 1 === v.cursor ? 'now' : ''} onClick={() => goto(i + 1)}>
            {step.san}
          </button>
        </React.Fragment>
      ))}
    </div>
  )
}
export function Study({ analysis = false }: any) {
  const { notify, name, prefs, refresh, s } = useLab(),
    prefix = analysis ? 'ana' : 'play'
  const [g, G] = stored(prefix + '-game', blank)
  const [players, Players] = stored('players', { w: 'human', b: 't1' })
  const [opts, O] = stored(prefix + '-budget', {
    mode: 'nodes',
    budget: prefs.nodes,
    model: analysis ? 'bt4' : 't1',
    pv: 3,
  })
  const [flip, F] = stored(prefix + '-flip', false)
  const [v, V] = useState<any>(null),
    [out, Out] = useState<any>(null),
    [busy, B] = useState(false),
    [auto, A] = useState(false)
  const [history, H] = stored('comparisons', []),
    [modal, M] = useState(''),
    [txt, T] = useState(''),
    [imports, I] = useState<any[]>([])
  const [showArrow, S] = useState(true),
    ws = useRef<WebSocket | null>(null)
  const id = JSON.stringify([g.fen, g.moves.slice(0, g.cursor)])
  const hist = history.filter((x) => x.id === id)
  const running = useRef(false)
  const pause = () => {
    A(false)
    cancel()
  }
  function cancel() {
    const w = ws.current
    ws.current = null
    if (w) {
      if (w.readyState === 1) w.send('stop')
      w.close()
    }
    B(false)
  }
  function load(d: any) {
    pause()
    G({ ...d, cursor: d.cursor ?? d.moves.length })
    Out(null)
    M('')
  }
  function useGames(list: any[]) {
    if (!list.length) return
    I(list)
    load({ ...list[0], cursor: 0 })
  }
  useEffect(() => {
    const a = sessionStorage.getItem('load-pgn')
    if (!analysis && a) {
      sessionStorage.removeItem('load-pgn')
      useGames(JSON.parse(a))
    }
    return () => {
      ws.current?.close()
      ws.current = null
    }
  }, [])
  useEffect(() => {
    let ok = true
    api('board', { ...g, White: name(players.w), Black: name(players.b) })
      .then((d) => {
        if (ok) V({ ...d, id, hash: JSON.stringify(g) })
      })
      .catch((e) => {
        notify(e.message)
        pause()
      })
    return () => {
      ok = false
    }
  }, [g, players])
  const ready = v?.hash === JSON.stringify(g)
  const side = v && players[v.turn]
  const ai = side && side !== 'human',
    humanTurn = analysis || !ai
  function play(u: string, byAI = false) {
    if (!v?.legal.includes(u)) return
    if (!byAI) {
      cancel()
      Out(null)
      if (!analysis) A(true)
    }
    G({ ...g, moves: [...g.moves.slice(0, g.cursor), u], cursor: g.cursor + 1 })
  }
  function goto(i: number) {
    pause()
    Out(null)
    G({ ...g, cursor: i })
  }
  function setPlayer(k: string, x: string) {
    pause()
    Players({ ...players, [k]: x })
    const p = { ...players, [k]: x }
    if (p.w === 'human' || p.b === 'human') F(p.b === 'human' && p.w !== 'human')
  }
  function run() {
    if (!ready || busy || ws.current || v?.result) return
    B(true)
    Out(null)
    const w = new WebSocket('ws://' + location.host + '/ws/search')
    ws.current = w
    const model = analysis ? opts.model : side
    w.onopen = () => {
      if (ws.current === w)
        w.send(
          JSON.stringify({
            ...g,
            model,
            mode: opts.mode,
            budget: opts.budget,
            pv: analysis ? opts.pv : 1,
            threads: prefs.threads,
            batch: prefs.batch,
          }),
        )
    }
    w.onmessage = (e) => {
      if (ws.current !== w) return
      const d = JSON.parse(e.data)
      if (d.event === 'error') {
        notify(d.error)
        pause()
        return
      }
      Out(d)
      if (d.event === 'bestmove') {
        B(false)
        ws.current = null
        w.close()
        if (analysis)
          H(
            [
              {
                id,
                model,
                mode: d.mode,
                budget: d.budget,
                best: d.best,
                score: cp(d.pvs?.[0]),
                nodes: d.pvs?.[0]?.nodes,
                pvs: d.pvs,
                trace: d.trace,
                actual: d.actual,
              },
              ...history,
            ].slice(0, 24),
          )
        else play(d.best, true)
      }
    }
    w.onclose = () => {
      if (ws.current === w) {
        ws.current = null
        B(false)
        A(false)
        notify('搜索连接中断，棋局已保留')
      }
    }
  }
  useEffect(() => {
    if (!analysis && auto && ai && !busy && ready && !v.result && !s.active) {
      const t = setTimeout(run, 260)
      return () => clearTimeout(t)
    }
  }, [auto, ready, busy, side, v, players, opts, s.active?.id])
  function reset() {
    load(blank)
    I([])
    if (!analysis && players.w !== 'human') A(true)
  }
  function undo() {
    const n = Math.max(
      0,
      g.cursor -
        (!analysis && players.w !== players.b && [players.w, players.b].includes('human') && !ai ? 2 : 1),
    )
    load({ ...g, moves: g.moves.slice(0, n), cursor: n })
  }
  function download() {
    const url = URL.createObjectURL(new Blob([v.pgn], { type: 'application/x-chess-pgn' }))
    const a = document.createElement('a')
    a.href = url
    a.download = 'chessformer.pgn'
    a.click()
    setTimeout(() => URL.revokeObjectURL(url), 500)
  }
  if (!v) return <Empty msg="正在载入棋局" />
  const trace = out?.trace || []
  const change = trace.filter((x, i) => i === 0 || x.best !== trace[i - 1].best)
  const status = v.result
    ? v.reason + ' · ' + v.result
    : (v.turn === 'w' ? '白' : '黑') + '方行棋' + (v.check ? ' · 将军' : '')
  return (
    <>
      <div className="game-grid">
        <div className="stack">
          <Card cls="boardbox">
            <div className="playerbar">
              <span className={'pawn ' + (v.turn === 'w' ? 'white' : '')} />
              <b>{status}</b>
              <span className="sub">
                {busy
                  ? '引擎搜索中…'
                  : analysis
                    ? '点击或拖动棋子'
                    : auto && ai
                      ? '自动行棋'
                      : g.cursor < g.moves.length
                        ? '棋谱回放'
                        : humanTurn
                          ? '等待落子'
                          : '已暂停'}
              </span>
              <div className="row right">
                <button title="悔棋" className="icon" onClick={undo} disabled={!g.cursor}>
                  <Undo2 />
                </button>
                <button className="icon" title="翻转棋盘" onClick={() => F(!flip)}>
                  <FlipVertical2 />
                </button>
                <button title="重新开始" className="icon" onClick={reset}>
                  <RotateCcw />
                </button>
              </div>
            </div>
            <Board
              v={v}
              flip={flip}
              interactive={ready && humanTurn && !busy && !v.result}
              move={play}
              arrows={analysis && showArrow ? out?.pvs?.map((x) => x.best) : []}
            />
            <Replay index={g.cursor} total={g.moves.length} change={goto} />
            <div className="row wrap boardtools">
              <button
                onClick={() => {
                  T(v.fen)
                  M('FEN')
                }}
              >
                <FileInput />
                导入 FEN
              </button>
              <button
                onClick={() => {
                  T('')
                  M('PGN')
                }}
              >
                导入 PGN
              </button>
              <button onClick={download}>
                <Download />
                导出 PGN
              </button>
              {analysis && (
                <label className="row right">
                  <input type="checkbox" checked={showArrow} onChange={(e) => S(e.target.checked)} />
                  箭头
                </label>
              )}
            </div>
            {imports.length > 1 && (
              <select onChange={(e) => load({ ...imports[Number(e.target.value)], cursor: 0 })}>
                {imports.map((x, i) => (
                  <option key={i} value={i}>
                    {i + 1}. {x.title}
                  </option>
                ))}
              </select>
            )}
          </Card>
          <Card title="棋谱回放" extra={<span className="sub">{g.moves.length} 个半回合</span>}>
            <MoveList v={v} goto={goto} />
          </Card>
        </div>
        <div className="stack">
          <Card
            title={analysis ? '分析设置' : '对战设置'}
            extra={
              <button className="text" onClick={reset}>
                新局
              </button>
            }
          >
            <div className="body stack">
              {analysis && (
                <Field title="当前 FEN">
                  <input
                    className="mono"
                    key={v.fen}
                    defaultValue={v.fen}
                    onKeyDown={async (e) => {
                      if (e.key === 'Enter') {
                        const fen = e.currentTarget.value.trim()
                        try {
                          await api('board', { fen })
                          load({ fen, moves: [] })
                        } catch (x) {
                          notify(x.message)
                        }
                      }
                    }}
                    onFocus={(e) => e.target.select()}
                    placeholder="输入 FEN 后按回车"
                  />
                </Field>
              )}
              <div className="form">
                {analysis ? (
                  <>
                    <Field title="推理模型">
                      <Player
                        value={opts.model}
                        onChange={(model) => {
                          cancel()
                          O({ ...opts, model })
                        }}
                      />
                    </Field>
                    <Field title="候选数 · MultiPV">
                      <NumberBox value={opts.pv} max={12} onChange={(pv) => O({ ...opts, pv })} />
                    </Field>
                  </>
                ) : (
                  <>
                    {['w', 'b'].map((side) => (
                      <Field key={side} title={side === 'w' ? '白方' : '黑方'}>
                        <Player human value={players[side]} onChange={(x) => setPlayer(side, x)} />
                      </Field>
                    ))}
                  </>
                )}
                <Budget
                  v={opts}
                  set={(o) => {
                    pause()
                    O(o)
                  }}
                />
              </div>
              {analysis ? (
                <button
                  className="primary full"
                  disabled={!!s.active || !!v.result || !ready}
                  onClick={busy ? pause : run}
                >
                  {busy ? (
                    <>
                      <Square />
                      停止分析
                    </>
                  ) : (
                    <>
                      <Search />
                      开始分析
                    </>
                  )}
                </button>
              ) : (
                <div className="row">
                  <button
                    title="交换双方"
                    onClick={() => {
                      pause()
                      Players({ w: players.b, b: players.w })
                      F(!flip)
                    }}
                  >
                    <ArrowLeftRight />
                    换色
                  </button>
                  <button
                    className="primary grow"
                    disabled={!!s.active || !!v.result || (players.w === 'human' && players.b === 'human')}
                    onClick={() => (auto ? pause() : A(true))}
                  >
                    {auto ? (
                      <>
                        <Pause />
                        暂停
                      </>
                    ) : (
                      <>
                        <Play />
                        开始 / 继续
                      </>
                    )}
                  </button>
                </div>
              )}
              {s.active && <span className="warn">实验正在运行，结束后可使用引擎。</span>}
            </div>
          </Card>
          <PV output={out} />
          {analysis && (
            <>
              <Card title="搜索评估曲线" extra={<small>白方 · 兵值 / 节点</small>}>
                <Chart
                  height={178}
                  empty={!trace.length}
                  opt={xy(
                    trace.map((p) => p.nodes),
                    [
                      {
                        type: 'line',
                        symbol: 'none',
                        data: trace.map((p) => (p.cp == null ? null : p.cp / 100)),
                      },
                    ],
                    { scale: true },
                  )}
                />
                <div className="body sub">
                  首选变化　{change.map((p) => p.best + ' (' + p.nodes + ')').join(' → ') || na}
                </div>
              </Card>
              <Card
                title="同局面对比"
                extra={
                  <button className="text" onClick={() => H(history.filter((x) => x.id !== id))}>
                    清除
                  </button>
                }
              >
                {hist.length ? (
                  <div className="scroll">
                    <table>
                      <thead>
                        <tr>
                          <th>模型</th>
                          <th>预算</th>
                          <th>最佳着法</th>
                          <th>评估</th>
                        </tr>
                      </thead>
                      <tbody>
                        {hist.map((r, i) => (
                          <tr className="click" key={i} onClick={() => Out(r)}>
                            <td>{name(r.model)}</td>
                            <td>{label(r)}</td>
                            <td>{r.best}</td>
                            <td>{r.score}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                ) : (
                  <Empty msg="更改模型或预算后再次分析即可对比" />
                )}
              </Card>
              <div className="hint">
                候选和 WDL 均来自 UCI 搜索。原始 Policy、Value 和根节点访问分布暂未提取。
              </div>
            </>
          )}
        </div>
      </div>
      {modal && (
        <Modal title={'导入 ' + modal} onClose={() => M('')}>
          <div className="body stack">
            <textarea
              value={txt}
              rows={7}
              onChange={(e) => T(e.target.value)}
              placeholder={'粘贴 ' + modal}
              autoFocus
            />
            {modal === 'PGN' && (
              <input
                type="file"
                accept=".pgn,.txt"
                onChange={async (e) => {
                  const f = e.target.files?.[0]
                  if (f) T(await f.text())
                }}
              />
            )}
            <button
              className="primary"
              onClick={async () => {
                try {
                  if (modal === 'FEN') {
                    let a = { fen: txt.trim(), moves: [] }
                    await api('board', a)
                    I([])
                    load(a)
                  } else useGames(await api('import', { text: txt }))
                } catch (e) {
                  notify(e.message)
                }
              }}
            >
              <Check />
              载入
            </button>
          </div>
        </Modal>
      )}
    </>
  )
}
