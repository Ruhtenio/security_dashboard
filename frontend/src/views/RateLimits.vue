<template>
  <div class="p-6 space-y-6">
    <p class="text-xs text-cyber-muted font-mono">
      Los cambios toman efecto <span class="text-cyber-green">inmediatamente</span> en el servidor sin necesidad de reinicio.
    </p>

    <!-- Config global actual -->
    <div class="cyber-card-glow">
      <div class="flex items-center gap-2 mb-5">
        <div class="live-dot"></div>
        <h3 class="text-sm font-semibold font-mono text-white">Configuración Global Activa</h3>
      </div>

      <div class="grid grid-cols-1 sm:grid-cols-2 gap-6 mb-6">
        <div>
          <label class="text-xs font-mono text-cyber-muted block mb-2">
            Requests máximos por ventana
          </label>
          <div class="flex items-center gap-3">
            <input v-model.number="form.requests" type="number" min="1" max="10000"
                   class="cyber-input w-32" />
            <span class="text-xs font-mono text-cyber-muted">peticiones</span>
          </div>
        </div>
        <div>
          <label class="text-xs font-mono text-cyber-muted block mb-2">
            Ventana de tiempo
          </label>
          <div class="flex items-center gap-3">
            <input v-model.number="form.window_seconds" type="number" min="1" max="3600"
                   class="cyber-input w-32" />
            <span class="text-xs font-mono text-cyber-muted">segundos</span>
          </div>
        </div>
      </div>

      <!-- Presets rápidos -->
      <div class="mb-5">
        <p class="text-xs font-mono text-cyber-muted mb-2">Presets rápidos:</p>
        <div class="flex flex-wrap gap-2">
          <button v-for="preset in presets" :key="preset.name"
                  @click="applyPreset(preset)"
                  class="cyber-btn-ghost text-xs px-3 py-1">
            {{ preset.name }}
          </button>
        </div>
      </div>

      <!-- Resumen visual -->
      <div class="p-4 rounded-lg border border-cyber-border/60 bg-cyber-surface/50 mb-5">
        <p class="text-xs font-mono text-cyber-muted mb-1">Configuración resultante:</p>
        <p class="font-mono text-sm">
          <span class="text-cyber-cyan font-bold">{{ form.requests }}</span>
          <span class="text-cyber-muted"> peticiones cada </span>
          <span class="text-cyber-cyan font-bold">{{ form.window_seconds }}s</span>
          <span class="text-cyber-muted"> por IP → </span>
          <span class="text-cyber-green font-bold">{{ ratePerMin }} req/min</span>
        </p>
      </div>

      <div class="flex items-center gap-3">
        <button @click="save()" :disabled="saving" class="cyber-btn-primary">
          {{ saving ? 'Aplicando...' : '⚡ Aplicar Configuración' }}
        </button>
        <button @click="loadCurrent()" class="cyber-btn-ghost text-xs">
          ↻ Recargar desde servidor
        </button>
      </div>

      <Transition name="fade">
        <div v-if="savedMsg" class="mt-3 text-xs font-mono text-cyber-green flex items-center gap-2">
          <span>✓</span> {{ savedMsg }}
        </div>
      </Transition>
      <Transition name="fade">
        <div v-if="errorMsg" class="mt-3 text-xs font-mono text-cyber-red">
          ✗ {{ errorMsg }}
        </div>
      </Transition>
    </div>

    <!-- Info de algoritmo -->
    <div class="cyber-card">
      <h3 class="text-sm font-semibold font-mono text-white mb-4">Algoritmo: Ventana Deslizante</h3>
      <div class="grid grid-cols-1 sm:grid-cols-3 gap-4 text-xs font-mono">
        <div class="p-3 rounded-lg bg-cyber-surface border border-cyber-border">
          <p class="text-cyber-cyan font-bold mb-1">Precisión</p>
          <p class="text-cyber-muted">No permite rafagas en los bordes de ventana. Más justo que ventana fija.</p>
        </div>
        <div class="p-3 rounded-lg bg-cyber-surface border border-cyber-border">
          <p class="text-cyber-green font-bold mb-1">Eficiencia</p>
          <p class="text-cyber-muted">Usa Redis Sorted Sets. Una pipeline atómica de 4 operaciones por request.</p>
        </div>
        <div class="p-3 rounded-lg bg-cyber-surface border border-cyber-border">
          <p class="text-cyber-yellow font-bold mb-1">Hot Reload</p>
          <p class="text-cyber-muted">Config guardada en Redis. Cambios activos sin reiniciar el servidor.</p>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import axios from 'axios'

const form = ref({ requests: 100, window_seconds: 60 })
const saving = ref(false)
const savedMsg = ref('')
const errorMsg = ref('')

const presets = [
  { name: 'Estricto (30/min)', requests: 30, window_seconds: 60 },
  { name: 'Normal (100/min)', requests: 100, window_seconds: 60 },
  { name: 'Permisivo (300/min)', requests: 300, window_seconds: 60 },
  { name: 'API pública (1000/min)', requests: 1000, window_seconds: 60 },
  { name: 'Anti-DDoS (10/5s)', requests: 10, window_seconds: 5 },
]

const ratePerMin = computed(() => {
  if (!form.value.window_seconds) return 0
  return Math.round((form.value.requests / form.value.window_seconds) * 60)
})

onMounted(loadCurrent)

async function loadCurrent() {
  try {
    const { data } = await axios.get('/api/rate-limits/active')
    form.value.requests = data.requests
    form.value.window_seconds = data.window_seconds
  } catch (e) {
    errorMsg.value = 'No se pudo cargar la configuración actual'
    setTimeout(() => errorMsg.value = '', 3000)
  }
}

async function save() {
  saving.value = true
  errorMsg.value = ''
  try {
    await axios.put('/api/rate-limits/global', form.value)
    savedMsg.value = `Configuración aplicada: ${form.value.requests} req / ${form.value.window_seconds}s`
    setTimeout(() => savedMsg.value = '', 4000)
  } catch (e) {
    errorMsg.value = e.response?.data?.detail ?? 'Error al guardar'
  } finally {
    saving.value = false
  }
}

function applyPreset(preset) {
  form.value.requests = preset.requests
  form.value.window_seconds = preset.window_seconds
}
</script>

<style scoped>
.fade-enter-active, .fade-leave-active { transition: opacity 0.4s ease; }
.fade-enter-from, .fade-leave-to { opacity: 0; }
</style>
