import unittest
from skill_matching import skill_matches


class TestSkillMatching(unittest.TestCase):

    def test_exact_match(self):
        self.assertTrue(skill_matches("Python developer", "python"))

    def test_false_positive_java(self):
        self.assertFalse(skill_matches("JavaScript developer", "java"))

    def test_machine_learning_alias(self):
        self.assertTrue(skill_matches("Experienced in ML", "machine learning"))

    def test_node_express_separation(self):
        self.assertFalse(skill_matches("Node.js developer", "express"))

    def test_react_alias(self):
        self.assertTrue(skill_matches("ReactJS developer", "react"))

    def test_reverse_react_alias(self):
        self.assertTrue(skill_matches("React developer", "ReactJS"))

    def test_reverse_javascript_alias(self):
        self.assertTrue(skill_matches("JavaScript developer", "JS"))

    def test_cpp_matching(self):
        self.assertTrue(skill_matches("C++ developer", "C++"))

    def test_java_javascript_separation(self):
        self.assertFalse(skill_matches("Java developer", "JavaScript"))

    def test_case_insensitive(self):
        self.assertTrue(skill_matches("PYTHON developer", "Python"))

    def test_database_separation(self):
        self.assertFalse(skill_matches("PostgreSQL developer", "MySQL"))

    def test_js_not_match_html(self):
        self.assertFalse(skill_matches("HTML developer", "JS"))

    def test_ml_not_match_html(self):
        self.assertFalse(skill_matches("HTML developer", "ML"))

    def test_react_dot_js_alias(self):
        self.assertTrue(skill_matches("React.js developer", "react"))

    def test_nodejs_alias(self):
        self.assertTrue(skill_matches("NodeJS developer", "node.js"))

    def test_expressjs_alias(self):
        self.assertTrue(skill_matches("ExpressJS developer", "express"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
