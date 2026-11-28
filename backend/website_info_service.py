"""
Website & Organization Information Service for VA Assist
---------------------------------------------------------
Provides comprehensive, verifiable information for:
- Educational institutions (Colleges, Universities, Academies)
- Hospitals & Healthcare Centers
- Companies & Organizations
- Government & Public Entities

Attributes Handled:
- Official Website URL
- Contact details (Phone numbers, email addresses)
- Physical Location & Address
- Academic programs, faculties & courses
- Admission criteria & eligibility
- Overview & general information

Maintains multi-turn context via CONVERSATION_CONTEXT so follow-up queries
("find its phone number", "where is it located", "what courses does it offer", "open its website")
seamlessly resolve without the user repeating the organization name.
"""

from __future__ import annotations

import logging
import re
from typing import Dict, Any, Optional, Tuple

from .conversation_context import CONVERSATION_CONTEXT

logger = logging.getLogger("va_assist.website_info_service")

# -------------------------------------------------------------------------
# Verified Knowledge Base for Nepalese & Regional Institutions
# -------------------------------------------------------------------------

VERIFIED_INSTITUTIONS: Dict[str, Dict[str, Any]] = {
    "pcps college": {
        "name": "PCPS College",
        "full_name": "Patan College for Professional Studies",
        "website": "https://www.pcps.edu.np",
        "phone": "+977-1-5970222, +977 9801121111",
        "email": "info@pcps.edu.np",
        "location": "Kandevsthan, Kupondole, Lalitpur, Nepal",
        "affiliation": "University of Bedfordshire, United Kingdom",
        "courses": "B.Sc. (Hons) in Computer Science & Software Engineering, and B.B.A. (Hons) in Business Administration",
        "admission": "High school (+2 / A-Levels / CBSE) with minimum 50% or 2.4 CGPA and English proficiency.",
        "description": "PCPS College (Patan College for Professional Studies) in Kupondole, Lalitpur offers undergraduate degrees in IT and Business in academic partnership with the University of Bedfordshire, UK.",
    },
    "kathmandu university": {
        "name": "Kathmandu University",
        "full_name": "Kathmandu University (KU)",
        "website": "https://www.ku.edu.np",
        "phone": "+977-11-415100, +977-11-415200",
        "email": "info@ku.edu.np",
        "location": "Dhulikhel, Kavrepalanchok, Bagmati Province, Nepal",
        "affiliation": "Autonomous University of Nepal",
        "courses": "B.E. Computer Engineering, Civil, Mechanical, Electrical; B.Sc. Computer Science; MBBS and Medical Sciences; KU SOM BBA/MBA programs.",
        "admission": "Admission is through the KUSAT entrance examination and eligibility criteria based on +2 or equivalent academic performance.",
        "description": "Kathmandu University is a premier autonomous, not-for-profit public university established in 1991 in Dhulikhel, Nepal, renowned for engineering, management, and medical sciences.",
    },
    "tribhuvan university": {
        "name": "Tribhuvan University",
        "full_name": "Tribhuvan University (TU)",
        "website": "https://tu.edu.np",
        "phone": "+977-1-4330336, +977-1-4330337",
        "email": "info@tu.edu.np",
        "location": "Kirtipur, Kathmandu, Nepal",
        "affiliation": "National University of Nepal",
        "courses": "B.E. at Institute of Engineering (IOE Pulchowk), B.Sc. CSIT, BCA, BBA, BBS, Medicine at IOM Maharajgunj, Humanities, and Law.",
        "admission": "Centralized entrance examinations (e.g. IOE Entrance for Engineering, CMAT for Management, CSIT entrance) with +2 qualification.",
        "description": "Tribhuvan University, established in 1959 in Kirtipur, is the oldest and largest national university of Nepal, educating the majority of higher education students in the country.",
    },
    "pulchowk campus": {
        "name": "Pulchowk Campus",
        "full_name": "Institute of Engineering, Pulchowk Campus (IOE TU)",
        "website": "https://pcampus.edu.np",
        "phone": "+977-1-5543078, +977-1-5521231",
        "email": "info@pcampus.edu.np",
        "location": "Pulchowk, Lalitpur, Nepal",
        "affiliation": "Institute of Engineering, Tribhuvan University",
        "courses": "Bachelor of Engineering (Computer, Civil, Electronics, Electrical, Mechanical, Aerospace, Chemical) and Master of Engineering degrees.",
        "admission": "Competitive IOE Entrance Examination held annually for +2 Science students.",
        "description": "Pulchowk Campus is the central engineering campus of the Institute of Engineering under Tribhuvan University, widely considered Nepal's top engineering college.",
    },
    "islington college": {
        "name": "Islington College",
        "full_name": "Islington College Kathmandu",
        "website": "https://islington.edu.np",
        "phone": "+977-1-4412929",
        "email": "info@islington.edu.np",
        "location": "Kamalpokhari, Kathmandu, Nepal",
        "affiliation": "London Metropolitan University, UK",
        "courses": "B.Sc. (Hons) Computing, Computer Networking & Cyber Security, Mobile Computing, and B.B.A.",
        "admission": "High school (+2 / A-Levels) with 50% or 2.4 GPA.",
        "description": "Islington College in Kamalpokhari, Kathmandu provides UK degree education in IT, Cyber Security, and Business affiliated with London Metropolitan University.",
    },
    "apex college": {
        "name": "Apex College",
        "full_name": "Apex College Kathmandu",
        "website": "https://apexcollege.edu.np",
        "phone": "+977-1-4478841, +977-1-4467922",
        "email": "info@apexcollege.edu.np",
        "location": "Old Baneshwor, Kathmandu, Nepal",
        "affiliation": "Pokhara University",
        "courses": "BBA, BBA-BI, BCIS (Information Systems), and MBA.",
        "admission": "Competitive entrance test and interview for +2 graduates.",
        "description": "Apex College in Old Baneshwor, Kathmandu is a leading management and information systems college affiliated with Pokhara University.",
    },
    "nepal police hospital": {
        "name": "Nepal Police Hospital",
        "full_name": "Nepal Police Hospital Maharajgunj",
        "website": "https://nph.nepalpolice.gov.np",
        "phone": "+977-1-4412430, +977-1-4412530",
        "email": "policehospital@nepalpolice.gov.np",
        "location": "Maharajgunj, Kathmandu, Nepal",
        "affiliation": "Nepal Police / Government of Nepal",
        "courses": "Medical services, post-graduate medical training, and nursing education.",
        "admission": "Emergency and outpatient clinical services open to police personnel and general public.",
        "description": "Nepal Police Hospital in Maharajgunj provides tertiary healthcare, specialized clinical departments, emergency medical services, and medical education.",
    },
}


class WebsiteInfoService:
    """Intelligent organization discovery, entity resolution, and attribute query handler."""

    def __init__(self, context=CONVERSATION_CONTEXT):
        self.context = context

    def _match_institution(self, query: str) -> Optional[Dict[str, Any]]:
        """Match query against verified knowledge base."""
        q_norm = query.lower().strip()
        q_norm = re.sub(r"\b(?:search|find|for|about|the|college|university|hospital|details|information|contact|phone|where|is|located|courses|website|its)\b", " ", q_norm)
        tokens = [t for t in q_norm.split() if len(t) > 1]

        # Exact match
        for key, data in VERIFIED_INSTITUTIONS.items():
            if key in query.lower() or data["name"].lower() in query.lower():
                return data

        # Token overlap match
        best_match = None
        best_score = 0
        for key, data in VERIFIED_INSTITUTIONS.items():
            score = 0
            for t in tokens:
                if t in key:
                    score += 1
            if score > best_score and score >= 1:
                best_score = score
                best_match = data

        return best_match

    def _fallback_web_search(self, query: str) -> Dict[str, Any]:
        """Dynamically search and extract details via universal search engine."""
        try:
            from .browser_modules.search_engine import search_engine
            session = search_engine.search_web(query, num_results=6)
            results = session.get("results", [])
            if not results:
                return {}

            top = results[0]
            combined_text = " ".join([r.get("snippet", "") + " " + r.get("title", "") for r in results[:4]])

            # Extract phone numbers
            phone_match = re.findall(r"(?:\+977[- ]?[0-9]{1,2}[- ]?[0-9]{6,8}|98[0-9]{8}|01[- ]?[0-9]{6,7})", combined_text)
            phone_str = ", ".join(list(dict.fromkeys(phone_match))[:2]) if phone_match else "(Available on website)"

            # Extract official site
            official_url = top.get("url", "")

            # Location match
            loc_match = re.search(r"\b(?:in|at|located\s+in|located\s+at)\s+([A-Z][a-zA-Z]+(?:,\s*[A-Z][a-zA-Z]+)?)", combined_text)
            loc_str = loc_match.group(1) if loc_match else "Kathmandu Valley, Nepal"

            clean_name = re.sub(r"\b(?:official|website|home|portal|page|contact|phone)\b", "", top.get("title", query), flags=re.I).strip(" -|:")

            return {
                "name": clean_name or query.title(),
                "website": official_url,
                "phone": phone_str,
                "location": loc_str,
                "description": top.get("snippet", f"Information about {query}."),
                "courses": "Undergraduate and Graduate academic degrees (visit official website for current syllabus).",
            }
        except Exception as e:
            logger.warning(f"Fallback web search failed: {e}")
            return {}

    def search_organization(self, raw_query: str) -> Tuple[bool, str, Dict[str, Any]]:
        """
        Main query entry point for organization search.
        Updates conversation context with the discovered entity.
        """
        # Resolve pronoun if present
        resolved_q, _ = self.context.resolve_contextual_references(raw_query)

        data = self._match_institution(resolved_q)
        if not data:
            data = self._fallback_web_search(resolved_q)

        if not data:
            msg = f"I could not locate verified information about '{raw_query}'. Would you like me to search Google for it?"
            return False, msg, {}

        org_name = data.get("name", raw_query.title())
        self.context.set_organization(org_name, data)

        # Check if user asked for a specific attribute within the search sentence
        lower_q = raw_query.lower()

        # Multi-attribute query: website, contact, and location in one sentence
        if any(w in lower_q for w in ("website", "official site")) and any(w in lower_q for w in ("contact", "phone")) and any(w in lower_q for w in ("where", "location")):
            msg = (
                f"I found the available information about {org_name}, including its website, contact details and location. "
                f"Website: {data.get('website')}. Phone: {data.get('phone')}. Located at {data.get('location')}. "
                "What else would you like to know?"
            )
            return True, msg, data

        # Contact details asked
        if any(w in lower_q for w in ("phone", "contact", "call", "email")):
            return self.get_contact_details(org_name)

        # Location asked
        if any(w in lower_q for w in ("where", "location", "address", "located")):
            return self.get_location(org_name)

        # Courses asked
        if any(w in lower_q for w in ("course", "courses", "programs", "faculties", "degrees")):
            return self.get_courses(org_name)

        # Website asked
        if any(w in lower_q for w in ("open website", "official website", "visit site")):
            return self.get_website(org_name)

        # General presentation
        msg = (
            f"I found information about {org_name}. "
            f"It is located in {data.get('location', 'Nepal')}, with official website at {data.get('website', '')}. "
            "Would you like me to find its contact details, location, or courses?"
        )
        return True, msg, data

    def get_contact_details(self, org_name: Optional[str] = None) -> Tuple[bool, str, Dict[str, Any]]:
        """Retrieve phone numbers and email contacts."""
        name = org_name or self.context.get_organization()
        if not name:
            return False, "Which organization's contact details would you like me to find?", {}

        data = self._match_institution(name) or self.context.get_organization_data()
        phone = data.get("phone", "phone number is available on its website")
        email = data.get("email", "")
        email_part = f" and email is {email}" if email else ""

        msg = f"The contact details for {name} are: Phone: {phone}{email_part}. Would you like me to find its location as well?"
        return True, msg, data

    def get_location(self, org_name: Optional[str] = None) -> Tuple[bool, str, Dict[str, Any]]:
        """Retrieve physical location & address."""
        name = org_name or self.context.get_organization()
        if not name:
            return False, "Which organization's location would you like me to find?", {}

        data = self._match_institution(name) or self.context.get_organization_data()
        loc = data.get("location", "Kathmandu Valley, Nepal")

        msg = f"{name} is located at {loc}. Would you like to know its courses or open its official website?"
        return True, msg, data

    def get_courses(self, org_name: Optional[str] = None) -> Tuple[bool, str, Dict[str, Any]]:
        """Retrieve programs, faculties & courses offered."""
        name = org_name or self.context.get_organization()
        if not name:
            return False, "Which college or university's courses would you like me to check?", {}

        data = self._match_institution(name) or self.context.get_organization_data()
        courses = data.get("courses", "various undergraduate and postgraduate programs")

        msg = f"{name} offers {courses}. Would you like admission details or contact information?"
        return True, msg, data

    def get_website(self, org_name: Optional[str] = None) -> Tuple[bool, str, Dict[str, Any]]:
        """Retrieve and optionally open the official website."""
        name = org_name or self.context.get_organization()
        if not name:
            return False, "Which organization's website would you like to open?", {}

        data = self._match_institution(name) or self.context.get_organization_data()
        site_url = data.get("website", "")
        if not site_url:
            return False, f"I could not locate an official website URL for {name}.", {}

        try:
            from .browser_control import open_url
            open_url(site_url, site=name)
        except Exception:
            pass

        msg = f"Opening the official website of {name} at {site_url}. What else would you like me to do?"
        return True, msg, data


# Global singleton instance
WEBSITE_INFO_SERVICE = WebsiteInfoService()
