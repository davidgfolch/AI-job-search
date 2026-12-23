from unittest.mock import patch
from models.skill import Skill, SkillsListResponse

@patch('services.skills_service.SkillsService.list_skills')
def test_list_skills(mock_list, client):
    mock_skills = SkillsListResponse(
        items=[
            Skill(name="Python", description="Programming language", learning_path=["basics", "advanced"], disabled=False),
            Skill(name="JavaScript", description="Web language", learning_path=["js101"], disabled=False)
        ],
        total=2,
        page=1,
        size=20,
    )
    mock_list.return_value = mock_skills
    response = client.get("/api/skills")
    assert response.status_code == 200
    assert len(response.json()["items"]) == 2
    assert response.json()["total"] == 2
    assert response.json()["items"][0]["name"] == "Python"

@patch('services.skills_service.SkillsService.create_skill')
@patch('repositories.skills_repository.SkillsRepository.find_by_name_case_insensitive')
def test_create_skill(mock_find, mock_create, client):
    mock_find.return_value = None
    mock_create.return_value = "Python"
    skill_data = {"name": "Python", "description": "Programming language", "learning_path": ["basics"], "disabled": False}
    response = client.post("/api/skills/Python", json=skill_data)
    assert response.status_code == 200
    assert response.json() == "Python"

@patch('services.skills_service.SkillsService.update_skill')
def test_update_skill(mock_update, client):
    mock_update.return_value = "Python"
    update_data = {"name": "Python", "description": "Updated description"}
    response = client.put("/api/skills/Python", json=update_data)
    assert response.status_code == 200
    assert response.json() == "Python"

@patch('services.skills_service.SkillsService.update_skill')
def test_update_skill_not_found(mock_update, client):
    mock_update.return_value = None
    update_data = {"name": "Unknown", "description": "Test"}
    response = client.put("/api/skills/Unknown", json=update_data)
    assert response.status_code == 404

@patch('services.skills_service.SkillsService.review_category', return_value='Framework, AI')
def test_review_skill_category(mock_review, client):
    response = client.post("/api/skills/Ragas/review-category")
    assert response.status_code == 200
    assert response.json() == 'Framework, AI'


@patch('services.skills_service.SkillsService.review_category', return_value=None)
def test_review_skill_category_not_found(mock_review, client):
    response = client.post("/api/skills/Unknown/review-category")
    assert response.status_code == 404


@patch('services.skills_service.SkillsService.delete_skill')
def test_delete_skill(mock_delete, client):
    mock_delete.return_value = True
    response = client.delete("/api/skills/Python")
    assert response.status_code == 200
    assert response.json()["status"] == "success"

@patch('services.skills_service.SkillsService.delete_skill')
def test_delete_skill_not_found(mock_delete, client):
    mock_delete.return_value = False
    response = client.delete("/api/skills/Unknown")
    assert response.status_code == 404

@patch('services.skills_service.SkillsService.bulk_update_skills', return_value=2)
def test_bulk_update_skills(mock_bulk_update, client):
    response = client.post("/api/skills/bulk", json={"names": ["React", "Node"], "updates": {"verified": False}})
    assert response.status_code == 200
    assert response.json() == {"updated": 2}
    mock_bulk_update.assert_called_once_with(["React", "Node"], {"verified": False})

@patch('services.skills_service.SkillsService.bulk_delete_skills', return_value=2)
def test_bulk_delete_skills(mock_bulk_delete, client):
    response = client.post("/api/skills/bulk/delete", json={"names": ["React", "Node"]})
    assert response.status_code == 200
    assert response.json() == {"deleted": 2}
    mock_bulk_delete.assert_called_once_with(["React", "Node"])
