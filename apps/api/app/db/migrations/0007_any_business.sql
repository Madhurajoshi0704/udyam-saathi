-- Any home business, not only food. The kind of business decides which trade rules
-- apply: today only food has its own checked rules (FSSAI). An unknown kind stays NULL,
-- so food rules show as "tell us your kind of business" instead of silently vanishing.
ALTER TABLE business_profiles DROP CONSTRAINT IF EXISTS business_profiles_sector_check;
ALTER TABLE business_profiles ALTER COLUMN sector DROP NOT NULL;
ALTER TABLE business_profiles ALTER COLUMN sector DROP DEFAULT;
ALTER TABLE business_profiles ADD CONSTRAINT business_profiles_sector_check
    CHECK (sector IN ('home_food', 'clothing', 'beauty', 'crafts', 'other'));

-- Two more example profiles (is_demo = true, labelled on screen) so the network is not
-- only food. Not real people, like the rows in 0005.
INSERT INTO network_profiles (kind, name, district, sectors, languages, helps_with, bio_mr, bio_hi, bio_en, contact_method, is_demo) VALUES
('founder', 'शबाना', 'Pune', '{blouse,tailoring,kurti,clothes,saree}', '{hi,mr}', '{pricing,first_customers}',
 'घरून ब्लाउज आणि कुर्ती शिवते. शिलाईचे दर कसे ठरवले ते सांगू शकते.',
 'घर से ब्लाउज़ और कुर्ती सिलती हैं. सिलाई के दाम कैसे तय किए, बता सकती हैं.',
 'Stitches blouses and kurtis from home. Can share how she set her stitching rates.', 'whatsapp', true),
('founder', 'प्रिया', 'Kolhapur', '{mehendi,beauty,parlour}', '{mr,en}', '{first_customers,loans}',
 'लग्नसराईत मेहंदीच्या ऑर्डर घेते. पहिले ग्राहक कसे मिळवले ते सांगू शकते.',
 'शादियों के मौसम में मेहंदी के ऑर्डर लेती हैं. पहले ग्राहक कैसे मिले, बता सकती हैं.',
 'Takes mehendi orders in the wedding season. Can share how she found her first customers.', 'whatsapp', true);
