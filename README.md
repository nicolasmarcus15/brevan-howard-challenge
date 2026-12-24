# Simulation algorithmique de trading macro · Algorithmic macro trading simulation

[Version française](#version-française) · [English version](#english-version)

## Version française

Un environnement pour tester des stratégies de trading autour des grandes statistiques américaines, né d'un hackathon Brevan Howard.

### Le concours

Le 22 novembre 2026, j'ai eu la chance de participer à un hackathon d'investissement quantitatif co-organisé par le hedge fund Brevan Howard et ENSAE Junior-Études, la Junior-Entreprise de l'ENSAE Paris.

La mission : écrire en 1h30 un programme Python qui trade autour des grandes statistiques macroéconomiques américaines, puis le laisser tourner sur une année de marché qu'on n'avait jamais vue.

Nous étions trois. Nous étions tous sortis d'une classe préparatoire parisienne, en première année à l'École polytechnique, et à ce moment-là en stage aux quatre coins de la France. Aucun de nous n'avait encore suivi de cours de finance. Nous avions appris les notions sur le tas, en interrogeant l'IA et en regardant des vidéos YouTube.

La principale difficulté n'a pourtant pas été financière, mais technique : livrer un code sans bug en une heure trente. Il fallait d'abord comprendre le code fourni, ses variables et leurs types, avant d'écrire la moindre ligne de stratégie. Et la seule IA autorisée était celle de la plateforme, qui s'obstinait à n'écrire aucune ligne de code. Nous avons joué le jeu et respecté cette règle.

Les résultats s'en ressentent. Les équipes dont l'algorithme a gagné de l'argent se comptaient sur les doigts d'une main, et aucune n'a fait mieux que le S&P 500 sur l'année testée. 

Avec un algorithme simple de 200 lignes, nous étions déjà dans le top 5. Nous avons ensuite essayé plusieurs fois de l'améliorer, mais nous n'avons pas réussi à corriger tous les bugs des versions suivantes avant la fin de la compétition.

1h30, c'est trop court pour construire un bon algorithme, et c'était en partie voulu : le fonds testait aussi notre réactivité. J'ai donc reconstruit l'environnement du concours chez moi, avec des données gratuites, pour reprendre le problème à tête reposée.

### Le problème

Quatre statistiques sortent à 8h30, heure de New York : l'inflation (CPI), l'emploi (NFP), l'inflation PCE hors énergie et alimentation, et les ventes au détail. Chaque publication déplace les taux, le dollar, l'or et les indices actions en quelques secondes. 

Le modèle de trading reçoit les prix minute par minute autour des annonces, le chiffre publié, une prévision faite à partir des chiffres passés et, quand il existe, le consensus des économistes. Il choisit alors les marchés, le sens, la taille et la durée de détention. 

L'objectif n'est pas de deviner le chiffre publié (on n'a aucune information pour le prédire). L'objectif est de profiter des forts mouvements de prix qui ont lieu dans les premières minutes. Quand le programme reçoit l'information, la première minute de réaction est déjà dans les prix. La vraie question est de savoir si le mouvement continue après cette minute, sur quels marchés, pendant combien de temps, et si ça dépend de la taille de la surprise (usuellement, surprise = chiffre publié − prévision). 

### Comment je juge une stratégie

Une évaluation naïve d'un modèle simplement à partir de la somme d'argent qu'il génère ne suffit pas. En effet, une stratégie qui reste acheteuse du S&P 500 toute l'année gagne quand le marché monte, sans rien avoir compris aux annonces. Je mesure donc l'**edge** : ce que la stratégie gagne en plus de ce qu'aurait rapporté sa position moyenne gardée toute l'année. Le jour de la compétition, cette performance mesurée comptait pour 50 % de la note finale.

Ainsi, l'évaluation du modèle prend en compte si le gain est régulier ou s'il vient de deux trades chanceux, la perte maximale, et si tout est fermé à la fin. L'historique va de juin 2010 à septembre 2025. La dernière année, d'octobre 2025 à septembre 2026, reste de côté, et je ne la lance qu'une fois, à la fin, pour l'évaluation.

### Les données

Le concours utilisait des contrats à terme de la bourse de Chicago (CME), dont l'historique minute par minute est payant. J'ai reconstruit l'équivalent à partir de sources gratuites :

| Marché | Ce que j'utilise | Source |
|---|---|---|
| Euro / dollar | EUR/USD au comptant | HistData |
| Yen | USD/JPY au comptant, inversé | HistData |
| Or | XAU/USD | HistData |
| Pétrole | Brent (pas de WTI gratuit sur toute la période) | HistData |
| S&P 500, Nasdaq 100 | CFD sur indice | HistData |
| Les annonces | Premier chiffre publié le jour même, pas la version révisée | ALFRED (Fed de Saint-Louis) |

Cela fait 780 annonces sur seize ans. Il manque les obligations d'État américaines, faute de source gratuite. C'est malheureusement le marché le plus directement lié à ces annonces, donc le plus intéressant.

J'ai vérifié les données que j'utilise et j'ai repéré une erreur. La documentation de HistData affirme que ses horaires ignorent l'heure d'été. C'est faux : en la suivant, chaque annonce d'été tombait une heure trop tard. Si les horaires sont bons, le plus gros mouvement de la matinée doit tomber exactement sur la minute de l'annonce, été comme hiver, et ce n'était pas le cas l'été.

### Résultats

J'ai fait tourner quatre stratégies sur l'historique de juin 2010 à septembre 2025, avec un capital de 1 million de dollars. L'année cachée n'a pas encore été lancée.

| Stratégie | Idée | Edge | Sharpe de l'edge | Perte max |
|---|---|---|---|---|
| Témoin | Suivre la première minute de l'euro et sortir après 30 minutes | −15 800 $ | −0,64 | 1,7 % |
| v1 | Trader la surprise par rapport au consensus, comme au concours | −144 200 $ | −0,46 | 17,5 % |
| v2 | Suivre les grosses premières minutes du yen et de l'or quand la surprise va dans le même sens | +116 700 $ | 0,26 | 11,1 % |
| v3 | Comme v2, en lisant toute l'annonce et en misant plus quand la surprise est forte | +269 300 $ | 0,61 | 5,8 % |

![P&L cumulé](docs/figures/pnl.png)

Le témoin suit simplement la première minute de l'euro, sans filtre. Il perd 15 800 $ en quinze ans, dont 11 600 $ de frais.

v1 reprend l'idée qu'on avait eue pendant le concours. Quand le chiffre publié est au-dessus du consensus, le dollar monte, donc on vend l'euro, le yen et l'or. C'est bien ce qui se passe trois fois sur quatre. Mais le marché réagit en moins d'une minute, et le programme ne reçoit le chiffre qu'après. Il ne reste alors presque plus rien à gagner, et avec les frais v1 perd de l'argent.

v2 part d'une autre observation. Quand la première minute est au moins deux fois plus forte que d'habitude, le mouvement continue souvent pendant la demi-heure suivante, en particulier sur le yen et l'or. v2 suit ces mouvements quand ils vont dans le sens de la surprise.

v3 garde la même idée, mais lit mieux l'annonce. Pour mesurer la surprise, elle regarde aussi l'inflation hors énergie et alimentation, le chômage et les salaires, que le marché suit autant que le chiffre principal. Elle mise plus quand la surprise est forte, et ne fait rien quand tous les chiffres sont exactement ceux attendus. Le gain passe de 117 000 $ à 270 000 $, et la perte maximale de 11 % à 6 %.

J'ai essayé beaucoup d'autres idées, par exemple renforcer la position au bout de 15, 30 et 60 minutes, ou remonter le stop en cours de route. Elles amélioraient souvent les résultats de 2010 à 2019, mais pas ceux de 2020 à 2025, donc je ne les ai pas gardées.

Sur la même période, un million placé sur le S&P 500 aurait rapporté environ 4,6 millions de dollars, bien plus que v3. L'objectif était différent : obtenir un gain régulier, qui ne dépende pas de la bourse, en prenant peu de risque. v3 risque 0,5 % du capital par trade et n'a de position que quelques heures par an. Sa perte maximale est de 6 %, contre 35 % pour le S&P 500 en mars 2020.

Le détail de la démarche est dans [docs/research.md](docs/research.md).

### Limites

- Ce ne sont pas les vrais contrats à terme. Le change au comptant et les CFD suivent les futures de très près autour des annonces, mais pas exactement.
- La prévision fournie au programme est volontairement naïve, la moyenne des trois derniers chiffres. Les marchés réagissent à l'écart avec le consensus des économistes. Son historique gratuit (calendrier ForexFactory) s'arrête en mars 2025. Pour la suite, dont l'année cachée, j'ai repris une à une les prévisions citées par la presse (Reuters, Dow Jones), avec leur source. Les deux ne coïncident pas toujours, à 0,1 point ou quelques milliers d'emplois près.
- Les résultats de v3 dépendent beaucoup du seuil d'entrée et de la façon de combiner les chiffres d'une annonce (détails dans [docs/research.md](docs/research.md)).
- Les frais sont estimés. Tout résultat est vérifié avec des frais doublés (`--cost-mult 2`).

### Lancer le projet

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
pip install -e .      # rend src importable de n'importe où

# Télécharger et construire les données (environ 25 minutes la première fois)
python -m src.data.releases && python -m src.data.prices
python -m src.data.forecast && python -m src.data.consensus
python -m src.data.tape && python -m src.data.check

# Tester une stratégie sur l'historique
python -m src.run --trader v3
```

L'écriture d'un modèle revient à écrire une classe qui reçoit chaque minute de marché et renvoie les positions voulues, sous forme d'un dictionnaire (`{"6E": -100_000}`). [traders/example.py](traders/example.py) est un exemple pour comprendre le fonctionnement du code et pouvoir coder ensuite son propre modèle.

### Organisation

```
src/data/       téléchargement et construction des données
src/simulator/  le moteur qui rejoue le marché minute par minute
src/scoring.py  évaluation
src/run.py      lancer une stratégie
traders/        les stratégies : v1 (concours), v2 et v3 (améliorées)
docs/           la démarche et les résultats détaillés
```

Attention : les données ne sont pas dans le dépôt, car leurs conditions d'utilisation n'autorisent pas leur redistribution. Les scripts les téléchargent à nouveau.

---

## English version

*Translated from the French version.*

An environment for testing trading strategies around the major US economic releases, born from a Brevan Howard hackathon.

### The contest

On 22 November 2026, I had the chance to take part in a quantitative investment hackathon co-organised by the hedge fund Brevan Howard and ENSAE Junior-Études, the student consulting firm of ENSAE Paris.

The task: write, in 1h30, a Python program that trades around the major US macroeconomic releases, then let it run on a year of market data we had never seen.

There were three of us. We had all come out of a preparatory class in Paris, were in our first year at École polytechnique, and were at the time on internships all over France. None of us had taken a finance course yet. We had picked up the concepts on the go, by asking AI and watching YouTube videos.

Yet the main difficulty was not financial but technical: delivering bug-free code in an hour and a half. We first had to understand the code provided, its variables and their types, before writing a single line of strategy. And the only AI allowed was the platform's own, which stubbornly refused to write a single line of code. We played by the rules.

The results show it. The teams whose algorithm made money could be counted on the fingers of one hand, and none beat the S&P 500 over the test year.

With a simple 200-line algorithm, we were already in the top 5. We then tried several times to improve it, but we could not fix all the bugs in the later versions before the end of the competition.

1h30 is too short to build a good algorithm, and that was partly the point: the fund was also testing how quickly we could react. So I rebuilt the contest environment at home, with free data, to work on the problem with a clear head.

### The problem

Four statistics come out at 8:30 New York time: inflation (CPI), jobs (NFP), PCE inflation excluding food and energy, and retail sales. Each release moves rates, the dollar, gold and equity indices within seconds.

The trading model receives prices minute by minute around the releases, the published number, a forecast built from past numbers and, when there is one, the economists' consensus. It then chooses the markets, the direction, the size and the holding period.

The goal is not to guess the published number (we have no information to predict it). The goal is to profit from the large price moves that happen in the first minutes. When the program receives the information, the first minute of reaction is already in the prices. The real question is whether the move continues after that minute, in which markets, for how long, and whether it depends on the size of the surprise (usually, surprise = published number − forecast).

### How I judge a strategy

A naive evaluation of a model based only on the money it makes is not enough. A strategy that stays long the S&P 500 all year makes money when the market rises, without having understood anything about the releases. So I measure the **edge**: what the strategy earns on top of what its average position, held all year, would have earned. On the day of the competition, this measured performance counted for 50% of the final mark.

The evaluation therefore takes into account whether the gain is regular or comes from two lucky trades, the maximum loss, and whether everything is closed at the end. The history runs from June 2010 to September 2025. The last year, October 2025 to September 2026, is kept aside, and I run it only once, at the end, for the evaluation.

### The data

The contest used futures contracts from the Chicago exchange (CME), whose minute-by-minute history is not free. I rebuilt the equivalent from free sources:

| Market | What I use | Source |
|---|---|---|
| Euro / dollar | EUR/USD spot | HistData |
| Yen | USD/JPY spot, inverted | HistData |
| Gold | XAU/USD | HistData |
| Oil | Brent (no free WTI over the whole period) | HistData |
| S&P 500, Nasdaq 100 | Index CFD | HistData |
| The releases | First number published on the day, not the revised version | ALFRED (St. Louis Fed) |

That makes 780 releases over sixteen years. US government bonds are missing, for lack of a free source. Unfortunately, they are the market most directly linked to these releases, and so the most interesting one.

I checked the data I use and found an error. HistData's documentation states that its timestamps ignore daylight saving time. This is wrong: following it, every summer release landed one hour late. If the timestamps are right, the biggest move of the morning must fall exactly on the minute of the release, summer and winter alike, and in summer it did not.

### Results

I ran four strategies over the history from June 2010 to September 2025, with a capital of 1 million dollars. The hidden year has not been run yet.

| Strategy | Idea | Edge | Edge Sharpe | Max loss |
|---|---|---|---|---|
| Benchmark | Follow the euro's first minute and exit after 30 minutes | −$15,800 | −0.64 | 1.7% |
| v1 | Trade the surprise against the consensus, as in the contest | −$144,200 | −0.46 | 17.5% |
| v2 | Follow big first minutes on the yen and gold when the surprise points the same way | +$116,700 | 0.26 | 11.1% |
| v3 | Like v2, reading the whole release and betting more when the surprise is strong | +$269,300 | 0.61 | 5.8% |

![Cumulative P&L](docs/figures/pnl.png)

The benchmark simply follows the euro's first minute, with no filter. It loses $15,800 in fifteen years, $11,600 of it in costs.

v1 takes the idea we had during the contest. When the published number is above the consensus, the dollar rises, so we sell the euro, the yen and gold. That is indeed what happens three times out of four. But the market reacts in less than a minute, and the program only gets the number afterwards. There is almost nothing left to gain by then, and with costs v1 loses money.

v2 starts from another observation. When the first minute is at least twice as strong as usual, the move often carries on over the next half hour, especially on the yen and gold. v2 follows these moves when they go the way of the surprise.

v3 keeps the same idea but reads the release better. To measure the surprise, it also looks at inflation excluding food and energy, unemployment and wages, which the market watches as much as the headline number. It bets more when the surprise is strong, and does nothing when all the numbers are exactly as expected. The gain goes from $117,000 to $270,000, and the maximum loss from 11% to 6%.

I tried many other ideas, for example adding to the position after 15, 30 and 60 minutes, or moving the stop up along the way. They often improved the results from 2010 to 2019, but not those from 2020 to 2025, so I did not keep them.

Over the same period, a million placed in the S&P 500 would have made about 4.6 million dollars, far more than v3. The goal was different: a steady gain that does not depend on the stock market, taking little risk. v3 risks 0.5% of the capital per trade and holds a position only a few hours a year. Its maximum loss is 6%, against 35% for the S&P 500 in March 2020.

The details of the process are in [docs/research.md](docs/research.md).

### Limitations

- These are not the real futures contracts. Spot FX and CFDs track futures very closely around releases, but not exactly.
- The forecast given to the program is deliberately naive: the average of the last three numbers. Markets react to the gap with the economists' consensus. Its free history (the ForexFactory calendar) stops in March 2025. For what comes after, the hidden year included, I collected the forecasts quoted in the press (Reuters, Dow Jones) one by one, with their source. The two do not always match, to within 0.1 point or a few thousand jobs.
- v3's results depend a lot on the entry threshold and on how the numbers of a release are combined (details in [docs/research.md](docs/research.md)).
- Costs are estimated. Every result is checked with doubled costs (`--cost-mult 2`).

### Running the project

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
pip install -e .      # makes src importable from anywhere

# Download and build the data (about 25 minutes the first time)
python -m src.data.releases && python -m src.data.prices
python -m src.data.forecast && python -m src.data.consensus
python -m src.data.tape && python -m src.data.check

# Test a strategy on the history
python -m src.run --trader v3
```

Writing a model comes down to writing a class that receives every minute of the market and returns the positions it wants, as a dictionary (`{"6E": -100_000}`). [traders/example.py](traders/example.py) is an example to understand how the code works and then write your own model.

### Organisation

```
src/data/       downloading and building the data
src/simulator/  the engine that replays the market minute by minute
src/scoring.py  evaluation
src/run.py      running a strategy
traders/        the strategies: v1 (contest), v2 and v3 (improved)
docs/           the process and the detailed results
```

Note: the data is not in the repository, because its terms of use do not allow redistribution. The scripts download it again.
