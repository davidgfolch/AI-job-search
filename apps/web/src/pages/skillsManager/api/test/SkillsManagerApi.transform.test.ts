import { vi, describe, it, expect, afterEach } from 'vitest';
import { skillsApi } from '../SkillsManagerApi';

const mocks = vi.hoisted(() => ({
  get: vi.fn(),
  post: vi.fn(),
  put: vi.fn(),
  delete: vi.fn(),
}));

vi.mock('axios', () => {
    return {
        default: {
            create: vi.fn(() => ({
                get: mocks.get,
                post: mocks.post,
                put: mocks.put,
                delete: mocks.delete,
            })),
        }
    };
});

describe('skillsApi', () => {
    afterEach(() => {
        vi.clearAllMocks();
    });

    it('should map learning_path (snake_case) to learningPath (camelCase)', async () => {
        const backendResponse = [
            {
                name: 'Python',
                description: 'A programming language',
                learning_path: [
                    { url: 'https://docs.python.org/3/', source: 'llm' },
                    { url: 'https://realpython.com/', source: 'duckduckgo' }
                ],
                disabled: false,
                enrich_error: 'timeout'
            }
        ];
        mocks.get.mockResolvedValueOnce({ data: { items: backendResponse, total: backendResponse.length, page: 1, size: 100 } });
        const response = await skillsApi.getSkills();
        expect(response.items).toHaveLength(1);
        expect(response.items[0].name).toBe('Python');
        expect(response.items[0].enrich_error).toBe('timeout');
        expect(response.items[0].learningPath).toEqual([
            { url: 'https://docs.python.org/3/', source: 'llm' },
            { url: 'https://realpython.com/', source: 'duckduckgo' }
        ]);
    });

    it('should tag legacy plain-string links as unknown', async () => {
        mocks.get.mockResolvedValueOnce({ data: {
            items: [{ name: 'Python', description: '', learning_path: ['Learn variables', 'Learn loops'] }],
            total: 1,
            page: 1,
            size: 100,
        } });
        const response = await skillsApi.getSkills();
        expect(response.items[0].learningPath).toEqual([
            { url: 'Learn variables', source: 'unknown' },
            { url: 'Learn loops', source: 'unknown' }
        ]);
    });
});
