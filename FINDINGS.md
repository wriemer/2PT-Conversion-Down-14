# Going for 2 when down 14

**The situation:** you're down 14 and score a touchdown, so you're down 8. Kick to make it 7, or go for 2 to make it 6?

## Conclusions
1. **On paper, go for 2.** If your defense gets a stop and you score again, going wins about 60% of the time and kicking about 47%.
2. **In real games, it's about even.** Going was 1.0 points of win chance worse than kicking (range: 4.5 worse to 2.5 better). That's too close to call either way.
3. **Why the paper edge disappears:** the math treats "up 1 after your second touchdown" as almost a sure win. In real games, the team up 1 won only 56% of the time, because the opponent still has time to answer.
4. **When to lean go:** late in the 4th quarter, when the opponent has little time to answer. Going looked best when the first touchdown came with 4:00-2:01 left (+3.0 points).
5. **When to lean kick:** early in the 4th quarter, when the opponent has plenty of time to answer. Going looked worst with 8+ minutes left (-4.6 points).
6. **Don't decide on these:** earlier short-yardage success, momentum, or how good your kicker is under pressure. None of them changed the answer.

Points 4 and 5 are leanings, not proof: neither result is clearly different from zero.

## Expect to lose some of these
A 2-point try works about half the time, like a coin flip. Two misses in a row happens about **1 in 4 times** (0.511 x 0.511 = 26%), just like two tails in a row.

So even when going is the right call, about 1 in 4 teams that get both tries will miss both and **lose in regulation**. The one game a coach tries it could easily be that game. That doesn't make the decision wrong. Kicking loses too, just later and less visibly: about half the time in overtime.

Misses come in runs. With a 48.9% success rate:

| Tries | Chance of 2+ misses in a row somewhere | 3+ in a row |
|---|---|---|
| 2 | 26% | - |
| 5 | 61% | 26% |
| 10 | 87% | 53% |

Two straight misses tell a coach almost nothing about their team's real rate.

## The evidence

### The rates
| Rate | Value | Sample | Source |
|---|---|---|---|
| 2-point conversion (all clean tries) | **48.7%** (range 46.7-50.8%) | 2,241 tries, 1999-now | [two_point_analysis.ipynb](two_point_analysis.ipynb), section 2 |
| 2-point conversion, down 8 in the 4th quarter | 52.3% (range 37.9-66.2%) | 44 tries | same, section 3 |
| 2-point conversion, 2023-now | 48.9% | 403 tries | same, section 5 (by-season table, 2023-2026 combined) |
| Extra point, 2023-now | **95.9%** | 4,527 kicks | [extra_point_analysis.ipynb](extra_point_analysis.ipynb), section 2 |
| Overtime win, team that tied the game | **50.9%** (range 46.3-55.4%) | 456 games | [overtime_analysis.ipynb](overtime_analysis.ipynb), section 1 |
| Overtime win, favorite | 57.4% | 455 games | same, section 2 |

- **"Clean"** means a live try snapped from the 2-yard line. Fake kicks, kneel-downs and plays moved or wiped out by penalties are excluded.
- **The popular "50%":** close. The true rate is probably 47-51%.

### The math
[down_8_decision.ipynb](down_8_decision.ipynb), first section

The math assumes your defense gets a stop, you score again, and the opponent doesn't score:
- **Kick wins:** XP x XP x OT + (miss XP) x 2PT x OT
- **Go wins:** 2PT x XP + (miss 2PT) x 2PT x OT + 2PT x (miss XP) x OT

With a 48.9% 2-point rate, 95.9% kicks and 50% overtime, going wins **60.4%** and kicking **47.0%**.

Going is better whenever your 2-point rate is above about **36%**, or about 40% if you expect to win overtime 57% of the time. Kicking only wins on paper if you expect to win overtime about **70%** of the time.

### Real games
[down_8_decision.ipynb](down_8_decision.ipynb), "Real-game factors"

These compare 4th-quarter teams left down 6, 7 or 8 after a try, adjusted for time left and point spread.

| Check | Result | Changes the answer? |
|---|---|---|
| Getting a stop, down 6 / 7 / 8 | 58 / 57 / 58% | No |
| Scoring the next TD, down 6 / 7 / 8 | 23 / 23 / 21% | No |
| **Opponent answers after you go up 1 vs tie** | They score next 40% vs 32%; you win 56% vs 43% | **Yes** |
| **Direct test: actual win rates** | Going 1.0 points worse (range -4.5 to +2.5) | Too close to call |
| By time left at the first TD | From -4.6 (8+ min left) to +3.0 (4:00-2:01 left) | Leans only |

### Things that don't help
[two_point_analysis.ipynb](two_point_analysis.ipynb), section 6, and [overtime_analysis.ipynb](overtime_analysis.ipynb), section 1

- **Short-yardage success**, earlier in the game or so far that season, doesn't predict a 2-point try. It barely predicts itself week to week. Use the league rate.
- **Momentum:** teams that scored 14+ straight points to tie didn't win overtime clearly more often than other teams that tied it (56.8%, range 45.9-67.0%, vs 50.9%).
- **Pressure kicks:** late tying or go-ahead kicks weren't clearly worse than normal (92-94%).

### What teams do
[down_8_decision.ipynb](down_8_decision.ipynb), first section

Teams down 8 in the 4th quarter went for 2 0.4% of the time in 1999-2014, and 52.6% since 2024. Since 2015:
- **Went for 2:** won 8.9% of the time (45 games)
- **Kicked:** won 12.8% (144 games)

Teams chose when to go, so this isn't a fair comparison.

## Limits
- **Choice:** teams pick when to go for 2, so attempts aren't random.
- **Adjustments:** we adjusted for time left and point spread only, not timeouts.
- **Small samples:** few teams have gone for 2 down 8 (45 since 2015), and current overtime rules have just 29 games.
- **Averages:** results are league-wide. A specific team's overtime odds could change its answer.
- **Data:** [nflverse](https://github.com/nflverse/nflverse-data) play-by-play, 1999 to week 11 of 2026. Ranges are 95% intervals.
