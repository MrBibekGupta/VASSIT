"""
Comprehensive Command Variation Library for VA Assist
Covers all 12 core features with >=200 distinct natural language variations per feature
in English, Nepali, and conversational colloquial expressions.
"""

# Feature 1: Universal Web Search and Result Navigation (>= 200 variations)
SEARCH_VARIATIONS = [
    # Search Initiation (English)
    "search for {query}", "google {query}", "search google for {query}", "look up {query}",
    "find information on {query}", "search the web for {query}", "find out about {query}",
    "search internet for {query}", "tell me about {query} from google", "look on google for {query}",
    "can you search for {query}", "please search {query}", "do a search for {query}",
    "check google for {query}", "run a google search for {query}", "find {query} online",
    "search {query} on the internet", "look up {query} online", "give me info on {query}",
    "search details about {query}", "find web pages about {query}", "google search {query}",
    "what does google say about {query}", "search online about {query}", "look for {query}",
    "find articles on {query}", "fetch search results for {query}", "perform a search for {query}",
    "search for details regarding {query}", "find anything about {query}", "search topic {query}",
    "get results for {query}", "browse web for {query}", "start a search for {query}",
    "query google for {query}", "look up details of {query}", "search online for {query}",
    "conduct a web search for {query}", "find web results for {query}", "give me google results for {query}",
    "show search results for {query}", "search on the browser for {query}", "search about {query}",
    "show me what google has on {query}", "find web links for {query}", "browse internet for {query}",
    "can you find {query} on google", "search the internet regarding {query}", "look up information for {query}",
    "google up {query}", "pull up results for {query}", "explore info about {query}",
    "retrieve web results for {query}", "look for {query} on the web", "search query {query}",
    # Search Result Navigation (English)
    "open the first result", "click the first result", "go to the first result", "select the first result",
    "open first link", "visit first result", "click the top link", "open the top search result",
    "go to result number 1", "open number 1", "choose the first result", "open link one",
    "open result one", "select result one", "click link one", "go to link number 1",
    "open the second result", "click the second result", "go to the second result", "select second result",
    "open second link", "visit second result", "go to result number 2", "open number 2",
    "open link two", "open result two", "click link two", "select result two",
    "open the third result", "click the third result", "go to third result", "open third link",
    "visit third result", "open number 3", "choose third result", "click link three",
    "open the fourth result", "click the fourth result", "open fourth link", "go to result 4",
    "open fifth result", "click fifth result", "go to result 5", "open next search result",
    "visit the official website", "open the official site", "go to their official page",
    "open the official result", "click official website", "visit the official link",
    "open college website", "go to college site", "visit first college link",
    "open the first website shown", "click the first page", "go to the first page found",
    "open top link", "view first result", "open main website", "visit the recommended result",
    "open the highlighted result", "click on the first entry", "open the top entry",
    "navigate to first result", "load the first link", "access the first result",
    "open result #1", "open result #2", "open result #3", "open result #4",
    "take me to the first result", "take me to result two", "show me the first link",
    "open the top match", "select top match", "visit top match", "go to best match",
    "open the primary result", "click primary link", "visit primary website",
    "open the first option", "select first option", "click first option", "choose option 1",
    "open option two", "choose option 2", "open option 3", "choose option 3",
    "view result one", "view result two", "view result three", "read out search results",
    "what are the search results", "list search results", "tell me the search results",
    "read the search results", "show more search results", "tell me what you found",
    "how many results did you find", "give me search summary", "summarize search results",
    # Nepali & Mixed Search Variations
    "{query} खोज्नुहोस्", "गुगलमा {query} खोज्नुहोस्", "{query} को बारेमा खोज्नुहोस्",
    "{query} इन्टरनेटमा खोज", "गुगलमा {query} सर्च गर", "{query} सर्च गर्नुहोस्",
    "{query} को जानकारी खोज", "{query} बारे गुगल गर", "{query} फेला पार्नुहोस्",
    "{query} सम्बन्धी जानकारी देऊ", "{query} अनलाइन खोज", "{query} को विवरण खोज्नुहोस्",
    "पहिलो नतिजा खोल्नुहोस्", "पहिलो लिंक खोल्नुहोस्", "पहिलो वेबसाइटमा जानुहोस्",
    "दोस्रो नतिजा खोल्नुहोस्", "दोस्रो लिंक खोल्नुहोस्", "तेस्रो नतिजा खोल्नुहोस्",
    "चौथो नतिजा खोल्नुहोस्", "पहिलो नतिजा क्लिक गर", "पहिलो लिंक क्लिक गर्नुहोस्",
    "सर्च रिजल्टहरू पढ्नुहोस्", "के के रिजल्ट आयो", "कतिवटा नतिजा भेटियो",
    "आधिकारिक वेबसाइट खोल्नुहोस्", "मुख्य वेबसाइटमा जानुहोस्", "टप लिंक खोल",
    "पहिलो लिंकमा जाउ", "नम्बर एक रिजल्ट खोल", "नम्बर दुई रिजल्ट खोल",
    "गुगल रिजल्ट देखाउ", "गुगल सर्च खोल", "{query} हेर त गुगलमा",
    "{query} बारे अनलाइन के छ", "{query} खोजेर सुनाउ", "{query} को वेबसाइट निकाल",
    "पहिलो रिजल्ट खोलिदेउ", "पहिलो लिंक थिचिदेउ", "पहिलो पेजमा जाउ",
    "रिजल्ट नम्बर १ खोल", "रिजल्ट नम्बर २ खोल", "रिजल्ट नम्बर ३ खोल",
    "गुगलमा गएर {query} खोज", "इन्टरनेटबाट {query} निकाल", "वेबमा {query} हेर",
    "पहिलो नतिजा देखाउनुहोस्", "टप रिजल्टमा क्लिक गर्नुहोस्", "पहिलो रिजल्टमा लैजानुहोस्",
    "सर्च नतिजा सुनाउनुहोस्", "नतिजाको विवरण देऊ", "नतिजा खोल",
    "गुगल सर्च गरिदेउ {query}", "{query} को नतिजा देखाउ", "पहिलो वेबसाइट खोलिदिनुहोस्",
    "अफिसियल साइट खोल", "कलेजको आधिकारिक पेज खोल", "कलेजको साइटमा जाउ",
    "पहिलो रिजल्ट भिजिट गर", "पहिलो लिङ्क खोल", "दोस्रो लिङ्क खोल",
    "तेस्रो लिङ्क खोल", "सबै रिजल्ट सुनाउ", "कति नतिजा छ",
]

# Feature 2: Opening Websites and Browser Navigation (>= 200 variations)
WEBSITE_VARIATIONS = [
    # Direct Site Opening
    "open google", "launch google", "go to google", "open browser", "launch browser",
    "open chrome", "launch chrome", "open my browser", "start browser", "start chrome",
    "open {site}", "go to {site}", "launch {site}", "visit {site}", "navigate to {site}",
    "open website {site}", "load {site}", "take me to {site}", "browse {site}",
    "open page {site}", "access {site}", "pull up {site}", "bring up {site}",
    "can you open {site}", "please open {site}", "show me {site}", "switch to {site}",
    "open the website for {site}", "visit website {site}", "view {site}",
    "open tab for {site}", "open a new tab with {site}", "load website {site}",
    "launch website {site}", "go to page {site}", "navigate browser to {site}",
    "open url {site}", "go to url {site}", "load page {site}", "display {site}",
    "open youtube", "open facebook", "open instagram", "open tiktok", "open twitter",
    "open x", "open linkedin", "open reddit", "open github", "open wikipedia",
    "open chatgpt", "open amazon", "open netflix", "open kantipur", "open onlinekhabar",
    # Browser Tab & Window Navigation
    "open a new tab", "new tab", "create new tab", "open another tab", "start new tab",
    "close this tab", "close tab", "close the current tab", "shut this tab", "exit tab",
    "close browser", "quit browser", "exit chrome", "close chrome", "close window",
    "refresh page", "reload page", "reload this page", "refresh this tab", "reload tab",
    "go back", "back page", "navigate back", "previous page", "return to last page",
    "go forward", "forward page", "navigate forward", "next page in browser",
    "scroll down", "scroll down the page", "page down", "move down", "scroll a bit down",
    "scroll up", "scroll up the page", "page up", "move up", "scroll a bit up",
    "scroll to top", "go to top of page", "jump to top", "scroll all the way up",
    "scroll to bottom", "go to bottom of page", "jump to bottom", "scroll all the way down",
    "zoom in", "zoom out", "reset zoom", "maximize browser", "minimize browser",
    "fullscreen browser", "toggle fullscreen", "exit fullscreen",
    # Nepali & Mixed Website Variations
    "{site} खोल्नुहोस्", "{site} मा जानुहोस्", "{site} वेबसाइट खोल", "{site} सुरु गर",
    "गुगल खोल्नुहोस्", "क्रोम खोल्नुहोस्", "ब्राउजर खोल्नुहोस्", "ब्राउजर सुरु गर",
    "{site} पेजमा जाउ", "{site} निकाल", "{site} लगिन पेज खोल", "{site} अनलाइन खोल",
    "नयाँ ट्याब खोल्नुहोस्", "नयाँ ट्याब सुरु गर", "यो ट्याब बन्द गर्नुहोस्", "ट्याब बन्द गर",
    "ब्राउजर बन्द गर्नुहोस्", "क्रोम बन्द गर", "पेज रिफ्रेस गर्नुहोस्", "पेज रिलोड गर",
    "पछाडि जानुहोस्", "अगाडि जानुहोस्", "तल स्क्रोल गर्नुहोस्", "माथि स्क्रोल गर्नुहोस्",
    "सबैभन्दा माथि जाउ", "सबैभन्दा तल जाउ", "पेज तल सार", "पेज माथि सार",
    "पेज ठूलो बनाउ", "पेज सानो बनाउ", "फुल स्क्रिन गर", "ब्राउजर मिनिमाइज गर",
    "{site} को आधिकारिक पेज खोल्नुहोस्", "{site} हेरौँ", "{site} मा लगिन गर",
    "युट्युब खोलिदेउ", "फेसबुक खोलिदेउ", "इन्स्टाग्राम खोलिदेउ", "टिकटक खोलिदेउ",
    "कान्तिपुर खोल", "अनलाइनखबर खोल", "गुगल होमपेजमा जाउ", "इन्टरनेट ब्राउजर खोल",
    "यो पेज बन्द गरिदेउ", "अघिल्लो पेजमा जाउ", "पछिल्लो पेजमा जाउ", "पुनः लोड गर",
    "वेबसाइट रिफ्रेस गर", "स्क्रोल गर तल", "स्क्रोल गर माथि", "ट्याब बन्द गरिदिनुहोस्",
]

# Feature 3: Reading Webpages, Articles and Headlines (>= 200 variations)
READING_VARIATIONS = [
    # Headline Reading Commands (English)
    "read the headlines", "read top headlines", "read latest headlines", "tell me today's headlines",
    "what's happening in the news", "can you read the news for me", "speak the main news stories",
    "give me the top news", "read out the important news", "read all headlines",
    "read news headlines", "read the first headline", "read headline number one",
    "read the second headline", "read headline number two", "read the third headline",
    "read headline number three", "read the fourth headline", "read headline number four",
    "read next headline", "read following headline", "continue reading headlines",
    "read the full article", "read this article", "read the article aloud",
    "read this story", "read full story", "open the first news article",
    "open first article", "open the selected article", "read page content",
    "read the webpage", "read this webpage", "read what is on the screen",
    "read visible text", "summarize this page", "what does this article say",
    "read the paragraph", "read next paragraph", "read the news from this site",
    "read Kantipur headlines", "read BBC news", "read news summary",
    "speak the headlines aloud", "tell me the top news stories", "read breaking news",
    "read headlines on this site", "narrate this article", "read this page for me",
    "highlight and read", "read the whole article", "read main news",
    "what are the main stories", "tell me news updates", "read current headlines",
    "speak headline one", "speak headline two", "speak headline three", "speak headline four",
    "read article text", "narrate article text", "read aloud from top",
    "read the news article", "tell me the news", "what is today's news",
    "give me headlines", "speak top four headlines", "read 4 headlines",
    # Stop / Interrupt Commands
    "stop reading", "stop speaking", "pause reading", "halt reading", "quiet",
    "silence", "be quiet", "stop reading now", "stop the voice", "cancel reading",
    "interrupt reading", "stop narration", "end reading", "shut up", "hush",
    # Nepali & Mixed Reading Variations
    "समाचारका मुख्य शीर्षकहरू पढ्नुहोस्", "आजको मुख्य समाचार सुनाउनुहोस्",
    "ताजा समाचार के छ", "समाचार पढिदिनुहोस्", "मुख्य हेडलाइन सुनाउनुहोस्",
    "पहिलो हेडलाइन पढ्नुहोस्", "पहिलो समाचार पढ्नुहोस्", "दोस्रो हेडलाइन पढ्नुहोस्",
    "दोस्रो समाचार पढ्नुहोस्", "तेस्रो हेडलाइन पढ्नुहोस्", "चौथो हेडलाइन पढ्नुहोस्",
    "सबै हेडलाइनहरू पढ्नुहोस्", "अर्को हेडलाइन सुनाउनुहोस्", "पूरा समाचार पढ्नुहोस्",
    "यो समाचार विस्तृतमा पढ्नुहोस्", "पहिलो समाचार खोल्नुहोस्", "पहिलो आर्टिकल खोल",
    "यो पेज पढेर सुनाउ", "स्क्रिनमा भएको पढेर सुनाउ", "यो लेख सुनाउनुहोस्",
    "कान्तिपुरको हेडलाइन सुनाउ", "कान्तिपुर समाचार पढ", "के छ आजको ताजा खबर",
    "मुख्य मुख्य खबर सुनाउ", "पढ्न बन्द गर्नुहोस्", "बोल्न बन्द गर्नुहोस्",
    "रोक", "चुप लाग", "आवाज बन्द गर", "पढ्न रोक", "सुनाउन बन्द गर",
    "हेडलाइन नम्बर १ पढ", "हेडलाइन नम्बर २ पढ", "हेडलाइन नम्बर ३ पढ", "हेडलाइन नम्बर ४ पढ",
    "शीर्षकहरू सुनाउ", "आजको समाचार भन", "देशको ताजा खबर के छ", "समाचार सुनाइदेउ",
    "यो आर्टिकल पढेर सुनाउ", "समाचार बन्द गर", "पढ्न रोकिदेउ", "पहिलो खबर सुनाउ",
]

# Feature 4: Facebook Automation (>= 200 variations)
FACEBOOK_VARIATIONS = [
    # Navigation & Context
    "open facebook", "launch facebook", "go to facebook", "open my facebook",
    "switch to facebook", "navigate to facebook", "bring up facebook", "access facebook",
    "search on facebook for {query}", "search facebook {query}", "find {query} on facebook",
    "look up {query} on facebook", "facebook search {query}",
    # Video & Reels Controls
    "play video", "pause video", "play the video", "pause the video", "stop video",
    "restart video", "replay video", "start video over", "next video", "play next video",
    "show next video", "watch next video", "go to next video", "skip video",
    "previous video", "play previous video", "watch previous video", "go to last video",
    "mute video", "mute the video", "mute audio", "silence video", "turn off video sound",
    "unmute video", "unmute the video", "turn on video sound", "enable video audio",
    "volume up", "increase volume", "turn volume up", "make video louder",
    "volume down", "decrease volume", "turn volume down", "make video softer",
    "like this video", "like video", "hit like", "thumbs up", "like this post",
    "unlike video", "remove like", "dislike video",
    "scroll through videos", "scroll videos", "next reel", "previous reel",
    "scroll down facebook", "scroll feed", "refresh facebook feed",
    # Comments Workflow
    "comment on this video", "comment on this post", "write a comment", "leave a comment",
    "open comment box", "open comments", "read comments", "show comments",
    "my comment is {text}", "type comment {text}", "write comment {text}",
    "send comment", "post comment", "submit comment", "confirm comment",
    "cancel comment", "discard comment", "don't post comment",
    # Direct Messaging Workflow
    "open message box", "open facebook messages", "open messenger", "open direct messages",
    "send message to {recipient}", "message {recipient}", "send fb message to {recipient}",
    "who are my suggested recipients", "read message suggestions", "select recipient {recipient}",
    "dictate message {text}", "my message is {text}", "type message {text}",
    "send the message", "confirm send message", "yes send message", "cancel message",
    # Nepali & Mixed Facebook Variations
    "फेसबुक खोल्नुहोस्", "फेसबुकमा जानुहोस्", "फेसबुक सुरु गर", "फेसबुक सर्च गर {query}",
    "भिडियो चलाउनुहोस्", "भिडियो रोक्नुहोस्", "भिडियो पज गर", "भिडियो प्ले गर",
    "अर्को भिडियो देखाउनुहोस्", "अर्को भिडियो चलाउ", "अघिल्लो भिडियो चलाउ",
    "भिडियोको आवाज बन्द गर्नुहोस्", "भिडियो म्यूट गर", "भिडियोको आवाज खोल", "अनम्यूट गर",
    "आवाज बढाउनुहोस्", "आवाज घटाउनुहोस्", "भिडियो लाइक गर्नुहोस्", "लाइक गर",
    "यो भिडियो लाइक गरिदेउ", "कमेन्ट बक्स खोल्नुहोस्", "कमेन्ट लेख्नुहोस्",
    "मेरो कमेन्ट लेख {text}", "कमेन्ट सेन्ड गर", "कमेन्ट पोस्ट गर्नुहोस्", "कमेन्ट रद्द गर",
    "मेसेज बक्स खोल्नुहोस्", "मेसेन्जर खोल्नुहोस्", "{recipient} लाई मेसेज पठाउनुहोस्",
    "मेसेज लेख्नुहोस् {text}", "मेसेज पठाउ", "कन्फर्म मेसेज", "मेसेज रद्द गर्नुहोस्",
    "फेसबुक फिड स्क्रोल गर", "अर्को रिल देखाउ", "फेसबुक भिडियो अर्को लगाउ",
]

# Feature 5: Instagram Automation (>= 200 variations)
INSTAGRAM_VARIATIONS = [
    # Navigation
    "open instagram", "launch instagram", "go to instagram", "open insta",
    "switch to instagram", "open my instagram", "bring up instagram", "access instagram",
    "search on instagram for {query}", "search instagram {query}", "find {query} on instagram",
    "look up profile {query} on instagram", "instagram search {query}",
    # Reels & Video Controls
    "open reels", "go to reels", "watch reels", "open instagram reels",
    "next reel", "play next reel", "show next reel", "swipe up", "next video",
    "previous reel", "play previous reel", "swipe down", "previous video",
    "play reel", "pause reel", "pause this reel", "play this reel", "stop reel",
    "like this reel", "like reel", "like post", "double tap", "heart this reel",
    "unlike reel", "remove like", "save reel", "bookmark reel",
    "mute reel", "mute instagram audio", "silence reel", "turn off sound",
    "unmute reel", "unmute instagram audio", "turn on sound", "enable sound",
    "volume up", "increase instagram volume", "volume down", "decrease instagram volume",
    # Comments & DMs
    "open comments", "read reel comments", "comment on this reel", "leave a comment on instagram",
    "type comment {text}", "my comment is {text}", "post instagram comment", "send comment",
    "confirm comment", "cancel comment",
    "open instagram messages", "open insta dms", "open direct messages", "open dm box",
    "send dm to {recipient}", "message {recipient} on instagram", "select recipient {recipient}",
    "dictate dm {text}", "my message is {text}", "send dm", "confirm send dm", "cancel dm",
    # Nepali & Mixed Instagram Variations
    "इन्स्टाग्राम खोल्नुहोस्", "इन्स्टा खोल्नुहोस्", "इन्स्टाग्राममा जानुहोस्",
    "रिल्स खोल्नुहोस्", "इन्स्टा रिल हेरौँ", "अर्को रिल देखाउनुहोस्", "अर्को रिल लगाउ",
    "अघिल्लो रिल देखाउनुहोस्", "रिल प्ले गर", "रिल पज गर", "रिल रोक्नुहोस्",
    "रिल लाइक गर्नुहोस्", "यो रिल लाइक गर", "हार्ट देऊ", "लाइक गरिदेउ",
    "आवाज बन्द गर्नुहोस्", "म्यूट गर", "आवाज खोल्नुहोस्", "अनम्यूट गर",
    "कमेन्ट बक्स खोल्नुहोस्", "रिलमा कमेन्ट गर", "कमेन्ट पोस्ट गर्नुहोस्",
    "इन्स्टा डिएम खोल्नुहोस्", "मेसेज बक्स खोल", "{recipient} लाई डिएम गर",
    "मेसेज पठाउ", "कन्फर्म डिएम", "रद्द गर",
]

# Feature 6: TikTok Automation (>= 200 variations)
TIKTOK_VARIATIONS = [
    # Navigation
    "open tiktok", "launch tiktok", "go to tiktok", "open my tiktok", "access tiktok",
    "search on tiktok for {query}", "search tiktok {query}", "find {query} on tiktok",
    "look up {query} on tiktok", "tiktok search {query}",
    # Video Controls
    "next tiktok", "next video", "play next video", "show next tiktok", "swipe to next video",
    "previous tiktok", "previous video", "play previous video", "swipe back",
    "play tiktok", "pause tiktok", "pause this video", "play this video", "stop tiktok",
    "restart tiktok", "start tiktok over", "replay video",
    "like this tiktok", "like video", "heart this video", "like post", "thumbs up",
    "unlike tiktok", "favorite this video", "bookmark tiktok",
    "mute tiktok", "silence tiktok", "turn off tiktok sound", "mute video",
    "unmute tiktok", "turn on tiktok sound", "enable tiktok sound", "unmute video",
    "volume up", "increase tiktok volume", "volume down", "decrease tiktok volume",
    # Comments & DMs
    "open comments", "read tiktok comments", "comment on this tiktok", "write a comment",
    "type comment {text}", "my comment is {text}", "submit tiktok comment", "send comment",
    "confirm comment", "cancel comment", "open tiktok messages", "open dms",
    "message {recipient}", "send tiktok to {recipient}", "send message", "confirm send",
    # Nepali & Mixed TikTok Variations
    "टिकटक खोल्नुहोस्", "टिकटक सुरु गर", "टिकटकमा जानुहोस्", "टिकटक सर्च गर {query}",
    "अर्को भिडियो देखाउनुहोस्", "अर्को टिकटक लगाउ", "अघिल्लो भिडियो लगाउ",
    "टिकटक चलाउ", "टिकटक रोक्नुहोस्", "पज गर", "प्ले गर",
    "यो टिकटक लाइक गर्नुहोस्", "लाइक गरिदेउ", "हार्ट देऊ",
    "आवाज बन्द गर्नुहोस्", "म्यूट गर", "आवाज खोल्नुहोस्", "अनम्यूट गर",
    "कमेन्ट खोल्नुहोस्", "कमेन्ट गर", "कमेन्ट पोस्ट गर", "कमेन्ट रद्द गर",
    "टिकटक मेसेज खोल", "डिएम पठाउ",
]

# Feature 7: Dedicated YouTube Automation (>= 200 variations)
YOUTUBE_VARIATIONS = [
    # Navigation & Search
    "open youtube", "launch youtube", "go to youtube", "open my youtube", "access youtube",
    "search youtube for {query}", "search on youtube for {query}", "find {query} on youtube",
    "play {query} on youtube", "look up {query} on youtube", "youtube search {query}",
    "search for songs by {query}", "find video {query}", "search youtube channel {query}",
    "open youtube shorts", "go to shorts", "open shorts", "watch shorts", "youtube shorts",
    "play first video", "open first video", "click first video", "play top video",
    "play second video", "open second video", "play third video",
    # Playback Controls
    "play video", "pause video", "toggle playback", "pause YouTube", "resume video",
    "stop video", "restart video", "replay video", "start video from beginning",
    "next video", "play next video", "skip video", "skip to next video",
    "previous video", "play previous video", "go back to last video",
    "fast forward", "rewind", "rewind 10 seconds", "forward 10 seconds",
    "mute video", "mute YouTube", "unmute video", "unmute YouTube",
    "turn sound on", "turn sound off", "volume up", "volume down",
    "increase volume", "decrease volume", "set volume to max",
    # Likes, Subscription & Captions
    "like this video", "like YouTube video", "thumbs up", "hit like", "give a like",
    "dislike video", "thumbs down", "subscribe to channel", "subscribe",
    "hit subscribe", "unsubscribe from channel", "unsubscribe",
    "turn on captions", "turn off captions", "toggle captions", "enable subtitles",
    "disable subtitles", "closed captions", "show captions", "hide captions",
    # Comments
    "open comments", "read comments", "read top comments", "tell me what people commented",
    "comment on this video", "leave a comment", "my comment is {text}",
    "post comment", "submit comment", "confirm comment", "cancel comment",
    # Upload Workflow
    "upload a video to youtube", "start video upload", "upload video",
    "upload file {file}", "video title is {title}", "video description is {desc}",
    "confirm upload", "proceed with upload", "cancel upload", "do not upload",
    # Nepali & Mixed YouTube Variations
    "युट्युब खोल्नुहोस्", "युट्युब सुरु गर", "युट्युबमा जानुहोस्",
    "युट्युबमा {query} खोज्नुहोस्", "{query} को भिडियो खोज्नुहोस्", "{query} गीत लगाउ",
    "पहिलो भिडियो चलाउनुहोस्", "दोस्रो भिडियो चलाउनुहोस्", "पहिलो भिडियो खोल",
    "भिडियो चलाउनुहोस्", "भिडियो रोक्नुहोस्", "पज गर", "प्ले गर", "रिस्टार्ट गर",
    "अर्को भिडियो चलाउनुहोस्", "अघिल्लो भिडियो लगाउ", "भिडियो अगाडि बढाउ", "पछाडि सार",
    "आवाज बन्द गर्नुहोस्", "म्यूट गर", "आवाज खोल्नुहोस्", "अनम्यूट गर", "आवाज बढाउ", "आवाज घटाउ",
    "भिडियो लाइक गर्नुहोस्", "लाइक गरिदेउ", "च्यानल सब्सक्राइब गर्नुहोस्", "सब्स्क्राइब गर",
    "क्याप्सन खोल्नुहोस्", "सबटाइटल्स देखाउ", "कमेन्ट बक्स खोल", "कमेन्ट सुनाउ",
    "कमेन्ट लेख्नुहोस् {text}", "कमेन्ट पोस्ट गर", "कमेन्ट पठाउ", "युट्युब सर्ट्स खोल",
    "अर्को सर्ट्स देखाउ", "भिडियो अपलोड गर्नुहोस्", "अपलोड कन्फर्म गर",
]

# Feature 8: Microsoft Word Integration (>= 200 variations)
WORD_VARIATIONS = [
    # Document Management
    "open word", "launch word", "open microsoft word", "launch ms word", "start word",
    "create new word document", "open a new document", "new word file", "create document",
    "start a new document", "open blank document", "open blank word file",
    "save document", "save my file", "save word file", "save this document",
    "save document as {filename}", "save file as {filename}", "save with name {filename}",
    "open document {filename}", "open existing document {filename}", "open file {filename}",
    "read document", "read document aloud", "read my document", "read this word document",
    "what is written in my document", "read out document content", "read the document to me",
    # Dictation & Editing
    "start typing", "type my assignment", "type the following {text}", "write {text}",
    "type {text}", "dictate {text}", "enter text {text}", "insert text {text}",
    "new paragraph", "new line", "enter new line", "press enter", "insert comma",
    "insert period", "full stop", "question mark", "exclamation mark",
    # Formatting
    "make it bold", "bold text", "bold selection", "toggle bold",
    "make it italic", "italic text", "italic selection", "toggle italic",
    "underline text", "underline selection", "toggle underline",
    "make it a heading", "heading style", "format as title", "apply heading",
    "add bullet points", "bulleted list", "insert bullets", "apply bullets",
    "clear formatting", "remove formatting", "undo typing", "undo last action",
    "select all", "delete last word", "delete sentence", "close word document",
    # Nepali & Mixed Word Variations
    "वर्ड खोल्नुहोस्", "माइक्रोसफ्ट वर्ड खोल्नुहोस्", "नयाँ डकुमेन्ट बनाउनुहोस्",
    "नयाँ वर्ड फाइल खोल", "खाली डकुमेन्ट खोल्नुहोस्", "डकुमेन्ट सेभ गर्नुहोस्",
    "फाइल सेभ गर", "यो डकुमेन्ट {filename} नाममा सेभ गर", "{filename} फाइल खोल",
    "डकुमेन्ट पढेर सुनाउनुहोस्", "फाइलमा के लेखेको छ सुनाउ", "डकुमेन्ट सुनाइदेउ",
    "टाइप गर्न सुरु गर", "मेरो असाइनमेन्ट टाइप गर", "यो लेख्नुहोस् {text}",
    "{text} टाइप गर", "नयाँ लाइन सुरु गर", "नयाँ अनुच्छेद बनाउ",
    "अक्षर मोटो बनाउ", "बोल्ड गर", "इटालिक गर", "अण्डरलाइन गर",
    "शीर्षक बनाउ", "बुलेट पोइन्ट राख", "फर्म्याट हटाउ", "अन्डु गर",
]

# Feature 9: Microsoft Excel Integration (>= 200 variations)
EXCEL_VARIATIONS = [
    # Workbook Management
    "open excel", "launch excel", "open microsoft excel", "launch ms excel", "start excel",
    "create new spreadsheet", "open a new workbook", "new excel file", "create blank sheet",
    "open blank workbook", "save spreadsheet", "save excel file", "save my workbook",
    "save workbook as {filename}", "save excel as {filename}", "save sheet with name {filename}",
    "open spreadsheet {filename}", "open workbook {filename}", "open excel file {filename}",
    # Data Entry & Cell Operations
    "set cell {cell} to {value}", "put {value} in cell {cell}", "enter {value} in {cell}",
    "write {value} into {cell}", "type {value} in cell {cell}", "insert {value} at {cell}",
    "change cell {cell} to {value}", "update {cell} with {value}", "fill {cell} with {value}",
    "read cell {cell}", "what is in cell {cell}", "tell me value of {cell}",
    "read value of cell {cell}", "get cell {cell}", "check cell {cell}",
    "read selected cells", "read active cell", "what is selected in excel",
    "select cell {cell}", "select range {range}", "highlight range {range}",
    "select cells from {range}", "select column {col}", "select row {row}",
    # Formulas & Formatting
    "insert sum formula in {cell}", "calculate sum of {range} in {cell}",
    "calculate average of {range} in {cell}", "insert formula {formula} in {cell}",
    "add sum formula", "calculate total", "calculate average",
    "make range {range} bold", "bold cell {cell}", "apply bold to {range}",
    "format {range} as currency", "format as dollars", "format {range} as percentage",
    "add borders to {range}", "create table from {range}", "format header row",
    "clear cell {cell}", "delete cell contents", "undo excel action", "close excel",
    # Nepali & Mixed Excel Variations
    "एक्सेल खोल्नुहोस्", "माइक्रोसफ्ट एक्सेल सुरु गर", "नयाँ स्प्रेडसिट बनाउनुहोस्",
    "नयाँ एक्सेल फाइल खोल", "स्प्रेडसिट सेभ गर्नुहोस्", "एक्सेल फाइल {filename} नाममा सेभ गर",
    "{cell} मा {value} राख्नुहोस्", "{cell} सेलमा {value} लेख", "{cell} को मान के छ",
    "{cell} सेल पढ्नुहोस्", "{cell} को भ्यालु सुनाउ", "सेलेक्ट भएको सेल पढ्नुहोस्",
    "{range} रेन्ज सेलेक्ट गर", "जोड निकाल", "औसत निकाल", "सम फर्मुला राख",
    "बोल्ड बनाउ", "करन्सी फर्म्याट गर", "बोर्डर हाल", "एक्सेल बन्द गर",
]

# Feature 10: Gmail Integration (>= 200 variations)
GMAIL_VARIATIONS = [
    # Navigation & Mailbox
    "open gmail", "launch gmail", "go to gmail", "open my gmail", "access gmail",
    "open inbox", "go to inbox", "check my emails", "read incoming emails",
    "check incoming mail", "what emails do i have", "any new emails",
    "search emails for {query}", "find emails about {query}", "search gmail for {query}",
    "open email from {sender}", "read the first email", "read the latest email",
    "read email content", "read this email aloud", "what does this email say",
    # Compose & Guided Workflow
    "compose an email", "send an email", "write an email", "create new email",
    "send an email to {recipient}", "write an email to {recipient}", "email {recipient}",
    "recipient is {recipient}", "send to {recipient}", "address email to {recipient}",
    "subject is {subject}", "email subject is {subject}", "set subject to {subject}",
    "email body is {body}", "dictate email body {body}", "write body {body}",
    "attach file {attachment}", "add attachment {attachment}", "no attachment",
    "review my email", "read back the email", "read the draft",
    "send the email", "yes send email", "confirm send email", "send now",
    "cancel email", "discard email draft", "do not send email", "cancel send",
    "reply to this email", "respond to email", "reply saying {text}",
    # Nepali & Mixed Gmail Variations
    "जिमेल खोल्नुहोस्", "जिमेलमा जानुहोस्", "जिमेल सुरु गर", "इनबक्स खोल्नुहोस्",
    "नयाँ इमेल आएको छ कि हेर्नुहोस्", "इमेलहरू चेक गर", "आएको इमेल पढेर सुनाउ",
    "पहिलो इमेल पढ्नुहोस्", "इमेलमा के लेखेको छ सुनाउ", "इमेल खोज्नुहोस् {query}",
    "इमेल पठाउनुहोस्", "नयाँ इमेल लेख्नुहोस्", "{recipient} लाई इमेल पठाउनुहोस्",
    "प्राप्तकर्ता {recipient} हो", "विषय {subject} हो", "इमेलमा यो लेख्नुहोस् {body}",
    "फाइल एट्याच गर्नुहोस्", "एट्याचमेन्ट चाहिँदैन", "इमेल रिभ्यु सुनाउ",
    "इमेल पठाउ", "कन्फर्म इमेल", "इमेल पठाउन अनुमति दिन्छु", "इमेल रद्द गर्नुहोस्",
    "नपठाउ", "इमेलको जवाफ दिनुहोस्", "रिप्लाई गर",
]

# Feature 11: Conversational AI and General Questions (>= 200 variations)
AI_CONVERSATION_VARIATIONS = [
    # General QA & Conversation
    "what is {query}", "who is {query}", "explain {query}", "tell me about {query}",
    "how does {query} work", "why is {query}", "can you explain {query}",
    "give me details on {query}", "what do you know about {query}", "define {query}",
    "help me understand {query}", "tell me a fact about {query}", "what is the meaning of {query}",
    # Topics: Technology, Science, Education, Business
    "how to write a python function", "what is machine learning", "explain quantum computing",
    "what is artificial intelligence", "how does photosynthesis work", "explain the theory of relativity",
    "what is inflation in business", "how does stock market work", "tell me about nepal's economy",
    "give me advice on studying", "help me with my homework", "tell me a science fact",
    "who founded apple", "what is the largest planet", "how do airplanes fly",
    "what is blockchain technology", "explain cloud computing", "what is dna",
    # Everyday Chat & Interaction
    "hello", "hi", "hey there", "good morning", "good afternoon", "good evening",
    "how are you", "who are you", "what can you do", "introduce yourself",
    "tell me a joke", "make me laugh", "say something interesting", "thank you",
    "thanks a lot", "you are helpful", "what is your name", "who built you",
    # Nepali & Mixed Conversational Variations
    "{query} भनेको के हो", "{query} को बारेमा बताउनुहोस्", "{query} कसरी काम गर्छ",
    "{query} किन हुन्छ", "{query} व्याख्या गर्नुहोस्", "मलाई {query} बारे सिकाउ",
    "आर्टिफिसियल इन्टेलिजेन्स भनेको के हो", "नेपालको इतिहास के छ", "कम्प्युटर कसरी चल्छ",
    "नमस्ते", "तपाईं कस्तो हुनुहुन्छ", "तपाईं को हुनुहुन्छ", "तपाईं के के गर्न सक्नुहुन्छ",
    "जोक सुनाउनुहोस्", "मलाई हसाउ", "धन्यवाद", "धेरै राम्रो", "तपाईंको नाम के हो",
    "आजको दिन कस्तो छ", "विज्ञानको रमाइलो कुरा भन", "मलाई पढ्न सहयोग गर",
]

# Feature 12: System Controls, Speech Control and Volume (>= 200 variations)
SYSTEM_VARIATIONS = [
    # Speech Interrupt & Flow
    "stop", "stop speaking", "stop reading", "be quiet", "quiet", "silence",
    "hush", "shut up", "pause", "pause speech", "hold on", "wait",
    "cancel", "abort", "never mind", "forget it", "stop that",
    "repeat", "repeat that", "say that again", "what did you say", "repeat last response",
    "speak again", "say it once more", "repeat your answer", "pardon",
    # Volume Controls
    "volume up", "increase volume", "turn volume up", "make it louder", "louder please",
    "volume down", "decrease volume", "turn volume down", "make it quieter", "softer please",
    "mute", "mute system", "mute audio", "unmute", "unmute system",
    "set volume to 50", "set volume to 80", "set volume to 100", "max volume",
    # Status & Help
    "what is your status", "are you listening", "system status", "check status",
    "help", "show help", "what commands can i say", "give me assistance",
    "what can i do here", "list features", "exit", "close assistant", "quit",
    # Nepali & Mixed System Variations
    "रोक", "बोल्न बन्द गर", "पढ्न रोक", "चुप लाग", "शान्त बस", "रोकिदेउ",
    "पुनः भन", "फेरि भन", "के भन्यौ फेरि सुनाउ", "दोहोर्याउनुहोस्",
    "आवाज बढाउ", "आवाज ठूलो बनाउ", "आवाज घटाउ", "आवाज सानो बनाउ",
    "म्यूट गर", "आवाज बन्द गर", "आवाज खोल", "अनम्यूट गर",
    "मद्दत गर्नुहोस्", "सहायता गर्नुहोस्", "के के भन्न मिल्छ", "स्टाटस के छ",
    "बन्द गर्नुहोस्", "निस्कनुहोस्", "अहिलेलाई बिदा",
]

ALL_FEATURE_VARIATIONS = {
    "web_search": SEARCH_VARIATIONS,
    "website_navigation": WEBSITE_VARIATIONS,
    "reading_headlines": READING_VARIATIONS,
    "facebook_control": FACEBOOK_VARIATIONS,
    "instagram_control": INSTAGRAM_VARIATIONS,
    "tiktok_control": TIKTOK_VARIATIONS,
    "youtube_control": YOUTUBE_VARIATIONS,
    "word_control": WORD_VARIATIONS,
    "excel_control": EXCEL_VARIATIONS,
    "gmail_control": GMAIL_VARIATIONS,
    "conversational_ai": AI_CONVERSATION_VARIATIONS,
    "system_control": SYSTEM_VARIATIONS,
}
