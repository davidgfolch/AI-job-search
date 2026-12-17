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

const paginated = (items: unknown[]) => ({ items, total: items.length, page: 1, size: 100 });

describe('skillsApi - getSkills', () => {
    afterEach(() => {
        vi.clearAllMocks();
    });

    it('should fetch and transform skills', async () => {
        const backendResponse = [
            {
                name: 'Python',
                description: 'A programming language',
                learning_path: [{ url: 'Learn variables', source: 'llm' }],
                ai_enriched: true,
                category: 'Programming',
            }
        ];
        mocks.get.mockResolvedValueOnce({ data: { items: backendResponse, total: backendResponse.length, page: 1, size: 100 } });

        const response = await skillsApi.getSkills();

        expect(mocks.get).toHaveBeenCalledWith('/skills');
        expect(response.items).toHaveLength(1);
        expect(response.items[0].name).toBe('Python');
        expect(response.items[0].learningPath).toEqual([{ url: 'Learn variables', source: 'llm' }]);
        expect(response.items[0].ai_enriched).toBe(true);
        expect(response.items[0].category).toBe('Programming');
    });

    it('should handle missing learning_path', async () => {
        mocks.get.mockResolvedValueOnce({ data: paginated([{ name: 'Python', description: 'A programming language' }]) });

        const response = await skillsApi.getSkills();

        expect(response.items[0].learningPath).toEqual([]);
    });

    it('should handle learningPath in camelCase', async () => {
        mocks.get.mockResolvedValueOnce({ data: paginated([{ name: 'Python', description: 'A programming language', learningPath: [{ url: 'Test', source: 'manual' }] }]) });

        const response = await skillsApi.getSkills();

        expect(response.items[0].learningPath).toEqual([{ url: 'Test', source: 'manual' }]);
    });

    it('should forward filters and pagination params', async () => {
        mocks.get.mockResolvedValueOnce({ data: { items: [], total: 0, page: 2, size: 20 } });

        await skillsApi.getSkills({ page: 2, size: 20, verified: true, category: 'Language,Testing' });

        expect(mocks.get).toHaveBeenCalledWith('/skills?page=2&size=20&verified=true&category=Language%2CTesting');
    });
});
