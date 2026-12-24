from unittest.mock import patch
import pytest
from repositories.skills_repository import SkillsRepository
from models.skill import LearningPathLink, Skill
from commonlib.test.db_mock_util import create_mock_db
@patch('repositories.skills_repository.MysqlUtil')
@patch('repositories.skills_repository.getConnection')
def test_list_skills(mock_get_connection, mock_mysql_util):
    mock_db = create_mock_db(count=2, fetchAll=[
        ('Python', 'Programming language', '["basics", "advanced"]', 0, 0, 'Language', 0),
        ('JavaScript', 'Web language', None, 0, 0, 'Language', 0)
    ])
    mock_mysql_util.return_value = mock_db
    repo = SkillsRepository()
    result = repo.list_skills({})
    assert len(result['items']) == 2
    assert result['total'] == 2
    assert result['page'] == 1
    assert result['size'] == 20
    assert result['items'][0].name == 'Python'
    assert len(result['items'][0].learning_path) == 2
@patch('repositories.skills_repository.MysqlUtil')
@patch('repositories.skills_repository.getConnection')
def test_list_skills_reads_enrich_error(mock_get_connection, mock_mysql_util):
    mock_db = create_mock_db(count=1, fetchAll=[
        ('Python', '', None, 0, 1, 'Language', 0, 1, 'timeout'),
    ])
    mock_mysql_util.return_value = mock_db
    assert SkillsRepository().list_skills({})['items'][0].enrich_error == 'timeout'
@patch('repositories.skills_repository.MysqlUtil')
@patch('repositories.skills_repository.getConnection')
def test_list_skills_reads_source_tagged_links(mock_get_connection, mock_mysql_util):
    mock_db = create_mock_db(count=1, fetchAll=[
        ('Python', 'Language', '[{"url": "https://docs.python.org/3/", "source": "llm"}]', 0, 0, 'Language', 0),
    ])
    mock_mysql_util.return_value = mock_db
    repo = SkillsRepository()
    skills = repo.list_skills({})
    assert skills['items'][0].learning_path == [LearningPathLink(url='https://docs.python.org/3/', source='llm')]
@patch('repositories.skills_repository.MysqlUtil')
@patch('repositories.skills_repository.getConnection')
def test_list_skills_logs_unparseable_learning_path(mock_get_connection, mock_mysql_util, log_records):
    mock_db = create_mock_db(count=1, fetchAll=[
        ('Python', 'Programming language', 'not-json', 0, 0, 'Language', 0),
    ])
    mock_mysql_util.return_value = mock_db
    repo = SkillsRepository()
    skills = repo.list_skills({})
    assert skills['items'][0].learning_path == []
    records = log_records(event="skills.parse_failed")
    assert len(records) == 1
    assert records[0]["level"] == "warning"
    assert records[0]["skill"] == 'Python'
    assert records[0]["field"] == 'learning_path'
    assert records[0]["source"] == 'list_skills'
@patch('repositories.skills_repository.MysqlUtil')
@patch('repositories.skills_repository.getConnection')
def test_create_skill(mock_get_connection, mock_mysql_util):
    mock_db = create_mock_db()
    mock_mysql_util.return_value = mock_db
    repo = SkillsRepository()
    skill = Skill(name="Python", description="Language", learning_path=["basics"], disabled=False)
    result = repo.create_skill(skill)
    assert result == "Python"
    mock_db.executeAndCommit.assert_called_once()
@patch('repositories.skills_repository.MysqlUtil')
@patch('repositories.skills_repository.getConnection')
def test_update_skill(mock_get_connection, mock_mysql_util):
    mock_db = create_mock_db(fetchOne=('Python',))
    mock_mysql_util.return_value = mock_db
    repo = SkillsRepository()
    result = repo.update_skill('Python', {'description': 'Updated'})
    assert result == 'Python'
    mock_db.executeAndCommit.assert_called_once()
@patch('repositories.skills_repository.MysqlUtil')
@patch('repositories.skills_repository.getConnection')
def test_update_skill_not_found(mock_get_connection, mock_mysql_util):
    mock_db = create_mock_db(fetchOne=None)
    mock_mysql_util.return_value = mock_db
    repo = SkillsRepository()
    result = repo.update_skill('Unknown', {'description': 'Test'})
    assert result is None
@patch('repositories.skills_repository.MysqlUtil')
@patch('repositories.skills_repository.getConnection')
def test_delete_skill(mock_get_connection, mock_mysql_util):
    mock_db = create_mock_db(executeAndCommit=1)
    mock_mysql_util.return_value = mock_db
    repo = SkillsRepository()
    result = repo.delete_skill('Python')
    assert result is True
@patch('repositories.skills_repository.MysqlUtil')
@patch('repositories.skills_repository.getConnection')
def test_delete_skill_not_found_returns_false(mock_get_connection, mock_mysql_util):
    mock_db = create_mock_db(executeAndCommit=0)
    mock_mysql_util.return_value = mock_db
    repo = SkillsRepository()
    result = repo.delete_skill('Missing')
    assert result is False
@patch('repositories.skills_repository.MysqlUtil')
@patch('repositories.skills_repository.getConnection')
def test_list_skills_invalid_json(mock_get_connection, mock_mysql_util):
    mock_db = create_mock_db(count=1, fetchAll=[
        ('Python', 'Language', 'not-json', 0, 0, 'Language', 0),
    ])
    mock_mysql_util.return_value = mock_db
    repo = SkillsRepository()
    skills = repo.list_skills({})
    assert len(skills['items']) == 1
    assert skills['items'][0].learning_path == []
@patch('repositories.skills_repository.MysqlUtil')
@patch('repositories.skills_repository.getConnection')
def test_find_by_name_case_insensitive_found(mock_get_connection, mock_mysql_util):
    mock_db = create_mock_db(fetchOne=('Python', 'Language', '["a"]', 0, 1, 'Language', 1))
    mock_mysql_util.return_value = mock_db
    repo = SkillsRepository()
    result = repo.find_by_name_case_insensitive('python')
    assert result['name'] == 'Python'
    assert result['learning_path'] == [{'url': 'a', 'source': 'unknown'}]
    assert result['ai_enriched'] is True
    assert result['enrich_requested'] is True
@patch('repositories.skills_repository.MysqlUtil')
@patch('repositories.skills_repository.getConnection')
def test_find_by_name_case_insensitive_not_found(mock_get_connection, mock_mysql_util):
    mock_db = create_mock_db(fetchOne=None)
    mock_mysql_util.return_value = mock_db
    repo = SkillsRepository()
    result = repo.find_by_name_case_insensitive('missing')
    assert result is None
@patch('repositories.skills_repository.MysqlUtil')
@patch('repositories.skills_repository.getConnection')
def test_find_by_name_case_insensitive_invalid_json(mock_get_connection, mock_mysql_util):
    mock_db = create_mock_db(fetchOne=('Python', 'Language', 'bad-json', 0, 0, 'Language', 0))
    mock_mysql_util.return_value = mock_db
    repo = SkillsRepository()
    result = repo.find_by_name_case_insensitive('python')
    assert result['learning_path'] == []
@patch('repositories.skills_repository.MysqlUtil')
@patch('repositories.skills_repository.getConnection')
def test_update_skill_all_fields(mock_get_connection, mock_mysql_util):
    mock_db = create_mock_db(fetchOne=('Python',))
    mock_mysql_util.return_value = mock_db
    repo = SkillsRepository()
    result = repo.update_skill('Python', {
        'description': 'Updated',
        'learning_path': ['x'],
        'disabled': True,
        'ai_enriched': True,
        'enrich_requested': True,
        'enrich_error': 'timeout',
        'category': 'Language',
    })
    assert result == 'Python'
    mock_db.executeAndCommit.assert_called_once()
    query = mock_db.executeAndCommit.call_args[0][0]
    assert 'disabled = %s' in query
    assert 'enrich_requested = %s' in query
    assert 'enrich_error = %s' in query
@patch('repositories.skills_repository.MysqlUtil')
@patch('repositories.skills_repository.getConnection')
def test_update_skill_learning_path_none(mock_get_connection, mock_mysql_util):
    mock_db = create_mock_db(fetchOne=('Python',))
    mock_mysql_util.return_value = mock_db
    repo = SkillsRepository()
    result = repo.update_skill('Python', {'learning_path': None})
    assert result == 'Python'
@patch('repositories.skills_repository.MysqlUtil')
@patch('repositories.skills_repository.getConnection')
def test_update_skill_no_fields(mock_get_connection, mock_mysql_util):
    mock_db = create_mock_db(fetchOne=('Python',))
    mock_mysql_util.return_value = mock_db
    repo = SkillsRepository()
    result = repo.update_skill('Python', {})
    assert result == 'Python'
    mock_db.executeAndCommit.assert_not_called()
@pytest.mark.parametrize("method,args,expected_query,expected_params", [
    ("update_skills_by_names", (["React", "Node"], {"verified": False}),
     "UPDATE job_skills SET verified = %s WHERE name IN (%s, %s)", [False, "React", "Node"]),
    ("delete_skills_by_names", (["React", "Node"],),
     "DELETE FROM job_skills WHERE name IN (%s, %s)", ["React", "Node"]),
    ("update_skills_by_names", (["React"], {"learning_path": [{"url": "https://react.dev", "source": "llm"}]}),
     "UPDATE job_skills SET learning_path = %s WHERE name IN (%s)", ['[{"url": "https://react.dev", "source": "llm"}]', "React"]),
])
@patch('repositories.skills_repository.MysqlUtil')
@patch('repositories.skills_repository.getConnection')
def test_bulk_skills_single_statement(mock_get_connection, mock_mysql_util, method, args, expected_query, expected_params):
    mock_db = create_mock_db(executeAndCommit=2)
    mock_mysql_util.return_value = mock_db
    assert getattr(SkillsRepository(), method)(*args) == 2
    mock_db.executeAndCommit.assert_called_once_with(expected_query, expected_params)
@patch('repositories.skills_repository.MysqlUtil')
@patch('repositories.skills_repository.getConnection')
def test_bulk_skills_empty_names_no_op(mock_get_connection, mock_mysql_util):
    mock_db = create_mock_db()
    mock_mysql_util.return_value = mock_db
    repo = SkillsRepository()
    assert repo.update_skills_by_names([], {"verified": False}) == 0
    assert repo.delete_skills_by_names([]) == 0
    mock_db.executeAndCommit.assert_not_called()
