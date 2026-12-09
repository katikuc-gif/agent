import { Plugin } from '@opencode/plugin'

export const testomatEnv = ({ baseUrl, apiKey, projectId }: any) => {
  if (!baseUrl || !apiKey || !projectId) throw new Error('Не заданы TESTOMAT_* переменные')

  return {
    createTestCase: async ({ title, type, priority, steps, preconditions, requirement_ref }: any) => {
      // Сначала нужно найти ID сьюта или создать его. Для простоты заглушим создание сьюта ID=1
      const suiteId = 1
      const url = `${baseUrl}/api/v2/projects/${projectId}/suites/${suiteId}/cases`
      const body = JSON.stringify({
        title,
        type,
        priority,
        steps: steps.join('\n'),
        preconditions: preconditions?.join('\n') || '',
        customFields: [{ fieldId: 'requirement_ref', value: requirement_ref }]
      })
      const response = await fetch(url, {
        method: 'POST',
        headers: { 'Authorization': `Bearer ${apiKey}`, 'Content-Type': 'application/json' },
        body
      })
      if (!response.ok) throw new Error(`Testomat API error ${response.status}`)
      const data = await response.json()
      return { id: data.id }
    }
  }
}