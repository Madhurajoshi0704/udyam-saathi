"""Every sentence of the loan interview practice, written by people in three languages.

The officer's questions, the feedback and the closing advice are all here, so nothing about
loans or money is worded by the model. Marathi and Hindi are drafts for a native read.
{slots} are filled in code with her own figures (see interview.py).

"One sale" is used instead of "one piece", so the same words fit a facial, a blouse or a box
of laddoos.
"""

# The interview in order. Each question lists the points a good answer covers.
QUESTIONS: list[tuple[str, list[str]]] = [
    ("business", ["what", "who"]),
    ("loan", ["amount", "use"]),
    ("demand", ["count", "proof"]),
    ("profit", ["cost", "keep"]),
    ("own", ["own_money"]),
    ("repay", ["plan"]),
]
POINTS = dict(QUESTIONS)

ASK = {
    "business": {
        "en": "Please tell me about your business. What do you make or do, and who buys from you?",
        "mr": "तुमच्या व्यवसायाबद्दल सांगा. तुम्ही काय बनवता किंवा काय काम करता, आणि तुमचे ग्राहक कोण आहेत?",
        "hi": "अपने व्यवसाय के बारे में बताइए. आप क्या बनाती हैं या क्या काम करती हैं, और आपके ग्राहक कौन हैं?",
    },
    "loan": {
        "en": "How much money do you need, and what will you use it for?",
        "mr": "तुम्हाला किती पैसे हवे आहेत, आणि ते कशासाठी वापरणार?",
        "hi": "आपको कितने पैसे चाहिए, और किस काम में लगाएँगी?",
    },
    "demand": {
        "en": "How many orders or customers do you get in a month, and what can you show me as proof?",
        "mr": "महिन्याला तुम्हाला किती ऑर्डर किंवा ग्राहक मिळतात, आणि त्याचा पुरावा म्हणून काय दाखवू शकता?",
        "hi": "महीने में आपको कितने ऑर्डर या ग्राहक मिलते हैं, और सबूत के तौर पर क्या दिखा सकती हैं?",
    },
    "profit": {
        "en": "For one sale, what does it cost you, and how much do you keep?",
        "mr": "एका विक्रीमागे तुमचा खर्च किती होतो, आणि तुमच्याकडे किती राहतात?",
        "hi": "एक बिक्री पर आपका ख़र्च कितना होता है, और आपके पास कितना बचता है?",
    },
    "own": {
        "en": "How much of your own money are you putting into this business?",
        "mr": "या व्यवसायात तुम्ही स्वतःचे किती पैसे घालत आहात?",
        "hi": "इस व्यवसाय में आप अपने कितने पैसे लगा रही हैं?",
    },
    "repay": {
        "en": "If sales are low one month, how will you still pay the instalment?",
        "mr": "एखाद्या महिन्यात विक्री कमी झाली, तर हप्ता कसा भराल?",
        "hi": "अगर किसी महीने बिक्री कम हुई, तो किस्त कैसे भरेंगी?",
    },
}

# What the officer asks when a point is missing and the model has no usable question.
PROBE = {
    "what": {"en": "What exactly do you make or do?", "mr": "तुम्ही नेमके काय बनवता किंवा करता?", "hi": "आप ठीक-ठीक क्या बनाती या करती हैं?"},
    "who": {"en": "And who buys it from you?", "mr": "आणि ते तुमच्याकडून कोण घेते?", "hi": "और आपसे यह कौन ख़रीदता है?"},
    "amount": {"en": "How much money is that, in rupees?", "mr": "म्हणजे नेमके किती रुपये?", "hi": "यानी ठीक कितने रुपये?"},
    "use": {"en": "And what exactly will you buy with it?", "mr": "आणि त्या पैशांतून नेमके काय घेणार?", "hi": "और उन पैसों से ठीक-ठीक क्या ख़रीदेंगी?"},
    "count": {"en": "About how many is that in one month?", "mr": "एका महिन्यात साधारण किती?", "hi": "एक महीने में लगभग कितने?"},
    "proof": {"en": "What can you show me, so I can see those orders?", "mr": "त्या ऑर्डर मला दिसतील असे तुम्ही काय दाखवू शकता?", "hi": "वे ऑर्डर मुझे दिखें, इसके लिए आप क्या दिखा सकती हैं?"},
    "cost": {"en": "What do you spend to make one sale?", "mr": "एका विक्रीसाठी तुम्ही किती खर्च करता?", "hi": "एक बिक्री के लिए आप कितना ख़र्च करती हैं?"},
    "keep": {"en": "And after costs, how much is left with you?", "mr": "आणि खर्च वजा करून तुमच्याकडे किती उरतात?", "hi": "और ख़र्च घटाकर आपके पास कितना बचता है?"},
    "own_money": {"en": "What amount can you put in yourself?", "mr": "तुम्ही स्वतः किती रक्कम घालू शकता?", "hi": "आप ख़ुद कितनी रक़म लगा सकती हैं?"},
    "plan": {"en": "What is your plan for a slow month?", "mr": "विक्री कमी असलेल्या महिन्यासाठी तुमची काय योजना आहे?", "hi": "कम बिक्री वाले महीने के लिए आपकी क्या योजना है?"},
}

GOOD = {
    "what": {"en": "You said clearly what you do.", "mr": "तुम्ही काय काम करता ते स्पष्ट सांगितले.", "hi": "आपने साफ़ बताया कि आप क्या काम करती हैं."},
    "who": {"en": "You said who your customers are.", "mr": "तुमचे ग्राहक कोण आहेत ते सांगितले.", "hi": "आपने बताया कि आपके ग्राहक कौन हैं."},
    "amount": {"en": "You gave a clear amount.", "mr": "तुम्ही नेमकी रक्कम सांगितली.", "hi": "आपने साफ़ रक़म बताई."},
    "use": {"en": "You said what the money is for.", "mr": "पैसे कशासाठी हवेत ते सांगितले.", "hi": "आपने बताया कि पैसे किस काम के लिए हैं."},
    "count": {"en": "You gave a number, not just \"many\".", "mr": "\"खूप\" असे न म्हणता तुम्ही आकडा सांगितला.", "hi": "\"बहुत\" कहने के बजाय आपने संख्या बताई."},
    "proof": {"en": "You said what you can show.", "mr": "तुम्ही काय दाखवू शकता ते सांगितले.", "hi": "आपने बताया कि आप क्या दिखा सकती हैं."},
    "cost": {"en": "You know what one sale costs you.", "mr": "एका विक्रीचा खर्च तुम्ही सांगितला.", "hi": "आपने एक बिक्री का ख़र्च बताया."},
    "keep": {"en": "You know what you keep from one sale.", "mr": "एका विक्रीमागे काय उरते ते सांगितले.", "hi": "आपने बताया कि एक बिक्री पर क्या बचता है."},
    "own_money": {"en": "You were clear about your own money.", "mr": "स्वतःच्या पैशांबद्दल तुम्ही स्पष्ट सांगितले.", "hi": "अपने पैसों के बारे में आपने साफ़ बताया."},
    "plan": {"en": "You have a plan for a slow month.", "mr": "विक्री कमी असलेल्या महिन्यासाठी तुमच्याकडे योजना आहे.", "hi": "कम बिक्री वाले महीने के लिए आपके पास योजना है."},
}

# "Next time" when a point is still missing after the follow-up.
MISSING = {
    "what": {"en": "Start with one plain sentence: what you make or do, and since when.", "mr": "एका साध्या वाक्याने सुरुवात करा: तुम्ही काय करता आणि कधीपासून.", "hi": "एक सीधे वाक्य से शुरू करें: आप क्या करती हैं और कब से."},
    "who": {"en": "Also say who buys from you, for example neighbours, an office or a shop.", "mr": "तुमच्याकडून कोण घेते तेही सांगा, उदा. शेजारी, एखादे ऑफिस किंवा दुकान.", "hi": "यह भी बताएँ कि आपसे कौन ख़रीदता है, जैसे पड़ोसी, कोई दफ़्तर या दुकान."},
    "amount": {"en": "Say one exact amount in rupees.", "mr": "रुपयांत एक नेमकी रक्कम सांगा.", "hi": "रुपयों में एक पक्की रक़म बताएँ."},
    "use": {"en": "Name each thing you will buy and its price.", "mr": "काय काय घेणार ते आणि प्रत्येकाची किंमत सांगा.", "hi": "क्या-क्या ख़रीदेंगी और हर चीज़ की क़ीमत बताएँ."},
    "count": {"en": "Give a number for one month, even if it is small.", "mr": "एका महिन्याचा आकडा सांगा, तो लहान असला तरी चालेल.", "hi": "एक महीने की संख्या बताएँ, छोटी हो तब भी."},
    "proof": {"en": "Say what you can show: an order list, messages or a notebook of sales.", "mr": "काय दाखवू शकता ते सांगा: ऑर्डरची यादी, मेसेज किंवा विक्रीची वही.", "hi": "बताएँ कि क्या दिखा सकती हैं: ऑर्डर की सूची, मैसेज या बिक्री की कॉपी."},
    "own_money": {"en": "Say what you put in yourself. If it is nothing yet, say that honestly.", "mr": "तुम्ही स्वतः किती घालता ते सांगा. अजून काहीच नसेल, तर तसे प्रामाणिकपणे सांगा.", "hi": "बताएँ कि आप ख़ुद कितना लगा रही हैं. अभी कुछ नहीं है, तो यह भी ईमानदारी से कहें."},
    "plan": {"en": "Think of one plan for a slow month, for example money kept aside in good months.", "mr": "विक्री कमी असेल त्या महिन्यासाठी एक योजना ठरवा, उदा. चांगल्या महिन्यात बाजूला ठेवलेले पैसे.", "hi": "कम बिक्री वाले महीने के लिए एक योजना सोचें, जैसे अच्छे महीनों में अलग रखे पैसे."},
}

# "Next time" built from her own figures. Each names the screen the figure comes from.
FACT_TIP = {
    "ask_more_than_gap": {
        "en": "You asked for {amount}. Your Numbers page says you need {cash} to start, and you can put in {own}, so the gap is {gap}. Be ready to explain the rest. If it is for something new, add it to Numbers first.",
        "mr": "तुम्ही {amount} मागितले. तुमच्या हिशोबानुसार सुरुवातीला {cash} लागतात आणि तुम्ही {own} घालू शकता, म्हणजे {gap} कमी पडतात. बाकीचे कशासाठी ते सांगायची तयारी ठेवा. नवीन काही घ्यायचे असेल, तर ते आधी हिशोबात जोडा.",
        "hi": "आपने {amount} माँगे. आपके हिसाब से शुरू में {cash} लगते हैं और आप {own} लगा सकती हैं, यानी {gap} कम पड़ते हैं. बाक़ी किसलिए हैं, यह समझाने की तैयारी रखें. कुछ नया ख़रीदना हो, तो पहले उसे हिसाब में जोड़ें.",
    },
    "ask_less_than_gap": {
        "en": "You asked for {amount}, but your Numbers page shows a gap of {gap}. Be ready to say where the rest will come from.",
        "mr": "तुम्ही {amount} मागितले, पण तुमच्या हिशोबात {gap} कमी पडतात. बाकीचे कुठून येतील ते सांगायची तयारी ठेवा.",
        "hi": "आपने {amount} माँगे, पर आपके हिसाब में {gap} कम पड़ते हैं. बाक़ी कहाँ से आएँगे, यह बताने की तैयारी रखें.",
    },
    "no_gap": {
        "en": "Your Numbers page says you need {cash} to start, and you can put in {own} yourself. For this plan you may not need a loan yet. If the money is for something new, add it to Numbers first.",
        "mr": "तुमच्या हिशोबानुसार सुरुवातीला {cash} लागतात आणि तुम्ही स्वतः {own} घालू शकता. या योजनेसाठी कदाचित अजून कर्जाची गरज नाही. नवीन काही घ्यायचे असेल, तर ते आधी हिशोबात जोडा.",
        "hi": "आपके हिसाब से शुरू में {cash} लगते हैं और आप ख़ुद {own} लगा सकती हैं. इस योजना के लिए शायद अभी लोन की ज़रूरत नहीं. कुछ नया ख़रीदना हो, तो पहले उसे हिसाब में जोड़ें.",
    },
    "cash_only": {
        "en": "Your Numbers page says you need {cash} to start. Use that to explain your amount.",
        "mr": "तुमच्या हिशोबानुसार सुरुवातीला {cash} लागतात. तुमची रक्कम समजावताना हा आकडा सांगा.",
        "hi": "आपके हिसाब से शुरू में {cash} लगते हैं. अपनी रक़म समझाते समय यह संख्या बताएँ.",
    },
    "no_costing_loan": {
        "en": "Work out your costs in Numbers first. Then you can show where your amount comes from.",
        "mr": "आधी हिशोब पानावर तुमचा खर्च काढा. मग तुमची रक्कम कशी आली ते दाखवता येईल.",
        "hi": "पहले हिसाब पेज पर अपना ख़र्च निकालें. फिर आप दिखा सकेंगी कि रक़म कैसे आई.",
    },
    "show_orders": {
        "en": "Also show your confirmed orders in the app: {orders}, worth {sales}. Open Orders and hand over the phone.",
        "mr": "ॲपमधील तुमच्या नक्की झालेल्या ऑर्डरही दाखवा: {orders}, एकूण {sales}. ऑर्डर पान उघडून फोन दाखवा.",
        "hi": "ऐप में अपने पक्के ऑर्डर भी दिखाएँ: {orders}, कुल {sales}. ऑर्डर पेज खोलकर फ़ोन दिखाएँ.",
    },
    "confirm_orders": {
        "en": "New orders still to confirm in the app: {waiting}. Call the customers and confirm, so you can show these too.",
        "mr": "ॲपमध्ये नक्की करायच्या नवीन ऑर्डर: {waiting}. ग्राहकांना फोन करून नक्की करा, म्हणजे त्याही दाखवता येतील.",
        "hi": "ऐप में पक्के करने बाक़ी नए ऑर्डर: {waiting}. ग्राहकों को फ़ोन करके पक्का करें, ताकि ये भी दिखा सकें.",
    },
    "no_orders": {
        "en": "There are no confirmed orders in the app yet. A few real orders would make this answer much stronger.",
        "mr": "ॲपमध्ये अजून नक्की झालेली ऑर्डर नाही. थोड्या खऱ्या ऑर्डर असतील, तर हे उत्तर खूप मजबूत होईल.",
        "hi": "ऐप में अभी कोई पक्का ऑर्डर नहीं है. थोड़े असली ऑर्डर हों, तो यह जवाब बहुत मज़बूत होगा.",
    },
    "say_profit": {
        "en": "Your Numbers page says one sale costs you {cost} and you keep {keep}. Say these two numbers. If you said something else, check which is right.",
        "mr": "तुमच्या हिशोबानुसार एका विक्रीमागे {cost} खर्च होतो आणि तुमच्याकडे {keep} राहतात. हे दोन आकडे सांगा. तुम्ही वेगळे सांगितले असेल, तर बरोबर कोणते ते तपासा.",
        "hi": "आपके हिसाब से एक बिक्री पर {cost} ख़र्च होते हैं और आपके पास {keep} बचते हैं. ये दो संख्याएँ बताएँ. आपने कुछ और कहा हो, तो जाँचें कि सही कौन सी है.",
    },
    "loss": {
        "en": "Your Numbers page shows a loss: one sale costs {cost}, but you charge {price}. Fix the price or the cost first. A loan cannot repair a loss.",
        "mr": "तुमच्या हिशोबात तोटा दिसतो: एका विक्रीचा खर्च {cost} आहे, पण तुम्ही {price} घेता. आधी किंमत किंवा खर्च सुधारा. कर्जाने तोटा भरून निघत नाही.",
        "hi": "आपके हिसाब में घाटा दिखता है: एक बिक्री का ख़र्च {cost} है, पर आप {price} लेती हैं. पहले क़ीमत या ख़र्च सुधारें. लोन से घाटा ठीक नहीं होता.",
    },
    "no_costing_profit": {
        "en": "Work out your cost and profit in Numbers. Then you can answer this with two exact figures.",
        "mr": "हिशोब पानावर तुमचा खर्च आणि नफा काढा. मग या प्रश्नाला दोन नेमके आकडे सांगता येतील.",
        "hi": "हिसाब पेज पर अपना ख़र्च और मुनाफ़ा निकालें. फिर इस सवाल पर दो पक्की संख्याएँ बता सकेंगी.",
    },
    "say_own": {
        "en": "You told the app you can put in {own}. Say the same amount at the bank, or update your profile if it has changed.",
        "mr": "तुम्ही ॲपमध्ये {own} घालू शकता असे सांगितले आहे. बँकेतही तीच रक्कम सांगा, किंवा ती बदलली असेल तर तुमच्या माहितीत बदला.",
        "hi": "आपने ऐप में बताया है कि आप {own} लगा सकती हैं. बैंक में भी यही रक़म बताएँ, या बदल गई हो तो अपनी जानकारी में बदलें.",
    },
    "slow_month": {
        "en": "Your plan is {volume} sales a month. With 30% fewer, your Numbers page shows {slow} left in that month. Ask the bank for the exact monthly instalment, and check that it is well below this.",
        "mr": "तुमची योजना महिन्याला {volume} विक्रीची आहे. विक्री 30% कमी झाली, तर हिशोबानुसार त्या महिन्यात {slow} उरतात. बँकेला महिन्याचा नेमका हप्ता विचारा, आणि तो यापेक्षा बराच कमी आहे का ते पाहा.",
        "hi": "आपकी योजना महीने में {volume} बिक्री की है. बिक्री 30% कम हुई, तो हिसाब से उस महीने {slow} बचते हैं. बैंक से महीने की ठीक किस्त पूछें, और देखें कि वह इससे काफ़ी कम है या नहीं.",
    },
    "slow_month_loss": {
        "en": "With 30% fewer sales, your Numbers page shows nothing left in that month. An instalment would have to come from somewhere else, so think carefully before you borrow.",
        "mr": "विक्री 30% कमी झाली, तर हिशोबानुसार त्या महिन्यात काहीच उरत नाही. हप्ता दुसरीकडून भरावा लागेल, म्हणून कर्ज घेण्याआधी नीट विचार करा.",
        "hi": "बिक्री 30% कम हुई, तो हिसाब से उस महीने कुछ नहीं बचता. किस्त कहीं और से भरनी पड़ेगी, इसलिए उधार लेने से पहले अच्छी तरह सोचें.",
    },
    "asked_officer": {
        "en": "This practice cannot answer questions for the bank. Keep that question and ask the real officer.",
        "mr": "हा सराव बँकेच्या वतीने उत्तर देऊ शकत नाही. तो प्रश्न लक्षात ठेवा आणि खऱ्या अधिकाऱ्यांना विचारा.",
        "hi": "यह अभ्यास बैंक की ओर से जवाब नहीं दे सकता. वह सवाल याद रखें और असली अधिकारी से पूछें.",
    },
}

ORDERS = {
    "en": "{n} orders ({pieces} items)", "mr": "{n} ऑर्डर ({pieces} नग)", "hi": "{n} ऑर्डर ({pieces} पीस)",
}
ORDER_ONE = {
    "en": "1 order ({pieces} items)", "mr": "1 ऑर्डर ({pieces} नग)", "hi": "1 ऑर्डर ({pieces} पीस)",
}

# ---------------- closing page ----------------
VERDICT = {
    "loss": {
        "en": "Right now each sale loses money, so this is not the time for a loan. Correct your price or costs in Numbers first.",
        "mr": "सध्या प्रत्येक विक्रीत तोटा होतो, म्हणून ही कर्जाची वेळ नाही. आधी हिशोबात किंमत किंवा खर्च सुधारा.",
        "hi": "अभी हर बिक्री में घाटा है, इसलिए यह लोन का समय नहीं है. पहले हिसाब में क़ीमत या ख़र्च सुधारें.",
    },
    "said_no": {
        "en": "You said you do not want a loan now. That is a good answer too. You can grow from your orders and come back to this later.",
        "mr": "तुम्हाला आत्ता कर्ज नको, असे तुम्ही सांगितले. हेही चांगले उत्तर आहे. ऑर्डरमधून व्यवसाय वाढवा, आणि गरज वाटली तर नंतर पुन्हा सराव करा.",
        "hi": "आपने कहा कि अभी लोन नहीं चाहिए. यह भी अच्छा जवाब है. ऑर्डर से व्यवसाय बढ़ाएँ, और ज़रूरत लगे तो बाद में फिर अभ्यास करें.",
    },
    "not_needed": {
        "en": "You may not need a loan yet. You need {cash} to start, and you said you can put in {own} yourself.",
        "mr": "तुम्हाला कदाचित अजून कर्जाची गरज नाही. सुरुवातीला {cash} लागतात, आणि तुम्ही स्वतः {own} घालू शकता असे सांगितले आहे.",
        "hi": "शायद आपको अभी लोन की ज़रूरत नहीं है. शुरू में {cash} लगते हैं, और आपने कहा है कि आप ख़ुद {own} लगा सकती हैं.",
    },
    "gap": {
        "en": "You need {cash} to start and can put in {own}, so {gap} is missing. You could borrow it, or start smaller and let orders pay for it.",
        "mr": "सुरुवातीला {cash} लागतात आणि तुम्ही {own} घालू शकता, म्हणजे {gap} कमी पडतात. ते कर्जाने घेता येतील, किंवा लहान सुरुवात करून ऑर्डरमधून जमवता येतील.",
        "hi": "शुरू में {cash} लगते हैं और आप {own} लगा सकती हैं, यानी {gap} कम पड़ते हैं. यह उधार ले सकती हैं, या छोटी शुरुआत करके ऑर्डर से जुटा सकती हैं.",
    },
    "unknown": {
        "en": "We cannot tell yet whether you need a loan at all. Fill in your costs in Numbers, and your own money in your profile, to find out.",
        "mr": "तुम्हाला कर्जाची गरज आहे का, हे अजून सांगता येत नाही. ते कळण्यासाठी हिशोबात खर्च भरा आणि तुमच्या माहितीत स्वतःचे पैसे भरा.",
        "hi": "आपको लोन की ज़रूरत है या नहीं, यह अभी नहीं बता सकते. जानने के लिए हिसाब में ख़र्च और अपनी जानकारी में अपने पैसे भरें.",
    },
}
GOAL_NOTE = {
    "en": "About {n} more sales would pay for your goal ({goal}) without a loan.",
    "mr": "साधारण {n} आणखी विक्री झाल्यास तुमचे ध्येय ({goal}) कर्जाशिवाय पूर्ण होईल.",
    "hi": "लगभग {n} और बिक्री से आपका लक्ष्य ({goal}) बिना लोन के पूरा हो सकता है.",
}

STRONGER = {
    "fix_loss": {"en": "Raise your price or lower your costs until each sale earns something.", "mr": "प्रत्येक विक्रीत काही उरेल असे होईपर्यंत किंमत वाढवा किंवा खर्च कमी करा.", "hi": "क़ीमत बढ़ाएँ या ख़र्च घटाएँ, जब तक हर बिक्री में कुछ न बचे."},
    "costing": {"en": "Work out your cost, price and profit.", "mr": "तुमचा खर्च, किंमत आणि नफा काढा.", "hi": "अपना ख़र्च, क़ीमत और मुनाफ़ा निकालें."},
    "confirm": {"en": "Call and confirm your new orders ({waiting}), so you can show them.", "mr": "नवीन ऑर्डर ({waiting}) फोन करून नक्की करा, म्हणजे त्या दाखवता येतील.", "hi": "नए ऑर्डर ({waiting}) फ़ोन करके पक्के करें, ताकि उन्हें दिखा सकें."},
    "orders": {"en": "Collect a few real orders with your pre-order page.", "mr": "आगाऊ ऑर्डरच्या पानावरून थोड्या खऱ्या ऑर्डर मिळवा.", "hi": "अपने प्री-ऑर्डर पेज से थोड़े असली ऑर्डर जुटाएँ."},
    "own": {"en": "Decide how much of your own money you can put in, and write it in your profile.", "mr": "स्वतःचे किती पैसे घालू शकता ते ठरवा आणि तुमच्या माहितीत लिहा.", "hi": "तय करें कि अपने कितने पैसे लगा सकती हैं, और अपनी जानकारी में लिखें."},
    "expenses": {"en": "Write down what you spend, so you can show your records.", "mr": "झालेला खर्च लिहून ठेवा, म्हणजे तुमची नोंद दाखवता येईल.", "hi": "जो ख़र्च हो वह लिखती रहें, ताकि अपना रिकॉर्ड दिखा सकें."},
}
