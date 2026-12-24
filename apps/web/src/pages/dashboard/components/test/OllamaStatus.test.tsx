import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import OllamaStatus from '../OllamaStatus';
import type { OllamaStatus as OllamaStatusType } from '../../api/DashboardApi';

const base = (over: Partial<OllamaStatusType> = {}): OllamaStatusType => ({
    reachable: true,
    serverUrl: 'http://127.0.0.1:11434',
    serverIp: null,
    isLan: false,
    recentErrors: [],
    ...over,
});

describe('OllamaStatus', () => {
    it('renders reachable with no address', () => {
        render(<OllamaStatus ollama={base()} />);
        expect(screen.getByText('Ollama')).toBeInTheDocument();
        expect(screen.getByText('Reachable')).toBeInTheDocument();
    });

    it('renders reachable with a server ip and lan scope', () => {
        render(<OllamaStatus ollama={base({ serverIp: '192.168.1.45', isLan: true })} />);
        expect(screen.getByText('192.168.1.45')).toBeInTheDocument();
        expect(screen.getByText(/· LAN/)).toBeInTheDocument();
    });

    it('renders reachable with a server ip but no server url (local scope)', () => {
        render(<OllamaStatus ollama={base({ serverIp: '10.0.0.5', serverUrl: null, isLan: false })} />);
        expect(screen.getByText('10.0.0.5')).toBeInTheDocument();
        expect(screen.getByText(/· local/)).toBeInTheDocument();
    });

    it('renders unreachable with recent errors', () => {
        render(<OllamaStatus ollama={base({
            reachable: false,
            serverIp: '192.168.1.45',
            recentErrors: [{ timestamp: '2026-01-01T00:00:00Z', event: 'e', module: 'm', message: 'boom' }],
        })} />);
        expect(screen.getByText('Unreachable')).toBeInTheDocument();
        expect(screen.getByText('boom')).toBeInTheDocument();
    });
});