import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import InfrastructurePanel from '../InfrastructurePanel';
import type { InfrastructureService } from '../../api/DashboardApi';

const entry = (over: Partial<InfrastructureService> = {}): InfrastructureService => ({
    name: 'ollama',
    displayName: 'Ollama',
    kind: 'ollama',
    reachable: true,
    url: 'http://192.168.1.45:11434',
    detail: 'Ollama server',
    lastActivity: null,
    serverIp: '192.168.1.45',
    isLan: true,
    ...over,
});

describe('InfrastructurePanel', () => {
    it('renders an ollama entry with its server ip and lan scope', () => {
        render(<InfrastructurePanel entries={[entry()]} />);
        expect(screen.getByTestId('infra-ollama')).toHaveTextContent('Connected');
        expect(screen.getByTestId('infra-ollama')).toHaveTextContent('192.168.1.45');
        expect(screen.getByTestId('infra-ollama')).toHaveTextContent('· LAN');
    });
});