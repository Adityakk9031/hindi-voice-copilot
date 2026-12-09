# Recording comparison

Generated 2026-12-09 09:40

| metric | 20261208-113643-without | 20261208-225958-without | 20261208-230520-with | 20261208-232902-with | 20261209-092430-with |
|---|---|---|---|---|---|
| assistant on | False | False | True | True | True |
| duration (min) | 1.0 | 1.5 | 2.9 | 3.0 | 3.0 |
| head usable % | 17.3 | 27.7 | 28.6 | 27.7 | 17.3 |
| wrist usable % | 52.5 | 34.2 | 34.1 | 35.1 | 67.4 |
| both cameras usable % | 10.6 | 11.2 | 9.2 | 10.2 | 12.9 |
| hands visible in head cam % | 18.4 | 28.7 | 29.3 | 30.1 | 17.5 |
| wrist blocked % | 0.5 | 1.4 | 0.9 | 1.2 | 0.7 |
| longest bad head stretch (s) | 24 | 14 | 32 | 24 | 35 |
| problems started | 4 | 9 | 10 | 14 | 12 |
| seconds with a problem | 33.1 | 45.9 | 106.2 | 112.1 | 113.4 |
| requests done / failed | 0 / 0 | 0 / 0 | 1 / 1 | 1 / 0 | 2 / 0 |
| median seconds to fix | – | – | 14.3 | 2.8 | 10.9 |
| questions answered / not | 0 / 0 | 0 / 0 | 3 / 0 | 5 / 0 | 7 / 0 |
| labels from wearer (annotations) | 0 | 0 | 3 | 3 | 4 |
| low-confidence moments flagged | 0 | 0 | 0 | 2 | 2 |
| …resolved by the wearer (verdict given) | 0 | 0 | 0 | 1 | 2 |
| …with the right way recorded | 0 | 0 | 0 | 1 | 2 |
| average step confidence (0–1) | – | – | 0.8 | 0.5 | 0.7 |
| moments scored below 0.4 | – | – | 0 | 5 | 2 |
| objects identified on request | 0 | 0 | 1 | 0 | 1 |
| phone drop-outs | 0 | 0 | 0 | 0 | 0 |
| barge-ins handled | 0 | 0 | 3 | 2 | 1 |
| vision latency p50 (s) | – | – | 4.2 | 5.4 | 4.1 |
| understanding latency p50 (s) | – | – | 1.9 | 1.9 | 1.6 |

## 20261208-113643-without

Problem seconds by type: {"head_no_hands": 33}

## 20261208-225958-without

Problem seconds by type: {"head_no_hands": 33, "wrist_blurry": 13}

## 20261208-230520-with

Problem seconds by type: {"head_no_hands": 68, "wrist_blurry": 38}

Labels gained from the wearer:
- [0.19, 8.19]: task → I am folding the cloth.
- [12.98, 20.98]: items → उह,
- [28.81, 36.81]: done_state → इन्हें शेल्फ में रखूँगा।

Task context from the wearer (opening questions):
- task: I’m gathering up the cloth.
- items: उह,
- done_state: इन्हें शेल्फ में रखूँगा।

Expectations the assistant built from those answers:
- steps: Gather the cloth from where it is lying.; Check that all pieces have been collected.; Carry the cloth to the shelf.; Place it neatly on the shelf.
- where things belong: gathered cloth: on the shelf
- done right looks like: All intended cloth has been collected.; The cloth is neatly placed on the shelf.
- watch for: Cloth left behind.; Cloth dropped while carrying.; Cloth left untidy or not put on the shelf.

Step confidence over time (t s: score): 10: 0.5, 20: 0.6, 30: 0.9, 40: 0.8, 51: 0.9, 63: 0.6, 73: 0.8, 83: 0.9, 93: 0.8, 106: 0.8, 116: 0.8, 127: 0.8, 131: 0.8, 142: 0.8, 153: 0.9, 160: 0.8, 172: 0.6

## 20261208-232902-with

Problem seconds by type: {"head_no_hands": 67, "wrist_blurry": 45}

Labels gained from the wearer:
- [0.01, 8.01]: task → आज मैं कपड़े चकोत रहा हूँ।
- [10.31, 18.31]: items → बेसिकली तो हैंड्स और शेल्फ का यूज़ करूँगा। ये बाद में। पहले कपड़े तो चकोत लो।
- [27.13, 35.13]: done_state → They will put the clothes on a shelf, in one place.

Task context from the wearer (opening questions):
- task: आज मैं कपड़े चकोत रहा हूँ।
- items: बेसिकली तो हैंड्स और शेल्फ का यूज़ करूँगा। ये बाद में।; पहले कपड़े तो चकोत लो।
- done_state: They will put the clothes on a shelf, in one place.

Expectations the assistant built from those answers:
- steps: Gather the clothes to be sorted.; Separate them into sensible groups, such as by type or owner.; Fold each item neatly.; Place the folded clothes together on the shelf.
- where things belong: clothes: folded together in one place on the shelf
- done right looks like: Clothes are folded into manageable stacks.; All clothes are together on the shelf.; The stack is stable and not hanging over the shelf edge.
- watch for: Clothes left unsorted or unfolded.; Items dropped or left elsewhere.; A stack that is unstable or blocks access to the shelf.

Step confidence over time (t s: score): 7: 0.5, 17: 0.6, 28: 0.6, 39: 0.6, 49: 0.6, 61: 0.6, 71: 0.2, 83: 0.25, 93: 0.6, 105: 0.3, 117: 0.5, 128: 0.6, 140: 0.5, 150: 0.8, 162: 0.3, 174: 0.3

Low-confidence moments and what the wearer said:
- [55.12, 71.29] hygiene_safety: The pink patterned garment is on the floor. → **wrong**; reason: It fell by accident; right way: Pick it up and put it back on the shelf. (said: "नहीं, वो गलती से गिर गया। / सही तरीका है इसे उठा के वापस मैं चकोत के वापस रख दूँगा।") → confirmed_wrong_with_fix
- [152.03, 162.32] placed_apart: The folded pink garment is lying apart from the other clothes on the bed. → **None** (said: "") → low

## 20261209-092430-with

Problem seconds by type: {"head_no_hands": 108, "too_fast": 5}

Labels gained from the wearer:
- [11.44, 19.44]: task → ओके। ठीक है।
- [19.73, 27.73]: items → I’ll use my hands and the clothes.
- [34.54, 42.54]: done_state → सारा काम पूरे करने पर इन्हें अलमीरा में रखूँगा।
- [59.68, 67.68]: clothing_task → तैयार कपड़ों को एक ही प्लेस पर रखना है। ये मैंने जल्दीबाज़ी में इधर रख दिया।

Task context from the wearer (opening questions):
- task: ओके।; ठीक है।
- items: I’ll use my hands and the clothes.
- done_state: सारा काम पूरे करने पर इन्हें अलमीरा में रखूँगा।

Expectations the assistant built from those answers:
- steps: Gather the clothes to be put away.; Fold each item neatly by hand.; Place the folded clothes in the wardrobe.
- where things belong: Clothes: start in the laundry or sorting area.; Folded clothes: end inside the wardrobe.
- done right looks like: All clothes are folded neatly.; All folded clothes are put inside the wardrobe.; No clothes are left scattered outside.
- watch for: Clothes left unfolded or unfinished.; Clothes dropped or left outside the wardrobe.; Wardrobe left open after putting clothes away.

Step confidence over time (t s: score): 7: 0.6, 18: 0.6, 28: 0.6, 38: 0.8, 48: 0.6, 58: 0.6, 69: 0.8, 80: 0.6, 91: 0.3, 100: 0.8, 110: 0.6, 120: 0.8, 129: 0.8, 140: 0.8, 150: 0.3, 159: 0.8, 169: 0.8

Low-confidence moments and what the wearer said:
- [82.14, 90.56] placed_apart: The folded gray and pink clothes are lying separately on the bed. → **unsure**; right way: Put the folded clothes together in one place in the pack. (said: "हाँ। / इन्हें इस पैक में एक जगह ऐसे रखने का, जो ये रखे पड़े हैं। 1, 2, 3, ऐसे इस पैक में। / और।") → low
- [141.67, 149.74] left_unfinished: red checked cloth → **wrong**; reason: Accidentally placed it on top of another cloth.; right way: Fold it before putting it away. (said: "नहीं, नहीं, ऐसे रखना ठीक नहीं है। ये मैंने गलती से इसके ऊपर ऐसे रख दिया। इसे फोल्ड करके रखना।") → confirmed_wrong_with_fix
