<template>
  <div class="p-6 space-y-6">
    <!-- Header con acción de bloquear -->
    <div class="flex items-center justify-between">
      <div>
        <h2 class="text-lg font-semibold text-white font-mono">IPs Bloqueadas</h2>
        <p class="text-xs text-cyber-muted font-mono mt-1">
          {{ store.ips.length }} IPs en lista negra activa
        </p>
      </div>
      <button @click="showForm = !showForm" class="cyber-btn-primary flex items-center gap-2">
        <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 4v16m8-8H4"/>
        </svg>
        Bloquear IP
      </button>
    </div>

    <!-- Formulario de bloqueo -->
    <Transition name="slide-down">
      <div v-if="showForm" class="cyber-card border-cyber-cyan/30">
        <h3 class="text-sm font-mono font-semibold text-cyber-cyan mb-4">Nueva IP a bloquear</h3>
        <div class="grid grid-cols-1 sm:grid-cols-3 gap-3">
          <input v-model="form.ip" type="text" class="cyber-input" placeholder="192.168.1.100" />
          <input v-model="form.reason" type="text" class="cyber-input sm:col-span-2" placeholder="Razón del bloqueo..." />
        </div>
        <div class="flex gap-2 mt-4">
          <button @click="submitBlock" class="cyber-btn-danger" :disabled="!form.ip || loading">
            {{ loading ? 'Bloqueando...' : 'Confirmar Bloqueo' }}
          </button>
          <button @click="showForm = false; error = null" class="cyber-btn-ghost">Cancelar</button>
        </div>
        <p v-if="error" class="text-xs text-cyber-red font-mono mt-2">{{ error }}</p>
      </div>
    </Transition>

    <!-- Tabla -->
    <div class="cyber-card p-0 overflow-hidden">
      <div class="px-5 py-4 border-b border-cyber-border flex items-center justify-between">
        <h3 class="text-sm font-mono font-semibold text-white">Lista Negra Activa</h3>
        <button @click="store.fetch()" class="cyber-btn-ghost text-xs px-3 py-1.5">
          ↻ Actualizar
        </button>
      </div>
      <div v-if="store.loading" class="p-8 text-center text-cyber-muted text-xs font-mono">
        Cargando...
      </div>
      <table v-else class="cyber-table">
        <thead>
          <tr>
            <th>IP Address</th>
            <th>Razón</th>
            <th>Bloqueado por</th>
            <th>Ataques</th>
            <th>Fecha</th>
            <th>Acciones</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="ip in store.ips" :key="ip.id">
            <td class="text-cyber-cyan font-bold">{{ ip.ip_address }}</td>
            <td class="text-cyber-text max-w-xs truncate">{{ ip.reason || '—' }}</td>
            <td>
              <span class="text-xs px-2 py-0.5 rounded font-mono"
                    :class="ip.blocked_by === 'admin' ? 'text-cyber-cyan bg-cyan-900/30' : 'text-cyber-purple bg-purple-900/30'">
                {{ ip.blocked_by }}
              </span>
            </td>
            <td class="text-cyber-red font-bold">{{ ip.attack_count }}</td>
            <td class="text-cyber-muted">{{ fmtDate(ip.created_at) }}</td>
            <td>
              <button @click="unblock(ip.ip_address)"
                      class="text-xs font-mono text-cyber-green hover:text-green-300 transition-colors">
                ✓ Desbloquear
              </button>
            </td>
          </tr>
          <tr v-if="!store.ips.length">
            <td colspan="6" class="text-center py-8 text-cyber-muted">
              No hay IPs bloqueadas actualmente
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { useBlockedIPsStore } from '@/stores/index.js'

const store = useBlockedIPsStore()
const showForm = ref(false)
const loading = ref(false)
const error = ref(null)
const form = ref({ ip: '', reason: '' })

onMounted(() => store.fetch())

async function submitBlock() {
  error.value = null
  loading.value = true
  try {
    await store.blockIP(form.value.ip, form.value.reason || 'Bloqueo manual')
    form.value = { ip: '', reason: '' }
    showForm.value = false
  } catch (e) {
    error.value = e.response?.data?.detail ?? 'Error al bloquear IP'
  } finally {
    loading.value = false
  }
}

async function unblock(ip) {
  if (!confirm(`¿Desbloquear ${ip}?`)) return
  await store.unblockIP(ip)
}

function fmtDate(ts) {
  return new Date(ts).toLocaleString('es-AR', { day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit' })
}
</script>

<style scoped>
.slide-down-enter-active, .slide-down-leave-active { transition: all 0.3s ease; }
.slide-down-enter-from, .slide-down-leave-to { opacity: 0; transform: translateY(-10px); }
</style>
