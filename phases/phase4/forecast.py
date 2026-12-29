"""Два прогноза учебного срока и проверка чувствительности к пропускам."""
import csv
from collections import Counter
from datetime import date, timedelta
from pathlib import Path
from random import Random

ROOT = Path(__file__).resolve().parent
RUNS, SEED = 100_000, 20261229


def read(name):
    with (ROOT / name).open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.reader(stream, delimiter=";"))[1:]


def write(name, rows):
    with (ROOT / name).open("w", encoding="utf-8-sig", newline="") as stream:
        csv.writer(stream, delimiter=";", lineterminator="\n").writerows(rows)


def fmt(number):
    return f"{number:.2f}".replace(".", ",")


def parse():
    estimates, known = [], set()
    for code, title, owner, predecessors, lo, mode, hi in read("tasks.csv"):
        prior = set(predecessors.split(",")) if predecessors else set()
        if not prior <= known or code in known:
            raise ValueError(f"{code}: проверьте код и порядок предшественников")
        known.add(code)
        a, b, c = map(int, (lo, mode, hi))
        if not 0 < a <= b <= c:
            raise ValueError(f"{code}: проверьте оценки")
        estimates.append((a, b, c))
    capacities = []
    previous = None
    for monday, count, actual, addition, review, *_ in read("history.csv"):
        d = date.fromisoformat(monday)
        if d.weekday() or (previous and d - previous != timedelta(days=7)):
            raise ValueError("Нужны все понедельники по порядку, без пропусков")
        previous = d
        n, recorded, extra, reviews = map(int, (count, actual, addition, review))
        if min(n, recorded, extra, reviews) < 0:
            raise ValueError("Недельные значения не могут быть отрицательными")
        capacities.append((n, recorded, recorded + extra, n + reviews))
    if not estimates or not capacities or any(sum(col) == 0 for col in zip(*capacities)):
        raise ValueError("Нужны задачи и ненулевая суммарная производительность")
    return estimates, capacities


def simulate(estimates, capacities):
    # Две независимые последовательности. У четырёх вариантов один календарь недель.
    effort_rng, week_rng = Random(SEED), Random(SEED + 1)
    outcomes = [Counter() for _ in range(4)]
    work_sum = 0.0
    for _ in range(RUNS):
        effort = sum(effort_rng.triangular(a, c, b) for a, b, c in estimates)
        work_sum += effort
        remaining = [len(estimates), effort, effort, len(estimates)]
        week = 0
        while max(remaining) > 0:
            week += 1
            sampled = week_rng.choice(capacities)
            for i, amount in enumerate(sampled):
                if remaining[i] > 0:
                    remaining[i] -= amount
                    if remaining[i] <= 0:
                        outcomes[i][week] += 1
    print("Средняя трудоёмкость в прогонах, чел.-мин", fmt(work_sum / RUNS))
    return outcomes


def cdf(counts, end):
    return sum(n for t, n in counts.items() if t <= end) / RUNS


def quantile(counts, pct):
    passed = 0
    for t, frequency in sorted(counts.items()):
        passed += frequency
        if passed * 100 >= pct * RUNS:
            return t
    raise ValueError("Нет результатов для процентиля")


def main():
    estimates, capacities = parse()
    expectation = sum(sum(row) for row in estimates) / 3
    print("Математическое ожидание, чел.-мин", fmt(expectation))
    print("Средняя недельная производительность", [fmt(sum(s) / len(s)) for s in zip(*capacities)])
    outcomes = simulate(estimates, capacities)
    labels = ["По числу задач", "По учтённому времени", "Время с модельным дополнением", "По задачам с учётом ревью"]
    stats = [["Модель", "Среднее, нед.", "P50, нед.", "P80, нед.", "P90, нед.",
              "Успеваем к P80 − 1, %", "Успеваем к P80, %"]]
    for label, counts in zip(labels, outcomes):
        assert sum(counts.values()) == RUNS
        mean = sum(t * n for t, n in counts.items()) / RUNS
        p50, p80, p90 = [quantile(counts, q) for q in (50, 80, 90)]
        before, after = cdf(counts, p80 - 1), cdf(counts, p80)
        assert before < 0.8 <= after
        stats.append([label, fmt(mean), p50, p80, p90, fmt(100*before), fmt(100*after)])
        print(*stats[-1])
    write("results.csv", stats)
    distribution = [["Неделя"] + [item for label in labels for item in (label + ", прогонов", label + ", накоплено %")]]
    for t in range(1, max(map(max, outcomes)) + 1):
        assert cdf(outcomes[3], t) >= cdf(outcomes[0], t)
        assert cdf(outcomes[2], t) >= cdf(outcomes[1], t)
        distribution.append([t] + [item for c in outcomes for item in (c[t], fmt(100 * cdf(c, t)))])
    write("distribution.csv", distribution)


if __name__ == "__main__":
    main()
