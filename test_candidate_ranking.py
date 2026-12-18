
import unittest

from candidate_ranking import (
    build_candidate_profile,
    parse_experience,
    check_job_eligibility,
    calculate_experience_score,
    rank_jobs_for_candidate
)


class TestCandidateRanking(unittest.TestCase):

    def test_build_candidate_profile(self):
        profile = build_candidate_profile(
            resume_text="Python Developer",
            project_text="Built an AI chatbot",
            skills=["Python", "SQL"],
            experience_years=2,
            preferred_job_type="Full-time"
        )

        self.assertEqual(profile["experience_years"], 2)
        self.assertEqual(profile["skills"], ["Python", "SQL"])
        self.assertEqual(profile["preferred_job_type"], "Full-time")

    def test_parse_experience(self):
        self.assertEqual(parse_experience("0-1"), (0.0, 1.0))
        self.assertEqual(parse_experience("2-3 years"), (2.0, 3.0))
        self.assertEqual(parse_experience("3+"), (3.0, None))
        self.assertEqual(parse_experience("5"), (5.0, 5.0))
        self.assertIsNone(parse_experience(None))
        self.assertIsNone(parse_experience("Unknown"))

    def test_job_eligibility_match(self):
        profile = {
            "experience_years": 3,
            "preferred_job_type": "Full-time"
        }

        job = {
            "YearsOfExperience": "2-4 years",
            "JobType": "Full-time"
        }

        result = check_job_eligibility(profile, job)

        self.assertTrue(result["eligible"])
        self.assertEqual(result["experience_status"], "match")
        self.assertEqual(result["job_type_status"], "match")

    def test_insufficient_experience(self):
        profile = {
            "experience_years": 1,
            "preferred_job_type": "Full-time"
        }

        job = {
            "YearsOfExperience": "2-4 years",
            "JobType": "Full-time"
        }

        result = check_job_eligibility(profile, job)

        self.assertFalse(result["eligible"])
        self.assertEqual(result["experience_status"], "insufficient")

    def test_missing_job_information(self):
        profile = {
            "experience_years": 2,
            "preferred_job_type": "Full-time"
        }

        job = {
            "YearsOfExperience": None,
            "JobType": None
        }

        result = check_job_eligibility(profile, job)

        self.assertTrue(result["eligible"])
        self.assertEqual(result["experience_status"], "unknown")
        self.assertEqual(result["job_type_status"], "unknown")

    def test_unknown_candidate_experience(self):
        profile = {
            "experience_years": None,
            "preferred_job_type": "Full-time"
        }

        job = {
            "YearsOfExperience": "3+ years",
            "JobType": "Full-time"
        }

        result = check_job_eligibility(profile, job)

        self.assertTrue(result["eligible"])
        self.assertEqual(result["experience_status"], "unknown")

    def test_experience_score(self):
        profile = {
            "experience_years": 3
        }

        job = {
            "YearsOfExperience": "2-4 years"
        }

        self.assertEqual(
            calculate_experience_score(profile, job), 100
        )

    def test_unknown_experience_score(self):
        profile = {
            "experience_years": None
        }

        job = {
            "YearsOfExperience": None
        }

        self.assertEqual(
            calculate_experience_score(profile, job), 50
        )

    def test_rank_jobs(self):
        profile = {
            "experience_years": 3,
            "preferred_job_type": "Full-time"
        }

        jobs = [
            {
                "JobID": "J1",
                "Title": "Python Developer",
                "YearsOfExperience": "2-4",
                "JobType": "Full-time",
                "hybrid_score": 90
            },
            {
                "JobID": "J2",
                "Title": "Data Analyst",
                "YearsOfExperience": "2-4",
                "JobType": "Internship",
                "hybrid_score": 70
            }
        ]

        ats_scores = {
            "J1": 95,
            "J2": 80
        }

        results = rank_jobs_for_candidate(
            profile, jobs, ats_scores
        )

        self.assertEqual(len(results), 2)
        self.assertEqual(results[0]["JobID"], "J1")
        self.assertGreaterEqual(
            results[0]["final_score"],
            results[1]["final_score"]
        )

    def test_unknown_job_type_remains_eligible(self):
        profile = {
            "experience_years": 2,
            "preferred_job_type": "Full-time"
        }

        job = {
            "JobID": "J3",
            "YearsOfExperience": "1-3",
            "JobType": None,
            "hybrid_score": 80
        }

        results = rank_jobs_for_candidate(profile, [job])

        self.assertEqual(len(results), 1)
        self.assertEqual(
            results[0]["eligibility"]["job_type_status"],
            "unknown"
        )
    
    def test_candidate_has_more_experience(self):
        profile = {
            "experience_years": 5,
            "preferred_job_type": "Full-time"
        }

        job = {
            "YearsOfExperience": "2-3 years",
            "JobType": "Full-time"
        }

        result = check_job_eligibility(profile, job)

        self.assertTrue(result["eligible"])
        self.assertEqual(result["experience_status"], "match")

    def test_job_type_mismatch_does_not_reject(self):
        profile = {
            "experience_years": 2,
            "preferred_job_type": "Full-time"
        }

        job = {
            "JobID": "J4",
            "YearsOfExperience": "1-3 years",
            "JobType": "Internship",
            "hybrid_score": 80
        }

        results = rank_jobs_for_candidate(profile, [job])

        self.assertEqual(len(results), 1)
        self.assertEqual(
            results[0]["eligibility"]["job_type_status"],
            "mismatch"
        )
        self.assertEqual(results[0]["job_type_score"], 25)

    def test_ats_score_influences_ranking(self):
        profile = {
            "experience_years": 2,
            "preferred_job_type": "Full-time"
        }

        jobs = [
            {
                "JobID": "J1",
                "YearsOfExperience": "1-3",
                "JobType": "Full-time",
                "hybrid_score": 80
            },
            {
                "JobID": "J2",
                "YearsOfExperience": "1-3",
                "JobType": "Full-time",
                "hybrid_score": 80
            }
        ]

        results = rank_jobs_for_candidate(
            profile,
            jobs,
            {"J1": 95, "J2": 50}
        )

        self.assertEqual(results[0]["JobID"], "J1")

    def test_hybrid_score_influences_ranking(self):
        profile = {
            "experience_years": 2,
            "preferred_job_type": "Full-time"
        }

        jobs = [
            {
                "JobID": "J1",
                "YearsOfExperience": "1-3",
                "JobType": "Full-time",
                "hybrid_score": 95
            },
            {
                "JobID": "J2",
                "YearsOfExperience": "1-3",
                "JobType": "Full-time",
                "hybrid_score": 50
            }
        ]

        results = rank_jobs_for_candidate(
            profile,
            jobs,
            {"J1": 80, "J2": 80}
        )

        self.assertEqual(results[0]["JobID"], "J1")

    def test_fresher_eligibility(self):
        profile = {
            "experience_years": 0,
            "preferred_job_type": "Full-time"
        }

        fresher_job = {
            "YearsOfExperience": "0-1",
            "JobType": "Full-time"
        }

        experienced_job = {
            "YearsOfExperience": "1-2",
            "JobType": "Full-time"
        }

        self.assertTrue(
            check_job_eligibility(profile, fresher_job)["eligible"]
        )

        self.assertFalse(
            check_job_eligibility(profile, experienced_job)["eligible"]
        )
if __name__ == "__main__":
    unittest.main()
