import { Building2, CarFront, ClipboardList, DoorOpen, UsersRound } from 'lucide-react'
import type { Entity } from './api'

export const buildingStates = { active: 'Đang vận hành', maintenance: 'Bảo trì', inactive: 'Ngừng vận hành' }
export const unitStates = { occupied: 'Đang sử dụng', vacant: 'Còn trống', maintenance: 'Bảo trì' }
export const residentStates = { active: 'Đang cư trú', inactive: 'Đã rời đi' }
export const vehicleStates = { active: 'Đang đăng ký', inactive: 'Đã ngừng' }
export const taskStates = { open: 'Chưa thực hiện', doing: 'Đang thực hiện', done: 'Hoàn thành', cancelled: 'Đã hủy' }
export const priorities = { high: 'Cao', normal: 'Bình thường', low: 'Thấp' }
export const residentKinds = { owner: 'Chủ sở hữu', tenant: 'Người thuê', member: 'Thành viên' }
export const vehicleKinds = { car: 'Ô tô', motorbike: 'Xe máy', bicycle: 'Xe đạp', other: 'Khác' }
export const roles = { admin: 'Quản trị viên', operator: 'Điều hành viên', viewer: 'Quan sát viên' }

export type Field = {
  key: string; label: string; type?: 'number' | 'date' | 'textarea' | 'image';
  choices?: Record<string, string>; lookup?: 'buildings' | 'units' | 'residents';
  required?: boolean; initial?: string; min?: number; max?: number; step?: string;
}
export const catalogs: Record<Entity, {
  title: string; single: string; description: string; icon: typeof Building2;
  main: string; subtitle?: string; statuses: Record<string, string>;
  kinds?: Record<string, string>; columns: [string, string][]; fields: Field[];
}> = {
  buildings: {
    title: 'Tòa nhà', single: 'tòa nhà', description: 'Hồ sơ, dự án và cấu hình vận hành theo từng tòa.',
    icon: Building2, main: 'name', subtitle: 'code', statuses: buildingStates,
    columns: [['project', 'Dự án'], ['zone', 'Khu đô thị'], ['group_name', 'Nhóm'], ['floors', 'Số tầng'], ['status', 'Trạng thái']],
    fields: [
      { key: 'code', label: 'Mã tòa nhà', required: true, max: 24 },
      { key: 'name', label: 'Tên tòa nhà', required: true, max: 120 },
      { key: 'project', label: 'Dự án', max: 120 }, { key: 'zone', label: 'Khu đô thị', max: 120 },
      { key: 'group_name', label: 'Nhóm vận hành', max: 120 },
      { key: 'address', label: 'Địa chỉ', required: true, max: 250 },
      { key: 'floors', label: 'Số tầng', type: 'number', required: true, min: 1, max: 200 },
      { key: 'basements', label: 'Số tầng hầm', type: 'number', required: true, min: 0, max: 20, initial: '0' },
      { key: 'management', label: 'Ban quản lý', max: 160 }, { key: 'investor', label: 'Chủ đầu tư', max: 160 },
      { key: 'status', label: 'Trạng thái', choices: buildingStates, initial: 'active', required: true },
      { key: 'image', label: 'Hình ảnh tòa nhà', type: 'image' },
    ],
  },
  units: {
    title: 'Căn hộ', single: 'căn hộ', description: 'Quản lý danh sách căn hộ và tình trạng sử dụng theo tầng.',
    icon: DoorOpen, main: 'code', subtitle: 'building_name', statuses: unitStates,
    columns: [['section', 'Đơn nguyên'], ['floor', 'Tầng'], ['area', 'Diện tích'], ['status', 'Trạng thái']],
    fields: [
      { key: 'building_id', label: 'Tòa nhà', lookup: 'buildings', required: true },
      { key: 'code', label: 'Mã căn hộ', required: true, max: 24 },
      { key: 'section', label: 'Đơn nguyên', max: 60 },
      { key: 'floor', label: 'Tầng', type: 'number', required: true, min: -20, max: 200 },
      { key: 'area', label: 'Diện tích m²', type: 'number', required: true, min: 0.01, max: 100000, step: 'any' },
      { key: 'status', label: 'Trạng thái', choices: unitStates, initial: 'vacant', required: true },
    ],
  },
  residents: {
    title: 'Cư dân', single: 'cư dân', description: 'Hồ sơ cư trú, liên hệ và căn hộ liên kết.',
    icon: UsersRound, main: 'name', subtitle: 'code', statuses: residentStates, kinds: residentKinds,
    columns: [['building_name', 'Tòa nhà'], ['unit_code', 'Căn hộ'], ['kind', 'Loại cư trú'], ['phone', 'Điện thoại'], ['status', 'Trạng thái']],
    fields: [
      { key: 'code', label: 'Mã cư dân', required: true, max: 24 }, { key: 'name', label: 'Họ và tên', required: true, max: 120 },
      { key: 'unit_id', label: 'Căn hộ', lookup: 'units', required: true },
      { key: 'kind', label: 'Loại cư trú', choices: residentKinds, initial: 'owner', required: true },
      { key: 'phone', label: 'Điện thoại', max: 30 }, { key: 'email', label: 'Email', max: 160 },
      { key: 'status', label: 'Trạng thái', choices: residentStates, initial: 'active', required: true },
    ],
  },
  vehicles: {
    title: 'Phương tiện', single: 'phương tiện', description: 'Theo dõi phương tiện đã đăng ký theo cư dân và tòa nhà.',
    icon: CarFront, main: 'plate', subtitle: 'building_name', statuses: vehicleStates, kinds: vehicleKinds,
    columns: [['resident_name', 'Cư dân'], ['unit_code', 'Căn hộ'], ['kind', 'Loại xe'], ['color', 'Màu xe'], ['status', 'Trạng thái']],
    fields: [
      { key: 'plate', label: 'Biển số', required: true, max: 24 },
      { key: 'resident_id', label: 'Cư dân', lookup: 'residents', required: true },
      { key: 'kind', label: 'Loại xe', choices: vehicleKinds, initial: 'motorbike', required: true },
      { key: 'color', label: 'Màu xe', max: 60 }, { key: 'status', label: 'Trạng thái', choices: vehicleStates, initial: 'active', required: true },
    ],
  },
  tasks: {
    title: 'Công việc', single: 'công việc', description: 'Phân công, theo dõi hạn và xử lý các việc quá hạn.',
    icon: ClipboardList, main: 'title', subtitle: 'building_name', statuses: taskStates,
    columns: [['assignee', 'Phụ trách'], ['due_date', 'Hạn hoàn thành'], ['priority', 'Ưu tiên'], ['status', 'Trạng thái']],
    fields: [
      { key: 'title', label: 'Tên công việc', required: true, max: 160 },
      { key: 'building_id', label: 'Tòa nhà', lookup: 'buildings', required: true },
      { key: 'assignee', label: 'Người hoặc bộ phận phụ trách', max: 120 },
      { key: 'due_date', label: 'Hạn hoàn thành', type: 'date', required: true },
      { key: 'priority', label: 'Mức ưu tiên', choices: priorities, initial: 'normal', required: true },
      { key: 'status', label: 'Trạng thái', choices: taskStates, initial: 'open', required: true },
      { key: 'description', label: 'Mô tả', type: 'textarea', max: 3000 },
    ],
  },
}
