import ReactMarkdown from 'react-markdown';
import type { Skill } from '../../skillsManager/hooks/useLearnList';

interface CustomTooltipProps {
    active?: boolean;
    payload?: Array<{ color: string; name: string; value: number; payload: { otherDetails?: Record<string, number> } }>;
    label?: string | number;
    showDateLabel?: boolean;
    getSkillInfo?: (name: string) => Skill | undefined;
}

const formatDate = (dateStr: string | number | undefined): string => {
    if (!dateStr) return '';
    const date = new Date(dateStr);
    if (isNaN(date.getTime())) return String(dateStr);
    return date.toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' });
};

const CustomTooltip: React.FC<CustomTooltipProps> = ({ active, payload, label, showDateLabel = true, getSkillInfo }) => {
    if (active && payload && payload.length) {
        const skillInfo = getSkillInfo && typeof label === 'string' ? getSkillInfo(label) : undefined;
        return (
            <div className="custom-tooltip" style={{ backgroundColor: 'white', padding: '10px', border: '1px solid #ccc', color: "gray" }}>
                {showDateLabel && <p style={{ fontWeight: "bold" }}>{formatDate(label)}</p>}
                {payload.map((entry, index) => (
                    <div key={index} style={{ color: entry.color }}>
                        {entry.name}: {entry.value}
                        {entry.name === 'Other' && entry.payload.otherDetails && (
                            <div style={{ fontSize: '0.8em', marginLeft: '10px', color: '#666' }}>
                                {Object.entries(entry.payload.otherDetails).map(([source, count]) => (
                                    <div key={source}>{source}: {count as number}</div>
                                ))}
                            </div>
                        )}
                    </div>
                ))}
                {skillInfo && (
                    <div style={{ marginTop: 6, maxWidth: 320, color: '#333' }}>
                        {skillInfo.category && <div style={{ fontSize: '0.85em', color: '#666' }}>{skillInfo.category}</div>}
                        {skillInfo.description && (
                            <div className="custom-tooltip-markdown" style={{ fontSize: '0.85em' }}>
                                <ReactMarkdown>{skillInfo.description}</ReactMarkdown>
                            </div>
                        )}
                        {skillInfo.learningPath?.length > 0 && (
                            <div style={{ fontSize: '0.8em', marginTop: 4 }}>
                                {skillInfo.learningPath.map((link, i) => (
                                    <a key={i} href={link.url} target="_blank" rel="noopener noreferrer" style={{ display: 'block', color: '#2563eb' }}>
                                        {link.url}
                                    </a>
                                ))}
                            </div>
                        )}
                    </div>
                )}
            </div>
        );
    }
    return null;
};

export default CustomTooltip;