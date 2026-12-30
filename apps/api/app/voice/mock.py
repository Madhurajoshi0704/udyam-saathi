"""Keyless voice stand-ins.

MockSTT cannot really hear: it returns a sample transcript, clearly flagged as
a sample, so the flow can be demoed end to end. MockTTS returns None and the
browser reads text aloud with its built-in speech engine instead.
"""
SAMPLE = {
    "mr": "मी कोल्हापूरची आहे. मी घरी उकडीचे मोदक बनवते. गणपती आणि संकष्टीला विकायचे आहेत. आठवड्याला 50 मोदक विकू शकेन. व्हॉट्सअ‍ॅपवरून ऑर्डर घेईन.",
    "hi": "मैं कोल्हापुर से हूँ. मैं घर पर उकडीचे मोदक बनाती हूँ. हफ्ते में 50 मोदक बेच सकती हूँ. व्हाट्सएप से ऑर्डर लूँगी.",
    "en": "I am from Kolhapur. I make ukadiche modak at home and want to sell for Ganpati and every Sankashti. I can sell about 50 modak a week through WhatsApp.",
}


class MockSTT:
    name = "mock"

    def transcribe(self, audio: bytes, filename: str, mime: str, lang: str) -> str:
        return SAMPLE[lang]


class MockTTS:
    name = "mock"

    def speak(self, text: str, lang: str) -> None:
        return None
