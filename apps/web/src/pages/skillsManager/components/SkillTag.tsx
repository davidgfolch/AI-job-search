import ReactMarkdown from 'react-markdown';
import type { LearningPathLink } from '../api/SkillsManagerApi';
import HoverTooltip from '../../common/components/core/HoverTooltip';
import './SkillTag.css';

interface SkillTagProps {
  skill: string;
  description?: string;
  learningPath?: LearningPathLink[];
  enrichRequested?: boolean;
  aiEnriched?: boolean;
  onToggle: (skill: string) => void;
  onViewDetail?: (skill: string) => void;
}

export default function SkillTag({ skill, description, learningPath, enrichRequested = false, aiEnriched = false, onToggle, onViewDetail }: SkillTagProps) {
  const links = learningPath ?? [];
  const hasLearningPath = links.length > 0;
  const isEnriched = enrichRequested || aiEnriched;

  const descriptionCard = (description || hasLearningPath) ? (
    <>
      {description && <ReactMarkdown>{description}</ReactMarkdown>}
      {hasLearningPath && (
        <div className="skill-card-learning-path">
          <div className="skill-card-learning-path-label">Learning Path</div>
          {links.map((link, i) => (
            <a key={i} href={link.url} target="_blank" rel="noopener noreferrer" title={`Source: ${link.source}`}>
              {link.url}
            </a>
          ))}
        </div>
      )}
    </>
  ) : null;

  return (
    <span
      className={`skill-tag ${isEnriched ? 'skill-tag-learn' : ''}`}
      onClick={() => onToggle(skill)}
      title={enrichRequested ? 'Click to remove from AI enrich skills' : 'Click to AI enrich skill'}
    >
      {skill}
      {onViewDetail && isEnriched && (
        <div className="skill-detail-container">
          <HoverTooltip content={descriptionCard} hideDelay={300} className="skill-description-card">
            <button
              className="skill-detail-btn"
              onClick={(e) => {
                e.stopPropagation();
                onViewDetail(skill);
              }}
              title="Edit skill"
              aria-label="Edit skill"
            >
              <svg className="skill-detail-icon" viewBox="0 0 24 24" width="12" height="12" aria-hidden="true" focusable="false">
                <path d="M12 5c-4.5 0-8.3 2.9-10 7 1.7 4.1 5.5 7 10 7s8.3-2.9 10-7c-1.7-4.1-5.5-7-10-7z" fill="none" stroke="currentColor" strokeWidth="2" strokeLinejoin="round" />
                <circle cx="12" cy="12" r="3" fill="none" stroke="currentColor" strokeWidth="2" />
              </svg>
            </button>
          </HoverTooltip>
        </div>
      )}
    </span>
  );
}
