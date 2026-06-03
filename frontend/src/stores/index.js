import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import axios from 'axios'

const API = axios.create({ baseURL: '/api' })

export const useSocketStore = defineStore('socket', () => {
  const events = ref([])           // Eventos en tiempo real (últimos 100)
  const isConnected = ref(false)
  const connectionError = ref(null)
  let ws = null
  let reconnectTimer = null

  function connect() {
    if (ws && ws.readyState === WebSocket.OPEN) return

    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
    const wsUrl = `${protocol}//${window.location.host}/ws/events`

    ws = new WebSocket(wsUrl)

    ws.onopen = () => {
      isConnected.value = true
      connectionError.value = null
      if (reconnectTimer) clearTimeout(reconnectTimer)
    }

    ws.onmessage = (e) => {
      try {
        const event = JSON.parse(e.data)
        events.value.unshift({ ...event, _id: Date.now() + Math.random() })
        if (events.value.length > 100) events.value.pop()
      } catch (err) {
        console.error('[WS] Error al parsear evento:', err)
      }
    }

    ws.onclose = () => {
      isConnected.value = false
      // Reconectar automáticamente en 3 segundos
      reconnectTimer = setTimeout(connect, 3000)
    }

    ws.onerror = (err) => {
      connectionError.value = 'Error de conexión WebSocket'
      isConnected.value = false
    }
  }

  function disconnect() {
    if (reconnectTimer) clearTimeout(reconnectTimer)
    if (ws) { ws.close(); ws = null }
  }

  const recentEvents = computed(() => events.value.slice(0, 50))

  return { events, isConnected, connectionError, recentEvents, connect, disconnect }
})


export const useStatsStore = defineStore('stats', () => {
  const stats = ref(null)
  const loading = ref(false)
  const error = ref(null)

  async function fetchStats() {
    loading.value = true
    try {
      const { data } = await API.get('/stats')
      stats.value = data
      error.value = null
    } catch (e) {
      error.value = 'Error al cargar estadísticas'
    } finally {
      loading.value = false
    }
  }

  return { stats, loading, error, fetchStats }
})


export const useBlockedIPsStore = defineStore('blockedIPs', () => {
  const ips = ref([])
  const loading = ref(false)

  async function fetch() {
    loading.value = true
    try {
      const { data } = await API.get('/blocked-ips')
      ips.value = data
    } finally {
      loading.value = false
    }
  }

  async function blockIP(ipAddress, reason = 'Bloqueo manual') {
    await API.post('/blocked-ips', { ip_address: ipAddress, reason })
    await fetch()
  }

  async function unblockIP(ipAddress) {
    await API.delete(`/blocked-ips/${ipAddress}`)
    await fetch()
  }

  return { ips, loading, fetch, blockIP, unblockIP }
})
