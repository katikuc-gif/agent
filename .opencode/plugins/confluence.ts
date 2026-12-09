import { Plugin } from '@opencode/plugin'

export const confluenceEnv = ({ baseUrl, email, token }: any) => {
  if (!baseUrl || !email || !token) throw new Error('Не заданы CONFLUENCE_URL, CONFLUENCE_EMAIL или CONFLUENCE_API_TOKEN')

  const authHeader = 'Basic ' + Buffer.from(`${email}:${token}`).toString('base64')

  return {
    getRequirementsPage: async ({ pageId }: any) => {
      const url = `${baseUrl}/rest/api/content/${pageId}?expand=body.storage,version`
      const response = await fetch(url, { headers: { 'Authorization': authHeader } })
      if (!response.ok) throw new Error(`Confluence API error ${response.status}`)
      const data = await response.json()
      return data.body?.storage?.value || ''
    }
  }
}