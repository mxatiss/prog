# Dzīvības spēle

Matīss Piļāns · Konveja šūnu automāta simulācija ar Python un Tkinter.

## Ko programma dara

Dzīva šūna izdzīvo, ja tai ir divi vai trīs dzīvi kaimiņi. Tukšā vietā rodas dzīva šūna, ja kaimiņu ir tieši trīs. Pārējās šūnas iet bojā vai paliek tukšas. Režģim nav malu, un vienas paaudzes izmaiņas aprēķina vienlaicīgi.

- Ar peli var zīmēt un dzēst šūnas. Turot **Shift**, zīmēšanas rīks īslaicīgi dzēš.
- Var ievietot vienu no sešām gatavām figūrām vai aizpildīt laukumu pēc nejaušības principa ar izvēlētu blīvumu.
- Var palaist simulāciju, mainīt ātrumu, pāriet vienu paaudzi uz priekšu vai atgriezties līdz 64 saglabātām paaudzēm atpakaļ. Pēc šūnu rediģēšanas iepriekšējā vēsture tiek atiestatīta. Automātiskā simulācija apstājas, ja kolonija izzūd vai vairs nemainās.
- Saskarne rāda dzīvo, jaundzimušo un mirušo šūnu skaitu, kā arī populācijas izmaiņu līkni. Ar peles ritenīti var tuvināt izvēlēto vietu, bet ar labo peles pogu un vilkšanu pārvietot skatu.

## Izstrādes posmi

1. Vispirms izveidoju šūnu modeli. Tas glabā tikai dzīvo šūnu koordinātas, tāpēc simulācijai nav vajadzīgs fiksēta lieluma laukums. Pirmos noteikumu testus balstīju uz nekustīgu bloku un divu paaudžu oscilatoru.
2. Pievienoju Tkinter laukumu. Sākumā šūnas varēja uzzīmēt ar klikšķi, pēc tam pievienoju vilkšanu bez izlaistām šūnām, dzēšanu, tuvināšanu un skata pārvietošanu.
3. Pievienoju simulācijas vadību un figūras. Atgriešanās iepriekšējā paaudzē prasīja saglabāt ne tikai šūnu koordinātas, bet arī paaudzes numuru un jaundzimušās šūnas.
4. Iekārtoju saskarni ap vienu lielu režģi un blakus novietoju statistiku un rīkus. Pārbaudīju, ka uz tumšā fona ir salasāmi arī ievades lauki un izvēlnes.

## Palaišana

No repozitorija saknes. Vajadzīgs Python 3.8 vai jaunāks ar Tkinter.

```sh
python life/matiss_pilans/game_of_life.py
python -m unittest discover -s life/matiss_pilans
```

## Ekrānattēli

**Gosper glider gun pēc vairākām paaudzēm.** Persiku krāsā ir šūnas, kas radušās pēdējā paaudzē.

![Simulācija un populācijas izmaiņas](screenshots/01-simulacija.png)

**Gatavu figūru ievietošana.** Laukumā jau ir Pulsar, bet iezīmētais Glider parāda nākamās figūras atrašanās vietu.

![Pulsar un Glider priekšskatījums](screenshots/02-figuras.png)
