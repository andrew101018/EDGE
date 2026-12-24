# Film 29 — names list for the two-engine gate

Every proper noun that is spoken aloud in the twenty-two beats, the beat it appears in, and the reference
spelling. Two engines must agree on each before the render is accepted; the ones marked RISK are the
transliterations that have historically come back wrong.

| name (as written) | reference | beats | risk |
|---|---|---|---|
| صلاح | Mohamed Salah | 4, 5, 9, 13 |  |
| الجاباسكي | Mohamed El Shenawy / Gabaski (the keeper nickname) — transliterated «الجاباسكي» | 10, 18, 21 | RISK |
| نجادو | Ngadeu-Ngadjui (Cameroon) | 9 | RISK |
| جويت | Gouet (Cameroon) | 9 | RISK |
| موكودي | Moukoudi (Cameroon) | 10 | RISK |
| سيليكي | Lea Siliki (Cameroon) | 10 | RISK |
| نجي | N'Jie (Cameroon) | 10 | RISK |
| كيروش | Queiroz (Egypt coach) | 14 | RISK |
| جومعة | Gomaa (Egypt staff) | 14 | RISK |
| ماني | Sadio Mané (Senegal) | 19 |  |
| الكاميرون | Cameroon | 1, 7, 9, 10, 11, 12, 22 |  |
| السنغال | Senegal | 1, 15, 16, 19, 22 |  |
| السودان | Sudan | 2, 6 |  |
| ياوندي | Yaoundé | 1 |  |
| غينيا الاستوائية | Equatorial Guinea | 15 |  |
| بوركينا فاسو | Burkina Faso | 15 |  |

## Language

All twenty-two beats are **Egyptian colloquial Arabic**, spoken. There is no English sentence, word or
abbreviation anywhere in the narration — the only Latin-derived items are the transliterated names above,
and they are written in Arabic script in the text. So the English checkpoint does not need a probe beat.
Numbers are written as Arabic words throughout (مية وعشرين، تلاتة من أربعة، الدقيقة السابعة); there are no
digits of either kind in the narration, by design.

## Ids

The ids are `B01` to `B22`, one file each in `vo_text/`, and the same ids are in `beats.tsv`. The build keys
its durations by the plain beat number (1..22), so a returned file must be named `B<nn>` and the measured
duration must land in `durations.json` as `{"<nn>": seconds}`. Nothing is derived or renumbered: the
voice lane returns `B01..B22`, the build consumes 1..22.
