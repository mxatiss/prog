# Circuit Q

Čūskas aģents, kas apgūst gājienus ar Q tabulu kursa kopīgajā vidē. Treniņam izmantotas 6 000 spēles katram eksperimentam. Modeļa izvēlei lietotas sēklas 420–431. Gala salīdzinājumam lietotas turnīra sēklas 42–61, kuras treniņā un modeļa izvēlē neizmantoju.

| Eksperiments | Validācijā vidēji āboli 1.–3. kartē |
|---|---:|
| Bāzes Q tabula, 11 pazīmes | 11,92 |
| Relatīvas pazīmes | 11,14 |
| Treniņš vairākās kartēs | 7,78 |
| Divu soļu pazīmes | 7,92 |
| Tuvuma signāls treniņa atalgojumā | **15,67** |

| Gala pārbaude | Nejaušs | Bāze | Labākais |
|---|---:|---:|---:|
| 1. karte | 0,00 | 20,35 | 18,95 |
| 2. karte | 0,00 | 9,15 | 16,55 |
| 3. karte | 0,05 | 2,30 | 3,75 |
| 4. karte | 0,15 | 0,85 | 3,05 |
| 5. karte | 0,00 | 0,65 | 0,40 |
| Sava karte, izmantota tikai vērtēšanai | 0,00 | 2,70 | 7,40 |

Tuvuma signāls tiek lietots tikai Q vērtību atjaunināšanā treniņā. Turnīrā aģents izvēlas darbību pēc iemācītās tabulas. Bāzes pazīmes neraksturo ejas aiz šķēršļiem, ko labi parāda rezultāta kritums pēc pirmās kartes. Papildu pazīmes un blīvāks atalgojums uzlaboja vairākas kartes, bet serpentīnā aģents joprojām nonāk strupceļos un riņķo.

[Grafiskā atskaite](report/report.html) parāda mācīšanās līkni, 10/100/1000 spēļu salīdzinājumu, rezultātus visās kartēs un nāves iemeslus un vietas.

```sh
python -m pip install -r snake/matiss_pilans/requirements.txt
python snake/matiss_pilans/live.py
python snake/matiss_pilans/train.py
```

Demonstrācijai vajadzīgs Tkinter. Turnīram pietiek ar Python standarta bibliotēku un jau saglabāto `q_table.json`.
