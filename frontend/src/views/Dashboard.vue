<template>
  <div class="p-6 space-y-6">
    <!-- Stats Cards -->
    <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
      <div class="cyber-card-glow" v-for="card in statCards" :key="card.label">
        <div class="flex items-start justify-between">
          <div>
            <p class="text-xs font-mono text-cyber-muted uppercase tracking-wider mb-2">{{ card.label }}</p>
            <p class="stat-number" :class="card.color">
              {{ statsStore.loading ? '—' : card.value }}
            </p>
          </div>
          <div class="w-10 h-10 rounded-lg flex items-center justify-center" :class="card.iconBg">
            <component :is="card.icon" class="w-5 h-5" :class="card.color" />
          </div>
        </div>
        <p class="text-xs text-cyber-muted mt-3 font-mono">{{ card.sub }}</p>
      </div>
    </div>

    <!-- Charts + Live Feed row -->
    <div class="grid grid-cols-1 lg:grid-cols-3 gap-4">
      <!-- Attack chart -->
      <div class="cyber-card col-span-2">
        <div class="flex items-center justify-between mb-4">
          <h3 class="text-sm font-semibold font-mono text-white">Ataques — Últimas 24h</h3>
          <span class="text-xs font-mono text-cyber-muted">UTC</span>
        </div>
        <div class="h-48">
          <Line v-if="chartData" :data="chartData" :options="chartOptions" />
          <div v-else class="h-full flex items-center justify-center text-cyber-muted text-sm font-mono">
            {{ statsStore.loading ? 'Cargando datos...' : 'Sin datos aún' }}
          </div>
        </div>
      </div>

      <!-- Attack type breakdown -->
      <div class="cyber-card">
        <h3 class="text-sm font-semibold font-mono text-white mb-4">Por Tipo (24h)</h3>
        <div class="space-y-3">
          <div v-for="item in statsStore.stats?.attacks_by_type ?? []" :key="item.attack_type"
               class="flex items-center justify-between">
            <div class="flex items-center gap-2">
              <span :class="typeClass(item.attack_type)" class="w-2 h-2 rounded-full inline-block"></span>
              <span class="text-xs font-mono text-cyber-text">{{ item.attack_type }}</span>
            </div>
            <span class="text-xs font-mono font-bold" :class="typeTextClass(item.attack_type)">{{ item.count }}</span>
          </div>
          <div v-if="!statsStore.stats?.attacks_by_type?.length" class="text-xs font-mono text-cyber-muted text-center py-4">
            Sistema limpio ✓
          </div>
        </div>
      </div>
    </div>

    <!-- Live Event Feed -->
    <div class="cyber-card">
      <div class="flex items-center justify-between mb-4">
        <div class="flex items-center gap-2">
          <div class="live-dot"></div>
          <h3 class="text-sm font-semibold font-mono text-white">Feed de Eventos en Vivo</h3>
        </div>
        <span class="text-xs font-mono text-cyber-muted">{{ socketStore.events.length }} eventos</span>
      </div>

      <div class="space-y-2 max-h-72 overflow-y-auto pr-1">
        <TransitionGroup name="slide">
          <div v-for="evt in socketStore.recentEvents" :key="evt._id"
               class="flex items-center gap-3 p-3 rounded-lg border border-cyber-border/40 hover:border-cyber-cyan/20 transition-all animate-slide-in"
               style="background: rgba(13, 20, 40, 0.7);">
            <!-- Severity dot -->
            <div class="w-2 h-2 rounded-full flex-shrink-0" :class="severityDot(evt.severity)"></div>
            <!-- Type badge -->
            <span :class="typeBadge(evt.attack_type)" class="flex-shrink-0">{{ evt.attack_type }}</span>
            <!-- IP -->
            <span class="font-mono text-xs text-cyber-cyan font-bold flex-shrink-0">{{ evt.ip_address }}</span>
            <!-- Rule -->
            <span v-if="evt.rule_triggered" class="text-xs font-mono text-cyber-muted">{{ evt.rule_triggered }}</span>
            <!-- Path -->
            <span class="text-xs font-mono text-cyber-muted truncate flex-1">{{ evt.path || '/' }}</span>
            <!-- Time -->
            <span class="text-xs font-mono text-cyber-muted flex-shrink-0">{{ fmtTime(evt.timestamp) }}</span>
          </div>
        </TransitionGroup>
        <div v-if="!socketStore.events.length"
             class="text-center py-8 text-cyber-muted text-xs font-mono">
          Esperando eventos de seguridad<span class="animate-blink">_</span>
        </div>
      </div>
    </div>

    <!-- Top Attackers -->
    <div class="cyber-card" v-if="statsStore.stats?.top_attacker_ips?.length">
      <h3 class="text-sm font-semibold font-mono text-white mb-4">Top IPs Atacantes (24h)</h3>
      <div class="space-y-2">
        <div v-for="(item, i) in statsStore.stats.top_attacker_ips" :key="item.ip"
             class="flex items-center gap-3">
          <span class="text-xs font-mono text-cyber-muted w-4">{{ i + 1 }}</span>
          <div class="flex-1 flex items-center gap-3">
            <span class="font-mono text-xs text-cyber-cyan">{{ item.ip }}</span>
            <div class="flex-1 bg-cyber-border rounded-full h-1.5">
              <div class="h-1.5 rounded-full bg-cyber-red"
                   :style="{ width: `${(item.count / maxAttackCount) * 100}%` }"></div>
            </div>
            <span class="text-xs font-mono text-cyber-red font-bold">{{ item.count }}</span>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, onUnmounted } from 'vue'
import { Line } from 'vue-chartjs'
import {
  Chart as ChartJS, CategoryScale, LinearScale, PointElement,
  LineElement, Title, Tooltip, Legend, Filler
} from 'chart.js'
import { useStatsStore, useSocketStore } from '@/stores/index.js'

ChartJS.register(CategoryScale, LinearScale, PointElement, LineElement, Title, Tooltip, Legend, Filler)

const statsStore = useStatsStore()
const socketStore = useSocketStore()
let refreshTimer = null

onMounted(() => {
  statsStore.fetchStats()
  refreshTimer = setInterval(() => statsStore.fetchStats(), 30_000)
})
onUnmounted(() => clearInterval(refreshTimer))

// ─── Stat cards ──────────────────────────────────────────────────────────────
const statCards = computed(() => {
  const s = statsStore.stats
  return [
    {
      label: 'Ataques Hoy',
      value: s?.total_attacks_today ?? 0,
      color: 'text-cyber-red',
      iconBg: 'bg-red-900/30',
      icon: 'svg-shield',
      sub: 'Total de amenazas detectadas',
    },
    {
      label: 'IPs Bloqueadas',
      value: s?.total_blocked_ips ?? 0,
      color: 'text-cyber-cyan',
      iconBg: 'bg-cyan-900/30',
      icon: 'svg-ban',
      sub: 'En lista negra activa',
    },
    {
      label: 'Rate Limit Hits',
      value: s?.rate_limit_hits_today ?? 0,
      color: 'text-cyber-yellow',
      iconBg: 'bg-yellow-900/30',
      icon: 'svg-clock',
      sub: 'Peticiones throttled hoy',
    },
    {
      label: 'Bloques WAF',
      value: s?.waf_blocks_today ?? 0,
      color: 'text-cyber-purple',
      iconBg: 'bg-purple-900/30',
      icon: 'svg-fire',
      sub: 'Ataques detenidos por WAF',
    },
  ]
})

// ─── Chart ────────────────────────────────────────────────────────────────────
const chartData = computed(() => {
  const hourly = statsStore.stats?.attacks_last_24h
  if (!hourly?.length) return null
  return {
    labels: hourly.map(h => h.hour.slice(11, 16)), // HH:MM
    datasets: [{
      label: 'Ataques',
      data: hourly.map(h => h.count),
      borderColor: '#00f5ff',
      backgroundColor: 'rgba(0, 245, 255, 0.08)',
      tension: 0.4,
      fill: true,
      pointRadius: 3,
      pointBackgroundColor: '#00f5ff',
    }]
  }
})

const chartOptions = {
  responsive: true,
  maintainAspectRatio: false,
  plugins: { legend: { display: false } },
  scales: {
    x: {
      grid: { color: 'rgba(30, 45, 77, 0.5)' },
      ticks: { color: '#6b7280', font: { family: 'JetBrains Mono', size: 10 } },
    },
    y: {
      grid: { color: 'rgba(30, 45, 77, 0.5)' },
      ticks: { color: '#6b7280', font: { family: 'JetBrains Mono', size: 10 } },
      beginAtZero: true,
    }
  }
}

const maxAttackCount = computed(() =>
  Math.max(...(statsStore.stats?.top_attacker_ips?.map(i => i.count) ?? [1]))
)

// ─── Helpers de estilo ────────────────────────────────────────────────────────
function severityDot(sev) {
  return { CRITICAL: 'bg-red-400', HIGH: 'bg-orange-400', MEDIUM: 'bg-yellow-400', LOW: 'bg-green-400' }[sev] ?? 'bg-gray-400'
}
function typeBadge(type) {
  return { WAF: 'badge-waf', RATE_LIMIT: 'badge-rate', BLOCKED_IP: 'badge-blocked' }[type] ?? 'cyber-badge bg-gray-800 text-gray-300'
}
function typeClass(type) {
  return { WAF: 'bg-cyber-purple', RATE_LIMIT: 'bg-blue-400', BLOCKED_IP: 'bg-cyber-red' }[type] ?? 'bg-gray-400'
}
function typeTextClass(type) {
  return { WAF: 'text-cyber-purple', RATE_LIMIT: 'text-blue-400', BLOCKED_IP: 'text-cyber-red' }[type] ?? 'text-gray-400'
}
function fmtTime(ts) {
  if (!ts) return ''
  return new Date(ts).toLocaleTimeString('es-AR', { hour: '2-digit', minute: '2-digit', second: '2-digit' })
}
</script>

<style scoped>
.slide-enter-active { transition: all 0.3s ease-out; }
.slide-enter-from { opacity: 0; transform: translateX(20px); }
</style>
