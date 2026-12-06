const clpFmt = new Intl.NumberFormat('es-CL', { style: 'currency', currency: 'CLP', maximumFractionDigits: 0 })
const numFmt = new Intl.NumberFormat('es-CL', { maximumFractionDigits: 1 })

export const fmtClp = (v: number | null | undefined) => (v == null ? '—' : clpFmt.format(v))
export const fmtUsd = (v: number | null | undefined) => (v == null ? '—' : `US$ ${v.toFixed(2)}`)
export const fmtNum = (v: number | null | undefined, signed = false) =>
  v == null ? '—' : (signed && v > 0 ? '+' : '') + numFmt.format(v).replace('-', '−')
export const fmtPct = (v: number | null | undefined) => (v == null ? '—' : `${numFmt.format(v)} %`)

export function fmtDate(iso: string | null | undefined) {
  if (!iso) return '—'
  const d = new Date(iso.length === 10 ? iso + 'T12:00:00' : iso)
  return d.toLocaleDateString('es-CL', { day: 'numeric', month: 'short', year: 'numeric' })
}

export const TIER_LABEL: Record<string, string> = { principal: 'Principal', secundario: 'Secundario' }
