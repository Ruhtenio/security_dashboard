# Security Dashboard - Sistema de Detección y Mitigación de Amenazas en Tiempo Real

Este repositorio contiene un **Security Dashboard** (CyberGuard), un sistema completo e interactivo para la detección, registro y mitigación de amenazas cibernéticas en tiempo real. 

El proyecto consta de un **Backend** robusto desarrollado en FastAPI que actúa como un interceptor de seguridad para peticiones HTTP y un **Frontend** moderno tipo panel (Dashboard) desarrollado en Vue 3 que muestra en tiempo real las estadísticas y alertas de tráfico mediante conexiones WebSocket.

---

## 🔍 Descripción General del Sistema

El sistema implementa el **Patrón Interceptor** en el backend para canalizar todas las solicitudes a través de un pipeline de seguridad multicapa antes de que lleguen a la lógica del API:

```
[ Petición de Cliente ]
         │
         ▼
 ┌───────────────┐
 │  Capa 1:      │  Bloquea inmediatamente IPs que se encuentren en la
 │  IP Filter    │◄─ lista negra de Redis. Permite paso directo a IPs
 └───────┬───────┘  en la lista blanca (ej. localhost).
         │
         ▼
 ┌───────────────┐
 │  Capa 2:      │  Limita la velocidad de peticiones usando una ventana
 │  Rate Limiter │◄─ deslizante (*Sliding Window*) basada en
 └───────┬───────┘  Sorted Sets en Redis.
         │
         ▼
 ┌───────────────┐
 │  Capa 3:      │  Analiza el path, los headers y el body en busca de
 │  WAF (OWASP)  │◄─ firmas de ataques. Auto-bloquea en Redis si el
 └───────┬───────┘  ataque es de severidad `CRITICAL`.
         │
         ▼
[ Endpoint de la Aplicación ]
```

---

## 🛠️ Stack Tecnológico

| Componente | Tecnología principal | Descripción |
| :--- | :--- | :--- |
| **Backend** | [FastAPI](https://fastapi.tiangolo.com/) | Framework de alto rendimiento en Python para APIs modernas. |
| **BBDD Relacional** | [SQLite](https://www.sqlite.org/) + [SQLAlchemy](https://www.sqlalchemy.org/) | Almacenamiento persistente de configuraciones y logs de ataques. |
| **BBDD en memoria** | [Redis](https://redis.io/) | Caché rápida para listas de IPs y control de tasa (Rate Limiting). |
| **Frontend** | [Vue 3](https://vuejs.org/) + [Vite](https://vitejs.dev/) | Framework reactivo moderno y empaquetador ultrarrápido. |
| **Estilos** | [TailwindCSS](https://tailwindcss.com/) | Framework CSS de utilidades para diseño rápido y responsive. |
| **Estado Global** | [Pinia](https://pinia.vuejs.org/) | Almacén de datos para Vue. |
| **Comunicación** | WebSockets | Protocolo de comunicación bidireccional en tiempo real. |

---

## 🚀 Instalación y Despliegue

Sigue una de las siguientes opciones para levantar el proyecto en tu entorno de desarrollo local.

### Prerrequisitos
*   **Docker** y **Docker Compose** instalados (Recomendado para la opción A).
*   **Python 3.11+** y **Node.js 18+** instalados (Requerido para la opción B).
*   Un servidor de **Redis** activo en el puerto `6379` (Requerido para la opción B).

---

### Opción A: Despliegue Híbrido con Docker (Recomendado)
Esta opción es la más rápida ya que levanta el Backend y Redis en contenedores Docker y te permite ejecutar el Frontend localmente para hacer modificaciones visuales rápidas.

1.  **Levanta la infraestructura del Backend y Redis:**
    Desde la raíz del proyecto, ejecuta:
    ```bash
    docker compose up --build -d
    ```
    *Esto iniciará la base de datos Redis en el puerto `6379` y la API de FastAPI en `http://localhost:8000` leyendo el archivo `.env` del backend.*

2.  **Inicia el Frontend localmente:**
    Abre una nueva terminal, dirígete a la carpeta del frontend y ejecuta:
    ```bash
    cd frontend
    npm install
    npm run dev
    ```
3.  **Accede al sistema:**
    Abre tu navegador en `http://localhost:5173`. Las llamadas al API y Websockets se redirigen al contenedor del backend automáticamente.

---

### Opción B: Ejecución 100% Local (Sin Contenedores)
Si prefieres no usar Docker, asegúrate de tener una instancia de Redis corriendo localmente.

1.  **Configura el entorno del Backend:**
    Edita el archivo `./backend/.env` y asegúrate de configurar `REDIS_HOST=localhost`:
    ```env
    REDIS_HOST=localhost
    REDIS_PORT=6379
    ```
2.  **Levanta el Backend:**
    ```bash
    cd backend
    # En Windows:
    .\venv\Scripts\activate
    # En Linux/macOS:
    source venv/bin/activate
    
    pip install -r requirements.txt
    uvicorn app.main:app --reload --port 8000
    ```
3.  **Levanta el Frontend:**
    Abre otra terminal y ejecuta:
    ```bash
    cd frontend
    npm install
    npm run dev
    ```
4.  **Accede al sistema:**
    Visita `http://localhost:5173` en tu navegador.

---

## 🔒 Detalle del Pipeline de Seguridad

### Capa 1: Filtro de IPs (`IPFilterMiddleware`)
*   Ubicación del código: `./backend/app/middleware/ip_filter.py`
*   Verifica la IP real del cliente usando las cabeceras `X-Forwarded-For` o `X-Real-IP`.
*   Si la IP está en la clave `blocked_ips` de Redis, bloquea la petición inmediatamente.
*   Tiene una lista blanca (`WHITELIST`) configurada con `127.0.0.1` y `::1` para asegurar que el desarrollo local nunca quede bloqueado por accidente.

### Capa 2: Limitador de Tasa (`RateLimiterMiddleware`)
*   Ubicación del código: `./backend/app/middleware/rate_limiter.py`
*   Usa Redis de manera atómica a través de un comando `multi/exec` (pipeline).
*   Registra las solicitudes de cada IP en un *Sorted Set* (`rl:{ip}`) donde el valor y la puntuación (*score*) son marcas de tiempo en milisegundos.
*   Limpia marcas de tiempo obsoletas fuera de la ventana configurada y cuenta las restantes. Si supera el límite configurado (por ejemplo, 100 peticiones en 60 segundos), retorna `429 Too Many Requests`.

### Capa 3: WAF (Web Application Firewall) (`WAFMiddleware`)
*   Ubicación del código: `./backend/app/middleware/waf.py`
*   Analiza tres secciones de cada petición HTTP en busca de payloads maliciosos:
    1.  Ruta descodificada y parámetros URL (*Query String*).
    2.  Cabeceras HTTP críticas (excepto aquellas necesarias para el desarrollo local como `origin`, `referer`, etc.).
    3.  Cuerpo de la petición (*Body*) en formato JSON o URL-encoded (limitado a peticiones de máximo 10 KB).

#### Reglas de Detección Soportadas:
| Nombre | Patrón Detectado | Severidad | Acción al Dispararse |
| :--- | :--- | :--- | :--- |
| **SQL_INJECTION** | Palabras clave SQL (`SELECT`, `UNION`, `DROP`), comentarios (`--`), o lógicas verdaderas (`OR 1=1`). | `CRITICAL` | Bloqueo (403) y Auto-Bloqueo de IP. |
| **XSS** | Etiquetas `<script>`, payloads `javascript:`, gestores de eventos (`onerror`, `onload`), y funciones como `alert()`. | `HIGH` | Bloqueo (403). |
| **PATH_TRAVERSAL** | Secuencias de escape de directorios (`../`, `..\`) y archivos sensibles del sistema (`/etc/passwd`). | `HIGH` | Bloqueo (403). |
| **COMMAND_INJECTION**| Inyección de comandos del sistema operativo concatenados por `;`, `&&`, `\|\|` o backticks. | `CRITICAL` | Bloqueo (403) y Auto-Bloqueo de IP. |
| **SSRF** | Intentos de peticiones hacia IPs internas (`127.0.0.1`, `169.254.x.x`, etc.) o esquemas como `file://` o `gopher://`. | `HIGH` | Bloqueo (403). |
| **LOG4SHELL** | Intentos de ejecución a través de la vulnerabilidad JNDI de Log4j (`${jndi:...}`). | `CRITICAL` | Bloqueo (403) y Auto-Bloqueo de IP. |

---

## 🧪 Ejecución de Pruebas Unitarias
El proyecto cuenta con un conjunto de pruebas automatizadas con `pytest` que simulan ataques e interactúan con mockings de bases de datos y Redis.

Para ejecutar las pruebas:
```bash
cd backend
# Activa el entorno virtual
.\venv\Scripts\activate  # Windows
source venv/bin/activate # Linux/macOS

# Ejecutar pytest
pytest
```

---

## 📊 Endpoints de Administración del API (Backend)
El backend expone endpoints protegidos para la consulta y administración de la seguridad:

*   `GET /stats`: Devuelve estadísticas consolidadas del sistema (tráfico total, peticiones bloqueadas por tipo, etc.).
*   `GET /blocked-ips` / `POST /blocked-ips` / `DELETE /blocked-ips/{ip}`: Listar, bloquear manualmente o desbloquear direcciones IP.
*   `GET /attacks`: Listado histórico de ataques registrados en el sistema.
*   `GET /rate-limits` / `POST /rate-limits`: Consultar y actualizar las configuraciones globales del Rate Limiter en caliente.
*   `GET /health`: Endpoint de salud para load balancers y monitoreo (verifica la conexión con Redis y el estado del API).
*   `GET /probe`: Endpoint de prueba libre de WAF para simular ataques y comprobar las respuestas del pipeline.
