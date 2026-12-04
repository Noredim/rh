import { useState } from 'react'
import { HelpCircle, X } from 'lucide-react'

export function LegalReferencePopover() {
  const [open, setOpen] = useState(false)

  return (
    <div className="relative inline-block">
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        className="inline-flex items-center gap-1.5 rounded-md border border-brand-200 bg-brand-50 px-2.5 py-1 text-xs font-semibold text-brand-800 hover:bg-brand-100"
      >
        <HelpCircle className="h-3.5 w-3.5" />
        Referência Legal 12x36 (44h / 42h / 40h)
      </button>

      {open && (
        <div className="absolute right-0 z-50 mt-2 w-[min(92vw,720px)] rounded-xl border border-slate-300 bg-white p-4 text-xs shadow-xl">
          <div className="mb-2 flex items-center justify-between">
            <div className="font-bold text-slate-900">
              Referência Legal — Total de Horas Mensais na Escala 12x36 (Teto Semanal × Dias ÷ 7)
            </div>
            <button
              type="button"
              onClick={() => setOpen(false)}
              aria-label="Fechar referência legal"
              className="rounded p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
            >
              <X className="h-4 w-4" />
            </button>
          </div>

          <p className="mb-3 text-[11px] text-slate-600">
            Decreto 13.173/2026 art. 3º e Portaria MTE 2.041/2026 art. 8º: os tetos abaixo representam o{' '}
            <strong>limite de horas legais</strong> (já considerando a hora noturna ficta 8/7). Não confundir com o
            divisor salarial 220/210/200.
          </p>

          <div className="overflow-x-auto">
            <table className="w-full border-collapse text-left text-[11px]">
              <thead>
                <tr className="border-b border-slate-300 bg-slate-50 text-slate-700">
                  <th className="py-1.5 px-2 font-semibold">Vigência</th>
                  <th className="py-1.5 px-2 font-semibold">Divisor</th>
                  <th className="py-1.5 px-2 font-semibold">28 dias</th>
                  <th className="py-1.5 px-2 font-semibold">29 dias</th>
                  <th className="py-1.5 px-2 font-semibold">30 dias</th>
                  <th className="py-1.5 px-2 font-semibold">31 dias</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200">
                <tr>
                  <td className="py-1.5 px-2 font-semibold">44h/sem (até 15/12/2026)</td>
                  <td className="py-1.5 px-2">220</td>
                  <td className="py-1.5 px-2">176h00m</td>
                  <td className="py-1.5 px-2">182h17m</td>
                  <td className="py-1.5 px-2">188h34m</td>
                  <td className="py-1.5 px-2 font-semibold">194h51m</td>
                </tr>
                <tr>
                  <td className="py-1.5 px-2 font-semibold">42h/sem (16/12/2026–15/12/2027)</td>
                  <td className="py-1.5 px-2">210</td>
                  <td className="py-1.5 px-2">168h00m</td>
                  <td className="py-1.5 px-2">174h00m</td>
                  <td className="py-1.5 px-2">180h00m</td>
                  <td className="py-1.5 px-2 font-semibold">186h00m</td>
                </tr>
                <tr>
                  <td className="py-1.5 px-2 font-semibold">40h/sem (a partir de 16/12/2027)</td>
                  <td className="py-1.5 px-2">200</td>
                  <td className="py-1.5 px-2">160h00m</td>
                  <td className="py-1.5 px-2">165h43m</td>
                  <td className="py-1.5 px-2">171h26m</td>
                  <td className="py-1.5 px-2 font-semibold">177h09m</td>
                </tr>
              </tbody>
            </table>
          </div>

          <div className="mt-3 mb-1 font-bold text-slate-900">
            Comparativo Prático (Com Intervalo 1h vs. Sem Intervalo — Horas Fictas 8/7)
          </div>
          <div className="overflow-x-auto">
            <table className="w-full border-collapse text-left text-[11px]">
              <thead>
                <tr className="border-b border-slate-300 bg-slate-50 text-slate-700">
                  <th className="py-1.5 px-2 font-semibold">Cenário</th>
                  <th className="py-1.5 px-2 font-semibold">Por Plantão</th>
                  <th className="py-1.5 px-2 font-semibold">15 Plantões (30d)</th>
                  <th className="py-1.5 px-2 font-semibold">16 Plantões (31d)</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200">
                <tr>
                  <td className="py-1.5 px-2 font-semibold">Diurno · Com 1h intervalo</td>
                  <td className="py-1.5 px-2">11h00m</td>
                  <td className="py-1.5 px-2">165h00m</td>
                  <td className="py-1.5 px-2">176h00m</td>
                </tr>
                <tr>
                  <td className="py-1.5 px-2 font-semibold">Diurno · Sem intervalo</td>
                  <td className="py-1.5 px-2">12h00m</td>
                  <td className="py-1.5 px-2">180h00m</td>
                  <td className="py-1.5 px-2">192h00m</td>
                </tr>
                <tr>
                  <td className="py-1.5 px-2 font-semibold">Noturno · Com 1h intervalo</td>
                  <td className="py-1.5 px-2">11h00m → <strong>11h51m</strong> c/ ficta</td>
                  <td className="py-1.5 px-2">165h00m → <strong>177h51m</strong></td>
                  <td className="py-1.5 px-2">176h00m → <strong>189h43m</strong></td>
                </tr>
                <tr>
                  <td className="py-1.5 px-2 font-semibold">Noturno · Sem intervalo</td>
                  <td className="py-1.5 px-2">12h00m → <strong>13h00m</strong> c/ ficta</td>
                  <td className="py-1.5 px-2">180h00m → <strong>195h00m</strong></td>
                  <td className="py-1.5 px-2">192h00m → <strong>208h00m</strong></td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  )
}
