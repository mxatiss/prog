# Slate Five

Matīsa Piļāna piecu rindā bots un spēle cilvēkam pret botu. Laukums ir 15 × 15, un partijā izmanto Swap2 atklātni.

## Palaišana

No repozitorija saknes:

```sh
cd studenti/matiss_pilans
python gui.py
```

Vajadzīgs Python 3.10 vai jaunāks ar Tkinter. Izvēlies pretinieku un to, kurš sāk atklātni, tad spied **Jauna spēle**. Lai liktu figūru, klikšķini uz krustpunkta. Ar tastatūru laukumu izvēlas ar **Tab**, kursoru pārvieto ar bulttaustiņiem un figūru novieto ar **Enter** vai atstarpes taustiņu. Piecu figūru līnija noslēdz partiju, arī tad, ja līnija ir garāka par piecām figūrām.

## Turnīrs

Kursa turnīrs no repozitorija saknes automātiski atrod `studenti/matiss_pilans/bot.py`. Bots vispirms meklē tūlītēju uzvaru un pretinieka obligāto bloķējamo gājienu. Pārējos gājienus sarindo pēc iespējamiem uzbrukumiem un aizsardzības, tad analizē pretinieka atbildes. Meklēšanai paredzētas līdz 0,68 sekundēm, lai saglabātu rezervi līdz turnīra vienas sekundes limitam.

Swap2 atklātnē Slate Five salīdzina abu krāsu pozīcijas. Ja krāsu priekšrocība ir maza, bots izvērtē, vai līdzsvarot laukumu ar divām papildu figūrām. Pamatspēli pēc krāsu sadales vienmēr sāk baltie.

```sh
python -m unittest discover -s studenti/matiss_pilans
```

Iepriekšējo komandu izpilda no repozitorija saknes.
