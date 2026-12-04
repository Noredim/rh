import { useState, useMemo } from 'react'
import { AlertTriangle, BedDouble, CalendarDays, Flag, Moon, Sun } from 'lucide-react'
import type { CalendarDayItem, FindingItem } from '@/types/api'

interface ScheduleCalendarProps {
  days: CalendarDayItem[]
  findings: FindingItem[]
}

const WEEKDAYS = ['Seg', 'Ter', 'Qua', 'Qui', 'Sex', 'Sáb', 'Dom']

export function ScheduleCalendar({ days, findings }: ScheduleCalendarProps) {
  const [view, setView] = useState<'period' | 'monthly' | 'weekly'>('period')
  const [selectedMonth, setSelectedMonth] = useState<string>(() => (days[0] ? days[0].date.slice(0, 7) : ''))
  const [weekIndex, setWeekIndex] = useState(0)

  const findingDates = useMemo(() => {
    const map = new Map<string, FindingItem[]>()
    for (const f of findings) {
      if (f.occurrence_date) {
        const arr = map.get(f.occurrence_date) ?? []
        arr.push(f)
        map.set(f.occurrence_date, arr)
      }
    }
    return map
  }, [findings])

  const months = useMemo(() => {
    const set = new Set<string>()
    for (const d of days) set.add(d.date.slice(0, 7))
    return Array.from(set).sort()
  }, [days])

  const activeMonth = months.includes(selectedMonth) ? selectedMonth : months[0] ?? ''
  const monthDays = useMemo(
    () => days.filter((d) => d.date.slice(0, 7) === activeMonth),
    [days, activeMonth],
  )

  const weeks = useMemo(() => {
    const chunks: CalendarDayItem[][] = []
    for (let i = 0; i < days.length; i += 7) {
      chunks.push(days.slice(i, i + 7))
    }
    return chunks
  }, [days])

  const renderDayCard = (d: CalendarDayItem) => {
    const dayFindings = findingDates.get(d.date) ?? []
    const hasViolation = dayFindings.some((f) => f.status_impact === 'INVÁLIDO')
    const [, mm, dd] = d.date.split('-')

    let borderCls = 'border-slate-200 bg-white'
    if (hasViolation) borderCls = 'border-rose-400 bg-rose-50/40'
    else if (d.is_holiday) borderCls = 'border-amber-300 bg-amber-50/40'
    else if (!d.has_work) borderCls = 'border-slate-200 bg-slate-50'

    return (
      <div key={d.date} className={`flex min-h-[108px] flex-col justify-between rounded-lg border p-2.5 text-xs ${borderCls}`}>
        <div className="flex items-center justify-between">
          <span className="font-semibold text-slate-800">
            {dd}/{mm} {d.is_sunday ? '(Dom)' : ''}
          </span>
          <div className="flex items-center gap-1">
            {d.is_holiday && (
              <span title="Feriado" className="inline-flex items-center gap-0.5 rounded bg-amber-100 px-1.5 py-0.5 text-[10px] font-semibold text-amber-800">
                <Flag className="h-3 w-3" /> Fer.
              </span>
            )}
            {hasViolation && (
              <span title="Irregularidade detectada" className="inline-flex items-center gap-0.5 rounded bg-rose-100 px-1.5 py-0.5 text-[10px] font-semibold text-rose-800">
                <AlertTriangle className="h-3 w-3" /> Alerta
              </span>
            )}
          </div>
        </div>

        <div className="my-1.5 space-y-1">
          {d.has_work ? (
            d.shifts.map((sh) => (
              <div
                key={sh.shift_id}
                className={`flex items-center gap-1 rounded border px-1.5 py-1 font-medium ${
                  sh.is_night_shift
                    ? 'border-slate-700 bg-slate-800 text-white'
                    : 'border-brand-200 bg-brand-50 text-brand-800'
                }`}
              >
                {sh.is_night_shift ? <Moon className="h-3 w-3 shrink-0" /> : <Sun className="h-3 w-3 shrink-0" />}
                <span>
                  {sh.start_local}–{sh.end_local}
                  {sh.crosses_midnight ? ' (+1)' : ''}
                </span>
              </div>
            ))
          ) : (
            <div className="flex items-center gap-1 rounded border border-slate-200 bg-white px-1.5 py-1 text-slate-600">
              <BedDouble className="h-3 w-3 shrink-0" />
              <span>{d.day_type === 'REST_CYCLE' ? 'Folga Ciclo' : 'Repouso (DSR)'}</span>
            </div>
          )}
        </div>

        <div className="flex items-center justify-between text-[11px] text-slate-500">
          <span>Efetivo: {d.effective_work_hours}h</span>
          {d.night_physical_hours > 0 && <span>Not.: {d.night_physical_hours}h</span>}
        </div>
      </div>
    )
  }

  return (
    <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <CalendarDays className="h-4 w-4 text-brand-600" />
          <h3 className="text-sm font-semibold text-slate-900">Calendário Resultante</h3>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="inline-flex rounded-lg border border-slate-200 bg-slate-100 p-0.5 text-xs">
            <button
              type="button"
              onClick={() => setView('period')}
              className={`rounded-md px-3 py-1 font-medium ${
                view === 'period' ? 'bg-white text-slate-900 shadow-sm' : 'text-slate-600'
              }`}
            >
              Período Completo ({days.length}d)
            </button>
            <button
              type="button"
              onClick={() => setView('monthly')}
              className={`rounded-md px-3 py-1 font-medium ${
                view === 'monthly' ? 'bg-white text-slate-900 shadow-sm' : 'text-slate-600'
              }`}
            >
              Por Mês
            </button>
            <button
              type="button"
              onClick={() => setView('weekly')}
              className={`rounded-md px-3 py-1 font-medium ${
                view === 'weekly' ? 'bg-white text-slate-900 shadow-sm' : 'text-slate-600'
              }`}
            >
              Semanal
            </button>
          </div>

          {view === 'monthly' && months.length > 0 && (
            <select
              aria-label="Selecionar mês"
              value={activeMonth}
              onChange={(e) => setSelectedMonth(e.target.value)}
              className="rounded-md border border-slate-300 bg-white px-2.5 py-1 text-xs font-medium text-slate-800"
            >
              {months.map((m) => (
                <option key={m} value={m}>
                  {m.split('-').reverse().join('/')}
                </option>
              ))}
            </select>
          )}

          {view === 'weekly' && weeks.length > 0 && (
            <div className="flex items-center gap-1.5 text-xs">
              <button
                type="button"
                disabled={weekIndex === 0}
                onClick={() => setWeekIndex((w) => Math.max(0, w - 1))}
                className="rounded border border-slate-300 px-2 py-1 disabled:opacity-40"
              >
                Anterior
              </button>
              <span className="text-slate-600">
                Semana {weekIndex + 1} de {weeks.length}
              </span>
              <button
                type="button"
                disabled={weekIndex >= weeks.length - 1}
                onClick={() => setWeekIndex((w) => Math.min(weeks.length - 1, w + 1))}
                className="rounded border border-slate-300 px-2 py-1 disabled:opacity-40"
              >
                Próxima
              </button>
            </div>
          )}
        </div>
      </div>

      {/* Legend (accessible: icon + text) */}
      <div className="mb-3 flex flex-wrap gap-3 text-[11px] text-slate-600">
        <span className="inline-flex items-center gap-1"><Sun className="h-3 w-3 text-brand-600" /> Turno Diurno</span>
        <span className="inline-flex items-center gap-1"><Moon className="h-3 w-3 text-slate-800" /> Turno Noturno (+1 = vira o dia)</span>
        <span className="inline-flex items-center gap-1"><BedDouble className="h-3 w-3 text-slate-500" /> Repouso / Folga</span>
        <span className="inline-flex items-center gap-1"><Flag className="h-3 w-3 text-amber-700" /> Feriado</span>
        <span className="inline-flex items-center gap-1"><AlertTriangle className="h-3 w-3 text-rose-700" /> Irregularidade</span>
      </div>

      {view === 'period' ? (
        <div>
          <div className="mb-1.5 grid grid-cols-7 gap-2 text-center text-[11px] font-semibold text-slate-500">
            {WEEKDAYS.map((w) => (
              <div key={w}>{w}</div>
            ))}
          </div>
          <div className="grid grid-cols-2 gap-2 sm:grid-cols-4 md:grid-cols-7">
            {days.length > 0 &&
              Array.from({ length: days[0].weekday }).map((_, idx) => (
                <div key={`pad-period-${idx}`} className="hidden md:block" />
              ))}
            {days.map(renderDayCard)}
          </div>
        </div>
      ) : view === 'monthly' ? (
        <div>
          <div className="mb-1.5 grid grid-cols-7 gap-2 text-center text-[11px] font-semibold text-slate-500">
            {WEEKDAYS.map((w) => (
              <div key={w}>{w}</div>
            ))}
          </div>
          <div className="grid grid-cols-2 gap-2 sm:grid-cols-4 md:grid-cols-7">
            {monthDays.length > 0 &&
              Array.from({ length: monthDays[0].weekday }).map((_, idx) => (
                <div key={`pad-${idx}`} className="hidden md:block" />
              ))}
            {monthDays.map(renderDayCard)}
          </div>
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 md:grid-cols-7">
          {(weeks[weekIndex] ?? []).map(renderDayCard)}
        </div>
      )}
    </div>
  )
}
