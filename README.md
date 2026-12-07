# 🔎 AI Job Search Agent

Agente de IA que **lee mis alertas de empleo, extrae las ofertas, las filtra y las puntúa frente a mi perfil** con un LLM, y guarda el resultado en Google Sheets. Todo se ejecuta de forma automática dos veces por semana.

Construido con **LangGraph**, **Gemini** (structured output), **FastAPI** y **n8n**.

> Proyecto personal de portfolio. Lo uso de verdad para buscar trabajo en IA aplicada y Data Science.

---

## ✨ Qué hace

1. **Lee** las alertas de empleo de LinkedIn que llegan a Gmail (n8n).
2. **Extrae** las ofertas del correo, aunque el HTML venga desordenado, usando Gemini con salida estructurada.
3. **Valida** los datos y marca las ofertas incompletas (sin descartarlas).
4. **Filtra con reglas, sin IA**, lo que seguro no encaja: experiencia exigida, zona y modalidad, ofertas ya revisadas.
5. **Puntúa con un LLM** cada oferta frente a mi perfil: nota 0-100, encaje, motivos, lo que me falta y qué versión de CV usar.
6. **Guarda** el ranking en Google Sheets sin duplicar ofertas.

En modo terminal, el agente además **se para y me pregunta** qué hacer con cada oferta (aplicar / guardar / descartar) y recuerda mis decisiones en SQLite.

---

## 🏗️ Arquitectura

```mermaid
flowchart LR
    A[LinkedIn<br/>alertas de empleo] -->|email| B[Gmail<br/>etiqueta 'Alertas empleo']
    B --> C[n8n<br/>lun y vie 8:00]
    C -->|POST /procesar_correo| D[API FastAPI]
    D --> E[Agente LangGraph]
    E -->|ranking JSON| C
    C --> F[Google Sheets]
```

### El grafo del agente (LangGraph)

```mermaid
flowchart TD
    S([START]) --> P[cargar_perfil]
    P --> O[obtener_ofertas<br/><i>solo modo CLI</i>]
    O --> V[validar]
    P -. modo API .-> V
    V --> R[filtro_reglas<br/><i>sin IA</i>]
    R --> L[puntuar_con_llm<br/><i>Gemini · structured output</i>]
    L --> H[revision_humana<br/><i>interrupt · solo CLI</i>]
    H --> G[guardar<br/><i>SQLite</i>]
    G --> I[generar_informe]
    L -. modo API .-> I
    I --> E([END])
```

El mismo grafo funciona en dos modos:

| Modo | Entrada | Revisión humana | Uso |
|---|---|---|---|
| `cli` | `data/ofertas_ejemplo.json` | ✅ `interrupt()` en la terminal | Desarrollo y revisión manual |
| `api` | Ofertas enviadas por HTTP | ❌ | Automatización con n8n |

---

## 🧠 Decisiones de diseño

- **Reglas antes que IA.** Lo que se puede decidir con un `if` (años de experiencia, zona, ofertas repetidas) no pasa por el LLM: es más barato, más rápido y predecible.
- **Salida estructurada con Pydantic.** El LLM no devuelve texto libre, sino objetos `Evaluacion` y `ListaOfertas` validados. Las `description` de los campos forman parte del prompt.
- **Extracción con LLM en vez de parsers por portal.** Cada portal envía el correo con un formato distinto; un solo extractor con LLM sirve para todos.
- **No confiar ciegamente en el LLM.** El prompt prohíbe suponer requisitos que la oferta no menciona (se detectó una alucinación de este tipo en pruebas reales) y el `oferta_id` lo pone siempre el código, no el modelo.
- **Robustez.** Si una oferta o un correo fallan, se anotan en `avisos` y el resto sigue. Ante errores temporales de Gemini (503/429) hay reintentos con espera creciente y un modelo de respaldo configurable.
- **Ids estables.** El id de una oferta de LinkedIn es su número oficial (`li-4488959030`), y los enlaces se limpian de parámetros de seguimiento. Así Google Sheets puede actualizar en vez de duplicar.
- **Human-in-the-loop y trazabilidad.** Cada descarte guarda su motivo; las decisiones humanas quedan registradas con fecha.
- **Canales oficiales.** Las ofertas se obtienen de mis propios correos de alertas, no haciendo scraping de LinkedIn.

---

## 🛠️ Tecnologías

| Área | Herramientas |
|---|---|
| Agente | LangGraph (StateGraph, `interrupt`, checkpointer) |
| LLM | Google Gemini vía `langchain-google-genai` (structured output) |
| Datos | Pydantic, SQLite, YAML |
| API | FastAPI + Uvicorn |
| Orquestación | n8n (Docker): Schedule Trigger, Gmail, HTTP Request, Split Out, Google Sheets |
| Otros | Python 3.12+, Git |

---

## 📁 Estructura

```
job-agent/
├── config/
│   └── perfil.yaml            # mis preferencias y resumen de CV (lo que lee el LLM)
├── data/
│   ├── ofertas_ejemplo.json   # ofertas de prueba para el modo CLI
│   └── ofertas.db             # decisiones (se crea sola, no se sube a Git)
├── src/
│   ├── state.py               # modelos Pydantic y estado del grafo
│   ├── nodes.py               # nodos del agente
│   ├── graph.py               # construcción del grafo (modos cli y api)
│   ├── llm.py                 # cliente de Gemini con reintentos y respaldo
│   ├── extractor.py           # extracción de ofertas desde correos
│   ├── api.py                 # API FastAPI
│   ├── db.py                  # acceso a SQLite
│   ├── pendientes.py          # lista las ofertas marcadas para aplicar/guardar
│   └── modelos.py             # lista los modelos de Gemini disponibles
├── .env.example
├── requirements.txt
└── README.md
```

---

## 🚀 Instalación (Windows)

```powershell
git clone <url-de-este-repositorio>
cd job-agent
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

### Configuración

1. Copia `.env.example` como `.env` y pon tu clave de Gemini (gratis en [Google AI Studio](https://aistudio.google.com)):
   ```
   GOOGLE_API_KEY=tu_clave
   GEMINI_MODEL=gemini-3.5-flash-lite
   GEMINI_MODEL_RESPALDO=gemini-3.1-flash-lite
   ```
   Para ver qué modelos puedes usar: `python -m src.modelos`
2. Edita `config/perfil.yaml` con tus preferencias: puestos, palabras clave, zonas, años de experiencia máximos y resumen de CV.

---

## ▶️ Uso

### Modo terminal (con revisión humana)
```powershell
python -m src.graph        # evalúa las ofertas de ejemplo y te pregunta qué hacer con cada una
python -m src.pendientes   # muestra las ofertas que marcaste para aplicar o guardar
```

### Modo API
```powershell
python -m uvicorn src.api:app --port 8000
```
Documentación interactiva en `http://127.0.0.1:8000/docs`.

| Endpoint | Descripción |
|---|---|
| `GET /salud` | Comprueba que la API está viva |
| `POST /extraer` | Extrae las ofertas de un correo (sin evaluarlas) |
| `POST /evaluar` | Filtra y puntúa una lista de ofertas ya estructuradas |
| `POST /procesar_correo` | Extrae y evalúa en una sola llamada (la que usa n8n) |

Ejemplo de respuesta de `/procesar_correo`:
```json
{
  "extraidas": 1,
  "ranking": [
    {
      "id": "li-4488959030",
      "titulo": "Fullstack Software Engineer - Core Engineering",
      "empresa": "Dataiku",
      "nota": 35,
      "encaje": "bajo",
      "motivos": ["La candidata busca puestos de IA generativa y agentes; esta oferta es de desarrollo full-stack."],
      "lo_que_falta": [],
      "cv_recomendado": "de",
      "url": "https://www.linkedin.com/jobs/view/4488959030"
    }
  ],
  "descartadas": [],
  "avisos": ["li-4488959030 (...): faltan datos -> modalidad, descripcion"]
}
```

### Automatización con n8n
Flujo: **Schedule Trigger** (lunes y viernes, 8:00) → **Gmail** (`label:alertas-empleo newer_than:7d`) → **HTTP Request** (`POST /procesar_correo`) → **Split Out** (`ranking`) → **Google Sheets** (*append or update* por `id`).

Si n8n corre en Docker, la URL de la API es `http://host.docker.internal:8000/procesar_correo`.

---

## ⚠️ Limitaciones conocidas

- Las alertas de LinkedIn no incluyen la descripción de la oferta: la nota se basa en título, empresa y ubicación, y se marca como **preliminar**.
- Todo corre en local: el PC, Docker con n8n y la API tienen que estar encendidos a la hora programada.
- La capa gratuita de Gemini tiene límites y picos de saturación (mitigados con reintentos y modelo de respaldo).
- Con la app de Google en modo prueba, la conexión OAuth de n8n caduca cada 7 días.

## 🗺️ Próximos pasos

- [ ] Dockerizar la API y levantarla junto a n8n con `docker-compose`
- [ ] Filtro de nota mínima en n8n y aviso por Telegram con el top de ofertas
- [ ] Más fuentes de alertas (InfoJobs, Indeed, Tecnoempleo)
- [ ] Tests automáticos con un LLM simulado
- [ ] Clave de acceso para la API
- [ ] Despliegue en la nube

---

## 👩‍💻 Autora

**Irene Recuenco Tarín** · Data Scientist | IA Generativa | Automatización
Gandia (Valencia), España
