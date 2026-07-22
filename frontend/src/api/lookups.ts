import { shallowRef } from 'vue'
import { http } from './http'
import type { Driver, Page, Vehicle } from '../types'

const vehicles = shallowRef<Vehicle[]>([])
const drivers = shallowRef<Driver[]>([])
let loadingPromise: Promise<void> | null = null
let vehiclesPromise: Promise<void> | null = null

export function useFleetLookups() {
  async function loadVehicles(force = false) {
    if (!force && vehicles.value.length) return
    if (vehiclesPromise) return vehiclesPromise
    vehiclesPromise = http
      .get<Page<Vehicle>>('/vehicles', { params: { page_size: 100 } })
      .then((vehiclePage) => {
        vehicles.value = vehiclePage.data.items
      })
      .finally(() => {
        vehiclesPromise = null
      })
    return vehiclesPromise
  }

  async function loadFleetLookups(force = false) {
    if (!force && vehicles.value.length && drivers.value.length) return
    if (loadingPromise) return loadingPromise
    loadingPromise = Promise.all([
      loadVehicles(force),
      http.get<Page<Driver>>('/drivers', { params: { page_size: 100 } }),
    ])
      .then(([, driverPage]) => {
        drivers.value = driverPage.data.items
      })
      .finally(() => {
        loadingPromise = null
      })
    return loadingPromise
  }

  return { vehicles, drivers, loadVehicles, loadFleetLookups }
}
