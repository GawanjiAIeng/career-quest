"""
The job architecture: skills, roles, the learning catalogue and the moves people
actually make between roles.

This is the domain model a bank's HR system would own. It is deliberately a
plain data module so an HR team can edit it without touching any logic: add a
role, change a required skill level, add a course, and every downstream
feature — gap analysis, quests, readiness, the assistant — follows.

All content is illustrative and written for this prototype. It is not the job
architecture of any real organisation.
"""

from __future__ import annotations

from typing import Any

# ---------------------------------------------------------------------------
# Skills
# ---------------------------------------------------------------------------

SKILL_CATEGORIES = {
    "leadership": "Leadership & people",
    "commercial": "Commercial & client",
    "risk": "Risk & compliance",
    "technical": "Technical & data",
    "operational": "Process & delivery",
    "finance": "Finance",
    "foundational": "Foundational",
}

#: skill_id -> (display name, category)
SKILLS: dict[str, tuple[str, str]] = {
    "people_management": ("People management", "leadership"),
    "coaching": ("Coaching & feedback", "leadership"),
    "delegation": ("Delegation", "leadership"),
    "conflict_resolution": ("Conflict resolution", "leadership"),
    "strategic_thinking": ("Strategic thinking", "leadership"),
    "change_management": ("Change management", "leadership"),
    "stakeholder_management": ("Stakeholder management", "leadership"),
    "hiring": ("Hiring & onboarding", "leadership"),

    "sales": ("Sales", "commercial"),
    "negotiation": ("Negotiation", "commercial"),
    "customer_advisory": ("Customer advisory", "commercial"),
    "cross_selling": ("Cross-selling", "commercial"),
    "portfolio_management": ("Portfolio management", "commercial"),
    "client_onboarding": ("Client onboarding", "commercial"),
    "product_knowledge": ("Product knowledge", "commercial"),

    "credit_analysis": ("Credit analysis", "risk"),
    "risk_assessment": ("Risk assessment", "risk"),
    "aml_compliance": ("AML & compliance", "risk"),
    "regulatory_knowledge": ("Regulatory knowledge", "risk"),
    "collections": ("Collections & recovery", "risk"),
    "fraud_detection": ("Fraud detection", "risk"),

    "sql": ("SQL", "technical"),
    "python": ("Python", "technical"),
    "data_visualisation": ("Data visualisation", "technical"),
    "statistics": ("Statistics", "technical"),
    "machine_learning": ("Machine learning", "technical"),
    "api_design": ("API design", "technical"),
    "system_design": ("System design", "technical"),
    "testing": ("Testing & QA", "technical"),
    "cloud": ("Cloud platforms", "technical"),
    "cybersecurity": ("Cybersecurity", "technical"),

    "process_optimisation": ("Process optimisation", "operational"),
    "payments_operations": ("Payments operations", "operational"),
    "quality_control": ("Quality control", "operational"),
    "project_management": ("Project management", "operational"),
    "agile_delivery": ("Agile delivery", "operational"),
    "documentation": ("Documentation", "operational"),

    "financial_modelling": ("Financial modelling", "finance"),
    "budgeting": ("Budgeting & planning", "finance"),
    "ifrs_reporting": ("IFRS reporting", "finance"),
    "treasury": ("Treasury & liquidity", "finance"),

    "communication": ("Communication", "foundational"),
    "presentation": ("Presentation", "foundational"),
    "problem_solving": ("Problem solving", "foundational"),
    "time_management": ("Time management", "foundational"),
    "english": ("English", "foundational"),
}

#: What a level on the 0-5 scale means. Shown in the UI next to every gap.
SKILL_LEVELS = {
    0: "None",
    1: "Aware",
    2: "Working",
    3: "Practitioner",
    4: "Advanced",
    5: "Expert",
}

# ---------------------------------------------------------------------------
# Role families and roles
# ---------------------------------------------------------------------------

FAMILIES = {
    "retail": "Retail network",
    "corporate": "Corporate & SME",
    "risk": "Risk management",
    "operations": "Operations",
    "digital": "Digital & IT",
    "finance": "Finance",
    "people": "People & culture",
    "service": "Customer service",
}

#: role_id -> role definition.
#: grade: 1-7 job grade. requires: minimum skill levels. openings: typical
#: vacancies per year (drives how competitive a target is).
ROLES: dict[str, dict[str, Any]] = {
    # ---------------- retail network ----------------
    "teller": {
        "title": "Teller", "family": "retail", "grade": 1, "openings": 40,
        "summary": "Front-line cash and service transactions in a branch.",
        "requires": {"customer_advisory": 1, "product_knowledge": 1, "communication": 2,
                     "aml_compliance": 1, "time_management": 2},
    },
    "senior_teller": {
        "title": "Senior Teller", "family": "retail", "grade": 2, "openings": 18,
        "summary": "Handles complex transactions and supports newer tellers.",
        "requires": {"customer_advisory": 2, "product_knowledge": 2, "communication": 3,
                     "aml_compliance": 2, "coaching": 1, "quality_control": 2},
    },
    "personal_banker": {
        "title": "Personal Banker", "family": "retail", "grade": 2, "openings": 30,
        "summary": "Advises retail clients on products and grows their relationship.",
        "requires": {"customer_advisory": 3, "sales": 2, "product_knowledge": 3,
                     "cross_selling": 2, "communication": 3},
    },
    "senior_personal_banker": {
        "title": "Senior Personal Banker", "family": "retail", "grade": 3, "openings": 16,
        "summary": "Owns a premium client book and mentors personal bankers.",
        "requires": {"customer_advisory": 4, "sales": 3, "cross_selling": 3,
                     "portfolio_management": 2, "coaching": 2, "product_knowledge": 4},
    },
    "deputy_branch_manager": {
        "title": "Deputy Branch Manager", "family": "retail", "grade": 4, "openings": 10,
        "summary": "Runs daily branch operations and stands in for the manager.",
        "requires": {"people_management": 3, "coaching": 3, "sales": 3,
                     "process_optimisation": 2, "quality_control": 3,
                     "aml_compliance": 3, "communication": 4},
    },
    "branch_manager": {
        "title": "Branch Manager", "family": "retail", "grade": 5, "openings": 7,
        "summary": "Accountable for a branch: its people, its targets and its risk.",
        "requires": {"people_management": 4, "coaching": 4, "delegation": 3,
                     "sales": 4, "stakeholder_management": 3, "conflict_resolution": 3,
                     "risk_assessment": 3, "budgeting": 2, "communication": 4},
    },
    "regional_retail_manager": {
        "title": "Regional Retail Manager", "family": "retail", "grade": 6, "openings": 2,
        "summary": "Leads a cluster of branches across a region.",
        "requires": {"people_management": 5, "strategic_thinking": 4, "change_management": 4,
                     "budgeting": 4, "stakeholder_management": 4, "delegation": 4},
    },

    # ---------------- corporate & SME ----------------
    "credit_analyst": {
        "title": "Credit Analyst", "family": "corporate", "grade": 3, "openings": 12,
        "summary": "Assesses borrower risk and prepares credit proposals.",
        "requires": {"credit_analysis": 3, "financial_modelling": 2, "risk_assessment": 2,
                     "documentation": 3, "problem_solving": 3},
    },
    "senior_credit_analyst": {
        "title": "Senior Credit Analyst", "family": "corporate", "grade": 4, "openings": 7,
        "summary": "Owns complex credit cases and reviews junior analysis.",
        "requires": {"credit_analysis": 4, "financial_modelling": 4, "risk_assessment": 4,
                     "coaching": 2, "regulatory_knowledge": 3},
    },
    "rm_sme": {
        "title": "Relationship Manager, SME", "family": "corporate", "grade": 4, "openings": 14,
        "summary": "Owns a portfolio of SME clients end to end.",
        "requires": {"portfolio_management": 3, "negotiation": 3, "credit_analysis": 3,
                     "sales": 4, "client_onboarding": 3, "stakeholder_management": 3},
    },
    "senior_rm_corporate": {
        "title": "Senior RM, Corporate", "family": "corporate", "grade": 5, "openings": 5,
        "summary": "Leads the bank's relationship with large corporate clients.",
        "requires": {"portfolio_management": 4, "negotiation": 4, "credit_analysis": 4,
                     "strategic_thinking": 3, "stakeholder_management": 4, "english": 3},
    },
    "head_corporate_sales": {
        "title": "Head of Corporate Sales", "family": "corporate", "grade": 6, "openings": 1,
        "summary": "Sets and delivers the corporate sales strategy.",
        "requires": {"people_management": 5, "strategic_thinking": 5, "negotiation": 5,
                     "budgeting": 4, "change_management": 4},
    },

    # ---------------- risk ----------------
    "risk_analyst": {
        "title": "Risk Analyst", "family": "risk", "grade": 3, "openings": 9,
        "summary": "Monitors portfolio risk and builds risk reporting.",
        "requires": {"risk_assessment": 3, "sql": 2, "statistics": 2,
                     "regulatory_knowledge": 2, "documentation": 2},
    },
    "credit_risk_specialist": {
        "title": "Credit Risk Specialist", "family": "risk", "grade": 4, "openings": 6,
        "summary": "Owns credit risk models and policy for a portfolio.",
        "requires": {"risk_assessment": 4, "credit_analysis": 4, "statistics": 3,
                     "sql": 3, "regulatory_knowledge": 4},
    },
    "risk_manager": {
        "title": "Risk Manager", "family": "risk", "grade": 5, "openings": 3,
        "summary": "Leads a risk team and owns the risk appetite in practice.",
        "requires": {"people_management": 4, "risk_assessment": 5, "regulatory_knowledge": 4,
                     "stakeholder_management": 4, "change_management": 3},
    },
    "head_of_risk": {
        "title": "Head of Risk", "family": "risk", "grade": 6, "openings": 1,
        "summary": "Accountable for the bank's risk framework.",
        "requires": {"people_management": 5, "strategic_thinking": 5, "risk_assessment": 5,
                     "regulatory_knowledge": 5, "stakeholder_management": 5},
    },

    # ---------------- operations ----------------
    "operations_specialist": {
        "title": "Operations Specialist", "family": "operations", "grade": 2, "openings": 22,
        "summary": "Processes and controls back-office transactions.",
        "requires": {"payments_operations": 2, "quality_control": 2, "documentation": 2,
                     "time_management": 3},
    },
    "payments_specialist": {
        "title": "Payments Specialist", "family": "operations", "grade": 3, "openings": 10,
        "summary": "Owns payment flows, exceptions and settlement.",
        "requires": {"payments_operations": 4, "process_optimisation": 3, "sql": 2,
                     "quality_control": 3, "fraud_detection": 2},
    },
    "operations_team_lead": {
        "title": "Operations Team Lead", "family": "operations", "grade": 4, "openings": 6,
        "summary": "Leads an operations team against service levels.",
        "requires": {"people_management": 3, "process_optimisation": 4, "coaching": 3,
                     "quality_control": 4, "project_management": 3},
    },
    "head_of_operations": {
        "title": "Head of Operations", "family": "operations", "grade": 6, "openings": 1,
        "summary": "Runs the operations function and its transformation.",
        "requires": {"people_management": 5, "process_optimisation": 5, "change_management": 4,
                     "budgeting": 4, "strategic_thinking": 4},
    },

    # ---------------- digital & IT ----------------
    "qa_engineer": {
        "title": "QA Engineer", "family": "digital", "grade": 3, "openings": 8,
        "summary": "Tests banking services and automates regression suites.",
        "requires": {"testing": 4, "python": 2, "agile_delivery": 2, "documentation": 2},
    },
    "software_engineer": {
        "title": "Software Engineer", "family": "digital", "grade": 3, "openings": 16,
        "summary": "Builds and maintains digital banking services.",
        "requires": {"python": 3, "api_design": 3, "testing": 3, "agile_delivery": 3,
                     "sql": 2},
    },
    "senior_software_engineer": {
        "title": "Senior Software Engineer", "family": "digital", "grade": 4, "openings": 9,
        "summary": "Owns the design of services and raises the team's bar.",
        "requires": {"python": 4, "system_design": 4, "api_design": 4, "cloud": 3,
                     "coaching": 2, "cybersecurity": 2},
    },
    "data_analyst": {
        "title": "Data Analyst", "family": "digital", "grade": 3, "openings": 11,
        "summary": "Turns banking data into decisions for the business.",
        "requires": {"sql": 4, "data_visualisation": 3, "statistics": 2,
                     "communication": 3, "problem_solving": 3},
    },
    "data_scientist": {
        "title": "Data Scientist", "family": "digital", "grade": 4, "openings": 5,
        "summary": "Builds models that go into production decisions.",
        "requires": {"python": 4, "statistics": 4, "machine_learning": 4, "sql": 4,
                     "data_visualisation": 3, "communication": 3},
    },
    "product_owner": {
        "title": "Product Owner", "family": "digital", "grade": 4, "openings": 6,
        "summary": "Owns a digital product's backlog and outcomes.",
        "requires": {"agile_delivery": 4, "stakeholder_management": 4, "product_knowledge": 3,
                     "communication": 4, "presentation": 3, "problem_solving": 4},
    },
    "engineering_manager": {
        "title": "Engineering Manager", "family": "digital", "grade": 5, "openings": 3,
        "summary": "Leads engineers: their delivery, growth and standards.",
        "requires": {"people_management": 4, "coaching": 4, "system_design": 3,
                     "agile_delivery": 4, "hiring": 3, "stakeholder_management": 3},
    },
    "head_of_digital": {
        "title": "Head of Digital", "family": "digital", "grade": 6, "openings": 1,
        "summary": "Owns the digital channel strategy end to end.",
        "requires": {"people_management": 5, "strategic_thinking": 5, "change_management": 5,
                     "budgeting": 4, "stakeholder_management": 5},
    },

    # ---------------- finance ----------------
    "financial_analyst": {
        "title": "Financial Analyst", "family": "finance", "grade": 3, "openings": 8,
        "summary": "Analyses performance and supports planning cycles.",
        "requires": {"financial_modelling": 3, "budgeting": 2, "ifrs_reporting": 2,
                     "sql": 2, "presentation": 2},
    },
    "senior_financial_analyst": {
        "title": "Senior Financial Analyst", "family": "finance", "grade": 4, "openings": 5,
        "summary": "Owns a planning area and advises business leaders.",
        "requires": {"financial_modelling": 4, "budgeting": 4, "ifrs_reporting": 3,
                     "stakeholder_management": 3, "presentation": 3},
    },
    "finance_manager": {
        "title": "Finance Manager", "family": "finance", "grade": 5, "openings": 2,
        "summary": "Leads a finance team and the numbers behind decisions.",
        "requires": {"people_management": 4, "budgeting": 5, "ifrs_reporting": 4,
                     "treasury": 3, "stakeholder_management": 4},
    },

    # ---------------- people & culture ----------------
    "hr_specialist": {
        "title": "HR Specialist", "family": "people", "grade": 2, "openings": 7,
        "summary": "Supports the employee lifecycle day to day.",
        "requires": {"communication": 3, "documentation": 3, "time_management": 3,
                     "hiring": 2},
    },
    "ld_specialist": {
        "title": "L&D Specialist", "family": "people", "grade": 3, "openings": 4,
        "summary": "Designs and runs learning programmes.",
        "requires": {"coaching": 3, "presentation": 4, "project_management": 3,
                     "communication": 4},
    },
    "hr_business_partner": {
        "title": "HR Business Partner", "family": "people", "grade": 4, "openings": 4,
        "summary": "Partners a business unit on people strategy.",
        "requires": {"stakeholder_management": 4, "coaching": 4, "conflict_resolution": 4,
                     "change_management": 3, "hiring": 3},
    },

    # ---------------- customer service ----------------
    "cc_agent": {
        "title": "Contact Centre Agent", "family": "service", "grade": 1, "openings": 45,
        "summary": "Resolves client questions by phone and chat.",
        "requires": {"communication": 2, "product_knowledge": 2, "time_management": 2,
                     "customer_advisory": 1},
    },
    "cc_team_lead": {
        "title": "Contact Centre Team Lead", "family": "service", "grade": 3, "openings": 6,
        "summary": "Leads a service team against quality and volume targets.",
        "requires": {"people_management": 3, "coaching": 3, "quality_control": 3,
                     "process_optimisation": 2, "conflict_resolution": 3},
    },
}

# ---------------------------------------------------------------------------
# Learning catalogue
# ---------------------------------------------------------------------------

ACTIVITY_TYPES = {
    "course": "Course",
    "assessment": "Assessment",
    "rotation": "Rotation",
    "mentorship": "Mentorship",
    "project": "Stretch project",
    "certification": "Certification",
}

#: activity_id -> definition. develops: skill -> levels gained (capped at the
#: role requirement in practice). weeks: elapsed time. hours: effort.
ACTIVITIES: dict[str, dict[str, Any]] = {
    # ----- leadership track -----
    "lead_essentials": {
        "title": "Leadership Essentials", "type": "course", "weeks": 6, "hours": 24,
        "provider": "Internal academy", "xp": 300, "cohorts_per_year": 6,
        "develops": {"people_management": 2, "coaching": 1, "communication": 1},
        "summary": "First-time leader programme: setting direction, one-to-ones, feedback.",
    },
    "coaching_masterclass": {
        "title": "Coaching Masterclass", "type": "course", "weeks": 4, "hours": 16,
        "provider": "Internal academy", "xp": 220, "cohorts_per_year": 4,
        "develops": {"coaching": 2, "conflict_resolution": 1},
        "prerequisites": ["lead_essentials"],
        "summary": "Practising coaching conversations with real cases from the floor.",
    },
    "difficult_conversations": {
        "title": "Difficult Conversations", "type": "course", "weeks": 2, "hours": 8,
        "provider": "Internal academy", "xp": 140, "cohorts_per_year": 8,
        "develops": {"conflict_resolution": 2, "communication": 1},
        "summary": "Handling under-performance, conflict and bad news with care.",
    },
    "delegation_workshop": {
        "title": "Delegation & Prioritisation", "type": "course", "weeks": 2, "hours": 8,
        "provider": "Internal academy", "xp": 120, "cohorts_per_year": 6,
        "develops": {"delegation": 2, "time_management": 1},
        "summary": "Getting work done through others without losing control of quality.",
    },
    "leadership_assessment": {
        "title": "Leadership Assessment Centre", "type": "assessment", "weeks": 1, "hours": 8,
        "provider": "People & culture", "xp": 500, "cohorts_per_year": 4,
        "develops": {"people_management": 1},
        "prerequisites": ["lead_essentials"],
        "summary": "A day of simulations, a case exercise and a panel; the formal gate for "
                   "every people-management role.",
    },
    "manager_mentorship": {
        "title": "Mentorship with a senior manager", "type": "mentorship", "weeks": 24,
        "hours": 24, "provider": "People & culture", "xp": 400, "cohorts_per_year": 2,
        "develops": {"people_management": 1, "strategic_thinking": 1,
                     "stakeholder_management": 1},
        "summary": "Six months with a mentor two grades above you, matched by the L&D team.",
    },
    "change_programme": {
        "title": "Leading Change", "type": "course", "weeks": 8, "hours": 30,
        "provider": "External partner", "xp": 350, "cohorts_per_year": 2,
        "develops": {"change_management": 2, "strategic_thinking": 1},
        "prerequisites": ["lead_essentials"],
        "summary": "Running a change initiative end to end, with a live project to deliver.",
    },
    "hiring_workshop": {
        "title": "Structured Hiring", "type": "course", "weeks": 1, "hours": 6,
        "provider": "People & culture", "xp": 110, "cohorts_per_year": 6,
        "develops": {"hiring": 2},
        "summary": "Interviewing fairly and predictively: scorecards, probes, calibration.",
    },

    # ----- rotations and experience -----
    "branch_rotation": {
        "title": "Branch secondment (3 months)", "type": "rotation", "weeks": 13, "hours": 0,
        "provider": "Retail network", "xp": 600, "cohorts_per_year": 4,
        "develops": {"customer_advisory": 1, "sales": 1, "product_knowledge": 1,
                     "people_management": 1},
        "summary": "Three months embedded in a branch, carrying real targets.",
    },
    "risk_rotation": {
        "title": "Risk function secondment", "type": "rotation", "weeks": 13, "hours": 0,
        "provider": "Risk management", "xp": 600, "cohorts_per_year": 3,
        "develops": {"risk_assessment": 2, "regulatory_knowledge": 1},
        "summary": "A quarter inside the risk function, on live portfolio decisions.",
    },
    "hq_rotation": {
        "title": "Head-office secondment", "type": "rotation", "weeks": 13, "hours": 0,
        "provider": "People & culture", "xp": 600, "cohorts_per_year": 3,
        "develops": {"stakeholder_management": 2, "strategic_thinking": 1,
                     "project_management": 1},
        "summary": "A quarter at head office, which is where most cross-functional "
                   "relationships get built.",
    },
    "digital_rotation": {
        "title": "Digital squad secondment", "type": "rotation", "weeks": 13, "hours": 0,
        "provider": "Digital & IT", "xp": 600, "cohorts_per_year": 3,
        "develops": {"agile_delivery": 2, "product_knowledge": 1, "problem_solving": 1},
        "summary": "A quarter inside a delivery squad as a business expert.",
    },
    "transformation_project": {
        "title": "Transformation project workstream", "type": "project", "weeks": 20,
        "hours": 60, "provider": "Change office", "xp": 550, "cohorts_per_year": 2,
        "develops": {"project_management": 2, "change_management": 1,
                     "stakeholder_management": 1},
        "summary": "Own a workstream on a bank-wide programme alongside your day job.",
    },

    # ----- commercial -----
    "advanced_sales": {
        "title": "Advanced Sales Conversations", "type": "course", "weeks": 3, "hours": 12,
        "provider": "Internal academy", "xp": 180, "cohorts_per_year": 6,
        "develops": {"sales": 2, "negotiation": 1, "cross_selling": 1},
        "summary": "Discovery, objection handling and closing for complex products.",
    },
    "negotiation_lab": {
        "title": "Negotiation Lab", "type": "course", "weeks": 2, "hours": 10,
        "provider": "External partner", "xp": 200, "cohorts_per_year": 4,
        "develops": {"negotiation": 2},
        "summary": "Simulated negotiations with recorded feedback.",
    },
    "product_certification": {
        "title": "Product Certification", "type": "certification", "weeks": 4, "hours": 14,
        "provider": "Internal academy", "xp": 250, "cohorts_per_year": 12,
        "develops": {"product_knowledge": 2, "customer_advisory": 1},
        "summary": "The full product set, tested: lending, deposits, cards, bancassurance.",
    },
    "portfolio_management_course": {
        "title": "Managing a Client Portfolio", "type": "course", "weeks": 5, "hours": 18,
        "provider": "Internal academy", "xp": 240, "cohorts_per_year": 4,
        "develops": {"portfolio_management": 2, "client_onboarding": 1},
        "summary": "Segmenting, prioritising and growing a book of clients.",
    },

    # ----- risk & compliance -----
    "aml_certification": {
        "title": "AML & Compliance Certification", "type": "certification", "weeks": 3,
        "hours": 12, "provider": "Compliance", "xp": 260, "cohorts_per_year": 12,
        "develops": {"aml_compliance": 2, "regulatory_knowledge": 1},
        "summary": "Mandatory for client-facing and supervisory roles; renewed every two years.",
    },
    "credit_fundamentals": {
        "title": "Credit Fundamentals", "type": "course", "weeks": 6, "hours": 24,
        "provider": "Internal academy", "xp": 300, "cohorts_per_year": 4,
        "develops": {"credit_analysis": 2, "financial_modelling": 1},
        "summary": "Reading financials, structuring facilities, writing a credit paper.",
    },
    "credit_certification": {
        "title": "Credit Certification", "type": "assessment", "weeks": 1, "hours": 6,
        "provider": "Risk management", "xp": 450, "cohorts_per_year": 4,
        "develops": {"credit_analysis": 1, "risk_assessment": 1},
        "prerequisites": ["credit_fundamentals"],
        "summary": "The formal credit gate: a live case, defended to a panel.",
    },
    "risk_analytics": {
        "title": "Risk Analytics with SQL", "type": "course", "weeks": 5, "hours": 20,
        "provider": "Internal academy", "xp": 280, "cohorts_per_year": 3,
        "develops": {"risk_assessment": 1, "sql": 2, "statistics": 1},
        "summary": "Building the queries and reports risk decisions actually run on.",
    },
    "fraud_course": {
        "title": "Fraud Detection Essentials", "type": "course", "weeks": 3, "hours": 10,
        "provider": "Compliance", "xp": 190, "cohorts_per_year": 4,
        "develops": {"fraud_detection": 2},
        "summary": "Typologies, red flags and what to do when you see one.",
    },

    # ----- technical -----
    "sql_bootcamp": {
        "title": "SQL Bootcamp", "type": "course", "weeks": 4, "hours": 20,
        "provider": "Internal academy", "xp": 220, "cohorts_per_year": 6,
        "develops": {"sql": 2},
        "summary": "From SELECT to window functions on the bank's own data model.",
    },
    "python_for_analysts": {
        "title": "Python for Analysts", "type": "course", "weeks": 6, "hours": 28,
        "provider": "Internal academy", "xp": 300, "cohorts_per_year": 4,
        "develops": {"python": 2, "statistics": 1},
        "summary": "Automating analysis you currently do by hand.",
    },
    "ml_foundations": {
        "title": "Machine Learning Foundations", "type": "course", "weeks": 10, "hours": 45,
        "provider": "External partner", "xp": 500, "cohorts_per_year": 2,
        "develops": {"machine_learning": 2, "statistics": 1, "python": 1},
        "prerequisites": ["python_for_analysts"],
        "summary": "Supervised learning, validation and what not to deploy.",
    },
    "system_design_course": {
        "title": "System Design for Banking", "type": "course", "weeks": 8, "hours": 32,
        "provider": "Digital & IT", "xp": 380, "cohorts_per_year": 2,
        "develops": {"system_design": 2, "api_design": 1, "cloud": 1},
        "summary": "Designing for availability, audit and regulators.",
    },
    "cloud_certification": {
        "title": "Cloud Practitioner Certification", "type": "certification", "weeks": 8,
        "hours": 30, "provider": "External partner", "xp": 400, "cohorts_per_year": 12,
        "develops": {"cloud": 2, "cybersecurity": 1},
        "summary": "An external certification the bank funds twice a year.",
    },
    "data_viz_course": {
        "title": "Telling Stories with Data", "type": "course", "weeks": 3, "hours": 12,
        "provider": "Internal academy", "xp": 190, "cohorts_per_year": 4,
        "develops": {"data_visualisation": 2, "presentation": 1},
        "summary": "Making an analysis land with people who will not read the appendix.",
    },

    # ----- operations & delivery -----
    "process_improvement": {
        "title": "Process Improvement (Lean)", "type": "course", "weeks": 5, "hours": 20,
        "provider": "Internal academy", "xp": 260, "cohorts_per_year": 4,
        "develops": {"process_optimisation": 2, "quality_control": 1},
        "summary": "Mapping a process, finding the waste, proving the saving.",
    },
    "agile_fundamentals": {
        "title": "Agile Delivery Fundamentals", "type": "course", "weeks": 3, "hours": 12,
        "provider": "Digital & IT", "xp": 180, "cohorts_per_year": 6,
        "develops": {"agile_delivery": 2},
        "summary": "How squads at the bank actually plan and ship.",
    },
    "project_management_cert": {
        "title": "Project Management Certification", "type": "certification", "weeks": 12,
        "hours": 40, "provider": "External partner", "xp": 450, "cohorts_per_year": 2,
        "develops": {"project_management": 2, "stakeholder_management": 1},
        "summary": "A recognised external certification, funded on approval.",
    },
    "payments_deep_dive": {
        "title": "Payments Deep Dive", "type": "course", "weeks": 4, "hours": 16,
        "provider": "Operations", "xp": 230, "cohorts_per_year": 3,
        "develops": {"payments_operations": 2, "quality_control": 1},
        "summary": "Rails, cut-offs, exceptions and reconciliation.",
    },

    # ----- finance -----
    "financial_modelling_course": {
        "title": "Financial Modelling", "type": "course", "weeks": 6, "hours": 24,
        "provider": "Finance", "xp": 290, "cohorts_per_year": 3,
        "develops": {"financial_modelling": 2, "budgeting": 1},
        "summary": "Building a model someone else can audit.",
    },
    "ifrs_course": {
        "title": "IFRS for Banks", "type": "course", "weeks": 5, "hours": 20,
        "provider": "Finance", "xp": 270, "cohorts_per_year": 2,
        "develops": {"ifrs_reporting": 2, "regulatory_knowledge": 1},
        "summary": "IFRS 9 and the reporting a bank cannot get wrong.",
    },
    "budgeting_course": {
        "title": "Budgeting & Forecasting", "type": "course", "weeks": 4, "hours": 16,
        "provider": "Finance", "xp": 240, "cohorts_per_year": 3,
        "develops": {"budgeting": 2},
        "summary": "Owning a cost line and defending it.",
    },

    "test_automation": {
        "title": "Test Automation", "type": "course", "weeks": 5, "hours": 20,
        "provider": "Digital & IT", "xp": 260, "cohorts_per_year": 3,
        "develops": {"testing": 2, "python": 1},
        "summary": "Building the regression suites that let a release go out on a Friday.",
    },
    "treasury_course": {
        "title": "Treasury & Liquidity", "type": "course", "weeks": 5, "hours": 20,
        "provider": "Finance", "xp": 280, "cohorts_per_year": 2,
        "develops": {"treasury": 2, "financial_modelling": 1},
        "summary": "Funding, liquidity ratios and what the regulator looks at first.",
    },
    "writing_course": {
        "title": "Writing for the Bank", "type": "course", "weeks": 2, "hours": 8,
        "provider": "Internal academy", "xp": 130, "cohorts_per_year": 8,
        "develops": {"documentation": 2, "communication": 1},
        "summary": "Credit papers, procedures and handovers someone else can follow.",
    },

    # ----- foundational -----
    "presentation_skills": {
        "title": "Presenting with Impact", "type": "course", "weeks": 2, "hours": 8,
        "provider": "Internal academy", "xp": 130, "cohorts_per_year": 8,
        "develops": {"presentation": 2, "communication": 1},
        "summary": "Structure, delivery and handling the room.",
    },
    "english_business": {
        "title": "Business English (B2+)", "type": "course", "weeks": 16, "hours": 48,
        "provider": "External partner", "xp": 320, "cohorts_per_year": 4,
        "develops": {"english": 2},
        "summary": "Weekly classes, funded for roles that need it.",
    },
    "stakeholder_course": {
        "title": "Working Across the Bank", "type": "course", "weeks": 3, "hours": 12,
        "provider": "Internal academy", "xp": 200, "cohorts_per_year": 4,
        "develops": {"stakeholder_management": 2, "communication": 1},
        "summary": "Influencing people who do not report to you.",
    },
    "strategy_course": {
        "title": "Banking Strategy", "type": "course", "weeks": 8, "hours": 30,
        "provider": "External partner", "xp": 420, "cohorts_per_year": 2,
        "develops": {"strategic_thinking": 2, "budgeting": 1},
        "prerequisites": ["manager_mentorship"],
        "summary": "Where the bank's money comes from and where it is going.",
    },
}

# ---------------------------------------------------------------------------
# Moves people actually make
# ---------------------------------------------------------------------------

#: (from_role, to_role, base weight, median months in the prior role)
#: The weight is how common the move is, which the career graph turns into the
#: "most-travelled route" between two roles.
TRANSITIONS: list[tuple[str, str, float, int]] = [
    # retail ladder
    ("teller", "senior_teller", 0.45, 20),
    ("teller", "personal_banker", 0.35, 22),
    ("teller", "cc_agent", 0.05, 14),
    ("senior_teller", "personal_banker", 0.40, 18),
    ("senior_teller", "deputy_branch_manager", 0.18, 30),
    ("senior_teller", "operations_specialist", 0.12, 20),
    ("personal_banker", "senior_personal_banker", 0.45, 24),
    ("personal_banker", "deputy_branch_manager", 0.20, 30),
    ("personal_banker", "rm_sme", 0.10, 34),
    ("senior_personal_banker", "deputy_branch_manager", 0.40, 24),
    ("senior_personal_banker", "rm_sme", 0.18, 28),
    ("deputy_branch_manager", "branch_manager", 0.55, 26),
    ("deputy_branch_manager", "operations_team_lead", 0.10, 28),
    ("branch_manager", "regional_retail_manager", 0.22, 40),
    ("branch_manager", "head_corporate_sales", 0.04, 48),
    # service
    ("cc_agent", "cc_team_lead", 0.22, 26),
    ("cc_agent", "teller", 0.20, 16),
    ("cc_agent", "personal_banker", 0.18, 20),
    ("cc_team_lead", "deputy_branch_manager", 0.18, 30),
    ("cc_team_lead", "operations_team_lead", 0.20, 28),
    # operations
    ("operations_specialist", "payments_specialist", 0.35, 22),
    ("operations_specialist", "senior_teller", 0.10, 20),
    ("payments_specialist", "operations_team_lead", 0.32, 28),
    ("payments_specialist", "risk_analyst", 0.12, 30),
    ("payments_specialist", "data_analyst", 0.10, 30),
    ("operations_team_lead", "head_of_operations", 0.10, 44),
    ("operations_team_lead", "branch_manager", 0.12, 34),
    # corporate & risk
    ("credit_analyst", "senior_credit_analyst", 0.40, 26),
    ("credit_analyst", "rm_sme", 0.22, 30),
    ("credit_analyst", "risk_analyst", 0.12, 24),
    ("senior_credit_analyst", "credit_risk_specialist", 0.26, 30),
    ("senior_credit_analyst", "senior_rm_corporate", 0.20, 34),
    ("rm_sme", "senior_rm_corporate", 0.35, 32),
    ("rm_sme", "branch_manager", 0.10, 36),
    ("senior_rm_corporate", "head_corporate_sales", 0.14, 44),
    ("risk_analyst", "credit_risk_specialist", 0.38, 28),
    ("risk_analyst", "data_analyst", 0.12, 24),
    ("credit_risk_specialist", "risk_manager", 0.28, 34),
    ("risk_manager", "head_of_risk", 0.16, 46),
    # digital
    ("qa_engineer", "software_engineer", 0.30, 24),
    ("qa_engineer", "data_analyst", 0.12, 26),
    ("software_engineer", "senior_software_engineer", 0.45, 28),
    ("software_engineer", "product_owner", 0.12, 32),
    ("senior_software_engineer", "engineering_manager", 0.26, 34),
    ("senior_software_engineer", "product_owner", 0.10, 32),
    ("data_analyst", "data_scientist", 0.30, 28),
    ("data_analyst", "risk_analyst", 0.12, 24),
    ("data_analyst", "product_owner", 0.14, 30),
    ("data_scientist", "engineering_manager", 0.10, 38),
    ("product_owner", "head_of_digital", 0.10, 44),
    ("engineering_manager", "head_of_digital", 0.18, 42),
    # finance & people
    ("financial_analyst", "senior_financial_analyst", 0.42, 26),
    ("financial_analyst", "credit_analyst", 0.12, 24),
    ("senior_financial_analyst", "finance_manager", 0.26, 34),
    ("hr_specialist", "ld_specialist", 0.28, 24),
    ("hr_specialist", "hr_business_partner", 0.20, 30),
    ("ld_specialist", "hr_business_partner", 0.30, 28),
]

# ---------------------------------------------------------------------------
# Eligibility rules (the "gates" the quest turns into stages)
# ---------------------------------------------------------------------------

#: Every people-management role needs the leadership gate; credit roles need
#: the credit gate; client-facing supervisory roles need AML.
ROLE_GATES: dict[str, list[str]] = {
    "deputy_branch_manager": ["leadership_assessment", "aml_certification"],
    "branch_manager": ["leadership_assessment", "aml_certification"],
    "regional_retail_manager": ["leadership_assessment", "change_programme"],
    "operations_team_lead": ["leadership_assessment"],
    "head_of_operations": ["leadership_assessment", "change_programme"],
    "cc_team_lead": ["leadership_assessment"],
    "engineering_manager": ["leadership_assessment"],
    "head_of_digital": ["leadership_assessment", "change_programme"],
    "risk_manager": ["leadership_assessment"],
    "head_of_risk": ["leadership_assessment", "change_programme"],
    "finance_manager": ["leadership_assessment"],
    "hr_business_partner": ["leadership_assessment"],
    "head_corporate_sales": ["leadership_assessment", "change_programme"],
    "credit_analyst": ["credit_fundamentals"],
    "senior_credit_analyst": ["credit_certification"],
    "credit_risk_specialist": ["credit_certification"],
    "rm_sme": ["credit_fundamentals", "aml_certification"],
    "senior_rm_corporate": ["credit_certification", "aml_certification"],
    "personal_banker": ["product_certification"],
    "senior_personal_banker": ["product_certification", "aml_certification"],
    "data_scientist": ["ml_foundations"],
}

#: Roles that expect experience outside your current function before you move.
ROLE_ROTATION_REQUIRED: dict[str, str] = {
    "branch_manager": "Experience of a function other than your own — most branch "
                      "managers have spent a quarter in operations, risk or head office.",
    "regional_retail_manager": "Cross-functional experience is expected before a regional role.",
    "head_of_operations": "Exposure outside operations is expected at head-of level.",
    "head_of_digital": "Exposure to the business outside digital is expected.",
    "head_of_risk": "Exposure to the front line is expected before leading risk.",
    "head_corporate_sales": "Exposure outside the corporate function is expected.",
    "risk_manager": "A secondment outside risk is strongly preferred.",
    "engineering_manager": "Time close to the business (a squad rotation) is preferred.",
}

#: Minimum months in the current role before a move is considered, by grade of
#: the target role.
MIN_MONTHS_IN_ROLE = {1: 6, 2: 9, 3: 12, 4: 15, 5: 18, 6: 24, 7: 24}

#: Minimum last performance rating (1-5) by target grade.
MIN_PERFORMANCE = {1: 2.5, 2: 2.5, 3: 3.0, 4: 3.2, 5: 3.5, 6: 3.8, 7: 4.0}


def role_ids() -> list[str]:
    return list(ROLES)


def skills_for_role(role_id: str) -> dict[str, int]:
    return dict(ROLES[role_id]["requires"])


def activity(activity_id: str) -> dict[str, Any]:
    return ACTIVITIES[activity_id]


def skill_name(skill_id: str) -> str:
    return SKILLS.get(skill_id, (skill_id.replace("_", " ").title(), "foundational"))[0]


def skill_category(skill_id: str) -> str:
    return SKILLS.get(skill_id, ("", "foundational"))[1]


def activities_developing(skill_id: str) -> list[str]:
    return [aid for aid, a in ACTIVITIES.items() if skill_id in a["develops"]]
