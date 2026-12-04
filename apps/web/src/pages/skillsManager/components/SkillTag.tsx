import ReactMarkdown from 'react-markdown';
import type { LearningPathLink } from '../api/SkillsManagerApi';
import HoverTooltip from '../../common/components/core/HoverTooltip';
import './SkillTag.css';

interface SkillTagProps {
  skill: string;
  description?: string;
  learningPath?: LearningPathLink[];
  isInLearnList: boolean;
  onToggle: (skill: string) => void;
  onViewDetail?: (skill: string) => void;
}

export default function SkillTag({ skill, description, learningPath, isInLearnList, onToggle, onViewDetail }: SkillTagProps) {
  const links = learningPath ?? [];
  const hasLearningPath = links.length > 0;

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
      className={`skill-tag ${isInLearnList ? 'skill-tag-learn' : ''}`}
      onClick={() => onToggle(skill)}
      title={isInLearnList ? 'Click to remove from learn list' : 'Click to add to learn list'}
    >
      {skill}
      {onViewDetail && isInLearnList && (
        <div className="skill-detail-container">
          <HoverTooltip content={descriptionCard} hideDelay={300} className="skill-description-card">
            <button
              className="skill-detail-btn"
              onClick={(e) => {
                e.stopPropagation();
                onViewDetail(skill);
              }}
              aria-label="View skill details"
            >
              👁
            </button>
          </HoverTooltip>
        </div>
      )}
    </span>
  );
}
