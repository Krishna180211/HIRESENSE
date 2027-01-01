import unittest

from candidate_ranking import rank_jobs_for_query


class TestManualQueryRanking(unittest.TestCase):

    def test_relevant_title_beats_unrelated_high_score(self):
        jobs = [
            {"JobID": "CLOUD", "Title": "Senior Cloud Engineer",
             "Location": "London", "hybrid_score": 99},
            {"JobID": "PYTHON", "Title": "Python Developer",
             "Location": "Chennai", "hybrid_score": 60},
            {"JobID": "PRODUCT", "Title": "Product Engineer",
             "Location": "Germany", "hybrid_score": 95}
        ]

        results = rank_jobs_for_query("Python Developer", jobs)
        self.assertEqual(results[0]["JobID"], "PYTHON")

    def test_india_first_for_equally_relevant_jobs(self):
        jobs = [
            {"JobID": "UK", "Title": "Python Developer",
             "Location": "London", "hybrid_score": 99},
            {"JobID": "INDIA", "Title": "Python Developer",
             "Location": "Chennai", "hybrid_score": 60}
        ]

        results = rank_jobs_for_query("Python Developer", jobs)
        self.assertEqual(results[0]["JobID"], "INDIA")

    def test_international_matches_are_retained(self):
        jobs = [
            {"JobID": "INDIA", "Title": "Python Developer",
             "Location": "Chennai", "hybrid_score": 80},
            {"JobID": "UK", "Title": "Python Backend Developer",
             "Location": "London", "hybrid_score": 90}
        ]

        results = rank_jobs_for_query("Python Developer", jobs)
        self.assertEqual(len(results), 2)
        self.assertEqual(
            {job["JobID"] for job in results},
            {"INDIA", "UK"}
        )


if __name__ == "__main__":
    unittest.main()
