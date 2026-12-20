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
      lastError = new Error(`Jira error ${res.status}: ${await res.text()}`)
    } catch (err) {
      lastError = err as Error
    }
    if (attempt < maxRetries) {
      await new Promise(resolve => setTimeout(resolve, RETRY_DELAY_MS * attempt))
    }
  }
  throw lastError || new Error(`Jira request failed after ${maxRetries} retries`)
}

/**
 * Парсит описание: разбивает текст на массив paragraph для корректного Jira DocFmt.
 */
function buildDescription(text: string): { type: string; content: any[] }[] {
  const paragraphs = text.split(/\n\n+/).filter(p => p.trim().length > 0)
  return paragraphs.map(p => ({
    type: "paragraph",
    content: [{ type: "text", text: p.trim() }],
  }))
}

export const createIssue = tool({
  description: "Создать задачу в Jira",
  args: {
    projectKey: tool.schema.string(),
    summary: tool.schema.string(),
    description: tool.schema.string(),
    issueType: tool.schema.string().optional(),
  },
  async execute({ projectKey, summary, description, issueType }) {
    const { JIRA_BASE_URL: url, JIRA_EMAIL: email, JIRA_API_TOKEN: token } = process.env
    if (!url || !email || !token) throw new Error("Missing JIRA_* environment variables")
    const res = await fetchWithRetry(`${url}/rest/api/3/issue`, {
      method: "POST",
      headers: {
        Authorization: "Basic " + Buffer.from(`${email}:${token}`).toString("base64"),
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        fields: {
          project: { key: projectKey },
          summary,
          description: { type: "doc", version: 1, content: buildDescription(description) },
          issuetype: { name: issueType || "Task" },
        },
      }),
    })
    if (!res.ok) throw new Error(`Jira error ${res.status}`)
    const data = await res.json()
    return JSON.stringify({ id: data.id, key: data.key })
  },
})

export const searchIssues = tool({
  description: "Поиск задач в Jira по JQL-запросу",
  args: {
    jql: tool.schema.string(),
    maxResults: tool.schema.number().optional(),
  },
  async execute({ jql, maxResults = 50 }) {
    const { JIRA_BASE_URL: url, JIRA_EMAIL: email, JIRA_API_TOKEN: token } = process.env
    if (!url || !email || !token) throw new Error("Missing JIRA_* environment variables")
    const res = await fetchWithRetry(
      `${url}/rest/api/3/search?jql=${encodeURIComponent(jql)}&maxResults=${maxResults}`,
      {
        method: "GET",
        headers: {
          Authorization: "Basic " + Buffer.from(`${email}:${token}`).toString("base64"),
          "Content-Type": "application/json",
        },
      },
    )
    if (!res.ok) throw new Error(`Jira search error ${res.status}`)
    const data = await res.json()
    return JSON.stringify({ total: data.total, issues: data.issues })
  },
})
