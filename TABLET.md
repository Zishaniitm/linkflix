# टैबलेट को LinkBox का 24/7 सर्वर बनाएँ (Samsung Galaxy Tab A9)

**इससे क्या मिलेगा:** घर के WiFi पर चलने वाला यह टैबलेट YouTube समेत सारी sites से वीडियो download, MP3, transcript और summary, सब कुछ कर पाएगा। YouTube घर के internet को नहीं रोकता, सिर्फ़ cloud servers को रोकता है। आपका PC बंद रहे तो भी कोई फ़र्क नहीं पड़ेगा।

**यह कैसे जुड़ता है:**
- टैबलेट हर 2 मिनट में अपना public address आपकी Render site को बता देता है।
- लोग हमेशा Render वाले address (या आपके domain) पर ही रहते हैं, चाहे Google search से आएँ या किसी shared link से। पीछे से Render सारा काम (video, download, MP3, transcript) टैबलेट से करवाता है और नतीजा वहीं दिखा देता है। Address कभी नहीं बदलता।
- टैबलेट बंद हो, तो Render खुद काम संभाल लेता है (YouTube के लिए Gemini transcript और summary के साथ)।

कुल समय: पहली बार लगभग **45 मिनट**। इसमें 20–30 मिनट अपने-आप install होने में जाते हैं।

---

## भाग 1: टैबलेट तैयार करें (10 मिनट)

1. टैबलेट को charger और घर के WiFi से जोड़ें।
2. **Settings → Software update** से टैबलेट update कर लें।
3. Chrome में **https://f-droid.org** खोलें, **Download F-Droid** दबाएँ और install करें। अगर "unknown apps" की अनुमति माँगे, तो Chrome को अनुमति दें।
4. F-Droid खोलें, search करें और ये दो apps install करें:
   - **Termux**
   - **Termux:Boot**

   ⚠️ Termux **Play Store से न लें**। वहाँ वाला पुराना है और काम नहीं करेगा।
5. **Termux:Boot** app को एक बार खोलें, फिर बंद कर दें। इससे वह चालू हो जाता है।

### टैबलेट को 24/7 जागते रहने दें (बहुत ज़रूरी)

Samsung बैकग्राउंड apps को सुला देता है। ये सेटिंग्स करें:

6. **Settings → Apps → Termux → Battery → Unrestricted**। यही **Termux:Boot** के लिए भी करें।
7. **Settings → Battery → Background usage limits → Never sleeping apps → +** दबाकर **Termux** और **Termux:Boot** जोड़ें।
8. **Developer options चालू करें:**
   - **Settings → About tablet → Software information** में **Build number** पर 7 बार tap करें।
   - फिर **Settings → Developer options** में **"Disable child process restrictions"** को **ON** करें।
   - Android 14 या नए में यह ज़रूरी है, वरना Android लंबे चलने वाले programs बंद कर देता है।
9. **Settings → Battery → More battery settings → Protect battery** को **ON** करें। Battery 85% तक ही charge होगी, तो 24/7 charger पर लगे रहने से ख़राब नहीं होगी।

---

## भाग 2: GitHub repo तक पहुँच (2 मिनट)

टैबलेट को आपका code GitHub से download करना है। आपका repo अभी **private** है। सबसे आसान तरीका:

- **public कर दें:** GitHub पर `Zishaniitm/linkflix` → **Settings → General**, सबसे नीचे **Danger Zone → Change visibility → Make public**।
- **यह सुरक्षित है:** code में कोई password या key नहीं है। Keys सिर्फ़ `.env` में रहती हैं, जो कभी GitHub पर नहीं जाती।

अगर private ही रखना है, तो GitHub पर **Settings → Developer settings → Personal access tokens → Fine-grained** से सिर्फ़ इस repo के लिए "Contents: Read" वाला token बनाएँ। अगले step में password माँगे जाने पर वह token डालें। यह आप खुद करें, token किसी से share न करें।

---

## भाग 3: LinkBox install करें (30 मिनट, ज़्यादातर अपने-आप)

**Termux** खोलें और नीचे की हर लाइन type करके Enter दबाएँ:

```sh
pkg install -y git
```
```sh
git clone https://github.com/Zishaniitm/linkflix.git ~/linkflix
```
```sh
cd ~/linkflix && bash tools/tablet/setup.sh
```

- बीच में कोई सवाल आए (`[Y/n]` या config file वाला), तो बस **Enter** दबाएँ।
- "Installing LinkBox's Python parts" वाला हिस्सा **10–20 मिनट** लेगा, क्योंकि टैबलेट एक हिस्सा खुद compile करता है। Termux बंद न करें।
- आख़िर में **"Done."** लिखा आएगा।

---

## भाग 4: अपनी settings भरें (3 मिनट)

```sh
nano .env
```

ये दो चीज़ें भरें:
- `LINKFLIX_ADMIN_TOKEN=` के आगे: Render पर **linkflix service → Environment** में `LINKFLIX_ADMIN_TOKEN` की value (वही owner password)। इसी से टैबलेट Render को अपना address बता पाता है।
- `GEMINI_API_KEY=` के आगे: आपकी Gemini key।

Save करने के लिए **Ctrl+O**, फिर **Enter**, फिर **Ctrl+X**। Termux के keyboard के ऊपर वाली पट्टी में **CTRL** बटन है।

---

## भाग 5: चालू करें (1 मिनट)

```sh
bash tools/tablet/start.sh
```

1 मिनट में ऐसा दिखेगा:
```
LinkBox is live at https://कुछ-शब्द.trycloudflare.com
   Render now sends visitors here.
```

**जाँच:**
1. Phone पर अपनी Render site `https://linkflix-lmxa.onrender.com` खोलें।
2. कोई YouTube link paste करके Play दबाएँ।
3. Address Render वाला ही रहेगा, और वीडियो, download, MP3, transcript और summary सब चलेंगे, क्योंकि काम टैबलेट कर रहा है।

अब Termux को ऐसे ही छोड़ दें। Home button दबा सकते हैं, स्क्रीन बंद कर सकते हैं, सब चलता रहेगा।

### टैबलेट restart हो तो?

Termux:Boot की वजह से LinkBox **अपने-आप** शुरू हो जाता है। एक बार टैबलेट restart करके देख लें: 2–3 मिनट बाद Render पर YouTube link फिर से चलना चाहिए।

---

## Cookies (Instagram, Facebook जैसी login वाली sites के लिए)

टैबलेट की memory restart पर नहीं मिटती, तो cookies एक बार डालना काफ़ी है:
1. टैबलेट वाला address खोलें, ऊपर **key icon** दबाएँ और owner password डालें।
2. Accounts page पर `cookies.txt` upload करें, हमेशा dummy या spare accounts की।

**YouTube की cookies की ज़रूरत नहीं है।** घर के internet पर YouTube बिना cookies के चलता है।

---

## रोज़ के काम: कुछ नहीं

- **Updates अपने-आप:** LinkBox हर 15 मिनट में GitHub देखता है। नया version मिलने पर वह खुद `git pull` करके सिर्फ़ server को restart करता है (public address वही रहता है)। yt-dlp रोज़ एक बार अपने-आप update होता है।
- **अभी update करना हो:** Termux में `bash tools/tablet/start.sh` फिर से चलाएँ।
- **बंद करना:** `bash tools/tablet/stop.sh`

---

## दिक्कत आए तो

| दिक्कत | क्या करें |
|---|---|
| Render पर YouTube नहीं चलता | Termux में `cat logs/url.txt` से address देखें। `.env` में `LINKFLIX_ADMIN_TOKEN` Render वाला ही है, यह जाँचें। "couldn't tell Render" दिखे तो token ग़लत है। |
| कुछ घंटों बाद बंद हो जाता है | भाग 1 के steps 6–8 दोबारा जाँचें, ख़ासकर "Disable child process restrictions" और "Never sleeping apps"। |
| Setup में pydantic वाला error | `pkg upgrade -y`, फिर `bash tools/tablet/setup.sh` दोबारा चलाएँ। |
| कुछ और | `tail -50 logs/server.log` का screenshot भेजें। |

**ध्यान रखें:**
- **Render का bandwidth:** Render free में हर महीने 100 GB data मिलता है, और सारी videos Render से होकर जाती हैं। Render dashboard में usage देखते रहें।
- **Speed:** टैबलेट की speed और घर के internet की upload speed से तय होगा कि कितने लोग एक साथ download कर सकते हैं। दोस्तों और छोटे group के लिए काफ़ी है।
- **बिजली या WiFi:** बिजली जाने पर टैबलेट battery पर चलता रहेगा, पर WiFi router बंद हुआ तो site Render पर लौट आएगी। Router वापस आने पर टैबलेट फिर से जुड़ जाएगा।
