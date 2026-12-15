// Minimal English/Spanish switch for the cybersecurity pages. t('key', {n: 3}) fills {n}.
import { ref } from 'vue'

const fromUrl = typeof location !== 'undefined' ? new URLSearchParams(location.search).get('lang') : null
const saved = (fromUrl === 'en' || fromUrl === 'es') ? fromUrl : (typeof localStorage !== 'undefined' ? localStorage.getItem('cyber.lang') : null)
export const lang = ref(saved === 'es' || saved === 'en' ? saved : (navigator.language || '').startsWith('es') ? 'es' : 'en')

export function setLang(l) {
  lang.value = l
  try { localStorage.setItem('cyber.lang', l) } catch (e) { /* private mode */ }
}

const M = {
  en: {
    brand: 'ENJAMBRE', home: 'Social simulation', back: 'All assessments', language: 'Language',
    simBanner: 'SIMULATION — every result is a model estimate on made-up dice, not a prediction. Nothing touches a real system.',
    homeTitle: 'Security assessments with an agent swarm',
    homeDesc: 'Upload documents that describe an organisation (systems, accounts, people, controls, response plan). The swarm builds a security graph, then attackers, defenders and staff play it out: attack paths, an incident drill, phishing risk by role, and a read-only code review.',
    tryDemo: 'Load the sample company', tryDemoHint: 'Ferreteria Norte SRL, a made-up hardware shop. Loads from a saved graph in a few seconds, free.',
    newTitle: 'New assessment', newName: 'Name', newQuestion: 'Question to answer', newFiles: 'Documents (PDF, MD, TXT)',
    newQuestionDefault: 'Which attack paths could reach our critical data and money?',
    newStart: 'Build the security graph', newCost: 'Uses the AI to read the documents (a few cents with gpt-4o-mini) and needs Neo4j running.',
    listTitle: 'Assessments', listEmpty: 'No assessments yet.', open: 'Open', loading: 'Loading…',
    stepUpload: 'Reading the documents', stepGraph: 'Building the security graph', stepPrepare: 'Creating the agents', done: 'Done',
    tabOverview: 'Overview', tabAttack: 'A · Attack & defense', tabDrill: 'D · Incident drill', tabPhish: 'C · Phishing', tabReview: 'B · Code review', tabAftermath: 'E · Breach aftermath', tabChat: 'Chat',
    question: 'Question', attackers: 'Attackers', defenders: 'Defenders', staff: 'Staff', gap: 'gap', notStaffed: 'nobody does this',
    graphTitle: 'Security graph', graphHint: 'Drag to move, scroll to zoom. Orange ring: crown jewel. Dashed: reachable from the internet.',
    runsLabel: 'Runs', roundsLabel: 'Rounds (4 h each)', brainLabel: 'Decisions by', brainRules: 'rules (free, repeatable)', brainLlm: 'AI (costs money)',
    startBatch: 'Run the simulation', running: 'Running', runsDone: 'runs done', costAsk: 'This will make up to {calls} AI calls, about ${usd}. Go ahead?',
    resultsTitle: 'Results', anySuccess: 'At least one attacker reached its goal', runPick: 'Look at one run', seed: 'Seed',
    reportTitle: 'Report', makeReport: 'Write the report', remakeReport: 'Write it again', reportRuns: 'Runs per what-if', aiSummary: 'AI summary (about 1 cent)',
    reportWorking: 'Writing the report: re-running the batch with each fix. About 2–3 minutes.',
    showSpanish: 'Ver en español', showEnglish: 'Show in English', translating: 'Translating…',
    timeline: 'Timeline', attackGraph: 'Attack graph', step: 'Step', play: 'Play', pause: 'Pause', all: 'All',
    legendCompromised: 'attacker has it', legendContained: 'contained', legendTarget: 'last target',
    drillTitle: 'Incident response drill', drillDesc: 'Starts in the middle of an incident and plays the written response plan against it: who is told, who is reachable, how long each step takes.',
    runDrill: 'Run the drill', drillAi: 'Let the AI read the plan (under 1 cent)',
    phishTitle: 'Phishing awareness', phishDesc: 'Which roles are most at risk from which kind of message, what training or settings would help, and training examples marked SIMULATION.',
    runPhish: 'Run the analysis', phishAi: 'AI-written training examples (under 1 cent)',
    reviewTitle: 'Code security review', reviewDesc: 'Read-only review of a folder on this computer by a rule pass, three AI reviewers and a referee. Only folders listed in CYBER_REVIEW_ROOTS (in .env) can be read.',
    reviewPath: 'Folder', reviewAi: 'Use the AI reviewers', runReview: 'Review', reviewCostAsk: 'This review will cost up to ${usd} ({files} files). Go ahead?',
    allowedRoots: 'Allowed folders', samplePath: 'Use the sample web shop',
    chatTitle: 'Ask about the results', chatWho: 'Talk to', analyst: 'Analyst (all results)', chatPlaceholder: 'Ask a question…', send: 'Send',
    chatHint: 'Answers come from the simulation results only. Attack instructions or commands are refused.',
    alerts: 'Alerts by source', raised: 'raised', seenCol: 'seen', goalCol: 'goal reached', gotIn: 'got in', avgRound: 'avg round',
    error: 'Error', none: 'none', yes: 'yes', no: 'no', close: 'Close', run: 'run',
  },
  es: {
    brand: 'ENJAMBRE', home: 'Simulación social', back: 'Todas las evaluaciones', language: 'Idioma',
    simBanner: 'SIMULACIÓN — cada resultado es una estimación de un modelo con dados inventados, no una predicción. Nada toca un sistema real.',
    homeTitle: 'Evaluaciones de seguridad con un enjambre de agentes',
    homeDesc: 'Sube documentos que describan una organización (sistemas, cuentas, personas, controles, plan de respuesta). El enjambre arma un grafo de seguridad y luego atacantes, defensores y personal lo juegan: rutas de ataque, un simulacro de incidente, riesgo de phishing por rol y una revisión de código de solo lectura.',
    tryDemo: 'Cargar la empresa de ejemplo', tryDemoHint: 'Ferreteria Norte SRL, una ferretería inventada. Se carga desde un grafo guardado en segundos, gratis.',
    newTitle: 'Nueva evaluación', newName: 'Nombre', newQuestion: 'Pregunta a responder', newFiles: 'Documentos (PDF, MD, TXT)',
    newQuestionDefault: '¿Qué rutas de ataque podrían llegar a nuestros datos críticos y al dinero?',
    newStart: 'Construir el grafo de seguridad', newCost: 'Usa la IA para leer los documentos (unos centavos con gpt-4o-mini) y necesita Neo4j en marcha.',
    listTitle: 'Evaluaciones', listEmpty: 'Aún no hay evaluaciones.', open: 'Abrir', loading: 'Cargando…',
    stepUpload: 'Leyendo los documentos', stepGraph: 'Construyendo el grafo de seguridad', stepPrepare: 'Creando los agentes', done: 'Listo',
    tabOverview: 'Resumen', tabAttack: 'A · Ataque y defensa', tabDrill: 'D · Simulacro de incidente', tabPhish: 'C · Phishing', tabReview: 'B · Revisión de código', tabAftermath: 'E · Después del ataque', tabChat: 'Chat',
    question: 'Pregunta', attackers: 'Atacantes', defenders: 'Defensores', staff: 'Personal', gap: 'brecha', notStaffed: 'nadie lo hace',
    graphTitle: 'Grafo de seguridad', graphHint: 'Arrastra para mover, rueda para acercar. Anillo naranja: activo crítico. Punteado: alcanzable desde internet.',
    runsLabel: 'Corridas', roundsLabel: 'Rondas (4 h cada una)', brainLabel: 'Decisiones por', brainRules: 'reglas (gratis, repetible)', brainLlm: 'IA (cuesta dinero)',
    startBatch: 'Ejecutar la simulación', running: 'En curso', runsDone: 'corridas hechas', costAsk: 'Esto hará hasta {calls} llamadas a la IA, unos ${usd}. ¿Continuar?',
    resultsTitle: 'Resultados', anySuccess: 'Al menos un atacante logró su objetivo', runPick: 'Ver una corrida', seed: 'Semilla',
    reportTitle: 'Informe', makeReport: 'Escribir el informe', remakeReport: 'Escribirlo de nuevo', reportRuns: 'Corridas por prueba', aiSummary: 'Resumen con IA (alrededor de 1 centavo)',
    reportWorking: 'Escribiendo el informe: se repite la simulación con cada corrección. Unos 2–3 minutos.',
    showSpanish: 'Ver en español', showEnglish: 'Show in English', translating: 'Traduciendo…',
    timeline: 'Línea de tiempo', attackGraph: 'Grafo del ataque', step: 'Paso', play: 'Reproducir', pause: 'Pausa', all: 'Todo',
    legendCompromised: 'en manos del atacante', legendContained: 'contenido', legendTarget: 'último objetivo',
    drillTitle: 'Simulacro de respuesta a incidentes', drillDesc: 'Empieza en medio de un incidente y pone a prueba el plan de respuesta escrito: a quién se avisa, quién está disponible y cuánto tarda cada paso.',
    runDrill: 'Ejecutar el simulacro', drillAi: 'Que la IA lea el plan (menos de 1 centavo)',
    phishTitle: 'Concienciación sobre phishing', phishDesc: 'Qué roles corren más riesgo con qué tipo de mensaje, qué capacitación o ajustes ayudarían, y ejemplos de entrenamiento marcados SIMULATION.',
    runPhish: 'Ejecutar el análisis', phishAi: 'Ejemplos de entrenamiento escritos por la IA (menos de 1 centavo)',
    reviewTitle: 'Revisión de seguridad del código', reviewDesc: 'Revisión de solo lectura de una carpeta de esta computadora: reglas, tres revisores con IA y un árbitro. Solo se pueden leer las carpetas listadas en CYBER_REVIEW_ROOTS (en .env).',
    reviewPath: 'Carpeta', reviewAi: 'Usar los revisores con IA', runReview: 'Revisar', reviewCostAsk: 'Esta revisión costará hasta ${usd} ({files} archivos). ¿Continuar?',
    allowedRoots: 'Carpetas permitidas', samplePath: 'Usar la tienda web de ejemplo',
    chatTitle: 'Pregunta sobre los resultados', chatWho: 'Hablar con', analyst: 'Analista (todos los resultados)', chatPlaceholder: 'Escribe una pregunta…', send: 'Enviar',
    chatHint: 'Las respuestas salen solo de los resultados de la simulación. Se rechazan instrucciones de ataque o comandos.',
    alerts: 'Alertas por fuente', raised: 'generadas', seenCol: 'vistas', goalCol: 'objetivo logrado', gotIn: 'logró entrar', avgRound: 'ronda media',
    error: 'Error', none: 'ninguno', yes: 'sí', no: 'no', close: 'Cerrar', run: 'corrida',
  },
}

export function t(key, vars) {
  let s = (M[lang.value] && M[lang.value][key]) || M.en[key] || key
  if (vars) for (const [k, v] of Object.entries(vars)) s = s.replaceAll('{' + k + '}', v)
  return s
}
