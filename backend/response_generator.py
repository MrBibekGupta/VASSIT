"""
Natural Response Generator & Conversational Follow-Up Selector for VA Assist.
Generates human-like, non-monotonous conversational replies and tailored follow-ups
in English, Nepali, and mixed Nepali-English.
"""

from __future__ import annotations
import random
from typing import Optional, Dict, Any


# Follow-up prompts categorized by context/service
FOLLOW_UP_SUGGESTIONS = {
    "org_general": [
        "Would you like me to find its phone number or check available courses?",
        "Would you like me to open its official website or check its exact location?",
        "Should I look up its contact information or admission details?",
    ],
    "org_contact": [
        "Would you like me to check its location or open its official website?",
        "Would you like to know more about the courses offered here?",
    ],
    "org_location": [
        "Would you like me to look up its contact phone number or email?",
        "Would you like me to open its website for directions and details?",
    ],
    "org_courses": [
        "Would you like to check its admission requirements or contact information?",
        "Would you like me to find its official website for course curriculum?",
    ],
    "org_website": [
        "Would you like me to read the headlines or search for contact details on this site?",
        "Would you like me to check courses or location information for this institution?",
    ],
    "video_nav": [
        "Would you like to watch the next video or like this one?",
        "Would you like me to unmute the video or skip to the next?",
    ],
    "video_audio": [
        "Video sound is playing. Would you like to watch in full screen or next reel?",
        "Sound is now muted. Let me know if you would like me to unmute or play next.",
    ],
    "email_draft": [
        "Would you like me to send this email now, or should we edit the body?",
        "Shall I send the email, or would you like to add anything else?",
    ],
    "search": [
        "Would you like me to open the first result or read the top summary?",
        "Would you like to search for more details or open this page?",
    ],
    "social": [
        "Would you like me to scroll down, open notifications, or play the first post?",
        "Would you like to search for a profile or view the latest feed?",
    ],
    # Nepali follow-ups
    "org_general_ne": [
        "यसको फोन नम्बर वा ठेगाना पत्ता लगाउन चाहनुहुन्छ?",
        "यसको आधिकारिक वेबसाइट खोल्ने वा थप जानकारी खोज्ने हो?",
    ],
    "org_contact_ne": [
        "यसको ठेगाना वा वेबसाइट हेर्न चाहनुहुन्छ?",
    ],
    "video_nav_ne": [
        "अर्को भिडियो बजाउने कि आवाज खोल्ने?",
    ],
}


class ResponseGenerator:
    """Intelligent conversational response and follow-up builder."""

    def __init__(self):
        pass

    def get_follow_up(self, category: str, entity_name: Optional[str] = None, is_nepali: bool = False) -> str:
        """Return a relevant, natural follow-up question."""
        key = f"{category}_ne" if is_nepali and f"{category}_ne" in FOLLOW_UP_SUGGESTIONS else category
        suggestions = FOLLOW_UP_SUGGESTIONS.get(key, FOLLOW_UP_SUGGESTIONS.get("org_general", []))
        if not suggestions:
            return ""
        chosen = random.choice(suggestions)
        if entity_name:
            chosen = chosen.replace("its", f"{entity_name}'s").replace("this institution", entity_name)
        return chosen

    def format_organization_response(
        self,
        org_name: str,
        attr_type: str,
        data: Dict[str, Any],
        is_nepali: bool = False
    ) -> str:
        """Build an informative, conversational response for website/organization queries."""
        name = data.get("name", org_name)
        if attr_type == "contact":
            phone = data.get("phone", "not listed")
            email = data.get("email", "not listed")
            if is_nepali:
                base = f"{name} को सम्पर्क फोन नम्बर {phone} र इमेल {email} हो।"
            else:
                base = f"The contact phone number for {name} is {phone}, and the email is {email}."
            follow = self.get_follow_up("org_contact", name, is_nepali)

        elif attr_type == "location":
            location = data.get("location", "Kathmandu, Nepal")
            if is_nepali:
                base = f"{name} {location} मा अवस्थित छ।"
            else:
                base = f"{name} is located at {location}."
            follow = self.get_follow_up("org_location", name, is_nepali)

        elif attr_type == "courses":
            courses = data.get("courses", "")
            if isinstance(courses, list):
                course_str = ", ".join(courses[:4]) if courses else "various undergraduate and graduate programs"
            else:
                course_str = str(courses) if courses else "various undergraduate and graduate programs"
            if is_nepali:
                base = f"{name} मा {course_str} जस्ता कार्यक्रमहरू उपलब्ध छन्।"
            else:
                base = f"{name} offers programs including {course_str}."
            follow = self.get_follow_up("org_courses", name, is_nepali)

        elif attr_type == "website":
            site = data.get("website", "")
            if is_nepali:
                base = f"{name} को आधिकारिक वेबसाइट {site} हो।"
            else:
                base = f"The official website for {name} is {site}."
            follow = self.get_follow_up("org_website", name, is_nepali)

        else:
            # General overview
            location = data.get("location", "Kathmandu, Nepal")
            site = data.get("website", "")
            if is_nepali:
                base = f"मैले {name} फेला पारेँ। यो {location} मा अवस्थित छ र यसको वेबसाइट {site} हो।"
            else:
                base = f"I found {name}. It is located in {location}, and its official website is {site}."
            follow = self.get_follow_up("org_general", name, is_nepali)

        return f"{base} {follow}".strip()

    def format_negation_response(self, action_description: str, is_nepali: bool = False) -> str:
        """Politely acknowledge when a user tells the assistant NOT to do something."""
        if is_nepali:
            return f"हुन्छ, म {action_description} गर्दिनँ।"
        if action_description:
            return f"Understood, I will not {action_description}."
        return "Understood, I will not do that."

    def format_composite_response(self, steps_summary: list[str], is_nepali: bool = False) -> str:
        """Synthesize multiple sub-step results into a smooth conversational response."""
        if not steps_summary:
            return "All requested tasks have been completed."
        if len(steps_summary) == 1:
            return steps_summary[0]
        if is_nepali:
            joined = " र त्यसपछि ".join(steps_summary)
            return f"{joined}।"
        joined = ", and ".join(steps_summary)
        return f"{joined}."


RESPONSE_GENERATOR = ResponseGenerator()
