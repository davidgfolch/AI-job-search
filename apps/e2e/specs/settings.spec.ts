import { test, expect } from './coverage.fixtures';
import { BASE_URL, setupPageLogging } from './viewer.helpers';
import { setupSettingsMocks } from './settings.helpers';

test.use({
    bypassCSP: true,
});

const ENV_BULK_POST = (req: { method(): string; url(): string }) => req.method() === 'POST' && /\/api\/settings\/env-bulk/.test(req.url());
const ENV_SINGLE_POST = (req: { method(): string; url(): string }) => req.method() === 'POST' && /\/api\/settings\/env(\?|$)/.test(req.url());
const SCRAPPER_STATE_POST = (req: { method(): string; url(): string }) => req.method() === 'POST' && /\/api\/settings\/scrapper-state/.test(req.url());

test.describe('Settings E2E', () => {
    test.beforeEach(async ({ page }) => {
        setupPageLogging(page);
        await setupSettingsMocks(page);
    });

    test('should render env groups and scrapper state', async ({ page }) => {
        await page.goto(`${BASE_URL}/settings`);
        await expect(page.locator('#env-SCRAPPER_JOBS_SEARCH')).toBeVisible();
        await expect(page.locator('#env-SCRAPPER_JOBS_SEARCH')).toHaveValue('react, python');
        await expect(page.locator('.env-group').filter({ hasText: 'Scrapper' })).toBeVisible();
        await expect(page.locator('.scrapper-editor')).toContainText('linkedin');
    });

    test('should update env settings', async ({ page }) => {
        await page.goto(`${BASE_URL}/settings`);
        await page.locator('#env-SCRAPPER_JOBS_SEARCH').fill('react, python, go');
        const postRequest = page.waitForRequest(ENV_BULK_POST);
        await page.locator('.env-section-header .env-save-btn').click();
        const request = await postRequest;
        expect(request.postDataJSON().updates.SCRAPPER_JOBS_SEARCH).toBe('react, python, go');
        await expect(page.locator('.message')).toContainText('Settings saved successfully');
    });

    test('should switch each LLM provider independently', async ({ page }) => {
        await page.goto(`${BASE_URL}/settings`);
        await expect(page.locator('#llm-provider-AI_ENRICH_LLM_BACKEND')).toHaveValue('ollama');
        await expect(page.locator('#llm-provider-AI_ENRICHSKILL_BACKEND')).toHaveValue('ollama');
        await expect(page.locator('#llm-provider-AI_FORM_PROVIDER')).toHaveValue('local');
        for (const provider of ['openrouter', 'gemini', 'groq', 'cerebras', 'hf-inference']) {
            await expect(page.locator(`#llm-provider-AI_ENRICH_LLM_BACKEND option[value="${provider}"]`)).toHaveCount(1);
            await expect(page.locator(`#llm-provider-AI_ENRICHSKILL_BACKEND option[value="${provider}"]`)).toHaveCount(1);
            await expect(page.locator(`#llm-provider-AI_FORM_PROVIDER option[value="${provider}"]`)).toHaveCount(1);
        }

        const firstPost = page.waitForRequest(ENV_SINGLE_POST);
        await page.locator('#llm-provider-AI_ENRICH_LLM_BACKEND').selectOption('openrouter');
        expect((await firstPost).postDataJSON()).toEqual({ key: 'AI_ENRICH_LLM_BACKEND', value: 'openrouter' });
        await expect(page.locator('#llm-provider-AI_ENRICHSKILL_BACKEND')).toHaveValue('ollama');

        const secondPost = page.waitForRequest(ENV_SINGLE_POST);
        await page.locator('#llm-provider-AI_ENRICHSKILL_BACKEND').selectOption('huggingface');
        expect((await secondPost).postDataJSON()).toEqual({ key: 'AI_ENRICHSKILL_BACKEND', value: 'huggingface' });
        await expect(page.locator('#llm-provider-AI_ENRICH_LLM_BACKEND')).toHaveValue('openrouter');

        const thirdPost = page.waitForRequest(ENV_SINGLE_POST);
        await page.locator('#llm-provider-AI_FORM_PROVIDER').selectOption('openai');
        expect((await thirdPost).postDataJSON()).toEqual({ key: 'AI_FORM_PROVIDER', value: 'openai' });
        await expect(page.locator('#llm-provider-AI_ENRICH_LLM_BACKEND')).toHaveValue('openrouter');
        await expect(page.locator('#llm-provider-AI_ENRICHSKILL_BACKEND')).toHaveValue('huggingface');
        await expect(page.locator('.message')).toContainText('AI_FORM_PROVIDER switched to openai');
    });

    test('should show model selectors per module and API keys in one block', async ({ page }) => {
        await page.goto(`${BASE_URL}/settings`);
        await expect(page.locator('#llm-model-AI_ENRICH_LLM_BACKEND')).toHaveValue('ollama/qwen2.5:3b');
        await expect(page.locator('#llm-model-AI_FORM_PROVIDER')).toHaveValue('Qwen/Qwen2.5-1.5B-Instruct');
        await expect(page.locator('.llm-provider-group:has(#llm-provider-AI_FORM_PROVIDER)')).toContainText('AI_FORM_HF_MODEL');
        for (const key of ['COMMONLIB_OPENROUTER_API_KEY', 'COMMONLIB_GEMINI_API_KEY', 'COMMONLIB_GROQ_API_KEY', 'COMMONLIB_CEREBRAS_API_KEY', 'COMMONLIB_HF_TOKEN', 'COMMONLIB_OPENAI_API_KEY']) {
            await expect(page.locator(`.llm-providers-section #env-${key}`)).toHaveCount(1);
            await expect(page.locator(`.env-variables-section #env-${key}`)).toHaveCount(0);
        }
        await expect(page.locator('.llm-provider-group:has(#llm-provider-AI_FORM_PROVIDER) #env-COMMONLIB_OPENAI_API_KEY')).toHaveCount(0);
        await expect(page.locator('.llm-provider-group:has(#llm-provider-AI_ENRICH_LLM_BACKEND) #env-COMMONLIB_GEMINI_API_KEY')).toHaveCount(0);
        await expect(page.locator('.llm-providers-section a[href="https://aistudio.google.com/apikey"]')).toBeVisible();
    });

    test('should list live models free first, filter them and force a refresh', async ({ page }) => {
        await page.route(/.*\/api\/settings\/provider-models.*/, async (route) => {
            await route.fulfill({ contentType: 'application/json', json: {
                provider: 'gemini', source: 'live', cached: false, fetched_at: 1,
                models: [
                    { id: 'paid/model', label: 'paid/model', free: false },
                    { id: 'gemini-2.5-flash-lite', label: 'gemini-2.5-flash-lite', free: true },
                ],
            } });
        });
        await page.goto(`${BASE_URL}/settings`);
        await page.locator('#llm-provider-AI_ENRICH_LLM_BACKEND').selectOption('gemini');
        await expect(page.locator('#llm-model-AI_ENRICH_LLM_BACKEND optgroup[label="Free models"] option')).toHaveCount(1);
        await page.locator('.llm-provider-group:has(#llm-provider-AI_ENRICH_LLM_BACKEND) input[placeholder="Search models…"]').fill('paid');
        await expect(page.locator('#llm-model-AI_ENRICH_LLM_BACKEND option')).toHaveCount(1);
        const refresh = page.waitForRequest(req => /\/api\/settings\/provider-models.*refresh=true/.test(req.url()));
        await page.locator('.llm-provider-group:has(#llm-provider-AI_ENRICH_LLM_BACKEND) .llm-refresh-btn').click();
        await refresh;
    });

    test('should save the OpenAI API key from the provider section', async ({ page }) => {
        await page.goto(`${BASE_URL}/settings`);
        await page.locator('#env-COMMONLIB_OPENAI_API_KEY').fill('sk-new-key');
        const postRequest = page.waitForRequest(ENV_BULK_POST);
        await page.locator('.env-section-footer .env-save-btn').click();
        expect((await postRequest).postDataJSON().updates.COMMONLIB_OPENAI_API_KEY).toBe('sk-new-key');
    });

    test('should save scrapper state', async ({ page }) => {
        await page.goto(`${BASE_URL}/settings`);
        await page.locator('.scrapper-editor textarea').fill('{"running": false}');
        const postRequest = page.waitForRequest(SCRAPPER_STATE_POST);
        await page.locator('.scrapper-save-btn').click();
        const request = await postRequest;
        expect(request.postDataJSON().state.running).toBe(false);
        await expect(page.locator('.message')).toContainText('Scrapper state saved successfully');
    });

    test('should show error for invalid scrapper json', async ({ page }) => {
        await page.goto(`${BASE_URL}/settings`);
        await page.locator('.scrapper-editor textarea').fill('{invalid json');
        await page.locator('.scrapper-save-btn').click();
        await expect(page.locator('.message')).toContainText('Invalid JSON format for scrapper state');
    });

    test('should refresh scrapper state', async ({ page }) => {
        await page.goto(`${BASE_URL}/settings`);
        await page.locator('.scrapper-refresh-btn').click();
        await expect(page.locator('.message')).toContainText('Scrapper state refreshed');
    });

    test('should list discovered Ollama servers and auto-assign different ones per module', async ({ page }) => {
        const servers = [
            { url: 'http://192.168.1.20:11434', ip: '192.168.1.20', isLan: true },
            { url: 'http://127.0.0.1:11434', ip: '127.0.0.1', isLan: false },
        ];
        const module = (name: string, envKey: string, suggested: string) => ({
            module: name, label: name, envKey, configured: '', auto: true, candidates: [] as string[], resolvedUrl: suggested,
            serverIp: null, isLan: true, reachable: true, discoveryEnabled: true, lastKnownUrl: null,
            options: ['auto', 'lan-auto', servers[0].url, servers[1].url], resolvedModel: 'ollama/qwen2.5:3b', suggested, available: servers,
        });
        await page.route(/.*\/api\/settings\/ollama-discovery.*/, async route => {
            await route.fulfill({ contentType: 'application/json', json: { modules: [
                module('aienrich', 'AI_ENRICH_OLLAMA_BASE_URL', servers[0].url),
                module('aienrichskill', 'AI_ENRICHSKILL_OLLAMA_BASE_URL', servers[1].url),
            ] } });
        });
        await page.goto(`${BASE_URL}/settings`);
        const enrich = page.locator('#discovery-AI_ENRICH_OLLAMA_BASE_URL');
        const skill = page.locator('#discovery-AI_ENRICHSKILL_OLLAMA_BASE_URL');
        await expect(enrich).toHaveValue(servers[0].url);
        await expect(skill).toHaveValue(servers[1].url);
        for (const server of servers) await expect(enrich.locator(`option[value="${server.url}"]`)).toHaveCount(1);

        const post = page.waitForRequest(ENV_SINGLE_POST);
        await enrich.selectOption(servers[1].url);
        expect((await post).postDataJSON()).toEqual({ key: 'AI_ENRICH_OLLAMA_BASE_URL', value: servers[1].url });
    });
});
