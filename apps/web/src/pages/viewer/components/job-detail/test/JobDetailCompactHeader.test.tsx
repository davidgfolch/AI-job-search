import { render, screen } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { describe, expect, it } from 'vitest';
import React from 'react';
import JobDetailCompactHeader from '../JobDetailCompactHeader';
import type { Job } from '../../../api/ViewerApi';

describe('JobDetailCompactHeader', () => {
    it('renders company, modality, salary, skills and cv match', () => {
        const job = {
            company: 'Acme',
            modality: ['Remote'],
            salary: 'a'.repeat(60),
            required_technologies: 'React',
            optional_technologies: 'TS',
            cv_match_percentage: 75,
        } as unknown as Job;
        const wrapper = ({ children }: { children: React.ReactNode }) => (
            <QueryClientProvider client={new QueryClient()}>{children}</QueryClientProvider>
        );
        render(<JobDetailCompactHeader job={job} />, { wrapper });
        expect(screen.getByText('Acme')).toBeInTheDocument();
        expect(screen.getByText('Remote')).toBeInTheDocument();
        expect(screen.getByTitle(job.salary as string)).toBeInTheDocument();
        expect(screen.getByText(/React/)).toBeInTheDocument();
    });

    it('renders with minimal job', () => {
        const job = { company: 'Beta' } as unknown as Job;
        const wrapper = ({ children }: { children: React.ReactNode }) => (
            <QueryClientProvider client={new QueryClient()}>{children}</QueryClientProvider>
        );
        render(<JobDetailCompactHeader job={job} />, { wrapper });
        expect(screen.getByText('Beta')).toBeInTheDocument();
    });
});