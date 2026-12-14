// Turns raw error messages (from the backend, the AI provider or the browser) into a plain
// explanation and one fix, in English or Spanish. Unknown errors get only the "run doctor" hint.
import { lang } from './i18n'

const RULES = [
  [/network error|failed to fetch|err_connection_refused|econnrefused.*5001/i,
    ['The backend is not running.', 'In the project folder run `npm run dev` (if it is running, look at its window for an error).'],
    ['El backend no está en marcha.', 'En la carpeta del proyecto ejecuta `npm run dev` (si ya está en marcha, mira su ventana por si hay un error).']],
  [/llm_api_key not configured|api key.*(missing|not set)|no api key|api_key client option must be set/i,
    ['No AI key is set.', 'Run `npm run init` and paste your key, then restart with `npm run dev`.'],
    ['No hay clave de IA.', 'Ejecuta `npm run init` y pega tu clave; luego reinicia con `npm run dev`.']],
  [/insufficient_quota|exceeded your current quota|billing|payment required|no credit|out of credit/i,
    ['The AI account has no credit left.', 'Add credit in your provider\'s billing page (OpenAI: platform.openai.com/settings/organization/billing). Rule-based runs still work for free.'],
    ['La cuenta de IA se quedó sin saldo.', 'Agrega saldo en la página de pagos de tu proveedor (OpenAI: platform.openai.com/settings/organization/billing). Las corridas con reglas siguen siendo gratis.']],
  [/incorrect api key|invalid[_ ]api[_ ]key|authenticationerror|error code: 401|unauthorized/i,
    ['The AI provider refused the key.', 'The key is wrong or was deleted: make a new one and run `npm run init` again.'],
    ['El proveedor de IA rechazó la clave.', 'La clave es incorrecta o fue borrada: crea una nueva y ejecuta `npm run init` otra vez.']],
  [/model_not_found|model.*(not found|does not exist)|no such model/i,
    ['The AI model name does not exist at your provider.', 'Set LLM_MODEL_NAME in .env to a model your provider offers (for OpenAI: gpt-4o-mini).'],
    ['Tu proveedor no tiene ese modelo de IA.', 'Pon en LLM_MODEL_NAME (archivo .env) un modelo que ofrezca tu proveedor (para OpenAI: gpt-4o-mini).']],
  [/rate limit|error code: 429|too many requests/i,
    ['The AI provider says: too many requests right now.', 'Wait a minute and try again, or use fewer runs.'],
    ['El proveedor de IA dice: demasiadas solicitudes ahora.', 'Espera un minuto y vuelve a intentar, o usa menos corridas.']],
  [/neo4j|graphstorage|bolt:\/\/|serviceunavailable|couldn't connect to/i,
    ['Neo4j (the graph database) is not running.', 'It is only needed for your own documents. Run `npm run neo4j:install` once, then restart with `npm run dev`. The sample company works without it.'],
    ['Neo4j (la base de datos del grafo) no está en marcha.', 'Solo hace falta para tus documentos. Ejecuta `npm run neo4j:install` una vez y reinicia con `npm run dev`. La empresa de ejemplo funciona sin él.']],
  [/embedding/i,
    ['The embeddings service did not answer.', 'Run `npm run doctor` to see which setting is wrong (EMBEDDING_* in .env).'],
    ['El servicio de embeddings no respondió.', 'Ejecuta `npm run doctor` para ver qué ajuste está mal (EMBEDDING_* en .env).']],
  [/apiconnectionerror|connection error|timed out|timeout|getaddrinfo|name or service not known/i,
    ['Could not reach the AI provider.', 'Check your internet connection and LLM_BASE_URL in .env (for Ollama: is it running?).'],
    ['No se pudo contactar al proveedor de IA.', 'Revisa tu conexión a internet y LLM_BASE_URL en .env (para Ollama: ¿está abierto?).']],
]

export function explain(message) {
  const text = String(message || '')
  for (const [re, en, es] of RULES) {
    if (re.test(text)) {
      const [title, fix] = lang.value === 'es' ? es : en
      return { title, fix }
    }
  }
  return null
}
