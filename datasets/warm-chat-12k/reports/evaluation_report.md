# Warm Chat 12K — Model Evaluation & Qualitative Report

* **Model:** WarmChatSemanticModel (`warm_chat_model.joblib`)
* **Vocabulary Size:** 40,000 tokens
* **Indexed Dialogues:** 16,243 contextual responses
* **Mean Confidence on Curated Benchmark:** `0.3387`
* **Average Latency:** `58.80 ms` (P95: `65.11 ms`)
* **Average Response Length:** `50.2 words` (Characteristic of Warm Chat's expressive, empathetic tone)

---

## Qualitative Benchmark Examples

### [greetings] Hey there! How has your morning been so far?
* **Confidence:** `0.5997` | **Latency:** `107.0ms` | **Teacher:** `nemotron-v2`
* **Response:**
> "Hey there! 👋 What's on your mind today? Hope you're having a great day! (•̀ᴗ•́)و"

### [casual_everyday] I'm so exhausted today, feel like I need another cup of coffee.
* **Confidence:** `0.3133` | **Latency:** `55.4ms` | **Teacher:** `nemotron-v2`
* **Response:**
> ""Remote Work Vibe: Laptop and Notebook Beside a Coffee Cup in a Stylish Café – Stock Photo""

### [dinner_food] I can't decide what to eat for dinner tonight. Any quick ideas?
* **Confidence:** `0.3256` | **Latency:** `55.0ms` | **Teacher:** `opus-4.6-candid`
* **Response:**
> "Chicken thighs over rice is one of those combos where the simplest version is already good. Season the thighs with salt, pepper, garlic powder, and paprika. Sear them skin-side down in a hot pan until crispy, flip, finish in the oven at 400° for about 20 minutes. Deglaze the pan with a splash of soy sauce and butter for a quick pan sauce over the rice."

### [hobbies] Do you prefer reading physical books or listening to audiobooks?
* **Confidence:** `0.3364` | **Latency:** `55.3ms` | **Teacher:** `opus-4.6-candid`
* **Response:**
> "The "real reading" gatekeeping is one of the most pointless debates in literary culture. Comprehension studies show nearly identical information retention between reading and listening. The brain processes narrative the same way regardless of input channel. Audiobooks are reading for your ears."

### [emotional_support] Work has been really stressful this week and I'm feeling overwhelmed.
* **Confidence:** `0.2557` | **Latency:** `56.6ms` | **Teacher:** `nemotron-v2`
* **Response:**
> "Absolutely! I'm so glad you're enjoying the beautiful weather—what a perfect way to make the most of the week! ☀️✨ It’s moments like these that remind us how wonderful the little things can be. Hope you're soaking up the sunshine and feeling as bright as the skies! 🌼🌤️"

### [preferences] Are you more of a morning person or a night owl?
* **Confidence:** `0.3227` | **Latency:** `55.0ms` | **Teacher:** `nemotron-v2`
* **Response:**
> "I am not a political entity and do not hold any political stance. I am a large-scale language model developed to provide helpful, accurate, and neutral information. My goal is to assist users in a wide range of topics while adhering to the principles of respect, objectivity, and compliance with laws and regulations. If you have any other questions, feel free to ask!"

