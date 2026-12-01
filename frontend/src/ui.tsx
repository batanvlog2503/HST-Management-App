import { useEffect, useId, useRef, type ReactNode } from 'react'
import { AlertCircle, ArrowLeft, ArrowRight, Building2, Inbox, LoaderCircle, X } from 'lucide-react'

export function Brand({ mini = false }: { mini?: boolean }) {
  return <div className="brand"><span className="brand-mark"><Building2 size={21} strokeWidth={2} /></span>
    {!mini && <span className="brand-copy"><strong>NONIMAKE</strong><small>BUILDING OS</small></span>}</div>
}

export function Badge({ children, state = '' }: { children: ReactNode; state?: string }) {
  return <span className={`badge state-${state}`}><span className="badge-dot" />{children}</span>
}

export function ErrorLine({ children }: { children: ReactNode }) {
  return children ? <div className="notice error" role="alert"><AlertCircle size={17} /> <span>{children}</span></div> : null
}

export function Busy({ label = 'Đang tải dữ liệu…' }: { label?: string }) {
  return <div className="empty" role="status"><LoaderCircle className="spin" size={24} /><span>{label}</span></div>
}

export function Empty({ title = 'Chưa có dữ liệu', subtitle = '' }: { title?: string; subtitle?: string }) {
  return <div className="empty"><Inbox size={25} /><strong>{title}</strong>{subtitle && <span>{subtitle}</span>}</div>
}

export function Modal({ title, onClose, children, wide = false }: {
  title: string; onClose: () => void; children: ReactNode; wide?: boolean
}) {
  const dialog = useRef<HTMLDialogElement>(null)
  const titleId = useId()
  useEffect(() => { dialog.current?.showModal() }, [])
  return <dialog ref={dialog} className={`modal ${wide ? 'modal-wide' : ''}`} aria-labelledby={titleId}
    onCancel={event => { event.preventDefault(); onClose() }}
    onClick={event => { if (event.target === event.currentTarget) onClose() }}>
    <div className="modal-inner">
      <header className="modal-header"><h2 id={titleId}>{title}</h2><button type="button" className="icon-button" aria-label="Đóng" onClick={onClose}><X size={20}/></button></header>
      {children}
    </div>
  </dialog>
}

export function PageTitle({ title, subtitle, children }: { title: string; subtitle: string; children?: ReactNode }) {
  return <header className="page-heading"><div><h1>{title}</h1><p>{subtitle}</p></div><div className="page-actions">{children}</div></header>
}

export function Pagination({ total, size, page, change }: {
  total: number; size: number; page: number; change: (page: number) => void
}) {
  const last = Math.max(1, Math.ceil(total / size))
  return <footer className="pagination">
    <span>{total ? `${(page - 1) * size + 1}–${Math.min(page * size, total)} / ${total} bản ghi` : '0 bản ghi'}</span>
    <div className="inline-flex items-center gap-2">
      <button className="icon-button border-button" aria-label="Trang trước" disabled={page <= 1} onClick={() => change(page - 1)}><ArrowLeft size={16}/></button>
      <span>Trang {page} / {last}</span>
      <button className="icon-button border-button" aria-label="Trang sau" disabled={page >= last} onClick={() => change(page + 1)}><ArrowRight size={16}/></button>
    </div>
  </footer>
}
