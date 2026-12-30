// Screen text for the loan interview practice. The officer's lines and the feedback come
// from the API (services/interview_text.py). Marathi and Hindi need a native read.
import type { Lang } from './api'
import { useSession } from './session'

const en = {
  title: 'Loan interview practice',
  sub: 'Practise talking to a bank officer',
  badge: 'Practice only, not a real bank',
  intro: 'I will play a bank officer and ask you {n} questions. Answer by voice or by typing. After each answer you will see what was good and what to say next time.',
  promise: 'This cannot tell you whether a bank will give you a loan. You may even find that you do not need one yet. We do not save your answers.',
  uses: { both: 'I will use your costs from Numbers and your {n} confirmed orders in the feedback.', costs: 'I will use your costs from Numbers in the feedback. You have no confirmed orders yet, and that is fine for practice.',
    orders: 'I will use your {n} confirmed orders in the feedback. If you fill in Numbers first, I can help with your cost and profit too.', none: 'You have no costs or orders in the app yet. You can still practise, and I will tell you what to prepare.' },
  start: 'Start practice', aloud: 'Officer speaks aloud',
  question: 'Question {i} of {n}', officer: 'Officer', you: 'You', hear: 'Hear the question again',
  answerHere: 'Answer the officer', skip: 'Skip this question', skipped: 'Skipped',
  good: 'Good', nextTime: 'Next time', nothingYet: 'That answer needs a little more.',
  nextQuestion: 'Next question', finish: 'See my result',
  done: 'Practice finished', score: 'You covered {a} of {b} points an officer may listen for.',
  need: 'Do you need a loan?', bankDecides: 'Only the bank decides on a loan. This was practice.',
  stronger: 'Do this to make your case stronger', again: 'Practise these questions again', papers: 'Papers to ask about',
  restart: 'Practise again', open: 'Open', thinking: 'The officer is listening…',
}
type Text = typeof en

const mr: Text = {
  title: 'कर्जाच्या मुलाखतीचा सराव',
  sub: 'बँक अधिकाऱ्यांशी बोलण्याचा सराव करा',
  badge: 'हा फक्त सराव आहे, खरी बँक नाही',
  intro: 'मी बँक अधिकाऱ्याची भूमिका करून तुम्हाला {n} प्रश्न विचारेन. बोलून किंवा लिहून उत्तर द्या. प्रत्येक उत्तरानंतर काय चांगले होते आणि पुढच्या वेळी काय सांगायचे ते दिसेल.',
  promise: 'बँक कर्ज देईल की नाही, हे यातून कळत नाही. कदाचित तुम्हाला अजून कर्जाची गरजच नसेल. तुमची उत्तरे आम्ही जतन करत नाही.',
  uses: { both: 'अभिप्राय देताना मी तुमच्या हिशोबातील खर्च आणि {n} नक्की ऑर्डर वापरेन.', costs: 'अभिप्राय देताना मी तुमच्या हिशोबातील खर्च वापरेन. अजून नक्की झालेली ऑर्डर नाही, पण सरावाला त्याची अडचण नाही.',
    orders: 'अभिप्राय देताना मी तुमच्या {n} नक्की ऑर्डर वापरेन. आधी हिशोब भरला, तर खर्च आणि नफ्याबद्दलही मदत करता येईल.', none: 'ॲपमध्ये अजून तुमचा खर्च किंवा ऑर्डर नाहीत. तरीही सराव करता येईल, आणि काय तयारी करायची ते मी सांगेन.' },
  start: 'सराव सुरू करा', aloud: 'अधिकाऱ्यांचा आवाज ऐकवा',
  question: 'प्रश्न {i} / {n}', officer: 'अधिकारी', you: 'तुम्ही', hear: 'प्रश्न पुन्हा ऐका',
  answerHere: 'अधिकाऱ्यांना उत्तर द्या', skip: 'हा प्रश्न सोडा', skipped: 'सोडला',
  good: 'चांगले', nextTime: 'पुढच्या वेळी', nothingYet: 'या उत्तरात अजून थोडी माहिती हवी.',
  nextQuestion: 'पुढचा प्रश्न', finish: 'निकाल पाहा',
  done: 'सराव पूर्ण झाला', score: 'अधिकारी लक्ष देऊ शकतात अशा {b} मुद्द्यांपैकी {a} तुम्ही सांगितले.',
  need: 'तुम्हाला कर्जाची गरज आहे का?', bankDecides: 'कर्जाचा निर्णय फक्त बँक घेते. हा सराव होता.',
  stronger: 'तुमची बाजू मजबूत करण्यासाठी हे करा', again: 'या प्रश्नांचा पुन्हा सराव करा', papers: 'कोणती कागदपत्रे लागतील ते विचारा',
  restart: 'पुन्हा सराव करा', open: 'उघडा', thinking: 'अधिकारी ऐकत आहेत…',
}

const hi: Text = {
  title: 'लोन इंटरव्यू का अभ्यास',
  sub: 'बैंक अधिकारी से बात करने का अभ्यास करें',
  badge: 'यह सिर्फ़ अभ्यास है, असली बैंक नहीं',
  intro: 'मैं बैंक अधिकारी बनकर आपसे {n} सवाल पूछूँगी. बोलकर या लिखकर जवाब दें. हर जवाब के बाद दिखेगा कि क्या अच्छा था और अगली बार क्या कहना है.',
  promise: 'इससे यह पता नहीं चलता कि बैंक लोन देगा या नहीं. हो सकता है आपको अभी लोन की ज़रूरत ही न हो. हम आपके जवाब सेव नहीं करते.',
  uses: { both: 'सुझाव देते समय मैं आपके हिसाब का ख़र्च और {n} पक्के ऑर्डर इस्तेमाल करूँगी.', costs: 'सुझाव देते समय मैं आपके हिसाब का ख़र्च इस्तेमाल करूँगी. अभी कोई पक्का ऑर्डर नहीं है, पर अभ्यास के लिए यह ठीक है.',
    orders: 'सुझाव देते समय मैं आपके {n} पक्के ऑर्डर इस्तेमाल करूँगी. पहले हिसाब भर दें, तो ख़र्च और मुनाफ़े में भी मदद कर सकूँगी.', none: 'ऐप में अभी आपका ख़र्च या ऑर्डर नहीं हैं. फिर भी अभ्यास कर सकती हैं, और मैं बताऊँगी कि क्या तैयारी करनी है.' },
  start: 'अभ्यास शुरू करें', aloud: 'अधिकारी की आवाज़ सुनाएँ',
  question: 'सवाल {i} / {n}', officer: 'अधिकारी', you: 'आप', hear: 'सवाल फिर सुनें',
  answerHere: 'अधिकारी को जवाब दें', skip: 'यह सवाल छोड़ें', skipped: 'छोड़ दिया',
  good: 'अच्छा', nextTime: 'अगली बार', nothingYet: 'इस जवाब में थोड़ी और जानकारी चाहिए.',
  nextQuestion: 'अगला सवाल', finish: 'नतीजा देखें',
  done: 'अभ्यास पूरा हुआ', score: 'अधिकारी जिन {b} बातों पर ध्यान दे सकते हैं, उनमें से {a} आपने बताईं.',
  need: 'क्या आपको लोन की ज़रूरत है?', bankDecides: 'लोन का फ़ैसला सिर्फ़ बैंक करता है. यह अभ्यास था.',
  stronger: 'अपनी बात मज़बूत करने के लिए यह करें', again: 'इन सवालों का फिर अभ्यास करें', papers: 'कौन से काग़ज़ लगेंगे, यह पूछें',
  restart: 'फिर अभ्यास करें', open: 'खोलें', thinking: 'अधिकारी सुन रहे हैं…',
}

const TEXT: Record<Lang, Text> = { en, mr, hi }
export function useInterviewText() {
  return TEXT[useSession().lang]
}
