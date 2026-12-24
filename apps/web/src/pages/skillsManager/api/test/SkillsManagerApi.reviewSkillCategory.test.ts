import { vi, describe, it, expect, afterEach } from 'vitest';
import { skillsApi } from '../SkillsManagerApi';

const mocks = vi.hoisted(() => ({
  get: vi.fn(),
  post: vi.fn(),
  put: vi.fn(),
  delete: vi.fn(),
}));

vi.mock('axios', () => ({
  default: {
    create: vi.fn(() => ({
      get: mocks.get,
      post: mocks.post,
      put: mocks.put,
      delete: mocks.delete,
    })),
  },
}));

describe('skillsApi - reviewSkillCategory', () => {
  afterEach(() => {
    vi.clearAllMocks();
  });

  it('posts to the review-category endpoint and returns the labels', async () => {
    mocks.post.mockResolvedValueOnce({ data: 'Framework, AI' });
    const result = await skillsApi.reviewSkillCategory('Ragas');
    expect(result).toBe('Framework, AI');
    expect(mocks.post).toHaveBeenCalledWith('/skills/Ragas/review-category');
  });
});
