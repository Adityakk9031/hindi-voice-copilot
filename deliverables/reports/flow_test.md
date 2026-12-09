# Flow test – 2026-12-09 01:21

Mode: real OpenAI for understanding + plan; speed 2.0x; cameras and scene model scripted.

## Result

- ✅ 1a. Opening questions asked in order: task → items → done_state  
  `8.1s task → 15.6s items → 23.2s done_state`
- ✅ 1b. All three opening answers saved as task context  
  `{"task": "Folding clothes", "items": "शर्ट, तौलिया, दुपट्टा और बेडशीट", "done_state": "They will stack all folded clothes on the left, one on top of another."}`
- ✅ 1c. Expectations (task plan) built from the answers  
  `{"task": "Folding clothes", "steps": ["Gather the shirt, towel, dupatta, and bedsheet.", "Lay each item flat and smooth out wrinkles.", "Fold the shirt neatly, bringing sleeves inward.", "Fold the tow`
- ✅ 1d. Nothing else asked before the opening questions finished  
  `[]`
- ✅ 2a. Looked up → 'हाथ नहीं दिख रहे…' (I can't see your hands…)  
  `said at [65.9]`
- ✅ 2b. Looked down → verified done + 'बढ़िया' (great)  
  `done after 4.02 s`
- ✅ 3a. Cloth on the floor → low confidence flagged with score < 0.4  
  `[91.73, 100.93] score 0.3`
- ✅ 3b. Asked whether it is right  
  `ये कपड़ा नीचे गिरा है, ऐसे ही रहने दें?`
- ✅ 3c. Answer 'no, it's wrong' → follow-up 'तो सही तरीका क्या है?' (then what's the right way?)  
  `तो सही तरीका क्या है?`
- ✅ 3d. Review saved: verdict wrong/hurry + right way + exact statements + span  
  `verdict=wrong right_way=Pick it up and place it on the stack on the left. statements=2 confidence=confirmed_wrong_with_fix show_span=[112.96, 132.96]`
- ✅ 4. Wrist covered → correction → uncovered → verified done  
  `said at [168.0], done after 4.04 s`
- ✅ 5. Cloth put apart on purpose → asked → 'that's right' → saved as correct, no follow-up  
  `verdict=correct confidence=confirmed_correct`
- ✅ 6. 'ये क्या है?' (what is this?) → object identified and answered  
  `ये नीली चेक वाली सूती शर्ट है।`
- ✅ 7. 'बाद में' (later) → snooze acknowledged, then silence (even with hands out of view)  
  `snoozed at 276.3; spoken after: []`
- ✅ 8. No question asked more than twice (no loops)  
  `{}`

## Conversation (session seconds)

-    8.1  🤖 [question] आज कौन सा काम कर रहे हो?  (What task are you doing today?)
-   11.3  🤖 [ack] ठीक है, समझ गया।  (Okay, got it.)
-   11.3  👷 कपड़े फोल्ड कर रहा हूँ
-   15.6  🤖 [question] इसमें कौन कौन सी चीज़ें इस्तेमाल करोगे?  (Which things will you use for it?)
-   18.8  🤖 [ack] ठीक है, समझ गया।  (Okay, got it.)
-   18.8  👷 शर्ट, तौलिया, दुपट्टा और बेडशीट
-   23.2  🤖 [question] काम पूरा होने पर चीज़ें कहाँ और कैसे रखोगे?  (When it is done, where and how will things be kept?)
-   26.4  🤖 [ack] ठीक है, समझ गया।  (Okay, got it.)
-   26.4  👷 सारे फोल्ड कपड़े बाईं तरफ एक के ऊपर एक रखूँगा
-   65.9  🤖 [correction] हाथ नहीं दिख रहे। सिर थोड़ा नीचे करो।  (I can't see your hands. Lower your head a little.)
-   69.9  🤖 [ack] बढ़िया, धन्यवाद।  (Great, thank you.)
-  101.0  🤖 [review] ये कपड़ा नीचे गिरा है, ऐसे ही रहने दें?  (A cloth fell on the floor. Should it stay there?)
-  104.2  👷 नहीं, ये गलत है, गलती से गिर गया
-  109.7  🤖 [followup] तो सही तरीका क्या है?  (Then what is the right way?)
-  113.0  👷 इसे उठा के बाईं तरफ स्टैक पे रखना है, मैं दिखाता हूँ
-  115.5  🤖 [ack] ठीक है, लिख लिया। धन्यवाद।  (Okay, noted. Thank you.)
-  168.0  🤖 [correction] कलाई वाला कैमरा ढका है। खोल दो।  (The wrist camera is covered. Uncover it.)
-  172.1  🤖 [ack] बढ़िया, धन्यवाद।  (Great, thank you.)
-  209.4  🤖 [review] ये कपड़ा अलग रखा, ये सही है?  (You kept this cloth apart. Is that right?)
-  212.6  👷 हाँ ये सही है, ये दुपट्टा अलग धोने के लिए है
-  216.7  🤖 [ack] ठीक है, लिख लिया। धन्यवाद।  (Okay, noted. Thank you.)
-  251.2  👷 ये क्या है?
-  252.2  🤖 [reply] ये नीली चेक वाली सूती शर्ट है।  (This is a blue checked cotton shirt.)
-  276.3  🤖 [snooze_ack] ठीक है, बाद में।  (Okay, later.)
-  276.3  👷 बाद में

## Saved labels

- 15.25: `{"type": "annotation", "request_id": "afd5a900", "about": "task", "question_en": "What task are you doing today?", "answer_hi": "कपड़े फोल्ड कर रहा हूँ", "answer_en": "Folding clothes", "labels": {"task": "folding clothes"}, "video_span": [0.1, 8.1], "answered_at": [10.1, 11.31], "t": 15.25}`
- 15.25: `{"type": "task_context", "key": "task", "value_en": "Folding clothes", "said_hi": "कपड़े फोल्ड कर रहा हूँ", "t": 15.25}`
- 20.86: `{"type": "task_plan", "plan": {"task": "Folding clothes", "steps": ["Sort clothes into manageable groups.", "Pick up one garment and lay it flat.", "Smooth wrinkles and align its edges.", "Fold sleeves or sides inward as appropriate.", "Fold the garment into a neat, compact shape.", "Stack folded clothes together."], "where_things_belong": ["Unfolded clothes: on a clean, flat surface.", "Folded cl`
- 22.9: `{"type": "annotation", "request_id": "10b46a6d", "about": "items", "question_en": "Which things will you use for it?", "answer_hi": "शर्ट, तौलिया, दुपट्टा और बेडशीट", "answer_en": null, "labels": {"objects": ["shirt", "towel", "dupatta", "bedsheet"]}, "video_span": [7.64, 15.64], "answered_at": [17.64, 18.84], "t": 22.9}`
- 22.9: `{"type": "task_context", "key": "items", "value_en": "शर्ट, तौलिया, दुपट्टा और बेडशीट", "said_hi": "शर्ट, तौलिया, दुपट्टा और बेडशीट", "t": 22.9}`
- 29.66: `{"type": "annotation", "request_id": "d52357cd", "about": "done_state", "question_en": "When it is done, where and how will things be kept?", "answer_hi": "सारे फोल्ड कपड़े बाईं तरफ एक के ऊपर एक रखूँगा", "answer_en": "They will stack all folded clothes on the left, one on top of another.", "labels": {"objects": ["folded clothes"], "purpose": null, "quantity": "all", "reason": null, "next_step": nu`
- 29.66: `{"type": "task_context", "key": "done_state", "value_en": "They will stack all folded clothes on the left, one on top of another.", "said_hi": "सारे फोल्ड कपड़े बाईं तरफ एक के ऊपर एक रखूँगा", "t": 29.66}`
- 34.98: `{"type": "task_plan", "plan": {"task": "Folding clothes", "steps": ["Gather the shirt, towel, dupatta, and bedsheet.", "Lay each item flat and smooth out wrinkles.", "Fold the shirt neatly, bringing sleeves inward.", "Fold the towel into a compact rectangle.", "Fold the dupatta lengthwise, then into a neat rectangle.", "Fold the bedsheet into a manageable rectangle."], "where_things_belong": ["Shi`
- 69.88: `{"type": "request_done", "request_id": "74ed7d7a", "code": "head_no_hands", "kind": "correction", "verify": "hands_visible:head", "seconds_to_outcome": 4.02, "attempts": 1, "t": 69.88}`
- 100.93: `{"type": "low_confidence", "code": "hygiene_safety", "what_en": "A cloth was dropped on the floor and left there", "video_span": [91.73, 100.93], "step_confidence": 0.3, "t": 100.93}`
- 115.48: `{"type": "review", "request_id": "bdfe02ec", "code": "hygiene_safety", "doubt_en": "A cloth was dropped on the floor and left there", "video_span": [91.73, 100.93], "flagged_at": 100.93, "confidence": "confirmed_wrong_with_fix", "asked_hi": "ये कपड़ा नीचे गिरा है, ऐसे ही रहने दें?", "asked_en": "A cloth fell on the floor. Should it stay there?", "statements": [{"t": [103.03, 104.24], "asked_en": "`
- 172.08: `{"type": "request_done", "request_id": "4311f416", "code": "wrist_blocked", "kind": "correction", "verify": "clear:wrist", "seconds_to_outcome": 4.04, "attempts": 1, "t": 172.08}`
- 209.04: `{"type": "low_confidence", "code": "placed_apart", "what_en": "One folded cloth was put far from the stack on the left", "video_span": [199.84, 209.04], "step_confidence": 0.35, "t": 209.04}`
- 216.65: `{"type": "review", "request_id": "aba315ec", "code": "placed_apart", "doubt_en": "One folded cloth was put far from the stack on the left", "video_span": [199.84, 209.04], "flagged_at": 209.04, "confidence": "confirmed_correct", "asked_hi": "ये कपड़ा अलग रखा, ये सही है?", "asked_en": "You kept this cloth apart. Is that right?", "statements": [{"t": [211.38, 212.58], "asked_en": "You kept this clot`
- 252.24: `{"type": "object_identified", "object": {"name": "blue checked cotton shirt", "kind": "shirt", "colour": "blue", "pattern_material": "checked cotton", "state": "half-folded", "which_hand": "right", "confidence": "high"}, "asked_hi": "ये क्या है?", "video_span": [248.03, 251.24], "confidence": "high", "t": 252.24}`
