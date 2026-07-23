/**
 * Canonical integration IDs exposed in the UI.
 * Knowledge slugs must stay aligned with backend `ALLOWED_KNOWLEDGE_INTEGRATION_SLUGS`
 * (see backend/app/integration_scope.py).
 *
 * Jira ticket creation uses server-side `jira-main` / Confluence credentials; there is no
 * separate user Jira connect flow in the API yet.
 */

export const KNOWLEDGE_INTEGRATION_SLUGS = ['confluence', 'notion', 'sharepoint'] as const;
export type KnowledgeIntegrationSlug = (typeof KNOWLEDGE_INTEGRATION_SLUGS)[number];

export const KNOWLEDGE_INTEGRATIONS: { id: KnowledgeIntegrationSlug; label: string }[] = [
  { id: 'confluence', label: 'Confluence' },
  { id: 'notion', label: 'Notion' },
  { id: 'sharepoint', label: 'SharePoint' },
];

export const LLM_API_KEY_PROVIDER_IDS = ['openai', 'anthropic', 'gemini'] as const;
export type LlmApiKeyProviderId = (typeof LLM_API_KEY_PROVIDER_IDS)[number];

export const LLM_API_KEY_PROVIDERS: {
  id: LlmApiKeyProviderId;
  label: string;
  description: string;
  placeholder: string;
}[] = [
  {
    id: 'openai',
    label: 'OpenAI',
    description: 'Used when OpenAI is the selected LLM provider.',
    placeholder: 'sk-...',
  },
  {
    id: 'anthropic',
    label: 'Anthropic',
    description: 'Used when Claude is the selected LLM provider.',
    placeholder: 'sk-ant-...',
  },
  {
    id: 'gemini',
    label: 'Google Gemini',
    description: 'Used when Gemini is the selected LLM provider.',
    placeholder: 'API key from Google AI Studio',
  },
];
