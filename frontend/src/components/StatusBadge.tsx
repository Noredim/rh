import { AlertCircle, CheckCircle2, HelpCircle, ShieldAlert } from 'lucide-react'
import type { ValidationStatus } from '@/types/api'

const CONFIG: Record<
  ValidationStatus,
  { bg: string; text: string; border: string; Icon: typeof CheckCircle2 }
> = {
  'VÁLIDO NO PERFIL': {
    bg: 'bg-emerald-50',
    text: 'text-emerald-800',
    border: 'border-emerald-300',
    Icon: CheckCircle2,
  },
  CONDICIONAL: {
    bg: 'bg-amber-50',
    text: 'text-amber-800',
    border: 'border-amber-300',
    Icon: ShieldAlert,
  },
  INVÁLIDO: {
    bg: 'bg-rose-50',
    text: 'text-rose-800',
    border: 'border-rose-300',
    Icon: AlertCircle,
  },
  INCONCLUSIVO: {
    bg: 'bg-slate-100',
    text: 'text-slate-800',
    border: 'border-slate-300',
    Icon: HelpCircle,
  },
}

export function StatusBadge({ status }: { status: ValidationStatus }) {
  const cfg = CONFIG[status] ?? CONFIG.INCONCLUSIVO
  const Icon = cfg.Icon
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-md border px-2.5 py-1 text-xs font-semibold ${cfg.bg} ${cfg.text} ${cfg.border}`}
    >
      <Icon className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
      <span>{status}</span>
    </span>
  )
}
