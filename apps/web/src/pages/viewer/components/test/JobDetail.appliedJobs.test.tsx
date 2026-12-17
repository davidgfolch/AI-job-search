import { screen, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { QueryClient } from '@tanstack/react-query';
import JobDetail from "../JobDetail";
import { jobsApi } from '../../api/ViewerApi';
import { skillsApi } from '../../../skillsManager/api/SkillsManagerApi';
import { renderWithProviders, createMockJob } from "../../test/test-utils";

vi.mock('../../api/ViewerApi', () => ({
    jobsApi: {
        getJobs: vi.fn(),
        getJob: vi.fn(),
        updateJob: vi.fn(),
        getAppliedJobsByCompany: vi.fn(),
    },
}));

vi.mock('../../../skillsManager/api/SkillsManagerApi', () => ({
    skillsApi: {
        getSkills: vi.fn(),
    }
}));

const mockJob = createMockJob({
    company: 'Tech Corp',
    client: 'Client A',
});

describe('JobDetail - Applied Jobs', () => {
    beforeEach(() => {
        vi.resetAllMocks();
        vi.mocked(jobsApi.getAppliedJobsByCompany).mockResolvedValue([]);
        vi.mocked(skillsApi.getSkills).mockResolvedValue({ items: [], total: 0, page: 1, size: 100 });
    });

    it('displays applied company jobs indicator when jobs exist', async () => {
        const mockGetAppliedJobsByCompany = vi.mocked(jobsApi.getAppliedJobsByCompany);
        mockGetAppliedJobsByCompany.mockResolvedValueOnce([
            { id: 2, created: '2024-01-15T10:00:00' },
            { id: 3, created: '2024-02-20T15:30:00' },
        ]);
        renderWithProviders(<JobDetail job={mockJob} />);
        await screen.findByText(/already applied/);
        const link = screen.getByText(/already applied to 2/);
        expect(link).toBeInTheDocument();
        expect(link).toHaveAttribute('href', '/?ids=2,3');
        expect(link).toHaveAttribute('target', '_blank');
        expect(screen.getByText(/15-01-24/)).toBeInTheDocument();
        expect(screen.getByText(/20-02-24/)).toBeInTheDocument();
    });

    it('does not display indicator when no applied jobs exist', async () => {
        const mockGetAppliedJobsByCompany = vi.mocked(jobsApi.getAppliedJobsByCompany);
        mockGetAppliedJobsByCompany.mockResolvedValue([]);
        renderWithProviders(<JobDetail job={mockJob} />);
        await waitFor(() => expect(screen.queryByText(/already applied/)).not.toBeInTheDocument());
    });

    it('handles API error gracefully', async () => {
        const mockGetAppliedJobsByCompany = vi.mocked(jobsApi.getAppliedJobsByCompany);
        mockGetAppliedJobsByCompany.mockRejectedValueOnce(new Error('API Error'));
        renderWithProviders(<JobDetail job={mockJob} />);
        await waitFor(() => expect(screen.queryByText(/already applied/)).not.toBeInTheDocument());
    });

    it('truncates applied jobs list if more than 60', async () => {
        const mockGetAppliedJobsByCompany = vi.mocked(jobsApi.getAppliedJobsByCompany);
        // Generate 65 mock jobs
        const manyJobs = Array.from({ length: 65 }, (_, i) => ({ 
            id: i + 1, 
            created: '2024-01-01' 
        }));
        mockGetAppliedJobsByCompany.mockResolvedValue(manyJobs);
        renderWithProviders(<JobDetail job={mockJob} />);
        // Wait for it to appear
        const link = await screen.findByTitle(/Open in new tab showing these specific jobs/);
        expect(link).toBeInTheDocument();
        expect(link).toHaveTextContent(/already applied to 60/);
        // Check for truncation indicator '...'
        // The component logic sets created = '...' for the last element (index 59)
        // We look for this text
        expect(screen.getByText('...')).toBeInTheDocument();
    });

    it('makes only one API call when re-rendered with the same job', async () => {
        const mockGetAppliedJobsByCompany = vi.mocked(jobsApi.getAppliedJobsByCompany);
        mockGetAppliedJobsByCompany.mockClear();
        mockGetAppliedJobsByCompany.mockResolvedValue([]);
        const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
        const { rerender } = renderWithProviders(<JobDetail job={mockJob} />, { queryClient });
        await waitFor(() => expect(mockGetAppliedJobsByCompany).toHaveBeenCalledTimes(1));
        rerender(<JobDetail job={mockJob} />);
        await waitFor(() => expect(mockGetAppliedJobsByCompany).toHaveBeenCalledTimes(1));
    });
});
