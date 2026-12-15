<div align="center">

<img src="./docs/brand/enjambre-logo.png" alt="Enjambre" width="520"/>

**Un enjambre de agentes de IA para ejercicios de ciberseguridad de mesa.**

[English](./README.md) · [Español](./README.es.md)

[![Licencia: AGPL-3.0](https://img.shields.io/badge/Licencia-AGPL--3.0-blue?style=flat-square)](./LICENSE)

</div>

> **Solo simulación.** Enjambre juega un ejercicio de mesa sobre una organización, a partir de los documentos que
> usted le da. Atacantes, defensores y personal son agentes de IA; los resultados son estimaciones de un modelo
> con dados inventados, no predicciones ni prueba de seguridad. Nada toca un sistema real: no se escanea, no se
> explota nada y no se envía ningún mensaje.

## Qué hace

Usted describe una organización en unos pocos documentos: sus sistemas, cuentas, personas, medidas de seguridad
y plan de respuesta a incidentes. Enjambre los convierte en un **grafo de seguridad**, crea un enjambre de
agentes (atacantes, defensores, personal y un árbitro) y los hace jugar, muchas veces, con dados de semilla fija.
Luego le dice, con números, qué es probable que salga mal y qué corregir primero.

Tiene cinco modos:

| Modo | Qué responde |
|---|---|
| **A · Ataque y defensa** | Qué caminos de ataque llegan a los datos y al dinero críticos, con qué frecuencia, y qué corrección corta más ataques (cada corrección se prueba con una tanda hipotética). |
| **D · Simulacro de incidente** | Empieza en medio de un incidente y pone a prueba el plan de respuesta escrito: a quién se llama, quién está disponible, cuánto tarda cada paso y dónde falla el plan. |
| **C · Phishing** | Qué puestos tienen más riesgo de caer en phishing, qué daño provoca un clic y cuánto ayudaría la capacitación. Los ejemplos de entrenamiento llevan la marca SIMULACIÓN y no tienen enlaces. |
| **E · Después del ataque** | Qué pasa en redes cuando el incidente se hace público. Clientes, empleados, una periodista, un regulador, la competencia, un investigador, una página del barrio y el atacante reaccionan en una red social inventada durante dos días, una vez por cada forma de responder de la empresa (silencio, aviso temprano y honesto, negarlo, aviso tardío). Muestra cuántos clientes se van, cómo cambia la confianza y qué rumores circulan, y propone un primer comunicado para adaptar. |
| **B · Revisión de código** | Revisión de seguridad de solo lectura de una carpeta de código local, con una pasada de reglas, tres revisores de IA y un árbitro. Los secretos se enmascaran, los archivos de secretos nunca se abren y no se ejecuta nada. |

Cada modo tiene un informe en lenguaje sencillo, y puede **conversar** con el analista o entrevistar a cualquier
agente ("¿Por qué fuiste tras el contador?"). La página web y los informes están en **inglés y español**.

Cada veredicto viene con los conteos que lo respaldan. Por ejemplo, del
[informe de muestra](./examples/ferreteria-norte/sample-report.md): *"al menos un atacante tuvo éxito en 46 de 50
corridas (92 %)"*. La IA puede escribir resúmenes, pero un resumen solo se conserva si cada número que contiene
está en los resultados calculados.

## Capturas de pantalla

| | |
|---|---|
| ![Página de inicio](./docs/screenshots/01-home.png) | ![Agentes y grafo de seguridad](./docs/screenshots/02-overview.png) |
| Inicio: pruebe la empresa de muestra o empiece con sus documentos | Los agentes y el grafo de seguridad |
| ![Resultados de ataque](./docs/screenshots/03-attack-results.png) | ![Visor de corridas](./docs/screenshots/04-run-viewer.png) |
| A · resultados de muchas corridas | A · una corrida paso a paso: la línea de tiempo y lo que tiene el atacante |
| ![Simulacro](./docs/screenshots/05-drill.png) | ![Phishing](./docs/screenshots/06-phishing.png) |
| D · simulacro de incidente | C · phishing |
| ![Revisión de código](./docs/screenshots/07-code-review.png) | ![Español](./docs/screenshots/08-drill-spanish.png) |
| B · revisión de código de la tienda web de muestra | La misma página en español |
| ![Después del ataque](./docs/screenshots/09-aftermath.png) | ![Muro simulado](./docs/screenshots/10-aftermath-feed.png) |
| E · después del ataque: cuatro respuestas comparadas | E · el muro simulado y un primer comunicado |

## Pruébelo con la empresa de muestra

[Ferreteria Norte SRL](./examples/ferreteria-norte/) es una ferretería **inventada** con 14 empleados y
debilidades puestas a propósito. En la página de inicio, **Cargar la empresa de ejemplo** la prepara en unos
segundos desde un grafo guardado, sin costo de IA. En esa carpeta hay salidas de muestra de cada modo
(en inglés): [ataque y defensa](./examples/ferreteria-norte/sample-report.md),
[simulacro](./examples/ferreteria-norte/sample-drill.md),
[phishing](./examples/ferreteria-norte/sample-phishing.md),
[revisión de código](./examples/ferreteria-norte/sample-review.md),
[después del ataque](./examples/ferreteria-norte/sample-aftermath.md).

La carpeta también tiene una pequeña tienda web vulnerable a propósito
([sample-webshop](./examples/ferreteria-norte/sample-webshop/)) con la
[clave de respuestas](./examples/ferreteria-norte/sample-webshop-PLANTED.md) de sus 9 problemas plantados. En
nuestras pruebas la revisión encontró los 9; los revisores de IA solos encontraron cerca de la mitad, y la
pasada de reglas los 9. **No publique la tienda web de muestra en internet.**

## Instalación

Solo necesita **Node.js 18+** y **una clave de API** de un proveedor de IA (probamos con OpenAI
`gpt-4o-mini`; sirve cualquier servicio compatible con OpenAI). Ningún otro registro, sin Docker, sin
instalar Java a mano. Python se instala solo. Probado en Windows 11; los scripts también funcionan en
macOS y Linux.

```bash
git clone https://github.com/megasystema/enjambre-cyber.git
cd enjambre-cyber
npm run setup:all     # instala todo (también uv y Python si faltan); se puede repetir sin problema
npm run init          # pregunta su proveedor y su clave (no se ve al escribir) y crea .env
npm run dev           # luego abre http://localhost:3000   (detener: Ctrl+C o npm run stop)
```

Pulse **Cargar la empresa de ejemplo**: funciona enseguida, sin Neo4j.

**¿Algo falla?** Ejecute `npm run doctor`. Revisa Node, Python, los paquetes, su clave (gratis: solo le pide
a su proveedor la lista de modelos), el nombre del modelo, Neo4j y los puertos, y da una solución para cada
problema, en español o inglés. La página de inicio muestra la misma revisión. Nunca muestra su clave, así que
puede pegar su salida en un issue.

### Neo4j (solo para sus propios documentos)

La empresa de ejemplo y los cinco modos funcionan sin Neo4j. Para crear un grafo con **sus documentos**:

```bash
npm run neo4j:install   # descarga Neo4j Community + Java 21 en tools/ (unos 360 MB) y lo configura
npm run dev             # ahora también inicia Neo4j
```

No se instala nada en el sistema ni hacen falta permisos de administrador. ¿Prefiere Docker?
`docker compose up --build` inicia la app y Neo4j juntos (ponga su clave en `.env` antes).

### Configuración (`.env`)

`npm run init` lo crea por usted. A mano, copie `.env.example` a `.env`:

```ini
LLM_API_KEY=su-clave            # la única clave que necesita; nunca subas este archivo
LLM_BASE_URL=https://api.openai.com/v1
LLM_MODEL_NAME=gpt-4o-mini

EMBEDDING_PROVIDER=openai       # usa la misma clave
EMBEDDING_MODEL=text-embedding-3-small
EMBEDDING_BASE_URL=https://api.openai.com/v1
EMBEDDING_DIMENSIONS=768

NEO4J_URI=bolt://localhost:7687
NEO4J_USER=neo4j
NEO4J_PASSWORD=mirofish

# Revisión de código: carpetas que puede leer, separadas por ";" (por defecto: solo la carpeta examples)
# CYBER_REVIEW_ROOTS=D:\code\mi-app
```

Otros proveedores que funcionan: DeepSeek (`https://api.deepseek.com/v1`, `deepseek-chat`), OpenRouter, Groq,
Together, LM Studio y Ollama en su propia computadora (gratis, necesita buena GPU; los modos de ciberseguridad
solo se probaron con OpenAI). `.env.example` lista todos los ajustes.

| Problema | Qué ves | Solución |
|---|---|---|
| Sin clave, o el texto de ejemplo | inicio: "Clave de IA" en rojo | `npm run init` |
| Clave rechazada | "El proveedor de IA rechazó la clave" | cree otra clave, `npm run init` |
| Sin saldo | "La cuenta de IA se quedó sin saldo" | agregue saldo; las corridas con reglas siguen gratis |
| Modelo incorrecto | "Tu proveedor no tiene ese modelo de IA" | cambie `LLM_MODEL_NAME` |
| Neo4j apagado | solo un aviso | `npm run neo4j:install` y luego `npm run dev` |
| Backend apagado | "El backend no está en marcha" | `npm run dev` |

### Costos

Con `gpt-4o-mini` todo es barato, pero no gratis:

| Acción | Costo típico |
|---|---|
| Cargar la empresa de muestra; tandas de ataque y defensa con agentes por reglas | gratis |
| Construir el grafo con sus propios documentos | unos centavos |
| Informe de ataque y defensa con resumen de IA; simulacro; phishing | cerca de 1 centavo cada uno |
| Revisión de código con los revisores de IA | unos centavos en un proyecto pequeño; por encima de USD 0,05 la página pregunta antes |
| Tandas donde la IA decide cada jugada | se muestra antes; la página pregunta antes |
| Versión en español de un informe | cerca de 1 centavo, y luego queda guardada |
| Después del ataque con agentes por reglas | gratis |
| Después del ataque con la IA escribiendo cada publicación (40 agentes, 4 respuestas) | unos 5-15 centavos; la página muestra el cálculo y pregunta antes |

## Línea de comandos

Todo lo de la página web también se puede hacer desde la línea de comandos mientras la aplicación está abierta:

```bash
python scripts/cyber/pipeline.py --help
python scripts/cyber/pipeline.py review examples/ferreteria-norte/sample-webshop --out review.md
```

## Reglas de seguridad

Vienen incorporadas, y no se aceptarán cambios que las quiten:

1. **Solo simulación.** No se escanea, ataca, envía ni ejecuta nada contra un sistema real.
2. **Solo a nivel de técnica.** Los ataques se describen como técnicas de [MITRE ATT&CK](https://attack.mitre.org/)
   ("rociado de contraseñas contra la tienda web"), nunca como código de explotación o comandos que funcionen.
3. **Los ejemplos de phishing son para capacitación.** Llevan la marca SIMULACIÓN, usan nombres inventados y
   dominios `.invalid`, y no tienen enlaces.
4. **La revisión de código es de solo lectura.** Solo lee las carpetas que usted permite, nunca abre archivos de
   secretos como `.env`, enmascara los valores secretos y no ejecuta nada.
5. **Los números se verifican.** Una frase de un informe escrita por la IA solo se conserva si sus números vienen
   de la simulación.

Use Enjambre solo con organizaciones y código de los que usted es responsable o que tiene permiso de evaluar.
¿Encontró un problema de seguridad en Enjambre? Vea [SECURITY.md](./SECURITY.md). ¿Quiere ayudar? Vea
[CONTRIBUTING.md](./CONTRIBUTING.md).

## Límites

- Los resultados dependen de los documentos. Si una debilidad no está escrita, el enjambre no la puede encontrar.
- Los dados y las decisiones de los agentes son modelos, no mediciones de atacantes reales.
- Los revisores y resúmenes de IA pueden equivocarse; los informes dicen qué hallazgos vienen de las reglas y
  cuáles de la IA, y cuántos coincidieron.
- Los informes en español son traducciones de IA; una sección cuyos números cambiaron al traducir se deja en inglés.
- El modo original de simulación social de MiroFish sigue incluido en `/social`, solo en inglés.

## Créditos y licencia

Enjambre es un fork de [MiroFish-Offline](https://github.com/nikmcfly/MiroFish-Offline) de nikmcfly, que a su vez
es un fork de [MiroFish](https://github.com/666ghj/MiroFish) de 666ghj (con apoyo de Shanda Group). El modo
original de simulación social usa [OASIS](https://github.com/camel-ai/oasis) de CAMEL-AI. Ninguno de ellos
respalda a Enjambre. Vea [NOTICE.md](./NOTICE.md) y, para los cambios, [CHANGES.md](./CHANGES.md).

Licencia [GNU AGPL-3.0](./LICENSE), igual que los proyectos de los que viene. Si ofrece una versión modificada
como servicio a otras personas, debe ofrecerles su código fuente.
