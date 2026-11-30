import initSqlJs from 'sql.js'
import wasmUrl from 'sql.js/dist/sql-wasm.wasm?url'
import type { Entity, Row } from './api'
import { catalogs } from './catalog'
import seedFile from './demo-seed.json'

type Database = {
  run: (query: string, args?: string[]) => void
  exec: (query: string) => { values: string[][] }[]
  export: () => Uint8Array
  close: () => void
}
type Audit = {
  id: number; actor: string; action: string; entity: Entity; label: string; fields: string;
  building_id: number; created_at: string
}
type Snapshot = Record<Entity, Row[]> & { audit: Audit[]; next_ids: Record<Entity | 'audit', number> }

const entities: Entity[] = ['buildings', 'units', 'residents', 'vehicles', 'tasks']
const storageKey = 'nonimake-web-demo-sqlite-v1'
const dayFormatter = new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Ho_Chi_Minh', year: 'numeric', month: '2-digit', day: '2-digit' })
const now = () => new Date().toISOString()
const day = (date = new Date()) => dayFormatter.format(date)
const addDays = (date: string, offset: number) => new Date(Date.parse(date + 'T12:00:00Z') + offset * 86400000).toISOString().slice(0, 10)
const normalize = (value: unknown) => String(value ?? '').toLowerCase().normalize('NFD').replace(/\p{Diacritic}/gu, '').replaceAll('đ', 'd').trim()
const plate = (value: unknown) => String(value ?? '').toUpperCase().replace(/[^A-Z0-9]/g, '')
const toId = (value: unknown) => Number(value) > 0 && Number.isSafeInteger(Number(value)) ? Number(value) : 0
const sql = initSqlJs({ locateFile: () => wasmUrl })

const demoUser = { id: 1, username: 'demo', display_name: 'Quản trị DEMO', role: 'admin', active: true }
const ok = (data: unknown, status = 200) => Response.json(data, { status })
class DemoError extends Error {
  constructor(public status: number, message: string) { super(message) }
}
function fail(status: number, detail: string): never { throw new DemoError(status, detail) }

function encode(bytes: Uint8Array) {
  let binary = ''
  for (let offset = 0; offset < bytes.length; offset += 8192) {
    binary += String.fromCharCode(...bytes.subarray(offset, offset + 8192))
  }
  return btoa(binary)
}
function defaultSnapshot() {
  const data = structuredClone(seedFile) as Snapshot
  const anchor = data.tasks.map(task => day(new Date(String(task.created_at)))).sort().at(-1)
  if (!anchor) return data
  const shift = Math.round((Date.parse(day()) - Date.parse(anchor)) / 86400000)
  for (const row of data.tasks) {
    for (const name of ['due_date', 'completed_on']) if (row[name]) row[name] = addDays(String(row[name]), shift)
    for (const name of ['created_at', 'updated_at']) {
      row[name] = new Date(Date.parse(String(row[name])) + shift * 86400000).toISOString()
    }
  }
  return data
}
async function database(): Promise<Database> {
  const { Database } = await sql
  const stored = localStorage.getItem(storageKey)
  const db = new Database(stored ? Uint8Array.from(atob(stored), char => char.charCodeAt(0)) : undefined)
  if (!stored) {
    db.run('CREATE TABLE demo (id INTEGER PRIMARY KEY, payload TEXT NOT NULL)')
    db.run('INSERT INTO demo (id, payload) VALUES (1, ?)', [JSON.stringify(defaultSnapshot())])
  }
  return db
}
function paginate<T>(rows: T[], params: URLSearchParams, size = 20) {
  const page = Math.max(1, Math.min(100000, toId(params.get('page')) || 1))
  const pageSize = Math.max(1, Math.min(100, toId(params.get('page_size')) || size))
  return { items: rows.slice((page - 1) * pageSize, page * pageSize), total: rows.length, page, page_size: pageSize }
}
const find = (rows: Row[], id: unknown) => rows.find(row => row.id === toId(id))
const tower = (entity: Entity, row: Row) => entity === 'buildings' ? row.id : toId(row.building_id)
const openTask = (row: Row) => row.status === 'open' || row.status === 'doing'
const overdue = (row: Row, today = day()) => openTask(row) && String(row.due_date) < today
const label = (entity: Entity, row: Row) => String(row[catalogs[entity].main] ?? 'Bản ghi')

function currentRow(state: Snapshot, entity: Entity, row: Row): Row {
  if (entity === 'buildings') return row
  const building = find(state.buildings, row.building_id)
  const resident = entity === 'vehicles' ? find(state.residents, row.resident_id) : undefined
  const unitId = entity === 'residents' ? row.unit_id : resident?.unit_id
  const unitCode = find(state.units, unitId)?.code
  return { ...row, building_name: building?.name, building_code: building?.code,
    ...(unitId ? {unit_code:unitCode} : {}), ...(resident ? {resident_name:resident.name} : {}) }
}

function searchRows(state: Snapshot, entity: Entity, rows: Row[], q: string) {
  const query = normalize(q)
  return rows.map(row => currentRow(state, entity, row)).filter(row =>
    !query || Object.values(row).some(value => normalize(value).includes(query)) ||
    (entity === 'vehicles' && /^[a-z0-9.\s-]+$/.test(query) && plate(query).length > 1 && plate(row.plate).includes(plate(query))))
}

function dashboard(state: Snapshot, includes: (entity: Entity,row: Row)=>boolean, p: URLSearchParams) {
  const today = day(), days = Math.min(90, toId(p.get('days')) || 7)
  const only = toId(p.get('building_id'))
  const scoped = (entity: Entity) => state[entity].filter(row => includes(entity,row) && (!only || tower(entity,row) === only))
  const buildings = scoped('buildings').sort((a,b) => String(a.code).localeCompare(String(b.code)))
  const units = scoped('units'), residents = scoped('residents').filter(r => r.status === 'active')
  const vehicles = scoped('vehicles').filter(r => r.status === 'active'), tasks = scoped('tasks')
  const statuses = (rows: Row[]) => rows.reduce<Record<string,number>>((acc,row) => {
    const status = String(row.status)
    acc[status] = (acc[status] || 0) + 1
    return acc
  },{})
  const portfolio = buildings.map(row=>{
    const by = (items: Row[])=>items.filter(item=>Number(item.building_id)===row.id)
    const allUnits=by(units), allTasks=by(tasks)
    return {...row,units:allUnits.length,occupied:allUnits.filter(item=>item.status==='occupied').length,
      residents:by(residents).length,vehicles:by(vehicles).length,open:allTasks.filter(openTask).length,
      overdue:allTasks.filter(task=>overdue(task,today)).length,
      last_update:[row.updated_at,...state.audit.filter(e=>e.building_id===row.id).map(e=>e.created_at)].sort().at(-1)}
  })
  const priority: Record<string,number> = {high:0,normal:1,low:2}
  const upcoming = tasks.filter(openTask).sort((a,b)=>String(a.due_date).localeCompare(String(b.due_date)) ||
    (priority[String(a.priority)]??3)-(priority[String(b.priority)]??3) || a.id-b.id)
  return {date:today,portfolio,buildings:buildings.length,buildings_active:buildings.filter(r=>r.status==='active').length,
    unit_counts:statuses(units),residents:residents.length,vehicles:vehicles.length,task_counts:statuses(tasks),
    overdue:tasks.filter(task=>overdue(task,today)).length,
    upcoming:upcoming.slice(0,5).map(task=>currentRow(state,'tasks',task)),
    series:Array.from({length:days},(_,i)=>{
      const date=addDays(today,i+1-days)
      return {date,created:tasks.filter(row=>day(new Date(String(row.created_at)))===date).length,
        completed:tasks.filter(row=>row.completed_on===date).length}
    })}
}

function checkedValues(state: Snapshot, entity: Entity, payload: unknown, old: Row | undefined, scope: Set<number>) {
  if (!payload || typeof payload !== 'object' || Array.isArray(payload)) fail(422,'Dữ liệu nhập không hợp lệ.')
  const input = payload as Record<string, unknown>
  const values: Record<string,string|number|null> = {}
  for (const field of catalogs[entity].fields) {
    const value = input[field.key]
    const missing = value === null || value === undefined || (typeof value === 'string' && !value.trim())
    if (missing && field.required) fail(422,'Vui lòng nhập ' + field.label.toLowerCase() + '.')
    if (missing) { values[field.key]=null; continue }
    if (field.lookup || field.type==='number') {
      const number=Number(value)
      if (!Number.isFinite(number) || (field.lookup && !toId(value)) || (field.key!=='area' && !Number.isInteger(number)) ||
          (field.min!==undefined && number<field.min) || (field.max!==undefined && number>field.max)) fail(422,field.label+' không hợp lệ.')
      if (field.lookup && !find(state[field.lookup], number)) fail(422,field.label+' không còn tồn tại.')
      values[field.key]=number
    } else {
      if (typeof value!=='string' || (field.max && value.length>field.max) ||
          (field.choices && !Object.hasOwn(field.choices,value)) ||
          (field.type==='date' && (!/^\d{4}-\d{2}-\d{2}$/.test(value) || !Number.isFinite(Date.parse(value))))) {
        fail(422,field.label+' không hợp lệ.')
      }
      values[field.key]=value.trim()
    }
  }
  if (typeof values.code==='string') values.code=values.code.toUpperCase()
  if (values.email && !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(String(values.email))) fail(422,'Email không hợp lệ.')
  if (entity==='residents') {
    const unit=find(state.units,values.unit_id)
    values.building_id=toId(unit?.building_id)
    if (values.status==='active' && unit?.status!=='occupied') fail(409,'Đặt căn hộ ở trạng thái Đang sử dụng trước khi thêm cư dân.')
  }
  if (entity==='vehicles') {
    values.building_id=toId(find(state.residents,values.resident_id)?.building_id)
    if (plate(values.plate).length<2) fail(422,'Biển số cần ít nhất hai chữ hoặc chữ số.')
  }
  if (entity==='tasks') values.completed_on=values.status==='done' ? String(old?.completed_on || day()) : null
  if (entity==='units') {
    const building=find(state.buildings,values.building_id)
    if (Number(values.floor)<-Number(building?.basements) || Number(values.floor)>Number(building?.floors)) fail(422,'Tầng không hợp lệ với tòa nhà.')
    if (old && values.status!=='occupied' && state.residents.some(row=>row.unit_id===old.id && row.status==='active')) fail(409,'Căn hộ vẫn có cư dân đang ở.')
  }
  if (entity==='buildings' && old && state.units.some(row=>row.building_id===old.id &&
      (Number(row.floor)>Number(values.floors) || Number(row.floor)<-Number(values.basements)))) fail(409,'Số tầng không phù hợp với căn hộ hiện có.')
  if (entity!=='buildings') {
    if (scope.size && !scope.has(toId(values.building_id))) fail(404,'Bản ghi nằm ngoài phạm vi đã chọn.')
    if (old && old.building_id!==values.building_id) fail(409,'Không thể chuyển bản ghi sang tòa nhà khác.')
  }
  const duplicate=state[entity].some(row=>row.id!==old?.id &&
    (entity==='buildings' || row.building_id===values.building_id) &&
    ((values.code && row.code===values.code) || (entity==='vehicles' && plate(row.plate)===plate(values.plate))))
  if (duplicate) fail(409,'Mã hoặc biển số đã tồn tại trong cùng phạm vi.')
  delete values.image
  return values
}

function related(state: Snapshot, entity: Entity, id: number) {
  if(entity==='buildings') return [...state.units,...state.tasks].some(row=>row.building_id===id)
  if(entity==='units') return state.residents.some(row=>row.unit_id===id)
  if(entity==='residents') return state.vehicles.some(row=>row.resident_id===id)
  return false
}

async function route(state: Snapshot, path: string, init: RequestInit): Promise<{response:Response;change?:true}> {
  const url = new URL(path, location.origin)
  const [, , resource, id] = url.pathname.split('/')
  const p=url.searchParams, method=init.method || 'GET'
  const headers=new Headers(init.headers)
  const scope=new Set((headers.get('X-Building-Scope')??'').split(',').map(toId).filter(Boolean))
  const allowed=(entity:Entity,row:Row)=>!scope.size || scope.has(tower(entity,row))
  const rows=(entity:Entity)=>state[entity].filter(row=>allowed(entity,row))
  const result=(data:unknown)=>({response:ok(data)})
  if(resource==='auth' && id==='me') return result(demoUser)
  if(resource==='setup') return result({required:false,demo:true,company:'NONIMAKE · Dữ liệu mẫu'})
  if(resource==='health') return result({status:'ok',version:'1.0.0',database:'sqlite',demo:true})
  if(resource==='portfolio') return result([...state.buildings].sort((a,b)=>String(a.code).localeCompare(String(b.code))))
  if(resource==='dashboard') return result(dashboard(state, allowed, p))
  if(resource==='alerts') return result({overdue:rows('tasks').filter(task=>overdue(task)).length})
  if(resource==='search'){
    const q=p.get('q')?.trim()||''
    return result(q ? entities.flatMap(entity=>searchRows(state,entity,rows(entity),q).slice(0,5)
      .map(row=>({id:row.id,entity,label:label(entity,row),context:row.building_name || row.address || ''}))) : [])
  }
  if(resource==='lookups' && (id==='buildings' || id==='units' || id==='residents')){
    const b=toId(p.get('building_id')), selected=toId(p.get('selected'))
    const found=searchRows(state,id,rows(id).filter(row=>!b || tower(id,row)===b),p.get('q')||'').slice(0,50)
    const target=find(rows(id),selected)
    if(target && !found.some(row=>row.id===selected)) found.push(currentRow(state,id,target))
    return result(found.map(row=>({id:row.id,label:id==='buildings' ? row.code+' · '+row.name :
      id==='units' ? row.code+' · '+row.building_name : row.name+' · '+row.unit_code+' / '+row.building_code
    })))
  }
  if(resource==='units-map'){
    const items=rows('units').filter(row=>row.building_id===toId(p.get('building_id')))
    const floors=[...new Set(items.map(row=>Number(row.floor)))].sort((a,b)=>b-a)
    const floor=p.has('floor')?Number(p.get('floor')):(floors[0]??null)
    const matching=items.filter(row=>row.floor===floor).sort((a,b)=>String(a.code).localeCompare(String(b.code)))
    return result({floors,floor,total:matching.length,items:paginate(matching,p,48).items.map(row=>currentRow(state,'units',row))})
  }
  if(resource==='audit'){
    const query=normalize(p.get('q'))
    return result(paginate(state.audit.filter(row=>(!scope.size || scope.has(row.building_id)) &&
      (!p.get('action') || row.action===p.get('action')) && (!p.get('entity') || row.entity===p.get('entity')) &&
      (!query || normalize(row.label).includes(query) || normalize(row.actor).includes(query))).sort((a,b)=>b.id-a.id),p))
  }
  if(!entities.includes(resource as Entity)) fail(404,'Không tìm thấy chức năng này trong bản thử.')
  const entity=resource as Entity, old=id?find(rows(entity),id):undefined
  if(id && !old) fail(404,'Không tìm thấy bản ghi.')
  if(method==='GET'){
    if(old) return result(currentRow(state,entity,old))
    const q=p.get('q')||'', building=toId(p.get('building_id')), status=p.get('status')
    const selected=rows(entity).filter(row=>(!building || tower(entity,row)===building) &&
      (!status || (entity==='tasks' && status==='overdue' ? overdue(row) : row.status===status)) &&
      ['kind','priority','unit_id','resident_id'].every(key=>!p.get(key) || String(row[key])===p.get(key)))
    return result(paginate(searchRows(state,entity,selected,q).sort((a,b)=>b.id-a.id),p))
  }
  if(headers.get('If-Unmodified-Since') && old?.updated_at!==headers.get('If-Unmodified-Since')) fail(409,'Bản ghi đã thay đổi. Hãy tải lại.')
  const activated=now()
  function audit(row:Row,action:string,fields:string[]=[]){
    const visibleLabel=entity==='residents'?'Cư dân #'+row.id:entity==='vehicles'?'Phương tiện #'+row.id:label(entity,row)
    state.audit.push({id:state.next_ids.audit++,actor:'1',action,entity,label:visibleLabel,fields:fields.join(','),
      created_at:activated,building_id:tower(entity,row)})
  }
  if(method==='DELETE' && old){
    if(related(state,entity,old.id)) fail(409,'Bản ghi còn dữ liệu liên kết.')
    state[entity]=state[entity].filter(row=>row.id!==old.id); audit(old,'delete')
    return {response:new Response(null,{status:204}),change:true}
  }
  if((method==='POST' && !id) || (method==='PUT' && old)){
    let payload: unknown
    try{payload=JSON.parse(String(init.body??''))}catch{fail(422,'Dữ liệu nhập không hợp lệ.')}
    const values=checkedValues(state,entity,payload,old,scope)
    const saved={...old,...values,id:old?.id??state.next_ids[entity]++,updated_at:activated,
      created_at:old?.created_at??activated}
    state[entity]=old?state[entity].map(row=>row.id===old.id?saved:row):[...state[entity],saved]
    audit(saved,old?'update':'create',Object.keys(values).filter(key=>values[key]!==old?.[key]))
    return {response:ok(currentRow(state,entity,saved),old?200:201),change:true}
  }
  fail(405,'Thao tác không hợp lệ.')
}

async function handle(path:string, init:RequestInit) {
  let db:Database|undefined
  try{
    if (['/api/setup','/api/auth/me','/api/health'].includes(path)) return (await route({} as Snapshot,path,init)).response
    db=await database()
    const state=JSON.parse(db.exec('SELECT payload FROM demo WHERE id = 1')[0].values[0][0]) as Snapshot
    const outcome=await route(state,path,init)
    if(outcome.change){
      db.run('UPDATE demo SET payload = ? WHERE id = 1',[JSON.stringify(state)])
      localStorage.setItem(storageKey,encode(db.export()))
    }
    return outcome.response
  }catch(error){
    if(error instanceof DemoError) return ok({detail:error.message},error.status)
    if(error instanceof DOMException && error.name==='QuotaExceededError') return ok({detail:'Bộ nhớ trình duyệt đã đầy. Thử xóa bớt dữ liệu thử.'},507)
    console.error(error)
    return ok({detail:'Không đọc hoặc ghi được bộ nhớ bản dùng thử.'},500)
  }finally{db?.close()}
}

let queue:Promise<unknown>=Promise.resolve()
export function demoFetch(path:string, init:RequestInit={}):Promise<Response>{
  const request=queue.then(async () => {
    if (init.signal?.aborted) throw new DOMException('Đã hủy yêu cầu.', 'AbortError')
    return navigator.locks ? await navigator.locks.request(storageKey,()=>handle(path,init)) : handle(path,init)
  })
  queue=request.catch(()=>undefined)
  return request
}
