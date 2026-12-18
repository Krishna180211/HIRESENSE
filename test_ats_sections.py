import unittest
from datasetrag import calculate_ats_score


class TestATSSections(unittest.TestCase):

    def test_all_sections_present(self):
        resume = """
        Education
        B.Tech Computer Science

        Experience
        Software Developer Intern

        Skills
        Python, Java, SQL

        Projects
        HireSense Job Matching System
        """

        result = calculate_ats_score(
            resume,
            [],
            "Python developer role"
        )

        self.assertEqual(result["missing_sections"], [])

    def test_missing_sections(self):
        resume = """
        Education
        B.Tech Computer Science

        Skills
        Python, Java
        """

        result = calculate_ats_score(
            resume,
            [],
            "Python developer role"
        )

        self.assertCountEqual(
            result["missing_sections"],
            ["experience", "projects"]
        )

    def test_incidental_mentions_do_not_count_as_sections(self):
        resume = """
        I am interested in education and have gained experience
        developing software. My skills include Python and Java.
        I have worked on several academic projects.
        """

        result = calculate_ats_score(
            resume,
            [],
            "Python developer role"
        )

        self.assertCountEqual(
            result["missing_sections"],
            ["education", "experience", "skills", "projects"]
        )

if __name__ == "__main__":
    unittest.main()