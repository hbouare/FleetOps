export type Role = 'admin' | 'manager' | 'driver'
export interface User {
  id: number
  email: string
  full_name: string
  role: Role
}
export interface ManagedUser extends User {
  is_active: boolean
  must_change_password: boolean
  last_login_at?: string | null
  archived_at?: string | null
  created_at: string
  updated_at: string
}
export interface OrganizationSettings {
  organization_name: string
  currency: string
  timezone: string
  alert_horizon_days: number
  default_tax_rate: string
  version: number
  updated_by_id?: number | null
  updated_at: string
}
export interface Vehicle {
  id: number
  registration: string
  brand: string
  model: string
  year: number
  vin: string
  vehicle_type: string
  energy: string
  current_mileage: number
  status: string
  site: string
  first_registration_date?: string
  acquisition_date?: string
  acquisition_price?: string
  photo_url?: string
  comment?: string
  created_at: string
  updated_at: string
}
export interface Page<T> {
  items: T[]
  total: number
  page: number
  page_size: number
}
export interface Dashboard {
  total_vehicles: number
  available: number
  assigned: number
  maintenance: number
  immobilized: number
  critical_alerts: number
  open_incidents: number
  month_cost: string
  month_fuel_liters: string
  status_distribution: Record<string, number>
}

export interface Driver {
  id: number
  first_name: string
  last_name: string
  email: string
  phone?: string | null
  license_number: string
  license_category: string
  license_expiry: string
  status: string
  hire_date?: string | null
  site: string
  comment?: string | null
  created_at: string
  updated_at: string
}

export interface Assignment {
  id: number
  vehicle_id: number
  driver_id: number
  starts_at: string
  planned_ends_at?: string | null
  ended_at?: string | null
  start_mileage: number
  return_mileage?: number | null
  status: string
  comment?: string | null
  created_at: string
  updated_at: string
}

export interface MaintenanceType {
  id: number
  name: string
}
export interface Maintenance {
  id: number
  vehicle_id: number
  maintenance_type_id: number
  status: string
  planned_date?: string | null
  completed_date?: string | null
  planned_mileage?: number | null
  intervention_mileage?: number | null
  provider?: string | null
  cost?: string | null
  invoice_reference?: string | null
  description: string
  comment?: string | null
  created_at: string
  updated_at: string
}
export interface Alert {
  id: number
  alert_type: string
  severity: string
  title: string
  description: string
  resource_type: string
  resource_id: number
  detected_at: string
  due_at?: string | null
  status: string
  resolved_by_id?: number | null
  resolution_comment?: string | null
  created_at: string
  updated_at: string
}

export interface FleetDocument {
  id: number
  document_type: string
  vehicle_id?: number | null
  driver_id?: number | null
  reference?: string | null
  valid_from: string
  expires_at?: string | null
  issuer?: string | null
  mime_type: string
  status: string
  comment?: string | null
  file_name?: string
  created_at: string
  updated_at: string
}
export interface FuelRecord {
  id: number
  vehicle_id: number
  driver_id?: number | null
  filled_at: string
  mileage: number
  liters: string
  price_per_liter: string
  total_cost: string
  fuel_type: string
  station?: string | null
  is_full: boolean
  receipt_path?: string | null
  has_receipt: boolean
  comment?: string | null
  created_at: string
  updated_at: string
}
export interface Incident {
  id: number
  vehicle_id: number
  driver_id?: number | null
  occurred_at: string
  category: string
  severity: string
  description: string
  location?: string | null
  status: string
  estimated_cost?: string | null
  actual_cost?: string | null
  resolution_comment?: string | null
  has_attachment: boolean
  created_at: string
  updated_at: string
}
export interface Expense {
  id: number
  vehicle_id: number
  category: string
  expense_date: string
  amount_excl_tax: string
  tax: string
  amount_incl_tax: string
  supplier?: string | null
  reference?: string | null
  comment?: string | null
  attachment_path?: string | null
  has_attachment: boolean
  status?: string
  created_at: string
  updated_at: string
}
