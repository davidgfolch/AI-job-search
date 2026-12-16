import { render, screen, fireEvent } from '@testing-library/react';
import { describe, it, expect, vi } from 'vitest';
import SkillTag from '../SkillTag';

describe('SkillTag', () => {
  describe.each([
    { skill: 'React', enrichRequested: false, shouldHaveClass: false },
    { skill: 'TypeScript', enrichRequested: true, shouldHaveClass: true },
    { skill: 'JavaScript', enrichRequested: false, shouldHaveClass: false },
    { skill: 'Python', enrichRequested: true, shouldHaveClass: true }
  ])('skill "$skill" with enrichRequested=$enrichRequested', ({ skill, enrichRequested, shouldHaveClass }) => {
    it(`renders skill name correctly`, () => {
      const onToggle = vi.fn();
      render(<SkillTag skill={skill} enrichRequested={enrichRequested} onToggle={onToggle} />);
      
      expect(screen.getByText(skill)).toBeInTheDocument();
    });

    it(`${shouldHaveClass ? 'applies' : 'does not apply'} light green class`, () => {
      const onToggle = vi.fn();
      render(<SkillTag skill={skill} enrichRequested={enrichRequested} onToggle={onToggle} />);
      
      const tag = screen.getByText(skill);
      if (shouldHaveClass) {
        expect(tag).toHaveClass('skill-tag-learn');
      } else {
        expect(tag).not.toHaveClass('skill-tag-learn');
      }
    });

    it(`displays appropriate title`, () => {
      const onToggle = vi.fn();
      render(<SkillTag skill={skill} enrichRequested={enrichRequested} onToggle={onToggle} />);
      
      const tag = screen.getByText(skill);
      const expectedTitle = enrichRequested ? 'Click to remove from AI enrich skills' : 'Click to AI enrich skill';
      expect(tag).toHaveAttribute('title', expectedTitle);
    });
  });

  describe.each([{ skill: 'Node.js' }, { skill: 'Go' }, { skill: 'Rust' }, { skill: 'Java' }])('click behavior for "$skill"', ({ skill }) => {
    it('calls onToggle when clicked', () => {
      const onToggle = vi.fn();
      render(<SkillTag skill={skill} onToggle={onToggle} />);
      
      const tag = screen.getByText(skill);
      fireEvent.click(tag);
      
      expect(onToggle).toHaveBeenCalledWith(skill);
      expect(onToggle).toHaveBeenCalledTimes(1);
    });
  });

  describe.each([{ skill: 'Go' }, { skill: 'TypeScript' }])('view detail button for "$skill"', ({ skill }) => {
    it('renders view detail button', () => {
      const onToggle = vi.fn();
      const onViewDetail = vi.fn();
      render(<SkillTag skill={skill} enrichRequested onToggle={onToggle} onViewDetail={onViewDetail} />);
      
      expect(screen.getByLabelText('Edit skill')).toBeInTheDocument();
    });

    it('does not render view detail button when badge is not highlighted', () => {
      const onToggle = vi.fn();
      const onViewDetail = vi.fn();
      render(<SkillTag skill={skill} onToggle={onToggle} onViewDetail={onViewDetail} />);
      
      expect(screen.queryByLabelText('Edit skill')).not.toBeInTheDocument();
    });
  });

  it('calls onViewDetail and stops propagation when button is clicked', () => {
    const onToggle = vi.fn();
    const onViewDetail = vi.fn();
    render(<SkillTag skill="Rust" enrichRequested onToggle={onToggle} onViewDetail={onViewDetail} />);
    
    const button = screen.getByLabelText('Edit skill');
    fireEvent.click(button);
    
    expect(onViewDetail).toHaveBeenCalledWith('Rust');
    expect(onToggle).not.toHaveBeenCalled();
  });

  it('displays description card on hover when provided', async () => {
    const onToggle = vi.fn();
    const onViewDetail = vi.fn();
    render(
      <SkillTag 
        skill="Rust" 
        enrichRequested
        description="A systems programming language"
        
        onToggle={onToggle} 
        onViewDetail={onViewDetail} 
      />
    );
    
    const button = screen.getByLabelText('Edit skill');
    
    fireEvent.mouseEnter(button);
    
    expect(screen.getByText('A systems programming language')).toBeInTheDocument();
  });

  it('uses Edit skill as button title', () => {
    const onToggle = vi.fn();
    const onViewDetail = vi.fn();
    render(
      <SkillTag 
        skill="Rust" 
        enrichRequested
        
        onToggle={onToggle} 
        onViewDetail={onViewDetail} 
      />
    );
    
    const button = screen.getByLabelText('Edit skill');
    expect(button).toHaveAttribute('title', 'Edit skill');
  });
});