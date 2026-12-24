# Les données · Dataset

[Version française](#version-française) · [English version](#english-version)

## Version française

Ce dossier reconstruit gratuitement les données du concours : les quatre grandes statistiques américaines (inflation, emploi, inflation PCE hors énergie et alimentation, ventes au détail) et les prix minute par minute de six marchés, de juin 2010 à septembre 2026. Il manque cependant les prix des obligations, qu'on ne trouve pas gratuitement sur internet.

### Construire les données

```bash
python -m src.data.releases   # ALFRED : dates et premiers chiffres publiés   (~15 min)
python -m src.data.prices     # HistData : prix minute par minute              (~10 min)
python -m src.data.forecast   # notre prévision « maison »
python -m src.data.consensus  # consensus des économistes (ForexFactory, puis la presse)
python -m src.data.tape       # assemble les prix et les annonces
python -m src.data.check      # vérifie les horaires et la couverture
```

Les téléchargements sont gardés dans `data/raw/`, donc un deuxième lancement est rapide. Les données ne sont pas dans le dépôt, car leurs sources n'autorisent pas la redistribution.

### D'où viennent les prix

Je n'utilise pas exactement les mêmes données que le concours, l'historique de certains actifs étant payant. J'utilise à la place les instruments gratuits les plus proches, cotés presque 24 heures sur 24, donc aussi à 8h30 quand les chiffres tombent :

| Marché du concours | Ce que j'utilise | Disponible depuis |
|---|---|---|
| 6E, euro / dollar | EUR/USD au comptant | 2010 |
| 6J, yen (en dollars pour 10 000 yens) | 10 000 / USD/JPY au comptant | 2010 |
| GC, or | XAU/USD au comptant | 2010 |
| CL, pétrole | Brent en CFD (BCOUSD) | novembre 2010 |
| ES, S&P 500 | CFD sur l'indice | novembre 2010 |
| NQ, Nasdaq 100 | CFD sur l'indice | novembre 2010 |

Toutes les données viennent de HistData. Il manque les obligations d'État américaines (ZT, ZF, ZN, ZB), le cuivre (HG) et le Russell 2000 (RTY), faute de source gratuite.

### D'où viennent les annonces

Les chiffres viennent d'ALFRED, l'archive de la Fed de Saint-Louis. Elle garde chaque version d'une série telle qu'elle était publiée un jour donné. C'est ce qui permet de récupérer le premier chiffre publié, celui que le marché a vu ce matin-là.

| Annonce | Série ALFRED | Ce qu'on reçoit |
|---|---|---|
| CPI | CPIAUCSL, CPILFESL | variation sur un mois, en %, plus la même hors énergie et alimentation (`core`) |
| CORE_PCE | PCEPILFE | variation sur un mois, en % |
| RETAIL | RSAFS, RSFSXMV | variation sur un mois, en %, plus la même hors automobile (`core`) |
| NFP | PAYEMS, UNRATE, CES0500000003 | emplois créés en milliers, plus le taux de chômage et la variation du salaire horaire |

### Comment fonctionne la simulation

Il y a un prix toutes les 5 minutes en général, et toutes les minutes entre 8h00 et 10h30 (heure de New York) les matins d'annonce. L'heure d'un prix est la fin de sa minute : un prix n'est jamais en avance sur son heure.

L'annonce arrive au premier prix après 8h30, qui contient donc déjà la première minute de réaction. La prévision maison arrive cinq jours ouvrés avant. C'est la moyenne des trois derniers chiffres connus à ce moment-là : un modèle volontairement naïf, comme celui du concours, et pas le consensus des économistes.

Le consensus des économistes arrive avec le chiffre publié, dans le champ `consensus`, ainsi que celui des chiffres secondaires que le marché regarde (`core_consensus`, `unemployment_consensus`, `ahe_consensus`). Il vient du calendrier ForexFactory (colonne « Forecast »), via une copie publique sur Hugging Face. Il couvre toutes les annonces jusqu'en mars 2025. Ensuite, jusqu'en septembre 2026, il vient des prévisions citées par la presse, rassemblées une par une dans `src/data/consensus_news.csv` avec la source de chaque chiffre : le sondage Reuters en priorité, sinon celui de Dow Jones (cité par CNBC) ou d'autres sites financiers. Sur les 13 annonces de début 2025 couvertes par les deux sources, 20 valeurs sur 27 sont identiques, et les autres diffèrent de 0,1 point ou de quelques milliers d'emplois. Le CPI de novembre 2025 n'a pas de consensus : à cause du shutdown, aucune variation mensuelle n'a été publiée. Pour vérifier sa fiabilité, j'ai comparé les chiffres publiés de ForexFactory à ceux d'ALFRED : ils sont identiques dans 99 à 100 % des cas. Pour les chiffres hors énergie et hors automobile, l'écart ne dépasse jamais 0,1 point, et vient des arrondis.

L'historique utilisé pour développer les modèles va de juin 2010 à septembre 2025, soit 735 annonces. La dernière année, d'octobre 2025 à septembre 2026, compte 45 annonces et reste de côté jusqu'à la toute fin.

### Limites et cas particuliers

Ce ne sont pas les vrais contrats à terme. Le change au comptant et les CFD suivent les futures de très près autour des annonces, mais les prix, les horaires et les frais ne sont pas identiques. Le Brent n'est pas le WTI, et il réagit peu aux annonces.

Le shutdown américain de l'automne 2025 a perturbé le calendrier. Le CPI d'octobre 2025 a été annulé, plusieurs annonces sont sorties avec des semaines de retard, et le CPI de novembre 2025 n'a pas de variation sur un mois (le champ `actual` est vide). Un modèle doit donc supporter les valeurs manquantes.

Quelques cas particuliers enfin. Le NFP d'avril 2023, publié le Vendredi saint, n'arrive qu'à la réouverture des marchés le dimanche soir. HistData n'a pas de données entre 13h et 14h UTC le 10 mars 2023, donc ce NFP-là arrive à 9h01. Quand deux mois sortent le même jour (les NFP d'octobre et de novembre 2025), seul le plus récent est gardé.

---

## English version

*Translated from the French version.*

This folder rebuilds the contest data for free: the four major US statistics (inflation, jobs, PCE inflation excluding food and energy, retail sales) and minute-by-minute prices of six markets, from June 2010 to September 2026. Bond prices are missing, however, as they cannot be found for free online.

### Building the data

```bash
python -m src.data.releases   # ALFRED: release dates and first published numbers   (~15 min)
python -m src.data.prices     # HistData: minute-by-minute prices                    (~10 min)
python -m src.data.forecast   # our "house" forecast
python -m src.data.consensus  # economists' consensus (ForexFactory, then the press)
python -m src.data.tape       # puts prices and releases together
python -m src.data.check      # checks timestamps and coverage
```

Downloads are kept in `data/raw/`, so a second run is fast. The data is not in the repository, because its sources do not allow redistribution.

### Where the prices come from

I do not use exactly the same data as the contest, since the history of some assets is not free. Instead I use the closest free instruments, quoted almost 24 hours a day, so also at 8:30 when the numbers come out:

| Contest market | What I use | Available since |
|---|---|---|
| 6E, euro / dollar | EUR/USD spot | 2010 |
| 6J, yen (in dollars per 10,000 yen) | 10,000 / USD/JPY spot | 2010 |
| GC, gold | XAU/USD spot | 2010 |
| CL, oil | Brent CFD (BCOUSD) | November 2010 |
| ES, S&P 500 | Index CFD | November 2010 |
| NQ, Nasdaq 100 | Index CFD | November 2010 |

All the data comes from HistData. US government bonds (ZT, ZF, ZN, ZB), copper (HG) and the Russell 2000 (RTY) are missing, for lack of a free source.

### Where the releases come from

The numbers come from ALFRED, the archive of the St. Louis Fed. It keeps every version of a series as it was published on a given day. That is what makes it possible to get the first published number, the one the market saw that morning.

| Release | ALFRED series | What you get |
|---|---|---|
| CPI | CPIAUCSL, CPILFESL | one-month change, in %, plus the same excluding food and energy (`core`) |
| CORE_PCE | PCEPILFE | one-month change, in % |
| RETAIL | RSAFS, RSFSXMV | one-month change, in %, plus the same excluding autos (`core`) |
| NFP | PAYEMS, UNRATE, CES0500000003 | jobs created in thousands, plus the unemployment rate and the change in hourly earnings |

### How the simulation works

There is generally a price every 5 minutes, and every minute between 8:00 and 10:30 (New York time) on release mornings. A price's time is the end of its minute: a price is never ahead of its time.

The release arrives with the first price after 8:30, which therefore already contains the first minute of reaction. The house forecast arrives five business days before. It is the average of the last three numbers known at that point: a deliberately naive model, like the contest's, and not the economists' consensus.

The economists' consensus arrives with the published number, in the `consensus` field, along with the consensus for the secondary numbers the market watches (`core_consensus`, `unemployment_consensus`, `ahe_consensus`). It comes from the ForexFactory calendar ("Forecast" column), through a public copy on Hugging Face. It covers every release up to March 2025. After that, up to September 2026, it comes from the forecasts quoted in the press, collected one by one in `src/data/consensus_news.csv` with the source of each number: the Reuters poll first, otherwise Dow Jones (quoted by CNBC) or other financial sites. On the 13 early-2025 releases covered by both sources, 20 values out of 27 are identical, and the others differ by 0.1 point or a few thousand jobs. November 2025 CPI has no consensus: because of the shutdown, no monthly change was published. To check it, I compared ForexFactory's published numbers with ALFRED's: they are identical in 99 to 100% of cases. For the numbers excluding food and energy and excluding autos, the gap never exceeds 0.1 point and comes from rounding.

The history used to develop the models runs from June 2010 to September 2025, i.e. 735 releases. The last year, October 2025 to September 2026, has 45 releases and stays aside until the very end.

### Limitations and special cases

These are not the real futures contracts. Spot FX and CFDs track futures very closely around releases, but prices, trading hours and costs are not identical. Brent is not WTI, and it reacts little to the releases.

The US shutdown in autumn 2025 disrupted the calendar. October 2025 CPI was cancelled, several releases came out weeks late, and November 2025 CPI has no one-month change (the `actual` field is empty). A model must therefore handle missing values.

Finally, a few special cases. The April 2023 NFP, published on Good Friday, only arrives when markets reopen on Sunday evening. HistData has no data between 13:00 and 14:00 UTC on 10 March 2023, so that NFP arrives at 9:01. When two months come out the same day (the October and November 2025 NFP), only the most recent one is kept.
