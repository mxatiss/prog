# Felt21

Matīsa Piļāna Blackjack bots un treniņgalds.

## Palaišana

No repozitorija saknes:

```sh
python blackjack/matiss_pilans/play.py
```

Treniņgalds atveras pārlūkā. Ja logs neatveras automātiski, atver terminālī norādīto adresi. Spēle sākas ar 1 000 žetoniem, un poga **Ieteikt** parāda, kādu likmi vai gājienu izvēlētos bots.

Spēli vari vadīt ar pogām vai tastatūru. **H** ņem kārti, **S** stājas, **D** dubulto likmi, **P** dala roku. Palaišanai pietiek ar Python 3.9 vai jaunāku versiju.

## Turnīrs

`blackjack/tournament.py` automātiski ielādē `bot.py` ar nosaukumu **Felt21**.

Bots no redzētajām kārtīm aprēķina, kuras vēl ir kurpē. Tas salīdzina atļauto gājienu paredzamo rezultātu, ņemot vērā dīlera noslēptās kārts varbūtības un apstāšanos pie 17. Lai saglabātu īsu izpildes laiku, pēc pirmās kārts izvilkšanas turpmākajiem spēlētāja gājieniem izmanto fiksētas varbūtības. Likme sākas no 10 žetoniem un palielinās, ja kāršu sastāvs dod pozitīvu paredzamo atdevi. Bots, kad atlikums to atļauj, atstāj žetonus arī dalīšanai un dubultošanai.

## Pārbaudes

```sh
python -m unittest discover -s blackjack/matiss_pilans
```
