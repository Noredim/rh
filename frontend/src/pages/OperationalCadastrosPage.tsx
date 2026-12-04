import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { CalendarOff, Calculator, Clock, FileCheck2, Layers, Users } from 'lucide-react'
import { apiFetch } from '@/api/client'
import { useAuth } from '@/features/auth/AuthContext'

export function OperationalCadastrosPage() {
  const { activeTenant } = useAuth()
  const qc = useQueryClient()
  const [feedback, setFeedback] = useState<string | null>(null)

  // Employee form
  const [regNum, setRegNum] = useState('')
  const [fullName, setFullName] = useState('')
  const [roleTitle, setRoleTitle] = useState('Operador')
  const [empProfile, setEmpProfile] = useState('CLT_URBAN_GENERAL')

  // Absence form
  const [absEmpId, setAbsEmpId] = useState('')
  const [absType, setAbsType] = useState('VACATION')
  const [absStart, setAbsStart] = useState('2027-06-01')
  const [absEnd, setAbsEnd] = useState('2027-06-15')

  // Shift form
  const [shiftCode, setShiftCode] = useState('')
  const [shiftName, setShiftName] = useState('')
  const [shiftStart, setShiftStart] = useState('08:00')
  const [shiftEnd, setShiftEnd] = useState('17:00')
  const [shiftD1, setShiftD1] = useState(false)
  const [shift12x36, setShift12x36] = useState(false)

  // Demand form
  const [demShiftId, setDemShiftId] = useState('')
  const [demHeadcount, setDemHeadcount] = useState(1)
  const [demWeekday, setDemWeekday] = useState<string>('')

  // Agreement form
  const [agCode, setAgCode] = useState('')
  const [agTitle, setAgTitle] = useState('')
  const [agFrom, setAgFrom] = useState('2027-01-01')
  const [agTo, setAgTo] = useState('2027-12-31')
  const [ag12x36, setAg12x36] = useState(true)

  // Smart Staffing Estimator
  const [postsPerDay, setPostsPerDay] = useState(2)
  const [opDays, setOpDays] = useState(7)
  const [regimeType, setRegimeType] = useState<'5x2' | '6x1' | '12x36' | 'custom'>('12x36')
  const [coverageMode, setCoverageMode] = useState<'single_shift' | '24h'>('single_shift')
  const [customDays, setCustomDays] = useState(5)
  const [margin, setMargin] = useState(10)

  const { data: employees = [] } = useQuery({
    queryKey: ['employees', activeTenant?.id],
    queryFn: () =>
      apiFetch<Array<{ id: string; registration_number: string; full_name: string; role_title: string; legal_profile_code: string }>>('/employees'),
    enabled: Boolean(activeTenant),
  })

  const { data: shifts = [] } = useQuery({
    queryKey: ['shifts', activeTenant?.id],
    queryFn: () =>
      apiFetch<Array<{ id: string; code: string; name: string; start_time: string; end_time: string; is_12x36: boolean }>>('/shifts'),
    enabled: Boolean(activeTenant),
  })

  const { data: demands = [] } = useQuery({
    queryKey: ['demand', activeTenant?.id],
    queryFn: () =>
      apiFetch<Array<{ id: string; shift_template_id: string; weekday: number | null; required_headcount: number }>>('/demand'),
    enabled: Boolean(activeTenant),
  })

  const { data: agreements = [] } = useQuery({
    queryKey: ['agreements', activeTenant?.id],
    queryFn: () =>
      apiFetch<Array<{ id: string; code: string; title: string; valid_from: string; valid_to: string; allows_12x36: boolean; is_expired: boolean }>>('/agreements'),
    enabled: Boolean(activeTenant),
  })

  const createEmp = useMutation({
    mutationFn: () =>
      apiFetch('/employees', {
        method: 'POST',
        body: JSON.stringify({
          registration_number: regNum,
          full_name: fullName,
          role_title: roleTitle,
          legal_profile_code: empProfile,
        }),
      }),
    onSuccess: () => {
      setRegNum('')
      setFullName('')
      setFeedback('Funcionário cadastrado com sucesso.')
      void qc.invalidateQueries({ queryKey: ['employees'] })
    },
    onError: (err: Error) => setFeedback(err.message),
  })

  const createAbsence = useMutation({
    mutationFn: () =>
      apiFetch<{ id: string; warnings: string[] }>(`/employees/${absEmpId}/absences`, {
        method: 'POST',
        body: JSON.stringify({ absence_type: absType, start_date: absStart, end_date: absEnd }),
      }),
    onSuccess: (res) => {
      const warn = res.warnings?.length ? ` (${res.warnings.join(' ')})` : ''
      setFeedback(`Afastamento/férias registrado.${warn}`)
    },
    onError: (err: Error) => setFeedback(err.message),
  })

  const createShift = useMutation({
    mutationFn: () =>
      apiFetch('/shifts', {
        method: 'POST',
        body: JSON.stringify({
          code: shiftCode,
          name: shiftName,
          start_time: shiftStart,
          end_time: shiftEnd,
          end_day_offset: shiftD1 ? 1 : 0,
          break_start: '12:00',
          break_end: '13:00',
          is_12x36: shift12x36,
        }),
      }),
    onSuccess: () => {
      setShiftCode('')
      setShiftName('')
      setFeedback('Turno criado com sucesso.')
      void qc.invalidateQueries({ queryKey: ['shifts'] })
    },
    onError: (err: Error) => setFeedback(err.message),
  })

  const createDemand = useMutation({
    mutationFn: () =>
      apiFetch('/demand', {
        method: 'POST',
        body: JSON.stringify({
          shift_template_id: demShiftId,
          required_headcount: demHeadcount,
          weekday: demWeekday === '' ? null : Number(demWeekday),
        }),
      }),
    onSuccess: () => {
      setFeedback('Demanda operacional cadastrada na ferramenta.')
      void qc.invalidateQueries({ queryKey: ['demand'] })
    },
    onError: (err: Error) => setFeedback(err.message),
  })

  const createAgreement = useMutation({
    mutationFn: () =>
      apiFetch('/agreements', {
        method: 'POST',
        body: JSON.stringify({
          code: agCode,
          title: agTitle,
          valid_from: agFrom,
          valid_to: agTo,
          allows_12x36: ag12x36,
          allows_overtime_comp: true,
        }),
      }),
    onSuccess: () => {
      setAgCode('')
      setAgTitle('')
      setFeedback('Instrumento coletivo (ACT/CCT) cadastrado.')
      void qc.invalidateQueries({ queryKey: ['agreements'] })
    },
    onError: (err: Error) => setFeedback(err.message),
  })

  const estimate = useMutation({
    mutationFn: () =>
      apiFetch<{
        theoretical_minimum_headcount: number
        recommended_with_absenteeism_margin: number
        explanation: string
        premises: string[]
      }>('/staffing/estimate', {
        method: 'POST',
        body: JSON.stringify({
          posts_per_day: postsPerDay,
          operation_days_per_week: opDays,
          regime_type: regimeType,
          coverage_mode: coverageMode,
          work_days_per_employee_week: regimeType === 'custom' ? customDays : null,
          absenteeism_margin_percent: margin,
        }),
      }),
  })

  const shiftMap = new Map(shifts.map((s) => [s.id, s]))

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Cadastros Operacionais e Dimensionamento</h1>
        <p className="text-sm text-slate-600">
          Gerencie efetivo, férias, turnos, demandas, acordos e dimensionamento 100% dentro da plataforma.
        </p>
      </div>

      {feedback && (
        <div className="rounded-lg border border-slate-300 bg-white px-4 py-2.5 text-sm font-medium text-slate-800">
          {feedback}
        </div>
      )}

      {/* Smart Staffing Estimator */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="mb-3 flex items-center gap-2">
          <Calculator className="h-4 w-4 text-brand-600" />
          <h2 className="text-sm font-semibold text-slate-900">Dimensionamento Inteligente (RF013)</h2>
        </div>
        <div className="grid grid-cols-2 gap-3 text-xs md:grid-cols-6">
          <label>
            <span className="text-slate-600">Regime da equipe</span>
            <select
              value={regimeType}
              onChange={(e) => setRegimeType(e.target.value as typeof regimeType)}
              className="mt-1 w-full rounded border border-slate-300 bg-white px-2.5 py-1.5"
            >
              <option value="5x2">5x2 (5 jor/sem)</option>
              <option value="6x1">6x1 (6 jor/sem)</option>
              <option value="12x36">12x36 (média 3,5/sem)</option>
              <option value="custom">Personalizado</option>
            </select>
          </label>
          <label>
            <span className="text-slate-600">Cobertura por posto</span>
            <select
              value={coverageMode}
              onChange={(e) => setCoverageMode(e.target.value as typeof coverageMode)}
              className="mt-1 w-full rounded border border-slate-300 bg-white px-2.5 py-1.5"
            >
              <option value="single_shift">1 turno/dia (8h ou 12h)</option>
              <option value="24h">24h contínuas (Dia + Noite)</option>
            </select>
          </label>
          <label>
            <span className="text-slate-600">Postos simultâneos</span>
            <input
              type="number"
              min={1}
              value={postsPerDay}
              onChange={(e) => setPostsPerDay(Number(e.target.value))}
              className="mt-1 w-full rounded border border-slate-300 px-2.5 py-1.5"
            />
          </label>
          <label>
            <span className="text-slate-600">Dias op./semana</span>
            <input
              type="number"
              min={1}
              max={7}
              value={opDays}
              onChange={(e) => setOpDays(Number(e.target.value))}
              className="mt-1 w-full rounded border border-slate-300 px-2.5 py-1.5"
            />
          </label>
          {regimeType === 'custom' ? (
            <label>
              <span className="text-slate-600">Jornadas/pessoa</span>
              <input
                type="number"
                step="0.5"
                value={customDays}
                onChange={(e) => setCustomDays(Number(e.target.value))}
                className="mt-1 w-full rounded border border-slate-300 px-2.5 py-1.5"
              />
            </label>
          ) : (
            <label>
              <span className="text-slate-600">Margem absenteísmo (%)</span>
              <input
                type="number"
                value={margin}
                onChange={(e) => setMargin(Number(e.target.value))}
                className="mt-1 w-full rounded border border-slate-300 px-2.5 py-1.5"
              />
            </label>
          )}
          <div className="flex items-end">
            <button
              type="button"
              onClick={() => estimate.mutate()}
              className="w-full rounded-lg bg-brand-600 px-3 py-2 font-semibold text-white hover:bg-brand-700"
            >
              Calcular Efetivo
            </button>
          </div>
        </div>

        {estimate.data && (
          <div className="mt-4 rounded-lg border border-brand-200 bg-brand-50/50 p-3 text-xs">
            <div className="text-sm font-bold text-slate-900">
              Mínimo teórico: {estimate.data.theoretical_minimum_headcount} pessoa(s) | Com reserva ({margin}%):{' '}
              {estimate.data.recommended_with_absenteeism_margin} pessoa(s)
            </div>
            <p className="mt-1 font-medium text-slate-800">{estimate.data.explanation}</p>
            <ul className="mt-1.5 list-disc pl-4 text-slate-600">
              {estimate.data.premises.slice(1).map((p, i) => (
                <li key={i}>{p}</li>
              ))}
            </ul>
          </div>
        )}
      </div>

      {/* Employees & Absences */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="mb-3 flex items-center gap-2">
            <Users className="h-4 w-4 text-brand-600" />
            <h2 className="text-sm font-semibold text-slate-900">Funcionários ({employees.length})</h2>
          </div>

          <div className="mb-4 grid grid-cols-2 gap-2 text-xs">
            <input
              placeholder="Matrícula (ex: 1001)"
              value={regNum}
              onChange={(e) => setRegNum(e.target.value)}
              className="rounded-lg border border-slate-300 px-3 py-2"
            />
            <input
              placeholder="Nome completo"
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              className="rounded-lg border border-slate-300 px-3 py-2"
            />
            <input
              placeholder="Cargo"
              value={roleTitle}
              onChange={(e) => setRoleTitle(e.target.value)}
              className="rounded-lg border border-slate-300 px-3 py-2"
            />
            <select
              value={empProfile}
              onChange={(e) => setEmpProfile(e.target.value)}
              className="rounded-lg border border-slate-300 bg-white px-3 py-2"
            >
              <option value="CLT_URBAN_GENERAL">CLT Urbana Geral</option>
              <option value="CLT_URBAN_12X36">CLT Urbana 12x36</option>
              <option value="CLT_COMMERCE">CLT Comércio</option>
            </select>
            <button
              type="button"
              onClick={() => createEmp.mutate()}
              className="col-span-2 rounded-lg bg-brand-600 px-4 py-2 font-semibold text-white hover:bg-brand-700"
            >
              Cadastrar Funcionário
            </button>
          </div>

          <div className="max-h-48 divide-y divide-slate-100 overflow-y-auto text-xs">
            {employees.map((e) => (
              <div key={e.id} className="flex justify-between py-2">
                <span>
                  <strong>{e.registration_number}</strong> — {e.full_name}
                </span>
                <span className="text-slate-500">{e.legal_profile_code}</span>
              </div>
            ))}
          </div>
        </div>

        {/* Vacations / Absences */}
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="mb-3 flex items-center gap-2">
            <CalendarOff className="h-4 w-4 text-brand-600" />
            <h2 className="text-sm font-semibold text-slate-900">Férias e Afastamentos (CT20)</h2>
          </div>
          <div className="grid grid-cols-2 gap-2 text-xs">
            <select
              value={absEmpId}
              onChange={(e) => setAbsEmpId(e.target.value)}
              className="col-span-2 rounded-lg border border-slate-300 bg-white px-3 py-2"
            >
              <option value="">Selecione o funcionário...</option>
              {employees.map((e) => (
                <option key={e.id} value={e.id}>
                  {e.registration_number} — {e.full_name}
                </option>
              ))}
            </select>
            <select
              value={absType}
              onChange={(e) => setAbsType(e.target.value)}
              className="rounded-lg border border-slate-300 bg-white px-3 py-2"
            >
              <option value="VACATION">Férias</option>
              <option value="MEDICAL">Afastamento Médico</option>
              <option value="LEAVE">Licença</option>
            </select>
            <div className="flex items-center text-[11px] text-slate-500">Bloqueia alocação automática</div>
            <input
              type="date"
              value={absStart}
              onChange={(e) => setAbsStart(e.target.value)}
              className="rounded-lg border border-slate-300 px-3 py-2"
            />
            <input
              type="date"
              value={absEnd}
              onChange={(e) => setAbsEnd(e.target.value)}
              className="rounded-lg border border-slate-300 px-3 py-2"
            />
            <button
              type="button"
              disabled={!absEmpId}
              onClick={() => createAbsence.mutate()}
              className="col-span-2 rounded-lg border border-slate-300 bg-slate-800 px-4 py-2 font-semibold text-white disabled:opacity-40"
            >
              Registrar Férias / Afastamento
            </button>
          </div>
        </div>
      </div>

      {/* Shifts & Demand */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="mb-3 flex items-center gap-2">
            <Clock className="h-4 w-4 text-brand-600" />
            <h2 className="text-sm font-semibold text-slate-900">Turnos Cadastrados ({shifts.length})</h2>
          </div>
          <div className="mb-4 grid grid-cols-2 gap-2 text-xs">
            <input
              placeholder="Código (ex: M1)"
              value={shiftCode}
              onChange={(e) => setShiftCode(e.target.value)}
              className="rounded-lg border border-slate-300 px-3 py-2"
            />
            <input
              placeholder="Nome do Turno"
              value={shiftName}
              onChange={(e) => setShiftName(e.target.value)}
              className="rounded-lg border border-slate-300 px-3 py-2"
            />
            <input
              type="time"
              value={shiftStart}
              onChange={(e) => setShiftStart(e.target.value)}
              className="rounded-lg border border-slate-300 px-3 py-2"
            />
            <input
              type="time"
              value={shiftEnd}
              onChange={(e) => setShiftEnd(e.target.value)}
              className="rounded-lg border border-slate-300 px-3 py-2"
            />
            <label className="flex items-center gap-1.5">
              <input type="checkbox" checked={shiftD1} onChange={(e) => setShiftD1(e.target.checked)} />
              <span>Termina no dia seguinte (D+1)</span>
            </label>
            <label className="flex items-center gap-1.5">
              <input type="checkbox" checked={shift12x36} onChange={(e) => setShift12x36(e.target.checked)} />
              <span>Turno 12x36</span>
            </label>
            <button
              type="button"
              onClick={() => createShift.mutate()}
              className="col-span-2 rounded-lg bg-brand-600 px-4 py-2 font-semibold text-white hover:bg-brand-700"
            >
              Criar Turno
            </button>
          </div>
          <div className="max-h-40 divide-y divide-slate-100 overflow-y-auto text-xs">
            {shifts.map((s) => (
              <div key={s.id} className="flex justify-between py-2">
                <span>
                  <strong>{s.code}</strong> — {s.name}
                </span>
                <span className="text-slate-500">
                  {s.start_time}–{s.end_time} {s.is_12x36 ? '(12x36)' : ''}
                </span>
              </div>
            ))}
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="mb-3 flex items-center gap-2">
            <Layers className="h-4 w-4 text-brand-600" />
            <h2 className="text-sm font-semibold text-slate-900">Demanda Operacional — Vagas ({demands.length})</h2>
          </div>
          <div className="mb-4 grid grid-cols-2 gap-2 text-xs">
            <select
              value={demShiftId}
              onChange={(e) => setDemShiftId(e.target.value)}
              className="col-span-2 rounded-lg border border-slate-300 bg-white px-3 py-2"
            >
              <option value="">Selecione o turno para cobertura...</option>
              {shifts.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.code} — {s.name} ({s.start_time}–{s.end_time})
                </option>
              ))}
            </select>
            <label>
              <span className="text-slate-600">Vagas por dia</span>
              <input
                type="number"
                min={1}
                value={demHeadcount}
                onChange={(e) => setDemHeadcount(Number(e.target.value))}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-1.5"
              />
            </label>
            <label>
              <span className="text-slate-600">Dia da semana</span>
              <select
                value={demWeekday}
                onChange={(e) => setDemWeekday(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5"
              >
                <option value="">Todos os dias</option>
                <option value="0">Segunda</option>
                <option value="1">Terça</option>
                <option value="2">Quarta</option>
                <option value="3">Quinta</option>
                <option value="4">Sexta</option>
                <option value="5">Sábado</option>
                <option value="6">Domingo</option>
              </select>
            </label>
            <button
              type="button"
              disabled={!demShiftId}
              onClick={() => createDemand.mutate()}
              className="col-span-2 rounded-lg bg-brand-600 px-4 py-2 font-semibold text-white disabled:opacity-40"
            >
              Cadastrar Demanda
            </button>
          </div>
          <div className="max-h-40 divide-y divide-slate-100 overflow-y-auto text-xs">
            {demands.map((d) => {
              const sh = shiftMap.get(d.shift_template_id)
              return (
                <div key={d.id} className="flex justify-between py-2">
                  <span>Turno: <strong>{sh ? sh.code : d.shift_template_id.slice(0, 8)}</strong></span>
                  <span><strong>{d.required_headcount}</strong> vaga(s)</span>
                </div>
              )
            })}
          </div>
        </div>
      </div>

      {/* Collective Agreements */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="mb-3 flex items-center gap-2">
          <FileCheck2 className="h-4 w-4 text-brand-600" />
          <h2 className="text-sm font-semibold text-slate-900">Instrumentos Coletivos — ACT/CCT ({agreements.length})</h2>
        </div>
        <div className="mb-4 grid grid-cols-2 gap-2 text-xs md:grid-cols-6">
          <input
            placeholder="Código (ex: ACT-2027)"
            value={agCode}
            onChange={(e) => setAgCode(e.target.value)}
            className="rounded-lg border border-slate-300 px-3 py-2"
          />
          <input
            placeholder="Título do Acordo"
            value={agTitle}
            onChange={(e) => setAgTitle(e.target.value)}
            className="rounded-lg border border-slate-300 px-3 py-2 md:col-span-2"
          />
          <input
            type="date"
            value={agFrom}
            onChange={(e) => setAgFrom(e.target.value)}
            className="rounded-lg border border-slate-300 px-3 py-2"
          />
          <input
            type="date"
            value={agTo}
            onChange={(e) => setAgTo(e.target.value)}
            className="rounded-lg border border-slate-300 px-3 py-2"
          />
          <button
            type="button"
            onClick={() => createAgreement.mutate()}
            className="rounded-lg bg-brand-600 px-3 py-2 font-semibold text-white hover:bg-brand-700"
          >
            Salvar ACT/CCT
          </button>
        </div>
        <label className="mb-3 inline-flex items-center gap-1.5 text-xs">
          <input type="checkbox" checked={ag12x36} onChange={(e) => setAg12x36(e.target.checked)} />
          <span>Autoriza escala 12x36 (CLT art. 59-A)</span>
        </label>
        <div className="divide-y divide-slate-100 text-xs">
          {agreements.map((a) => (
            <div key={a.id} className="flex justify-between py-2">
              <span><strong>{a.code}</strong> — {a.title}</span>
              <span className="text-slate-500">{a.valid_from} até {a.valid_to}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}
