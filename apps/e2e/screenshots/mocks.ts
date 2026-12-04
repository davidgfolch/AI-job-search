import type { Page } from '@playwright/test';

/**
 * API mocks used only by the README screenshot generator.
 *
 * They keep the captures deterministic, backend-free and free of real job/personal data.
 * `installBaseMocks` is installed first; Playwright matches routes newest-first, so a
 * screen-specific mock registered afterwards overrides the generic one.
 */

const notFound = { status: 404, contentType: 'application/json', json: {} };

export async function installBaseMocks(page: Page): Promise<void> {
    await page.route(/^https?:\/\/[^/]+\/api\//, route => route.fulfill(notFound));
    await page.route(/^https?:\/\/[^/]+\/api\/system\/timezone.*/, route => route.fulfill({ json: { offset_minutes: 0 } }));
    await page.route(/^https?:\/\/[^/]+\/api\/ddl\/schema\/enum-values.*/, route => route.fulfill({ json: ['REMOTE', 'HYBRID', 'ON_SITE'] }));
    await page.route(/^https?:\/\/[^/]+\/api\/settings\/env.*/, route => route.fulfill({ json: {} }));
    await page.route(/^https?:\/\/[^/]+\/api\/settings\/provider-models.*/, route => {
        const provider = new URL(route.request().url()).searchParams.get('provider') ?? '';
        return route.fulfill({ json: { provider, models: [], source: 'fallback', cached: false, fetched_at: null } });
    });
    await page.route(/^https?:\/\/[^/]+\/api\/settings\/scrapper-state.*/, route => route.fulfill({ json: { running: true, platform: 'linkedin' } }));
    await page.route(/^https?:\/\/[^/]+\/api\/settings\/ollama-discovery.*/, route => route.fulfill({ json: { modules: [] } }));
    await page.route(/^https?:\/\/[^/]+\/api\/settings\/mysql-discovery.*/, route => route.fulfill({
        json: { envKey: 'COMMONLIB_MYSQL_HOST', configured: 'auto', auto: true, candidates: [], resolvedHost: 'mysql_db', reachable: true, options: ['auto'], persisted: false, persistedValue: null },
    }));
    await page.route(/^https?:\/\/[^/]+\/api\/skills.*/, route => route.fulfill({ json: [] }));
    await page.route(/^https?:\/\/[^/]+\/api\/filter-configurations.*/, route => route.fulfill({ json: [] }));
    await page.route(/^https?:\/\/[^/]+\/api\/company-synonyms.*/, route => route.fulfill({ json: [] }));
    await page.route(/^https?:\/\/[^/]+\/api\/jobs\/watcher-stats.*/, route => route.fulfill({ json: {} }));
    await page.route(/^https?:\/\/[^/]+\/api\/jobs\/applied-by-company.*/, route => route.fulfill({ json: [] }));
    await page.route(/^https?:\/\/[^/]+\/api\/jobs\/history.*/, route => route.fulfill({ json: [] }));
    await page.route(/^https?:\/\/[^/]+\/api\/jobs\/\d+\/history.*/, route => route.fulfill({ json: [] }));
    /* Statistics endpoints not overridden per-screen below. */
    await page.route(/^https?:\/\/[^/]+\/api\/statistics\//, route => route.fulfill({ json: [] }));
}

const DEMO_JOBS = [
    { id: 1, title: 'Senior Frontend Engineer', company: 'Northwind Labs', salary: '72k - 84k', location: 'Remote (EU)', modality: ['REMOTE'], web_page: 'LinkedIn', created: '2026-12-03T09:15:00', cv_match_percentage: 94, applied: true, like: true, ai_enriched: true },
    { id: 2, title: 'Backend Engineer (Python)', company: 'Data Forge', salary: '65k - 75k', location: 'Madrid, Spain', modality: ['HYBRID'], web_page: 'Infojobs', created: '2026-12-02T18:40:00', cv_match_percentage: 88, flagged: true, ai_enriched: true },
    { id: 3, title: 'Platform Engineer', company: 'Cloudline', salary: '80k', location: 'Barcelona, Spain', modality: ['ON_SITE'], web_page: 'Glassdoor', created: '2026-12-02T11:05:00', cv_match_percentage: 76, ai_enriched: true },
    { id: 4, title: 'Full Stack Developer', company: 'Acme Software', salary: '55k - 62k', location: 'Remote (Worldwide)', modality: ['REMOTE', 'HYBRID'], web_page: 'Indeed', created: '2026-12-01T16:20:00', cv_match_percentage: 91, seen: true, ai_enriched: true },
    { id: 5, title: 'Data Engineer', company: 'Metric Works', salary: '68k', location: 'Valencia, Spain', modality: ['HYBRID'], web_page: 'Tecnoempleo', created: '2026-11-30T10:00:00', cv_match_percentage: 71, ai_enriched: true },
    { id: 6, title: 'React Developer', company: 'Bright Apps', salary: null, location: 'Remote (Spain)', modality: ['REMOTE'], web_page: 'LinkedIn', created: '2026-11-29T13:30:00', cv_match_percentage: 85, discarded: true, ai_enriched: false },
    { id: 7, title: 'DevOps Engineer', company: 'Stackwise', salary: '75k - 90k', location: 'Madrid, Spain', modality: ['HYBRID', 'ON_SITE'], web_page: 'Infojobs', created: '2026-11-28T08:45:00', cv_match_percentage: 63, closed: true, ai_enriched: true },
    { id: 8, title: 'Software Engineer, AI', company: 'Helix AI', salary: '90k', location: 'Remote (EU)', modality: ['REMOTE'], web_page: 'LinkedIn', created: '2026-11-27T17:10:00', cv_match_percentage: 97, ai_enriched: true },
];

const toJob = (job: typeof DEMO_JOBS[number]) => ({
    url: `https://example.com/jobs/${job.id}`,
    markdown: `## ${job.title}\n\nWe are looking for a ${job.title} to join the team.\n\n- Build and ship product features\n- Collaborate with design and product\n- Own quality, tests and observability`,
    modified: null,
    flagged: false,
    like: false,
    ignored: false,
    seen: false,
    applied: false,
    discarded: false,
    closed: false,
    required_technologies: 'TypeScript, React',
    optional_technologies: 'Node.js, Docker',
    client: null,
    comments: null,
    ...job,
});

export async function setupJobsMocks(page: Page): Promise<void> {
    await page.route(/^https?:\/\/[^/]+\/api\/jobs.*/, route => {
        const url = route.request().url();
        const detail = /\/api\/jobs\/(\d+)$/.exec(url);
        if (detail) {
            const job = DEMO_JOBS.find(entry => entry.id === Number(detail[1]));
            return route.fulfill({ json: job ? toJob(job) : toJob(DEMO_JOBS[0]) });
        }
        if (/\/api\/jobs(\?|$)/.test(url)) {
            return route.fulfill({ json: { items: DEMO_JOBS.map(toJob), total: DEMO_JOBS.length, page: 1, size: 20 } });
        }
        return route.fulfill({ json: [] });
    });
}

export async function setupStatisticsMocks(page: Page): Promise<void> {
    await page.route(/^https?:\/\/[^/]+\/api\/statistics\/keywords.*/, route => route.fulfill({
        json: {
            items: [
                { date: '2026-12-01', site: 'Linkedin', keyword: 'python', reported_total: 120, processed: 80, new: 54, duplicates: 26, duplicate_ids: '1,2,3' },
                { date: '2026-12-01', site: 'Linkedin', keyword: 'react', reported_total: 95, processed: 70, new: 48, duplicates: 22, duplicate_ids: '4,5' },
                { date: '2026-12-02', site: 'Linkedin', keyword: 'python', reported_total: 110, processed: 75, new: 41, duplicates: 34, duplicate_ids: '6,7' },
                { date: '2026-12-02', site: 'Linkedin', keyword: 'react', reported_total: 88, processed: 64, new: 39, duplicates: 25, duplicate_ids: '8' },
                { date: '2026-12-03', site: 'Linkedin', keyword: 'python', reported_total: 134, processed: 92, new: 61, duplicates: 31, duplicate_ids: '9,10' },
                { date: '2026-12-03', site: 'Linkedin', keyword: 'react', reported_total: 101, processed: 71, new: 44, duplicates: 27, duplicate_ids: '11' },
            ],
            truncated: false,
        },
    }));
    await page.route(/^https?:\/\/[^/]+\/api\/statistics\/sources-date.*/, route => route.fulfill({
        json: [
            { dateCreated: '2026-11-27', total: 48, source: 'Linkedin' },
            { dateCreated: '2026-11-28', total: 52, source: 'Linkedin' },
            { dateCreated: '2026-11-29', total: 61, source: 'Linkedin' },
            { dateCreated: '2026-11-30', total: 44, source: 'Linkedin' },
            { dateCreated: '2026-12-01', total: 64, source: 'Linkedin' },
            { dateCreated: '2026-12-02', total: 71, source: 'Linkedin' },
            { dateCreated: '2026-12-03', total: 58, source: 'Linkedin' },
            { dateCreated: '2026-11-29', total: 21, source: 'Infojobs' },
            { dateCreated: '2026-11-30', total: 18, source: 'Infojobs' },
            { dateCreated: '2026-12-01', total: 26, source: 'Infojobs' },
            { dateCreated: '2026-12-02', total: 23, source: 'Infojobs' },
            { dateCreated: '2026-12-03', total: 19, source: 'Infojobs' },
        ],
    }));
    await page.route(/^https?:\/\/[^/]+\/api\/statistics\/sources-hour.*/, route => route.fulfill({
        json: [8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18].flatMap((hour, index) => [
            { hour, total: 6 + ((index * 7) % 17), source: 'Linkedin' },
            { hour, total: 2 + ((index * 3) % 9), source: 'Infojobs' },
        ]),
    }));
    await page.route(/^https?:\/\/[^/]+\/api\/statistics\/sources-weekday.*/, route => route.fulfill({
        json: [2, 3, 4, 5, 6].flatMap((weekday, index) => [
            { weekday, total: 70 + ((index * 11) % 25), source: 'Linkedin' },
            { weekday, total: 22 + ((index * 5) % 12), source: 'Infojobs' },
        ]),
    }));
    await page.route(/^https?:\/\/[^/]+\/api\/statistics\/filter-configs.*/, route => route.fulfill({
        json: [
            { name: 'Remote Python', count: 42 },
            { name: 'Frontend React', count: 31 },
            { name: 'AI / ML', count: 17 },
        ],
    }));
    await page.route(/^https?:\/\/[^/]+\/api\/statistics\/history.*/, route => route.fulfill({
        json: [
            { dateCreated: '2026-11-27', applied: 6, discarded: 3, interview: 1, discarded_cumulative: 3, interview_cumulative: 1 },
            { dateCreated: '2026-11-28', applied: 4, discarded: 2, interview: 0, discarded_cumulative: 5, interview_cumulative: 1 },
            { dateCreated: '2026-11-29', applied: 8, discarded: 4, interview: 2, discarded_cumulative: 9, interview_cumulative: 3 },
            { dateCreated: '2026-11-30', applied: 3, discarded: 1, interview: 1, discarded_cumulative: 10, interview_cumulative: 4 },
            { dateCreated: '2026-12-01', applied: 7, discarded: 5, interview: 1, discarded_cumulative: 15, interview_cumulative: 5 },
            { dateCreated: '2026-12-02', applied: 5, discarded: 2, interview: 2, discarded_cumulative: 17, interview_cumulative: 7 },
        ],
    }));
}

const MOCK_SKILLS = [
    { name: 'TypeScript', description: 'Typed superset of JavaScript used across the web app.', learning_path: [{ url: 'https://www.typescriptlang.org/docs/', source: 'llm' }], category: 'Languages', disabled: false, ai_enriched: true },
    { name: 'React', description: 'Component library for the user interface.', learning_path: [{ url: 'https://react.dev', source: 'llm' }], category: 'Frontend', disabled: false, ai_enriched: true },
    { name: 'Python', description: 'Backend services, workers and AI pipelines.', learning_path: [], category: 'Languages', disabled: false, ai_enriched: true },
    { name: 'FastAPI', description: 'REST API framework behind the web UI.', learning_path: [{ url: 'https://fastapi.tiangolo.com', source: 'llm' }], category: 'Backend', disabled: false, ai_enriched: false },
    { name: 'MySQL', description: 'Primary relational store for job offers.', learning_path: [], category: 'Databases', disabled: false, ai_enriched: false },
    { name: 'Playwright', description: 'End-to-end and screenshot automation.', learning_path: [{ url: 'https://playwright.dev', source: 'llm' }], category: 'Testing', disabled: false, ai_enriched: true },
];

export async function setupSkillsMocks(page: Page): Promise<void> {
    await page.route(/^https?:\/\/[^/]+\/api\/skills.*/, route => route.fulfill({ json: MOCK_SKILLS }));
}

export async function setupDashboardMocks(page: Page): Promise<void> {
    await page.route(/^https?:\/\/[^/]+\/api\/dashboard\/services.*/, route => route.fulfill({
        json: {
            services: [
                {
                    name: 'aienrich', displayName: 'AI Enrich (Ollama)', status: 'running', usesOllama: true, deployment: 'docker',
                    lastActivity: '2026-12-03T22:10:00',
                    metrics: { pendingJobs: 12, processed: 1840, succeeded: 1792, failed: 48, lastError: null, lastErrorAt: null },
                    recentErrors: [],
                },
                {
                    name: 'aicvmatcher', displayName: 'CV Matcher', status: 'running', usesOllama: false, deployment: 'docker',
                    lastActivity: '2026-12-03T22:05:00',
                    metrics: { pendingJobs: 3, processed: 620, succeeded: 618, failed: 2, lastError: null, lastErrorAt: null },
                    recentErrors: [],
                },
            ],
            infrastructure: [
                { name: 'ollama', displayName: 'Ollama', kind: 'ollama', reachable: true, url: 'http://192.168.1.45:11434', detail: 'Ollama server', lastActivity: null, serverIp: '192.168.1.45', isLan: true },
                { name: 'backend', displayName: 'Backend', kind: 'http', reachable: true, url: 'http://backend:8000', detail: '/health', lastActivity: null },
                { name: 'web', displayName: 'Web', kind: 'http', reachable: true, url: 'http://web:5173', detail: '/', lastActivity: null },
                { name: 'mysql', displayName: 'MySQL', kind: 'database', reachable: true, url: 'mysql://mysql_db:3306', detail: 'Connected', lastActivity: null },
                { name: 'mongo', displayName: 'MongoDB', kind: 'database', reachable: true, url: 'mongodb://mongo_db:27017', detail: 'Connected', lastActivity: null },
                { name: 'aiformfiller', displayName: 'AI Form Filler', kind: 'http', reachable: true, url: 'http://aiformfiller:8080', detail: '/api/health', lastActivity: null },
                { name: 'cron', displayName: 'Cron', kind: 'activity', reachable: true, url: '/logs/cron/cron.jsonl', detail: 'Last run 4m ago', lastActivity: '2026-12-03T22:01:00' },
                { name: 'scrapper', displayName: 'Scrapper', kind: 'activity', reachable: true, url: '/logs/scrapper/scrapper.jsonl', detail: 'Last run 12m ago', lastActivity: '2026-12-03T21:53:00' },
                { name: 'prometheus', displayName: 'Prometheus', kind: 'http', reachable: true, url: 'http://host.docker.internal:9090', detail: '/-/healthy', lastActivity: null },
                { name: 'grafana', displayName: 'Grafana', kind: 'http', reachable: true, url: 'http://host.docker.internal:3000', detail: '/api/health', lastActivity: null },
            ],
            ollama: { reachable: true, serverUrl: 'http://192.168.1.45:11434', serverIp: '192.168.1.45', isLan: true, recentErrors: [] },
            llmBackend: 'ollama',
            prometheus: { reachable: true, url: 'http://host.docker.internal:9090' },
            grafana: { reachable: true, url: 'http://host.docker.internal:3000' },
            deployment: 'docker',
            timestamp: '2026-12-03T22:15:00Z',
        },
    }));
}
