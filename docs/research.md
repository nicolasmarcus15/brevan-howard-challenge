# Recherche · Research

[Version française](#version-française) · [English version](#english-version)

## Version française

Ce document reprend le travail fait après le concours pour passer de v1 à v3. Les résultats de chaque version se retrouvent avec `python -m src.run --trader v3` (ou v1, v2).

### Résultats

Les quatre stratégies ont tourné de juin 2010 à septembre 2025, avec un capital de 1 million de dollars et en payant des frais de transaction.

|  | P&L | Edge | Sharpe de l'edge | Drawdown max | Trades | Trades gagnants | Coûts | Score /100 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Témoin | −15 813 | −15 808 | −0,64 | 1,7 % | 701 | 44 % | −11 591 | 0,0 |
| v1 (concours) | −144 143 | −144 245 | −0,46 | 17,5 % | 2014 | 43 % | −174 331 | 0,0 |
| v2 | +116 997 | +116 713 | 0,26 | 11,1 % | 262 | 52 % | −68 198 | 24,1 |
| v3 | +269 701 | +269 264 | 0,61 | 5,8 % | 260 | 53 % | −59 974 | 43,6 |

![P&L cumulé](figures/pnl.png)

Le témoin suit la première minute de l'euro sans aucun filtre (il s'agit de comprendre comment fonctionne le code). v1 reprend notre code du concours et trade la surprise par rapport au consensus (par manque de temps, on n'a pas pu faire de modèles plus complexes). v2 suit les grosses premières minutes du yen et de l'or quand elles vont dans le sens de la surprise. v3 garde la même idée, mais lit toute l'annonce et adapte la taille de la position à la force de la surprise. Comme v2 et v3 ne gardent jamais une position plus de 30 minutes, leur edge est presque égal à leur P&L. Même avec des frais doublés, v3 gagne encore 210 000 $.

Sur la même période, un million placé sur le S&P 500 aurait rapporté 4,6 millions de dollars, avec une baisse de 34,5 % au pire moment. C'est nettement plus que ce que v3 gagne mais ce n'était pas l'objectif du concours. Le concours notait l'edge, qui est nul pour quelqu'un qui garde le S&P toute l'année, et je cherchais surtout un gain régulier en prenant peu de risque. Rapportée au risque, v3 fait à peu près aussi bien que le S&P (Sharpe de 0,62 contre 0,69) en bougeant sept fois moins.

### Comment j'ai travaillé

J'ai pris toutes mes décisions sur 2010-2019, et je me suis servi de 2020-2025 uniquement pour vérifier. Je n'ai gardé une idée que si elle améliorait le Sharpe de l'edge sur 2010-2019, sans le dégrader sur 2020-2025, et si le résultat ne dépendait pas d'un réglage très précis.

### Ce que font les marchés après une annonce

Quand un chiffre sort au-dessus du consensus, l'euro, le yen et l'or baissent dans la première minute trois fois sur quatre. Le problème est que le programme ne reçoit le chiffre qu'après cette minute. Il ne reste ensuite que 0,5 à 3,2 points de base à gagner en moyenne, à peine de quoi payer les frais, et c'est pour cette raison que v1 perd de l'argent.

En revanche, quand la première minute est très forte, le mouvement a tendance à continuer. Le tableau donne le mouvement moyen des 30 minutes suivantes, en points de base, compté positivement quand il va dans le même sens que la première minute (le nombre de cas est entre parenthèses).

|  | Euro 2010-19 | Euro 2020-25 | Yen 2010-19 | Yen 2020-25 | Or 2010-19 | Or 2020-25 |
|---|---:|---:|---:|---:|---:|---:|
| toutes les premières minutes | +0,3 (321) | −0,9 (200) | +0,8 (319) | +2,6 (199) | +2,4 (321) | −2,1 (196) |
| grosses (> 2x l'habituel) | +0,6 (103) | +1,3 (89) | +4,5 (103) | +6,5 (85) | +7,0 (117) | +9,1 (69) |
| grosses, dans le sens de la surprise | +0,6 (87) | +2,5 (74) | +3,4 (91) | +9,0 (71) | +8,2 (97) | +9,9 (61) |
| grosses, contre la surprise | −1,6 (15) | +5,8 (12) | +12,6 (12) | +3,8 (12) | +1,1 (20) | +15,1 (5) |

Au-delà de deux fois le mouvement habituel, la suite couvre largement les frais sur le yen et l'or, mais pas sur l'euro. v2 est construite sur cette observation.

### Les règles de v3

Le code est dans [traders/v3.py](../traders/v3.py). À chaque CPI, NFP ou publication des ventes au détail, v3 regarde la première minute du yen et de l'or. Elle n'entre que si ce mouvement dépasse deux fois la médiane des 100 dernières premières minutes, et seulement s'il va dans le sens des chiffres publiés.

Pour mesurer la surprise, v3 ne regarde pas seulement le chiffre principal, mais aussi l'inflation hors énergie et alimentation, le chômage et les salaires. Plus la surprise est forte, plus la position est grosse. Le stop est placé au prix d'avant l'annonce, et la position est fermée au bout de 30 minutes.

### De v2 à v3

La grande différence entre v2 et v3 est que le code lit maintenant toute l'annonce, ce qui aide surtout sur 2010-2019. Trois autres changements comptent. Le premier est de comparer le chiffre tel qu'il est publié, arrondi à une décimale, parce que c'est celui que lisent les marchés. Le deuxième est de ne rien faire quand tous les chiffres sont pile au consensus. Cette règle vient de deux CPI de 2023 après lesquels le marché a quand même fortement bougé. Le troisième changement, qui apporte le plus, est d'adapter la taille de la position à la force de la surprise. Au total, le Sharpe passe de 0,26 à 0,61 et la perte maximale de 11 % à 6 %.

### Ce que j'ai essayé sans le garder

La plupart des autres idées amélioraient 2010-2019 mais pas 2020-2025. La plus tentante était de renforcer la position au bout de 15, 30 et 60 minutes quand le trade gagne. Sur 2020-2025, le Sharpe tombe alors de 0,50 à −0,09, parce que depuis 2020 les trades encore gagnants au bout de 30 minutes rendent ensuite une partie de leur gain. J'ai aussi essayé de parier contre une première minute qui part à l'envers des chiffres, en pensant que le marché se corrigerait, mais il ne se corrige pas. Enfin, donner le même poids à tous les chiffres d'une annonce fait beaucoup mieux sur 2020-2025 et moins bien avant, ce qui montre que le résultat dépend beaucoup de la façon de les combiner.

### Limites

J'ai beaucoup regardé 2020-2025, donc seule l'année cachée servira de vrai contrôle. 260 trades en quinze ans, c'est peu, et les gains sont irréguliers, puisque 2011-12 rapporte à elle seule 106 000 $. Enfin, le consensus vient de ForexFactory jusqu'en mars 2025, puis de la presse ([src/data/consensus_news.csv](../src/data/consensus_news.csv)), et les frais sont estimés.

---

## English version

*Translated from the French version.*

This document covers the work done after the contest to go from v1 to v3. The results of each version can be reproduced with `python -m src.run --trader v3` (or v1, v2).

### Results

The four strategies ran from June 2010 to September 2025, with a capital of 1 million dollars and paying transaction costs.

|  | P&L | Edge | Edge Sharpe | Max drawdown | Trades | Winning trades | Costs | Score /100 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Benchmark | −15 813 | −15 808 | −0.64 | 1.7 % | 701 | 44 % | −11 591 | 0.0 |
| v1 (contest) | −144 143 | −144 245 | −0.46 | 17.5 % | 2014 | 43 % | −174 331 | 0.0 |
| v2 | +116 997 | +116 713 | 0.26 | 11.1 % | 262 | 52 % | −68 198 | 24.1 |
| v3 | +269 701 | +269 264 | 0.61 | 5.8 % | 260 | 53 % | −59 974 | 43.6 |

![Cumulative P&L](figures/pnl.png)

The benchmark follows the euro's first minute without any filter (the point is to understand how the code works). v1 takes our contest code and trades the surprise against the consensus (for lack of time, we could not build more complex models). v2 follows big first minutes on the yen and gold when they go the way of the surprise. v3 keeps the same idea, but reads the whole release and adapts the size of the position to the strength of the surprise. Since v2 and v3 never hold a position for more than 30 minutes, their edge is almost equal to their P&L. Even with doubled costs, v3 still makes $210,000.

Over the same period, a million placed in the S&P 500 would have made 4.6 million dollars, with a 34.5% fall at the worst moment. That is well above what v3 makes, but it was not the goal of the contest. The contest scored the edge, which is zero for someone who holds the S&P all year, and I was mainly looking for a steady gain while taking little risk. Per unit of risk, v3 does about as well as the S&P (Sharpe ratio of 0.62 against 0.69) while moving seven times less.

### How I worked

I made all my decisions on 2010-2019, and used 2020-2025 only to check. I only kept an idea if it improved the Sharpe ratio of the edge on 2010-2019, without lowering it on 2020-2025, and if the result did not depend on a very precise setting.

### What markets do after a release

When a number comes out above the consensus, the euro, the yen and gold fall in the first minute three times out of four. The problem is that the program only gets the number after that minute. Only 0.5 to 3.2 basis points are left to gain on average afterwards, barely enough to pay the costs, and that is why v1 loses money.

On the other hand, when the first minute is very strong, the move tends to carry on. The table gives the average move over the next 30 minutes, in basis points, counted as positive when it goes the same way as the first minute (the number of cases is in brackets).

|  | Euro 2010-19 | Euro 2020-25 | Yen 2010-19 | Yen 2020-25 | Gold 2010-19 | Gold 2020-25 |
|---|---:|---:|---:|---:|---:|---:|
| every first minute | +0.3 (321) | −0.9 (200) | +0.8 (319) | +2.6 (199) | +2.4 (321) | −2.1 (196) |
| big ones (> 2x usual) | +0.6 (103) | +1.3 (89) | +4.5 (103) | +6.5 (85) | +7.0 (117) | +9.1 (69) |
| big, the way the surprise says | +0.6 (87) | +2.5 (74) | +3.4 (91) | +9.0 (71) | +8.2 (97) | +9.9 (61) |
| big, against the surprise | −1.6 (15) | +5.8 (12) | +12.6 (12) | +3.8 (12) | +1.1 (20) | +15.1 (5) |

Beyond twice the usual move, what follows easily covers the costs on the yen and gold, but not on the euro. v2 is built on this observation.

### The rules of v3

The code is in [traders/v3.py](../traders/v3.py). At each CPI, NFP or retail sales release, v3 looks at the first minute of the yen and gold. It only enters if this move exceeds twice the median of the last 100 first minutes, and only if it goes the way the published numbers say.

To measure the surprise, v3 does not only look at the headline number, but also at inflation excluding food and energy, unemployment and wages. The stronger the surprise, the bigger the position. The stop is placed at the price before the release, and the position is closed after 30 minutes.

### From v2 to v3

The main difference between v2 and v3 is that the code now reads the whole release, which helps mostly on 2010-2019. Three other changes matter. The first is to compare the number as published, rounded to one decimal, because that is the one markets read. The second is to do nothing when all the numbers are exactly at consensus. This rule comes from two 2023 CPI releases after which the market still moved sharply. The third change, which brings the most, is to adapt the size of the position to the strength of the surprise. Overall, the Sharpe ratio goes from 0.26 to 0.61 and the maximum loss from 11% to 6%.

### What I tried without keeping it

Most other ideas improved 2010-2019 but not 2020-2025. The most tempting was to add to the position after 15, 30 and 60 minutes when the trade is winning. On 2020-2025, the Sharpe ratio then falls from 0.50 to −0.09, because since 2020 trades still winning after 30 minutes give back part of their gain afterwards. I also tried betting against a first minute that goes against the numbers, thinking the market would correct, but it does not. Finally, giving the same weight to every number of a release does much better on 2020-2025 and worse before, which shows that the result depends a lot on how they are combined.

### Limitations

I looked at 2020-2025 a lot, so only the hidden year will be a real check. 260 trades in fifteen years is not much, and the gains are uneven, since 2011-12 alone makes $106,000. Finally, the consensus comes from ForexFactory until March 2025, then from the press ([src/data/consensus_news.csv](../src/data/consensus_news.csv)), and costs are estimated.
