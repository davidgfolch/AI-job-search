/** Icons for the modality filter pills, keyed by the values the backend returns */
const MODALITY_ICONS: Record<string, string> = {
    REMOTE: '🏠',
    HYBRID: '🔀',
    ON_SITE: '🏢',
};

/** Icon for the "All" modality pill */
export const MODALITY_ALL_ICON = '🌐';

/** Icon for the "Not set" modality pill */
export const MODALITY_NOT_SET_ICON = '❓';

/** Icon used for modality values without a dedicated entry */
export const MODALITY_FALLBACK_ICON = '📍';

/** Icon for a modality value (case and separator insensitive), with a fallback for unknown values */
export function modalityIcon(value: string): string {
    return MODALITY_ICONS[value.toUpperCase().replace(/[\s-]/g, '_')] ?? MODALITY_FALLBACK_ICON;
}
