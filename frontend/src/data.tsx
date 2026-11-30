import { useState, type FormEvent } from 'react'
import { ArrowDownToLine, ArrowUpRight, Building2, FileSpreadsheet, Grid2X2, List, Pencil, Plus, Search, Trash2, Upload } from 'lucide-react'
import { api, dateLabel, dateTimeLabel, download, message, params, useDebounce, useQuery,
  type Entity, type Option, type Page, type Portfolio, type Row, type Scalar, type User } from './api'
import { catalogs, priorities, unitStates, type Field } from './catalog'
import { Badge, Busy, Empty, ErrorLine, Modal, PageTitle, Pagination } from './ui'

export function Lookup({ field, value, change, scope, building, disabled }: {
  field: Field; value: Scalar; change: (value: Scalar) => void; scope: number[]; building?: number; disabled?: boolean
}) {
  const [term, setTerm] = useState('')
  const [filter, setFilter] = useState(false)
  const query = useDebounce(term)
  const result = useQuery<Option[]>(`/lookups/${field.lookup}` + params({
    q: query, selected: value, building_id: building,
  }), scope)
  return <div className="lookup">
    <div className="lookup-select">
      <select aria-label={field.label} className="control" required={field.required} value={String(value ?? '')}
        disabled={disabled} onChange={event => change(event.target.value ? Number(event.target.value) : null)}>
        <option value="">Chọn {field.label.toLowerCase()}</option>
        {result.data?.map(option => <option key={option.id} value={option.id}>{option.label}</option>)}
      </select>
      {!disabled && <button type="button" className="icon-button border-button" aria-pressed={filter} aria-label={`Lọc ${field.label.toLowerCase()}`}
        onClick={() => { setFilter(!filter); setTerm('') }}><Search size={16}/></button>}
    </div>
    {filter && <input className="control" aria-label={`Từ khóa ${field.label.toLowerCase()}`} placeholder="Nhập tên hoặc mã…" value={term}
      onChange={event => setTerm(event.target.value)} maxLength={120} autoFocus />}
    <ErrorLine>{result.error}</ErrorLine>
  </div>
}

function FieldInput({ field, value, change, scope, fixed, building }: {
  field: Field; value: Scalar; change: (value: Scalar) => void; scope: number[]; fixed?: boolean; building?: number
}) {
  const [error, setError] = useState('')
  if (field.lookup) return <Lookup {...{ field, value, change, scope, building }} disabled={fixed}/>
  if (field.choices) return <select className="control" value={String(value ?? '')} onChange={event => change(event.target.value)} required={field.required}>
    <option value="">Chọn {field.label.toLowerCase()}</option>
    {Object.entries(field.choices).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
  </select>
  if (field.type === 'textarea') return <textarea rows={4} className="control" maxLength={field.max} value={String(value ?? '')}
    onChange={event => change(event.target.value)} />
  if (field.type === 'image') return <div className="image-input">
    {value && <div className="image-preview"><img src={String(value)} alt="Hình đang chọn"/><button type="button" className="button secondary" onClick={() => change(null)}>Bỏ ảnh</button></div>}
    <input type="file" className="control" accept="image/jpeg,image/png" onChange={event => {
      setError('')
      const file = event.target.files?.[0]
      if (!file) return
      if (file.size > 260 * 1024 || !['image/jpeg', 'image/png'].includes(file.type)) {
        event.target.value = ''
        setError('Chọn ảnh PNG hoặc JPEG tối đa 260 KB.')
        return
      }
      const reader = new FileReader()
      reader.onload = () => change(String(reader.result))
      reader.onerror = () => setError('Không đọc được ảnh.')
      reader.readAsDataURL(file)
    }}/><ErrorLine>{error}</ErrorLine></div>
  return <input className="control" type={field.type ?? (field.key === 'email' ? 'email' : 'text')}
    required={field.required} min={field.min} max={field.type === 'number' ? field.max : undefined} step={field.step}
    maxLength={field.type ? undefined : field.max} value={String(value ?? '')} onChange={event => change(event.target.value)}/>
}

export function Editor({ entity, row, scope, onClose, saved }: {
  entity: Entity; row?: Row; scope: number[]; onClose: () => void; saved: () => void
}) {
  const catalog = catalogs[entity]
  const [fields, setFields] = useState<Record<string, Scalar>>(() => Object.fromEntries(catalog.fields.map(field => [
    field.key, row?.[field.key] ?? (field.key === 'building_id' && scope.length === 1 ? scope[0] : field.initial ?? ''),
  ])))
  const [error, setError] = useState('')
  const [waiting, setWaiting] = useState(false)
  const save = async (event: FormEvent) => {
    event.preventDefault()
    setError('')
    setWaiting(true)
    try {
      const body = Object.fromEntries(catalog.fields.map(field => {
        const value = fields[field.key]
        return [field.key, value === '' ? null : field.type === 'number' || field.lookup ? (value == null ? null : Number(value)) : value]
      }))
      await api('/' + entity + (row ? `/${row.id}` : ''), { method: row ? 'PUT' : 'POST', body, updated: row?.updated_at, scope })
      saved()
    } catch (error) { setError(message(error)) }
    finally { setWaiting(false) }
  }
  return <Modal title={`${row ? 'Sửa' : 'Thêm'} ${catalog.single}`} onClose={onClose} wide>
    <form onSubmit={save}>
      <div className="form-grid">
        {catalog.fields.map(field => <div className={`form-cell ${field.type === 'textarea' || field.type === 'image' ? 'full' : ''}`} key={field.key}>
          <label className="field"><span>{field.label}{field.required && <b className="required"> *</b>}</span>
            <FieldInput field={field} value={fields[field.key]} change={value => setFields(previous => ({ ...previous, [field.key]: value }))}
              scope={scope} fixed={field.key === 'building_id' && Boolean(row || scope.length === 1)}
              building={row && field.lookup !== 'buildings' ? Number(row.building_id) : undefined}/>
          </label>
        </div>)}
      </div>
      <ErrorLine>{error}</ErrorLine>
      <footer className="modal-actions"><button type="button" className="button secondary" onClick={onClose}>Hủy</button>
        <button disabled={waiting} className="button primary">{waiting ? 'Đang lưu…' : 'Lưu dữ liệu'}</button></footer>
    </form>
  </Modal>
}

function Cell({ entity, row, field }: { entity: Entity; row: Row; field: string }) {
  const value = String(row[field] ?? '')
  if (field === 'status') return <Badge state={value}>{catalogs[entity].statuses[value] ?? value}</Badge>
  if (field === 'priority') return <Badge state={value}>{priorities[value as keyof typeof priorities]}</Badge>
  if (field === 'kind') return <>{catalogs[entity].kinds?.[value] ?? value}</>
  if (field.endsWith('_date') || field === 'completed_on') return <>{dateLabel(value)}</>
  if (field === 'area' && value) return <>{Number(value).toLocaleString('vi-VN')} m²</>
  return <>{value || '—'}</>
}

export function DataPage({ entity, id, filters, scope, portfolio, user, revision, refresh }: {
  entity: Entity; id?: number; filters: URLSearchParams; scope: number[]; portfolio: Portfolio[];
  user: User; revision: number; refresh: (message: string) => void
}) {
  const catalog = catalogs[entity]
  const [search, setSearch] = useState(filters.get('q') ?? '')
  const [status, setStatus] = useState(filters.get('status') ?? '')
  const [kind, setKind] = useState('')
  const [building, setBuilding] = useState(filters.get('building_id') ?? '')
  const [page, setPage] = useState(1)
  const [view, setView] = useState<'list' | 'map'>('list')
  const [editor, setEditor] = useState<Row | 'new' | null>(null)
  const [deletion, setDeletion] = useState<Row | null>(null)
  const [excel, setExcel] = useState(false)
  const term = useDebounce(search)
  const rows = useQuery<Page<Row>>(view === 'map' ? null : '/' + entity + params({
    q: term, status, ...(entity === 'tasks' ? { priority: kind } : { kind }),
    building_id: building, unit_id: filters.get('unit_id'), resident_id: filters.get('resident_id'), page,
  }), scope, revision)
  const detail = useQuery<Row>(id ? `/${entity}/${id}` : null, scope, revision)
  const canWrite = user.role !== 'viewer'
  const canAdd = canWrite && (entity !== 'buildings' || user.role === 'admin')
  const available = portfolio.filter(tower => !scope.length || scope.includes(tower.id))
  const edit = async (row: Row) => {
    if (entity !== 'buildings' || row.image !== undefined) { setEditor(row); return }
    try { setEditor(await api<Row>(`/buildings/${row.id}`, { scope })) }
    catch (error) { refresh(message(error)) }
  }
  const Icon = catalog.icon
  const linkedPage = Boolean(filters.get('unit_id') || filters.get('resident_id'))
  return <>
    <PageTitle title={catalog.title} subtitle={catalog.description}>
      {entity === 'units' && <div className="view-switch">
        <button aria-pressed={view === 'list'} className={view === 'list' ? 'current' : ''} onClick={() => setView('list')}><List size={16}/> Danh sách</button>
        <button aria-pressed={view === 'map'} className={view === 'map' ? 'current' : ''} onClick={() => setView('map')}><Grid2X2 size={15}/> Sơ đồ tầng</button>
      </div>}
      {canWrite && entity !== 'buildings' && <button className="button secondary" onClick={() => setExcel(true)}><FileSpreadsheet size={17}/> Excel</button>}
      {canAdd && <button className="button primary" onClick={() => setEditor('new')}><Plus size={19}/> Thêm {catalog.single}</button>}
    </PageTitle>
    {view === 'map' ? <UnitMap key={scope.join(',')} scope={scope} portfolio={available} revision={revision}/> : <div className="panel records-panel">
      <div className="table-filters">
        <label className="search-control"><Search size={17}/><input aria-label={`Tìm ${catalog.single}`} placeholder={`Tìm ${catalog.single}…`} value={search}
          maxLength={120} onChange={event => { setSearch(event.target.value); setPage(1) }}/></label>
        {available.length > 1 && <select className="control compact" aria-label="Lọc theo tòa nhà" value={building}
          onChange={event => { setBuilding(event.target.value); setPage(1) }}>
          <option value="">Mọi tòa trong phạm vi</option>
          {available.map(tower => <option key={tower.id} value={tower.id}>{tower.name}</option>)}
        </select>}
        <select className="control compact" aria-label="Lọc theo trạng thái" value={status} onChange={event => { setStatus(event.target.value); setPage(1) }}>
          <option value="">Mọi trạng thái</option>
          {Object.entries(catalog.statuses).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
          {entity === 'tasks' && <option value="overdue">Quá hạn</option>}
        </select>
        {(catalog.kinds || entity === 'tasks') && <select className="control compact" aria-label="Lọc theo loại hoặc ưu tiên" value={kind}
          onChange={event => { setKind(event.target.value); setPage(1) }}><option value="">{entity === 'tasks' ? 'Mọi mức ưu tiên' : 'Mọi loại'}</option>
          {Object.entries(catalog.kinds ?? priorities).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
        </select>}
        {linkedPage && <a className="button secondary" href={'#' + entity}>Bỏ lọc liên kết</a>}
      </div>
      <ErrorLine>{rows.error}</ErrorLine>
      {!rows.error && (!rows.data ? <Busy/> : <>
        {!rows.data.items.length ? <Empty title="Không tìm thấy bản ghi" subtitle="Thử thay đổi từ khóa hoặc bộ lọc."/> :
          <div className="table-scroll"><table className="data-table"><thead><tr><th>{catalog.title}</th>
            {catalog.columns.map(([field, label]) => <th key={field}>{label}</th>)}<th aria-label="Thao tác" /></tr></thead>
            <tbody>{rows.data.items.map(row => <tr key={row.id}>
              <td><a className="row-link" href={`#${entity}/${row.id}`}><span className="row-icon"><Icon size={17}/></span>
                <span><strong>{row[catalog.main]}</strong><small>{catalog.subtitle && row[catalog.subtitle]}</small></span></a></td>
              {catalog.columns.map(([field]) => <td key={field}><Cell entity={entity} field={field} row={row}/></td>)}
              <td><div className="row-actions">
                {canWrite && <button className="icon-button" aria-label={`Sửa ${row[catalog.main]}`} onClick={() => void edit(row)}><Pencil size={17}/></button>}
                {canAdd && <button className="icon-button danger-text" aria-label={`Xóa ${row[catalog.main]}`} onClick={() => setDeletion(row)}><Trash2 size={17}/></button>}
                {!canWrite && <a className="icon-button" aria-label={`Xem ${row[catalog.main]}`} href={`#${entity}/${row.id}`}><ArrowUpRight size={17}/></a>}
              </div></td>
            </tr>)}</tbody></table></div>}
        <Pagination total={rows.data.total} size={rows.data.page_size} page={page} change={setPage}/>
      </>)}
    </div>}
    {id && !editor && !deletion && <Modal title={String(detail.data?.[catalog.main] ?? `Hồ sơ ${catalog.single}`)} onClose={() => { location.hash = entity }} wide>
      <ErrorLine>{detail.error}</ErrorLine>
      {!detail.data && !detail.error && <Busy/>}
      {detail.data && <RecordDetails entity={entity} row={detail.data} editable={canWrite} onEdit={() => void edit(detail.data!)}/>}
    </Modal>}
    {editor && <Editor entity={entity} row={editor === 'new' ? undefined : editor} scope={scope}
      onClose={() => setEditor(null)} saved={() => { setEditor(null); refresh('Đã lưu dữ liệu.'); setPage(1) }}/>}
    {deletion && <DeleteRow entity={entity} row={deletion} scope={scope} close={() => setDeletion(null)}
      done={() => { setDeletion(null); refresh('Đã xóa bản ghi.'); setPage(1) }}/>}
    {excel && entity !== 'buildings' && <Excel entity={entity} portfolio={available} scope={scope} close={() => setExcel(false)} refresh={refresh}/>}
  </>
}

function RecordDetails({ entity, row, editable, onEdit }: { entity: Entity; row: Row; editable: boolean; onEdit: () => void }) {
  return <>
    {entity === 'buildings' && row.image && <img className="profile-image" src={String(row.image)} alt="Hình ảnh tòa nhà"/>}
    <dl className="detail-grid">
      {catalogs[entity].fields.filter(field => field.type !== 'image').map(field => {
        const relation = field.key === 'building_id' ? row.building_name : field.key === 'unit_id' ? row.unit_code :
          field.key === 'resident_id' ? row.resident_name : undefined
        return <div key={field.key}><dt>{field.label}</dt><dd>
          {field.lookup ? relation || '—' : <Cell entity={entity} row={row} field={field.key}/>}
        </dd></div>
      })}
      <div><dt>Cập nhật</dt><dd>{dateTimeLabel(row.updated_at)}</dd></div>
    </dl>
    <div className="modal-actions">
      {entity === 'buildings' && <a className="button secondary" href={`#units?building_id=${row.id}`}>Căn hộ của tòa</a>}
      {entity === 'units' && <a className="button secondary" href={`#residents?unit_id=${row.id}`}>Cư dân của căn</a>}
      {entity === 'residents' && <a className="button secondary" href={`#vehicles?resident_id=${row.id}`}>Phương tiện liên kết</a>}
      {editable && <button className="button primary" onClick={onEdit}><Pencil size={16}/> Sửa hồ sơ</button>}
    </div>
  </>
}

function DeleteRow({ entity, row, scope, close, done }: {
  entity: Entity; row: Row; scope: number[]; close: () => void; done: () => void
}) {
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  return <Modal title="Xóa bản ghi" onClose={close}>
    <p className="modal-copy">Bạn xác nhận xóa <strong>{row[catalogs[entity].main]}</strong> khỏi danh mục?</p>
    <ErrorLine>{error}</ErrorLine>
    <footer className="modal-actions"><button className="button secondary" onClick={close}>Hủy</button><button className="button danger" disabled={busy}
      onClick={async () => { setBusy(true); try {
        await api(`/${entity}/${row.id}`, { method: 'DELETE', scope, updated: row.updated_at }); done()
      } catch (error) { setError(message(error)) } finally { setBusy(false) } }}>Xóa bản ghi</button></footer>
  </Modal>
}

function UnitMap({ scope, portfolio, revision }: { scope: number[]; portfolio: Portfolio[]; revision: number }) {
  const [selected, setSelected] = useState(portfolio[0]?.id)
  const [floor, setFloor] = useState<number>()
  const [page, setPage] = useState(1)
  const { data, error } = useQuery<{ floors: number[]; floor: number | null; items: Row[]; total: number }>(
    selected ? '/units-map' + params({ building_id: selected, floor, page }) : null, scope, revision)
  return <div className="panel map-panel">
    <div className="table-filters"><Building2 size={18}/>
      <select className="control compact" aria-label="Tòa nhà trên sơ đồ" value={selected}
        onChange={event => { setSelected(Number(event.target.value)); setFloor(undefined); setPage(1) }}>
        {!portfolio.length && <option value="">Chưa có tòa</option>}
        {portfolio.map(tower => <option key={tower.id} value={tower.id}>{tower.name}</option>)}
      </select>
      <select className="control compact" aria-label="Tầng trên sơ đồ" value={data?.floor ?? ''}
        onChange={event => { setFloor(Number(event.target.value)); setPage(1) }}>
        {!data?.floors.length && <option value="">Chưa có tầng</option>}
        {data?.floors.map(level => <option key={level} value={level}>{level < 0 ? `Tầng hầm ${-level}` : `Tầng ${level}`}</option>)}
      </select>
    </div>
    <ErrorLine>{error}</ErrorLine>
    {!error && (selected && !data ? <Busy/> : !data?.items.length ? <Empty title="Tầng chưa có căn hộ"/> :
      <><div className="room-grid">{data.items.map(unit => <a className="room" href={`#units/${unit.id}`} key={unit.id}>
        <strong>{unit.code}</strong>{unit.section && <small>{unit.section}</small>}
        <Badge state={String(unit.status)}>{unitStates[unit.status as keyof typeof unitStates]}</Badge></a>)}</div>
        <Pagination total={data.total} size={48} page={page} change={setPage}/></>)}
  </div>
}

type ImportResult = { valid: number; errors: { line: number; message: string }[]; examples: { line: number; label: string }[]; imported: number }

function Excel({ entity, scope, portfolio, close, refresh }: {
  entity: Entity; scope: number[]; portfolio: Portfolio[]; close: () => void; refresh: (text: string) => void
}) {
  const [building, setBuilding] = useState(portfolio.length === 1 ? String(portfolio[0].id) : '')
  const [file, setFile] = useState<File>()
  const [preview, setPreview] = useState<ImportResult>()
  const [error, setError] = useState('')
  const [waiting, setWaiting] = useState(false)
  const prefix = `/excel/${entity}`
  const run = async (action: () => Promise<void>) => {
    setWaiting(true); setError('')
    try { await action() } catch (error) { setError(message(error)) } finally { setWaiting(false) }
  }
  async function importFile(commit: boolean) {
    if (!file || !building) return
    const result = await api<ImportResult>(prefix + '/import' + params({ building_id: building, commit }), {
      method: 'POST', body: file, scope,
    })
    setPreview(result)
    if (result.imported) { refresh(`Đã nhập ${result.imported} bản ghi.`); close() }
  }
  return <Modal title={`Excel · ${catalogs[entity].title}`} onClose={close} wide>
    <p className="modal-copy">Xuất theo phạm vi làm việc. Để nhập, chọn một tòa nhà và kiểm tra trước khi xác nhận.</p>
    <div className="form-grid">
      <label className="field full">Tòa nhà<select className="control" value={building} onChange={event => { setBuilding(event.target.value); setPreview(undefined) }}>
        <option value="">Tất cả tòa đang xem (chỉ xuất)</option>
        {portfolio.map(tower => <option key={tower.id} value={tower.id}>{tower.name}</option>)}
      </select></label>
      <button className="button secondary" disabled={waiting} onClick={() => void run(() => download(prefix + '/template', 'mau.xlsx', scope))}><FileSpreadsheet size={17}/> Tải mẫu Excel</button>
      <button className="button secondary" disabled={waiting || !portfolio.length} onClick={() => void run(() => download(prefix + '/export' + params({ building_id: building }), 'du-lieu.xlsx', scope))}><ArrowDownToLine size={17}/> Xuất Excel</button>
      <label className="field full">Tệp Excel (.xlsx)<input className="control" type="file" accept=".xlsx" disabled={!building || waiting}
        onChange={event => { setFile(event.target.files?.[0]); setPreview(undefined) }}/></label>
    </div>
    <ErrorLine>{error}</ErrorLine>
    {preview && <div className="preview-box" aria-live="polite"><strong>{preview.valid} dòng hợp lệ · {preview.errors.length} dòng lỗi</strong>
      {preview.errors.length > 0 ? <ul>{preview.errors.map(item => <li key={item.line}>Dòng {item.line} · {item.message}</li>)}</ul> :
        <ul>{preview.examples.map(item => <li key={item.line}>Dòng {item.line} · {item.label}</li>)}</ul>}</div>}
    <footer className="modal-actions">
      <button className="button secondary" disabled={!building || !file || waiting} onClick={() => void run(() => importFile(false))}><Search size={17}/> Xem trước</button>
      <button className="button primary" disabled={!preview?.valid || Boolean(preview?.errors.length) || waiting} onClick={() => void run(() => importFile(true))}><Upload size={17}/> Xác nhận nhập</button>
    </footer>
  </Modal>
}
