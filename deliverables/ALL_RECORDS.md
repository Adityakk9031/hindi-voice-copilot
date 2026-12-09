# All recordings – one record

Every session recorded for this prototype (8–9 Dec 2026), in order. Times are seconds from Start on the session clock (both cameras and both audio tracks share it). Videos: `videos/`. Raw files: `sessions/<id>/`.

| session | assistant | length | low-conf. flagged | answered reviews | fixes done | what it shows |
|---|---|---|---|---|---|---|
| 20261208-003713-with | ON | 1:01.1 | 0 | 0 | 2 | First real run: camera corrections only (no conversation yet). |
| 20261208-003835-with | ON | 0:01.7 | 0 | 0 | 0 | Started and stopped by mistake (2 s) – no content. |
| 20261208-013910-with | ON | 1:23.4 | 0 | 0 | 1 | Early run: corrections and first wearer replies. |
| 20261208-021557-with | ON | 2:42.8 | 0 | 0 | 3 | Conversation test: 'what is this?', 'what next?', barge-ins, wrist and head fixes. |
| 20261208-113643-without | off | 0:57.4 | 0 | 0 | 0 | WITHOUT assistant #1 – cloth folding, assistant off. |
| 20261208-113813-with | ON | 1:03.9 | 0 | 0 | 1 | WITH assistant short run: wrist off-target fix, object questions, barge-ins. |
| 20261208-221120-with-live-test | ON | 4:10.1 | 1 | 1 | 2 | SYNTHETIC end-to-end test: fake phones replay recorded footage + recorded Hindi lines through the real hub, Speko and OpenAI. Not a real recording. |
| 20261208-221752-with-live-test | ON | 4:10.1 | 0 | 0 | 3 | SYNTHETIC end-to-end test (second run, after fixes). Not a real recording. |
| 20261208-225958-without | off | 1:32.3 | 0 | 0 | 0 | WITHOUT assistant #2 – cloth folding with deliberate slips, assistant off. |
| 20261208-230520-with | ON | 2:56.6 | 0 | 0 | 1 | WITH: opening questions, hand fix, 'ये क्या है?'. Found: hand-detector nagging, thrown cloths not asked. |
| 20261208-232902-with | ON | 3:00.2 | 2 | 1 | 1 | WITH slips test: cloth dropped on the floor → asked → 'by mistake' → right way recorded. |
| 20261208-234433-with | ON | 2:01.2 | 0 | 0 | 0 | WITH – BROKEN: the head phone froze its camera and mic after ~30 s, so nothing was heard. Led to the freeze watchdog + alarm. |
| 20261209-092319-with | ON | 0:33.2 | 0 | 0 | 0 | Started and stopped after 33 s (setup check) – no content. |
| 20261209-092430-with | ON | 2:57.1 | 2 | 2 | 2 | WITH stacking test: opening questions, clothes kept apart → asked + follow-up, half-folded cloth on the stack → 'wrong' + right way, object question. |

## 20261208-003713-with – assistant ON – 1:01.1

First real run: camera corrections only (no conversation yet).

**Camera requests:** action_out_of_frame done (11.55 s), head_no_hands done (4.02 s)

**Conversation:**

| time | who | Hindi | English |
|---|---|---|---|
| 0:16.0 | 🤖 correction | दोनों हाथ और कपड़ा बीच में रखो। | Keep both hands and the garment in the middle of the view. |
| 0:27.6 | 🤖 ack | बढ़िया, धन्यवाद। | Great, thank you. |
| 0:55.0 | 🤖 correction | हाथ नहीं दिख रहे। सिर थोड़ा नीचे करो। | I can't see your hands. Lower your head a little. |
| 0:59.0 | 🤖 ack | बढ़िया, धन्यवाद। | Great, thank you. |

## 20261208-003835-with – assistant ON – 0:01.7

Started and stopped by mistake (2 s) – no content.

## 20261208-013910-with – assistant ON – 1:23.4

Early run: corrections and first wearer replies.

**Camera requests:** grip_not_visible done (2.51 s)

**Conversation:**

| time | who | Hindi | English |
|---|---|---|---|
| 0:10.9 | 🤖 question | इन कपड़ों के साथ क्या कर रहे हो? | What are you doing with these clothes? |
| 0:16.9 | 👷 answer | मैंने। उह, चपोतरा। | I did. Uh, chapotra. |
| 0:20.4 | 👷 answer | फोल्ड कर रहा हूँ। | I’m folding them. |
| 0:22.7 | 🤖 ack | ठीक है, समझ गया। | Okay, got it. |
| 0:24.0 | 🤖 ack | ठीक है, समझ गया। | Okay, got it. |
| 1:04.2 | 🤖 correction | कपड़ा पकड़ता हाथ भी दिखाओ | Show the hand holding the garment too. |
| 1:06.7 | 🤖 ack | बढ़िया, धन्यवाद। | Great, thank you. |

## 20261208-021557-with – assistant ON – 2:42.8

Conversation test: 'what is this?', 'what next?', barge-ins, wrist and head fixes.

**Camera requests:** wrist_blurry done (4.52 s), head_no_hands failed (40.17 s), wrist_away_from_grip done (8.44 s), head_no_hands done (18.88 s)

**Conversation:**

| time | who | Hindi | English |
|---|---|---|---|
| 0:03.7 | 🤖 correction | कलाई वाला कैमरा धुंधला है। साफ करो। | Wrist camera is blurry. Wipe it. |
| 0:08.2 | 🤖 ack | बढ़िया, धन्यवाद। | Great, thank you. |
| 0:09.9 | ✋ |  | barge-in: wearer talked → assistant stopped |
| 0:10.9 | 👷 other | ठीक है। | All right. |
| 0:28.0 | 👷 question | ओके। क्या है ये? | Okay. What is this? |
| 0:28.1 | 🤖 correction | हाथ नहीं दिख रहे। सिर थोड़ा नीचे करो। | I can't see your hands. Lower your head a little. |
| 0:28.3 | ✋ |  | barge-in: wearer talked → assistant stopped |
| 0:31.6 | 🤖 reply | यह ग्रे कपड़ा है। | This is gray fabric. |
| 0:37.6 | 👷 other | ओके। | Okay. |
| 0:39.5 | 👷 question | तुम्हें कुछ सवाल पूछने हैं? | Do you have any questions? |
| 0:43.5 | 🤖 reply | नहीं, सिर थोड़ा नीचे करें। | No, please lower your head a little. |
| 0:48.1 | 🤖 reminder | सिर नीचे करो, हाथ सामने रखो। | I can't see your hands. Lower your head a little. |
| 0:54.6 | 👷 other | ओके। | Okay. |
| 0:57.9 | 🤖 reply | सिर थोड़ा नीचे करें। | Please lower your head a little. |
| 1:27.7 | 👷 done | ठीक है। | All right. |
| 1:36.9 | 👷 other | हे। | Hey. |
| 1:38.7 | 🤖 correction | कलाई का कैमरा हाथों और कपड़े की ओर करो। | Turn the wrist camera toward your hands and the fabric. |
| 1:39.6 | 👷 question | सब ठीक है? | Is everything okay? |
| 1:40.0 | ✋ |  | barge-in: wearer talked → assistant stopped |
| 1:42.5 | 🤖 reply | हाँ, अब कैमरा हाथों और कपड़े की ओर करें। | Yes, now point the camera toward your hands and the fabric. |
| 1:47.2 | 🤖 ack | बढ़िया, धन्यवाद। | Great, thank you. |
| 1:47.2 | 👷 other | हाँ। | Yes. |
| 1:47.5 | ✋ |  | barge-in: wearer talked → assistant stopped |
| 1:50.5 | 👷 question | इसके बाद क्या करना है? | What should I do next? |
| 1:53.8 | 🤖 reply | अब कौन-सा काम करना है? | What should I do next? |
| 1:54.5 | 👷 repeat | इसे क्या करूँ? | What should I do with this? |
| 1:54.9 | ✋ |  | barge-in: wearer talked → assistant stopped |
| 1:56.3 | 🤖 repeat | अब कौन-सा काम करना है? | What should I do next? |
| 2:00.3 | 👷 answer | ये बिखरा हुआ है, इसे करना है मुझे ठीक। | It’s all messed up. I need to fix it. |
| 2:14.7 | 👷 answer | ठीक है। | All right. |
| 2:16.6 | 👷 question | बताओ। | Tell me. |
| 2:19.2 | 🤖 correction | हाथ नहीं दिख रहे। सिर थोड़ा नीचे करो। | I can't see your hands. Lower your head a little. |
| 2:19.4 | 🤖 reply | नीला बिछावन ढकने के लिए कपड़ा फैलाएँ। | Spread the cloth over the blue bedding. |
| 2:29.2 | 👷 question | ये ठीक है? | Is this okay? |
| 2:32.4 | 🤖 reply | हाँ, अब आपके हाथ दिख रहे हैं। | Yes, your hands are visible now. |
| 2:38.1 | 🤖 ack | बढ़िया, धन्यवाद। | Great, thank you. |

## 20261208-113643-without – assistant OFF – 0:57.4

WITHOUT assistant #1 – cloth folding, assistant off.

## 20261208-113813-with – assistant ON – 1:03.9

WITH assistant short run: wrist off-target fix, object questions, barge-ins.

**Camera requests:** head_no_hands done (13.05 s)

**Conversation:**

| time | who | Hindi | English |
|---|---|---|---|
| 0:03.7 | 🤖 correction | हाथ नहीं दिख रहे। सिर थोड़ा नीचे करो। | I can't see your hands. Lower your head a little. |
| 0:16.8 | 🤖 ack | बढ़िया, धन्यवाद। | Great, thank you. |
| 0:28.8 | 🤖 correction | कलाई वाला कैमरा हाथ की ओर करो। | The wrist view shows only fabric. Please point it toward your hand. |
| 0:31.8 | 👷 question | ये क्या है? | What is this? |
| 0:32.4 | ✋ |  | barge-in: wearer talked → assistant stopped |
| 0:35.5 | 👷 question | उह। ये क्या है? ये कौन सा कपड़ा है? | Uh. What’s this? What kind of clothing is this? |
| 0:36.5 | 🤖 reply | यह कैमरे का दृश्य सुधारने का निर्देश है। | It’s a request to adjust the camera view. |
| 0:37.0 | ✋ |  | barge-in: wearer talked → assistant stopped |
| 0:37.0 | ✋ |  | barge-in: wearer talked → assistant stopped |
| 0:39.7 | 👷 answer | इस टाइप का। | This type. |
| 0:41.2 | 🤖 reply | यहाँ ग्रे कपड़ा और छपा हुआ कपड़ा है। | There is gray fabric and patterned fabric here. |
| 0:45.9 | 👷 other | ओके। | Okay. |
| 0:47.5 | 👷 question | ये कौन से कलर का कपड़ा है? | What color is this clothing? |
| 0:48.9 | 🤖 reminder | कलाई वाला कैमरा हाथ की ओर करो। | The wrist view shows only fabric. Please point it toward your hand. |
| 0:48.9 | ✋ |  | barge-in: wearer talked → assistant stopped |
| 0:48.9 | ✋ |  | barge-in: wearer talked → assistant stopped |
| 0:48.9 | ✋ |  | barge-in: wearer talked → assistant stopped |
| 0:48.9 | ✋ |  | barge-in: wearer talked → assistant stopped |
| 0:51.8 | 🤖 reply | यह पैटर्न वाला कपड़ा है। | It is the patterned fabric. |
| 0:55.5 | 👷 other | ओके। | Okay. |

## 20261208-221120-with-live-test – assistant ON – 4:10.1

SYNTHETIC end-to-end test: fake phones replay recorded footage + recorded Hindi lines through the real hub, Speko and OpenAI. Not a real recording.

**Task context (opening answers):**
- task: I am folding clothes.
- items: शर्ट, तौलिया, दुपट्टा और चादर।
- done_state: They will stack all folded clothes on the left.

**Low-confidence moments:**
- [161.1–173.5 s] **placed_apart**: The folded gray garment is resting near the bed center, apart from the stack on the left. → asked "ये कपड़ा अलग रखना है?" → verdict **hurry**; right way: –; said: "नहीं, यह गलत है। जल्दी में था। / इसके बाद क्या करना है?" → confirmed_wrong

**Objects identified on request:**
- 2:57.2 "यह कौन-सा कपड़ा है?" → gray folded garment (gray, folded)

**Camera requests:** head_no_hands done (7.54 s), wrist_blocked done (4.53 s)

**Conversation:**

| time | who | Hindi | English |
|---|---|---|---|
| 0:08.1 | 🤖 question | आज कौन सा काम कर रहे हो? | What task are you doing today? |
| 0:11.0 | 👷 answer | मैं कपड़े फोल्ड कर रहा हूँ। | I’m folding clothes. |
| 0:13.8 | 🤖 ack | ठीक है, समझ गया। | Okay, got it. |
| 0:17.9 | 🤖 question | इसमें कौन कौन सी चीज़ें इस्तेमाल करोगे? | Which things will you use for it? |
| 0:21.1 | 👷 answer | शर्ट, तौलिया, दुपट्टा और चादर। | A shirt, a towel, a scarf, and a bedsheet. |
| 0:25.1 | 🤖 ack | ठीक है, समझ गया। | Okay, got it. |
| 0:29.1 | 🤖 question | काम पूरा होने पर चीज़ें कहाँ और कैसे रखोगे? | When it is done, where and how will things be kept? |
| 0:33.3 | 👷 answer | सारे फोल्ड कपड़े बाईं तरफ एक के ऊपर एक रखूँगा। | I’ll stack all the folded clothes on the left. |
| 0:37.5 | 🤖 ack | ठीक है, समझ गया। | Okay, got it. |
| 1:04.8 | 🤖 correction | हाथ नहीं दिख रहे। सिर थोड़ा नीचे करो। | I can't see your hands. Lower your head a little. |
| 1:05.8 | 👷 repeat | रुको, क्या बोला? | Wait, what did you say? |
| 1:06.2 | ✋ |  | barge-in: wearer talked → assistant stopped |
| 1:08.2 | 🤖 repeat | हाथ नहीं दिख रहे। सिर थोड़ा नीचे करो। | I can't see your hands. Lower your head a little. |
| 1:12.4 | 🤖 ack | बढ़िया, धन्यवाद। | Great, thank you. |
| 2:14.7 | 🤖 correction | कलाई वाला कैमरा ढका है। खोल दो। | The wrist camera is covered. Uncover it. |
| 2:19.2 | 🤖 ack | बढ़िया, धन्यवाद। | Great, thank you. |
| 2:50.8 | 👷 question | यह कौन-सा कपड़ा है? | What kind of fabric is this? |
| 2:57.2 | 🤖 reply | यह धूसर मुड़ा कपड़ा है; इसका प्रकार साफ़ नहीं दिखता। | It is a folded gray garment; its exact type is unclear. |
| 3:03.1 | 🤖 review | ये कपड़ा अलग रखना है? | Is this gray garment meant to stay here, apart from the stack? |
| 3:06.0 | 👷 answer | नहीं, यह गलत है। जल्दी में था। | No, that’s wrong. I was in a hurry. |
| 3:11.5 | 🤖 followup | तो सही तरीका क्या है? | Then what is the right way? |
| 3:11.6 | ✋ |  | barge-in: wearer talked → assistant stopped |
| 3:13.1 | 👷 answer | इसके बाद क्या करना है? | What should I do next? |
| 3:14.8 | 🤖 ack | ठीक है, लिख लिया। धन्यवाद। | Okay, noted. Thank you. |
| 3:15.2 | ✋ |  | barge-in: wearer talked → assistant stopped |
| 3:16.9 | 👷 answer | इसे बाईं तरफ स्टैक पर रखना है। मैं दिखाता हूँ। | Put it on the stack on the left. I’ll show you. |
| 3:30.8 | 👷 snooze | बाद में। | Later. |
| 3:32.4 | 🤖 snooze_ack | ठीक है, बाद में। | Okay, later. |

## 20261208-221752-with-live-test – assistant ON – 4:10.1

SYNTHETIC end-to-end test (second run, after fixes). Not a real recording.

**Task context (opening answers):**
- task: Folding clothes
- items: Shirt, towel, scarf, and bedsheet.
- done_state: I’ll stack all the folded clothes on the left.

**Objects identified on request:**
- 2:56.0 "ये कौन-सा कपड़ा है?" → gray garment (gray, partly folded on the bed)

**Camera requests:** head_no_hands done (7.56 s), wrist_blocked done (4.54 s), head_no_hands done (6.06 s)

**Conversation:**

| time | who | Hindi | English |
|---|---|---|---|
| 0:08.1 | 🤖 question | आज कौन सा काम कर रहे हो? | What task are you doing today? |
| 0:11.0 | 👷 answer | मैं कपड़े फोल्ड कर रहा हूँ। | I’m folding clothes. |
| 0:13.8 | 🤖 ack | ठीक है, समझ गया। | Okay, got it. |
| 0:17.9 | 🤖 question | इसमें कौन कौन सी चीज़ें इस्तेमाल करोगे? | Which things will you use for it? |
| 0:21.2 | 👷 answer | शर्ट, तौलिया, दुपट्टा और चादर। | A shirt, a towel, a scarf, and a bedsheet. |
| 0:25.3 | 🤖 ack | ठीक है, समझ गया। | Okay, got it. |
| 0:29.3 | 🤖 question | काम पूरा होने पर चीज़ें कहाँ और कैसे रखोगे? | When it is done, where and how will things be kept? |
| 0:33.5 | 👷 answer | सारे फोल्ड कपड़े बाईं तरफ एक के ऊपर एक रखूँगा। | I’ll stack all the folded clothes on the left. |
| 0:37.7 | 🤖 ack | ठीक है, समझ गया। | Okay, got it. |
| 1:04.3 | 🤖 correction | हाथ नहीं दिख रहे। सिर थोड़ा नीचे करो। | I can't see your hands. Lower your head a little. |
| 1:05.3 | 👷 repeat | रुको, क्या बोला? | Wait, what did you say? |
| 1:05.7 | ✋ |  | barge-in: wearer talked → assistant stopped |
| 1:07.8 | 🤖 repeat | हाथ नहीं दिख रहे। सिर थोड़ा नीचे करो। | I can't see your hands. Lower your head a little. |
| 1:11.9 | 🤖 ack | बढ़िया, धन्यवाद। | Great, thank you. |
| 1:29.3 | 🤖 question | भूरे छाप वाला कपड़ा कौन सा है? | Which clothing item is the brown patterned cloth? |
| 1:32.9 | 👷 answer | ये अलमारी में रखने के लिए हैं। | These are for putting in the closet. |
| 1:36.0 | 🤖 ack | ठीक है, समझ गया। | Okay, got it. |
| 2:14.6 | 🤖 correction | कलाई वाला कैमरा ढका है। खोल दो। | The wrist camera is covered. Uncover it. |
| 2:19.1 | 🤖 ack | बढ़िया, धन्यवाद। | Great, thank you. |
| 2:50.8 | 👷 question | ये कौन-सा कपड़ा है? | What kind of fabric is this? |
| 2:56.0 | 🤖 reply | यह बिस्तर पर रखा धूसर कपड़ा है। | It’s the gray garment on the bed. |
| 3:08.2 | 🤖 correction | हाथ नहीं दिख रहे। सिर थोड़ा नीचे करो। | I can't see your hands. Lower your head a little. |
| 3:12.0 | 👷 question | इसके बाद क्या करना है? | What should I do next? |
| 3:14.3 | 🤖 ack | बढ़िया, धन्यवाद। | Great, thank you. |
| 3:16.7 | 🤖 reply | ग्रे कपड़ा मोड़कर बाईं ओर रखें। | Fold the gray garment and place it on the left. |
| 3:30.8 | 👷 snooze | बाद में। | Later. |
| 3:32.6 | 🤖 snooze_ack | ठीक है, बाद में। | Okay, later. |

## 20261208-225958-without – assistant OFF – 1:32.3

WITHOUT assistant #2 – cloth folding with deliberate slips, assistant off.

## 20261208-230520-with – assistant ON – 2:56.6

WITH: opening questions, hand fix, 'ये क्या है?'. Found: hand-detector nagging, thrown cloths not asked.

**Task context (opening answers):**
- task: I’m gathering up the cloth.
- items: उह,
- done_state: इन्हें शेल्फ में रखूँगा।

**Objects identified on request:**
- 1:19.7 "ये क्या है?" → red and white checked cloth (red and white, partly gathered and held up)

**Camera requests:** head_no_hands done (14.35 s), wrist_off_target failed (40.33 s)

**Conversation:**

| time | who | Hindi | English |
|---|---|---|---|
| 0:08.2 | 🤖 question | आज कौन सा काम कर रहे हो? | What task are you doing today? |
| 0:11.2 | 👷 answer | उह, क्लोथ को समेट रहा हूँ। | I’m folding the clothes. |
| 0:14.9 | 👷 answer | फोल्ड कर रहा हूँ। | I’m folding them. |
| 0:15.0 | 🤖 ack | ठीक है, समझ गया। | Okay, got it. |
| 0:15.3 | ✋ |  | barge-in: wearer talked → assistant stopped |
| 0:16.8 | 🤖 ack | ठीक है, समझ गया। | Okay, got it. |
| 0:21.0 | 🤖 question | इसमें कौन कौन सी चीज़ें इस्तेमाल करोगे? | Which things will you use for it? |
| 0:24.6 | 👷 answer | उह, | Uh, |
| 0:26.5 | 👷 other | टीशर्ट। और। | A T-shirt. And. |
| 0:29.4 | 🤖 ack | ठीक है, समझ गया। | Okay, got it. |
| 0:29.7 | 👷 answer | ड्रेसिंग, ड्रेसिंग का, बस। | Dressing, dressing, that’s it. |
| 0:30.1 | ✋ |  | barge-in: wearer talked → assistant stopped |
| 0:36.8 | 🤖 question | काम पूरा होने पर चीज़ें कहाँ और कैसे रखोगे? | When it is done, where and how will things be kept? |
| 0:41.5 | 👷 answer | इन्हें शेल्फ में रखूँगा। | I’ll put them on the shelf. |
| 0:44.2 | 🤖 ack | ठीक है, समझ गया। | Okay, got it. |
| 0:56.4 | 🤖 correction | हाथ नहीं दिख रहे। सिर थोड़ा नीचे करो। | I can't see your hands. Lower your head a little. |
| 1:10.8 | 🤖 ack | बढ़िया, धन्यवाद। | Great, thank you. |
| 1:14.7 | 👷 question | ये क्या है? | What is this? |
| 1:19.7 | 🤖 reply | यह लाल-सफेद चौखाने वाला कपड़ा है। | It’s a red-and-white checked cloth. |
| 2:06.7 | 🤖 correction | कलाई वाला कैमरा हाथ और कपड़े पर करो। | Please aim the wrist camera at your hand and cloth. |
| 2:26.9 | 🤖 reminder | कलाई वाला कैमरा हाथ और कपड़े पर करो। | Please aim the wrist camera at your hand and cloth. |
| 2:33.1 | 👷 done | ठीक है। | All right. |
| 2:51.6 | 🤖 correction | हाथ नहीं दिख रहे। सिर थोड़ा नीचे करो। | I can't see your hands. Lower your head a little. |
| 2:53.7 | ✋ |  | barge-in: wearer talked → assistant stopped |

## 20261208-232902-with – assistant ON – 3:00.2

WITH slips test: cloth dropped on the floor → asked → 'by mistake' → right way recorded.

**Task context (opening answers):**
- task: आज मैं कपड़े चकोत रहा हूँ।
- items: बेसिकली तो हैंड्स और शेल्फ का यूज़ करूँगा। ये बाद में।
- items: बेसिकली तो हैंड्स और शेल्फ का यूज़ करूँगा। ये बाद में।; पहले कपड़े तो चकोत लो।
- done_state: They will put the clothes on a shelf, in one place.

**Low-confidence moments:**
- [55.1–71.3 s] **hygiene_safety**: The pink patterned garment is on the floor. → asked "गुलाबी कपड़ा यहीं रखना है?" → verdict **wrong**; right way: Pick it up and put it back on the shelf.; said: "नहीं, वो गलती से गिर गया। / सही तरीका है इसे उठा के वापस मैं चकोत के वापस रख दूँगा।" → confirmed_wrong_with_fix
- [152.0–162.3 s] **placed_apart**: The folded pink garment is lying apart from the other clothes on the bed. → asked "–" → verdict **not answered**; right way: –; said: "–" → low

**Camera requests:** action_out_of_frame done (2.76 s)

**Conversation:**

| time | who | Hindi | English |
|---|---|---|---|
| 0:08.0 | 🤖 question | आज कौन सा काम कर रहे हो? | What task are you doing today? |
| 0:11.3 | 👷 answer | आज मैं कपड़े चकोत रहा हूँ। | Today I’m folding clothes. |
| 0:14.2 | 🤖 ack | ठीक है, समझ गया। | Okay, got it. |
| 0:18.3 | 🤖 question | इसमें कौन कौन सी चीज़ें इस्तेमाल करोगे? | Which things will you use for it? |
| 0:22.7 | 👷 answer | बेसिकली तो हैंड्स और शेल्फ का यूज़ करूँगा। ये बाद में। | Basically, I’ll use my hands and the shelf. This one later. |
| 0:28.5 | 🤖 ack | ठीक है, समझ गया। | Okay, got it. |
| 0:28.7 | 👷 other | पहले कपड़े तो चकोत लो। | First, fold the clothes. |
| 0:29.0 | ✋ |  | barge-in: wearer talked → assistant stopped |
| 0:35.1 | 🤖 question | काम पूरा होने पर चीज़ें कहाँ और कैसे रखोगे? | When it is done, where and how will things be kept? |
| 0:39.8 | 👷 answer | शेल्फ मैं रखूँगा, एक जगह। | I’ll put it on the shelf, in one place. |
| 0:43.1 | 🤖 ack | ठीक है, समझ गया। | Okay, got it. |
| 1:00.2 | 🤖 correction | कपड़ा और हाथ कैमरे में रखो। | Please keep the cloth and your hands in the head camera view. |
| 1:03.0 | 🤖 ack | बढ़िया, धन्यवाद। | Great, thank you. |
| 1:15.3 | 🤖 review | गुलाबी कपड़ा यहीं रखना है? | Is the pink cloth meant to stay here on the floor? |
| 1:19.8 | 👷 answer | नहीं, वो गलती से गिर गया। | No, that fell by accident. |
| 1:25.1 | 🤖 followup | तो सही तरीका क्या है? | Then what is the right way? |
| 1:28.1 | 👷 answer | सही तरीका है इसे उठा के वापस मैं चकोत के वापस रख दूँगा। | The right way is to pick it up and put it back in the closet. |
| 1:35.1 | 👷 other | स्टैक में। | In a stack. |
| 1:35.3 | 🤖 ack | ठीक है, लिख लिया। धन्यवाद। | Okay, noted. Thank you. |
| 1:35.4 | ✋ |  | barge-in: wearer talked → assistant stopped |

## 20261208-234433-with – assistant ON – 2:01.2

WITH – BROKEN: the head phone froze its camera and mic after ~30 s, so nothing was heard. Led to the freeze watchdog + alarm.

**Camera requests:** head_no_hands failed (40.19 s)

**Conversation:**

| time | who | Hindi | English |
|---|---|---|---|
| 0:03.6 | 🤖 correction | हाथ नहीं दिख रहे। सिर थोड़ा नीचे करो। | I can't see your hands. Lower your head a little. |
| 0:23.7 | 🤖 reminder | सिर नीचे करो, हाथ सामने रखो। | I can't see your hands. Lower your head a little. |
| 0:43.8 | 🤖 question | आज कौन सा काम कर रहे हो? | What task are you doing today? |
| 1:08.9 | 🤖 question | इसमें कौन कौन सी चीज़ें इस्तेमाल करोगे? | Which things will you use for it? |
| 1:34.1 | 🤖 question | काम पूरा होने पर चीज़ें कहाँ और कैसे रखोगे? | When it is done, where and how will things be kept? |
| 1:59.3 | 🤖 correction | कपड़े का काम सिर वाले दृश्य में लाओ | The cloth work is outside the head view. Please bring your hands into the middle of the head view. |
| 1:59.7 | ✋ |  | barge-in: wearer talked → assistant stopped |

## 20261209-092319-with – assistant ON – 0:33.2

Started and stopped after 33 s (setup check) – no content.

## 20261209-092430-with – assistant ON – 2:57.1

WITH stacking test: opening questions, clothes kept apart → asked + follow-up, half-folded cloth on the stack → 'wrong' + right way, object question.

**Task context (opening answers):**
- task: ओके।
- task: ओके।; ठीक है।
- items: I’ll use my hands and the clothes.
- done_state: सारा काम पूरे करने पर इन्हें अलमीरा में रखूँगा।

**Low-confidence moments:**
- [82.1–90.6 s] **placed_apart**: The folded gray and pink clothes are lying separately on the bed. → asked "ये कपड़े एक जगह रखने हैं?" → verdict **unsure**; right way: Put the folded clothes together in one place in the pack.; said: "हाँ। / इन्हें इस पैक में एक जगह ऐसे रखने का, जो ये रखे पड़े हैं। 1, 2, 3, ऐसे इस पैक में।" → low
- [141.7–149.7 s] **left_unfinished**: red checked cloth → asked "ये कपड़ा अभी ऐसे छोड़ना ठीक है?" → verdict **wrong**; right way: Fold it before putting it away.; said: "नहीं, नहीं, ऐसे रखना ठीक नहीं है। ये मैंने गलती से इसके ऊपर ऐसे रख दिया। इसे फोल्ड करके रखना।" → confirmed_wrong_with_fix

**Objects identified on request:**
- 1:32.7 "ये क्या है?" → Red checked cloth (Red and white, Partly folded and being held)

**Camera requests:** head_no_hands done (11.8 s), head_no_hands done (10.09 s)

**Conversation:**

| time | who | Hindi | English |
|---|---|---|---|
| 0:03.6 | 🤖 correction | हाथ नहीं दिख रहे। सिर थोड़ा नीचे करो। | I can't see your hands. Lower your head a little. |
| 0:15.4 | 🤖 ack | बढ़िया, धन्यवाद। | Great, thank you. |
| 0:19.1 | 👷 other | ओके। | Okay. |
| 0:19.4 | 🤖 question | आज कौन सा काम कर रहे हो? | What task are you doing today? |
| 0:19.5 | ✋ |  | barge-in: wearer talked → assistant stopped |
| 0:22.1 | 👷 other | ठीक है। | All right. |
| 0:22.9 | 🤖 ack | ठीक है, समझ गया। | Okay, got it. |
| 0:27.7 | 🤖 question | इसमें कौन कौन सी चीज़ें इस्तेमाल करोगे? | Which things will you use for it? |
| 0:31.6 | 👷 answer | उह, आज का थोड़ा जब बोल रहा हूँ, उसके लिए मैं हाथ का और कपड़ों का यूज़ ही करना है। | Uh, while I’m talking about today, I’ll just use my hands and the clothes. |
| 0:38.4 | 🤖 ack | ठीक है, समझ गया। | Okay, got it. |
| 0:42.5 | 🤖 question | काम पूरा होने पर चीज़ें कहाँ और कैसे रखोगे? | When it is done, where and how will things be kept? |
| 0:46.6 | 👷 hesitation | उह। | Uh. |
| 0:48.4 | 👷 answer | सारा काम पूरे करने पर इन्हें अलमीरा में रखूँगा। | Once all the work is done, I’ll put these in the wardrobe. |
| 0:51.9 | 🤖 ack | ठीक है, समझ गया। | Okay, got it. |
| 1:07.7 | 🤖 question | इन कपड़ों का क्या करना है? तैयार कपड़े कहाँ रखने हैं? | What are you doing with these clothes, and where should the finished ones go? |
| 1:13.2 | 👷 hesitation | उह, उह। | Uh, uh. |
| 1:15.0 | 👷 answer | तैयार कपड़ों को एक ही प्लेस पर रखना है। ये मैंने जल्दीबाज़ी में इधर रख दिया। | The finished clothes should all go in one place. I put this here in a hurry. |
| 1:21.2 | 🤖 ack | ठीक है, समझ गया। | Okay, got it. |
| 1:25.2 | 👷 other | वापस से इसे रख दिया। | I put it back again. |
| 1:28.7 | 👷 question | ये क्या है? | What is this? |
| 1:32.7 | 🤖 reply | यह लाल-सफेद चेक वाला कपड़ा है। | It is a red-and-white checked cloth. |
| 1:36.8 | 🤖 review | ये कपड़े एक जगह रखने हैं? | Should these folded clothes be kept together in one place? |
| 1:41.5 | 👷 answer | हाँ। | Yes. |
| 1:44.3 | 🤖 followup | तो सही तरीका क्या है? | Then what is the right way? |
| 1:47.8 | 👷 answer | इन्हें इस पैक में एक जगह ऐसे रखने का, जो ये रखे पड़े हैं। 1, 2, 3, ऐसे इस पैक में। | I’ll put these together in this pack, like this: one, two, three. |
| 1:57.1 | 🤖 ack | ठीक है, लिख लिया। धन्यवाद। | Okay, noted. Thank you. |
| 2:01.1 | 👷 other | और। | And. |
| 2:24.7 | 🤖 correction | हाथ नहीं दिख रहे। सिर थोड़ा नीचे करो। | I can't see your hands. Lower your head a little. |
| 2:34.8 | 🤖 ack | बढ़िया, धन्यवाद। | Great, thank you. |
| 2:38.8 | 🤖 review | ये कपड़ा अभी ऐसे छोड़ना ठीक है? | Is it right to leave this checked cloth here unfinished for now? |
| 2:42.3 | 👷 answer | नहीं, नहीं, ऐसे रखना ठीक नहीं है। ये मैंने गलती से इसके ऊपर ऐसे रख दिया। इसे फोल्ड करके रखना। | No, no, it’s not right to put it like this. I accidentally put it on top. Fold it before putting it away. |
| 2:50.4 | 🤖 ack | ठीक है, लिख लिया। धन्यवाद। | Okay, noted. Thank you. |
