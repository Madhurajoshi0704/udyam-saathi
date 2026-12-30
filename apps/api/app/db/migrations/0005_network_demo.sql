-- Didi Network: Hindi bios, the topic each person can help with, and example profiles.
--
-- Every row below is an EXAMPLE (is_demo = true). They are not real people, and the app
-- labels each one "Example profile" on screen. A real person can only be added with
-- is_demo = false AND verified_by set (the demo_unless_verified check from 0001).
ALTER TABLE network_profiles ADD COLUMN IF NOT EXISTS bio_hi text;
ALTER TABLE network_profiles ADD COLUMN IF NOT EXISTS helps_with text[] NOT NULL DEFAULT '{}';

INSERT INTO network_profiles (kind, name, district, sectors, languages, helps_with, bio_mr, bio_hi, bio_en, contact_method, is_demo) VALUES
('founder', 'सविता', 'Kolhapur', '{modak,ladoo,sweets}', '{mr,hi}', '{pricing,first_customers}',
 'घरून मोदक आणि लाडू विकते, तीन वर्षे. पहिल्या ५० ग्राहकांपर्यंत कशी पोहोचले ते सांगू शकते.',
 'घर से मोदक और लड्डू बेचती हैं, तीन साल से. पहले 50 ग्राहकों तक कैसे पहुँचीं, बता सकती हैं.',
 'Sells modak and ladoo from home, three years. Can share how she reached her first 50 customers.', 'whatsapp', true),
('founder', 'रेखा', 'Pune', '{tiffin,meals}', '{mr,en}', '{fssai,packaging}',
 'ऑफिससाठी डबे पुरवते. FSSAI नोंदणी स्वतः केली; अर्ज करताना काय लागते ते सांगू शकते.',
 'ऑफ़िस के लिए टिफ़िन देती हैं. FSSAI रजिस्ट्रेशन ख़ुद किया; आवेदन में क्या लगता है, बता सकती हैं.',
 'Runs an office tiffin service. Did her own FSSAI registration; can explain what the form needs.', 'whatsapp', true),
('founder', 'अनिता', 'Nashik', '{papad,pickle}', '{mr,hi}', '{packaging,pricing}',
 'पापड आणि लोणची बनवते. पॅकिंग आणि लेबल कसे निवडले ते सांगू शकते.',
 'पापड़ और अचार बनाती हैं. पैकिंग और लेबल कैसे चुने, बता सकती हैं.',
 'Makes papad and pickles. Can share how she chose packing and labels.', 'whatsapp', true),
('founder', 'मीना', 'Nagpur', '{pickle,snacks}', '{hi,mr}', '{first_customers,loans}',
 'लोणची आणि नमकीन. बचत गटातून पहिले कर्ज घेतले; तो अनुभव सांगू शकते.',
 'अचार और नमकीन. स्वयं सहायता समूह से पहला लोन लिया; वह अनुभव बता सकती हैं.',
 'Pickles and snacks. Took her first loan through a self-help group; can share that experience.', 'whatsapp', true),
('founder', 'सुनंदा', 'Satara', '{chakli,snacks,sweets}', '{mr}', '{pricing,fssai}',
 'दिवाळीचा फराळ ऑर्डरवर बनवते. सणासाठी किंमत कशी ठरवते ते सांगू शकते.',
 'दिवाली का फराल ऑर्डर पर बनाती हैं. त्योहार के लिए क़ीमत कैसे तय करती हैं, बता सकती हैं.',
 'Makes Diwali faral to order. Can share how she prices festival orders.', 'whatsapp', true),
('mentor', 'वंदना', 'Kolhapur', '{}', '{mr,hi,en}', '{loans,pricing}',
 'निवृत्त बँक अधिकारी. मुद्रा कर्जाचा अर्ज आणि हिशोब तपासायला मदत करू शकते.',
 'रिटायर्ड बैंक अधिकारी. मुद्रा लोन के आवेदन और हिसाब जाँचने में मदद कर सकती हैं.',
 'Retired bank officer. Can help check a Mudra loan application and the numbers behind it.', 'phone', true),
('shg', 'सखी महिला बचत गट', 'Kolhapur', '{sweets,snacks}', '{mr}', '{first_customers,loans}',
 'बारा महिलांचा बचत गट. एकत्र खरेदी आणि बाजारात स्टॉल लावतात.',
 'बारह महिलाओं का स्वयं सहायता समूह. मिलकर ख़रीदारी और बाज़ार में स्टॉल लगाती हैं.',
 'A self-help group of twelve women. They buy together and run a market stall.', 'phone', true);
