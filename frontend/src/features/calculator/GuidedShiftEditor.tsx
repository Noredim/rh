import { Check, Clock, Info, Moon, Sun, AlertTriangle } from 'lucide-react'

export type ScalePresetType = '5x2' | '6x1' | '5x1' | '6x2' | '12x36'

interface GuidedShiftEditorProps {
  scaleType: ScalePresetType
  onSelectScaleType: (type: ScalePresetType) => void
  start: string
  end: string
  endDayOffset: number
  breakStart: string
  breakEnd: string
  onChangeTimes: (patch: {
    start?: string
    end?: string
    endDayOffset?: number
    breakStart?: string
    breakEnd?: string
  }) => void
}

function toMinutes(hhmm: string): number | null {
  if (!hhmm || !hhmm.includes(':')) return null
  const [h, m] = hhmm.split(':').map(Number)
  if (Number.isNaN(h) || Number.isNaN(m)) return null
  return h * 60 + m
}

function formatMinHHMM(totalMin: number): string {
  const safe = Math.max(0, Math.round(totalMin))
  const h = Math.floor(safe / 60)
  const m = safe % 60
  return `${String(h).padStart(2, '0')}:${String(m).padStart(2, '0')}`
}

function computeNightMinutes(startMin: number, endMin: number, bStartMin: number | null, bEndMin: number | null): number {
  // Night window: 22:00 (1320) to 05:00+1 (1740), and 00:00 (0) to 05:00 (300)
  const nightWindows: Array<[number, number]> = [
    [0, 300],
    [1320, 1740],
  ]
  const segments: Array<[number, number]> =
    bStartMin !== null && bEndMin !== null && bEndMin > bStartMin && bStartMin >= startMin && bEndMin <= endMin
      ? [
          [startMin, bStartMin],
          [bEndMin, endMin],
        ]
      : [[startMin, endMin]]

  let night = 0
  for (const [s, e] of segments) {
    for (const [ns, ne] of nightWindows) {
      const ov = Math.min(e, ne) - Math.max(s, ns)
      if (ov > 0) night += ov
    }
  }
  return night
}

const SCALE_CARDS: Array<{ id: ScalePresetType; label: string; sub: string }> = [
  { id: '6x1', label: '6x1', sub: '6 trab. / 1 folga' },
  { id: '5x2', label: '5x2', sub: '5 trab. / 2 folgas' },
  { id: '5x1', label: '5x1', sub: '5 trab. / 1 folga' },
  { id: '6x2', label: '6x2', sub: '6 trab. / 2 folgas' },
  { id: '12x36', label: '12x36', sub: '12h trab. / 36h desc.' },
]

export function GuidedShiftEditor({
  scaleType,
  onSelectScaleType,
  start,
  end,
  endDayOffset,
  breakStart,
  breakEnd,
  onChangeTimes,
}: GuidedShiftEditorProps) {
  const sMin = toMinutes(start) ?? 480
  let eMin = toMinutes(end) ?? 1020
  if (endDayOffset === 1 || eMin <= sMin) eMin += 1440

  let bsMin = toMinutes(breakStart)
  let beMin = toMinutes(breakEnd)
  if (bsMin !== null && beMin !== null) {
    if (bsMin < sMin) bsMin += 1440
    if (beMin <= bsMin) beMin += 1440
  }

  const breakMin = bsMin !== null && beMin !== null ? Math.max(0, beMin - bsMin) : 0
  const effectiveMin = Math.max(0, eMin - sMin - breakMin)
  const nightPhysMin = computeNightMinutes(sMin, eMin, bsMin, beMin)
  const normalMin = Math.max(0, effectiveMin - nightPhysMin)
  const nightLegalMin = Math.round((nightPhysMin * 60) / 52.5)
  const totalLegalMin = normalMin + nightLegalMin

  const is12x36 = scaleType === '12x36'
  const isNightPreset = start === '19:00' && end === '07:00' && endDayOffset === 1
  const isDayPreset = start === '07:00' && end === '19:00' && endDayOffset === 0

  const needsBreakAlert = effectiveMin > 360 && breakMin < 60
  const suggestedBreak = isNightPreset || eMin > 1440 ? { s: '01:00', e: '02:00' } : { s: '13:00', e: '14:00' }

  const shiftsPerWeek =
    scaleType === '12x36'
      ? 3.5
      : scaleType === '5x2'
        ? 5
        : scaleType === '6x1'
          ? 6
          : scaleType === '5x1'
            ? 5.83
            : 5.25

  const weeklyAvgPhys = (effectiveMin * shiftsPerWeek) / 60
  const weeklyAvgLegal = (totalLegalMin * shiftsPerWeek) / 60

  return (
    <div className="space-y-4 rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
      {/* 1. Scale Type Cards */}
      <div>
        <div className="mb-1 text-sm font-semibold text-slate-900">Tipo de escala</div>
        <p className="mb-3 text-xs text-slate-500">
          Escolha a relação entre dias de trabalho e descanso: os horários padrão são preenchidos abaixo.
        </p>
        <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-5">
          {SCALE_CARDS.map((card) => {
            const active = scaleType === card.id
            return (
              <button
                key={card.id}
                type="button"
                onClick={() => onSelectScaleType(card.id)}
                className={`rounded-lg border px-3 py-2.5 text-center transition ${
                  active
                    ? 'border-emerald-600 bg-emerald-600 text-white shadow-sm'
                    : card.id === '12x36'
                      ? 'border-amber-300 bg-amber-50/70 text-slate-800 hover:border-amber-400'
                      : 'border-slate-200 bg-slate-50 text-slate-800 hover:border-slate-300'
                }`}
              >
                <div className="text-sm font-bold">{card.label}</div>
                <div className={`text-[10px] ${active ? 'text-emerald-100' : 'text-slate-500'}`}>{card.sub}</div>
              </button>
            )
          })}
        </div>
      </div>

      {/* 2. 3-Step Guide + Preventive Insight */}
      <div className="grid grid-cols-1 gap-3 lg:grid-cols-2">
        <div className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs text-slate-700">
          <div className="mb-1 flex items-center gap-1.5 font-semibold text-emerald-800">
            <Info className="h-3.5 w-3.5" /> Como configurar sua escala em 3 passos
          </div>
          <ol className="list-decimal space-y-0.5 pl-4">
            <li>Defina os horários padrão abaixo (entrada, intervalo e saída).</li>
            <li>Ajuste os dias trabalhados na grade do ciclo ao lado, se necessário.</li>
            <li>Clique em <strong>Validar Escala</strong> para conferir regras e calendário.</li>
          </ol>
        </div>

        <div className="rounded-lg border border-sky-200 bg-sky-50/70 p-3 text-xs text-sky-900">
          <div className="mb-1 flex items-center gap-1.5 font-semibold">
            <Info className="h-3.5 w-3.5" /> Atenção: Jornada do colaborador ≠ Funcionamento da loja
          </div>
          <p>
            Configure aqui os dias que <strong>cada colaborador</strong> trabalha (5x2 = 5 dias, 6x1 = 6 dias). Se a
            empresa abre 7 dias por semana, o revezamento entre funcionários é feito no{' '}
            <strong>Planejamento &amp; Solver</strong>.
          </p>
        </div>
      </div>

      {/* 3. 12x36 Quick Presets */}
      {is12x36 && (
        <div className="flex flex-wrap items-center gap-2 pt-1">
          <button
            type="button"
            onClick={() =>
              onChangeTimes({ start: '07:00', end: '19:00', endDayOffset: 0, breakStart: '13:00', breakEnd: '14:00' })
            }
            className={`inline-flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-semibold ${
              isDayPreset
                ? 'border-brand-600 bg-brand-600 text-white'
                : 'border-slate-300 bg-white text-slate-700 hover:bg-slate-50'
            }`}
          >
            <Sun className="h-3.5 w-3.5" /> Diurno (07:00 – 19:00)
          </button>
          <button
            type="button"
            onClick={() =>
              onChangeTimes({ start: '19:00', end: '07:00', endDayOffset: 1, breakStart: '01:00', breakEnd: '02:00' })
            }
            className={`inline-flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-semibold ${
              isNightPreset
                ? 'border-brand-600 bg-brand-600 text-white'
                : 'border-slate-300 bg-white text-slate-700 hover:bg-slate-50'
            }`}
          >
            <Moon className="h-3.5 w-3.5" /> Noturno (19:00 – 07:00)
          </button>
          <span className="text-[11px] text-slate-500">Art. 59-A CLT — 12h de trabalho seguidas de 36h de descanso</span>
        </div>
      )}

      {/* 4. 4 Color-Coded Time Blocks */}
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rounded-lg border border-emerald-200 bg-emerald-50/60 p-3">
          <label className="block text-[11px] font-bold uppercase tracking-wide text-emerald-900">Entrada</label>
          <input
            type="time"
            aria-label="Entrada do turno"
            value={start}
            onChange={(e) => onChangeTimes({ start: e.target.value })}
            className="mt-1.5 w-full rounded border border-emerald-300 bg-white px-2.5 py-1.5 text-sm font-semibold text-slate-900"
          />
          <div className="mt-1 text-[11px] text-slate-500">Hora em que o turno começa.</div>
        </div>

        <div className="rounded-lg border border-amber-200 bg-amber-50/60 p-3">
          <label className="block text-[11px] font-bold uppercase tracking-wide text-amber-900">Intervalo Início</label>
          <input
            type="time"
            aria-label="Início do intervalo"
            value={breakStart}
            onChange={(e) => onChangeTimes({ breakStart: e.target.value })}
            className="mt-1.5 w-full rounded border border-amber-300 bg-white px-2.5 py-1.5 text-sm font-semibold text-slate-900"
          />
          <div className="mt-1 text-[11px] text-slate-500">Saída para refeição.</div>
        </div>

        <div className="rounded-lg border border-amber-200 bg-amber-50/60 p-3">
          <label className="block text-[11px] font-bold uppercase tracking-wide text-amber-900">Intervalo Fim</label>
          <input
            type="time"
            aria-label="Fim do intervalo"
            value={breakEnd}
            onChange={(e) => onChangeTimes({ breakEnd: e.target.value })}
            className="mt-1.5 w-full rounded border border-amber-300 bg-white px-2.5 py-1.5 text-sm font-semibold text-slate-900"
          />
          <div className="mt-1 text-[11px] text-slate-500">Retorno da refeição.</div>
        </div>

        <div className="rounded-lg border border-sky-200 bg-sky-50/60 p-3">
          <div className="flex items-center justify-between">
            <label className="text-[11px] font-bold uppercase tracking-wide text-sky-900">Saída</label>
            <label className="inline-flex items-center gap-1 text-[11px] font-medium text-sky-900">
              <input
                type="checkbox"
                checked={endDayOffset === 1}
                onChange={(e) => onChangeTimes({ endDayOffset: e.target.checked ? 1 : 0 })}
              />
              D+1
            </label>
          </div>
          <input
            type="time"
            aria-label="Saída do turno"
            value={end}
            onChange={(e) => onChangeTimes({ end: e.target.value })}
            className="mt-1.5 w-full rounded border border-sky-300 bg-white px-2.5 py-1.5 text-sm font-semibold text-slate-900"
          />
          <div className="mt-1 text-[11px] text-slate-500">Pode ser no dia seguinte (D+1).</div>
        </div>
      </div>

      {/* 5. Live Art. 71 CLT Break Alert with 1-Click Fix */}
      {needsBreakAlert && (
        <div className="rounded-lg border border-rose-300 bg-rose-50 p-3.5 text-xs text-rose-900">
          <div className="flex items-center gap-1.5 font-bold">
            <AlertTriangle className="h-4 w-4 text-rose-600" />
            Jornada de {formatMinHHMM(effectiveMin)} excede 6h — intervalo mínimo de 1h obrigatório (Art. 71 CLT).
          </div>
          <div className="mt-1 text-rose-800">
            Sugestão: intervalo das {suggestedBreak.s} às {suggestedBreak.e} (1h).
            {is12x36 && ' Na 12x36 é possível indenizar o intervalo (Art. 59-A CLT), observando a convenção coletiva.'}
          </div>
          <button
            type="button"
            onClick={() => onChangeTimes({ breakStart: suggestedBreak.s, breakEnd: suggestedBreak.e })}
            className="mt-2 inline-flex items-center gap-1.5 rounded-md border border-rose-400 bg-white px-3 py-1.5 text-xs font-semibold text-rose-900 hover:bg-rose-100"
          >
            <Check className="h-3.5 w-3.5" /> Aplicar intervalo sugerido ({suggestedBreak.s} – {suggestedBreak.e})
          </button>
        </div>
      )}

      {/* 6. Live Art. 73 CLT Night Hour Bar */}
      {nightPhysMin > 0 && (
        <div className="rounded-lg border border-sky-200 bg-sky-50 px-3.5 py-2.5 text-xs text-sky-900">
          <div className="flex flex-wrap items-center gap-2 font-semibold">
            <Moon className="h-3.5 w-3.5" />
            <span>
              {formatMinHHMM(nightPhysMin)} noturna(s) reais → {formatMinHHMM(nightLegalMin)} legais ={' '}
              {formatMinHHMM(totalLegalMin)} legais (ficta 8/7)
            </span>
          </div>
          <div className="mt-0.5 text-[11px] text-sky-800">
            Art. 73 CLT: cada 52min30s no período 22h–05h equivale a 1h legal, com adicional mínimo de 20%.
          </div>
        </div>
      )}

      {/* 7. Live 4 KPI Cards */}
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
          <div className="flex items-center justify-between text-[11px] font-semibold uppercase text-slate-500">
            <span>Normais</span>
            <Sun className="h-3.5 w-3.5" />
          </div>
          <div className="mt-1 text-xl font-bold text-slate-900">{formatMinHHMM(normalMin)}</div>
        </div>

        <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
          <div className="flex items-center justify-between text-[11px] font-semibold uppercase text-slate-500">
            <span>Noturnas</span>
            <Moon className="h-3.5 w-3.5" />
          </div>
          <div className="mt-1 text-xl font-bold text-slate-900">{formatMinHHMM(nightPhysMin)}</div>
          {nightPhysMin > 0 && (
            <div className="text-[11px] text-slate-500">= {formatMinHHMM(nightLegalMin)} legais (8/7)</div>
          )}
        </div>

        <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
          <div className="flex items-center justify-between text-[11px] font-semibold uppercase text-slate-500">
            <span>Total / Turno</span>
            <Clock className="h-3.5 w-3.5" />
          </div>
          <div className="mt-1 text-xl font-bold text-slate-900">{formatMinHHMM(effectiveMin)}</div>
          {nightPhysMin > 0 && (
            <div className="text-[11px] text-slate-500">{formatMinHHMM(totalLegalMin)} legais (ficta 8/7)</div>
          )}
        </div>

        <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
          <div className="text-[11px] font-semibold uppercase text-slate-500">Frequência</div>
          <div className="mt-1 text-xl font-bold text-slate-900">{shiftsPerWeek}</div>
          <div className="text-[11px] text-slate-500">por semana (média)</div>
        </div>
      </div>

      <div className="text-[11px] text-slate-500">
        Média semanal estimada: <strong>{weeklyAvgPhys.toFixed(1)}h</strong> físicas
        {nightPhysMin > 0 && (
          <>
            {' '}
            (<strong>{weeklyAvgLegal.toFixed(1)}h</strong> com hora noturna reduzida)
          </>
        )}
        .
      </div>
    </div>
  )
}
