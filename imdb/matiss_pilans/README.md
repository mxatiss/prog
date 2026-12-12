# IMDB sentimenta analīze

No 25 000 treniņa atsauksmēm apmācīts angļu valodas klasifikators un pārbaudīts uz 25 000 oficiālajām testa atsauksmēm. Modeli un parametrus izvēlējos pēc F1 rādītāja treniņa datu 20% validācijas izlasē ar `seed=42`.

| Variants | Validācijas Accuracy | Validācijas F1 |
|---|---:|---:|
| Bāze, 20 000 vienvārdu pazīmju | 88,58% | 0,8863 |
| Vienvārdi un vārdu pāri, 50 000 pazīmju | 89,68% | 0,8977 |
| Plašāka vārdnīca, līdz 120 000 pazīmju | **89,86%** | **0,8993** |
| Stopvārdu filtrs, saglabājot noliegumu | 89,28% | 0,8941 |
| Multinomial Naive Bayes | 87,72% | 0,8767 |

Oficiālajā testā bāzes rezultāts bija **88,54%**, izvēlētajam loģistiskās regresijas modelim **90,63%** un **F1 0,9064**. Vārdu pāri palīdz atšķirt atsevišķu pozitīvu vārdu no nolieguma. Plašāka vārdnīca saglabāja vairāk šādu pāru. Stopvārdu filtrs validācijā samazināja rezultātu, lai arī izņēmumos paturēju noliegumus. Skat. [grafisko atskaiti](report/report.html), tostarp trīs pārliecinošākās kļūdas un vārdu svaru izcēlumus.

No repozitorija saknes:

```sh
python -m pip install -r imdb/matiss_pilans/requirements.txt
python imdb/matiss_pilans/sentiment.py
python imdb/matiss_pilans/sentiment.py --interactive
```

Var norādīt arī `--archive /ceļš/aclImdb_v1.tar.gz`, lai ievadītu oriģinālo Stanford Large Movie Review Dataset arhīvu. Publicētā atskaite radīta no šī arhīva. Skaitlis kļūdu sadaļā apzīmē testa ieraksta indeksu izmantotajā datu secībā. Dati un modelis tiek glabāti lokāli.
