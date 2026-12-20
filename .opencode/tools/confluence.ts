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
      lastError = new Error(`Confluence error ${res.status}: ${await res.text()}`)
    } catch (err) {
      lastError = err as Error
    }
    if (attempt < maxRetries) {
      await new Promise(resolve => setTimeout(resolve, RETRY_DELAY_MS * attempt))
    }
  }
  throw lastError || new Error(`Confluence request failed after ${maxRetries} retries`)
}

export const getRequirementsPage = tool({
  description: "Получить страницу Confluence по pageId",
  args: { pageId: tool.schema.string() },
  async execute({ pageId }) {
    const { CONFLUENCE_URL: url, CONFLUENCE_EMAIL: email, CONFLUENCE_API_TOKEN: token } = process.env
    if (!url || !email || !token) throw new Error("Missing CONFLUENCE_* environment variables")
    const res = await fetchWithRetry(`${url}/rest/api/content/${pageId}?expand=body.storage,version`, {
      headers: { Authorization: "Basic " + Buffer.from(`${email}:${token}`).toString("base64") },
    })
    const data = await res.json()
    return data.body?.storage?.value || ""
  },
})
