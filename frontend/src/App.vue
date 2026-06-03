<template>
  <div class="flex h-screen bg-cyber-bg cyber-grid-bg overflow-hidden">
    <!-- Sidebar -->
    <aside class="w-64 flex-shrink-0 border-r border-cyber-border flex flex-col"
           style="background: linear-gradient(180deg, #0d1428 0%, #080c18 100%);">

      <!-- Logo -->
      <div class="px-6 py-5 border-b border-cyber-border flex items-center gap-3">
        <div class="w-8 h-8 rounded-lg flex items-center justify-center"
             style="background: linear-gradient(135deg, #00f5ff22, #00f5ff44); border: 1px solid #00f5ff44;">
          <svg class="w-5 h-5 text-cyber-cyan" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
                  d="M9 12l2 2 4-4m5.618-4.016A11.955 11.955 0 0112 2.944a11.955 11.955 0 01-8.618 3.04A12.02 12.02 0 003 9c0 5.591 3.824 10.29 9 11.622 5.176-1.332 9-6.03 9-11.622 0-1.042-.133-2.052-.382-3.016z"/>
          </svg>
        </div>
        <div>
          <h1 class="text-sm font-bold text-white font-mono">CyberGuard</h1>
          <p class="text-xs text-cyber-muted font-mono">Security Dashboard</p>
        </div>
      </div>

      <!-- Status de conexión WS -->
      <div class="px-4 py-3 border-b border-cyber-border">
        <div class="flex items-center gap-2">
          <div :class="socketStore.isConnected ? 'live-dot' : 'w-2 h-2 rounded-full bg-cyber-red'"></div>
          <span class="text-xs font-mono" :class="socketStore.isConnected ? 'text-cyber-green' : 'text-cyber-red'">
            {{ socketStore.isConnected ? 'LIVE FEED ACTIVO' : 'DESCONECTADO' }}
          </span>
        </div>
      </div>

      <!-- Navegación -->
      <nav class="flex-1 px-3 py-4 space-y-1">
        <RouterLink to="/" class="nav-link" :class="{ active: $route.path === '/' }">
          <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
                  d="M4 5a1 1 0 011-1h14a1 1 0 011 1v2a1 1 0 01-1 1H5a1 1 0 01-1-1V5zM4 13a1 1 0 011-1h6a1 1 0 011 1v6a1 1 0 01-1 1H5a1 1 0 01-1-1v-6zM16 13a1 1 0 011-1h2a1 1 0 011 1v6a1 1 0 01-1 1h-2a1 1 0 01-1-1v-6z"/>
          </svg>
          Dashboard
        </RouterLink>
        <RouterLink to="/blocked-ips" class="nav-link" :class="{ active: $route.path === '/blocked-ips' }">
          <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
                  d="M18.364 18.364A9 9 0 005.636 5.636m12.728 12.728A9 9 0 015.636 5.636m12.728 12.728L5.636 5.636"/>
          </svg>
          IPs Bloqueadas
        </RouterLink>
        <RouterLink to="/attack-logs" class="nav-link" :class="{ active: $route.path === '/attack-logs' }">
          <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
                  d="M9 5H7a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2V7a2 2 0 00-2-2h-2M9 5a2 2 0 002 2h2a2 2 0 002-2M9 5a2 2 0 012-2h2a2 2 0 012 2"/>
          </svg>
          Registro de Ataques
        </RouterLink>
        <RouterLink to="/rate-limits" class="nav-link" :class="{ active: $route.path === '/rate-limits' }">
          <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
                  d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z"/>
          </svg>
          Rate Limiting
        </RouterLink>
      </nav>

      <!-- Version footer -->
      <div class="px-4 py-3 border-t border-cyber-border">
        <p class="text-xs font-mono text-cyber-muted">v1.0.0 · FastAPI + Redis</p>
      </div>
    </aside>

    <!-- Main content -->
    <main class="flex-1 flex flex-col overflow-hidden">
      <!-- Header -->
      <header class="border-b border-cyber-border px-6 py-4 flex items-center justify-between"
              style="background: rgba(13, 20, 40, 0.8); backdrop-filter: blur(12px);">
        <div>
          <h2 class="text-sm font-semibold text-white font-mono">{{ $route.meta.title }}</h2>
          <p class="text-xs text-cyber-muted font-mono">{{ currentTime }}</p>
        </div>
        <div class="flex items-center gap-3">
          <span class="text-xs font-mono text-cyber-muted">
            Eventos hoy:
            <span class="text-cyber-cyan">{{ socketStore.events.length }}</span>
          </span>
        </div>
      </header>

      <!-- Vista actual -->
      <div class="flex-1 overflow-y-auto">
        <RouterView />
      </div>
    </main>
  </div>
</template>

<script setup>
import { onMounted, onUnmounted, ref } from 'vue'
import { useSocketStore } from '@/stores/index.js'

const socketStore = useSocketStore()
const currentTime = ref('')

let clockTimer = null

onMounted(() => {
  socketStore.connect()
  updateClock()
  clockTimer = setInterval(updateClock, 1000)
})

onUnmounted(() => {
  socketStore.disconnect()
  clearInterval(clockTimer)
})

function updateClock() {
  currentTime.value = new Date().toLocaleString('es-AR', {
    weekday: 'short', day: '2-digit', month: 'short',
    hour: '2-digit', minute: '2-digit', second: '2-digit',
  })
}
</script>
