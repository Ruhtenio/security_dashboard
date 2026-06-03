<template>
  <div class="p-6 space-y-6">
    <div class="flex flex-wrap gap-3 items-end">
      <div>
        <label class="text-xs font-mono text-cyber-muted mb-1 block">Tipo de ataque</label>
        <select v-model="filters.attack_type" @change="fetch()" class="cyber-input w-40">
          <option value="">Todos</option>
          <option value="WAF">WAF</option>
          <option value="RATE_LIMIT">Rate Limit</option>
          <option value="BLOCKED_IP">IP Bloqueada</option>
        </select>
      </div>
      <div>
        <label class="text-xs font-mono text-cyber-muted mb-1 block">Severidad</label>
        <select v-model="filters.severity" @change="fetch()" class="cyber-input w-36">
          <option value="">Todas</option>
          <option value="CRITICAL">Critical</option>
          <option value="HIGH">High</option>
          <option value="MEDIUM">Medium</option>
          <option value="LOW">Low</option>
        </select>
      </div>
      <div>
        <label class="text-xs font-mono text-cyber-muted mb-1 block">IP específica</label>
        <input v-model="filters.ip_address" @keyup.enter="fetch()" class="cyber-input w-44"
               placeholder="192.168.1.1" type="text" />
      </div>
      <button @click="fetch()" class="cyber-btn-primary py-2">Buscar</button>
      <button @click="resetFilters()" class="cyber-btn-ghost py-2">Limpiar</button>
      <div class="ml-auto text-xs font-mono text-cyber-muted">
        {{ total }} registros encontrados
      </div>
    </div>

    <!-- Tabla de ataques -->
    <div class="cyber-card p-0 overflow-hidden">
      <div v-if="loading" class="p-8 text-center text-cyber-muted text-xs font-mono">
        Cargando registros...
      </div>
      <div v-else-if="!events.length" class="p-8 text-center text-cyber-muted text-xs font-mono">
        No se encontraron registros con los filtros actuales
      </div>
      <table v-else class="cyber-table">
        <thead>
          <tr>
            <th>Timestamp</th>
            <th>IP</th>
            <th>Tipo</th>
            <th>Regla WAF</th>
            <th>Severidad</th>
            <th>Método</th>
            <th>Path</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="evt in events" :key="evt.id">
            <td class="text-cyber-muted whitespace-nowrap">{{ fmtDate(evt.timestamp) }}</td>
            <td class="text-cyber-cyan font-bold">{{ evt.ip_address }}</td>
            <td><span :class="typeBadge(evt.attack_type)">{{ evt.attack_type }}</span></td>
            <td class="text-cyber-muted">{{ evt.rule_triggered || '—' }}</td>
            <td><span :class="severityBadge(evt.severity)">{{ evt.severity }}</span></td>
            <td class="text-cyber-muted">{{ evt.method || '—' }}</td>
            <td class="max-w-xs truncate text-cyber-text" :title="evt.path">{{ evt.path || '/' }}</td>
          </tr>
        </tbody>
      </table>
    </div>

    <!-- Paginación -->
    <div class="flex items-center justify-between" v-if="total > pageSize">
      <button @click="changePage(page - 1)" :disabled="page <= 1" class="cyber-btn-ghost text-xs px-3 py-1.5">
        ← Anterior
      </button>
      <span class="text-xs font-mono text-cyber-muted">
        Página {{ page }} de {{ totalPages }}
      </span>
      <button @click="changePage(page + 1)" :disabled="page >= totalPages" class="cyber-btn-ghost text-xs px-3 py-1.5">
        Siguiente →
      </button>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import axios from 'axios'

const events = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = 50
const loading = ref(false)
const filters = ref({ attack_type: '', severity: '', ip_address: '' })
const totalPages = computed(() => Math.ceil(total.value / pageSize))

onMounted(fetch)

async function fetch() {
  loading.value = true
  try {
    const params = { page: page.value, page_size: pageSize }
    if (filters.value.attack_type) params.attack_type = filters.value.attack_type
    if (filters.value.severity) params.severity = filters.value.severity
    if (filters.value.ip_address) params.ip_address = filters.value.ip_address
    const { data } = await axios.get('/api/attacks', { params })
    events.value = data.items
    total.value = data.total
  } finally {
    loading.value = false
  }
}

function resetFilters() {
  filters.value = { attack_type: '', severity: '', ip_address: '' }
  page.value = 1
  fetch()
}

function changePage(p) {
  page.value = p
  fetch()
}

function fmtDate(ts) {
  return new Date(ts).toLocaleString('es-AR', { day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit', second: '2-digit' })
}
function typeBadge(t) {
  return { WAF: 'badge-waf', RATE_LIMIT: 'badge-rate', BLOCKED_IP: 'badge-blocked' }[t] ?? 'cyber-badge bg-gray-800 text-gray-400'
}
function severityBadge(s) {
  return { CRITICAL: 'badge-critical', HIGH: 'badge-high', MEDIUM: 'badge-medium', LOW: 'badge-low' }[s] ?? ''
}
</script>
