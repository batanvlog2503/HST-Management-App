import { useState } from 'react'
import {
  Activity, ArrowRight, ArrowUpRight, Building2, CalendarDays, CarFront,
  CircleAlert, ClipboardList, DoorOpen, Layers3, UsersRound,
} from 'lucide-react'
import { countLabel, dateLabel, params, useQuery, type Portfolio, type Row } from './api'
import { buildingStates, priorities, taskStates } from './catalog'
import { Badge, Busy, Empty, ErrorLine } from './ui'

type Tower = Portfolio & {
  address: string; status: keyof typeof buildingStates; has_image: boolean;
  units: number; occupied: number; residents: number; vehicles: number; overdue: number; open: number; last_update: string;
}
type Summary = {
  date: string; buildings: number; buildings_active: number; portfolio: Tower[];
  unit_counts: Record<string, number>; residents: number; vehicles: number; overdue: number;
  task_counts: Record<string, number>; upcoming: Row[];
  series: { date: string; created: number; completed: number }[];
}

export function Dashboard({ scope, changeScope, company, demo, canCreate }: {
  scope: number[]; changeScope: (ids: number[]) => void; company: string | null; demo: boolean; canCreate: boolean
}) {
  const [days, setDays] = useState(7)
  const [compare, setCompare] = useState(false)
  const { data, error } = useQuery<Summary>('/dashboard' + params({ days }), scope)
  if (error) return <ErrorLine>{error}</ErrorLine>
  if (!data) return <Busy />
  const units = Object.values(data.unit_counts).reduce((sum, current) => sum + current, 0)
  const occupied = data.unit_counts.occupied ?? 0
  const rate = units ? Math.round(100 * occupied / units) : 0
  const awaiting = (data.task_counts.open ?? 0) + (data.task_counts.doing ?? 0)
  const metrics = [
    { label: 'Tòa nhà', number: data.buildings, icon: Building2, tone: 'green', caption: `${data.buildings_active} đang vận hành`, path: '#buildings' },
    { label: 'Căn hộ', number: units, icon: DoorOpen, tone: 'blue', caption: `${rate}% đang sử dụng`, path: '#units' },
    { label: 'Cư dân', number: data.residents, icon: UsersRound, tone: 'lilac', caption: 'Đang cư trú', path: '#residents' },
    { label: 'Phương tiện', number: data.vehicles, icon: CarFront, tone: 'sand', caption: 'Đang đăng ký', path: '#vehicles' },
  ]
  return <div className="dashboard">
    <header className="dashboard-heading"><div><span className="heading-kicker"><span /> ĐIỀU HÀNH TẬP TRUNG{demo && <b className="demo-flag">DEMO</b>}</span>
      <h1>Trung tâm điều hành</h1><p>{company || 'Tổng quan hoạt động của danh mục tòa nhà.'}</p></div>
      <div className="date-pill"><CalendarDays size={17}/>{dateLabel(data.date)}</div>
    </header>

    <section className="command-hero">
      <div className="hero-content">
        <span className="hero-label"><Activity size={15}/> Tình hình hôm nay</span>
        <h2>{scope.length === 1 ? (data.portfolio[0]?.name ?? 'Tòa nhà đã chọn') : 'Tổng quan danh mục tòa nhà'}</h2>
        <p>{awaiting ? `${awaiting} công việc đang chờ xử lý` : 'Không có công việc đang chờ xử lý'}
          {data.overdue > 0 && <> <span className="hero-divider">·</span> <strong>{data.overdue} quá hạn</strong></>}</p>
        <a className="hero-link" href={data.overdue ? '#tasks?status=overdue' : '#tasks'}>Xem công việc <ArrowRight size={16}/></a>
      </div>
      <div className="hero-skyline" aria-hidden="true"><i /><i /><i /><i /><i /></div>
    </section>

    <section className="metric-grid" aria-label="Chỉ số vận hành">
      {metrics.map(metric => <a key={metric.label} className="metric panel" href={metric.path}>
        <div className="metric-top"><span className={`tile-icon ${metric.tone}`}><metric.icon size={19}/></span><ArrowUpRight size={16} className="muted"/></div>
        <div><p>{metric.label}</p><strong>{countLabel(metric.number)}</strong></div><span className="metric-caption">{metric.caption}</span>
      </a>)}
    </section>

    <div className="analytics">
      <section className="panel chart-panel">
        <header className="panel-heading"><div><h2>Nhịp độ công việc</h2><p>Công việc tạo mới và hoàn thành theo ngày</p></div>
          <select className="control compact" aria-label="Khoảng thời gian biểu đồ" value={days} onChange={event => setDays(Number(event.target.value))}>
            <option value={7}>7 ngày</option><option value={14}>14 ngày</option><option value={30}>30 ngày</option></select></header>
        <TaskChart series={data.series}/>
      </section>
      <section className="panel tasks-panel">
        <header className="panel-heading"><div><h2>Việc cần xử lý</h2><p>Ưu tiên theo hạn hoàn thành</p></div><a className="icon-button border-button" aria-label="Xem danh sách công việc" href="#tasks"><ArrowUpRight size={17}/></a></header>
        {data.upcoming.length ? <div className="task-preview">{data.upcoming.map(task => <a href={`#tasks/${task.id}`} key={task.id}>
          <span className={`task-icon ${task.due_date && String(task.due_date) < data.date ? 'late' : ''}`}><ClipboardList size={17}/></span>
          <span className="task-text"><strong>{task.title}</strong><small>{task.building_name} · {dateLabel(String(task.due_date))}</small></span>
          <Badge state={task.due_date && String(task.due_date) < data.date ? 'overdue' : String(task.status)}>
            {task.due_date && String(task.due_date) < data.date ? 'Quá hạn' : task.priority === 'high' ? priorities.high : taskStates[task.status as keyof typeof taskStates]}
          </Badge>
        </a>)}</div> : <Empty title="Không có việc cần xử lý"/>}
      </section>
    </div>

    <section className="portfolio-section">
      <header className="section-heading"><div><h2>Danh mục tòa nhà</h2><p>{data.portfolio.length} tòa trong phạm vi đang xem</p></div>
        <button className="button secondary" onClick={() => setCompare(!compare)}><Layers3 size={17}/>{compare ? 'Xem dạng thẻ' : 'So sánh tòa nhà'}</button></header>
      {!data.portfolio.length ? <div className="panel"><Empty title="Chưa có tòa nhà trong phạm vi hiện tại"/>{canCreate && !scope.length && <div className="empty-action"><a className="button primary" href="#buildings">Mở danh mục tòa nhà <ArrowRight size={16}/></a></div>}</div> :
        compare ? <div className="panel table-scroll"><table className="data-table"><thead><tr><th>Tòa nhà</th><th>Dự án</th><th>Căn hộ</th><th>Sử dụng</th><th>Cư dân</th><th>Phương tiện</th><th>Chờ xử lý</th><th>Quá hạn</th></tr></thead>
          <tbody>{data.portfolio.map(tower => <tr key={tower.id}><td><button className="text-button" onClick={() => changeScope([tower.id])}>{tower.name}</button></td><td>{tower.project || '—'}</td>
            <td>{tower.units}</td><td>{tower.units ? `${Math.round(tower.occupied / tower.units * 100)}%` : '—'}</td>
            <td>{tower.residents}</td><td>{tower.vehicles}</td><td>{tower.open}</td><td>{tower.overdue}</td></tr>)}</tbody></table></div>
          : <div className="tower-grid">{data.portfolio.map(tower => <article className="panel tower-card" key={tower.id}>
            <button className={`tower-art tower-${tower.id % 4}`} aria-label={`Mở không gian ${tower.name}`} onClick={() => changeScope([tower.id])}>
              {tower.has_image ? <img src={`/api/building-image/${tower.id}`} alt="" loading="lazy"/> : <Building2 size={38} strokeWidth={1.35}/>}
              <span className="tower-code">{tower.code}</span><span className="tower-enter"><ArrowUpRight size={16}/></span>
            </button>
            <div className="tower-body"><div className="tower-heading"><button className="text-button" onClick={() => changeScope([tower.id])}>{tower.name}</button>
              <p>{[tower.project, tower.zone].filter(Boolean).join(' · ') || tower.address}</p></div>
              <div className="tower-stat"><span><b>{tower.units}</b>Căn hộ</span><span><b>{tower.residents}</b>Cư dân</span><span><b>{tower.vehicles}</b>Xe</span><span><b>{tower.open}</b>Việc mở</span></div>
              <div className="tower-bottom"><Badge state={tower.status}>{buildingStates[tower.status]}</Badge>
                {tower.overdue > 0 && <span className="small-danger"><CircleAlert size={13}/> {tower.overdue} quá hạn</span>}<small>Cập nhật {dateLabel(tower.last_update)}</small></div>
            </div>
          </article>)}</div>}
    </section>
  </div>
}

function TaskChart({ series }: { series: Summary['series'] }) {
  const maximum = Math.max(4, ...series.flatMap(row => [row.created, row.completed]))
  const interval = Math.ceil(maximum / 4)
  const top = interval * 4
  return <><div className="legend"><span><i className="bar-new"/> Tạo mới</span><span><i className="bar-complete"/> Hoàn thành</span></div>
    <div className="chart">
      <div className="chart-axis" aria-hidden="true">{[4, 3, 2, 1, 0].map(step => <span key={step}>{step * interval}</span>)}</div>
      <div className="chart-bars" style={{ gridTemplateColumns: `repeat(${series.length}, minmax(0,1fr))` }}>
        {series.map((day, index) => <div className="chart-day" key={day.date}>
          <div className="bar-pair" tabIndex={0} title={`${dateLabel(day.date)} · ${day.created} tạo mới · ${day.completed} hoàn thành`}
            aria-label={`${dateLabel(day.date)}: ${day.created} tạo mới, ${day.completed} hoàn thành`}>
            <i className="bar-new" style={{ height: `${day.created / top * 100}%` }}/><i className="bar-complete" style={{ height: `${day.completed / top * 100}%` }}/>
          </div>
          <span>{series.length <= 7 || index % (series.length > 14 ? 5 : 2) === 0 ? dateLabel(day.date).split('/').slice(0, 2).join('/') : ''}</span>
        </div>)}
      </div>
    </div></>
}
