import { tool } from "@opencode-ai/plugin"

const MAX_RETRIES = 3
const RETRY_DELAY_MS = 2000

async function fetchWithRetry(url: string, options: RequestInit, maxRetries: number = MAX_RETRIES): Promise<Response> {
  let lastError: Error | null = null
  for (let attempt = 1; attempt <= maxRetries; attempt++) {
    try {
      const res = await fetch(url, options)
      if (res.ok || res.status >= 400 && res.status < 500) {
        return res
      }
      lastError = new Error(`Testomat API error ${res.status}: ${await res.text()}`)
    } catch (err) {
      lastError = err as Error
    }
    if (attempt < maxRetries) {
      await new Promise(resolve => setTimeout(resolve, RETRY_DELAY_MS * attempt))
    }
  }
  throw lastError || new Error(`Testomat request failed after ${maxRetries} retries`)
}

export const createTestCase = tool({
  description: "Создать тест-кейс в Testomat.io",
  args: {
    projectId: tool.schema.string().optional(),
    suiteId: tool.schema.string().optional(),
    title: tool.schema.string(),
    type: tool.schema.string(),
    priority: tool.schema.string(),
    steps: tool.schema.array(tool.schema.string()),
    preconditions: tool.schema.array(tool.schema.string()).optional(),
    requirement_ref: tool.schema.string(),
  },
  async execute({ projectId, suiteId, title, type, priority, steps, preconditions, requirement_ref }) {
    const { TESTOMAT_BASE_URL: baseUrl, TESTOMAT_API_KEY: apiKey, TESTOMAT_PROJECT_ID: envProjectId, TESTOMAT_SUITE_ID: envSuiteId } = process.env
    const pid = projectId || envProjectId
    const sid = suiteId || envSuiteId || "1"
    if (!baseUrl || !apiKey || !pid) throw new Error("Missing TESTOMAT_* environment variables")
    const res = await fetchWithRetry(`${baseUrl}/api/v2/projects/${pid}/suites/${sid}/cases`, {
      method: "POST",
      headers: { Authorization: `Bearer ${apiKey}`, "Content-Type": "application/json" },
      body: JSON.stringify({
        title,
        type,
        priority,
        steps: steps.join("\n"),
        preconditions: preconditions?.join("\n") || "",
        customFields: [{ fieldId: "requirement_ref", value: requirement_ref }],
      }),
    })
    if (!res.ok) throw new Error(`Testomat API error ${res.status}`)
    const data = await res.json()
    return JSON.stringify({ id: data.id })
  },
})

export const searchCases = tool({
  description: "Поиск тест-кейсов в Testomat.io по фильтру",
  args: {
    projectId: tool.schema.string().optional(),
    filter: tool.schema.string(),
  },
  async execute({ projectId, filter }) {
    const { TESTOMAT_BASE_URL: baseUrl, TESTOMAT_API_KEY: apiKey, TESTOMAT_PROJECT_ID: envProjectId } = process.env
    const pid = projectId || envProjectId
    if (!baseUrl || !apiKey || !pid) throw new Error("Missing TESTOMAT_* environment variables")
    const res = await fetchWithRetry(
      `${baseUrl}/api/v2/projects/${pid}/cases?filter=${encodeURIComponent(filter)}`,
      {
        method: "GET",
        headers: { Authorization: `Bearer ${apiKey}`, "Content-Type": "application/json" },
      },
    )
    if (!res.ok) throw new Error(`Testomat search error ${res.status}`)
    const data = await res.json()
    return JSON.stringify({ cases: data })
  },
})
