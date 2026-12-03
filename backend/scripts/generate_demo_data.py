"""Generate clearly labelled DEMO job dataset (126 jobs), CSV template, and evaluation benchmark."""

from __future__ import annotations

import csv
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "data"

DEMO_COMPANIES = [
    "NovaStack Labs (DEMO)",
    "AetherAI Systems (DEMO)",
    "QuantaData Corp (DEMO)",
    "VertexPulse Technologies (DEMO)",
    "LumenFlow Analytics (DEMO)",
    "VectorMesh AI (DEMO)",
    "CloudForge Solutions (DEMO)",
    "SynapseSearch Inc (DEMO)",
    "Kinetix Robotics & ML (DEMO)",
    "MetricWave Software (DEMO)",
    "DeepCortex Research (DEMO)",
    "PulseGrid Systems (DEMO)",
]

LOCATIONS = [
    ("Bangalore, India", "hybrid"),
    ("Remote", "remote"),
    ("Hyderabad, India", "hybrid"),
    ("Pune, India", "on-site"),
    ("San Francisco, CA", "hybrid"),
    ("New York, NY", "hybrid"),
    ("London, UK", "remote"),
    ("Singapore", "on-site"),
]

CATEGORY_BLUEPRINTS = {
    "Software Engineering": [
        ("Software Engineer - Full Stack", ["Python", "TypeScript", "React", "Next.js", "PostgreSQL", "Git"], ["Docker", "Tailwind CSS", "CI/CD"]),
        ("Junior Software Development Engineer", ["Python", "Java", "SQL", "REST APIs", "Git"], ["Docker", "Unit Testing", "AWS"]),
        ("Software Engineering Intern", ["Python", "JavaScript", "React", "SQL", "Git"], ["TypeScript", "FastAPI"]),
        ("Associate Platform Engineer", ["Go", "Python", "Docker", "Kubernetes", "PostgreSQL"], ["AWS", "CI/CD", "Redis"]),
        ("Graduate Software Engineer", ["TypeScript", "Node.js", "React", "PostgreSQL", "REST APIs"], ["Next.js", "Docker"]),
        ("Frontend & Design Systems Engineer", ["TypeScript", "React", "Next.js", "Tailwind CSS"], ["GraphQL", "Unit Testing"]),
        ("Cloud Application Developer", ["Python", "TypeScript", "AWS", "Docker", "SQL"], ["FastAPI", "PostgreSQL"]),
    ],
    "Backend Development": [
        ("Backend Engineer - Python & FastAPI", ["Python", "FastAPI", "PostgreSQL", "REST APIs", "Docker"], ["Redis", "SQLAlchemy", "Alembic"]),
        ("Backend Developer Intern", ["Python", "FastAPI", "SQL", "Git", "REST APIs"], ["PostgreSQL", "Docker"]),
        ("Distributed Systems Backend Engineer", ["Go", "Python", "PostgreSQL", "Microservices", "Docker"], ["Kubernetes", "Redis"]),
        ("API & Data Platform Backend Engineer", ["Python", "Django", "PostgreSQL", "REST APIs", "CI/CD"], ["Celery", "AWS"]),
        ("Junior Backend Infrastructure Engineer", ["Python", "SQL", "PostgreSQL", "Docker", "System Design"], ["FastAPI", "GCP"]),
        ("Node.js & TypeScript Backend Engineer", ["TypeScript", "Node.js", "PostgreSQL", "REST APIs"], ["Redis", "Docker"]),
        ("Database & Search Backend Engineer", ["Python", "PostgreSQL", "pgvector", "FastAPI", "SQL"], ["Docker", "CI/CD"]),
    ],
    "AI Engineering": [
        ("AI Engineer - LLMs & RAG", ["Python", "LLM", "RAG", "Vector Databases", "FastAPI"], ["PostgreSQL", "pgvector", "Docker"]),
        ("AI Engineering Intern - Agentic Workflows", ["Python", "LLM", "Function Calling", "RAG", "Prompt Engineering"], ["FastAPI", "Sentence Transformers"]),
        ("Applied Generative AI Engineer", ["Python", "LLM", "LangChain", "RAG", "PostgreSQL"], ["Docker", "AWS"]),
        ("Conversational AI Systems Engineer", ["Python", "LLM", "FastAPI", "REST APIs", "NLP"], ["pgvector", "Redis"]),
        ("Junior AI Platform Engineer", ["Python", "PyTorch", "LLM", "Docker", "REST APIs"], ["RAG", "CI/CD"]),
        ("AI Agent & Tooling Engineer", ["Python", "Function Calling", "LLM", "Pydantic", "FastAPI"], ["PostgreSQL", "Unit Testing"]),
        ("Enterprise Search & RAG Engineer", ["Python", "Semantic Search", "RAG", "pgvector", "Sentence Transformers"], ["PostgreSQL", "Docker"]),
    ],
    "Machine Learning": [
        ("Machine Learning Engineer - Ranking & RecSys", ["Python", "Machine Learning", "PyTorch", "Scikit-learn", "SQL"], ["PostgreSQL", "Docker"]),
        ("Machine Learning Intern", ["Python", "Machine Learning", "PyTorch", "Pandas", "NumPy"], ["Scikit-learn", "Git"]),
        ("Applied ML Engineer - Personalization", ["Python", "Machine Learning", "Deep Learning", "TensorFlow", "SQL"], ["AWS", "MLOps"]),
        ("Junior MLOps & Training Engineer", ["Python", "PyTorch", "Docker", "MLOps", "CI/CD"], ["Kubernetes", "AWS"]),
        ("Computer Vision & ML Engineer", ["Python", "Deep Learning", "PyTorch", "Computer Vision"], ["Docker", "NumPy"]),
        ("Fraud & Risk ML Engineer", ["Python", "Scikit-learn", "SQL", "Machine Learning", "Pandas"], ["Airflow", "AWS"]),
        ("Recommendation Systems Engineer", ["Python", "Machine Learning", "Information Retrieval", "PyTorch"], ["pgvector", "FastAPI"]),
    ],
    "Data Science": [
        ("Junior Data Scientist", ["Python", "SQL", "Scikit-learn", "Pandas", "Statistical Modeling"], ["NumPy", "A/B Testing"]),
        ("Data Science Intern", ["Python", "SQL", "Pandas", "Machine Learning", "NumPy"], ["Scikit-learn", "Git"]),
        ("Applied Data Scientist - Forecasting", ["Python", "Statistical Modeling", "SQL", "Pandas", "Scikit-learn"], ["Airflow", "Snowflake"]),
        ("Decision Science Analyst", ["Python", "SQL", "A/B Testing", "Statistical Modeling"], ["Pandas", "dbt"]),
        ("Data Scientist - Customer Intelligence", ["Python", "Machine Learning", "SQL", "Pandas", "NumPy"], ["Snowflake", "Scikit-learn"]),
        ("Quantitative Data Scientist", ["Python", "R", "Statistical Modeling", "SQL", "Pandas"], ["Machine Learning"]),
        ("Experimentation Data Scientist", ["Python", "A/B Testing", "SQL", "Statistical Modeling"], ["Spark", "Snowflake"]),
    ],
    "Data Analytics": [
        ("Junior Data Analyst", ["SQL", "Data Analytics", "Python", "Pandas"], ["Snowflake", "dbt"]),
        ("Data Analytics Intern", ["SQL", "Data Analytics", "Pandas", "Python"], ["Git", "NumPy"]),
        ("Business Intelligence & SQL Analyst", ["SQL", "Data Analytics", "Snowflake", "dbt"], ["Python", "Airflow"]),
        ("Growth Data Analyst", ["SQL", "Data Analytics", "A/B Testing", "Python"], ["Pandas", "dbt"]),
        ("Operations Data Analyst", ["SQL", "Pandas", "Data Analytics", "Python"], ["Airflow", "Snowflake"]),
        ("Marketing Attribution Analyst", ["SQL", "Data Analytics", "Statistical Modeling", "Python"], ["dbt"]),
        ("Analytics Engineer", ["SQL", "dbt", "Snowflake", "Python", "Airflow"], ["Data Engineering", "CI/CD"]),
    ],
    "Product Analytics": [
        ("Associate Product Analyst", ["SQL", "Product Analytics", "A/B Testing", "Python"], ["Pandas", "Data Analytics"]),
        ("Product Analytics Intern", ["SQL", "Product Analytics", "A/B Testing", "Data Analytics"], ["Python", "Pandas"]),
        ("Product Insights & Funnel Analyst", ["SQL", "Product Analytics", "Statistical Modeling", "A/B Testing"], ["Snowflake"]),
        ("User Retention Product Analyst", ["SQL", "Product Analytics", "Python", "Pandas", "A/B Testing"], ["dbt"]),
        ("Experimentation & Product Metrics Analyst", ["A/B Testing", "Product Analytics", "SQL", "Statistical Modeling"], ["Python"]),
        ("Growth Product Analyst", ["SQL", "Product Analytics", "A/B Testing", "Data Analytics"], ["Python", "Snowflake"]),
        ("Junior Product Data Specialist", ["SQL", "Product Analytics", "Pandas", "Data Analytics"], ["Git"]),
    ],
    "NLP Engineering": [
        ("NLP Engineer - Embeddings & Retrieval", ["Python", "NLP", "Sentence Transformers", "Hugging Face", "PyTorch"], ["pgvector", "Semantic Search"]),
        ("NLP Engineering Intern", ["Python", "NLP", "Hugging Face", "Natural Language Processing", "PyTorch"], ["Sentence Transformers", "RAG"]),
        ("LLM & Text Extraction Engineer", ["Python", "NLP", "LLM", "Hugging Face", "FastAPI"], ["Pydantic", "RAG"]),
        ("Conversational NLP Developer", ["Python", "Natural Language Processing", "NLP", "PyTorch", "REST APIs"], ["Docker", "LLM"]),
        ("Multilingual NLP Engineer", ["Python", "NLP", "Hugging Face", "Deep Learning", "PyTorch"], ["Sentence Transformers"]),
        ("Document Understanding NLP Engineer", ["Python", "NLP", "LLM", "Deep Learning", "FastAPI"], ["PostgreSQL", "RAG"]),
        ("Semantic Search & Query Understanding Engineer", ["Python", "NLP", "Semantic Search", "Information Retrieval", "Sentence Transformers"], ["pgvector"]),
    ],
    "Research Internships": [
        ("AI Research Intern - Retrieval & Grounding", ["Python", "PyTorch", "RAG", "Information Retrieval", "NLP"], ["Sentence Transformers", "LLM"]),
        ("Machine Learning Research Intern", ["Python", "PyTorch", "Deep Learning", "Machine Learning", "NumPy"], ["Hugging Face"]),
        ("NLP & Alignment Research Intern", ["Python", "NLP", "LLM", "PyTorch", "Hugging Face"], ["Deep Learning"]),
        ("Generative AI Systems Research Intern", ["Python", "LLM", "Function Calling", "RAG", "PyTorch"], ["FastAPI"]),
        ("Data Mining & Graph ML Research Intern", ["Python", "Machine Learning", "PyTorch", "NumPy", "Pandas"], ["Scikit-learn"]),
        ("Recommender Systems Research Intern", ["Python", "Information Retrieval", "Machine Learning", "PyTorch"], ["Semantic Search"]),
        ("Applied Statistics Research Intern", ["Python", "Statistical Modeling", "R", "NumPy", "Pandas"], ["Scikit-learn"]),
    ],
}


def generate() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    jobs_path = DATA_DIR / "demo_jobs.csv"
    template_path = DATA_DIR / "jobs_template.csv"
    eval_path = DATA_DIR / "evaluation_queries.json"

    fieldnames = [
        "external_id",
        "title",
        "company",
        "category",
        "description",
        "required_skills",
        "preferred_skills",
        "experience_requirements",
        "min_experience_years",
        "experience_level",
        "location",
        "employment_type",
        "work_mode",
        "salary_min",
        "salary_max",
        "salary_currency",
        "salary_text",
        "application_url",
        "posted_date",
        "source",
        "is_demo",
    ]

    with template_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerow(
            {
                "external_id": "EXT-EXAMPLE-001",
                "title": "Junior Python Backend Engineer",
                "company": "Example Company",
                "category": "Backend Development",
                "description": "Build and maintain FastAPI microservices backed by PostgreSQL.",
                "required_skills": "Python|FastAPI|PostgreSQL",
                "preferred_skills": "Docker|Redis",
                "experience_requirements": "0-2 years of backend development experience",
                "min_experience_years": "0",
                "experience_level": "entry",
                "location": "Remote",
                "employment_type": "full-time",
                "work_mode": "remote",
                "salary_min": "70000",
                "salary_max": "95000",
                "salary_currency": "USD",
                "salary_text": "$70,000 - $95,000 / year",
                "application_url": "https://example.com/jobs/EXT-EXAMPLE-001",
                "posted_date": "2026-11-15T00:00:00Z",
                "source": "csv_import",
                "is_demo": "false",
            }
        )

    rows = []
    base_date = datetime(2026, 11, 1, tzinfo=timezone.utc)
    counter = 1

    # 9 categories * 7 blueprints * 2 variants = 126 clearly labelled DEMO postings
    for cat_idx, (category, blueprints) in enumerate(CATEGORY_BLUEPRINTS.items()):
        for bp_idx, (title, req_skills, pref_skills) in enumerate(blueprints):
            for variant in range(2):
                ext_id = f"DEMO-JOB-{counter:03d}"
                company = DEMO_COMPANIES[(counter + cat_idx + variant) % len(DEMO_COMPANIES)]
                loc, default_mode = LOCATIONS[(counter + bp_idx + variant) % len(LOCATIONS)]

                is_intern = "Intern" in title or category == "Research Internships"
                emp_type = "internship" if is_intern else ("full-time" if variant == 0 or bp_idx % 3 != 0 else "full-time")
                exp_level = "intern" if is_intern else ("entry" if variant == 0 else "junior")
                min_yrs = 0.0 if is_intern else (0.0 if variant == 0 else 1.0)
                exp_req = (
                    "Currently enrolled B.Tech/M.S. student or recent graduate with relevant projects"
                    if is_intern
                    else ("0-1 years (fresh graduates welcome)" if variant == 0 else "1-2 years of hands-on experience")
                )

                # Vary work_mode nicely so Remote / Hybrid / On-site are well represented
                if variant == 1 and bp_idx % 2 == 0:
                    work_mode = "remote"
                    loc_display = "Remote (Bangalore / Global)" if (counter % 2 == 0) else "Remote"
                else:
                    work_mode = default_mode
                    loc_display = loc

                # Leave salary missing on ~25% of rows to test missing optional info handling
                if counter % 4 == 0:
                    sal_min, sal_max, sal_cur, sal_txt = "", "", "", ""
                elif is_intern:
                    sal_min, sal_max, sal_cur = 1800, 3200, "USD"
                    sal_txt = "$1,800 - $3,200 / month (DEMO)"
                elif "India" in loc_display or "Bangalore" in loc_display or "Hyderabad" in loc_display or "Pune" in loc_display:
                    sal_min, sal_max, sal_cur = 1200000, 2000000, "INR"
                    sal_txt = "INR 12L - 20L / year (DEMO)"
                else:
                    sal_min, sal_max, sal_cur = 85000, 120000, "USD"
                    sal_txt = "$85,000 - $120,000 / year (DEMO)"

                desc = (
                    f"[DEMO POSTING] {company} is seeking a {title} within our {category} team. "
                    f"You will collaborate with senior engineers to design, build, test, and deploy "
                    f"production systems leveraging {', '.join(req_skills[:4])}. "
                    f"Ideal candidates demonstrate hands-on project or internship depth in "
                    f"{', '.join(req_skills)} and familiarity with {', '.join(pref_skills)}. "
                    f"This role offers structured mentorship, code reviews, and measurable real-world impact."
                )

                rows.append(
                    {
                        "external_id": ext_id,
                        "title": title,
                        "company": company,
                        "category": category,
                        "description": desc,
                        "required_skills": "|".join(req_skills),
                        "preferred_skills": "|".join(pref_skills),
                        "experience_requirements": exp_req,
                        "min_experience_years": str(min_yrs),
                        "experience_level": exp_level,
                        "location": loc_display,
                        "employment_type": emp_type,
                        "work_mode": work_mode,
                        "salary_min": str(sal_min),
                        "salary_max": str(sal_max),
                        "salary_currency": sal_cur,
                        "salary_text": sal_txt,
                        "application_url": f"https://demo.careerpilot.local/apply/{ext_id}",
                        "posted_date": (base_date + timedelta(days=counter % 28)).isoformat(),
                        "source": "demo_csv",
                        "is_demo": "true",
                    }
                )
                counter += 1

    with jobs_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    # Build labelled evaluation queries referencing deterministic external_ids in demo_jobs.csv
    def find_ids(cat: str, keyword: str | None = None, emp: str | None = None) -> list[dict]:
        matches = []
        for r in rows:
            if r["category"] != cat:
                continue
            if emp and r["employment_type"] != emp:
                continue
            blob = f"{r['title']} {r['required_skills']} {r['preferred_skills']}".lower()
            if keyword and keyword.lower() not in blob:
                continue
            matches.append(r)
        return matches

    eval_queries = [
        {
            "query_key": "q_ai_rag_intern",
            "query_text": "AI engineering internship building LLM agents, RAG pipelines, and FastAPI backends in Python",
            "category": "AI Engineering",
            "candidate_context": {"skills": ["Python", "LLM", "RAG", "FastAPI", "PostgreSQL", "Function Calling"]},
            "judgments": [
                {"external_id": r["external_id"], "relevance_grade": 3 if "Intern" in r["title"] or "RAG" in r["title"] else 2}
                for r in find_ids("AI Engineering")[:8]
            ] + [
                {"external_id": r["external_id"], "relevance_grade": 1}
                for r in find_ids("NLP Engineering", "LLM")[:3]
            ],
        },
        {
            "query_key": "q_backend_fastapi",
            "query_text": "Entry level Python FastAPI backend developer working with PostgreSQL, pgvector, and Docker",
            "category": "Backend Development",
            "candidate_context": {"skills": ["Python", "FastAPI", "PostgreSQL", "pgvector", "Docker", "REST APIs"]},
            "judgments": [
                {"external_id": r["external_id"], "relevance_grade": 3 if "FastAPI" in r["required_skills"] or "pgvector" in r["required_skills"] else 2}
                for r in find_ids("Backend Development")[:8]
            ],
        },
        {
            "query_key": "q_nlp_semantic",
            "query_text": "NLP engineer working on sentence transformers, dense embeddings, Hugging Face, and semantic retrieval",
            "category": "NLP Engineering",
            "candidate_context": {"skills": ["Python", "NLP", "Sentence Transformers", "Hugging Face", "PyTorch", "Semantic Search"]},
            "judgments": [
                {"external_id": r["external_id"], "relevance_grade": 3 if "Sentence Transformers" in r["required_skills"] or "Embeddings" in r["title"] else 2}
                for r in find_ids("NLP Engineering")[:8]
            ] + [
                {"external_id": r["external_id"], "relevance_grade": 1}
                for r in find_ids("AI Engineering", "Semantic Search")[:2]
            ],
        },
        {
            "query_key": "q_ml_recsys",
            "query_text": "Machine learning engineer focused on recommendation systems, ranking models, and PyTorch",
            "category": "Machine Learning",
            "candidate_context": {"skills": ["Python", "Machine Learning", "PyTorch", "Scikit-learn", "Information Retrieval"]},
            "judgments": [
                {"external_id": r["external_id"], "relevance_grade": 3 if "Ranking" in r["title"] or "Recommendation" in r["title"] else 2}
                for r in find_ids("Machine Learning")[:8]
            ],
        },
        {
            "query_key": "q_data_science_grad",
            "query_text": "Junior data scientist for statistical modeling, forecasting, pandas, and scikit-learn",
            "category": "Data Science",
            "candidate_context": {"skills": ["Python", "SQL", "Pandas", "Scikit-learn", "Statistical Modeling"]},
            "judgments": [
                {"external_id": r["external_id"], "relevance_grade": 3 if "Statistical Modeling" in r["required_skills"] else 2}
                for r in find_ids("Data Science")[:8]
            ],
        },
        {
            "query_key": "q_data_analytics_sql",
            "query_text": "Data analytics engineer with SQL, dbt, Snowflake, and business intelligence dashboards",
            "category": "Data Analytics",
            "candidate_context": {"skills": ["SQL", "Data Analytics", "dbt", "Snowflake", "Pandas"]},
            "judgments": [
                {"external_id": r["external_id"], "relevance_grade": 3 if "dbt" in r["required_skills"] or "Snowflake" in r["required_skills"] else 2}
                for r in find_ids("Data Analytics")[:8]
            ],
        },
        {
            "query_key": "q_product_analytics",
            "query_text": "Associate product analyst running A/B testing experiments, funnel analysis, and user retention metrics",
            "category": "Product Analytics",
            "candidate_context": {"skills": ["SQL", "Product Analytics", "A/B Testing", "Python"]},
            "judgments": [
                {"external_id": r["external_id"], "relevance_grade": 3 if "A/B Testing" in r["required_skills"] else 2}
                for r in find_ids("Product Analytics")[:8]
            ],
        },
        {
            "query_key": "q_research_intern",
            "query_text": "Research internship on information retrieval, RAG grounding, alignment, and deep learning with PyTorch",
            "category": "Research Internships",
            "candidate_context": {"skills": ["Python", "PyTorch", "RAG", "Information Retrieval", "Deep Learning"]},
            "judgments": [
                {"external_id": r["external_id"], "relevance_grade": 3 if "Retrieval" in r["title"] or "NLP" in r["title"] else 2}
                for r in find_ids("Research Internships")[:8]
            ],
        },
        {
            "query_key": "q_swe_fullstack",
            "query_text": "Full stack software engineer building Next.js, TypeScript, React, and Python PostgreSQL web apps",
            "category": "Software Engineering",
            "candidate_context": {"skills": ["TypeScript", "React", "Next.js", "Python", "PostgreSQL"]},
            "judgments": [
                {"external_id": r["external_id"], "relevance_grade": 3 if "TypeScript" in r["required_skills"] and "Next.js" in r["required_skills"] else 2}
                for r in find_ids("Software Engineering")[:8]
            ],
        },
    ]

    eval_path.write_text(json.dumps({"queries": eval_queries}, indent=2), encoding="utf-8")
    print(f"Generated {len(rows)} demo jobs -> {jobs_path}")
    print(f"Generated {len(eval_queries)} benchmark queries -> {eval_path}")


if __name__ == "__main__":
    generate()
