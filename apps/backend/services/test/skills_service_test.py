from unittest.mock import patch, MagicMock
import pytest

from services.skills_service import SkillsService
from models.skill import Skill, SkillsListResponse
@patch('services.skills_service.SkillsRepository')
def test_list_skills(mock_repo_class):
    mock_repo = MagicMock()
    mock_repo_class.return_value = mock_repo
    mock_skills = {'items': [Skill(name="Python", description="Language", disabled=False)], 'total': 1, 'page': 1, 'size': 20}
    mock_repo.list_skills.return_value = mock_skills
    service = SkillsService()
    result = service.list_skills()
    assert isinstance(result, SkillsListResponse)
    assert result.total == 1
    assert result.page == 1
    assert result.size == 20
    assert len(result.items) == 1
    assert result.items[0].name == 'Python'
    mock_repo.list_skills.assert_called_once()
@patch('services.skills_service.SkillsRepository')
def test_create_skill(mock_repo_class):
    mock_repo = MagicMock()
    mock_repo_class.return_value = mock_repo
    mock_repo.find_by_name_case_insensitive.return_value = None
    mock_repo.create_skill.return_value = "Python"
    service = SkillsService()
    skill = Skill(name="python", description="Language", disabled=False)
    result = service.create_skill(skill)
    assert result == "Python"
    assert skill.name == "Python"
    # New code: tries raw name first, then normalized name
    assert mock_repo.find_by_name_case_insensitive.call_count == 2
    mock_repo.find_by_name_case_insensitive.assert_any_call("python")
    mock_repo.find_by_name_case_insensitive.assert_any_call("Python")
    mock_repo.create_skill.assert_called_once_with(skill)
@patch('services.skills_service.SkillsRepository')
def test_create_skill_rejects_placeholder(mock_repo_class):
    mock_repo = MagicMock()
    mock_repo_class.return_value = mock_repo
    mock_repo.find_by_name_case_insensitive.return_value = None
    service = SkillsService()
    with pytest.raises(ValueError):
        service.create_skill(Skill(name="etc"))
    mock_repo.create_skill.assert_not_called()

@patch('services.skills_service.SkillsRepository')
def test_bulk_create_skills_skips_placeholder(mock_repo_class):
    mock_repo = MagicMock()
    mock_repo_class.return_value = mock_repo
    mock_repo.update_skill.return_value = None
    service = SkillsService()
    assert service.bulk_create_skills([Skill(name="etc"), Skill(name="Python")]) == 1
    mock_repo.create_skill.assert_called_once()
    assert mock_repo.create_skill.call_args.args[0].name == "Python"
@patch('services.skills_service.SkillsRepository')
def test_update_skill(mock_repo_class):
    mock_repo = MagicMock()
    mock_repo_class.return_value = mock_repo
    mock_repo.find_by_name_case_insensitive.return_value = {'name': 'Python'}
    mock_repo.update_skill.return_value = "Python"
    service = SkillsService()
    result = service.update_skill("python", {"description": "Updated"})
    assert result == "Python"
    # Exact match wins on the first (raw) call; no normalization fallback needed
    mock_repo.find_by_name_case_insensitive.assert_called_once_with("python")
    mock_repo.update_skill.assert_called_once_with("Python", {"description": "Updated"})
@patch('services.skills_service.SkillsRepository')
def test_delete_skill(mock_repo_class):
    mock_repo = MagicMock()
    mock_repo_class.return_value = mock_repo
    mock_repo.find_by_name_case_insensitive.return_value = {'name': 'Python'}
    mock_repo.delete_skill.return_value = True
    service = SkillsService()
    result = service.delete_skill("python")
    assert result is True
    # Exact match wins on the first (raw) call; no normalization fallback needed
    mock_repo.find_by_name_case_insensitive.assert_called_once_with("python")
    mock_repo.delete_skill.assert_called_once_with("Python")
@patch('services.skills_service.SkillsRepository')
def test_find_by_name_exact_match_before_normalize(mock_repo_class):
    """Exact stored name (e.g., with accents) is found before lossy normalization fallback."""
    mock_repo = MagicMock()
    mock_repo_class.return_value = mock_repo
    mock_repo.find_by_name_case_insensitive.side_effect = [
        {'name': 'Herramientas de ingeniería inversa'},  # exact match wins
    ]
    service = SkillsService()
    stored_name, skill = service._find_skill_by_name("Herramientas de ingeniería inversa")
    assert stored_name == 'Herramientas de ingeniería inversa'
    mock_repo.find_by_name_case_insensitive.assert_called_once_with("Herramientas de ingeniería inversa")

@patch('services.skills_service.SkillsRepository')
def test_delete_skill_accented_name(mock_repo_class):
    """Delete succeeds via raw exact match without touching the normalization fallback."""
    mock_repo = MagicMock()
    mock_repo_class.return_value = mock_repo
    mock_repo.find_by_name_case_insensitive.return_value = {'name': 'Herramientas de ingeniería inversa'}
    mock_repo.delete_skill.return_value = True
    service = SkillsService()
    result = service.delete_skill("Herramientas de ingeniería inversa")
    assert result is True
    mock_repo.find_by_name_case_insensitive.assert_called_once_with("Herramientas de ingeniería inversa")
    mock_repo.delete_skill.assert_called_once_with("Herramientas de ingeniería inversa")
@patch('services.skills_service.SkillsRepository')
def test_update_skill_accented_name(mock_repo_class):
    """Update succeeds via raw exact match without touching the normalization fallback."""
    mock_repo = MagicMock()
    mock_repo_class.return_value = mock_repo
    mock_repo.find_by_name_case_insensitive.return_value = {'name': 'Herramientas de ingeniería inversa'}
    mock_repo.update_skill.return_value = "Herramientas de ingeniería inversa"
    service = SkillsService()
    result = service.update_skill("Herramientas de ingeniería inversa", {"disabled": True})
    assert result == "Herramientas de ingeniería inversa"
    mock_repo.find_by_name_case_insensitive.assert_called_once_with("Herramientas de ingeniería inversa")
    mock_repo.update_skill.assert_called_once_with("Herramientas de ingeniería inversa", {"disabled": True})
@patch('services.skills_service.SkillsRepository')
def test_bulk_create_skills(mock_repo_class):
    mock_repo = MagicMock()
    mock_repo_class.return_value = mock_repo
    mock_repo.update_skill.return_value = None
    service = SkillsService()
    skills = [
        Skill(name="Python", description="Lang1", disabled=False),
        Skill(name="Java", description="Lang2", disabled=False)
    ]
    result = service.bulk_create_skills(skills)
    assert result == 2
    assert mock_repo.create_skill.call_count == 2
@patch('services.skills_service.SkillsRepository')
def test_bulk_create_skills_logs_failures(mock_repo_class, log_records):
    mock_repo = MagicMock()
    mock_repo_class.return_value = mock_repo
    mock_repo.update_skill.side_effect = [Exception("DB error"), None]
    service = SkillsService()
    result = service.bulk_create_skills([Skill(name="Python", description="Lang1"), Skill(name="Java", description="Lang2")])
    assert result == 1
    records = log_records(event="skills.save_failed")
    assert len(records) == 1
    assert records[0]["level"] == "error"
    assert records[0]["skill"] == "Python"
    assert records[0]["error"] == "DB error"

@pytest.mark.parametrize("method,repo_method,args", [
    ("bulk_update_skills", "update_skills_by_names", (["React", "Node"], {"verified": False})),
    ("bulk_delete_skills", "delete_skills_by_names", (["React", "Node"],)),
])
@patch('services.skills_service.SkillsRepository')
def test_bulk_skills_delegate_once(mock_repo_class, method, repo_method, args):
    mock_repo = MagicMock()
    mock_repo_class.return_value = mock_repo
    getattr(mock_repo, repo_method).return_value = 2
    assert getattr(SkillsService(), method)(*args) == 2
    getattr(mock_repo, repo_method).assert_called_once_with(*args)

@patch('services.skills_service.generate_category_review', return_value='Framework, AI')
@patch('services.skills_service.SkillsRepository')
def test_review_category_updates_skill(mock_repo_class, mock_generate):
    mock_repo = MagicMock()
    mock_repo_class.return_value = mock_repo
    mock_repo.find_by_name_case_insensitive.return_value = {'name': 'Ragas', 'description': 'Eval framework', 'category': ''}
    mock_repo.fetch_skill_context.return_value = 'Job context'
    mock_repo.fetch_categories.return_value = ['Framework', 'AI']
    service = SkillsService()
    assert service.review_category('ragas') == 'Framework, AI'
    mock_repo.update_skill.assert_called_once_with('Ragas', {'category': 'Framework, AI'})

@patch('services.skills_service.SkillsRepository')
def test_review_category_unknown_skill(mock_repo_class):
    mock_repo = MagicMock()
    mock_repo_class.return_value = mock_repo
    mock_repo.find_by_name_case_insensitive.return_value = None
    assert SkillsService().review_category('unknown') is None

@patch('services.skills_service.SkillsRepository')
def test_normalize_skill_name(mock_repo_class):
    mock_repo = MagicMock()
    mock_repo_class.return_value = mock_repo
    service = SkillsService()
    
    # Control M cases
    assert service._normalize_skill_name("Control-m") == "Control M"
    assert service._normalize_skill_name("control m") == "Control M"
    
    # Generic replacement tests
    assert service._normalize_skill_name("React-Native") == "React Native"
    assert service._normalize_skill_name("Node_js") == "Node Js" # _ replaced by space
    assert service._normalize_skill_name("Node.js") == "Node.Js" # . preserved (Title case makes it Node.Js)
    assert service._normalize_skill_name("C++") == "C++" # + preserved
    assert service._normalize_skill_name("C#") == "C#" # # preserved
    assert service._normalize_skill_name("multiple   spaces") == "Multiple Spaces"
    assert service._normalize_skill_name("special@char") == "Special Char"

