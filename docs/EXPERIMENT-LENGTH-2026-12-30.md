# تجربة الطول — ١٢ قطعة على ٣ أيام (main, 28 Dec 13:40)

Design: 6 subjects x (13 s + 25-30 s), same day, same slots, ONE recording per subject.
Lines 1-3 = a complete story in ~12 s; lines 4-7 extend to ~26 s.
**The short is cut out of the long, not built beside it** (`-ss 0 -t <cut> -c copy`), so the first
13 s are the same bytes, not the same picture. `paircheck.py` verifies it: 4 frames + 2 audio
slices per pair, md5, no tolerance. State: PAIRCHECK PASS 6/6 on placeholder timing (28 Dec 14:25).
The audio half of that check is trivial until the real clips land: placeholder audio is silence.

Voice budget: 42 clips, 131 min of lane time. Rate measured by the lane: 10-15 printed chars/s,
so lines were lengthened to a 48.9-char mean (was 39.7) to land 25-27 s for seven lines.

Days: 30 Dec, 31 Dec, 1 Jan (fallback 1, 2, 3 Jan). The experiment replaces the daily short; it never runs on top of it.

| subject | long (placeholder) | short (cut) | cut at |
|---|---|---|---|
| s1a | 23.33 | 10.03 | 9.94 |
| s1b | 23.63 | 10.30 | 10.23 |
| s2a | 22.47 | 9.03 | 8.94 |
| s2b | 22.30 | 8.73 | 8.66 |
| s3a | 22.57 | 9.67 | 9.57 |
| s3b | 21.97 | 9.53 | 9.45 |

## Day 1 - 30 Dec
### 1a. نيوزيلندا ١-٣ مصر (21 Jun 2026, WC group G, Vancouver)
1. نِيوزِيلَنْدا وَمَصْر، وَمَصْر كَانِتْ مُتَأَخْرَة فِي الشَّوْطِ الأَوَّل بِهَدَف.
2. وَقَلَبْتْهَا فِي الشَّوْطِ التَّانِي، وَكَسْبِت تْلَاتَة-وَاحِد فِي مَوْنْدْيَال أَلْفِين وَسِتَّة وَعِشْرِين.
3. أَوَّل فَوْز لِمَصْر فِي كَأْسِ العَالَم فِي التَّارِيخ كُلُّه، وَاتْحَقَّق فِي كَنَدَا.
4. سُورْمَان جَاب لِنِيوزِيلَنْدا فِي الدَّقِيقَة خَمْسْتاشَر، وَمَصْر كَانِتْ مُتَأَخْرَة.
5. وَزِيكُو تَعَادَل فِي تَمَانْيَة وَخَمْسِين، وَالنَّتِيجَة بَقِت وَاحِد-وَاحِد.
6. وَصَلَاح جَاب التَّانِي فِي سَبْعَة وَسِتِّين، وَصَنَع التَّالِت لِتْرِيزِيجِيه فِي اتْنِين وَتْمَانِين.
7. وَالفَوْز دَه خَلَّى مَصْر فِي صَدَارَة المَجْمُوعَة السَّابِعَة قَبْل الجَوْلَة الأَخِيرَة.
Source: FIFA match report + match centre 400021480; BBC Arabic live; Al Jazeera. Surman 15, Zico 58, Salah 67, Treuget 82 assist Salah; Egypt top of Group G.

### 1b. A1 — الحضري، أكبر لاعب في تاريخ المونديال (25 Jun 2018, Volgograd)
1. الحَضْرِي وَقَف فِي جُون مَصْر فِي مَوْنْدْيَال رُوسْيَا، فِي آخِر مَاتْش فِي المَجْمُوعَة.
2. وَكَان عِنْده خَمْسَة وَأَرْبَعِين سَنَة، وَمِيّة وَوَاحِد وَسِتِّين يَوْم بِالظَّبْط.
3. أَكْبَر لَاعِب لَعِب فِي كَأْس العَالَم فِي التَّارِيخ كُلُّه، لِحَدّ دِلْوَقْتِي.
4. المَاتْش كَان قُدَّام السَّعُودِيّة، فِي فُولْغُوغْرَاد، فِي يُونْيُو أَلْفِين وَتَمَانْيَة عَشَر.
5. وَفِي الدَّقِيقَة تِسْعَة وَتْلَاتِين، صَدّ بِلِنْتِي فَهْد المَوْلِد بِيَمِينه.
6. طَار عَلَى يَمِينه، وَوَصْلَهَا بِأَطْرَاف صَوَابِعُه، وَحَطَّهَا عَلَى العَارِضَة.
7. وَمَصْر خَسْرِت المَاتْش اتْنِين-وَاحِد، بَس الرَّقَم الكَبِير فَضِل لِيه لِوَحْدُه.
Source: FIFA "Age-defying El Hadary" (9 Sep 2024): 45y161d, Volgograd, penalty save from Fahd Al-Muwallad, Egypt lost 2-1. AP: he saved one penalty. SCMP 26 Jun 2018: 39th minute, flew to his right, fingertips onto the crossbar. No «first African» claim: FIFA says first African, Scroll.in says first African goalkeeper - one strong source plus one secondary is not two.

## Day 2 - 31 Dec
### 2a. بيراميدز ٢-١ صن داونز (1 Jun 2025, CAF CL final 2nd leg, Cairo)
1. بِيرَامِيدْز وَصِن دَاوْنْز، إِيَاب نِهَائِي دَوْرِي أَبْطَال أَفْرِيقْيَا فِي القَاهِرَة.
2. بِيرَامِيدْز كَسِب المَاتْش اتْنِين-وَاحِد، وَأَوَّل لَقَب أَفْرِيقِي فِي تَارِيخ النَّادِي.
3. وَالذَّهَاب فِي جَنُوب أَفْرِيقْيَا كَان خَلَّص وَاحِد-وَاحِد، فَالمَجْمُوع تْلَاتَة-اتْنِين.
4. مَايِيلِي جَاب الأَوَّل لِبِيرَامِيدْز فِي الدَّقِيقَة تْلَاتَة وَعِشْرِين، وَالمَلْعَب وِلِع.
5. وَأَحْمَد سَامِي جَاب التَّانِي فِي سِتَّة وَخَمْسِين، وَالنَّتِيجَة اتْطَمْنِت.
6. وَصِن دَاوْنْز جَاب هَدَف فِي خَمْسَة وَسَبْعِين، وَرَجَّع المَاتْش مَفْتُوح مِنْ تَانِي.
7. بَس بِيرَامِيدْز صَمَد، وَبَقَى رَابِع نَادِي مَصْرِي يِكْسَب البَطُولَة.
Source: 365scores (Mayele 23, Ahmed Samy 56, Rayners 75); Al Jazeera / BBC (2-1, first leg 1-1 in South Africa, aggregate 3-2, first title, fourth Egyptian club).

### 2b. غانا ٠-١ مصر — سابع كأس وتالتة ورا بعض (31 Jan 2010, Luanda)
1. غَانَا وَمَصْر، نِهَائِي كَأْس أُمَم أَفْرِيقْيَا سَنَة أَلْفِين وَعَشَرَة فِي أَنْجُولَا.
2. وَاحِد-صِفْر لِمَصْر، بِهَدَف جِدُّو البَدِيل فِي الدَّقِيقَة خَمْسَة وَتْمَانِين.
3. وَالكَأْس دِي كَانِت السَّابِعَة لِمَصْر، وَتَالْتَة وَاحِدَة وَرَا بَعْض.
4. المَاتْش كَان صِفْر-صِفْر لِحَدّ خَمْسَة وَتْمَانِين، وَرَايِح لِلْوَقْت الإِضَافِي.
5. وَجِدُّو دَخَل بَدِيل فِي الشَّوْط التَّانِي، وَكَان هُوَّ اللي كَسَر التَّعَادُل.
6. وَقَبْلِهَا أَلْفِين وَسِتَّة وَأَلْفِين وَتَمَانْيَة، مَصْر كَسْبِت الاتْنِين كَمَان.
7. وَبِكِدَه مَصْر بَقِت أَكْثَر مُنْتَخَب فِي أَفْرِيقْيَا عِنْده كُؤُوس أُمَم.
Source: BBC 31 Jan 2010 (Gedo 85, record seventh title, Angola).

## Day 3 - 1 Jan
### 3a. الأرجنتين ٣-٢ مصر (7 Jul 2026, WC R16, Atlanta) — no scorer name anywhere
1. الأَرْجَنْتِين وَمَصْر، دَوْر السِّتَّة عَشَر فِي مَوْنْدْيَال أَلْفِين وَسِتَّة وَعِشْرِين.
2. مَصْر كَانِت مُتَقَدْمَة اتْنِين-صِفْر، وَدَه كَان مُفَاجْأَة المَاتْش.
3. وَالأَرْجَنْتِين قَلَبْتْهَا فِي آخِر عَشَر دَقَايِق، وَكَسْبِت تْلَاتَة-اتْنِين.
4. مَصْر جَابِت الأَوَّل فِي أَوَّل رُبْع سَاعَة، وَالمَلْعَب كَان فِي أَتْلَانْتَا.
5. وَزِيكُو جَاب التَّانِي فِي سَبْعَة وَسِتِّين، وَمَصْر كَانِت قَرِيبَة.
6. وَرُومِيرُو رَد فِي تِسْعَة وَسَبْعِين، وَمِيسِي جَاب التَّعَادُل فِي تْلَاتَة وَتْمَانِين.
7. وَإِنْزُو فِرْنَانْدِيز حَسَمْهَا فِي الوَقْت البَدَل الضَّايِع، وَمَصْر خَرَجِت.
Source: FIFA, EFA, Sofascore (Romero 79, Messi 83, Enzo 90+2, Zico 67, first goal 15). Egypt's first scorer disputed FIFA/Sofascore (Yasser Ibrahim) vs beIN (Yasser Elhanafi): the name stays off every card and out of every line.

### 3b. مصر رابعة على العالم ١٩٢٨ (Amsterdam)
1. أُولِمْبِيَاد أَمْسْتِرْدَام، سَنَة أَلْف وَتُسْعُمِيَّة وَتْمَانِين، وَمَصْر كَانِت هِنَاك.
2. مَصْر وَصْلِت لِلدَّوْر الأَخِير فِي البَطُولَة، وَخَلَّصِت رَابِعَة عَلَى العَالَم.
3. وَفِي الطَّرِيق كَسْبِت تُرْكِيَا سَبْعَة-وَاحِد، وَالنَّتِيجَة دِي لِسَّه بِتِتْحِكِي.
4. الشَّوْط الأَوَّل مَعَ تُرْكِيَا خَلَّص اتْنِين-صِفْر، وَالخَمْسَة البَاقْيِين جُم بَعْدِين.
5. وَبَعْدِيهَا كَسْبِت البُرْتُغَال اتْنِين-وَاحِد، بِهَدَفِين لِمُخْتَار وَرِيَاض.
6. وَفِي نِصْف النِّهَائِي، مَصْر خَرَجِت مِنَ الأَرْجَنْتِين، وَمَاوَصْلِتْش لِلنِّهَائِي.
7. وَفِي مَاتْش البُرُونْزِيَّة، إِيطَالْيَا كَسْبِت حِدَاشَر-تْلَاتَة، وَمَصْر خَلَّصِت رَابِعَة.
Source: FIFA bronze match 9 Jun 1928 (Italy 11-3); RSSSF (Egypt 7-1 Turkey, HT 2-0; Egypt 2-1 Portugal, Mokhtar 15, Riad 48); final standings 4th.

## Card plan
- Short: cards 1-2 only (the ones the first three lines carry). Long: cards 1-4.
- Cards 1-2 are the same file in both cuts because the short is a cut of the long.
- Arabic-Indic digits in Naskh only; scores Latin; 12 percent drift on every card.
- Argentina: no name on any card.
- Design note for AFTER the experiment (main, 28 Dec 14:05): card and caption currently say the same thing;
  the split to adopt later is card = the number, caption = what the number means. Not applied mid-test.

## Build
- `/home/sandbox/edge-builds/exp/build_exp.py` — one P entry per subject; build() renders the long, cut_short() cuts the short.
- `/home/sandbox/edge-builds/exp/paircheck.py` — frames at 0.3/2/5/8 s + audio 0.3-0.8 and 2.0-2.5 s, md5 both cuts.
- Card encodes carry seeded grain (`noise=alls=5:allf=t+u:all_seed=7`); without the seed two builds of the same card differ at grain level and no md5 check can hold.
