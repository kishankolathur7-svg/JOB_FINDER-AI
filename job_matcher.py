def rank_jobs(resume, jobs, find_skills):
    resume_skills = set(find_skills(resume))
    ranked_jobs = []

    for job in jobs:
        required = find_skills(job.get("description", ""))
        matched = [skill for skill in required if skill in resume_skills]
        missing = [skill for skill in required if skill not in resume_skills]

        # None means no recognized skills, rather than a measured 0% match.
        score = round(len(matched) / len(required) * 100) if required else None

        ranked_jobs.append({
            "job": job,
            "score": score,
            "matches": matched,
            "missing": missing,
        })

    return sorted(
        ranked_jobs,
        key=lambda result: -1 if result["score"] is None else result["score"],
        reverse=True,
    )


if __name__ == "__main__":
    from app import find_skills

    sample_resume = "Software engineer with experience in Python and SQL."
    sample_jobs = [
        {"title": "Software Engineer", "description": "Python, SQL, JavaScript"},
        {"title": "Data Intern", "description": "Python, SQL"},
        {"title": "Frontend Intern", "description": "HTML, CSS, JavaScript"},
        {"title": "General Internship", "description": "Willingness to learn"},
    ]

    results = rank_jobs(sample_resume, sample_jobs, find_skills)

    assert [result["score"] for result in results] == [100, 67, 0, None]
    assert results[1]["matches"] == ["Python", "SQL"]
    assert results[1]["missing"] == ["JavaScript"]

    for result in results:
        title = result["job"]["title"]
        score = result["score"]
        score_label = "Not scored" if score is None else f"{score}%"
        print(f"{title}: {score_label}")