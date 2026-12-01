import '@fontsource/be-vietnam-pro/400.css'
import '@fontsource/be-vietnam-pro/500.css'
import '@fontsource/be-vietnam-pro/600.css'
import '@fontsource/be-vietnam-pro/700.css'
import './style.css'

import { useEffect, useMemo, useState, type FormEvent } from 'react'
import { createRoot } from 'react-dom/client'
import {
  ArrowRight, Bell, BookOpen, Building2, Check, ChevronDown, CircleHelp, Command, Database, HardDrive,
  KeyRound, LayoutDashboard, Layers3, LogOut, Menu, Moon, PanelLeftClose, PanelLeftOpen, Search, ShieldCheck,
  SquareActivity, Sun, X,
} from 'lucide-react'
import { api, ApiError, fold, message, params, useDebounce, useQuery, type Bootstrap, type Entity, type Portfolio, type User } from './api'
import { catalogs, roles } from './catalog'
import { Accounts, AuditPage, Backups, PasswordForm } from './admin'
import { Dashboard } from './dashboard'
import { DataPage } from './data'
import { Badge, Brand, Busy, Empty, ErrorLine, Modal, PageTitle } from './ui'

const defaultNav = { key: 'dashboard', label: 'Tổng quan', icon: LayoutDashboard }
const operational = Object.entries(catalogs).map(([key, item]) => ({ key, label: item.title, icon: item.icon }))
const frequent = [defaultNav, ...operational]
const system = [
  { key: 'accounts', label: 'Tài khoản & phân quyền', icon: ShieldCheck, admin: true },
  { key: 'audit', label: 'Nhật ký thao tác', icon: SquareActivity, admin: false },
  { key: 'backups', label: 'Sao lưu & phục hồi', icon: HardDrive, admin: true },
  { key: 'help', label: 'Hướng dẫn', icon: CircleHelp, admin: false },
]

function readRoute() {
  const current = location.hash.replace(/^#\/?/, '') || 'dashboard'
  const [main, criteria] = current.split('?')
  const [page, record] = main.split('/')
  return { page, record: /^\d+$/.test(record ?? '') ? Number(record) : undefined, criteria: new URLSearchParams(criteria) }
}

function readScope(user: User, demo: boolean): number[] {
  try {
    const value: unknown = JSON.parse(localStorage.getItem(storageKey(user, demo)) || '[]')
    return Array.isArray(value) ? value.filter(id => Number.isSafeInteger(id) && id > 0) : []
  } catch { return [] }
}

const storageKey = (user: User, demo: boolean) => `nonimake-scope-${demo}-${user.id}-${user.username}`

function App() {
  const [user, setUser] = useState<User | null>()
  const [bootstrap, setBootstrap] = useState<Bootstrap>()
  const [bootError, setBootError] = useState('')
  const [bootCount, setBootCount] = useState(0)
  const [toast, setToast] = useState('')
  const [dark, setDark] = useState(() => localStorage.getItem('nonimake-theme') === 'dark')
  useEffect(() => {
    document.documentElement.dataset.theme = dark ? 'dark' : 'light'
    localStorage.setItem('nonimake-theme', dark ? 'dark' : 'light')
  }, [dark])
  useEffect(() => {
    setBootError('')
    Promise.all([api<Bootstrap>('/setup'), api<User>('/auth/me').catch(error => {
      if (error instanceof ApiError && error.status === 401) return null
      throw error
    })]).then(([state, session]) => { setBootstrap(state); setUser(session) }).catch(error => setBootError(message(error)))
  }, [bootCount])
  useEffect(() => {
    const ended = () => { setUser(null); void api<Bootstrap>('/setup').then(setBootstrap).catch(() => {}) }
    window.addEventListener('session-ended', ended)
    return () => window.removeEventListener('session-ended', ended)
  }, [])
  useEffect(() => {
    if (!toast) return
    const timer = window.setTimeout(() => setToast(''), 4600)
    return () => window.clearTimeout(timer)
  }, [toast])

  return <>
    {!bootstrap || user === undefined ? <div className="boot-screen"><Brand/>{bootError ?
      <><ErrorLine>{bootError}</ErrorLine><button className="button secondary" onClick={() => setBootCount(value => value + 1)}>Thử lại</button></> : <Busy label="Đang kết nối…"/>}</div> :
      user ? <Workspace key={user.id + user.username} {...{ user, bootstrap, dark }} toggleTheme={() => setDark(!dark)} notify={setToast}/> :
        <Access bootstrap={bootstrap} onAuth={(session, company) => {
          setBootstrap({ ...bootstrap, required: false, company }); setUser(session)
          location.hash = 'dashboard'
        }}/>}
    {toast && <div className="toast" role="status"><span>{toast}</span><button className="icon-button" aria-label="Đóng thông báo" onClick={() => setToast('')}><X size={16}/></button></div>}
  </>
}

function Access({ bootstrap, onAuth }: { bootstrap: Bootstrap; onAuth: (user: User, company: string | null) => void }) {
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const setup = bootstrap.required
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const input = new FormData(event.currentTarget)
    const body: Record<string, FormDataEntryValue | null> = { username: input.get('username'), password: input.get('password') }
    if (setup) Object.assign(body, { company_name: input.get('company_name'), display_name: input.get('display_name') })
    setBusy(true); setError('')
    try {
      const session = await api<User>(setup ? '/setup' : '/auth/login', { method: 'POST', body })
      onAuth(session, setup ? String(body.company_name) : bootstrap.company)
    } catch (error) { setError(message(error)) } finally { setBusy(false) }
  }
  return <main className="login-shell">
    <section className="login-art"><Brand/>
      <div className="login-lead"><span className="hero-label"><Layers3 size={16}/> Quản lý nhiều tòa nhà</span>
        <h1>Một hệ thống.<br/>Toàn quyền điều hành.</h1>
        <p>One System – Total Control – Intelligent Operation.</p></div>
      <div className="hero-skyline" aria-hidden="true"><i/><i/><i/><i/><i/></div>
      <div className="login-footer"><Database size={16}/> Dữ liệu vận hành được lưu cục bộ</div>
    </section>
    <section className="login-form-side">
      <div className="login-form-wrap"><div className="login-mobile-brand"><Brand/></div>
        {bootstrap.demo && <span className="demo-flag">DEMO · cơ sở dữ liệu riêng</span>}
        <h2>{setup ? 'Thiết lập không gian' : 'Đăng nhập'}</h2>
        <p>{setup ? 'Tạo tài khoản quản trị đầu tiên cho đơn vị của bạn.' : (bootstrap.company ?? 'Đăng nhập vào không gian vận hành.')}</p>
        <form className="stack" onSubmit={submit}>
          {setup && <>
            <label className="field">Tên đơn vị<input className="control" name="company_name" defaultValue={bootstrap.demo ? 'NONIMAKE · Dữ liệu mẫu' : ''}
              placeholder="Tên công ty hoặc ban quản lý" required maxLength={120} autoComplete="organization"/></label>
            <label className="field">Tên hiển thị<input className="control" name="display_name" placeholder="Tên quản trị viên" required maxLength={120} autoComplete="name"/></label>
          </>}
          <label className="field">Tên đăng nhập<input className="control" name="username" placeholder="Nhập tên đăng nhập" autoComplete="username"
            required minLength={setup ? 3 : 1} maxLength={64} autoCapitalize="none"/></label>
          <label className="field">Mật khẩu<input className="control" name="password" type="password"
            autoComplete={setup ? 'new-password' : 'current-password'} placeholder={setup ? 'Tối thiểu 12 ký tự' : 'Nhập mật khẩu'}
            required minLength={setup ? 12 : 1} maxLength={128}/></label>
          <ErrorLine>{error}</ErrorLine>
          <button className="button primary login-submit" disabled={busy}>{busy ? 'Đang xử lý…' : setup ? 'Tạo không gian' : 'Đăng nhập'} <ArrowRight size={18}/></button>
        </form>
      </div>
    </section>
  </main>
}

function Workspace({ user, bootstrap, dark, toggleTheme, notify }: {
  user: User; bootstrap: Bootstrap; dark: boolean; toggleTheme: () => void; notify: (text: string) => void
}) {
  const [route, setRoute] = useState(readRoute)
  const [savedScope, setSavedScope] = useState(() => readScope(user, bootstrap.demo))
  const [revision, setRevision] = useState(0)
  const [search, setSearch] = useState(false)
  const [switcher, setSwitcher] = useState(false)
  const [menu, setMenu] = useState(false)
  const [collapsed, setCollapsed] = useState(false)
  const [profile, setProfile] = useState(false)
  const [password, setPassword] = useState(false)
  const [alerts, setAlerts] = useState(false)
  const portfolioQuery = useQuery<Portfolio[]>('/portfolio', [], revision, true)
  const portfolio = portfolioQuery.data ?? []
  const portfolioKey = portfolio.map(tower => tower.id).join(',')
  const scope = useMemo(() => savedScope.filter(id => portfolioKey.split(',').includes(String(id))), [savedScope, portfolioKey])
  const health = useQuery<{ database: string }>('/health', [])
  const directOverdue = useQuery<{ overdue: number }>(portfolioQuery.data ? '/alerts' : null, scope, revision)
  const isAdmin = user.role === 'admin'
  const visibleSystem = system.filter(item => !item.admin || isAdmin)
  const nav = [...frequent, ...visibleSystem]
  const current = nav.find(item => item.key === route.page)
  const scopedLabel = scope.length === 1 ? portfolio.find(tower => tower.id === scope[0])?.name :
    scope.length ? `${scope.length} tòa nhà` : isAdmin ? 'Toàn hệ thống' : 'Các tòa được giao'

  const refresh = (text: string) => { notify(text); setRevision(value => value + 1) }
  const changeScope = (ids: number[]) => {
    localStorage.setItem(storageKey(user, bootstrap.demo), JSON.stringify(ids))
    setSavedScope(ids)
    setSwitcher(false)
    if (route.record) location.hash = route.page
  }
  useEffect(() => {
    const handler = () => { setRoute(readRoute()); setMenu(false); setProfile(false); setAlerts(false) }
    const shortcut = (event: KeyboardEvent) => {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'k') {
        event.preventDefault(); setSearch(value => !value)
      }
    }
    window.addEventListener('hashchange', handler)
    window.addEventListener('keydown', shortcut)
    return () => {
      window.removeEventListener('hashchange', handler)
      window.removeEventListener('keydown', shortcut)
    }
  }, [])
  async function logout() {
    try {
      await api('/auth/logout', { method: 'POST' })
      window.dispatchEvent(new Event('session-ended'))
    } catch (error) { notify(message(error)) }
  }
  const initials = user.display_name.trim().split(/\s+/).slice(-2).map(part => Array.from(part)[0] ?? '').join('').toUpperCase()
  return <div className={`workspace ${collapsed ? 'collapsed' : ''}`}>
    {menu && <button className="mobile-scrim" onClick={() => setMenu(false)} aria-label="Đóng thanh điều hướng"/>}
    <aside className={`sidebar ${menu ? 'mobile-open' : ''}`} aria-label="Thanh điều hướng chính">
      <div className="sidebar-top"><a href="#dashboard" aria-label="NONIMAKE BUILDING OS"><Brand mini={collapsed && !menu}/></a>
        <button className="icon-button desktop-collapse" aria-label={collapsed ? 'Mở rộng thanh điều hướng' : 'Thu gọn thanh điều hướng'}
          onClick={() => setCollapsed(!collapsed)}>{collapsed ? <PanelLeftOpen size={17}/> : <PanelLeftClose size={17}/>}</button></div>
      <nav>
        <NavGroup title="ĐIỀU HÀNH" items={[defaultNav]} current={route.page} change={() => setMenu(false)}/>
        <NavGroup title="QUẢN LÝ VẬN HÀNH" items={operational} current={route.page} change={() => setMenu(false)}/>
        <NavGroup title="HỆ THỐNG" items={visibleSystem} current={route.page} change={() => setMenu(false)}/>
      </nav>
      <div className="sidebar-footer"><span className="server-icon"><Database size={16}/></span><span className="sidebar-footer-copy">
        <strong>Dữ liệu cục bộ</strong><small><i className={health.data ? '' : 'offline'}/>{health.data ? (health.data.database === 'sqlite' ? 'SQLite' : 'PostgreSQL') : 'Đang kết nối'}</small></span></div>
    </aside>

    <div className="work-area">
      <header className="topbar">
        <button className="icon-button mobile-menu" onClick={() => setMenu(!menu)} aria-label="Mở thanh điều hướng"><Menu size={23}/></button>
        <button className="scope-button" aria-label="Đổi phạm vi tòa nhà" onClick={() => setSwitcher(true)} disabled={!portfolioQuery.data}>
          <span className="scope-icon"><Layers3 size={17}/></span><span className="scope-text"><small>PHẠM VI LÀM VIỆC</small><strong>{scopedLabel}</strong></span><ChevronDown size={15}/>
        </button>
        <button className="top-search" aria-label="Tìm kiếm toàn hệ thống" onClick={() => setSearch(true)}><Search size={18}/>
          <span>Tìm kiếm toàn hệ thống…</span><kbd>Ctrl K</kbd></button>
        <div className="top-actions">
          <button className="icon-button quiet" onClick={toggleTheme} aria-label={dark ? 'Bật chế độ sáng' : 'Bật chế độ tối'}>{dark ? <Sun size={19}/> : <Moon size={19}/>}</button>
          <button className="icon-button quiet alert-button" onClick={() => setAlerts(!alerts)} aria-label="Cảnh báo công việc" aria-expanded={alerts}><Bell size={19}/>
            {!!directOverdue.data?.overdue && <i/>}</button>
          <div className="profile-wrap"><button className="profile-button" aria-label="Menu tài khoản" aria-expanded={profile} onClick={() => setProfile(!profile)}>
            <span className="avatar">{initials}</span><span className="profile-copy"><strong>{user.display_name}</strong><small>{roles[user.role]}</small></span><ChevronDown size={14}/></button>
            {profile && <div className="popover profile-menu"><span className="popover-title">{user.display_name}</span>
              <button onClick={() => { setProfile(false); setPassword(true) }}><KeyRound size={16}/> Đổi mật khẩu</button>
              <button onClick={() => void logout()}><LogOut size={16}/> Đăng xuất</button></div>}
          </div>
        </div>
      </header>
      <main className="content">
        {route.page !== 'dashboard' && <nav className="breadcrumb" aria-label="Vị trí hiện tại">
          <a href="#dashboard">Tổng quan</a><span>/</span><span>{current?.label ?? 'Trang không tồn tại'}</span>{bootstrap.demo && <b className="demo-flag">DEMO</b>}
        </nav>}
        <ErrorLine>{portfolioQuery.error}</ErrorLine>
        {!portfolioQuery.data ? (!portfolioQuery.error && <Busy/>) : <>
          {route.page === 'dashboard' && <Dashboard key={scope.join(',') + ':' + revision} scope={scope} changeScope={changeScope} company={bootstrap.company} demo={bootstrap.demo} canCreate={isAdmin}/>}
          {Object.hasOwn(catalogs, route.page) && <DataPage key={route.page + ':' + route.criteria.toString() + ':' + scope.join(',')}
            entity={route.page as Entity} id={route.record} filters={route.criteria} {...{ scope, portfolio, user, revision, refresh }}/>}
          {route.page === 'accounts' && isAdmin && <Accounts current={user} {...{ portfolio, revision, refresh }}/>}
          {route.page === 'audit' && <AuditPage key={scope.join(',')} {...{ scope, portfolio }}/>}
          {route.page === 'backups' && isAdmin && <Backups key={scope.join(',')} {...{ portfolio, scope, revision, refresh }}/>}
          {route.page === 'help' && <Help/>}
          {!current && <div className="panel"><Empty title="Không tìm thấy trang hoặc bạn chưa có quyền"/><a className="button secondary m-4" href="#dashboard">Về tổng quan</a></div>}
        </>}
      </main>
      <footer className="workspace-footer"><span>NONIMAKE BUILDING OS</span><span>© Nonimake · Phiên bản 1.0</span></footer>
    </div>
    {switcher && <ScopeSwitcher portfolio={portfolio} selected={scope} apply={changeScope} close={() => setSwitcher(false)}/>}
    {search && <SearchDialog scope={scope} close={() => setSearch(false)}/>}
    {password && <PasswordForm close={() => setPassword(false)} done={() => {
      setPassword(false); notify('Đã đổi mật khẩu. Vui lòng đăng nhập lại.'); window.dispatchEvent(new Event('session-ended'))
    }}/>}
    {alerts && <Modal title="Cảnh báo công việc" onClose={() => setAlerts(false)}>
      <div className="alert-content"><Bell size={22}/><strong>{directOverdue.data?.overdue ?? 0} công việc quá hạn</strong>
        <p>{scopedLabel}</p><a className="button primary" href="#tasks?status=overdue" onClick={() => setAlerts(false)}>Xem công việc quá hạn <ArrowRight size={16}/></a></div>
    </Modal>}
  </div>
}

function NavGroup({ title, items, current, change }: {
  title: string; items: typeof frequent; current: string; change: () => void
}) {
  return <div className="nav-group"><p>{title}</p>{items.map(item => <a key={item.key} href={'#' + item.key} title={item.label}
    aria-current={item.key === current ? 'page' : undefined} className={item.key === current ? 'nav-current' : ''}
    onClick={change}><item.icon size={18}/><span>{item.label}</span></a>)}</div>
}

function ScopeSwitcher({ portfolio, selected, apply, close }: {
  portfolio: Portfolio[]; selected: number[]; apply: (ids: number[]) => void; close: () => void
}) {
  const [ids, setIds] = useState(selected)
  const [q, setQuery] = useState('')
  const [project, setProject] = useState('')
  const [zone, setZone] = useState('')
  const [group, setGroup] = useState('')
  const matching = portfolio.filter(tower => (!project || tower.project === project) && (!zone || tower.zone === zone) &&
    (!group || tower.group_name === group) && fold(`${tower.name} ${tower.code}`).includes(fold(q)))
  const values = (field: 'project' | 'zone' | 'group_name') => [...new Set(portfolio.map(tower => tower[field]).filter((value): value is string => Boolean(value)))].sort()
  return <Modal title="Đổi phạm vi tòa nhà" onClose={close} wide>
    <p className="modal-copy">Chọn một hoặc nhiều tòa. Phạm vi được lưu cho tài khoản trên trình duyệt này.</p>
    <div className="scope-filters">
      <label className="search-control"><Search size={17}/><input aria-label="Tìm tòa trong bộ chuyển đổi" value={q} onChange={event => setQuery(event.target.value)} placeholder="Tìm tên hoặc mã tòa…"/></label>
      <select className="control compact" aria-label="Dự án" value={project} onChange={event => setProject(event.target.value)}><option value="">Mọi dự án</option>
        {values('project').map(value => <option key={value}>{value}</option>)}</select>
      <select className="control compact" aria-label="Khu đô thị" value={zone} onChange={event => setZone(event.target.value)}><option value="">Mọi khu</option>
        {values('zone').map(value => <option key={value}>{value}</option>)}</select>
      <select className="control compact" aria-label="Nhóm tòa nhà" value={group} onChange={event => setGroup(event.target.value)}><option value="">Mọi nhóm</option>
        {values('group_name').map(value => <option key={value}>{value}</option>)}</select>
    </div>
    <div className="scope-shortcuts"><button className="button secondary" aria-pressed={!ids.length} onClick={() => setIds([])}><Layers3 size={16}/> Tất cả tòa được phép</button>
      {(project || zone || group || q) && <button className="button secondary" disabled={!matching.length}
        onClick={() => setIds(matching.map(tower => tower.id))}>Chọn {matching.length} tòa đang lọc</button>}</div>
    {matching.length ? <div className="scope-list">{matching.map(tower => <label className="scope-row" key={tower.id}>
      <span className="row-icon"><Building2 size={18}/></span><span><strong>{tower.name}</strong><small>{[tower.code, tower.project, tower.zone].filter(Boolean).join(' · ')}</small></span>
      <input aria-label={tower.name} type="checkbox" checked={ids.includes(tower.id)} onChange={() =>
        setIds(values => values.includes(tower.id) ? values.filter(key => key !== tower.id) : [...values, tower.id])}/>
    </label>)}</div> : <Empty title="Không có tòa nhà phù hợp"/>}
    <footer className="modal-actions"><span className="scope-summary">{ids.length ? `${ids.length} tòa được chọn` : 'Tất cả tòa được phép'}</span>
      <button className="button primary" onClick={() => apply(ids)}><Check size={17}/> Áp dụng phạm vi</button></footer>
  </Modal>
}

type SearchResult = { entity: Entity; id: number; label: string; context: string }
function SearchDialog({ scope, close }: { scope: number[]; close: () => void }) {
  const [term, setTerm] = useState('')
  const q = useDebounce(term, 160)
  const search = useQuery<SearchResult[]>(q.trim() ? '/search' + params({ q }) : null, scope)
  const openResult = () => {
    if (search.data?.length) { const item = search.data[0]; location.hash = `${item.entity}/${item.id}`; close() }
  }
  return <Modal title="Tìm kiếm toàn hệ thống" onClose={close} wide>
    <label className="search-control palette-search"><Search size={22}/><input autoFocus placeholder="Tìm tòa, căn hộ, người, biển số hoặc công việc…"
      aria-label="Từ khóa tìm kiếm toàn hệ thống" maxLength={120} value={term} onChange={event => setTerm(event.target.value)}
      onKeyDown={event => { if (event.key === 'Enter') openResult() }}/></label>
    <ErrorLine>{search.error}</ErrorLine>
    <div className="search-results">
      {!term.trim() ? <><p className="result-group">Đi đến phân hệ</p>{frequent.map(item => <a key={item.key} href={'#' + item.key} onClick={close}>
        <span className="row-icon"><item.icon size={17}/></span><strong>{item.label}</strong><ArrowRight size={15}/></a>)}</>
      : search.pending ? <Busy/> : !search.data?.length && !search.error ? <Empty title="Không có kết quả trong phạm vi"/> :
        Object.entries(catalogs).map(([key, entry]) => {
          const found = search.data?.filter(item => item.entity === key)
          return found?.length ? <section key={key}><p className="result-group">{entry.title}</p>{found.map(item => <a key={item.id}
            href={`#${item.entity}/${item.id}`} onClick={close}><span className="row-icon"><entry.icon size={17}/></span>
            <span><strong>{item.label}</strong><small>{item.context}</small></span><ArrowRight size={15}/></a>)}
            {found.length === 5 && <a className="more-results" href={`#${key}${params({ q })}`} onClick={close}>
              <Search size={15}/><strong>Xem tất cả kết quả trong {entry.title.toLowerCase()}</strong><ArrowRight size={15}/>
            </a>}
          </section> : null
        })}
    </div>
    <div className="palette-help"><Command size={15}/> Ctrl/Cmd + K <span>Esc để đóng</span></div>
  </Modal>
}

function Help() {
  return <><PageTitle title="Hướng dẫn sử dụng" subtitle="Các thao tác thường dùng khi vận hành nhiều tòa nhà."/>
    <section className="panel help-panel"><BookOpen size={23}/><div>
      <details open><summary>Bắt đầu quản lý</summary><p>Thêm tòa nhà và nhập dự án hoặc nhóm. Tạo hoặc nhập căn hộ, sau đó thêm cư dân và phương tiện. Dùng nút phạm vi trên đầu trang để kiểm tra tòa đang thao tác.</p></details>
      <details><summary>Nhập hoặc xuất Excel</summary><p>Mở phân hệ tương ứng và chọn Excel. Khi nhập, tải mẫu và chọn đúng tòa. Xem trước để kiểm tra dữ liệu và dòng trùng, rồi xác nhận nhập. Mở chế độ toàn hệ thống hoặc chọn nhiều tòa để xuất tệp có sheet tổng hợp.</p></details>
      <details><summary>Sao lưu và phục hồi</summary><p>Quản trị viên chọn toàn hệ thống hoặc một tòa trong trang sao lưu. Tệp mã hóa cần khóa cài đặt khi phục hồi. Mật khẩu xác nhận là mật khẩu hiện tại của tài khoản quản trị.</p></details>
      <details><summary>Dùng phím tắt và chế độ tối</summary><p>Nhấn Ctrl hoặc Cmd cùng K để tìm toàn hệ thống. Nhấn Esc để đóng hộp thoại. Nút hình mặt trăng hoặc mặt trời chuyển chế độ hiển thị.</p></details>
    </div></section></>
}

createRoot(document.getElementById('root')!).render(<App/>)
