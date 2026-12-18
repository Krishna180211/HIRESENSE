from hiresense_graph import run_hiresense

result = run_hiresense(
    user_prompt="Python developer internship",
    linkedin_pdf_path="/Users/krishnasai/Desktop/HIRESENSE/Profile.pdf",
    location="Chennai",
    top_k=1
)

print("\n========== FINAL STATE VALIDATION ==========")

print("\n1. STATE KEYS:")
print(list(result.keys()))

print("\n2. CANDIDATE PROFILE:")
print(result.get("candidate_profile"))

print("\n3. RESUME TEXT:")
print(result.get("resume_text", "")[:200])

print("\n4. PROJECT TEXT:")
print(result.get("project_text", "")[:200])

print("\n5. ATS SCORES:")
print(result.get("ats_scores"))

print("\n6. RANKING RESULTS:")
print(result.get("ranking_results"))

print("\n7. JOB ANALYSIS:")
print(result.get("job_analysis"))

print("\n8. FINAL RESULTS COUNT:")
print(len(result.get("final_results", [])))

print("\n========== VALIDATION COMPLETE ==========")