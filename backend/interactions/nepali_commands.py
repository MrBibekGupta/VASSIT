"""
Nepali Voice Command Inventory (105+ Distinct Commands)
=======================================================
Maps distinct Nepali voice command phrases (Devanagari and common Romanized
variants) to VAssist intents and existing English command execution targets.
"""

from typing import List, Dict, Any

# Each entry: (phrase, intent, category, english_target_or_none)
NEPALI_COMMANDS: List[Dict[str, Any]] = [
    # --- A. Conversation and Greetings (15+) ---
    {"phrase": "नमस्ते", "intent": "greeting_namaste", "category": "A. Conversation & Greetings", "target": None},
    {"phrase": "namaste", "intent": "greeting_namaste", "category": "A. Conversation & Greetings", "target": None},
    {"phrase": "शुभ प्रभात", "intent": "greeting_morning", "category": "A. Conversation & Greetings", "target": None},
    {"phrase": "शुभ रात्री", "intent": "greeting_night", "category": "A. Conversation & Greetings", "target": None},
    {"phrase": "तपाईंलाई कस्तो छ", "intent": "how_are_you", "category": "A. Conversation & Greetings", "target": None},
    {"phrase": "सन्चै हुनुहुन्छ", "intent": "how_are_you", "category": "A. Conversation & Greetings", "target": None},
    {"phrase": "म ठीक छु", "intent": "i_am_fine", "category": "A. Conversation & Greetings", "target": None},
    {"phrase": "धन्यवाद", "intent": "thank_you", "category": "A. Conversation & Greetings", "target": None},
    {"phrase": "धेरै धन्यवाद", "intent": "thank_you", "category": "A. Conversation & Greetings", "target": None},
    {"phrase": "कृपया", "intent": "please", "category": "A. Conversation & Greetings", "target": None},
    {"phrase": "मलाई सहयोग गर्नुहोस्", "intent": "help_request", "category": "A. Conversation & Greetings", "target": None},
    {"phrase": "बिदा", "intent": "goodbye", "category": "A. Conversation & Greetings", "target": None},
    {"phrase": "फेरि भेटौँला", "intent": "see_you_again", "category": "A. Conversation & Greetings", "target": None},
    {"phrase": "तपाईंको नाम के हो", "intent": "what_is_your_name", "category": "A. Conversation & Greetings", "target": None},
    {"phrase": "तपाईं के गर्न सक्नुहुन्छ", "intent": "what_can_you_do", "category": "A. Conversation & Greetings", "target": None},
    {"phrase": "मसँग कुरा गर्नुहोस्", "intent": "talk_to_me", "category": "A. Conversation & Greetings", "target": None},
    {"phrase": "आज मलाई के सहयोग गर्न सक्नुहुन्छ", "intent": "how_can_you_help_today", "category": "A. Conversation & Greetings", "target": None},

    # --- B. Browser and Website Commands (15+) ---
    {"phrase": "फेसबुक खोल्नुस् त", "intent": "open_facebook", "category": "B. Browser & Websites", "target": "open facebook"},
    {"phrase": "फेसबुक खोल्नुहोस्", "intent": "open_facebook", "category": "B. Browser & Websites", "target": "open facebook"},
    {"phrase": "फेसबुकमा जानुहोस्", "intent": "open_facebook", "category": "B. Browser & Websites", "target": "open facebook"},
    {"phrase": "facebook kholnus", "intent": "open_facebook", "category": "B. Browser & Websites", "target": "open facebook"},
    {"phrase": "टिकटक खोल्नुस् त", "intent": "open_tiktok", "category": "B. Browser & Websites", "target": "open tiktok"},
    {"phrase": "टिकटक खोल्नुहोस्", "intent": "open_tiktok", "category": "B. Browser & Websites", "target": "open tiktok"},
    {"phrase": "युट्युब खोल्नुहोस्", "intent": "open_youtube", "category": "B. Browser & Websites", "target": "open youtube"},
    {"phrase": "गुगल खोल्नुहोस्", "intent": "open_google", "category": "B. Browser & Websites", "target": "open google"},
    {"phrase": "इन्स्टाग्राम खोल्नुहोस्", "intent": "open_instagram", "category": "B. Browser & Websites", "target": "open instagram"},
    {"phrase": "नयाँ ट्याब खोल्नुहोस्", "intent": "new_tab", "category": "B. Browser & Websites", "target": "open new tab"},
    {"phrase": "यो ट्याब बन्द गर्नुहोस्", "intent": "close_tab", "category": "B. Browser & Websites", "target": "close tab"},
    {"phrase": "अर्को ट्याब खोल्नुहोस्", "intent": "next_tab", "category": "B. Browser & Websites", "target": "next tab"},
    {"phrase": "अघिल्लो पेजमा जानुहोस्", "intent": "previous_page", "category": "B. Browser & Websites", "target": "go back"},
    {"phrase": "पेज रिफ्रेस गर्नुहोस्", "intent": "refresh_page", "category": "B. Browser & Websites", "target": "refresh page"},
    {"phrase": "ब्राउजर बन्द गर्नुहोस्", "intent": "close_browser", "category": "B. Browser & Websites", "target": "close browser"},
    {"phrase": "गुगलमा जानुहोस्", "intent": "open_google", "category": "B. Browser & Websites", "target": "open google"},

    # --- C. Google Search Commands (10) ---
    {"phrase": "गुगलमा {query} खोज्नुहोस्", "intent": "google_search", "category": "C. Search Commands", "target": "search google for {query}"},
    {"phrase": "गुगलमा सफ्टवेयर इन्जिनियरिङ खोज्नुहोस्", "intent": "google_search", "category": "C. Search Commands", "target": "search google for software engineering"},
    {"phrase": "मौसम खोज्नुहोस्", "intent": "google_search", "category": "C. Search Commands", "target": "search google for weather"},
    {"phrase": "नेपालका समाचार खोज्नुहोस्", "intent": "google_search", "category": "C. Search Commands", "target": "search google for nepal news"},
    {"phrase": "आजका मुख्य समाचार देखाउनुहोस्", "intent": "google_search", "category": "C. Search Commands", "target": "read headlines"},
    {"phrase": "युट्युबमा नेपाली गीत खोज्नुहोस्", "intent": "youtube_search", "category": "C. Search Commands", "target": "search youtube for nepali song"},
    {"phrase": "फेसबुकमा भिडियो खोज्नुहोस्", "intent": "facebook_search", "category": "C. Search Commands", "target": "search facebook for video"},
    {"phrase": "गुगलमा यो विषय खोज्नुहोस्", "intent": "google_search", "category": "C. Search Commands", "target": "search google"},
    {"phrase": "इन्टरनेटमा जानकारी खोज्नुहोस्", "intent": "google_search", "category": "C. Search Commands", "target": "search google"},
    {"phrase": "नयाँ जानकारी खोज्नुहोस्", "intent": "google_search", "category": "C. Search Commands", "target": "search google for latest news"},

    # --- D. YouTube and Video Controls (15) ---
    {"phrase": "भिडियो प्ले गर्नुहोस्", "intent": "play_video", "category": "D. YouTube & Video Controls", "target": "play video"},
    {"phrase": "भिडियो पज गर्नुहोस्", "intent": "pause_video", "category": "D. YouTube & Video Controls", "target": "pause video"},
    {"phrase": "भिडियो रोक्नुहोस्", "intent": "stop_video", "category": "D. YouTube & Video Controls", "target": "stop video"},
    {"phrase": "भिडियो फेरि चलाउनुहोस्", "intent": "play_video", "category": "D. YouTube & Video Controls", "target": "resume video"},
    {"phrase": "अर्को भिडियो चलाउनुहोस्", "intent": "next_video", "category": "D. YouTube & Video Controls", "target": "next video"},
    {"phrase": "अघिल्लो भिडियो चलाउनुहोस्", "intent": "previous_video", "category": "D. YouTube & Video Controls", "target": "previous video"},
    {"phrase": "भिडियोको आवाज बढाउनुहोस्", "intent": "volume_up", "category": "D. YouTube & Video Controls", "target": "volume up"},
    {"phrase": "भिडियोको आवाज घटाउनुहोस्", "intent": "volume_down", "category": "D. YouTube & Video Controls", "target": "volume down"},
    {"phrase": "भिडियो म्युट गर्नुहोस्", "intent": "mute_video", "category": "D. YouTube & Video Controls", "target": "mute"},
    {"phrase": "भिडियो अनम्युट गर्नुहोस्", "intent": "unmute_video", "category": "D. YouTube & Video Controls", "target": "unmute"},
    {"phrase": "फुल स्क्रिन गर्नुहोस्", "intent": "fullscreen", "category": "D. YouTube & Video Controls", "target": "fullscreen"},
    {"phrase": "फुल स्क्रिनबाट बाहिर आउनुहोस्", "intent": "exit_fullscreen", "category": "D. YouTube & Video Controls", "target": "exit fullscreen"},
    {"phrase": "भिडियो सुरुदेखि चलाउनुहोस्", "intent": "restart_video", "category": "D. YouTube & Video Controls", "target": "restart video"},
    {"phrase": "युट्युबमा खोज्नुहोस्", "intent": "youtube_search", "category": "D. YouTube & Video Controls", "target": "search youtube"},
    {"phrase": "भिडियो बन्द गर्नुहोस्", "intent": "stop_video", "category": "D. YouTube & Video Controls", "target": "stop video"},

    # --- E. Facebook Commands (10) ---
    {"phrase": "फेसबुकमा पोस्ट गर्नुहोस्", "intent": "facebook_post", "category": "E. Facebook Commands", "target": "create facebook post"},
    {"phrase": "फेसबुकमा नयाँ पोस्ट लेख्नुहोस्", "intent": "facebook_post", "category": "E. Facebook Commands", "target": "write facebook post"},
    {"phrase": "फेसबुकमा कमेन्ट गर्नुहोस्", "intent": "facebook_comment", "category": "E. Facebook Commands", "target": "comment on facebook"},
    {"phrase": "फेसबुकको नोटिफिकेसन खोल्नुहोस्", "intent": "facebook_notifications", "category": "E. Facebook Commands", "target": "open facebook notifications"},
    {"phrase": "फेसबुकमा समाचार हेर्नुहोस्", "intent": "facebook_home", "category": "E. Facebook Commands", "target": "open facebook feed"},
    {"phrase": "फेसबुकमा भिडियो खोल्नुहोस्", "intent": "facebook_reels", "category": "E. Facebook Commands", "target": "open facebook watch"},
    {"phrase": "फेसबुकको होमपेजमा जानुहोस्", "intent": "facebook_home", "category": "E. Facebook Commands", "target": "go to facebook home"},
    {"phrase": "फेसबुकमा पोस्ट सेयर गर्नुहोस्", "intent": "facebook_share", "category": "E. Facebook Commands", "target": "share facebook post"},
    {"phrase": "फेसबुकको रील खोल्नुहोस्", "intent": "facebook_reels", "category": "E. Facebook Commands", "target": "open facebook reels"},
    {"phrase": "फेसबुक बन्द गर्नुहोस्", "intent": "close_tab", "category": "E. Facebook Commands", "target": "close facebook"},

    # --- F. Instagram Commands (10) ---
    {"phrase": "इन्स्टाग्राममा रील हेर्नुहोस्", "intent": "instagram_reels", "category": "F. Instagram Commands", "target": "open instagram reels"},
    {"phrase": "अर्को रील चलाउनुहोस्", "intent": "next_video", "category": "F. Instagram Commands", "target": "next reel"},
    {"phrase": "अघिल्लो रील चलाउनुहोस्", "intent": "previous_video", "category": "F. Instagram Commands", "target": "previous reel"},
    {"phrase": "इन्स्टाग्राममा पोस्ट हेर्नुहोस्", "intent": "instagram_home", "category": "F. Instagram Commands", "target": "open instagram"},
    {"phrase": "इन्स्टाग्राममा लाइक गर्नुहोस्", "intent": "instagram_like", "category": "F. Instagram Commands", "target": "like instagram post"},
    {"phrase": "इन्स्टाग्राममा कमेन्ट गर्नुहोस्", "intent": "instagram_comment", "category": "F. Instagram Commands", "target": "comment on instagram"},
    {"phrase": "इन्स्टाग्रामको होमपेज खोल्नुहोस्", "intent": "instagram_home", "category": "F. Instagram Commands", "target": "go to instagram home"},
    {"phrase": "इन्स्टाग्राममा भिडियो हेर्नुहोस्", "intent": "instagram_reels", "category": "F. Instagram Commands", "target": "play instagram video"},
    {"phrase": "इन्स्टाग्राम बन्द गर्नुहोस्", "intent": "close_tab", "category": "F. Instagram Commands", "target": "close instagram"},
    {"phrase": "इन्स्टाग्राममा जानुहोस्", "intent": "open_instagram", "category": "F. Instagram Commands", "target": "open instagram"},

    # --- G. TikTok Commands (10) ---
    {"phrase": "टिकटकमा भिडियो हेर्नुहोस्", "intent": "open_tiktok", "category": "G. TikTok Commands", "target": "open tiktok"},
    {"phrase": "टिकटकमा अर्को भिडियो चलाउनुहोस्", "intent": "next_video", "category": "G. TikTok Commands", "target": "next tiktok video"},
    {"phrase": "टिकटकमा अघिल्लो भिडियो चलाउनुहोस्", "intent": "previous_video", "category": "G. TikTok Commands", "target": "previous tiktok video"},
    {"phrase": "टिकटकमा भिडियो पज गर्नुहोस्", "intent": "pause_video", "category": "G. TikTok Commands", "target": "pause tiktok video"},
    {"phrase": "टिकटकमा भिडियो चलाउनुहोस्", "intent": "play_video", "category": "G. TikTok Commands", "target": "play tiktok video"},
    {"phrase": "टिकटकमा लाइक गर्नुहोस्", "intent": "tiktok_like", "category": "G. TikTok Commands", "target": "like tiktok video"},
    {"phrase": "टिकटकमा कमेन्ट गर्नुहोस्", "intent": "tiktok_comment", "category": "G. TikTok Commands", "target": "comment on tiktok"},
    {"phrase": "टिकटकको होमपेज खोल्नुहोस्", "intent": "tiktok_home", "category": "G. TikTok Commands", "target": "go to tiktok home"},
    {"phrase": "टिकटक बन्द गर्नुहोस्", "intent": "close_tab", "category": "G. TikTok Commands", "target": "close tiktok"},
    {"phrase": "टिकटकमा जानुहोस्", "intent": "open_tiktok", "category": "G. TikTok Commands", "target": "open tiktok"},

    # --- H. System and General Commands (10) ---
    {"phrase": "समय कति भयो", "intent": "get_time", "category": "H. System & General", "target": "what time is it"},
    {"phrase": "आजको मिति बताउनुहोस्", "intent": "get_date", "category": "H. System & General", "target": "what is today's date"},
    {"phrase": "फेरि भन्नुहोस्", "intent": "repeat_last", "category": "H. System & General", "target": "repeat that"},
    {"phrase": "आवाज बढाउनुहोस्", "intent": "volume_up", "category": "H. System & General", "target": "volume up"},
    {"phrase": "आवाज घटाउनुहोस्", "intent": "volume_down", "category": "H. System & General", "target": "volume down"},
    {"phrase": "सुन्न बन्द गर्नुहोस्", "intent": "stop_listening", "category": "H. System & General", "target": "stop listening"},
    {"phrase": "फेरि सुन्न सुरु गर्नुहोस्", "intent": "resume_listening", "category": "H. System & General", "target": "resume listening"},
    {"phrase": "केही बेर पर्खनुहोस्", "intent": "wait", "category": "H. System & General", "target": None},
    {"phrase": "मलाई सम्झाउनुहोस्", "intent": "help_request", "category": "H. System & General", "target": None},
    {"phrase": "सहयोग बन्द गर्नुहोस्", "intent": "goodbye", "category": "H. System & General", "target": None},

    # --- I. Additional Natural Command Variations (10+) ---
    {"phrase": "फेसबुकमा जानुस् न", "intent": "open_facebook", "category": "I. Natural Variations", "target": "open facebook"},
    {"phrase": "टिकटक खोलिदिनुस्", "intent": "open_tiktok", "category": "I. Natural Variations", "target": "open tiktok"},
    {"phrase": "युट्युब खोलिदिनुस्", "intent": "open_youtube", "category": "I. Natural Variations", "target": "open youtube"},
    {"phrase": "गुगलमा खोजिदिनुस्", "intent": "google_search", "category": "I. Natural Variations", "target": "search google"},
    {"phrase": "भिडियो चलाइदिनुस्", "intent": "play_video", "category": "I. Natural Variations", "target": "play video"},
    {"phrase": "भिडियो रोकिदिनुस्", "intent": "stop_video", "category": "I. Natural Variations", "target": "stop video"},
    {"phrase": "अर्को भिडियो देखाइदिनुस्", "intent": "next_video", "category": "I. Natural Variations", "target": "next video"},
    {"phrase": "फेसबुकमा गएर मेरो नाम खोज्नुहोस्", "intent": "facebook_search", "category": "I. Natural Variations", "target": "search facebook for my name"},
    {"phrase": "गुगलमा {query} सर्च गरिदिनुस्", "intent": "google_search", "category": "I. Natural Variations", "target": "search google for {query}"},
    {"phrase": "युट्युबमा भिडियो प्ले गरिदिनुस्", "intent": "play_video", "category": "I. Natural Variations", "target": "play video on youtube"},
]


def get_command_inventory_count() -> int:
    """Return the total number of distinct registered Nepali command entries."""
    return len(NEPALI_COMMANDS)
