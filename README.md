# Vivekadrishti — विवेकदृष्टिः

**A growing digital library of Hindu scripture, philosophy, and Indological research.**

[Open the library](https://hinduismlibrary.github.io/HinduismLibrary/) · [Purāṇa index](https://hinduismlibrary.github.io/HinduismLibrary/pages/purana-library/)

## Repository contents

- [`Scriptures/`](Scriptures/) — scripture texts, reading pages, indexes, and source data
- [`Articles/`](Articles/) — essays and research writing
- [`Other/`](Other/) — introductions and reference pages
- [`Website/`](Website/) — the home page and site media
- [`Code/`](Code/) — shared site code, templates, source records, and maintenance checks

## English

Vivekadrishti brings Hindu scriptures and related philosophical and historical writing together in a library built for close reading. Text pages present Sanskrit and English where available, with IAST transliteration, commentaries, and word-by-word glosses when the page includes them. The aim is to make each translation easier to follow and check against its source.

Paid AI language models have helped prepare full English translations for many works for which we did not find a complete translation in the sources we consulted. Where the Sanskrit text and source notes are available, readers can compare them with the translation. These translations may contain errors and are not replacements for the source editions.

The catalogue includes Purāṇas, Upaniṣads, bhāṣyas, smṛtis, āgamas, Advaita texts, Buddhist philosophy, and Indological research. Some catalogue entries point to outside references rather than a text hosted here.

## हिन्दी

विवेकदृष्टि हिन्दू धर्मग्रन्थों, दर्शन और भारतीय अध्ययन से जुड़ी सामग्री का विकसित होता हुआ डिजिटल पुस्तकालय है। इसका उद्देश्य ग्रन्थों को ध्यानपूर्वक पढ़ना और अनुवाद को मूल से मिलाकर जाँचना सरल बनाना है। जहाँ उपलब्ध हो, पाठ-पृष्ठों पर संस्कृत मूल, IAST लिप्यन्तरण, अंग्रेज़ी अनुवाद और टीका साथ रखे जाते हैं; कुछ पृष्ठों में शब्दार्थ भी दिए गए हैं।

जिन अनेक ग्रन्थों का पूरा अंग्रेज़ी अनुवाद हमें देखे गए स्रोतों में नहीं मिला, उनके पूर्ण अनुवाद तैयार करने में सशुल्क एआई भाषा-मॉडलों की सहायता ली गई है। जहाँ संस्कृत पाठ और स्रोत-टिप्पणियाँ उपलब्ध हैं, पाठक उनसे अनुवाद की तुलना कर सकते हैं। इन अनुवादों में त्रुटियाँ हो सकती हैं; इन्हें मूल संस्करणों का विकल्प नहीं माना जाना चाहिए।

सूची में पुराण, उपनिषद, भाष्य, स्मृतियाँ, आगम, अद्वैत ग्रन्थ, बौद्ध दर्शन और भारतीयविद्या सम्बन्धी शोध शामिल हैं। कुछ सूचीबद्ध कड़ियाँ इस साइट के पाठ-पृष्ठों के बजाय बाहरी सन्दर्भों पर जाती हैं।

## संस्कृतम्

विवेकदृष्टिः हिन्दुधर्मग्रन्थानां, दर्शनविषयकलेखानां, भारतविद्याविषयकलेखानां च वर्धमानः अङ्कीयग्रन्थालयः। ग्रन्थानां सावधानाध्ययनं तथा अनुवादस्य मूलपाठेन सह परीक्षणं सुकरं कर्तुम् अस्य प्रयत्नः। यत्र सामग्री उपलब्धा, तत्र संस्कृतमूलपाठः, आईएएसटी-लिप्यन्तरणम्, आङ्ग्लानुवादः, टीका च सहोपस्थाप्यन्ते; केषुचित् पृष्ठेषु पदार्था अपि दीयन्ते।

बहूनां ग्रन्थानां पूर्णाः आङ्ग्लानुवादाः सशुल्ककृत्रिमबुद्धि-भाषाप्रतिमानानां साहाय्येन सिद्धाः। अस्माभिः परिशीलितेषु स्रोतग्रन्थेषु तेषां पूर्णाः आङ्ग्लानुवादाः न लब्धाः। यत्र संस्कृतमूलपाठः स्रोतोनिर्देशाश्च उपलब्धाः, तत्र पाठकैः तैः सह अनुवादस्य परीक्षणं कर्तुं शक्यते। एतेषु अनुवादेषु दोषाः सम्भवन्ति; ते मूलसंस्करणानां विकल्पाः न सन्ति।

सूच्यां पुराणानि, उपनिषदः, भाष्याणि, स्मृतयः, आगमाः, अद्वैतग्रन्थाः, बौद्धदर्शनं, भारतविद्याविषयकं संशोधनं च अन्तर्भवन्ति। केचन सूचीबद्धाः सन्दर्भाः बाह्यजालस्थलेषु नयन्ति, न तु अत्र प्रकाशितं पाठपृष्ठं प्रति।

## Build the site

Build the generated site from the source folders with:

```sh
python3 Code/build_site.py
```

