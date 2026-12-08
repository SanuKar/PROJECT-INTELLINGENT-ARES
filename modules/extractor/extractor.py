
import re
from datetime import datetime

SKILL_DATABASE = [
    "Python", "Java", "C", "C++", "JavaScript", "TypeScript",
    "HTML5", "CSS", "React", "Angular", "Node.js",
    "FastAPI", "Flask", "Django", "Spring Boot",
    "Machine Learning", "Deep Learning", "Artificial Intelligence",
    "Natural Language Processing", "Computer Vision",
    "TensorFlow", "PyTorch", "Scikit-learn",
    "Pandas", "NumPy", "Matplotlib",
    "SQL", "MySQL", "PostgreSQL", "MongoDB",
    "SQLite", "Redis", "Firebase",
    "AWS", "Azure", "Google Cloud",
    "Docker", "Kubernetes", "Git", "GitHub",
    "Linux", "REST API", "Microservices",
    "Data Analysis", "Data Science",
    "Power BI", "Tableau", "Excel",
    "Communication", "Leadership", "Problem Solving",
    "Teamwork", "Project Management"
]


def extract_email(text):
    #Extract email address

    pattern = r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"

    emails = re.findall(pattern, text)

    return list(dict.fromkeys(emails))



def extract_phone(text):
    #Extract possible phone numbers (US format included since sample data contains US resumes)
    pattern = (
        r"(?<!\w)"
        r"(?:\+\d{1,3}[\s.-]?)?"
        r"(?:\(\d{3}\)|\d{3})"
        r"[\s.-]?\d{3}[\s.-]?\d{4}"
        r"(?!\w)"
        r"|"
        r"(?<!\w)\+?\d{10,13}(?!\w)"
    )

    phones = re.findall(pattern, text)

    cleaned_phones = []

    for phone in phones:
        phone = re.sub(r"[^\d+]", "", phone)

        digits = re.sub(r"\D", "", phone)

        if 10 <= len(digits) <= 13:
            cleaned_phones.append(phone)

    return list(dict.fromkeys(cleaned_phones))




def extract_name(text):
    #Heuristic name extraction.
    #Uses the first few non-empty lines and avoids common headings

    ignored = {
        "resume",
        "curriculum vitae",
        "professional summary",
        "career objective",
        "contact",
        "personal details",
        "profile"
    }

    lines = [
        line.strip()
        for line in text.splitlines()
        if line.strip()
    ]

    for line in lines[:8]:

        candidate = line.strip(" |:-")

        if candidate.lower() in ignored:
            continue

        #avoid lines containing email addresses or phone numbers
        if "@" in candidate:
            continue

        if re.search(r"\d", candidate):
            continue

        words = candidate.split()

        if 2 <= len(words) <= 4 and len(candidate) <= 60:
            if re.fullmatch(r"[A-Za-z][A-Za-z .'-]*", candidate):
                return candidate

    return None



def extract_skills(text):
    #find skills from the predefined skill database

    text_lower = text.lower()

    matched_skills = []

    for skill in SKILL_DATABASE:

        pattern = (
            r"(?<![a-z0-9])"
            + re.escape(skill.lower())
            + r"(?![a-z0-9])"
        )

        if re.search(pattern, text_lower):
            matched_skills.append(skill)

    return matched_skills



SECTION_PATTERNS = {
    "education": [
        "education",
        "academic background",
        "qualification",
        "qualifications"
    ],

    "experience": [
        "experience",
        "work experience",
        "professional experience",
        "employment history",
        "internship"
    ],

    "projects": [
        "projects",
        "personal projects",
        "academic projects",
        "project experience"
    ],

    "certifications": [
        "certifications",
        "certificates",
        "licenses",
        "courses"
    ]
}


def extract_sections(text):
    #extract text under common resume headings
    #resume layouts and heading names vary

    sections = {
        "education": [],
        "experience": [],
        "projects": [],
        "certifications": []
    }

    current_section = None

    all_headings = {}

    for section, headings in SECTION_PATTERNS.items():
        for heading in headings:
            all_headings[heading] = section

    for line in text.splitlines():

        cleaned_line = line.strip()

        if not cleaned_line:
            continue

        heading = cleaned_line.lower().strip(" :|-")

        if heading in all_headings:
            current_section = all_headings[heading]
            continue

        #stop collecting when a different section heading appears
        if heading in {
            "skills",
            "technical skills",
            "summary",
            "professional summary",
            "career objective",
            "contact",
            "personal details",
            "profile"
        }:
            current_section = None
            continue

        if current_section:
            sections[current_section].append(cleaned_line)

    #convert lists to readable strings
    return {
        key: "\n".join(value).strip()
        for key, value in sections.items()
    }




def extract_experience_duration(text):
    """
    Extract explicitly mentioned experience durations
    and calculate durations from employment date ranges.

    Supported formats:
    July 2021 - Present
    Jan 2019 - Dec 2022
    07/2021 - 09/2023
    07-2021 to 09-2023
    2019 - 2022
    2020 - Current
    06/15/2020 - 08/20/2022
    2 years, 6 months
    """

    results = {
        "durations_mentioned": [],
        "calculated_durations": []
    }

    if not text or not isinstance(text, str):
        return results

    
    #Extract explicitly mentioned durations
    
    duration_pattern = (
        r"\b\d+(?:\.\d+)?\s*"
        r"(?:\+?\s*)?"
        r"(?:years?|yrs?|months?|mos?)\b"
    )

    mentioned = re.findall(
        duration_pattern,
        text,
        re.IGNORECASE
    )

    results["durations_mentioned"] = list(
        dict.fromkeys(mentioned)
    )

    
    # Date format definitions

    month_names = (
        r"Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|"
        r"Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|"
        r"Aug(?:ust)?|Sep(?:tember)?|Oct(?:ober)?|"
        r"Nov(?:ember)?|Dec(?:ember)?"
    )

    month_map = {
        "jan": 1,
        "feb": 2,
        "mar": 3,
        "apr": 4,
        "may": 5,
        "jun": 6,
        "jul": 7,
        "aug": 8,
        "sep": 9,
        "oct": 10,
        "nov": 11,
        "dec": 12
    }

    end_words = r"Present|Current|Now"

    #Convert date strings into datetime objects
    

    def parse_date(date_string):

        date_string = date_string.strip()

        if re.fullmatch(end_words, date_string, re.IGNORECASE):
            return datetime.now().replace(day=1)

        # Month name + year: July 2021
        match = re.fullmatch(
            rf"({month_names})\s+(\d{{4}})",
            date_string,
            re.IGNORECASE
        )

        if match:
            month = month_map[match.group(1)[:3].lower()]
            year = int(match.group(2))
            return datetime(year, month, 1)

        # Numeric month/year: 07/2021 or 07-2021
        match = re.fullmatch(
            r"(0?[1-9]|1[0-2])[/.-](\d{4})",
            date_string
        )

        if match:
            return datetime(
                int(match.group(2)),
                int(match.group(1)),
                1
            )

        # Year only: 2021
        match = re.fullmatch(r"\d{4}", date_string)

        if match:
            return datetime(int(date_string), 1, 1)

        # Full numeric date: 06/15/2020
        match = re.fullmatch(
            r"(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})",
            date_string
        )

        if match:
            month = int(match.group(1))
            day = int(match.group(2))
            year = int(match.group(3))

            try:
                return datetime(year, month, day)
            except ValueError:
                return None

        return None


    month_year = rf"(?:{month_names})\s+\d{{4}}"

    numeric_month_year = r"(?:0?[1-9]|1[0-2])[/.-]\d{4}"

    full_date = r"\d{1,2}[/.-]\d{1,2}[/.-]\d{4}"

    year_only = r"\d{4}"

    date_pattern = (
        rf"(?:{month_year}|{full_date}|"
        rf"{numeric_month_year}|{year_only})"
    )

    all_dates = rf"(?:{date_pattern}|{end_words})"

    
    # Find employment date ranges

    range_pattern = re.compile(
        rf"(?<!\d)"
        rf"({date_pattern})"
        rf"\s*(?:-|–|—|\bto\b)\s*"
        rf"({all_dates})"
        rf"(?!\d)",
        re.IGNORECASE
    )

    for match in range_pattern.finditer(text):

        start_string = match.group(1)
        end_string = match.group(2)

        start_date = parse_date(start_string)
        end_date = parse_date(end_string)

        if not start_date or not end_date:
            continue

        # Ignore invalid date ranges
        if end_date < start_date:
            continue

        # Calculate difference in months
        months = (
            (end_date.year - start_date.year) * 12
            + end_date.month - start_date.month
        )

        years = months // 12
        remaining_months = months % 12

        results["calculated_durations"].append({
            "start_date": start_string,
            "end_date": end_string,
            "duration_months": months,
            "duration": f"{years} years, {remaining_months} months"
        })

    return results



def extract_information(parsed_resume):
 
    if not isinstance(parsed_resume, dict):
        raise TypeError(
            "parsed_resume must be a dictionary returned by the parser."
        )

    text = parsed_resume.get("text", "")

    if not isinstance(text, str) or not text.strip():
        raise ValueError(
            "The parser output does not contain usable resume text."
        )

    #extract basic information
    name = extract_name(text)

    emails = extract_email(text)

    phones = extract_phone(text)

    #extract skills
    skills = extract_skills(text)

    #extract resume sections
    sections = extract_sections(text)

    #extract explicitly mentioned experience durations
    experience_duration = extract_experience_duration(sections["experience"])

    
    candidate_data = {

        "personal_information": {
            "name": name,
            "email": emails,
            "phone": phones
        },

        "skills": skills,

        "education": sections["education"],

        "experience": {
            "details": sections["experience"],
            "durations_mentioned": experience_duration["durations_mentioned"],
            "calculated_durations": experience_duration["calculated_durations"]
        },

        "projects": sections["projects"],

        "certifications": sections["certifications"],

        "source_metadata": parsed_resume.get("metadata", {}),

        "extraction_warnings": parsed_resume.get("warnings", [])
    }

    return candidate_data


'''
if __name__ == "__main__":
    # For testing purposes, use this block
    from modules.parser.new_parser import parse_resume

    resume_path = 

    try:

        parsed_resume = parse_resume(resume_path)

        candidate_data = extract_information(parsed_resume)

        print("\n========== EXTRACTION SUCCESSFUL ==========")

        print("\nCANDIDATE INFORMATION:")

        for section, details in candidate_data.items():

            print(f"\n{section.upper()}:")

            print(details)

    except Exception as error:

        print("\nEXTRACTION FAILED:")
        print(error)
'''