import { useEffect, useState, type FormEvent } from 'react'
import { Archive, ArrowDownToLine, CloudUpload, HardDrive, Pencil, Plus, RotateCcw, Search, ShieldCheck, Trash2 } from 'lucide-react'
import { api, dateTimeLabel, download, fold, message, params, useDebounce, useQuery,
  type Audit, type BackupFile, type Page, type Portfolio, type User } from './api'
import { catalogs, roles } from './catalog'
import { Badge, Busy, Empty, ErrorLine, Modal, PageTitle, Pagination } from './ui'

export function Accounts({ portfolio, current, revision, refresh }: {
  portfolio: Portfolio[]; current: User; revision: number; refresh: (text: string) => void
}) {
  const [q, setQuery] = useState('')
  const [role, setRole] = useState('')
  const [status, setStatus] = useState('')
  const [editing, setEditing] = useState<User | 'new' | null>(null)
  const [deleting, setDeleting] = useState<User | null>(null)
  const query = useDebounce(q)
  const { data, error } = useQuery<User[]>('/users' + params({ q: query, role, status }), [], revision)
  return <>
    <PageTitle title="Tài khoản & phân quyền" subtitle="Quyền theo chức vụ và danh sách tòa nhà được giao.">
      <button className="button primary" onClick={() => setEditing('new')}><Plus size={18}/> Thêm tài khoản</button>
    </PageTitle>
    <div className="panel">
      <div className="table-filters"><label className="search-control"><Search size={17}/><input aria-label="Tìm tài khoản" placeholder="Tìm tài khoản…" value={q} onChange={event => setQuery(event.target.value)}/></label>
        <select className="control compact" value={role} aria-label="Vai trò" onChange={event => setRole(event.target.value)}><option value="">Mọi vai trò</option>{Object.entries(roles).map(([key, value]) => <option key={key} value={key}>{value}</option>)}</select>
        <select className="control compact" value={status} aria-label="Trạng thái tài khoản" onChange={event => setStatus(event.target.value)}><option value="">Mọi trạng thái</option><option value="active">Đang hoạt động</option><option value="inactive">Đã khóa</option></select>
      </div>
      <ErrorLine>{error}</ErrorLine>
      {!error && (!data ? <Busy/> : !data.length ? <Empty title="Không tìm thấy tài khoản"/> :
        <div className="table-scroll"><table className="data-table"><thead><tr><th>Tài khoản</th><th>Vai trò</th><th>Tòa nhà</th><th>Trạng thái</th><th aria-label="Thao tác"/></tr></thead>
          <tbody>{data.map(user => <tr key={user.id}><td><div className="row-link"><span className="row-icon"><ShieldCheck size={17}/></span><span><strong>{user.display_name}</strong><small>{user.username}</small></span></div></td>
            <td>{roles[user.role]}</td><td>{user.role === 'admin' ? 'Toàn hệ thống' : user.building_ids?.length ?
              portfolio.filter(tower => user.building_ids?.includes(tower.id)).map(tower => tower.code).join(', ') : 'Chưa được cấp'}</td>
            <td><Badge state={user.active ? 'active' : 'inactive'}>{user.active ? 'Đang hoạt động' : 'Đã khóa'}</Badge></td>
            <td><div className="row-actions"><button className="icon-button" aria-label={`Sửa tài khoản ${user.username}`} onClick={() => setEditing(user)}><Pencil size={16}/></button>
              {user.id !== current.id && <button className="icon-button danger-text" aria-label={`Xóa tài khoản ${user.username}`} onClick={() => setDeleting(user)}><Trash2 size={16}/></button>}</div></td></tr>)}</tbody></table></div>)}
    </div>
    {editing && <AccountForm portfolio={portfolio} account={editing === 'new' ? undefined : editing}
      close={() => setEditing(null)} done={() => { setEditing(null); refresh('Đã lưu tài khoản.'); if (editing !== 'new' && editing.id === current.id) void api('/auth/me').catch(() => window.dispatchEvent(new Event('session-ended'))) }}/>}
    {deleting && <DeleteAccount user={deleting} close={() => setDeleting(null)}
      done={() => { setDeleting(null); refresh('Đã xóa tài khoản.') }}/>}
  </>
}

function AccountForm({ portfolio, account, close, done }: { portfolio: Portfolio[]; account?: User; close: () => void; done: () => void }) {
  const [role, setRole] = useState<User['role']>(account?.role ?? 'operator')
  const [grants, setGrants] = useState(account?.building_ids ?? [])
  const [q, setQuery] = useState('')
  const [error, setError] = useState('')
  const [waiting, setWaiting] = useState(false)
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    setWaiting(true); setError('')
    try {
      await api('/users' + (account ? '/' + account.id : ''), {
        method: account ? 'PUT' : 'POST', body: {
          username: form.get('username'), display_name: form.get('display_name'), password: form.get('password') || null,
          active: form.get('active') === 'on', role, building_ids: role === 'admin' ? [] : grants,
        },
      })
      done()
    } catch (error) { setError(message(error)) } finally { setWaiting(false) }
  }
  return <Modal title={account ? 'Sửa tài khoản' : 'Thêm tài khoản'} onClose={close} wide>
    <form onSubmit={submit}>
      <div className="form-grid">
        <label className="field">Tên hiển thị<input className="control" name="display_name" defaultValue={account?.display_name} maxLength={120} required/></label>
        <label className="field">Tên đăng nhập<input className="control" name="username" defaultValue={account?.username} minLength={3} maxLength={64} required autoComplete="off"/></label>
        <label className="field">Vai trò<select className="control" value={role} onChange={event => setRole(event.target.value as User['role'])}>
          {Object.entries(roles).map(([key, label]) => <option key={key} value={key}>{label}</option>)}</select></label>
        <label className="field">{account ? 'Mật khẩu mới (tùy chọn)' : 'Mật khẩu'}<input className="control" name="password" type="password"
          minLength={12} maxLength={128} required={!account} autoComplete="new-password"/></label>
        <label className="checkline full"><input type="checkbox" name="active" defaultChecked={account?.active ?? true}/> Tài khoản đang hoạt động</label>
      </div>
      {role !== 'admin' && <fieldset className="grant-list"><legend>Tòa nhà được cấp quyền · {grants.length} đã chọn</legend>
        <input className="control" value={q} onChange={event => setQuery(event.target.value)} placeholder="Tìm tên hoặc mã tòa…" aria-label="Tìm tòa nhà để cấp quyền"/>
        <div className="grant-grid">{portfolio.filter(tower => fold(tower.code + ' ' + tower.name).includes(fold(q))).map(tower =>
          <label className="checkline" key={tower.id}><input type="checkbox" checked={grants.includes(tower.id)}
            onChange={() => setGrants(values => values.includes(tower.id) ? values.filter(id => id !== tower.id) : [...values, tower.id])}/> {tower.name}</label>)}</div>
      </fieldset>}
      <ErrorLine>{error}</ErrorLine>
      <footer className="modal-actions"><button className="button secondary" type="button" onClick={close}>Hủy</button>
        <button className="button primary" disabled={waiting}>Lưu tài khoản</button></footer>
    </form>
  </Modal>
}

function DeleteAccount({ user, close, done }: { user: User; close: () => void; done: () => void }) {
  const [error, setError] = useState('')
  const [pending, setPending] = useState(false)
  return <Modal title="Xóa tài khoản" onClose={close}><p className="modal-copy">Xóa tài khoản <b>{user.username}</b> và kết thúc các phiên đăng nhập của tài khoản này?</p>
    <ErrorLine>{error}</ErrorLine><footer className="modal-actions"><button className="button secondary" onClick={close}>Hủy</button>
      <button className="button danger" disabled={pending} onClick={async () => {
        setPending(true); try { await api('/users/' + user.id, { method: 'DELETE' }); done() }
        catch (error) { setError(message(error)) } finally { setPending(false) }
      }}>Xóa tài khoản</button></footer></Modal>
}

const actions: Record<string, string> = {
  create: 'Thêm mới', update: 'Chỉnh sửa', delete: 'Xóa', login: 'Đăng nhập', password: 'Đổi mật khẩu',
  import: 'Nhập dữ liệu', export: 'Xuất dữ liệu', backup: 'Sao lưu', restore: 'Phục hồi',
}
const entities: Record<string, string> = {
  ...Object.fromEntries(Object.entries(catalogs).map(([key, value]) => [key, value.title])),
  users: 'Tài khoản', backups: 'Sao lưu',
}

export function AuditPage({ scope, portfolio }: { scope: number[]; portfolio: Portfolio[] }) {
  const [action, setAction] = useState('')
  const [entity, setEntity] = useState('')
  const [q, setQuery] = useState('')
  const [page, setPage] = useState(1)
  const query = useDebounce(q)
  const { data, error } = useQuery<Page<Audit>>('/audit' + params({ action, entity, q: query, page }), scope)
  return <>
    <PageTitle title="Nhật ký thao tác" subtitle="Theo dõi thay đổi, đăng nhập và xuất dữ liệu trong phạm vi được phép."/>
    <div className="panel">
      <div className="table-filters"><label className="search-control"><Search size={17}/><input aria-label="Tìm nhật ký" placeholder="Tìm nội dung hoặc mã tài khoản…" value={q}
        maxLength={120} onChange={event => { setQuery(event.target.value); setPage(1) }}/></label>
        <select className="control compact" value={action} aria-label="Lọc thao tác" onChange={event => { setAction(event.target.value); setPage(1) }}><option value="">Mọi thao tác</option>{Object.entries(actions).map(([key, value]) => <option key={key} value={key}>{value}</option>)}</select>
        <select className="control compact" value={entity} aria-label="Lọc danh mục" onChange={event => { setEntity(event.target.value); setPage(1) }}><option value="">Mọi danh mục</option>{Object.entries(entities).map(([key, value]) => <option key={key} value={key}>{value}</option>)}</select>
      </div>
      <ErrorLine>{error}</ErrorLine>{!error && (!data ? <Busy/> : !data.items.length ? <Empty title="Chưa có sự kiện phù hợp"/> :
        <><div className="table-scroll"><table className="data-table"><thead><tr><th>Thời gian</th><th>Tác nhân</th><th>Thao tác</th><th>Danh mục</th><th>Tòa nhà</th><th>Nội dung</th></tr></thead>
          <tbody>{data.items.map(entry => <tr key={entry.id}><td>{dateTimeLabel(entry.created_at)}</td><td>{entry.actor === "system" ? "Hệ thống" : "#" + entry.actor}</td><td>{actions[entry.action] ?? entry.action}</td>
            <td>{entities[entry.entity] ?? entry.entity}</td><td>{entry.building_id ? portfolio.find(tower => tower.id === entry.building_id)?.code ?? `#${entry.building_id}` : 'Toàn hệ thống'}</td>
            <td><strong>{entry.label}</strong>{entry.fields && <small className="audit-detail">{entry.fields.split(',').map(field => {
              const catalog = catalogs[entry.entity as keyof typeof catalogs]
              return catalog?.fields.find(item => item.key === field)?.label ?? ({
                username: 'Tên đăng nhập', display_name: 'Tên hiển thị', password: 'Mật khẩu', role: 'Vai trò',
                building_ids: 'Phạm vi được cấp', active: 'Trạng thái', completed_on: 'Ngày hoàn thành', building_id: 'Tòa nhà',
              } as Record<string, string>)[field] ?? field
            }).join(', ')}</small>}</td></tr>)}</tbody></table></div>
          <Pagination total={data.total} size={data.page_size} page={page} change={setPage}/></>)}
    </div>
  </>
}

const backupKinds: Record<string, string> = { backup: 'Toàn hệ thống', tower: 'Theo tòa nhà', import: 'Tệp đã nạp', 'pre-restore': 'Trước khi phục hồi' }

export function Backups({ portfolio, scope, revision, refresh }: {
  portfolio: Portfolio[]; scope: number[]; revision: number; refresh: (text: string) => void
}) {
  const [building, setBuilding] = useState(scope.length === 1 ? String(scope[0]) : '')
  const [q, setQuery] = useState('')
  const [kind, setKind] = useState('')
  const [error, setError] = useState('')
  const [working, setWorking] = useState(false)
  const [restore, setRestore] = useState<BackupFile | null>(null)
  const query = useDebounce(q)
  const automatic = useQuery<{ hours: number; error: string }>("/backups/status", [], revision)
  const files = useQuery<BackupFile[]>('/backups' + params({ q: query, kind }), [], revision)
  const available = portfolio.filter(tower => !scope.length || scope.includes(tower.id))
  async function run(action: () => Promise<void>) {
    setWorking(true); setError('')
    try { await action() } catch (error) { setError(message(error)) } finally { setWorking(false) }
  }
  return <>
    <PageTitle title="Sao lưu & phục hồi" subtitle="Bản sao mã hóa lưu tại máy và quản lý bởi quản trị viên."/>
    <section className="panel backup-top"><div className="row-link"><span className="tile-icon green"><HardDrive size={22}/></span>
      <span><strong>Tạo bản sao dữ liệu</strong><small>{automatic.data?.hours ? `Sao lưu tự động mỗi ${automatic.data.hours} giờ khi ứng dụng đang chạy.` : "Chọn toàn hệ thống hoặc từng tòa nhà."}</small></span></div>
      <div className="page-actions">
        <select className="control compact" aria-label="Phạm vi sao lưu" value={building} onChange={event => setBuilding(event.target.value)}>
          <option value="">Toàn hệ thống</option>{available.map(tower => <option key={tower.id} value={tower.id}>{tower.name}</option>)}
        </select>
        <button className="button primary" disabled={working} onClick={() => void run(async () => {
          await api('/backups' + params({ building_id: building }), { method: 'POST', scope })
          refresh('Đã tạo bản sao lưu.')
        })}><Plus size={18}/> Tạo bản sao</button>
        <label className="button secondary upload-button"><CloudUpload size={18}/> Nạp tệp<input type="file" accept=".nmb" aria-label="Nạp tệp sao lưu" disabled={working}
          onChange={event => {
            const file = event.target.files?.[0]; event.target.value = ''
            if (file) void run(async () => { await api('/backups/import', { method: 'POST', body: file }); refresh('Đã kiểm tra và nạp bản sao.') })
          }}/></label>
      </div>
    </section>
    <ErrorLine>{error || automatic.data?.error}</ErrorLine>
    <div className="panel">
      <div className="table-filters"><label className="search-control"><Search size={17}/><input aria-label="Tìm bản sao" placeholder="Tìm bản sao…" value={q} onChange={event => setQuery(event.target.value)}/></label>
        <select className="control compact" aria-label="Loại bản sao" value={kind} onChange={event => setKind(event.target.value)}><option value="">Mọi loại bản sao</option>{Object.entries(backupKinds).map(([key, label]) => <option key={key} value={key}>{label}</option>)}</select></div>
      <ErrorLine>{files.error}</ErrorLine>
      {!files.error && (!files.data ? <Busy/> : !files.data.length ? <Empty title="Chưa có bản sao phù hợp"/> :
        <div className="table-scroll"><table className="data-table"><thead><tr><th>Tệp sao lưu</th><th>Loại</th><th>Ngày ghi</th><th>Dung lượng</th><th>Thao tác</th></tr></thead>
          <tbody>{files.data.map(file => <tr key={file.filename}><td><div className="row-link"><Archive size={16}/><strong>{file.filename}</strong></div></td>
            <td>{backupKinds[file.kind]}</td><td>{dateTimeLabel(file.created_at)}</td><td>{(file.bytes / 1024).toLocaleString('vi-VN', { maximumFractionDigits: 1 })} KB</td>
            <td><div className="row-actions"><button className="icon-button" aria-label={`Tải ${file.filename}`} disabled={working}
              onClick={() => void run(() => download(`/backups/${file.filename}/download`, file.filename))}><ArrowDownToLine size={17}/></button>
              <button className="icon-button" aria-label={`Phục hồi ${file.filename}`} onClick={() => setRestore(file)}><RotateCcw size={16}/></button></div></td></tr>)}</tbody></table></div>)}
    </div>
    {restore && <RestoreForm file={restore} close={() => setRestore(null)} done={signedOut => {
      setRestore(null); refresh(signedOut ? 'Đã phục hồi. Hãy đăng nhập bằng tài khoản trong bản sao.' : 'Đã phục hồi dữ liệu tòa nhà.')
      if (signedOut) window.dispatchEvent(new Event('session-ended'))
    }}/>}
  </>
}

function RestoreForm({ file, close, done }: { file: BackupFile; close: () => void; done: (signedOut: boolean) => void }) {
  const inspect = useQuery<{ building: null | { id: number; name: string; code: string; matches: boolean }; counts: Record<string, number> }>(
    `/backups/${file.filename}/inspect`, [])
  const [error, setError] = useState('')
  const [waiting, setWaiting] = useState(false)
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setWaiting(true); setError('')
    const form = new FormData(event.currentTarget)
    try {
      const result = await api<{ signed_out: boolean }>('/backups/restore', { method: 'POST', body: {
        filename: file.filename, password: form.get('password'), confirmation: form.get('confirmation'),
      } })
      done(result.signed_out)
    } catch (error) { setError(message(error)) } finally { setWaiting(false) }
  }
  return <Modal title="Phục hồi dữ liệu" onClose={close}><form onSubmit={submit} className="stack">
    <p className="modal-copy">Dữ liệu trong phạm vi của tệp sẽ được thay bằng bản sao <strong>{file.filename}</strong>. Hệ thống tạo bản an toàn trước khi phục hồi.</p>
    {inspect.pending && <span className="muted text-xs">Đang kiểm tra phạm vi bản sao…</span>}
    {inspect.data && <div className="preview-box"><strong>{inspect.data.building ? `${inspect.data.building.code} · ${inspect.data.building.name}` : 'Toàn hệ thống'}</strong>
      <p>{inspect.data.counts.units} căn hộ · {inspect.data.counts.residents} cư dân · {inspect.data.counts.vehicles} phương tiện · {inspect.data.counts.tasks} công việc</p></div>}
    <ErrorLine>{inspect.error || (inspect.data?.building?.matches === false ? 'Tòa nhà trong bản sao không khớp dữ liệu hiện tại.' : '')}</ErrorLine>
    <label className="field">Mật khẩu hiện tại<input className="control" name="password" type="password" required maxLength={128} autoComplete="current-password"/></label>
    <label className="field">Nhập PHỤC HỒI để xác nhận<input className="control" name="confirmation" required autoComplete="off"/></label>
    <ErrorLine>{error}</ErrorLine>
    <footer className="modal-actions"><button type="button" className="button secondary" onClick={close}>Hủy</button>
      <button className="button danger" disabled={waiting || !inspect.data || inspect.data.building?.matches === false}>Xác nhận phục hồi</button></footer>
  </form></Modal>
}

export function PasswordForm({ close, done }: { close: () => void; done: () => void }) {
  const [error, setError] = useState('')
  const [waiting, setWaiting] = useState(false)
  useEffect(() => { setError('') }, [])
  return <Modal title="Đổi mật khẩu" onClose={close}><form className="stack" onSubmit={async event => {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    setWaiting(true); setError('')
    try {
      if (form.get('new_password') !== form.get('repeat')) throw new Error('Mật khẩu xác nhận chưa khớp.')
      await api('/auth/password', { method: 'POST', body: { new_password: form.get('new_password'), current_password: form.get('current_password') } })
      done()
    } catch (error) { setError(message(error)) } finally { setWaiting(false) }
  }}>
    <label className="field">Mật khẩu hiện tại<input className="control" name="current_password" type="password" autoComplete="current-password" required maxLength={128}/></label>
    <label className="field">Mật khẩu mới<input className="control" name="new_password" type="password" autoComplete="new-password" required minLength={12} maxLength={128}/></label>
    <label className="field">Nhập lại mật khẩu mới<input className="control" name="repeat" type="password" autoComplete="new-password" required minLength={12} maxLength={128}/></label>
    <ErrorLine>{error}</ErrorLine><footer className="modal-actions"><button type="button" className="button secondary" onClick={close}>Hủy</button>
      <button className="button primary" disabled={waiting}>Đổi mật khẩu</button></footer>
  </form></Modal>
}
