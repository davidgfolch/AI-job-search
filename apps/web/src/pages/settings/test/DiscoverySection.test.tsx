import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import DiscoverySection from '../components/DiscoverySection';
import type { OllamaDiscoveryModule, OllamaServer } from '../api/SettingsApi';

const servers: OllamaServer[] = [
    { url: 'http://a:11434', ip: '1.2.3.4', isLan: true, disabled: false },
    { url: 'http://b:11434', ip: '1.2.3.5', isLan: true, disabled: true },
];

const makeModule = (module: string, envKey: string, configured: string, suggested: string): OllamaDiscoveryModule => ({
    module, label: module, envKey, configured, auto: configured === 'auto', candidates: [], resolvedUrl: suggested,
    serverIp: null, isLan: true, reachable: true, discoveryEnabled: true, lastKnownUrl: null,
    options: ['auto', 'lan-auto', 'http://a:11434', 'http://b:11434'], suggested,
    available: servers,
});

describe('DiscoverySection', () => {
    it('lists every discovered server and keeps the auto-assigned selection per module', () => {
        const onSelect = vi.fn(async () => {});
        render(<DiscoverySection ollama={[
            makeModule('aienrich', 'AI_ENRICH_OLLAMA_BASE_URL', 'http://a:11434', 'http://a:11434'),
            makeModule('aienrichskill', 'AI_ENRICHSKILL_OLLAMA_BASE_URL', '', 'http://b:11434'),
        ]} mysql={null} onSelect={onSelect} />);

        expect(screen.getAllByRole('option').map(o => o.textContent)).toEqual(expect.arrayContaining(['http://a:11434 (LAN)', 'http://b:11434 (LAN)']));
        expect(screen.getByLabelText(/AI_ENRICH_OLLAMA_BASE_URL/)).toHaveValue('http://a:11434');
        expect(screen.getByLabelText(/AI_ENRICHSKILL_OLLAMA_BASE_URL/)).toHaveValue('auto');
        expect(screen.getByRole('option', { name: 'Auto (suggested: http://b:11434)' })).toBeInTheDocument();
    });

    it('shows discovered servers with enable/disable checkboxes', async () => {
        const onToggleServer = vi.fn(async () => {});
        render(<DiscoverySection ollama={[makeModule('aienrich', 'AI_ENRICH_OLLAMA_BASE_URL', 'auto', 'http://a:11434')]}
            mysql={null} onSelect={vi.fn(async () => {})} available={servers} disabledServers={['http://b:11434']} onToggleServer={onToggleServer} />);

        expect(screen.getByLabelText('Enable http://a:11434')).toBeChecked();
        const disabled = screen.getByLabelText('Enable http://b:11434');
        expect(disabled).not.toBeChecked();
        await userEvent.click(disabled);
        expect(onToggleServer).toHaveBeenCalledWith('http://b:11434', true);
    });
});
