
import unittest

from candidate_ranking import (
    build_candidate_profile,
    parse_experience,
    check_job_eligibility,
    calculate_experience_score,
    rank_jobs_for_candidate,
    rank_jobs_for_query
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


    def test_technical_candidate_matches_ai_role(self):
        from candidate_ranking import calculate_role_relevance_score

        profile = {
            "resume_text": "Python developer with Agentic AI, LLM and RAG projects",
            "project_text": "Built an AI chatbot using Python and RAG",
            "skills": ["Python", "Agentic AI", "RAG"]
        }

        job = {
            "Title": "Junior AI Engineer",
            "Skills": "Python, Machine Learning, LLM"
        }

        self.assertEqual(
            calculate_role_relevance_score(profile, job), 100
        )

    def test_technical_candidate_matches_web_role(self):
        from candidate_ranking import calculate_role_relevance_score

        profile = {
            "resume_text": "JavaScript and React web developer",
            "skills": ["JavaScript", "React", "Node.js"]
        }

        job = {
            "Title": "Junior Full Stack Developer",
            "Skills": "React, Node.js, JavaScript"
        }

        self.assertEqual(
            calculate_role_relevance_score(profile, job), 100
        )

    def test_sales_role_is_demoted_for_technical_candidate(self):
        from candidate_ranking import calculate_role_relevance_score

        profile = {
            "resume_text": "Python developer and AI engineer",
            "skills": ["Python", "Machine Learning", "RAG"]
        }

        job = {
            "Title": "Sales Account Executive",
            "Skills": "Lead generation, prospecting, sales"
        }

        self.assertEqual(
            calculate_role_relevance_score(profile, job), 5
        )

    def test_ambiguous_job_role_remains_neutral(self):
        from candidate_ranking import calculate_role_relevance_score

        profile = {
            "resume_text": "Python developer",
            "skills": ["Python"]
        }

        job = {
            "Title": "Graduate Associate",
            "Skills": ""
        }

        self.assertEqual(
            calculate_role_relevance_score(profile, job), 50
        )

    def test_role_relevance_changes_ranking(self):
        profile = {
            "experience_years": 0,
            "preferred_job_type": "Full-time",
            "resume_text": "Python developer with AI and RAG projects",
            "skills": ["Python", "Agentic AI", "RAG"]
        }

        jobs = [
            {
                "JobID": "SALES",
                "Title": "Sales Account Executive",
                "Skills": "Lead generation, sales",
                "YearsOfExperience": "0-1",
                "JobType": "Full-time",
                "Location": "Chennai",
                "hybrid_score": 90
            },
            {
                "JobID": "AI",
                "Title": "Junior AI Engineer",
                "Skills": "Python, RAG, Machine Learning",
                "YearsOfExperience": "0-1",
                "JobType": "Full-time",
                "Location": "Chennai",
                "hybrid_score": 75
            }
        ]

        results = rank_jobs_for_candidate(
            profile, jobs, {"SALES": 95, "AI": 80}
        )

        self.assertEqual(results[0]["JobID"], "AI")
        self.assertEqual(results[0]["role_relevance_score"], 100)
        self.assertEqual(results[1]["role_relevance_score"], 5)

    def test_india_first_ordering_survives_role_relevance(self):
        profile = {
            "experience_years": 0,
            "resume_text": "Python developer",
            "skills": ["Python"]
        }

        jobs = [
            {
                "JobID": "INTERNATIONAL",
                "Title": "Python Developer",
                "Skills": "Python",
                "YearsOfExperience": "0-1",
                "Location": "London",
                "hybrid_score": 95
            },
            {
                "JobID": "INDIA",
                "Title": "Python Developer",
                "Skills": "Python",
                "YearsOfExperience": "0-1",
                "Location": "Chennai",
                "hybrid_score": 60
            }
        ]

        results = rank_jobs_for_candidate(profile, jobs)

        self.assertEqual(results[0]["JobID"], "INDIA")
        self.assertEqual(results[1]["JobID"], "INTERNATIONAL")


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

    def test_business_operations_role_is_demoted_despite_python_sql(self):
        from candidate_ranking import calculate_role_relevance_score

        profile = {
            "resume_text": "Python developer with AI and RAG projects",
            "skills": ["Python", "SQL", "Agentic AI", "RAG"]
        }
        job = {
            "Title": "Intern Strategic Projects & Business Operations",
            "Skills": "Python, SQL, data analytics"
        }

        self.assertEqual(
            calculate_role_relevance_score(profile, job), 5
        )

    def test_solutions_consultant_is_not_mistaken_for_data_role(self):
        from candidate_ranking import calculate_role_relevance_score

        profile = {
            "resume_text": "Python developer with AI projects",
            "skills": ["Python", "SQL", "RAG"]
        }
        job = {
            "Title": "Senior Solutions Consultant",
            "Skills": "Python, SQL, machine learning"
        }

        self.assertEqual(
            calculate_role_relevance_score(profile, job), 5
        )

    def test_economics_role_is_demoted_despite_technical_keywords(self):
        from candidate_ranking import calculate_role_relevance_score

        profile = {
            "resume_text": "Python developer",
            "skills": ["Python", "SQL"]
        }
        job = {
            "Title": "Senior Associate - Antitrust & Competition Economics",
            "Skills": "Python, SQL, data analysis"
        }

        self.assertEqual(
            calculate_role_relevance_score(profile, job), 5
        )

    def test_deployment_strategist_is_demoted(self):
        from candidate_ranking import calculate_role_relevance_score

        profile = {
            "resume_text": "Python developer with AI projects",
            "skills": ["Python", "RAG"]
        }
        job = {
            "Title": "Deployment Strategist",
            "Skills": "Python, SQL"
        }

        self.assertEqual(
            calculate_role_relevance_score(profile, job), 5
        )

    def test_unrelated_internship_score_is_capped(self):
        profile = {
            "experience_years": 0,
            "resume_text": "Python developer with AI projects",
            "skills": ["Python", "RAG"]
        }
        job = {
            "JobID": "DEPLOY",
            "Title": "Deployment Strategist, Internship",
            "Skills": "Python, SQL",
            "YearsOfExperience": "0-1",
            "Location": "Paris",
            "hybrid_score": 99
        }

        results = rank_jobs_for_candidate(
            profile, [job], {"DEPLOY": 99}
        )

        self.assertEqual(results[0]["role_relevance_score"], 5)
        self.assertLessEqual(results[0]["final_score"], 45)

    def test_data_engineer_title_remains_relevant(self):
        from candidate_ranking import calculate_role_relevance_score

        profile = {
            "resume_text": "Python developer with SQL projects",
            "skills": ["Python", "SQL"]
        }
        job = {
            "Title": "Junior Data Engineer",
            "Skills": "Python, SQL, ETL"
        }

        self.assertEqual(
            calculate_role_relevance_score(profile, job), 100
        )



    def test_senior_role_gets_lower_score_for_fresher(self):
        self.assertEqual(
            calculate_experience_score(
                {"experience_years": 0},
                {"Title": "Senior Data Engineer"}
            ),
            15
        )

    def test_senior_role_penalty_applies_with_numeric_requirement(self):
        self.assertEqual(
            calculate_experience_score(
                {"experience_years": 0},
                {
                    "Title": "Senior Data Engineer",
                    "YearsOfExperience": "0-1"
                }
            ),
            15
        )

    def test_entry_level_role_keeps_high_experience_score(self):
        self.assertEqual(
            calculate_experience_score(
                {"experience_years": 0},
                {
                    "Title": "Junior Python Developer",
                    "YearsOfExperience": "0-1"
                }
            ),
            100
        )

    def test_senior_role_remains_eligible_when_experience_unknown(self):
        result = check_job_eligibility(
            {"experience_years": 0},
            {"Title": "Senior Data Engineer"}
        )
        self.assertTrue(result["eligible"])




class TestManualQueryRanking(unittest.TestCase):

    def test_matching_job_title_beats_unrelated_high_score(self):
        jobs = [
            {
                "JobID": "CLOUD",
                "Title": "Senior Cloud Engineer",
                "Location": "London",
                "hybrid_score": 99
            },
            {
                "JobID": "PYTHON",
                "Title": "Python Developer",
                "Location": "Chennai",
                "hybrid_score": 60
            },
            {
                "JobID": "PRODUCT",
                "Title": "Product Engineer",
                "Location": "Germany",
                "hybrid_score": 95
            }
        ]

        results = rank_jobs_for_query("Python Developer", jobs)

        self.assertEqual(results[0]["JobID"], "PYTHON")
        self.assertGreater(
            results[0]["query_relevance_score"],
            results[1]["query_relevance_score"]
        )

    def test_india_first_when_role_relevance_matches(self):
        jobs = [
            {
                "JobID": "UK",
                "Title": "Python Developer",
                "Location": "London",
                "hybrid_score": 99
            },
            {
                "JobID": "INDIA",
                "Title": "Python Developer",
                "Location": "Chennai",
                "hybrid_score": 60
            }
        ]

        results = rank_jobs_for_query("Python Developer", jobs)

        self.assertEqual(results[0]["JobID"], "INDIA")
        self.assertEqual(results[1]["JobID"], "UK")

    def test_international_relevant_jobs_are_retained(self):
        jobs = [
            {
                "JobID": "INDIA",
                "Title": "Python Developer",
                "Location": "Chennai",
                "hybrid_score": 80
            },
            {
                "JobID": "UK",
                "Title": "Python Backend Developer",
                "Location": "London",
                "hybrid_score": 90
            }
        ]

        results = rank_jobs_for_query("Python Developer", jobs)

        self.assertEqual(len(results), 2)
        self.assertEqual(
            {job["JobID"] for job in results},
            {"INDIA", "UK"}
        )
if __name__ == "__main__":
    unittest.main()
