import { screen, waitFor, fireEvent } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import type { RefObject } from 'react';
import JobDetail from "../JobDetail";
import type { Job } from '../../api/ViewerApi';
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

vi.mock('../../../settings/api/SettingsApi', () => ({
  settingsApi: {
    getEnvSettings: vi.fn(() => Promise.resolve({ WEB_UI_GROSS_YEAR_URL: 'https://custom.url' })),
  }
}));

const mockJob = createMockJob({
    markdown: 'Job Description Content',
    required_technologies: 'React, TypeScript',
    comments: 'Initial comment',
});

describe('JobDetail', () => {
    beforeEach(() => {
        vi.resetAllMocks();
        vi.mocked(jobsApi.getAppliedJobsByCompany).mockResolvedValue([]);
        vi.mocked(skillsApi.getSkills).mockResolvedValue({ items: [], total: 0, page: 1, size: 100 });
    });

    it('renders basic job details, link, and CV match', async () => {
        renderWithProviders(<JobDetail job={mockJob} />);
        await waitFor(() => expect(screen.getByText('Software Engineer')).toBeInTheDocument());

        expect(screen.getByText('Tech Corp')).toBeInTheDocument();
        expect(screen.getByText('Job Description Content')).toBeInTheDocument();
        expect(screen.getByText('React')).toBeInTheDocument();
        expect(screen.getByText('100k')).toBeInTheDocument();
        expect(screen.getByText('Initial comment')).toBeInTheDocument();
        expect(screen.getByText('90%')).toBeInTheDocument(); // CV Match

        const link = screen.getByText('Software Engineer');
        expect(link).toHaveAttribute('href', 'http://example.com');
        expect(link).toHaveAttribute('target', '_blank');
    });

    it.each([
        ['easy_apply', 'easy apply'],
        ['ai_enriched', 'ai enriched'],
        ['interview', 'interview'],
    ])('displays %s status when true', async (prop, text) => {
        const job = { ...mockJob, [prop]: true };
        renderWithProviders(<JobDetail job={job as Job} />);
        await waitFor(() => expect(screen.getByText(text)).toBeInTheDocument());
    });

    it('does not display optional fields when they are null', async () => {
        const job: Job = { ...mockJob, company: null, salary: null, comments: null };
        renderWithProviders(<JobDetail job={job} />);
        await waitFor(() => expect(screen.queryByText('Software Engineer')).toBeInTheDocument());
        
        expect(screen.queryByText('Company:')).not.toBeInTheDocument();
        expect(screen.queryByText('100k')).not.toBeInTheDocument();
        expect(screen.queryByText('Initial comment')).not.toBeInTheDocument();
    });

    it('renders hybrid details right below the modality row', async () => {
        const job: Job = { ...mockJob, modality: ['HYBRID'], hybrid_info: '3 days remote / 2 days office' };
        renderWithProviders(<JobDetail job={job} />);
        await waitFor(() => expect(screen.getByText('3 days remote / 2 days office')).toBeInTheDocument());

        const rows = Array.from(document.querySelectorAll('.job-info > .info-row'));
        const modalityIndex = rows.findIndex(row => row.textContent?.includes('Modality:'));
        const hybridIndex = rows.findIndex(row => row.textContent?.includes('Hybrid:'));
        expect(hybridIndex).toBe(modalityIndex + 1);
    });

    it('does not render the hybrid row when there is no hybrid info', async () => {
        const job: Job = { ...mockJob, modality: ['HYBRID'], hybrid_info: null };
        renderWithProviders(<JobDetail job={job} />);
        await waitFor(() => expect(screen.getByText('Software Engineer')).toBeInTheDocument());
        expect(screen.queryByText(/Hybrid:/)).not.toBeInTheDocument();
    });

    it('forwards detailScrollRef to the scrollable content element', async () => {
        const detailScrollRef = { current: null } as RefObject<HTMLDivElement | null>;
        renderWithProviders(<JobDetail job={mockJob} detailScrollRef={detailScrollRef} />);
        await waitFor(() => expect(screen.getByText('Software Engineer')).toBeInTheDocument());

        expect(detailScrollRef.current).not.toBeNull();
        expect(detailScrollRef.current).toHaveClass('job-detail-content');
        expect(detailScrollRef.current).toHaveAttribute('tabindex', '-1');
    });

    it.each([1, 2])('auto-focuses the scrollable content when job %s is selected', async (id) => {
        renderWithProviders(<JobDetail job={createMockJob({ id })} />);
        await waitFor(() => expect(screen.getByText('Software Engineer')).toBeInTheDocument());

        expect(document.activeElement).toHaveClass('job-detail-content');
    });

    describe('Interactions', () => {
        it('toggles salary calculator and handles external link', async () => {
            const windowOpenSpy = vi.spyOn(window, 'open').mockImplementation(() => null);
            renderWithProviders(<JobDetail job={mockJob} />);
            await waitFor(() => screen.getByText('🧮 Freelance'));

            fireEvent.click(screen.getByText('🧮 Freelance'));
            expect(screen.getByText('Salary Calculator')).toBeInTheDocument();
            fireEvent.click(screen.getByLabelText('Close calculator'));
            expect(screen.queryByText('Salary Calculator')).not.toBeInTheDocument();

            fireEvent.click(screen.getByText('🧮 Gross year'));
            await waitFor(() => {
                expect(windowOpenSpy).toHaveBeenCalledWith('https://custom.url', '_blank');
            });
            windowOpenSpy.mockRestore();
        });

        it('handles salary deletion', async () => {
            const onUpdateMock = vi.fn();
            renderWithProviders(<JobDetail job={mockJob} onUpdate={onUpdateMock} />);
            await waitFor(() => screen.getByTitle('Delete salary information'));
            
            fireEvent.click(screen.getByTitle('Delete salary information'));
            expect(onUpdateMock).toHaveBeenCalledWith(expect.objectContaining({ 
                salary: null, 
                flagged: true,
                comments: expect.stringContaining('aienrich error: salary -> ')
            }));
        });



        it('handles ai_enrich_error presence and copy', async () => {
            const jobWithError: Job = { ...mockJob, ai_enrich_error: 'Test Error' };
            const writeTextMock = vi.fn();
            Object.assign(navigator, { clipboard: { writeText: writeTextMock } });

            const { rerender } = renderWithProviders(<JobDetail job={jobWithError} />);
            await waitFor(() => expect(screen.getByText('Test Error')).toBeInTheDocument());

            fireEvent.click(screen.getByText('Test Error'));
            expect(writeTextMock).toHaveBeenCalledWith('Test Error');

            rerender(<JobDetail job={{ ...mockJob, ai_enrich_error: null }} />);
            expect(screen.queryByText('Enrich Error:')).not.toBeInTheDocument();
        });

        it('handles force re-enrichment', async () => {
            const onUpdateMock = vi.fn();
            const jobWithError: Job = { ...mockJob, ai_enrich_error: 'Test Error', ai_enriched: false };
            renderWithProviders(<JobDetail job={jobWithError} onUpdate={onUpdateMock} />);
            
            await waitFor(() => expect(screen.getByText('Force Re-enrich')).toBeInTheDocument());
            fireEvent.click(screen.getByText('Force Re-enrich'));
            
            expect(onUpdateMock).toHaveBeenCalledWith({ ai_enrich_error: null, ai_enriched: false });
        });
    });

    it('displays created/modified dates correctly with 5min threshold', async () => {
        const job: Job = {
            ...mockJob,
            company: 'Test Co',
            web_page: 'http://e.com',
            created: '2023-01-01T10:00:00',
            modified: '2023-01-01T10:04:59', // < 5 mins
        };
        const { rerender } = renderWithProviders(<JobDetail job={job} />);
        await waitFor(() => expect(screen.getByText(/10:00/)).toBeInTheDocument());
        expect(screen.queryByText(/modified/)).not.toBeInTheDocument();

        rerender(<JobDetail job={{ ...job, modified: '2023-01-01T10:05:00' }} />); // >= 5 mins
        expect(screen.getAllByText(/modified/)[0]).toBeInTheDocument();
        expect(screen.getByText(/10:05/)).toBeInTheDocument();
    });
});
