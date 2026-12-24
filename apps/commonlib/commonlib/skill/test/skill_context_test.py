import unittest
from commonlib.skill.skill_context import build_skill_context


class TestSkillContext(unittest.TestCase):
    def test_build_skill_context_parsing(self):
        rows = [
            ("['Python', 'Django']", "['Redis', 'Celery']"),
            ("Java, Spring Boot", "Kafka, Docker"),
            (None, "['React']"),
            ("['Terraform']", None),
            ("['Python']", ""),
        ]
        context = build_skill_context(rows, "Python")
        self.assertNotIn("Python", context)
        for tech in ["Django", "Redis", "Celery", "Java", "Spring Boot", "Kafka", "Docker", "React", "Terraform"]:
            self.assertIn(tech, context)

    def test_build_skill_context_empty(self):
        self.assertEqual(build_skill_context([], "Anything"), "")

    def test_build_skill_context_invalid_json_fallback_to_comma(self):
        context = build_skill_context([("not-a-valid-json", None)], "test")
        self.assertIn("not-a-valid-json", context)

    def test_build_skill_context_non_list_json(self):
        context = build_skill_context([('"just a string"', None)], "test")
        self.assertIn("just a string", context)

    def test_build_skill_context_sorted_limit_30(self):
        techs = [f"Tech{i}" for i in range(40)]
        context = build_skill_context([(", ".join(techs), None)], "X")
        items = [t.strip() for t in context.split(", ")]
        self.assertLessEqual(len(items), 30)

    def test_build_skill_context_comma_fallback(self):
        context = build_skill_context([("React, Angular, Vue", None)], "X")
        for tech in ["React", "Angular", "Vue"]:
            self.assertIn(tech, context)

    def test_build_skill_context_both_columns(self):
        context = build_skill_context([("Python", "Django")], "X")
        self.assertIn("Python", context)
        self.assertIn("Django", context)

    def test_build_skill_context_adds_bounded_job_snippets(self):
        rows = [("Python", "Django", f"Job {i}", "x" * 500) for i in range(5)]
        context = build_skill_context(rows, "Python")
        self.assertIn("Job context: Job 0", context)
        self.assertLessEqual(context.count(" | "), 2)
        self.assertNotIn("x" * 300, context)

    def test_build_skill_context_ignores_rows_without_snippet_columns(self):
        context = build_skill_context([("Python", None)], "Python")
        self.assertEqual(context, "")
        self.assertNotIn("Job context", context)


if __name__ == '__main__':
    unittest.main()
