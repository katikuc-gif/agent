import { Plugin } from '@opencode/plugin'

export const jiraEnv = ({ baseUrl, email, token }: any) => {
  if (!baseUrl || !email || !token) throw new Error('Не заданы JIRA_BASE_URL, JIRA_EMAIL или JIRA_API_TOKEN')

  const authHeader = 'Basic ' + Buffer.from(`${email}:${token}`).toString('base64')

  return {
    createIssue: async ({ projectKey, summary, description, issueType }: any) => {
      const url = `${baseUrl}/rest/api/3/issue`
      const body = JSON.stringify({
        fields: {
          project: { key: projectKey },
          summary,
          description,
          issuetype: { name: issueType || 'Task' }
        }
      })
      const response = await fetch(url, {
        method: 'POST',
        headers: { 'Authorization': authHeader, 'Content-Type': 'application/json' },
        body
      })
      if (!response.ok) throw new Error(`Jira API error ${response.status}`)
      const data = await response.json()
      return { id: data.id, key: data.key }
    }
  }
}