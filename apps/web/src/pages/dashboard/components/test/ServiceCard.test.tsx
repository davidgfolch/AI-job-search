import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import ServiceCard from '../ServiceCard';
import type { OllamaModuleUsage, ServiceStatus } from '../../api/DashboardApi';

const HOST = 'http://host.docker.internal:11434';
const LAN = 'http://192.168.1.139:11434';

const service: ServiceStatus = {
    name: 'aienrichskill',
    displayName: 'AI Enrich Skill',
    status: 'running',
    lastActivity: null,
    usesOllama: true,
    deployment: 'docker',
    metrics: { pendingJobs: 0, processed: 1, succeeded: 1, failed: 0, lastError: null, lastErrorAt: null },
    recentErrors: [],
};

const usage: OllamaModuleUsage = {
    name: 'aienrichskill',
    label: 'aiEnrichSkill',
    backend: 'ollama',
    usesOllama: true,
    configuredUrl: HOST,
    activeServers: [LAN, HOST],
    lastServer: LAN,
    lastUsedAt: '2026-01-01T10:01:00Z',
    servers: [
        { url: HOST, requests: 17, active: true, lastUsedAt: '2026-01-01T10:00:00Z' },
        { url: LAN, requests: 9, active: true, lastUsedAt: '2026-01-01T09:00:00Z' },
    ],
};

describe('ServiceCard', () => {
    it('renders the ollama server usage inside the module card', () => {
        render(<ServiceCard service={service} ollama={usage} />);
        expect(screen.getByText('Using')).toBeInTheDocument();
        expect(screen.getByText(`${LAN}, ${HOST}`)).toBeInTheDocument();
        expect(screen.getByText('Configured')).toBeInTheDocument();
        expect(screen.getAllByText(HOST).length).toBeGreaterThan(0);
        expect(screen.getByText('active · 17 req · ' + new Date('2026-01-01T10:00:00Z').toLocaleString())).toBeInTheDocument();
        expect(screen.getByText('active · 9 req · ' + new Date('2026-01-01T09:00:00Z').toLocaleString())).toBeInTheDocument();
    });

    it('shows no recent requests when the module has no usage', () => {
        render(<ServiceCard service={service} ollama={{ ...usage, activeServers: [], servers: [] }} />);
        expect(screen.getByText(HOST)).toBeInTheDocument();
        expect(screen.getByText('No recent requests')).toBeInTheDocument();
    });

    it('does not render ollama details without an ollama module entry', () => {
        render(<ServiceCard service={service} />);
        expect(screen.queryByText('Using')).not.toBeInTheDocument();
    });
});
