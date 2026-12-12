# Ceļa zīmju atpazīšana

Pašapmācīts CNN 43 GTSRB klasēm. Izmantoju kursa datu ielādētāju un sadali pa fotografēšanas sērijām ar `seed=42`, lai gandrīz vienādi vienas zīmes kadri nenonāktu gan treniņā, gan validācijā. Gala testā mērīju tikai jau atlasīto modeli.

| Pilna datu apjoma eksperiments | Labākā validācijas precizitāte |
|---|---:|
| Bāze, divi konvolūciju slāņi | 74,80% |
| + zīmes izgriešana pēc ROI | 85,81% |
| + BatchNorm | 92,99% |
| + augmentācija, trešais slānis un Dropout | 97,54% |

Pēdējam variantam pagarināju treniņu līdz 13 epohām un pēc validācijas atlasīju 12. epohas kontrolpunktu. Gala tests uz 12 630 attēliem deva **98,46% precizitāti** un **0,9719 macro F1**. Biežākā klašu kļūda bija bīstams pagrieziens pa kreisi, kas 24 reizēs sajaukts ar slidenu ceļu. Trīs pārliecinošākās kļūdas saistītas ar tumšiem ātruma ierobežojuma cipariem vai grūti atšķiramu simbolu trijstūra iekšpusē.

[Grafiskā atskaite](report/report.html) ietver klašu piemērus, treniņa līknes, testa prognozes, 43 × 43 matricu, pirmā konvolūciju slāņa aktivizācijas un kļūdu piemērus.

No repozitorija saknes:

```sh
python -m pip install -r signs/matiss_pilans/requirements.txt
python signs/matiss_pilans/live.py
python signs/matiss_pilans/train.py
python signs/matiss_pilans/evaluate.py
```

Demonstrācijā vajadzīgs Tkinter. Tā izmanto katru astoto treniņa attēlu un četras epohas. Pilnajā treniņā atskaite saglabā skaitļus atsevišķi. Dati un uztrenētā modeļa svari paliek lokāli. Šis ir attēlu klasifikācijas mācību projekts.
